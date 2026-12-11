"""Adaptadores de transporte dos provedores de linguagem."""
import json
import logging
import os
import time
from typing import Any, Protocol, Sequence

class LLMClient(Protocol):
    model: str

    def complete(self, system: str, user: str, **kwargs: Any) -> str: ...


class LLMUnavailable(RuntimeError):
    """O provedor de linguagem não respondeu; ativa o modo de diagnóstico."""


class TransporteHTTP:
    """Pool por adaptador; o proprietário deve chamar close ao encerrar."""
    def _iniciar_http(self):
        import httpx
        self.http = httpx.Client()

    def close(self):
        self.http.close()


class OllamaClient(TransporteHTTP):
    """Cliente mínimo da API HTTP local do Ollama (``/api/chat``)."""

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float,
        *,
        num_ctx: int = 8192,
        num_predict: int = 400,
        keep_alive: str = "10m",
    ) -> None:
        self._iniciar_http()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.keep_alive = keep_alive

    def complete(
        self,
        system: str,
        user: str,
        *,
        schema: dict | None = None,
        images: Sequence[str] | None = None,
        options: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
    ) -> str:
        import httpx

        payload: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            # Mantém o modelo carregado entre perguntas da avaliação em lote.
            "keep_alive": self.keep_alive,
            # Modelos com raciocínio (gemma4, qwen3) gastariam o num_predict
            # pensando e devolveriam conteúdo vazio; os demais ignoram a opção.
            "think": False,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            # Temperatura baixa reduz variação e "criatividade" indesejada;
            # num_ctx comporta cinco chunks de ~450 palavras e o prompt;
            # num_predict impede respostas longas que só custam tempo.
            "options": {
                "temperature": 0.1,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
                **(options or {}),
            },
        }
        if images:
            payload["messages"][1]["images"] = list(images)
        if schema is not None:
            payload["format"] = schema
        try:
            response = self.http.post(
                f"{self.base_url}/api/chat", json=payload,
                timeout=min(self.timeout_seconds, timeout_seconds) if timeout_seconds is not None else self.timeout_seconds,
            )
            response.raise_for_status()
            dados = response.json()
            content = dados["message"]["content"]
            if dados.get("done_reason") == "length" or not isinstance(content, str) or not content.strip():
                raise LLMUnavailable("Ollama não devolveu uma resposta completa.")
            logging.getLogger(__name__).info("llm provedor=ollama entrada=%s saida=%s",
                dados.get("prompt_eval_count"), dados.get("eval_count"))
            return content.strip()
        except (httpx.HTTPError, KeyError, TypeError, ValueError):
            raise LLMUnavailable("Ollama indisponível ou resposta inválida.") from None


def _sem_campos_extras(valor, esquema):
    """Remove só campos que o esquema proíbe. Sem esquema nativo, o DeepSeek às vezes
    inclui um campo a mais; os valores pedidos seguem intactos para a validação."""
    if isinstance(valor, dict) and "properties" in esquema:
        campos = esquema["properties"]
        return {k: _sem_campos_extras(v, campos.get(k, {})) for k, v in valor.items()
                if k in campos or esquema.get("additionalProperties") is not False}
    if isinstance(valor, list):
        return [_sem_campos_extras(v, esquema.get("items", {})) for v in valor]
    return valor


