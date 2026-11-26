import os
import sys
import re
import json
import ssl
import time
import urllib.request
import urllib.error
from dotenv import load_dotenv
from pypdf import PdfReader
import chromadb

load_dotenv()

# Multi-key setup
raw_keys = [
    os.getenv("GEMINI_API_KEY_1"),
    os.getenv("GEMINI_API_KEY_2"),
    os.getenv("GEMINI_API_KEY_3"),
    os.getenv("GEMINI_API_KEY")
]
API_KEYS = []
seen_keys = set()
for k in raw_keys:
    if k and k.strip() and k not in seen_keys:
        seen_keys.add(k.strip())
        API_KEYS.append(k.strip())

if not API_KEYS:
    print("Error: No GEMINI API keys found in .env!", flush=True)
    sys.exit(1)

print(f"Loaded {len(API_KEYS)} Gemini API keys into rotation pool.", flush=True)

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

BASE_DIR = os.path.abspath("emerson_products_knowledge_base")
VECTOR_DB_DIR = os.path.abspath("emerson_vector_db")
CACHE_FILE = os.path.abspath("embeddings_cache.json")

# Model definitions
PRIMARY_MODEL = "models/gemini-embedding-2"
FALLBACK_MODEL = "models/gemini-embedding-001"
active_model = PRIMARY_MODEL

# Track which keys have exhausted their daily quota for each model
# Key 3 already hit daily quota on gemini-embedding-2 earlier, so pre-register it
daily_exhausted = {
    PRIMARY_MODEL: {API_KEYS[2]} if len(API_KEYS) >= 3 else set(),
    FALLBACK_MODEL: set()
}

current_key_idx = 0

# Load existing cache
embedding_cache = {}
if os.path.exists(CACHE_FILE):
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            embedding_cache = json.load(f)
        print(f"Loaded {len(embedding_cache)} cached embeddings from {CACHE_FILE}", flush=True)
    except Exception as e:
        print(f"Cache load error: {e}", flush=True)

def save_cache_atomic():
    tmp_path = CACHE_FILE + ".tmp"
    try:
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(embedding_cache, f)
        if os.path.exists(CACHE_FILE):
            os.replace(tmp_path, CACHE_FILE)
        else:
            os.rename(tmp_path, CACHE_FILE)
    except Exception as e:
        print(f"Warning: Failed to save cache atomically: {e}", flush=True)

