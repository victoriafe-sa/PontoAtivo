"""Configuração central do projeto, sem caminhos específicos da máquina."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_EMBEDDING_MODEL = (
    "intfloat/multilingual-e5-base"
)

# Modelo de todo o sistema: mapa, documentos, Dúvidas e cartazes.
PROVEDOR_PADRAO = "deepseek"

# Limiar de abstenção (distância cosseno) calibrado para cada modelo de embeddings.
# Cada modelo espalha as distâncias numa escala própria: no MiniLM, perguntas com
# resposta ficam até 0,38 e sem resposta a partir de 0,46; no E5, entre 0,06 e 0,21.
# E5: faixa sem erro de 0,09 a 0,145 nas 24 perguntas de calibração (17/11/2026);
# 0,12 fica no meio. Modelos fora da lista usam a referência do MiniLM.
REFERENCE_MAX_DISTANCE = 0.45
MAX_DISTANCE_BY_MODEL = {
    "intfloat/multilingual-e5-base": 0.12,
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2": REFERENCE_MAX_DISTANCE,
}


def _load_dotenv(root: Path) -> None:
    """Carrega ``.env`` quando python-dotenv estiver instalado."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(root / ".env", override=False)


def _env_int(name: str, default: int, *, minimum: int = 1) -> int:
    value = int(os.getenv(name, str(default)))
    if value < minimum:
        raise ValueError(f"{name} deve ser maior ou igual a {minimum}.")
    return value


def _env_float(name: str, default: float, *, minimum: float = 0.0) -> float:
    value = float(os.getenv(name, str(default)))
    if value <= minimum:
        raise ValueError(f"{name} deve ser maior que {minimum}.")
    return value


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    normalized = value.strip().casefold()
    if normalized in {"1", "true", "sim", "s", "yes", "on"}:
        return True
    if normalized in {"0", "false", "nao", "não", "n", "no", "off"}:
        return False
    raise ValueError(f"{name} deve ser verdadeiro (1/sim) ou falso (0/não).")


