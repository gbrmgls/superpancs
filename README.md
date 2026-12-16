# SuperPANCs

Jogo de cartas no estilo Super Trunfo sobre **PANCs, nutrição e esporte**, do projeto **+Rio em Movimento**. Roda direto no navegador (HTML, CSS e JavaScript puros, sem instalação nem servidor).

## Como jogar

São 32 cartas: 16 hortaliças comuns e 16 PANCs (plantas alimentícias não convencionais). Cada carta tem quatro atributos:

| Atributo | Unidade |
|---|---|
| Proteína | g/100g |
| Carboidrato | g/100g |
| Fibras | g/100g |
| Calorias gastas (no esporte da carta) | kcal/h |

- As cartas são embaralhadas e divididas: 16 para você, 16 para o rival. Você sempre escolhe o atributo na primeira rodada.
- Quem tem a vez escolhe um atributo da sua carta. **Vence o maior valor**, e o vencedor leva as duas cartas e escolhe na rodada seguinte.
- **Super PANC:** a **Ora-pro-nóbis** é a carta especial (a faixa dourada "Super PANC" no alto da carta) e vence qualquer hortaliça comum. Contra outra PANC, vale o atributo escolhido.
- **Empate:** as duas cartas vão para o monte de empate (a **cesta do empate**). Quem tinha a vez escolhe de novo, e o vencedor da próxima rodada leva o monte junto.
- **Estrelas:** cada atributo tem de 1 a 3 estrelas, que dizem se o número é baixo, médio ou alto perto das outras cartas (assim, quem joga pela primeira vez sabe se 2 g de proteína é muito ou pouco). A comparação usa sempre o número, mas uma carta com mais estrelas nunca perde no número para uma com menos (os testes conferem). Três estrelas foram corrigidas em relação às cartas impressas, que contradiziam o número: Almeirão-roxo em fibras (3★, era 2★), Bertalha em calorias (3★, era 2★) e Cebolinha em calorias (3★, era 2★). A Zumba aparece com valores diferentes em duas cartas (Cebolinha 850 kcal/h, Peixinho-da-horta 450 kcal/h): ficou como nas cartas impressas, e a explicação da rodada fala de cada carta.

### Primeira partida: a explicação

Antes da primeira rodada de cada pessoa aparece **Como jogar**: cinco regras curtas com desenhos (escolher o atributo, estrelas, quem ganha leva as cartas, cesta do empate e o fim da partida). Depois, um de cada vez, com o resto da tela escurecido e só o que é explicado em foco:

1. **As cartas** (a continuação do "Como jogar"): três cartas de exemplo. O **Brócolis** (hortaliça comum), o **Jambu** (PANC, com a etiqueta "PANC" no alto da carta crescendo em foco) e a **Ora-pro-nóbis**, a **Super PANC**: ela aparece por cima do escuro, com raios girando atrás e brilho, e a música vira o **tema da Super PANC** (uma caixinha de música com eco, no lugar do samba) até o passo seguinte.
2. **A mesa:** as primeiras cartas saem das pilhas e o anel passa por cada parte da banca: o **rival** (o rosto dele), a **sua carta** (com o aviso "Toque para ver" no celular), a **carta do rival** (com o aviso "Mostrar a carta do Seu Zé"), a **sua sacola**, a **banca do rival**, a **cesta do empate** e o **placar** (com a aba de quem tem a vez).
3. **Os botões:** **som**, **rádio** (o narrador e o Tião; começa ligado, e um toque nele desliga ou liga de novo), **avançar sozinho** (>>) e **sair** (X).

"Pular explicação" e a tecla Esc saem na hora. A explicação volta a aparecer depois que a partida termina com **Sair** (a próxima pessoa da feira), mas não na revanche nem ao trocar de rival.

**"Super PANC" brilha** em todo lugar em que aparece escrito (explicações, falas do rádio, regras, súmula): uma etiqueta dourada com um reflexo colorido passando e estrelinhas, como a carta. Quando a Ora-pro-nóbis decide uma rodada, a música também vira o tema dela, da entrada especial até a pessoa seguir para a próxima rodada.

