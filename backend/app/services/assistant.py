"""Retrieval-grounded assistant for the current equipment prototype."""

import json
import logging
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.telemetry import TelemetryReading
from app.rag.retrieval import retrieve
from app.schemas.assistant import ChatRequest, ChatResponse

logger = logging.getLogger(__name__)


def answer_question(db: Session, request: ChatRequest) -> ChatResponse:
    statement = select(TelemetryReading).order_by(TelemetryReading.received_at.desc()).limit(500)
    records = list(db.scalars(statement))
    if request.asset_id:
        records = [row for row in records if row.asset_id == request.asset_id]
    current = records[0] if records else None
    sources = retrieve(request.question)
    if current:
        status = (
            "above configured prototype threshold"
            if current.threshold_hits
            else "within configured prototype thresholds"
        )
        reading_text = ", ".join(
            f"{name}: {value:g} {current.units.get(name, '')}".strip()
            for name, value in current.parameters.items()
        )
        threshold_text = "; ".join(
            (
                f"{hit['parameter']} {hit['value']:g} {hit.get('unit') or ''} "
                f"(marker {hit['threshold']:g})"
            ).strip()
            for hit in current.threshold_hits
        )
        answer = (
            f"Latest stored reading for {current.asset_name} at {current.location} "
            f"({current.observed_at.isoformat()}): {reading_text}. It is {status}."
        )
        if threshold_text:
            answer += f" Flagged values: {threshold_text}."
        answer += (
            " Use the cited guidance to compare trends with the installed OEM limits "
            "and commissioned baseline. Check sensor condition and operating context; "
            "have qualified maintenance staff inspect and approve any action. Follow "
            "site isolation and lockout procedures before physical inspection."
        )
        asset_id, asset_name = current.asset_id, current.asset_name
    else:
        answer = (
            "No telemetry is stored yet for this equipment. Start the simulator or send "
            "a reading, then ask again. The retrieved material is generic gearbox "
            "guidance and does not establish site-specific limits or a diagnosis."
        )
        asset_id = asset_name = None
        reading_text = None
        threshold_text = ""
    settings = get_settings()
    mode = "local-retrieval (prototype; no external LLM configured)"
    api_key = settings.llm_api_key.get_secret_value()
    if api_key and settings.llm_base_url and settings.llm_model:
        context = "\n\n".join(
            f"[{source.title} — {source.section}] {source.excerpt}" for source in sources
        )
        telemetry_context = json.dumps(
            {
                "asset": asset_name,
                "asset_id": asset_id,
                "readings": current.parameters if current else None,
                "units": current.units if current else None,
                "abnormal": bool(current and current.threshold_hits),
                "threshold_hits": current.threshold_hits if current else [],
            }
        )
        system_prompt = (
            "You are a cautious industrial maintenance decision-support assistant. "
            "Answer using only the provided retrieved guidance and telemetry. Never "
            "invent limits, diagnoses, or completed actions. State uncertainty, give "
            "practical inspection questions, recommend OEM/site procedures, and say "
            "recommendations need qualified human approval. Cite source title and "
            "section in prose."
        )
        user_prompt = (
            f"Question: {request.question}\n\nLatest telemetry: {telemetry_context}"
            f"\n\nRetrieved guidance:\n{context}"
        )
        payload = json.dumps(
            {
                "model": settings.llm_model,
                "temperature": 0.2,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
            }
        ).encode()
        endpoint = settings.llm_base_url.rstrip("/")
        if not endpoint.endswith("/chat/completions"):
            endpoint += "/chat/completions"
        try:
            http_request = Request(
                endpoint,
                data=payload,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urlopen(http_request, timeout=20) as response:
                result = json.loads(response.read())
            generated = result["choices"][0]["message"]["content"]
            if isinstance(generated, str) and generated.strip():
                answer = generated.strip()
                mode = f"RAG + LLM ({settings.llm_model})"
        except HTTPError as exc:
            provider_error = exc.read(1000).decode("utf-8", errors="replace")
            logger.warning(
                "LLM provider returned HTTP %s: %s",
                exc.code,
                provider_error[:500],
            )
            mode = "local-retrieval fallback (LLM unavailable)"
        except Exception as exc:
            # Keep the local grounded response available if the optional provider is offline.
            logger.warning(
                "LLM request failed; using local retrieval fallback (%s)",
                type(exc).__name__,
            )
            mode = "local-retrieval fallback (LLM unavailable)"
    return ChatResponse(
        answer=answer,
        mode=mode,
        asset_id=asset_id,
        asset_name=asset_name,
        current_readings=current.parameters if current else None,
        units=current.units if current else None,
        abnormal=bool(current and current.threshold_hits),
        threshold_hits=current.threshold_hits if current else [],
        sources=sources,
    )
