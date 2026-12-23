# Animações de luta do SuperPANCs: guia para outra IA

Você está trabalhando em **outro jogo, só de luta, que já está quase pronto**. A tarefa é levar para ele as animações de luta do SuperPANCs. Este guia diz o que existe, o que copiar, o que ignorar e onde é fácil errar.

O SuperPANCs é um jogo de cartas para crianças: duas plantas "atletas" saltam das cartas e trocam **um golpe por rodada**. Não há vida, controles nem colisão. Por isso, o que se aproveita é a parte visual, e não as regras.

**Antes de escrever código:** leia o jogo de destino e descubra a tecnologia dele, como ele guarda o estado do lutador (parado, atacando, apanhando, caído) e onde ele calcula o dano. As animações se encaixam nesse estado; não troque a lógica que já funciona. Se algo aqui não combinar com o jogo, pergunte à pessoa.

## 1. Os arquivos

Os caminhos são relativos à pasta do SuperPANCs.

| Arquivo | O que tem | Para que serve |
|---|---|---|
| `js/prototipo.js` | O código das animações, misturado com o jogo de cartas | Leia só as seções da tabela abaixo |
| `css/prototipo.css` | Aparência | Blocos `mascotes` e `cartazes de feira`, as variáveis de `:root` e as regras `.palco` e `.camera` |
| `prototipo.html` | As camadas da tela | Só o `<div id="camera">`: a ordem das camadas importa |
| `img/mascotes/` | 32 personagens × 3 animações (WebP) | Os lutadores |
| `img/duelo/` | Objetos e cenário | `musculo` e `vassoura` são usados nos golpes; `raio`, `chama`, `coroa` e `estrela` são ícones; `fundo` e `banca` são o cenário |
| `js/sons.js` | Efeitos sonoros gerados por código, sem arquivos de áudio | `Barulho` depende dele |
| `js/cartas.js` | Nome e esporte de cada personagem | Só para saber quem é o número de cada arquivo |

Seções de `js/prototipo.js` (cada uma começa com `// ---------- nome ----------`):

| Seção | Funções | Usar? |
|---|---|---|
| topo do arquivo | `limitar`, `entre`, `pausa`, `ritmo`, `calmo`, `PODERES` | Sim |
| `animação` | `animar`, `focar`, `abrirCamera`, `tremer` | Sim |
| `partículas` | `Efeitos` (poeira, explosão, confete, emissores), `CORES` | Sim |
| `barulhos do duelo` | `Barulho` | Sim |
| `mascotes` | `criarAtor`, `centro`, `saltar`, `amassar` | Sim, menos `entrarEmCena` (sai de dentro de uma carta) |
| `o rival: corpo, braços e a carta na mão` | `rival` | Não: são os braços que jogam as cartas |
| `rádio e cartazes` | `cartaz`, `alturaDoCartaz` | Só essas duas |
| `poder e golpe` | `golpes`, `impacto`, `voar`, `trombada`, `acender` | **Sim, é o principal** |
| `medidas` | `medir` | Não: use a versão curta da seção 5 |
| cartas, explicações, ficha, balança, bafo, placar, a rodada, começo | | Não: é o jogo de cartas |

Ignore também `index.html`, `js/ui.js` e `css/style.css`: são a versão antiga do jogo, sem luta.

## 2. Os golpes

`forca` vai de 0 a 1 e controla tudo o que vem depois do impacto. No SuperPANCs ela é a diferença entre as cartas; num jogo de luta, calcule a partir do dano.

| Golpe (`golpes.*`) | O que acontece | Impacto depois de |
|---|---|---|
| `proteina` | Nascem muques, o lutador cresce e cai em cima do outro | ~1200 ms |
| `carboidrato` | Treme com eletricidade e atravessa a tela várias vezes em raios | ~1200 ms |
| `fibras` | Uma vassoura gigante varre o chão e leva o adversário | ~920 ms |
| `calorias` | Esquenta, pega fogo e dispara em chamas | ~870 ms |
| `super` | Flutua, junta energia e solta ondas, sem encostar | ~960 ms |

Todos demoram perto de 1 segundo para acertar: **servem como golpes especiais, não como soco e chute comuns**. Para os ataques rápidos, use os quadros do lutador (seção 3) e chame só `impacto()` na hora do contato.

