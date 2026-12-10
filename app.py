"""Interface Streamlit do Meu Wrapped.

Rode com `streamlit run app.py` e abra http://127.0.0.1:8501 no computador.
No celular, na mesma rede Wi-Fi, abra o endereço "Network URL" que o Streamlit mostra.

Duas fontes de dados, ambas só no seu aparelho:
- **Minha conta**: login no Spotify (top artistas/músicas e últimas 50 reproduções).
- **Wrapped completo**: o Histórico de Streaming Estendido, enviado pelo próprio app.
"""

from __future__ import annotations

from pathlib import Path

import plotly.express as px
import streamlit as st

from src import metricas, spotify_api, spotify_auth
from src.carregamento import carregar_arquivos_enviados, carregar_historico

PASTA_DADOS = Path("data")
PASTA_EXEMPLO = Path("data_exemplo")
HOSTS_LOCAIS = {"127.0.0.1", "localhost", "[::1]"}

st.set_page_config(page_title="Meu Wrapped", page_icon="🎧", layout="wide")


# ---------------------------------------------------------------------------
# Login no Spotify
# ---------------------------------------------------------------------------


@st.cache_resource
def pedidos_pendentes() -> dict[str, str]:
    """`state` -> `code_verifier` dos logins em andamento.

    Fica na memória do servidor (no seu PC), porque o Spotify devolve o login
    numa sessão nova do navegador e o `st.session_state` antigo se perde.
    """
    return {}


def acessando_pelo_proprio_pc() -> bool:
    host = (st.context.headers.get("Host") or "").rsplit(":", 1)[0]
    return host in HOSTS_LOCAIS


def tratar_retorno_do_login(config: spotify_auth.ConfigSpotify) -> None:
    """Se a página foi aberta pelo redirect do Spotify, conclui o login."""
    params = st.query_params
    if "error" in params:
        st.warning(f"Login cancelado ou recusado pelo Spotify ({params['error']}).")
        st.query_params.clear()
        return
    if "code" not in params:
        return
    verifier = pedidos_pendentes().pop(params.get("state", ""), None)
    code = params["code"]
    st.query_params.clear()
    if verifier is None:
        st.error("Este link de login expirou ou já foi usado. Clique em entrar de novo.")
        return
    try:
        spotify_auth.salvar_token(spotify_auth.trocar_codigo(config, code, verifier))
    except spotify_auth.ErroLoginSpotify as erro:
        st.error(str(erro))
        return
    st.toast("Login feito!", icon="✅")


def explicar_configuracao() -> None:
    st.info(
        "Para entrar com o Spotify, crie um app no painel de desenvolvedor e "
        "coloque o Client ID no arquivo `.env` (veja `.env.exemplo` e o README). "
        "Você pode usar o Wrapped completo sem isso."
    )


def explicar_erro_api(erro: spotify_api.ErroApiSpotify) -> None:
    if erro.status == 401:
        spotify_auth.apagar_token()
        st.warning("Sua sessão do Spotify expirou. Entre de novo.")
    elif erro.status == 403:
        st.error(
            "O Spotify recusou o acesso. No modo de desenvolvimento, o dono do app "
            "precisa ter Spotify Premium e sua conta precisa estar na lista de "
            "usuários do app no painel de desenvolvedor."
        )
    elif erro.status == 429:
        st.warning("Muitos pedidos ao Spotify em pouco tempo. Espere um minuto e recarregue.")
    else:
        st.error(str(erro))


@st.cache_data(ttl=300, show_spinner="Buscando seus dados no Spotify...")
def dados_da_conta(access_token: str, periodo: str):
    return (
        spotify_api.nome_exibicao(access_token),
        spotify_api.top_artistas(access_token, periodo, 20),
        spotify_api.top_musicas(access_token, periodo, 20),
        spotify_api.tocadas_recentemente(access_token),
    )


def aba_conta() -> None:
    config = spotify_auth.carregar_config()
    if config is None:
        explicar_configuracao()
        return

    tratar_retorno_do_login(config)
    token = spotify_auth.token_valido(config)

    if token is None:
        st.write("Entre com sua conta para ver seus top artistas e músicas e o que você ouviu por último.")
        if acessando_pelo_proprio_pc():
            pedido = spotify_auth.iniciar_login(config)
            pedidos_pendentes()[pedido.state] = pedido.verifier
            st.link_button("Entrar com o Spotify", pedido.url, type="primary")
            st.caption("Abre o Spotify numa aba nova. Depois de autorizar, você volta para o app já logado.")
        else:
            st.info(
                "O login é feito no computador onde o app está rodando: abra "
                "http://127.0.0.1:8501 nele e clique em entrar. Depois disso, "
                "é só recarregar esta página no celular."
            )
        return

    periodo = st.radio(
        "Período",
        list(spotify_api.PERIODOS),
        format_func=spotify_api.PERIODOS.get,
        horizontal=True,
        index=1,
    )
    try:
        nome, artistas, musicas, recentes = dados_da_conta(token["access_token"], periodo)
    except spotify_api.ErroApiSpotify as erro:
        explicar_erro_api(erro)
        return

    topo = st.columns([4, 1])
    topo[0].subheader(f"Olá, {nome}!" if nome else "Sua conta")
    if topo[1].button("Sair da conta"):
        spotify_auth.apagar_token()
        dados_da_conta.clear()
        st.rerun()

    col_artistas, col_musicas = st.columns(2)
    with col_artistas:
        st.markdown("#### Top artistas")
        st.dataframe(
            artistas[["posicao", "imagem", "artista", "generos"]],
            column_config={
                "posicao": st.column_config.NumberColumn("#", width="small"),
                "imagem": st.column_config.ImageColumn("", width="small"),
                "artista": "Artista",
                "generos": "Gêneros",
            },
            hide_index=True,
            width="stretch",
        )
    with col_musicas:
        st.markdown("#### Top músicas")
        st.dataframe(
            musicas[["posicao", "imagem", "musica", "artistas"]],
            column_config={
                "posicao": st.column_config.NumberColumn("#", width="small"),
                "imagem": st.column_config.ImageColumn("", width="small"),
                "musica": "Música",
                "artistas": "Artistas",
            },
            hide_index=True,
            width="stretch",
        )

    st.markdown("#### Tocadas recentemente")
    st.caption("O Spotify só libera as últimas 50 reproduções. Para o histórico de anos, use o Wrapped completo.")
    st.dataframe(
        recentes[["tocada_em", "musica", "artistas", "album"]],
        column_config={
            "tocada_em": st.column_config.DatetimeColumn("Quando", format="DD/MM/YYYY HH:mm"),
            "musica": "Música",
            "artistas": "Artistas",
            "album": "Álbum",
        },
        hide_index=True,
        width="stretch",
    )


