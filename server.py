import os
import sys
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

# Import the Emerson Agent
from agent import EmersonProductAgent

app = FastAPI(title="Emerson Automation Solutions Product AI Assistant")

# Initialize Agent
agent = None
try:
    agent = EmersonProductAgent()
    print("EmersonProductAgent initialized successfully for FastAPI server.")
except Exception as e:
    print(f"Warning: Agent failed to initialize: {e}")

class QueryRequest(BaseModel):
    query: str
    history: list = []
    top_k: int = 6

@app.get("/api/health")
def health():
    indexed_chunks = 0
    if agent:
        indexed_chunks = agent.get_chunk_count() if hasattr(agent, "get_chunk_count") else (agent.collection.count() if getattr(agent, "collection", None) else len(getattr(agent, "indexed_items", [])))
    return {
        "status": "online",
        "agent_ready": agent is not None,
        "indexed_chunks": indexed_chunks,
        "llm_provider": getattr(agent, "llm_provider", "gemini") if agent else None,
        "vector_store": getattr(agent, "vector_store", "chroma") if agent else None,
        "domains": [
            "Midstream Software Solutions",
            "Energy Transportation Solutions"
        ]
    }

@app.post("/api/chat")
def chat(req: QueryRequest):
    if not agent:
        raise HTTPException(status_code=500, detail="Emerson Product Agent not initialized.")
    
    user_query = req.query.strip()
    if not user_query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")
        
    try:
        data = agent.answer_query_detailed(user_query, history=req.history, top_k=req.top_k)
        return {
            "query": user_query,
            "answer": data["answer"],
            "sources": data["sources"],
            "source_details": data.get("source_details", []),
            "active_product": data.get("active_product"),
            "confidence": data.get("confidence", 0.0),
            "domain": data.get("domain"),
            "is_guardrail": data.get("is_guardrail", False)
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/featured-products")
def featured_products():
    return [
        {
            "id": "deltav-fb3000-rtu",
            "name": "DeltaV™ FB3000 Remote Terminal Unit (RTU)",
            "category": "Energy Transportation Solutions",
            "tagline": "Scalable, secure controller for remote measurement, flow computation, and PID control up to 36 meter runs.",
            "prompt": "What are the technical specifications, I/O boards, and operating temperatures for the DeltaV FB3000 RTU?"
        },
        {
            "id": "pipelinemanager-leak-detection",
            "name": "DeltaV™ PipelineManager™ Software",
            "category": "Midstream Software Solutions",
            "tagline": "Advanced Real-Time Transient Modeling (RTTM) analytical leak detection and batch tracking.",
            "prompt": "What leak detection methods and RTTM algorithms does DeltaV PipelineManager use?"
        },
        {
            "id": "floboss-s600-plus",
            "name": "FloBoss™ S600+ Flow Computer",
            "category": "Energy Transportation Solutions",
            "tagline": "High-accuracy fiscal and custody-transfer liquid and gas measurement computer.",
            "prompt": "What are the key capabilities and custody transfer standards supported by FloBoss S600+?"
        },
        {
            "id": "openenterprise-scada",
            "name": "OpenEnterprise SCADA Platform",
            "category": "Energy Transportation Solutions",
            "tagline": "Enterprise SCADA platform purpose-built for multi-protocol pipeline control and remote telemetry.",
            "prompt": "What protocols and architectures does OpenEnterprise SCADA support for pipeline operations?"
        },
        {
            "id": "pipelinestudio",
            "name": "PipelineStudio™ Hydraulic Simulator",
            "category": "Midstream Software Solutions",
            "tagline": "Industry-leading steady-state and transient pipeline simulator for gas and liquid pipelines.",
            "prompt": "What are the engineering simulation capabilities of PipelineStudio for pipeline networks?"
        }
    ]

# Serve static files and knowledge base assets
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

kb_dir = os.path.abspath("emerson_products_knowledge_base")
if os.path.isdir(kb_dir):
    app.mount("/knowledge_base", StaticFiles(directory=kb_dir), name="knowledge_base")

@app.get("/")
def serve_index():
    index_file = os.path.join(static_dir, "index.html")
    if os.path.exists(index_file):
        return FileResponse(index_file)
    return {"message": "Emerson Product AI API is running. index.html not found."}

if __name__ == "__main__":
    import uvicorn
    print("\nStarting Emerson Automation Solutions Web Portal on http://localhost:8000 ...")
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False)

