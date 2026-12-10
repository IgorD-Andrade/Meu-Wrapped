# Meu Wrapped

Um "Spotify Wrapped" pessoal, que roda no seu computador e abre no navegador do PC e do celular.

- **Minha conta**: entre com o Spotify e veja seus top artistas e músicas (últimas 4 semanas, 6 meses ou 1 ano) e as últimas 50 reproduções.
- **Wrapped completo**: envie o Histórico de Streaming Estendido exportado do Spotify e veja a vida inteira da sua conta, com filtro por ano.

Seus dados e seu login ficam só no seu aparelho: nada vai para o repositório nem para servidores de terceiros.

![Wrapped completo com dados de exemplo](docs/prints/wrapped.png)

*Print com dados de exemplo, todos inventados.*

## Como rodar

Precisa de Python 3.11 ou mais novo.

```bash
git clone https://github.com/IgorD-Andrade/meu-wrapped.git
cd meu-wrapped
python -m venv .venv
source .venv/bin/activate        # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Abra **http://127.0.0.1:8501** no computador. Use `127.0.0.1`, e não `localhost`: é o endereço que o Spotify aceita para o login.

### No celular

Com o celular na **mesma rede Wi-Fi** do computador, abra o endereço "Network URL" que o Streamlit mostra no terminal (algo como `http://192.168.0.10:8501`).

O login no Spotify é feito **uma vez, no computador**. Depois disso, o celular abre o app já logado. Isso acontece porque o Spotify só devolve o login para o próprio aparelho (`127.0.0.1`).

<img src="docs/prints/celular.png" alt="App aberto no celular" width="260">

> Quem estiver na mesma rede e souber o endereço também consegue abrir o app. Se não for usar o celular, rode só no computador com `streamlit run app.py --server.address 127.0.0.1`.

## Login com o Spotify (opcional)

O Wrapped completo funciona sem isto. Para a aba "Minha conta", você precisa criar um app gratuito no painel de desenvolvedor do Spotify. Leva uns 5 minutos:

1. Entre em [developer.spotify.com/dashboard](https://developer.spotify.com/dashboard) com a sua conta do Spotify e aceite os termos.
2. Clique em **Create app** e preencha:
   - **App name** e **App description**: qualquer coisa, por exemplo "Meu Wrapped".
   - **Redirect URIs**: `http://127.0.0.1:8501/callback` (exatamente assim, e clique em **Add**).
   - **Which API/SDKs are you planning to use?**: marque **Web API**.
3. Salve. Na página do app, abra **Settings** e copie o **Client ID**. Você **não** precisa do Client secret.
4. Na pasta do projeto, copie `.env.exemplo` para `.env` e cole o Client ID:
   ```
   SPOTIFY_CLIENT_ID=seu_client_id_aqui
   ```
   O `.env` está no `.gitignore` e nunca vai para o GitHub.
5. Rode o app, abra a aba **Minha conta** e clique em **Entrar com o Spotify**.

Regras do Spotify para apps em modo de desenvolvimento (desde fevereiro de 2026):

- O dono do app precisa ter **Spotify Premium**.
- Cada app aceita até **5 usuários**, que precisam ser adicionados em **User Management** no painel. A conta que criou o app já pode usar.
- A API só libera os top itens e as **últimas 50 reproduções**. O histórico de anos só vem pelo export (abaixo).

O app pede só duas permissões: ler seus top itens (`user-top-read`) e suas reproduções recentes (`user-read-recently-played`). O token do login fica em `~/.meu-wrapped/token_spotify.json`, fora do projeto, com acesso só para o seu usuário. Para sair, use o botão **Sair da conta** no app.

## Pedindo o Histórico de Streaming Estendido

1. Acesse [spotify.com/account/privacy](https://www.spotify.com/account/privacy/) (Conta > Privacidade).
2. Em "Baixar seus dados", marque **Histórico de streaming estendido** e confirme o pedido pelo e-mail.
3. O Spotify avisa por e-mail quando estiver pronto (pode levar alguns dias, até 30).
4. Baixe e descompacte o arquivo.

Depois, você tem duas opções:

- **Enviar pelo app**: na aba **Wrapped completo**, envie os arquivos `Streaming_History_Audio_*.json`. Funciona também pelo celular. Os arquivos são lidos só na memória e não são salvos.
- **Deixar na pasta `data/`**: copie os JSONs para `data/` (que está no `.gitignore`) e escolha "Pasta data/ deste computador" no app.

Na leitura, o app descarta IP, user agent, nome de usuário e país da conexão, converte os horários para o fuso de São Paulo e ignora reproduções com menos de 30 segundos.

## Dados de exemplo

Para testar sem dados reais, gere um histórico falso no mesmo formato do export:

```bash
python scripts/gerar_dados_exemplo.py
```

Os arquivos vão para `data_exemplo/` e aparecem no app como "Dados de exemplo (falsos)".

## Rodando os testes

```bash
pytest
```

Os testes não acessam a internet: as respostas do Spotify são simuladas.

## Estrutura

```
app.py                       # interface Streamlit
src/carregamento.py          # leitura dos JSONs (pasta ou envio), sem campos sensíveis
src/limpeza.py               # fuso horário e filtro de 30 s
src/metricas.py              # tempo total, tops e filtro de ano
src/spotify_auth.py          # login OAuth com PKCE (sem client secret)
src/spotify_api.py           # top itens e reproduções recentes da Web API
scripts/gerar_dados_exemplo.py
tests/
```
