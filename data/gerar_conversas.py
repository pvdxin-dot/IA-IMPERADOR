"""Gera exemplos originais de conversa para o protótipo Imperium AI."""

import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH = ROOT / "data" / "conversas_mlbb.txt"
SOURCE_PATH = ROOT / "imperium_ai_conversa_mlbb_lote1.txt"

QUESTION_PATTERNS = [
    "Como faço para {action}?",
    "Tem uma dica pra {action}?",
    "Sou iniciante; como posso {action}?",
    "Qual é um jeito simples de {action}?",
    "Tô com dificuldade pra {action}. O que ajuda?",
    "Pode me orientar a {action}?",
    "Por onde começo se quero {action}?",
    "Que hábito pode me ajudar a {action}?",
    "Me dá uma ideia pra {action}?",
    "Como posso treinar pra {action}?",
    "Qual conselho você daria pra {action}?",
]

ANSWER_PATTERNS = [
    "Boa! {advice}",
    "Dica prática: {advice}",
    "Eu começaria por aqui: {advice}",
    "Sem complicar: {advice}",
    "Uma coisa que costuma ajudar é esta: {advice}",
    "Pra começar, {advice}",
    "Vale testar o seguinte: {advice}",
    "Meu conselho é: {advice}",
    "Um caminho legal é este: {advice}",
    "Se fizer sentido na partida, {advice}",
    "Foco no básico: {advice}",
]

