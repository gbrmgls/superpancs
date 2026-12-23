// Interface do SuperPANCs: liga o motor (jogo.js) à tela.
// As cartas são elementos soltos numa camada por cima do tabuleiro; cada movimento (comprar da pilha,
// revelar, recolher para o vencedor ou para o monte de empate) "levanta" a carta, leva até o destino
// e "pousa" — feito com a Web Animations API.

// Tempos em ms.
const TEMPO = {
  computadorPensa: 2400, // o rival "pensa" (com o aviso "Vez do Seu Zé jogar" na mesa) antes de escolher
  comprar: 650,        // carta saindo da pilha até o lugar de jogo
  revelar: 700,        // carta do computador levantando e virando no lugar
  aoLado: 450,         // celular em pé: as duas cartas indo para o meio, lado a lado, antes da carta do rival virar
  verCartas: 1200,     // as duas cartas já viradas, paradas, antes do painel de comparação (celular em pé: lado a lado)
  afastar: 320,        // cartas abrindo espaço para a comparação no centro
  anuncioVez: 2000,    // na sua vez, o aviso grande "Sua vez de jogar" fica isso na mesa (depois, fica a dica)
  revelarSozinho: 1500, // avançar sozinho ligado: a carta do rival vira sozinha isso depois de ele escolher
  verResultado: 2000,  // a comparação com "Você ganhou!", antes de o narrador falar (um toque na mesa pula)
  veredito: 380,       // quando o "Você ganhou!" bate no painel (a animação no CSS) e o som de vitória ou derrota toca
  superTrunfo: 1900,   // Ora-pro-nóbis parada no centro, com raios e letreiro
  stEntrar: 520,       // carta indo para o centro (e voltando) na entrada do Super Trunfo
  recolher: 650,       // cartas indo para a pilha do vencedor ou para o monte de empate
  intervalo: 110,      // atraso entre cartas que se movem juntas
  autoAvancar: 6000,   // avançar sozinho: tempo de ler a explicação, contado depois que a transmissão termina
  narrador: 1200,      // o balão do rádio ainda fica isso na tela depois de narrador e Tião terminarem
  respiro: 700,        // pausa entre uma fala e o que vem depois (outra fala, uma carta)
  semVoz: 1200,        // tempo mínimo de cada fala do narrador e do Tião (sem gravação, é o tempo de ler o balão)
  porLetra: 45,        // sem voz, cada letra do balão dá mais esse tempo de leitura (até leituraMax)
  leituraMax: 4500,
};

const $ = id => document.getElementById(id);
const telas = { vitrine: $('tela-vitrine'), cadastro: $('tela-cadastro'), inicio: $('tela-inicio'), jogo: $('tela-jogo'), fim: $('tela-fim'), album: $('tela-album') };
const el = {
  tabuleiro: $('tabuleiro'),
  camada: $('camada-cartas'),
  slot: { [JOGADOR]: $('slot-jogador'), [COMPUTADOR]: $('slot-computador') },
  pilha: { [JOGADOR]: $('pilha-jogador'), [COMPUTADOR]: $('pilha-computador') },
  empate: $('pilha-empate'),
  qtdEmpate: $('qtd-empate'),
  placar: { [JOGADOR]: $('placar-jogador'), [COMPUTADOR]: $('placar-rival') },
  placarRodada: $('placar-rodada'),
  placarCaixa: $('placar'),
  placarVezRival: $('placar-vez-rival'),
  dica: $('dica'),
  dicaTitulo: $('dica-titulo'),
  dicaSub: $('dica-sub'),
  vs: document.querySelector('.tabuleiro .vs'),
  anuncioVez: $('anuncio-vez'),
  anuncioVezTitulo: $('anuncio-vez-titulo'),
  anuncioVezSub: $('anuncio-vez-sub'),
  retrato: $('retrato-rival'),
  revelacao: $('revelacao'),
  revelacaoAcoes: $('revelacao-acoes'),
  explicacao: $('explicacao'),
  explicacaoMascotes: document.querySelectorAll('.explicacao-mascote'),
  explicacaoNotas: $('explicacao-notas'),
  stFundo: $('st-fundo'),
  stLetreiro: $('st-letreiro'),
  anuncio: $('anuncio'),
  mensagem: $('mensagem'),
  detalhe: $('detalhe'),
  continuar: $('botao-continuar'),
  som: $('botao-som'),
  voz: $('botao-voz'),
  auto: $('botao-auto'),
  musica: document.querySelectorAll('.botao-musica'), // um nas telas de feira, outro nos controles da partida
  painelVolume: $('painel-volume'),
  musicaFlutuante: document.querySelector('.musica-flutuante'),
  sair: $('botao-sair'),
  zoom: $('zoom'),
  zoomCarta: $('zoom-carta'),
  zoomDica: $('zoom-dica'),
  zoomAcoes: $('zoom-acoes'),
  ficha: $('ficha'),
  fichaBalao: $('ficha-balao'),
  fim: $('fim'),
  fimConfig: $('fim-config'),
  fimTitulo: $('fim-titulo'),
  fimTexto: $('fim-texto'),
  telaJogo: $('tela-jogo'),
  focoFundo: $('foco-fundo'),
  veredito: $('veredito'),
  cabine: $('cabine'),
  cabineQuem: $('cabine-quem'),
  cabineTexto: $('cabine-texto'),
  radio: $('radio'),
  botaoRadio: $('botao-radio'),
  radioFala: $('radio-fala'),
  radioQuem: $('radio-quem'),
  radioTexto: $('radio-texto'),
  locutores: document.querySelectorAll('.locutor'),
};

const CHAVE_PREFERENCIAS = 'superpancs-preferencias';
const PROPORCAO = 1181 / 708; // altura / largura das cartas

// A dificuldade escolhida define quem joga do outro lado da banca.
const RIVAIS = {
  facil:   { id: 'seu-ze',    nome: 'Seu Zé',    de: 'do Seu Zé' },
  dificil: { id: 'dona-cida', nome: 'Dona Cida', de: 'da Dona Cida' },
};
const rival = () => RIVAIS[config.dificuldade];
const imagemRival = (id, expressao) => `img/rivais/${id}-${expressao}.webp`;
const EXPRESSOES = Object.keys(FALAS.expressoes); // neutro, pensando, comemorando, frustrado

let estado = null;
// "auto" (avançar sozinho) começa desligado e não fica guardado: cada pessoa liga se quiser
let config = { modo: 'rapido', dificuldade: 'facil', som: true, voz: true, auto: false, radio: true, volMusica: 3, volSons: 1 };
// Volume de cada nível (0 = desligado). O nível 4 é o padrão; o 5 é mais alto (as vozes param no máximo do navegador).
const VOLUMES = { musica: [0, 0.4, 0.7, 1, 1.4, 1.9], sons: [0, 0.3, 0.55, 0.8, 1, 1.4] };
const CHAVE_VOLUME = { musica: 'volMusica', sons: 'volSons' };
let ultimaRodada = null;
let estatisticas = null;
let geracao = 0;        // muda a cada partida nova ou saída; passos assíncronos antigos param sozinhos
let resolvendo = false; // impede escolher duas vezes durante a revelação
let timerAuto = null;
let timerSair = null;
let nomeJogador = ''; // nome do cadastro; vazio = "Você"
let zoomAberto = null; // { lado, retomarAuto } enquanto a carta ampliada está na tela
let timerNarrador = null;
let timerAnuncio = null;    // tira o aviso grande de quem tem a vez
let pularEtapa = null;      // durante o resultado (comparação, transmissão): um toque na mesa pula a etapa
let explicacaoPronta = false; // a explicação da rodada já apareceu: dá para seguir ou fechá-la e olhar a mesa
let revelarRival = null;    // na vez do rival, depois que ele escolhe: vira a carta dele (um toque nela)
let timerRevelar = null;    // avançar sozinho: vira a carta do rival sem esperar o toque
let balaoAberto = null;     // o "?" da ficha com o balãozinho aberto
let fichaAberta = null;     // { origem, retomarAuto } enquanto "Conheça a planta/o esporte" está na tela
let tutorialVisto = false;  // o tutorial aparece uma vez por pessoa (volta quando a próxima começa, na vitrine)
let transmissao = 0; // muda a cada transmissão (narrador + Tião) iniciada ou interrompida
let cicloAuto = 0; // muda a cada avanço automático iniciado ou parado
let autoAguardando = false; // avanço automático em andamento (esperando a transmissão ou contando)
let seguidas = { lado: null, n: 0 }; // rodadas seguidas vencidas pelo mesmo lado (para o narrador)
const falasUsadas = new Set(); // ids das falas já usadas (narrador e Tião), para não se repetirem
const armazenamento = (() => { try { return window.localStorage; } catch (e) { return null; } })();
let emailJogador = ''; // e-mail do cadastro (só nesta visita); sem e-mail, não há álbum
let album = new Set(); // ids das cartas com a figurinha colada no álbum desse e-mail
// a planilha já respondeu o álbum deste e-mail: só então as figurinhas são enviadas (um script antigo,
// sem álbum, gravaria cada envio como um cadastro); até lá, ficam na cópia do aparelho
let albumNaPlanilha = false;

// O que está desenhado na mesa
const mesa = {
  emJogo: { [JOGADOR]: null, [COMPUTADOR]: null }, // { carta, el, desvio } (desvio: afastamento na revelação)
  noMonte: [],                                       // { carta, el, rot, dx, dy }
  compra: null,                                      // as cartas da rodada saindo das pilhas (uma vez por rodada)
  naPilha: { [JOGADOR]: 0, [COMPUTADOR]: 0 },       // quantas cartas cada pilha mostra
  voando: 0,
};

const formatar = n => n.toLocaleString('pt-BR');
const nomeAtributo = chave => ATRIBUTOS.find(a => a.chave === chave).nome;
const valorComUnidade = (carta, chave) =>
  `${formatar(carta.valores[chave])} ${ATRIBUTOS.find(a => a.chave === chave).unidade}`;
const plural = (n, palavra) => `${n} ${palavra}${n === 1 ? '' : 's'}`;
// Na carta, os rótulos são curtos: "Calorias gastas" → "Calorias", "g/100g" → "g".
const rotuloCurto = atributo => atributo.nome.split(' ')[0];
// "+4,47 g de fibra": o que vem depois da diferença no painel de comparação
const DE_QUE = { proteina: 'de proteína', carboidrato: 'de carboidrato', fibras: 'de fibra', calorias: 'gastas' };
const unidadeCurta = atributo => atributo.unidade.replace('/100g', '');

const movimentoReduzido = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const pausa = ms => new Promise(r => setTimeout(r, ms));
const limitar = (v, min, max) => Math.min(Math.max(v, min), max);
const proximoQuadro = () => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));

// Reinicia uma animação CSS, mesmo que a classe já esteja aplicada.
function reanimar(elemento, classe) {
  elemento.classList.remove(classe);
  void elemento.offsetWidth;
  elemento.classList.add(classe);
}

function preCarregarImagens() {
  const rivais = Object.values(RIVAIS).flatMap(r => EXPRESSOES.map(e => imagemRival(r.id, e)));
  const radio = ['falando', 'desligado'].map(estado => `img/feira/radio-${estado}.webp`); // (sem isso, ele piscaria ao trocar)
  for (const src of [VERSO, ...CARTAS.map(c => c.imagemLimpa), ...rivais, ...radio]) new Image().src = src;
}

function mostrarTela(nome) {
  // samba mais alto na vitrine, baixinho (e sem melodia) na partida
  Musica.mudarNivel(nome === 'vitrine' ? 'vitrine' : nome === 'jogo' ? 'jogo' : 'menu');
  if (nome !== 'jogo') Musica.mudarTema('samba');
  el.musicaFlutuante.hidden = nome === 'jogo';
  fecharPainelVolume();
  if (nome === 'inicio') $('album-contagem').textContent = emailJogador ? `${album.size}/${CARTAS.length}` : 'sem e-mail';
  for (const [chave, tela] of Object.entries(telas)) tela.hidden = chave !== nome;
  window.scrollTo(0, 0);
}

// ---------- Cartas: criação, posição e movimento ----------

// Frente da carta: a imagem sem texto e, por cima, nome, esporte e os quatro atributos.
// Com "aoEscolher", os atributos viram botões (começam desativados).
function montarFrente(face, carta, aoEscolher = null) {
  face.classList.toggle('super', carta.superTrunfo);
  face.innerHTML = `<img alt="" src="${carta.imagemLimpa}">` +
    (carta.superTrunfo
      ? '<span class="moldura-super"></span><span class="selo-st"><b>★ Super PANC ★</b><small>vence qualquer hortaliça comum</small></span>'
      : carta.tipo === 'panc' ? '<span class="selo">PANC</span>' : '') +
    '<div class="info"><span class="nome"></span><span class="esporte"></span><div class="faixas"></div></div>';
  const nome = face.querySelector('.nome');
  nome.textContent = carta.nome;
  // nomes compridos ("Peixinho-da-horta") encolhem para caber numa linha
  nome.style.setProperty('--tam-nome', `${Math.min(10.5, 140 / carta.nome.length)}cqw`);
  face.querySelector('.esporte').textContent = carta.esporte;

  const faixas = face.querySelector('.faixas');
  for (const atributo of ATRIBUTOS) {
    const faixa = document.createElement(aoEscolher ? 'button' : 'span');
    faixa.className = 'faixa';
    faixa.dataset.chave = atributo.chave;
    // rótulo com as estrelas embaixo (baixo, médio ou alto perto das outras cartas) e o número à direita
    faixa.innerHTML = '<span class="faixa-rotulo"><i class="estrelas"><span class="so-leitor"></span></i></span><b><small></small></b>';
    const estrelas = carta.estrelas[atributo.chave];
    faixa.querySelector('.faixa-rotulo').prepend(rotuloCurto(atributo));
    faixa.querySelector('.estrelas').style.setProperty('--n', estrelas);
    faixa.querySelector('.estrelas .so-leitor').textContent = `, ${plural(estrelas, 'estrela')} de 3,`;
    faixa.querySelector('b').prepend(formatar(carta.valores[atributo.chave]));
    faixa.querySelector('small').textContent = unidadeCurta(atributo);
    if (aoEscolher) {
      faixa.type = 'button';
      faixa.disabled = true;
      faixa.setAttribute('aria-label', `${atributo.nome}: ${valorComUnidade(carta, atributo.chave)}, ${plural(estrelas, 'estrela')} de 3`);
      faixa.addEventListener('click', evento => aoEscolher(atributo.chave, evento));
    }
    faixas.appendChild(faixa);
  }
}

// No celular, na sua vez, a sua carta mostra que é para tocar nela (ver .ampliar no CSS). Na vez do rival,
// depois que ele escolhe, a carta dele mostra "Mostrar a carta do Seu Zé" (ver .mostrar no CSS).
const MAO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 11V5.5a1.5 1.5 0 0 1 3 0V10m0-.5a1.5 1.5 0 0 1 3 0v1m0-.2a1.5 1.5 0 0 1 3 0V12m0-.3a1.5 1.5 0 0 1 3 0V15a7 7 0 0 1-7 7h-1.2a6 6 0 0 1-4.6-2.2L4.6 16.4a1.6 1.6 0 0 1 2.4-2.1L9 16.3V11"/></svg>';
const AVISO_DE_TOQUE = `<span class="aviso-toque" aria-hidden="true">${MAO}Toque para ver</span>`;
const avisoMostrar = () => `<button class="aviso-toque aviso-mostrar" type="button" tabindex="-1">${MAO}<span>Mostrar a carta ${rival().de}</span></button>`;