O que faz o golpe parecer pesado (para portar a outra tecnologia, copie estes números):

| Efeito | Valores |
|---|---|
| Parada no impacto (*hit-stop*) | 30 ms + (60 + 170 × força) ms, com quem apanha todo branco |
| Aproximação da câmera | só com força > 0,4: zoom de 1,12 + 0,12 × força em 60 ms; volta em 420 ms |
| Tremor | até (4 + 20 × força) px, diminuindo até zero em (220 + 330 × força) ms |
| Pouso (`amassar`) | escala (1,22; 0,72) → (0,92; 1,1) → (1; 1) em 260 ms |
| Salto (`saltar`) | parábola: `y = -altura × 4k(1 - k)`, com k de 0 a 1; a sombra encolhe na subida |
| Queda fraca (`voar`, força < 0,4) | tropeça: 0,16 do tamanho do lutador para trás, 340 ms, 25° |
| Queda forte (`voar`, força ≥ 0,4) | some no céu girando 720° em 330 ms, espera (150 + 200 × força) ms e cai em 400 ms |
| Partículas | desenhadas em 1/3 da resolução e ampliadas sem suavizar, para combinar com o 3D estilo PS1 |

A queda forte tira o lutador da tela por cerca de 1 segundo. Num jogo de luta, guarde-a para derrubadas e nocautes.

## 3. Os lutadores

Cada personagem tem `N.webp` (praticando o esporte), `N-vitoria.webp` e `N-derrota.webp`, com 240×225 px e fundo transparente. Cada laço tem 42 quadros de 70 ms (2,94 s). O chão fica a 92% da altura, sempre no mesmo lugar.

Os 12 que lutam, com os quadros (0 a 41) de cada movimento dentro de `N.webp`. Entre parênteses, os quadros do impacto:

| N | Personagem | Esporte | Guarda | Movimentos, e para que lado da imagem vão |
|---|---|---|---|---|
| 1 | Couve | Jiu-jitsu | 28–41 | puxões na gola 3–18 (no lugar); entrada de queda 19–27 (no lugar, mais baixa no 23) |
| 7 | Chicória | Capoeira | 34–41 | ginga 0–8; meia-lua 9–17; aú (estrela) 23–33 |
| 19 | Pimentão | Boxe | 0–3 | jab 4–7 (5–6) →; jab 9–12 (10–11) →; direto 18–22 (20) → |
| 23 | Agrião | Muay thai | 4–8 | chute circular 9–15 (12–13) →; joelhadas 22–26 (24–25) e 30–34 (32) ← |
| 25 | Repolho | Kickboxing | 34–41 | jab 2–6 (4) ←; direto 9–13 (11) ←; chute lateral 17–32 (23–24) ← |
| 29 | Salsa | Judô | 30–41 | entrada de projeção 6–12 (9) e 16–23 (19–20) → |
| 35 | Serralha | Boxe | 0–6 | jab 8–13 (9–11) ←; direto 17–23 (19–22) →; jab curto 25–27 (26) ←; esquiva 28–36 |
| 43 | Maria-gorda | Kickboxing | 38–41 | gancho 2–6 (4) →; chute circular 10–21 (14–15) →; chute baixo 25–29 (27) ←; direto 34–37 (35) → |
| 45 | Beldroega | Capoeira | 0–8 | armada girando 9–16; bênção 18–25 ←; negativa (abaixa) 29–36 |
| 55 | Taioba | Judô | 36–41 | pegada 3–9; osoto-gari 13–23 (20) → |
| 57 | Jambu | Jiu-jitsu | 37–41 | levantada técnica 3–20; disputa de pegada 24–35 |
| 59 | Vinagreira | Muay thai | 31–36 | teep (chute frontal) 6–12 (9–10) →; cotovelada 16–21 →; joelhada com soco 25–30 (27–28) → |

Os outros 20 praticam esportes sem luta (futebol, ioga, natação...); os nomes estão em `js/cartas.js`, e o segundo número de cada linha é o N do arquivo.

**Para controlar os quadros, converta em folha de sprites.** Numa tag `<img>`, um WebP animado toca sozinho: não dá para pausar, escolher o quadro nem saber em qual ele está. Este script gera um PNG de 7×6 quadros por animação (o quadro `q` fica na coluna `q % 7`, linha `q // 7`). Os WebP juntam quadros repetidos num só, mais longo; o script desfaz isso, e sem isso a numeração acima não bate.

