import os
import sys
import json
import re
import ssl
import time
import argparse
import urllib.request
import urllib.error
from dotenv import load_dotenv
import chromadb

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Provider settings ("azure" or "gemini" / "cosmos" or "chroma")
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
EMBED_PROVIDER = os.getenv("EMBED_PROVIDER", "gemini").strip().lower()
VECTOR_STORE = os.getenv("VECTOR_STORE", "chroma").strip().lower()

# Microsoft Foundry (Azure AI Foundry) settings
AZURE_FOUNDRY_ENDPOINT = os.getenv("AZURE_FOUNDRY_ENDPOINT", "").strip()
AZURE_FOUNDRY_API_KEY = os.getenv("AZURE_FOUNDRY_API_KEY", "").strip()
AZURE_FOUNDRY_DEPLOYMENT = os.getenv("AZURE_FOUNDRY_DEPLOYMENT", "gpt-oss-120b").strip()
AZURE_FOUNDRY_EMBED_DEPLOYMENT = os.getenv("AZURE_FOUNDRY_EMBED_DEPLOYMENT", "text-embedding-3-large").strip()

# Azure Cosmos DB settings
COSMOS_ENDPOINT = os.getenv("COSMOS_ENDPOINT", "").strip()
COSMOS_KEY = os.getenv("COSMOS_KEY", "").strip()
COSMOS_DATABASE = os.getenv("COSMOS_DATABASE", "esigen_db").strip()
COSMOS_CONTAINER = os.getenv("COSMOS_CONTAINER", "emerson_chunks").strip()

# Multi-key Gemini setup (used for optional fallback)
raw_keys = [
    os.getenv("GEMINI_API_KEY_1"),
    os.getenv("GEMINI_API_KEY_2"),
    os.getenv("GEMINI_API_KEY_3"),
    os.getenv("GEMINI_API_KEY")
]
API_KEYS = []
seen = set()
for k in raw_keys:
    if k and k.strip() and k not in seen:
        seen.add(k.strip())
        API_KEYS.append(k.strip())

if not API_KEYS and (LLM_PROVIDER != "azure" or EMBED_PROVIDER != "azure"):
    print("Error: No GEMINI API keys found in .env!")
    sys.exit(1)

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

VECTOR_DB_DIR = os.path.abspath("emerson_vector_db")

# Models
PRIMARY_EMBED_MODEL = "models/gemini-embedding-2"
FALLBACK_EMBED_MODEL = "models/gemini-embedding-001"
active_embed_model = PRIMARY_EMBED_MODEL

PRIMARY_GEN_MODEL = "models/gemini-3-flash-preview"
FALLBACK_GEN_MODELS = [
    "models/gemini-3.8-flash",
    "models/gemini-flash-latest",
    "models/gemini-3.5-flash"
]

current_key_idx = 0

def get_current_key():
    return API_KEYS[current_key_idx]

def rotate_key():
    global current_key_idx
    current_key_idx = (current_key_idx + 1) % len(API_KEYS)
    return API_KEYS[current_key_idx]

def clean_llm_response(text):
    """Strip out any internal thinking / chain-of-thought monologue that might leak from the LLM."""
    if not text:
        return ""
    # Strip <thought>...</thought> tags if present
    text = re.sub(r'<thought>.*?</thought>', '', text, flags=re.DOTALL)
    
    lines = text.strip().splitlines()
    filtered_lines = []
    in_thinking_block = False
    
    for line in lines:
        stripped = line.strip()
        # Detect lines where the model talks to itself or evaluates docs out loud
        if re.match(r'^[\s\*\-]+(wait|i should check|let me check|let me analyze|thinking|thought|scratchpad)\b', stripped, re.IGNORECASE):
            in_thinking_block = True
            continue
        if in_thinking_block:
            if re.match(r'^[\s\*\-]+(doc\s*\d+|none of these|looking at|i need to|let me)\b', stripped, re.IGNORECASE) or any(k in stripped.lower() for k in ['doc ', 'mention', 'context', 'missed anything']):
                continue
            in_thinking_block = False
            
        filtered_lines.append(line)
        
    cleaned = "\n".join(filtered_lines).strip()
    cleaned = cleaned if cleaned else text.strip()
    # Strip any leaked internal chunk citation markers like [Evidence 1] or 【Evidence 4】
    cleaned = re.sub(r'\s*[【\[\(]\s*(?:Retrieved\s+)?(?:Evidence|Source)\s*\d+(?:\s*[,;\-–]\s*\d+)*\s*[】\]\)]', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'[ \t]+([.,;:!?])', r'\1', cleaned)
    return cleaned.strip()

def embed_query_azure(query_text, retries=2):
    if not AZURE_FOUNDRY_ENDPOINT or not AZURE_FOUNDRY_API_KEY:
        return None
    url = AZURE_FOUNDRY_ENDPOINT.rstrip("/") + "/embeddings"
    payload = {
        "model": AZURE_FOUNDRY_EMBED_DEPLOYMENT,
        "input": query_text.strip()[:8000]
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
            with urllib.request.urlopen(req, context=CTX, timeout=20) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                items = data.get("data", [])
                if items and items[0].get("embedding"):
                    return items[0]["embedding"]
        except urllib.error.HTTPError as e:
            print(f"[Azure Embed Warning] HTTP {e.code}: {e.reason}")
            if e.code in [429, 503]:
                time.sleep(1.5)
            else:
                break
        except Exception as e:
            print(f"[Azure Embed Warning] {e}")
            time.sleep(1.0)
    return None


def embed_query(query_text, retries=3):
    if EMBED_PROVIDER == "azure":
        az_vec = embed_query_azure(query_text)
        if az_vec:
            return az_vec
        if not API_KEYS:
            return None
        print("[Fallback] Azure embedding unavailable, falling back to Gemini...")

    global active_embed_model
    url_base = f"https://generativelanguage.googleapis.com/v1beta/{active_embed_model}:embedContent?key="
    payload = {
        "model": active_embed_model,
        "content": {"parts": [{"text": query_text.strip()[:2048]}]}
    }
    
    for attempt in range(retries * len(API_KEYS)):
        key = get_current_key()
        try:
            req = urllib.request.Request(
                url_base + key,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, context=CTX, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                vec = data.get("embedding", {}).get("values", [])
                if vec:
                    return vec
        except urllib.error.HTTPError as e:
            if e.code == 429:
                rotate_key()
                time.sleep(1)
            else:
                time.sleep(1)
        except Exception:
            rotate_key()
            time.sleep(1)
            
    return None

def _build_foundry_payload(prompt, stream=False, include_reasoning_effort=True):
    payload = {
        "model": AZURE_FOUNDRY_DEPLOYMENT,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are an authoritative Emerson Automation Solutions Senior Technical Specialist. "
                    "Follow all grounding and anti-hallucination constraints strictly and output only the final Markdown answer."
                )
            },
            {"role": "user", "content": prompt}
        ],
        "temperature": 0.05,
        "max_tokens": 4096,
        "stream": stream
    }
    if include_reasoning_effort:
        payload["reasoning_effort"] = "low"
    return payload


