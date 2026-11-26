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

DATA_DIR = os.path.abspath("data/emerson_midstream")
MARKDOWN_DIR = os.path.join(DATA_DIR, "markdown_pages")
PDFS_DIR = os.path.join(DATA_DIR, "downloaded_pdfs")
CHUNKS_JSONL = os.path.join(DATA_DIR, "chunks.jsonl")

VECTOR_DB_DIR = os.path.abspath("emerson_vector_db")
CACHE_FILE = os.path.abspath("embeddings_cache.json")
CATALOG_FILE = os.path.abspath("emerson_products_knowledge_base/catalog.json")

PRIMARY_MODEL = "models/gemini-embedding-2"
FALLBACK_MODEL = "models/gemini-embedding-001"
active_model = PRIMARY_MODEL

daily_exhausted = {
    PRIMARY_MODEL: {API_KEYS[2]} if len(API_KEYS) >= 3 else set(),
    FALLBACK_MODEL: set()
}
current_key_idx = 0

# Load Cache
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
        print(f"Warning: Failed to save cache: {e}", flush=True)

def call_batch_embed(model_name, key, texts):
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
    for _ in range(len(API_KEYS)):
        k = API_KEYS[current_key_idx]
        current_key_idx = (current_key_idx + 1) % len(API_KEYS)
        if k not in daily_exhausted[active_model]:
            return k
    if active_model == PRIMARY_MODEL:
        print(f"\n[ALERT] All keys hit daily quota on {PRIMARY_MODEL}! Falling back to {FALLBACK_MODEL}...", flush=True)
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
        print(f"  All {len(texts_list)} chunks already present in local cache!", flush=True)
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
            try:
                vectors = call_batch_embed(active_model, key, sub_texts)
                if len(vectors) == len(sub_texts):
                    for idx_in_sub, vec in enumerate(vectors):
                        orig_idx = b_indices[idx_in_sub]
                        t_clean = texts_list[orig_idx].strip()
                        embedding_cache[t_clean] = vec
                        results[orig_idx] = vec
                    batch_success = True
                    print(f"  ✓ Batch {b_num}/{total_batches} embedded successfully", flush=True)
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    print(f"  [429 Quota] Rotating key for batch {b_num}...", flush=True)
                    time.sleep(1)
                else:
                    print(f"  [HTTP {e.code}] Error on batch {b_num}, retrying...", flush=True)
                    time.sleep(1)
            except Exception as e:
                print(f"  [Error] {e} on batch {b_num}, retrying...", flush=True)
                time.sleep(1)
                
        if b_num % 5 == 0:
            save_cache_atomic()
            
    save_cache_atomic()
    return results