### Cada rodada

1. Um aviso grande na mesa diz de quem é a vez: **"Sua vez de jogar"** (embaixo, pequeno: "escolha um atributo da sua carta", ou "toque na sua carta e escolha um atributo" no celular) ou **"Vez do Seu Zé jogar"** / **"Vez da Dona Cida jogar"** ("ele/ela escolherá o atributo"). Na sua vez, o aviso sai depois de 2 segundos e fica uma dica menor; na vez do rival, fica até ele escolher.
2. **Na vez do rival, quem vira a carta dele é você.** Ele pensa, escolhe, e o atributo fica marcado na sua carta ("Seu Zé escolheu fibras"); a carta dele pisca a borda e mostra **"Mostrar a carta do Seu Zé"**, e ela só vira quando você toca (ou clica) nela. Com o avanço automático ligado, ela vira sozinha 1,5 segundo depois.
3. A carta do rival vira e o rosto dele reage na hora (comemorando, frustrado ou pensativo no empate). O rival **não fala**: só reage com o rosto. As duas cartas ficam paradas, já viradas, 1,2 segundo; no **celular em pé**, antes de a carta do rival virar, elas vêm para o meio da mesa, **lado a lado** (a sua à esquerda), cada uma com a etiqueta do dono ("Você" e "Seu Zé").
4. Uma coisa de cada vez, para a tela não ficar poluída: o **painel de comparação** aparece com os dois valores e, embaixo, **quem ganhou**: um carimbo que bate no painel ("Você ganhou!" em verde, "Seu Zé ganhou!" em vermelho ou "Empate!" com a seta para a cesta), com um som de vitória (fanfarra e torcida), de derrota (trombone triste) ou de empate. O resto da mesa (o rival, a cesta, as pilhas, o placar) **escurece**: ficam em destaque só as duas cartas, a comparação, os botões e o narrador e o Tião, até a rodada acabar. Depois de 2 segundos, o **narrador e o Tião** falam (com o rádio desligado, a explicação vem direto). Um toque na mesa pula cada etapa (e corta a fala). Não há mais faixa de plantão (nem na partida nem na tela final).
5. Só então, com o narrador e o Tião fora da tela, aparece a **explicação da rodada**, por cima da mesa escurecida: quem levou, o atributo escolhido, "Por que o Caruru ganhou?" e a resposta em **uma frase curta**, só com o valor de quem ganhou: "O Caruru tem 5,58 gramas de proteína a cada 100 gramas!". Nas calorias, a frase é do esporte: "O Funcional gasta 700 calorias a cada hora!". A Super PANC, os empates e a cesta do empate têm frases próprias. Embaixo, **a sua carta à esquerda e a do rival à direita**, com o atributo da rodada em verde (ganhou) ou vermelho (perdeu), e **no centro o mascote de cada uma, ao lado dela**: o da vencedora comemora e o da perdedora fica desanimado (no empate, os dois praticam o esporte). No celular em pé, cada mascote fica em cima da sua carta. Os textos ficam em `js/explicacao.js`.
6. Embaixo de cada carta da explicação, pequenos, há **"Conheça a planta"** e **"Conheça o esporte"**. Cada um abre uma ficha enxuta: o nome com o tipo da planta ao lado (hortaliça comum, PANC ou Super PANC) e uma tabela com os três nutrientes em 100 gramas, as estrelas e o nível (baixo, médio ou alto); ou o que é o esporte e as calorias gastas em 1 hora. Quem quiser saber o que é proteína, o que as estrelas comparam ou o que é uma PANC toca no **"?"** ao lado: abre um balãozinho com a explicação (um toque em qualquer lugar, ou Esc, fecha). As duas fichas terminam com um **"Você sabia?"** pequeno: a curiosidade da planta (a mesma do álbum, em `CURIOSIDADES`, `js/album.js`) ou do esporte (em `ESPORTES`, `js/informacoes.js`, onde também estão os textos dos balões).
7. **Próxima rodada** segue o jogo. O **X** no canto da explicação fecha a placa e mostra a mesa: embaixo da comparação ficam **Explicação** (abre de novo) e **Próxima rodada**; no celular, um toque em qualquer uma das duas cartas a amplia, também com "Conheça a planta" e "Conheça o esporte". Com o **avanço automático** (>>) ligado, a rodada segue sozinha 6 segundos depois de a explicação aparecer (fechar a explicação ou abrir uma ficha faz ele esperar); ele **começa desligado** em toda partida nova e não fica lembrado no navegador.