def call_batch_embed(model_name, key, texts):
    """Calls Google Gemini batchEmbedContents API with 60s timeout."""
    url = f"https://generativelanguage.googleapis.com/v1/{model_name}:batchEmbedContents?key={key}"
    payload = {
        "requests": [
            {
                "model": model_name,
                "content": {"parts": [{"text": t.strip()[:2048]}]}
            } for t in texts
        ]
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, context=CTX, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        embeddings = data.get("embeddings", [])
        return [e.get("values", []) for e in embeddings]

def get_next_available_key():
    global current_key_idx, active_model
    # Find next key that is not marked daily exhausted for active_model
    for _ in range(len(API_KEYS)):
        k = API_KEYS[current_key_idx]
        current_key_idx = (current_key_idx + 1) % len(API_KEYS)
        if k not in daily_exhausted[active_model]:
            return k
            
    # All keys are daily exhausted on active_model
    if active_model == PRIMARY_MODEL:
        print(f"\n[ALERT] All keys have hit daily quota on {PRIMARY_MODEL}!", flush=True)
        print(f"[FALLBACK] Switching active model to {FALLBACK_MODEL} as instructed...\n", flush=True)
        active_model = FALLBACK_MODEL
        for _ in range(len(API_KEYS)):
            k = API_KEYS[current_key_idx]
            current_key_idx = (current_key_idx + 1) % len(API_KEYS)
            if k not in daily_exhausted[active_model]:
                return k
                
    return API_KEYS[current_key_idx]

def embed_texts(texts_list, batch_size=20):
    global active_model
    results = [None] * len(texts_list)
    
    uncached_indices = []
    for idx, t in enumerate(texts_list):
        t_clean = t.strip()
        if t_clean in embedding_cache:
            results[idx] = embedding_cache[t_clean]
        else:
            uncached_indices.append(idx)
            
    if not uncached_indices:
        print("  All chunks already in cache!", flush=True)
        return results

    total_batches = (len(uncached_indices) - 1) // batch_size + 1
    print(f"  Embedding {len(uncached_indices)} new chunks across {total_batches} batches (batch_size={batch_size})...", flush=True)

    for b_num, b_start in enumerate(range(0, len(uncached_indices), batch_size), 1):
        b_indices = uncached_indices[b_start:b_start + batch_size]
        sub_texts = [texts_list[i] for i in b_indices]
        
        batch_success = False
        attempts = 0
        
        while not batch_success and attempts < 15:
            attempts += 1
            key = get_next_available_key()
            key_id = API_KEYS.index(key) + 1
            t_batch_start = time.time()
            try:
                vectors = call_batch_embed(active_model, key, sub_texts)
                if len(vectors) == len(sub_texts):
                    for idx_in_sub, vec in enumerate(vectors):
                        orig_idx = b_indices[idx_in_sub]
                        t_clean = texts_list[orig_idx].strip()
                        embedding_cache[t_clean] = vec
                        results[orig_idx] = vec
                    batch_success = True
                    b_dur = time.time() - t_batch_start
                    print(f"  Batch {b_num}/{total_batches} [{active_model.split('/')[-1]} | Key #{key_id}]: {len(vectors)} chunks embedded in {b_dur:.1f}s", flush=True)
                    time.sleep(1.5)
                else:
                    raise Exception(f"Batch response mismatch: got {len(vectors)}, expected {len(sub_texts)}")
            except urllib.error.HTTPError as e:
                err_body = e.read().decode("utf-8", errors="ignore")
                if e.code == 429:
                    if "exceeded your current quota" in err_body.lower() or "billing" in err_body.lower():
                        print(f"  [DAILY QUOTA HIT] Key #{key_id} exceeded daily quota on {active_model}.", flush=True)
                        daily_exhausted[active_model].add(key)
                        if len(daily_exhausted[PRIMARY_MODEL]) >= len(API_KEYS) and active_model == PRIMARY_MODEL:
                            print(f"\n[ALERT] All keys daily quota exhausted on {PRIMARY_MODEL}!", flush=True)
                            print(f"[FALLBACK] Switching active model to {FALLBACK_MODEL} as instructed...\n", flush=True)
                            active_model = FALLBACK_MODEL
                        time.sleep(1.0)
                    else:
                        print(f"  [RATE LIMIT] Key #{key_id} per-minute limit on {active_model}. Pausing 5s...", flush=True)
                        time.sleep(5.0)
                else:
                    print(f"  HTTP Error {e.code}: {err_body[:100]}. Pausing 3s...", flush=True)
                    time.sleep(3.0)
            except Exception as e:
                print(f"  Connection error: {e}. Retrying with next key in 2s...", flush=True)
                time.sleep(2.0)
                
        # Save cache atomically after each batch
        save_cache_atomic()
        
    save_cache_atomic()
    return results

def chunk_markdown_file(file_path, category):
    chunks = []
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
        
    lines = content.split("\n")
    title = lines[0].replace("#", "").strip() if lines else os.path.basename(file_path)
    
    sections = re.split(r'\n(?=##\s+)', content)
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        header_match = re.match(r'##\s+([^\n]+)', sec)
        section_title = header_match.group(1).strip() if header_match else "Overview"
        
        if len(sec) > 1500:
            paragraphs = sec.split("\n\n")
            curr = ""
            for p in paragraphs:
                if len(curr) + len(p) < 1200:
                    curr += "\n\n" + p
                else:
                    if curr.strip():
                        chunks.append({
                            "title": title,
                            "category": category,
                            "section": section_title,
                            "source_file": os.path.relpath(file_path, BASE_DIR),
                            "doc_type": "Product Specifications (Markdown)",
                            "text": f"Product: {title}\nCategory: {category}\nSection: {section_title}\n\n{curr.strip()}"
                        })
                    curr = p
            if curr.strip():
                chunks.append({
                    "title": title,
                    "category": category,
                    "section": section_title,
                    "source_file": os.path.relpath(file_path, BASE_DIR),
                    "doc_type": "Product Specifications (Markdown)",
                    "text": f"Product: {title}\nCategory: {category}\nSection: {section_title}\n\n{curr.strip()}"
                })
        else:
            chunks.append({
                "title": title,
                "category": category,
                "section": section_title,
                "source_file": os.path.relpath(file_path, BASE_DIR),
                "doc_type": "Product Specifications (Markdown)",
                "text": f"Product: {title}\nCategory: {category}\nSection: {section_title}\n\n{sec}"
            })
            
    return chunks

def chunk_pdf_file(file_path, category, max_pages=6):
    chunks = []
    title = os.path.basename(file_path).replace(".pdf", "").replace("-", " ").replace("_", " ").title()
    try:
        reader = PdfReader(file_path)
        num_pages = min(len(reader.pages), max_pages)
        for p_idx in range(num_pages):
            p_text = reader.pages[p_idx].extract_text()
            if not p_text or len(p_text.strip()) < 80:
                continue
            clean_text = re.sub(r'\s+', ' ', p_text).strip()
            
            if len(clean_text) > 1200:
                parts = [clean_text[i:i+1000] for i in range(0, len(clean_text), 850)]
                for part_idx, part in enumerate(parts):
                    chunks.append({
                        "title": title,
                        "category": category,
                        "section": f"Page {p_idx+1} Part {part_idx+1}",
                        "source_file": os.path.relpath(file_path, BASE_DIR),
                        "doc_type": "Official PDF Brochure / Data Sheet",
                        "text": f"Document: {title} (Brochure / Technical Data Sheet)\nCategory: {category}\nPage: {p_idx+1}\n\n{part}"
                    })
            else:
                chunks.append({
                    "title": title,
                    "category": category,
                    "section": f"Page {p_idx+1}",
                    "source_file": os.path.relpath(file_path, BASE_DIR),
                    "doc_type": "Official PDF Brochure / Data Sheet",
                    "text": f"Document: {title} (Brochure / Technical Data Sheet)\nCategory: {category}\nPage: {p_idx+1}\n\n{clean_text}"
                })
    except Exception:
        pass
    return chunks

print("\n==================================================", flush=True)
print("PHASE 1: Extracting and Chunking Product Documents", flush=True)
print("==================================================", flush=True)

all_chunks = []
categories = ["midstream_software_solutions", "energy_transportation_solutions"]

# 1. Chunk Markdown Specs
for cat in categories:
    details_dir = os.path.join(BASE_DIR, cat, "product_details")
    if os.path.isdir(details_dir):
        for f in os.listdir(details_dir):
            if f.endswith(".md"):
                fp = os.path.join(details_dir, f)
                all_chunks.extend(chunk_markdown_file(fp, cat))

print(f"Extracted {len(all_chunks)} chunks from Product Specifications (.md)", flush=True)

# 2. Chunk Top Brochure PDFs
pdf_chunks_count = 0
for cat in categories:
    brochures_dir = os.path.join(BASE_DIR, cat, "brochures_and_datasheets")
    if os.path.isdir(brochures_dir):
        pdf_files = [f for f in os.listdir(brochures_dir) if f.lower().endswith(".pdf")]
        for f in sorted(pdf_files)[:35]:
            fp = os.path.join(brochures_dir, f)
            p_chunks = chunk_pdf_file(fp, cat)
            all_chunks.extend(p_chunks)
            pdf_chunks_count += len(p_chunks)

print(f"Extracted {pdf_chunks_count} chunks from Brochure & Data Sheet PDFs", flush=True)
print(f"Total Combined Chunks to Embed: {len(all_chunks)}", flush=True)

print("\n==================================================", flush=True)
print(f"PHASE 2: Generating Embeddings (Primary: {PRIMARY_MODEL}, Fallback: {FALLBACK_MODEL})", flush=True)
print("==================================================", flush=True)

start_time = time.time()
all_texts = [c["text"] for c in all_chunks]
all_embeddings = embed_texts(all_texts, batch_size=20)

embedded_chunks = []
for idx, (chunk, vec) in enumerate(zip(all_chunks, all_embeddings), 1):
    if vec is not None and len(vec) == 3072:
        chunk["embedding"] = vec
        chunk["id"] = f"chunk_{idx}"
        embedded_chunks.append(chunk)

elapsed = time.time() - start_time
print(f"\nEmbedded {len(embedded_chunks)}/{len(all_chunks)} chunks successfully in {elapsed:.1f}s!", flush=True)
print(f"Active model: {active_model}", flush=True)

print("\n==================================================", flush=True)
print("PHASE 3: Building Persistent ChromaDB Vector Store", flush=True)
print("==================================================", flush=True)

os.makedirs(VECTOR_DB_DIR, exist_ok=True)
client = chromadb.PersistentClient(path=VECTOR_DB_DIR)

# Drop existing collection if rebuilding
try:
    client.delete_collection("emerson_product_catalog")
except Exception:
    pass

collection = client.create_collection(
    name="emerson_product_catalog",
    metadata={"hnsw:space": "cosine", "embedding_model": active_model, "dimension": 3072}
)

batch_size = 100
for i in range(0, len(embedded_chunks), batch_size):
    batch = embedded_chunks[i:i+batch_size]
    collection.add(
        ids=[b["id"] for b in batch],
        embeddings=[b["embedding"] for b in batch],
        documents=[b["text"] for b in batch],
        metadatas=[{
            "title": b["title"],
            "category": b["category"],
            "section": b["section"],
            "source_file": b["source_file"],
            "doc_type": b["doc_type"]
        } for b in batch]
    )
    print(f"  Indexed batch {i//batch_size + 1}/{(len(embedded_chunks) - 1)//batch_size + 1} ({len(batch)} chunks)", flush=True)

print(f"\nSuccessfully stored {collection.count()} vectors in ChromaDB at {VECTOR_DB_DIR}!", flush=True)

# Also save standalone index for fast local inspection
db_json_path = os.path.join(VECTOR_DB_DIR, "index_manifest.json")
with open(db_json_path, "w", encoding="utf-8") as f:
    json.dump([{k: v for k, v in c.items() if k != "embedding"} for c in embedded_chunks], f, indent=2)

print("Vector database build complete!", flush=True)
