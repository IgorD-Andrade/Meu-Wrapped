"""Gera um Histórico de Streaming Estendido falso, no formato do export do Spotify.

Os arquivos gerados (``Streaming_History_Audio_<anos>_<n>.json``) têm os mesmos
campos do export real, inclusive os sensíveis (``ip_addr``, ``username``,
``user_agent_decrypted``, ``conn_country``), com valores inventados. Assim o
carregamento pode ser testado de ponta a ponta, inclusive a remoção desses campos.

Tudo é fictício: artistas, músicas, álbuns e URIs são inventados, e os IPs vêm
da faixa reservada para documentação (203.0.113.0/24).

Usa só a biblioteca padrão. Com a mesma semente, gera sempre os mesmos arquivos.

Uso:
    python scripts/gerar_dados_exemplo.py
    python scripts/gerar_dados_exemplo.py --saida data --inicio 2019 --fim 2025 --semente 7
"""

from __future__ import annotations

import argparse
import json
import random
import string
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path

try:
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

    FUSO_LOCAL: tzinfo = ZoneInfo("America/Sao_Paulo")
except (ImportError, ZoneInfoNotFoundError):  # ex.: Windows sem o pacote tzdata
    # O Brasil não tem horário de verão desde 2019; UTC-3 fixo basta para dados falsos.
    FUSO_LOCAL = timezone(timedelta(hours=-3))

PASTA_PADRAO = Path(__file__).resolve().parent.parent / "data_exemplo"
REGISTROS_POR_ARQUIVO = 10_000  # o export real também divide o histórico em vários arquivos

# ---------------------------------------------------------------------------
# Vocabulário para inventar nomes
# ---------------------------------------------------------------------------

PRENOMES = [
    "Marina", "Caio", "Luana", "Téo", "Bia", "Rafa", "Iara", "Davi", "Nina",
    "Otávio", "Lia", "Benício", "Clara", "Joca", "Maré", "Vicente",
]
SOBRENOMES = [
    "Céu", "Ventania", "Prado", "Aurora", "Saraiva", "Mar", "Lune", "Brasa",
    "Coral", "Neblina", "Serra", "Tempestade", "Garoa", "Vidal",
]
SUBSTANTIVOS = [  # com o artigo certo para cada um
    "Os Lobos", "Os Faróis", "Os Cometas", "As Gaivotas", "Os Satélites",
    "Os Tamanduás", "Os Vagalumes", "As Marés", "Os Ciclones", "As Bicicletas",
    "As Sereias", "As Antenas",
]
COMPLEMENTOS = [
    "de Vidro", "do Cerrado", "de Neon", "do Asfalto", "de Papel",
    "da Madrugada", "do Sul", "sem Nome", "de Marte", "da Garoa",
]
PALAVRAS = [
    "Noite", "Verão", "Cidade", "Saudade", "Luz", "Domingo", "Estrada",
    "Janela", "Chuva", "Rádio", "Fogo", "Espelho", "Avenida", "Lua", "Calor",
    "Silêncio", "Ponte", "Varanda", "Neon", "Horizonte", "Trem", "Abril",
    "Vento", "Sal", "Céu", "Batida", "Coração", "Esquina",
]
CONECTORES = ["de", "sem", "na", "do", "pra", "e", "sobre a", "depois da"]

# Plataformas no formato do export (mistura do formato antigo e do novo)
PLATAFORMAS = [
    ("android", 0.40),
    ("ios", 0.10),
    ("windows", 0.22),
    ("osx", 0.05),
    ("web_player", 0.08),
    ("Android OS 13 API 33 (samsung, SM-A536E)", 0.10),
    ("Partner sonos_speaker Sonos One", 0.03),
    ("Partner google cast_tv;Chromecast", 0.02),
]
USER_AGENTS = {
    "android": "Spotify/8.8.96 Android/33 (SM-A536E)",
    "ios": "Spotify/8.8.94 iOS/17.1 (iPhone14,5)",
    "windows": "Spotify/1.2.25 Win32/Windows 10 (10.0.19045; x64)",
    "osx": "Spotify/1.2.25 OSX/0 (MacBookAir10,1)",
    "web_player": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0",
}

