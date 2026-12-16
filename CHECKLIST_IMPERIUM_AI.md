# Auditoria e evolução do Imperium AI

Checklist baseada na leitura do código, dados e documentação e na suíte
executada em 15/12/2026. Foi atualizada após as correções desta etapa.
Integrações externas foram verificadas por testes simulados; não foi feito
login nem publicação real no Discord.

## Alterações desta etapa

- Perguntas “quem é [herói]” agora procuram o catálogo e uma breve introdução
  da wiki; a lista mescla 133 nomes/datas fornecidos pelo usuário com a wiki,
  e a resposta também consulta o ranking da Moonton quando houver taxa atual.
- Pedidos comuns de piada e setups com reticências seguidas de interrogação
  foram ligados ao envio em embed; o setup responde “Não 🚫”.
- Abreviações locais selecionadas são expandidas; mensagens com apenas um nome
  reconhecido consultam o perfil do herói, e perguntas seguintes podem retomar
  o herói do turno anterior.
- A memória recente guarda turnos curtos não sensíveis e reconhece pedidos para
  repetir a resposta anterior.
- “Quem é você?” deixou de ser confundido com o follow-up “E você?”.
- Eventos repetidos da mesma mensagem Discord são descartados numa janela
  limitada de IDs recentes.
- Avisos promocionais sobre heróis/personagens levam ao ranking oficial da
  Moonton; os demais continuam levando ao site da IMPERIUMz.
- Validação final desta etapa: 114 testes passaram e `compileall` passou.
  Nenhuma mensagem
  foi enviada a um servidor Discord real.

## 1. Inteligência conversacional

- **[~] Recuperação de diálogos conhecidos.** Arquivo: `src/retrieval.py`,
  `data/conversas_mlbb.txt`. Problema: busca lexical retorna exemplos próximos,
  mas não gera respostas novas e pode falhar em perguntas inéditas. Próximo
  passo: manter o fallback explícito e melhorar intent routing; ampliar só com
  exemplos revisados. Teste: `tests/test_retrieval.py`.
- **[~] Consultas factuais de heróis.** Arquivo: `src/chat.py`,
  `src/hero_wiki.py`, `src/rank_online.py`, `data/herois_mlbb.txt`. Estado:
  perguntas de identidade consultam o catálogo mesclado, buscam introdução,
  data informada e estatísticas oficiais quando disponíveis; offline, os 133
  nomes locais seguem reconhecíveis. Limite: datas são dados do usuário e
  fontes ao vivo não foram verificadas. Testes: `tests/test_hero_wiki.py` e
  `test_chat_answers_who_a_hero_is_with_the_wiki_introduction`.

## 2. Linguagem natural brasileira

- **[~] Normalização de acentos e variações comuns.** Arquivo:
  `src/retrieval.py`. Problema: normalização funciona para busca, mas não cobre
  toda variação sintática. Próximo passo: manter exemplos focados, sem ampliar
  listas sem validação. Teste: `tests/test_retrieval.py`.
- **[~] Respostas conversacionais curtas e longas.** Arquivo: `src/chat.py`,
  `data/conversas_mlbb.txt`. Problema: parte das respostas é formada por regras
  fixas; naturalidade e continuidade não equivalem a compreensão geral. Próximo
  passo: melhorar casos concretos e avaliar regressões. Teste: suíte de
  recuperação e testes de integração do bot.

## 3. Linguagem adolescente e gírias

- **[~] Reconhecimento de gírias existentes no corpus.** Arquivos:
  `data/conversas_mlbb.txt`, `data/gerar_conversas.py`. Problema: há
  variações sintéticas, mas não uma avaliação representativa de gírias atuais ou
  regionais. Próximo passo: adicionar apenas exemplos originais revisados.
  Teste: buscas de frases representativas em `tests/test_retrieval.py`.
- **[~] Expansão de abreviações selecionadas.** Arquivo: `src/chat.py`.
  Estado: `vc`, `pq`, `oq`, `tbm`, `blz`, `vlw`, `obg`, `pfv`, `plmds`,
  `mds` e `person` são reconhecidos; `DPS` tem sentidos ambíguos tratados
  explicitamente. Limite: não cobre todas as gírias, regiões ou palavrões.
  Próximo passo: adicionar termos revisados com fonte e exemplos de contexto.
  Teste: `test_chat_understands_a_bare_hero_name_and_abbreviated_followups`.
