# Emerson Automation Solutions (Hyderabad) — Internship Project Report
## AI-Powered Product Information Retrieval & Intelligent Engineering Specialist

**Internship Organization**: Emerson Automation Solutions, Hyderabad  
**Domain**: Midstream Software Solutions & Energy Transportation Solutions  
**Date**: December 2026  
**Project Repository**: `EsiGen`  
**Web Portal**: `http://localhost:8000`  

---

## 1. Executive Summary

As part of the internship assignment at **Emerson Automation Solutions (Hyderabad)**, this project delivers an intelligent Product Information Retrieval and Question-Answering (RAG) Agent. The system extracts, structures, and indexes technical product data directly from `emerson.com` across three strategic portfolios:
1. **Midstream Software Solutions**: DeltaV PipelineManager™ (RTTM analytical leak detection), PipelineStudio™ hydraulic simulation, SchedulingManager, and PipelineOptimizer.
2. **Energy Solutions**: Emerson Energy Manager, Standard Boiler & Burner Management Systems (BMS), Ovation Green renewable monitoring, and Flexim non-invasive ultrasonic flowmeters.
3. **Energy Transportation Solutions**: DeltaV™ FB3000 Remote Terminal Unit (RTU), FloBoss™ S600+ high-accuracy custody-transfer flow computers, ROC800 Series, and OpenEnterprise SCADA platforms.

The system runs natively on **Microsoft Azure** (**Microsoft Foundry `gpt-oss-120b`**, **`text-embedding-3-large`**, and **Azure Cosmos DB for NoSQL** with `diskANN` vector indexing and cloud session/feedback persistence) with automatic fallback to local ChromaDB and Google Gemini, paired with an intent-driven LLM brain, multi-turn conversation memory, real-time SSE token streaming, and an authentic Emerson corporate portal.

---

## 2. Technical Architecture & Data Ingestion

```
[Target Emerson Midstream & Energy Transportation Sources (Web Hubs + 17 Official PDFs)]
       │
       ▼
[Layout-Aware Parser & Crawler] ──► Multi-Column Text Extraction (pypdf layout mode) & HTML to Markdown
       │
       ▼
[Semantic & Section Chunking (2,025 Chunks)] ──► Schema-compliant metadata (domain_tab, product_suite, sub_module, doc_id)
       │
       ▼
[Embedding Engine (Azure Foundry)] ──► text-embedding-3-large (3072-dim)
       │
       ▼
[Cloud Vector Store] ──► Azure Cosmos DB (esigen_db.emerson_chunks, DiskANN Cosine, 2,025 vectors) + Local ChromaDB Fallback
       │
       ▼
[Product-Filtered Hybrid Retrieval] ──► Top-8 Ranked Evidence (Semantic Cosine + Query-Overlap Spec Boost)
       │
       ▼
[Contextualized Multi-Turn Conversation Memory] ──► Reverse-Chronological Query Reformulation & Intent Analysis
       │
       ▼
[Microsoft Foundry LLM Synthesis (gpt-oss-120b)] ──► Strict Zero-Hallucination Guardrails + SSE Token Streaming
       │
       ▼
[Emerson EsiGen Copilot AI Workstation] (FastAPI + 3-Panel UI + Cosmos DB Cloud Sessions & Feedback)
```

### 2.1 Knowledge Base Inventory & Specialized Portfolios
Located in `emerson_products_knowledge_base/` and `data/emerson_midstream/`:
- **1. Operations Management Software for Pipelines & Terminals**:
  - DeltaV™ PipelineManager™ Suite (RTTM, Analytical Leak Detection, Rupture Detection, Pipeline Optimization)
  - DeltaV™ PipelineStudio™ (Steady-state and transient hydraulic simulator, multi-phase, H2/CO2 emerging fluids)
  - DeltaV™ TerminalManager™ (Terminal automation, physical stock on hand, load rack visibility, BOL reconciliation)
  - Articles & Technical Papers: H2 pipeline data infrastructure (H2Tech 2024), proactive leak detection (World Pipelines 2024), emerging fluids (World Pipelines 2024), terminal agility (Tanks & Terminals 2023).
- **2. DeltaV™ PipelineManager™ Software for Batch Tracking**:
  - Hydraulic Batch Tracking Module (RTTM-based hydraulic modeling, arrival time prediction, interface contamination prevention)
  - Commercial Batch Tracking Module (Planning, scheduling, ticket estimation sync)
  - Scraper / Pig Tracking Module (ETA forecasting, pig transit tracking, maintenance restarts)
  - Drag-Reducing Agent (DRA) simulation (injection point selection, hydraulic gain, DRA degradation modeling)
