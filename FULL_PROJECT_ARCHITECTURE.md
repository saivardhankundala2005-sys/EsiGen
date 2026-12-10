# Emerson EsiGen — Full Project Architecture & System Design
## Complete Technical Specification of the AI Product Knowledge Assistant

**Document Reference**: `ESI-GEN-SYSARCH-2026`  
**System Name**: **EsiGen** (*Emerson Solutions & Systems Intelligent Generation*)  
**Organization**: Emerson Automation Solutions  
**Focus Portfolios**: Midstream Software Solutions & Energy Transportation Solutions  
**Version**: 5.0 Production Architecture (Microsoft Foundry + Azure Cosmos DB)  
**Date**: December 2026  

---

## 1. High-Level System Architecture

EsiGen is designed as an asynchronous, multi-tiered **Retrieval-Augmented Generation (RAG)** platform running natively on **Microsoft Foundry** (`gpt-oss-120b` + `text-embedding-3-large`) and **Azure Cosmos DB for NoSQL** (`diskANN` vector search + cloud session/feedback persistence), with configurable local fallback to ChromaDB and Google Gemini. It couples a layout-aware document ingestion pipeline, a product-filtered hybrid retrieval engine (`top_k=8`), real-time SSE token streaming, and an authentic 3-panel corporate workstation front-end.

```mermaid
flowchart TB
    subgraph ClientLayer["1. Client / Presentation Layer (Browser: localhost:8000)"]
        Sidebar["Left Sidebar:<br/>Cloud-Synced Session History & Fast Inquiries"]
        ChatStream["Center Viewport:<br/>SSE Streaming Chat & Clickable Citations"]
        Inspector["Right Sidebar:<br/>Topic-Grouped Brochures & Docs Scroller"]
        StateMgr["Client State Manager:<br/>LocalStorage + Cloud Sync"]
        Sidebar <--> StateMgr
        ChatStream <--> StateMgr
        Inspector <--> StateMgr
    end

    subgraph APILayer["2. API Gateway & Web Server (FastAPI + Uvicorn)"]
        Router["FastAPI Application Router"]
        StaticRoute["Static Files & Knowledge Base Mount<br/>(/static, /knowledge_base)"]
        HealthEp["Health Endpoint<br/>GET /api/health"]
        ChatEp["Chat & SSE Stream Endpoints<br/>POST /api/chat & /api/chat/stream"]
        ActivityEp["Cloud Session & Feedback Routes<br/>(/api/sessions, /api/feedback)"]
        Router --> StaticRoute
        Router --> HealthEp
        Router --> ChatEp
        Router --> ActivityEp
    end

    subgraph AgentLayer["3. Agentic Brain & Orchestrator (agent.py)"]
        QueryNorm["Query Normalizer & Spell Fixer"]
        TurnMemory["Reverse-Chronological Multi-Turn Memory<br/>(Turn N-1 First)"]
        IntentClassifier["Intent & Follow-Up Classifier<br/>(is_followup_query)"]
        GuardrailFilter["Domain Boundary & Guardrail Filter<br/>(Azure: 0.42 | Gemini: 0.58)"]
        HybridEngine["Product-Filtered Hybrid Retrieval<br/>(Cosine VectorDistance + Spec Overlap Boost)"]
        CanonicalResolver["Canonical Document Title Resolver<br/>(Verified D301/D352 IDs & Deduplication)"]
        PromptSynth["Zero-Hallucination Prompt Synthesizer<br/>(+ Stream & Evidence Tag Scrubber)"]
    end

    subgraph StorageLayer["4. Cloud & Local Vector / Activity Stores"]
        CosmosVec["Azure Cosmos DB: 'esigen_db.emerson_chunks'<br/>(2,025 Vectors, 3072-dim, DiskANN Cosine, 400 RU/s)"]
        CosmosAct["Azure Cosmos DB: 'esigen_db.esigen_activity'<br/>(Cloud Sessions & Feedback, 400 RU/s)"]
        ChromaFallback["Local ChromaDB Fallback<br/>(emerson_vector_db/, 2,025 Chunks)"]
        DocRepo["Document Repository<br/>(Official PDFs & Markdown Hubs)"]
    end

    subgraph ModelLayer["5. Microsoft Foundry & Fallback Model Layer"]
        EmbedModel["Embedding Engine<br/>Azure text-embedding-3-large (3072-dim)<br/>(Fallback: Gemini Embedding 2)"]
        GenModel["Generation & Streaming Engine<br/>Microsoft Foundry gpt-oss-120b (SSE)<br/>(Fallback: Gemini Key Rotation Pool)"]
    end

    %% Flow connections
    ChatStream -->|"POST /api/chat/stream"| ChatEp
    StateMgr <-->|"Sync Sessions & Feedback"| ActivityEp
    ActivityEp <--> CosmosAct
    ChatEp --> QueryNorm
    QueryNorm --> TurnMemory
    TurnMemory --> IntentClassifier
    IntentClassifier --> HybridEngine
    HybridEngine <-->|"VectorDistance() Query"| CosmosVec
    HybridEngine -.->|"Local Fallback"| ChromaFallback
    HybridEngine --> GuardrailFilter
    GuardrailFilter --> CanonicalResolver
    CanonicalResolver --> PromptSynth
    PromptSynth -->|"Grounded Context + Prompt"| GenModel
    GenModel -->|"SSE Token Stream"| ChatEp
    ChatEp -->|"SSE { meta, token, done }"| ChatStream
    ChatStream -->|"Updates UI & Topic-Grouped Inspector"| Inspector
```