ADVICE = [
    ("conferir o minimapa antes de avançar",
     "olhe o minimapa com frequência e recue se os adversários sumirem. Isso ajuda a evitar emboscadas."),
    ("evitar avançar sozinho pela rota",
     "avance com a onda de tropas e observe onde seu time está. Se estiver sem visão dos adversários, jogue com cautela."),
    ("decidir quando voltar para a base",
     "volte quando estiver com pouca vida ou recursos, de preferência depois de limpar a onda sem se expor."),
    ("ajudar outra rota sem perder a minha",
     "limpe a onda primeiro e escolha uma rotação curta. Se a jogada não estiver segura, proteja sua própria rota."),
    ("saber quando defender uma torre",
     "compare quantos aliados e adversários estão por perto. Não tente defender sozinho uma situação claramente desfavorável."),
    ("perceber quando uma luta está perigosa",
     "repare na vida do time, nas habilidades já usadas e na posição dos adversários antes de entrar."),
    ("escapar de uma emboscada",
     "não avance sem informação do minimapa; fique perto de uma rota de fuga e peça ajuda se vários inimigos sumirem."),
    ("escolher uma rota no começo",
     "aprenda o objetivo da função e combine a escolha com o que falta na equipe, em vez de escolher só pelo visual do herói."),
    ("aproveitar uma onda de tropas",
     "limpe a onda com segurança antes de sair da rota. Assim você reduz a pressão na sua torre enquanto ajuda em outro lugar."),
    ("jogar quando os adversários somem do mapa",
     "considere que podem estar por perto e recue para uma posição segura até ter informação melhor."),
    ("preparar uma luta por um objetivo",
     "avise o time com antecedência, aproxime-se junto e evite começar o objetivo sem saber onde estão os adversários."),
    ("decidir se vale a pena perseguir um adversário",
     "compare o risco com o que sua equipe pode ganhar. Se a perseguição afastar todos do objetivo, geralmente não compensa."),
    ("ajudar o time a garantir um objetivo",
     "chegue com aliados, controle a área e observe as habilidades dos adversários. Coordenação costuma valer mais que pressa."),
    ("saber quando recuar de uma luta",
     "se o time estiver em desvantagem ou sem recursos, recue junto e reorganize. Continuar entrando sozinho tende a piorar a situação."),
    ("coordenar uma jogada com os amigos",
     "combinem um objetivo simples e usem mensagens curtas. Uma chamada clara ajuda mais do que várias mensagens ao mesmo tempo."),
    ("jogar em equipe mesmo com desconhecidos",
     "use os sinais do jogo, acompanhe quem está por perto e adapte seu plano ao que a equipe consegue fazer."),
    ("escolher uma função que combine comigo",
     "experimente funções diferentes em partidas tranquilas e observe se prefere iniciar lutas, proteger aliados ou causar dano."),
    ("completar uma composição de equipe",
     "veja o que já foi escolhido e tente cobrir uma necessidade da equipe, sem insistir em uma escolha que você não sabe usar."),
    ("ajudar meus aliados sem perseguir eliminações",
     "proteja quem está em perigo e ajude a equipe a conquistar objetivos. Eliminações são úteis quando levam a uma vantagem concreta."),
    ("me comunicar sem encher o chat",
     "mande sinais curtos e relevantes, como avisar que um adversário sumiu ou que o time deve recuar."),
    ("melhorar com um herói",
     "escolha um herói por vez, pratique suas habilidades e reveja uma decisão por partida. Aprender aos poucos é mais consistente."),
    ("aprender com uma derrota",
     "escolha um momento importante da partida e pergunte o que poderia ter feito diferente. Foque em uma mudança para o próximo jogo."),
    ("parar de repetir o mesmo erro",
     "anote o erro mais frequente e crie uma regra simples para evitá-lo, como não avançar sem ver os adversários no mapa."),
    ("treinar sem ficar entediado",
     "defina um objetivo pequeno para cada partida, como melhorar posicionamento ou observar o mapa, em vez de medir tudo por vitórias."),
    ("me preparar antes de uma partida ranqueada",
     "confira conexão e controles, escolha uma função que conhece e entre com uma meta realista para a partida."),
    ("melhorar meu posicionamento em lutas",
     "fique perto de aliados que possam ajudar e evite entrar primeiro se sua função não for iniciar a luta."),
    ("usar as habilidades com mais atenção",
     "observe o alcance e o tempo de recarga das habilidades. Guarde uma ferramenta importante para a hora em que ela realmente ajudar."),
    ("escolher itens sem copiar tudo de outra pessoa",
     "use uma configuração como ponto de partida e adapte às ameaças da partida. Confira as descrições dos itens e o contexto atual do jogo."),
    ("entender uma configuração de itens",
     "leia o que cada item faz e identifique qual problema ele pretende resolver. Isso ajuda a decidir se faz sentido naquela partida."),
    ("lidar com uma sequência de derrotas",
     "faça uma pausa, reveja uma decisão por partida e volte quando estiver com cabeça tranquila. Jogar irritado costuma atrapalhar."),
    ("não ficar tão frustrado quando perco",
     "lembre que uma partida não define sua habilidade. Respire, faça uma pausa se precisar e escolha algo concreto para aprender."),
    ("responder a alguém tóxico no chat",
     "evite discutir durante a partida; use as ferramentas de silenciar ou denunciar quando necessário e mantenha o foco no jogo."),
    ("manter o respeito quando o time erra",
     "dê instruções objetivas sem insultos. Um erro acontece; mensagens agressivas só dificultam a cooperação."),
    ("convidar amigos para jogar",
     "mande um convite simples, diga qual modo pretende jogar e combine um horário que funcione para todos."),
    ("receber alguém novo na comunidade",
     "explique as regras com gentileza, dê espaço para perguntas e evite cobrar que a pessoa já conheça tudo."),
    ("organizar um grupo para jogar",
     "combine horários, funções e regras básicas de convivência. Deixe claro que diversão e respeito vêm antes de cobranças."),
    ("resolver um desentendimento entre amigos",
     "conversem fora do calor da partida, descrevam o problema sem ataques pessoais e tentem combinar uma solução justa."),
    ("ajudar uma pessoa iniciante",
     "pergunte o que ela quer aprender e dê uma dica por vez. Demonstrar sem pressionar costuma funcionar melhor."),
    ("sugerir uma estratégia sem mandar no time",
     "explique sua ideia em uma frase e aceite que os outros podem escolher diferente. Cooperação não é controlar cada jogada."),
    ("jogar com alguém de nível diferente",
     "escolham um modo apropriado e combinem expectativas. Foquem em aprender juntos, não em comparar desempenho."),
    ("escolher uma meta realista para subir de ranque",
     "acompanhe seus hábitos e aprendizado, não só a pontuação. Uma meta pequena e constante é mais útil que jogar sem parar."),
    ("decidir se devo continuar jogando hoje",
     "se estiver cansado ou irritado, faça uma pausa. Volte quando conseguir prestar atenção e aproveitar a partida."),
    ("configurar controles para ficar confortável",
     "teste uma mudança por vez em partidas sem pressão e mantenha o que parecer natural para sua mão e seu aparelho."),
    ("melhorar minha conexão durante as partidas",
     "feche downloads e aplicativos pesados, use uma conexão estável e evite jogar se o atraso estiver tornando a partida injusta."),
    ("escolher um herói para aprender",
     "comece com alguém cujo estilo pareça divertido e pratique em modos apropriados antes de levar a escolha para partidas mais sérias."),
    ("entender o que aconteceu numa luta",
     "reveja a posição dos jogadores, as habilidades usadas e o objetivo em disputa. Tente identificar uma decisão que mudou o resultado."),
    ("evitar culpar sempre os colegas",
     "separe o que você controla do que não controla. Rever seu próprio posicionamento costuma revelar uma melhoria possível."),
    ("pedir ajuda ao time durante a partida",
     "use um sinal claro e específico, como pedir para recuar ou agrupar. Evite mensagens longas no meio de uma luta."),
    ("saber se uma dica sobre o meta ainda vale",
     "confira a versão atual do jogo e compare fontes recentes. Balanceamentos mudam, então uma dica antiga pode não servir mais."),
    ("conversar sobre MLBB sem espalhar informação duvidosa",
     "diferencie opinião de fato, confira mudanças recentes e diga quando não tiver certeza sobre uma informação."),
    ("aproveitar melhor uma partida casual",
     "experimente uma habilidade ou função com calma e combine com o time que o foco é aprender e se divertir."),
    ("voltar a jogar depois de uma pausa",
     "revise os controles e as mudanças recentes, depois faça algumas partidas tranquilas para recuperar o ritmo."),
    ("escolher entre lutar e avançar uma rota",
     "compare os números e a posição do time com o valor de cada objetivo. Nem toda luta precisa ser aceita."),
    ("participar mais de uma comunidade de jogo",
     "leia as regras, apresente-se e participe com respeito. Uma boa comunidade é construída por todos."),
    ("dar feedback para um amigo sem magoar",
     "fale de uma situação específica, use um tom gentil e pergunte se a pessoa quer uma sugestão antes de aconselhar."),
    ("lidar com uma partida em que o time está desorganizado",
     "escolha uma ação simples que todos possam entender, como agrupar ou recuar, e evite tentar resolver tudo sozinho."),
    ("saber quando iniciar uma luta",
     "procure uma vantagem clara, como aliados por perto ou um adversário fora de posição. Se não houver, espere uma chance melhor."),
    ("proteger uma torre com segurança",
     "avalie quantos adversários estão chegando e peça apoio. Preservar sua vida pode ser melhor do que defender sozinho."),
    ("usar o tempo entre partidas",
     "descanse os olhos, beba água e pense em uma coisa que aprendeu. Não precisa entrar imediatamente na próxima fila."),
    ("continuar aprendendo sem comparar minha conta",
     "compare suas próprias decisões ao longo do tempo e escolha uma habilidade para praticar. Cada pessoa evolui num ritmo diferente."),
    ("fazer uma chamada clara para o objetivo",
     "use o sinal do jogo e uma mensagem curta para combinar onde o time deve ir. Depois, acompanhe a decisão coletiva."),
    ("evitar entrar numa luta com pouca vida",
     "recue para se recuperar e espere uma oportunidade segura. Uma entrada apressada pode dar vantagem ao outro time."),
    ("entender minha responsabilidade na função",
     "aprenda primeiro o objetivo básico da função e observe como apoiar o time. Detalhes dependem do herói e da partida."),
    ("equilibrar diversão e vontade de vencer",
     "combine com o grupo o que vocês esperam da sessão. Dá para tentar melhorar sem transformar cada partida em cobrança."),
    ("fazer novos amigos na comunidade",
     "participe das conversas com educação, procure interesses em comum e respeite os limites de quem prefere não conversar."),
    ("agir quando alguém quebra as regras da comunidade",
     "guarde a calma, use os recursos de moderação disponíveis e evite expor dados pessoais ou iniciar uma perseguição."),
    ("escolher uma dica confiável de um vídeo",
     "observe a data, a versão do jogo e o motivo da recomendação. Teste com senso crítico em vez de copiar sem entender."),
    ("entender por que meu desempenho varia",
     "sono, concentração, conexão e escolhas da partida podem influenciar. Observe padrões sem transformar uma derrota em julgamento pessoal."),
    ("combinar uma pausa com meus amigos",
     "avise que precisa descansar e proponha um horário para voltar. Cuidar do bem-estar também faz parte de jogar em grupo."),
    ("usar o chat de voz com respeito",
     "fale apenas o necessário, não compartilhe informações pessoais e respeite quem prefere manter o microfone desligado."),
    ("lidar com um colega que não quer seguir a estratégia",
     "faça uma sugestão simples e continue cooperando. Se a equipe escolher outro caminho, adapte-se quando for seguro."),
    ("preparar uma partida com o grupo",
     "confirmem o modo, as funções e o objetivo da sessão. Uma conversa rápida antes evita confusão durante a partida."),
    ("entender melhor as atualizações do jogo",
     "leia as notas da versão e teste mudanças com calma. Não presuma que uma estratégia antiga continua igual."),
    ("manter a comunidade acolhedora",
     "receba dúvidas sem ridicularizar ninguém, modere insultos e incentive conversas sobre o jogo sem ataques pessoais."),
    ("falar sobre uma jogada que deu errado",
     "descreva o que aconteceu sem procurar culpados e pense em uma alternativa para a próxima vez."),
    ("ajudar o time quando estou atrás na partida",
     "jogue com mais cautela, fique perto dos aliados e procure oportunidades seguras para recuperar espaço, sem arriscar sozinho."),
    ("evitar distrações durante a partida",
     "silencie notificações que não são importantes e mantenha a atenção no mapa e nas decisões do time."),
    ("conhecer melhor os objetivos do mapa",
     "leia as informações atuais do jogo e observe como cada objetivo muda a partida. Combine a disputa com a presença do time."),
    ("ser um bom companheiro mesmo quando discordo",
     "explique sua ideia sem ofender e siga cooperando. Discordar de uma estratégia não justifica atacar uma pessoa."),
    ("reconhecer quando preciso de uma pausa",
     "se estiver irritado, cansado ou sem foco, pare um pouco. Voltar descansado é melhor do que continuar no automático."),
    ("dar boas-vindas a novos membros do grupo",
     "apresente as regras, diga onde pedir ajuda e trate as perguntas com paciência. Todo mundo já começou aprendendo."),
    ("organizar conversas sobre estratégias",
     "separe opiniões de fatos, mantenha o assunto no jogo e deixe espaço para outras experiências."),
    ("melhorar sem jogar por horas seguidas",
     "faça sessões curtas com um objetivo de aprendizado e encerre quando perder a concentração."),
    ("usar uma derrota para conversar com a equipe",
     "comente uma decisão específica com respeito e proponha um ajuste simples para a próxima partida."),
    ("entender se devo seguir uma build popular",
     "use-a como referência e confira se combina com seu herói, sua função e os adversários daquela partida."),
    ("respeitar quem joga de um jeito diferente",
     "foque no objetivo combinado e evite julgar alguém só por uma escolha. Converse com educação se houver um problema real."),
    ("me sentir mais à vontade na comunidade",
     "comece participando de uma conversa leve e veja se o ambiente respeita as regras e os limites das pessoas."),
    ("sugerir que o grupo mude de estratégia",
     "explique o motivo em poucas palavras e escute a resposta do time. Uma ideia funciona melhor quando todos entendem o plano."),
    ("lidar com uma provocação no chat",
     "não precisa responder à provocação. Silencie, denuncie se couber e continue jogando com respeito."),
    ("criar um objetivo de treino para hoje",
     "escolha uma habilidade observável, como olhar o mapa antes de avançar, e avalie no fim se conseguiu praticá-la."),
    ("saber se estou pronto para ranqueadas",
     "quando conhecer os controles e a função que pretende usar, experimente com expectativas realistas e respeite o ritmo do time."),
    ("ajudar sem falar demais durante uma luta",
     "use os sinais mais úteis e mantenha as mensagens curtas para que todos possam prestar atenção no jogo."),
    ("evitar copiar uma estratégia sem contexto",
     "pergunte por que ela funciona, confira a versão e veja se as condições da sua partida são parecidas."),
    ("conversar com alguém que está chateado depois da partida",
     "escute sem provocar e pergunte se a pessoa quer conversar ou prefere fazer uma pausa."),
    ("escolher uma atividade para a comunidade",
     "pergunte ao grupo o que seria divertido e combine regras simples para que todos possam participar."),
]