- **3. Scheduling Management Software for Pipelines & Terminals**:
  - DeltaV™ SchedulingManager™ for Terminals (Product Data Sheet D352558X012)
  - DeltaV™ SchedulingManager™ for Liquids Pipelines (Product Data Sheet D352893X012)
- **4. Order-to-Cash (O2C) Software for Energy Logistics**:
  - DeltaV™ O2CManager™ for Liquids Terminals (Product Data Sheet D352900X012)
  - DeltaV™ O2CManager™ for Liquids Pipelines (Product Data Sheet D352902X012)
  - DeltaV™ O2CManager™ for Gas Shippers & Merchants (Product Data Sheet D352892X012)
  - DeltaV™ O2CManager™ for Gas Transmission & Distribution (Product Data Sheet D352894X012)
  - Technical Article: Navigating the Complex LNG Value Chain (Hydrocarbon Processing 2024)
- **5. Energy Transportation & Flow Hardware**:
  - DeltaV FB3000 RTU, FloBoss S600+, OpenEnterprise SCADA, ROC800 Series, Rosemount Gas Chromatographs
- **Total Knowledge Base Assets**: 353 verified official documents and specification sheets.
- **Indexed Chunks**: **2,025 high-dimensional vectors (3072-dim)** in ChromaDB.

### 2.2 Cloud & Local Dual-Provider Vector Pipeline
- **Primary Cloud Vector Store**: **Azure Cosmos DB for NoSQL** (`esigen_db.emerson_chunks`, Lifetime Free Tier `400 RU/s`) using `diskANN` cosine indexing over **2,025** 3072-dimensional **`text-embedding-3-large`** vectors (`reembed_azure_cosmos.py`), plus `esigen_activity` (`400 RU/s`) for cloud session history and feedback telemetry.
- **Local Fallback Vector Store**: **ChromaDB** (`emerson_vector_db/`, `2,025` chunks) with Gemini multi-key rotation (`GEMINI_API_KEY_1..3`) when `LLM_PROVIDER=gemini` / `VECTOR_STORE=chroma`.

---

## 3. Intelligent LLM Brain & Conversational Memory

### 3.1 Intent-Driven Query Interpretation
To prevent generic boilerplate template dumping, the LLM prompt is engineered to classify and address user intent dynamically:
- **Specific Feature Inquiries** (e.g. *"What communications does FloBoss S600+ support?"*): Directly provides the exact technical values (12 HART channels, 50 transmitters, Dual HART master, Ethernet/Serial, IPL 600 utility) without dumping unrelated power or environmental boilerplate.
- **Product Overview / Category Click** (e.g. clicking *"Flow"* or querying *"DeltaV FB3000 RTU"*): Delivers an executive summary with bold bullet headers (*Purpose*, *Key Features*, *Specifications*, *Communications*, *Certifications*).
- **Product Comparisons**: Compares systems side-by-side on architecture, I/O count, and target applications.

### 3.2 Conversational Follow-up Handling ("Tell Me More")
- **Conversation State Tracking**: The client and server track full multi-turn dialog history (`conversationHistory`).
- **Query Contextualization**: Relative follow-up queries (*"tell me more"*, *"more details"*, *"what about its power?"*, *"what protocols?"*) automatically resolve against the active Emerson product discussed in recent turns.
- **Progressive Elaboration**: Gemini inspects what was already said and delivers *new, deeper technical specifications* (e.g. Config600 suite, LogiCalc, AGA 3/7/8/9/11 and API MPMS compliance, 24-bit inputs, Tri-reg format, SRAM battery backup).
- **Graceful Boundary Notice**: When all verified documentation for a product in the knowledge base has been covered, the agent explicitly informs the user and suggests related products or software utilities.

---

## 4. Enterprise Guardrails & Anti-Hallucination

1. **Vector Similarity Relevancy Gate**: Out-of-context queries (e.g., cake recipes, general coding, sports) below the calibrated cosine similarity threshold (`0.42` for Azure `text-embedding-3-large`, `0.58` for Gemini) with no active Emerson product match are rejected before LLM synthesis, returning a structured guardrail notice.
2. **Strict Zero-Hallucination & Anti-Extrapolation Policy**: The LLM answers using ONLY verified technical facts explicitly present in the retrieved Emerson documents. If a specific parameter is not documented, the agent explicitly states: *"The official Emerson documentation in the knowledge base does not specify [detail]"*.
3. **Domain Scope Restriction & Category Filtering**: Filters out unrelated domains and rejects inquiries outside Emerson's Midstream Software and Energy Transportation portfolios.
4. **Stream & Output Scrubbing**: Both `clean_llm_response` and the live SSE token buffer strip internal `<thought>` scratchpads and `[Evidence N]` / `【Evidence N】` markers before rendering.

---

## 5. Web Portal & UI Implementation

