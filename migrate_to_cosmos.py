import os
import re
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
import chromadb
from azure.cosmos import CosmosClient, PartitionKey, exceptions

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

VECTOR_DB_DIR = os.path.abspath("emerson_vector_db")
COSMOS_ENDPOINT = os.getenv("COSMOS_ENDPOINT")
COSMOS_KEY = os.getenv("COSMOS_KEY")
COSMOS_DATABASE = os.getenv("COSMOS_DATABASE", "esigen_db")
COSMOS_CONTAINER = os.getenv("COSMOS_CONTAINER", "emerson_chunks")


def sanitize_id(raw_id: str) -> str:
    return re.sub(r"[/\\?#\s]+", "_", str(raw_id)).strip("_")[:250]


def main():
    if not COSMOS_ENDPOINT or not COSMOS_KEY:
        raise RuntimeError("Missing COSMOS_ENDPOINT or COSMOS_KEY in .env")

    print("Reading vectors and documents from local ChromaDB...")
    chroma = chromadb.PersistentClient(path=VECTOR_DB_DIR)
    col = chroma.get_collection("emerson_product_catalog")
    total = col.count()
    print(f"Found {total} chunks in ChromaDB.")

    data = col.get(include=["metadatas", "documents", "embeddings"])
    ids = data["ids"]
    docs = data["documents"]
    metas = data["metadatas"]
    embs = data["embeddings"]
    dim = len(embs[0]) if len(embs) > 0 else 3072
    print(f"Embedding dimension detected: {dim}")

    print(f"Connecting to Azure Cosmos DB ({COSMOS_DATABASE}.{COSMOS_CONTAINER})...")
    client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
    db = client.create_database_if_not_exists(id=COSMOS_DATABASE)
    container = db.create_container_if_not_exists(
        id=COSMOS_CONTAINER,
        partition_key=PartitionKey(path="/product_suite"),
        vector_embedding_policy={
            "vectorEmbeddings": [{
                "path": "/embedding",
                "dataType": "float32",
                "dimensions": dim,
                "distanceFunction": "cosine"
            }]
        },
        indexing_policy={
            "indexingMode": "consistent",
            "automatic": True,
            "includedPaths": [{"path": "/*"}],
            "excludedPaths": [{"path": '/"_etag"/?'}, {"path": "/embedding/*"}],
            "vectorIndexes": [{"path": "/embedding", "type": "diskANN"}]
        },
        offer_throughput=400
    )

    # Fetch existing IDs so migration is fast and resumable
    existing_ids = set(
        item["id"]
        for item in container.query_items(
            query="SELECT c.id FROM c",
            enable_cross_partition_query=True
        )
    )
    print(f"Existing items already in Cosmos DB: {len(existing_ids)}")

    to_upload = []
    for raw_id, doc, meta, emb in zip(ids, docs, metas, embs):
        clean_id = sanitize_id(raw_id)
        if clean_id in existing_ids:
            continue
        meta_dict = dict(meta or {})
        suite = str(meta_dict.get("product_suite") or meta_dict.get("category") or "general").strip() or "general"
        to_upload.append({
            "id": clean_id,
            "product_suite": suite,
            "text": doc,
            "metadata": meta_dict,
            "embedding": [float(x) for x in emb]
        })

    if not to_upload:
        print("All chunks already migrated to Cosmos DB.")
        return

    print(f"Uploading {len(to_upload)} remaining chunks concurrently (8 workers, 429 auto-backoff)...")
    lock = threading.Lock()
    done_count = 0

    def upload_one(item):
        nonlocal done_count
        for attempt in range(12):
            try:
                container.upsert_item(item)
                with lock:
                    done_count += 1
                    if done_count % 200 == 0 or done_count == len(to_upload):
                        print(f"Progress: {done_count}/{len(to_upload)} remaining uploaded...")
                return True
            except exceptions.CosmosHttpResponseError as e:
                if e.status_code == 429:
                    wait_s = max(float(e.headers.get("x-ms-retry-after-ms", 1000)) / 1000.0, 0.5)
                    time.sleep(wait_s)
                else:
                    raise
        raise RuntimeError(f"Failed to upsert {item['id']} after retries")

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = [pool.submit(upload_one, it) for it in to_upload]
        for fut in as_completed(futures):
            fut.result()

    final_count = list(container.query_items(
        query="SELECT VALUE COUNT(1) FROM c",
        enable_cross_partition_query=True
    ))[0]
    print(f"\nMigration complete! Total chunks in Cosmos DB '{COSMOS_CONTAINER}': {final_count}")


if __name__ == "__main__":
    main()
