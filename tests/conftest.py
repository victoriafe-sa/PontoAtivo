"""Nenhum teste usa o .env de quem roda: evita gastar saldo de API e falhas falsas."""

import os

# Antes de importar o projeto: o load_dotenv não substitui variáveis já definidas.
os.environ["PONTOATIVO_LLM_PROVIDER"] = "ollama"
for chave in ("DEEPSEEK_API_KEY", "DEEPSEEK_MODEL", "GEMINI_API_KEY", "GOOGLE_API_KEY",
              "PONTOATIVO_LLM_API_KEY"):
    os.environ[chave] = ""