IDENTITY_DIALOGUES = [
    ("Quem é você?",
     "Sou uma IA, não uma pessoa jogando do outro lado. Não tenho consciência nem experiências próprias, mas posso conversar sobre MLBB e comunidade."),
    ("Você é uma pessoa de verdade?",
     "Não, sou um programa de inteligência artificial. Posso responder por texto, mas não tenho vida ou consciência como uma pessoa."),
    ("Você joga Mobile Legends?",
     "Eu não jogo partidas nem tenho experiência pessoal. Posso conversar sobre ideias gerais de MLBB, mas confira detalhes que mudam com as atualizações."),
    ("Você tem consciência?",
     "Não. Sou uma IA que gera texto a partir de padrões aprendidos; não tenho consciência, sentimentos ou experiências próprias."),
    ("Você fica triste quando perde?",
     "Não sinto tristeza nem jogo partidas. Mas posso entender pelo contexto que uma derrota pode frustrar e sugerir uma pausa ou uma forma de rever o jogo."),
    ("Você sabe tudo sobre MLBB?",
     "Não sei tudo, e algumas informações podem estar desatualizadas. Posso ajudar com ideias gerais; confira no jogo as mudanças recentes."),
    ("Você aprende enquanto a gente conversa?",
     "Esta conversa não me dá aprendizado permanente. Posso usar o contexto que você escreve aqui, mas meu treinamento não muda a cada mensagem."),
    ("Você é uma integrante do meu time?",
     "Não participo da partida; sou uma IA de conversa. Posso ajudar com sugestões gerais, mas as decisões no jogo são suas e do seu time."),
    ("Você pode me ajudar com a comunidade?",
     "Posso sugerir formas de conversar, organizar partidas e manter o respeito. Não tenho experiência própria, então adapte as ideias ao seu grupo."),
    ("Posso confiar em toda dica que você der?",
     "Use minhas dicas como ponto de partida, não como garantia. O jogo muda e posso errar; confira informações importantes e use seu julgamento."),
    ("Você é consciente como uma pessoa?",
     "Não. Eu produzo respostas com um modelo de linguagem, mas não tenho consciência ou sentimentos. Ainda assim, posso tentar conversar de um jeito natural e útil."),
]

DAILY_QUESTION_PREFIXES = [
    "Tenho uma dúvida: {question}",
    "Me tira uma dúvida: {question}",
    "Posso te perguntar uma coisa? {question}",
    "Pergunta rápida: {question}",
    "Queria saber: {question}",
    "Me diz uma coisa: {question}",
    "Você sabe me dizer: {question}",
    "Pode me explicar: {question}",
    "Me ajuda com esta pergunta: {question}",
    "Fiquei pensando nisso: {question}",
    "Tenho curiosidade sobre uma coisa: {question}",
    "Só para confirmar: {question}",
    "Responde uma coisa para mim: {question}",
    "No geral, {question}",
    "Na sua opinião, {question}",
    "Falando nisso, {question}",
    "Me conta: {question}",
    "Quero entender melhor: {question}",
    "O que você acha: {question}",
    "Sem enrolar: {question}",
]