### Modos de jogo

- **Rápido** (padrão): 10 rodadas. Vence quem tiver mais cartas na mão no final. Cartas no monte de empate não contam, e quantidades iguais empatam a partida. Dura de 3 a 4 minutos sem pular nada (um toque na mesa pula a comparação e as falas do rádio). Como só 10 das 16 cartas de cada um entram em jogo, o embaralhamento garante que a **Super PANC sempre apareça**: pode sair com você ou com o rival, em qualquer uma das 10 rodadas.
- **Clássico:** joga até alguém ficar com todas as cartas. Pode passar de 20 minutos.

Em qualquer modo, quem fica sem cartas perde.

### Rival (dificuldade)

A dificuldade é escolhida pelo rival, na tela inicial:

- **Seu Zé (Fácil):** feirante malandro, escolhe atributos ao acaso.
- **Dona Cida (Difícil):** feirante veterana, escolhe o atributo com maior chance de vencer as outras cartas do baralho.

### A mesa

A partida acontece numa banca de feira: lona listrada no alto, placar de TV, mesa de feltro. No computador, você fica à esquerda e o rival à direita, com a **cesta do empate** no meio; no celular em pé, o rival fica em cima (o rosto dele à direita, acima de onde a carta dele para na revelação; a banca dele à esquerda) e você embaixo. Como no vôlei, uma aba com a bola embaixo do placar mostra quem tem a vez ("Sua vez" ou "Vez dele/dela"). Na sua vez, a sua carta dá um salto e os atributos pulsam; na vez do rival, só ele escolhe o atributo: o rosto dele muda, ele "pensa" e a dica avisa; depois, você mostra a carta dele. Depois da revelação, o painel no centro compara os dois valores, o narrador e o Tião falam e só então vem a explicação da rodada, com os mascotes comemorando ou desanimados (veja **Cada rodada**, acima). Quando a Super PANC decide a rodada, a Ora-pro-nóbis faz uma entrada especial no centro da mesa. No computador, você clica direto no atributo da sua carta, e passar o mouse sobre a sua carta acende uma **borda amarela** em volta dela (a carta não muda de tamanho), até o atributo ser escolhido: daí em diante as duas cartas ficam travadas até o fim da rodada. No celular, na sua vez, a sua carta pisca a borda e mostra **"Toque para ver"**: um toque a amplia no centro da tela, e é na carta ampliada que você escolhe o atributo (na carta pequena, os atributos não reagem ao toque). Na vez do rival, tocar na sua carta não amplia nada: o aviso "Vez do Seu Zé jogar" (ou, depois que ele escolhe, o "Mostrar a carta do Seu Zé") só dá uma balançada.

