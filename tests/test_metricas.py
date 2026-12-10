"""Testes das métricas básicas, com um DataFrame pequeno montado à mão."""

import pandas as pd
import pytest

from src import metricas as m


@pytest.fixture
def df():
    linhas = [
        # ts (São Paulo), ms, música, artista, álbum
        ("2024-03-01 10:00", 3_600_000, "M1", "A", "Al1"),
        ("2024-03-02 10:00", 1_800_000, "M1", "A", "Al1"),
        ("2024-05-01 10:00", 3_600_000, "M2", "B", "Al2"),
        ("2023-01-01 10:00", 7_200_000, "M3", "C", "Al3"),
        ("2024-06-01 10:00", 900_000, None, None, None),  # podcast
    ]
    return pd.DataFrame({
        "ts": pd.to_datetime([l[0] for l in linhas]).tz_localize("America/Sao_Paulo"),
        "ms_played": [l[1] for l in linhas],
        m.COL_MUSICA: [l[2] for l in linhas],
        m.COL_ARTISTA: [l[3] for l in linhas],
        m.COL_ALBUM: [l[4] for l in linhas],
    })


def test_anos_disponiveis_do_mais_recente(df):
    assert m.anos_disponiveis(df) == [2024, 2023]


def test_filtrar_ano_e_todo_periodo(df):
    assert len(m.filtrar_ano(df, 2023)) == 1
    assert len(m.filtrar_ano(df, None)) == len(df)


def test_tempo_total_inclui_tudo(df):
    assert m.tempo_total_horas(df) == pytest.approx(4.75)


def test_top_artistas_por_horas_ignora_podcast(df):
    top = m.top_artistas(df)
    assert list(top["artista"]) == ["C", "A", "B"]
    assert top.loc[1, "reproducoes"] == 2
    assert top.loc[1, "horas"] == pytest.approx(1.5)


def test_top_musicas_e_albuns_respeitam_n(df):
    assert list(m.top_musicas(m.filtrar_ano(df, 2024), n=1)["musica"]) == ["M1"]
    assert list(m.top_albuns(df, n=2)["album"]) == ["Al3", "Al1"]


def test_metricas_nao_alteram_entrada(df):
    copia = df.copy()
    m.top_artistas(df)
    pd.testing.assert_frame_equal(df, copia)