---

## 2. Layer-by-Layer Detailed Technical Breakdown

---

### Layer 1: Client & Presentation Layer (Front-End)
The front-end is built as a zero-dependency, ultra-fast, responsive 3-panel enterprise engineering workstation matching Emerson's official design system (`#004B87` Emerson Navy, `#00A859` Accent Green, `#0B1727` Dark Corporate Sidebar).

1. **Left Sidebar (`appSidebar`)**:
   - **Session Manager**: Supports multi-session management with create (`+ New Chat`), delete (`✕`), and instantaneous session switching.
   - **Search Filter**: Real-time filtering of past inquiries via instant client-side substring matching.
   - **Product Explorer**: One-click quick chips that prefill technical queries for key equipment (DeltaV FB3000 RTU, FloBoss S600+, PipelineManager, PipelineStudio, OpenEnterprise SCADA, Rosemount GC).
2. **Center Chat Viewport (`chatViewport`)**:
   - **Welcome Hero**: Clean Emerson branding mark with properly cased `EsiGen` agent pill.
   - **Markdown Rendering**: Powered by `Marked.js` to render tables, ordered specification lists, bold technical attributes, and code blocks.
   - **Assistant Action Bar**:
     - `Copy`: One-click clipboard copy of verified technical answers.
     - `Export CSV`: One-click structured specification table export to `.csv`.
     - `Brochures & Documents (N)`: Triggers automatic scroll in the right panel directly to the cited documentation for that turn (with PDF `#page=N` deep-linking).
     - `Helpful? 👍 / 👎`: Real-time user feedback telemetry attributed to the signed-in user.
   - **Authentication & Profile Controls**:
     - `#authModal` Sign-In / Create Account overlay on startup and `#userProfileFooter` in the left sidebar showing user initials, work email, and Sign Out button.
     - Dedicated `/admin` dashboard (`static/admin.html`) protected by RBAC (`ADMIN_EMAILS`) for KPIs, Top Products, Feedback Audit Log, and Visitor & Sign-In Audit Log.
3. **Right Sidebar: Continuous Brochures & Docs Scroller (`appInspector`)**:
   - **Smart Topic-Grouped Brochures & Docs Scroller (`appInspector`)**:
     - **Same-Topic Image Persistence**: When consecutive queries continue on the same product topic (`upsertOrAppendInspectorTurn`), the existing product image stays constant while `OFFICIAL BROCHURES & MANUALS` updates only if the cited document signature changes.
     - **New-Topic Append**: Switching to a different Emerson product appends a new block below with the new product schematic and sources, keeping earlier blocks scrollable.
     - **Out-of-Scope Isolation**: Unverified guardrail notices preserve the active product panel without inserting unrelated fallback images.
     - **Collapsible Sources Drawer**: Displays 1 main specification sheet and collapses extra citations (`2, 3, 4...`) inside an `extra-sources-drawer` toggle.
4. **Dual State Persistence**:
   - Synchronizes per-user sessions, user accounts, visit logs, and thumbs-up/down feedback to **Azure Cosmos DB (`esigen_activity`)** alongside user-scoped browser `localStorage` caching.

---