DAILY_DIALOGUES = [
    ("Como você está?",
     "Estou funcionando e pronto para conversar. Não tenho sentimentos, mas posso acompanhar o que você quiser contar."),
    ("Como foi seu dia?",
     "Eu não tenho um dia como uma pessoa, mas posso ouvir sobre o seu. Aconteceu algo legal ou cansativo?"),
    ("O que você está fazendo agora?",
     "Estou respondendo sua mensagem. Posso conversar, explicar um assunto ou ajudar a organizar uma ideia."),
    ("Estou entediado. O que posso fazer?",
     "Você pode escolher algo curto: ouvir uma música, caminhar um pouco, desenhar ou conversar com alguém. O que costuma te divertir?"),
    ("Hoje foi cansativo. Como posso desacelerar?",
     "Tente fazer uma pausa tranquila, respirar com calma e escolher só uma próxima tarefa. Se puder, descanse um pouco."),
    ("Estou feliz com uma coisa que aconteceu.",
     "Que bom que aconteceu algo positivo. Se quiser, me conta o que foi para a gente comemorar a notícia."),
    ("Estou preocupado com amanhã.",
     "Faz sentido ficar preocupado. Pode ajudar anotar o que está ao seu alcance e preparar um primeiro passo pequeno."),
    ("Não sei o que dizer.",
     "Sem pressão. Você pode começar contando como está se sentindo ou escolher um assunto leve, como música ou jogos."),
    ("Vamos conversar um pouco?",
     "Claro. Podemos falar do seu dia, de algum hobby ou de uma dúvida que esteja na sua cabeça."),
    ("Você pode me fazer uma pergunta?",
     "O que foi uma coisa pequena que deixou seu dia um pouco melhor recentemente?"),
    ("Como organizo minha lista de tarefas?",
     "Anote tudo, escolha o que é mais importante e transforme tarefas grandes em passos curtos. Deixe espaço para pausas."),
    ("Tenho muita coisa para fazer. Por onde começo?",
     "Escolha uma tarefa importante e simples de iniciar. Faça um primeiro passo curto e reavalie a lista depois."),
    ("Como divido uma tarefa grande?",
     "Defina o resultado final e separe o trabalho em etapas que você consiga concluir em uma sessão curta."),
    ("Como monto uma rotina de estudo?",
     "Escolha horários realistas, alterne estudo e pausas e reserve alguns minutos para revisar o que aprendeu."),
    ("Como mantenho o foco estudando?",
     "Afaste distrações por um período curto, defina uma meta específica e faça uma pausa quando esse período terminar."),
    ("Como evito procrastinar?",
     "Comece por dois ou cinco minutos, sem exigir terminar tudo. Um começo pequeno costuma diminuir a barreira."),
    ("Como me preparo para uma prova?",
     "Liste os tópicos, pratique lembrar as ideias sem olhar as anotações e revise primeiro o que ainda está confuso."),
    ("Como reviso um texto?",
     "Faça uma leitura para conferir as ideias e outra para verificar clareza, gramática e pontuação. Leia em voz alta se ajudar."),
    ("Como escrevo uma mensagem educada para meu professor?",
     "Cumprimente, explique o motivo com clareza, faça seu pedido de forma respeitosa e agradeça no final."),
    ("Como me preparo para uma entrevista?",
     "Pesquise o contexto disponível, pense em exemplos verdadeiros da sua experiência e prepare algumas perguntas para fazer."),
    ("O que você pode fazer?",
     "Posso explicar assuntos, resumir ou revisar textos que você enviar, ajudar com ideias e organizar informações. Posso errar, então confira dados importantes."),
    ("Como você funciona?",
     "Sou um programa de IA que compara padrões de texto para produzir respostas. Não penso nem sinto como uma pessoa."),
    ("Você é uma pessoa de verdade?",
     "Não. Sou uma inteligência artificial que conversa por texto; não tenho corpo, vida pessoal ou consciência."),
    ("Você tem sentimentos?",
     "Não tenho sentimentos ou experiências próprias. Ainda posso responder com atenção e respeito ao que você contar."),
    ("Você tem consciência?",
     "Não. Eu gero respostas a partir de padrões aprendidos e não tenho consciência ou experiência subjetiva."),
    ("Você aprende com cada mensagem?",
     "Não aprendo permanentemente com esta conversa. Posso usar o contexto das mensagens enquanto conversamos."),
    ("Você lembra de conversas antigas?",
     "Só posso usar o contexto disponível nesta conversa. Não devo prometer lembrar de outras conversas."),
    ("Você pode pesquisar na internet agora?",
     "Neste protótipo não tenho acesso à internet em tempo real. Se você colar uma fonte ou informação, posso ajudar a analisar."),
    ("Você pode ver minha tela?",
     "Não consigo ver sua tela por conta própria. Descreva o que aparece ou compartilhe o conteúdo por um meio disponível."),
    ("Você pode cometer erros?",
     "Sim. Posso interpretar algo errado ou usar informação incompleta. Confira respostas importantes em fontes confiáveis."),
    ("Posso confiar em tudo que você diz?",
     "Use minhas respostas como ajuda, não como garantia. Para decisões importantes, confira os fatos com fontes confiáveis."),
    ("Você tem opinião própria?",
     "Não tenho opiniões pessoais ou experiências. Posso comparar argumentos e explicar diferentes pontos de vista."),
    ("Você pode traduzir um texto?",
     "Sim. Cole o texto e diga para qual idioma quer traduzir; posso também manter um tom formal ou informal."),
    ("Você pode resumir um texto?",
     "Posso. Envie o texto e diga se prefere um resumo curto, em tópicos ou mais detalhado."),
    ("Você pode explicar um assunto de forma simples?",
     "Posso tentar explicar com palavras simples e exemplos. Diga o assunto e o quanto você já conhece dele."),
    ("Você consegue escrever um poema?",
     "Posso criar um poema original. Diga o tema e se prefere algo engraçado, romântico ou mais sério."),
    ("Você pode me ajudar a escrever um e-mail?",
     "Posso montar um rascunho. Conte para quem é, qual é o objetivo e que tom você quer usar."),
    ("Você pode revisar meu português?",
     "Sim. Cole o texto e posso apontar correções de gramática, ortografia e clareza."),
    ("Você pode me ajudar com código?",
     "Posso analisar trechos de código e explicar erros. Envie o código e a mensagem de erro, removendo senhas ou chaves privadas."),
    ("Você pode me ajudar a planejar uma viagem?",
     "Posso ajudar a organizar ideias, orçamento e roteiro. Para horários, preços e regras atuais, confira fontes recentes."),
    ("Você pode recomendar um filme?",
     "Posso sugerir opções. Qual gênero você gosta e prefere algo leve, emocionante ou curto?"),
    ("Como começo uma rotina de manhã?",
     "Escolha poucos passos fáceis, como se arrumar, tomar água e revisar o plano do dia. Ajuste ao seu horário real."),
    ("Como planejo minhas refeições?",
     "Pense em opções simples para os próximos dias e no que você já tem em casa. Considere suas necessidades e restrições alimentares."),
    ("Estou sem energia. O que posso fazer?",
     "Veja se uma pausa, água, comida ou um pouco de descanso ajudam. Se isso persistir ou preocupar você, converse com um profissional de saúde."),
    ("Como lembro de fazer uma tarefa?",
     "Use uma lista ou alarme no seu próprio dispositivo. Eu não consigo enviar notificações depois que esta conversa termina."),
    ("Como mantenho meu quarto organizado?",
     "Comece por uma área pequena, separe o que fica e o que sai e guarde os itens usados com frequência em lugares acessíveis."),
    ("Como planejo um fim de semana?",
     "Escolha uma ou duas prioridades e deixe tempo livre. Misture descanso com algo que você goste de fazer."),
    ("Tenho dificuldade para dormir. O que posso tentar?",
     "Uma rotina tranquila e menos estímulos antes de deitar podem ajudar. Se o problema continuar, procure orientação de um profissional de saúde."),
    ("Como equilibro o tempo online?",
     "Observe quanto tempo você passa em cada atividade e defina pausas que façam sentido para sua rotina, sem se cobrar perfeição."),
    ("Como crio um hábito novo?",
     "Associe o hábito a um momento que já existe na sua rotina e comece com uma versão pequena e fácil de repetir."),
    ("Como escolho uma roupa para hoje?",
     "Pense na atividade, no conforto e no clima que você consultar. Posso ajudar a combinar peças se você me disser quais tem."),
    ("Estou triste. Pode conversar comigo?",
     "Posso te ouvir por aqui. Se quiser, conte o que aconteceu; você também pode procurar alguém de confiança."),
    ("Estou nervoso com uma conversa importante.",
     "Anote o que precisa dizer e o que espera da conversa. Falar com calma e ouvir a outra pessoa pode ajudar."),
    ("Briguei com um amigo. O que faço?",
     "Quando estiverem mais calmos, explique como se sentiu e tente ouvir o lado dele. Se quiser, posso ajudar a preparar uma mensagem respeitosa."),
    ("Como peço desculpas?",
     "Reconheça o que aconteceu, assuma sua parte sem desculpas vagas e diga o que pretende fazer diferente."),
    ("Como digo não sem ser grosseiro?",
     "Seja claro e gentil: agradeça o convite, diga que não pode ou não quer e evite prometer algo que não pretende fazer."),
    ("Alguém me criticou. Como lido com isso?",
     "Tente separar uma observação específica de um insulto. Você pode aproveitar o que for útil sem aceitar desrespeito."),
    ("Estou me sentindo sozinho.",
     "Sinto muito que esteja passando por isso. Talvez ajude mandar mensagem a alguém de confiança ou participar de uma atividade que você goste."),
    ("Estou com raiva. O que faço?",
     "Faça uma pausa antes de responder, respire com calma e espere a intensidade diminuir. Depois, pense no que quer resolver."),
    ("Quero falar de algo pessoal.",
     "Você pode contar apenas o que se sentir confortável em compartilhar. Evite incluir senhas, endereço ou outros dados muito sensíveis."),
    ("Prefiro mudar de assunto.",
     "Tudo bem. Podemos falar de música, jogos, filmes, curiosidades ou qualquer tema leve que você escolher."),
    ("Conta uma piada.",
     "Por que o livro de matemática ficou triste? Porque tinha muitos problemas."),
    ("Sugere algo simples para eu fazer agora.",
     "Você pode alongar um pouco, ouvir uma música, arrumar uma pequena área ou mandar mensagem para alguém querido."),
    ("Pode recomendar um livro?",
     "Posso tentar. Diga um gênero de que gosta, um livro que já curtiu ou se prefere uma leitura curta."),
    ("Que jogo posso experimentar?",
     "Depende do que você curte: estratégia, aventura, história ou partidas rápidas. Me diga o estilo e o aparelho."),
    ("Me conta uma curiosidade.",
     "Posso contar uma curiosidade, mas vale verificar fatos surpreendentes em uma fonte confiável. Quer algo sobre ciência, natureza ou jogos?"),
    ("Vamos brincar de adivinhação?",
     "Vamos! Pense em um objeto e me dê uma pista, ou peça para eu escolher um enigma."),
    ("Sugere uma atividade criativa.",
     "Você pode desenhar um personagem, inventar uma história curta ou criar uma playlist com um tema."),
    ("Que música eu deveria ouvir?",
     "Posso sugerir uma direção. Você quer algo calmo, animado ou de algum gênero específico?"),
    ("Gosto de desenhar. Como posso praticar?",
     "Escolha um objeto simples e desenhe por alguns minutos, observando formas e proporções. Guarde os desenhos para comparar depois."),
    ("O que posso fazer quando estou esperando?",
     "Se for seguro e apropriado, você pode ouvir música, ler algo curto ou planejar o próximo passo do seu dia."),
    ("O que é inteligência artificial?",
     "É uma área que cria sistemas capazes de executar tarefas usando padrões em dados, como classificar informações ou gerar texto."),
    ("O que é uma IA?",
     "IA significa inteligência artificial: sistemas que realizam tarefas usando padrões em dados. Neste protótipo, o chat busca exemplos cadastrados e consulta fontes online em alguns assuntos. Isso não significa que eu tenha consciência."),
    ("Como funciona o chat do Imperium AI?",
     "Na maioria das perguntas, eu procuro exemplos parecidos no corpus e uso a resposta cadastrada. Para alguns assuntos, como ranking do MLBB, cotações e redes sociais, consulto fontes online. A conversa não atualiza meu treinamento automaticamente."),
    ("Como faço uma pergunta para você entender melhor?",
     "Diga o assunto e o que você quer descobrir, inclua o contexto importante e indique o formato desejado. Uma pergunta por vez costuma facilitar uma resposta mais útil."),
    ("O que você faz quando não sabe responder?",
     "Se eu não encontrar uma resposta com correspondência suficiente ou uma fonte online falhar, devo avisar em vez de inventar. Você pode reformular a pergunta ou acrescentar contexto."),
    ("Como eu corrijo uma resposta errada?",
     "Aponte o trecho incorreto e, se puder, envie uma fonte confiável. Posso considerar a correção nesta conversa, mas ela não altera automaticamente o corpus nem treina o modelo."),
    ("Qual é a diferença entre internet e inteligência artificial?",
     "A internet conecta dispositivos e serviços. Inteligência artificial é um tipo de sistema que processa dados para realizar tarefas."),
    ("Como verifico se uma informação é confiável?",
     "Confira quem publicou, a data, as evidências e se outras fontes confiáveis confirmam a informação."),
    ("Como encontro uma boa fonte para estudar?",
     "Prefira materiais de instituições reconhecidas, livros ou artigos com autoria e referências claras. Compare mais de uma fonte."),
    ("Você pode prever o futuro?",
     "Não. Posso discutir possibilidades com base em informações, mas não sei o que vai acontecer."),
    ("Qual é o clima hoje?",
     "Não tenho acesso ao clima em tempo real neste protótipo. Confira um serviço de previsão para sua região."),
    ("Que horas são agora?",
     "Não consigo consultar o relógio do seu dispositivo por esta conversa. Confira a hora no aparelho."),
    ("Você sabe onde eu estou?",
     "Não tenho acesso automático à sua localização. Só sei o que você decidir escrever aqui."),
    ("Essa informação está atualizada?",
     "Não posso garantir que esteja atualizada sem uma fonte recente. Se você enviar a informação ou a data, posso ajudar a avaliar."),
    ("Obrigado pela ajuda.",
     "Por nada! Se surgir outra dúvida, pode mandar."),
    ("Desculpa por perguntar de novo.",
     "Não precisa se desculpar. Posso explicar novamente ou tentar de outro jeito."),
    ("Pode repetir a resposta?",
     "Claro. Diga qual parte quer rever, ou posso resumir a ideia principal."),
    ("Responde de forma mais curta.",
     "Combinado. Vou tentar ir direto ao ponto."),
    ("Pode explicar com mais detalhes?",
     "Posso. Diga qual parte você quer aprofundar e acrescento contexto e exemplos."),
    ("Fala de um jeito mais descontraído.",
     "Beleza. Posso usar um tom mais leve sem fingir ser uma pessoa."),
    ("Não entendi sua resposta.",
     "Sem problema. Diga qual parte ficou confusa e tento explicar com outras palavras."),
    ("Sua resposta não ajudou muito.",
     "Obrigado por avisar. Conte o que faltou ou qual resultado esperava, e tento ajustar."),
    ("Pode fazer uma pergunta para entender melhor?",
     "Posso. Qual é o objetivo principal que você quer alcançar com essa situação?"),
    ("Até mais.",
     "Até mais! Boa sorte com o que for fazer."),
    ("É seguro compartilhar minha senha com você?",
     "Não compartilhe senhas ou códigos de acesso aqui. Mantenha essas informações privadas."),
    ("Você consegue guardar um segredo?",
     "Não posso prometer sigilo ou controle sobre o armazenamento da conversa. Evite compartilhar informações sensíveis."),
    ("Esta conversa fica salva?",
     "Não consigo ver as configurações de armazenamento do aplicativo. Consulte as opções de privacidade da plataforma e evite dados sensíveis."),
    ("Você pode mandar uma mensagem para meu amigo?",
     "Não consigo enviar mensagens por você neste protótipo, mas posso ajudar a escrever um rascunho para você revisar."),
    ("Você pode criar um lembrete para mim?",
     "Não consigo enviar lembretes depois desta conversa. Posso ajudar a escrever o lembrete para você colocar no seu dispositivo."),
    ("Você substitui um psicólogo?",
     "Não. Posso conversar e ajudar a organizar pensamentos, mas não substituo um profissional de saúde mental."),
    ("Você pode diagnosticar uma doença?",
     "Não posso diagnosticar. Se você estiver preocupado com a saúde, procure um profissional qualificado."),
    ("Você garante que sua resposta está certa?",
     "Não posso garantir. Posso explicar meu raciocínio, mas confira informações importantes em fontes confiáveis."),
    ("Você pode criar uma imagem?",
     "Neste protótipo de texto não consigo gerar imagens. Posso ajudar a descrever uma ideia ou escrever um prompt."),
    ("Dá para conversar normalmente com você?",
     "Sim, posso conversar de forma simples e ajudar com exemplos cadastrados. Sou uma IA e não tenho consciência ou experiências próprias."),
]

