# Emerson EsiGen — Technical Stack & Microsoft Enterprise Alternatives
## Architectural Blueprint & Migration Guide for the Microsoft Cloud & AI Ecosystem

**Document Reference**: `ESI-GEN-MSFT-ARCH-2026-V2`  
**Target Enterprise**: Emerson Automation Solutions (Hyderabad / St. Louis)  
**Domains**: Midstream Software Solutions & Energy Transportation Solutions  
**Author**: Emerson EsiGen AI Engineering Team  
**Date**: December 2026  

---

## 1. Executive Summary & Enterprise Context

**EsiGen** is an AI-powered engineering product advisor and Retrieval-Augmented Generation (RAG) assistant designed for Emerson Automation Solutions. It retrieves, structures, and synthesizes technical specifications across Emerson's midstream software (DeltaV PipelineManager™, PipelineStudio™, SchedulingManager, TerminalManager, O2CManager) and energy transportation hardware (DeltaV FB3000 RTU, FloBoss™ S600+, ROC800, OpenEnterprise SCADA, ControlWave, DL8000).

Across global industrial operations, **Emerson Electric Co.** standardizes on the **Microsoft Enterprise Ecosystem** (Microsoft Azure, Microsoft Foundry, Microsoft 365, Microsoft Entra ID, and Windows Server-based DeltaV distributed control systems).

> **Current Live Status (December 2026)**: **Phase 1 of the Microsoft Cloud Migration is complete and verified.** EsiGen currently runs its core AI and vector database natively on **Microsoft Foundry** (`gpt-oss-120b` with SSE streaming + `text-embedding-3-large` 3072-dim embeddings) and **Azure Cosmos DB for NoSQL** (`emerson_chunks` DiskANN vector index + `esigen_activity` cloud sessions/feedback within the Azure Lifetime Free Tier), achieving a **90.0% pass rate (4.67/5.0 Groundedness)** on the 30-question evaluation benchmark (`EVALUATION_REPORT.md`), while preserving ChromaDB/Gemini as configurable `.env` fallbacks.

This document maps the initial developer stack, the **active Microsoft Foundry + Cosmos DB cloud stack**, and the **full Phase 2–3 corporate IT target architecture** (Entra ID SSO, Key Vault, Private Endpoints, Azure AI Search, Semantic Kernel, Teams Bot, and DeltaV Live WebView2).

---

## 2. End-to-End Architectural Comparison

### 2.1 Current Developer Stack (Google Gemini + Open-Source Python)

```mermaid
flowchart TD
    subgraph DataIngest["Data Ingestion & Extraction"]
        PDF["Official Emerson PDFs & HTML Hubs"] --> Parser["pypdf + BeautifulSoup4"]
        Parser --> Chunker["Custom Sliding Window & Section Chunker"]
    end

    subgraph VectorEngine["Embedding & Vector Storage"]
        Chunker --> GemEmbed["Google Gemini text-embedding-004<br/>(via REST API + Key Rotation)"]
        GemEmbed --> Chroma["ChromaDB<br/>(Local SQLite + HNSW Index)"]
    end

    subgraph AgentCore["Agent Orchestration (agent.py)"]
        UserQuery["Engineering User Query"] --> QueryNorm["Query Normalizer & Intent Classifier"]
        QueryNorm --> HybridRet["Hybrid Retrieval<br/>(ChromaDB Cosine + Keyword Matcher)"]
        Chroma --> HybridRet
        HybridRet --> GroundGuard["Context Grounding & Emerson Guardrails"]
        GroundGuard --> GemGen["Google Gemini 2.5 Flash<br/>(REST API Generation)"]
    end

    subgraph AppServer["Application Delivery"]
        GemGen --> FastAPISrv["FastAPI + Uvicorn (ASGI)"]
        FastAPISrv --> WebUI["3-Panel Copilot Web UI<br/>(HTML5 / CSS3 / Vanilla JS / Marked.js)"]
    end
```