function criarCarta(carta, lado) {
  const elemento = document.createElement('div');
  elemento.className = `carta virada do-${lado}`;
  elemento.innerHTML = `
    <div class="carta-escala">
      <div class="carta-interna">
        <div class="face face-frente"></div>
        <div class="face face-verso"><img src="${VERSO}" alt="Carta virada para baixo"></div>
      </div>
    </div>
    <span class="dono-carta" aria-hidden="true">${lado === JOGADOR ? 'Você' : rival().nome}</span>` + (lado === JOGADOR ? AVISO_DE_TOQUE : avisoMostrar());
  montarFrente(elemento.querySelector('.face-frente'), carta, lado === JOGADOR ? escolherJogador : null);
  anunciarFace(elemento, carta, false);
  // Na vez do rival, depois que ele escolhe, um toque (ou clique) na carta dele a revela.
  // No celular (sem mouse), na sua vez, um toque na sua carta a amplia: é na carta ampliada que se escolhe
  // o atributo; depois da rodada, com a explicação fechada, um toque amplia qualquer uma das duas. Fora disso
  // o toque não amplia nada (na vez do rival, o aviso dele dá uma balançada).
  // Escuta na fase de captura para ter prioridade sobre o clique direto nas faixas.
  elemento.addEventListener('click', evento => {
    if (lado === COMPUTADOR && revelarRival && elemento.classList.contains('mostrar')) {
      evento.stopPropagation();
      revelarRival();
      return;
    }
    if (!modoToque() || !elemento.classList.contains('na-mesa') || elemento.classList.contains('virada')) return;
    if (explicacaoPronta && el.explicacao.hidden) {
      evento.stopPropagation();
      abrirZoom(lado);
      return;
    }
    if (lado !== JOGADOR || !elemento.classList.contains('escolhendo') || resolvendo) {
      if (revelarRival) reanimar(mesa.emJogo[COMPUTADOR].el.querySelector('.aviso-mostrar'), 'lembrando');
      else if (estado && estado.vez === COMPUTADOR && !el.anuncioVez.hidden) reanimar(el.anuncioVez, 'lembrando');
      return;
    }
    evento.stopPropagation();
    abrirZoom(lado);
  }, true);
  el.camada.appendChild(elemento);
  return elemento;
}

// Deixa a frente da carta acessível (ou não) para leitores de tela.
// (Nome e atributos são texto de verdade: virada para baixo, a frente fica escondida dos leitores.)
function anunciarFace(elemento, carta, deFrente) {
  elemento.querySelector('.face-frente').setAttribute('aria-hidden', String(!deFrente));
  elemento.querySelector('.face-verso img').alt = deFrente ? '' : 'Carta virada para baixo';
}

// Posição (em relação ao tabuleiro) de uma carta encaixada num elemento-âncora (slot, pilha ou monte).
function posicaoEm(ancora, { rot = 0, dx = 0, dy = 0 } = {}) {
  const r = ancora.getBoundingClientRect();
  const t = el.tabuleiro.getBoundingClientRect();
  const largura = larguraCarta();
  const escala = r.width / largura;
  return {
    x: r.left - t.left + (r.width - largura) / 2 + dx,
    y: r.top - t.top + (r.height - largura * PROPORCAO) / 2 + dy,
    s: escala,
    rot,
  };
}

function larguraCarta() {
  return el.slot[JOGADOR].getBoundingClientRect().width;
}

const transformar = p => `translate(${p.x}px, ${p.y}px) rotate(${p.rot}deg) scale(${p.s})`;

function colocar(elemento, posicao) {
  elemento.style.transform = transformar(posicao);
  // o aviso de toque na carta não encolhe junto com ela (a carta do rival é menor no celular em pé)
  elemento.style.setProperty('--escala-carta', posicao.s);
}

// Levanta a carta, leva de "de" até "para" e pousa. Se "virarPara" for 'frente' ou 'verso',
// a carta gira durante o trajeto. Resolve quando a carta pousa.
async function voar(elemento, de, para, { virarPara = null, duracao = 650, atraso = 0 } = {}) {
  const tempo = movimentoReduzido() ? 1 : duracao;
  const espera = movimentoReduzido() ? 0 : atraso;
  const levantar = (p, fator) => ({ ...p, y: p.y - 14, s: p.s * fator });
  const g = geracao; // voos de uma partida já encerrada não mexem mais no contador

  mesa.voando++;
  elemento.classList.remove('na-mesa');
  colocar(elemento, de);
  if (espera) await pausa(espera);
  elemento.classList.add('voando', 'levantada');

  const passos = { duration: tempo, easing: 'ease-in-out', fill: 'forwards' };
  const movimento = elemento.animate([
    { transform: transformar(de), offset: 0 },
    { transform: transformar(levantar(de, 1.1)), offset: 0.2 },
    { transform: transformar(levantar(para, 1.1)), offset: 0.8 },
    { transform: transformar(para), offset: 1 },
  ], passos);

  let giro = null;
  if (virarPara) {
    const interna = elemento.querySelector('.carta-interna');
    const inicio = elemento.classList.contains('virada') ? 180 : 0;
    const fim = virarPara === 'verso' ? 180 : 0;
    // Leva sempre "pra frente" no giro (0→180 ou 180→360) para parecer uma carta sendo virada.
    const destino = fim === inicio ? inicio : (fim > inicio ? fim : 360);
    // a frente de uma carta virada só aparece durante o giro (ver .girando no CSS)
    if (destino !== inicio) elemento.classList.add('girando');
    giro = interna.animate([
      { transform: `rotateY(${inicio}deg)`, offset: 0 },
      { transform: `rotateY(${inicio}deg)`, offset: 0.2 },
      { transform: `rotateY(${destino}deg)`, offset: 0.8 },
      { transform: `rotateY(${destino}deg)`, offset: 1 },
    ], passos);
  }

  await movimento.finished.catch(() => {});
  if (giro) await giro.finished.catch(() => {});
  colocar(elemento, para);
  if (virarPara) elemento.classList.toggle('virada', virarPara === 'verso');
  movimento.cancel();
  if (giro) giro.cancel();
  elemento.classList.remove('voando', 'levantada', 'girando');
  if (g === geracao) mesa.voando--;
}

// Posição atual da carta em jogo de um lado (no lugar dela, afastada durante a revelação ou, no celular em pé,
// lado a lado com a outra no meio da mesa).
const posicaoEmJogo = lado => mesa.emJogo[lado].aoLado ? posicaoLadoALado(lado)
  : posicaoEm(el.slot[lado], mesa.emJogo[lado].desvio);

// Recoloca as cartas paradas quando a janela muda de tamanho ou gira.
function reposicionarMesa() {
  if (!estado || mesa.voando > 0 || el.tabuleiro.classList.contains('st-ativo')) return;
  for (const lado of [JOGADOR, COMPUTADOR]) {
    const emJogo = mesa.emJogo[lado];
    if (!emJogo) continue;
    if (emJogo.desvio) emJogo.desvio = desvioRevelacao(lado);
    colocar(emJogo.el, posicaoEmJogo(lado));
  }
  for (const item of mesa.noMonte) colocar(item.el, posicaoEm(el.empate, item));
}

// Chamar só depois de mudar "geracao", para os voos cancelados não descontarem do contador novo.
function limparMesa() {
  esconderNarrador();
  el.stFundo.hidden = true;
  el.stFundo.classList.remove('saindo');
  el.stLetreiro.hidden = true;
  el.tabuleiro.classList.remove('st-ativo');
  for (const elemento of [...el.camada.children]) {
    elemento.getAnimations({ subtree: true }).forEach(a => a.cancel());
    elemento.remove();
  }
  mesa.emJogo = { [JOGADOR]: null, [COMPUTADOR]: null };
  mesa.noMonte = [];
  mesa.voando = 0;
  mesa.compra = null;
}

// ---------- Pilhas e monte de empate ----------

function desenharPilha(lado, animar = false) {
  const n = mesa.naPilha[lado];
  const pilha = el.pilha[lado];
  const qtd = pilha.querySelector('.pilha-qtd');
  if (animar && qtd.textContent !== String(n)) reanimar(qtd, 'mudou');
  qtd.textContent = n;
  pilha.classList.toggle('vazia', n === 0);
  // Espessura: uma "camada" a cada 3 cartas, até 6.
  const camadas = Math.min(6, Math.ceil(n / 3));
  const sombras = [];
  for (let i = 1; i <= camadas; i++) sombras.push(`${i}px ${i}px 0 ${i % 2 ? '#f6e7c8' : '#c9b48a'}`);
  sombras.push(`${camadas + 2}px ${camadas + 4}px 0 rgba(0, 0, 0, .3)`);
  pilha.style.setProperty('--sombra-pilha', sombras.join(', '));
}

function desenharMonte(animar = false) {
  const qtd = el.qtdEmpate;
  const n = mesa.noMonte.length;
  if (animar && qtd.textContent !== String(n)) reanimar(qtd, 'mudou');
  qtd.textContent = n;
  qtd.hidden = n === 0;
}

// ---------- Placar e rival ----------

// Placar de TV: cartas de cada um (atualizado quando as cartas chegam às pilhas) e a rodada.
function atualizarPlacar(animar = false) {
  for (const lado of [JOGADOR, COMPUTADOR]) {
    const n = String(estado.maos[lado].length);
    if (animar && el.placar[lado].textContent !== n) reanimar(el.placar[lado], 'mudou');
    el.placar[lado].textContent = n;
  }
  el.placarRodada.textContent = estado.limiteRodadas ? `${estado.rodada}/${estado.limiteRodadas}` : estado.rodada;
}

// Como no vôlei, a bola embaixo do placar mostra quem tem a vez (quem escolhe o atributo).
function marcarVez(lado) {
  el.placarVezRival.textContent = rival().de.startsWith('da') ? 'Vez dela' : 'Vez dele';
  el.placarCaixa.classList.toggle('vez-jogador', lado === JOGADOR);
  el.placarCaixa.classList.toggle('vez-rival', lado === COMPUTADOR);
}

function mostrarRival() {
  const r = rival();
  $('placar-nome-rival').textContent = r.nome;
  $('etiqueta-rival').textContent = r.nome;
  $('etiqueta-nivel').textContent = DIFICULDADES[config.dificuldade].nome;
  el.retrato.alt = r.nome;
  mudarExpressao('neutro');
}

// ---------- Rival: rosto ----------

function mudarExpressao(expressao) {
  el.retrato.src = imagemRival(rival().id, expressao);
  el.retrato.dataset.expressao = expressao;
}

// O rival não fala: reage só com a cara. Quando a expressão muda, o retrato dá um pulinho para chamar a atenção.
function reagir(expressao) {
  if (el.retrato.dataset.expressao === expressao) return;
  mudarExpressao(expressao);
  reanimar(el.retrato.parentElement, 'reagindo');
}

// Na última rodada, a transmissão já é sobre o fim da partida (quem foi campeão), não sobre a rodada.
const eventoDoFim = r => ({ [JOGADOR]: 'fim_vitoria', [COMPUTADOR]: 'fim_derrota', [EMPATE]: 'fim_empate' }[r.campeao]);

// Uma fala no rádio: quem fala sobe de trás do rádio, o balão dele mostra o nome e o texto, e os dois se mexem
// enquanto a voz toca (sem gravação, pelo tempo de ler). No celular (em pé ou deitado), a mesma fala aparece
// no bloco de baixo (#cabine), com os dois grandes e quem fala na frente; o CSS mostra um ou o outro.
// Fica até a próxima fala ou o fim da transmissão.
async function falarNoRadio(quem, evento, atributo) {
  const minha = transmissao;
  const fala = falaDoEvento(quem, evento, atributo, falasUsadas);
  const comentarista = quem === COMENTARISTA;
  for (const [nome, texto] of [[el.radioQuem, el.radioTexto], [el.cabineQuem, el.cabineTexto]]) {
    nome.textContent = quem.nome; // Agrião Bueno ou Tião da Xepa
    escreverTexto(texto, fala.texto);
  }
  el.radioFala.classList.toggle('do-comentarista', comentarista);
  el.radioFala.classList.toggle('do-narrador', !comentarista);
  el.locutores.forEach(locutor => locutor.classList.toggle('visivel', locutor.classList.contains('locutor-comentarista') === comentarista));
  el.radioFala.hidden = false;
  reanimar(el.radioFala, 'surgindo');
  el.radio.classList.add('falando');
  el.cabine.classList.toggle('fala-comentarista', comentarista);
  el.cabine.classList.toggle('fala-narrador', !comentarista);
  el.cabine.classList.add('no-ar', 'falando');
  reanimar(el.cabine.querySelector(comentarista ? '.cabine-comentarista' : '.cabine-narrador'), 'entrando');
  reanimar(el.cabine.querySelector('.cabine-fala'), 'surgindo');
  // sem gravação, o balão fica o tempo de ler o texto
  const leitura = Math.min(TEMPO.leituraMax, Math.max(TEMPO.semVoz, fala.texto.length * TEMPO.porLetra));
  await Promise.all([Sons.falar([audioDaFala(quem, fala)]), pausa(leitura)]);
  if (minha === transmissao) { // (uma transmissão nova já pode estar falando)
    el.radio.classList.remove('falando');
    el.cabine.classList.remove('falando');
  }
}

function calarRadio() {
  el.radio.classList.remove('falando');
  el.radioFala.hidden = true;
  el.locutores.forEach(locutor => locutor.classList.remove('visivel'));
  el.cabine.classList.remove('no-ar', 'falando');
}

// Com o rádio ligado, o narrador fala e o Tião comenta em seguida, com um respiro entre os dois. Termina quando
// os dois acabam (ou na hora, se a transmissão for interrompida ou o rádio desligado); devolve o número dela.
async function narrar(evento, r) {
  const minha = ++transmissao;
  for (const quem of [NARRADOR, COMENTARISTA]) {
    if (quem === COMENTARISTA) await pausa(TEMPO.respiro);
    if (minha !== transmissao || !config.radio) break;
    await falarNoRadio(quem, evento, r && r.atributo);
  }
  return minha;
}

// Transmissão de um evento (abertura da partida, última rodada): as duas falas. O balão do rádio (ou o
// bloco do celular) some um pouco depois delas.
async function transmitir(evento, r) {
  clearTimeout(timerNarrador);
  const minha = await narrar(evento, r);
  if (minha === transmissao) timerNarrador = setTimeout(calarRadio, TEMPO.narrador);
}

function pararTransmissao() {
  transmissao++;
  esconderNarrador();
}

function esconderNarrador() {
  clearTimeout(timerNarrador);
  calarRadio();
}

// Dica de quem tem a vez, embaixo da carta, enquanto a escolha não acontece (o texto para leitores de tela vai em #anuncio).
// Sem título, some; o texto antigo fica escondido no lugar, para a mesa não pular.
function mostrarDica(titulo = '', sub = '') {
  el.dica.classList.toggle('oculta', !titulo);
  if (!titulo) return;
  el.dicaTitulo.textContent = titulo;
  el.dicaSub.textContent = sub;
  el.dica.classList.toggle('do-rival', estado?.vez === COMPUTADOR);
  reanimar(el.dica, 'surgindo');
}