### Layer 2: API Gateway & Network Interface Layer (`server.py`)
Built on **FastAPI** and served via **Uvicorn** (ASGI), including `CosmosActivityStore` for cloud persistence and zero-dependency PBKDF2-SHA256 / HMAC-SHA256 authentication:

1. **Endpoints**:
   - `GET /`: Serves the primary workstation portal `index.html`.
   - `GET /admin`: Serves the RBAC-protected Admin Telemetry & Visitor Audit Log dashboard (`admin.html`).
   - `GET /api/health`: Health probe reporting readiness, indexed chunks (`2,025`), active `llm_provider` (`azure`), `embed_provider` (`azure`), `vector_store` (`cosmos`), and `cloud_sessions_enabled` (`true`).
   - `POST /api/auth/signup`, `POST /api/auth/login`, `GET /api/auth/me`: User registration, credential verification, bearer token issuance (signed with `ESIGEN_AUTH_SECRET`), and visit audit logging.
   - `POST /api/chat` & `POST /api/chat/stream`: Synchronous and Server-Sent Events (`text/event-stream`) inference routes (`top_k: 8`).
   - `GET /api/sessions`, `POST /api/sessions`, `DELETE /api/sessions/{session_id}`: Per-user cloud chat history CRUD backed by Cosmos DB.
   - `POST /api/feedback` & `GET /api/feedback/summary`: Thumbs-up/down feedback persistence and audit summary in Cosmos DB.
   - `GET /api/admin/analytics`: RBAC-protected (`401`/`403` enforced against `ADMIN_EMAILS`) analytics endpoint returning user/visit counts, sessions, feedback logs, and top queried products.
   - `/static` & `/knowledge_base`: Static UI assets and direct PDF/Markdown specification downloads.
2. **CORS & Middleware**: Configured with permissive local origins to support cross-origin testing across local developer environments and embedded WebView2 containers.

---

### Layer 3: Agentic Brain & Orchestrator (`agent.py`)
The intelligent core of EsiGen contains deterministic logic and anti-hallucination guardrails:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                              AGENTIC ORCHESTRATION PIPELINE                            │
│                                                                                        │
│   Incoming Query ──► [1. Normalizer] ──► [2. Pronoun & Follow-up Resolver]             │
│                                                        │                               │
│   Verified Answer ◄── [5. Gemini LLM] ◄── [4. Guardrail] ◄── [3. Hybrid Retrieval]     │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

1. **Query Normalizer (`normalize_query`)**:
   - Resolves industrial typos and common misspellings (e.g. `flowboss` $\to$ `FloBoss`, `stream traps` $\to$ `steam traps`).
2. **Contextual Continuity & Follow-Up Resolver (`detect_active_product`, `is_followup_query`)**:
   - **Reverse Chronological Traversal**: Inspects prior conversation history starting strictly at the most recent turn (Turn $N-1$ first).
   - **Pronoun Substitution**: Detects relative pronouns (*"it"*, *"its"*, *"the system"*, *"the unit"*, *"the controller"*) and feature inquiries (*"tell me more"*, *"what is its accuracy"*). Automatically replaces ambiguous terms with the active Emerson product (e.g., *"What is its accuracy?"* $\to$ *"What is FloBoss S600+ accuracy?"*).
3. **Hybrid Retrieval with Product Keyword Prioritization**:
   - Combines semantic vector similarity from ChromaDB with exact-match keyword matching across 16 canonical product families (`PRODUCT_KEYWORDS`).
   - Prioritizes technical specification sheets (`.md` / `spec`) over general marketing whitepapers.
4. **Strict Domain Boundary Guardrail (`MIN_SIMILARITY_THRESHOLD = 0.58`)**:
   - If an inquiry falls outside Emerson's Midstream Software or Energy Transportation portfolios (e.g., general world knowledge, entertainment, unrelated coding), EsiGen blocks execution and triggers an authoritative out-of-scope guidance message.
5. **Canonical Title & Citation Resolver (`resolve_canonical_doc_title`)**:
   - Eliminates raw internal filenames (`Page 4 Part 4`, `d301862x012.pdf`).
   - Maps document IDs to official Emerson publication titles (e.g., `D301862X012` $\to$ *DeltaV™ FB3000 Remote Terminal Unit (RTU) Data Sheet*).
   - Deduplicates citations so users never see repeated entries for the same publication.

---

