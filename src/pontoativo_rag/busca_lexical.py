"""Índice BM25 independente da janela vetorial, usado em avaliação opt-in."""
from collections import Counter
from math import log
import re
import unicodedata


def termos(texto):
    texto = unicodedata.normalize('NFKD', texto).encode('ascii', 'ignore').decode().lower()
    return re.findall(r'[a-z0-9]{2,}', texto)


class IndiceLexical:
    def __init__(self, documentos):
        self.frequencias = [Counter(termos(texto)) for texto in documentos]
        self.tamanhos = [sum(f.values()) for f in self.frequencias]
        self.media = sum(self.tamanhos) / max(1, len(self.tamanhos)) or 1
        self.df = Counter(t for f in self.frequencias for t in f)

    def buscar(self, pergunta, limite):
        quantidade = len(self.frequencias)
        query = set(termos(pergunta))
        resultados = []
        for indice, freq in enumerate(self.frequencias):
            score = 0.0
            for termo in query & freq.keys():
                idf = log(1 + (quantidade - self.df[termo] + .5) / (self.df[termo] + .5))
                tf = freq[termo]
                score += idf * tf * 2.2 / (tf + 1.2 * (.25 + .75 * self.tamanhos[indice] / self.media))
            if score > 0:
                resultados.append((indice, score))
        return [indice for indice, _ in sorted(resultados, key=lambda r: (-r[1], r[0]))[:limite]]
