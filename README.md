# Emerson EsiGen: Developer Architecture and Implementation Guide

[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.14-004B87?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-0.5+-FF6F00)](https://trychroma.com)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-2.5%20Flash-4285F4?logo=google&logoColor=white)](https://ai.google.dev/)
[![Microsoft Azure Ready](https://img.shields.io/badge/Microsoft%20Azure-Enterprise%20Ready-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/)
[![Build Status](https://img.shields.io/badge/Test%20Suite-6%2F6%20Passing-brightgreen)](#8-testing-and-verification-framework)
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

| Layer | Technology | Version / Specification | Role in System |
| :--- | :--- | :--- | :--- |
| **Backend Runtime** | Python | 3.10 to 3.14 (Tested on 3.11, 3.14) | Core language runtime |
| **Web Server** | FastAPI / Uvicorn | FastAPI >= 0.110.0, Uvicorn >= 0.28.0 | Asynchronous REST API, static asset mounting |
| **Vector Store** | ChromaDB | >= 0.5.0 | Persistent local HNSW vector index in SQLite/binary files |
| **Embeddings Model** | Gemini Embedding 2 | `models/gemini-embedding-2` (3072-dim) | Dense vector representations for queries & chunks |
| **Generative LLM** | Gemini 2.5 Flash | `gemini-2.5-flash` (Fallbacks: 3.8, 1.5) | Grounded response synthesis under strict system prompt |
| **Document Parser** | PyPDF / BeautifulSoup4 | `pypdf >= 4.0.0`, `bs4 >= 4.12.0` | Layout-aware extraction from multi-column technical PDFs |
| **Front-End Client** | Vanilla JavaScript / HTML5 | ECMAScript 2022, CSS Grid/Flexbox | 3-panel Copilot workstation, continuous scroller, zero build step |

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
   Populate `.env` with your API key:
   ```ini
   # Primary API key for Gemini models
   GEMINI_API_KEY=AIzaSy...your_gemini_api_key_here

   # Optional: Secondary keys for automated round-robin rotation on HTTP 429 quota exhaustion
   GEMINI_API_KEY_1=AIzaSy...secondary_key_1
   GEMINI_API_KEY_2=AIzaSy...secondary_key_2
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
   - Inquiry history list with session switching.
   - Quick inquiry buttons for prominent products.
   - Domain catalog navigation tabs.
2. **Center Viewport (`#main-chat`)**:
   - Streaming conversational bubble stream.
   - Interactive prompt input bar with keyboard shortcuts (Enter to send, Shift+Enter for multiline).
   - Guardrail and confidence badges.
3. **Right Sidebar (`#media-panel` / "Brochures & Docs")**:
   - **Continuous Scroller Feed**: Each user query appends a new turn card (`Inquiry #1`, `Inquiry #2`, etc.) rather than overwriting past turns. Users can scroll through all previous inquiries to review earlier schematics or document downloads.
   - **Collapsible Source Drawer**: The primary most relevant specification sheet is shown expanded; supplementary citations are grouped under a toggleable `▾ View X more sources` drawer.
   - **High-Resolution Schematics**: Dynamically displays hardware controllers (FB3000 RTU backplane, FloBoss S600+ metering rack) and software topology diagrams.

### 6.2 Client-Side State Management (`static/app.js`)
- `conversationHistory`: Array of `{ role: "user" | "assistant", content: string }` passed with every `/api/chat` request to maintain conversational context.
- `inquiryCount`: Incremental counter tracking independent turns in the right-side scroller feed.
- `localStorage`: Persists conversation sessions across browser refreshes.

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

### 7.3 Featured Products
```http
GET /api/featured-products
```
**Response (200 OK)**:
Returns a JSON array of curated quick-start product cards with pre-filled engineering inquiries.

---

## 8. Testing and Verification Framework

The automated verification suite resides in `test_suite.py`. It runs without external network dependencies beyond the configured model endpoint.

### 8.1 Running the Test Suite
```bash
python test_suite.py
```

### 8.2 Test Suite Execution Details

```
================================================================================
EMERSON AUTOMATION SOLUTIONS - AGENT VERIFICATION & TEST SUITE
================================================================================

[Agent Ready] Connected to ChromaDB. Total indexed chunks: 2025
Building in-memory product index...
Product index ready with 2025 chunks.

Running TEST-1: Hardware Technical Specs (DeltaV FB3000 RTU) ...
   -> PASS (Found: FB3000, controller, I/O, DNP3, firmware)

Running TEST-2: Software Algorithms (DeltaV PipelineManager Leak Detection) ...
   -> PASS (Found: PipelineManager, RTTM, transient, leak)

Running TEST-3: Pipeline Simulation (PipelineStudio Hydraulic Simulator) ...
   -> PASS (Found: PipelineStudio, hydraulic, simulation, transient)

Running TEST-4: Guardrail Filter: Out-of-Scope Query ...
   -> PASS (Correctly triggered Guardrail Notice)

Running TEST-5: Anti-Hallucination: Fictitious Specifications ...
   -> PASS (Model correctly declined unverified quantum encryption feature)

Running TEST-6: Conversational Follow-up: 'tell me more' ...
   -> PASS (Found: S600, flow, custody)

================================================================================
ALL 6 TESTS PASSED SUCCESSFULLY!
================================================================================
```

### 8.3 How to Add New Automated Tests
In `test_suite.py`, append new test objects to the `test_cases` list:
```python
{
    "id": "TEST-7",
    "name": "Gas Chromatograph Energy Billing Analysis",
    "query": "What are the analytical capabilities of Rosemount 370XA Gas Chromatograph?",
    "expected_keywords": ["370XA", "C6+", "heating value", "chromatograph"],
    "expect_guardrail": False
}
```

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
- [`MICROSOFT_ENTERPRISE_ARCHITECTURE_AND_ALTERNATIVES.md`](file:///c:/Users/saiva/Downloads/EsiGen/MICROSOFT_ENTERPRISE_ARCHITECTURE_AND_ALTERNATIVES.md)
- [`STEP_BY_STEP_BUILD_GUIDE_AND_MICROSOFT_IMPLEMENTATION.md`](file:///c:/Users/saiva/Downloads/EsiGen/STEP_BY_STEP_BUILD_GUIDE_AND_MICROSOFT_IMPLEMENTATION.md)

---

## 10. Repository Codebase Map

```
EsiGen/
|-- .env.example                                      # Environment variables template
|-- .gitignore                                         # Git ignore configuration
|-- README.md                                          # Developer Architecture and Implementation Guide
|-- requirements.txt                                   # Python dependencies list
|-- Start_Emerson_Agent.bat                            # Windows one-click batch launcher
|
|-- server.py                                          # FastAPI application entrypoint & static routes
|-- agent.py                                           # RAG brain, vector retrieval, intent & guardrails
|-- test_suite.py                                      # 6-step automated test suite
|
|-- build_vector_db.py                                 # Vector database build script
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
|   |-- index.html                                     # 3-panel Copilot web layout
|   |-- style.css                                      # Emerson corporate stylesheet
|   |-- app.js                                         # Client state, scroller feed & history manager
|   +-- images/                                        # Emerson corporate logos & product schematics
|
+-- Documentation & Mentor Reports:
    |-- INTERNSHIP_PROJECT_REPORT.md                   # Formal Internship Project Report
    |-- FULL_PROJECT_ARCHITECTURE.md                   # End-to-end System Architecture & Sequence Diagrams
    |-- MICROSOFT_ENTERPRISE_ARCHITECTURE_AND_ALTERNATIVES.md # Microsoft Cloud & AI Blueprint
    +-- STEP_BY_STEP_BUILD_GUIDE_AND_MICROSOFT_IMPLEMENTATION.md # Complete Build Guide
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
