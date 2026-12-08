"""Registra mudanças relevantes de previsão na agenda, mesmo sem navegador aberto."""
from datetime import datetime, timedelta, timezone
import json
import logging

from .denuncias import expurgar
from .logs import contexto_erro
from .persistencia import ApiError
from .servicos_externos import ServicoIndisponivel, ler_data_hora

logger = logging.getLogger(__name__)


def assinatura(previsao):
    valores = [previsao.get(k) for k in ('chance_chuva', 'uv', 'temperatura')]
    if not previsao.get('disponivel') or any(v is None for v in valores):
        return None
    chuva, uv, temperatura = valores
    # Usar os mesmos limiares mostrados nos cartões; pequenas oscilações não geram avisos.
    return json.dumps([chuva >= 50, uv >= 6, temperatura >= 30])


def atualizar_alertas(database, lugares, servicos, agora=None, parar=None, push=None):
    instante = agora or datetime.now(timezone.utc)
    inicio, fim = instante.isoformat(), (instante + timedelta(days=14)).isoformat()
    with database.transaction() as db:
        eventos = db.execute('''SELECT id, place_id, start FROM events
          WHERE cancelled=0 AND start>? AND start<=? ORDER BY start''', (inicio, fim)).fetchall()
    for evento in eventos:
        if parar is not None and parar.is_set():
            return
        local = lugares.get(evento['place_id'], {})
        if local.get('lat') is None or local.get('lon') is None:
            continue
        try:
            previsao = servicos.clima(local['lat'], local['lon'], ler_data_hora(evento['start']), incluir_ar=False)
        except ServicoIndisponivel:
            # Serviço compartilhado: retoma na próxima rodada, sem repetir chamadas durante falhas.
            return
        except ApiError:
            continue
        atual = assinatura(previsao)
        if atual is None:
            continue
        with database.transaction() as db:
            ativo = db.execute('SELECT 1 FROM events WHERE id=? AND start=? AND cancelled=0',
                              (evento['id'], evento['start'])).fetchone()
            if ativo is None:
                continue
            anterior = db.execute('SELECT assinatura FROM previsoes_encontros WHERE event_id=?', (evento['id'],)).fetchone()
            mudou = anterior is not None and anterior['assinatura'] != atual
            if mudou:
                db.execute('''INSERT INTO avisos_clima(event_id, user_id, atualizado_em)
                  SELECT event_id, user_id, ? FROM members WHERE event_id=?
                  ON CONFLICT(event_id,user_id) DO UPDATE SET atualizado_em=excluded.atualizado_em''',
                  (inicio, evento['id']))
            db.execute('''INSERT INTO previsoes_encontros(event_id, assinatura) VALUES(?,?)
              ON CONFLICT(event_id) DO UPDATE SET assinatura=excluded.assinatura''', (evento['id'], atual))
        if mudou and push is not None:
            push.avisar(evento['id'], inicio)
    with database.transaction() as db:
        expirado = (instante - timedelta(days=7)).isoformat()
        db.execute('DELETE FROM avisos_clima WHERE event_id IN (SELECT id FROM events WHERE start < ? OR cancelled=1)', (expirado,))
        db.execute('DELETE FROM previsoes_encontros WHERE event_id IN (SELECT id FROM events WHERE start <= ? OR cancelled=1)', (inicio,))


def monitorar_clima(database, lugares, servicos, parar, push=None):
    while not parar.is_set():
        try:
            atualizar_alertas(database, lugares, servicos, parar=parar, push=push)
        except Exception as error:
            logger.error("Falha: operacao=avisos_clima tipo=%s origem=%s", *contexto_erro(error))
        try:
            expurgar(database)
        except Exception as error:
            logger.error("Falha: operacao=expurgo_relato tipo=%s origem=%s", *contexto_erro(error))
        parar.wait(1800)
