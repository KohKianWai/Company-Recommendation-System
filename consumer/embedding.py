"""Chooses what text represents a company, and turns it into a vector."""

from functools import lru_cache
from typing import Final, Literal

import numpy as np
from fastembed import TextEmbedding

from consumer.events import CompanyUpserted

# Multilingual because the feed describes the same businesses in both English and Malay.
MODEL: Final = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

type EmbeddingSource = Literal["description", "fallback"]


def embedding_text(event: CompanyUpserted) -> tuple[str, EmbeddingSource]:
    """Return the text to embed and where it came from.

    Without a description we fall back to industry and name, so that every company can still
    appear in recommendations.
    """
    if event.nature_of_business:
        return event.nature_of_business, "description"
    return ". ".join(filter(None, [event.industry, event.company_name])), "fallback"


class Embedder:
    """Runs the model on the CPU."""

    def __init__(self) -> None:
        self._model = TextEmbedding(MODEL)
        # Many companies share a description, so most calls never reach the model.
        self.embed = lru_cache(maxsize=10_000)(self._embed)

    def _embed(self, text: str) -> np.ndarray:
        return next(iter(self._model.embed([text])))