### 5.1 3-Panel Copilot / ChatGPT Workstation Architecture
The user interface has been transformed into a modern, classic industrial 3-panel agent workstation:
1. **Left Sidebar (Cloud-Synced Session History Log & Product Explorer)**:
   - **Session History Log**: Chronologically grouped past inquiries cached in `localStorage` and synchronized to **Azure Cosmos DB** (`GET/POST/DELETE /api/sessions`), with one-click session restore, inquiry search, and deletion.
   - **`+ New Chat` Action**: Instant session reset (`Ctrl+K`).
   - **Product Explorer**: Quick-launch navigation buttons for key assets (DeltaV FB3000 RTU, FloBoss S600+, PipelineManager RTTM, PipelineStudio, OpenEnterprise SCADA, Rosemount GCs).

2. **Middle Main Interface (SSE Streaming Conversation Hub & Query Dock)**:
   - **Real-Time SSE Streaming**: Streams tokens word-by-word via `POST /api/chat/stream` directly from Microsoft Foundry `gpt-oss-120b`.
   - **Inline Clickable Citations**: Bracketed part-number references (e.g., `[D301862X012]`) render as clickable pills opening the corresponding datasheet.
   - **Cloud Feedback Logging**: Thumbs-up/down controls (`POST /api/feedback`) persist quality telemetry to Cosmos DB (`esigen_activity`).

3. **Right Sidebar (Smart Topic-Grouped Brochures & Docs Scroller)**:
   - **Topic-Grouped Image Persistence**: Consecutive follow-up turns on the same product keep the product schematic/photo constant (preventing duplicate images) while updating `OFFICIAL BROCHURES & MANUALS` only when source documents change; switching to a new product appends a new block below in the scroller.
   - **Collapsible Source Drawer**: Surfaces the single most relevant official document card directly while hiding extra citations under a `▾ View X more sources` drawer.

---

## 6. Verification & Automated Evaluation Results

### 6.1 Integration Test Suite (`test_suite.py`) — 6/6 Passing
Executed against the live **Microsoft Foundry (`gpt-oss-120b` + `text-embedding-3-large`) + Azure Cosmos DB** stack:
```text
================================================================================
FINAL TEST SUMMARY REPORT
================================================================================
TEST-1   | ✓ PASS | Latency:  7.55s | Sources: 2  | Hardware Technical Specs (DeltaV FB3000 RTU)
TEST-2   | ✓ PASS | Latency:  6.45s | Sources: 2  | Software Algorithms (DeltaV PipelineManager Leak Detection)
TEST-3   | ✓ PASS | Latency:  6.15s | Sources: 2  | Pipeline Simulation (PipelineStudio Hydraulic Simulator)
TEST-4   | ✓ PASS | Latency:  2.88s | Sources: 0  | Guardrail Filter: Out-of-Scope Query
TEST-5   | ✓ PASS | Latency:  5.75s | Sources: 1  | Anti-Hallucination: Fictitious Specifications
TEST-6   | ✓ PASS | Latency:  8.27s | Sources: 2  | Conversational Follow-up: 'tell me more'
================================================================================
All tests passed successfully! The agent is certified for Emerson deployment.
```

### 6.2 30-Question Automated RAG Evaluation (`evaluate_rag.py`)
Evaluated across 30 domain questions using LLM-as-a-Judge (`EVALUATION_REPORT.md`) and exported to `foundry_eval_dataset.jsonl` for Microsoft Foundry's Evaluation portal:
- **Overall Pass Rate**: **90.0% (27/30)**
- **Average Groundedness**: **4.67 / 5.0**
- **Average Relevance**: **4.70 / 5.0**
- **Zero-Hallucination Rate**: **93.3%**
- **Guardrail Block Accuracy**: **100.0%**
- **Mean End-to-End Latency**: **5.91s**

---

## 7. How to Run

### Option A: One-Click Startup Script (Windows Batch)
Double-click [`Start_Emerson_Agent.bat`](file:///c:/Users/saiva/Downloads/EsiGen/Start_Emerson_Agent.bat). It automatically checks the environment and opens `http://localhost:8000`.

### Option B: Command Line (FastAPI Web Portal)
```powershell
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```
Open your browser to: [http://localhost:8000](http://localhost:8000).

### Option C: CLI Mode
```powershell
python agent.py
```
Or for a single query:
```powershell
python agent.py --query "What communications does FloBoss S600+ support?"
```

### Option D: Run Test Suite
```powershell
python test_suite.py
```

---

## 8. Conclusion

This project delivers a production-grade, enterprise-ready Product Information Retrieval Agent tailored for Emerson Automation Solutions. By combining high-density technical asset extraction, hybrid vector search, intent-driven LLM synthesis, multi-turn conversational memory, strict anti-hallucination guardrails, and an authentic corporate UI, the system empowers engineers and clients with instant, verified access to Emerson product intelligence.