// "Sua vez de jogar" / "Vez do Seu Zé jogar", com a explicação pequena embaixo.
function textosDaVez(lado) {
  if (lado === JOGADOR) {
    return ['Sua vez de jogar', modoToque() ? 'toque na sua carta e escolha um atributo' : 'escolha um atributo da sua carta'];
  }
  const r = rival();
  return [`Vez ${r.de} jogar`, `${r.de.startsWith('da') ? 'ela' : 'ele'} escolherá o atributo`];
}

// No começo de cada rodada, o aviso grande de quem tem a vez atravessa a mesa: com as cartas lado a lado,
// na altura dos desenhos (os atributos ficam à vista); no celular em pé, entre as cartas, na altura do VS.
// Na sua vez, ele sai depois de um tempo e fica a dica embaixo da carta; na vez do rival, fica até ele escolher.
function anunciarVez(lado) {
  const [titulo, sub] = textosDaVez(lado);
  el.anuncioVezTitulo.textContent = titulo;
  el.anuncioVezSub.textContent = sub;
  el.anuncioVez.classList.toggle('do-rival', lado === COMPUTADOR);
  const t = el.tabuleiro.getBoundingClientRect();
  const slot = el.slot[JOGADOR].getBoundingClientRect();
  const vs = el.vs.getBoundingClientRect();
  el.anuncioVez.style.top = `${(ladoALado() ? slot.top + slot.height * 0.27 : vs.top + vs.height / 2) - t.top}px`;
  el.anuncioVez.hidden = false;
  reanimar(el.anuncioVez, 'entrando');
  clearTimeout(timerAnuncio);
  if (lado !== JOGADOR) return;
  const g = geracao;
  timerAnuncio = setTimeout(() => {
    esconderAnuncioVez();
    if (g === geracao && !resolvendo && mesa.emJogo[JOGADOR]?.el.classList.contains('escolhendo')) mostrarDica(titulo, sub);
  }, TEMPO.anuncioVez);
}

function esconderAnuncioVez() {
  clearTimeout(timerAnuncio);
  el.anuncioVez.hidden = true;
}

// ---------- Partida ----------

function cancelarTimers() {
  Musica.mudarTema('samba');
  esconderAnuncioVez();
  pularEtapa = null;
  explicacaoPronta = false;
  revelarRival = null;
  clearTimeout(timerRevelar);
  fecharFicha(false);
  pararTransmissao();
  pararAvancoAutomatico();
  Sons.pararVoz();
}

async function iniciarPartida() {
  fecharZoom(false);
  cancelarTimers();
  geracao++;
  const g = geracao;
  resolvendo = false;
  estado = novaPartida(CARTAS, config.modo);
  estatisticas = { vencidas: 0, perdidas: 0, empatadas: 0, superTrunfo: 0, pancada: null, vitoriasPorCarta: new Map() };
  seguidas = { lado: null, n: 0 };
  limparMesa();
  mesa.naPilha[JOGADOR] = estado.maos[JOGADOR].length;
  mesa.naPilha[COMPUTADOR] = estado.maos[COMPUTADOR].length;
  desenharPilha(JOGADOR);
  desenharPilha(COMPUTADOR);
  desenharMonte();
  mostrarRival();
  atualizarPlacar();
  esconderRevelacao();
  mostrarTela('jogo');
  await proximoQuadro(); // espera o tabuleiro ter tamanho antes de calcular posições
  if (g !== geracao) return;
  // antes da primeira rodada de cada pessoa: as regras e os botões da partida, um de cada vez
  if (!tutorialVisto) {
    await executarTutorial();
    tutorialVisto = true;
    if (g !== geracao) return;
  }
  Sons.tocar('apito');
  // narrador e Tião abrem a partida; as primeiras cartas só saem das pilhas depois
  await transmitir('inicio_partida');
  await pausa(TEMPO.respiro);
  if (g !== geracao) return;
  esconderNarrador(); // a abertura termina quando a primeira rodada começa
  prepararRodada();
}

// ---------- Revelação: comparação no centro e mascote do vencedor ----------

// Cartas lado a lado (computador, celular deitado) ou uma em cima da outra (celular em pé)?
function ladoALado() {
  return el.slot[COMPUTADOR].getBoundingClientRect().left >= el.slot[JOGADOR].getBoundingClientRect().right;
}

// Lado a lado, as cartas se afastam e inclinam para o painel caber entre elas.
function desvioRevelacao(lado) {
  if (!ladoALado()) return { rot: 0, dx: 0 };
  const t = el.tabuleiro.getBoundingClientRect();
  const j = el.slot[JOGADOR].getBoundingClientRect();
  const c = el.slot[COMPUTADOR].getBoundingClientRect();
  const painel = el.revelacao.querySelector('.comparacao').offsetWidth || 260;
  const falta = Math.max(0, (painel + 28 - (c.left - j.right)) / 2);
  // sem passar da borda da mesa
  const dx = lado === JOGADOR ? -Math.min(falta, j.left - t.left - 8) : Math.min(falta, t.right - c.right - 8);
  return { rot: lado === JOGADOR ? -3 : 3, dx: Math.round(dx) };
}

// Celular em pé: a carta do rival fica pequena lá em cima e a sua, grande embaixo. Na revelação, as duas vêm
// para o meio, lado a lado (a sua à esquerda, como no computador), abaixo do rosto do rival, cada uma com a
// etiqueta do dono ("Você", "Seu Zé"); embaixo delas fica o painel de comparação, baixo e largo (ESPACO_PAINEL),
// e tudo fica acima do bloco do narrador e do Tião (#cabine), que cobre a parte de baixo da tela quando falam.
const ESPACO_PAINEL = 150;
function chaoDoMeio(t) {
  const cabine = el.cabine.offsetHeight; // (no computador, o bloco fica escondido)
  if (cabine) return el.telaJogo.getBoundingClientRect().bottom - cabine - t.top - 6;
  return el.radio.getBoundingClientRect().top - t.top - 12;
}
function medidasLadoALado() {
  const t = el.tabuleiro.getBoundingClientRect();
  const rosto = $('adversario').getBoundingClientRect();
  const vao = 12;
  const topo = rosto.bottom - t.top + 26; // (a etiqueta do dono sai um pouco acima da carta)
  const chao = chaoDoMeio(t);
  const altura = chao - topo - ESPACO_PAINEL;
  const largura = Math.max(80, Math.min((t.width - vao * 3) / 2, altura / PROPORCAO, larguraCarta()));
  return { t, vao, topo, largura, altura: largura * PROPORCAO };
}

function posicaoLadoALado(lado) {
  const { t, vao, topo, largura, altura } = medidasLadoALado();
  const base = larguraCarta();
  const cx = t.width / 2 + (lado === JOGADOR ? -1 : 1) * (vao / 2 + largura / 2);
  const cy = topo + altura / 2;
  return { x: cx - base / 2, y: cy - (base * PROPORCAO) / 2, s: largura / base, rot: lado === JOGADOR ? -2 : 2 };
}

// O painel fica no centro do vão entre as cartas (ou, com as cartas lado a lado no celular, embaixo delas).
function posicionarRevelacao() {
  const t = el.tabuleiro.getBoundingClientRect();
  const j = el.slot[JOGADOR].getBoundingClientRect();
  const c = el.slot[COMPUTADOR].getBoundingClientRect();
  let x;
  let y;
  if (mesa.emJogo[JOGADOR]?.aoLado) {
    const { topo, altura } = medidasLadoALado();
    x = t.left + t.width / 2;
    y = t.top + topo + altura + 8 + el.revelacao.offsetHeight / 2;
  } else if (ladoALado()) {
    [x, y] = [(j.right + c.left) / 2, (j.top + j.bottom) / 2];
  } else {
    [x, y] = [t.left + t.width / 2, (c.bottom + j.top) / 2];
  }
  el.revelacao.style.left = `${x - t.left}px`;
  el.revelacao.style.top = `${y - t.top}px`;
}

// Cada lado do painel: o desenho da carta (no lugar do nome), o valor e a barra.
function preencherLado(painel, carta, chave, maior, classe) {
  const atributo = ATRIBUTOS.find(a => a.chave === chave);
  painel.className = `lado ${classe}`;
  painel.querySelector('.quem img').src = carta.imagemLimpa;
  const valor = painel.querySelector('.valor');
  valor.innerHTML = '<small></small>';
  valor.prepend(formatar(carta.valores[chave]));
  valor.querySelector('small').textContent = unidadeCurta(atributo);
  painel.querySelector('.barra i').style.width = `${maior ? Math.max(4, carta.valores[chave] / maior * 100) : 0}%`;
}

function mostrarRevelacao(r) {
  const resultado = { [JOGADOR]: 'vitoria', [COMPUTADOR]: 'derrota', [EMPATE]: 'empate' }[r.vencedor];
  // com as cartas lado a lado (computador, celular deitado ou na revelação do celular em pé), você vem primeiro no painel
  const aoLado = Boolean(mesa.emJogo[JOGADOR]?.aoLado);
  const empilhado = !ladoALado() && !aoLado;
  el.revelacao.className = `revelacao ${resultado}${empilhado ? ' empilhado' : ''}${aoLado ? ' compacta' : ''}`;
  el.mensagem.textContent = {
    [JOGADOR]: 'Você leva!',
    [COMPUTADOR]: `${rival().nome} leva!`,
    [EMPATE]: 'Empatou!',
  }[r.vencedor];

  const chave = r.atributo;
  const atributo = ATRIBUTOS.find(a => a.chave === chave);
  const meu = r.cartaJogador.valores[chave];
  const dele = r.cartaComputador.valores[chave];
  const maior = Math.max(meu, dele);
  const classe = lado => r.vencedor === EMPATE ? 'empata' : r.vencedor === lado ? 'ganha' : 'perde';
  const superTrunfo = r.motivo === 'superTrunfo';
  if (superTrunfo) $('comparacao-titulo').replaceChildren(brilhoSuperPanc());
  else $('comparacao-titulo').textContent = rotuloCurto(atributo);
  $('icone-atributo').setAttribute('href', `#i-${superTrunfo ? 'super' : chave}`);
  preencherLado($('lado-jogador'), r.cartaJogador, chave, maior, classe(JOGADOR));
  preencherLado($('lado-rival'), r.cartaComputador, chave, maior, classe(COMPUTADOR));

  // Embaixo, quem ganhou, como um carimbo ("Você ganhou!", "Seu Zé ganhou!" ou "Empate!", com a cesta),
  // e as cartas que vieram da cesta para o vencedor
  const daCesta = r.cartasGanhas.length - 2;
  const cesta = '<svg class="icone-cesta" viewBox="0 0 40 32"><use href="#i-cesta"></use></svg>';
  el.veredito.className = `veredito ${resultado}`;
  el.veredito.innerHTML = `<b>${{ [JOGADOR]: 'Você ganhou!', [COMPUTADOR]: `${rival().nome} ganhou!`, [EMPATE]: 'Empate!' }[r.vencedor]}</b>`;
  if (r.vencedor === EMPATE) el.veredito.insertAdjacentHTML('beforeend', `<span class="seta">➜</span>${cesta}`);
  else if (daCesta > 0) el.veredito.insertAdjacentHTML('beforeend', `<span class="da-cesta">${cesta}<b>+${daCesta}</b></span>`);

  el.detalhe.textContent = descreverRodada(r);
  for (const { src } of mascotesDaRodada(r)) new Image().src = src; // prontos quando a explicação abrir
  el.revelacaoAcoes.hidden = true; // (só com a explicação fechada pelo X)
  el.revelacao.hidden = false;
  posicionarRevelacao();
  focarResultado(true);
}

// No resultado, o resto da mesa (o rival, a cesta, as pilhas, o placar) escurece: ficam em destaque só as duas
// cartas, a comparação, os botões e o narrador e o Tião. Sai quando a rodada termina.
function focarResultado(ligado) {
  el.focoFundo.hidden = !ligado;
  el.telaJogo.classList.toggle('focando', ligado);
  for (const lado of [JOGADOR, COMPUTADOR]) mesa.emJogo[lado]?.el.classList.toggle('em-foco', ligado);
}

function esconderRevelacao() {
  pularEtapa = null;
  focarResultado(false);
  el.revelacao.hidden = true;
  el.revelacaoAcoes.hidden = true;
  el.explicacao.hidden = true;
  el.tabuleiro.classList.remove('explicando');
  pararMascotes();
}

// O resultado da rodada está pronto (a explicação já apareceu, aberta ou fechada), esperando a pessoa seguir.
const resultadoNaTela = () => Boolean(estado && explicacaoPronta && !resolvendo);

// Uma etapa do resultado (a comparação com "Você ganhou!", a fala do narrador e do Tião) que um toque na mesa pula.
// Resolve quando a etapa acaba sozinha ou no toque.
function etapaPulavel(promessa) {
  return new Promise(resolve => {
    const fim = () => {
      if (pularEtapa === fim) pularEtapa = null;
      resolve();
    };
    pularEtapa = fim;
    promessa.then(fim, fim);
  });
}

// ---------- Explicação: por que a carta ganhou (a tela extra depois da comparação e da transmissão) ----------

// Texto em partes (js/explicacao.js): o que vem em { destaque } fica em negrito, e "Super PANC" brilha.
function escreverPartes(elemento, partes) {
  elemento.replaceChildren(...partes.map(p => {
    if (typeof p === 'string') return p;
    if (p.superPanc) return brilhoSuperPanc(p.superPanc);
    const b = document.createElement('b');
    b.textContent = p.destaque;
    return b;
  }));
}

// "Super PANC" brilha em qualquer texto do jogo, como a carta quando aparece (a etiqueta dourada, com
// o reflexo passando e estrelinhas): o ar de magia da Ora-pro-nóbis.
function brilhoSuperPanc(texto = 'Super PANC') {
  const span = document.createElement('span');
  span.className = 'super-panc';
  span.textContent = texto;
  return span;
}

// Escreve um texto qualquer (rádio, tutorial) com o brilho em cada "Super PANC".
const escreverTexto = (elemento, texto) => escreverPartes(elemento, marcarSuperPanc(texto));

function mostrarExplicacao(r) {
  const e = explicarRodada(r, rival().nome);
  el.explicacao.className = `explicacao ${{ [JOGADOR]: 'vitoria', [COMPUTADOR]: 'derrota', [EMPATE]: 'empate' }[r.vencedor]}`;
  $('explicacao-resultado').textContent = e.resultado;
  $('explicacao-icone').setAttribute('href', `#i-${r.atributo}`);
  $('explicacao-escolha').textContent = e.escolha;
  $('explicacao-pergunta').textContent = e.pergunta;
  escreverPartes($('explicacao-texto'), e.partes);
  el.explicacaoNotas.replaceChildren(...e.notas.map(nota => {
    const p = document.createElement('p');
    escreverPartes(p, nota);
    return p;
  }));
  montarMascotes(r);
  montarCartasDaExplicacao(r);
  el.continuar.textContent = r.fim ? 'Ver resultado' : 'Próxima rodada';
  el.continuar.classList.remove('contando');
  el.revelacao.hidden = true; // a explicação traz as cartas de novo, com o atributo marcado
  el.tabuleiro.classList.add('explicando');
  el.explicacao.hidden = false;
  el.explicacao.querySelector('.explicacao-placa').scrollTop = 0;
  el.anuncio.textContent = [e.pergunta, textoCorrido(e.partes), ...e.notas.map(textoCorrido)].join(' ');
  if (!zoomAberto && !fichaAberta) el.continuar.focus({ preventScroll: true });
}