@dataclass(frozen=True, slots=True)
class Settings:
    """Valores usados por todos os componentes do protótipo."""

    root: Path
    sources_dir: Path
    data_dir: Path
    vector_db_dir: Path
    documentation_dir: Path
    evidence_dir: Path
    embedding_model: str
    collection_name: str
    parent_chunk_tokens: int
    chunk_overlap_tokens: int
    embedding_segment_tokens: int
    top_k: int
    ollama_base_url: str
    ollama_model: str
    ollama_timeout_seconds: float
    max_distance: float
    ollama_num_ctx: int = 8192
    ollama_num_predict: int = 400
    ollama_keep_alive: str = "10m"
    structured_answers: bool = True
    max_generation_attempts: int = 3
    # Modelo da barra do mapa (só classifica a pergunta); vazio = o mesmo das respostas.
    ollama_map_model: str = ""
    # Modelo com visão que lê os cartazes enviados no site; vazio = o mesmo das respostas.
    ollama_image_model: str = ""
    gemini_api_key: str = field(default="", repr=False)
    duvidas_simultaneas: int = 3
    llm_provider: str = PROVEDOR_PADRAO
    llm_api_url: str = "https://api.deepseek.com"
    llm_api_key: str = field(default="", repr=False)
    llm_api_model: str = "deepseek-flash"
    llm_api_timeout: float = 45.0
    llm_api_max_tokens: int = 2000

    llm_validation_model: str = ""
    busca_lexical: bool = False
    llm_simultaneas: int = 1
    llm_fila: int = 4
    llm_max_chamadas: int = 8
    llm_max_caracteres: int = 24000

    @classmethod
    def from_env(cls, root: Path | None = None) -> "Settings":
        project_root = (root or Path.cwd()).resolve()
        _load_dotenv(project_root)

        parent_tokens = _env_int("PONTOATIVO_PARENT_CHUNK_TOKENS", 450)
        overlap_tokens = _env_int(
            "PONTOATIVO_CHUNK_OVERLAP_TOKENS", 50, minimum=0
        )
        if overlap_tokens >= parent_tokens:
            raise ValueError(
                "PONTOATIVO_CHUNK_OVERLAP_TOKENS deve ser menor que o chunk-pai."
            )

        embedding_model = os.getenv("PONTOATIVO_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        provider = (os.getenv("PONTOATIVO_LLM_PROVIDER") or PROVEDOR_PADRAO).strip().lower()
        if provider not in {"ollama", "openai", "groq", "gemini", "deepseek", "azure_deepseek"}:
            raise ValueError("PONTOATIVO_LLM_PROVIDER deve ser ollama, groq, openai, gemini, deepseek ou azure_deepseek.")
        # Modelo padrão de cada provedor de API; PONTOATIVO_LLM_API_MODEL substitui.
        modelo_padrao = {"groq": "openai/gpt-oss-120b",
                         "gemini": "gemini-3.5-flash-lite"}.get(provider, "gpt-6-luna")
        # O DeepSeek tem variáveis próprias: a chave nunca vai para outro provedor,
        # nem a chave de outro provedor para ele.
        deepseek = provider == "deepseek"
        api_url = (os.getenv("PONTOATIVO_LLM_API_URL") or (
            "https://api.groq.com/openai/v1" if provider == "groq" else "https://api.openai.com/v1")).rstrip("/")
        if provider == "azure_deepseek":
            from urllib.parse import urlsplit
            parsed = urlsplit(api_url)
            if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                    or parsed.query or parsed.fragment or parsed.path != "/openai/v1"):
                raise ValueError("Azure DeepSeek exige URL HTTPS terminada em /openai/v1, sem parâmetros.")
            if not os.getenv("PONTOATIVO_LLM_API_MODEL", "").strip():
                raise ValueError("Informe o nome do deployment em PONTOATIVO_LLM_API_MODEL.")
        return cls(
            llm_validation_model=os.getenv("PONTOATIVO_LLM_MODELO_VALIDACAO", "").strip(),
            busca_lexical=_env_bool("PONTOATIVO_BUSCA_LEXICAL", False),
            llm_simultaneas=_env_int("PONTOATIVO_LLM_SIMULTANEAS", 1),
            llm_fila=_env_int("PONTOATIVO_LLM_FILA", 4, minimum=0),
            llm_max_chamadas=_env_int("PONTOATIVO_LLM_MAX_CHAMADAS", 8),
            # O limite padrão protege os 8 mil tokens do Ollama; no DeepSeek (1 milhão), ele
            # barrava a busca complementar pedida pela Validação.
            llm_max_caracteres=_env_int("DEEPSEEK_MAX_CARACTERES", 60000) if deepseek
            else _env_int("PONTOATIVO_LLM_MAX_CARACTERES", 24000),
            gemini_api_key=os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY", ""),
            duvidas_simultaneas=_env_int("PONTOATIVO_DUVIDAS_SIMULTANEAS", 3),
            llm_provider=provider,
            llm_api_url="https://api.deepseek.com" if deepseek else api_url,
            llm_api_key=os.getenv("DEEPSEEK_API_KEY" if deepseek else "PONTOATIVO_LLM_API_KEY", "").strip(),
            llm_api_model=(os.getenv("DEEPSEEK_MODEL") or "deepseek-flash") if deepseek
            else os.getenv("PONTOATIVO_LLM_API_MODEL") or modelo_padrao,
            llm_api_timeout=_env_float("PONTOATIVO_LLM_API_TIMEOUT", 45.0),
            llm_api_max_tokens=_env_int("PONTOATIVO_LLM_API_MAX_TOKENS", 2000),
            root=project_root,
            sources_dir=project_root / "dados" / "rag" / "fontes",
            data_dir=project_root / "dados",
            vector_db_dir=project_root / "dados" / "rag" / "vetorial",
            documentation_dir=project_root / "docs" / "rag",
            evidence_dir=project_root / "experimentos" / "avaliacao-rag",
            embedding_model=embedding_model,
            collection_name=os.getenv(
                "PONTOATIVO_CHROMA_COLLECTION", "pontoativo_e5_base_v1"
            ),
            parent_chunk_tokens=parent_tokens,
            chunk_overlap_tokens=overlap_tokens,
            embedding_segment_tokens=_env_int(
                "PONTOATIVO_EMBEDDING_SEGMENT_TOKENS", 120
            ),
            # 4 trechos mantêm recall 1,00 nas 18 perguntas e leem ~900 tokens a menos que 5.
            top_k=_env_int("PONTOATIVO_TOP_K", 4),
            ollama_base_url=os.getenv(
                "PONTOATIVO_OLLAMA_BASE_URL", "http://127.0.0.1:11434"
            ).rstrip("/"),
            ollama_model=os.getenv("PONTOATIVO_OLLAMA_MODEL", "gemma4:12b"),
            ollama_map_model=os.getenv("PONTOATIVO_OLLAMA_MODEL_MAPA", "").strip(),
            ollama_image_model=os.getenv("PONTOATIVO_OLLAMA_MODEL_IMAGEM", "").strip(),
            ollama_timeout_seconds=_env_float("PONTOATIVO_OLLAMA_TIMEOUT", 180.0),
            ollama_num_ctx=_env_int("PONTOATIVO_OLLAMA_NUM_CTX", 8192, minimum=1024),
            ollama_num_predict=_env_int("PONTOATIVO_OLLAMA_NUM_PREDICT", 400, minimum=64),
            ollama_keep_alive=os.getenv("PONTOATIVO_OLLAMA_KEEP_ALIVE", "10m"),
            structured_answers=_env_bool("PONTOATIVO_RESPOSTA_ESTRUTURADA", True),
            max_generation_attempts=_env_int("PONTOATIVO_TENTATIVAS_GERACAO", 3),
            # Distância cosseno máxima para considerar um trecho evidência útil.
            # Não é probabilidade de acerto; é um limiar calibrado na avaliação.
            max_distance=_env_float(
                "PONTOATIVO_MAX_DISTANCE",
                MAX_DISTANCE_BY_MODEL.get(embedding_model, REFERENCE_MAX_DISTANCE),
            ),
        )

    @property
    def distance_scale(self) -> float:
        """Limiar do modelo em relação ao do MiniLM; ajusta bônus e folgas da busca."""
        return self.max_distance / REFERENCE_MAX_DISTANCE

    @property
    def rag_dir(self) -> Path:
        """dados/rag/: fontes, catálogo, perguntas, arquivos gerados e índice."""
        return self.data_dir / "rag"

    @property
    def catalog_path(self) -> Path:
        return self.rag_dir / "catalogo.csv"

    @property
    def questions_dir(self) -> Path:
        return self.rag_dir / "perguntas"

    @property
    def generated_dir(self) -> Path:
        """Documentos normalizados, trechos e relatório da ingestão (fora do Git)."""
        return self.rag_dir / "gerado"

    @property
    def text_model(self) -> str:
        """Modelo que responde às perguntas no provedor escolhido."""
        return self.ollama_model if self.llm_provider == "ollama" else self.llm_api_model

    @property
    def map_model(self) -> str:
        """Modelo que classifica as perguntas da barra do mapa."""
        return self.ollama_map_model or self.ollama_model

    @property
    def image_model(self) -> str:
        """Modelo com visão que transcreve os cartazes enviados."""
        return self.ollama_image_model or self.ollama_model

    def ensure_directories(self) -> None:
        """Cria apenas os diretórios de dados utilizados em execução."""
        for directory in (
            self.sources_dir,
            self.data_dir,
            self.vector_db_dir,
            self.documentation_dir,
            self.evidence_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)