### 2.2 Target Microsoft Enterprise Architecture (Azure AI + Microsoft 365)

```mermaid
flowchart TD
    subgraph AzureIngest["Azure Intelligent Document Ingestion"]
        M365Docs["SharePoint / Blob Storage<br/>(Brochures, Manuals, CAD Schematics)"] --> DocIntel["Azure AI Document Intelligence<br/>(Layout-Aware Table & Header Extraction)"]
        DocIntel --> AzureEvent["Azure Logic Apps / Functions Pipeline"]
    end

    subgraph AzureVectorEngine["Azure Enterprise Vector Store"]
        AzureEvent --> AzureEmbed["Azure OpenAI text-embedding-3-large<br/>(1536 / 3072 dim)"]
        AzureEmbed --> AzureSearch["Azure AI Search<br/>(Hybrid Search: BM25 + Dense Vectors + Turing Semantic Re-ranking)"]
    end

    subgraph AzureAgentCore["Enterprise Agent Orchestration"]
        EnterpriseUser["Emerson Engineer / Client"] --> EntraAuth["Microsoft Entra ID (Azure AD)<br/>(SSO + Role-Based Access Control)"]
        EntraAuth --> SemKernel["Microsoft Semantic Kernel (C# / Python)<br/>(Agent Plugins, Memories & Native Planners)"]
        AzureSearch --> SemKernel
        SemKernel --> ContentSafety["Azure AI Content Safety<br/>(Prompt Injection & Zero-Hallucination Guardrails)"]
        ContentSafety --> AzureOpenAI["Azure OpenAI Service<br/>(GPT-4o / GPT-4o-mini / o3-mini)"]
    end

    subgraph AzureAppDelivery["Unified Multi-Surface Client Delivery"]
        AzureOpenAI --> AzureContainer["Azure Container Apps / App Service<br/>(ASP.NET Core 9 / FastAPI on Azure Linux)"]
        AzureContainer --> WebPortal["Fluent UI Enterprise Web Portal"]
        AzureContainer --> TeamsBot["Microsoft Teams Bot & M365 Copilot Plugin"]
        AzureContainer --> DeltaVExt["DeltaV Live / Workstation Embedded WebView2"]
    end
```

---

## 3. Comprehensive Layer-by-Layer Technology Mapping

The table below details every component currently used in EsiGen and its corresponding Microsoft Enterprise alternative.