A cada rodada, o narrador **Agrião Bueno** e o comentarista **Tião da Xepa** falam pelo **radinho** no canto da mesa. No computador, quem fala sobe de trás do rádio e se mexe, com um balão próprio (o do Agrião é uma placa de TV à esquerda, o do Tião um papel escrito à mão à direita). No **celular** (em pé ou deitado), o rádio fica sozinho no canto de baixo à direita e, quando eles falam, um **bloco** sobe e cobre a parte de baixo da tela (os botões e o rádio), com os dois **grandes, como num anime**: quem fala vem para a frente, aceso, com linhas de ação atrás, e o outro fica no escuro; há a caixa da fala com o nome de quem fala ("Ao vivo" no alto). Em pé, a caixa fica embaixo dos dois; deitado, o bloco é mais baixo, os dois ficam nas pontas e a caixa fica no meio, entre eles. Um toque no bloco pula a fala. Um toque no rádio liga ou desliga os dois. Na rodada que encerra a partida, o narrador e o Tião já falam do resultado final. Durante a partida, o botão de som controla a **música**, os **efeitos sonoros** e as **vozes**, e outro botão liga ou desliga o **avanço automático** das rodadas. O jogo lembra no navegador as escolhas de som, o modo e o rival; o avanço automático e o rádio, não: cada pessoa começa com o avanço desligado e o rádio ligado.

**Música:** um samba leve (surdo, pandeiro, tamborim, cavaquinho, baixo de 7 cordas e uma flauta), gerado pelo próprio jogo, sem arquivos. A Super PANC tem um tema próprio, também gerado pelo jogo: acordes "de sonho", uma caixinha de música arpejando e eco (no início de `js/musica.js`, em `MAGIA`). Toca na vitrine, nos menus e na partida (nesta, sem a flauta), um pouco abaixo das vozes; enquanto o narrador ou o Tião falam, abaixa bem e volta devagar depois. Um compressor segura os picos e um limitador no fim evita que estoure. Há **um só botão de som**, o alto-falante (no canto de cima das telas de feira e junto dos controles da partida): ele abre o **painel de som**, com as chaves de **efeitos** e de **vozes** e duas escalas de barras, de 0 (desligado) a 5: uma para a **música** e outra para as **vozes e efeitos**. O alto-falante fica riscado quando não sai som nenhum. O padrão é música no nível 3 e vozes e efeitos (ligados) no nível 1; o 5 é o mais alto (as vozes chegam ao máximo que o navegador permite no 4). Os níveis ficam lembrados no navegador e os volumes de cada nível estão em `VOLUMES`, no início de `js/ui.js`. O navegador só deixa tocar som depois do primeiro toque na tela; para a vitrine já abrir com música na feira, abra o Chrome com `--autoplay-policy=no-user-gesture-required` (por exemplo, `google-chrome --kiosk --autoplay-policy=no-user-gesture-required <endereço do jogo>`). Andamento, harmonia, melodia e volumes ficam no início de `js/musica.js`.

### Fim da partida e álbum

No fim, o pódio mostra quem ganhou, a sua carta **craque da partida** (a que mais venceu rodadas) e a súmula: rodadas vencidas, perdidas, empates, vitórias com a Super PANC e a maior diferença com que você venceu uma rodada.

Cada carta com que você vence uma rodada vira uma **figurinha** no **álbum** (botão na tela inicial), com uma curiosidade sobre a planta. As figurinhas são coladas no fim da partida.

O álbum é **do e-mail** do cadastro: fica guardado na Planilha Google (aba **Álbuns**), então o mesmo e-mail encontra as mesmas figurinhas em qualquer aparelho. O navegador guarda uma cópia (com o e-mail transformado num código, nunca escrito por extenso); se faltar internet, as figurinhas novas ficam nessa cópia e vão para a planilha na próxima vez que a pessoa entrar com o e-mail. **Sem e-mail, não há álbum:** a partida não cola figurinhas e o fim convida a colocar o e-mail.

### Cadastro (opcional)

Ao abrir o jogo, aparece a **vitrine**: uma tela cheia com o letreiro, o leque de cartas e mascotes dançando no balcão, feita para ficar exposta na feira. Um toque em qualquer lugar (ou uma tecla) leva ao cadastro. No fim da partida, **Sair** volta para a vitrine e esquece o nome e o e-mail de quem jogou, para a próxima pessoa começar do zero.

