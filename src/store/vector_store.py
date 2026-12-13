"""Portable vector/document store (collection API).

Uses a shared TF-IDF vectorizer fitted on the learning catalogue so offline
(batch) and online (on-demand) retrieval share the same embedding space —
the assignment-level equivalent of a model registry pin. Sentence-transformers
or Chroma can be swapped behind this interface without changing callers.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from src.settings import VECTOR_DIR, ensure_output_dirs
from src.utils import dump_json, load_json


class VectorStore:
    def __init__(self, root: Path | None = None) -> None:
        ensure_output_dirs()
        self.root = root or VECTOR_DIR
        self.root.mkdir(parents=True, exist_ok=True)
        self.vectorizer = TfidfVectorizer(ngram_range=(1, 2), min_df=1)
        self._fitted = False
        self.collections: dict[str, list[dict[str, Any]]] = {
            "jds": [],
            "modules": [],
            "rubrics": [],
            "adhoc_docs": [],
        }

    def add(self, collection: str, doc_id: str, text: str, metadata: dict | None = None) -> None:
        self.collections.setdefault(collection, []).append(
            {"id": doc_id, "text": text, "metadata": metadata or {}}
        )
        self._fitted = False

    def fit(self) -> None:
        corpus = [d["text"] for docs in self.collections.values() for d in docs]
        if not corpus:
            corpus = ["empty catalogue placeholder"]
        self.vectorizer.fit(corpus)
        for docs in self.collections.values():
            if not docs:
                continue
            matrix = self.vectorizer.transform([d["text"] for d in docs])
            for i, doc in enumerate(docs):
                doc["vector"] = matrix[i]
        self._fitted = True

    def query(self, collection: str, text: str, k: int = 5) -> list[dict[str, Any]]:
        if not self._fitted:
            self.fit()
        docs = self.collections.get(collection, [])
        if not docs:
            return []
        q = self.vectorizer.transform([text])
        matrix = self.vectorizer.transform([d["text"] for d in docs])
        sims = cosine_similarity(q, matrix).ravel()
        order = np.argsort(-sims)[:k]
        results = []
        for idx in order:
            item = docs[int(idx)]
            results.append(
                {
                    "id": item["id"],
                    "score": float(sims[int(idx)]),
                    "text": item["text"][:500],
                    "metadata": item["metadata"],
                }
            )
        return results

    def cosine(self, text_a: str, text_b: str) -> float:
        if not self._fitted:
            self.fit()
        a, b = self.vectorizer.transform([text_a, text_b])
        return float(cosine_similarity(a, b)[0, 0])

    def persist(self) -> None:
        payload = {
            name: [{"id": d["id"], "text": d["text"], "metadata": d["metadata"]} for d in docs]
            for name, docs in self.collections.items()
        }
        dump_json(self.root / "collections.json", payload)

    def load(self) -> None:
        path = self.root / "collections.json"
        if not path.exists():
            return
        payload = load_json(path)
        self.collections = payload
        self.fit()


def module_text(mod: dict) -> str:
    skills = " ".join(mod.get("skills", []))
    tracks = " ".join(mod.get("track", []))
    return f"{mod['title']} {skills} {tracks} {mod.get('eval_task', '')}"
