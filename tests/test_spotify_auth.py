"""Testes do login PKCE, sem acessar a internet."""

import base64
import hashlib
import os
import stat
from urllib.parse import parse_qs, urlparse

import pytest

from src import spotify_auth as auth


class RespostaFalsa:
    def __init__(self, status: int, corpo: dict):
        self.status_code = status
        self._corpo = corpo
        self.text = str(corpo)

    def json(self):
        return self._corpo


class SessaoFalsa:
    """Registra os POSTs e devolve respostas pré-definidas."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos = []

    def post(self, url, data=None, headers=None, timeout=None):
        self.pedidos.append({"url": url, "data": data})
        return self.respostas.pop(0)


@pytest.fixture
def config():
    return auth.ConfigSpotify(client_id="id_teste")


@pytest.fixture(autouse=True)
def pasta_temporaria(tmp_path, monkeypatch):
    monkeypatch.setenv("MEU_WRAPPED_DIR", str(tmp_path / "local"))
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_REDIRECT_URI", raising=False)
    return tmp_path


def test_code_challenge_segue_s256():
    verifier = "a" * 64
    esperado = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    assert auth.gerar_code_challenge(verifier) == esperado
    assert "=" not in esperado


def test_verifier_tem_tamanho_permitido():
    verifier = auth.gerar_code_verifier()
    assert 43 <= len(verifier) <= 128


def test_url_de_login_tem_pkce_escopos_e_redirect(config):
    pedido = auth.iniciar_login(config)
    url = urlparse(pedido.url)
    q = {k: v[0] for k, v in parse_qs(url.query).items()}
    assert url.netloc == "accounts.spotify.com"
    assert q["client_id"] == "id_teste"
    assert q["response_type"] == "code"
    assert q["code_challenge_method"] == "S256"
    assert q["code_challenge"] == auth.gerar_code_challenge(pedido.verifier)
    assert q["redirect_uri"] == "http://127.0.0.1:8501/callback"
    assert q["state"] == pedido.state
    assert set(q["scope"].split()) == {"user-top-read", "user-read-recently-played"}
    # O verifier nunca vai na URL.
    assert pedido.verifier not in pedido.url


def test_config_vem_do_ambiente_ou_dotenv(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    assert auth.carregar_config(env) is None
    env.write_text('# comentário\nSPOTIFY_CLIENT_ID="do_arquivo"\n', encoding="utf-8")
    assert auth.carregar_config(env).client_id == "do_arquivo"
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "do_ambiente")
    assert auth.carregar_config(env).client_id == "do_ambiente"


def test_trocar_codigo_envia_verifier_e_calcula_expiracao(config):
    sessao = SessaoFalsa(RespostaFalsa(200, {"access_token": "A", "refresh_token": "R", "expires_in": 3600}))
    token = auth.trocar_codigo(config, "codigo", "verificador", sessao)
    dados = sessao.pedidos[0]["data"]
    assert dados["grant_type"] == "authorization_code"
    assert dados["code_verifier"] == "verificador"
    assert "client_secret" not in dados
    assert token["access_token"] == "A"
    assert not auth.expirou(token)


def test_erro_do_spotify_vira_excecao_clara(config):
    sessao = SessaoFalsa(RespostaFalsa(400, {"error": "invalid_grant", "error_description": "Invalid code"}))
    with pytest.raises(auth.ErroLoginSpotify, match="Invalid code"):
        auth.trocar_codigo(config, "x", "y", sessao)


def test_token_salvo_fora_do_repo_e_so_para_o_dono(pasta_temporaria):
    auth.salvar_token({"access_token": "A", "expires_at": 0})
    caminho = auth.caminho_token()
    assert caminho.parent == pasta_temporaria / "local"
    assert auth.carregar_token()["access_token"] == "A"
    if os.name == "posix":
        assert stat.S_IMODE(caminho.stat().st_mode) == 0o600
    auth.apagar_token()
    assert auth.carregar_token() is None


def test_token_expirado_e_renovado_mantendo_refresh(config):
    auth.salvar_token({"access_token": "velho", "refresh_token": "R", "expires_at": 0})
    sessao = SessaoFalsa(RespostaFalsa(200, {"access_token": "novo", "expires_in": 3600}))
    token = auth.token_valido(config, sessao)
    assert token["access_token"] == "novo"
    assert token["refresh_token"] == "R"
    assert sessao.pedidos[0]["data"]["grant_type"] == "refresh_token"
    assert auth.carregar_token()["access_token"] == "novo"


def test_renovacao_recusada_desfaz_login(config):
    auth.salvar_token({"access_token": "velho", "refresh_token": "R", "expires_at": 0})
    sessao = SessaoFalsa(RespostaFalsa(400, {"error": "invalid_grant"}))
    assert auth.token_valido(config, sessao) is None
    assert auth.carregar_token() is None


def test_sem_login_devolve_none(config):
    assert auth.token_valido(config) is None
