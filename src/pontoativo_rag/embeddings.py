"""Geração de embeddings com carregamento tardio do modelo."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from threading import Lock
from typing import Any


def _default_factory(model_name: str):
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


# Um modelo por nome no processo: os fluxos da aba Dúvidas e da barra do mapa
# têm recuperadores separados, e o E5 (~1,1 GB) não cabe duas vezes na memória
# de um servidor pequeno. A trava é por modelo, compartilhada pelos provedores.
_MODELOS: dict[str, Any] = {}
_TRAVAS: dict[str, Lock] = {}
_TRAVA_GERAL = Lock()


def _trava_do_modelo(model_name: str) -> Lock:
    with _TRAVA_GERAL:
        return _TRAVAS.setdefault(model_name, Lock())


def _modelo_compartilhado(model_name: str):
    # Chamado com a trava do modelo já obtida pelo provedor.
    if model_name not in _MODELOS:
        _MODELOS[model_name] = _default_factory(model_name)
    return _MODELOS[model_name]


def aquecer(model_name: str) -> None:
    """Carrega o modelo antes da primeira pergunta (o servidor chama ao iniciar)."""
    EmbeddingProvider(model_name).encode_query(["aquecimento"])


class EmbeddingProvider:
    def __init__(
        self,
        model_name: str,
        *,
        batch_size: int = 32,
        model_factory: Callable[[str], Any] | None = None,
    ) -> None:
        self.model_name = model_name
        self.batch_size = batch_size
        compartilhado = model_factory is None
        self._model_factory = _modelo_compartilhado if compartilhado else model_factory
        self._model = None
        self._lock = _trava_do_modelo(model_name) if compartilhado else Lock()

    def encode_query(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode(texts, "query")

    def encode(self, texts: Sequence[str]) -> list[list[float]]:
        return self._encode(texts, "passage")

    def _encode(self, texts: Sequence[str], role: str) -> list[list[float]]:
        if not texts:
            return []
        if self.model_name in {
            "intfloat/multilingual-e5-base", "intfloat/multilingual-e5-small",
            "intfloat/multilingual-e5-large",
        }:
            texts = [f"{role}: {text}" for text in texts]
        with self._lock:
            if self._model is None:
                self._model = self._model_factory(self.model_name)
            vectors = self._model.encode(
                list(texts),
                batch_size=self.batch_size,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        if hasattr(vectors, "tolist"):
            vectors = vectors.tolist()
        return [[float(value) for value in vector] for vector in vectors]