# Peso de cada hora do dia (0 a 23): pouco de madrugada, picos no trajeto e à noite
PESO_HORA = [
    0.6, 0.35, 0.2, 0.1, 0.08, 0.15, 0.6, 1.4, 2.0, 1.6, 1.3, 1.2,
    1.4, 1.5, 1.4, 1.3, 1.4, 1.9, 2.2, 2.0, 1.9, 1.8, 1.5, 1.0,
]

PODCASTS = [
    ("Papo de Vinil", ["Episódio {n}: discos que mudaram tudo", "Ep. {n} – bastidores do estúdio"]),
    ("Café com Código", ["#{n} Python no dia a dia", "#{n} Dados sem medo"]),
]


# ---------------------------------------------------------------------------
# Catálogo fictício
# ---------------------------------------------------------------------------

@dataclass
class Faixa:
    nome: str
    album: str
    artista: str
    uri: str
    duracao_ms: int


@dataclass
class Artista:
    nome: str
    popularidade: float
    inicio: date  # período em que o "usuário" ouve esse artista (as "eras")
    fim: date
    pico: date
    taxa_skip: float
    faixas: list[Faixa] = field(default_factory=list)

    def peso_em(self, dia: date) -> float:
        """Popularidade no dia: zero fora do período, máxima perto do pico."""
        if not (self.inicio <= dia <= self.fim):
            return 0.0
        meia_vida = max((self.fim - self.inicio).days / 2, 30)
        distancia = abs((dia - self.pico).days) / meia_vida
        return self.popularidade * max(0.15, 1.0 - 0.85 * distancia)


def _uri(rng: random.Random, tipo: str) -> str:
    alfabeto = string.ascii_letters + string.digits
    return f"spotify:{tipo}:" + "".join(rng.choice(alfabeto) for _ in range(22))


def _nome_artista(rng: random.Random, usados: set[str]) -> str:
    while True:
        if rng.random() < 0.5:
            nome = f"{rng.choice(PRENOMES)} {rng.choice(SOBRENOMES)}"
        else:
            nome = f"{rng.choice(SUBSTANTIVOS)} {rng.choice(COMPLEMENTOS)}"
        if nome not in usados:
            usados.add(nome)
            return nome


def _titulo(rng: random.Random) -> str:
    sorteio = rng.random()
    if sorteio < 0.4:
        return rng.choice(PALAVRAS)
    if sorteio < 0.8:
        return f"{rng.choice(PALAVRAS)} {rng.choice(CONECTORES)} {rng.choice(PALAVRAS)}"
    return f"{rng.choice(PALAVRAS)} ({rng.choice(['Ao Vivo', 'Acústico', 'Remix', 'Demo'])})"


def criar_catalogo(rng: random.Random, inicio: date, fim: date, n_artistas: int = 60) -> list[Artista]:
    usados: set[str] = set()
    total_dias = (fim - inicio).days
    artistas = []
    for posicao in range(n_artistas):
        # Lei de Zipf: poucos artistas concentram a maior parte das reproduções
        popularidade = 1.0 / (posicao + 1) ** 0.9
        if rng.random() < 0.25:  # favoritos de sempre, ouvidos o período todo
            a_inicio, a_fim = inicio, fim
        else:
            a_inicio = inicio + timedelta(days=rng.randint(0, int(total_dias * 0.8)))
            duracao = rng.randint(120, max(121, total_dias))
            a_fim = min(fim, a_inicio + timedelta(days=duracao))
        pico = a_inicio + timedelta(days=rng.randint(0, max(0, (a_fim - a_inicio).days)))
        artista = Artista(
            nome=_nome_artista(rng, usados),
            popularidade=popularidade,
            inicio=a_inicio,
            fim=a_fim,
            pico=pico,
            taxa_skip=rng.uniform(0.03, 0.35),
        )
        for _ in range(rng.randint(1, 4)):
            album = _titulo(rng)
            for _ in range(rng.randint(4, 12)):
                artista.faixas.append(
                    Faixa(
                        nome=_titulo(rng),
                        album=album,
                        artista=artista.nome,
                        uri=_uri(rng, "track"),
                        duracao_ms=rng.randint(140_000, 330_000),
                    )
                )
        artistas.append(artista)
    return artistas


# ---------------------------------------------------------------------------
# Geração das reproduções
# ---------------------------------------------------------------------------

def _escolher(rng: random.Random, opcoes_pesos: list[tuple[str, float]]) -> str:
    opcoes, pesos = zip(*opcoes_pesos)
    return rng.choices(opcoes, weights=pesos)[0]


