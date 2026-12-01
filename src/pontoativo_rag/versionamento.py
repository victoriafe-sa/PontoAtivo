"""Metadados reproduzíveis, sem segredos, para ingestão e respostas."""
import hashlib
import json
from pathlib import Path


def configuracao_modelos(settings):
    return {
        "provedor": settings.llm_provider,
        "modelo_geracao": settings.llm_api_model if settings.llm_provider != "ollama" else settings.ollama_model,
        "modelo_embeddings": settings.embedding_model,
        "colecao": settings.collection_name,
        "chunking": {"algoritmo": "parent-segment-v1", "parent_tokens": settings.parent_chunk_tokens,
                     "overlap_tokens": settings.chunk_overlap_tokens, "segment_tokens": settings.embedding_segment_tokens},
    }


def salvar_manifesto(settings, report, catalog_path):
    data = {"versao": 1, **configuracao_modelos(settings), "ingestao_em": report.started_at,
            "catalogo_sha256": hashlib.sha256(Path(catalog_path).read_bytes()).hexdigest(),
            "vetores": report.vectors_in_store, "erros": report.documents_failed}
    data["id"] = hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()
    path = settings.generated_dir / "manifesto.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(path)
    return data


def rastreabilidade(settings):
    result = configuracao_modelos(settings)
    try:
        manifest = json.loads((settings.generated_dir / "manifesto.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        manifest = None
    # Não associar uma ingestão de outra coleção/modelo à resposta atual.
    if isinstance(manifest, dict) and manifest.get("colecao") == settings.collection_name and manifest.get("modelo_embeddings") == settings.embedding_model:
        result["ingestao"] = manifest
    else:
        result["ingestao"] = None
    return result