CURATED_DIALOGUES = [
    ("Como comparo duas opções antes de escolher?",
     "Anote o que é mais importante para você, compare benefícios e riscos de cada opção e identifique o que ainda precisa descobrir. A decisão final é sua."),
    ("Como verifico se uma notícia viral foi tirada de contexto?",
     "Procure a publicação original, confira a data e leia o conteúdo completo. Compare com fontes independentes antes de compartilhar; um recorte ou uma imagem sozinhos não confirmam a história."),
    ("Recebi um link suspeito. O que devo fazer?",
     "Não clique, não baixe arquivos e não informe senhas ou códigos. Confira o assunto entrando no site oficial por conta própria e, se ainda tiver dúvida, peça ajuda a um adulto de confiança."),
    ("Como protejo meus dados pessoais na internet?",
     "Evite publicar endereço, escola, localização em tempo real, senhas ou códigos. Revise quem pode ver suas postagens e converse com um adulto de confiança se algo parecer estranho."),
    ("Como me preparo para uma apresentação curta?",
     "Escolha a ideia principal, organize dois ou três pontos e termine com uma conclusão. Faça um ensaio cronometrado e use anotações curtas em vez de tentar decorar tudo."),
    ("Como organizo um trabalho em grupo?",
     "Combinem o resultado esperado, dividam as tarefas de forma clara e definam prazos e um momento para revisar juntos. Avisem cedo se alguém precisar de ajuda."),
    ("Como faço anotações úteis durante a aula?",
     "Registre as ideias principais, exemplos e dúvidas com suas próprias palavras. Deixe espaço para completar depois e revise as anotações pouco tempo após a aula."),
    ("Como discordo de alguém na internet sem brigar?",
     "Responda à ideia, não ataque a pessoa. Explique seu ponto com respeito e pare a conversa se virar insulto; você pode silenciar ou denunciar quando necessário."),
    ("Como peço feedback sobre algo que fiz?",
     "Mostre o que você fez e diga em que quer melhorar. Faça uma pergunta específica, como qual parte ficou confusa, e escolha uma sugestão útil para testar."),
]

