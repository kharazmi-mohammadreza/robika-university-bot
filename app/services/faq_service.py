"""
faq_service.py — FAQ service layer for Robika University Bot.

Loads FAQ data from RAG/faq_structured.json and provides:
- Browse sections/subsections
- Search
- Question/answer retrieval
- Seeding into database
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger("helpdesk-bot")


class FAQService:
    def __init__(self, rag_dir: Path | str, db: Any | None = None):
        self.rag_dir = Path(rag_dir)
        self.db = db
        self._sections: list[dict[str, Any]] = []
        self._questions: dict[str, dict[str, Any]] = {}
        self._subsections: dict[str, dict[str, Any]] = {}
        self._loaded = False

    def _load(self) -> None:
        if self._loaded:
            return
        faq_file = self.rag_dir / "faq_structured.json"
        if faq_file.exists():
            with open(faq_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = {"sections": []}

        self._sections = []
        qid = 1
        for si, section in enumerate(data.get("sections", [])):
            if not section.get("subsection"):
                continue
            section_key = f"s{si}"
            self._sections.append({
                "key": section_key,
                "title": section["title"],
                "index": si,
                "subsections": [],
            })
            for subi, subsection in enumerate(section["subsection"]):
                sub_key = f"s{si}_sub{subi}"
                self._subsections[sub_key] = {
                    "title": subsection["title"],
                    "section_key": section_key,
                    "questions": [],
                }
                self._sections[-1]["subsections"].append(sub_key)
                for q in subsection.get("questions", []):
                    q_key = f"q{qid}"
                    self._questions[q_key] = {
                        "key": q_key,
                        "section": section["title"],
                        "subsection": subsection["title"],
                        "number": q["number"],
                        "question": q["question"],
                        "answer": q["answer"],
                        "source": q.get("source", ""),
                        "sub_key": sub_key,
                    }
                    self._subsections[sub_key]["questions"].append(q_key)
                    qid += 1
        self._loaded = True
        logger.info("FAQ loaded: %d sections, %d questions", len(self._sections), len(self._questions))

    def sections(self) -> list[dict[str, Any]]:
        self._load()
        return self._sections

    def subsection_questions(self, sub_key: str) -> list[dict[str, Any]]:
        self._load()
        if sub_key not in self._subsections:
            return []
        return [self._questions[qk] for qk in self._subsections[sub_key]["questions"]]

    def search(self, query: str, limit: int = 10) -> list[dict[str, Any]]:
        self._load()
        q = query.strip().lower()
        if len(q) < 2:
            return []
        results = []
        for info in self._questions.values():
            hay = f"{info['question']} {info['answer']} {info['section']} {info['subsection']}".lower()
            if q in hay:
                results.append(info)
        return results[:limit]

    def get_question(self, q_key: str) -> dict[str, Any] | None:
        self._load()
        return self._questions.get(q_key)

    async def seed_to_db(self) -> int:
        """Seed all FAQ items into the database. Returns count."""
        self._load()
        if not self.db:
            logger.warning("No database provided — skipping FAQ seed")
            return 0
        items = []
        for info in self._questions.values():
            items.append({
                "category": info["section"],
                "subcategory": info["subsection"],
                "question": info["question"],
                "answer": info["answer"],
                "source": info.get("source", ""),
                "keywords": "",
            })
        return await self.db.seed_faq(items)
