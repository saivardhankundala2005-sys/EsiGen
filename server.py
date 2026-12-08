import os
import sys
import json
import time
from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Import the Emerson Agent
import agent as agent_module
from agent import EmersonProductAgent

app = FastAPI(title="Emerson Automation Solutions Product AI Assistant")

# Initialize Agent
agent = None
try:
    agent = EmersonProductAgent()
    print("EmersonProductAgent initialized successfully for FastAPI server.")
except Exception as e:
    print(f"Warning: Agent failed to initialize: {e}")


class CosmosActivityStore:
    """Stores multi-user chat sessions & thumbs-up/down feedback in Cosmos DB (Free Tier)."""

    def __init__(self):
        self.container = None
        endpoint = os.getenv("COSMOS_ENDPOINT", "").strip()
        key = os.getenv("COSMOS_KEY", "").strip()
        db_name = os.getenv("COSMOS_DATABASE", "esigen_db").strip()
        if not endpoint or not key:
            return
        try:
            from azure.cosmos import CosmosClient, PartitionKey
            client = CosmosClient(endpoint, key)
            db = client.create_database_if_not_exists(id=db_name)
            # Single shared container keeps total RU/s at 800 <= 1000 Free Tier cap
            self.container = db.create_container_if_not_exists(
                id="esigen_activity",
                partition_key=PartitionKey(path="/record_type"),
                offer_throughput=400
            )
            print("[Cosmos Activity Store Ready] Cloud sessions & feedback enabled.")
        except Exception as e:
            print(f"[Cosmos Activity Store Warning] Cloud persistence disabled: {e}")
            self.container = None

    @property
    def enabled(self):
        return self.container is not None

    @staticmethod
    def _strip_cosmos_fields(doc):
        return {k: v for k, v in doc.items() if not k.startswith("_") and k != "record_type"}

    def list_sessions(self, limit=40):
        if not self.enabled:
            return []
        rows = list(self.container.query_items(
            query=f"SELECT TOP {int(limit)} * FROM c WHERE c.record_type = 'session' ORDER BY c.updatedAt DESC",
            partition_key="session"
        ))
        return [self._strip_cosmos_fields(r) for r in rows]

    def upsert_session(self, session_data: dict):
        if not self.enabled:
            return False
        doc = dict(session_data)
        doc["record_type"] = "session"
        doc["updatedAt"] = datetime.now(timezone.utc).isoformat()
        self.container.upsert_item(doc)
        return True

    def delete_session(self, session_id: str):
        if not self.enabled:
            return False
        try:
            self.container.delete_item(item=session_id, partition_key="session")
            return True
        except Exception:
            return False

    def save_feedback(self, feedback_data: dict):
        if not self.enabled:
            return None
        fb_id = f"fb_{int(time.time() * 1000)}"
        doc = {
            "id": fb_id,
            "record_type": "feedback",
            "createdAt": datetime.now(timezone.utc).isoformat(),
            **feedback_data
        }
        self.container.upsert_item(doc)
        return fb_id

    def get_feedback_summary(self, limit=50):
        if not self.enabled:
            return {"enabled": False, "helpful": 0, "unhelpful": 0, "recent": []}
        rows = list(self.container.query_items(
            query=f"SELECT TOP {int(limit)} * FROM c WHERE c.record_type = 'feedback' ORDER BY c.createdAt DESC",
            partition_key="feedback"
        ))
        cleaned = [self._strip_cosmos_fields(r) for r in rows]
        helpful = sum(1 for r in cleaned if r.get("helpful") is True)
        unhelpful = sum(1 for r in cleaned if r.get("helpful") is False)
        return {"enabled": True, "helpful": helpful, "unhelpful": unhelpful, "recent": cleaned}


activity_store = CosmosActivityStore()


class QueryRequest(BaseModel):
    query: str
    history: list = []
    top_k: int = 8


class SessionPayload(BaseModel):
    id: str
    title: str
    createdAt: Optional[str] = None
    messages: list = []
    lastInspection: Optional[dict] = None


class FeedbackPayload(BaseModel):
    helpful: bool
    query: str = ""
    answer: str = ""
    active_product: Optional[str] = None
    sources: list = []
    session_id: Optional[str] = None
    comment: Optional[str] = None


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
        "embed_provider": getattr(agent_module, "EMBED_PROVIDER", "gemini"),
        "vector_store": getattr(agent, "vector_store", "chroma") if agent else None,
        "cloud_sessions_enabled": activity_store.enabled,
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


@app.post("/api/chat/stream")
def chat_stream(req: QueryRequest):
    if not agent:
        raise HTTPException(status_code=500, detail="Emerson Product Agent not initialized.")

    user_query = req.query.strip()
    if not user_query:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    def event_generator():
        try:
            for event in agent.answer_query_stream(user_query, history=req.history, top_k=req.top_k):
                yield f"data: {json.dumps(event)}\n\n"
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'detail': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/api/sessions")
def list_sessions():
    return {"enabled": activity_store.enabled, "sessions": activity_store.list_sessions()}


@app.post("/api/sessions")
def upsert_session(payload: SessionPayload):
    saved = activity_store.upsert_session(payload.model_dump())
    return {"saved": saved, "id": payload.id}


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str):
    deleted = activity_store.delete_session(session_id)
    return {"deleted": deleted, "id": session_id}


@app.post("/api/feedback")
def submit_feedback(payload: FeedbackPayload):
    fb_id = activity_store.save_feedback(payload.model_dump())
    return {"saved": fb_id is not None, "feedback_id": fb_id}


@app.get("/api/feedback/summary")
def feedback_summary():
    return activity_store.get_feedback_summary()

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

