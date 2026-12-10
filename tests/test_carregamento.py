"""Testes do carregamento do histórico, usando arquivos temporários."""

import json

import pandas as pd
import pytest

from src.carregamento import CAMPOS_SENSIVEIS, carregar_historico, ler_arquivo, listar_arquivos


def registro(ts: str, ms_played: int, faixa: str = "Faixa", artista: str = "Artista") -> dict:
    """Cria um registro no formato do Histórico de Streaming Estendido."""
    return {
        "ts": ts,
        "username": "usuario_teste",
        "platform": "android",
        "ms_played": ms_played,
        "conn_country": "BR",
        "ip_addr": "192.0.2.1",
        "user_agent_decrypted": "unknown",
        "master_metadata_track_name": faixa,
        "master_metadata_album_artist_name": artista,
        "master_metadata_album_album_name": "Álbum",
        "spotify_track_uri": "spotify:track:abc",
        "episode_name": None,
        "episode_show_name": None,
        "spotify_episode_uri": None,
        "reason_start": "trackdone",
        "reason_end": "trackdone",
        "shuffle": False,
        "skipped": False,
        "offline": False,
        "offline_timestamp": 0,
        "incognito_mode": False,
    }


def salvar(pasta, nome: str, registros: list[dict]) -> None:
    (pasta / nome).write_text(json.dumps(registros, ensure_ascii=False), encoding="utf-8")


@pytest.fixture
def pasta_dados(tmp_path):
    salvar(tmp_path, "Streaming_History_Audio_2023_0.json", [
        registro("2023-12-31T23:30:00Z", 200_000, "Antiga"),
        registro("2023-06-01T12:00:00Z", 10_000, "Curta"),
    ])
    salvar(tmp_path, "Streaming_History_Audio_2024_1.json", [
        registro("2024-01-15T03:00:00Z", 30_000, "Limite"),
        registro("2024-01-15T02:00:00Z", 29_999, "Quase"),
    ])
    # Arquivos que não são de áudio devem ser ignorados.
    salvar(tmp_path, "Streaming_History_Video_2024.json", [registro("2024-02-01T00:00:00Z", 999_999)])
    return tmp_path


def test_listar_arquivos_so_de_audio(pasta_dados):
    nomes = [a.name for a in listar_arquivos(pasta_dados)]
    assert nomes == ["Streaming_History_Audio_2023_0.json", "Streaming_History_Audio_2024_1.json"]


def test_ler_arquivo_remove_campos_sensiveis(pasta_dados):
    df = ler_arquivo(pasta_dados / "Streaming_History_Audio_2023_0.json")
    for campo in CAMPOS_SENSIVEIS:
        assert campo not in df.columns
    assert {"ts", "ms_played", "master_metadata_track_name", "platform"} <= set(df.columns)


def test_carregar_junta_arquivos_e_descarta_curtas(pasta_dados):
    df = carregar_historico(pasta_dados)
    # 30 s exatos contam como válida; 29.999 ms não.
    assert sorted(df["master_metadata_track_name"]) == ["Antiga", "Limite"]
    for campo in CAMPOS_SENSIVEIS:
        assert campo not in df.columns


def test_carregar_mantem_curtas_quando_pedido(pasta_dados):
    df = carregar_historico(pasta_dados, apenas_validas=False)
    assert len(df) == 4
    for campo in CAMPOS_SENSIVEIS:
        assert campo not in df.columns


def test_carregar_converte_para_sao_paulo(pasta_dados):
    df = carregar_historico(pasta_dados)
    assert str(df["ts"].dt.tz) == "America/Sao_Paulo"
    antiga = df.loc[df["master_metadata_track_name"] == "Antiga", "ts"].iloc[0]
    # 23:30 UTC de 31/12/2023 é 20:30 do mesmo dia em São Paulo (UTC-3).
    assert antiga == pd.Timestamp("2023-12-31 20:30", tz="America/Sao_Paulo")


def test_carregar_ordena_por_data(pasta_dados):
    df = carregar_historico(pasta_dados, apenas_validas=False)
    assert df["ts"].is_monotonic_increasing
    assert list(df.index) == list(range(len(df)))


def test_carregar_ignora_arquivo_vazio(pasta_dados):
    salvar(pasta_dados, "Streaming_History_Audio_2025_2.json", [])
    assert len(carregar_historico(pasta_dados)) == 2


def test_pasta_sem_arquivos_da_erro_claro(tmp_path):
    with pytest.raises(FileNotFoundError, match="Streaming_History_Audio"):
        carregar_historico(tmp_path)


# --- Arquivos enviados pelo app ---------------------------------------------

import io  # noqa: E402

from src.carregamento import carregar_arquivos_enviados  # noqa: E402


def enviado(nome: str, registros: list[dict]) -> io.BytesIO:
    """Imita o objeto que o st.file_uploader devolve (bytes com atributo `name`)."""
    arquivo = io.BytesIO(json.dumps(registros).encode("utf-8"))
    arquivo.name = nome
    return arquivo


def test_enviados_viram_historico_sem_campos_sensiveis():
    df = carregar_arquivos_enviados([
        enviado("Streaming_History_Audio_2024_1.json", [registro("2024-01-15T03:00:00Z", 60_000, "B")]),
        enviado("Streaming_History_Audio_2023_0.json", [
            registro("2023-12-31T23:30:00Z", 200_000, "A"),
            registro("2023-06-01T12:00:00Z", 10_000, "Curta"),
        ]),
    ])
    assert list(df["master_metadata_track_name"]) == ["A", "B"]
    assert str(df["ts"].dt.tz) == "America/Sao_Paulo"
    for campo in CAMPOS_SENSIVEIS:
        assert campo not in df.columns


def test_enviados_ignora_arquivos_que_nao_sao_de_audio():
    df = carregar_arquivos_enviados([
        enviado("Streaming_History_Audio_2024_1.json", [registro("2024-01-15T03:00:00Z", 60_000, "B")]),
        enviado("Streaming_History_Video_2024.json", [registro("2024-02-01T00:00:00Z", 999_999, "V")]),
    ])
    assert list(df["master_metadata_track_name"]) == ["B"]


def test_enviados_sem_audio_da_erro_claro():
    with pytest.raises(FileNotFoundError, match="Streaming_History_Audio"):
        carregar_arquivos_enviados([enviado("outro.json", [])])
