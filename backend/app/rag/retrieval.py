"""Small local lexical retriever for the prototype's equipment guidance."""

import re
from pathlib import Path

from app.schemas.assistant import ChatSource

_KNOWLEDGE_DIR = Path(__file__).parent / "knowledge"
_STOP = {
    "the",
    "and",
    "for",
    "with",
    "what",
    "when",
    "how",
    "from",
    "that",
    "this",
    "are",
    "can",
    "should",
    "does",
    "about",
    "our",
    "your",
    "will",
}


def retrieve(question: str, limit: int = 3) -> list[ChatSource]:
    terms = {
        term
        for term in re.findall(r"[a-z0-9]+", question.lower())
        if len(term) > 2 and term not in _STOP
    }
    chunks: list[tuple[int, ChatSource]] = []
    for path in _KNOWLEDGE_DIR.glob("*.md"):
        section = path.stem.replace("-", " ").title()
        body: list[str] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                if body:
                    excerpt = " ".join(body).strip()
                    score = sum(1 for term in terms if term in excerpt.lower())
                    if score:
                        chunks.append(
                            (
                                score,
                                ChatSource(
                                    title=path.stem,
                                    section=section,
                                    excerpt=excerpt[:900],
                                ),
                            )
                        )
                section = line[3:].strip()
                body = []
            elif line.strip() and not line.startswith("#"):
                body.append(line.strip())
        if body:
            excerpt = " ".join(body).strip()
            score = sum(1 for term in terms if term in excerpt.lower())
            if score:
                chunks.append(
                    (
                        score,
                        ChatSource(
                            title=path.stem,
                            section=section,
                            excerpt=excerpt[:900],
                        ),
                    )
                )
    chunks.sort(key=lambda item: item[0], reverse=True)
    if chunks:
        return [source for _, source in chunks[:limit]]
    # Supply general safety/scope context for questions with no lexical hit.
    return [
        ChatSource(
            title="generic-gearbox-maintenance-guidance",
            section="Scope",
            excerpt=(
                "Prototype guidance only. Confirm the installed equipment manual, "
                "commissioned baselines, and site procedures. Generated recommendations "
                "require qualified human review."
            ),
        )
    ]
