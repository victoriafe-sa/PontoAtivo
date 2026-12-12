"""Servidor local do mapa e da consulta contextual."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import argparse
import base64
import binascii
import email.utils
import gzip
import os
from http.cookies import SimpleCookie, CookieError
from urllib.parse import urlsplit, parse_qs, unquote
import json
import posixpath
import re
from pathlib import Path
from threading import Event, Lock, Thread

from .persistencia import Database, ApiError
from .contribuicoes import enviar_contribuicao, listar_contribuicoes_mapa, salvar_contribuicao_mapa
from .contas import Accounts, SESSION_SECONDS, enviar_link_redefinicao, recuperacao_configurada
from . import denuncias, metricas
from .limites import limites_padrao
from .logs import contexto_erro
from .encontros import Meetings
from .amigos import Amigos
from .alertas_clima import monitorar_clima
from .agentes.imagem import ExtracaoInvalida, ImagemInvalida, MAX_BYTES, preparar_imagem
from .configuracao import Settings
from .geracao import LLMUnavailable
from .moderacao import termo_improprio
from .servicos_externos import ServicosExternos, ler_data_hora, validar_ponto


# Reexportações mantêm a interface pública do servidor.
from .chat import (
    ROUTES,
    FOCOS,
    SCHEMA,
    MAX_IMAGE_BODY,
    MODELO_DUVIDAS,
    ESTADOS_PUBLICOS,
    CLASSIFICATION_OPTIONS,
    PROMPT,
    PLACE_TYPES,
    REGIONS,
    SIMPLE_MAP_QUESTION,
    simple_map_question,
    Chat,
    public_extraction,
)

# Só o site é público; ferramentas, documentos internos e pastas ocultas não.
PUBLIC_FILES = {"/", "/index.html", "/styles.css", "/app.js", "/chat.js", "/encontros.js", "/telas.js", "/amigos.js", "/push-clima.js", "/contribuicoes.js", "/inicio-mobile.js", "/privacidade.html", "/iniciar.mjs", "/mapa-util.mjs", "/encontros-util.mjs"}
PUBLIC_DIRS = ("/assets/", "/data/")
EVENT_ROUTE = re.compile(r"/api/encontros/([a-f0-9]{32})/(participacao|cancelamento|denuncias)")
FRIEND_ROUTE = re.compile(r"/api/amigos/([a-f0-9]{32})(?:/(pedido|aceite|nota|bloqueio))?")
PROFILE_ROUTE = re.compile(r"/api/amigos/([a-f0-9]{32})/perfil")
REPORT_PEOPLE_ROUTE = re.compile(r"/api/encontros/([a-f0-9]{32})/denuncias/pessoas")
ADMIN_REPORT_ROUTE = re.compile(r"/api/admin/denuncias/([a-f0-9]{32})")
ADMIN_REVIEW_ROUTE = re.compile(r"/api/admin/denuncias/([a-f0-9]{32})/resolucao")
ADMIN_PROFILE_ROUTE = re.compile(r"/api/admin/usuarios/([a-f0-9]{32})")


def ip_sem_porta(hop):
    """O proxy da Azure informa "IP:porta" ("[IPv6]:porta"); o limite de tentativas usa só o IP."""
    if hop.startswith("["):
        return hop[1:].split("]", 1)[0]
    if hop.count(":") == 1:
        return hop.split(":", 1)[0]
    return hop


def is_public(path):
    # Decodifica e normaliza como o servidor de arquivos fará, para que
    # "/data/%2e%2e/ferramentas" não escape da lista de arquivos públicos.
    decoded = unquote(path)
    if "\\" in decoded or "\x00" in decoded:
        return False
    normalized = posixpath.normpath(decoded)
    if decoded.endswith("/") and normalized != "/":
        return False
    if any(part.startswith(".") for part in normalized.split("/")):
        return False
    return normalized in PUBLIC_FILES or normalized.startswith(PUBLIC_DIRS)


# Só carrega código do próprio site e das CDNs das bibliotecas do mapa; o mapa base
# vem do OpenFreeMap (MapLibre usa workers em blob:) e a busca de endereços do Nominatim.
CSP = "; ".join((
    "default-src 'self'",
    "script-src 'self' https://unpkg.com https://cdn.jsdelivr.net",
    "style-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.jsdelivr.net https://fonts.googleapis.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data: blob: https:",
    "connect-src 'self' https://tiles.openfreemap.org https://nominatim.openstreetmap.org",
    "worker-src 'self' blob:",
    "child-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
))

# Textos grandes do site (locais.js tem mais de 6 MB) vão comprimidos: no celular,
# o primeiro acesso cai de ~9 MB para menos de 1 MB.
COMPRIMIVEIS = {".html", ".js", ".css", ".json", ".svg", ".geojson", ".txt"}
_gzip_cache: dict = {}
_gzip_lock = Lock()


def conteudo_gzip(caminho, assinatura):
    """Versão gzip do arquivo, guardada na memória até o arquivo mudar."""
    with _gzip_lock:
        guardado = _gzip_cache.get(caminho)
        if guardado and guardado[0] == assinatura:
            return guardado[1]
    dados = gzip.compress(Path(caminho).read_bytes(), compresslevel=6, mtime=0)
    with _gzip_lock:
        _gzip_cache[caminho] = (assinatura, dados)
    return dados


class Handler(SimpleHTTPRequestHandler):
    def __init__(
        self, *args, chat, accounts=None, meetings=None, public_origin=None,
        trust_proxy=False, services=None, friends=None, push=None, limits=None, mailer=None, **kwargs,
    ):
        # Quem manda o link de redefinição de senha (os testes trocam por um falso).
        self.mailer = mailer
        self.chat = chat
        self.services = services or ServicosExternos()
        self.accounts = accounts
        self.meetings = meetings
        self.friends = friends
        self.push = push
        self.public_origin = public_origin
        self.trust_proxy = trust_proxy
        self.limits = limits or {}
        super().__init__(*args, **kwargs)

    def list_directory(self, path):
        self.send_error(404, "Arquivo não encontrado")
        return None

    def end_headers(self):
        # Arquivos do site: o navegador guarda a cópia, mas confere a cada visita
        # (304 se nada mudou). Sem isso, uma página antiga em cache continuava
        # carregando o app.js anterior depois de uma atualização.
        if not urlsplit(self.path).path.startswith("/api/"):
            self.send_header("Cache-Control", "no-cache")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
        # Ninguém embute o site num iframe (clickjacking) nem recebe o endereço
        # completo da página ao seguir um link para fora.
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "geolocation=(self), microphone=(self), camera=()")
        if (self.public_origin or "").startswith("https://"):
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        super().end_headers()

    def client_ip(self):
        """IP de quem acessa; atrás do proxy HTTPS, o último salto que ele informou."""
        if self.trust_proxy:
            forwarded = self.headers.get("X-Forwarded-For", "")
            hops = [hop.strip() for hop in forwarded.split(",") if hop.strip()]
            if hops:
                return ip_sem_porta(hops[-1])
        return self.client_address[0]

    def origem_dos_links(self):
        """Endereço do site nos e-mails. Nunca vem do cabeçalho Host de quem pediu (ele pode
        ser forjado), exceto na própria máquina, para testar localmente."""
        if self.public_origin:
            return self.public_origin
        host = (self.headers.get("Host") or "").strip()
        if re.fullmatch(r"(127\.0\.0\.1|localhost)(:\d{1,5})?", host):
            return f"http://{host}"
        return "https://pontoativo.azurewebsites.net"

    def limit(self, name):
        """Recusa com 429 quando este IP passou do limite da rota (sem limites, nada muda)."""
        if name in self.limits:
            self.limits[name].conferir(self.client_ip())

    def log_request(self, code="-", size="-"):
        # Chamado uma vez por resposta, inclusive nos erros e arquivos do site.
        try:
            metricas.ACESSOS.contar(metricas.area_do_site(getattr(self, "path", "")),
                                    metricas.situacao_http(int(code)))
        except (TypeError, ValueError):
            pass
        super().log_request(code, size)

    def log_failure(self, operacao, error):
        self.log_error("Falha: operacao=%s tipo=%s origem=%s", operacao, *contexto_erro(error))

    def reply_error(self, error):
        retry = getattr(error, "retry_after", None)
        self.reply(error.status, {"erro": str(error)},
                   headers={"Retry-After": str(retry)} if retry else None)

    def reply(self, status, payload, cookie=None, headers=None):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie is not None:
            self.send_header("Set-Cookie", cookie)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def ask(self):
        if self.path != "/api/perguntar":
            self.reply(404, {"erro": "Rota inexistente."})
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            question = data.get("pergunta") if isinstance(data, dict) else None
            if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
                raise ValueError
            foco = data.get("foco", "locais")
            if foco not in FOCOS:
                raise ValueError
        except (ValueError, UnicodeError):
            self.reply(400, {"erro": "Digite uma pergunta de até 1.000 caracteres."})
            return

        resultado = "indisponivel"
        try:
            with metricas.PERGUNTA_TEMPO.medir(foco):
                answer = self.chat.answer(question.strip(), foco)
        except SystemExit:
            self.reply(503, {"erro": "O índice de documentos ainda não está disponível."})
        except (LLMUnavailable, ValueError):
            self.reply(503, {"erro": "Não consegui interpretar a pergunta agora. Tente novamente."})
        except Exception as error:
            resultado = "erro"
            self.log_failure("consulta", error)
            self.reply(500, {"erro": "A consulta não pôde ser concluída. Tente novamente."})
        else:
            resultado = "ok"
            self.reply(200, answer)
        finally:
            metricas.PERGUNTAS.contar(foco, resultado)



    def read_poster(self):
        """Pergunta e imagem do cartaz; erros viram 400 antes de chamar o modelo."""
        if self.headers.get_content_type() != "application/json":
            raise ApiError(400, "Envie os dados em JSON.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            raise ApiError(400, "Os dados enviados são inválidos.") from None
        if size > MAX_IMAGE_BODY:
            raise ApiError(413, "Envie uma imagem de até 5 MiB.")
        try:
            if size <= 0:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
        except (ValueError, UnicodeError):
            raise ApiError(400, "Os dados enviados são inválidos.") from None
        question = data.get("pergunta")
        if not isinstance(question, str) or not 0 < len(question.strip()) <= 1000:
            raise ApiError(400, "Digite uma pergunta de até 1.000 caracteres sobre o cartaz.")
        question = question.strip()
        termo = termo_improprio(question)
        if termo:
            raise ApiError(400, f'Sua pergunta tem um termo impróprio ("{termo}"). Reformule sem esse termo.')
        image = data.get("imagem")
        if not isinstance(image, str) or not image:
            raise ApiError(400, "Anexe a imagem do cartaz.")
        try:
            content = base64.b64decode(image, validate=True)
        except (binascii.Error, ValueError):
            raise ApiError(400, "A imagem enviada está corrompida. Escolha o arquivo de novo.") from None
        try:
            preparar_imagem(content)
        except ImagemInvalida as error:
            raise ApiError(400, str(error)) from None
        return question, content

    def ask_image(self):
        """Responde em NDJSON, uma linha por etapa, para a tela mostrar o progresso real."""
        question, content = self.read_poster()
        self.send_response(200)
        self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

        def emit(event):
            self.wfile.write(json.dumps(event, ensure_ascii=False).encode("utf-8") + b"\n")
            self.wfile.flush()

        def extracted(extraction):
            emit({"etapa": "extracao", "extracao": extraction})
            if extraction["legibilidade"] != "ilegivel":
                emit({"etapa": "analisando"})

        resultado = "desistencia"
        try:
            emit({"etapa": "lendo"})
            try:
                with metricas.CARTAZ_TEMPO.medir():
                    result = self.chat.poster(question, content, on_extract=extracted)
            except ExtracaoInvalida:
                resultado = "nao_lido"
                emit({"etapa": "erro", "erro": "Não consegui ler o cartaz com segurança. "
                      "Tente uma foto mais nítida, reta e com o cartaz inteiro."})
            except LLMUnavailable:
                resultado = "indisponivel"
                emit({"etapa": "erro", "erro": "O modelo que lê imagens está indisponível agora. "
                      "Tente de novo em instantes."})
            except ValueError as error:
                resultado = "erro"
                emit({"etapa": "erro", "erro": str(error)})
            except Exception as error:
                if not isinstance(error, (BrokenPipeError, ConnectionResetError)):
                    resultado = "erro"
                self.log_failure("cartaz", error)
                emit({"etapa": "erro", "erro": "A consulta não pôde ser concluída. Tente novamente."})
            else:
                if result.get("extracao", {}).get("legibilidade") == "ilegivel":
                    resultado = "nao_lido"
                else:
                    resultado = {"multimodal": "respondido", "abstencao": "sem_resposta"}.get(
                        result.get("modo"), "erro")
                emit({"etapa": "resposta", **result})
        except (BrokenPipeError, ConnectionResetError):
            # A pessoa limpou o envio ou fechou a página no meio da leitura.
            return
        finally:
            metricas.CARTAZES.contar(resultado)

    def token(self):
        cookie = SimpleCookie()
        try:
            cookie.load(self.headers.get("Cookie", ""))
        except CookieError:
            return ""
        return cookie["pa_session"].value if "pa_session" in cookie else ""

    def user(self, required=False):
        user = self.accounts.current(self.token()) if self.accounts else None
        if required and user is None:
            raise ApiError(401, "Entre na sua conta para continuar.")
        return user

    def social_user(self, required=True):
        user = self.user(required=required)
        if user and user["admin"]:
            raise ApiError(403, "A conta de administração é somente para consulta.")
        return user

    def require_admin(self):
        user = self.user(required=True)
        if not user["admin"]:
            raise ApiError(403, "Acesso restrito à administração.")
        return user

    def cookie(self, token, expires=SESSION_SECONDS):
        secure = "; Secure" if (self.public_origin or "").startswith("https://") else ""
        return f"pa_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={expires}{secure}"

    def read_json(self, max_bytes=16384):
        if self.headers.get_content_type() != "application/json":
            raise ApiError(400, "Envie os dados em JSON.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= max_bytes:
                raise ValueError
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict):
                raise ValueError
            return data
        except (ValueError, UnicodeError):
            raise ApiError(400, "Os dados enviados são inválidos.") from None

    def check_origin(self):
        port = self.server.server_port
        allowed = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}
        if self.public_origin:
            allowed.add(self.public_origin)
        origin = self.headers.get("Origin")
        if (origin and origin not in allowed) or self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise ApiError(403, "Acesse o PontoAtivo diretamente para realizar essa ação.")

    def static_gzip(self, head=False):
        """Serve o arquivo comprimido quando o navegador aceita; senão, devolve False."""
        if "gzip" not in self.headers.get("Accept-Encoding", "").lower():
            return False
        caminho = self.translate_path(self.path)
        if os.path.isdir(caminho):
            caminho = os.path.join(caminho, "index.html")
        if Path(caminho).suffix.lower() not in COMPRIMIVEIS or not os.path.isfile(caminho):
            return False
        info = os.stat(caminho)
        if info.st_size < 1024:
            return False
        etag = f'"{info.st_mtime_ns:x}-{info.st_size:x}-gz"'
        if self.headers.get("If-None-Match") == etag:
            self.send_response(304)
            self.send_header("ETag", etag)
            self.send_header("Vary", "Accept-Encoding")
            self.end_headers()
            return True
        corpo = conteudo_gzip(caminho, (info.st_mtime_ns, info.st_size))
        self.send_response(200)
        self.send_header("Content-Type", self.guess_type(caminho))
        self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("ETag", etag)
        self.send_header("Last-Modified", email.utils.formatdate(info.st_mtime, usegmt=True))
        self.send_header("Vary", "Accept-Encoding")
        self.end_headers()
        if not head:
            self.wfile.write(corpo)
        return True

    def do_HEAD(self):
        if not is_public(urlsplit(self.path).path):
            return self.send_error(404, "Arquivo não encontrado")
        if self.static_gzip(head=True):
            return None
        return super().do_HEAD()

    def do_GET(self):
        path = urlsplit(self.path).path
        if not path.startswith("/api/"):
            if not is_public(path):
                return self.send_error(404, "Arquivo não encontrado")
            if self.static_gzip():
                return None
            return super().do_GET()
        try:
            if path == "/api/me":
                self.reply(200, {"usuario": self.user()})
            elif path == "/api/admin/denuncias":
                self.require_admin()
                query = parse_qs(urlsplit(self.path).query)
                raw = query.get("pagina", ["1"])[0]
                estado = query.get("estado", ["pendentes"])[0]
                if estado not in ("pendentes", "decididos"):
                    raise ApiError(400, "Filtro de relatos inválido.")
                if not raw or len(raw) > 6 or not raw.isascii() or not raw.isdecimal() or int(raw) < 1:
                    raise ApiError(400, "Página inválida.")
                result = denuncias.fila(self.meetings.db, int(raw), estado == "decididos")
                for event in result["encontros"]:
                    event["local"] = self.meetings.places.get(event["place_id"], {}).get("nome", event["place_id"])
                self.reply(200, result)
            elif report := ADMIN_REPORT_ROUTE.fullmatch(path):
                self.require_admin()
                result = denuncias.detalhe(self.meetings.db, report[1])
                event = result["encontro"]
                event["local"] = self.meetings.places.get(event["place_id"], {}).get("nome", event["place_id"])
                self.reply(200, result)
            elif people := REPORT_PEOPLE_ROUTE.fullmatch(path):
                user = self.social_user()
                self.reply(200, denuncias.pessoas(self.meetings.db, people[1], user["id"]))
            elif path == "/api/encontros/avisos":
                self.reply(200, denuncias.avisos(self.meetings.db, self.social_user()["id"]))
            elif path == "/api/admin/usuarios":
                self.require_admin()
                self.reply(200, {"usuarios": self.accounts.list_profiles()})
            elif path == "/api/admin/contribuicoes":
                self.require_admin()
                params = parse_qs(urlsplit(self.path).query)
                self.reply(200, listar_contribuicoes_mapa(self.accounts.db, params))
            elif match := ADMIN_PROFILE_ROUTE.fullmatch(path):
                self.require_admin()
                user_id = match.group(1)
                self.reply(200, {"usuario": self.accounts.read_profile(user_id),
                                 "encontros": self.meetings.encontros_do_perfil(user_id)})
            elif path == "/api/servicos":
                self.reply(200, {"rotas": self.services.rotas_disponiveis,
                                 "duvidas_provedor": getattr(getattr(self.chat, "settings", None), "llm_provider", "ollama"),
                                 # Sem o método (chats de teste), mantém o botão de cartaz.
                                 "leitura_cartaz": getattr(self.chat, "leitura_cartaz", lambda: True)()})
            elif path == "/api/push-clima":
                self.social_user()
                self.reply(200, {"chave_publica": self.push.chave_publica if self.push else None})
            elif path == "/api/clima":
                self.limit("clima")
                query = parse_qs(urlsplit(self.path).query)
                try:
                    lat, lon = float(query["lat"][0]), float(query["lon"][0])
                except (KeyError, ValueError):
                    raise ApiError(400, "Coordenada inválida.") from None
                quando = ler_data_hora(query.get("inicio", [""])[0])
                self.reply(200, self.services.clima(lat, lon, quando))
            elif path == "/api/feriados":
                try:
                    ano = int(parse_qs(urlsplit(self.path).query)["ano"][0])
                except (KeyError, ValueError):
                    raise ApiError(400, "Ano inválido.") from None
                self.reply(200, {"feriados": self.services.feriados(ano), "fonte": "BrasilAPI"})
            elif path == "/api/amigos" and self.friends:
                self.reply(200, self.friends.resumo(self.social_user()["id"]))
            elif self.friends and PROFILE_ROUTE.fullmatch(path):
                other = PROFILE_ROUTE.fullmatch(path).group(1)
                self.reply(200, self.friends.perfil(self.social_user()["id"], other))
            elif path in ("/api/encontros", "/api/encontros/meus"):
                mine = path.endswith("/meus")
                user = self.social_user() if mine else self.user()
                filters = {key: values[0] for key, values in parse_qs(urlsplit(self.path).query).items()
                           if key in ("regiao", "esporte", "data", "nivel", "idade", "formato", "publico")}
                filters["meus"] = mine
                viewer = user["id"] if user and not user["admin"] else None
                self.reply(200, {"encontros": self.meetings.listar_encontros(filters, viewer)})
            else:
                raise ApiError(404, "Rota inexistente.")
        except ApiError as error:
            self.reply_error(error)
        except Exception as error:
            self.log_failure("consulta_api", error)
            self.reply(500, {"erro": "Não foi possível carregar agora. Tente novamente."})

    def mutate(self, method):
        try:
            self.check_origin()
            path = urlsplit(self.path).path
            if path == "/api/contribuicoes/mapa" and method == "POST":
                self.social_user(required=False)
                data = self.read_json(4 * ((MAX_BYTES + 2) // 3) + 32768)
                salvar_contribuicao_mapa(self.accounts.db, data, self.client_ip())
                return self.reply(201, {"success": True})
            if path == "/api/contribuicoes" and method == "POST":
                enviar_contribuicao(self.read_json(), self.client_ip(), db=self.accounts.db)
                return self.reply(200, {"success": True})
            if path == "/api/perguntar" and method == "POST":
                self.limit("perguntar")
                return self.ask()
            if path == "/api/perguntar-imagem" and method == "POST":
                self.limit("imagem")
                return self.ask_image()
            if path == "/api/push-clima" and method in ("PUT", "DELETE"):
                usuario = self.social_user()["id"]
                if self.push is None:
                    raise ApiError(503, "Notificações do navegador indisponíveis.")
                dados = self.read_json()
                if method == "PUT":
                    self.push.inscrever(usuario, dados)
                else:
                    self.push.cancelar(usuario, dados.get("endpoint"))
                return self.reply(200, {"ativo": method == "PUT"})
            if path == "/api/conta" and method == "POST":
                self.social_user(required=False)
                self.limit("conta")
                data = self.read_json()
                self.accounts.register(data)
                token, user = self.accounts.login(data["login"], data["senha"], self.client_ip())
                return self.reply(201, {"usuario": user}, self.cookie(token))
            if path == "/api/sessao":
                if method == "POST":
                    data = self.read_json()
                    token, user = self.accounts.login(data.get("login"), data.get("senha"), self.client_ip())
                    return self.reply(200, {"usuario": user}, self.cookie(token))
                if method == "DELETE":
                    self.accounts.logout(self.token())
                    return self.reply(200, {"usuario": None}, self.cookie("", 0))
            if path == "/api/rota" and method == "POST":
                self.limit("rota")
                # A origem é a localização da pessoa: vem no corpo, nunca na URL.
                data = self.read_json()
                origem = data.get("de") or []
                destino = data.get("para") or []
                try:
                    origem = validar_ponto(float(origem[0]), float(origem[1]))
                    destino = validar_ponto(float(destino[0]), float(destino[1]))
                except (TypeError, ValueError, IndexError):
                    raise ApiError(400, "Coordenada inválida.") from None
                return self.reply(200, self.services.rota(origem, destino, data.get("perfil")))
            if path == "/api/conta/esqueci-senha" and method == "POST":
                self.limit("senha")
                mailer = self.mailer or (enviar_link_redefinicao if recuperacao_configurada() else None)
                if mailer is None:
                    raise ApiError(503, "A recuperação de senha por e-mail ainda não está configurada.")
                origem = self.origem_dos_links()
                for email_destino, apelido, token in self.accounts.request_reset(self.read_json().get("identificacao")):
                    # O token vai depois do "#": não chega aos logs de nenhum servidor.
                    Thread(target=mailer, args=(email_destino, apelido, f"{origem}/#redefinir-senha={token}"),
                           daemon=True).start()
                return self.reply(200, {"mensagem": "Se houver uma conta com esse usuário ou e-mail e com e-mail "
                                        "cadastrado, enviamos um link para redefinir a senha. Ele vale por 1 hora."})
            if path == "/api/conta/redefinir-senha" and method == "POST":
                self.limit("senha")
                data = self.read_json()
                token, user = self.accounts.reset_password(data.get("token"), data.get("senha_nova"))
                return self.reply(200, {"usuario": user}, self.cookie(token))
            if path == "/api/conta/email" and method == "PUT":
                user = self.social_user()
                data = self.read_json()
                email_novo = self.accounts.set_email(user["id"], data.get("email"), data.get("senha"), self.client_ip())
                return self.reply(200, {"email": email_novo})
            if path == "/api/conta/senha" and method == "PUT":
                user = self.social_user()
                data = self.read_json()
                token = self.accounts.change_password(user["id"], data.get("senha_atual"),
                                                      data.get("senha_nova"), self.client_ip())
                return self.reply(200, {"usuario": user}, self.cookie(token))
            if path == "/api/conta" and method == "DELETE":
                user = self.social_user()
                self.accounts.delete_account(user["id"], self.read_json().get("senha"), self.client_ip())
                return self.reply(200, {"usuario": None}, self.cookie("", 0))
            if path == "/api/conta/preferencias" and method == "PUT":
                user = self.social_user()
                return self.reply(200, {"preferencias": self.accounts.update_preferences(user["id"], self.read_json())})
            friend = FRIEND_ROUTE.fullmatch(path) if self.friends else None
            if friend:
                user = self.social_user()
                other, action = friend.groups()
                if action == "nota" and method == "PUT":
                    return self.reply(200, self.friends.avaliar(user["id"], other, self.read_json().get("nota")))
                operation = {
                    ("pedido", "POST"): self.friends.pedir,
                    ("aceite", "POST"): self.friends.aceitar,
                    (None, "DELETE"): self.friends.remover,
                    ("bloqueio", "PUT"): self.friends.bloquear,
                    ("bloqueio", "DELETE"): self.friends.desbloquear,
                }.get((action, method))
                if operation is None:
                    raise ApiError(404, "Rota inexistente.")
                if method != "DELETE":
                    self.read_json()
                return self.reply(200, operation(user["id"], other))
            if method == "POST" and (review := ADMIN_REVIEW_ROUTE.fullmatch(path)):
                admin = self.require_admin()
                return self.reply(200, denuncias.resolver(self.meetings.db, review[1], admin["id"],
                                                         self.read_json(8192)))
            match = EVENT_ROUTE.fullmatch(path)
            if not (path == "/api/encontros" or match):
                raise ApiError(404, "Rota inexistente.")
            user = self.social_user()
            if path == "/api/encontros" and method == "POST":
                return self.reply(201, self.meetings.criar_encontro(user["id"], self.read_json()))
            if match:
                event_id, action = match.groups()
                if action == "denuncias" and method == "POST":
                    return self.reply(201, denuncias.receber(self.meetings.db, event_id, user["id"],
                                                             self.read_json(8192)))
                operation = {
                    ("participacao", "PUT"): self.meetings.entrar,
                    ("participacao", "DELETE"): self.meetings.sair,
                    ("cancelamento", "POST"): self.meetings.cancelar,
                }.get((action, method))
                if operation:
                    if method != "DELETE":
                        self.read_json()
                    return self.reply(200, operation(event_id, user["id"]))
            raise ApiError(404, "Rota inexistente.")
        except ApiError as error:
            self.reply_error(error)
        except Exception as error:
            self.log_failure("mutacao_api", error)
            self.reply(500, {"erro": "Não foi possível concluir. Tente novamente."})

    def do_POST(self):
        self.mutate("POST")

    def do_PUT(self):
        self.mutate("PUT")

    def do_DELETE(self):
        self.mutate("DELETE")

def carregar_seguranca(root):
    """Tabela de segurança por RA (SSP-DF), se existir; sem ela, os encontros não têm esse alerta."""
    caminho = Path(root) / "dados" / "mapa" / "seguranca" / "seguranca_ras_2025.json"
    if not caminho.exists():
        return {}
    return json.loads(caminho.read_text(encoding="utf-8"))


def validar_origem_publica(value):
    if not value:
        return None
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("PONTOATIVO_PUBLIC_ORIGIN deve ser uma origem HTTPS, sem caminho ou credenciais.")
    return value.rstrip("/")



def exemplos_da_pagina(html):
    """Textos dos botões de exemplo da aba Dúvidas (class="duv-ex") no index.html."""
    import html as html_mod
    return [html_mod.unescape(t).strip()
            for t in re.findall(r'<button[^>]*class="duv-ex"[^>]*>(.*?)</button>', html, re.S)]


def preaquecer_exemplos(chat, perguntas, tentativas=2):
    """Faz as perguntas de exemplo ao subir, para o cache já ter as respostas.

    Quem clica num exemplo recebe a resposta na hora. Uma pergunta que cai só nos
    trechos é repetida (o modelo varia); falhas não derrubam o servidor.
    """
    for pergunta in perguntas:
        for _ in range(tentativas):
            try:
                resultado = chat.documents(pergunta, "duvidas")
            except Exception as erro:  # sem chave, sem rede: o site segue sem o cache
                print(f"Pré-aquecimento de \"{pergunta}\" falhou: {type(erro).__name__}", flush=True)
                break
            if resultado.get("modo") in ("rag", "abstencao"):
                break

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    # Na Azure (App Service ou contêiner) a porta vem em PORT e o servidor precisa
    # ouvir em 0.0.0.0; no computador, o padrão continua só local (127.0.0.1).
    parser.add_argument("--porta", type=int, default=int(os.getenv("PORT") or 8766))
    parser.add_argument("--host", default=os.getenv("PONTOATIVO_HOST", "127.0.0.1"))
    args = parser.parse_args()
    settings = Settings.from_env(Path(__file__).resolve().parents[2])
    public_origin = validar_origem_publica(os.getenv("PONTOATIVO_PUBLIC_ORIGIN"))
    database_path = Path(os.getenv("PONTOATIVO_ENCONTROS_DB", str(settings.data_dir / "encontros.sqlite3"))).resolve()
    static_dir = (settings.root / "site").resolve()
    if database_path.is_relative_to(static_dir):
        raise ValueError("O banco de contas deve ficar fora dos arquivos públicos.")
    database = Database(database_path)
    places = json.loads((static_dir / "data/locais-encontros.json").read_text(encoding="utf-8"))
    horarios = json.loads((static_dir / 'data/horarios-locais.json').read_text(encoding='utf-8'))
    # locais.js é um artefato gerado: só interpretamos o JSON, sem executar JavaScript.
    catalogo = (static_dir / 'data/locais.js').read_text(encoding='utf-8')
    dados_locais = catalogo.split('window.PA_LOCAIS = ', 1)[1].strip().removesuffix(';')
    coordenadas = {p['id']: p for p in json.loads(dados_locais)}
    services = ServicosExternos(ors_key=os.getenv("PONTOATIVO_ORS_API_KEY", ""))
    push = None
    if arquivo_push := os.getenv("PONTOATIVO_PUSH_CHAVE_PEM"):
        from .push_clima import PushClima
        chave_push = Path(arquivo_push).resolve(strict=True)
        if chave_push.is_relative_to(static_dir):
            raise ValueError("A chave Web Push deve ficar fora dos arquivos públicos.")
        push = PushClima(database, chave_push, os.getenv("PONTOATIVO_PUSH_CONTATO", ""))
    accounts = Accounts(database, regions={place["regiao"] for place in places if place.get("regiao")})
    if admin_password := os.getenv("PONTOATIVO_ADMIN_PASSWORD"):
        accounts.ensure_admin(admin_password)
    chat = Chat(settings)
    # Carrega o modelo de embeddings em segundo plano: sem isso, a primeira
    # pergunta esperava o carregamento (cerca de 1 minuto num servidor pequeno).
    if os.getenv("PONTOATIVO_AQUECER", "1").strip() not in {"0", "nao", "não", "false"}:
        from .embeddings import aquecer
        exemplos = []
        if os.getenv("PONTOATIVO_PREAQUECER_EXEMPLOS", "1").strip() not in {"0", "nao", "não", "false"}:
            exemplos = exemplos_da_pagina((static_dir / "index.html").read_text(encoding="utf-8"))

        def aquecer_tudo():
            aquecer(settings.embedding_model)
            # Depois do modelo, as perguntas dos botões de exemplo (custa algumas
            # chamadas à API por subida; PONTOATIVO_PREAQUECER_EXEMPLOS=0 desliga).
            preaquecer_exemplos(chat, exemplos)

        Thread(target=aquecer_tudo, daemon=True, name="aquecer-embeddings").start()
    handler = partial(
        Handler, chat=chat, accounts=accounts,
        meetings=Meetings(database, places, seguranca=carregar_seguranca(settings.root), horarios=horarios),
        friends=Amigos(database),
        public_origin=public_origin,
        # Rotas a pé e para cadeira de rodas: chave gratuita do openrouteservice.
        services=services, push=push,
        limits=limites_padrao(),
        # Só ative atrás de um proxy HTTPS local que sobrescreva X-Forwarded-For.
        trust_proxy=os.getenv("PONTOATIVO_PROXY_CONFIAVEL", "").strip() in {"1", "sim", "true"},
        directory=static_dir,
    )
    if porta_metricas := os.getenv("PONTOATIVO_METRICAS_PORTA", "").strip():
        try:
            metricas.iniciar_servidor(int(porta_metricas))
            print(f"Métricas: http://127.0.0.1:{porta_metricas}/metrics", flush=True)
        except (OSError, OverflowError, ValueError) as error:
            # O monitoramento é opcional: sem ele, o site continua no ar.
            print(f"Métricas desligadas (porta {porta_metricas}): {error}", flush=True)
    with ThreadingHTTPServer((args.host, args.porta), handler) as server:
        print(f"PontoAtivo: http://{args.host}:{args.porta}/", flush=True)
        deepseek = settings.llm_provider == "deepseek"
        print(f"Modelo do mapa: {chat.model.model} · modelo das dúvidas: "
              f"{settings.llm_api_model if deepseek else MODELO_DUVIDAS} · modelo de visão: "
              f"{settings.llm_api_model if deepseek else settings.image_model}", flush=True)
        if deepseek and not settings.llm_api_key:
            print("ATENÇÃO: preencha DEEPSEEK_API_KEY no .env para o assistente responder "
                  "(ou escolha outro modelo em PONTOATIVO_LLM_PROVIDER).", flush=True)
        parar = Event()
        worker = Thread(target=monitorar_clima, args=(database, coordenadas, services, parar, push), daemon=True)
        worker.start()
        try:
            server.serve_forever()
        finally:
            parar.set()
            server.server_close()
            chat.close()


if __name__ == "__main__":
    main()
