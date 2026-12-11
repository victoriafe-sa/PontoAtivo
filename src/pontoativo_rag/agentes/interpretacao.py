"""Identifica intenções e prepara ações para a Pesquisa documental."""

import re
import unicodedata
from typing import Literal, TypedDict

from .contratos import AcaoPesquisa


Intencao = Literal[
    "pesquisar_esportes", "consultar_cadastro", "pesquisar_inclusao",
    "intencao_nao_identificada",
]


class Interpretacao(TypedDict):
    pergunta_original: str
    acao_identificada: Intencao
    status: Literal["interpretado"]


_REGRAS: tuple[tuple[Intencao, re.Pattern[str]], ...] = (
    ("pesquisar_esportes", re.compile(r"\b(?:esportes?|modalidades?|esportiv[oa]s?)\b")),
    ("consultar_cadastro", re.compile(r"\b(?:cadastros?|cadastrar|inscricao|inscricoes)\b")),
    ("pesquisar_inclusao", re.compile(r"\b(?:inclusao|inclusiv[oa]s?|acessibilidade)\b")),
)


class AgenteInterpretacao:
    def pedir_esclarecimento(self, pergunta: str) -> str | None:
        """Só intercepta perguntas completas sem objeto; não adivinha contexto."""
        texto = "".join(c for c in unicodedata.normalize("NFKD", pergunta.casefold())
                        if not unicodedata.combining(c))
        texto = texto.strip().rstrip("?!. ")
        if texto in {"e acessivel", "tem acessibilidade", "e gratuito", "e gratis",
                     "qual o horario", "qual e o horario", "onde fica"}:
            return "Qual local ou serviço você quer consultar?"
        return None

    def interpretar(self, pergunta: str) -> Interpretacao:
        if not isinstance(pergunta, str) or not pergunta.strip():
            raise ValueError("Informe uma pergunta para interpretar.")
        normalizada = "".join(
            caractere for caractere in unicodedata.normalize("NFKD", pergunta.casefold())
            if not unicodedata.combining(caractere)
        )
        intencao = next(
            (intencao for intencao, regra in _REGRAS if regra.search(normalizada)),
            "intencao_nao_identificada",
        )
        return {
            "pergunta_original": pergunta,
            "acao_identificada": intencao,
            "status": "interpretado",
        }

    def identificar_duvidas(self, pergunta: str) -> list[str]:
        """Separa as perguntas explícitas ("...?"); o contexto antes delas não é dúvida.

        Sem ponto de interrogação, a pergunta inteira é uma única dúvida.
        """
        if not isinstance(pergunta, str) or not pergunta.strip():
            raise ValueError("Informe uma pergunta para interpretar.")
        duvidas = []
        for parte in re.findall(r"[^?]+\?", pergunta):
            # Remove o contexto que antecede a pergunta na mesma parte ("Uso cadeira. Preciso...?").
            frase = re.split(r"(?<=[.!])\s+", parte.strip())[-1]
            duvidas.append(frase)
        return duvidas or [pergunta.strip()]

    def preparar_pesquisa(self, pergunta: str) -> AcaoPesquisa:
        resultado = self.interpretar(pergunta)
        original = resultado["pergunta_original"].strip()
        consulta = ampliar_consulta(original)
        acao: AcaoPesquisa = {
            "consulta": consulta,
            "pergunta_original": resultado["pergunta_original"],
            "tipo": resultado["acao_identificada"],
        }
        if consulta != original:
            acao["consulta_ampliada"] = True
        return acao


# Palavras do dia a dia -> termos usados nos documentos oficiais. Só a busca recebe
# os termos (a Análise responde à pergunta original): "me inscrever" encontra os
# trechos de "matrícula", "esportes" encontra "modalidades", "COP" encontra o nome
# por extenso e vice-versa.
TERMOS_DOS_DOCUMENTOS = (
    # (o que a pessoa escreveu, termo acrescentado, raiz que já cobre o termo)
    (r"\binscr(?:ever|evo|eve|icao|icoes|ito|ita)\b", "matrícula", r"matricul"),
    (r"\bmatricul", "inscrição", r"\binscri"),
    (r"\besportes?\b", "modalidades", r"modalidad"),
    (r"\bcops?\b", "Centro Olímpico e Paralímpico", r"\bcentros? olimpic"),
    (r"\bcentros? olimpic", "COP", r"\bcops?\b"),
    (r"\bdocumentos?\b", "documentação", r"documenta"),
    (r"\bgratis\b", "gratuito", r"gratuit"),
)


def _sem_acento(texto: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", texto.casefold())
                   if not unicodedata.combining(c))


def ampliar_consulta(consulta: str) -> str:
    """Acrescenta os termos oficiais que faltam; a pergunta original vem inteira antes."""
    normal = _sem_acento(consulta)
    # "Falta Grave" é uma seção do manual. Preservar a consulta evita que
    # páginas gerais sobre COPs tomem o lugar das regras de desligamento.
    if re.search(r"\bfaltas?\s+graves?\b", normal):
        return consulta
    extras = [termo for padrao, termo, raiz in TERMOS_DOS_DOCUMENTOS
              if re.search(padrao, normal) and not re.search(raiz, normal)]
    return " ".join([consulta, *dict.fromkeys(extras)])