class OpenAIClient(TransporteHTTP):
    """API de texto compatível com Chat Completions, sem enviar dados de contas."""

    def __init__(self, base_url, model, api_key, timeout_seconds=45, max_tokens=2000, provider="openai"):
        from urllib.parse import urlsplit
        parsed = urlsplit(base_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("A URL da API deve usar HTTPS, sem credenciais ou parâmetros.")
        self._iniciar_http()
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        self.provider = provider

    def complete(self, system, user, *, schema=None, images=None, options=None, timeout_seconds=None):
        import httpx
        if not self.api_key.strip():
            raise LLMUnavailable("Configure a chave da API no servidor.")
        if images and self.provider != "deepseek":
            raise LLMUnavailable("Este cliente recebe apenas texto; imagens continuam no modelo local.")
        lista = schema is not None and schema.get("type") == "array"
        if lista:
            # A API de respostas estruturadas trabalha melhor com um objeto na raiz.
            # Os agentes continuam recebendo a lista exigida pelo contrato local.
            schema = {"type": "object", "properties": {"itens": schema},
                      "required": ["itens"], "additionalProperties": False}
            system += '\nFormato JSON obrigatório: devolva um objeto com a lista no campo "itens".'
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_completion_tokens": self.max_tokens,
            "reasoning_effort": "low" if self.provider == "groq" else "none",
            "store": False,
        }
        if self.provider == "groq":
            payload.pop("store")
        if schema is not None:
            # Os esquemas locais têm campos opcionais; strict=False preserva esse contrato.
            payload["response_format"] = {"type": "json_schema", "json_schema": {
                "name": "pontoativo", "schema": schema, "strict": False,
            }}
        if self.provider == "deepseek":
            self._adaptar_deepseek(payload, schema, images)
        if self.provider == "azure_deepseek":
            for campo in ("store", "reasoning_effort"):
                payload.pop(campo, None)
            payload["max_tokens"] = payload.pop("max_completion_tokens")
            if schema is not None:
                payload["response_format"] = {"type": "json_object"}
                payload["messages"][0]["content"] += (
                    "\nResponda somente com um objeto JSON que siga este esquema: "
                    + json.dumps(schema, ensure_ascii=False))
        try:
            limite = min(self.timeout_seconds, timeout_seconds) if timeout_seconds is not None else self.timeout_seconds
            prazo = time.monotonic() + limite
            for tentativa in range(2):
                if tentativa:
                    if time.monotonic() >= prazo:
                        raise LLMUnavailable("Orçamento de execução esgotado")
                    from .execucao import _atual
                    orcamento = _atual.get()
                    if orcamento is not None:
                        orcamento.reservar(system, user)
                response = self.http.post(
                    self.base_url + "/chat/completions", json=payload,
                    headers={"Authorization": "Bearer " + self.api_key},
                    timeout=limite if tentativa == 0 else max(0.1, prazo - time.monotonic()),
                    follow_redirects=False,
                )
                if response.status_code != 429 or tentativa:
                    break
                try:
                    espera = float(response.headers.get("Retry-After", ""))
                except ValueError:
                    break
                if not 0 <= espera <= 30 or espera + 1 >= prazo - time.monotonic():
                    break
                time.sleep(espera)
            response.raise_for_status()
            dados = response.json()
            usage = dados.get("usage") or {}
            logging.getLogger(__name__).info("llm provedor=%s entrada=%s saida=%s",
                self.provider, usage.get("prompt_tokens"), usage.get("completion_tokens"))
            choice = dados["choices"][0]
            content = choice["message"].get("content")
            if choice.get("finish_reason") != "stop" or not isinstance(content, str) or not content.strip():
                raise LLMUnavailable("A API não devolveu uma resposta completa.")
            if self.provider == "deepseek" and schema is not None:
                content = json.dumps(_sem_campos_extras(json.loads(content), schema), ensure_ascii=False)
            if self.provider == "azure_deepseek" and schema is not None and not isinstance(json.loads(content), dict):
                raise LLMUnavailable("A API não devolveu um objeto JSON.")
            if lista:
                envelope = json.loads(content)
                if not isinstance(envelope, dict) or not isinstance(envelope.get("itens"), list):
                    raise LLMUnavailable("A API não devolveu a lista estruturada.")
                return json.dumps(envelope["itens"], ensure_ascii=False)
            return content.strip()
        except (httpx.HTTPError, KeyError, IndexError, TypeError, AttributeError, ValueError):
            # Não incluir corpo HTTP, chave ou pergunta nos erros apresentados ao usuário.
            raise LLMUnavailable("API de linguagem indisponível; confira a configuração e a cota.") from None

    @staticmethod
    def _adaptar_deepseek(payload, schema, images):
        """O DeepSeek só garante JSON, sem esquema: o esquema vai no prompt e os
        agentes continuam conferindo a resposta. Sem raciocínio, para ser rápido."""
        for campo in ("store", "reasoning_effort"):
            payload.pop(campo, None)
        payload["max_tokens"] = payload.pop("max_completion_tokens")
        payload["thinking"] = {"type": "disabled"}
        payload["temperature"] = 0
        sistema, usuario = payload["messages"]
        if schema is not None:
            payload["response_format"] = {"type": "json_object"}
            sistema["content"] += ("\nResponda somente com um objeto JSON que siga este esquema: "
                                   + json.dumps(schema, ensure_ascii=False))
        if images:
            # Os agentes enviam PNG em base64, já sem metadados.
            usuario["content"] = [{"type": "text", "text": usuario["content"]}] + [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + imagem}}
                for imagem in images]