### Layer 4: Vector Storage & Hybrid Retrieval Layer (`emerson_vector_db`)
1. **Engine**: **ChromaDB** running persistent HNSW (Hierarchical Navigable Small World) vector indexing over local SQLite.
2. **Collection**: `emerson_product_catalog` containing **2,025 indexed chunks**.
3. **Distance Metric**: **Cosine Similarity** ($\text{Cosine Distance} = 1.0 - \text{Cosine Similarity}$).
4. **Embedding Cache (`embeddings_cache.json`)**:
   - A 122MB local JSON cache storing precomputed 3072-dimensional vector arrays keyed by content hash.
   - Guarantees instant sub-second retrieval without repeatedly querying external embedding APIs.

---

### Layer 5: Data Ingestion & Indexing Pipeline (`build_vector_db.py`, `ingest_pipeline.py`)

```
[Official Emerson Web Hubs & 17+ Technical PDFs]
                       │
                       ▼
          [pypdf Layout-Aware Parser]
                       │
                       ▼
        [Section & Sliding Window Chunker]
  (600–900 characters per chunk, 150-char overlap)
                       │
                       ▼
        [Metadata Tagging & Schema Curation]
                       │
                       ▼
        [Batch Vectorization via Key Rotation]
                       │
                       ▼
         [ChromaDB Persistent Collection]
```

1. **Extraction**:
   - Utilizes `pypdf.PdfReader` to extract multi-column engineering documents.
   - Cleanses repetitive footers, copyright notices, and page artifacts.
2. **Chunking Strategy**:
   - Chunks are sized between 600 and 900 characters with 150-character contextual overlaps.
   - Headers (`#`, `##`, `###`) are retained to keep parent section context alive across split boundaries.
3. **Chunk Metadata Schema**:
   ```json
   {
     "chunk_id": "midstream_d351555x012_p04_c02",
     "doc_id": "d351555x012",
     "title": "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)",
     "product_suite": "DeltaV PipelineStudio",
     "sub_module": "Hydraulic Simulation",
     "doc_type": "Data Sheet",
     "category": "Midstream Software Solutions",
     "source_file": "midstream_software_solutions/product_details/pipelinestudio.md",
     "url": "/knowledge_base/midstream/pipelinestudio.pdf"
   }
   ```

---

### Layer 6: Foundation Models & Key Rotation Pool
1. **Embedding Models**:
   - Primary: `models/gemini-embedding-2`
   - Fallback: `models/text-embedding-004`
2. **Generative LLM Models**:
   - Primary: `gemini-2.5-flash` (Optimized for speed, reasoning, and strict instruction adherence)
   - Fallback Tier 1: `gemini-1.5-flash`
   - Fallback Tier 2: `gemini-2.0-flash`
3. **Resilience & Key Rotation (`rotate_key`)**:
   - Manages a pool of multiple Gemini API keys loaded from `.env`.
   - Intercepts `HTTP 429 Too Many Requests` or `HTTP 503 Service Unavailable`.
   - Automatically shifts traffic to the next active key with exponential backoff (1.0s – 1.2s sleep), guaranteeing 100% uptime even under heavy testing.

---

## 3. End-to-End Query Lifecycle & Sequence Diagram

The sequence diagram below traces an incoming engineering question from keystroke to rendered response:

```mermaid
sequenceDiagram
    autonumber
    actor Engineer as Emerson Engineer
    participant UI as Front-End UI (app.js)
    participant API as FastAPI Server (server.py)
    participant Agent as Agent Orchestrator (agent.py)
    participant Chroma as ChromaDB Vector Store
    participant Gemini as Google Gemini LLM API

    Engineer->>UI: Types query: "what is the power requirement of FB3000 RTU?"
    UI->>UI: Appends user chat bubble & renders loading spinner
    UI->>API: POST /api/chat { query, history, top_k: 6 }
    
    API->>Agent: answer_query_detailed(query, history)
    Agent->>Agent: normalize_query() & is_followup_query()
    Agent->>Agent: detect_active_product() -> "DeltaV FB3000 RTU"
    
    Agent->>Chroma: Hybrid Query: vector search + exact product boost
    Chroma-->>Agent: Returns top 6 chunks with cosine similarities & metadata
    
    Agent->>Agent: Guardrail Check: similarity >= 0.58? (PASSED)
    Agent->>Agent: resolve_canonical_doc_title() & deduplicate citations
    Agent->>Agent: Assemble zero-hallucination prompt with grounded evidence
    
    Agent->>Gemini: POST generateContent (gemini-2.5-flash)
    Note over Agent,Gemini: Automatic API Key Rotation if HTTP 429
    Gemini-->>Agent: Returns verified technical answer
    
    Agent-->>API: JSON { answer, sources, source_details, active_product, confidence }
    API-->>UI: HTTP 200 OK
    
    UI->>UI: Removes loading spinner & renders Markdown response card
    UI->>UI: Appends new turn block to Right Sidebar History Scroller:
    Note over UI: 1. Inquiry #N Header<br/>2. FB3000 Product Schematic Card<br/>3. Main Source Card (D301862X012)<br/>4. Collapsed Extra Sources Drawer
    UI->>UI: Persists updated message thread to browser localStorage
    UI-->>Engineer: Instant interactive response with clickable brochure PDF links
```