def _registro_base(rng: random.Random, fim_utc: datetime, ms_played: int, plataforma: str,
                   ip: str, inicio_utc: datetime) -> dict:
    """Todos os campos do export, na mesma ordem; os específicos vêm depois."""
    offline = rng.random() < 0.04
    return {
        "ts": fim_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "username": "usuario_exemplo",
        "platform": plataforma,
        "ms_played": ms_played,
        "conn_country": "BR",
        "ip_addr": ip,
        "user_agent_decrypted": USER_AGENTS.get(plataforma, "unknown"),
        "master_metadata_track_name": None,
        "master_metadata_album_artist_name": None,
        "master_metadata_album_album_name": None,
        "spotify_track_uri": None,
        "episode_name": None,
        "episode_show_name": None,
        "spotify_episode_uri": None,
        "audiobook_title": None,
        "audiobook_uri": None,
        "audiobook_chapter_uri": None,
        "audiobook_chapter_title": None,
        "reason_start": None,
        "reason_end": None,
        "shuffle": False,
        "skipped": False,
        "offline": offline,
        "offline_timestamp": int(inicio_utc.timestamp()) if offline else None,
        "incognito_mode": rng.random() < 0.01,
    }


def gerar_reproducoes(inicio: date, fim: date, semente: int = 42,
                      media_por_dia: float = 10.0) -> list[dict]:
    """Gera a lista de reproduções entre ``inicio`` e ``fim`` (inclusive), ordenada por ``ts``."""
    rng = random.Random(semente)
    artistas = criar_catalogo(rng, inicio, fim)
    episodios = [
        (show, modelo.format(n=n), _uri(rng, "episode"))
        for show, modelos in PODCASTS
        for n in range(1, 41)
        for modelo in [rng.choice(modelos)]
    ]
    ips = [f"203.0.113.{rng.randint(1, 254)}" for _ in range(6)]

    registros: list[dict] = []
    dia = inicio
    while dia <= fim:
        fim_de_semana = dia.weekday() >= 5
        # O volume diário oscila: dias sem música, dias normais e maratonas
        alvo = rng.gammavariate(2.0, media_por_dia / 2.0) * (1.2 if fim_de_semana else 1.0)
        if rng.random() < 0.06:
            alvo = 0
        pesos_dia = [a.peso_em(dia) for a in artistas]
        if alvo > 0 and sum(pesos_dia) > 0:
            gerados = 0
            while gerados < alvo:
                gerados += _gerar_sessao(rng, dia, artistas, pesos_dia, episodios, ips, registros,
                                         limite=max(1, round(alvo - gerados)))
        dia += timedelta(days=1)

    registros.sort(key=lambda r: r["ts"])
    return registros