// O X da explicação: a placa fecha e a mesa fica à vista, com as cartas da rodada (no celular, um toque
// amplia) e, embaixo da comparação, "Explicação" (abre de novo) e "Próxima rodada".
function fecharExplicacao() {
  if (!explicacaoPronta || el.explicacao.hidden) return;
  Sons.tocar('clique');
  pararAvancoAutomatico(); // quem fecha quer olhar a mesa com calma
  el.explicacao.hidden = true;
  el.tabuleiro.classList.remove('explicando');
  pararMascotes();
  $('botao-seguir').textContent = el.continuar.textContent;
  el.revelacaoAcoes.hidden = false;
  el.revelacao.hidden = false;
  posicionarRevelacao();
  $('botao-seguir').focus({ preventScroll: true });
}

function reabrirExplicacao() {
  if (!explicacaoPronta || !el.explicacao.hidden) return;
  Sons.tocar('clique');
  fecharZoom(false);
  mostrarExplicacao(ultimaRodada);
  if (config.auto && !estado.fim) iniciarAvancoAutomatico();
}

// Os mascotes (animações) das duas cartas, no centro, cada um ao lado da sua carta e de frente para o outro: o da
// carta que ganhou comemora e o da que perdeu fica desanimado; no empate, os dois praticam o esporte.
const mascotesDaRodada = r => [[JOGADOR, r.cartaJogador], [COMPUTADOR, r.cartaComputador]].map(([lado, carta]) => ({
  lado,
  carta,
  src: r.vencedor === EMPATE ? carta.mascote : r.vencedor === lado ? carta.mascoteVitoria : carta.mascoteDerrota,
}));

function montarMascotes(r) {
  for (const { lado, carta, src } of mascotesDaRodada(r)) {
    const img = document.createElement('img');
    img.alt = '';
    // sem a pose, o mascote do esporte; sem nenhuma animação, a explicação segue sem ele
    img.onerror = () => {
      if (img.src.endsWith(carta.mascote)) img.remove();
      else img.src = carta.mascote;
    };
    img.src = src;
    $(`explicacao-mascote-${lado}`).replaceChildren(img);
  }
}

// As animações param quando a explicação sai da tela.
function pararMascotes() {
  el.explicacaoMascotes.forEach(lugar => lugar.replaceChildren());
}

// As duas cartas da rodada, uma em cada ponta (a sua à esquerda), com o atributo da rodada marcado em verde (ganhou)
// ou vermelho (perdeu); embaixo de cada uma, pequenos, "Conheça a planta" e "Conheça o esporte".
function montarCartasDaExplicacao(r) {
  const resultado = lado => r.vencedor === EMPATE ? 'empate' : r.vencedor === lado ? 'vitoria' : 'derrota';
  for (const [lado, carta] of [[JOGADOR, r.cartaJogador], [COMPUTADOR, r.cartaComputador]]) {
    const item = $(`explicacao-carta-${lado}`);
    item.className = `explicacao-carta lado-${lado} ${resultado(lado)}`;
    item.innerHTML = '<span class="explicacao-carta-dono"></span><div class="explicacao-carta-face"><div class="face face-frente"></div></div>';
    item.querySelector('.explicacao-carta-dono').textContent = lado === JOGADOR ? 'Sua carta' : `Carta ${rival().de}`;
    const face = item.querySelector('.face');
    montarFrente(face, carta);
    face.querySelector(`.faixa[data-chave="${r.atributo}"]`).classList.add('escolhida');
    item.append(botoesDaFicha(carta));
  }
}

// ---------- Conheça a planta / Conheça o esporte (fichas de js/informacoes.js) ----------

const ICONE_FICHA = {
  planta: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 19c0-8 5-13 15-14-1 10-6 15-14 15M5 19l7-7"/></svg>',
  esporte: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 3c-2.5 3-2.5 6 0 9s2.5 6 0 9M3.5 9.5c3 1.5 14 1.5 17 0M3.5 14.5c3-1.5 14-1.5 17 0"/></svg>',
};

function botoesDaFicha(carta) {
  const grupo = document.createElement('div');
  grupo.className = 'botoes-ficha';
  for (const [tipo, texto, sobre] of [['planta', 'Conheça a planta', carta.nome], ['esporte', 'Conheça o esporte', carta.esporte]]) {
    const botao = document.createElement('button');
    botao.type = 'button';
    botao.className = `botao-ficha botao-ficha-${tipo}`;
    botao.innerHTML = `${ICONE_FICHA[tipo]}<span>${texto}</span>`;
    botao.setAttribute('aria-label', `${texto}: ${sobre}`);
    botao.addEventListener('click', evento => {
      evento.stopPropagation();
      abrirFicha(tipo, carta, botao);
    });
    grupo.append(botao);
  }
  return grupo;
}

// O que está na carta, em poucas palavras: o nome com o tipo da planta (ou de quem é o esporte) ao lado, os valores
// com as estrelas e uma curiosidade. O que cada coisa quer dizer fica num "?" ao lado dela, para quem quiser saber.
function abrirFicha(tipo, carta, origem) {
  const planta = tipo === 'planta';
  const ficha = planta ? fichaDaPlanta(carta) : fichaDoEsporte(carta);
  Sons.tocar('clique');
  fecharBalao();
  el.ficha.className = `ficha ficha-${tipo}${carta.superTrunfo ? ' ficha-super' : ''}`;
  $('ficha-titulo').textContent = ficha.titulo;
  const imagem = $('ficha-imagem');
  imagem.onerror = () => { imagem.onerror = null; imagem.src = carta.imagemLimpa; }; // sem a animação, o desenho da carta
  imagem.src = planta ? carta.mascote : carta.imagemLimpa;
  const subtitulo = $('ficha-subtitulo');
  if (planta) subtitulo.replaceChildren(ficha.tipo === 'super' ? brilhoSuperPanc() : ficha.tipoNome, botaoAjuda(ficha.tipoNome, ficha.tipoTexto));
  else subtitulo.textContent = `esporte ${CARTAS_FEMININAS.has(carta.nome) ? 'da' : 'do'} ${carta.nome}`;

  const corpo = $('ficha-corpo');
  corpo.replaceChildren();
  const paragrafo = (classe, texto) => {
    const p = document.createElement('p');
    p.className = classe;
    escreverTexto(p, texto);
    corpo.append(p);
    return p;
  };
  if (!planta) paragrafo('ficha-texto', ficha.descricao);
  paragrafo('ficha-tabela-titulo', ficha.tabela);
  const tabela = document.createElement('table');
  tabela.className = 'ficha-tabela';
  tabela.setAttribute('aria-label', ficha.tabela);
  tabela.innerHTML = `<thead><tr><th scope="col">${planta ? 'Nutriente' : 'Gasto'}</th>` +
    '<th scope="col">Quanto</th><th scope="col">Nível</th></tr></thead><tbody></tbody>';
  tabela.tHead.rows[0].cells[2].append(botaoAjuda('as estrelas', ficha.legenda));
  for (const linha of ficha.linhas) {
    const tr = document.createElement('tr');
    tr.innerHTML = '<th scope="row"><b></b></th><td class="ficha-valor"></td>' +
      '<td class="ficha-nivel"><i class="estrelas"><span class="so-leitor"></span></i><span></span></td>';
    tr.querySelector('th b').textContent = linha.nome;
    tr.querySelector('th').append(botaoAjuda(linha.nome, linha.texto));
    tr.querySelector('.ficha-valor').textContent = linha.valor;
    tr.querySelector('.estrelas').style.setProperty('--n', linha.estrelas);
    tr.querySelector('.estrelas .so-leitor').textContent = `${plural(linha.estrelas, 'estrela')} de 3: `;
    tr.querySelector('.ficha-nivel > span').textContent = linha.nivel;
    tabela.tBodies[0].append(tr);
  }
  corpo.append(tabela);
  const curiosidade = paragrafo('ficha-curiosidade', ficha.curiosidade);
  const titulo = document.createElement('b');
  titulo.textContent = 'Você sabia? ';
  curiosidade.prepend(titulo);

  // enquanto a pessoa lê, o avanço automático espera
  const retomarAuto = !fichaAberta && autoAguardando;
  if (retomarAuto) pararAvancoAutomatico();
  fichaAberta = { origem, retomarAuto: retomarAuto || Boolean(fichaAberta?.retomarAuto) };
  el.ficha.hidden = false;
  el.ficha.querySelector('.ficha-placa').scrollTop = 0;
  $('ficha-fechar').focus({ preventScroll: true });
}

// O "?" ao lado de um nome: um toque abre o balãozinho com a explicação; outro toque, em qualquer lugar, fecha.
function botaoAjuda(sobre, texto) {
  const botao = document.createElement('button');
  botao.type = 'button';
  botao.className = 'ajuda';
  botao.textContent = '?';
  botao.setAttribute('aria-label', `O que quer dizer: ${sobre}`);
  botao.setAttribute('aria-expanded', 'false');
  botao.addEventListener('click', evento => {
    evento.stopPropagation();
    const abrir = balaoAberto !== botao;
    fecharBalao();
    if (!abrir) return;
    Sons.tocar('clique');
    balaoAberto = botao;
    botao.setAttribute('aria-expanded', 'true');
    escreverTexto(el.fichaBalao, texto);
    el.fichaBalao.hidden = false;
    posicionarBalao();
  });
  return botao;
}

// Em cima do "?" (ou embaixo, se não couber), sem sair da tela; o bico aponta para ele.
function posicionarBalao() {
  const b = balaoAberto.getBoundingClientRect();
  const balao = el.fichaBalao;
  const { offsetWidth: largura, offsetHeight: altura } = balao;
  const meio = b.left + b.width / 2;
  const x = limitar(meio - largura / 2, 10, window.innerWidth - largura - 10);
  const embaixo = b.top - altura - 12 < 8;
  balao.classList.toggle('embaixo', embaixo);
  balao.style.left = `${x}px`;
  balao.style.top = `${embaixo ? b.bottom + 12 : b.top - altura - 12}px`;
  balao.style.setProperty('--bico-x', `${limitar(meio - x, 16, largura - 16)}px`);
}

function fecharBalao() {
  if (!balaoAberto) return;
  balaoAberto.setAttribute('aria-expanded', 'false');
  balaoAberto = null;
  el.fichaBalao.hidden = true;
}

// devolverFoco = false fecha na hora, sem mexer no foco (quando a partida acaba ou recomeça).
function fecharFicha(devolverFoco = true) {
  if (!fichaAberta) return;
  const { origem, retomarAuto } = fichaAberta;
  fichaAberta = null;
  fecharBalao();
  el.ficha.hidden = true;
  if (!devolverFoco) return;
  if (origem.isConnected) origem.focus({ preventScroll: true });
  if (retomarAuto && config.auto && resultadoNaTela() && !el.explicacao.hidden && !estado.fim) iniciarAvancoAutomatico();
}

function montarFicha() {
  $('ficha-fechar').addEventListener('click', () => fecharFicha());
  el.ficha.querySelector('.ficha-fundo').addEventListener('click', () => fecharFicha());
  // um toque fora do "?" fecha o balão; se a ficha rolar ou a tela mudar de tamanho, ele também sai
  el.ficha.addEventListener('click', fecharBalao);
  el.ficha.querySelector('.ficha-placa').addEventListener('scroll', fecharBalao);
  window.addEventListener('resize', fecharBalao);
  // Esc fecha o balão; sem balão, só a ficha (e não a carta ampliada que está embaixo dela)
  document.addEventListener('keydown', evento => {
    if (evento.key !== 'Escape' || !fichaAberta) return;
    evento.stopImmediatePropagation();
    if (balaoAberto) fecharBalao();
    else fecharFicha();
  }, true);
}

// Cada jogador compra a carta do topo da sua pilha e a coloca no lugar de jogo (uma vez por rodada: na primeira
// partida de cada pessoa, a explicação inicial já compra as primeiras cartas, para mostrar a mesa com elas).
function comprarCartas() {
  if (mesa.compra) return mesa.compra;
  const g = geracao;
  const compras = [JOGADOR, COMPUTADOR].map((lado, i) => {
    const carta = cartaDoTopo(estado, lado);
    const elemento = criarCarta(carta, lado);
    mesa.emJogo[lado] = { carta, el: elemento };
    const origem = posicaoEm(el.pilha[lado]);
    mesa.naPilha[lado]--;
    desenharPilha(lado);
    return voar(elemento, origem, posicaoEm(el.slot[lado]), {
      virarPara: lado === JOGADOR ? 'frente' : null,
      duracao: TEMPO.comprar,
      atraso: i * TEMPO.intervalo,
    });
  });
  Sons.tocar('virar');
  mesa.compra = Promise.all(compras).then(() => { if (g === geracao) Sons.tocar('madeira'); });
  return mesa.compra;
}

async function prepararRodada() {
  const g = geracao;
  esconderRevelacao();
  explicacaoPronta = false;
  await comprarCartas();
  if (g !== geracao) return;
  mesa.compra = null; // a próxima rodada compra de novo
  if (estado.limiteRodadas && estado.rodada === estado.limiteRodadas) {
    // a última rodada é anunciada antes de a vez começar, para ninguém falar por cima
    await transmitir('ultima_rodada');
    await pausa(TEMPO.respiro);
    if (g !== geracao) return;
    esconderNarrador(); // o aviso termina quando a vez começa
  }

  const minha = mesa.emJogo[JOGADOR];
  anunciarFace(minha.el, minha.carta, true);
  for (const lado of [JOGADOR, COMPUTADOR]) mesa.emJogo[lado].el.classList.add('na-mesa');

  const rodada = estado.limiteRodadas ? `Rodada ${estado.rodada} de ${estado.limiteRodadas}` : `Rodada ${estado.rodada}`;
  atualizarPlacar();
  marcarVez(estado.vez);
  // toda rodada começa com o aviso grande de quem tem a vez (o mesmo texto vai para leitores de tela)
  anunciarVez(estado.vez);
  el.anuncio.textContent = `${rodada}. ${textosDaVez(estado.vez).join(': ')}.`;
  if (estado.vez === JOGADOR) {
    reagir('neutro');
    minha.el.classList.add('escolhendo');
    minha.el.querySelectorAll('.faixa').forEach(f => { f.disabled = false; });
    // no celular, a escolha é na carta ampliada: a carta pequena só chama o toque (as faixas não parecem botões)
    minha.el.classList.toggle('ampliar', modoToque());
    if (!modoToque()) minha.el.querySelector('.faixa').focus({ preventScroll: true });
  } else {
    // o rival pensa (só com a cara e a carta balançando) e escolhe; quem vira a carta dele é você
    reagir('pensando');
    mesa.emJogo[COMPUTADOR].el.classList.add('pensando');
    pausa(TEMPO.computadorPensa).then(() => {
      if (g !== geracao) return;
      rivalEscolheu(escolherAtributo(cartaDoTopo(estado, COMPUTADOR), config.dificuldade));
    });
  }
}