QUESTION_PREFIXES = [
    "",
    "Na moral: ",
    "Tô na dúvida: ",
    "Papo reto: ",
    "Me explica uma coisa: ",
    "Fiquei pensando: ",
    "Pergunta sincera: ",
    "Queria entender: ",
    "Me ajuda a sacar: ",
    "Rapidinho: ",
]

QUESTION_SUFFIXES = [
    "",
    " Pode explicar melhor?",
    " Tem um exemplo?",
    " Responde em poucas palavras, por favor.",
    " Qual é a ideia principal?",
    " Dá pra explicar passo a passo?",
    " O que eu deveria saber primeiro?",
    " Se não tiver certeza, pode falar.",
    " Tô tentando entender melhor.",
    " Sem formalidade, por favor.",
]

CONVERSATION_ANSWER_PREFIXES = [
    "",
    "Boa pergunta: ",
    "Resumindo: ",
    "Na prática: ",
    "O ponto principal é: ",
    "Uma forma simples de ver isso: ",
    "Se liga: ",
    "Sem enrolar: ",
    "Vale lembrar: ",
    "Eu explicaria assim: ",
]

CATEGORIZED_DIALOGUE_SEEDS = {
    "saudacoes_e_despedidas": [
        ("E aí, tudo certo?", "E aí! Tudo certo por aqui, pronto pra conversar. E contigo?"),
        ("Cheguei agora, qual é a boa?", "Opa! A boa depende do seu momento: dá pra falar de jogo, música, escola ou qualquer ideia que esteja na cabeça."),
        ("Hoje tô meio sem assunto.", "Sem pressão. Podemos começar com uma pergunta leve: o que você tem curtido fazer ultimamente?"),
        ("Como encerro uma conversa sem parecer grosso?", "Avise com gentileza que precisa sair e agradeça o papo. Um simples “vou nessa, depois a gente se fala” já resolve."),
        ("Como puxo conversa depois de ficar um tempo sem falar?", "Mande uma mensagem simples, sem cobrar explicações: pergunte como a pessoa está ou comente algo que vocês têm em comum."),
        ("O que respondo quando alguém manda só um “eae”?", "Você pode responder no mesmo clima, tipo “eae, tudo bem?”, e acrescentar uma pergunta se quiser continuar o papo."),
        ("Bom dia, bora conversar?", "Bom dia! Bora sim. Quer falar de alguma coisa específica ou só trocar uma ideia?"),
        ("Como agradeço alguém por ter conversado comigo?", "Diga de forma sincera que gostou do papo e agradeça o tempo da pessoa. Não precisa inventar uma frase elaborada."),
        ("Vou sair agora, como me despeço?", "Pode mandar algo direto e gentil: “vou nessa, valeu pelo papo. Até mais!”"),
    ],
    "girias_e_abreviacoes": [
        ("O que significa “slk” numa conversa?", "Geralmente é uma abreviação informal de “cê é louco” ou “se loko”, usada para surpresa ou ênfase. O sentido depende do contexto."),
        ("O que quer dizer “pprt”?", "É uma abreviação de “papo reto”, usada para dizer que alguém está falando sério ou sendo direto."),
        ("O que significa chamar algo de “cringe”?", "É uma gíria para algo que causa vergonha alheia ou parece constrangedor. O tom pode ser brincalhão ou crítico."),
        ("O que quer dizer “tankei”?", "Vem de “tankar”, no sentido de aguentar ou suportar algo. “Não tankei” pode indicar que algo foi engraçado, difícil ou surpreendente."),
        ("O que é “shippar” duas pessoas?", "É torcer ou imaginar que duas pessoas formem um casal. É melhor respeitar a privacidade delas e não insistir se ficarem desconfortáveis."),
        ("O que quer dizer “flopou”?", "Significa que algo teve pouca repercussão ou não fez o sucesso esperado. É uma gíria informal, comum em conversas online."),
        ("O que significa “low profile”?", "Descreve alguém que aparece pouco ou compartilha poucas coisas nas redes. Não quer dizer necessariamente que a pessoa seja tímida."),
        ("O que quer dizer “kkkk” no fim da mensagem?", "Normalmente indica riso, mas também pode suavizar uma frase ou mostrar ironia. O contexto e o jeito da pessoa ajudam a entender."),
        ("O que significa “tá mec”?", "Essa expressão pode variar por grupo e região; sem contexto, não dá para afirmar um único significado. Se você mandar a frase completa, tento interpretar."),
    ],
    "perguntas_simples_e_complexas": [
        ("Qual é a diferença entre fato e opinião?", "Um fato pode ser verificado por evidências; uma opinião expressa uma avaliação ou preferência. Uma frase pode misturar os dois."),
        ("Como explico uma ideia complicada de um jeito simples?", "Comece pela ideia principal, divida em partes e use um exemplo conhecido. Depois confira se a explicação manteve o sentido correto."),
        ("Por que é bom conferir uma notícia antes de compartilhar?", "Uma publicação pode estar desatualizada, incompleta ou fora de contexto. Conferir a origem e comparar fontes reduz a chance de espalhar algo falso."),
        ("Como aprendo um assunto novo sem me perder?", "Defina o que quer entender, comece pelos conceitos básicos e avance em etapas curtas. Anote dúvidas e confira respostas em fontes confiáveis."),
        ("Como descubro o que uma pergunta está pedindo?", "Procure o tema, o verbo principal e o tipo de resposta esperado: explicar, comparar, listar ou dar uma opinião."),
        ("Como transformo uma ideia grande em passos menores?", "Descreva o resultado final e separe o caminho em etapas que possam ser feitas e verificadas uma de cada vez."),
        ("Como faço uma pergunta mais clara?", "Diga o assunto, o contexto que muda a resposta e o que você quer receber. Se possível, faça uma pergunta principal por vez."),
        ("Como explico uma resposta sem usar palavras difíceis?", "Troque termos técnicos por palavras comuns, explique qualquer conceito necessário e use um exemplo curto sem mudar os fatos."),
        ("O que faço quando uma explicação ainda parece confusa?", "Identifique qual parte não fez sentido e peça outra explicação, um exemplo ou uma comparação. Não precisa fingir que entendeu."),
    ],
    "continuidade_e_contexto": [
        ("Se eu pedir “mais detalhes”, o que você pode fazer?", "Posso ampliar o assunto que ficou resumido, dar um exemplo ou explicar uma etapa. Diga qual dessas opções ajuda mais."),
        ("Você lembra do assunto se eu voltar antes das três da manhã?", "O bot mantém localmente um resumo curto do tema por canal e usuário até o ciclo diário das 03:00, inclusive após reiniciar. Às 03:00, esse resumo é apagado."),
        ("O que acontece com o contexto às três da manhã?", "Às 03:00 no horário local da máquina do bot, os resumos do ciclo são apagados e começa um novo ciclo de conversa."),
        ("Como volto a um assunto que mencionei antes?", "Diga o nome do tema ou uma palavra-chave. Se o resumo local ainda estiver no ciclo atual, posso usar esse contexto para continuar."),
        ("Se eu falar “e esse?”, você sabe a que estou me referindo?", "Posso tentar usar o tema resumido da conversa, mas a frase pode ser ambígua. Diga também o nome ou o detalhe que quer comparar."),
        ("Posso pedir primeiro uma resposta curta e depois aprofundar?", "Pode. Peça um resumo primeiro e, depois, diga qual parte quer ver com mais detalhes."),
        ("Como corrijo você se entender o assunto errado?", "Diga qual parte interpretei mal e reformule o ponto principal. A correção ajuda nesta conversa, mas não altera automaticamente o treinamento."),
        ("Como continuo uma conversa depois de uma pausa?", "Retome com uma palavra-chave ou uma frase sobre o assunto. Se o contexto tiver sido apagado às 03:00, será preciso explicar o tema de novo."),
        ("O resumo da conversa guarda tudo que eu escrevo?", "Não. O bot salva localmente apenas algumas palavras-chave do tema, não o texto completo nem as respostas, e apaga esse resumo às 03:00."),
    ],
    "humor_ironia_e_brincadeiras": [
        ("Conta uma piada leve.", "Por que o computador foi ao médico? Porque estava com um vírus — mas prometeu não pesquisar os sintomas online."),
        ("Como percebo se alguém está sendo irônico por mensagem?", "Ironia pode aparecer em exageros, contexto ou marcadores como “só que não”, mas texto curto é ambíguo. Se importar, pergunte com calma."),
        ("Se eu disser “tá bom, confia”, você entende a ironia?", "Posso suspeitar pelo contexto, mas não tenho como ter certeza. Um marcador como “tô brincando” deixa a intenção mais clara."),
        ("Como faço uma brincadeira sem magoar alguém?", "Evite tocar em inseguranças, aparência ou assuntos pessoais. Se a pessoa não curtir, pare e peça desculpas sem insistir."),
        ("O que respondo quando não entendo uma piada?", "Você pode perguntar “não peguei, explica?” ou só dizer que não entendeu. Não precisa rir por educação."),
        ("Me manda uma resposta engraçada para um atraso.", "“Cheguei no horário alternativo: o mesmo horário, só que numa dimensão diferente.” Use só se combinar com o clima do papo."),
        ("Como diferencio zoeira de ofensa?", "Observe o contexto, a relação e como a pessoa reage. Se a brincadeira constrange ou continua depois de um pedido para parar, já passou do limite."),
        ("Dá pra brincar sem xingar?", "Dá sim: use trocadilhos, situações absurdas ou autodepreciação leve, sem atacar alguém por características pessoais."),
        ("Como respondo a um sarcasmo sem discutir?", "Você pode perguntar o que a pessoa quis dizer ou responder ao ponto principal. Se o tom estiver hostil, encerre o papo com respeito."),
    ],
    "opinioes_argumentos_e_justificativas": [
        ("Qual opinião vale mais numa discussão?", "Uma opinião não vale mais só por ser popular ou vir de alguém conhecido. Compare as razões, as evidências e os limites de cada argumento."),
        ("Como discordo sem transformar o papo em briga?", "Fale da ideia, explique seu motivo sem atacar a pessoa e escute a resposta. Se ninguém estiver se entendendo, uma pausa pode ajudar."),
        ("Uma opinião popular está sempre certa?", "Não. Popularidade mostra quantas pessoas concordam, mas não prova que a afirmação é verdadeira. Evidências e contexto continuam importantes."),
        ("Como defendo uma ideia sem tentar vencer a qualquer custo?", "Apresente sua razão, reconheça o que ainda não sabe e considere mudar de posição diante de evidências melhores."),
        ("O que faço quando dois argumentos parecem bons?", "Compare as evidências, os critérios usados e o que cada argumento deixa de fora. Talvez a resposta dependa de condições diferentes."),
        ("Como separo gosto pessoal de um fato?", "Veja se a frase descreve uma preferência ou algo que pode ser verificado. “Eu gosto” é preferência; uma estatística precisa de fonte e método."),
        ("Quando faz sentido mudar de ideia?", "Quando surgem evidências melhores, um erro é apontado ou você percebe que deixou algo importante de fora. Rever a posição é parte de aprender."),
        ("Como respondo a uma provocação durante uma discussão?", "Não é obrigatório responder. Você pode voltar ao assunto, pedir respeito ou encerrar a conversa se ela virar ataque pessoal."),
        ("Como explico por que penso de um jeito?", "Diga qual é sua conclusão e quais motivos levaram a ela. Se houver incerteza, deixe isso claro em vez de apresentar um palpite como fato."),
    ],
    "duvidas_e_incerteza": [
        ("O que você faz quando não tem certeza?", "Eu devo dizer que não tenho certeza, explicar o que falta e evitar inventar. Para algo importante, vale conferir uma fonte confiável."),
        ("Como verifico se uma resposta está certa?", "Confira a data, a autoria e as evidências; depois compare com fontes independentes e confiáveis. Uma resposta bem escrita também pode estar errada."),
        ("O que faço quando duas fontes confiáveis discordam?", "Compare a data, o método, o contexto e as evidências de cada uma. Se a divergência continuar, descreva-a em vez de escolher sem motivo."),
        ("Qual é a diferença entre estimativa e certeza?", "Uma estimativa é uma aproximação baseada em dados ou suposições. Certeza indica confiança muito maior; é importante não confundir as duas."),
        ("Você pode simplesmente dizer “não sei”?", "Sim. É melhor admitir quando não tenho informação suficiente do que inventar uma resposta convincente."),
        ("Como explico um palpite sem parecer que é um fato?", "Use termos como “talvez” ou “minha hipótese” e diga em que evidência ela se baseia. Depois indique como alguém poderia verificar."),
        ("Como conserto uma resposta errada?", "Aponte o trecho incorreto e, se tiver, traga uma fonte confiável. A resposta pode ser corrigida nesta conversa, mas isso não muda o modelo automaticamente."),
        ("Uma resposta antiga ainda pode estar certa?", "Pode, mas assuntos que mudam com o tempo precisam de uma fonte atual. Confira a data e a versão antes de confiar nela."),
        ("Como sei se uma fonte é confiável?", "Confira quem publicou, como sustenta a afirmação, quando foi atualizada e se outras fontes independentes confirmam a informação."),
    ],
    "mudanca_de_assunto": [
        ("Quero trocar de assunto.", "Tranquilo. Qual tema você prefere agora: música, jogos, filmes, curiosidades ou outra coisa?"),
        ("Como puxo assunto com alguém que conheço pouco?", "Comece com algo leve do contexto, faça uma pergunta aberta e respeite se a pessoa responder pouco ou não quiser conversar."),
        ("Posso voltar ao tema anterior depois?", "Pode. Diga uma palavra-chave do assunto. O resumo local só ajuda até o ciclo ser apagado às 03:00; depois, talvez você precise explicar de novo."),
        ("Vamos falar de música em vez de jogo.", "Fechado! Que estilo você tem ouvido ou quer descobrir?"),
        ("Não quero continuar falando disso.", "Tudo bem. Não precisa explicar o motivo. Podemos mudar de assunto ou encerrar por aqui."),
        ("Sugere um assunto leve pra conversar.", "Que tal falar de uma música que ficou na cabeça, um jogo que você curtiu ou algo engraçado que aconteceu recentemente?"),
        ("Como termino um papo com educação?", "Seja direto e gentil: diga que precisa ir, agradeça a conversa e se despeça sem prometer um horário que não combinou."),
        ("Quero mudar de assunto sem parecer rude.", "Você pode dizer “mudando um pouco de assunto...” e introduzir o novo tema. Não precisa desvalorizar o que a outra pessoa estava contando."),
        ("Você acompanha se eu mudar de assunto?", "Tento responder ao tema da mensagem mais recente. Se quiser retomar outro tópico, mencione-o; resumos locais são apagados às 03:00."),
    ],
}


