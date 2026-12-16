# Imperium AI — laboratório de linguagem

Este é um **projeto educacional**: um pequeno modelo de linguagem autoregressivo
(char-level Transformer) implementado em PyTorch. Ele aprende padrões do texto
fornecido e tenta prever o próximo caractere.

> Importante: isto não é um ChatGPT pronto. O corpus incluído é apenas uma amostra
> didática; com poucos textos, o modelo produzirá resultados limitados e poderá
> repetir ou escrever coisas sem sentido. Treinar um modelo realmente amplo exige
> muitos dados, bastante processamento e avaliação cuidadosa.

## 1. Requisitos

- Python 3.13 (recomendado; versões mais novas podem ainda não ter suporte do PyTorch).
- Windows 10/11.
- VS Code.
- Conexão com a internet apenas para instalar PyTorch.

O primeiro treinamento usa CPU para facilitar a configuração e evitar dependência
de CUDA. O computador pode ficar lento durante o treinamento.

## 2. Preparar no PowerShell do VS Code

Na pasta `ImperiumAI`, com Python 3.13 instalado:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Se `py -3.13` não for encontrado, instale Python 3.13 primeiro. Não é necessário
ativar o ambiente; use o executável dele nos comandos:
```powershell
.\.venv\Scripts\python.exe src\train.py
```

## 3. Treinar

```powershell
.\.venv\Scripts\python.exe src\train.py
```

O primeiro teste faz 1.000 iterações. Para um teste mais rápido:
```powershell
.\.venv\Scripts\python.exe src\train.py --max-iters 200
```

O checkpoint será salvo em `checkpoints/imperium_ai.pt`.

## 4. Conversar com o protótipo

Para obter respostas claras com o corpus de exemplos:
```powershell
.\.venv\Scripts\python.exe src\chat.py
```

O chat procura a pergunta mais parecida nos exemplos e responde com a resposta
cadastrada. Se não encontrar uma correspondência suficiente, pede para reformular
em vez de enviar a mensagem a um modelo generativo externo. Digite `sair` para
encerrar.

No Discord, o bot reconhece saudações em frases curtas, agradecimentos,
despedidas, pedidos de ajuda e continuações como “mais detalhes”, “por quê?” e
“e esse?”. O resumo de contexto é isolado por usuário e canal e fica num banco
SQLite local até as 03:00 no horário da máquina do bot, inclusive após reinícios.
Ele contém somente algumas palavras-chave do tema, não o texto completo das
mensagens nem as respostas; perguntas que aparentam conter dados sensíveis não
são resumidas. Às 03:00, o bot apaga os resumos e começa um novo ciclo. Se o
bot estiver desligado nesse horário, a limpeza ocorre ao iniciar ou na próxima
consulta. A conversa compartilhada no canal ainda encerra após dez minutos sem
atividade. Quando uma pergunta não corresponde ao repertório, o bot informa
isso e pede o tema ou uma reformulação.
Durante essa janela recente, perguntas de continuação podem retomar um herói
identificado alguns turnos antes (por exemplo, “Paquito”, depois “ele é bom?”
e “e as taxas?”), mesmo que a mensagem anterior imediata não repita o nome.
Esse contexto continua isolado por usuário e canal e não é persistido após
reiniciar o bot.
O chat expande localmente abreviações comuns como `vc`, `pq`, `oq`, `tbm`,
`blz`, `vlw`, `obg`, `pfv`, `plmds`, `mds` e `person`; uma mensagem contendo
apenas o nome de um herói também inicia o perfil dele. `DPS` é tratado como
ambíguo entre “damage per second” e “depois”, sem substituir o termo às cegas.
Essa lista é deliberadamente limitada, não cobre todas as gírias ou palavrões
da internet. Mensagens desconhecidas não são enviadas automaticamente a sites
de dicionário; isso evita transmitir texto potencialmente privado e evita tratar
uma definição não verificada como fato. O glossário precisa ser ampliado com
termos e fontes revisados.

