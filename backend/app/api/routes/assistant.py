"""Question answering grounded in local gearbox guidance and current telemetry."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.assistant import ChatRequest, ChatResponse
from app.services.assistant import answer_question

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/chat", response_model=ChatResponse)
def chat(body: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    """Answer with retrieved prototype guidance and the latest stored reading."""
    return answer_question(db, body)
