import unittest

from pontoativo_rag.agentes.interpretacao import AgenteInterpretacao


class TestInterpretacao(unittest.TestCase):
    def test_intencoes(self):
        casos = (
            ("Quais esportes existem em Brasília?", "pesquisar_esportes"),
            ("Quero conhecer atividades esportivas no DF.", "pesquisar_esportes"),
            ("Como faço meu cadastro?", "consultar_cadastro"),
            ("Quero realizar minha inscrição.", "consultar_cadastro"),
            ("Quero realizar minha INSCRICAO.", "consultar_cadastro"),
            ("Quais atividades são inclusivas?", "pesquisar_inclusao"),
            ("Quero saber sobre acessibilidade.", "pesquisar_inclusao"),
            ("Qual é a previsão do tempo?", "intencao_nao_identificada"),
        )
        agente = AgenteInterpretacao()
        for pergunta, intencao in casos:
            with self.subTest(pergunta=pergunta):
                self.assertEqual(agente.interpretar(pergunta), {
                    "status": "interpretado",
                    "pergunta_original": pergunta,
                    "acao_identificada": intencao,
                })

    def test_preserva_condicoes_ao_preparar_a_pesquisa(self):
        pergunta = "  Como faço inscrição para esportes inclusivos?  "
        acao = AgenteInterpretacao().preparar_pesquisa(pergunta)
        # A pergunta inteira vem primeiro; os termos oficiais só são acrescentados.
        self.assertTrue(acao["consulta"].startswith(pergunta.strip()))
        self.assertEqual(acao["pergunta_original"], pergunta)
        self.assertEqual(acao["tipo"], "pesquisar_esportes")

    def test_acrescenta_os_termos_dos_documentos_oficiais_a_busca(self):
        agente = AgenteInterpretacao()
        casos = {
            "preciso levar documento para me inscrever?": ["matrícula"],
            "quais esportes tem no centro olímpico?": ["modalidades", "COP"],
            "tem natação no COP?": ["Centro Olímpico e Paralímpico"],
            "como renovo a matrícula?": ["inscrição"],
        }
        for pergunta, termos in casos.items():
            with self.subTest(pergunta=pergunta):
                consulta = agente.preparar_pesquisa(pergunta)["consulta"]
                self.assertTrue(consulta.startswith(pergunta))
                for termo in termos:
                    self.assertIn(termo, consulta)

    def test_nao_repete_termo_que_ja_esta_na_pergunta(self):
        consulta = AgenteInterpretacao().preparar_pesquisa("modalidades e esportes do COP")["consulta"]
        self.assertEqual(consulta.count("modalidades"), 1)
        self.assertEqual(AgenteInterpretacao().preparar_pesquisa("horário do parque")["consulta"],
                         "horário do parque")

    def test_expande_gratuidade_sem_assumir_que_cobranca_e_gratuita(self):
        agente = AgenteInterpretacao()
        for pergunta in ("Preciso pagar para entrar?", "O ingresso é pago?", "Quanto custa a entrada?"):
            with self.subTest(pergunta=pergunta):
                acao = agente.preparar_pesquisa(pergunta)
                self.assertEqual(acao["consulta"], pergunta)
                self.assertNotIn("consulta_ampliada", acao)

        acao = agente.preparar_pesquisa("A entrada é grátis?")
        self.assertEqual(acao["consulta"], "A entrada é grátis? gratuito")
        self.assertTrue(acao["consulta_ampliada"])

    def test_preserva_consulta_sobre_faltas_graves_nos_cops(self):
        agente = AgenteInterpretacao()
        for pergunta in (
            "Quais condutas são consideradas falta grave nos Centros Olímpicos e Paralímpicos?",
            "Quais são as FALTAS GRAVES no COP?",
        ):
            with self.subTest(pergunta=pergunta):
                acao = agente.preparar_pesquisa(pergunta)
                self.assertEqual(acao["consulta"], pergunta)
                self.assertNotIn("consulta_ampliada", acao)
