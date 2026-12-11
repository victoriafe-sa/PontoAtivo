"""Executa três cenários documentais da issue 51 com limites e sem gravar credenciais."""
import importlib.util
import json
import os
import subprocess
import time
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import httpx
from dotenv import dotenv_values
from pontoativo_rag.configuracao import Settings

ROOT = Path(__file__).resolve().parents[2]
DESTINO = Path(__file__).with_name('fluxo-issue51.jsonl')
ENV = ROOT / '.env'
LIMIT = 0.10

def main():
    if DESTINO.exists():
        raise SystemExit('Arquivo já existe; não sobrescrever.')
    key = dotenv_values(ENV).get('DEEPSEEK_API_KEY')
    if not key:
        raise SystemExit('Chave ausente.')
    os.environ.update({'PONTOATIVO_LLM_PROVIDER':'deepseek','DEEPSEEK_API_KEY':key,
                       'PONTOATIVO_LLM_API_MAX_TOKENS':'500'})
    cfg = replace(Settings.from_env(ROOT), llm_validation_model='')
    spec = importlib.util.spec_from_file_location('comparacao51', ROOT/'experimentos/comparacao-modelos/comparar.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    contextos = mod.carregar_contextos()
    original = httpx.Client.post
    custo = 0.0
    calls = []
    def contabilizar(client, url, *args, **kwargs):
        nonlocal custo
        if custo >= LIMIT - 0.01:
            raise httpx.RequestError('Limite estimado de custo atingido')
        response = original(client, url, *args, **kwargs)
        record = {'status':response.status_code}
        if response.is_success:
            data = response.json()
            usage = data.get('usage') or {}
            if not all(k in usage for k in ('prompt_tokens','completion_tokens')):
                raise httpx.RequestError('Uso de tokens indisponível')
            gasto = (usage['prompt_tokens'] * .30 + usage['completion_tokens'] * 1.20) / 1_000_000
            custo += gasto
            record.update({'usage':usage,'custo_max_estimado_usd':gasto,'modelo_retornado':data.get('model')})
        calls.append(record)
        return response
    with DESTINO.open('x',encoding='utf-8') as out, patch.object(httpx.Client,'post',contabilizar):
        for caso, pergunta in mod.CASOS.items():
            inicio=len(calls)
            registro={'caso':caso,'inicio_unix':time.time(),'commit':subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                      'config':{'provider':'deepseek','model':'deepseek-flash','max_tokens':500,'validador':'mesmo modelo'}}
            try:
                registro['resultado']=mod.medir(caso,pergunta,contextos[pergunta],cfg)
            except Exception as exc:
                registro['erro']=type(exc).__name__
            registro['chamadas']=calls[inicio:]
            registro['custo_acumulado_max_estimado_usd']=custo
            out.write(json.dumps(registro,ensure_ascii=False)+'\n');out.flush()
            print(caso, 'chamadas',len(calls)-inicio,'custo_max',round(custo,5),'erro',registro.get('erro'),flush=True)
            if registro.get('erro'): break
    print('Fim.',flush=True)

if __name__ == '__main__': main()