```python
# python3 folha.py img/mascotes pasta-de-saida   (requer Pillow)
import sys
from pathlib import Path
from PIL import Image

entrada, saida = Path(sys.argv[1]), Path(sys.argv[2])
saida.mkdir(parents=True, exist_ok=True)
for arquivo in sorted(entrada.glob('*.webp')):
    im, quadros = Image.open(arquivo), []
    for i in range(im.n_frames):
        im.seek(i)
        quadro = im.convert('RGBA')
        quadros += [quadro] * round(im.info['duration'] / 70)  # desfaz a junção dos quadros iguais
    folha = Image.new('RGBA', (240 * 7, 225 * 6))
    for i, quadro in enumerate(quadros):
        folha.paste(quadro, (240 * (i % 7), 225 * (i // 7)))
    folha.save(saida / f'{arquivo.stem}.png')
```

## 4. Onde é fácil errar

1. **Golpe para o lado errado.** Os personagens olham para a frente e cada movimento vai para um lado (setas da tabela). O CSS espelha quem está à direita (`.ator.do-computador .ator-img { scale: -1 1; }`), sem olhar para o golpe: o Repolho, à esquerda da arena, chutaria para longe do adversário. Espelhe conforme o lado do movimento e o lado do adversário.
2. **Cancelar a animação não cancela o golpe.** Os golpes são sequências de `await`. Se você chamar `cancel()` no meio, `animar()` termina e a sequência **segue para o próximo passo**: o impacto acontece mesmo assim. Se o jogo permite interromper ataques, passe um número de controle e confira depois de cada `await` se ele ainda vale (`Dedo.demonstrar`, em `js/prototipo.js`, faz isso).
3. **Quem apanha fica na pose de derrota.** `voar()` troca a imagem para `mascoteDerrota` e não volta, porque no SuperPANCs a rodada acaba ali. Volte para `mascote` quando ele se levantar.
4. **O dano entra no `bater`.** Cada golpe recebe uma função `bater` e a chama na hora do contato. É nela que o seu jogo desconta a vida, e não no começo nem no fim do golpe.
5. **Posição em dois lugares.** O `.ator` fica no ponto fixo `M.x[lado]`; saltos e golpes mexem só no `.ator-corpo`, a partir dali. Se os lutadores andam, atualize `M.x` e a variável CSS juntos e meça a distância na hora do golpe.
6. **Emissores de partículas precisam parar.** `Efeitos.emitir()` devolve a função que desliga. Sem chamá-la, as partículas continuam para sempre; ao interromper um golpe, chame-a também.
7. **O Pimentão (19) traz um saco de pancada** na imagem, nas três animações. Gere de novo sem ele (seção 6) ou use outro personagem.
8. **A estrela amarela do impacto já está desenhada** em alguns quadros. Se o efeito do jogo cair em cima dela, ficam dois.
9. **O som só sai depois de um toque ou clique** (regra dos navegadores): chame `Sons.liberarAudio()` num botão.
10. **Mantenha `calmo`**: quem pede menos movimento no sistema não vê tremor nem zoom.

## 5. Se o jogo também é feito com HTML e JavaScript

Este é o mínimo para os golpes rodarem sem o resto do SuperPANCs; foi testado assim. Não há bibliotecas.

```html
<link rel="stylesheet" href="css/prototipo.css">
<main id="palco" class="palco">
  <div id="camera" class="camera">
    <!-- o cenário do seu jogo entra aqui -->
    <div id="raios" class="raios"></div>
    <div id="atores"></div>
    <canvas id="efeitos" class="efeitos"></canvas>
  </div>
</main>
<script src="js/sons.js"></script>
```

O `css/prototipo.css` inteiro também muda `html`, `body` e `button`; num jogo pronto, copie só os blocos da seção 1.

Monte o script nesta ordem (a primeira linha precisa vir antes de tudo):

