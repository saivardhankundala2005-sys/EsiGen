import os
import sys
import json
import time
import hmac
import base64
import hashlib
from datetime import datetime, timezone
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

# Import the Emerson Agent
import agent as agent_module
from agent import EmersonProductAgent

AUTH_SECRET = (
    os.getenv("ESIGEN_AUTH_SECRET")
    or os.getenv("AUTH_SECRET")
    or os.getenv("COSMOS_KEY")
    or os.getenv("AZURE_FOUNDRY_API_KEY")
    or "emerson-esigen-dev-secret"
).encode("utf-8")

ADMIN_EMAILS = {
    e.strip().lower()
    for e in os.getenv("ADMIN_EMAILS", "").split(",")
    if e.strip()
}


def _is_admin_email(email: Optional[str]) -> bool:
    return bool(email and email.strip().lower() in ADMIN_EMAILS)


def _hash_password(password: str, salt_hex: Optional[str] = None):
    salt = bytes.fromhex(salt_hex) if salt_hex else os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 100_000)
    return dk.hex(), salt.hex()


def _verify_password(password: str, expected_hash: str, salt_hex: str) -> bool:
    computed, _ = _hash_password(password, salt_hex)
    return hmac.compare_digest(computed, expected_hash)


def _sign_token(user_dict: dict, ttl_seconds: int = 7 * 24 * 3600) -> str:
    payload = {
        "email": user_dict["email"],
        "name": user_dict.get("name", ""),
        "department": user_dict.get("department", ""),
        "role": user_dict.get("role", "engineer"),
        "exp": int(time.time()) + ttl_seconds
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload).encode("utf-8")).decode("ascii")
    sig = hmac.new(AUTH_SECRET, raw.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{raw}.{sig}"


def _verify_token(token: Optional[str]) -> Optional[dict]:
    if not token or "." not in token:
        return None
    try:
        raw, sig = token.split(".", 1)
        expected_sig = hmac.new(AUTH_SECRET, raw.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        payload = json.loads(base64.urlsafe_b64decode(raw.encode("ascii")).decode("utf-8"))
        if payload.get("exp", 0) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def _extract_bearer_user(authorization: Optional[str]) -> Optional[dict]:
    if not authorization:
        return None
    parts = authorization.strip().split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return _verify_token(parts[1].strip())
    return None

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
        self._mem_users = {}
        self._mem_visits = []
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
            print("[Cosmos Activity Store Ready] Cloud users, visits, sessions & feedback enabled.")
        except Exception as e:
            print(f"[Cosmos Activity Store Warning] Cloud persistence disabled: {e}")
            self.container = None

    @property
    def enabled(self):
        return self.container is not None

    @staticmethod
    def _strip_cosmos_fields(doc):
        return {k: v for k, v in doc.items() if not k.startswith("_") and k != "record_type"}

    # --- User Authentication & Visit Audit ---
    def get_user(self, email: str):
        norm = email.strip().lower()
        if not self.enabled:
            return self._mem_users.get(norm)
        try:
            doc = self.container.read_item(item=norm, partition_key="user")
            return self._strip_cosmos_fields(doc)
        except Exception:
            return None

    def upsert_user(self, user_doc: dict):
        norm = user_doc["email"].strip().lower()
        doc = {**user_doc, "id": norm, "email": norm, "record_type": "user"}
        if not self.enabled:
            self._mem_users[norm] = self._strip_cosmos_fields(doc)
            return True
        self.container.upsert_item(doc)
        return True

    def record_visit(self, user: dict, action: str = "login", user_agent: str = ""):
        now_iso = datetime.now(timezone.utc).isoformat()
        visit = {
            "id": f"visit_{int(time.time() * 1000)}_{os.urandom(2).hex()}",
            "record_type": "visit",
            "email": user["email"],
            "name": user.get("name", ""),
            "department": user.get("department", ""),
            "action": action,
            "user_agent": (user_agent or "")[:200],
            "visitedAt": now_iso
        }
        if not self.enabled:
            self._mem_visits.insert(0, self._strip_cosmos_fields(visit))
            return True
        self.container.upsert_item(visit)
        return True

    def list_users(self, limit=100):
        if not self.enabled:
            return [
                {k: v for k, v in u.items() if k not in ("password_hash", "salt")}
                for u in self._mem_users.values()
            ]
        rows = list(self.container.query_items(
            query=f"SELECT TOP {int(limit)} c.id, c.email, c.name, c.department, c.role, c.createdAt, c.lastLoginAt, c.loginCount FROM c WHERE c.record_type = 'user' ORDER BY c.lastLoginAt DESC",
            partition_key="user"
        ))
        return rows

    def list_visits(self, limit=50):
        if not self.enabled:
            return self._mem_visits[:limit]
        rows = list(self.container.query_items(
            query=f"SELECT TOP {int(limit)} * FROM c WHERE c.record_type = 'visit' ORDER BY c.visitedAt DESC",
            partition_key="visit"
        ))
        return [self._strip_cosmos_fields(r) for r in rows]

    # --- Per-User Cloud Sessions ---
    def list_sessions(self, user_email: Optional[str] = None, limit=40):
        if not self.enabled:
            return []
        if user_email:
            rows = list(self.container.query_items(
                query=f"SELECT TOP {int(limit)} * FROM c WHERE c.record_type = 'session' AND c.user_email = @email ORDER BY c.updatedAt DESC",
                parameters=[{"name": "@email", "value": user_email.strip().lower()}],
                partition_key="session"
            ))
        else:
            rows = list(self.container.query_items(
                query=f"SELECT TOP {int(limit)} * FROM c WHERE c.record_type = 'session' ORDER BY c.updatedAt DESC",
                partition_key="session"
            ))
        return [self._strip_cosmos_fields(r) for r in rows]

    def upsert_session(self, session_data: dict, user_email: Optional[str] = None):
        if not self.enabled:
            return False
        doc = dict(session_data)
        doc["record_type"] = "session"
        if user_email:
            doc["user_email"] = user_email.strip().lower()
        doc["updatedAt"] = datetime.now(timezone.utc).isoformat()
        self.container.upsert_item(doc)
        return True

    def delete_session(self, session_id: str, user_email: Optional[str] = None):
        if not self.enabled:
            return False
        try:
            if user_email:
                existing = self.container.read_item(item=session_id, partition_key="session")
                if existing.get("user_email") and existing.get("user_email") != user_email.strip().lower():
                    return False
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

    def get_admin_analytics(self):
        if not self.enabled:
            return {
                "enabled": False,
                "total_sessions": 0,
                "total_user_queries": 0,
                "total_feedback": 0,
                "helpful_count": 0,
                "unhelpful_count": 0,
                "satisfaction_rate_pct": 0.0,
                "top_products": [],
                "recent_feedback": []
            }

        sessions = self.list_sessions(limit=100)
        fb = self.get_feedback_summary(limit=100)
        recent_fb = fb.get("recent", [])
        helpful = fb.get("helpful", 0)
        unhelpful = fb.get("unhelpful", 0)
        total_fb = helpful + unhelpful
        sat_pct = round((100.0 * helpful / total_fb), 1) if total_fb > 0 else 100.0

        product_counts = {}
        total_queries = 0
        for s in sessions:
            for msg in (s.get("messages") or []):
                if msg.get("role") == "user":
                    total_queries += 1
                elif msg.get("role") == "assistant":
                    prod = (msg.get("active_product") or "").strip()
                    if prod:
                        product_counts[prod] = product_counts.get(prod, 0) + 1

        for r in recent_fb:
            prod = (r.get("active_product") or "").strip()
            if prod and prod not in product_counts:
                product_counts[prod] = 1

        top_products = [
            {"product": k, "count": v}
            for k, v in sorted(product_counts.items(), key=lambda kv: kv[1], reverse=True)[:10]
        ]

        users = self.list_users(limit=100)
        visits = self.list_visits(limit=50)

        return {
            "enabled": True,
            "total_sessions": len(sessions),
            "total_user_queries": total_queries,
            "total_feedback": total_fb,
            "helpful_count": helpful,
            "unhelpful_count": unhelpful,
            "satisfaction_rate_pct": sat_pct,
            "total_users": len(users),
            "total_visits": len(visits),
            "top_products": top_products,
            "recent_feedback": recent_fb,
            "recent_visits": visits,
            "users": users
        }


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


class SignupRequest(BaseModel):
    name: str
    email: str
    password: str
    department: str = "Engineering"


class LoginRequest(BaseModel):
    email: str
    password: str


class FeedbackPayload(BaseModel):
    helpful: bool
    query: str = ""
    answer: str = ""
    active_product: Optional[str] = None
    sources: list = []
    session_id: Optional[str] = None
    comment: Optional[str] = None
    user_email: Optional[str] = None
    user_name: Optional[str] = None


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


@app.post("/api/auth/signup")
def auth_signup(req: SignupRequest, request: Request):
    name = req.name.strip()
    email = req.email.strip().lower()
    password = req.password
    department = req.department.strip() or "Engineering"

    if not name or "@" not in email or len(password) < 4:
        raise HTTPException(status_code=400, detail="Provide a valid name, email, and password (min 4 characters).")

    if activity_store.get_user(email):
        raise HTTPException(status_code=409, detail="An account with this email already exists. Please sign in.")

    pw_hash, salt_hex = _hash_password(password)
    now_iso = datetime.now(timezone.utc).isoformat()
    role = "admin" if _is_admin_email(email) else "engineer"
    user_doc = {
        "email": email,
        "name": name,
        "department": department,
        "role": role,
        "password_hash": pw_hash,
        "salt": salt_hex,
        "createdAt": now_iso,
        "lastLoginAt": now_iso,
        "loginCount": 1
    }
    activity_store.upsert_user(user_doc)
    activity_store.record_visit(user_doc, action="signup", user_agent=request.headers.get("user-agent", ""))

    public_user = {"email": email, "name": name, "department": department, "role": role}
    token = _sign_token(public_user)
    return {"token": token, "user": public_user}


@app.post("/api/auth/login")
def auth_login(req: LoginRequest, request: Request):
    email = req.email.strip().lower()
    user_doc = activity_store.get_user(email)
    if not user_doc or not _verify_password(req.password, user_doc.get("password_hash", ""), user_doc.get("salt", "")):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    now_iso = datetime.now(timezone.utc).isoformat()
    role = "admin" if _is_admin_email(email) else user_doc.get("role", "engineer")
    user_doc["role"] = role
    user_doc["lastLoginAt"] = now_iso
    user_doc["loginCount"] = int(user_doc.get("loginCount", 0)) + 1
    activity_store.upsert_user(user_doc)
    activity_store.record_visit(user_doc, action="login", user_agent=request.headers.get("user-agent", ""))

    public_user = {
        "email": user_doc["email"],
        "name": user_doc.get("name", ""),
        "department": user_doc.get("department", ""),
        "role": role
    }
    token = _sign_token(public_user)
    return {"token": token, "user": public_user}


@app.get("/api/auth/me")
def auth_me(request: Request, track_visit: int = 0, authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Not authenticated.")
    if _is_admin_email(user.get("email")):
        user["role"] = "admin"
    if track_visit:
        activity_store.record_visit(user, action="workspace_visit", user_agent=request.headers.get("user-agent", ""))
    return {"user": user}


@app.get("/api/sessions")
def list_sessions(authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    user_email = user["email"] if user else None
    return {"enabled": activity_store.enabled, "sessions": activity_store.list_sessions(user_email=user_email)}


@app.post("/api/sessions")
def upsert_session(payload: SessionPayload, authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    user_email = user["email"] if user else None
    saved = activity_store.upsert_session(payload.model_dump(), user_email=user_email)
    return {"saved": saved, "id": payload.id}


@app.delete("/api/sessions/{session_id}")
def delete_session(session_id: str, authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    user_email = user["email"] if user else None
    deleted = activity_store.delete_session(session_id, user_email=user_email)
    return {"deleted": deleted, "id": session_id}


@app.post("/api/feedback")
def submit_feedback(payload: FeedbackPayload, authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    data = payload.model_dump()
    if user:
        data["user_email"] = user["email"]
        data["user_name"] = user.get("name", "")
    fb_id = activity_store.save_feedback(data)
    return {"saved": fb_id is not None, "feedback_id": fb_id}


@app.get("/api/feedback/summary")
def feedback_summary():
    return activity_store.get_feedback_summary()


@app.get("/api/admin/analytics")
def admin_analytics(authorization: Optional[str] = Header(default=None)):
    user = _extract_bearer_user(authorization)
    if not user:
        raise HTTPException(status_code=401, detail="Authentication required to view admin analytics.")
    if not _is_admin_email(user.get("email")) and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required. Your email is not in ADMIN_EMAILS.")
    data = activity_store.get_admin_analytics()
    data["system"] = {
        "indexed_chunks": agent.get_chunk_count() if agent and hasattr(agent, "get_chunk_count") else 0,
        "llm_provider": getattr(agent, "llm_provider", "gemini") if agent else None,
        "embed_provider": getattr(agent_module, "EMBED_PROVIDER", "gemini"),
        "vector_store": getattr(agent, "vector_store", "chroma") if agent else None
    }
    return data


@app.get("/admin")
def serve_admin():
    admin_file = os.path.join(static_dir, "admin.html")
    if os.path.exists(admin_file):
        return FileResponse(admin_file)
    raise HTTPException(status_code=404, detail="Admin dashboard not found.")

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

