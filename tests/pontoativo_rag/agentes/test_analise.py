"""Verifica o contrato da Análise sem depender de modelos ou do banco vetorial."""

import json
from unittest.mock import patch

import unittest

from pontoativo_rag.agentes.analise import analisar, analisar_duvidas


class TestAnalise(unittest.TestCase):
    def test_consulta_curta_sem_evidencia(self):
        assert analisar("natacao gratuita", []) == "A Pesquisa não encontrou evidências para analisar."


    def test_rejeita_referencia_inventada(self):
        item = {"duvida": "É gratuito?", "estado": "sustentada",
                "conclusao": "A entrada é gratuita.", "trechos": ["outra-fonte"]}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            with self.assertRaisesRegex(RuntimeError, "referência inválida"):
                analisar_duvidas("Entrada gratuita?", [{"id": "F029-003", "texto": "Entrada: gratuita",
                                                        "metadados": {}}])

    def test_passagem_inventada_e_rejeitada(self):
        item = {"duvida": "É gratuito?", "estado": "sustentada",
                "conclusao": "É gratuito.", "trechos": ["F1"],
                "evidencias": [{"id": "F1", "passagem": "A aula é gratuita."}]}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            with self.assertRaises(RuntimeError):
                analisar_duvidas("A aula é gratuita?", [
                    {"id": "F1", "texto": "Entrada gratuita.", "metadados": {}}])

    def test_esclarecimento_sem_atribuir_local_da_busca(self):
        item = {"duvida": "É acessível?", "estado": "precisa_esclarecimento",
                "conclusao": "Qual local você quer visitar?", "trechos": [],
                "evidencias": []}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            self.assertEqual(analisar_duvidas("É acessível?", [
                {"id": "F1", "texto": "Parque acessível.", "metadados": {}}]), [item])

    def test_passagem_literal_aceita_quebra_de_linha(self):
        item = {"duvida": "Entrada gratuita?", "estado": "sustentada",
                "conclusao": "A entrada é gratuita.", "trechos": ["F1"],
                "evidencias": [{"id": "F1", "passagem": "Entrada gratuita."}]}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            self.assertEqual(analisar_duvidas("Entrada gratuita?", [
                {"id": "F1", "texto": "Entrada\n gratuita.", "metadados": {}}]), [item])

    def test_passagem_literal_ignora_espacos_soltos_da_extracao_do_pdf(self):
        # Caso real do regimento dos COPs: o PDF vira "7. 3.1" e "comoqualquer";
        # o modelo copia "7.3.1" e "como qualquer". As letras são as mesmas.
        item = {"duvida": "Quais faltas são graves?", "estado": "sustentada",
                "conclusao": "Agredir funcionários é falta grave.", "trechos": ["T1"],
                "evidencias": [{"id": "T1", "passagem":
                                "7.3.1 Agredir fisicamente funcionários bem como qualquer usuário;"}]}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            self.assertEqual(analisar_duvidas("Quais faltas são graves?", [
                {"id": "T1", "texto": "7. 3.1 Agredir fisicamente funcionários bem comoqualquer usuário;",
                 "metadados": {}}]), [item])

    def test_passagem_com_outras_palavras_continua_rejeitada(self):
        item = {"duvida": "Quais faltas são graves?", "estado": "sustentada",
                "conclusao": "Agredir funcionários é falta grave.", "trechos": ["T1"],
                "evidencias": [{"id": "T1", "passagem": "7.3.1 Agredir funcionários ou visitantes;"}]}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete", return_value=json.dumps([item])):
            with self.assertRaises(RuntimeError):
                analisar_duvidas("Quais faltas são graves?", [
                    {"id": "T1", "texto": "7. 3.1 Agredir fisicamente funcionários bem comoqualquer usuário;",
                     "metadados": {}}])

    def test_corrige_saida_invalida_para_modalidade_sem_evidencias(self):
        item = {"duvida": "Quadribol gratuito?", "estado": "lacuna",
                "conclusao": "Os trechos não permitem confirmar quadribol gratuito.",
                "trechos": [], "evidencias": []}
        with patch("pontoativo_rag.agentes.analise.OllamaClient.complete",
                   side_effect=["[]", json.dumps([item])]) as modelo:
            resultado = analisar_duvidas("quadribol gratuito", [
                {"id": "F1", "texto": "Aulas de natação.", "metadados": {}}])
        self.assertEqual(resultado, [item])
        self.assertEqual(modelo.call_count, 2)
