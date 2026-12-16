# Fontes para conversas em português brasileiro

Verificação das 20 referências compartilhadas em 15 de dezembro de 2026.
Esta é uma triagem de adequação e licença, não um parecer jurídico. Nenhum
texto dessas fontes foi copiado para o corpus do Imperium AI.

| Nº | Fonte | O que foi verificado | Decisão para este projeto |
|---:|---|---|---|
| 1 | [SemFence PT-BR Sentences](https://huggingface.co/datasets/semfence/ptbr-sentences) | O cartão informa 10.675 frases e CC BY 4.0, com atribuição. Mistura frases Common Voice CC0, frases sintéticas e templates; cada linha traz origem/licença. São frases, não pares de diálogo. | Boa referência para vocabulário e formas de pergunta, mas não foi importada; exigiria manter atribuição e metadados de origem. |
| 2 | [Atos de Fala PT-BR](https://huggingface.co/datasets/lucianfialho/atos-de-fala-ptbr-dataset) | O cartão informa CC BY 4.0 e 5.086 exemplos sintéticos anotados por trecho, com atos como pedir, perguntar e discordar. | Útil para estudar intenção e avaliar classificação; não é uma base de respostas conversacionais. Não foi importada. |
| 3 | [C-ORAL-BRASIL](https://c-oral-brasil.org/) | Corpus de fala espontânea. | A licença de redistribuição precisa ser verificada antes de usar transcrições; não foi importado. |
| 4 | [C-ORAL-BRASIL no TalkBank](https://talkbank.org/ca/access/C-ORAL-BRASIL.html) | O catálogo descreve conversas e exige citação acadêmica para usos. A página consultada não esclarece uma licença aberta para redistribuir o conteúdo. | Acesso ao corpus não equivale a permissão de copiar ou treinar; não foi importado. |
| 5 | [NCSpeech](https://ncspeech.org/datasets/pt-dialogues) | A URL apresenta uma página de produto sobre dados de fala; não foi possível confirmar nela um conjunto específico de diálogos PT-BR nem sua licença. | Referência insuficiente para integração; não foi importada. |
| 6 | [Hugging Face Datasets](https://huggingface.co/datasets) | É um catálogo/plataforma, não uma licença única nem um corpus específico. | Avaliar o cartão, a origem e a licença de cada conjunto antes de qualquer uso. |
| 7 | [Mozilla Common Voice](https://commonvoice.mozilla.org/pt/datasets) | Corpus de frases para fala/ASR; as frases do coletor usadas pelo SemFence são identificadas como CC0 1.0. Não são diálogos encadeados. | Pode ajudar em tarefas de fala, mas não resolve a necessidade de contexto conversacional. Não foi importado. |
| 8 | [CORAA](https://github.com/nilc-nlp/CORAA) | Corpus de fala/transcrição para ASR. O arquivo de licença do repositório indica CC BY-NC-ND 4.0, que restringe uso comercial e material derivado. | Não usar como corpus de diálogos do bot sem autorização específica; não foi importado. |
| 9 | [Iboruna / Projeto ALIP](https://alip.ibilce.unesp.br/) | O portal informa que o acesso completo aos bancos requer cadastro. | Não foi identificada uma licença de redistribuição na página consultada; não foi importado. |
| 10 | [Linguateca](https://www.linguateca.pt/) | Portal de recursos e corpora, não um conjunto único com licença comum. | Selecionar e verificar cada corpus individualmente; nenhum foi importado. |
| 11 | [OPUS](https://opus.nlpl.eu/) | Agrega muitos corpora; os termos variam por conjunto. Há material paralelo e legendas que não necessariamente representam conversa espontânea brasileira. | Exige verificação de licença por corpus e adequação por domínio; não foi importado. |
| 12 | [Tatoeba](https://tatoeba.org/en/downloads) | A página de downloads informa CC BY 2.0 FR para os arquivos e que parte das frases também está em CC0 1.0. São frases e traduções, não diálogos completos. | Possível uso apenas com atribuição e seleção compatível; não foi importado. |
| 13 | [Wikcionário](https://pt.wiktionary.org/) | É um dicionário colaborativo, não um corpus de diálogos. A licença e a atribuição devem ser conferidas para o conteúdo específico. | Útil para consultar vocabulário, não para fornecer respostas conversacionais prontas. Não foi importado. |
| 14 | [Wikipédia em português](https://pt.wikipedia.org/wiki/Wikip%C3%A9dia:Direitos_de_autor) | Conteúdo enciclopédico sob termos de reutilização da Wikimedia, incluindo atribuição e compartilhamento pela licença aplicável; não é conversa cotidiana. | Pode servir como referência factual, não como fonte de diálogos. Não foi importada. |
| 15 | [GitHub](https://github.com/) | Plataforma de hospedagem; a existência pública de um repositório não concede licença para seus dados. | Verificar a licença do repositório e dos arquivos separadamente; nenhum repositório foi incorporado. |
| 16 | [Tarefas de NLP no Hugging Face](https://huggingface.co/tasks/text-classification) | Página de tarefas/documentação, não um conjunto de conversas. | Material de referência técnica, não fonte de dados para o corpus. |
| 17 | [Busca por “FakeWhatsApp.Br”](https://www.google.com/search?q=FakeWhatsApp.Br+dataset) | O link é uma busca, não identifica um dataset, responsável ou licença verificável. | Não coletar mensagens privadas nem usar conjuntos sem proveniência e licença; não foi importado. |
| 18 | [UFRJ](https://www.ufrj.br/) | O link fornecido leva à página institucional, não a uma página de dados do NURC nem a seus termos de uso. | Referência insuficiente para uso de corpus; não foi importado. |
| 19 | [CoLingPB / Brazilian Portuguese speech datasets](https://lucashueda.github.io/brazilian-portuguese-speech-datasets/) | Catálogo de corpora de fala organizado por tarefas; reúne projetos diferentes e não oferece uma licença única para todos. | Consultar os termos do corpus específico antes de baixar ou misturar dados; nenhum foi importado. |
| 20 | [Brasileiras em PLN](https://brasileiraspln.com/) | Comunidade e material didático de PLN, não um corpus único de conversas. | Boa referência de pesquisa; verificar separadamente os direitos de cada material. Não foi importado. |

## Base criada para o Imperium AI

O corpus local é gerado a partir de exemplos escritos para este projeto e de
arquivos já existentes no workspace; não depende de conversas privadas,
mensagens de adolescentes ou raspagem de redes sociais. A nova parte cobre oito
categorias: saudações/despedidas, gírias, perguntas simples e complexas,
continuidade, humor/ironia, opiniões/argumentos, incerteza e mudança de assunto.

Cada categoria parte de nove pares originais e cria variações controladas de
pergunta e resposta. Isso amplia formas de reconhecimento no mecanismo de busca,
mas não significa que existam 10.975 conversas humanas independentes nem que o
modelo tenha aprendido por treinamento. O chat consulta os exemplos diretamente.
Revise as variantes e acrescente exemplos originais quando quiser melhorar a
qualidade, em vez de tratar o número de linhas como medida de inteligência.

Se uma fonte externa for adotada no futuro, registre sua licença, atribuição,
versão, URL e proveniência junto aos dados, preservando metadados por linha
quando a licença variar dentro do mesmo corpus.
