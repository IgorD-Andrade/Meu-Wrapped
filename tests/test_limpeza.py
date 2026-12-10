"""Testes das funções de limpeza."""

import pandas as pd

from src.limpeza import converter_fuso, filtrar_reproducoes_validas


def test_converter_fuso_nao_altera_original():
    df = pd.DataFrame({"ts": ["2024-07-01T15:00:00Z"]})
    convertido = converter_fuso(df)
    assert df["ts"].iloc[0] == "2024-07-01T15:00:00Z"
    assert convertido["ts"].iloc[0].hour == 12


def test_filtrar_reproducoes_validas_limite_de_30s():
    df = pd.DataFrame({"ms_played": [0, 29_999, 30_000, 180_000]})
    assert filtrar_reproducoes_validas(df)["ms_played"].tolist() == [30_000, 180_000]
