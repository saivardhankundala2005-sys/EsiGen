# Emerson EsiGen — Complete Step-by-Step Build Guide
## Part 1: How the Current Project Was Built & Part 2: Exact Microsoft Ecosystem Blueprint

**Project Repository**: `EsiGen`  
**Target Enterprise**: Emerson Automation Solutions  
**Focus Portfolios**: Midstream Software Solutions (RTTM, PipelineStudio, SchedulingManager, TerminalManager) & Energy Transportation Solutions (FB3000 RTU, FloBoss S600+, ROC800, OpenEnterprise SCADA, Rosemount GC)  
**Document Purpose**: A complete, hands-on, end-to-end guide documenting both the exact step-by-step creation of the current working EsiGen system and the blueprint for replicating it identically inside the Microsoft Enterprise Cloud and AI ecosystem.

---

# PART 1: The Step-by-Step Process of Making Current EsiGen

This section details the exact technical process followed to create the current working EsiGen system from scratch.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        CURRENT ESIGEN IMPLEMENTATION PIPELINE                          │
│                                                                                        │
│  [Step 1: Domain Scoping] ──► [Step 2: PDF & Web Ingestion] ──► [Step 3: Chunking]    │
│                                                                          │             │
│  [Step 6: FastAPI Server] ◄── [Step 5: Agentic Brain]       ◄── [Step 4: Vector Store] │
│             │                                                                          │
│             ▼                                                                          │
│  [Step 7: 3-Panel Copilot UI] ──► [Step 8: History Scroller & Source Collapser]        │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### Step 1: Domain Scoping & Technical Architecture Design
1. **Target Product Focus**: Focused strictly on Emerson's two highest-value industrial automation domains:
   - **Midstream Software Solutions**: DeltaV PipelineManager™ (RTTM acoustic and mass-balance leak detection), DeltaV PipelineStudio™ (transient/steady-state hydraulic design), SchedulingManager (liquids/terminals batch sequencing), and TerminalManager (terminal logistics).
   - **Energy Transportation Solutions**: DeltaV™ FB3000 Remote Terminal Unit (RTU), FloBoss™ S600+ Custody Flow Computer, ROC800 Series, OpenEnterprise SCADA telemetry host, and Rosemount Gas Chromatographs (370XA/700XA).
2. **Zero-Hallucination Mandate**: Designed strict operational guardrails ensuring the AI only answers based on verified technical documentation in the vector database and explicitly admits when a parameter is not specified.

---

### Step 2: Knowledge Base Curation & Data Gathering
1. **Gathered Official Documentation**:
   - Downloaded **17+ official Emerson technical data sheets, engineering manuals, and case studies** into `data/emerson_midstream/downloaded_pdfs/` and `emerson_products_knowledge_base/`.
   - Key publications include: `D351555X012` (PipelineStudio Data Sheet), `D301862X012` (FB3000 RTU Data Sheet), `D301735X012` (FloBoss S600+ Data Sheet), `D352555X012` (PipelineManager RTTM), `D352416X012` (TerminalManager), `D352900X012` (SchedulingManager).
2. **Web Content Extraction**:
   - Extracted official web pages into clean Markdown files (`.md`) capturing feature overviews, system architectures, and operating temperature/communication specifications.

---

### Step 3: Layout-Aware Parsing & Document Chunking
1. **Engineered `ingest_pipeline.py` & `build_vector_db.py`**:
   - Utilized `pypdf` (`PdfReader`) to read complex multi-page industrial PDFs.
   - Cleansed text artifacts: stripped repetitive page headers, footers, licensing boilerplates, and raw page numbering.
2. **Sliding-Window Semantic Chunking**:
   - Implemented dynamic section chunking (~600–900 characters per chunk with 150-character overlaps).
   - Preserved markdown headings (`#`, `##`, `###`) to maintain context hierarchy.
   - Generated **2,025 granular technical chunks** across hardware specifications, communication protocols, memory capacities, environmental ratings, and software modules.
3. **Canonical Metadata Enrichment**:
   - Every chunk is tagged with structured metadata:
     ```python
     {
         "doc_id": "d351555x012",
         "source_file": "pipelinestudio_software_product_specifications.md",
         "product_suite": "DeltaV PipelineStudio",
         "sub_module": "Hydraulic Simulation",
         "doc_type": "Data Sheet",
         "title": "DeltaV™ PipelineStudio™ Software Data Sheet (D351555X012)",
         "url": "/knowledge_base/midstream/pipelinestudio.pdf"
     }
     ```