// O rival escolheu: o atributo fica marcado na sua carta e a carta dele chama o toque ("Mostrar a carta do
// Seu Zé"). A hora de virar é sua; com o avançar sozinho ligado, ela vira sozinha depois de um tempo.
function rivalEscolheu(chave) {
  const g = geracao;
  const r = rival();
  const dele = mesa.emJogo[COMPUTADOR];
  const ele = r.de.startsWith('da') ? 'dela' : 'dele';
  esconderAnuncioVez();
  reagir('neutro');
  dele.el.classList.remove('pensando');
  dele.el.classList.add('mostrar');
  mesa.emJogo[JOGADOR].el.querySelector(`.faixa[data-chave="${chave}"]`).classList.add('escolhida');
  const nome = nomeAtributo(chave).toLowerCase();
  mostrarDica(`${r.nome} escolheu ${nome}`, `${modoToque() ? 'toque' : 'clique'} na carta ${ele} para ver`);
  el.anuncio.textContent = `${r.nome} escolheu ${nome}. Mostre a carta ${ele} quando quiser.`;
  revelarRival = () => {
    if (g !== geracao || !revelarRival) return;
    revelarRival = null;
    clearTimeout(timerRevelar);
    Sons.tocar('clique');
    resolverRodada(chave);
  };
  const botao = dele.el.querySelector('.aviso-mostrar');
  botao.tabIndex = 0;
  botao.focus({ preventScroll: true });
  if (config.auto) agendarRevelacao();
}

function agendarRevelacao() {
  clearTimeout(timerRevelar);
  timerRevelar = setTimeout(() => { if (revelarRival) revelarRival(); }, TEMPO.revelarSozinho);
}

function escolherJogador(chave) {
  if (!estado || estado.fim || estado.vez !== JOGADOR || resolvendo || !mesa.emJogo[JOGADOR]) return;
  if (mesa.voando > 0 || !mesa.emJogo[JOGADOR].el.classList.contains('escolhendo')) return;
  Sons.tocar('clique');
  resolverRodada(chave);
}

async function resolverRodada(chave) {
  const g = geracao;
  fecharZoom(false);
  esconderAnuncioVez();
  mostrarDica();
  resolvendo = true;
  revelarRival = null;
  clearTimeout(timerRevelar);
  const minha = mesa.emJogo[JOGADOR];
  const dele = mesa.emJogo[COMPUTADOR];
  // atributo escolhido: as duas cartas travam até o fim da rodada (o mouse em cima não acende mais a borda)
  for (const item of [minha, dele]) item.el.classList.add('travada');
  minha.el.classList.remove('escolhendo', 'ampliar');
  minha.el.querySelectorAll('.faixa').forEach(f => { f.disabled = true; });
  minha.el.querySelector(`.faixa[data-chave="${chave}"]`).classList.add('escolhida');

  const r = jogarRodada(estado, chave);
  ultimaRodada = r;
  registrarEstatisticas(r);
  if (r.vencedor === EMPATE) seguidas = { lado: null, n: 0 };
  else seguidas = { lado: r.vencedor, n: seguidas.lado === r.vencedor ? seguidas.n + 1 : 1 };

  dele.el.classList.remove('pensando', 'mostrar');
  dele.el.querySelector('.aviso-mostrar').tabIndex = -1;
  // Celular em pé: antes de tudo, as duas cartas vêm para o meio, lado a lado, para dar para comparar
  const aoLado = !ladoALado();
  if (aoLado) {
    const de = { [JOGADOR]: posicaoEmJogo(JOGADOR), [COMPUTADOR]: posicaoEmJogo(COMPUTADOR) };
    minha.aoLado = true;
    dele.aoLado = true;
    for (const item of [minha, dele]) item.el.classList.add('ao-lado'); // por cima da cesta
    await Promise.all([JOGADOR, COMPUTADOR].map(lado => voar(mesa.emJogo[lado].el, de[lado], posicaoEmJogo(lado), { duracao: TEMPO.aoLado })));
    if (g !== geracao) return;
  }

  // Revela a carta do computador: levanta, vira e pousa no mesmo lugar
  Sons.tocar('virar');
  const lugar = posicaoEmJogo(COMPUTADOR);
  await voar(dele.el, lugar, lugar, { virarPara: 'frente', duracao: TEMPO.revelar });
  if (g !== geracao) return;
  Sons.tocar('madeira');
  dele.el.classList.add('na-mesa');
  anunciarFace(dele.el, dele.carta, true);

  // Resultado
  dele.el.querySelector(`.faixa[data-chave="${chave}"]`).classList.add('escolhida');
  const classe = lado => r.vencedor === EMPATE ? 'empate' : r.vencedor === lado ? 'vitoria' : 'derrota';
  minha.el.classList.add(classe(JOGADOR));
  dele.el.classList.add(classe(COMPUTADOR));
  if (r.motivo === 'superTrunfo') mesa.emJogo[r.vencedor].el.classList.add('super-trunfo');

  if (r.motivo === 'superTrunfo') Sons.tocar('superTrunfo'); // (o som de quem ganhou vem com o "Você ganhou!")
  el.anuncio.textContent = `${{ [JOGADOR]: 'Você venceu a rodada.', [COMPUTADOR]: `${rival().nome} venceu a rodada.`, [EMPATE]: 'Empate: as cartas vão para a cesta.' }[r.vencedor]} ${descreverRodada(r)}`;

  // O rival reage na hora, só com a cara. Depois, uma coisa de cada vez: as cartas viradas, paradas (no
  // celular em pé, lado a lado); a entrada da Super PANC, se for o caso; a comparação com "Você ganhou!" (e o
  // resto da mesa escurece); o narrador e o Tião; e só então a explicação. Um toque na mesa pula a comparação
  // e as falas.
  reagir({ [JOGADOR]: 'frustrado', [COMPUTADOR]: 'comemorando', [EMPATE]: 'pensando' }[r.vencedor]);
  for (const lado of [JOGADOR, COMPUTADOR]) mesa.emJogo[lado].el.classList.add('na-mesa');
  await pausa(movimentoReduzido() ? 300 : TEMPO.verCartas);
  if (g !== geracao) return;
  if (r.motivo === 'superTrunfo') {
    Musica.mudarTema('magia'); // a música da Super PANC fica até a próxima rodada
    await entradaSuperTrunfo(r.vencedor);
    if (g !== geracao) return;
  }

  // As cartas abrem espaço e o painel de comparação aparece no meio; o "Você ganhou!" bate com o som
  mostrarRevelacao(r);
  setTimeout(() => {
    if (g === geracao) Sons.tocar({ [JOGADOR]: 'vitoria', [COMPUTADOR]: 'derrota', [EMPATE]: 'empate' }[r.vencedor]);
  }, movimentoReduzido() ? 0 : TEMPO.veredito);
  await Promise.all([JOGADOR, COMPUTADOR].map(lado => {
    const item = mesa.emJogo[lado];
    const de = posicaoEmJogo(lado);
    item.desvio = desvioRevelacao(lado);
    return voar(item.el, de, posicaoEmJogo(lado), { duracao: TEMPO.afastar });
  }));
  if (g !== geracao) return;
  for (const lado of [JOGADOR, COMPUTADOR]) mesa.emJogo[lado].el.classList.add('na-mesa');

  // a comparação, sozinha um pouco
  const evento = r.fim ? eventoDoFim(r) : eventoDaRodada(r, seguidas.n);
  await etapaPulavel(pausa(TEMPO.verResultado));
  if (g !== geracao) return;
  // o narrador fala e o Tião comenta (com o rádio desligado, a explicação vem direto)
  if (config.radio) await etapaPulavel(narrar(evento, r));
  if (g !== geracao) return;
  pararTransmissao(); // o balão (ou o bloco do celular) sai, e a voz para, se a pessoa pulou
  Sons.pararVoz();

  // a explicação, com "Próxima rodada"
  resolvendo = false;
  explicacaoPronta = true;
  mostrarExplicacao(r);
  if (config.auto && !r.fim) iniciarAvancoAutomatico();
}

// A Ora-pro-nóbis vai para o centro da mesa escura, maior, com raios girando atrás e o letreiro
// no alto; depois volta para o lugar e a rodada segue com a comparação de sempre.
async function entradaSuperTrunfo(lado) {
  const g = geracao;
  const item = mesa.emJogo[lado];
  const t = el.tabuleiro.getBoundingClientRect();
  const largura = larguraCarta();
  const altura = largura * PROPORCAO;
  const cx = t.width / 2;
  let escala = Math.min(1.25, (t.height * 0.7) / altura);
  let cy = t.height * 0.57;
  el.stLetreiro.hidden = false;
  if (!ladoALado()) {
    // celular em pé: a carta fica entre o letreiro e o bloco do narrador e do Tião
    const letreiro = el.stLetreiro.offsetTop + el.stLetreiro.offsetHeight + 12;
    const chao = chaoDoMeio(t);
    escala = Math.min(1.25, Math.max(150, chao - letreiro) / altura);
    cy = letreiro + (altura * escala) / 2;
  }
  const centro = { x: cx - largura / 2, y: cy - altura / 2, s: escala, rot: 0 };
  const lugar = posicaoEmJogo(lado);

  el.stFundo.style.setProperty('--cx', `${cx}px`);
  el.stFundo.style.setProperty('--cy', `${cy}px`);
  el.stFundo.style.setProperty('--tam', `${altura * escala * 1.9}px`);
  el.tabuleiro.classList.add('st-ativo');
  el.stFundo.hidden = false;
  reanimar(el.stLetreiro, 'entrando');
  item.el.classList.add('em-destaque', 'holo');
  await voar(item.el, lugar, centro, { duracao: TEMPO.stEntrar });
  if (g !== geracao) return;
  await pausa(TEMPO.superTrunfo);
  if (g !== geracao) return;

  el.stFundo.classList.add('saindo');
  el.stLetreiro.hidden = true;
  await voar(item.el, centro, lugar, { duracao: TEMPO.stEntrar });
  if (g !== geracao) return;
  item.el.classList.remove('em-destaque', 'holo');
  el.stFundo.hidden = true;
  el.stFundo.classList.remove('saindo');
  el.tabuleiro.classList.remove('st-ativo');
}

function descreverRodada(r) {
  const partes = [];
  if (r.escolheu === COMPUTADOR) partes.push(`${rival().nome} escolheu ${nomeAtributo(r.atributo)}.`);

  if (r.motivo === 'superTrunfo') {
    const st = r.cartaJogador.superTrunfo ? r.cartaJogador : r.cartaComputador;
    partes.push(`Super PANC! A ${st.nome} vence qualquer hortaliça comum.`);
  } else {
    partes.push(`${nomeAtributo(r.atributo)}: ${r.cartaJogador.nome} ${valorComUnidade(r.cartaJogador, r.atributo)} × ` +
      `${valorComUnidade(r.cartaComputador, r.atributo)} ${r.cartaComputador.nome}.`);
  }

  const doMonte = r.cartasGanhas.length - 2;
  if (doMonte > 0) partes.push(`Levou também ${plural(doMonte, 'carta')} da cesta.`);
  return partes.join(' ');
}

function registrarEstatisticas(r) {
  if (r.vencedor === EMPATE) { estatisticas.empatadas++; return; }
  if (r.vencedor === JOGADOR) {
    estatisticas.vencidas++;
    if (r.motivo === 'superTrunfo') estatisticas.superTrunfo++;
    // Maior pancada: a maior diferença numa rodada que o jogador venceu pelo atributo
    const diferenca = Math.round((r.cartaJogador.valores[r.atributo] - r.cartaComputador.valores[r.atributo]) * 100) / 100;
    if (r.motivo === 'atributo' && diferenca > (estatisticas.pancada?.diferenca ?? 0)) {
      estatisticas.pancada = { diferenca, atributo: r.atributo };
    }
  } else {
    estatisticas.perdidas++;
  }
  const carta = r.vencedor === JOGADOR ? r.cartaJogador : r.cartaComputador;
  const chave = `${r.vencedor}:${carta.id}`;
  const atual = estatisticas.vitoriasPorCarta.get(chave) || { lado: r.vencedor, carta, vitorias: 0 };
  atual.vitorias++;
  estatisticas.vitoriasPorCarta.set(chave, atual);
}

// Craque da partida: a carta que mais venceu rodadas para o jogador (null se ele não venceu nenhuma).
function cartaDestaque() {
  return [...estatisticas.vitoriasPorCarta.values()]
    .filter(x => x.lado === JOGADOR)
    .sort((a, b) => b.vitorias - a.vitorias)[0] || null;
}

// ---------- Carta ampliada (celular) ----------

// Sem mouse (ou tela estreita), a carta da mesa fica pequena demais para escolher nela: aí o toque a amplia.
const modoToque = () => !window.matchMedia('(hover: hover) and (min-width: 701px)').matches;

// Escolha feita num atributo da carta ampliada.
function escolherNoZoom(chave, evento) {
  evento.stopPropagation();
  if (!el.zoomCarta.classList.contains('escolhendo')) return;
  fecharZoom(true);
  escolherJogador(chave);
}

function montarZoom() {
  el.zoom.querySelector('.zoom-fundo').addEventListener('click', () => fecharZoom(true));
  $('zoom-fechar').addEventListener('click', () => fecharZoom(true));
  el.zoomCarta.addEventListener('click', () => { if (!el.zoomCarta.classList.contains('escolhendo')) fecharZoom(true); });
  document.addEventListener('keydown', evento => { if (evento.key === 'Escape' && zoomAberto) fecharZoom(true); });
}

// Transform que faz a carta ampliada parecer estar no lugar da carta da mesa.
function transformDaMesa(lado) {
  const item = mesa.emJogo[lado];
  if (!item) return null;
  const de = item.el.querySelector('.face-frente').getBoundingClientRect();
  const para = el.zoomCarta.getBoundingClientRect();
  if (!para.width) return null;
  const dx = de.left + de.width / 2 - (para.left + para.width / 2);
  const dy = de.top + de.height / 2 - (para.top + para.height / 2);
  return `translate(${dx}px, ${dy}px) scale(${de.width / para.width})`;
}

function abrirZoom(lado) {
  const item = mesa.emJogo[lado];
  if (!item || zoomAberto) return;
  const podeEscolher = lado === JOGADOR && item.el.classList.contains('escolhendo') && !resolvendo;

  montarFrente(el.zoomCarta, item.carta, escolherNoZoom);
  el.zoomCarta.classList.toggle('escolhendo', podeEscolher);
  // o resultado da rodada (vitória, derrota, empate) também aparece na carta ampliada
  for (const classe of ['vitoria', 'derrota', 'empate']) el.zoomCarta.classList.toggle(classe, item.el.classList.contains(classe));
  el.zoomCarta.querySelectorAll('.faixa').forEach(f => {
    f.disabled = !podeEscolher;
    f.classList.toggle('escolhida', item.el.querySelector(`.faixa[data-chave="${f.dataset.chave}"]`).classList.contains('escolhida'));
  });
  el.zoomDica.textContent = podeEscolher ? 'Toque em um atributo para escolher' : `${item.carta.nome} · ${item.carta.esporte}`;
  // depois da rodada, a carta ampliada também tem "Conheça a planta" e "Conheça o esporte"
  const comFicha = resultadoNaTela();
  el.zoom.classList.toggle('com-ficha', comFicha);
  el.zoomAcoes.hidden = !comFicha;
  el.zoomAcoes.replaceChildren(...(comFicha ? botoesDaFicha(item.carta).children : []));

  // Enquanto o jogador lê a carta, o avanço automático espera
  const retomarAuto = resultadoNaTela() && autoAguardando;
  if (retomarAuto) pararAvancoAutomatico();
  zoomAberto = { lado, retomarAuto };

  el.zoom.hidden = false;
  const origem = transformDaMesa(lado);
  if (origem && !movimentoReduzido()) {
    el.zoomCarta.animate([{ transform: origem }, { transform: 'none' }], { duration: 280, easing: 'cubic-bezier(.2, .8, .3, 1)' });
    el.zoom.querySelector('.zoom-fundo').animate([{ opacity: 0 }, { opacity: 1 }], { duration: 220 });
  }
  (podeEscolher ? el.zoomCarta.querySelector('.faixa') : $('zoom-fechar')).focus({ preventScroll: true });
}

