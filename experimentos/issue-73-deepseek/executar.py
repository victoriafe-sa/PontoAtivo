"""Rodada separada de prompts históricos e piloto documental, com teto de custo."""
import hashlib
import importlib.util
import json
import random
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import httpx
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / 'resultados.jsonl'
CONFIG = ROOT / '.env'
LIMIT = 0.25  # USD; estimativa conservadora, sem desconto de cache, tarifas de pico
MAX_OUTPUT = 1024  # diverge dos 4096 dos scripts históricos

def main():
    if OUT.exists():
        raise SystemExit('O arquivo de resultados já existe; não sobrescreva a rodada.')
    key = dotenv_values(CONFIG).get('DEEPSEEK_API_KEY')
    if not key:
        raise SystemExit('DEEPSEEK_API_KEY ausente.')
    spec = importlib.util.spec_from_file_location('piloto', ROOT / 'experimentos/novos-testes/executar.py')
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    entradas = modulo.ler_entradas()
    tarefas, evidencias = modulo.carregar(entradas)
    random.Random(43).shuffle(tarefas)
    casos = []
    for cenario in ('experimento-rag', 'experimento-sem-rag'):
        for n in range(1, 21):
            p = ROOT / 'experimentos' / cenario / 'prompts' / f'q{n}.txt'
            casos.append((cenario, f'Q{n:02}', p.read_text(), {}))
    for t in tarefas:
        casos.append(('piloto-controlado', t['id']+'--'+t['condicao'], modulo.prompt(t,evidencias), {'tarefa':t}))
    manifest = {'data':datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(),
                'commit':subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                'provider':'deepseek API direta','model':'deepseek-flash','temperature':0,
                'thinking':'disabled','max_tokens':MAX_OUTPUT,'teto_estimado_usd':LIMIT,
                'tarifa_conservadora_usd_por_milhao':{'entrada':0.30,'saida':1.20},
                'tarifa_fonte':'https://api-docs.deepseek.com/quick_start/pricing/',
                'hashes_piloto':{k:hashlib.sha256(v).hexdigest() for k,v in entradas.items()},
                'casos_planejados':len(casos),'nota':'Limite de saída menor que o executor histórico; sem seed garantida.'}
    OUT.with_name('ambiente.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2))
    gasto = 0.0
    with httpx.Client(timeout=90) as client, OUT.open('x',encoding='utf-8') as f:
        for i,(cenario,ident,prompt,extra) in enumerate(casos,1):
            if gasto >= LIMIT - 0.006:
                print('Interrompido pelo teto conservador.',flush=True); break
            payload={'model':'deepseek-flash','messages':[{'role':'user','content':prompt}],
                     'temperature':0,'max_tokens':MAX_OUTPUT,'thinking':{'type':'disabled'}}
            inicio=time.monotonic()
            registro={'cenario':cenario,'id':ident,'inicio':datetime.now(ZoneInfo('America/Sao_Paulo')).isoformat(),
                      'entrada':payload,'prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),**extra}
            try:
                resp=client.post('https://api.deepseek.com/chat/completions',headers={'Authorization':'Bearer '+key},json=payload)
                registro['http_status']=resp.status_code
                resp.raise_for_status()
                data=resp.json(); registro['resposta']=data
                usage=data.get('usage') or {}
                if not all(k in usage for k in ('prompt_tokens','completion_tokens')):
                    registro['erro']='tokens de uso indisponíveis'; raise RuntimeError('uso não informado')
                custo=(usage['prompt_tokens']*.30+usage['completion_tokens']*1.20)/1_000_000
                gasto+=custo; registro['custo_max_estimado_usd']=custo
            except (httpx.HTTPError,ValueError,RuntimeError) as e:
                registro['erro']=type(e).__name__
                f.write(json.dumps(registro,ensure_ascii=False)+'\n');f.flush()
                print('Interrompido:',cenario,ident,registro['erro'],registro.get('http_status'),flush=True);break
            registro['duracao_s']=round(time.monotonic()-inicio,3)
            f.write(json.dumps(registro,ensure_ascii=False)+'\n'); f.flush()
            print(f'{i}/{len(casos)} {cenario} {ident} custo_max_acumulado=${gasto:.4f}',flush=True)
    print('Fim; estimativa conservadora USD',round(gasto,4),flush=True)
if __name__=='__main__': main()