# ---------------------------------------------------------------------------
# PDF METADATA MAPPER
# ---------------------------------------------------------------------------
PDF_META_MAP = {
    "d352555x012-product-data-sheet.pdf": {
        "doc_id": "D352555X012",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "RTTM, Leak Detection & Rupture Detection",
        "title": "DeltaV PipelineManager Software for Analytical Leak Detection, Rupture & RTTM"
    },
    "D352416X012.pdf": {
        "doc_id": "D352416X012",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV TerminalManager",
        "sub_module": "Terminal Management Solutions",
        "title": "Emerson Terminal Management Solutions Brochure"
    },
    "d352891x012-product-data-sheet.pdf": {
        "doc_id": "D352891X012",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Optimization",
        "title": "DeltaV PipelineManager Software for Pipeline Optimization"
    },
    "d352896x012-product-data-sheet.pdf": {
        "doc_id": "D352896X012",
        "domain_tab": "batch-tracking",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Batch Tracking",
        "title": "DeltaV PipelineManager Software for Batch Tracking & Pig/Scraper Tracking"
    },
    "d352895x012-product-data-sheet.pdf": {
        "doc_id": "D352895X012",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineStudio",
        "sub_module": "Hydraulic Simulation",
        "title": "DeltaV PipelineStudio Engineering Hydraulic Simulator"
    },
    "D352558X012.pdf": {
        "doc_id": "D352558X012",
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Terminals",
        "title": "DeltaV SchedulingManager Software for Terminals"
    },
    "d352893x012-product-data-sheet.pdf": {
        "doc_id": "D352893X012",
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Liquids Pipelines",
        "title": "DeltaV SchedulingManager Software for Liquids Pipelines"
    },
    "d352900x012-product-data-sheet.pdf": {
        "doc_id": "D352900X012",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Terminals",
        "title": "DeltaV O2CManager Software for Liquids Terminals"
    },
    "d352902x012-product-data-sheet.pdf": {
        "doc_id": "D352902X012",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Pipelines",
        "title": "DeltaV O2CManager Software for Liquids Pipelines"
    },
    "d352892x012-product-data-sheet.pdf": {
        "doc_id": "D352892X012",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Gas Shippers & Merchants",
        "title": "DeltaV O2CManager Software for Gas Shippers & Merchants"
    },
    "d352894x012-o2cmanager-software.pdf": {
        "doc_id": "D352894X012",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Gas Transmission & Distribution",
        "title": "DeltaV O2CManager Software for Gas Transmission and Distribution"
    },
    "article-emerging-fluids-data-impacts-future-of-pipelines-world-pipelines-october-2024-en-11044884.pdf": {
        "doc_id": "ARTICLE-WORLD-PIPELINES-2024",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineStudio & PipelineManager",
        "sub_module": "Emerging Fluids, Hydrogen & CO2",
        "title": "Emerging Fluids Data Impacts the Future of Pipelines (World Pipelines 2024)"
    },
    "a-better-data-pipeline-for-h2-article-h2-tech-may-2024.pdf": {
        "doc_id": "ARTICLE-H2-TECH-2024",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Hydrogen (H2) Pipeline Infrastructure",
        "title": "A Better Data Pipeline Supports a Better H2 Pipeline (H2Tech 2024)"
    },
    "the-power-of-proactivity-article-leak-detection-world-pipelines-april-2024.pdf": {
        "doc_id": "ARTICLE-LEAK-DETECTION-2024",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Proactive Leak & Rupture Detection",
        "title": "The Power of Proactivity in Pipeline Leak Detection (World Pipelines 2024)"
    },
    "navigating-complex-lng-value-chain-article-hydrocarbon-processing-march-2024.pdf": {
        "doc_id": "ARTICLE-LNG-VALUE-CHAIN-2024",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "LNG Value Chain & Commercial Operations",
        "title": "Navigating the Complex LNG Value Chain (Hydrocarbon Processing 2024)"
    },
    "article-don-t-just-go-flow-tanks-terminals-september-2023-en-11357066.pdf": {
        "doc_id": "ARTICLE-TERMINALS-2023",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV TerminalManager",
        "sub_module": "Terminal Agility & Load Rack Visibility",
        "title": "Don't Just Go with the Flow: Terminal Agility (Tanks & Terminals 2023)"
    },
    "Process_Project_Optimization_Rendon.pdf": {
        "doc_id": "TECH-PAPER-OPTIMIZATION",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Pipeline Optimization & Power Reduction",
        "title": "Process & Pipeline Project Optimization (Emerson Automation)"
    }
}

PAGE_META_MAP = {
    "operations-management.md": {
        "doc_id": "WEB-OPS-MGMT",
        "domain_tab": "operations-management",
        "product_suite": "Operations Management Software",
        "sub_module": "Core Hub & Operational Insights",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management"
    },
    "pipelinemanager-software-for-rttm.md": {
        "doc_id": "WEB-PM-RTTM",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Real-Time Transient Modeling (RTTM)",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-rttm"
    },
    "pipelinemanager-software-for-analytical-leak-detection.md": {
        "doc_id": "WEB-PM-LEAK",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Analytical Leak Detection",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-analytical-leak-detection"
    },
    "pipelinemanager-software-for-rupture-detection.md": {
        "doc_id": "WEB-PM-RUPTURE",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Rupture Detection",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-rupture-detection"
    },
    "pipelinemanager-software-for-optimization.md": {
        "doc_id": "WEB-PM-OPTIM",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Pipeline Optimization",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-optimization"
    },
    "pipelinemanager-software-for-batch-tracking.md": {
        "doc_id": "WEB-PM-BATCH",
        "domain_tab": "batch-tracking",
        "product_suite": "DeltaV PipelineManager",
        "sub_module": "Batch & Scraper/Pig Tracking",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinemanager-software-for-batch-tracking"
    },
    "pipelinestudio-software.md": {
        "doc_id": "WEB-PIPELINESTUDIO",
        "domain_tab": "operations-management",
        "product_suite": "DeltaV PipelineStudio",
        "sub_module": "Hydraulic Simulation",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/operations-management/pipelinestudio-software"
    },
    "schedule-management.md": {
        "doc_id": "WEB-SCHED-MGMT",
        "domain_tab": "schedule-management",
        "product_suite": "DeltaV SchedulingManager",
        "sub_module": "Schedule Management Hub",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/schedule-management"
    },
    "order-to-cash-software.md": {
        "doc_id": "WEB-O2C-MGMT",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Order-to-Cash Hub",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software"
    },
    "o2cmanager-software-for-liquids-terminals.md": {
        "doc_id": "WEB-O2C-TERMINALS",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Terminals",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software/o2cmanager-software-for-liquids-terminals"
    },
    "o2cmanager-software-for-liquids-pipelines.md": {
        "doc_id": "WEB-O2C-PIPELINES",
        "domain_tab": "order-to-cash-software",
        "product_suite": "DeltaV O2CManager",
        "sub_module": "Liquids Pipelines",
        "url": "https://www.emerson.com/en/automation-systems/advanced-industry-software/oil-and-gas/software-for-energy-transportation-storage/order-to-cash-software/o2cmanager-software-for-liquids-pipelines"
    }
}

