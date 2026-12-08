"""Contexto para diagnosticar falhas sem registrar o conteúdo da exceção."""
from pathlib import Path
from traceback import extract_tb


def contexto_erro(error):
    frames = extract_tb(error.__traceback__)
    origem = "desconhecida"
    if frames:
        frame = frames[-1]
        origem = f"{Path(frame.filename).name}:{frame.lineno}:{frame.name}"
    return type(error).__name__, origem