---

### Step 4: Embedding Generation & Persistent Vector Database
1. **Embeddings Pipeline (`build_vector_db.py`)**:
   - Interfaced with Google Gemini's Embedding REST API (`models/gemini-embedding-2` and `models/text-embedding-004`).
   - Implemented an **Embedding Cache (`embeddings_cache.json`)** to eliminate redundant API calls and prevent network timeouts.
   - Built an automated **API Key Rotation Pool** (`API_KEYS = [KEY1, KEY2, KEY3, ...]`) that automatically handles `HTTP 429 Too Many Requests` by rotating to the next available key.
2. **Vector Index Creation (ChromaDB)**:
   - Initialized a persistent Chroma client pointing to `emerson_vector_db/`.
   - Created the `emerson_product_catalog` collection with **Cosine Distance metric** and indexed all 2,025 chunks with HNSW graph indexing.

---

### Step 5: Multi-Turn Agentic Brain & Guardrails (`agent.py`)
1. **Conversational Memory & Follow-Up Resolution**:
   - Tracks session turns in reverse chronological order (`Turn N-1` first).
   - Implemented `is_followup_query()` to distinguish standalone queries from pronoun follow-ups (*"tell me more"*, *"what about its accuracy"*, *"what are its protocols"*).
   - Replaces pronouns with the detected active product to ensure semantic retrieval remains anchored to the current equipment topic.
2. **Hybrid Retrieval**:
   - Performs ChromaDB semantic vector search ($k=6$).
   - Augments with exact-keyword dictionary boosting (`PRODUCT_KEYWORDS`) to prioritize technical specification sheets over general marketing brochures.
3. **Strict Zero-Hallucination Guardrails**:
   - Enforces domain boundaries: blocks off-topic requests (e.g. general coding, politics, recipes).
   - Enforces parameter honesty: if a voltage rating or pinout isn't in the retrieved evidence, the model states: *"The official Emerson documentation in the knowledge base does not specify [detail]."*
4. **Canonical Citation Deduplication**:
   - Groups multi-chunk hits by document title and file path so the UI receives clean, unique document references rather than repetitive chunk cards.

---

### Step 6: Asynchronous Web Server (`server.py`)
1. **Built on FastAPI & Uvicorn**:
   - Created `/api/health`: Returns system status, vector chunk counts, and active portfolios.
   - Created `/api/chat`: Receives `{ query, history, top_k }` payload, invokes `agent.py`, and returns `{ answer, sources, source_details, active_product, confidence, domain }`.
   - Mounted static assets directory `/static` and served `index.html` at root `/`.

---

### Step 7: 3-Panel Copilot Front-End Workstation
1. **Designed 3-Panel Copilot Layout (`index.html`, `style.css`)**:
   - **Left Panel (Inquiry History)**: List of past sessions with search filter, "+ New Chat" button, and active session indicators.
   - **Center Panel (Chat Stream)**: Welcome hero branding, user bubbles, assistant markdown cards with Emerson avatar, copy button, and feedback controls.
   - **Right Panel (Brochures & Docs)**: Interactive technical documentation panel.
2. **Authentic Emerson Corporate Design**:
   - Implemented Emerson Navy (`#004B87`), Emerson Accent Blue (`#00A859`), and crisp corporate typography using Open Sans and JetBrains Mono.

---

### Step 8: Topic-Grouped Scroller, SSE Streaming & Cloud Persistence (`server.py`, `app.js`)
1. **Real-Time SSE Token Streaming (`POST /api/chat/stream`)**:
   - Streams `meta`, `token`, and `done` events word-by-word from Microsoft Foundry (`gpt-oss-120b`) directly into the chat stream, rendering clickable `[D...X...]` inline citation pills and scrubbing any leaked `<thought>` or `[Evidence N]` markers.
2. **Smart Topic-Grouped Brochures & Docs Scroller (`app.js`)**:
   - Groups consecutive turns on the same product topic (`upsertOrAppendInspectorTurn`), keeping the product schematic/photo constant so it never repeats on follow-up turns, and updating `OFFICIAL BROCHURES & MANUALS` only when the cited document signature changes.
   - Switching to a new Emerson product appends a new block below in the scroller, while out-of-scope guardrail notices leave the active product panel untouched.
   - Displays 1 main specification sheet directly and collapses extra citations inside a `▾ View X more sources` drawer.