Depois da vitrine, aparece o cadastro com nome e e-mail. Tudo é opcional (botão **Pular**). O nome aparece na mesa no lugar de "Você" e fica lembrado no aparelho para preencher o cadastro da próxima vez. Ao tocar em **Continuar**, nome e e-mail são enviados na hora para a Planilha Google se a pessoa marcar a autorização (LGPD); o e-mail nunca fica guardado no aparelho.

## Rodar no computador

Abra o arquivo `index.html` no navegador (dois cliques). Não precisa de servidor nem de internet — sem internet, só as fontes mudam para as do sistema.

## Estrutura

```
index.html                  telas do jogo (cadastro, início, mesa, fim, álbum)
css/style.css               visual de feira, layouts (computador, celular em pé e deitado) e efeitos
js/cartas.js                dados das 32 cartas e dos 4 atributos
js/jogo.js                  motor: regras, rodadas, empate, Super PANC, fim de partida (sem tela)
js/explicacao.js            frases da explicação de cada rodada ("Por que o Caruru ganhou?"), sem tela
js/ia.js                    escolha de atributo do rival (fácil / difícil)
js/falas-dados.js           falas dos rivais, do narrador e do Tião (GERADO a partir de falas/*.json)
js/falas.js                 escolha das falas: situação do placar, evento da rodada, sem repetir
js/album.js                 álbum de figurinhas: curiosidades e o que já foi colado
js/informacoes.js           fichas "Conheça a planta" e "Conheça o esporte": nutrientes, esportes e curiosidades, sem tela
js/cadastro.js              cadastro opcional (nome/e-mail) e envio para a Planilha Google
js/sons.js                  efeitos sonoros (Web Audio, sem arquivos) e a fila de vozes (arquivos .mp3)
js/musica.js                música de fundo: samba leve gerado com a Web Audio API, que abaixa quando alguém fala
js/ui.js                    liga o motor à tela: explicação inicial, mesa, movimento das cartas, rival, narrador, pódio
falas/                      textos das falas (JSON), lista do MVP, roteiro de gravação e instruções (LEIAME.md)
audio/                      vozes: audio/falas/<rival>/, audio/narrador/ e audio/comentarista/ (as gravações; fala sem arquivo fica em silêncio)
img/cartas/                 imagens otimizadas (WebP) usadas pelo jogo
img/cartas-limpas/          cartas sem texto (WebP): na mesa, nome e atributos são escritos por cima
img/mascotes/               mascotes 3D animados das cartas (WebP com fundo transparente): o esporte, a vitória e a derrota
img/rivais/                 Seu Zé e Dona Cida em 3D, 4 expressões animadas cada (WebP), e os desenhos de onde saem (SVG)
img/narradores/             Agrião Bueno e Tião da Xepa em 3D, parados e falando (WebP), e os desenhos de onde saem (SVG)
img/feira/                  cenário 3D da banca (WebP): lona, moldura e feltro da mesa, cesta do empate (fundo e frente), caixote do rival, balcão e o rádio (ligado, falando e desligado)
imagens-cartas-superpancs/  imagens originais (JPG) — também usadas se o navegador não abrir WebP
testes/                     testes automáticos do motor, da IA, das falas, do álbum, da explicação e das estrelas
ferramentas/                utilitários de desenvolvimento (abaixo)
```

## Cadastros na Planilha Google

Os cadastros (com autorização) são gravados numa Planilha Google sua. Para ligar:

