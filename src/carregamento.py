"""Leitura e junção dos JSONs do Histórico de Streaming Estendido do Spotify.

Os campos sensíveis (IP, user agent, nome de usuário e país da conexão) são
descartados assim que cada arquivo é lido, antes de qualquer outro processamento.
"""

import json
from pathlib import Path

import pandas as pd

from src.limpeza import FUSO_PADRAO, converter_fuso, filtrar_reproducoes_validas

PADRAO_ARQUIVOS = "Streaming_History_Audio_*.json"

CAMPOS_SENSIVEIS = (
    "ip_addr",
    "ip_addr_decrypted",
    "user_agent_decrypted",
    "user_agent",
    "username",
    "conn_country",
)


def listar_arquivos(pasta: str | Path = "data") -> list[Path]:
    """Lista, em ordem alfabética, os arquivos de histórico de áudio da pasta."""
    return sorted(Path(pasta).glob(PADRAO_ARQUIVOS))


def ler_arquivo(caminho: str | Path) -> pd.DataFrame:
    """Lê um JSON do export e devolve um DataFrame já sem os campos sensíveis."""
    with open(caminho, encoding="utf-8") as arquivo:
        registros = json.load(arquivo)
    df = pd.DataFrame(registros)
    return df.drop(columns=[c for c in CAMPOS_SENSIVEIS if c in df.columns])


def carregar_historico(
    pasta: str | Path = "data",
    apenas_validas: bool = True,
    fuso: str = FUSO_PADRAO,
) -> pd.DataFrame:
    """Lê todos os JSONs da pasta e devolve um único DataFrame ordenado por `ts`.

    - Remove os campos sensíveis de cada arquivo logo na leitura.
    - Converte `ts` de UTC para o fuso informado (padrão: America/Sao_Paulo).
    - Com `apenas_validas=True` (padrão), descarta reproduções com menos de
      30 segundos. Use `apenas_validas=False` quando precisar das reproduções
      curtas, por exemplo para calcular skips.
    """
    arquivos = listar_arquivos(pasta)
    if not arquivos:
        raise FileNotFoundError(
            f"Nenhum arquivo '{PADRAO_ARQUIVOS}' encontrado em '{pasta}'. "
            "Copie os JSONs do export do Spotify para essa pasta "
            "ou gere dados de exemplo."
        )

    # Arquivos vazios são ignorados para não atrapalhar os tipos das colunas.
    partes = [df for df in map(ler_arquivo, arquivos) if not df.empty]
    if not partes:
        raise ValueError(f"Os arquivos de histórico em '{pasta}' estão vazios.")
    df = pd.concat(partes, ignore_index=True)

    df = converter_fuso(df, fuso=fuso)
    if apenas_validas:
        df = filtrar_reproducoes_validas(df)

    return df.sort_values("ts", kind="stable").reset_index(drop=True)
