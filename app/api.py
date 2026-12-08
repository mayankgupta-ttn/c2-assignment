"""FastAPI HTTP server exposing POST /ask (with Swagger UI at /docs)."""

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field
import uvicorn

from app import agent, audit, auth, config

app = FastAPI(
    title="Secure Knowledge Assistant API",
    description="Team-scoped RAG assistant with citation grounding and strict API-key access control.",
    version="1.0.0",
)


class AskRequest(BaseModel):
    question: str = Field(..., min_length=1, description="Employee question to answer.")


class AskResponse(BaseModel):
    answer: str
    citations: list[str]


@app.get("/health")
def health() -> dict[str, str]:
    """Simple health check for Docker and monitoring."""
    return {"status": "ok"}


@app.post("/ask", response_model=AskResponse)
def ask(
    payload: AskRequest,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
) -> AskResponse:
    """Answer an employee question strictly within the caller's authorized team scope."""
    try:
        team = auth.resolve_team(x_api_key)
    except auth.AuthError as exc:
        audit.log_event(
            team="unknown",
            key_prefix=auth.key_prefix(x_api_key),
            tool="ask",
            query=payload.question,
            outcome="denied_401",
        )
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc

    result = agent.run_agent(api_key=x_api_key, question=payload.question)
    outcome = "not_found" if result["answer"] == config.NOT_FOUND_MESSAGE else "ok"

    audit.log_event(
        team=team,
        key_prefix=auth.key_prefix(x_api_key),
        tool="ask",
        query=payload.question,
        outcome=outcome,
    )
    return AskResponse(answer=result["answer"], citations=result["citations"])


if __name__ == "__main__":
    uvicorn.run("app.api:app", host=config.API_HOST, port=config.API_PORT)