1. Crie uma planilha nova em [sheets.google.com](https://sheets.google.com) (ex.: "SuperPANCs – cadastros").
2. Na planilha, abra **Extensões → Apps Script**. Apague o conteúdo do arquivo `Código.gs` e cole o conteúdo de `ferramentas/planilha-cadastros.gs`. Salve.
3. Clique em **Implantar → Nova implantação**. Em "Selecione o tipo", escolha **App da Web**. Configure:
   - **Executar como:** Eu (sua conta)
   - **Quem pode acessar:** Qualquer pessoa
4. Clique em **Implantar**, autorize o acesso quando o Google pedir e copie a **URL do app da Web** (termina em `/exec`).
5. Cole essa URL em `js/cadastro.js`, na linha `const URL_PLANILHA = '';` (entre as aspas), e publique o site de novo.

Os cadastros aparecem na aba **Cadastros**, com data, nome, e-mail e a confirmação do consentimento. Os álbuns ficam na aba **Álbuns** (criada sozinha): e-mail, números das figurinhas coladas (ex.: `3,10,24`) e a data da última atualização. A planilha só junta figurinhas, nunca tira; para zerar o álbum de alguém, apague a linha dela. Enquanto `URL_PLANILHA` estiver vazia, o jogo funciona normalmente e simplesmente não envia nada.

Observações:
- Se mudar o script depois, use **Implantar → Gerenciar implantações → editar → Nova versão**, para manter a mesma URL. (O álbum por e-mail precisa da versão do script com `doGet`: enquanto a implantação antiga estiver no ar, o jogo guarda as figurinhas só no aparelho e não envia nada.)
- O script começa com a anotação `@OnlyCurrentDoc`, que limita o acesso dele só a essa planilha. Ao autorizar, o Google deve pedir permissão para "ver e editar a planilha em que este app está instalado" — e não para todas as suas planilhas.
- A URL do app fica visível no código do site; quem a tiver consegue enviar linhas para a planilha e, sabendo um e-mail, ver quais figurinhas ele colou (só os números das cartas; nome e cadastro continuam sem leitura). O script só aceita cadastros com consentimento, limita o tamanho dos campos e impede que um texto vire fórmula. Se aparecer spam, basta criar uma nova implantação e trocar a URL.
- Pela LGPD, quem pedir para sair da lista deve ter a linha apagada da planilha.

## Testes

Precisa do [Node.js](https://nodejs.org/) 18 ou mais recente:

```bash
node --test testes/*.test.js
```

Os testes cobrem as regras (comparação, Super PANC, empates, monte, fim nos dois modos), a IA e simulam milhares de partidas completas para garantir que nenhuma carta se perde e que toda partida termina. Também conferem as falas (se `js/falas-dados.js` está igual aos JSONs, se todo áudio existe e as regras do narrador), o álbum, as frases da explicação de cada rodada e as estrelas (mais estrelas nunca perdem no número para menos).

## Ferramentas

| Comando | Para que serve |
|---|---|
| abrir `ferramentas/conferencia.html` no navegador | Mostra cada carta ao lado dos dados de `js/cartas.js`, para conferir a digitação |
| `node ferramentas/simular-tempo.js` | Simula 20 mil partidas e estima quanto tempo cada uma dura |
| `bash ferramentas/otimizar-imagens.sh` | Gera de novo as imagens WebP a partir dos JPGs originais (requer ImageMagick 7) |
| `python3 ferramentas/gerar-roteiro.py` | Depois de mudar uma fala em `falas/*.json`: gera `js/falas-dados.js` e o roteiro de gravação |
| `python3 ferramentas/importar-gravacoes.py` | Leva as gravações de `gravacoes/<personagem>/` para `audio/` (corta o silêncio das pontas, iguala o volume, MP3 mono) e avisa nomes errados, falas longas e o que falta. Só refaz o que mudou (requer ffmpeg) |
| `python3 ferramentas/gerar-pdf-roteiro.py` | Gera `falas/roteiro-gravacao.pdf`, o roteiro para imprimir, com caixinhas para marcar o que já foi gravado (requer Google Chrome) |
| `python3 ferramentas/animar-cartas.py` | Gera os mascotes 3D low poly (estilo PlayStation 1) a partir da arte das cartas: os WebP transparentes do jogo (esporte, vitória e derrota), os GIFs de `img/animacoes/` e a página de conferência `design/mascotes-3d/index.html` (requer numpy, Pillow e ImageMagick). `python3 ferramentas/animar-cartas.py 9 37` refaz só as cartas 9 e 37 |
| `python3 ferramentas/animar-feira.py` | Gera em 3D, no mesmo estilo, os rivais, o narrador, o Tião e o cenário da banca (lona, mesa, cesta, caixote, balcão e rádio). Com nomes, só alguns: `python3 ferramentas/animar-feira.py seu-ze cesta` (requer Python com numpy e Pillow, e ImageMagick) |

## Como alterar

- **Dados de uma carta:** edite a linha dela em `js/cartas.js` e rode os testes.
- **Imagem de uma carta:** substitua o JPG em `imagens-cartas-superpancs/` (mesmo nome) e rode `bash ferramentas/otimizar-imagens.sh`.
- **Número de rodadas do modo Rápido:** `limiteRodadas` em `MODOS`, no início de `js/jogo.js` (a garantia da Super PANC acompanha o número). Ajuste também o texto do botão "Rápido" no `index.html`, os testes (`testes/jogo.test.js`) e a fala "Rodada dez!" em `falas/narrador.json`.
- **Tempos (rival pensando, aviso de vez, comparação antes da explicação, "Você ganhou!", movimento das cartas, avanço automático, balão do narrador):** objeto `TEMPO` no início de `js/ui.js`. Se mudar, ajuste também os tempos em `ferramentas/simular-tempo.js` para a estimativa continuar certa. O avanço automático espera a voz do narrador e do Tião terminar e depois conta `autoAvancar` (o tempo de ler a explicação); `respiro` é a pausa entre uma fala e o que vem depois.
- **Frases da explicação de cada rodada:** `js/explicacao.js` (cartas e esportes no feminino ficam em `CARTAS_FEMININAS` e `ESPORTES_FEMININOS`). Rode os testes depois.
- **Textos da explicação inicial:** as regras estão no `index.html` (`#tutorial`); as três cartas de exemplo (`CARTAS_DO_TUTORIAL`) e os textos de cada passo, das cartas, da mesa e dos botões (`PASSOS_TUTORIAL`), em `js/ui.js`.
- **Textos de "Conheça a planta" e "Conheça o esporte":** o que cada nutriente faz, os tipos de planta e a descrição e a curiosidade de cada esporte ficam em `js/informacoes.js`; a curiosidade de cada planta é a do álbum (`CURIOSIDADES`, em `js/album.js`). Os testes (`testes/informacoes.test.js`) conferem que nenhum esporte ou carta fica sem texto.
- **Estrelas de uma carta:** o segundo colchete da linha dela em `js/cartas.js` (proteína, carboidrato, fibras, calorias); o teste avisa se uma carta com mais estrelas perder no número para uma com menos.
- **Uma fala do rival, do narrador ou do Tião:** veja `falas/LEIAME.md`. Edite o JSON e rode `python3 ferramentas/gerar-roteiro.py`.
- **Colocar as gravações:** arquivos com os mesmos nomes do roteiro em `gravacoes/<personagem>/`, depois `python3 ferramentas/importar-gravacoes.py` (detalhes em `falas/LEIAME.md`). Não precisa mexer no código.
- **Rosto de um rival, do narrador ou do Tião:** edite o SVG em `img/rivais/` ou `img/narradores/` (o jogo não usa o SVG: é o molde do 3D) e rode `python3 ferramentas/animar-feira.py <nome>`.
- **Curiosidade de uma figurinha:** `CURIOSIDADES` em `js/album.js`.

## Publicar no GitHub Pages

1. Envie todos os arquivos do projeto para um repositório no GitHub (branch `main`).
2. No repositório, vá em **Settings → Pages**.
3. Em **Build and deployment**, escolha **Source: Deploy from a branch**, depois **Branch: `main`** e pasta **`/ (root)`**, e clique em **Save**.
4. Em um ou dois minutos o endereço aparece no topo da mesma página, no formato `https://<seu-usuario>.github.io/<nome-do-repositorio>/`.

A cada novo envio para a branch `main`, o site é atualizado sozinho.