```js
const JOGADOR = 'jogador', COMPUTADOR = 'computador'; // lado esquerdo e lado direito

// Do topo de js/prototipo.js: de "const $" até "const pausa" (menos PROPORCAO), PODERES e imagemDoPoder.

const M = {};
function medir() { // troca a medir() original, que também posiciona cartas e balança
  const W = innerWidth, H = innerHeight, mascote = Math.min(H * 0.4, W * 0.3);
  Object.assign(M, { W, H, emPe: H > W, mascote, chao: H * 0.75, lona: H * 0.1, letra: Math.min(W, H) * 0.085,
    x: { [JOGADOR]: W * 0.28, [COMPUTADOR]: W * 0.72 } });
  const vars = { '--mascote': mascote, '--chao': M.chao, '--x-jogador': M.x[JOGADOR], '--x-computador': M.x[COMPUTADOR], '--letra': M.letra };
  for (const [nome, px] of Object.entries(vars)) palco.style.setProperty(nome, `${px}px`);
  Efeitos.medir();
}

// As seções de js/prototipo.js: animação, partículas, barulhos do duelo, mascotes (sem entrarEmCena),
// as funções cartaz e alturaDoCartaz, e poder e golpe.
```

```js
const lutador = n => ({ mascote: `img/mascotes/${n}.webp`, mascoteVitoria: `img/mascotes/${n}-vitoria.webp`, mascoteDerrota: `img/mascotes/${n}-derrota.webp` });

// "lado" bate com o golpe ("proteina", "carboidrato", "fibras", "calorias" ou "super"); forca vai de 0 a 1
async function golpear(lado, golpe, forca, { nocaute = false } = {}) {
  const alvo = outro(lado), ator = atores[lado], d = lado === JOGADOR ? 1 : -1, dist = Math.abs(M.x[JOGADOR] - M.x[COMPUTADOR]);
  let caiu;
  Barulho[golpe]();
  await golpes[golpe](ator, d, dist, async () => { // o contato: desconte a vida aqui
    await impacto(alvo, forca, golpe);
    caiu = voar(alvo, forca);
  }, lado);
  const t = new DOMMatrix(getComputedStyle(ator.corpo).transform); // volta para o lugar
  await saltar(ator, { x: t.e, y: t.f }, { x: 0, y: 0 }, M.mascote * 0.35, 300, { escala: [Math.hypot(t.a, t.b), 1] });
  await caiu;
  if (nocaute) ator.img.src = ator.carta.mascoteVitoria;
  else atores[alvo].img.src = atores[alvo].carta.mascote; // levanta
}

medir();
addEventListener('resize', medir);
atores[JOGADOR] = criarAtor(JOGADOR, lutador(35));
atores[COMPUTADOR] = criarAtor(COMPUTADOR, lutador(59));
// golpear(JOGADOR, 'calorias', 0.3);
```

`golpear` substitui a `duelo(r)` original, que depende das cartas. `ritmo` acelera ou desacelera tudo, menos os sons (útil para testar).

**Se o jogo usa outra tecnologia** (Phaser, Godot, Unity, Pygame...), não tente rodar este código: use as folhas de sprites da seção 3, os números da seção 2 e leia `golpes` como roteiro de cada especial.

## 6. Criar movimentos novos (opcional)

Faltam movimentos comuns em jogos de luta: andar, defender, apanhar de leve. Os personagens são 3D feitos por código em Python, então dá para criar. É preciso ter `ferramentas/animar-cartas.py`, a pasta `imagens-cartas-sem-texto/`, numpy, Pillow e ImageMagick. O início do arquivo explica o esqueleto e os ângulos.

- **Refazer um personagem:** `python3 ferramentas/animar-cartas.py 35`. Ele grava por cima de `img/mascotes/` e também escreve em `img/animacoes/` e `design/`: **trabalhe numa cópia**, não na pasta do SuperPANCs.
- **Movimento novo:** as poses ficam em `poses_<nome>()`, como listas de `(tempo de 0 a 1, o que muda)`; quadro = tempo × 42. Acrescente a lista ao `dict` que a função devolve e o nome dela em dois lugares: o `for` de `animacoes()` e `destinos`, em `gerar()`.
- **Pimentão sem o saco:** apague a linha `objetos=[dict(tipo='saco', ...)],` de `personagem(19, ...)` e refaça o 19.
- **Use sempre os arquivos da mesma geração.** O zoom é calculado com todos os movimentos do personagem juntos; se um novo for mais largo, o personagem muda de tamanho em todos.