// animar = false fecha na hora (quando o jogo segue sozinho).
function fecharZoom(animar) {
  if (!zoomAberto) return;
  const { lado, retomarAuto } = zoomAberto;
  zoomAberto = null;
  const terminar = () => {
    if (zoomAberto) return; // outra carta foi ampliada enquanto esta fechava
    el.zoom.hidden = true;
    el.zoomCarta.getAnimations().forEach(a => a.cancel());
  };
  const destino = animar && !movimentoReduzido() ? transformDaMesa(lado) : null;
  if (destino) {
    el.zoom.querySelector('.zoom-fundo').animate([{ opacity: 1 }, { opacity: 0 }], { duration: 200, fill: 'forwards' })
      .finished.then(a => a.cancel()).catch(() => {});
    el.zoomCarta.animate([{ transform: 'none' }, { transform: destino }], { duration: 220, easing: 'ease-in', fill: 'forwards' })
      .finished.then(terminar).catch(terminar);
  } else {
    terminar();
  }
  if (retomarAuto && !estado.fim && resultadoNaTela() && config.auto) iniciarAvancoAutomatico();
}

// ---------- Recolher as cartas e avançar ----------

// Avança sozinho: com a explicação na tela (ela só aparece depois da transmissão), conta TEMPO.autoAvancar
// (o tempo de ler a explicação; a barra embaixo do botão mostra quanto falta).
async function iniciarAvancoAutomatico() {
  pararAvancoAutomatico();
  const ciclo = cicloAuto;
  autoAguardando = true;
  await Sons.esperarVoz();
  if (ciclo !== cicloAuto || el.explicacao.hidden) return;
  el.continuar.style.setProperty('--duracao-auto', `${TEMPO.autoAvancar}ms`);
  reanimar(el.continuar, 'contando');
  timerAuto = setTimeout(continuar, TEMPO.autoAvancar);
}

function pararAvancoAutomatico() {
  cicloAuto++;
  autoAguardando = false;
  clearTimeout(timerAuto);
  el.continuar.classList.remove('contando');
}

// Leva as cartas da rodada para a pilha do vencedor (com o monte de empate, se houver)
// ou, no empate, para o monte do centro.
async function recolherCartas(r) {
  const g = geracao;
  const naMesa = [JOGADOR, COMPUTADOR].map(lado => mesa.emJogo[lado]);
  const origens = [JOGADOR, COMPUTADOR].map(posicaoEmJogo);
  mesa.emJogo = { [JOGADOR]: null, [COMPUTADOR]: null };
  for (const item of naMesa) {
    item.el.classList.remove('na-mesa', 'escolhendo', 'vitoria', 'derrota', 'empate', 'super-trunfo', 'ao-lado', 'em-foco');
    item.el.querySelectorAll('.faixa').forEach(f => f.classList.remove('escolhida'));
  }

  if (r.vencedor === EMPATE) {
    Sons.tocar('virar');
    setTimeout(() => Sons.tocar('cesta'), TEMPO.recolher * 0.85);
    await Promise.all(naMesa.map((item, i) => {
      const lugar = {
        carta: item.carta,
        el: item.el,
        rot: Math.round(Math.random() * 24 - 12),
        dx: Math.round(Math.random() * 10 - 5),
        dy: Math.round(Math.random() * 10 - 5),
      };
      mesa.noMonte.push(lugar);
      anunciarFace(item.el, item.carta, false);
      return voar(item.el, origens[i], posicaoEm(el.empate, lugar), {
        virarPara: 'verso', duracao: TEMPO.recolher, atraso: i * TEMPO.intervalo,
      }).then(() => { if (g === geracao) desenharMonte(true); });
    }));
    return;
  }

  // Ordem igual à do motor: carta do vencedor, carta do perdedor, depois o monte de empate
  const porCarta = new Map([...naMesa, ...mesa.noMonte].map(item => [item.carta, item]));
  const deOnde = item => mesa.noMonte.includes(item)
    ? posicaoEm(el.empate, item)
    : origens[item === naMesa[0] ? 0 : 1];
  const destino = el.pilha[r.vencedor];
  const voos = r.cartasGanhas.map((carta, i) => {
    const item = porCarta.get(carta);
    const origem = deOnde(item);
    anunciarFace(item.el, item.carta, false);
    return voar(item.el, origem, posicaoEm(destino), {
      virarPara: 'verso', duracao: TEMPO.recolher, atraso: i * TEMPO.intervalo,
    }).then(() => {
      item.el.remove();
      if (g !== geracao) return;
      mesa.naPilha[r.vencedor]++;
      desenharPilha(r.vencedor, true);
    });
  });
  mesa.noMonte = [];
  desenharMonte();
  Sons.tocar('virar');
  await Promise.all(voos);
}

async function continuar() {
  if (!estado || !explicacaoPronta || resolvendo) return;
  const g = geracao;
  explicacaoPronta = false;
  fecharFicha(false);
  fecharZoom(false);
  pararAvancoAutomatico();
  esconderRevelacao();
  pararTransmissao();
  Sons.pararVoz();
  Musica.mudarTema('samba');

  await recolherCartas(ultimaRodada);
  if (g !== geracao) return;
  atualizarPlacar(true);
  if (estado.fim) {
    await pausa(movimentoReduzido() ? 0 : 300);
    if (g === geracao) mostrarFim();
    return;
  }
  prepararRodada();
}

// ---------- Fim de partida ----------

function mostrarFim() {
  const r = ultimaRodada;
  const meu = estado.maos[JOGADOR].length;
  const dele = estado.maos[COMPUTADOR].length;
  const noMonte = estado.monteEmpate.length;

  el.fim.className = 'fim ' + { [JOGADOR]: 'vitoria', [COMPUTADOR]: 'derrota', [EMPATE]: 'empate' }[r.campeao];
  el.fimConfig.textContent = plural(r.rodada, 'rodada');
  el.fimTitulo.textContent = { [JOGADOR]: 'Vitória!', [COMPUTADOR]: 'Quase lá!', [EMPATE]: 'Empate!' }[r.campeao];

  let texto;
  if (r.motivoFim === 'limiteRodadas') {
    texto = r.campeao === EMPATE
      ? `Depois de ${r.rodada} rodadas, vocês terminaram com a mesma quantidade de cartas.`
      : `Depois de ${r.rodada} rodadas, ${r.campeao === JOGADOR ? 'você terminou' : `${rival().nome} terminou`} com mais cartas.`;
    if (noMonte > 0) texto += ` ${plural(noMonte, 'carta')} ${noMonte === 1 ? 'ficou' : 'ficaram'} na cesta do empate e não ${noMonte === 1 ? 'conta' : 'contam'}.`;
  } else if (r.campeao === EMPATE) {
    texto = 'As últimas cartas dos dois empataram e ninguém ficou com cartas na mão.';
  } else {
    texto = r.campeao === JOGADOR
      ? `Você ficou com todas as cartas em ${r.rodada} rodadas.`
      : `${rival().nome} ficou com todas as cartas em ${r.rodada} rodadas.`;
  }
  el.fimTexto.textContent = texto;

  $('fim-qtd-jogador').textContent = meu;
  $('fim-qtd-computador').textContent = dele;
  $('fim-nome-rival').textContent = rival().nome;
  $('fim-vencidas').textContent = estatisticas.vencidas;
  $('fim-perdidas').textContent = estatisticas.perdidas;
  $('fim-empatadas').textContent = estatisticas.empatadas;
  $('fim-super-trunfo').textContent = `${estatisticas.superTrunfo}×`;
  const { pancada } = estatisticas;
  const atributoPancada = pancada && ATRIBUTOS.find(a => a.chave === pancada.atributo);
  $('fim-pancada').textContent = pancada
    ? `${formatar(pancada.diferenca)} ${unidadeCurta(atributoPancada)} ${DE_QUE[pancada.atributo]}`
    : '—';

  montarPodio(r.campeao);
  colarNoAlbum();
  // narrador e Tião já falaram do fim na última rodada; aqui ninguém fala, e o rival só reage com a cara
  Sons.tocar({ [JOGADOR]: 'fimVitoria', [COMPUTADOR]: 'fimDerrota', [EMPATE]: 'fimEmpate' }[r.campeao]);
  mostrarTela('fim');
  $('botao-de-novo').focus({ preventScroll: true }); // a tela começa do alto, com o resultado
}

// Pódio: o vencedor no degrau mais alto (no empate, os dois na mesma altura).
// Do lado do jogador, a carta craque da partida com o mascote; do outro, o rival com a cara do resultado.
function montarPodio(campeao) {
  const palco = $('palco');
  const postos = { [JOGADOR]: $('posto-jogador'), [COMPUTADOR]: $('posto-rival') };
  const nomes = { [JOGADOR]: nomeJogador || 'Você', [COMPUTADOR]: rival().nome };
  palco.classList.toggle('empatados', campeao === EMPATE);
  for (const lado of [JOGADOR, COMPUTADOR]) {
    const primeiro = campeao === EMPATE || campeao === lado;
    postos[lado].classList.toggle('primeiro', campeao === lado);
    postos[lado].classList.toggle('segundo', campeao !== EMPATE && campeao !== lado);
    const degrau = postos[lado].querySelector('.degrau');
    degrau.innerHTML = '<span class="degrau-num"></span><span class="degrau-nome"></span>';
    degrau.querySelector('.degrau-num').textContent = primeiro ? '1º' : '2º';
    degrau.querySelector('.degrau-nome').textContent = nomes[lado];
  }

  const destaque = cartaDestaque();
  $('fim-destaque').hidden = !destaque;
  if (destaque) {
    const { carta, vitorias } = destaque;
    $('fim-destaque-carta').innerHTML = '<div class="face face-frente"></div>';
    montarFrente($('fim-destaque-carta').firstChild, carta);
    $('fim-destaque-rotulo').textContent = '⭐ Craque da partida';
    $('fim-destaque-texto').textContent = `${carta.nome}, ${carta.esporte}: venceu ${plural(vitorias, 'rodada')}`;
    const mascote = $('fim-destaque-mascote');
    mascote.hidden = false;
    mascote.onerror = () => { mascote.hidden = true; }; // mascote ainda não gerado: fica só a carta
    mascote.src = carta.mascote;
  }

  // O rival comemora se venceu e fica frustrado se perdeu (sem falar: só a cara).
  const expressao = { [JOGADOR]: 'frustrado', [COMPUTADOR]: 'comemorando', [EMPATE]: 'neutro' }[campeao];
  $('fim-retrato').src = imagemRival(rival().id, expressao);
  $('fim-retrato').alt = `${rival().nome}, ${{ comemorando: 'comemorando', frustrado: 'frustrado', neutro: 'empatado' }[expressao]}`;
}

// ---------- Álbum de figurinhas ----------

// O álbum é do e-mail do cadastro. Abre a cópia deste aparelho na hora e junta com a da planilha quando
// ela responder; o que só estava no aparelho (ganho sem internet) vai para a planilha.
function entrarNoAlbum(email) {
  emailJogador = normalizarEmail(email);
  album = emailJogador ? carregarAlbum(armazenamento, chaveDoAlbum(emailJogador)) : new Set();
  albumNaPlanilha = false;
  if (!emailJogador) return;
  const meu = emailJogador;
  Cadastro.buscarAlbum(meu).then(ids => {
    if (ids === null || meu !== emailJogador) return;
    albumNaPlanilha = true;
    const daPlanilha = idsValidos(ids);
    const soAqui = [...album].filter(id => !daPlanilha.includes(id));
    colarFigurinhas(album, daPlanilha);
    salvarAlbum(armazenamento, album, chaveDoAlbum(meu));
    if (soAqui.length) Cadastro.enviarAlbum(meu, [...album]);
    if (!telas.inicio.hidden) $('album-contagem').textContent = `${album.size}/${CARTAS.length}`;
  });
}

// No fim da partida, cola as figurinhas das cartas com que o jogador venceu rodadas e avisa das novas.
// Sem e-mail, nada é colado: o aviso convida a colocar o e-mail.
function colarNoAlbum() {
  const vencedoras = [...estatisticas.vitoriasPorCarta.values()].filter(x => x.lado === JOGADOR).map(x => x.carta.id);
  const aviso = $('fim-figurinha');
  if (!emailJogador) {
    aviso.hidden = vencedoras.length === 0;
    if (!vencedoras.length) return;
    $('fim-figurinha-img').src = VERSO;
    aviso.querySelector('b').textContent = 'Sem e-mail, sem figurinhas';
    $('fim-figurinha-texto').textContent = 'Coloque seu e-mail no cadastro para colecionar as cartas que vencem rodadas.';
    return;
  }
  const novas = colarFigurinhas(album, vencedoras).map(id => CARTAS.find(c => c.id === id));
  salvarAlbum(armazenamento, album, chaveDoAlbum(emailJogador));
  if (novas.length && albumNaPlanilha) Cadastro.enviarAlbum(emailJogador, [...album]);
  aviso.hidden = novas.length === 0;
  if (!novas.length) return;
  $('fim-figurinha-img').src = novas[0].imagem;
  const nomes = novas.map(c => c.nome);
  const lista = nomes.length === 1 ? nomes[0]
    : nomes.length <= 3 ? `${nomes.slice(0, -1).join(', ')} e ${nomes.at(-1)}`
    : `${nomes.slice(0, 2).join(', ')} e mais ${nomes.length - 2}`; // muitas novas: o álbum mostra todas
  $('fim-figurinha-texto').textContent =
    `${lista} ${novas.length === 1 ? 'entrou' : 'entraram'} no seu álbum · ${album.size}/${CARTAS.length}`;
  aviso.querySelector('b').textContent = novas.length === 1 ? 'Figurinha nova!' : `${novas.length} figurinhas novas!`;
}

function abrirAlbum() {
  const lista = $('album-lista');
  lista.innerHTML = '';
  for (const carta of CARTAS) {
    const colada = album.has(carta.id);
    const item = document.createElement('li');
    item.className = 'figurinha' + (colada ? ' colada' : '') + (carta.tipo === 'panc' ? ' panc' : '');
    item.innerHTML = `<span class="figurinha-num">${String(carta.id).padStart(2, '0')}</span>
      <img alt="" src="${colada ? carta.imagem : VERSO}"><span class="figurinha-texto"><b></b><small></small><span></span></span>`;
    const texto = item.querySelector('.figurinha-texto');
    if (colada) {
      texto.querySelector('b').textContent = carta.nome;
      texto.querySelector('small').textContent = `${carta.tipo === 'panc' ? 'PANC' : 'Hortaliça'} · ${carta.esporte}`;
      texto.querySelector('span').textContent = CURIOSIDADES[carta.id];
    } else {
      texto.querySelector('b').textContent = '???';
      texto.querySelector('small').textContent = carta.tipo === 'panc' ? 'PANC' : 'Hortaliça';
      texto.querySelector('span').textContent = 'Ainda não colada.';
      item.setAttribute('aria-label', `Figurinha ${carta.id}: ainda não colada`);
    }
    lista.appendChild(item);
  }
  $('album-total').textContent = `${album.size}/${CARTAS.length}`;
  $('album-sub-email').hidden = !emailJogador;
  $('album-sem-email').hidden = !!emailJogador;
  $('album-email').textContent = emailJogador;
  mostrarTela('album');
  $('botao-voltar-album').focus({ preventScroll: true });
}