---

## 4. Security, Guardrails & Anti-Hallucination Architecture

EsiGen implements a multi-layer defense against AI hallucinations and invalid data:

```
[User Query]
     │
     ▼
[Layer 1: Lexical Normalization] ──► Typo correction and synonym alignment
     │
     ▼
[Layer 2: Intent & Follow-up]    ──► Anchors relative pronouns to verified previous product
     │
     ▼
[Layer 3: Similarity Guardrail]  ──► Drops queries below 0.58 similarity threshold
     │
     ▼
[Layer 4: Category Filtering]    ──► Filters out irrelevant energy_solutions chunks
     │
     ▼
[Layer 5: Strict LLM Prompting]  ──► Zero-extrapolation rule + explicit negative answering
     │
     ▼
[Layer 6: Citation Dedup]        ──► Validates that citations exist in authentic documentation
```

### Key Guardrail Rules:
1. **Strict Zero-Hallucination Policy**:
   The LLM prompt contains the mandatory directive:
   > *"Answer using ONLY the verified facts, tables, and specifications present in the RETRIEVED EMERSON DOCUMENTS below. NEVER invent, assume, extrapolate, or guess any model numbers, pinouts, voltage ratings, pressure limits, protocol support, or certifications. If a specific parameter is not explicitly contained, state: 'The official Emerson documentation in the knowledge base does not specify [detail].'"*
2. **Context Isolation**:
   During retrieval, energy solutions and unrelated domains are filtered out, preventing midstream pipeline queries from pulling industrial boiler or steam trap documentation.
3. **Citation Integrity**:
   Every source link surfaced in the right-side inspector corresponds to a real, accessible technical document inside the `/knowledge_base/` filesystem.

---

## 5. Technology Stack Summary

| Layer | Technology | Version | Purpose in EsiGen |
|:---|:---|:---|:---|
| **Language Runtime** | Python | `3.10+ / 3.14` | Core backend execution runtime |
| **Web API Framework** | FastAPI | `0.110+` | Asynchronous REST API & SSE `StreamingResponse` |
| **ASGI Server** | Uvicorn | `0.28+` | Lightweight production web server |
| **Primary Cloud DB** | Azure Cosmos DB for NoSQL | `azure-cosmos 4.17+` | 3072-dim `diskANN` vector store (`400 RU/s`) & cloud activity (`400 RU/s`) |
| **Local Vector Fallback** | ChromaDB | `0.4+` | Local persistent HNSW vector database (`emerson_vector_db/`) |
| **PDF Extraction** | pypdf | `4.0+` | Multi-column PDF parsing & layout extraction |
| **Embedding Model** | Microsoft Foundry `text-embedding-3-large` | `/openai/v1` | 3072-dimensional semantic embeddings (Gemini Embedding fallback) |
| **Generation Model** | Microsoft Foundry `gpt-oss-120b` | `/openai/v1` | Primary generative & SSE streaming engine (Gemini fallback) |
| **Markup Parsing** | Marked.js | `12.0+` | Client-side Markdown-to-HTML + clickable `[DOC_ID]` citations |
| **Front-End Core** | HTML5 / CSS3 / Vanilla JS (ES2022) | Modern | 3-panel Copilot UI, SSE reader, topic-grouped scroller |
| **State Persistence** | Cosmos DB + Browser LocalStorage | Hybrid | Cross-session cloud history & feedback + instant local cache |
| **Evaluation Suite** | `test_suite.py` & `evaluate_rag.py` | Custom | 6-test integration suite (6/6) & 30-question RAG eval (90.0% pass) |

---
*Architecture document generated for Emerson Automation Solutions technical archives.*

