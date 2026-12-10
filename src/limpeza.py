"""Limpeza e normalização do histórico (fuso horário, filtros)."""

import pandas as pd

FUSO_PADRAO = "America/Sao_Paulo"
MINIMO_MS_VALIDO = 30_000  # 30 segundos


def converter_fuso(df: pd.DataFrame, coluna: str = "ts", fuso: str = FUSO_PADRAO) -> pd.DataFrame:
    """Converte a coluna de data/hora (em UTC no export) para o fuso informado.

    Devolve uma cópia; o DataFrame original não é alterado.
    """
    resultado = df.copy()
    resultado[coluna] = pd.to_datetime(resultado[coluna], utc=True).dt.tz_convert(fuso)
    return resultado


def filtrar_reproducoes_validas(df: pd.DataFrame, minimo_ms: int = MINIMO_MS_VALIDO) -> pd.DataFrame:
    """Mantém só as reproduções com pelo menos `minimo_ms` milissegundos tocados."""
    return df[df["ms_played"] >= minimo_ms].reset_index(drop=True)
