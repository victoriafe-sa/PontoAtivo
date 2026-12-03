import smtplib
from unittest.mock import MagicMock

import pytest

from pontoativo_rag import contribuicoes as c
from pontoativo_rag.persistencia import ApiError

DADOS = dict(perfil="Praticante", email="teste@example.org", local="Quadra de teste",
             message="Mensagem de teste, sem envio real.")

@pytest.fixture(autouse=True)
def smtp(monkeypatch):
    c._tentativas.clear()
    monkeypatch.setenv("PONTOATIVO_GMAIL_APP_PASSWORD", "senha-de-teste")
    mock = MagicMock()
    mock.return_value.__enter__.return_value.send_message.return_value = {}
    monkeypatch.setattr(c.smtplib, "SMTP_SSL", mock)
    return mock


def test_envio_destinatario_fixo_e_reply_to(smtp):
    c.enviar_contribuicao({**DADOS, "to": "outro@example.org"}, "ip")
    cliente = smtp.return_value.__enter__.return_value
    mensagem = cliente.send_message.call_args.args[0]
    assert mensagem["To"] == c.DESTINO
    assert mensagem["From"] == c.DESTINO
    assert mensagem["Reply-To"] == DADOS["email"]
    assert DADOS["message"] in mensagem.get_content()
    assert cliente.send_message.call_args.kwargs["to_addrs"] == [c.DESTINO]
    assert smtp.call_args.kwargs["context"].check_hostname


@pytest.mark.parametrize("campo,valor", [("email", "a@example.org\r\nBcc: b@example.org"),
    ("email", "invalido"), ("local", " "), ("message", "a" * 3001), ("perfil", "invalido")])
def test_rejeita_entrada_invalida(smtp, campo, valor):
    with pytest.raises(ApiError) as erro:
        c.enviar_contribuicao({**DADOS, campo: valor}, "ip")
    assert erro.value.status == 400
    smtp.assert_not_called()


def test_sem_credencial_nao_envia(monkeypatch, smtp):
    monkeypatch.delenv("PONTOATIVO_GMAIL_APP_PASSWORD")
    with pytest.raises(ApiError) as erro:
        c.enviar_contribuicao(DADOS, "ip")
    assert erro.value.status == 503
    smtp.assert_not_called()


@pytest.mark.parametrize("falha", [smtplib.SMTPAuthenticationError(535, b"segredo"),
    TimeoutError("segredo"), smtplib.SMTPRecipientsRefused({c.DESTINO: (550, b"segredo")})])
def test_falha_nao_confirma_sucesso_nem_expoe_detalhes(smtp, falha):
    smtp.return_value.__enter__.return_value.send_message.side_effect = falha
    with pytest.raises(ApiError) as erro:
        c.enviar_contribuicao(DADOS, "ip")
    assert erro.value.status == 503
    assert "segredo" not in str(erro.value)


def test_limita_envios(smtp):
    for _ in range(3):
        c.enviar_contribuicao(DADOS, "ip")
    with pytest.raises(ApiError) as erro:
        c.enviar_contribuicao(DADOS, "ip")
    assert erro.value.status == 429
    assert smtp.call_count == 3
