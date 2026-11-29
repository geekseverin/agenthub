"""Cache disque des reponses du modele, pour rejouer les evaluations sans reseau."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any, cast

from pydantic import BaseModel

from agenthub.domain import Usage
from agenthub.llm.base import LLMClient, LLMResult


def _key(*parts: str) -> str:
    return hashlib.sha256("||".join(parts).encode("utf-8")).hexdigest()


class CachingLLMClient(LLMClient):
    """Enveloppe un client reel et met en cache generate / structured / embed.

    Le streaming n'est pas mis en cache : les evaluations utilisent `generate`.
    """

    def __init__(self, inner: LLMClient, cache_dir: str | Path = ".cache/llm") -> None:
        self._inner = inner
        self._dir = Path(cache_dir)
        self._dir.mkdir(parents=True, exist_ok=True)
        self.generation_model = inner.generation_model
        self.embedding_model = inner.embedding_model
        self.embedding_dim = inner.embedding_dim

    def _path(self, key: str) -> Path:
        return self._dir / f"{key}.json"

    def _load(self, key: str) -> dict[str, Any] | None:
        p = self._path(key)
        if p.exists():
            return cast("dict[str, Any]", json.loads(p.read_text(encoding="utf-8")))
        return None

    def _save(self, key: str, data: dict[str, Any]) -> None:
        self._path(key).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def generate(self, system: str, user: str, *, temperature: float | None = None) -> LLMResult:
        key = _key("gen", self.generation_model, system, user)
        cached = self._load(key)
        if cached is not None:
            return LLMResult.model_validate(cached)
        result = self._inner.generate(system, user, temperature=temperature)
        self._save(key, result.model_dump())
        return result

    def stream(
        self, system: str, user: str, usage: Usage, *, temperature: float | None = None
    ) -> Iterator[str]:
        yield from self._inner.stream(system, user, usage, temperature=temperature)

    def generate_structured(
        self, system: str, user: str, schema: type[BaseModel]
    ) -> tuple[BaseModel, Usage]:
        key = _key("struct", self.generation_model, schema.__name__, system, user)
        cached = self._load(key)
        if cached is not None:
            return schema.model_validate(cached["obj"]), Usage.model_validate(cached["usage"])
        obj, usage = self._inner.generate_structured(system, user, schema)
        self._save(key, {"obj": obj.model_dump(), "usage": usage.model_dump()})
        return obj, usage

    def embed(self, texts: list[str]) -> list[list[float]]:
        out: list[list[float]] = []
        missing: list[tuple[int, str]] = []
        for i, text in enumerate(texts):
            cached = self._load(_key("emb", self.embedding_model, str(self.embedding_dim), text))
            if cached is not None:
                out.append(cached["vector"])
            else:
                out.append([])
                missing.append((i, text))
        if missing:
            vectors = self._inner.embed([t for _, t in missing])
            for (i, text), vector in zip(missing, vectors, strict=True):
                out[i] = vector
                self._save(
                    _key("emb", self.embedding_model, str(self.embedding_dim), text),
                    {"vector": vector},
                )
        return out

    def list_models(self) -> list[str]:
        return self._inner.list_models()