3. **Cloud Session & Feedback Persistence (Azure Cosmos DB Free Tier)**:
   - Synchronizes multi-turn chat sessions (`GET/POST/DELETE /api/sessions`) and thumbs-up/down quality telemetry (`POST /api/feedback`) into a shared Cosmos DB container (`esigen_activity`, `400 RU/s`) alongside fast browser `localStorage` caching.

### Step 9: Live Microsoft Foundry + Azure Cosmos DB Deployment & RAG Evaluation
1. **Vector Migration & Re-Embedding (`migrate_to_cosmos.py`, `reembed_azure_cosmos.py`)**:
   - Provisioned `esigen_db.emerson_chunks` in Azure Cosmos DB (`3072`-dim `diskANN` cosine index, `400 RU/s` inside the Lifetime Free Tier).
   - Re-embedded all **2,025 chunks** using Microsoft Foundry **`text-embedding-3-large`** (`EMBED_PROVIDER=azure`) so zero external Gemini calls are required at runtime.
2. **Automated 30-Question Benchmark (`evaluate_rag.py`)**:
   - Validated **90.0% Pass Rate (27/30)**, **4.67/5.0 Groundedness**, **4.70/5.0 Relevance**, **93.3% Zero-Hallucination Rate**, and **100.0% Guardrail Block Accuracy** (`EVALUATION_REPORT.md`) and exported `foundry_eval_dataset.jsonl` for Microsoft Foundry's Evaluation portal.

---

# PART 2: The Microsoft Ecosystem Implementation Guide

This section provides the exact step-by-step blueprint to build the identical system natively on the **Microsoft Enterprise Cloud (Azure AI + Microsoft 365 + Semantic Kernel)**.

```
┌────────────────────────────────────────────────────────────────────────────────────────┐
│                        TARGET MICROSOFT ENTERPRISE ARCHITECTURE                        │
│                                                                                        │
│  [Step 1: Azure Provisioning] ──► [Step 2: AI Document Intelligence]                   │
│                                                  │                                     │
│  [Step 5: Semantic Kernel]    ◄── [Step 4: Azure OpenAI Embed] ◄── [Step 3: AI Search] │
│             │                                                                          │
│             ▼                                                                          │
│  [Step 6: ASP.NET Core API]   ──► [Step 7: Fluent UI Web App] ──► [Step 8: Teams Bot]  │
└────────────────────────────────────────────────────────────────────────────────────────┘
```

---

### Step 1: Provision Azure Enterprise Resources via Azure CLI

Run the following Azure CLI script to provision all required enterprise services within Emerson's Azure subscription:

```bash
# 1. Log in to Emerson's Microsoft Entra ID Tenant
az login

# 2. Set Variables
RESOURCE_GROUP="rg-emerson-esigen-prod"
LOCATION="eastus"
SEARCH_SERVICE="search-emerson-esigen"
OPENAI_SERVICE="openai-emerson-esigen"
STORAGE_ACCOUNT="stemersonesigenkb"
DOC_INTELLIGENCE="docintel-emerson-esigen"
APP_SERVICE="app-emerson-esigen"

# 3. Create Resource Group
az group create --name $RESOURCE_GROUP --location $LOCATION

# 4. Create Azure Storage Account (Blob Storage for Official Manuals)
az storage account create \
  --name $STORAGE_ACCOUNT \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku Standard_LRS \
  --kind StorageV2

# 5. Create Azure AI Search Service (Enterprise Vector + Hybrid Search)
az search service create \
  --name $SEARCH_SERVICE \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --sku standard \
  --partition-count 1 \
  --replica-count 1

# 6. Create Azure OpenAI Service
az cognitiveservices account create \
  --name $OPENAI_SERVICE \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --kind OpenAI \
  --sku S0

# 7. Create Azure AI Document Intelligence (for Layout/Table Extraction)
az cognitiveservices account create \
  --name $DOC_INTELLIGENCE \
  --resource-group $RESOURCE_GROUP \
  --location $LOCATION \
  --kind FormRecognizer \
  --sku S0

# 8. Deploy Azure OpenAI Models
# Embedding Model (3072-dim)
az cognitiveservices account deployment create \
  --resource-group $RESOURCE_GROUP \
  --name $OPENAI_SERVICE \
  --deployment-name text-embedding-3-large \
  --model-name text-embedding-3-large \
  --model-version "1" \
  --model-format OpenAI \
  --sku-capacity 120 --sku-name "Standard"

# LLM Generation Model (GPT-4o)
az cognitiveservices account deployment create \
  --resource-group $RESOURCE_GROUP \
  --name $OPENAI_SERVICE \
  --deployment-name gpt-4o \
  --model-name gpt-4o \
  --model-version "2024-08-06" \
  --model-format OpenAI \
  --sku-capacity 100 --sku-name "Standard"
```

