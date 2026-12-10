# Emerson EsiGen: Developer Architecture and Implementation Guide

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.14-004B87?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Microsoft Foundry](https://img.shields.io/badge/Microsoft%20Foundry-gpt--oss--120b-0078D4?logo=microsoftazure&logoColor=white)](https://ai.azure.com/)
[![Azure Cosmos DB](https://img.shields.io/badge/Azure%20Cosmos%20DB-DiskANN%20Vector-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Local%20Fallback-FF6F00)](https://trychroma.com)
[![Build Status](https://img.shields.io/badge/Integration%20Tests-6%2F6%20Passing-brightgreen)](#8-testing-and-verification-framework)
[![RAG Eval](https://img.shields.io/badge/RAG%20Eval%20Pass%20Rate-90.0%25-brightgreen)](#8-testing-and-verification-framework)
[![License](https://img.shields.io/badge/Emerson-Internal%20Engineering-004B87)](https://www.emerson.com)

**EsiGen** (*Emerson Solutions and Systems Intelligent Generation*) is an enterprise-grade AI technical product specialist and Retrieval-Augmented Generation (RAG) workstation designed for **Emerson Automation Solutions**.

This document is written for software engineers, AI developers, and system architects who need to understand the codebase, set up a local development environment, extend knowledge retrieval, inspect runtime execution flows, and deploy or migrate the system into enterprise environments.

---

## Table of Contents

1. [System Overview and Tech Stack](#1-system-overview-and-tech-stack)
2. [Developer Quick Start and Local Setup](#2-developer-quick-start-and-local-setup)
3. [End-to-End System Architecture](#3-end-to-end-system-architecture)
4. [Agentic Brain and Retrieval Pipeline Deep Dive](#4-agentic-brain-and-retrieval-pipeline-deep-dive)
5. [Data Ingestion and Vector Database Pipeline](#5-data-ingestion-and-vector-database-pipeline)
6. [Front-End Workstation Architecture](#6-front-end-workstation-architecture)
7. [REST API Reference](#7-rest-api-reference)
8. [Testing and Verification Framework](#8-testing-and-verification-framework)
9. [Microsoft Azure Enterprise Migration Blueprint](#9-microsoft-azure-enterprise-migration-blueprint)
10. [Repository Codebase Map](#10-repository-codebase-map)
11. [Development Guidelines and Contributing](#11-development-guidelines-and-contributing)

---

## 1. System Overview and Tech Stack

EsiGen solves the problem of high-consequence technical lookups across fragmented industrial automation documentation. The core technical requirements are:
- **Zero Hallucination**: No speculative synthesis of electrical ratings, communications protocols, or custody-transfer accuracy equations.
- **Sub-Second Retrieval**: Fast approximate nearest-neighbor search across indexed technical publications.
- **Conversational Continuity**: Accurate pronoun and follow-up query resolution across multi-turn dialogs.
- **Multi-Modal Document Hydration**: Simultaneous delivery of grounded textual answers, canonical PDF download cards, and high-resolution architectural schematics.

### Core Technology Matrix

| Layer | Active Production Stack | Version / Specification | Role in System |
| :--- | :--- | :--- | :--- |
| **Backend Runtime** | Python | 3.10 to 3.14 (Tested on 3.14) | Core language runtime |
| **Web Server** | FastAPI / Uvicorn | FastAPI >= 0.110.0, Uvicorn >= 0.28.0 | Asynchronous REST API, SSE streaming, static asset mounting |
| **Vector & Cloud DB** | Azure Cosmos DB for NoSQL | `azure-cosmos >= 4.7.0` (DiskANN, 400 RU/s) | Primary 3072-dim vector store (`emerson_chunks`) & cloud sessions/feedback (`esigen_activity`), with local ChromaDB fallback |
| **Embeddings Model** | Microsoft Foundry | `text-embedding-3-large` (3072-dim) | Dense semantic vectors for queries & 2,025 chunks (Gemini Embedding fallback) |
| **Generative LLM** | Microsoft Foundry | `gpt-oss-120b` (Global Standard) | Grounded response synthesis, SSE streaming, & RAG evaluation judge (Gemini fallback) |
| **Document Parser** | PyPDF / BeautifulSoup4 | `pypdf >= 4.0.0`, `bs4 >= 4.12.0` | Layout-aware extraction from multi-column technical PDFs |
| **Front-End Client** | Vanilla JavaScript / HTML5 | ECMAScript 2022, CSS Grid/Flexbox | 3-panel Copilot workstation, SSE streaming reader, clickable `[DOC_ID]` citations, topic-grouped scroller |

---

## 2. Developer Quick Start and Local Setup

### 2.1 Prerequisites
- **Git**: Installed and on system PATH.
- **Python**: 3.10, 3.11, 3.12, or 3.14 installed with pip.
- **Google Gemini API Key**: Free tier or paid key from [Google AI Studio](https://aistudio.google.com/).

### 2.2 Step-by-Step Installation

1. **Clone the Repository**:
   ```bash
   git clone https://github.com/saivardhankundala2005-sys/EsiGen.git
   cd EsiGen
   ```

2. **Create and Activate a Virtual Environment**:
   ```bash
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # Windows (Command Prompt)
   python -m venv venv
   venv\Scripts\activate.bat

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Pinned Dependencies**:
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure Environment Variables**:
   Create a `.env` file in the project root:
   ```bash
   cp .env.example .env
   ```
   Populate `.env` for **Microsoft Azure** (or set `LLM_PROVIDER=gemini`, `EMBED_PROVIDER=gemini`, `VECTOR_STORE=chroma` for local-only mode):
   ```ini
   LLM_PROVIDER=azure
   EMBED_PROVIDER=azure
   VECTOR_STORE=cosmos

   # Microsoft Foundry (Azure AI Foundry)
   AZURE_FOUNDRY_ENDPOINT=https://your-foundry-resource.services.ai.azure.com/openai/v1
   AZURE_FOUNDRY_API_KEY=your_foundry_api_key_here
   AZURE_FOUNDRY_DEPLOYMENT=gpt-oss-120b
   AZURE_FOUNDRY_EMBED_DEPLOYMENT=text-embedding-3-large

   # Azure Cosmos DB (Lifetime Free Tier)
   COSMOS_ENDPOINT=https://your-cosmos-account.documents.azure.com:443/
   COSMOS_KEY=your_cosmos_primary_key_here
   COSMOS_DATABASE=esigen_db
   COSMOS_CONTAINER=emerson_chunks

   # Optional Gemini fallback keys
   GEMINI_API_KEY=your_gemini_api_key_here
   ```

5. **Start the Development Server**:
   ```bash
   # Standard production mode
   python -m uvicorn server:app --host 127.0.0.1 --port 8000

   # Developer mode with live reload
   uvicorn server:app --host 127.0.0.1 --port 8000 --reload
   ```

6. **Verify Server Health**:
   Open a browser or terminal:
   ```bash
   curl http://127.0.0.1:8000/api/health
   ```
   Expected response:
   ```json
   {
     "status": "online",
     "agent_ready": true,
     "indexed_chunks": 2025,
     "llm_provider": "azure",
     "embed_provider": "azure",
     "vector_store": "cosmos",
     "cloud_sessions_enabled": true,
     "domains": [
       "Midstream Software Solutions",
       "Energy Transportation Solutions"
     ]
   }
   ```
   Navigate to `http://localhost:8000` to interact with the workstation.

---

## 3. End-to-End System Architecture

The following diagram details the interaction sequence across the client, API layer, agent orchestration, vector storage, and foundation models:

```mermaid
sequenceDiagram
    autonumber
    actor User as Engineer / User
    participant UI as Browser (app.js)
    participant Server as FastAPI (server.py)
    participant Agent as EmersonProductAgent (agent.py)
    participant Chroma as ChromaDB ("emerson_product_catalog")
    participant Gemini as Google Gemini API (Key Pool)

    User->>UI: Types query (e.g., "What I/O boards does FB3000 support?")
    UI->>Server: POST /api/chat { query, history, top_k: 6 }
    Server->>Agent: answer_query_detailed(query, history, top_k)
    
    rect rgb(240, 248, 255)
        note over Agent: Stage 1: Pre-processing & Memory Resolution
        Agent->>Agent: normalize_query(query) [Spellcheck / Typo fix]
        Agent->>Agent: is_followup_query(query) [Inspects history N-1, N-2...]
        Agent->>Agent: Resolve active product context (e.g., "DeltaV FB3000 RTU")
    end

    rect rgb(255, 250, 240)
        note over Agent, Chroma: Stage 2: Dense Retrieval & Hybrid Boost
        Agent->>Gemini: embed_query(query) via gemini-embedding-2 (3072-dim)
        Gemini-->>Agent: Query vector q
        Agent->>Chroma: collection.query(query_embeddings=[q], n_results=6)
        Chroma-->>Agent: Top candidate chunks + metadata + cosine distances
        Agent->>Agent: Calculate similarity scores: sim = 1.0 - distance
        Agent->>Agent: Hybrid scan over in-memory index for product suite boost
    end

    rect rgb(245, 255, 245)
        note over Agent, Gemini: Stage 3: Guardrail Check & LLM Synthesis
        alt max(sim) < 0.58 (Out of Scope)
            Agent-->>Server: Return Guardrail Notice (No LLM invocation)
        else max(sim) >= 0.58 (Verified Domain)
            Agent->>Agent: resolve_canonical_doc_title() [Map D301... IDs]
            Agent->>Agent: Construct system prompt with retrieved context
            Agent->>Gemini: generate_content(prompt)
            Gemini-->>Agent: Raw response text
            Agent->>Agent: clean_llm_response() [Strip <thought> introspection traces]
            Agent-->>Server: { answer, sources, source_details, active_product, confidence }
        end
    end

    Server-->>UI: 200 OK JSON payload
    UI->>UI: Append answer to center chat stream
    UI->>UI: Append new inquiry block to right-side "Brochures & Docs" scroller
    UI-->>User: Displays verified answer + official PDF cards + schematics
```

---

## 4. Agentic Brain and Retrieval Pipeline Deep Dive

All core AI intelligence resides in `agent.py` under the `EmersonProductAgent` class.

### 4.1 Query Normalization (`normalize_query`)
Field engineers often submit queries with typos or domain abbreviations. The normalizer uses regex patterns before vectorization:
- `"stream trap"` / `"stream traps"` -> corrected to `"steam trap"`
- `"flowboss"` -> corrected to `"FloBoss"`
- Strips excess whitespace and trailing escape characters.

### 4.2 Reverse-Chronological Conversational Memory (`is_followup_query`)
When an engineer asks *"what are its protocols?"* after discussing the FloBoss S600+, naive RAG fails because the prompt has no product entity.
The agent addresses this through a multi-turn state machine:
1. Detects relative pronouns (`it`, `its`, `they`, `them`, `this`, `that`) or continuation phrases (`tell me more`, `more details`, `what about`).
2. Scans `history` in **reverse-chronological order** (inspecting Turn $N-1$ first, then $N-2$, etc.).
3. Matches the prior assistant and user messages against `KNOWN_PRODUCTS` (a tuple of 16 Emerson product suites).
4. Locks the active product entity and prefixes the query representation for vector retrieval:
   $$\mathbf{q}_{\text{effective}} = \text{embed}(\text{active\_product} + \text{" "} + \text{query})$$

### 4.3 Vector Distance and Cosine Metric
The persistent vector store (`emerson_vector_db/`) uses ChromaDB's HNSW index with cosine space:
- Distance returned by ChromaDB: $d \in [0, 2]$
- Transformed similarity metric:
  $$\text{sim}(\mathbf{q}, \mathbf{d}) = 1.0 - d$$
- Threshold condition: If $\max(\text{sim}) < 0.58$, the query is rejected by the guardrail filter.

### 4.4 Canonical Document Title Resolution (`resolve_canonical_doc_title`)
Raw chunk metadata often contains file paths or incomplete titles (e.g., `D351555X012.pdf`). The agent passes all retrieved chunk metadata through a canonical dictionary mapping Emerson document part numbers to their formal titles:
- `D351555X012` -> `DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)`
- `D301804X012` -> `DeltaV™ FB3000 Remote Terminal Unit (RTU) Product Data Sheet (D301804X012)`
- `D301649X012` -> `FloBoss™ S600+ Flow Computer Product Bulletin (D301649X012)`
- Deduplicates identical documents across retrieved chunks to ensure the user receives clean, non-repetitive citations.

### 4.5 Anti-Introspection Response Filter (`clean_llm_response`)
Modern reasoning models (such as Gemini 2.5 Flash / Gemini Thinking) sometimes leak internal scratchpad tokens into output streams. `clean_llm_response` scrubs:
- `<thought>...</thought>` blocks via multi-line regex.
- Standalone lines where the model evaluates documents out loud (`wait`, `let me analyze`, `looking at doc 2`).
- Preserves genuine technical lists, parameter tables, and Markdown formatting intact.

### 4.6 Multi-Key Quota Resilience
The agent maintains an active pool of API keys configured in `.env`. If a call fails with `HTTP 429 Too Many Requests` or quota exhaustion:
1. The error is caught in the execution loop.
2. `rotate_key()` advances the pointer: `current_key_idx = (current_key_idx + 1) % len(API_KEYS)`.
3. The query is re-attempted with exponential backoff up to 3 retries before returning a graceful degradation message.

---

## 5. Data Ingestion and Vector Database Pipeline

The vector database is built using `build_vector_db.py` (or `ingest_pipeline.py` + `embed_and_index_pipeline.py`).

### 5.1 Directory Layout for Ingestion Sources
```
emerson_products_knowledge_base/
|-- catalog.json
|-- energy_transportation_solutions/
|   |-- deltav_fb3000_rtu/
|   |   |-- brochures_and_datasheets/
|   |   |   +-- D301804X012.pdf
|   |   +-- specification_overview.md
|   |-- floboss_s600_plus/
|   +-- openenterprise_scada/
+-- midstream_software_solutions/
    |-- deltav_pipelinemanager/
    |-- deltav_pipelinestudio/
    +-- deltav_terminalmanager/
```

### 5.2 Chunking Strategy and Parameters
- **Window Size**: 1,200 characters.
- **Overlap**: 200 characters of contiguous sliding text.
- **Section Boundary Preservation**: Header lines (`#`, `##`, `###`) are tracked to populate the `section` metadata attribute.
- **Total Indexed Chunks**: **2,025 chunks** stored in `emerson_vector_db/chroma.sqlite3`.

### 5.3 How to Add New Documents or Products
To expand the knowledge base with a new Emerson product:

1. **Add Files**:
   Create a folder under `emerson_products_knowledge_base/<domain>/<new_product>/` with:
   - `specification_overview.md` (Structured technical specs)
   - `brochures_and_datasheets/<DOC_ID>.pdf` (Official Emerson data sheets)

2. **Update Catalog**:
   Add an entry into `emerson_products_knowledge_base/catalog.json` with `product_id`, `product_name`, `domain`, and `doc_id`.

3. **Register Product Aliases**:
   In `agent.py`, append the product to `KNOWN_PRODUCTS`:
   ```python
   ("New Product Name", ["alias1", "alias2", "model_number"])
   ```

4. **Rebuild the Vector Store**:
   Execute the build script:
   ```bash
   python build_vector_db.py
   ```
   *Note*: The build script checks `embeddings_cache.json`. Previously computed embeddings are reloaded instantly from cache without consuming API quota.

---

## 6. Front-End Workstation Architecture

The front end is located in `static/` and requires no node modules or build compilers.

### 6.1 Three-Panel Layout Breakdown
1. **Left Sidebar (`#sidebar`)**:
   - Cloud-synced inquiry history list (`GET/POST/DELETE /api/sessions`) with search filter and one-click switching.
   - Quick inquiry buttons for prominent products.
   - Domain catalog navigation tabs.
2. **Center Viewport (`#main-chat`)**:
   - Real-time word-by-word Server-Sent Events (SSE) token streaming (`POST /api/chat/stream`).
   - Inline clickable `[DOC_ID]` citation pills (e.g., `[D301862X012]`) opening verified data sheets directly.
   - Interactive prompt input bar with keyboard shortcuts (`Enter` to send, `Shift+Enter` for multiline) and cloud-logged thumbs-up/down feedback (`POST /api/feedback`).
3. **Right Sidebar (`#media-panel` / "Brochures & Docs")**:
   - **Smart Topic-Grouped Scroller**: Consecutive turns on the same product keep the product schematic image constant while updating cited brochures only when source documents change; switching to a new product appends a new block with its diagram and sources.
   - **Collapsible Source Drawer**: The primary most relevant specification sheet is shown expanded; supplementary citations are grouped under a toggleable `View X more sources` drawer.
   - **High-Resolution Schematics**: Dynamically displays hardware controllers (FB3000 RTU backplane, FloBoss S600+ metering rack) and software topology diagrams.

### 6.2 Client-Side & Cloud State Management (`static/app.js`)
- `conversationHistory`: Array of `{ role: "user" | "assistant", content: string }` passed with every `/api/chat/stream` request to maintain conversational context.
- **Dual Persistence**: Fast browser `localStorage` cache synchronized with Azure Cosmos DB (`esigen_activity` container) for cross-session persistence and feedback analytics.

---

## 7. REST API Reference

### 7.1 Health Check
```http
GET /api/health
```
**Response (200 OK)**:
```json
{
  "status": "online",
  "agent_ready": true,
  "indexed_chunks": 2025,
  "domains": [
    "Midstream Software Solutions",
    "Energy Transportation Solutions"
  ]
}
```

---

### 7.2 Conversational Chat
```http
POST /api/chat
Content-Type: application/json
```

**Request Body**:
```json
{
  "query": "What are the communication protocols and I/O capacity of the DeltaV FB3000 RTU?",
  "history": [
    { "role": "user", "content": "Tell me about FB3000." },
    { "role": "assistant", "content": "The DeltaV FB3000 RTU is a high-density RTU controller..." }
  ],
  "top_k": 6
}
```

**cURL Example**:
```bash
curl -X POST "http://127.0.0.1:8000/api/chat" \
     -H "Content-Type: application/json" \
     -d '{
       "query": "What are the communication protocols and I/O capacity of the DeltaV FB3000 RTU?",
       "history": [],
       "top_k": 6
     }'
```

**Response (200 OK)**:
```json
{
  "query": "What are the communication protocols and I/O capacity of the DeltaV FB3000 RTU?",
  "answer": "The DeltaV FB3000 RTU supports up to 36 meter runs and accommodates modular I/O chassis...\n\nKey protocols include:\n- DNP3 with Secure Authentication SAV5\n- Modbus RTU and Modbus TCP\n- HART-IP for remote smart instrument pass-through\n\nEnvironmental specs: -40 °C to +75 °C operating range.",
  "sources": [
    "DeltaV™ FB3000 Remote Terminal Unit (RTU) Product Data Sheet (D301804X012)"
  ],
  "source_details": [
    {
      "title": "DeltaV™ FB3000 Remote Terminal Unit (RTU) Product Data Sheet",
      "doc_id": "D301804X012",
      "url": "/knowledge_base/energy_transportation_solutions/deltav_fb3000_rtu/brochures_and_datasheets/D301804X012.pdf",
      "badge": "Specification",
      "domain": "Energy Transportation Solutions"
    }
  ],
  "active_product": "DeltaV FB3000 RTU",
  "confidence": 0.94,
  "domain": "Energy Transportation Solutions",
  "is_guardrail": false
}
```

---

### 7.3 Streaming Chat, Auth, Cloud Sessions & Admin Telemetry
- `POST /api/chat/stream` — Server-Sent Events (`text/event-stream`) emitting `meta`, `token`, and `done` JSON events for real-time token streaming with PDF `#page=N` deep-linking and CSV spec export.
- `POST /api/auth/signup` / `POST /api/auth/login` / `GET /api/auth/me` — PBKDF2-SHA256 user registration, HMAC-SHA256 bearer token authentication, and `workspace_visit` / `login` / `signup` audit logging in Cosmos DB (`esigen_activity`).
- `GET /api/sessions` / `POST /api/sessions` / `DELETE /api/sessions/{session_id}` — Per-user cloud conversation history persistence in Azure Cosmos DB (`esigen_activity`), scoped by `user_email`.
- `POST /api/feedback` / `GET /api/feedback/summary` — Thumbs-up/down quality telemetry logging (attributed to the signed-in `user_email`) and audit summary in Azure Cosmos DB.
- `GET /admin` & `GET /api/admin/analytics` — Role-Based Access Controlled (RBAC via `ADMIN_EMAILS`) Admin Analytics Dashboard displaying KPIs, top queried Emerson products, Feedback Audit Log, and Visitor & Sign-In Audit Log.
- `GET /api/featured-products` — Returns curated quick-start product cards with pre-filled engineering inquiries.

---

## 8. Testing and Verification Framework

EsiGen includes both a 6-test integration suite (`test_suite.py`) and a 30-question LLM-as-a-Judge RAG quality benchmark (`evaluate_rag.py`).

### 8.1 Running Integration & Evaluation Suites
```bash
# 6-case integration & guardrail verification
python test_suite.py

# 30-question RAG quality benchmark (generates EVALUATION_REPORT.md & foundry_eval_dataset.jsonl)
python evaluate_rag.py
```

### 8.2 Latest Verified Results (Microsoft Foundry + Azure Cosmos DB)

#### Integration Suite (`test_suite.py`) — 6/6 Passing
- `TEST-1` (DeltaV FB3000 RTU specs): **PASS** (`7.55s`, 2 citations)
- `TEST-2` (PipelineManager RTTM algorithms): **PASS** (`6.45s`, 2 citations)
- `TEST-3` (PipelineStudio simulation): **PASS** (`6.15s`, 2 citations)
- `TEST-4` (Out-of-scope guardrail filter): **PASS** (`2.88s`, 0 citations)
- `TEST-5` (Anti-hallucination fictitious specs): **PASS** (`5.75s`, 1 citation)
- `TEST-6` (Multi-turn `"tell me more"` follow-up): **PASS** (`8.27s`, 2 citations)

#### 30-Question RAG Evaluation (`EVALUATION_REPORT.md`)

| Metric | Verified Result | Target |
| :--- | :--- | :--- |
| **Overall Pass Rate** | **90.0% (27/30)** | >= 90% |
| **Average Groundedness** | **4.67 / 5.0** | >= 4.2 / 5.0 |
| **Average Relevance** | **4.70 / 5.0** | >= 4.2 / 5.0 |
| **Zero-Hallucination Rate** | **93.3%** | >= 95% |
| **Guardrail Block Accuracy** | **100.0%** | 100% |
| **Mean End-to-End Latency** | **5.91s** | < 8.0s |

The generated `foundry_eval_dataset.jsonl` (`query`, `context`, `response`, `ground_truth`) can also be uploaded directly into **Microsoft Foundry -> Evaluate** for cloud visualization.

---

## 9. Microsoft Azure Enterprise Migration Blueprint

Because Emerson operates primarily on Microsoft enterprise infrastructure, EsiGen was engineered with an explicit 1:1 migration path to the Azure Cloud and Microsoft 365 stack.

```mermaid
flowchart LR
    subgraph CurrentImplementation["Current Demonstration Stack"]
        G_EMB["Gemini Embedding 2<br/>(3072-dim)"]
        G_LLM["Gemini 2.5 Flash"]
        CHROMA["ChromaDB Local<br/>(HNSW Cosine)"]
        FASTAPI["FastAPI / Python 3.11"]
        WEBUI["Vanilla JS Web UI"]
    end

    subgraph AzureEnterprise["Microsoft Azure Production Stack"]
        AZ_EMB["Azure OpenAI<br/>text-embedding-3-large (3072-dim)"]
        AZ_LLM["Azure OpenAI<br/>GPT-4o / GPT-4o-mini"]
        AZ_SEARCH["Azure AI Search<br/>(Hybrid Vector + Semantic Ranker)"]
        AZ_APP["Azure Container Apps /<br/>Azure App Service"]
        AZ_CLIENT["Microsoft Teams Bot /<br/>DeltaV Live HMI Embedded WebView2"]
    end

    G_EMB -->|"Direct 1:1 Swap"| AZ_EMB
    G_LLM -->|"API Contract Swap"| AZ_LLM
    CHROMA -->|"Index Migration"| AZ_SEARCH
    FASTAPI -->|"Containerize (Docker)"| AZ_APP
    WEBUI -->|"Embed via Teams / WebView2"| AZ_CLIENT
```

### Component Substitution Details
- **Vector Search**: ChromaDB is replaced with **Azure AI Search** (`Standard tier`), combining dense HNSW vector search with Azure's BM25 lexical engine and cross-attentional Semantic Ranker.
- **Model Inference**: Gemini API calls in `agent.py` swap directly to `azure-identity` and `openai.AzureOpenAI`.
- **Identity & Security**: API keys stored in `.env` are replaced with **Microsoft Entra ID (Azure AD Managed Identities)** and secrets stored in **Azure Key Vault**.
- **Enterprise Client**: The Web UI can be embedded directly into **DeltaV Live HMI** operator consoles via Microsoft WebView2 controls or published as an enterprise **Microsoft Teams Bot** via Bot Framework SDK.

For complete Azure ARM templates, Bicep definitions, and Semantic Kernel code samples, refer to:
- [`AZURE_ENTERPRISE_ARCHITECTURE.md`](AZURE_ENTERPRISE_ARCHITECTURE.md)
- [`BUILD_AND_AZURE_GUIDE.md`](BUILD_AND_AZURE_GUIDE.md)

---

## 10. Repository Codebase Map

```
EsiGen/
|-- .env.example                                      # Environment variables template (includes ESIGEN_AUTH_SECRET & ADMIN_EMAILS)
|-- .gitignore                                         # Git ignore configuration
|-- Dockerfile                                         # Production container image for FastAPI/Uvicorn
|-- .dockerignore                                      # Docker build context exclusions
|-- .github/workflows/ci.yml                           # GitHub Actions CI pipeline (syntax checks & Docker build)
|-- README.md                                          # Developer Architecture and Implementation Guide
|-- requirements.txt                                   # Python dependencies list
|-- Start_Emerson_Agent.bat                            # Windows one-click batch launcher
|
|-- server.py                                          # FastAPI application, RBAC Auth, SSE streaming, cloud sessions & admin telemetry
|-- agent.py                                           # RAG brain, Azure Foundry + Cosmos DB retrieval, guardrails
|-- test_suite.py                                      # 6-case automated integration test suite
|-- evaluate_rag.py                                    # 30-question RAG evaluation suite & Foundry dataset exporter
|
|-- build_vector_db.py                                 # Local ChromaDB vector database build script
|-- migrate_to_cosmos.py                               # Migrates local ChromaDB chunks & vectors to Azure Cosmos DB
|-- reembed_azure_cosmos.py                            # Re-embeds 2,025 chunks with Foundry text-embedding-3-large
|-- ingest_pipeline.py                                 # Document ingestion & extraction pipeline
|-- embed_and_index_pipeline.py                        # Batch embedding & ChromaDB indexing pipeline
|
|-- emerson_vector_db/                                 # Persistent ChromaDB vector database
|   |-- chroma.sqlite3                                 # SQLite metadata index
|   +-- [uuid]/                                        # HNSW binary vector graphs
|
|-- emerson_products_knowledge_base/                   # Curated technical knowledge repository
|   |-- catalog.json                                   # Master catalog manifest
|   |-- energy_transportation_solutions/               # FB3000, S600+, SCADA, GC documentation
|   +-- midstream_software_solutions/                  # PipelineManager, PipelineStudio documentation
|
|-- static/                                            # Front-end workstation client
|   |-- index.html                                     # 3-panel Copilot web layout & Sign-In/Sign-Up modal
|   |-- admin.html                                     # RBAC-protected Admin Telemetry & Visitor Audit Log dashboard
|   |-- style.css                                      # Emerson corporate stylesheet & auth modal styles
|   |-- app.js                                         # Client state, auth, CSV export, PDF #page=N citations & scroller feed
|   +-- images/                                        # Emerson corporate logos & product schematics
|
+-- Documentation, Evaluation & Mentor Reports:
    |-- ESIGEN_COMPLETE_TECHNICAL_GUIDE.md             # Master Technical Guide (Settings, Flows, Files, Pipeline, APIs)
    |-- EVALUATION_REPORT.md                           # 30-Question Automated RAG Benchmark Report (90.0% Pass Rate)
    |-- foundry_eval_dataset.jsonl                     # Evaluation dataset formatted for Microsoft Foundry Evaluate
    |-- INTERNSHIP_PROJECT_REPORT.md                   # Formal Internship Project Report
    |-- FULL_PROJECT_ARCHITECTURE.md                   # End-to-end System Architecture & Sequence Diagrams
    |-- AZURE_ENTERPRISE_ARCHITECTURE.md                # Microsoft Cloud & AI Blueprint
    +-- BUILD_AND_AZURE_GUIDE.md                        # Complete Build & Azure Deployment Guide
```

---

## 11. Development Guidelines and Contributing

### 11.1 Code Conventions
- Follow **PEP 8** style guidelines for all Python code.
- Always include type hints on FastAPI request/response models.
- Avoid introducing external front-end compilation steps (keep JavaScript vanilla ES2022 to preserve immediate local workstation launchability).

### 11.2 Git Workflow
- Branch naming convention: `feat/<feature-name>`, `fix/<bug-name>`, or `docs/<doc-update>`.
- Commit message format: Follow Conventional Commits (e.g., `feat: ...`, `fix: ...`, `docs: ...`, `refactor: ...`).
- Never commit `.env` or files containing live API credentials (enforced by `.gitignore`).

---

## License and Confidentiality
Developed for internal technical evaluation and engineering acceleration at **Emerson Automation Solutions**. All referenced product trademarks, logos, schematics, and brochures are the intellectual property of Emerson Electric Co.
