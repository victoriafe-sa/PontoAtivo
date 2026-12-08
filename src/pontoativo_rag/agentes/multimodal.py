"""Imagem -> evidência textual -> Análise -> Validação. Execução pelo terminal."""
from __future__ import annotations

import argparse
import json
import os
import re
import unicodedata
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

from ..configuracao import Settings
from ..execucao import consulta, ClienteOrcamento
from ..geracao import LLMClient, LLMUnavailable, OllamaClient
from ..recursos import criar_cliente
from .analise import AnaliseInvalida, analisar_duvidas, formatar_rascunho, verificar_pergunta
from .imagem import AgenteImagem, ExtracaoInvalida, ImagemInvalida, MAX_BYTES
from .validacao import AgenteValidacao, ParecerInvalido, feedback_para_analise

AVISO = (
    "A fonte I1 é uma transcrição automática da imagem enviada, não uma fonte "
    "oficial verificada. Pode conter erros de leitura. Datas, horários e vagas "
    "não têm atualidade confirmada; confirme com a organização. A imagem não "
    "comprova condições de acessibilidade no local."
)

# Num cartaz a data geral fica longe das atividades; sem esta regra o modelo omite
# a data e a Validação reprova por temporalidade (observado com gemma4:12b).
# As outras frases vêm da matriz da issue #32: I1 repetido em "trechos" (casos M1a/M1b)
# e "onde e quando" numa conclusão só (caso C1). Uma regra extra sobre "dia da semana
# não é data" foi testada e retirada: não resolveu o C1 e fez o L1 falhar 3 de 3 vezes.
INSTRUCAO_CARTAZ = """A fonte I1 é a transcrição de um cartaz.
Uma data, período ou local geral do cartaz (por exemplo, a linha "Data: ...")
vale para todas as atividades listadas nele. Ao concluir sobre uma atividade,
informe dia da semana, horário, local e a data do cartaz, quando existirem,
e cite cada linha usada como uma evidência separada de I1. Em "trechos",
liste "I1" uma única vez, mesmo com várias evidências. Não apresente o
dia da semana como programação recorrente quando o cartaz traz uma data.
Quando a pergunta tiver mais de uma dúvida (por exemplo, onde e quando),
crie um item para cada dúvida."""


# Na matriz da issue #32, duas correções não aumentaram as respostas aprovadas
# (0 de 6 execuções): a Análise repetia a frase reprovada e a consulta ficava mais
# lenta. Fica uma correção; o parâmetro continua disponível para novos testes.
MAX_CORRECOES = 1


DATA = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b")
# Palavras que fazem um evento datado parecer recorrente ou já confirmado.
RECORRENCIA_OU_ATUAL = re.compile(
    r"\b(todo|toda|todos|todas|sempre|semanal\w*|diari\w*|hoje|atualmente|agora|"
    r"ja aconteceu|aconteceu|acontecia|confirmad\w*)\b")


def _sem_acento(texto: str) -> str:
    return unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()


def _objecao_a_data_anunciada(problema: dict, texto_cartaz: str) -> bool:
    """Objeção de temporalidade a um trecho que só repete a data escrita no cartaz.

    A instrução do revisor já diz que uma data futura vinculada ao evento é a
    programação anunciada; nos testes da issue #32 o gemma4:12b reprovou mesmo assim
    (L1, D1, B1). Só esse caso é descartado: o trecho precisa citar uma data que está
    no cartaz e não pode falar em recorrência, "hoje" ou confirmação.
    """
    if problema.get("criterio") != "temporalidade":
        return False
    trecho = _sem_acento(problema.get("trecho_rascunho", ""))
    datas = DATA.findall(trecho)
    cartaz = _sem_acento(texto_cartaz)
    return bool(datas) and all(d in cartaz for d in datas) and not RECORRENCIA_OU_ATUAL.search(trecho)


def ajustar_parecer_cartaz(parecer: dict, texto_cartaz: str) -> dict:
    """Retira do parecer as objeções à data anunciada e recalcula a aprovação."""
    descartadas = [p for p in parecer["problemas"] if _objecao_a_data_anunciada(p, texto_cartaz)]
    if not descartadas:
        return parecer
    problemas = [p for p in parecer["problemas"] if p not in descartadas]
    criterios = dict(parecer["criterios"])
    if not any(p.get("criterio") == "temporalidade" for p in problemas):
        criterios["temporalidade"] = True
    return {**parecer, "problemas": problemas, "criterios": criterios,
            # Mesma regra do AgenteValidacao: aprovado quando não sobra problema.
            "aprovado": not problemas,
            "objecoes_descartadas": descartadas}


def responder_imagem(pergunta: str, conteudo: bytes, *, agente: AgenteImagem,
                     cliente_texto: LLMClient, ao_extrair=None,
                     orcamento_segundos: float = 180, max_chamadas: int = 8,
                     max_caracteres: int = 24000,
                     max_correcoes: int = MAX_CORRECOES, registrar=None) -> dict:
    # O mesmo prazo cobre visão, análise e todas as revisões.
    with consulta(segundos=orcamento_segundos, max_chamadas=max_chamadas,
                  max_caracteres=max_caracteres) as orcamento:
        visual = AgenteImagem(ClienteOrcamento(agente.cliente, orcamento))
        texto = ClienteOrcamento(cliente_texto, orcamento)
        return _responder_imagem(pergunta, conteudo, agente=visual,
                                 cliente_texto=texto, ao_extrair=ao_extrair,
                                 max_correcoes=max_correcoes, registrar=registrar)

