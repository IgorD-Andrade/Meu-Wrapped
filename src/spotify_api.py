"""Leitura dos dados da conta pela Spotify Web API.

Só usa endpoints disponíveis no modo de desenvolvimento (regras de fevereiro de 2026):
- `GET /me/top/{artists|tracks}`: top artistas e músicas;
- `GET /me/player/recently-played`: as últimas 50 reproduções.

Os campos `popularity` e `followers` foram removidos pelo Spotify e não são usados.
Cada função devolve um DataFrame pronto para exibir; nada é gravado em disco.
"""

from __future__ import annotations

import pandas as pd
import requests

from src.limpeza import FUSO_PADRAO

URL_API = "https://api.spotify.com/v1"
TIMEOUT_S = 15

# Períodos aceitos pelo endpoint de top itens.
PERIODOS = {
    "short_term": "Últimas 4 semanas",
    "medium_term": "Últimos 6 meses",
    "long_term": "Último ano",
}


class ErroApiSpotify(RuntimeError):
    """Resposta de erro da Web API."""

    def __init__(self, status: int, mensagem: str):
        super().__init__(f"Erro {status} da API do Spotify: {mensagem}")
        self.status = status


def _get(token: str, caminho: str, params: dict | None = None, sessao=None) -> dict:
    http = sessao or requests
    resposta = http.get(
        f"{URL_API}{caminho}",
        headers={"Authorization": f"Bearer {token}"},
        params=params,
        timeout=TIMEOUT_S,
    )
    if resposta.status_code != 200:
        try:
            mensagem = resposta.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            mensagem = resposta.text[:200]
        raise ErroApiSpotify(resposta.status_code, mensagem)
    return resposta.json()


def _maior_imagem(imagens: list[dict] | None) -> str | None:
    return imagens[0]["url"] if imagens else None


def _nomes_artistas(artistas: list[dict]) -> str:
    return ", ".join(a.get("name", "") for a in artistas)


def top_artistas(token: str, periodo: str = "medium_term", limite: int = 20, sessao=None) -> pd.DataFrame:
    """Top artistas do usuário no período (`short_term`, `medium_term` ou `long_term`)."""
    dados = _get(token, "/me/top/artists", {"time_range": periodo, "limit": limite}, sessao)
    return pd.DataFrame(
        [
            {
                "posicao": i,
                "artista": a.get("name"),
                "generos": ", ".join(a.get("genres") or []),
                "imagem": _maior_imagem(a.get("images")),
                "url": (a.get("external_urls") or {}).get("spotify"),
            }
            for i, a in enumerate(dados.get("items", []), start=1)
        ],
        columns=["posicao", "artista", "generos", "imagem", "url"],
    )


def top_musicas(token: str, periodo: str = "medium_term", limite: int = 20, sessao=None) -> pd.DataFrame:
    """Top músicas do usuário no período."""
    dados = _get(token, "/me/top/tracks", {"time_range": periodo, "limit": limite}, sessao)
    return pd.DataFrame(
        [
            {
                "posicao": i,
                "musica": t.get("name"),
                "artistas": _nomes_artistas(t.get("artists", [])),
                "album": (t.get("album") or {}).get("name"),
                "imagem": _maior_imagem((t.get("album") or {}).get("images")),
                "url": (t.get("external_urls") or {}).get("spotify"),
            }
            for i, t in enumerate(dados.get("items", []), start=1)
        ],
        columns=["posicao", "musica", "artistas", "album", "imagem", "url"],
    )


def tocadas_recentemente(token: str, fuso: str = FUSO_PADRAO, sessao=None) -> pd.DataFrame:
    """Últimas 50 reproduções (o máximo que a API devolve), com horário local."""
    dados = _get(token, "/me/player/recently-played", {"limit": 50}, sessao)
    df = pd.DataFrame(
        [
            {
                "tocada_em": item.get("played_at"),
                "musica": (item.get("track") or {}).get("name"),
                "artistas": _nomes_artistas((item.get("track") or {}).get("artists", [])),
                "album": ((item.get("track") or {}).get("album") or {}).get("name"),
                "duracao_ms": (item.get("track") or {}).get("duration_ms"),
            }
            for item in dados.get("items", [])
        ],
        columns=["tocada_em", "musica", "artistas", "album", "duracao_ms"],
    )
    df["tocada_em"] = pd.to_datetime(df["tocada_em"], utc=True, format="ISO8601").dt.tz_convert(fuso)
    return df


def nome_exibicao(token: str, sessao=None) -> str | None:
    """Nome de exibição do usuário logado (`GET /me`)."""
    return _get(token, "/me", sessao=sessao).get("display_name")
