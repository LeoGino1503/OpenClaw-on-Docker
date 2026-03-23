from fastapi import FastAPI
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# `uvicorn backend.main:app` from repo root -> package `backend`; relative import OK.
# `uvicorn main:app` from `backend/` -> loaded as top-level `main`; use sibling import.
if __package__:
    from .agent import AgentError, get_public_llm_config, ollama_tcp_probe, run_agent
else:
    from agent import AgentError, get_public_llm_config, ollama_tcp_probe, run_agent

app = FastAPI(title="Mini OpenClaw API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/debug/llm")
def debug_llm() -> dict:
    """Which LLM URL/model the backend is using (no secrets)."""
    return get_public_llm_config()


@app.get("/debug/ollama-tcp")
def debug_ollama_tcp() -> dict:
    """TCP connect test from this server to Ollama (diagnose Docker network / proxy)."""
    return ollama_tcp_probe()


@app.post("/chat")
def chat(req: ChatRequest) -> dict:
    try:
        response = run_agent(req.message)
        return {"response": response}
    except AgentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