// ---------- Tela inicial: leque de cartas ----------

const CARTAS_DO_LEQUE = [19, 57, 47, 21]; // número do arquivo da imagem (img/cartas/<n>.webp)
const CARTAS_DA_VITRINE = [19, 57, 47, 21, 49]; // a Ora-pro-nóbis (Super PANC) no meio

function montarLeque(leque, arquivos) {
  for (const arquivo of arquivos) {
    const carta = CARTAS.find(c => c.imagem.endsWith(`/${arquivo}.webp`));
    const item = document.createElement('div');
    item.className = 'carta-leque';
    item.innerHTML = '<div class="face face-frente"></div>';
    montarFrente(item.firstChild, carta);
    leque.appendChild(item);
  }
}

// Sair (no fim da partida ou no X durante ela): a vez de quem jogou acabou. Volta à vitrine, sem o nome e o e-mail dessa pessoa,
// para a próxima começar do cadastro.
function voltarParaVitrine() {
  Sons.pararVoz();
  aplicarNome('');
  entrarNoAlbum('');
  // a próxima pessoa vê o tutorial e começa com "avançar sozinho" desligado e o rádio ligado
  tutorialVisto = false;
  config.auto = false;
  config.radio = true;
  atualizarControles();
  mostrarTela('vitrine');
}

function trocarRival() {
  mostrarTela('inicio');
  document.querySelector('input[name="dificuldade"]:checked').focus();
}

// ---------- Tutorial: as regras e os botões da partida, antes da primeira rodada de cada pessoa ----------

// Depois das regras, um passo de cada vez, com o anel em volta do que é explicado: três cartas de exemplo
// (a continuação do "Como jogar": hortaliça comum, PANC e Super PANC), a mesa (o rival, as duas cartas da
// rodada, a sua sacola, a banca dele, a cesta e o placar) e os botões da partida.
// "tipo" liga o passo a uma das cartas; "magia" troca a música pelo tema da Super PANC; "alvo" pode ser uma
// lista (o anel abraça todos); "aoEntrar" prepara a mesa (as primeiras cartas saem das pilhas no passo do
// rival) e "demo" mostra na carta o aviso de toque de verdade ("Toque para ver", "Mostrar a carta do...").
const CARTAS_DO_TUTORIAL = { comum: 'Brócolis', panc: 'Jambu', super: 'Ora-pro-nóbis' };
const cartaDoTutorial = tipo => document.querySelector(`.tutorial-carta[data-tipo="${tipo}"]`);
const tocarOuClicar = () => (modoToque() ? 'tocar' : 'clicar');
const toca = () => (modoToque() ? 'toca' : 'clica');
const doRival = () => rival().de.startsWith('da') ? { ele: 'ela', dele: 'dela', o: 'a' } : { ele: 'ele', dele: 'dele', o: 'o' };
const PASSOS_TUTORIAL = [
  { grupo: 'As cartas', tipo: 'comum', alvo: () => cartaDoTutorial('comum'), titulo: 'Hortaliça comum',
    texto: () => 'Metade das cartas é de hortaliças comuns, como o Brócolis, fáceis de achar na feira. ' +
      'Elas jogam pelo número: ganha o maior valor no atributo escolhido.' },
  { grupo: 'As cartas', tipo: 'panc', alvo: () => cartaDoTutorial('panc').querySelector('.selo'), titulo: 'PANC',
    texto: () => 'Repare na etiqueta PANC no alto da carta: o Jambu é uma planta alimentícia não convencional, ' +
      'que muita gente nem sabe que dá para comer. A outra metade das cartas é de PANCs, e elas também jogam pelo número.' },
  { grupo: 'As cartas', tipo: 'super', alvo: () => cartaDoTutorial('super'), titulo: 'Super PANC', magia: true,
    texto: () => 'A Ora-pro-nóbis é a Super PANC, a carta mais especial do jogo: ela vence qualquer hortaliça comum, ' +
      'seja qual for o atributo! Só contra outra PANC é que vale o número.' },
  { grupo: 'A mesa', alvo: () => $('adversario'), titulo: () => rival().nome, aoEntrar: () => comprarCartas(),
    texto: () => `${rival().nome} é ${doRival().o} rival, do outro lado da banca. ${doRival().ele === 'ela' ? 'Ela' : 'Ele'} não fala: ` +
      `o rosto mostra se está pensando, comemorando ou ${doRival().ele === 'ela' ? 'chateada' : 'chateado'}.` },
  { grupo: 'A mesa', alvo: () => el.slot[JOGADOR], titulo: 'A sua carta', demo: JOGADOR,
    texto: () => (modoToque()
      ? 'A cada rodada, você tira a carta de cima da sua sacola, aberta. Na sua vez, toque nela para ver de perto e escolher o atributo.'
      : 'A cada rodada, você tira a carta de cima da sua sacola, aberta. Na sua vez, clique num atributo dela.') },
  { grupo: 'A mesa', alvo: () => el.slot[COMPUTADOR], titulo: () => `A carta ${rival().de}`, demo: COMPUTADOR,
    texto: () => `A carta ${rival().de} fica virada. Na vez ${doRival().dele}, ${doRival().ele} escolhe o atributo, ` +
      `e é você quem ${toca()} na carta ${doRival().dele} para revelar.` },
  { grupo: 'A mesa', alvo: () => el.pilha[JOGADOR].parentElement, titulo: 'Sua sacola',
    texto: () => 'Aqui ficam as suas cartas; o número mostra quantas ainda vão para a mesa. ' +
      'Quando você ganha uma rodada, as duas cartas vêm para a sua sacola.' },
  { grupo: 'A mesa', alvo: () => el.pilha[COMPUTADOR].parentElement, titulo: () => `A banca ${rival().de}`,
    texto: () => `E aqui ficam as cartas ${rival().de}. Quando ${doRival().ele} ganha uma rodada, as duas cartas vão para a banca ${doRival().dele}.` },
  { grupo: 'A mesa', alvo: () => document.querySelector('.empate-area'), titulo: 'Cesta do empate',
    texto: () => 'No empate, as duas cartas vão para a cesta. Quem ganhar a próxima rodada leva a cesta inteira!' },
  { grupo: 'A mesa', titulo: 'Placar', aoEntrar: () => marcarVez(estado.vez),
    alvo: () => [el.placarCaixa, el.placarCaixa.querySelector(`.placar-${estado.vez === JOGADOR ? 'voce' : 'rival'} > .placar-vez`)],
    texto: () => `Mostra quantas cartas cada um tem e a rodada${estado.limiteRodadas ? ` (são ${estado.limiteRodadas})` : ''}. ` +
      'A aba com a bola, embaixo, mostra de quem é a vez.' },
  { grupo: 'Os botões', alvo: () => document.querySelector('.controles .botao-musica'), titulo: 'Som',
    texto: () => 'Aqui você ajusta a música, os efeitos e as vozes do narrador.' },
  { grupo: 'Os botões', alvo: () => el.botaoRadio, titulo: 'Rádio',
    texto: () => 'O narrador Agrião Bueno e o comentarista Tião da Xepa contam cada rodada pelo rádio. ' +
      `Ele começa ligado; para desligar (ou ligar de novo), é só ${tocarOuClicar()} nele.` },
  { grupo: 'Os botões', alvo: () => el.auto, titulo: 'Avançar sozinho',
    texto: () => `Ligado, as rodadas passam sozinhas, sem precisar ${tocarOuClicar()} em “Próxima rodada”. Ele começa desligado.` },
  { grupo: 'Os botões', alvo: () => el.sair, titulo: 'Sair da partida',
    texto: () => `${modoToque() ? 'Toque' : 'Clique'} duas vezes para encerrar a partida e voltar ao início.` },
];
const tutorial = { passo: null, fim: null }; // passo: -1 (regras), um índice de PASSOS_TUTORIAL ou null (fechado)

// Mostra o tutorial e resolve quando a pessoa termina (ou pula).
function executarTutorial() {
  for (const [tipo, nome] of Object.entries(CARTAS_DO_TUTORIAL)) {
    montarFrente(cartaDoTutorial(tipo).querySelector('.face'), CARTAS.find(c => c.nome === nome));
  }
  $('tutorial-regra-escolha').innerHTML = modoToque()
    ? 'Na sua vez, <b>toque na sua carta</b> e escolha um atributo. <b>Ganha o maior número!</b>'
    : 'Na sua vez, <b>clique num atributo</b> da sua carta. <b>Ganha o maior número!</b>';
  $('tutorial-regra-fim').innerHTML = estado.limiteRodadas
    ? `<b>Partida rápida:</b> depois de ${estado.limiteRodadas} rodadas, vence quem tiver mais cartas.`
    : '<b>Partida clássica:</b> vence quem ficar com todas as cartas.';
  $('tutorial').hidden = false;
  mostrarPassoTutorial(-1);
  return new Promise(resolve => { tutorial.fim = resolve; });
}

// Tira da mesa os avisos de toque mostrados como exemplo num passo do tutorial.
function limparDemosDoTutorial() {
  mesa.emJogo[JOGADOR]?.el.classList.remove('demo', 'ampliar', 'escolhendo');
  mesa.emJogo[COMPUTADOR]?.el.classList.remove('demo', 'mostrar');
}

function mostrarPassoTutorial(i) {
  tutorial.passo = i;
  const regras = i < 0;
  const passo = regras ? null : PASSOS_TUTORIAL[i];
  limparDemosDoTutorial();
  if (passo?.aoEntrar) passo.aoEntrar();
  // o aviso de toque de verdade na carta do passo
  const demo = passo?.demo && mesa.emJogo[passo.demo];
  if (demo) demo.el.classList.add('demo', ...(passo.demo === JOGADOR ? (modoToque() ? ['ampliar', 'escolhendo'] : ['escolhendo']) : ['mostrar']));
  $('tutorial').classList.toggle('nas-regras', regras); // nas regras, o fundo todo escurece; nos passos, o anel faz isso
  $('tutorial-regras').hidden = !regras;
  $('tutorial-cartas').hidden = !passo?.tipo;
  $('tutorial-foco').hidden = regras;
  $('tutorial-dica').hidden = regras;
  // no passo da Super PANC, a música vira o tema dela; fora dele, samba
  Musica.mudarTema(passo?.magia ? 'magia' : 'samba');
  if (regras) {
    $('tutorial-regras').scrollTop = 0;
    $('tutorial-entendi').focus({ preventScroll: true });
    return;
  }
  // a carta do passo fica em foco (na PANC, a etiqueta cresce; a Super PANC ganha raios e brilho)
  document.querySelectorAll('.tutorial-carta').forEach(carta => {
    carta.classList.toggle('em-foco', carta.dataset.tipo === passo.tipo);
    carta.classList.toggle('magica', carta.dataset.tipo === passo.tipo && Boolean(passo.magia));
  });
  const doGrupo = PASSOS_TUTORIAL.filter(p => p.grupo === passo.grupo);
  $('tutorial-passo').textContent = `${passo.grupo} · ${doGrupo.indexOf(passo) + 1} de ${doGrupo.length}`;
  escreverTexto($('tutorial-dica-titulo'), typeof passo.titulo === 'function' ? passo.titulo() : passo.titulo);
  escreverTexto($('tutorial-dica-texto'), passo.texto());
  $('tutorial-dica').classList.toggle('magica', Boolean(passo.magia));
  $('tutorial-foco').classList.toggle('retangular', Boolean(passo.tipo) || passo.grupo === 'A mesa');
  $('tutorial-proximo').textContent = i === PASSOS_TUTORIAL.length - 1 ? 'Começar!' : 'Próximo';
  posicionarFoco();
  reanimar($('tutorial-dica'), 'surgindo');
  reanimar($('tutorial-foco'), 'surgindo');
  $('tutorial-proximo').focus({ preventScroll: true });
}

function avancarTutorial() {
  if (tutorial.passo === null) return;
  Sons.tocar('clique');
  if (tutorial.passo < PASSOS_TUTORIAL.length - 1) mostrarPassoTutorial(tutorial.passo + 1);
  else fecharTutorial();
}

function fecharTutorial() {
  if (tutorial.passo === null) return;
  tutorial.passo = null;
  limparDemosDoTutorial();
  $('tutorial').hidden = true;
  Musica.mudarTema('samba');
  const fim = tutorial.fim;
  tutorial.fim = null;
  if (fim) fim();
}

// O anel fica em volta do que o passo explica (a sombra enorme dele escurece o resto da tela) e a dica, ao lado,
// onde couber: embaixo (computador), à direita (celular em pé, com os botões na lateral), em cima ou à esquerda.
// Nas cartas, a dica fica ao lado da fileira inteira (para não cobrir as outras), com o bico apontando o alvo.
function posicionarFoco() {
  const passo = PASSOS_TUTORIAL[tutorial.passo];
  // com mais de um alvo (o placar e a aba da vez), o anel abraça todos
  const caixas = [].concat(passo.alvo()).map(elemento => elemento.getBoundingClientRect());
  const borda = (f, lado) => f(...caixas.map(c => c[lado]));
  const alvo = { left: borda(Math.min, 'left'), top: borda(Math.min, 'top'), right: borda(Math.max, 'right'), bottom: borda(Math.max, 'bottom') };
  alvo.width = alvo.right - alvo.left;
  alvo.height = alvo.bottom - alvo.top;
  const ancora = passo.tipo ? $('tutorial-cartas-fila').getBoundingClientRect() : alvo;
  const folga = passo.tipo ? 6 : 7;
  Object.assign($('tutorial-foco').style, {
    left: `${alvo.left - folga}px`,
    top: `${alvo.top - folga}px`,
    width: `${alvo.width + folga * 2}px`,
    height: `${alvo.height + folga * 2}px`,
  });
  const dica = $('tutorial-dica');
  const d = dica.getBoundingClientRect();
  const margem = 10;
  const distancia = 20;
  const cx = alvo.left + alvo.width / 2;
  const cy = alvo.top + alvo.height / 2;
  let lado;
  let x;
  let y;
  if (ancora.bottom + distancia + d.height <= innerHeight - margem) {
    lado = 'abaixo'; x = cx - d.width / 2; y = ancora.bottom + distancia;
  } else if (ancora.right + distancia + d.width <= innerWidth - margem) {
    lado = 'direita'; x = ancora.right + distancia; y = cy - d.height / 2;
  } else if (ancora.top - distancia - d.height >= margem) {
    lado = 'acima'; x = cx - d.width / 2; y = ancora.top - distancia - d.height;
  } else if (ancora.left - distancia - d.width >= margem) {
    lado = 'esquerda'; x = ancora.left - distancia - d.width; y = cy - d.height / 2;
  } else {
    // não cabe ao lado (alvo alto e largo, como as duas bancas no celular): no meio da tela, sem bico
    lado = 'meio'; x = (innerWidth - d.width) / 2; y = (innerHeight - d.height) / 2;
  }
  x = limitar(x, margem, innerWidth - d.width - margem);
  y = limitar(y, margem, innerHeight - d.height - margem);
  dica.style.left = `${x}px`;
  dica.style.top = `${y}px`;
  dica.dataset.lado = lado;
  // o bico da dica aponta para o meio do botão
  dica.style.setProperty('--bico-x', `${limitar(cx - x, 24, d.width - 24)}px`);
  dica.style.setProperty('--bico-y', `${limitar(cy - y, 24, d.height - 24)}px`);
}