- **[?] Adequação da linguagem adolescente contemporânea.** Arquivos:
  corpus e testes de diálogo. Problema: não há avaliação com participantes nem
  fonte apropriada que demonstre cobertura atual. Próximo passo: obter exemplos
  consentidos/licenciados e revisar linguagem antes de incluí-los. Teste:
  avaliação manual documentada, sem coletar mensagens privadas.

## 4. Interpretação de mensagens

- **[~] Gatilhos e erros de digitação do nome do bot.** Arquivo:
  `src/discord_bot.py`. Problema: gatilhos `.IA`/`IMPERADOR` e correção de um
  erro funcionam, mas não cobrem todos os apelidos ou erros. Próximo passo:
  manter limites para evitar falsos positivos. Teste:
  `tests/test_discord_bot.py`.
- **[~] Intenções de piada e setup incompleto.** Arquivos: `src/jokes.py`,
  `src/chat.py`, `src/discord_bot.py`. Estado: frases como “faz uma piada” e
  “você sabe o que é...?” recebem embed e “Não 🚫”, respectivamente, em teste
  simulado de canal. Limite: linguagem livre ainda pode não ser reconhecida.
  Próximo passo: acrescentar casos observados sem capturar perguntas completas.
  Teste: `tests/test_jokes.py` e `tests/test_discord_bot.py`.
- **[~] Identificação de personagens por nome e contexto.** Arquivos:
  `src/hero_wiki.py`, `src/chat.py`, `data/herois_mlbb.txt`. Estado: catálogo
  local e lista online combinados; busca por intenção “quem é” tolera um erro
  simples; nome isolado também abre o perfil e pergunta de continuação retoma
  o herói mais recente. Limite: datas são fornecidas pelo usuário e não
  validadas; perfil biográfico depende da wiki. Teste:
  `tests/test_hero_wiki.py` e `tests/test_retrieval.py`.
- **NÃO IMPLEMENTADO Busca online genérica de palavras desconhecidas.**
  Arquivos: `src/chat.py`, `src/retrieval.py`. Estado: a resposta continua
  pedindo contexto se o termo não for reconhecido; nenhuma mensagem inteira é
  enviada a sites de dicionário. Problema: cobertura total é impraticável e
  enviar conversas automaticamente pode expor conteúdo privado. Próximo passo:
  se desejado, adicionar consulta explícita por termo isolado, com fonte
  identificada, timeout e testes de privacidade. Teste: garantir que perguntas
  desconhecidas não gerem requisição externa.

## 5. Memória e contexto

- **[~] Resumo diário isolado por usuário/canal.** Arquivo:
  `src/conversation_memory.py`. Problema: persiste palavras-chave até o ciclo
  das 03h, não respostas completas nem histórico de conversa. Próximo passo:
  manter essa política de minimização e explicitar os limites. Teste:
  `tests/test_conversation_memory.py`.
- **[~] Histórico recente da conversa e respostas do bot.** Arquivos:
  `src/conversation_memory.py`, `src/discord_bot.py`, `src/chat.py`. Estado:
  memória em RAM mantém até seis turnos por usuário/canal; cumprimentos curtos
  não sensíveis também são salvos e “o que você respondeu?” recupera a última
  resposta por até dez minutos. Consultas de continuação também podem recuperar
  um herói nomeado alguns turnos antes. Limite: não persiste respostas nem
  sobrevive ao reinício. Testes: `tests/test_conversation_memory.py`,
  `test_bot_can_recall_its_reply_after_a_short_greeting` e
  `test_chat_understands_a_bare_hero_name_and_abbreviated_followups`.
- **[~] Contexto entre usuários num canal compartilhado.** Arquivo:
  `src/discord_bot.py`. Problema: ativação é compartilhada, mas memória é por
  usuário; isso evita misturar dados pessoais, porém não dá contexto do que
  outra pessoa conversou. Próximo passo: manter isolamento salvo decisão
  explícita diferente. Teste: dois usuários no mesmo canal.

## 6. Personalidade

