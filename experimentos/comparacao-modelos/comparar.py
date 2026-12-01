import json, time, copy
from dataclasses import replace
from pathlib import Path
from pontoativo_rag.configuracao import Settings
from pontoativo_rag.recursos import criar_recuperador, criar_cliente
from pontoativo_rag.agentes.pesquisa import criar_agente
from pontoativo_rag.agentes.coordenador import FluxoDocumental
from pontoativo_rag.agentes.validacao import AgenteValidacao
import httpx

out = Path('experimentos/comparacao-modelos/2026-12-01.jsonl')
config = Settings.from_env()
retriever = criar_recuperador(config)
class Cache:
    def __init__(self): self.cache = {}
    def search(self, question, top_k=None, filters=None):
        key = (question, top_k, json.dumps(filters, sort_keys=True))
        if key not in self.cache:
            self.cache[key] = retriever.search(question, top_k=top_k, filters=filters)
        return copy.deepcopy(self.cache[key])
cache = Cache()
queries = ['Como começar no esporte paralímpico?', 'Como começar a correr?',
           'Como faço matrícula nos Centros Olímpicos e Paralímpicos?', 'É acessível?']
original_post = httpx.post
http_events = []
def post(*args, **kwargs):
    start = time.perf_counter()
    try:
        r = original_post(*args, **kwargs)
        event = {'status':r.status_code, 'segundos':round(time.perf_counter()-start,2)}
        try:
            body=r.json()
            event['fim'] = body.get('done_reason') or [c.get('finish_reason') for c in body.get('choices',[])]
            event['erro_codigo'] = body.get('error',{}).get('code') if isinstance(body.get('error'),dict) else None
        except ValueError: pass
        http_events.append(event)
        return r
    except httpx.HTTPError as e:
        http_events.append({'erro_tipo':type(e).__name__, 'segundos':round(time.perf_counter()-start,2)})
        raise
httpx.post = post
for query in queries:
    for provider in ['groq','ollama']:
        cfg = replace(config, llm_provider=provider)
        client = criar_cliente(cfg, num_predict=max(1600,cfg.ollama_num_predict))
        events=[]; http_events.clear()
        flow = FluxoDocumental(criar_agente(cfg,buscador=cache), client,
            orcamento_segundos=cfg.ollama_timeout_seconds,
            validacao=AgenteValidacao(client), registrar=events.append)
        print('INICIO', provider, client.model, query, flush=True)
        start=time.perf_counter()
        try:
            answer, retrieval=flow.responder(query)
            row={'pergunta':query, 'provedor':provider, 'modelo':client.model,
                'tempo_total_s':round(time.perf_counter()-start,2), 'busca_s':round(retrieval,2),
                'modo':answer.mode, 'resposta':answer.answer, 'abstencao':answer.model_abstained,
                'tentativas':answer.generation_attempts,
                'fontes':[{'id':c.source_id,'titulo':c.title,'texto':c.text} for c in answer.cited],
                'eventos':events, 'http':list(http_events),
                'config':{'orcamento_s':cfg.ollama_timeout_seconds,'ctx':cfg.ollama_num_ctx,
                    'tokens_saida':cfg.llm_api_max_tokens if provider=='groq' else max(1600,cfg.ollama_num_predict)}}
        except Exception as e:
            row={'pergunta':query,'provedor':provider,'erro_tipo':type(e).__name__,
                 'tempo_total_s':round(time.perf_counter()-start,2),'http':list(http_events)}
        with out.open('a') as f: f.write(json.dumps(row,ensure_ascii=False)+'\n')
        print('RESULTADO',json.dumps({k:v for k,v in row.items() if k not in ('eventos','fontes','config')},ensure_ascii=False),flush=True)