def generate_azure_foundry_response(prompt, retries=2):
    if not AZURE_FOUNDRY_ENDPOINT or not AZURE_FOUNDRY_API_KEY:
        return None

    url = AZURE_FOUNDRY_ENDPOINT.rstrip("/") + "/chat/completions"
    include_effort = True

    for attempt in range(retries):
        try:
            payload = _build_foundry_payload(prompt, stream=False, include_reasoning_effort=include_effort)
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
                choices = data.get("choices", [])
                if choices:
                    content = (choices[0].get("message") or {}).get("content", "")
                    cleaned = clean_llm_response(content)
                    if cleaned:
                        return cleaned
        except urllib.error.HTTPError as e:
            if e.code == 400 and include_effort:
                include_effort = False
                continue
            print(f"[Azure Foundry Warning] HTTP {e.code}: {e.reason}")
            if e.code in [429, 503]:
                time.sleep(1.5)
            else:
                break
        except Exception as e:
            print(f"[Azure Foundry Warning] {e}")
            time.sleep(1.0)

    return None


def stream_azure_foundry_response(prompt):
    """Yield content token deltas directly from Microsoft Foundry SSE stream."""
    if not AZURE_FOUNDRY_ENDPOINT or not AZURE_FOUNDRY_API_KEY:
        return

    url = AZURE_FOUNDRY_ENDPOINT.rstrip("/") + "/chat/completions"
    include_effort = True

    for _ in range(2):
        try:
            payload = _build_foundry_payload(prompt, stream=True, include_reasoning_effort=include_effort)
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "api-key": AZURE_FOUNDRY_API_KEY
                },
                method="POST"
            )
            with urllib.request.urlopen(req, context=CTX, timeout=90) as resp:
                in_thought = False
                bracket_buf = ""
                for raw_line in resp:
                    line = raw_line.decode("utf-8", errors="ignore").strip()
                    if not line or not line.startswith("data:"):
                        continue
                    data_str = line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except Exception:
                        continue
                    choices = chunk.get("choices") or []
                    if not choices:
                        continue
                    delta = (choices[0].get("delta") or {}).get("content")
                    if not delta:
                        continue
                    if "<thought>" in delta:
                        in_thought = True
                    if in_thought:
                        if "</thought>" in delta:
                            in_thought = False
                            delta = delta.split("</thought>", 1)[-1]
                        else:
                            continue
                    if not delta:
                        continue
                    bracket_buf += delta
                    # Hold trailing partial bracket markers so 【Evidence 1】 / [Evidence 2] never flashes during streaming
                    last_open = max(bracket_buf.rfind("["), bracket_buf.rfind("【"))
                    last_close = max(bracket_buf.rfind("]"), bracket_buf.rfind("】"))
                    if last_open > last_close and len(bracket_buf) - last_open <= 28:
                        continue
                    cleaned_out = re.sub(
                        r'\s*[【\[]\s*(?:Retrieved\s+)?(?:Evidence|Source)\s*\d+(?:\s*[,;\-–]\s*\d+)*\s*[】\]]',
                        '',
                        bracket_buf,
                        flags=re.IGNORECASE
                    )
                    bracket_buf = ""
                    if cleaned_out:
                        yield cleaned_out
                if bracket_buf:
                    cleaned_tail = re.sub(
                        r'\s*[【\[]\s*(?:Retrieved\s+)?(?:Evidence|Source)\s*\d+(?:\s*[,;\-–]\s*\d+)*\s*[】\]]',
                        '',
                        bracket_buf,
                        flags=re.IGNORECASE
                    )
                    if cleaned_tail:
                        yield cleaned_tail
                return
        except urllib.error.HTTPError as e:
            if e.code == 400 and include_effort:
                include_effort = False
                continue
            print(f"[Azure Stream Warning] HTTP {e.code}: {e.reason}")
            break
        except Exception as e:
            print(f"[Azure Stream Warning] {e}")
            break


def stream_llm_response(prompt):
    """Stream tokens from Azure Foundry when active, falling back cleanly to one-shot generation."""
    if LLM_PROVIDER == "azure":
        yielded = False
        for token in stream_azure_foundry_response(prompt):
            yielded = True
            yield token
        if yielded:
            return
    full_text = generate_llm_response(prompt)
    if full_text:
        yield full_text


def generate_llm_response(prompt, retries=3):
    if LLM_PROVIDER == "azure":
        azure_ans = generate_azure_foundry_response(prompt)
        if azure_ans:
            return azure_ans
        if not API_KEYS:
            return "Error: Unable to generate response from Microsoft Foundry endpoint."
        print("[Fallback] Microsoft Foundry unavailable, falling back to Gemini...")

    models_to_try = [PRIMARY_GEN_MODEL] + FALLBACK_GEN_MODELS
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 2048
        }
    }
    
    for gen_model in models_to_try:
        url_base = f"https://generativelanguage.googleapis.com/v1beta/{gen_model}:generateContent?key="
        for attempt in range(retries * len(API_KEYS)):
            key = get_current_key()
            try:
                req = urllib.request.Request(
                    url_base + key,
                    data=json.dumps(payload).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST"
                )
                with urllib.request.urlopen(req, context=CTX, timeout=30) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        if parts:
                            raw_answer = parts[0].get("text", "")
                            return clean_llm_response(raw_answer)
            except urllib.error.HTTPError as e:
                rotate_key()
                if e.code in [429, 503]:
                    time.sleep(1.2)
                elif e.code == 404:
                    break
                else:
                    time.sleep(0.5)
            except Exception:
                rotate_key()
                time.sleep(0.5)
                
    return "Error: Unable to generate response from Gemini API after trying candidate models."