print("=" * 80)
print("STAGE 1: GENERATING COMPREHENSIVE SEMANTIC CHUNKS (ALL 4 DOMAINS)")
print("=" * 80)

all_chunks = []
chunk_seq = 1

# 1. Chunk Markdown Web Pages
for md_file, meta in PAGE_META_MAP.items():
    fp = os.path.join(MARKDOWN_DIR, md_file)
    if not os.path.exists(fp):
        continue
    with open(fp, "r", encoding="utf-8") as f:
        content = f.read()
        
    sections = re.split(r'\n(?=##?\s+)', content)
    for sec in sections:
        sec = sec.strip()
        if not sec:
            continue
        header_m = re.match(r'##?\s+([^\n]+)', sec)
        heading = header_m.group(1).strip() if header_m else "Overview"
        
        if len(sec) > 1300:
            paragraphs = sec.split("\n\n")
            curr = ""
            for p in paragraphs:
                if len(curr) + len(p) < 1100:
                    curr += "\n\n" + p
                else:
                    if curr.strip():
                        all_chunks.append({
                            "chunk_id": f"chunk_midstream_{chunk_seq:04d}",
                            "source_url": meta["url"],
                            "pdf_filename": None,
                            "doc_id": meta["doc_id"],
                            "domain_tab": meta["domain_tab"],
                            "product_suite": meta["product_suite"],
                            "sub_module": meta["sub_module"],
                            "section_heading": heading,
                            "source_file": f"midstream_software_solutions/product_details/{md_file}",
                            "doc_type": "Product Specification Sheet (Markdown)",
                            "text": f"Product Suite: {meta['product_suite']}\nSub-Module: {meta['sub_module']}\nSection: {heading}\nDomain: {meta['domain_tab']}\n\n{curr.strip()}"
                        })
                        chunk_seq += 1
                    curr = p
            if curr.strip():
                all_chunks.append({
                    "chunk_id": f"chunk_midstream_{chunk_seq:04d}",
                    "source_url": meta["url"],
                    "pdf_filename": None,
                    "doc_id": meta["doc_id"],
                    "domain_tab": meta["domain_tab"],
                    "product_suite": meta["product_suite"],
                    "sub_module": meta["sub_module"],
                    "section_heading": heading,
                    "source_file": f"midstream_software_solutions/product_details/{md_file}",
                    "doc_type": "Product Specification Sheet (Markdown)",
                    "text": f"Product Suite: {meta['product_suite']}\nSub-Module: {meta['sub_module']}\nSection: {heading}\nDomain: {meta['domain_tab']}\n\n{curr.strip()}"
                })
                chunk_seq += 1
        else:
            all_chunks.append({
                "chunk_id": f"chunk_midstream_{chunk_seq:04d}",
                "source_url": meta["url"],
                "pdf_filename": None,
                "doc_id": meta["doc_id"],
                "domain_tab": meta["domain_tab"],
                "product_suite": meta["product_suite"],
                "sub_module": meta["sub_module"],
                "section_heading": heading,
                "source_file": f"midstream_software_solutions/product_details/{md_file}",
                "doc_type": "Product Specification Sheet (Markdown)",
                "text": f"Product Suite: {meta['product_suite']}\nSub-Module: {meta['sub_module']}\nSection: {heading}\nDomain: {meta['domain_tab']}\n\n{sec}"
            })
            chunk_seq += 1

print(f"Extracted {len(all_chunks)} chunks from web pages.")

