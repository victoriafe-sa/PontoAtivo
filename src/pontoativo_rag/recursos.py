"""Montagem dos recursos compartilhados pelas consultas documentais."""

from .clientes_llm import GeminiClient
from .configuracao import Settings
from .execucao import ClienteControlado
from .geracao import LLMClient, OllamaClient, OpenAIClient
from .recuperacao import Retriever


def criar_recuperador(settings: Settings, *, reranker: str = "hibrido") -> Retriever:
    from .armazenamento import ChromaStore
    from .embeddings import EmbeddingProvider

    store = ChromaStore(
        settings.vector_db_dir,
        settings.collection_name,
        embedding_model=settings.embedding_model,
    )
    if store.count() == 0:
        raise SystemExit(
            "O banco vetorial está vazio. Execute antes: python -m pontoativo_rag.ingestao"
        )
    return Retriever(
        EmbeddingProvider(settings.embedding_model), store, top_k=settings.top_k,
        reranker="hibrido_lexical" if settings.busca_lexical and reranker == "hibrido" else reranker, distance_scale=settings.distance_scale,
    )


def criar_cliente(settings: Settings, *, num_predict: int | None = None, model: str | None = None) -> LLMClient:
    if settings.llm_provider == "gemini":
        cliente = GeminiClient(settings.gemini_api_key, settings)
    elif settings.llm_provider in {"openai", "groq", "deepseek", "azure_deepseek"}:
        cliente = OpenAIClient(settings.llm_api_url, model or settings.llm_api_model, settings.llm_api_key,
                            settings.llm_api_timeout, settings.llm_api_max_tokens, settings.llm_provider)
    else:
        cliente = OllamaClient(
            settings.ollama_base_url,
            model or settings.ollama_model,
            settings.ollama_timeout_seconds,
            num_ctx=settings.ollama_num_ctx,
            num_predict=num_predict if num_predict is not None else settings.ollama_num_predict,
            keep_alive=settings.ollama_keep_alive,
        )

    return controlar_cliente(cliente, settings)


def controlar_cliente(cliente, settings):
    return ClienteControlado(cliente, simultaneas=settings.llm_simultaneas,
                             fila=settings.llm_fila, max_caracteres=settings.llm_max_caracteres)