- **[~] Saudações, elogios, sarcasmo e limites respeitosos.** Arquivos:
  `src/chat.py`, `src/dialogue_methods.py`,
  `banco_metodos_linguisticos_pt_br.txt`. Problema: regras e estratégias
  oferecem variação, mas a leitura de tom depende de marcadores textuais.
  Próximo passo: evitar assumir intenção quando ambígua. Teste:
  `tests/test_retrieval.py` e `tests/test_dialogue_methods.py`.
- **[~] Humor e resposta a piadas do jogador.** Arquivos: `src/jokes.py`,
  `src/discord_bot.py`. Estado: piadas e setups incompletos foram testados em
  embeds no fluxo de canal. Limite: slash e servidor real ainda não foram
  testados. Próximo passo: validação manual controlada após iniciar o bot.
  Teste: `test_joke_requests_and_open_setups_use_embeds_in_channel_chat`.

## 7. Qualidade das respostas

- **[~] Honestidade sobre incerteza e dados online.** Arquivos:
  `src/chat.py`, `src/rank_online.py`, `src/patch_notes_online.py`,
  `src/hero_wiki.py`. Estado: falhas de consulta são apresentadas sem inventar
  taxas; o perfil tenta incluir a introdução da wiki. Limite: atualização e
  qualidade das fontes não foram verificadas ao vivo. Teste: respostas com
  clientes mockados e falhas simuladas.
- **[~] Redução de respostas repetitivas.** Arquivos: `src/chat.py`,
  `src/dialogue_methods.py`. Problema: variação aleatória existe em algumas
  intents, mas respostas de recuperação e mensagens online são determinísticas.
  Próximo passo: só variar texto quando isso não alterar fatos. Teste: testes
  determinísticos com gerador aleatório simulado.

## 8. Base de treinamento

- **[~] Quantidade, repetição e categorias do corpus conversacional.** Arquivos:
  `data/gerar_conversas.py`, `data/conversas_mlbb.txt`,
  `tests/test_conversation_dataset.py`. Problema: 10.975 pares e perguntas
  únicas foram confirmados, mas muitas respostas são variações sintéticas de
  um conjunto menor de moldes. Próximo passo: avaliar qualidade sem inflar o
  volume. Teste: teste de unicidade e revisão amostral.
- **[~] Catálogo de personagens fornecido pelo usuário.** Arquivos:
  `data/herois_mlbb.txt`, `src/hero_wiki.py`. Estado: 133 nomes e datas são
  carregados e unidos à lista da wiki. Problema: não houve verificação
  independente da exatidão das datas nem teste de cada página. Próximo passo:
  corrigir registros se o usuário identificar divergências. Teste:
  `test_local_roster_recognizes_all_supplied_names_when_wiki_is_unavailable`.
- **[~] Procedência/licença e separação treino/validação/teste.** Arquivos:
  `docs/fontes_dialogos.md`, `src/train.py`. Problema: fontes externas foram
  triadas e não copiadas; o treinamento divide o texto por posição, não por
  conversa, e não há conjunto de teste independente. Próximo passo: manter
  proveniência e criar partição por diálogos antes de alegar generalização.
  Teste: verificação de vazamento de exemplos entre partições.

## 9. Arquitetura do modelo

- **[~] Modelo de linguagem próprio e tokenizer.** Arquivos:
  `src/model.py`, `src/tokenizer.py`. Problema: Transformer causal com
  tokenização por caractere é didático, de contexto curto e não é usado pelo
  bot Discord, que faz recuperação e roteamento. Próximo passo: preservar o
  modelo, não apresentá-lo como mecanismo conversacional atual. Teste:
  `tests/test_retrieval.py` e execução isolada de treino/geração.
- **[~] Treinamento e geração.** Arquivos: `src/train.py`, `src/generate.py`.
  Problema: CPU, hiperparâmetros fixos, treino curto e nenhuma integração com
  Discord; o checkpoint não foi validado nesta auditoria. Próximo passo:
  documentar custo e validar checkpoint separadamente antes de uso. Teste:
  treino curto e geração local com limite de tokens.

## 10. Integração com Discord

- **[~] Comando slash e gatilhos no canal.** Arquivo: `src/discord_bot.py`.
  Problema: slash e gatilhos foram exercitados com mocks; login, intents e
  permissões reais não foram verificadas. Teste: `tests/test_discord_bot.py`
  mais teste manual no servidor autorizado.