def _gerar_sessao(rng: random.Random, dia: date, artistas: list[Artista], pesos_dia: list[float],
                  episodios: list[tuple[str, str, str]], ips: list[str], registros: list[dict],
                  limite: int) -> int:
    """Gera uma sessão de escuta contínua (até ``limite`` faixas) e devolve quantas reproduções criou."""
    hora = rng.choices(range(24), weights=PESO_HORA)[0]
    momento = datetime(dia.year, dia.month, dia.day, hora, rng.randint(0, 59),
                       rng.randint(0, 59), tzinfo=FUSO_LOCAL)
    plataforma = _escolher(rng, PLATAFORMAS)
    ip = rng.choice(ips)

    # Algumas sessões são de podcast (sem os campos de música, como no export real)
    if rng.random() < 0.05:
        show, episodio, uri = rng.choice(episodios)
        ms = rng.randint(5 * 60_000, 55 * 60_000)
        inicio_utc = momento.astimezone(timezone.utc)
        registro = _registro_base(rng, inicio_utc + timedelta(milliseconds=ms), ms,
                                  plataforma, ip, inicio_utc)
        registro.update(episode_name=episodio, episode_show_name=show, spotify_episode_uri=uri,
                        reason_start="clickrow", reason_end=rng.choice(["endplay", "trackdone", "logout"]))
        registros.append(registro)
        return 1

    shuffle = rng.random() < 0.45
    # Sessões focadas num artista (álbum inteiro) ou mistas
    foco = rng.choices(artistas, weights=pesos_dia)[0] if rng.random() < 0.35 else None
    tamanho = min(limite, max(1, int(rng.expovariate(1 / 12))))
    reason_start = rng.choice(["clickrow", "playbtn", "appload", "remote"])

    criadas = 0
    for _ in range(tamanho):
        criadas += 1
        artista = foco or rng.choices(artistas, weights=pesos_dia)[0]
        faixa = rng.choice(artista.faixas)
        pulou = rng.random() < artista.taxa_skip * (1.3 if shuffle else 1.0)
        if pulou:
            # A maioria dos skips acontece nos primeiros segundos
            ms = rng.randint(500, 29_000) if rng.random() < 0.7 else rng.randint(30_000, faixa.duracao_ms - 1)
            reason_end = rng.choice(["fwdbtn", "fwdbtn", "fwdbtn", "backbtn", "clickrow"])
        elif rng.random() < 0.03:
            ms = rng.randint(1_000, faixa.duracao_ms)
            reason_end = rng.choice(["endplay", "logout", "unexpected-exit", "unexpected-exit-while-paused"])
        else:
            ms = faixa.duracao_ms
            reason_end = "trackdone"

        inicio_utc = momento.astimezone(timezone.utc)
        registro = _registro_base(rng, inicio_utc + timedelta(milliseconds=ms), ms,
                                  plataforma, ip, inicio_utc)
        registro.update(
            master_metadata_track_name=faixa.nome,
            master_metadata_album_artist_name=faixa.artista,
            master_metadata_album_album_name=faixa.album,
            spotify_track_uri=faixa.uri,
            reason_start=reason_start,
            reason_end=reason_end,
            shuffle=shuffle,
            skipped=pulou,
        )
        registros.append(registro)

        momento += timedelta(milliseconds=ms + rng.randint(0, 3_000))
        reason_start = {"fwdbtn": "fwdbtn", "backbtn": "backbtn", "clickrow": "clickrow"}.get(
            reason_end, "trackdone")
        if reason_end in {"endplay", "logout", "unexpected-exit", "unexpected-exit-while-paused"}:
            break
    return criadas


# ---------------------------------------------------------------------------
# Gravação
# ---------------------------------------------------------------------------

def salvar(registros: list[dict], pasta: Path, por_arquivo: int = REGISTROS_POR_ARQUIVO) -> list[Path]:
    """Divide os registros em vários JSONs, com nomes no padrão do export real."""
    pasta.mkdir(parents=True, exist_ok=True)
    for antigo in pasta.glob("Streaming_History_Audio_*.json"):
        antigo.unlink()  # evita misturar com uma geração anterior

    caminhos = []
    for numero, posicao in enumerate(range(0, len(registros), por_arquivo)):
        lote = registros[posicao:posicao + por_arquivo]
        ano_ini, ano_fim = lote[0]["ts"][:4], lote[-1]["ts"][:4]
        anos = ano_ini if ano_ini == ano_fim else f"{ano_ini}-{ano_fim}"
        caminho = pasta / f"Streaming_History_Audio_{anos}_{numero}.json"
        with caminho.open("w", encoding="utf-8") as arquivo:
            json.dump(lote, arquivo, ensure_ascii=False)
        caminhos.append(caminho)
    return caminhos


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--saida", type=Path, default=PASTA_PADRAO,
                        help="pasta de destino (padrão: data_exemplo/)")
    parser.add_argument("--inicio", type=int, default=2022, help="primeiro ano (padrão: 2022)")
    parser.add_argument("--fim", type=int, default=2025, help="último ano (padrão: 2025)")
    parser.add_argument("--semente", type=int, default=42, help="semente aleatória (padrão: 42)")
    parser.add_argument("--media-por-dia", type=float, default=10.0,
                        help="média aproximada de reproduções por dia (padrão: 10)")
    args = parser.parse_args(argv)
    if args.fim < args.inicio:
        parser.error("--fim deve ser maior ou igual a --inicio")

    registros = gerar_reproducoes(date(args.inicio, 1, 1), date(args.fim, 12, 31),
                                  semente=args.semente, media_por_dia=args.media_por_dia)
    caminhos = salvar(registros, args.saida)
    print(f"{len(registros)} reproduções geradas em {len(caminhos)} arquivo(s) em {args.saida}")


if __name__ == "__main__":
    main()
