"""Web Push opcional para avisos de clima, sem dados do encontro na mensagem."""
import base64
import binascii
import json
import logging
import re
from urllib.parse import urlsplit

from .persistencia import ApiError

logger = logging.getLogger(__name__)
SERVICOS = {
    'fcm.googleapis.com': '/fcm/send/',
    'updates.push.services.mozilla.com': '/wpush/',
    'web.push.apple.com': '/',
}


def validar_endpoint(endpoint):
    if not isinstance(endpoint, str) or len(endpoint) > 2048:
        raise ApiError(400, 'Endereço de notificações inválido.')
    try:
        url = urlsplit(endpoint)
    except ValueError:
        raise ApiError(400, 'Endereço de notificações inválido.') from None
    prefixo = SERVICOS.get(url.netloc)
    if (url.scheme != 'https' or not prefixo or not url.path.startswith(prefixo)
            or not re.fullmatch(r'/[a-zA-Z0-9_./:-]+', url.path)
            or {'..', '.'}.intersection(url.path.split('/')) or url.query or url.fragment):
        raise ApiError(400, 'Serviço de notificações do navegador não suportado.')
    return endpoint


def _chave_push(valor, tamanho):
    if not isinstance(valor, str) or not re.fullmatch(r'[A-Za-z0-9_-]{16,100}', valor):
        raise ApiError(400, 'Inscrição de notificações inválida.')
    try:
        raw = base64.urlsafe_b64decode(valor + '=' * (-len(valor) % 4))
    except binascii.Error:
        raise ApiError(400, 'Inscrição de notificações inválida.') from None
    if len(raw) != tamanho:
        raise ApiError(400, 'Inscrição de notificações inválida.')
    return valor


class PushClima:
    def __init__(self, database, arquivo, contato):
        from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
        from py_vapid import Vapid

        url = urlsplit(contato)
        email = url.scheme == 'mailto' and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', url.path)
        site = (url.scheme == 'https' and url.hostname and not url.username and not url.password
                and not re.search(r'\s', contato))
        if not (email or site) or url.query or url.fragment:
            raise ValueError('PONTOATIVO_PUSH_CONTATO deve ser um contato mailto: ou uma URL HTTPS.')
        self.db = database
        chave = Vapid.from_file(arquivo).private_key
        # RFC 8292 admite HTTPS no contato. py-vapid aplica uma regra de e-mail
        # mais estreita por padrão, então validamos o formato acima.
        self.vapid = Vapid(private_key=chave, conf={'no-strict': bool(site)})
        self.contato = contato
        raw = self.vapid.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.chave_publica = base64.urlsafe_b64encode(raw).decode().rstrip('=')

    def inscrever(self, usuario, dados):
        endpoint = validar_endpoint(dados.get('endpoint'))
        chaves = dados.get('keys')
        if not isinstance(chaves, dict):
            raise ApiError(400, 'Inscrição de notificações inválida.')
        inscricao = {'endpoint': endpoint, 'keys': {
            'p256dh': _chave_push(chaves.get('p256dh'), 65), 'auth': _chave_push(chaves.get('auth'), 16),
        }}
        with self.db.transaction() as db:
            db.execute('DELETE FROM inscricoes_push WHERE endpoint=?', (endpoint,))
            count = db.execute('SELECT count(*) FROM inscricoes_push WHERE user_id=?', (usuario,)).fetchone()[0]
            if count >= 5:
                raise ApiError(409, 'Você já ativou notificações em cinco navegadores.')
            db.execute('INSERT INTO inscricoes_push VALUES(?,?,?)', (endpoint, usuario, json.dumps(inscricao)))

    def cancelar(self, usuario, endpoint):
        with self.db.transaction() as db:
            db.execute('DELETE FROM inscricoes_push WHERE endpoint=? AND user_id=?',
                       (validar_endpoint(endpoint), usuario))

    def avisar(self, evento, atualizado_em):
        from py_vapid import VapidException
        from pywebpush import webpush, WebPushException
        from requests import Session, RequestException

        class SemRedirecionamento(Session):
            def request(self, *args, **kwargs):
                kwargs['allow_redirects'] = False
                return super().request(*args, **kwargs)

        with self.db.transaction() as db:
            inscricoes = db.execute('''SELECT p.* FROM inscricoes_push AS p JOIN avisos_clima AS a
                ON p.user_id=a.user_id JOIN events AS e ON e.id=a.event_id
                WHERE a.event_id=? AND a.atualizado_em=? AND e.cancelled=0''', (evento, atualizado_em)).fetchall()
        with SemRedirecionamento() as session:
            for linha in inscricoes:
                try:
                    validar_endpoint(linha['endpoint'])
                    webpush(json.loads(linha['inscricao']), vapid_private_key=self.vapid,
                            vapid_claims={'sub': self.contato}, timeout=5, ttl=1800,
                            requests_session=session)
                except WebPushException as erro:
                    if erro.response is not None and erro.response.status_code in (404, 410):
                        self.cancelar(linha['user_id'], linha['endpoint'])
                    else:
                        logger.warning('Serviço de Web Push recusou um aviso de clima.')
                except (ApiError, RequestException, VapidException, ValueError):
                    logger.warning('Não foi possível entregar um aviso por Web Push.')
