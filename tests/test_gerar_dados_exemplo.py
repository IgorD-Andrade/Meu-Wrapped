"""Testes do gerador de dados falsos (scripts/gerar_dados_exemplo.py)."""

import importlib.util
import ipaddress
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

import pytest

CAMINHO_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "gerar_dados_exemplo.py"
_spec = importlib.util.spec_from_file_location("gerar_dados_exemplo", CAMINHO_SCRIPT)
gerador = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gerador  # necessário para as dataclasses do script
_spec.loader.exec_module(gerador)

CAMPOS_EXPORT = {
    "ts", "username", "platform", "ms_played", "conn_country", "ip_addr",
    "user_agent_decrypted", "master_metadata_track_name",
    "master_metadata_album_artist_name", "master_metadata_album_album_name",
    "spotify_track_uri", "episode_name", "episode_show_name", "spotify_episode_uri",
    "audiobook_title", "audiobook_uri", "audiobook_chapter_uri", "audiobook_chapter_title",
    "reason_start", "reason_end", "shuffle", "skipped", "offline", "offline_timestamp",
    "incognito_mode",
}


@pytest.fixture(scope="module")
def registros():
    return gerador.gerar_reproducoes(date(2023, 1, 1), date(2024, 6, 30), semente=1, media_por_dia=6)


def test_mesma_semente_gera_os_mesmos_dados():
    a = gerador.gerar_reproducoes(date(2024, 1, 1), date(2024, 1, 31), semente=7)
    b = gerador.gerar_reproducoes(date(2024, 1, 1), date(2024, 1, 31), semente=7)
    c = gerador.gerar_reproducoes(date(2024, 1, 1), date(2024, 1, 31), semente=8)
    assert a == b
    assert a != c


def test_todos_os_registros_tem_os_campos_do_export(registros):
    assert registros
    for registro in registros:
        assert set(registro) == CAMPOS_EXPORT


def test_ts_em_utc_ordenado_e_dentro_do_periodo(registros):
    for registro in registros:
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", registro["ts"])
    datas = [registro["ts"] for registro in registros]
    assert datas == sorted(datas)
    # Uma sessão na noite de 30/06 em São Paulo pode terminar em 01/07 no UTC
    assert datas[0] >= "2023-01-01T03:00:00Z"
    assert datas[-1] < "2024-07-02T00:00:00Z"
    anos = {datetime.fromisoformat(d.replace("Z", "+00:00")).year for d in datas}
    assert anos == {2023, 2024}


def test_tem_variedade_para_as_metricas(registros):
    musicas = [r for r in registros if r["master_metadata_track_name"]]
    assert len({r["master_metadata_album_artist_name"] for r in musicas}) > 10
    assert any(r["ms_played"] < 30_000 for r in musicas)  # reproduções curtas a ignorar
    assert any(r["skipped"] for r in musicas)
    assert any(r["shuffle"] for r in musicas) and not all(r["shuffle"] for r in musicas)
    assert len({r["platform"] for r in registros}) > 3
    for r in musicas:
        assert r["spotify_track_uri"].startswith("spotify:track:")
        assert r["ms_played"] > 0


def test_podcasts_nao_tem_campos_de_musica(registros):
    podcasts = [r for r in registros if r["episode_name"]]
    assert podcasts
    for r in podcasts:
        assert r["master_metadata_track_name"] is None
        assert r["spotify_track_uri"] is None
        assert r["spotify_episode_uri"].startswith("spotify:episode:")


def test_ips_sao_da_faixa_de_documentacao(registros):
    faixa = ipaddress.ip_network("203.0.113.0/24")
    assert all(ipaddress.ip_address(r["ip_addr"]) in faixa for r in registros)


def test_salvar_divide_em_arquivos_com_nome_do_export(tmp_path, registros):
    (tmp_path / "Streaming_History_Audio_antigo_9.json").write_text("[]")
    caminhos = gerador.salvar(registros, tmp_path, por_arquivo=1_000)

    assert len(caminhos) == -(-len(registros) // 1_000)
    assert sorted(tmp_path.iterdir()) == sorted(caminhos)  # o arquivo antigo foi apagado
    for caminho in caminhos:
        assert re.fullmatch(r"Streaming_History_Audio_\d{4}(-\d{4})?_\d+\.json", caminho.name)
    relidos = [r for c in caminhos for r in json.loads(c.read_text(encoding="utf-8"))]
    assert relidos == registros


def test_main_grava_na_pasta_indicada(tmp_path, capsys):
    gerador.main(["--saida", str(tmp_path), "--inicio", "2024", "--fim", "2024",
                  "--media-por-dia", "3"])
    arquivos = list(tmp_path.glob("Streaming_History_Audio_*.json"))
    assert arquivos
    assert "reproduções geradas" in capsys.readouterr().out
