# Emerson EsiGen — Complete Technical Guide & Mentor Reference

**System Name**: EsiGen (*Emerson Solutions and Systems Intelligent Generation*)  
**Organization**: Emerson Automation Solutions  
**Focus Domains**: Midstream Software Solutions & Energy Transportation Solutions  
**Active Cloud Stack**: Microsoft Foundry (`gpt-oss-120b`, `text-embedding-3-large`) + Azure Cosmos DB (`DiskANN` Vector Search + Cloud Sessions/Feedback)  
**Local Fallback Stack**: ChromaDB + Google Gemini Multi-Key Pool  
**Date**: December 2026

---

## Table of Contents

1. [Settings and Environment Configuration](#1-settings-and-environment-configuration)
2. [Installation Process](#2-installation-process)
3. [Process Flow Drawings](#3-process-flow-drawings)
4. [Project Folder Structure](#4-project-folder-structure)
5. [Explanation of Every File in the Project](#5-explanation-of-every-file-in-the-project)
6. [End-to-End Pipeline: Extraction to Chunking, Embedding, and Vectorization](#6-end-to-end-pipeline-extraction-to-chunking-embedding-and-vectorization)
7. [Models Used](#7-models-used)
8. [Initial Gemini 3-Key Ecosystem, Multiple API Use Cases, and Evolution to Azure](#8-initial-gemini-3-key-ecosystem-multiple-api-use-cases-and-evolution-to-azure)
9. [Verified Testing and RAG Evaluation Results](#9-verified-testing-and-rag-evaluation-results)

---

## 1. Settings and Environment Configuration

All runtime settings are controlled via a local `.env` file (excluded from Git via `.gitignore`) and loaded at startup by `python-dotenv` in [`agent.py`](agent.py) and [`server.py`](server.py).

### 1.1 Environment Variables (`.env`)

| Variable | Default / Example | Purpose |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `azure` (or `gemini`) | Selects primary LLM backend (`gpt-oss-120b` on Microsoft Foundry vs. Gemini). |
| `EMBED_PROVIDER` | `azure` (or `gemini`) | Selects embedding model for query vectorization (`text-embedding-3-large` vs. Gemini). |
| `VECTOR_STORE` | `cosmos` (or `chroma`) | Selects vector database (`Azure Cosmos DB` vs. local `ChromaDB`). |
| `AZURE_FOUNDRY_ENDPOINT` | `https://<resource>.services.ai.azure.com/openai/v1` | Microsoft Foundry OpenAI-compatible v1 base URL. |
| `AZURE_FOUNDRY_API_KEY` | `<secret>` | API key passed in `api-key` HTTP header to Microsoft Foundry. |
| `AZURE_FOUNDRY_DEPLOYMENT` | `gpt-oss-120b` | Chat/reasoning deployment name in Microsoft Foundry. |
| `AZURE_FOUNDRY_EMBED_DEPLOYMENT` | `text-embedding-3-large` | 3072-dimensional embedding deployment in Microsoft Foundry. |
| `COSMOS_ENDPOINT` | `https://<account>.documents.azure.com:443/` | Azure Cosmos DB for NoSQL account URI. |
| `COSMOS_KEY` | `<secret>` | Azure Cosmos DB primary master key. |
| `COSMOS_DATABASE` | `esigen_db` | Cosmos DB database name. |
| `COSMOS_CONTAINER` | `emerson_chunks` | Cosmos DB vector container name (2,025 chunks, 3072-dim `diskANN`). |
| `ESIGEN_AUTH_SECRET` | `<random-hex-secret>` | Persistent HMAC-SHA256 signing key for user login bearer tokens across restarts. |
| `ADMIN_EMAILS` | `admin@emerson.com` | Comma-separated list of authorized administrator emails allowed to access `/admin` and `/api/admin/analytics`. |
| `GEMINI_API_KEY` | `<secret>` | Primary Google Gemini API key (fallback or local-only mode). |
| `GEMINI_API_KEY_1..3` | `<secret>` | Additional Gemini keys for automatic round-robin rotation on `HTTP 429`. |

### 1.2 Core Agent & Free-Tier Settings
- **Similarity Guardrail Threshold**: `0.42` when `EMBED_PROVIDER=azure` (`text-embedding-3-large`), `0.58` when `EMBED_PROVIDER=gemini`.
- **Retrieval Top-K**: `top_k = 8` chunks returned to the LLM prompt (`top_n = max(top_k * 3, 24)` candidate scan).
- **LLM Inference Parameters**: `temperature = 0.05`, `max_tokens = 4096`, `reasoning_effort = "low"` (automatically omitted if a non-reasoning model returns `HTTP 400`).
- **Azure Cosmos DB Free-Tier Allocation**:
  - `emerson_chunks` container: `400 RU/s` manual throughput.
  - `esigen_activity` container (`user`, `visit`, `session`, and `feedback` partitions): `400 RU/s` manual throughput.
  - Total: `800 RU/s` (safely inside the `1,000 RU/s` / `25 GB` Lifetime Free Tier cap = `$0/month`).

---

## 2. Installation Process

### 2.1 Prerequisites
- **Python**: `3.10` to `3.14` (verified on Python `3.14`).
- **Git**: Installed and available on PATH.
- **Cloud Credentials** (choose either):
  - **Microsoft Azure Stack**: A Microsoft Foundry resource with `gpt-oss-120b` and `text-embedding-3-large` deployed + an Azure Cosmos DB for NoSQL account with Vector Search enabled (`EnableNoSQLVectorSearch`), OR
  - **Local-Only Mode**: A free Google Gemini API key from Google AI Studio (`LLM_PROVIDER=gemini`, `EMBED_PROVIDER=gemini`, `VECTOR_STORE=chroma`).

### 2.2 Step-by-Step Setup

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/saivardhankundala2005-sys/EsiGen.git
   cd EsiGen
   ```

2. **Create and Activate a Virtual Environment**:
   ```powershell
   # Windows PowerShell
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure `.env`**:
   ```bash
   cp .env.example .env
   ```
   Fill in your Microsoft Foundry, Cosmos DB, and/or Gemini API keys in `.env`.

5. **Database Setup (Only Required for First-Time Cloud Migration)**:
   - Local `emerson_vector_db/` (ChromaDB) is already pre-indexed with 2,025 chunks.
   - To populate Azure Cosmos DB from ChromaDB and re-embed with Microsoft `text-embedding-3-large`:
     ```bash
     python migrate_to_cosmos.py
     python reembed_azure_cosmos.py
     ```

6. **Run the Application**:
   - **Windows One-Click**: Double-click `Start_Emerson_Agent.bat`.
   - **Command Line**:
     ```bash
     python -m uvicorn server:app --host 127.0.0.1 --port 8000
     ```
   - Open `http://127.0.0.1:8000` in your browser.

7. **Verify Installation**:
   ```bash
   python test_suite.py
   ```

---

## 3. Process Flow Drawings

### 3.1 Data Extraction, Chunking, Embedding, and Vectorization Flow

```mermaid
flowchart TD
    A["Official Emerson Sources<br/>(Web Hubs + 17+ Technical PDFs)"] --> B["Extraction Layer<br/>(pypdf.PdfReader + BeautifulSoup4)"]
    B --> C["Text Cleansing<br/>(Strip headers, footers, page noise)"]
    C --> D["Semantic & Sliding-Window Chunking<br/>(2,025 Chunks + Metadata Tagging)"]
    D --> E{"Embedding Engine"}
    E -->|"Azure Production"| F["Microsoft Foundry<br/>text-embedding-3-large (Batch=32, 3072-dim)"]
    E -->|"Local Fallback"| G["Gemini Embedding 2 / 001<br/>(Multi-Key Pool, 3072-dim)"]
    F --> H["Azure Cache<br/>(azure_embeddings_cache.json)"]
    G --> I["Local Cache<br/>(embeddings_cache.json)"]
    H --> J["Azure Cosmos DB<br/>(esigen_db.emerson_chunks<br/>DiskANN Cosine Index, 400 RU/s)"]
    I --> K["Local ChromaDB<br/>(emerson_vector_db/<br/>HNSW Cosine Index)"]
```

### 3.2 Runtime Query, Retrieval, Guardrail, and Streaming Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Engineer
    participant UI as Browser UI (app.js)
    participant API as FastAPI Server (server.py)
    participant Agent as Agent Brain (agent.py)
    participant DB as Cosmos DB / ChromaDB
    participant LLM as Microsoft Foundry (gpt-oss-120b)

    User->>UI: Submits query
    UI->>API: POST /api/chat/stream { query, history, top_k: 8 }
    API->>Agent: answer_query_stream()
    Agent->>Agent: normalize_query() + detect_active_product() (Turn N-1 first)
    Agent->>LLM: Embed query via text-embedding-3-large (3072-dim)
    LLM-->>Agent: Query vector q
    Agent->>DB: VectorDistance(c.embedding, @vec) TOP 24
    DB-->>Agent: Top semantic chunks + metadata
    Agent->>Agent: Product-filtered hybrid boost + similarity gate (>= 0.42)
    alt Out of Scope / Unverified
        Agent-->>API: Emit Guardrail Notice
        API-->>UI: SSE meta + token + done
    else Verified Emerson Domain
        Agent->>Agent: resolve_canonical_doc_title() & build grounded prompt
        Agent-->>API: Emit SSE meta (sources, active_product, domain)
        UI->>UI: Update Brochures & Docs panel (keep image if same topic)
        Agent->>LLM: POST /chat/completions (stream=True, temperature=0.05)
        loop Token Stream
            LLM-->>Agent: Delta tokens
            Agent->>Agent: Scrub <thought> and [Evidence N] markers
            Agent-->>API: Emit SSE token delta
            API-->>UI: Render Markdown + clickable [D...X...] pills live
        end
        UI->>API: POST /api/sessions (Sync session to Cosmos DB)
    end
```

### 3.3 Multi-API Resilience and Fallback Flow

```mermaid
flowchart LR
    Q["Incoming Request"] --> P{"Active Provider (.env)"}
    P -->|"azure (Default)"| AZ["Microsoft Foundry<br/>gpt-oss-120b / text-embedding-3-large"]
    AZ -->|"Success"| OUT["Return Verified Response"]
    AZ -->|"Unavailable / Error"| CHK{"Gemini Keys Available?"}
    CHK -->|"Yes"| GM["Gemini Multi-Key Pool<br/>(KEY_1 -> KEY_2 -> KEY_3)"]
    P -->|"gemini"| GM
    GM -->|"HTTP 429 / 503"| ROT["rotate_key() + Backoff"]
    ROT --> GM
    GM -->|"Success"| OUT
```

---

## 4. Project Folder Structure

```text
EsiGen/
|-- .env                                      # Local API keys & provider switches (Git-ignored)
|-- .env.example                              # Template for environment variables
|-- .gitignore                                # Excludes .env, caches, __pycache__, and binary PDFs
|-- requirements.txt                          # Pinned Python dependencies
|-- Start_Emerson_Agent.bat                   # Windows one-click server launcher
|
|-- agent.py                                  # Core RAG brain, dual-provider LLM/embeddings, hybrid search, guardrails
|-- server.py                                 # FastAPI web server, SSE streaming, Cosmos DB session/feedback store
|-- test_suite.py                             # 6-case automated integration verification suite
|-- evaluate_rag.py                           # 30-question LLM-as-a-Judge RAG evaluation runner
|
|-- build_vector_db.py                        # Full ingestion, chunking, and local ChromaDB builder
|-- ingest_pipeline.py                        # Standalone document extraction & chunking pipeline
|-- embed_and_index_pipeline.py               # Standalone batch embedding & ChromaDB indexing script
|-- migrate_to_cosmos.py                      # Migrates 2,025 chunks & vectors from ChromaDB to Cosmos DB
|-- reembed_azure_cosmos.py                   # Re-embeds 2,025 chunks with Foundry text-embedding-3-large
|
|-- emerson_vector_db/                        # Persistent local ChromaDB SQLite + HNSW index
|-- emerson_products_knowledge_base/          # Curated product specs (.md), catalog.json, and brochures
|-- data/                                     # Raw/extracted intermediate markdown and chunks.jsonl
|
|-- static/                                   # Zero-build frontend web application
|   |-- index.html                            # 3-panel Copilot workstation HTML layout
|   |-- style.css                             # Emerson corporate design stylesheet
|   |-- app.js                                # SSE reader, clickable citations, topic-grouped scroller, cloud sync
|   +-- images/                               # Emerson logos and product hardware/software schematics
|
|-- EVALUATION_REPORT.md                      # 30-question RAG quality benchmark results (90.0% pass rate)
|-- foundry_eval_dataset.jsonl                # Exported evaluation dataset for Microsoft Foundry Evaluate
|-- README.md                                 # Repository overview & developer quickstart
|-- ESIGEN_COMPLETE_TECHNICAL_GUIDE.md        # Master consolidated technical reference (this document)
|-- INTERNSHIP_PROJECT_REPORT.md              # Formal internship executive report
|-- FULL_PROJECT_ARCHITECTURE.md              # Detailed multi-layer system architecture & diagrams
|-- AZURE_ENTERPRISE_ARCHITECTURE.md          # Microsoft Azure enterprise stack mapping & roadmap
+-- BUILD_AND_AZURE_GUIDE.md                  # Step-by-step build & Azure enterprise deployment guide
```

---

## 5. Explanation of Every File in the Project

### 5.1 Core Application Files
- **`agent.py`**: The core RAG orchestrator (`EmersonProductAgent`). Handles query normalization, reverse-chronological multi-turn memory, product keyword detection, dual embedding (`embed_query_azure` / Gemini `embed_query`), dual vector search (Cosmos DB `VectorDistance()` / ChromaDB), product-filtered hybrid re-ranking, canonical document title resolution (`D301*`/`D352*`), out-of-scope similarity gating, strict zero-hallucination prompting, SSE streaming (`stream_azure_foundry_response`), and output scrubbing (`clean_llm_response`).
- **`server.py`**: FastAPI ASGI application exposing `/api/health`, `/api/chat`, `/api/chat/stream` (SSE), `/api/auth/signup`, `/api/auth/login`, `/api/auth/me`, `/api/featured-products`, `/api/sessions` (GET/POST/DELETE), `/api/feedback` (POST/summary), `/admin`, and RBAC-protected `/api/admin/analytics`. Includes `CosmosActivityStore` (users, visits, sessions, and feedback in `esigen_activity`) and PBKDF2-SHA256 / HMAC-SHA256 authentication.
- **`Start_Emerson_Agent.bat`**: Windows batch script for launching `uvicorn server:app` on `127.0.0.1:8000` with one click.
- **`requirements.txt`**: Python dependency manifest (`fastapi`, `uvicorn`, `pydantic`, `chromadb`, `python-dotenv`, `pypdf`, `beautifulsoup4`, `requests`, `markdown`, `azure-cosmos`).

### 5.2 Data Ingestion, Migration, and Vector Pipeline Scripts
- **`build_vector_db.py`**: End-to-end local builder that extracts text from PDFs/Markdown in `emerson_products_knowledge_base/`, chunks content, generates embeddings (with `embeddings_cache.json` and Gemini key rotation), and populates `emerson_vector_db/`.
- **`ingest_pipeline.py`**: Modular ingestion script for parsing HTML/PDF sources into structured intermediate files (`data/emerson_midstream/`).
- **`embed_and_index_pipeline.py`**: Modular batch embedding and ChromaDB indexing script consuming preprocessed chunks.
- **`migrate_to_cosmos.py`**: Multi-threaded (`8` workers with `HTTP 429` backoff) migration utility that reads all 2,025 chunks and 3072-dim vectors from `emerson_vector_db/` and creates/populates the Cosmos DB `diskANN` vector container `emerson_chunks`.
- **`reembed_azure_cosmos.py`**: Batch-embeds all 2,025 chunks in groups of 32 via Microsoft Foundry `text-embedding-3-large` (caching into `azure_embeddings_cache.json`) and updates Cosmos DB so 100% of vector search runs on Microsoft embeddings.

### 5.3 Frontend Assets (`static/`)
- **`static/index.html`**: 3-panel enterprise workstation layout (Left: Session History, Product Explorer & User Profile Footer; Center: Welcome Hero, Chat Stream & Input Dock; Right: Brochures & Docs Inspector) plus `#authModal` Sign-In / Create Account overlay.
- **`static/admin.html`**: RBAC-protected Admin Telemetry & Audit Dashboard displaying Registered Users, Cloud Sessions, Satisfaction Rate, Top Queried Emerson Products, Feedback Audit Log, and Visitor & Sign-In Audit Log (with inline Admin Sign-In / Access Denied gate).
- **`static/style.css`**: Emerson corporate styling (`#004B87` Navy, `#00A859` Green, `#0B1727` Sidebar), responsive grid rules, `.citation-pill` styling, auth modal styles, and streaming cursor animation.
- **`static/app.js`**: Client-side engine handling user authentication (`Bearer` tokens & per-user `localStorage` isolation), `ReadableStream` SSE token rendering, inline `[D...X...]` clickable citations with PDF `#page=N` deep-linking, CSV spec table export, Evidence-tag scrubbing, topic-grouped Brochures & Docs scroller, collapsible extra sources drawer, and asynchronous sync to `/api/sessions` and `/api/feedback`.
- **`static/images/`**: Corporate Emerson logos, favicons, and product schematics/photos (`fb3000-rtu.jpg`, `floboss-s600.jpg`, `pipelinemanager-leak-detection.jpg`, `pipelinestudio-simulation.jpg`, `terminalmanager-terminal.jpg`, `o2cmanager-logistics.jpg`, `openenterprise-scada.jpg`, `rosemount-gc.jpg`).

### 5.4 Testing, Evaluation, and Configuration Files
- **`test_suite.py`**: 6-case integration test suite validating hardware specs, software RTTM/simulation, out-of-scope blocking, fictitious-feature refusal, and multi-turn `"tell me more"` follow-ups.
- **`evaluate_rag.py`**: 30-question automated RAG evaluation benchmark using `gpt-oss-120b` as an LLM Judge to score Groundedness, Relevance, Hallucination Rate, Guardrail Accuracy, and Latency.
- **`EVALUATION_REPORT.md`**: Generated evaluation summary and per-question matrix from `evaluate_rag.py`.
- **`foundry_eval_dataset.jsonl`**: 30-row JSONL dataset (`query`, `context`, `response`, `ground_truth`) formatted for upload to Microsoft Foundry's Evaluation portal.
- **`.env` / `.env.example`**: Active environment secrets (Git-ignored) and public placeholder template.
- **`.gitignore`**: Prevents committing `.env`, `*.key`, large embedding caches (`embeddings_cache.json`, `azure_embeddings_cache.json`), `__pycache__/`, and binary `*.pdf` manuals.
- **`Dockerfile` / `.dockerignore`**: Production Python container definition and build exclusions for cloud deployment (Azure Container Apps / App Service).
- **`.github/workflows/ci.yml`**: GitHub Actions CI workflow that validates Python/JavaScript syntax and verifies the Docker image build on push/PR.

### 5.5 Data Folders & Documentation
- **`emerson_products_knowledge_base/`**: Primary curated knowledge repository organized by `midstream_software_solutions/` and `energy_transportation_solutions/`, including `catalog.json` and `product_details/*.md`.
- **`emerson_vector_db/`**: Persistent ChromaDB SQLite metadata (`chroma.sqlite3`) and HNSW index binaries.
- **`data/`**: Intermediate scraped/extracted Markdown pages and `chunks.jsonl`.
- **`README.md`, `INTERNSHIP_PROJECT_REPORT.md`, `FULL_PROJECT_ARCHITECTURE.md`, `AZURE_ENTERPRISE_ARCHITECTURE.md`, `BUILD_AND_AZURE_GUIDE.md`**: Project overview, internship report, system architecture, Azure enterprise mapping, and deployment guides.

---

## 6. End-to-End Pipeline: Extraction to Chunking, Embedding, and Vectorization

### Step 1: Data Curation & Extraction
- Sources consist of official Emerson product specification pages (`.md`) and 17+ technical PDF brochures/data sheets (e.g., `D301862X012`, `D351555X012`, `D352555X012`, `D352893X012`, `D352900X012`).
- `pypdf.PdfReader` extracts text page-by-page from multi-column engineering datasheets while stripping repetitive headers, footers, and formatting noise. Web hubs are parsed with `BeautifulSoup4` into clean Markdown.

### Step 2: Semantic & Sliding-Window Chunking
- Documents are segmented into **2,025 chunks** (~600–1,200 characters per chunk with 150–200 character overlap) while retaining Markdown section headings (`#`, `##`, `###`).
- Every chunk is enriched with structured metadata: `doc_id`, `title`, `product_suite`, `sub_module`, `doc_type`, `category`, `source_file`, and `url`.

### Step 3: Embedding Generation
- Text chunks are transformed into **3072-dimensional floating-point vectors** (`float32`):
  - **Azure Production**: `reembed_azure_cosmos.py` sends chunks in batches of `32` (`[:8000]` chars) to Microsoft Foundry `text-embedding-3-large` and checkpoints results in `azure_embeddings_cache.json`.
  - **Local Fallback**: `build_vector_db.py` uses Gemini `models/gemini-embedding-2` and caches vectors in `embeddings_cache.json`.

### Step 4: Vectorization, Storage, and Hybrid Retrieval
- **Azure Cosmos DB (`esigen_db.emerson_chunks`)**:
  - Indexed with a **`diskANN` cosine vector index** (`dimensions: 3072`, `dataType: float32`, `distanceFunction: cosine`) at `400 RU/s`.
  - Queries execute `SELECT TOP 24 c.id, c.text, c.metadata, VectorDistance(c.embedding, @vec) AS similarity FROM c ORDER BY VectorDistance(c.embedding, @vec)` (Cosmos DB's `VectorDistance` with `cosine` returns direct similarity in `[0, 1]` and sorts most-similar first).
- **Local ChromaDB (`emerson_vector_db/`)**:
  - Indexed with an **HNSW cosine index** (`similarity = 1.0 - cosine_distance`).
- **Product-Filtered Hybrid Ranking (`agent.py`)**:
  1. Queries the vector store for `top_n = 24` semantic candidates.
  2. Matches `PRODUCT_KEYWORDS` across 16 Emerson product families and ranks exact-product chunks by query-term overlap + `.md` spec-sheet boost (`+1.5`).
  3. Prioritizes on-product semantic hits and top query-ranked spec chunks up to `top_k = 8`, filtering out unrelated domains.

---

## 7. Models Used

### 7.1 Active Microsoft Azure Models (Microsoft Foundry)

| Model / Deployment | Type | Dimensions / Limits | Role in EsiGen |
| :--- | :--- | :--- | :--- |
| **`gpt-oss-120b`** | Generative & Reasoning LLM | `max_tokens=4096`, `temperature=0.05`, `reasoning_effort=low` | Primary grounded answer synthesis, SSE token streaming, and LLM-as-a-Judge evaluation. |
| **`text-embedding-3-large`** | Dense Text Embedding | `3072` dimensions | Embeds all 2,025 knowledge chunks and runtime user queries for Cosmos DB `diskANN` search. |

### 7.2 Configured Fallback Models (Google Gemini)

| Model Identifier | Type | Role in EsiGen |
| :--- | :--- | :--- |
| `models/gemini-embedding-2` | Embedding (Primary Fallback) | 3072-dim query/document embedding when `EMBED_PROVIDER=gemini`. |
| `models/gemini-embedding-001` | Embedding (Secondary Fallback) | Backup embedding model. |
| `models/gemini-3-flash-preview` | Generative LLM (Primary Fallback) | Fallback LLM when `LLM_PROVIDER=gemini` or Foundry is unreachable. |
| `models/gemini-3.8-flash` / `gemini-flash-latest` / `gemini-3.5-flash` | Generative LLM (Tiered Fallbacks) | Automatic model failover chain on `HTTP 404`/`429`/`503`. |

---

## 8. Initial Gemini 3-Key Ecosystem, Multiple API Use Cases, and Evolution to Azure

### 8.1 How EsiGen Initially Solved Gemini Free-Tier Limits (3-API-Key Pool)
Before migrating to Microsoft Azure, EsiGen was built on the **Google Gemini free tier** + local **ChromaDB**. Indexing **2,025+ chunks** and running multi-turn evaluations on a single free Gemini key quickly triggers `HTTP 429` (both per-minute RPM bursts and daily quota caps). To overcome this without paid billing, EsiGen implemented a 4-layer quota-resilience architecture in [`build_vector_db.py`](build_vector_db.py) and [`agent.py`](agent.py):

1. **3-API-Key Round-Robin Pool (`GEMINI_API_KEY_1..3`)**:
   - Three independent Gemini API keys from separate projects are loaded from `.env` and deduplicated into `API_KEYS`.
   - `get_next_available_key()` (`build_vector_db.py`) and `rotate_key()` (`agent.py`) cycle `Key #1 -> Key #2 -> Key #3` via `(current_key_idx + 1) % len(API_KEYS)`, tripling available request/token throughput.
2. **Batch Embedding (`batchEmbedContents`, `batch_size=20`) + `1.5s` Pacing**:
   - Instead of sending 2,025 individual HTTP requests, `call_batch_embed()` packs **20 chunks per `batchEmbedContents` call** (~102 API calls total), with a `1.5s` delay between batches to stay under per-minute limits.
3. **Per-Model Daily Quota Tracking & Automatic Model Failover**:
   - When an `HTTP 429` occurs, `build_vector_db.py` inspects the error payload:
     - **Per-minute rate limit**: Pauses `5.0s`, rotates to the next key, and retries.
     - **Daily quota exhausted** (`"exceeded your current quota"`): Registers that specific key in `daily_exhausted[active_model]`. Once all 3 keys exhaust `models/gemini-embedding-2`, `active_model` automatically fails over to `models/gemini-embedding-001`.
   - At runtime, `generate_llm_response()` in `agent.py` cascades across all 3 keys **and** 4 candidate Gemini models (`gemini-3-flash-preview` -> `gemini-3.8-flash` -> `gemini-flash-latest` -> `gemini-3.5-flash`) on `HTTP 404`/`429`/`503`.
4. **Atomic Embedding Cache (`embeddings_cache.json`)**:
   - Every completed batch is persisted atomically (`save_cache_atomic()` writing `.tmp` + `os.replace`) so interrupted indexing runs resume from the exact uncached chunks without wasting API quota.

### 8.2 Multiple API Use Cases in Production (Current Dual-Ecosystem Architecture)
Once Microsoft Azure credentials were provisioned, EsiGen evolved to run **100% on Microsoft Foundry + Azure Cosmos DB** while keeping the 3-key Gemini + ChromaDB stack as a live `.env`-controlled fallback:

1. **Multi-Provider Switching via Configuration (`agent.py`)**:
   - Independent `.env` flags (`LLM_PROVIDER`, `EMBED_PROVIDER`, `VECTOR_STORE`) allow instant switching between **Microsoft Foundry + Cosmos DB** and **Google Gemini + ChromaDB** without code changes, with automatic runtime fallback if the primary cloud endpoint is unavailable.
2. **Multi-Key Round-Robin Rotation Pool (`agent.py`, `build_vector_db.py`)**:
   - Retains `GEMINI_API_KEY_1..3` rotation for local fallback mode and batch re-indexing.
3. **Dual Azure Service APIs (`agent.py`, `server.py`)**:
   - **Microsoft Foundry OpenAI v1 API**: `/openai/v1/embeddings` (`batch_size=32` in `reembed_azure_cosmos.py`) and `/openai/v1/chat/completions` (`stream=True` and `stream=False`) for inference.
   - **Azure Cosmos DB SQL & Vector API**: `VectorDistance()` semantic retrieval on `emerson_chunks` plus partitioned CRUD (`record_type = "session" | "feedback"`) on `esigen_activity`.
4. **FastAPI Multi-Endpoint REST & SSE Surface (`server.py`)**:
   - `GET /api/health` — Provider status, chunk count, and cloud persistence diagnostics.
   - `POST /api/chat` — Synchronous JSON Q&A endpoint.
   - `POST /api/chat/stream` — Server-Sent Events (`text/event-stream`) streaming `meta`, `token`, and `done` payloads.
   - `GET /api/sessions`, `POST /api/sessions`, `DELETE /api/sessions/{session_id}` — Cloud session sync.
   - `POST /api/feedback`, `GET /api/feedback/summary` — Thumbs-up/down audit logging.
   - `GET /api/featured-products` — Curated starter cards.

---

## 9. Verified Testing and RAG Evaluation Results

### 9.1 Integration Test Suite (`test_suite.py`) — 6/6 Passing
- `TEST-1` (DeltaV FB3000 RTU specs): **PASS** (`7.55s`)
- `TEST-2` (PipelineManager RTTM leak detection): **PASS** (`6.45s`)
- `TEST-3` (PipelineStudio simulation): **PASS** (`6.15s`)
- `TEST-4` (Out-of-scope guardrail block): **PASS** (`2.88s`)
- `TEST-5` (Anti-hallucination fictitious specs): **PASS** (`5.75s`)
- `TEST-6` (Multi-turn `"tell me more"` follow-up): **PASS** (`8.27s`)

### 9.2 30-Question Automated RAG Evaluation (`EVALUATION_REPORT.md`)
- **Overall Pass Rate**: **90.0%** (`27/30`)
- **Average Groundedness**: **4.67 / 5.0**
- **Average Relevance**: **4.70 / 5.0**
- **Zero-Hallucination Rate**: **93.3%**
- **Guardrail Block Accuracy**: **100.0%**
- **Mean End-to-End Latency**: **5.91s**
