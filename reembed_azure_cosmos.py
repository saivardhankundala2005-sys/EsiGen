import os
import re
import json
import time
import ssl
import threading
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
import chromadb
from azure.cosmos import CosmosClient, PartitionKey, exceptions

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

VECTOR_DB_DIR = os.path.abspath("emerson_vector_db")
CACHE_FILE = os.path.abspath("azure_embeddings_cache.json")

AZURE_FOUNDRY_ENDPOINT = os.getenv("AZURE_FOUNDRY_ENDPOINT", "").strip()
AZURE_FOUNDRY_API_KEY = os.getenv("AZURE_FOUNDRY_API_KEY", "").strip()
EMBED_DEPLOYMENT = os.getenv("AZURE_FOUNDRY_EMBED_DEPLOYMENT", "text-embedding-3-large").strip()

COSMOS_ENDPOINT = os.getenv("COSMOS_ENDPOINT", "").strip()
COSMOS_KEY = os.getenv("COSMOS_KEY", "").strip()
COSMOS_DATABASE = os.getenv("COSMOS_DATABASE", "esigen_db").strip()
COSMOS_CONTAINER = os.getenv("COSMOS_CONTAINER", "emerson_chunks").strip()


def sanitize_id(raw_id: str) -> str:
    return re.sub(r"[/\\?#\s]+", "_", str(raw_id)).strip("_")[:250]


def embed_batch_azure(texts, retries=5):
    url = AZURE_FOUNDRY_ENDPOINT.rstrip("/") + "/embeddings"
    clean_inputs = [(t.strip()[:8000] if t and t.strip() else "Emerson specification") for t in texts]
    payload = {
        "model": EMBED_DEPLOYMENT,
        "input": clean_inputs
    }
    for attempt in range(retries):
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "api-key": AZURE_FOUNDRY_API_KEY
                },
                method="POST"
            )
            with urllib.request.urlopen(req, context=CTX, timeout=60) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                items = sorted(data["data"], key=lambda x: x["index"])
                return [it["embedding"] for it in items]
        except urllib.error.HTTPError as e:
            if e.code in [429, 503]:
                time.sleep(2.0 * (attempt + 1))
            else:
                body = e.read().decode("utf-8", errors="ignore")
                raise RuntimeError(f"Azure Embedding HTTP {e.code}: {body}")
        except Exception as e:
            if attempt == retries - 1:
                raise
            time.sleep(1.5)
    raise RuntimeError("Failed to embed batch after retries")


def main():
    if not AZURE_FOUNDRY_ENDPOINT or not AZURE_FOUNDRY_API_KEY:
        raise RuntimeError("Missing AZURE_FOUNDRY_ENDPOINT or AZURE_FOUNDRY_API_KEY in .env")
    if not COSMOS_ENDPOINT or not COSMOS_KEY:
        raise RuntimeError("Missing COSMOS_ENDPOINT or COSMOS_KEY in .env")

    chroma = chromadb.PersistentClient(path=VECTOR_DB_DIR)
    col = chroma.get_collection("emerson_product_catalog")
    data = col.get(include=["metadatas", "documents"])
    ids = data["ids"]
    docs = data["documents"]
    metas = data["metadatas"]
    total = len(ids)
    print(f"Loaded {total} chunks to re-embed with Microsoft Foundry ({EMBED_DEPLOYMENT})...")

    cache = {}
    if os.path.exists(CACHE_FILE):
        try:
            with open(CACHE_FILE, "r", encoding="utf-8") as f:
                cache = json.load(f)
            print(f"Loaded {len(cache)} cached Azure embeddings.")
        except Exception:
            cache = {}

    missing_indices = [i for i, rid in enumerate(ids) if sanitize_id(rid) not in cache]
    print(f"Chunks needing Azure embeddings: {len(missing_indices)}")

    batch_size = 32
    for start in range(0, len(missing_indices), batch_size):
        batch_idxs = missing_indices[start:start + batch_size]
        batch_texts = [docs[i] for i in batch_idxs]
        vecs = embed_batch_azure(batch_texts)
        for idx, vec in zip(batch_idxs, vecs):
            cid = sanitize_id(ids[idx])
            cache[cid] = vec
        done = min(start + batch_size, len(missing_indices))
        if done % 320 == 0 or done == len(missing_indices):
            print(f"Embedded {done}/{len(missing_indices)} chunks with Azure {EMBED_DEPLOYMENT}...")
            with open(CACHE_FILE + ".tmp", "w", encoding="utf-8") as f:
                json.dump(cache, f)
            os.replace(CACHE_FILE + ".tmp", CACHE_FILE)

    print("Connecting to Azure Cosmos DB to update vectors...")
    cosmos = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
    db = cosmos.create_database_if_not_exists(id=COSMOS_DATABASE)
    container = db.get_container_client(COSMOS_CONTAINER)

    # Check which items already carry embed_model == EMBED_DEPLOYMENT
    already_azure = set(
        row["id"]
        for row in container.query_items(
            query="SELECT c.id FROM c WHERE c.metadata.embed_model = @m",
            parameters=[{"name": "@m", "value": EMBED_DEPLOYMENT}],
            enable_cross_partition_query=True
        )
    )
    print(f"Items already updated with {EMBED_DEPLOYMENT} in Cosmos DB: {len(already_azure)}")

    items_to_upsert = []
    for raw_id, doc, meta in zip(ids, docs, metas):
        cid = sanitize_id(raw_id)
        if cid in already_azure:
            continue
        meta_dict = dict(meta or {})
        meta_dict["embed_model"] = EMBED_DEPLOYMENT
        suite = str(meta_dict.get("product_suite") or meta_dict.get("category") or "general").strip() or "general"
        items_to_upsert.append({
            "id": cid,
            "product_suite": suite,
            "text": doc,
            "metadata": meta_dict,
            "embedding": [float(x) for x in cache[cid]]
        })

    if not items_to_upsert:
        print("All 2025 Cosmos DB items already carry Azure text-embedding-3-large vectors!")
        return

    print(f"Upserting {len(items_to_upsert)} Azure-embedded chunks to Cosmos DB (8 workers, 429 auto-backoff)...")
    lock = threading.Lock()
    count = 0

    def upsert_one(item):
        nonlocal count
        for _ in range(15):
            try:
                container.upsert_item(item)
                with lock:
                    count += 1
                    if count % 250 == 0 or count == len(items_to_upsert):
                        print(f"Cosmos DB update progress: {count}/{len(items_to_upsert)}...")
                return
            except exceptions.CosmosHttpResponseError as e:
                if e.status_code == 429:
                    wait_s = max(float(e.headers.get("x-ms-retry-after-ms", 1000)) / 1000.0, 0.5)
                    time.sleep(wait_s)
                else:
                    raise
        raise RuntimeError(f"Failed upserting {item['id']}")

    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = [pool.submit(upsert_one, it) for it in items_to_upsert]
        for fut in as_completed(futs):
            fut.result()

    print(f"Completed! All {total} chunks in Cosmos DB now use Microsoft {EMBED_DEPLOYMENT} vectors.")


if __name__ == "__main__":
    main()