class EmersonProductAgent:
    MIN_SIMILARITY_THRESHOLD = 0.58

    PRODUCT_KEYWORDS = {
        "midstream": ["midstream software", "midstream solutions", "midstream software solutions", "midstream", "pipeline software", "operations management"],
        "pipelinemanager": ["pipelinemanager", "pipeline manager", "pipelinemanager software", "leak detection", "rttm", "rupture detection"],
        "batch tracking": ["batch tracking", "batch-tracking", "pig tracking", "scraper tracking", "dra simulation", "drag-reducing agent", "scraper module", "hydraulic batch"],
        "pipelinestudio": ["pipelinestudio", "pipeline studio", "hydraulic simulator", "pipeline simulation"],
        "terminalmanager": ["terminalmanager", "terminal manager", "terminal management system", "load rack", "terminal automation"],
        "schedulingmanager": ["schedulingmanager", "scheduling manager", "pipeline scheduler", "batch scheduling", "schedule management"],
        "o2cmanager": ["o2cmanager", "o2c manager", "order to cash", "order-to-cash", "gas shippers", "gas merchants", "gas transmission"],
        "pipelineoptimizer": ["pipelineoptimizer", "pipeline optimizer", "power optimization", "compressor optimization"],
        "s600": ["floboss-s600", "floboss s600", "s600+", "s600", "floboss", "config600"],
        "fb3000": ["fb3000", "deltav fb3000", "deltav-fb3000", "fb3000 rtu", "fbxconnect", "fbxdesigner"],
        "openenterprise": ["openenterprise", "scada"],
        "controlwave": ["controlwave"],
        "dl8000": ["dl8000"],
        "roc800": ["roc800", "roc 800"],
        "biffi": ["biffi"],
        "bettis": ["bettis"],
        "gas chromatograph": ["gas-chromatograph", "chromatograph", "370xa", "700xa", "1500xa", "470xa"]
    }

    KNOWN_PRODUCTS = [
        ("DeltaV FB3000 RTU", ["fb3000", "fb 3000", "deltav fb3000", "deltav rtu", "remote terminal unit", "fbxconnect", "fbxdesigner", "fbx"]),
        ("FloBoss S600+", ["floboss", "s600", "s600+", "floboss s600", "floboss s600+", "config600"]),
        ("DeltaV PipelineManager Batch Tracking", ["batch tracking", "batch-tracking", "pig tracking", "scraper tracking", "scraper module", "dra simulation", "drag-reducing agent", "hydraulic batch tracking"]),
        ("DeltaV PipelineManager", ["pipelinemanager", "pipeline manager", "pipelinemanager software", "leak detection", "rttm", "rupture detection", "real-time transient model"]),
        ("PipelineStudio", ["pipelinestudio", "pipeline studio", "hydraulic simulation", "hydraulic simulator", "pipeline simulation", "transient simulation"]),
        ("DeltaV TerminalManager", ["terminalmanager", "terminal manager", "terminal management", "terminal automation", "load rack"]),
        ("SchedulingManager", ["schedulingmanager", "scheduling manager", "pipeline scheduler", "schedule management", "batch scheduling"]),
        ("DeltaV O2CManager", ["o2cmanager", "o2c manager", "o2c", "order to cash", "order-to-cash", "commercial logistics", "gas shippers", "gas merchants", "gas transmission"]),
        ("PipelineOptimizer", ["pipelineoptimizer", "pipeline optimizer", "power optimization", "compressor optimization"]),
        ("OpenEnterprise SCADA", ["openenterprise", "open enterprise", "scada", "openenterprise scada"]),
        ("Rosemount Gas Chromatograph", ["gas chromatograph", "rosemount", "rosemount gc", "370xa", "700xa", "1500xa", "470xa", "gas analysis", "chromatograph"]),
        ("ROC800 Remote Controller", ["roc800", "roc 800", "roc800 series"]),
        ("ControlWave RTU", ["controlwave", "controlwave rtu", "controlwave micro"]),
        ("DL8000 Preset Controller", ["dl8000", "dl 8000"]),
        ("Bettis / Biffi Actuators", ["bettis", "biffi", "actuator"]),
        ("Midstream Software Solutions", ["midstream software", "midstream solutions", "midstream software solutions", "midstream", "pipeline software", "operations management"])
    ]

    def __init__(self):
        self.llm_provider = LLM_PROVIDER
        self.vector_store = VECTOR_STORE
        self.chroma_client = None
        self.collection = None
        self.cosmos_container = None
        self.indexed_items = []

        if self.vector_store == "cosmos" and COSMOS_ENDPOINT and COSMOS_KEY:
            try:
                from azure.cosmos import CosmosClient
                cosmos_client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
                db = cosmos_client.get_database_client(COSMOS_DATABASE)
                self.cosmos_container = db.get_container_client(COSMOS_CONTAINER)
                print(f"[Agent Ready] Connected to Azure Cosmos DB ({COSMOS_DATABASE}.{COSMOS_CONTAINER}). Loading product index...")
                rows = list(self.cosmos_container.query_items(
                    query="SELECT c.id, c.text, c.metadata FROM c",
                    enable_cross_partition_query=True
                ))
                if rows:
                    for row in rows:
                        meta = row.get("metadata") or {}
                        self.indexed_items.append({
                            "id": row.get("id", ""),
                            "metadata": meta,
                            "text": row.get("text", ""),
                            "search_str": (meta.get("title", "") + " " + meta.get("source_file", "")).lower()
                        })
                    self.chunk_count = len(self.indexed_items)
                    print(f"Product index ready from Cosmos DB with {self.chunk_count} chunks.")
                    return
                print("[Cosmos DB Warning] Container returned 0 items. Falling back to local ChromaDB.")
                self.vector_store = "chroma"
                self.cosmos_container = None
            except Exception as e:
                print(f"[Cosmos DB Warning] Failed to initialize Cosmos DB ({e}). Falling back to local ChromaDB.")
                self.vector_store = "chroma"
                self.cosmos_container = None

        if not os.path.isdir(VECTOR_DB_DIR):
            raise RuntimeError(f"Vector DB directory not found at {VECTOR_DB_DIR}. Please run build_vector_db.py first!")
        
        self.chroma_client = chromadb.PersistentClient(path=VECTOR_DB_DIR)
        try:
            self.collection = self.chroma_client.get_collection("emerson_product_catalog")
        except Exception as e:
            raise RuntimeError(f"Collection 'emerson_product_catalog' not found: {e}")
            
        print(f"[Agent Ready] Connected to ChromaDB. Total indexed chunks: {self.collection.count()}")

        # Build in-memory fast product index
        print("Building in-memory product index...")
        all_data = self.collection.get(include=["metadatas", "documents"])
        for id_, meta, doc in zip(all_data["ids"], all_data["metadatas"], all_data["documents"]):
            self.indexed_items.append({
                "id": id_,
                "metadata": meta,
                "text": doc,
                "search_str": (meta.get("title", "") + " " + meta.get("source_file", "")).lower()
            })
        self.chunk_count = len(self.indexed_items)
        print(f"Product index ready with {self.chunk_count} chunks.")

    def get_chunk_count(self):
        return self.chunk_count

    def normalize_query(self, query):
        """Fix common typographical errors or misspellings in technical inquiries."""
        q = query.strip()
        # Normalizes "stream trap" / "stream traps" -> "steam trap"
        q = re.sub(r'\bstream\s*traps?\b', 'steam trap', q, flags=re.IGNORECASE)
        q = re.sub(r'\bstream\s*solutions?\b', 'steam solutions', q, flags=re.IGNORECASE)
        q = re.sub(r'\bflowboss\b', 'FloBoss', q, flags=re.IGNORECASE)
        return q

    @classmethod
    def resolve_canonical_doc_title(cls, meta):
        doc_id = (meta.get("doc_id") or "").lower().strip()
        source_file = (meta.get("source_file") or "").replace("\\", "/").strip()
        base_file = os.path.basename(source_file).lower()
        raw_title = (meta.get("title") or "").strip()
        product_suite = (meta.get("product_suite") or "").strip()

        # Canonical name dictionary (verified directly against document text)
        names = {
            "d351555x012": "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)",
            "d352895x012": "DeltaV™ PipelineStudio™ Hydraulic Simulation Data Sheet (D352895X012)",
            "pipelinestudio-brochure": "DeltaV™ PipelineStudio™ Simulation Overview Brochure",
            "case-study-pgn-pipelinestudio-simulation": "PipelineStudio™ Hydraulic Simulation Case Study (PGN)",
            "release-notice-pipelinestudio": "DeltaV™ PipelineStudio™ Release Notice",
            "using-pipelinestudio-to-simulate-pigging": "PipelineStudio™ Pigging Simulation Case Study",
            "d352555x012": "DeltaV™ PipelineManager™ Leak Detection & RTTM Data Sheet (D352555X012)",
            "d352896x012": "DeltaV™ PipelineManager™ Batch Tracking Data Sheet (D352896X012)",
            "d352891x012": "DeltaV™ PipelineManager™ Optimization Data Sheet (D352891X012)",
            "d352892x012": "DeltaV™ O2CManager™ Software for Gas Shippers & Merchants Data Sheet (D352892X012)",
            "d352893x012": "DeltaV™ SchedulingManager™ Software for Liquids Pipelines Data Sheet (D352893X012)",
            "d352890x012": "DeltaV™ O2CManager™ Software Suite Data Sheet (D352890X012)",
            "d352558x012": "DeltaV™ SchedulingManager™ Software for Terminals Data Sheet (D352558X012)",
            "d352552x012": "LeakSentinel™ Analytical Leak Detection Data Sheet (D352552X012)",
            "brochure_rupturesentinel-d352512x012": "RuptureSentinel™ Rupture Detection Brochure (D352512X012)",
            "pipelinemanager-brochure": "DeltaV™ PipelineManager™ Software Suite Brochure",
            "best-practices-in-leak-and-theft-detection": "PipelineManager™ Best Practices in Leak & Theft Detection",
            "pipelinemanager-best-practices": "PipelineManager™ Best Practices in Leak & Theft Detection",
            "d352416x012": "DeltaV™ TerminalManager™ Automation Solutions Data Sheet (D352416X012)",
            "terminalmanager-brochure": "DeltaV™ TerminalManager™ Automation Solutions Brochure",
            "vopak-emerson": "Vopak & Emerson: Terminal Automation & Inventory Visibility Case Study",
            "d352900x012": "DeltaV™ O2CManager™ Software for Liquids Terminals Data Sheet (D352900X012)",
            "d352902x012": "DeltaV™ O2CManager™ Software for Liquids Pipelines Data Sheet (D352902X012)",
            "d352894x012": "DeltaV™ O2CManager™ Gas Transmission & Distribution Data Sheet (D352894X012)",
            "d351550x012": "GasStream™ Pipeline Simulation Data Sheet (D351550X012)",
            "pipelineoptimizer-brochure": "DeltaV™ PipelineOptimizer™ Software Brochure",
            "pipelinedashboard-brochure": "DeltaV™ PipelineDashboard™ Operations Brochure",
            "pipelinetransporter-brochure": "DeltaV™ PipelineTransporter™ Logistics Brochure",
            "process_project_optimization_rendon": "Emerson Technical Paper: Pipeline Hydraulic Design & Optimization",
            "d301862x012": "DeltaV™ FB3000 Remote Terminal Unit (RTU) Data Sheet (D301862X012)",
            "d301861x012": "DeltaV™ FBxDesigner™ Programming Software Data Sheet (D301861X012)",
            "d301735x012": "DeltaV™ FBxConnect™ Configuration Software Data Sheet (D301735X012)",
            "d301952x012": "DeltaV™ FB3000E Remote Terminal Unit Data Sheet (D301952X012)",
            "d301915x012": "Energy Transportation Solutions Field Support Brochure (D301915X012)",
            "cybersecurity-and-emersons-scada-solutions": "Emerson SCADA Cybersecurity Architecture in Oil & Gas",
            "brochure-movicon-next-scada": "Movicon.NExT™ SCADA Platform Solutions Brochure",
            "doc-rosemount-00821-0200-2828": "Rosemount™ Gas Chromatograph Reference Manual",
            "proven-results-transportadora-de-gas-internacional": "TGI Case Study: Fiscal Gas Measurement & Digital Twin Optimization",
            "the-power-of-proactivity-article-leak-detection": "World Pipelines: The Power of Proactivity in Leak Detection",
            "navigating-complex-lng-value-chain": "Hydrocarbon Processing: Navigating the Complex LNG Value Chain",
            "a-better-data-pipeline-for-h2": "H2 Tech: A Better Data Pipeline for Hydrogen Logistics",
            "article-emerging-fluids-data-impacts": "World Pipelines: Emerging Fluids & Pipeline Digitalization",
            "article-don-t-just-go-flow-tanks-terminals": "Tanks & Terminals: Terminal Automation & Inventory Positioning"
        }

        # 1. Match by doc_id
        for key, canonical in names.items():
            if key in doc_id:
                return canonical

        # 2. Match by base_file
        for key, canonical in names.items():
            if key in base_file:
                return canonical

        # 3. Handle bad titles ('Page X Part Y', error pages, or generic)
        if re.match(r'^page\s*\d+', raw_title.lower()) or "can't find that page" in raw_title.lower() or not raw_title or "part" in raw_title.lower():
            if product_suite:
                sub = meta.get("sub_module") or ""
                sub_part = f" - {sub}" if sub and sub.lower() not in product_suite.lower() else ""
                return f"{product_suite}{sub_part} Data Sheet"
            clean_name = os.path.splitext(base_file)[0].replace("-", " ").replace("_", " ").title()
            return f"Emerson {clean_name} Documentation"

        # 4. Clean up any raw numbering
        clean = re.sub(r'^\d+\.\s*', '', raw_title).split('[')[0].strip()
        if clean.lower().startswith("d351555x012"):
            return "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)"
        return clean

    @classmethod
    def extract_product_from_text(cls, text):
        if not text:
            return None
        t = text.lower()
        for prod_name, kw_list in cls.KNOWN_PRODUCTS:
            if any(kw in t for kw in kw_list):
                return prod_name
        return None

    def detect_active_product(self, prior_history):
        """Extract the active Emerson product or subject from the most recent conversation turns (Turn N-1 first)."""
        if not prior_history:
            return None
        
        # Traverse in strict reverse chronological order: inspect most recent turn first
        for msg in reversed(prior_history):
            # Check explicit metadata tag if present
            prod_tag = msg.get("product") or msg.get("active_product")
            if prod_tag:
                return prod_tag
            
            # Check message text for any recognized Emerson product or midstream suite
            content = msg.get("content") or ""
            prod = self.extract_product_from_text(content)
            if prod:
                return prod
                
        return None

    def is_followup_query(self, query):
        """Detect if the query is a conversational follow-up (elaboration or relative feature inquiry)."""
        q = query.strip().lower()
        
        # If the user explicitly named a product in their current query, it is an explicit product inquiry, NOT a pronoun follow-up
        if self.extract_product_from_text(q):
            return False, "explicit_product"
            
        elaboration_phrases = [
            "tell me more", "more info", "more details", "elaborate", "what else",
            "continue", "can you expand", "give me more", "tell me all", "explain further",
            "more specifications", "deeper details", "expand on this"
        ]
        if any(p in q for p in elaboration_phrases) or q in ["more", "tell more"]:
            return True, "elaboration"
            
        pronoun_words = [
            "it", "its", "this", "these", "that", "the software", "the system",
            "the unit", "the controller", "the tool", "the device", "the platform"
        ]
        has_pronoun = any(re.search(r'\b' + re.escape(p) + r'\b', q) for p in pronoun_words)
        
        feature_prefixes = [
            "what about", "how about", "what are the", "what is the", "tell me about the",
            "does it support", "can it", "is it", "what protocols", "what power",
            "how much power", "what communication", "what is accuracy", "accuracy",
            "communications", "protocols", "power", "i/o", "certifications", "dimensions",
            "temperature", "installation", "mounting", "management", "architecture", "capabilities"
        ]
        if has_pronoun or any(q.startswith(p) for p in feature_prefixes) or len(q.split()) <= 4:
            return True, "feature"
            
        return False, "standalone"

    def retrieve_context(self, search_query, top_k=8, active_product=None):
        q_vec = embed_query(search_query)
        
        # 1. Semantic search via configured vector store (Azure Cosmos DB or local ChromaDB)
        retrieved_semantic = []
        top_n = max(int(top_k * 3), 24)
        if q_vec:
            if self.vector_store == "cosmos" and self.cosmos_container is not None:
                try:
                    cosmos_query = (
                        f"SELECT TOP {top_n} c.id, c.text, c.metadata, "
                        "VectorDistance(c.embedding, @vec) AS similarity "
                        "FROM c ORDER BY VectorDistance(c.embedding, @vec)"
                    )
                    rows = list(self.cosmos_container.query_items(
                        query=cosmos_query,
                        parameters=[{"name": "@vec", "value": [float(x) for x in q_vec]}],
                        enable_cross_partition_query=True
                    ))
                    for row in rows:
                        m = row.get("metadata") or {}
                        src_file = (m.get("source_file", "") or "").lower()
                        cat = (m.get("category", "") or "").lower()
                        if "energy_solutions" in src_file or "energy_solutions" in cat:
                            continue
                        sim_val = row.get("similarity")
                        retrieved_semantic.append({
                            "id": row.get("id"),
                            "text": row.get("text", ""),
                            "metadata": m,
                            "similarity": round(float(sim_val), 4) if sim_val is not None else 1.0
                        })
                except Exception as e:
                    print(f"[Cosmos DB Search Warning] {e}")
            elif self.collection is not None:
                results = self.collection.query(
                    query_embeddings=[q_vec],
                    n_results=top_n,
                    include=["documents", "metadatas", "distances"]
                )
                if results and "documents" in results and results["documents"]:
                    docs = results["documents"][0]
                    metas = results["metadatas"][0]
                    dists = results["distances"][0] if "distances" in results else [0.0] * len(docs)
                    for d, m, dist in zip(docs, metas, dists):
                        src_file = (m.get("source_file", "") or "").lower()
                        cat = (m.get("category", "") or "").lower()
                        if "energy_solutions" in src_file or "energy_solutions" in cat:
                            continue
                        retrieved_semantic.append({
                            "text": d,
                            "metadata": m,
                            "similarity": round(1.0 - dist, 4) if dist is not None else 1.0
                        })

        # 2. Targeted Exact-Product Matching with Query-Keyword Re-ranking
        stopwords = {"what", "which", "does", "with", "that", "this", "from", "the", "and", "for", "are", "how", "can", "use", "used", "about", "into", "more", "tell", "emerson", "deltav", "software"}
        q_terms = {t for t in re.findall(r"[a-z0-9+]+", search_query.lower()) if len(t) > 2 and t not in stopwords}
        query_text = (search_query + " " + (active_product or "")).lower()

        active_patterns = []
        matched_target_chunks = []
        for p_label, patterns in self.PRODUCT_KEYWORDS.items():
            if any(pat in query_text for pat in patterns):
                active_patterns.extend(patterns)
                for item in self.indexed_items:
                    src_file = (item["metadata"].get("source_file", "") or "").lower()
                    cat = (item["metadata"].get("category", "") or "").lower()
                    if "energy_solutions" in src_file or "energy_solutions" in cat:
                        continue
                    if any(pat in item["search_str"] or pat in item["text"][:350].lower() for pat in patterns):
                        text_low = item["text"].lower()
                        overlap = sum(1 for t in q_terms if t in text_low)
                        is_spec = "spec" in item["metadata"].get("doc_type", "").lower() or ".md" in item["search_str"]
                        rank_score = overlap + (1.5 if is_spec else 0.0)
                        matched_target_chunks.append((rank_score, {
                            "id": item["id"],
                            "text": item["text"],
                            "metadata": item["metadata"],
                            "similarity": round(min(0.98, 0.72 + overlap * 0.04), 4)
                        }))

        matched_target_chunks.sort(key=lambda pair: pair[0], reverse=True)
        ranked_targets = [pair[1] for pair in matched_target_chunks]

        # 3. Hybrid Ranking: Prioritize on-product semantic hits + top query-ranked target specs, then general semantic hits
        seen_ids = set()
        final_retrieved = []

        def _item_key(it):
            return it.get("id") or it.get("metadata", {}).get("chunk_id") or it["text"][:100]

        if active_patterns:
            on_product_semantic = []
            off_product_semantic = []
            for item in retrieved_semantic:
                hay = (item["metadata"].get("title", "") + " " + item["metadata"].get("source_file", "") + " " + item["text"][:350]).lower()
                if any(pat in hay for pat in active_patterns):
                    on_product_semantic.append(item)
                else:
                    off_product_semantic.append(item)

            # Take up to half from on-product semantic, fill remaining slots with query-ranked exact product specs
            for item in on_product_semantic[:max(top_k // 2, 4)]:
                cid = _item_key(item)
                if cid not in seen_ids:
                    seen_ids.add(cid)
                    final_retrieved.append(item)

            for item in ranked_targets:
                if len(final_retrieved) >= top_k:
                    break
                cid = _item_key(item)
                if cid not in seen_ids:
                    seen_ids.add(cid)
                    final_retrieved.append(item)

            for item in on_product_semantic + off_product_semantic:
                if len(final_retrieved) >= top_k:
                    break
                cid = _item_key(item)
                if cid not in seen_ids:
                    seen_ids.add(cid)
                    final_retrieved.append(item)
        else:
            for item in retrieved_semantic:
                cid = _item_key(item)
                if cid not in seen_ids:
                    seen_ids.add(cid)
                    final_retrieved.append(item)

        return final_retrieved[:top_k]

    def prepare_query_prompt(self, query, history=None, top_k=8):
        history = history or []
        user_query = self.normalize_query(query)
        print(f"\nProcessing inquiry: '{user_query}'...")
        
        # Ensure prior_history strictly contains turns prior to the current query
        prior_history = list(history)
        if prior_history and prior_history[-1].get("role") == "user" and prior_history[-1].get("content", "").strip().lower() == user_query.lower():
            prior_history = prior_history[:-1]

        # 1. Analyze Context & Follow-up Intent
        explicit_product = self.extract_product_from_text(user_query)
        is_followup, followup_type = self.is_followup_query(user_query)

        if explicit_product:
            active_product = explicit_product
            retrieval_query = user_query
            print(f"  [Explicit Topic in Current Query] Active Product: '{active_product}' -> Search: '{retrieval_query}'")
        elif is_followup:
            active_product = self.detect_active_product(prior_history)
            if active_product:
                if followup_type == "elaboration":
                    retrieval_query = f"{active_product} technical specifications architecture capabilities overview"
                else:
                    clean_q = re.sub(r'\b(it|its|this|these|that|the system|the software|the unit|the controller)\b', active_product, user_query, flags=re.IGNORECASE)
                    retrieval_query = f"{active_product} {clean_q}"
                print(f"  [Contextual Follow-up from Prior Turn] Active Product: '{active_product}' -> Search: '{retrieval_query}'")
            else:
                retrieval_query = user_query
                print(f"  [Follow-up Query (no prior product)] Search: '{retrieval_query}'")
        else:
            active_product = self.detect_active_product(prior_history)
            retrieval_query = user_query
            print(f"  [Standalone Query] Search: '{retrieval_query}'")

        # 2. Retrieve Context from active vector store with Hybrid Boost
        context_items = self.retrieve_context(retrieval_query, top_k=top_k, active_product=active_product)
        
        # 3. Guardrail: Out-of-Scope / Zero-Match Filter
        top_sim = context_items[0]["similarity"] if context_items else 0.0
        effective_threshold = 0.42 if EMBED_PROVIDER == "azure" else self.MIN_SIMILARITY_THRESHOLD
        is_in_scope = (
            (active_product is not None and len(context_items) > 0)
            or (top_sim >= effective_threshold)
        )
        
        if not is_in_scope:
            out_of_context_msg = (
                "⚠️ **Guardrail Notice: Out of Scope / Unverified Query**\n\n"
                "I am a dedicated **Emerson Automation Solutions Product AI Specialist** focusing strictly on:\n"
                "1. **Operations Management & PipelineManager Suite** (DeltaV PipelineManager RTTM, Leak & Rupture Detection, PipelineStudio, TerminalManager)\n"
                "2. **Batch Tracking & Fluid Dynamics** (Hydraulic Batch Tracking, Commercial Batch Tracking, Scraper/Pig Tracking, DRA Simulation)\n"
                "3. **Schedule Management** (DeltaV SchedulingManager for Terminals & Liquids Pipelines)\n"
                "4. **Order-to-Cash (O2C)** (DeltaV O2CManager for Liquids Terminals, Pipelines, Gas Shippers & Merchants, Gas Transmission)\n"
                "5. **Energy Transportation & Measurement** (DeltaV FB3000 RTU, FloBoss S600+, OpenEnterprise SCADA, Rosemount Gas Chromatographs)\n\n"
                "Your inquiry does not match any verified product documentation within these focused domains in the Emerson knowledge base. "
                "To prevent hallucinations, I do not answer general knowledge, unrelated topics, or out-of-context questions. "
                "Please submit a query regarding Emerson midstream software or energy transportation products and capabilities."
            )
            return None, {
                "answer": out_of_context_msg,
                "sources": [],
                "source_details": [],
                "active_product": None,
                "confidence": 0.0,
                "domain": None,
                "is_guardrail": True,
                "context_text": ""
            }

        # 4. Format Retrieved Documentation (Full chunks for LLM, deduplicated citations for UI)
        context_str = ""
        unique_sources = []
        unique_source_details = []
        seen_titles = set()
        seen_files = set()

        for i, item in enumerate(context_items, 1):
            meta = item["metadata"]
            title = self.resolve_canonical_doc_title(meta)
            source_file = meta.get("source_file", "unknown").strip()
            doc_type = meta.get("doc_type", "Document")
            category = meta.get("category", "General")
            sim = item.get("similarity", 0.0)
            source_url = meta.get("source_url") or meta.get("url")
            raw_doc_id = (meta.get("doc_id") or "").strip().upper()
            if not raw_doc_id:
                m_id = re.search(r'\b(D\d{6}X\d{3})\b', title + " " + source_file, re.IGNORECASE)
                if m_id:
                    raw_doc_id = m_id.group(1).upper()
            
            clean_path = source_file.replace("\\", "/")
            page_num = meta.get("page")
            if not page_num:
                m_page = re.search(r'\bPage:\s*(\d+)\b', item["text"][:400], re.IGNORECASE)
                if m_page:
                    page_num = int(m_page.group(1))
            else:
                try:
                    page_num = int(page_num)
                except Exception:
                    page_num = None

            if source_url and str(source_url).startswith("http"):
                url = source_url
            elif source_file and source_file != "unknown":
                url = f"/knowledge_base/{clean_path}"
                if page_num and clean_path.lower().endswith(".pdf"):
                    url = f"{url}#page={page_num}"
            else:
                url = "#"
            
            doc_tag = f"Doc ID: {raw_doc_id}, " if raw_doc_id else ""
            page_tag = f"Page: {page_num}, " if page_num else ""
            context_str += f"\n--- SOURCE DOCUMENT: {title} ({doc_tag}{page_tag}Category: {category}, Type: {doc_type}) ---\n"
            context_str += item["text"] + "\n"

            title_key = re.sub(r'[^a-z0-9]', '', title.lower())
            file_key = clean_path.lower() if clean_path and clean_path != "unknown" else ""

            if title_key and title_key in seen_titles:
                continue
            if file_key and file_key in seen_files:
                continue

            if title_key:
                seen_titles.add(title_key)
            if file_key:
                seen_files.add(file_key)

            doc_idx = len(unique_sources) + 1
            
            clean_snippet = re.sub(r'^(Product:.*?Section:[^\n]*\n?|#+\s*[^\n]*\n?)+', '', item["text"], flags=re.MULTILINE).strip()
            clean_snippet = re.sub(r'^(Product:|Category:|Section:|\*\*Keyword \/ Category:\*\*|\*\*Source URL:\*\*)[^\n]*\n?', '', clean_snippet, flags=re.MULTILINE).strip()
            if not clean_snippet:
                clean_snippet = item["text"].strip()
            if len(clean_snippet) > 220:
                clean_snippet = clean_snippet[:220].strip() + "..."
            
            unique_sources.append(f"{doc_idx}. {title} [{doc_type}] (Match: {sim*100:.1f}%) - {source_file}")
            unique_source_details.append({
                "index": doc_idx,
                "title": title,
                "doc_type": doc_type,
                "category": category,
                "similarity": round(sim * 100, 1),
                "source_file": source_file,
                "doc_id": raw_doc_id,
                "page": page_num,
                "product_suite": meta.get("product_suite", ""),
                "url": url,
                "snippet": clean_snippet
            })

        detected_prod = active_product or (context_items[0]["metadata"].get("title") if context_items else "Emerson Product")
        domain = "Midstream Software Solutions" if any(k in str(detected_prod).lower() or k in str(context_items[0]["metadata"].get("source_file", "")).lower() for k in ["pipeline", "midstream", "schedule", "optimizer", "terminal", "o2c", "batch tracking"]) else "Energy Transportation Solutions"

        history_str = ""
        if prior_history:
            history_str = "\nCONVERSATION HISTORY:\n"
            for turn in prior_history[-4:]:
                role = turn.get("role", "user").capitalize()
                content = turn.get("content", "").strip()
                if len(content) > 500:
                    content = content[:500] + "..."
                history_str += f"{role}: {content}\n"

        prompt = f"""You are an authoritative, certified Emerson Automation Solutions Senior Technical Specialist and Product Advisor.
You possess deep technical expertise strictly in Emerson's two focused operational domains:
- Midstream Software Solutions (DeltaV PipelineManager, PipelineStudio, SchedulingManager, PipelineOptimizer, GasStream)
- Energy Transportation Solutions (DeltaV FB3000 RTU, FloBoss S600/S600+, ROC800 Series, OpenEnterprise SCADA, ControlWave, DL8000, FBxEdge, Rosemount Gas Chromatographs)

If an inquiry asks about out-of-scope domains (such as power generation or industrial steam/boilers), politely inform the user that this assistant is strictly focused on Midstream Software and Energy Transportation Solutions.

================================================================================
CRITICAL OPERATIONAL GUARDRAILS & ANTI-HALLUCINATION RULES:
================================================================================
1. STRICT ZERO-HALLUCINATION POLICY:
   - Answer using ONLY the verified facts, tables, protocols, and specifications explicitly written in the RETRIEVED EMERSON DOCUMENTS below.
   - Verify EVERY protocol name, standard, capability, or architecture claim (e.g., OPC, BSAP, redundant server failover, timestamps, tariff calculation) directly against the retrieved text before including it. If a detail does not appear in the retrieved text, do NOT include or extrapolate it.
   - If a specific parameter requested by the user is not explicitly contained in the provided documentation, explicitly state: "The official Emerson documentation in the knowledge base does not specify [detail]." Do NOT fill in blanks from general knowledge.

2. STRICT DOMAIN BOUNDARY:
   - Do NOT answer general knowledge, coding questions, entertainment, cooking recipes, weather, non-Emerson products, or out-of-context queries.

3. INLINE CITATION ANCHORS & FORMATTING:
   - Output ONLY the final customer-facing response.
   - NEVER output internal thoughts, scratchpad, reasoning notes, or phrases like "*Wait*, I should check...", "Let me check...", or "Step 1:".
   - Strictly prohibit any chain-of-thought, reasoning steps, or meta-commentary in the output. Go straight into the verified answer.
   - NEVER write `[Evidence 1]`, `【Evidence 2】`, `[Source 1]`, `(Evidence 1)`, or any numbered evidence/chunk markers in your answer.
   - Only when a source document explicitly lists an official Emerson part-number Doc ID (e.g., `D301862X012`, `D351555X012`), you may cite it inline in square brackets like `[D301862X012]` or `[D301862X012 p.3]` if a page number is shown. Otherwise, state facts cleanly without bracketed chunk citations.

4. INTELLIGENT INTENT INTERPRETATION:
   Analyze the user's specific intent and conversation history:
   
   A. IF USER ASKS ABOUT A SPECIFIC FEATURE OR PARAMETER (e.g. steam trap management, communications, accuracy, power, leak detection algorithms, I/O count, mounting):
      - Directly and specifically answer that exact inquiry first.
      - Provide the precise facts, equipment models, functions, or technical specs from the documentation.
      - DO NOT dump the entire generic 6-bullet overview template! Focus strictly on the requested feature.
      
   B. IF USER ASKS "TELL ME MORE", "MORE DETAILS", OR AN ELABORATION REQUEST:
      - Active Product / Topic: {detected_prod or active_product or 'Current Emerson Product'}.
      - Review what was already discussed in the ongoing conversation.
      - Provide NEW, deeper technical details for {detected_prod or active_product or 'the discussed topic'} not covered yet.
      - If all available technical details in the knowledge base have already been covered, inform the user:
        "That covers the primary technical specifications, architecture, and diagnostics documented in the official Emerson knowledge base for {detected_prod or active_product or 'this product'}. Would you like to explore related products, software utilities, or application deployment requirements?"
      - NEVER repeat the exact same overview bullet points.
      
   C. IF USER ASKS FOR AN OVERVIEW OR GENERAL PRODUCT INQUIRY (e.g., "Tell me about FloBoss S600+", or category click):
      - Start with a clean lead-in line:
        "Here's a quick overview of [Product / System Name]:"
      - Provide a concise, bulleted summary (4-6 bullets maximum) highlighting Purpose, Core Components, Capabilities, and Compliance.
      
   D. CLOSING FOLLOW-UP QUESTION:
      - Always conclude with a short, polite follow-up prompt tailored to the subject.

{history_str}
================================================================================
CURRENT USER INQUIRY:
"{user_query}"
================================================================================

RETRIEVED OFFICIAL EMERSON TECHNICAL DOCUMENTATION:
{context_str}

================================================================================
RESPONSE:
"""
        return prompt, {
            "sources": unique_sources,
            "source_details": unique_source_details,
            "active_product": detected_prod,
            "confidence": round(top_sim * 100, 1),
            "domain": domain,
            "is_guardrail": False,
            "context_text": context_str
        }

    def answer_query_detailed(self, query, history=None, top_k=8):
        prompt, meta = self.prepare_query_prompt(query, history=history, top_k=top_k)
        if prompt is None:
            return meta
        print(f"Synthesizing intelligent response with {self.llm_provider.upper()} LLM under strict Emerson guardrails...")
        response_text = generate_llm_response(prompt)
        return {
            "answer": response_text,
            "sources": meta["sources"],
            "source_details": meta["source_details"],
            "active_product": meta["active_product"],
            "confidence": meta["confidence"],
            "domain": meta["domain"],
            "is_guardrail": False,
            "context_text": meta["context_text"]
        }

    def answer_query_stream(self, query, history=None, top_k=8):
        """Yield SSE-ready metadata, token deltas, and completion payload."""
        prompt, meta = self.prepare_query_prompt(query, history=history, top_k=top_k)
        if prompt is None:
            yield {"type": "meta", **{k: v for k, v in meta.items() if k != "context_text"}}
            yield {"type": "token", "delta": meta["answer"]}
            yield {"type": "done", "answer": meta["answer"]}
            return

        yield {
            "type": "meta",
            "sources": meta["sources"],
            "source_details": meta["source_details"],
            "active_product": meta["active_product"],
            "confidence": meta["confidence"],
            "domain": meta["domain"],
            "is_guardrail": False
        }
        print(f"Streaming response with {self.llm_provider.upper()} LLM...")
        chunks = []
        for delta in stream_llm_response(prompt):
            chunks.append(delta)
            yield {"type": "token", "delta": delta}
        full_answer = clean_llm_response("".join(chunks))
        yield {"type": "done", "answer": full_answer}

    def answer_query(self, query, history=None, top_k=6):
        res = self.answer_query_detailed(query, history=history, top_k=top_k)
        return res["answer"], res["sources"]

def main():
    parser = argparse.ArgumentParser(description="Emerson Automation Solutions Product Q&A Agent")
    parser.add_argument("--query", "-q", type=str, help="Single query to ask the agent")
    parser.add_argument("--top_k", "-k", type=int, default=5, help="Number of retrieved context chunks")
    args = parser.parse_args()

    try:
        agent = EmersonProductAgent()
    except Exception as e:
        print(f"Initialization Error: {e}")
        sys.exit(1)

    if args.query:
        answer, sources = agent.answer_query(args.query, top_k=args.top_k)
        print("\n" + "="*80)
        print("EMERSON PRODUCT SPECIALIST RESPONSE")
        print("="*80 + "\n")
        print(answer)
        print("\n" + "-"*80)
        print("RETRIEVED SOURCE CITATIONS:")
        for s in sources:
            print("  " + s)
        print("="*80 + "\n")
    else:
        print("\n" + "="*80)
        print("EMERSON AUTOMATION SOLUTIONS - PRODUCT KNOWLEDGE AGENT")
        print("Specializing in: Midstream Software, Energy Solutions & Energy Transportation")
        print("Type 'exit' or 'quit' to terminate session.")
        print("="*80 + "\n")
        
        session_history = []
        while True:
            try:
                user_q = input("\nEnter your product query > ").strip()
                if not user_q:
                    continue
                if user_q.lower() in ["exit", "quit", "q"]:
                    print("Exiting Emerson Agent. Goodbye!")
                    break
                    
                answer, sources = agent.answer_query(user_q, history=session_history, top_k=args.top_k)
                print("\n" + "="*80)
                print(answer)
                print("\n" + "-"*80)
                print("RETRIEVED SOURCE CITATIONS:")
                for s in sources:
                    print("  " + s)
                print("="*80)
                
                session_history.append({"role": "user", "content": user_q})
                session_history.append({"role": "assistant", "content": answer})
            except KeyboardInterrupt:
                print("\nSession interrupted. Goodbye!")
                break
            except Exception as e:
                print(f"Error handling query: {e}")

if __name__ == "__main__":
    main()
