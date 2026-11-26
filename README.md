# EMERSON EsiGen — AI-Powered Technical Product Specialist

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-004B87?logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-Vector%20Store-FF6F00)](https://trychroma.com)
[![Google Gemini](https://img.shields.io/badge/Google%20Gemini-2.5%20Flash-4285F4?logo=google&logoColor=white)](https://ai.google.dev/)
[![Microsoft Azure Ready](https://img.shields.io/badge/Microsoft%20Azure-Enterprise%20Ready-0078D4?logo=microsoftazure&logoColor=white)](https://azure.microsoft.com/)
[![License](https://img.shields.io/badge/Emerson-Internal%20Engineering-004B87)](https://www.emerson.com)

**EsiGen** (*Emerson Solutions & Systems Intelligent Generation*) is an enterprise-grade AI technical product advisor and Retrieval-Augmented Generation (RAG) assistant developed for **Emerson Automation Solutions**.

It bridges complex engineering documentation into an interactive, zero-hallucination conversational interface, providing instant answers, canonical specification sheet citations, and authentic architectural schematics across Emerson's core industrial domains:
1. **Midstream Software Solutions**: DeltaV PipelineManager™ (RTTM analytical leak detection, rupture detection, optimization), DeltaV PipelineStudio™ (transient & steady-state hydraulic simulation), SchedulingManager, and TerminalManager.
2. **Energy Transportation Solutions**: DeltaV™ FB3000 Remote Terminal Unit (RTU), FloBoss™ S600+ Custody Flow Computer, ROC800 Series, OpenEnterprise SCADA telemetry host, and Rosemount Gas Chromatographs (370XA / 700XA).

---

## 🌟 Key Features

- **Strict Zero-Hallucination Guardrails**: Directed prompt architecture guarantees that answers are synthesized exclusively from verified Emerson publications. Unknown parameters (e.g. unverified pinouts, fictitious ratings) are never extrapolated.
- **Continuous Brochures & Docs Scroller**: The right-side documentation panel maintains a continuous history feed (`Inquiry #1`, `Inquiry #2`, etc.) so engineers can scroll back to review past drawings and literature.
- **Collapsible Source Drawer**: Shows the single most relevant official document card directly while collapsing additional citations under a `▾ View X more sources` toggle drawer to preserve vertical density.
- **Reverse-Chronological Contextual Memory**: Traverses multi-turn history starting from the immediate prior turn ($N-1$), resolving relative pronouns (*"tell me more"*, *"what are its protocols"*, *"what is its accuracy"*) without reverting to initial session topics.
- **Persistent Local Vector Store**: Indexes **2,025 chunks** with HNSW cosine distance in local ChromaDB backed by 17+ official technical PDFs and data sheets.
- **Multi-Key Quota Resilience**: Automatic key rotation pool cycling across multiple Gemini API keys with exponential backoff on `HTTP 429` rate limits.
- **Authentic Emerson Workstation UI**: 3-panel Copilot workstation built with Emerson's corporate palette (`#004B87` Navy, `#00A859` Green, `#0B1727` Dark Sidebar), responsive layouts, and `localStorage` session state persistence.

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10, 3.11, or newer.
- A free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/).

### 2. Installation
Clone the repository and install dependencies:
```bash
git clone https://github.com/your-username/EsiGen.git
cd EsiGen

# Create virtual environment (optional but recommended)
python -m venv venv
venv\Scripts\activate   # On Windows
# source venv/bin/activate # On Linux/macOS

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Copy the template environment file and add your Gemini API key:
```bash
cp .env.example .env
```
Edit `.env`:
```env
GEMINI_API_KEY=your_actual_gemini_api_key_here
```

### 4. Running the Application

**Option A: Windows Batch Launcher (One-Click)**:
Double-click `Start_Emerson_Agent.bat` or run in terminal:
```cmd
Start_Emerson_Agent.bat
```

**Option B: Manual Command Line**:
```bash
python -m uvicorn server:app --host 127.0.0.1 --port 8000
```
Open your browser and navigate to **`http://localhost:8000`**.

---

## 🧪 Automated Verification & Test Suite

Run the built-in automated test suite to verify hardware specification retrieval, software algorithm querying, pronoun follow-ups, and anti-hallucination filters:
```bash
python test_suite.py
```

---

## 📁 Repository Structure

```
EsiGen/
├── .env.example                                      # Environment variables template
├── .gitignore                                         # Git ignore configuration
├── README.md                                          # Project overview & documentation
├── requirements.txt                                   # Python dependencies
├── Start_Emerson_Agent.bat                            # Windows one-click launcher
│
├── server.py                                          # FastAPI asynchronous web service
├── agent.py                                           # Agentic RAG brain, memory & guardrails
├── test_suite.py                                      # Automated test suite
│
├── build_vector_db.py                                 # Vector database build script
├── ingest_pipeline.py                                 # Document ingestion & parsing pipeline
├── embed_and_index_pipeline.py                        # Multi-stage embedding & indexing pipeline
│
├── emerson_vector_db/                                 # Persistent ChromaDB vector database
│   ├── chroma.sqlite3                                 # SQLite metadata database
│   └── ...                                            # HNSW index binary files
│
├── emerson_products_knowledge_base/                   # Primary technical knowledge repository
│   ├── catalog.json                                   # Document catalog manifest
│   ├── energy_transportation_solutions/               # FB3000, FloBoss, SCADA, GC documentation
│   └── midstream_software_solutions/                  # PipelineManager, PipelineStudio documentation
│
├── data/                                              # Ingestion source data
│   └── emerson_midstream/
│       ├── downloaded_pdfs/                           # 17+ official Emerson technical publications
│       ├── markdown_pages/                            # Structured Markdown specification sheets
│       └── chunks.jsonl                               # Exported chunks with metadata
│
├── static/                                            # Front-end workstation assets
│   ├── index.html                                     # 3-panel Copilot web portal
│   ├── style.css                                      # Emerson corporate design stylesheet
│   ├── app.js                                         # Client state, scroller feed & history manager
│   └── images/                                        # Official Emerson logos & product schematics
│
└── Technical Documentation / Mentor Reports:
    ├── INTERNSHIP_PROJECT_REPORT.md                   # Formal Internship Project Report
    ├── FULL_PROJECT_ARCHITECTURE.md                   # Full System Architecture & Sequence Diagrams
    ├── MICROSOFT_ENTERPRISE_ARCHITECTURE_AND_ALTERNATIVES.md # Microsoft Cloud & AI Blueprint
    └── STEP_BY_STEP_BUILD_GUIDE_AND_MICROSOFT_IMPLEMENTATION.md # Complete Build Guide
```

---

## 📚 Technical Documentation & Mentor Deliverables

Comprehensive engineering documentation prepared for Emerson Automation Solutions:
- **[Internship Project Report](INTERNSHIP_PROJECT_REPORT.md)**: Formal executive summary, project objectives, knowledge base inventory, and results.
- **[Full Project Architecture](FULL_PROJECT_ARCHITECTURE.md)**: End-to-end multi-layer architecture, sequence diagrams, and guardrail mechanisms.
- **[Microsoft Enterprise Architecture & Alternatives](MICROSOFT_ENTERPRISE_ARCHITECTURE_AND_ALTERNATIVES.md)**: Complete mapping of every model, library, and framework to the Microsoft Azure enterprise ecosystem (Azure OpenAI, Azure AI Search, Semantic Kernel, Fluent UI, Teams Bot, DeltaV Live).
- **[Step-by-Step Build Guide](STEP_BY_STEP_BUILD_GUIDE_AND_MICROSOFT_IMPLEMENTATION.md)**: Recipe of how current EsiGen was built from scratch and the step-by-step Azure migration guide.

---

## 🛡️ License & Confidentiality
Developed for internal technical exploration at **Emerson Automation Solutions**. Technical brochures and data sheets referenced are copyrighted by Emerson Electric Co.

