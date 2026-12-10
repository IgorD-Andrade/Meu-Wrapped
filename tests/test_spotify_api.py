"""Testes do cliente da Web API, com respostas falsas (sem internet)."""

import pandas as pd
import pytest

from src import spotify_api as api


class RespostaFalsa:
    def __init__(self, status: int, corpo):
        self.status_code = status
        self._corpo = corpo
        self.text = str(corpo)

    def json(self):
        return self._corpo


class SessaoFalsa:
    def __init__(self, resposta):
        self.resposta = resposta
        self.pedidos = []

    def get(self, url, headers=None, params=None, timeout=None):
        self.pedidos.append({"url": url, "headers": headers, "params": params})
        return self.resposta


def faixa(nome: str, artistas=("Artista",)) -> dict:
    return {
        "name": nome,
        "artists": [{"name": a} for a in artistas],
        "album": {"name": "Álbum", "images": [{"url": "https://img/capa.jpg"}]},
        "duration_ms": 180_000,
        "external_urls": {"spotify": "https://open.spotify.com/track/x"},
    }


def test_top_artistas_monta_tabela_e_envia_token():
    sessao = SessaoFalsa(RespostaFalsa(200, {"items": [
        {"name": "A", "genres": ["mpb", "samba"], "images": [{"url": "https://img/a.jpg"}]},
        {"name": "B", "genres": [], "images": []},
    ]}))
    df = api.top_artistas("TOKEN", "short_term", 2, sessao=sessao)
    assert list(df["artista"]) == ["A", "B"]
    assert list(df["posicao"]) == [1, 2]
    assert df.loc[0, "generos"] == "mpb, samba"
    assert pd.isna(df.loc[1, "imagem"])
    pedido = sessao.pedidos[0]
    assert pedido["url"].endswith("/me/top/artists")
    assert pedido["headers"]["Authorization"] == "Bearer TOKEN"
    assert pedido["params"] == {"time_range": "short_term", "limit": 2}


def test_top_musicas_junta_varios_artistas():
    sessao = SessaoFalsa(RespostaFalsa(200, {"items": [faixa("M", ("X", "Y"))]}))
    df = api.top_musicas("T", sessao=sessao)
    assert df.loc[0, "musica"] == "M"
    assert df.loc[0, "artistas"] == "X, Y"
    assert df.loc[0, "album"] == "Álbum"


def test_recentes_converte_para_sao_paulo():
    sessao = SessaoFalsa(RespostaFalsa(200, {"items": [
        {"played_at": "2026-12-10T13:00:00.123Z", "track": faixa("M")},
        {"played_at": "2026-12-10T12:00:00Z", "track": faixa("N")},
    ]}))
    df = api.tocadas_recentemente("T", sessao=sessao)
    assert sessao.pedidos[0]["params"] == {"limit": 50}
    assert df.loc[1, "tocada_em"] == pd.Timestamp("2026-12-10 09:00", tz="America/Sao_Paulo")


def test_lista_vazia_devolve_tabela_vazia_com_colunas():
    df = api.top_artistas("T", sessao=SessaoFalsa(RespostaFalsa(200, {"items": []})))
    assert df.empty
    assert "artista" in df.columns


def test_erro_da_api_vira_excecao_com_status():
    sessao = SessaoFalsa(RespostaFalsa(403, {"error": {"status": 403, "message": "User not registered"}}))
    with pytest.raises(api.ErroApiSpotify, match="User not registered") as erro:
        api.top_musicas("T", sessao=sessao)
    assert erro.value.status == 403