function montarTutorial() {
  $('tutorial-entendi').addEventListener('click', () => { Sons.tocar('clique'); mostrarPassoTutorial(0); });
  $('tutorial-proximo').addEventListener('click', avancarTutorial);
  document.querySelectorAll('.tutorial-pular').forEach(botao => botao.addEventListener('click', fecharTutorial));
  document.addEventListener('keydown', evento => {
    if (tutorial.passo === null) return;
    if (evento.key === 'Escape') { fecharTutorial(); return; }
    if (evento.key !== 'Tab') return;
    // o foco do teclado fica dentro do tutorial
    const botoes = [...$('tutorial').querySelectorAll('button')].filter(botao => botao.offsetParent);
    const i = botoes.indexOf(document.activeElement);
    evento.preventDefault();
    botoes[(i + (evento.shiftKey ? -1 : 1) + botoes.length) % botoes.length].focus();
  });
  window.addEventListener('resize', () => { if (tutorial.passo !== null && tutorial.passo >= 0) posicionarFoco(); });
}

// ---------- Sair da partida (pede confirmação com um segundo toque) ----------

function sair() {
  if (!el.sair.classList.contains('confirmar')) {
    el.sair.classList.add('confirmar');
    el.sair.setAttribute('aria-label', 'Toque de novo para sair da partida');
    timerSair = setTimeout(restaurarSair, 3000);
    return;
  }
  restaurarSair();
  fecharZoom(false);
  cancelarTimers();
  geracao++;
  estado = null;
  voltarParaVitrine(); // como no fim da partida: a próxima pessoa começa da vitrine
}

function restaurarSair() {
  clearTimeout(timerSair);
  el.sair.classList.remove('confirmar');
  el.sair.setAttribute('aria-label', 'Sair da partida');
}

// ---------- Som e avanço automático ----------

function atualizarControles() {
  el.som.setAttribute('aria-pressed', String(config.som));
  el.som.title = config.som ? 'Efeitos ligados' : 'Efeitos desligados';
  el.voz.setAttribute('aria-pressed', String(config.voz));
  el.voz.title = config.voz ? 'Vozes ligadas' : 'Vozes desligadas';
  el.botaoRadio.setAttribute('aria-pressed', String(config.radio));
  el.botaoRadio.title = config.radio ? 'Rádio ligado (narrador e Tião)' : 'Rádio desligado';
  el.radio.classList.toggle('desligado', !config.radio);
  el.auto.setAttribute('aria-pressed', String(config.auto));
  el.auto.title = config.auto ? 'Avançar sozinho: sim' : 'Avançar sozinho: não';
  // o botão único de som fica riscado quando não sai som nenhum
  const algumSom = config.volMusica > 0 || (config.volSons > 0 && (config.som || config.voz));
  el.musica.forEach(botao => botao.setAttribute('aria-pressed', String(algumSom)));
  for (const grupo of el.painelVolume.querySelectorAll('.volume-niveis')) {
    const atual = config[CHAVE_VOLUME[grupo.dataset.canal]];
    grupo.querySelectorAll('.volume-nivel').forEach(botao => {
      const n = Number(botao.dataset.nivel);
      botao.setAttribute('aria-checked', String(n === atual));
      botao.classList.toggle('aceso', n > 0 && n <= atual);
    });
  }
  Sons.ligado = config.som;
  Sons.vozLigada = config.voz;
  Sons.volume = VOLUMES.sons[config.volSons];
  Musica.volume = VOLUMES.musica[config.volMusica];
  Musica.ligada = config.volMusica > 0;
}

// ---------- Som (painel do botão do alto-falante) ----------

// Seis níveis por canal: um "mudo" e cinco barras de altura crescente.
function montarPainelVolume() {
  for (const grupo of el.painelVolume.querySelectorAll('.volume-niveis')) {
    const nome = grupo.dataset.canal === 'musica' ? 'Música' : 'Vozes e efeitos';
    for (let n = 0; n <= 5; n++) {
      const botao = document.createElement('button');
      botao.type = 'button';
      botao.className = 'volume-nivel' + (n === 0 ? ' volume-mudo' : '');
      botao.dataset.nivel = n;
      botao.style.setProperty('--n', n);
      botao.setAttribute('role', 'radio');
      botao.setAttribute('aria-label', n === 0 ? `${nome}: desligado` : `${nome}: nível ${n}`);
      botao.innerHTML = n === 0 ? '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 6l12 12M18 6L6 18"/></svg>' : '<span></span>';
      botao.addEventListener('click', () => escolherVolume(grupo.dataset.canal, n));
      grupo.appendChild(botao);
    }
  }
}

function escolherVolume(canal, nivel) {
  Sons.liberarAudio();
  config[CHAVE_VOLUME[canal]] = nivel;
  atualizarControles();
  salvarPreferencias();
  if (canal === 'sons') Sons.tocar('clique'); // para ouvir como ficou
}

let botaoDoPainel = null; // o botão que abriu o painel (para pôr o painel ao lado dele)
let painelFechadoEm = 0;  // na vitrine, o toque que só fecha o painel não leva ao cadastro

function alternarPainelVolume(evento) {
  evento.stopPropagation(); // na vitrine, o toque no botão não leva ao cadastro
  Sons.liberarAudio();
  if (!el.painelVolume.hidden && botaoDoPainel === evento.currentTarget) fecharPainelVolume();
  else abrirPainelVolume(evento.currentTarget);
}

function abrirPainelVolume(botao) {
  botaoDoPainel = botao;
  el.musica.forEach(b => b.setAttribute('aria-expanded', String(b === botao)));
  const painel = el.painelVolume;
  painel.hidden = false;
  // embaixo do botão; se não couber (no celular em pé, os controles ficam embaixo), em cima
  const b = botao.getBoundingClientRect();
  const p = painel.getBoundingClientRect();
  const margem = 10;
  const top = b.bottom + margem + p.height <= innerHeight ? b.bottom + margem : b.top - margem - p.height;
  const left = Math.min(Math.max(margem, b.right - p.width), innerWidth - p.width - margem);
  painel.style.top = `${Math.max(margem, top)}px`;
  painel.style.left = `${b.left < innerWidth / 2 ? Math.max(margem, b.left) : left}px`;
  const marcado = painel.querySelector('.volume-nivel[aria-checked="true"]');
  if (marcado) marcado.focus({ preventScroll: true });
}

function fecharPainelVolume() {
  if (el.painelVolume.hidden) return;
  el.painelVolume.hidden = true;
  el.musica.forEach(b => b.setAttribute('aria-expanded', 'false'));
  if (botaoDoPainel && botaoDoPainel.offsetParent) botaoDoPainel.focus({ preventScroll: true });
}

function alternarSom() {
  config.som = !config.som;
  atualizarControles();
  salvarPreferencias();
  Sons.tocar('clique');
}

function alternarVoz() {
  config.voz = !config.voz;
  atualizarControles();
  salvarPreferencias();
  Sons.tocar('clique');
}

// O rádio liga e desliga a transmissão (narrador e Tião); desligado no meio de uma fala, ela para na hora.
function alternarRadio() {
  config.radio = !config.radio;
  atualizarControles();
  salvarPreferencias();
  Sons.tocar('clique');
  if (!config.radio && el.radio.classList.contains('falando')) Sons.pararVoz();
  if (!config.radio) calarRadio();
}

function alternarAuto() {
  config.auto = !config.auto;
  atualizarControles();
  salvarPreferencias();
  // esperando você virar a carta do rival: com o avanço ligado, ela vira sozinha
  if (revelarRival) {
    if (config.auto) agendarRevelacao();
    else clearTimeout(timerRevelar);
    return;
  }
  const aguardando = resultadoNaTela() && !estado.fim && !el.explicacao.hidden;
  if (!aguardando) return;
  if (config.auto) iniciarAvancoAutomatico();
  else pararAvancoAutomatico();
}

// ---------- Cadastro (nome e e-mail, opcional) ----------

function aplicarNome(nome) {
  nomeJogador = nome;
  $('placar-nome-jogador').textContent = nome || 'Você';
  $('fim-nome-jogador').textContent = nome || 'Você';
}

function abrirCadastro() {
  $('campo-nome').value = nomeJogador;
  $('campo-email').value = '';
  $('campo-consentimento').checked = false;
  $('cadastro-erro').hidden = true;
  mostrarTela('cadastro');
}

function concluirCadastro(evento) {
  evento.preventDefault();
  const dados = {
    nome: $('campo-nome').value.trim().replace(/\s+/g, ' '),
    email: $('campo-email').value.trim(),
    consentimento: $('campo-consentimento').checked,
  };
  const erro = Cadastro.validar(dados);
  $('cadastro-erro').hidden = !erro;
  if (erro) {
    $('cadastro-erro').textContent = erro;
    return;
  }
  Cadastro.salvar(dados.nome);
  Cadastro.enviar(dados); // segue em segundo plano; o jogo não espera a planilha
  aplicarNome(dados.nome);
  entrarNoAlbum(dados.email);
  mostrarTela('inicio');
}

function pularCadastro() {
  aplicarNome(nomeJogador); // segue com o nome lembrado neste aparelho (ou "Você")
  entrarNoAlbum(''); // sem e-mail, sem álbum
  mostrarTela('inicio');
}

// ---------- Preferências (lembradas neste navegador) ----------

function carregarPreferencias() {
  try {
    const salvas = JSON.parse(localStorage.getItem(CHAVE_PREFERENCIAS)) || {};
    if (salvas.modo in MODOS) config.modo = salvas.modo;
    if (salvas.dificuldade in DIFICULDADES) config.dificuldade = salvas.dificuldade;
    if (typeof salvas.som === 'boolean') config.som = salvas.som;
    if (typeof salvas.voz === 'boolean') config.voz = salvas.voz;
    for (const chave of ['volMusica', 'volSons']) {
      if (Number.isInteger(salvas[chave]) && salvas[chave] >= 0 && salvas[chave] <= 5) config[chave] = salvas[chave];
    }
    if (salvas.musica === false && !('volMusica' in salvas)) config.volMusica = 0; // quem tinha desligado a música
  } catch (e) { /* sem armazenamento: usa o padrão */ }
  document.querySelector(`input[name="modo"][value="${config.modo}"]`).checked = true;
  document.querySelector(`input[name="dificuldade"][value="${config.dificuldade}"]`).checked = true;
  atualizarControles();
}

function salvarPreferencias() {
  // "avançar sozinho" e o rádio não ficam guardados: cada pessoa começa com o avanço desligado e o rádio ligado
  const { auto, radio, ...guardar } = config;
  try { localStorage.setItem(CHAVE_PREFERENCIAS, JSON.stringify(guardar)); } catch (e) { /* ignora */ }
}

// ---------- Eventos ----------

preCarregarImagens();
carregarPreferencias();
montarZoom();
montarFicha();
montarTutorial();
montarPainelVolume();
atualizarControles();
montarLeque($('leque'), CARTAS_DO_LEQUE);
montarLeque($('leque-vitrine'), CARTAS_DA_VITRINE);

// O jogo abre na vitrine; o cadastro vem depois do primeiro toque, já com o nome lembrado neste aparelho.
const jogadorSalvo = Cadastro.carregar();
aplicarNome(jogadorSalvo ? jogadorSalvo.nome : '');
mostrarTela('vitrine');
// um toque (ou uma tecla) em qualquer lugar da vitrine leva ao cadastro
telas.vitrine.addEventListener('click', () => { if (Date.now() - painelFechadoEm > 400) abrirCadastro(); });
document.addEventListener('keydown', evento => {
  if (!telas.vitrine.hidden && el.painelVolume.hidden && !evento.repeat && !['Tab', 'Escape'].includes(evento.key)) abrirCadastro();
});
$('form-cadastro').addEventListener('submit', concluirCadastro);
$('botao-pular').addEventListener('click', pularCadastro);

$('botao-jogar').addEventListener('click', () => {
  Sons.liberarAudio(); // o navegador só libera o áudio dentro de um clique
  config.modo = document.querySelector('input[name="modo"]:checked').value;
  config.dificuldade = document.querySelector('input[name="dificuldade"]:checked').value;
  salvarPreferencias();
  iniciarPartida();
});
el.continuar.addEventListener('click', continuar);
$('botao-seguir').addEventListener('click', continuar);
$('botao-rever').addEventListener('click', reabrirExplicacao);
$('explicacao-fechar').addEventListener('click', fecharExplicacao);
// Depois da revelação, um toque num ponto livre da mesa pula a etapa: a comparação ou a fala do rádio.
el.tabuleiro.addEventListener('click', evento => {
  if (evento.target.closest('button, .explicacao-placa')) return;
  if (pularEtapa) pularEtapa();
});
// o narrador e o Tião do bloco do celular são as mesmas animações do rádio; um toque no bloco pula a fala
for (const quem of ['narrador', 'comentarista']) {
  const animacoes = document.querySelectorAll(`.locutor-${quem} img`);
  el.cabine.querySelector(`.cabine-${quem}`).append(...[...animacoes].map(img => img.cloneNode(true)));
}
el.cabine.addEventListener('click', () => { if (pularEtapa) pularEtapa(); });
el.som.addEventListener('click', alternarSom);
el.voz.addEventListener('click', alternarVoz);
el.auto.addEventListener('click', alternarAuto);
el.botaoRadio.addEventListener('click', alternarRadio);
el.musica.forEach(botao => botao.addEventListener('click', alternarPainelVolume));
// o painel fecha com Esc, com um toque fora dele ou quando a tela muda de tamanho
el.painelVolume.addEventListener('click', evento => evento.stopPropagation());
document.addEventListener('pointerdown', evento => {
  if (el.painelVolume.hidden || evento.target.closest('#painel-volume, .botao-musica')) return;
  fecharPainelVolume();
  painelFechadoEm = Date.now();
});
document.addEventListener('keydown', evento => { if (evento.key === 'Escape') fecharPainelVolume(); });
window.addEventListener('resize', fecharPainelVolume);
// A música começa no primeiro toque (o navegador não deixa tocar antes) e abaixa enquanto alguém fala.
Sons.aoFalar = Musica.abafar;
for (const tipo of ['pointerdown', 'keydown']) {
  document.addEventListener(tipo, () => { Sons.liberarAudio(); if (config.volMusica > 0) Musica.tocar(); }, { capture: true });
}
el.sair.addEventListener('click', sair);
$('botao-de-novo').addEventListener('click', iniciarPartida);
$('botao-trocar-rival').addEventListener('click', trocarRival);
$('botao-album').addEventListener('click', abrirAlbum);
$('botao-album-cadastro').addEventListener('click', abrirCadastro);
$('botao-voltar-album').addEventListener('click', () => {
  mostrarTela('inicio');
  $('botao-album').focus();
});
$('botao-menu').addEventListener('click', voltarParaVitrine);

let timerRedimensionar = null;
window.addEventListener('resize', () => {
  clearTimeout(timerRedimensionar);
  timerRedimensionar = setTimeout(() => {
    reposicionarMesa();
    if (!el.revelacao.hidden) posicionarRevelacao();
  }, 80);
});