def _responder_imagem(pergunta: str, conteudo: bytes, *,
                     agente: AgenteImagem, cliente_texto: LLMClient,
                     ao_extrair: Callable[[dict], None] | None = None,
                     max_correcoes: int = MAX_CORRECOES, registrar=None) -> dict:
    """``ao_extrair`` recebe a extração antes da Análise; a interface mostra a leitura enquanto espera."""
    verificar_pergunta(pergunta)
    if len(pergunta) > 1000:
        raise ValueError("Use uma pergunta de até 1.000 caracteres.")
    if registrar:
        registrar({"etapa": "extracao", "modelo": agente.cliente.model})
    extracao = agente.extrair(conteudo)
    if ao_extrair is not None:
        ao_extrair(extracao)
    resultado = {"modalidades": ["texto", "imagem"], "pergunta": pergunta,
                 "extracao": extracao, "avisos": [AVISO, *extracao["alertas"]]}
    if extracao["legibilidade"] == "ilegivel":
        return {**resultado, "modo": "abstencao", "itens": [],
                "resposta": "Não consegui ler o cartaz. Envie uma imagem mais nítida."}
    if registrar:
        registrar({"etapa": "verificacao_visual", "modelo": agente.cliente.model})
    verificacao = agente.conferir(conteudo, extracao)
    if registrar:
        registrar({"etapa": "verificacao_visual_concluida", "aprovado": verificacao["conferida"]})
    resultado["verificacao_visual"] = verificacao
    if not verificacao["conferida"]:
        return {**resultado, "modo": "abstencao", "itens": [],
                "resposta": "A releitura do cartaz encontrou informações incertas. "
                            "Confirme datas, horários e local ou envie uma imagem mais nítida."}
    # O contrato legado já é aceito pela Análise e pela Validação.
    trechos = [{"id": "I1", "texto": extracao["texto"], "metadados": {
        "id": "I1", "titulo": "Cartaz enviado pelo usuário",
    }}]
    correcoes = 0
    try:
        if registrar:
            registrar({"etapa": "analise", "modelo": cliente_texto.model})
        itens = analisar_duvidas(pergunta, trechos, cliente=cliente_texto,
                                 instrucao_extra=INSTRUCAO_CARTAZ, registrar=registrar)
        revisor = AgenteValidacao(cliente_texto)
        revisar = lambda: ajustar_parecer_cartaz(  # noqa: E731
            revisor.revisar(pergunta, itens, trechos), extracao["texto"])
        parecer = revisar()
        if registrar:
            registrar({"etapa": "validacao", "rodada": 1, "parecer": parecer})
        while not parecer["aprovado"] and correcoes < max_correcoes:
            correcoes += 1
            itens = analisar_duvidas(
                pergunta, trechos, cliente=cliente_texto,
                feedback=feedback_para_analise(parecer, itens), rascunho_anterior=itens,
                instrucao_extra=INSTRUCAO_CARTAZ,
                registrar=registrar,
            )
            parecer = revisar()
            if registrar:
                registrar({"etapa": "validacao", "rodada": correcoes + 1, "parecer": parecer})
    except (AnaliseInvalida, ParecerInvalido, LLMUnavailable) as erro:
        return {**resultado, "modo": "falha_validacao", "itens": [], "correcoes": correcoes,
                "erro": type(erro).__name__,
                "resposta": "Não foi possível produzir uma resposta validada. Tente novamente."}
    resultado["correcoes"] = correcoes
    if not parecer["aprovado"]:
        return {**resultado, "modo": "falha_validacao", "itens": [],
                "parecer": parecer,
                "resposta": "A resposta não passou na validação das evidências do cartaz."}
    return {**resultado, "modo": "multimodal", "itens": itens,
            "parecer": parecer, "resposta": formatar_rascunho(itens)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("imagem", type=Path)
    parser.add_argument("pergunta")
    parser.add_argument("--modelo-imagem", default=os.getenv("PONTOATIVO_OLLAMA_MODEL_IMAGEM"),
                        help="modelo de visão do Ollama; o DeepSeek não usa")
    args = parser.parse_args()
    config = Settings.from_env()
    if config.llm_provider == "deepseek":
        visual = criar_cliente(replace(config, llm_api_max_tokens=max(4096, config.llm_api_max_tokens)))
    elif not args.modelo_imagem:
        parser.error("Defina --modelo-imagem com um modelo instalado que suporte visão.")
    else:
        visual = OllamaClient(config.ollama_base_url, args.modelo_imagem, config.ollama_timeout_seconds,
                              num_predict=4096, num_ctx=config.ollama_num_ctx)
    try:
        with args.imagem.open("rb") as arquivo:
            conteudo = arquivo.read(MAX_BYTES + 1)
        resultado = responder_imagem(args.pergunta, conteudo,
                                    agente=AgenteImagem(visual),
                                    cliente_texto=criar_cliente(config, num_predict=2400),
                                    orcamento_segundos=config.ollama_timeout_seconds,
                                    max_chamadas=config.llm_max_chamadas,
                                    max_caracteres=config.llm_max_caracteres)
    except (OSError, ImagemInvalida, ExtracaoInvalida, LLMUnavailable, ValueError) as erro:
        parser.exit(1, f"Falha na consulta multimodal: {erro}\n")
    print(json.dumps(resultado, ensure_ascii=False, indent=2))
    if resultado["modo"] == "falha_validacao":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