| # | Architecture Layer | Current EsiGen Stack Component | Microsoft Enterprise Alternative | Why Emerson Uses the Microsoft Alternative |
|---|---|---|---|---|
| **1** | **LLM (Generation Engine)** | Google Gemini 2.5 Flash (`gemini-2.5-flash`), fallback to `gemini-1.5-flash` | **Azure OpenAI Service**: `GPT-4o`, `GPT-4o-mini`, or `o3-mini` | SOC2/HIPAA compliance, private networking (VNet/Private Endpoints), customer data not used for training, enterprise SLA. |
| **2** | **On-Premise / Edge LLM** | None (cloud only) | **Microsoft Phi-4 / Phi-3.5 Mini** via ONNX Runtime / Azure AI Studio | Can run locally inside disconnected industrial plants, DeltaV operator stations, and offshore platforms without internet. |
| **3** | **Embedding Model** | Google `text-embedding-004` (768-dim) / `gemini-embedding-2` | **Azure OpenAI `text-embedding-3-large`** or `text-embedding-3-small` | 1536 or 3072 dimensions, matched tokenization with GPT models, native integration into Azure AI Search. |
| **4** | **Vector Database** | `ChromaDB` (local embedded vector database, SQLite + HNSW) | **Azure AI Search** (formerly Cognitive Search) or **Azure Cosmos DB Vector** | Enterprise-scale distributed vector indexing, 99.9% uptime SLA, multi-region replication, and automated scaling. |
| **5** | **Search Strategy** | Custom hybrid: Vector similarity + regex keyword dictionary in `agent.py` | **Azure AI Search Hybrid + Semantic Re-ranking** | Combines full-text BM25 keyword search, dense HNSW vectors, and Microsoft Turing deep-learning semantic re-ranker. |
| **6** | **Agent Framework** | Custom Python Class (`EmersonProductAgent` with manual state & prompts) | **Microsoft Semantic Kernel** (Python & C# SDK) / **Microsoft AutoGen** | Official Microsoft AI orchestration framework with built-in memory, native planners, plugin connectors, and enterprise filters. |
| **7** | **Web API Framework** | `FastAPI` (Python asynchronous framework) | **ASP.NET Core Web API (.NET 8/9)** or **Azure Functions** | Native performance on Windows Server (DeltaV standard), zero-overhead async I/O, seamless C# enterprise integration. |
| **8** | **ASGI / Web Server** | `Uvicorn` (standalone Python ASGI server) | **Kestrel** (ASP.NET Core) or **Azure App Service Managed IIS/Linux** | High-throughput, production-grade security, automatic HTTPS certificate renewal, zero downtime deployment slots. |
| **9** | **Data Validation** | `Pydantic` (Python data modeling) | **System.Text.Json** + Data Annotations (C#) or Pydantic on Azure Python | Native strongly typed compilation, zero-allocation serialization in high-throughput telemetry pipelines. |
| **10** | **PDF Parsing & Extraction** | `pypdf` (`PdfReader`) | **Azure AI Document Intelligence** (Form Recognizer) | Extracts multi-column engineering layouts, tables, wiring diagrams, and technical spec sheets with high spatial precision. |
| **11** | **Knowledge Storage** | Local file directory (`emerson_products_knowledge_base/`) | **Azure Blob Storage** + **SharePoint Online (Microsoft Graph API)** | Centralized enterprise document governance, automatic version control, audit trails, and automatic classification. |
| **12** | **Frontend UI Framework** | Custom CSS3 + Vanilla JavaScript ES6+ (Copilot layout) | **Microsoft Fluent 2 UI** (React / Web Components) or **Power Pages** | Matches the official design system of Microsoft 365, Windows 11, and DeltaV Live; accessibility (WCAG 2.1 AA) certified. |
| **13** | **Client Delivery Surfaces** | Browser only (`http://localhost:8000`) | **Microsoft Teams Bot**, **M365 Copilot Extension**, **WebView2** in DeltaV | Engineers can query specifications directly from Microsoft Teams chats, Outlook, or embedded inside DeltaV operator consoles. |
| **14** | **Authentication & Security** | None (local dev) / API key strings in `.env` | **Microsoft Entra ID (Azure Active Directory)** + **Azure Key Vault** | Single Sign-On (SSO), MFA, conditional access policies, role-based access (RBAC), and zero hardcoded credentials. |
| **15** | **AI Safety & Guardrails** | Hardcoded regex domain checks in `agent.py` | **Azure AI Content Safety** + Prompt Shields | Enterprise detection of prompt injection, jailbreaks, data leakage, and automated hallucination scoring. |
| **16** | **DevOps & CI/CD** | Manual Windows batch scripts (`Start_Emerson_Agent.bat`) | **Azure DevOps Pipelines** or **GitHub Enterprise Actions** | Automated testing, linting, security vulnerability scanning, container build, and deployment to Azure environments. |
| **17** | **Observability & Logging** | Console `print()` statements and local `.log` files | **Azure Application Insights** + **Azure Monitor** | Distributed request tracing, real-time token spend tracking, latency monitoring, and automated incident alerting. |

---

## 4. Deep Dive: Key Architectural Shifts

### 4.1 LLM: Google Gemini 2.5 Flash vs. Azure OpenAI Service

| Dimension | Current: Google Gemini API | Microsoft Alternative: Azure OpenAI Service |
|:---|:---|:---|
| **Primary Model** | `gemini-2.5-flash` / `gemini-1.5-flash` | `gpt-4o` / `gpt-4o-mini` |
| **Hosting Model** | Public Google consumer/developer endpoint | Private enterprise Azure instance with dedicated endpoint |
| **Data Privacy** | Subject to Google API Terms; potential data retention | **Zero Data Retention**: Customer prompts and embeddings are never stored or used to train any model |
| **Network Security** | Public HTTPS endpoint only | Fully routable within **Azure Virtual Network (VNet)** and **Private Endpoints** |
| **SLA** | Developer tier (best-effort) | **99.9% Enterprise SLA** with financial backing |
| **Key Rotation** | Custom manual pool in Python (`API_KEYS = [...]`) | **Managed Identity** (passwordless authentication via Entra ID) |

---

### 4.2 Vector Retrieval: ChromaDB vs. Azure AI Search

```
Current EsiGen (ChromaDB):
[User Query] ──► [Embed Query via Gemini API] ──► [Local SQLite Cosine Distance] ──► [Top 6 Chunks]

Target Microsoft Architecture (Azure AI Search):
[User Query] ──┬─► [BM25 Full-Text Search with Emerson Synonym Maps (e.g. RTTM = Leak Detection)] ─┐
               ├─► [Dense Vector Embedding via text-embedding-3-large] ──────────────────┼─► [Hybrid Score] ──► [Turing Semantic Re-ranker] ──► [Verified Context]
               └─► [Metadata Filters: domain_tab eq 'midstream', doc_type eq 'spec'] ───────┘
```

**Key Advantages of Azure AI Search for Emerson**:
1. **Semantic Re-ranking**: Uses Microsoft's Bing/Turing language models to re-evaluate the top 50 search results for true technical relevance before passing them to the LLM.
2. **Synonym Maps**: Easily maps engineering acronyms (e.g., `RTU` = `Remote Terminal Unit`, `RTTM` = `Real-Time Transient Model`, `GC` = `Gas Chromatograph`).
3. **Role-Based Document Security**: Integrates with Entra ID so field technicians only retrieve documents they have active security clearance to read.

---

### 4.3 Agentic Orchestration: Custom `agent.py` vs. Microsoft Semantic Kernel

In EsiGen, `agent.py` handles multi-turn memory, keyword detection, query re-writing, and prompt generation via ~700 lines of custom code.

In Microsoft's ecosystem, **Semantic Kernel (SK)** provides an enterprise, modular architecture:

```python
# Conceptual Comparison: Implementing EsiGen via Microsoft Semantic Kernel in Python
import semantic_kernel as sk
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion, AzureTextEmbedding
from semantic_kernel.connectors.memory.azure_cognitive_search import AzureCognitiveSearchMemoryStore

# 1. Initialize Kernel with Azure OpenAI & Entra ID Credentials
kernel = sk.Kernel()
kernel.add_chat_service("chat_gpt", AzureChatCompletion(
    deployment_name="gpt-4o",
    endpoint="https://emerson-ai-eastus.openai.azure.com/",
    api_key=None, # Authenticated via DefaultAzureCredential()
))

# 2. Add Native Emerson Engineering Plugins
class EmersonProductSpecsPlugin:
    @sk.kernel_function(description="Look up official specifications for Emerson hardware and software")
    def get_specifications(self, product_name: str, parameter: str) -> str:
        # Executes structured lookup against Azure AI Search
        ...

kernel.import_plugin(EmersonProductSpecsPlugin(), plugin_name="ProductSpecs")

# 3. Native Planner executes multi-step reasoning automatically
planner = sk.planners.SequentialPlanner(kernel)
plan = await planner.create_plan("Compare power requirements of DeltaV FB3000 RTU vs FloBoss S600+")
result = await plan.invoke()
```

---

### 4.4 Document Ingestion: `pypdf` vs. Azure AI Document Intelligence

Many official Emerson documents (e.g., *DeltaV FB3000 Product Data Sheet D301862X012*, *PipelineStudio Technical Specifications*) contain complex multi-column layouts, terminal pinout diagrams, and multidimensional parameter tables.

- **Current `pypdf` Limitations**: Extracts text sequentially, occasionally interleaving left and right column paragraphs or turning complex specification tables into unformatted strings of numbers.
- **Azure AI Document Intelligence (Layout Model)**:
  - Preserves exact tabular rows, column headers, and merged cells as structured Markdown tables.
  - Retains bounding-box coordinates for each paragraph, enabling **visual citation overlays** (pointing the engineer to the exact coordinate on page 4 where the specification lives).
  - High-accuracy OCR handles scanned legacy manuals and field engineering drawings.

---

## 5. Security, Compliance & Governance in Emerson's Ecosystem

Industrial control systems and critical midstream pipeline infrastructure operate under strict international cybersecurity frameworks (e.g., **IEC 62443**, **NIST SP 800-82**, **NERC CIP**). Deploying AI within Emerson requires adherence to these standards:

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        MICROSOFT TRUST BOUNDARY (EMERSON TENANT)                       │
│                                                                                        │
│   ┌────────────────────────┐         ┌────────────────────────┐                        │
│   │   Microsoft Entra ID   │ ──────► │    Azure Key Vault     │                        │
│   │   Identity & RBAC      │         │ Zero Hardcoded Secrets │                        │
│   └────────────────────────┘         └────────────────────────┘                        │
│                │                                  │                                    │
│                ▼                                  ▼                                    │
│   ┌───────────────────────────────────────────────────────────┐                        │
│   │     Azure AI Content Safety & Firewall                    │                        │
│   │     - Prompt Injection Defense                            │                        │
│   │     - Data Loss Prevention (DLP) for Emerson Proprietary  │                        │
│   └───────────────────────────────────────────────────────────┘                        │
│                │                                  │                                    │
│                ▼                                  ▼                                    │
│   ┌────────────────────────┐         ┌────────────────────────┐                        │
│   │   Azure AI Search      │         │   Azure OpenAI Service │                        │
│   │   (VNet Isolated)      │ ◄─────► │   (Private Endpoint)   │                        │
│   └────────────────────────┘         └────────────────────────┘                        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

1. **Zero-Trust Identity**: Every user interaction is authenticated via Microsoft Entra ID. No shared API keys or unprotected endpoints exist.
2. **Private Networking (Private Link)**: All traffic between the Web API, Azure AI Search, and Azure OpenAI stays on Microsoft's private global fiber backbone and never traverses the public internet.
3. **Data Residency**: Emerson data can be locked to specific regional datacenters (e.g., Azure Central US, Azure India South) satisfying local data sovereignty laws.

---

## 6. Edge Deployment: Running EsiGen at Disconnected Plant Sites

A unique requirement for Emerson Automation Solutions is supporting customer installations that are **completely air-gapped** or have intermittent satellite connections (e.g., remote offshore oil platforms, desert gathering stations, or refinery control rooms running DeltaV).

Microsoft provides native edge solutions that map to EsiGen's capabilities:

| Edge Architecture Component | Microsoft On-Premise Solution | Function in Emerson Plant Environment |
|:---|:---|:---|
| **Local LLM Engine** | **Microsoft Phi-4 / Phi-3.5** via **ONNX Runtime** | High-performance Small Language Model (SLM) executing on a standard industrial PC with CPU or local NVIDIA GPU without cloud connectivity. |
| **Local Vector Search** | **SQLite + pgvector** or **Embedded Azure AI Search on Azure Stack Edge** | Retains local embeddings of plant-specific P&IDs, operating manuals, and maintenance logs. |
| **Edge Hardware** | **DeltaV Smart Switches / Emerson Edge Controllers** running **Azure IoT Edge** | Containerized microservice running alongside DeltaV engineering stations to assist operators during plant outages. |
| **Fleet Management** | **Azure Arc** | Central Emerson IT in Hyderabad/St. Louis can centrally monitor, update, and audit AI models deployed across hundreds of global plants. |

---

## 7. Recommended 3-Phase Migration Roadmap for Emerson

```
Phase 1: Cloud Azure AI & Cosmos DB Migration (COMPLETED & VERIFIED)
• Migrated LLM generation & SSE streaming to Microsoft Foundry (gpt-oss-120b)
• Re-embedded all 2,025 chunks with Microsoft Foundry text-embedding-3-large (3072-dim)
• Migrated vector search (DiskANN cosine) + cloud sessions/feedback to Azure Cosmos DB Free Tier
• Generated 30-question RAG evaluation suite & foundry_eval_dataset.jsonl (90.0% pass rate)

Phase 2: Enterprise Framework & Security Hardening
Duration: 3-4 Weeks
• Refactor agent.py logic into Microsoft Semantic Kernel (Python/C#)
• Implement Azure AI Document Intelligence for automated PDF ingestion
• Add Microsoft Entra ID authentication and role-based access control (RBAC)

Phase 3: Multi-Surface Integration (M365 & DeltaV)
Duration: 4 Weeks
• Package EsiGen as an official Microsoft Teams Bot & M365 Copilot Agent
• Embed EsiGen as a WebView2 context panel directly inside DeltaV Live Operator Workstations
• Configure Azure Application Insights for automated telemetry and hallucination tracking
```

---

## 8. Summary Table: Quick Reference

```
┌───────────────────────────────┬───────────────────────────────────┬──────────────────────────────────────┐
│ Functionality                 │ Current Implementation (EsiGen)   │ Microsoft Enterprise Alternative     │
├───────────────────────────────┼───────────────────────────────────┼──────────────────────────────────────┤
│ Reasoning & Generation LLM    │ Google Gemini 2.5 Flash           │ Azure OpenAI Service (GPT-4o)        │
│ Edge / Local SLM              │ None                              │ Microsoft Phi-4 (via ONNX Runtime)   │
│ Vector Embeddings             │ Google text-embedding-004         │ Azure OpenAI text-embedding-3-large  │
│ Vector Storage & Retrieval    │ ChromaDB (SQLite Local)           │ Azure AI Search (Hybrid + Semantic)  │
│ Agentic Orchestration         │ Custom agent.py Script            │ Microsoft Semantic Kernel / AutoGen  │
│ Backend Web API               │ FastAPI + Uvicorn (Python)        │ ASP.NET Core 9 / Azure Functions     │
│ Document Processing / OCR     │ pypdf + BeautifulSoup4            │ Azure AI Document Intelligence       │
│ Knowledge Document Source     │ Local Folder                      │ SharePoint Online + Azure Blob       │
│ UI & Design System            │ Custom CSS (Copilot style)        │ Microsoft Fluent 2 UI                │
│ Primary User Surface          │ Web Browser (localhost:8000)      │ Microsoft Teams & M365 Copilot       │
│ Authentication & Security     │ Hardcoded API Keys in .env        │ Microsoft Entra ID + Key Vault       │
│ Content Safety & Guardrails   │ Regex rules in agent.py           │ Azure AI Content Safety              │
│ Monitoring & Observability    │ Python print() / local logs       │ Azure Application Insights           │
│ CI/CD & Deployment            │ Start_Emerson_Agent.bat           │ Azure DevOps & Azure Container Apps  │
│ Industrial Edge Integration   │ Windows Workstation Process       │ Azure IoT Edge & Azure Arc on DeltaV │
└───────────────────────────────┴───────────────────────────────────┴──────────────────────────────────────┘
```

---
*Document produced for Emerson Automation Solutions internship project records.*