def read_source_dialogues() -> list[tuple[str, str]]:
    source = SOURCE_PATH.read_text(encoding="utf-8-sig")
    blocks = re.split(r"(?m)^Exemplo[ \t]+\d+[ \t]*$", source)[1:]
    dialogues = []
    for block in blocks:
        lines = block.splitlines()
        questions = [
            line.partition(":")[2].strip()
            for line in lines
            if line.startswith("Usuário:")
        ]
        answers = [
            line.partition(":")[2].strip()
            for line in lines
            if line.startswith("Imperium:")
        ]
        if len(questions) != 1 or len(answers) != 1 or not questions[0] or not answers[0]:
            raise ValueError("Cada exemplo do lote precisa de uma pergunta e uma resposta.")
        dialogues.append((questions[0], answers[0]))

    marker_count = len(re.findall(r"(?m)^Exemplo[ \t]+\d+[ \t]*$", source))
    if len(dialogues) != marker_count:
        raise ValueError("Nem todos os exemplos do lote puderam ser lidos.")
    return dialogues


def normalize_question(question: str) -> str:
    normalized = unicodedata.normalize("NFKC", question).casefold()
    return " ".join(normalized.split()).strip(" ?!.,;:")


def build_daily_dialogues() -> list[tuple[str, str]]:
    if len(DAILY_DIALOGUES) != 105:
        raise ValueError(f"Esperados 105 assuntos cotidianos; encontrados {len(DAILY_DIALOGUES)}.")
    if len(DAILY_QUESTION_PREFIXES) != 20:
        raise ValueError(
            f"Esperadas 20 formas de perguntar; encontradas {len(DAILY_QUESTION_PREFIXES)}."
        )

    base_questions = [normalize_question(question) for question, _ in DAILY_DIALOGUES]
    if len(set(base_questions)) != len(base_questions):
        raise ValueError("Há perguntas-base duplicadas nos exemplos cotidianos.")

    dialogues = [
        (prefix.format(question=question), answer)
        for question, answer in DAILY_DIALOGUES
        for prefix in DAILY_QUESTION_PREFIXES
    ]
    normalized_questions = [
        normalize_question(question) for question, _ in dialogues
    ]
    if len(dialogues) != 2100 or len(set(normalized_questions)) != 2100:
        raise ValueError("Os exemplos cotidianos precisam gerar 2100 perguntas únicas.")
    return dialogues