- **[~] Escopo de resposta, duplicidade e recuperação.** Arquivo:
  `src/discord_bot.py`. Estado: ignora outros bots, deduplica message IDs numa
  janela limitada e responde em canais ativados; `.IA`/`IMPERADOR` são
  gatilhos textuais, e a sessão permite mensagens sem nova menção por dez
  minutos. Próximo passo: testar reconexão no Discord real. Testes:
  `test_duplicate_discord_message_event_is_answered_only_once`,
  casos de canal ativo/inativo.
- **[~] Limites de tamanho e permissões.** Arquivo: `src/discord_bot.py`.
  Problema: fragmentação do texto é testada, mas permissões do servidor são
  configuração externa. Próximo passo: manter limites e documentar permissões
  necessárias. Teste: `test_splits_long_responses_without_losing_text`.

## 11. Sistema de menções

- **CONCLUÍDO E TESTADO** Alternância/allowlist do cargo e destino correto
  conforme o assunto da divulgação. Arquivos: `src/promotion.py`,
  `src/discord_bot.py`. Testes:
  `test_automated_promotion_waits_thirty_minutes_and_limits_role_ping`,
  `test_builds_one_thousand_unique_ready_to_send_messages`.
- **[~] Conteúdo promocional e parceiros.** Arquivos: `src/promotion.py`,
  `src/discord_bot.py`. Problema: 1.000 combinações e validação de registros
  estão testadas, mas a leitura/publicação real depende das permissões e dos
  canais configurados. Teste: `tests/test_promotion.py`; teste manual
  controlado antes de habilitar o agendador.

## 12. Segurança e privacidade

- **[~] Segredos, dados de entrada e memória.** Arquivos:
  `src/discord_bot.py`, `src/conversation_memory.py`. Problema: token vem de
  variável de ambiente e dados sensíveis comuns são filtrados por heurística,
  mas o filtro não detecta todo dado pessoal. Próximo passo: manter tokens fora
  do código e não prometer detecção completa. Teste: casos de senha, telefone,
  endereço, URL e termos sensíveis.
- **[~] Tradução e fontes externas.** Arquivos: `src/translation.py`,
  clientes online em `src/`. Problema: perguntas/respostas em inglês e espanhol
  são enviadas ao provedor de tradução; consultas factuais enviam requisições
  às fontes correspondentes. Próximo passo: documentar compartilhamento e
  validar endpoints em ambiente com rede. Teste: mocks HTTP e verificação
  manual de conectividade, sem dados pessoais.

## 13. Desempenho e consumo de recursos

- **[~] Execução com hardware informado.** Arquivos: `src/train.py`,
  `src/retrieval.py`, `src/discord_bot.py`. Problema: treino usa CPU; busca
  percorre o corpus em memória; consultas web têm timeout, mas várias mensagens
  podem iniciar tarefas concorrentes. Próximo passo: medir antes de otimizar e
  avaliar limite de concorrência. Teste: benchmark local e teste com lote de
  mensagens simuladas.
- **[?] Uso de RX 580 e memória durante treino/execução.** Arquivos:
  `src/train.py`, `src/model.py`. Problema: nenhum benchmark foi executado no
  computador alvo e o backend PyTorch AMD no Windows não foi verificado.
  Próximo passo: medir RAM/CPU e manter CPU como caminho suportado. Teste:
  monitoramento local durante treino curto.

## 14. Testes e estabilidade

- **CONCLUÍDO E TESTADO** Suíte automatizada: 114 testes passaram após as
  alterações desta etapa. Arquivos: `tests/`. Teste:
  `python -m unittest discover -s tests`.
- **[~] Integrações reais e regressões conversacionais.** Arquivos:
  `tests/test_discord_bot.py`, `tests/test_hero_wiki.py`,
  `tests/test_jokes.py`. Estado: casos para “quem é Marcel?”, pedidos comuns de
  piada, embed e recuperação da resposta foram adicionados e passaram. Limite:
  integrações reais e reconexão continuam sem teste. Próximo passo: teste
  controlado no servidor e validação de rede. Teste: suíte completa, sem enviar
  mensagens ao Discord real.
