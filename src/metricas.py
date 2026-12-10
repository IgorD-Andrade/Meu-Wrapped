"""Funções puras que calculam as estatísticas a partir do DataFrame.

Todas recebem o histórico já carregado (ver `src.carregamento`) e não alteram a entrada.
"""

from __future__ import annotations

import pandas as pd

COL_MUSICA = "master_metadata_track_name"
COL_ARTISTA = "master_metadata_album_artist_name"
COL_ALBUM = "master_metadata_album_album_name"


def apenas_musicas(df: pd.DataFrame) -> pd.DataFrame:
    """Remove registros sem nome de faixa (podcasts e entradas vazias)."""
    if COL_MUSICA not in df.columns:
        return df.iloc[0:0]
    return df[df[COL_MUSICA].notna()]


def anos_disponiveis(df: pd.DataFrame) -> list[int]:
    """Anos presentes no histórico, do mais recente para o mais antigo."""
    return sorted(df["ts"].dt.year.unique().tolist(), reverse=True)


def filtrar_ano(df: pd.DataFrame, ano: int | None) -> pd.DataFrame:
    """Filtra um ano; `None` significa todo o período."""
    if ano is None:
        return df
    return df[df["ts"].dt.year == ano]


def tempo_total_horas(df: pd.DataFrame) -> float:
    """Total de horas ouvidas (soma de `ms_played`)."""
    return float(df["ms_played"].sum()) / 3_600_000


def _top(df: pd.DataFrame, colunas: list[str], n: int) -> pd.DataFrame:
    musicas = apenas_musicas(df)
    agrupado = (
        musicas.groupby(colunas, dropna=False)
        .agg(reproducoes=("ms_played", "size"), ms=("ms_played", "sum"))
        .reset_index()
    )
    agrupado["horas"] = agrupado.pop("ms") / 3_600_000
    agrupado = agrupado.sort_values(["horas", "reproducoes"], ascending=False, kind="stable")
    return agrupado.head(n).reset_index(drop=True)


def top_artistas(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Artistas com mais tempo ouvido: colunas artista, reproducoes, horas."""
    return _top(df, [COL_ARTISTA], n).rename(columns={COL_ARTISTA: "artista"})


def top_musicas(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Músicas com mais tempo ouvido: colunas musica, artista, reproducoes, horas."""
    return _top(df, [COL_MUSICA, COL_ARTISTA], n).rename(
        columns={COL_MUSICA: "musica", COL_ARTISTA: "artista"}
    )


def top_albuns(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """Álbuns com mais tempo ouvido: colunas album, artista, reproducoes, horas."""
    return _top(df, [COL_ALBUM, COL_ARTISTA], n).rename(
        columns={COL_ALBUM: "album", COL_ARTISTA: "artista"}
    )