# 2. Chunk All 17 PDFs using Layout-Aware Parser
pdf_chunk_count = 0
for pdf_file, meta in PDF_META_MAP.items():
    fp = os.path.join(PDFS_DIR, pdf_file)
    if not os.path.exists(fp):
        continue
    try:
        reader = PdfReader(fp)
        for p_idx, page in enumerate(reader.pages):
            try:
                p_text = page.extract_text(extraction_mode="layout")
            except Exception:
                p_text = page.extract_text()
            if not p_text or len(p_text.strip()) < 40:
                continue
                
            clean_text = "\n".join([line.strip() for line in p_text.split("\n") if line.strip()])
            
            if len(clean_text) > 1300:
                parts = [clean_text[i:i+1000] for i in range(0, len(clean_text), 850)]
                for part_idx, part in enumerate(parts, 1):
                    all_chunks.append({
                        "chunk_id": f"chunk_midstream_{chunk_seq:04d}",
                        "source_url": f"https://www.emerson.com/is/content/emerson/en/systems-and-software/{pdf_file}",
                        "pdf_filename": pdf_file,
                        "doc_id": meta["doc_id"],
                        "domain_tab": meta["domain_tab"],
                        "product_suite": meta["product_suite"],
                        "sub_module": meta["sub_module"],
                        "section_heading": f"Page {p_idx+1} Part {part_idx}",
                        "source_file": f"midstream_software_solutions/brochures_and_datasheets/{pdf_file}",
                        "doc_type": "Official PDF Brochure / Data Sheet",
                        "text": f"Document: {meta['title']} (Doc ID: {meta['doc_id']})\nProduct Suite: {meta['product_suite']}\nModule: {meta['sub_module']}\nPage: {p_idx+1}\n\n{part}"
                    })
                    chunk_seq += 1
                    pdf_chunk_count += 1
            else:
                all_chunks.append({
                    "chunk_id": f"chunk_midstream_{chunk_seq:04d}",
                    "source_url": f"https://www.emerson.com/is/content/emerson/en/systems-and-software/{pdf_file}",
                    "pdf_filename": pdf_file,
                    "doc_id": meta["doc_id"],
                    "domain_tab": meta["domain_tab"],
                    "product_suite": meta["product_suite"],
                    "sub_module": meta["sub_module"],
                    "section_heading": f"Page {p_idx+1}",
                    "source_file": f"midstream_software_solutions/brochures_and_datasheets/{pdf_file}",
                    "doc_type": "Official PDF Brochure / Data Sheet",
                    "text": f"Document: {meta['title']} (Doc ID: {meta['doc_id']})\nProduct Suite: {meta['product_suite']}\nModule: {meta['sub_module']}\nPage: {p_idx+1}\n\n{clean_text}"
                })
                chunk_seq += 1
                pdf_chunk_count += 1
    except Exception as e:
        print(f"Error parsing PDF {pdf_file}: {e}")

print(f"Extracted {pdf_chunk_count} chunks from 17 downloaded PDFs.")
print(f"Total Combined Midstream Chunks to Index: {len(all_chunks)}")

# Save to chunks.jsonl
with open(CHUNKS_JSONL, "w", encoding="utf-8") as f:
    for c in all_chunks:
        f.write(json.dumps(c, ensure_ascii=False) + "\n")
print(f"Saved complete schema-compliant chunks to {CHUNKS_JSONL}")

# ---------------------------------------------------------------------------
# STAGE 2: GENERATING VECTOR EMBEDDINGS (3072-DIM)
# ---------------------------------------------------------------------------
print("\n" + "=" * 80)
print(f"STAGE 2: GENERATING VECTOR EMBEDDINGS ({PRIMARY_MODEL})")
print("=" * 80)

all_texts = [c["text"] for c in all_chunks]
t0 = time.time()
embeddings = embed_texts(all_texts, batch_size=20)
dur = time.time() - t0
valid_vectors = sum(1 for v in embeddings if v is not None and len(v) == 3072)
print(f"\nGenerated {valid_vectors}/{len(all_chunks)} 3072-dim embeddings in {dur:.1f}s!")

# ---------------------------------------------------------------------------
# STAGE 3: UPSERTING INTO CHROMADB
# ---------------------------------------------------------------------------
print("\n" + "=" * 80)
print("STAGE 3: UPSERTING CHUNKS INTO CHROMADB VECTOR STORE")
print("=" * 80)

client = chromadb.PersistentClient(path=VECTOR_DB_DIR)
collection = client.get_or_create_collection(
    name="emerson_product_catalog",
    metadata={"hnsw:space": "cosine", "embedding_model": active_model, "dimension": 3072}
)

initial_count = collection.count()
print(f"Current ChromaDB Chunk Count: {initial_count}")