---

### Step 2: Ingestion & Layout Parsing with Azure AI Document Intelligence

Replace `pypdf` with **Azure AI Document Intelligence** (`azure-ai-documentintelligence` in Python or `Azure.AI.DocumentIntelligence` in C#) to extract complex Emerson parameter tables, multi-column brochures, and terminal wiring diagrams with pixel-perfect fidelity.

```python
# ingest_azure_docs.py
import os
from azure.core.credentials import AzureKeyCredential
from azure.ai.documentintelligence import DocumentIntelligenceClient
from azure.ai.documentintelligence.models import AnalyzeDocumentRequest

DOC_INTEL_ENDPOINT = os.getenv("AZURE_DOC_INTEL_ENDPOINT")
DOC_INTEL_KEY = os.getenv("AZURE_DOC_INTEL_KEY")

client = DocumentIntelligenceClient(
    endpoint=DOC_INTEL_ENDPOINT, 
    credential=AzureKeyCredential(DOC_INTEL_KEY)
)

def parse_emerson_pdf(pdf_path: str):
    """Extracts tables, headers, and paragraphs as structured Markdown."""
    with open(pdf_path, "rb") as f:
        poller = client.begin_analyze_document(
            model_id="prebuilt-layout",
            analyze_request=f,
            output_content_format="markdown"  # Native Markdown output preserves engineering tables!
        )
    result = poller.result()
    return result.content  # Clean markdown string preserving table alignments
```

---

### Step 3: Configure Azure AI Search Index (Hybrid + Semantic Re-ranking)

Define an enterprise vector index in **Azure AI Search** replacing local ChromaDB:

```json
{
  "name": "emerson-product-catalog",
  "fields": [
    { "name": "chunk_id", "type": "Edm.String", "key": true, "filterable": true },
    { "name": "doc_id", "type": "Edm.String", "filterable": true, "facetable": true },
    { "name": "title", "type": "Edm.String", "searchable": true, "filterable": true },
    { "name": "product_suite", "type": "Edm.String", "searchable": true, "filterable": true },
    { "name": "domain_tab", "type": "Edm.String", "searchable": true, "filterable": true },
    { "name": "doc_type", "type": "Edm.String", "searchable": true, "filterable": true },
    { "name": "source_url", "type": "Edm.String", "filterable": false },
    { "name": "content", "type": "Edm.String", "searchable": true },
    { 
      "name": "content_vector", 
      "type": "Collection(Edm.Single)", 
      "dimensions": 3072, 
      "vectorSearchProfileName": "hnsw-profile", 
      "searchable": true 
    }
  ],
  "vectorSearch": {
    "algorithms": [
      { "name": "hnsw-algo", "kind": "hnsw", "hnswParameters": { "m": 8, "metric": "cosine" } }
    ],
    "profiles": [
      { "name": "hnsw-profile", "algorithm": "hnsw-algo" }
    ]
  },
  "semantic": {
    "configurations": [
      {
        "name": "emerson-semantic-config",
        "prioritizedFields": {
          "titleField": { "fieldName": "title" },
          "contentFields": [{ "fieldName": "content" }],
          "keywordsFields": [{ "fieldName": "product_suite" }]
        }
      }
    ]
  }
}
```

---

### Step 4: Indexing Emerson Chunks into Azure AI Search

Embed text using **Azure OpenAI `text-embedding-3-large`** and upload documents:

```python
# index_azure_search.py
from azure.core.credentials import AzureKeyCredential
from azure.search.documents import SearchClient
from openai import AzureOpenAI

openai_client = AzureOpenAI(
    azure_endpoint="https://openai-emerson-esigen.openai.azure.com/",
    api_key=os.getenv("AZURE_OPENAI_KEY"),
    api_version="2024-02-01"
)

search_client = SearchClient(
    endpoint="https://search-emerson-esigen.search.windows.net",
    index_name="emerson-product-catalog",
    credential=AzureKeyCredential(os.getenv("AZURE_SEARCH_KEY"))
)

def embed_text(text: str) -> list[float]:
    resp = openai_client.embeddings.create(
        input=[text],
        model="text-embedding-3-large"
    )
    return resp.data[0].embedding

def upload_chunks(chunks: list[dict]):
    docs = []
    for c in chunks:
        vec = embed_text(c["content"])
        docs.append({
            "chunk_id": c["chunk_id"],
            "doc_id": c["doc_id"],
            "title": c["title"],
            "product_suite": c["product_suite"],
            "domain_tab": c["domain_tab"],
            "doc_type": c["doc_type"],
            "source_url": c["source_url"],
            "content": c["content"],
            "content_vector": vec
        })
    search_client.upload_documents(documents=docs)
```

---

### Step 5: Enterprise Agent Orchestration via Microsoft Semantic Kernel

Replace `agent.py` with **Microsoft Semantic Kernel**, which provides enterprise plugins, memory management, and automatic function calling:

```python
# emerson_semantic_kernel_agent.py
import semantic_kernel as sk
from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
from semantic_kernel.connectors.ai.open_ai import AzureTextEmbedding
from semantic_kernel.functions import kernel_function
from azure.search.documents import SearchClient
from azure.search.documents.models import VectorizedQuery

class EmersonSearchPlugin:
    def __init__(self, search_client: SearchClient, openai_client):
        self.search_client = search_client
        self.openai_client = openai_client

    @kernel_function(
        name="search_emerson_knowledge_base",
        description="Searches verified Emerson technical specifications, brochures, and data sheets"
    )
    def search(self, query: str) -> str:
        # 1. Embed query
        vec = self.openai_client.embeddings.create(input=[query], model="text-embedding-3-large").data[0].embedding
        vector_query = VectorizedQuery(vector=vec, k_nearest_neighbors=5, fields="content_vector")

        # 2. Execute Hybrid Search with Microsoft Semantic Re-ranking
        results = self.search_client.search(
            search_text=query,
            vector_queries=[vector_query],
            query_type="semantic",
            semantic_configuration_name="emerson-semantic-config",
            top=5
        )

        evidence = []
        for r in results:
            evidence.append(f"[{r['title']} - {r['doc_type']}]\n{r['content']}")
        return "\n\n---\n\n".join(evidence)

# Setup Kernel
kernel = sk.Kernel()
kernel.add_service(AzureChatCompletion(
    service_id="chat_service",
    deployment_name="gpt-4o",
    endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
    api_key=os.getenv("AZURE_OPENAI_KEY")
))
kernel.add_plugin(EmersonSearchPlugin(search_client, openai_client), plugin_name="EmersonKnowledge")
```

---

### Step 6: Native Web API via ASP.NET Core 9 (or Azure Functions)

In enterprise Microsoft environments, ASP.NET Core 9 provides ultra-high throughput and direct integration with Microsoft Entra ID (Single Sign-On):

```csharp
// Program.cs - ASP.NET Core 9 Web API
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.Identity.Web;

var builder = WebApplication.CreateBuilder(args);

// 1. Enterprise Entra ID Authentication (SSO)
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddMicrosoftIdentityWebApi(builder.Configuration.GetSection("AzureAd"));

// 2. Add Semantic Kernel Service
builder.Services.AddSingleton<EmersonAgentService>();

builder.Services.AddCors(options => {
    options.AddDefaultPolicy(p => p.AllowAnyOrigin().AllowAnyHeader().AllowAnyMethod());
});

var app = builder.Build();

app.UseAuthentication();
app.UseAuthorization();
app.UseStaticFiles();

// 3. Chat Endpoint
app.MapPost("/api/chat", async (ChatRequest req, EmersonAgentService agent) => {
    var response = await agent.ExecuteQueryAsync(req.Query, req.History);
    return Results.Ok(response);
}).RequireAuthorization(); // Requires Emerson corporate Entra ID login!

app.Run();
```

---

### Step 7: Fluent UI 2 Frontend & Microsoft Teams Bot Deployment

1. **Fluent UI 2 Implementation**:
   - Replaces custom CSS with **Microsoft Fluent UI 2** (`@fluentui/react-components`), matching the exact visual standards of Microsoft 365, Teams, and DeltaV Live.
2. **Microsoft Teams App Manifest (`manifest.json`)**:
   - Packages EsiGen as an official Microsoft Teams App so engineers can query it directly in Teams channels or 1:1 chat:
     ```json
     {
       "$schema": "https://developer.microsoft.com/en-us/json-schemas/teams/v1.16/MicrosoftTeams.schema.json",
       "manifestVersion": "1.16",
       "version": "1.0.0",
       "id": "c1389e7a-39b4-4e20-92a4-emerson-esigen",
       "packageName": "com.emerson.esigen.copilot",
       "developer": {
         "name": "Emerson Automation Solutions",
         "websiteUrl": "https://www.emerson.com",
         "privacyUrl": "https://www.emerson.com/privacy",
         "termsOfUseUrl": "https://www.emerson.com/terms"
       },
       "name": { "short": "EsiGen Copilot", "full": "Emerson EsiGen Engineering Specialist" },
       "description": { "short": "AI advisor for Emerson Midstream & Energy Transportation", "full": "Instant access to official Emerson specifications, FB3000, FloBoss S600+, PipelineStudio, and PipelineManager documentation." },
       "bots": [
         {
           "botId": "YOUR_AZURE_BOT_APP_ID",
           "scopes": ["personal", "team", "groupchat"],
           "supportsFiles": true
         }
       ]
     }
     ```

---

### Step 8: DeltaV Workstation Embedding via WebView2

Because DeltaV engineering workstations run on Microsoft Windows Server, EsiGen can be embedded directly into **DeltaV Live** operator screens without opening an external browser using Microsoft's **WebView2** runtime:

```csharp
// DeltaV Embedded View in WPF / C#
using Microsoft.Web.WebView2.Core;

public partial class DeltaVEsiGenPanel : UserControl
{
    public DeltaVEsiGenPanel()
    {
        InitializeComponent();
        InitializeWebView();
    }

    async void InitializeWebView()
    {
        await webView.EnsureCoreWebView2Async(null);
        // Direct internal route inside Emerson plant LAN
        webView.CoreWebView2.Navigate("https://esigen.emerson.corp.local/");
    }
}
```

---

# PART 3: Side-by-Side Code Blueprint Comparison

| Operation | Current EsiGen Implementation | Microsoft Enterprise Implementation |
|---|---|---|
| **Query Embedding** | `urllib.request` to `generativelanguage.googleapis.com` | `AzureOpenAI.embeddings.create(model="text-embedding-3-large")` |
| **Vector Search** | `chroma_client.get_collection().query(...)` | `SearchClient.search(vector_queries=[VectorizedQuery(...)])` |
| **Document OCR** | `pypdf.PdfReader.pages[i].extract_text()` | `DocumentIntelligenceClient.begin_analyze_document("prebuilt-layout")` |
| **Agent State** | Custom class instance with manual array iteration | `semantic_kernel.Kernel` with `SequentialPlanner` & Plugins |
| **Authentication** | Plaintext API keys loaded via `python-dotenv` | Passwordless `DefaultAzureCredential` via **Microsoft Entra ID** |
| **Security Guardrail** | Regex substring matching in `agent.py` | **Azure AI Content Safety** API (`analyze_text` with severity scores) |
| **Web Server** | `uvicorn server:app --host 127.0.0.1 --port 8000` | **Azure App Service** or **Azure Container Apps** behind Azure Front Door |
| **Client UI** | Standalone browser window on `localhost:8000` | **Microsoft Teams**, **M365 Copilot Plugin**, or **DeltaV Live WebView2** |

---

# PART 4: Verification & Acceptance Checklist

To ensure your Microsoft-native build reproduces EsiGen's capabilities with 100% fidelity, verify each requirement:

- [ ] **Exact Retrieval Precision**: Queries for *"DeltaV FB3000 RTU"* retrieve document `D301862X012` with similarity $> 85\%$.
- [ ] **Contextual Follow-Up**: An initial query about *"PipelineManager"* followed by *"tell me about its leak detection algorithms"* maintains PipelineManager context without reverting to RTU hardware.
- [ ] **Zero Hallucination**: Querying for a nonexistent spec (e.g. *"What is FB3000's optical fiber port count?"*) returns: *"The official Emerson documentation in the knowledge base does not specify..."*
- [ ] **Collapsible Sources UX**: UI shows exactly 1 main specification sheet and hides extra citations under a `▾ View X more sources` toggle drawer.
- [ ] **Continuous Scroller**: Multiple inquiry turns accumulate in chronological order in the right panel scroller without overwriting prior turn media.
- [ ] **Secure SSO**: Users log in using their standard Emerson corporate `@emerson.com` Microsoft 365 credentials via Entra ID.

---
*Blueprint completed for Emerson Automation Solutions enterprise records.*