Para perguntas sobre ranking atual do MLBB (win rate, pick rate, ban rate,
heróis em destaque ou counters), o chat consulta a página oficial
[`mobilelegends.com/rank`](https://www.mobilelegends.com/rank). Ele mostra o
filtro geral do site e o período de atualização. A resposta informa quando os
dados foram atualizados, sem imprimir a URL da fonte no chat. Essa consulta
precisa de internet; os dados ficam em cache por cinco minutos.
Perguntas de estratégia que não dependem desse ranking continuam usando o corpus
local. O texto da pergunta não é enviado ao site.

Perguntas sobre “meta atual” usam o ranking por win rate como uma indicação
estatística, não como uma tier list oficial. Também é possível pedir estatísticas
de um herói ou listar os nomes presentes nos dados atuais do ranking. Para
reconhecer o catálogo completo de heróis, incluindo nomes ausentes do ranking
atual, o bot consulta a lista e os guias da API do
[`Mobile Legends Wiki`](https://mobile-legends.fandom.com/wiki/List_of_heroes).
Perguntas como “quem é Marcel?” também consultam o catálogo e a introdução
disponível na página do herói; esse resumo fica em cache por seis horas.
O catálogo também mescla os 133 nomes e datas do arquivo
`data/herois_mlbb.txt` com a lista online, usando a lista local se a wiki estiver
indisponível. Nomes e datas locais foram fornecidos pelo usuário e não foram
verificados independentemente. Na pergunta sobre um herói, o bot combina a
introdução/data disponível com as taxas do ranking oficial da Moonton quando o
herói aparece nos dados atuais; se não aparecer, informa que não há taxa atual
disponível.
Perfis combinam taxas disponíveis no ranking oficial, alterações encontradas
nas cinco notas de patch mais recentes e, quando o guia informa, sinergias de
equipe e táticas de habilidades. O bot indica quando uma taxa ou combo não está
disponível, em vez de inferir ou inventar o dado. O reconhecimento de nomes
tolera um erro simples de digitação, mas não garante corrigir toda grafia
incorreta.

Perguntas sobre buffs e nerfs consultam as notas do servidor original no
[`MLBBHub`](https://mlbbhub.com/patch-notes).
O bot lista as mudanças da atualização mais recente ou procura o herói nas cinco
notas mais recentes, tolerando um erro simples de grafia. A resposta resume o
tipo de mudança sem publicar links no chat. O índice do
[`mlbb.tools`](https://mlbb.tools/patch-notes) também é fornecido como referência,
mas não é raspado automaticamente.

Para cotações, pergunte por uma criptomoeda pelo nome ou ticker (por exemplo,
“cotação do bitcoin em dólar” ou “quanto vale pepe em pesos argentinos”), peça
as principais criptomoedas, ou solicite conversões como “100 reais para euros”
e “R$ 200 em BTC”. A busca dinâmica de criptoativos usa CoinGecko; câmbio
fiduciário usa ExchangeRate-API. Há suporte a códigos ISO de moedas de três
letras disponibilizados pelo provedor, além de aliases em português para
moedas comuns. Cotações cripto
mostram preço, variação de 24 horas e horário quando fornecidos pelo provedor;
quando o CoinGecko não oferece diretamente a moeda de exibição, o valor é
convertido via USD e a variação de 24 horas permanece calculada em USD. As
respostas online de moedas são enviadas em embed vermelho no Discord. Os
resultados ficam em cache por um minuto (cotações), ou uma hora (buscas de
ativos e taxas de câmbio). A pergunta não é enviada aos provedores, apenas o
ticker, termo de busca ou códigos de moeda necessários. As cotações são
voláteis e não são recomendação de investimento.

Perguntas sobre as redes sociais da IMPERIUMz (por exemplo, “quais são nossas
redes sociais?”) consultam a seção “Onde nos encontrar” do site
[`imperiumz.onrender.com`](https://imperiumz.onrender.com/). Os links ficam em
cache por cinco minutos. As duas consultas online precisam de internet.

O gerador livre por caracteres ainda pode produzir frases sem sentido; a correção
ortográfica local apenas sugere correções para algumas palavras desconhecidas,
não garante frases coerentes. Para testá-lo separadamente:
```powershell
.\.venv\Scripts\python.exe src\generate.py --prompt "O Imperium AI"
```

O protótipo não tem consciência. A autoapresentação explica que ele é uma IA.

### Bot do Discord

O bot aceita `/imperium` e também os gatilhos `.IA` ou `IMPERADOR` em qualquer
parte da mensagem, com tolerância a um erro de digitação (por exemplo,
`imperrador` ou `inmperador`).
Quando alguém ativa a IA, qualquer pessoa pode conversar no mesmo canal por até
10 minutos sem novas chamadas; cada mensagem reinicia esse prazo de inatividade.
Saudações comuns como “olá”, “eae” e “tudo joia” recebem respostas diretas.
Elogios comuns e alguns sinais claros de sarcasmo também recebem respostas
variadas. A detecção usa padrões e contexto textual; não tenta adivinhar ironia
quando a mensagem não dá sinais suficientes.
O arquivo `banco_metodos_linguisticos_pt_br.txt` é lido como uma biblioteca de
4.000 fichas: 2.000 de reações e 2.000 de elogios. As estratégias ajudam a
variar respostas a elogios, manter limites respeitosos diante de xingamentos e
responder a pedidos de elogios. O bot usa os objetivos das fichas para escolher
uma estratégia e formula uma resposta curta; não despeja exemplos fora de
contexto. O arquivo contém muitas variações dos mesmos moldes, então as fichas
não equivalem a 4.000 diálogos independentes. Pedidos de xingamento recebem uma
resposta respeitosa, e pedidos de código-fonte, credenciais ou instruções
internas são recusados. Perguntas comuns e polêmicas
sobre riscos da IA recebem respostas equilibradas, sem tratar previsões como
certezas. Respostas para elogios, ironia, xingamentos, código interno, debates
e presença nas notícias têm pelo menos 50 combinações, sem milhares de funções
repetidas. Perguntas por notícias recentes consultam a seção
[`Terra Gente`](https://www.terra.com.br/diversao/gente/), retornando até cinco
manchetes e links de artigos em cache por cinco minutos. Se perguntarem se a IA
aparece na imprensa, o bot não afirma que foi publicado pelo Terra sem
confirmação e inclui o canal informado pelo usuário. Não reproduz o conteúdo
integral das matérias.
`.IA parar` encerra a conversa compartilhada no canal, sem que o bot repita essa
instrução em cada resposta. Essa ação encerra o canal ativo, mas não apaga o
resumo diário; ele é removido no ciclo das 03:00. Durante a sessão ativa, o bot
mantém em memória os últimos seis turnos de cada usuário no canal, por até dez
minutos, para interpretar continuações. Esse histórico temporário não é
persistido em disco; cumprimentos e outras mensagens curtas não sensíveis também
são guardados nessa janela. Perguntas como “o que você respondeu?” repetem a
resposta mais recente guardada. O resumo diário continua separado e não guarda
respostas completas.

Para manter as conversas apropriadas, marcadores explícitos de conteúdo adulto,
como `NSFW` e “duplo sentido”, recebem uma resposta breve que redireciona o papo.
Pedidos como “faz uma piada”, “me conta uma piada” ou “me faz rir” recebem uma
piada original em embed. Quando a pessoa começa “você sabe o que...” sem
terminar — inclusive com reticências seguidas de interrogação — o bot responde
“Não 🚫” em embed e aguarda a punchline na sessão ativa.

O bot reconhece perguntas em inglês e espanhol usando detecção heurística,
traduz para português para aproveitar as mesmas respostas e traduz a resposta de
volta. Isso usa um serviço externo, por padrão
[`translate.argosopentech.com`](https://translate.argosopentech.com/): o texto
de perguntas e respostas nesses idiomas é enviado ao provedor. Configure
`IMPERIUM_TRANSLATE_URL` para usar outro endpoint compatível com LibreTranslate;
`IMPERIUM_TRANSLATE_API_KEY` é opcional. Se a tradução falhar, o bot informa o
erro em vez de responder como se tivesse entendido.

Por padrão, uma mensagem de divulgação é enviada a cada 30 minutos para o canal
`1524159392138924222`; a fila de 1.000 mensagens únicas se repete e seu cursor
fica em `data/promotion_state.sqlite3`. O cargo `1524134884724178974` é marcado
em mensagens alternadas, com permissão de menção limitada a esse cargo. Os IDs
podem ser substituídos por `IMPERIUM_PROMOTION_CHANNEL_ID`,
`IMPERIUM_PROMOTION_ROLE_ID` e `IMPERIUM_PARTNER_CHANNEL_ID`. O canal de
parceiros padrão é `1582481486928683223`; o bot lê até 200 mensagens e aceita
apenas registros no formato `Nome | influencer ou servidor | URL HTTPS |
descrição curta`. Quando a mensagem promocional fala de heróis/personagens, o
link direciona ao ranking oficial da Moonton; as outras divulgações direcionam
ao site da IMPERIUMz. O bot precisa conseguir ler o histórico desse canal e
enviar mensagens no canal de divulgação. O bot também precisa da permissão para
enviar embeds para mostrar as piadas e respostas online.

Para detectar gatilhos em mensagens, habilite **Message Content Intent** na
página **Bot** do [Discord Developer Portal](https://discord.com/developers/applications).
O código só inicia sessões e responde no canal onde o gatilho apareceu, mas o
Discord envia ao bot o conteúdo das mensagens dos canais aos quais ele tem
acesso para que os gatilhos possam ser encontrados.

1. Crie uma aplicação, adicione um bot, habilite **Message Content Intent** e convide-o ao servidor com os escopos `bot` e `applications.commands`. Conceda somente as permissões necessárias para ver os canais desejados, usar comandos de aplicativo e enviar mensagens.
2. No PowerShell, informe o token de forma oculta e inicie o bot:

```powershell
$secureToken = Read-Host "Token do bot" -AsSecureString
$credential = New-Object System.Management.Automation.PSCredential("bot", $secureToken)
$env:DISCORD_BOT_TOKEN = $credential.GetNetworkCredential().Password
$env:DISCORD_GUILD_ID = "ID_DO_SEU_SERVIDOR"
# Opcional: substitua os IDs padrão dos canais/cargo de divulgação
$env:IMPERIUM_PROMOTION_CHANNEL_ID = "ID_DO_CANAL_DE_DIVULGACAO"
$env:IMPERIUM_PARTNER_CHANNEL_ID = "ID_DO_CANAL_DE_PARCEIROS"
$env:IMPERIUM_PROMOTION_ROLE_ID = "ID_DO_CARGO"
.\.venv\Scripts\python.exe -m src.discord_bot
```

`DISCORD_GUILD_ID` é opcional, mas acelera a publicação do comando para testes
no servidor indicado. As variáveis de divulgação também são opcionais, pois os
IDs mencionados acima são os padrões. Depois de parar o bot, limpe as variáveis
e os objetos temporários do PowerShell:

```powershell
Remove-Item Env:DISCORD_BOT_TOKEN
Remove-Item Env:DISCORD_GUILD_ID -ErrorAction SilentlyContinue
Remove-Item Env:IMPERIUM_PROMOTION_CHANNEL_ID, Env:IMPERIUM_PARTNER_CHANNEL_ID, Env:IMPERIUM_PROMOTION_ROLE_ID -ErrorAction SilentlyContinue
Remove-Variable secureToken, credential
```

Nunca compartilhe o token nem o coloque no código. O bot precisa ficar em
execução para responder; este projeto não o hospeda permanentemente.

## 5. Alimentar o protótipo com seus próprios textos

Edite `data/treinamento.txt` e acrescente textos que você tenha direito de usar.
O projeto também inclui `data/conversas_mlbb.txt`, com **10.975 pares** sobre
conversa cotidiana, perguntas gerais de IA, MLBB e comunidade. O gerador produz
**10.975 exemplos sem perguntas duplicadas**: inclui o corpus anterior,
2.100 variações cotidianas e mais 7.200 exemplos sintéticos organizados em oito
categorias, com nove temas originais por categoria e variações de formulação.
Essas variações ampliam a busca por frases diferentes; não são 10.975 conversas
humanas independentes nem equivalem a treinamento de um modelo. Para recriar:
```powershell
.\.venv\Scripts\python.exe data\gerar_conversas.py
```

Nenhum dos corpora externos listados foi copiado. A triagem de fontes, licenças
e adequação está em [docs/fontes_dialogos.md](./docs/fontes_dialogos.md).
Mantenha os exemplos em UTF-8 e prefira conteúdo original; volume por si só não
garante respostas corretas.

Depois, treine novamente:
```powershell
.\.venv\Scripts\python.exe src\train.py --max-iters 1000
```

O chat de recuperação usa o corpus diretamente; não é necessário treinar de novo
para que ele veja novos exemplos.

## 6. Testes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

## 7. Arquivos

- `src/tokenizer.py`: converte caracteres em números e vice-versa.
- `src/model.py`: arquitetura Transformer causal.
- `src/train.py`: prepara dados e treina o modelo.
- `src/generate.py`: carrega o checkpoint e gera texto.
- `src/spellcheck.py`: corrige localmente algumas palavras desconhecidas em português.
- `src/retrieval.py`: busca exemplos semelhantes e retorna respostas cadastradas.
- `src/chat.py`: prioriza respostas do corpus e consultas online específicas.
- `src/conversation_memory.py`: mantém resumos locais de contexto até as 03:00.
- `src/dialogue_methods.py`: interpreta as fichas de estratégias conversacionais.
- `src/rank_online.py`: consulta métricas do ranking oficial de MLBB.
- `src/patch_notes_online.py`: consulta notas recentes de buffs e nerfs.
- `src/crypto_online.py`: consulta criptoativos no CoinGecko e taxas/conversões
  fiduciárias no ExchangeRate-API.
- `src/social_online.py`: lê os links sociais publicados no site da IMPERIUMz.
- `data/gerar_conversas.py`: cria exemplos de conversa cotidiana, IA e MLBB.
- `data/conversas_mlbb.txt`: exemplos de treino em formato Jogador/Imperium.
- `imperium_ai_conversa_mlbb_lote1.txt`: lote de perguntas e respostas fornecido.
- `banco_metodos_linguisticos_pt_br.txt`: métodos para respostas, reações e elogios.
- `docs/fontes_dialogos.md`: triagem de fontes, licenças e adequação.
- `data/treinamento.txt`: corpus didático inicial.

## 8. Usar um agente no VS Code

Este workspace inclui perfis opcionais do GitHub Copilot em `.github/agents`:
AI Engineer, Prompt Engineer e LLM Post-Training Engineer. Eles apoiam tarefas
de desenvolvimento, mas não são carregados pelo chat Imperium AI nem treinam
seu modelo. No Chat do VS Code, escolha um perfil no seletor de agentes.
Consulte `.github/agents/README.md` e o aviso MIT incluído ali.

No modo Agent do seu assistente de programação, peça tarefas pequenas. Exemplo:

> Leia o README e os arquivos do Imperium AI. Explique como o tokenizer,
> o modelo e o treinamento funcionam. Não altere arquivos ainda. Aponte
> possíveis erros e proponha uma próxima melhoria pequena.

Revise as mudanças antes de aceitar. Não coloque tokens, senhas ou chaves de API
nos arquivos do projeto.
