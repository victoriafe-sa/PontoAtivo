"""Entrega de contribuições pelo Gmail, sem expor credenciais ao navegador."""

import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from threading import Lock
from time import monotonic

from .persistencia import ApiError

DESTINO = "pontoativo.org@gmail.com"
PERFIS = {
    "Praticante", "Pessoa com deficiência", "Pessoa idosa / usuária de PEC",
    "Gestor(a) de espaço ou administração regional", "Morador(a) / visitante",
    "Outro / prefiro não informar",
}
_lock = Lock()
_tentativas: dict[str, list[float]] = {}


def enviar_contribuicao(dados: dict, ip: str) -> None:
    campos = {}
    for nome, limite in (("perfil", 100), ("email", 254), ("local", 200), ("message", 3000)):
        valor = dados.get(nome)
        if not isinstance(valor, str) or not 0 < len(valor.strip()) <= limite or "\x00" in valor:
            raise ApiError(400, "Preencha perfil, e-mail, local e mensagem dentro dos limites indicados.")
        campos[nome] = valor.strip()
    if campos["perfil"] not in PERFIS:
        raise ApiError(400, "Selecione um perfil válido.")
    if not re.fullmatch(r"[^\s@<>\r\n]+@[^\s@<>\r\n]+\.[^\s@<>\r\n]+", campos["email"]):
        raise ApiError(400, "Informe um e-mail válido.")
    senha = os.environ.get("PONTOATIVO_GMAIL_APP_PASSWORD", "").replace(" ", "").strip()
    if not senha:
        raise ApiError(503, "O recebimento de contribuições ainda está sendo configurado. Seu texto foi mantido.")
    agora = monotonic()
    with _lock:
        for chave in list(_tentativas):
            _tentativas[chave] = [t for t in _tentativas[chave] if agora - t < 600]
            if not _tentativas[chave]:
                del _tentativas[chave]
        if len(_tentativas.get(ip, [])) >= 3 or sum(map(len, _tentativas.values())) >= 100:
            raise ApiError(429, "Aguarde alguns minutos antes de enviar outra contribuição. Seu texto foi mantido.")
        _tentativas.setdefault(ip, []).append(agora)
    mensagem = EmailMessage()
    mensagem["From"] = DESTINO
    mensagem["To"] = DESTINO
    mensagem["Reply-To"] = campos["email"]
    mensagem["Subject"] = "PontoAtivo — contribuição sobre um espaço esportivo"
    mensagem.set_content(
        f"Perfil: {campos['perfil']}\nE-mail: {campos['email']}\n"
        f"Local: {campos['local']}\n\nMensagem:\n{campos['message']}\n"
    )
    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=10,
                              context=ssl.create_default_context()) as smtp:
            smtp.login(DESTINO, senha)
            recusados = smtp.send_message(mensagem, from_addr=DESTINO, to_addrs=[DESTINO])
            if recusados:
                raise smtplib.SMTPRecipientsRefused(recusados)
    except (OSError, smtplib.SMTPException):
        raise ApiError(503, "Não foi possível confirmar o envio agora. Seu texto foi mantido; tente novamente em instantes.") from None
