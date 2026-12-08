from pontoativo_rag.embeddings import EmbeddingProvider


class FakeModel:
    def encode(self, texts, **kwargs):
        return [[float(len(text)), 1.0] for text in texts]


def test_embedding_provider_codifica_em_lotes_e_normaliza() -> None:
    provider = EmbeddingProvider(
        "modelo-teste", batch_size=2, model_factory=lambda _: FakeModel()
    )

    vectors = provider.encode(["um", "texto maior", "fim"])

    assert vectors == [[2.0, 1.0], [11.0, 1.0], [3.0, 1.0]]


def test_embedding_provider_aceita_lista_vazia_sem_carregar_modelo() -> None:
    def fail_if_loaded(_):
        raise AssertionError("modelo não deveria ser carregado")

    provider = EmbeddingProvider("modelo-teste", model_factory=fail_if_loaded)

    assert provider.encode([]) == []



def test_e5_prefixos_para_documento_e_consulta():
    entradas = []
    class Captura:
        def encode(self, texts, **kwargs):
            entradas.extend(texts)
            return [[1.0] for _ in texts]
    provider = EmbeddingProvider("intfloat/multilingual-e5-base", model_factory=lambda _: Captura())
    provider.encode(["edital"])
    provider.encode_query(["como participar?"])
    assert entradas == ["passage: edital", "query: como participar?"]


def test_provedores_do_mesmo_modelo_compartilham_uma_copia(monkeypatch) -> None:
    """Dúvidas e barra do mapa têm fluxos separados; o E5 (~1,1 GB) carrega uma vez só."""
    from pontoativo_rag import embeddings

    carregados = []
    monkeypatch.setattr(embeddings, "_MODELOS", {})
    monkeypatch.setattr(embeddings, "_default_factory",
                        lambda nome: carregados.append(nome) or FakeModel())
    primeiro = EmbeddingProvider("modelo-compartilhado")
    segundo = EmbeddingProvider("modelo-compartilhado")

    assert primeiro.encode(["a"]) == segundo.encode(["a"])
    assert carregados == ["modelo-compartilhado"]
    assert primeiro._lock is segundo._lock


def test_aquecer_carrega_o_modelo_antes_da_primeira_pergunta(monkeypatch) -> None:
    from pontoativo_rag import embeddings

    carregados = []
    monkeypatch.setattr(embeddings, "_MODELOS", {})
    monkeypatch.setattr(embeddings, "_default_factory",
                        lambda nome: carregados.append(nome) or FakeModel())
    embeddings.aquecer("modelo-aquecido")
    EmbeddingProvider("modelo-aquecido").encode_query(["pergunta"])

    assert carregados == ["modelo-aquecido"]
