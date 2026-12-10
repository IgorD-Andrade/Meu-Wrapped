"""Login no Spotify com OAuth 2.0 + PKCE, sem client secret.

Fluxo (Authorization Code with PKCE):
1. `iniciar_login` gera um `code_verifier` secreto e a URL de autorização.
2. O usuário autoriza no site do Spotify, que redireciona para o app com `code` e `state`.
3. `trocar_codigo` troca o `code` (mais o verifier) por um token de acesso.
4. `token_valido` renova o token quando ele expira, usando o refresh token.

Privacidade:
- Só o Client ID é usado; ele vem da variável de ambiente `SPOTIFY_CLIENT_ID`
  (ou do arquivo `.env`, que está no .gitignore). Não há client secret.
- O token é salvo **fora do repositório**, em `~/.meu-wrapped/token_spotify.json`
  (ou na pasta da variável `MEU_WRAPPED_DIR`), com permissão só para o dono.
  Assim o login feito no PC vale também quando o app é aberto pelo celular.
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlencode

import requests

URL_AUTORIZACAO = "https://accounts.spotify.com/authorize"
URL_TOKEN = "https://accounts.spotify.com/api/token"

# O Spotify só aceita HTTP em endereço de loopback explícito (127.0.0.1, nunca "localhost").
REDIRECT_URI_PADRAO = "http://127.0.0.1:8501/callback"

# Só o necessário: top artistas/músicas e reproduções recentes.
ESCOPOS = ("user-top-read", "user-read-recently-played")

MARGEM_EXPIRACAO_S = 60  # renova um pouco antes de expirar
TIMEOUT_S = 15


class ErroLoginSpotify(RuntimeError):
    """Falha no login ou na renovação do token."""


# ---------------------------------------------------------------------------
# Configuração
# ---------------------------------------------------------------------------


def _ler_dotenv(caminho: Path) -> dict[str, str]:
    """Lê um .env simples (CHAVE=valor por linha, # para comentários)."""
    valores: dict[str, str] = {}
    if not caminho.is_file():
        return valores
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        valores[chave.strip()] = valor.strip().strip('"').strip("'")
    return valores


@dataclass(frozen=True)
class ConfigSpotify:
    client_id: str
    redirect_uri: str = REDIRECT_URI_PADRAO


def carregar_config(arquivo_env: str | Path = ".env") -> ConfigSpotify | None:
    """Lê o Client ID (e o redirect URI, opcional) do ambiente ou do `.env`.

    Devolve None quando o Client ID não foi configurado.
    """
    dotenv = _ler_dotenv(Path(arquivo_env))
    client_id = os.environ.get("SPOTIFY_CLIENT_ID") or dotenv.get("SPOTIFY_CLIENT_ID")
    if not client_id:
        return None
    redirect = (
        os.environ.get("SPOTIFY_REDIRECT_URI")
        or dotenv.get("SPOTIFY_REDIRECT_URI")
        or REDIRECT_URI_PADRAO
    )
    return ConfigSpotify(client_id=client_id, redirect_uri=redirect)


# ---------------------------------------------------------------------------
# PKCE
# ---------------------------------------------------------------------------


def gerar_code_verifier() -> str:
    """Gera um verifier aleatório (43 a 128 caracteres permitidos pelo padrão)."""
    return secrets.token_urlsafe(64)[:128]


def gerar_code_challenge(verifier: str) -> str:
    """SHA-256 do verifier em base64url, sem o '=' do final (método S256)."""
    resumo = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(resumo).rstrip(b"=").decode("ascii")


@dataclass(frozen=True)
class PedidoLogin:
    url: str
    state: str
    verifier: str


def iniciar_login(config: ConfigSpotify) -> PedidoLogin:
    """Cria a URL de autorização. Guarde `state` e `verifier` até o retorno."""
    verifier = gerar_code_verifier()
    state = secrets.token_urlsafe(16)
    parametros = {
        "client_id": config.client_id,
        "response_type": "code",
        "redirect_uri": config.redirect_uri,
        "code_challenge_method": "S256",
        "code_challenge": gerar_code_challenge(verifier),
        "scope": " ".join(ESCOPOS),
        "state": state,
    }
    return PedidoLogin(url=f"{URL_AUTORIZACAO}?{urlencode(parametros)}", state=state, verifier=verifier)


# ---------------------------------------------------------------------------
# Tokens
# ---------------------------------------------------------------------------


def _pedir_token(dados: dict, sessao: requests.Session | None = None) -> dict:
    http = sessao or requests
    resposta = http.post(
        URL_TOKEN,
        data=dados,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=TIMEOUT_S,
    )
    if resposta.status_code != 200:
        try:
            detalhe = resposta.json().get("error_description") or resposta.json().get("error")
        except ValueError:
            detalhe = resposta.text[:200]
        raise ErroLoginSpotify(f"O Spotify recusou o pedido de token ({resposta.status_code}): {detalhe}")
    token = resposta.json()
    token["expires_at"] = int(time.time()) + int(token.get("expires_in", 3600))
    return token


def trocar_codigo(config: ConfigSpotify, code: str, verifier: str, sessao=None) -> dict:
    """Troca o `code` recebido no retorno por um token de acesso."""
    return _pedir_token(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": config.redirect_uri,
            "client_id": config.client_id,
            "code_verifier": verifier,
        },
        sessao,
    )


def renovar_token(config: ConfigSpotify, token: dict, sessao=None) -> dict:
    """Usa o refresh token para obter um novo token de acesso."""
    if not token.get("refresh_token"):
        raise ErroLoginSpotify("Token sem refresh token; faça login de novo.")
    novo = _pedir_token(
        {
            "grant_type": "refresh_token",
            "refresh_token": token["refresh_token"],
            "client_id": config.client_id,
        },
        sessao,
    )
    # O Spotify pode não devolver um refresh token novo; nesse caso, mantém o antigo.
    novo.setdefault("refresh_token", token["refresh_token"])
    return novo


def expirou(token: dict, agora: float | None = None) -> bool:
    agora = time.time() if agora is None else agora
    return agora >= token.get("expires_at", 0) - MARGEM_EXPIRACAO_S


# ---------------------------------------------------------------------------
# Armazenamento local (fora do repositório)
# ---------------------------------------------------------------------------


def pasta_local() -> Path:
    return Path(os.environ.get("MEU_WRAPPED_DIR") or Path.home() / ".meu-wrapped")


def caminho_token() -> Path:
    return pasta_local() / "token_spotify.json"


def salvar_token(token: dict) -> None:
    caminho = caminho_token()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    # Cria o arquivo já com permissão só para o dono (em sistemas que suportam).
    fd = os.open(caminho, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
        json.dump(token, arquivo)


def carregar_token() -> dict | None:
    caminho = caminho_token()
    if not caminho.is_file():
        return None
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def apagar_token() -> None:
    caminho_token().unlink(missing_ok=True)


def token_valido(config: ConfigSpotify, sessao=None) -> dict | None:
    """Devolve o token salvo, renovando-o se expirou. None se não há login."""
    token = carregar_token()
    if token is None:
        return None
    if expirou(token):
        try:
            token = renovar_token(config, token, sessao)
        except ErroLoginSpotify:
            apagar_token()
            return None
        salvar_token(token)
    return token