# ---------------------------------------------------------------------------
# Wrapped completo (Histórico de Streaming Estendido)
# ---------------------------------------------------------------------------


def escolher_historico():
    """Devolve o histórico escolhido pelo usuário, ou None."""
    opcoes = ["Enviar arquivos do export"]
    if any(PASTA_DADOS.glob("Streaming_History_Audio_*.json")):
        opcoes.append("Pasta data/ deste computador")
    if any(PASTA_EXEMPLO.glob("Streaming_History_Audio_*.json")):
        opcoes.append("Dados de exemplo (falsos)")
    fonte = st.radio("Fonte dos dados", opcoes, horizontal=True)

    try:
        if fonte == "Pasta data/ deste computador":
            return carregar_historico(PASTA_DADOS)
        if fonte == "Dados de exemplo (falsos)":
            return carregar_historico(PASTA_EXEMPLO)

        arquivos = st.file_uploader(
            "Envie os arquivos `Streaming_History_Audio_*.json` do seu export",
            type="json",
            accept_multiple_files=True,
            help="Os arquivos são lidos só na memória do app e não são salvos em lugar nenhum.",
        )
        if not arquivos:
            if len(opcoes) == 1:
                st.caption(
                    "Sem o export? Gere dados falsos com "
                    "`python scripts/gerar_dados_exemplo.py` e recarregue a página."
                )
            return None
        return carregar_arquivos_enviados(arquivos)
    except (FileNotFoundError, ValueError) as erro:
        st.error(str(erro))
        return None


def numero_br(valor: float, casas: int = 0) -> str:
    """Formata no padrão brasileiro: 1.234,5."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def aba_wrapped() -> None:
    historico = escolher_historico()
    if historico is None:
        return

    anos = metricas.anos_disponiveis(historico)
    escolha = st.selectbox("Ano", ["Todo o período", *anos])
    df = metricas.filtrar_ano(historico, None if escolha == "Todo o período" else escolha)

    horas = metricas.tempo_total_horas(df)
    musicas_df = metricas.apenas_musicas(df)
    c1, c2, c3 = st.columns(3)
    c1.metric("Tempo ouvido", f"{numero_br(horas)} h")
    c1.caption(f"o mesmo que {numero_br(horas / 24, 1)} dias seguidos")
    c2.metric("Músicas diferentes", numero_br(musicas_df[metricas.COL_MUSICA].nunique()))
    c3.metric("Artistas diferentes", numero_br(musicas_df[metricas.COL_ARTISTA].nunique()))

    top_artistas = metricas.top_artistas(df, 10)
    grafico = px.bar(
        top_artistas.iloc[::-1],
        x="horas",
        y="artista",
        orientation="h",
        labels={"horas": "Horas ouvidas", "artista": ""},
        title="Top 10 artistas",
    )
    grafico.update_traces(marker_color="#1DB954")
    st.plotly_chart(grafico, width="stretch")

    col_musicas, col_albuns = st.columns(2)
    formato_horas = st.column_config.NumberColumn("Horas", format="%.1f")
    with col_musicas:
        st.markdown("#### Top músicas")
        st.dataframe(
            metricas.top_musicas(df, 10),
            column_config={"musica": "Música", "artista": "Artista", "reproducoes": "Vezes", "horas": formato_horas},
            hide_index=True,
            width="stretch",
        )
    with col_albuns:
        st.markdown("#### Top álbuns")
        st.dataframe(
            metricas.top_albuns(df, 10),
            column_config={"album": "Álbum", "artista": "Artista", "reproducoes": "Vezes", "horas": formato_horas},
            hide_index=True,
            width="stretch",
        )


# ---------------------------------------------------------------------------

st.title("🎧 Meu Wrapped")
st.caption("Tudo roda no seu aparelho: seus dados e seu login não saem daqui.")

aba1, aba2 = st.tabs(["Minha conta", "Wrapped completo"])
with aba1:
    aba_conta()
with aba2:
    aba_wrapped()