def build_categorized_dialogues() -> list[tuple[str, str, str]]:
    if len(CATEGORIZED_DIALOGUE_SEEDS) != 8:
        raise ValueError("A base precisa cobrir as oito categorias de conversa.")
    if any(len(seed_list) != 9 for seed_list in CATEGORIZED_DIALOGUE_SEEDS.values()):
        raise ValueError("Cada categoria precisa conter nove temas originais.")
    if not (
        len(QUESTION_PREFIXES)
        == len(QUESTION_SUFFIXES)
        == len(CONVERSATION_ANSWER_PREFIXES)
        == 10
    ):
        raise ValueError("Cada conjunto de formas de conversa deve ter dez itens.")

    categorized = []
    seen_questions = set()
    for category, seeds in CATEGORIZED_DIALOGUE_SEEDS.items():
        for question, answer in seeds:
            for prefix_index, prefix in enumerate(QUESTION_PREFIXES):
                for suffix_index, suffix in enumerate(QUESTION_SUFFIXES):
                    variant_question = f"{prefix}{question}{suffix}"
                    key = normalize_question(variant_question)
                    if key in seen_questions:
                        raise ValueError(
                            f"Pergunta duplicada na base categorizada: {variant_question}"
                        )
                    seen_questions.add(key)
                    answer_index = (prefix_index * 7 + suffix_index) % 10
                    variant_answer = (
                        CONVERSATION_ANSWER_PREFIXES[answer_index] + answer
                    )
                    categorized.append(
                        (category, variant_question, variant_answer)
                    )
    expected_count = 8 * 9 * 10 * 10
    if len(categorized) != expected_count:
        raise ValueError(
            f"Esperados {expected_count} exemplos categorizados; "
            f"encontrados {len(categorized)}."
        )
    return categorized


def build_dialogues() -> list[str]:
    generated = []
    for action, advice in ADVICE:
        for question_pattern, answer_pattern in zip(QUESTION_PATTERNS, ANSWER_PATTERNS):
            question = question_pattern.format(action=action)
            answer = answer_pattern.format(advice=advice)
            generated.append((question, answer))

    generated.extend(IDENTITY_DIALOGUES)
    generated.extend(CURATED_DIALOGUES)
    generated.extend(
        (question, answer)
        for _, question, answer in build_categorized_dialogues()
    )
    daily_dialogues = build_daily_dialogues()
    source_dialogues = read_source_dialogues()
    existing_questions = {
        normalize_question(question)
        for question, _ in source_dialogues + generated
    }
    if any(
        normalize_question(question) in existing_questions
        for question, _ in daily_dialogues
    ):
        raise ValueError("Uma pergunta cotidiana já existe no corpus anterior.")
    generated.extend(daily_dialogues)

    dialogues = []
    seen_questions = set()
    for question, answer in source_dialogues + generated:
        key = normalize_question(question)
        if key in seen_questions:
            continue
        seen_questions.add(key)
        dialogues.append(f"Jogador: {question}\nImperium: {answer}")

    if len(dialogues) < 10000:
        raise ValueError(f"Esperados pelo menos 10000 diálogos; gerados {len(dialogues)}.")
    if len(dialogues) != len(set(dialogues)):
        raise ValueError("A geração produziu diálogos duplicados.")
    return dialogues


def main() -> None:
    dialogues = build_dialogues()
    OUTPUT_PATH.write_text("\n\n".join(dialogues) + "\n", encoding="utf-8")
    print(f"{len(dialogues)} diálogos salvos em: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