class GeminiClient(TransporteHTTP):
    model = "gemini-3.5-flash-lite"
    fallback_model = "gemini-3.1-flash-lite"
    base_url = "https://generativelanguage.googleapis.com/v1beta"

    def __init__(self, chave, config, *, retry_503=True, registrar_retry=None):
        self.retry_503 = retry_503
        self.model = config.llm_api_model
        self.fallback_model = os.getenv("PONTOATIVO_GEMINI_FALLBACK_MODEL", self.fallback_model).strip()
        self.registrar_retry = registrar_retry
        import httpx
        self.http = httpx.Client(headers={"x-goog-api-key": chave})
        self.timeout_seconds = config.llm_api_timeout
        self.max_tokens = config.llm_api_max_tokens

    def complete(self, system, user, *, schema=None, timeout_seconds=None):
        import httpx
        if not self.http.headers.get("x-goog-api-key"):
            raise LLMUnavailable("Configure GEMINI_API_KEY no servidor.")
        geracao = {"temperature": 0, "maxOutputTokens": self.max_tokens,
                   "thinkingConfig": {"thinkingLevel": "MINIMAL"}}
        if schema:
            geracao.update(responseMimeType="application/json", responseJsonSchema=schema)
        try:
            url = f"{self.base_url}/models/{self.model}:generateContent"
            payload = {"systemInstruction": {"parts": [{"text": system}]},
                       "contents": [{"role": "user", "parts": [{"text": user}]}],
                       "generationConfig": geracao}
            limite = timeout_seconds or self.timeout_seconds
            prazo = time.monotonic() + limite
            resposta = self.http.post(url, json=payload, timeout=limite)
            if resposta.status_code == 503 and self.retry_503 and prazo - time.monotonic() > 1:
                from .execucao import _atual
                orcamento = _atual.get()
                if orcamento is not None:
                    orcamento.reservar(system, user)
                inicio_retry = time.monotonic()
                time.sleep(1)
                restante = prazo - time.monotonic()
                if restante <= 0:
                    raise LLMUnavailable("Prazo esgotado antes da repetição.")
                status = None
                try:
                    resposta = self.http.post(url, json=payload, timeout=restante)
                    status = resposta.status_code
                finally:
                    if self.registrar_retry:
                        self.registrar_retry({"http": status, "tempo_s": round(time.monotonic() - inicio_retry, 2)})
            # Modelo sobrecarregado (503) ou cota esgotada (429): tenta uma vez o
            # modelo reserva, que tem cota própria. A chamada entra no orçamento
            # da consulta e no registro de repetições, como a repetição acima.
            if (resposta.status_code in (429, 503) and self.fallback_model
                    and self.fallback_model != self.model and prazo - time.monotonic() > 1):
                from .execucao import _atual
                orcamento = _atual.get()
                if orcamento is not None:
                    orcamento.reservar(system, user)
                inicio_reserva = time.monotonic()
                fallback_url = f"{self.base_url}/models/{self.fallback_model}:generateContent"
                status = None
                try:
                    resposta = self.http.post(fallback_url, json=payload,
                                              timeout=prazo - time.monotonic())
                    status = resposta.status_code
                finally:
                    if self.registrar_retry:
                        self.registrar_retry({"http": status, "modelo": self.fallback_model,
                                              "tempo_s": round(time.monotonic() - inicio_reserva, 2)})
            resposta.raise_for_status()
            candidato = resposta.json()["candidates"][0]
            if candidato["finishReason"] != "STOP":
                raise LLMUnavailable("Gemini não concluiu a resposta.")
            return "".join(p.get("text", "") for p in candidato["content"]["parts"]
                           if not p.get("thought"))
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
            raise LLMUnavailable("Falha ao obter resposta do Gemini.") from exc