# Add valid chunks in batches
batch_size = 100
for i in range(0, len(all_chunks), batch_size):
    batch = all_chunks[i:i+batch_size]
    sub_vecs = embeddings[i:i+batch_size]
    
    valid_batch = []
    valid_batch_vecs = []
    for c, v in zip(batch, sub_vecs):
        if v is not None and len(v) == 3072:
            valid_batch.append(c)
            valid_batch_vecs.append(v)
            
    if valid_batch:
        collection.upsert(
            ids=[b["chunk_id"] for b in valid_batch],
            embeddings=valid_batch_vecs,
            documents=[b["text"] for b in valid_batch],
            metadatas=[{
                "title": b.get("section_heading", b["product_suite"]),
                "category": "midstream_software_solutions",
                "section": b["section_heading"],
                "source_file": b["source_file"],
                "doc_type": b["doc_type"],
                "domain_tab": b["domain_tab"],
                "product_suite": b["product_suite"],
                "sub_module": b["sub_module"],
                "doc_id": b["doc_id"]
            } for b in valid_batch]
        )
        print(f"  Indexed batch {i//batch_size + 1}/{(len(all_chunks) - 1)//batch_size + 1} ({len(valid_batch)} chunks)", flush=True)

final_count = collection.count()
print(f"\nUpdated ChromaDB Chunk Count: {final_count} (+{final_count - initial_count} new chunks)")

# ---------------------------------------------------------------------------
# STAGE 4: UPDATE KNOWLEDGE BASE CATALOG.JSON
# ---------------------------------------------------------------------------
print("\n" + "=" * 80)
print("STAGE 4: UPDATING KNOWLEDGE BASE CATALOG.JSON")
print("=" * 80)

catalog = []
if os.path.exists(CATALOG_FILE):
    with open(CATALOG_FILE, "r", encoding="utf-8") as f:
        catalog = json.load(f)

existing_titles = {c.get("title") for c in catalog}
new_items_added = 0

# Add new markdown pages
for md_file, meta in PAGE_META_MAP.items():
    title = f"{meta['product_suite']} - {meta['sub_module']}"
    rel_path = f"midstream_software_solutions/product_details/{md_file}"
    if title not in existing_titles:
        catalog.append({
            "title": title,
            "category": "midstream_software_solutions",
            "type": "markdown",
            "path": rel_path,
            "url": meta["url"],
            "domain_tab": meta["domain_tab"],
            "doc_id": meta["doc_id"]
        })
        existing_titles.add(title)
        new_items_added += 1

# Add new PDF brochures
for pdf_file, meta in PDF_META_MAP.items():
    title = meta["title"]
    rel_path = f"midstream_software_solutions/brochures_and_datasheets/{pdf_file}"
    if title not in existing_titles:
        catalog.append({
            "title": title,
            "category": "midstream_software_solutions",
            "type": "pdf",
            "path": rel_path,
            "url": f"https://www.emerson.com/is/content/emerson/en/systems-and-software/{pdf_file}",
            "domain_tab": meta["domain_tab"],
            "doc_id": meta["doc_id"]
        })
        existing_titles.add(title)
        new_items_added += 1

with open(CATALOG_FILE, "w", encoding="utf-8") as f:
    json.dump(catalog, f, indent=2)

print(f"Catalog updated! Added {new_items_added} new official documents. Total items: {len(catalog)}")

# ---------------------------------------------------------------------------
# STAGE 5: FINAL VERIFICATION & DOMAIN TAB BREAKDOWN
# ---------------------------------------------------------------------------
print("\n" + "=" * 80)
print("EMERSON MIDSTREAM & ENERGY TRANSPORTATION INGESTION COMPLETE")
print("=" * 80)

domain_stats = {}
for c in all_chunks:
    d = c["domain_tab"]
    domain_stats.setdefault(d, {"chunks": 0, "suites": set(), "sub_modules": set(), "docs": set()})
    domain_stats[d]["chunks"] += 1
    domain_stats[d]["suites"].add(c["product_suite"])
    domain_stats[d]["sub_modules"].add(c["sub_module"])
    domain_stats[d]["docs"].add(c["doc_id"])

print(f"{'DOMAIN TAB':<28} | {'CHUNKS':<8} | {'PRODUCT SUITES':<32} | {'DOCUMENT IDS'}")
print("-" * 90)
for d, s in domain_stats.items():
    suites_str = ", ".join(list(s["suites"])[:2])
    doc_ids_str = ", ".join(list(s["docs"])[:4])
    print(f"{d:<28} | {s['chunks']:<8} | {suites_str:<32} | {doc_ids_str}")

print("\nAll tasks completed successfully!")

