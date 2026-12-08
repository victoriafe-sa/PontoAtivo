# Modelos de IA

O PontoAtivo funciona com vários modelos. Escolha um em `PONTOATIVO_LLM_PROVIDER`,
no `.env`, e reinicie o servidor. As chaves ficam **só no `.env`**, nunca no Git.

## Qual modelo faz o quê

| `PONTOATIVO_LLM_PROVIDER` | Mapa e documentos | Aba Dúvidas | Cartazes | Chave |
|---|---|---|---|---|
| `deepseek` | DeepSeek | DeepSeek | DeepSeek | `DEEPSEEK_API_KEY` (pago) |
| `gemini` | Gemini | Gemini | Ollama lê, Gemini responde | `GEMINI_API_KEY` |
| `groq` ou `openai` | Groq ou OpenAI | Gemini | Ollama lê, a API responde | `PONTOATIVO_LLM_API_KEY` e `GEMINI_API_KEY` |
| `ollama` (padrão) | Gemma 4, no computador | Gemini | Gemma 4 | `GEMINI_API_KEY` |

A busca nos documentos usa sempre o multilingual-E5, no próprio servidor.

## Usar o DeepSeek

1. Crie a chave em <https://platform.deepseek.com/api_keys>. O uso desconta de um saldo pré-pago.
2. No `.env`:

   ```dotenv
   PONTOATIVO_LLM_PROVIDER=deepseek
   DEEPSEEK_API_KEY=sua_chave
   ```

3. Reinicie o servidor (no Docker, `docker compose up -d --build`).

O modelo padrão é o `deepseek-flash`; `DEEPSEEK_MODEL` troca. Nunca cole a chave em
`DEEPSEEK_MODEL` ou `PONTOATIVO_LLM_API_MODEL`: o nome do modelo aparece nas respostas.

## Privacidade

Com um modelo de API, as perguntas e os trechos das fontes saem do servidor. O
DeepSeek, empresa da China, recebe também as imagens dos cartazes. A aba Dúvidas avisa.

## Medições de 08/12/2026

Poucas perguntas, em um Mac M4 de 24 GB com outros programas abertos. Servem para
comparar a ordem de grandeza e não substituem a avaliação do RAG.

| Pergunta | Gemma 4 12B | Gemini | DeepSeek |
|---|---|---|---|
| Busca no mapa | 12,5 s | 1,7 s | 2 s |
| Horário do Centro Olímpico de Ceilândia | 160 a 180 s, sem resposta | 22 s | 9 a 11 s |
| Leitura de cartaz | 180 s, sem resposta | não medido | 8 a 22 s |

No Mac, o Gemma fica lento por falta de memória: ele ocupa cerca de 11 GB e divide
espaço com o Docker. Cada pergunta ainda exige duas ou mais chamadas ao modelo.

## Como o revisor decide

Toda resposta com documentos passa pela [Validação](agentes/validacao.md) antes de
aparecer. Ela confere números, horários e acessibilidade na fonte, recebe a data de
hoje e aceita ressalvas como "as fontes divergem" ou "documento antigo". Com o DeepSeek,
a Análise tem duas chances de corrigir; com os outros, uma.

Pendente: repetir a avaliação completa do RAG com o DeepSeek e conferir o efeito do
ajuste do revisor no Gemma e no Gemini.
