// Protótipo da rodada em duelo (prototipo.html): a planta salta da carta e disputa a rodada em cima da banca.
// As regras são as do jogo (jogo.js, ia.js, cartas.js); aqui fica só a tela, sem bibliotecas: animações com a Web
// Animations API do navegador e partículas num canvas de baixa resolução, para combinar com o 3D dos mascotes.
//
// Uma rodada: as cartas chegam → a escolha (na sua vez) ou o palpite (na vez do rival) → a carta bate na banca e o
// rival aparece → a balança pesa os dois valores → o poder do atributo e o golpe → o bafo leva as cartas.
// Regra dos efeitos: todos informam alguma coisa (quanto maior a diferença, maior o golpe).

const $ = id => document.getElementById(id);
const palco = $('palco'), camera = $('camera');
const PROPORCAO = 708 / 1181; // da carta
const LADOS = [JOGADOR, COMPUTADOR];
const outro = lado => (lado === JOGADOR ? COMPUTADOR : JOGADOR);
const limitar = (n, min, max) => Math.max(min, Math.min(max, n));
const entre = (a, b) => a + Math.random() * (b - a);
const calmo = matchMedia('(prefers-reduced-motion: reduce)').matches;
let ritmo = 1; // 1 = normal (os testes aceleram)
const pausa = ms => new Promise(r => setTimeout(r, ms / ritmo));

// O que cada atributo faz no corpo, em uma imagem e duas ou três palavras
const PODERES = {
  proteina:    { imagem: 'musculo',  frase: 'Proteína faz',     grito: 'Músculo!' },
  carboidrato: { imagem: 'raio',     frase: 'Carboidrato dá',   grito: 'Energia!' },
  fibras:      { imagem: 'vassoura', frase: 'Fibra faz',        grito: 'Faxina!' },
  calorias:    { imagem: 'chama',    frase: 'Gastar calorias é', grito: 'Suadeira!' },
  super:       { imagem: 'estrela',  frase: 'Super PANC',       grito: 'Venceu!' },
};
const imagemDoPoder = chave => `img/duelo/${PODERES[chave].imagem}.webp`;
const nomeCurto = atributo => atributo.nome.split(' ')[0];

// ---------- medidas ----------

const M = {}; // medidas da tela em px, refeitas quando ela muda de tamanho

function medir() {
  const W = innerWidth, H = innerHeight, emPe = H > W * 1.05;
  const lona = limitar(H * 0.1, 38, 100), bandeira = limitar(Math.min(W * 0.05, H * 0.045), 15, 36);
  const px = Math.max(W / 640, H / (emPe ? 620 : 400));
  const chao = H * (emPe ? 0.47 : 0.7);
  const margem = emPe ? 12 : Math.max(14, W * 0.014);
  const ch = emPe ? Math.min(H - chao - 46, W * 0.62 / PROPORCAO) : Math.min(H * 0.8, W * 0.24 / PROPORCAO);
  const cw = ch * PROPORCAO;
  const lateral = emPe ? 0 : margem + cw * 0.94;          // o que as cartas ocupam de cada lado do palco
  const arena = W - 2 * lateral;
  const ceu = chao - lona - bandeira * 1.3;
  const mascote = emPe ? Math.min(W * 0.46, ceu * 0.62) : Math.min(H * 0.4, arena * 0.43);
  const braco = arena / 2 - mascote * 0.5;                 // do meio da banca até cada mascote: o braço da balança
  const b = braco / 144, eixo = lona + bandeira * 0.8 + 30 * b;
  const curso = braco * 0.3;                               // quanto cada prato sobe ou desce
  Object.assign(M, {
    W, H, emPe, lona, bandeira, px, chao, margem, ch, cw, mascote, b, braco, eixo, curso, banca: chao - 45 * px,
    corrente: chao - curso - eixo,                         // com a balança inclinada, o prato de quem ganha toca a banca
    x: { [JOGADOR]: W / 2 - braco, [COMPUTADOR]: W / 2 + braco },
    letra: limitar(Math.min(W, H) * 0.085, 26, 70),
  });
  const monte = limitar(H * 0.06, 25, 50);
  const rival = Math.min(W * 0.5, (M.banca - lona) * 0.82);
  const vars = {
    '--px': px, '--banca': `${M.banca}px`, '--chao': `${chao}px`, '--lona-h': `${lona}px`, '--bandeira': `${bandeira}px`,
    '--mascote': `${mascote}px`, '--x-jogador': `${M.x[JOGADOR]}px`, '--x-computador': `${M.x[COMPUTADOR]}px`,
    '--rival': `${rival}px`, '--rival-x': `${W / 2}px`, '--radio': `${mascote * 0.4}px`, '--corrente': `${M.corrente}px`,
    '--radio-x': `${emPe ? margem + mascote * 0.25 : lateral + mascote * 0.22}px`, '--radio-y': `${lona + (emPe ? monte * 1.9 : bandeira * 0.3)}px`,
    '--cw': `${cw}px`, '--monte': `${monte}px`, '--letra': `${M.letra}px`,
    '--som-x': `${lateral + 34}px`, '--mao': `${Math.min(W * 0.5, H * 0.42)}px`,
  };
  for (const [nome, valor] of Object.entries(vars)) palco.style.setProperty(nome, valor);
  palco.classList.toggle('em-pe', emPe);
  for (const parte of [$('balanca'), $('balanca-frente')]) { parte.style.setProperty('--b', b); parte.style.top = `${eixo}px`; }
  Efeitos.medir();
  for (const lado of LADOS) if (cartas[lado]) cartas[lado].el.style.transform = transformar(poseDaCarta(lado, cartas[lado].momento));
}

// Onde cada carta fica (centro, escala e giro) em cada momento da rodada
function poseDaCarta(lado, momento) {
  const { W, H, emPe, margem, ch, cw, chao } = M;
  const meu = lado === JOGADOR;
  const monte = $(`monte-${lado}`).getBoundingClientRect();
  if (momento === 'monte') return { x: monte.x + monte.width / 2, y: monte.y + monte.height / 2, s: monte.width / cw, r: meu ? -9 : 9 };
  if (momento === 'pilha') return { x: W / 2 + (meu ? -8 : 8), y: emPe ? chao + 34 + ch * 0.45 : H - ch * 0.36, s: emPe ? 0.7 : 0.56, r: meu ? -7 : 6 };
  const topo = chao + (momento === 'escolha' ? 30 : M.letra * 2.1); // (em pé: as cartas ficam embaixo da banca)
  const s = momento === 'escolha' ? (meu ? 1 : emPe ? 0.5 : 0.7) : emPe ? Math.min(1, (W / 2 - 18) / cw, (H - topo - 12) / ch) : 0.82;
  const x = emPe && momento !== 'escolha' ? W * 0.25 : margem + cw * s / 2;
  return { x: meu ? x : W - x, y: emPe ? topo + ch * s / 2 : H - margem - ch * s / 2, s, r: meu ? -1.2 : 1.2 };
}
const transformar = ({ x, y, s, r }) => `translate(${x - M.cw / 2}px, ${y - M.ch / 2}px) rotate(${r}deg) scale(${s})`;

// ---------- animação ----------

// Anima e deixa o elemento no último quadro. A promessa termina junto com a animação.
async function animar(el, quadros, duracao, easing = 'ease-out', opcoes = {}) {
  const a = el.animate(quadros, { duration: duracao / ritmo, easing, fill: 'forwards', ...opcoes });
  try { await a.finished; } catch { return; }
  if (el.isConnected) { try { a.commitStyles(); } catch { /* fora da tela: fica como está */ } }
  a.cancel();
}

let foco = { x: 0, y: 0, z: 1 };
const doFoco = ({ x, y, z }) => `translate(${limitar(M.W / 2 - x * z, M.W - M.W * z, 0)}px, ${limitar(M.H / 2 - y * z, M.H - M.H * z, 0)}px) scale(${z})`;
function focar(x, y, z, ms = 300, easing = 'cubic-bezier(.2, .8, .3, 1)') {
  if (calmo) return Promise.resolve();
  foco = { x, y, z };
  return animar(camera, [{ transform: doFoco(foco) }], ms, easing);
}
const abrirCamera = (ms = 350) => focar(M.W / 2, M.H / 2, 1, ms);

function tremer(forca) { // 0 a 1
  if (calmo) return;
  const base = doFoco({ ...foco, z: Math.max(foco.z, 1.04) });
  const n = 7 + Math.round(forca * 6), quadros = [];
  for (let i = 0; i <= n; i++) {
    const f = (4 + 20 * forca) * (1 - i / n);
    quadros.push({ transform: i === n ? doFoco(foco) : `translate(${entre(-f, f)}px, ${entre(-f, f)}px) ${base}` });
  }
  camera.animate(quadros, { duration: (220 + 330 * forca) / ritmo });
}

// ---------- partículas ----------

const Efeitos = (() => {
  const tela = $('efeitos'), ctx = tela.getContext('2d');
  const G = 3; // cada pixel do canvas ocupa 3 px da tela
  let lista = [], rodando = false, antes = 0, congelado = 0;
  const emissores = new Set();

  function medirTela() { tela.width = Math.ceil(innerWidth / G); tela.height = Math.ceil(innerHeight / G); }
  function acordar() { if (!rodando) { rodando = true; antes = performance.now(); requestAnimationFrame(passo); } }
  function nova(p) { if (lista.length < 700) lista.push({ vx: 0, vy: 0, g: 0, t: 0, vida: 0.6, tam: 2, cor: '#fff', forma: 'quadrado', atrito: 0, ...p }); acordar(); }

  function passo(agora) {
    const dt = limitar((agora - antes) / 1000, 0, 0.05) * ritmo; // (o primeiro quadro pode vir com a hora de antes)
    antes = agora;
    if (agora >= congelado) {
      for (const e of emissores) e(dt);
      for (const p of lista) {
        p.t += dt;
        p.vy += p.g * dt;
        const f = Math.exp(-p.atrito * dt);
        p.vx *= f; p.vy *= f;
        p.x += p.vx * dt; p.y += p.vy * dt;
        if (p.piso && p.y > p.piso) { p.y = p.piso; p.vy *= -0.4; p.vx *= 0.7; }
      }
      lista = lista.filter(p => p.t < p.vida);
    }
    ctx.clearRect(0, 0, tela.width, tela.height);
    for (const p of lista) desenhar(p, p.t / p.vida);
    if (lista.length || emissores.size) requestAnimationFrame(passo);
    else rodando = false;
  }

  function desenhar(p, k) {
    const x = p.x / G, y = p.y / G;
    ctx.fillStyle = ctx.strokeStyle = Array.isArray(p.cor) ? p.cor[Math.min(p.cor.length - 1, Math.floor(k * p.cor.length))] : p.cor;
    if (p.forma === 'onda') {
      ctx.lineWidth = Math.max(1, p.tam * (1 - k));
      ctx.beginPath();
      ctx.ellipse(x, y, p.raio * (1 - (1 - k) ** 3) / G, p.raio * (1 - (1 - k) ** 3) * (p.chata ?? 1) / G, 0, 0, 7);
      ctx.stroke();
    } else if (p.forma === 'risco') {
      const v = Math.hypot(p.vx, p.vy) || 1, c = p.comp * (1 - k) / G;
      ctx.lineWidth = p.tam;
      ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(x - p.vx / v * c, y - p.vy / v * c); ctx.stroke();
    } else if (p.forma === 'faisca') { // um raio quebrado entre dois pontos, que muda a cada quadro
      ctx.lineWidth = p.tam;
      ctx.beginPath(); ctx.moveTo(x, y);
      for (let i = 1; i < 6; i++) ctx.lineTo(x + (p.x2 / G - x) * i / 6 + entre(-6, 6), y + (p.y2 / G - y) * i / 6 + entre(-6, 6));
      ctx.lineTo(p.x2 / G, p.y2 / G); ctx.stroke();
    } else {
      const t = Math.max(1, Math.round(p.tam * (p.cresce ? 1 + k : 1 - k * 0.7)));
      if (p.some && (Math.round(x) + Math.round(y)) % 2 && k > 0.6) return;
      ctx.fillRect(Math.round(x - t / 2), Math.round(y - t / 2), t, p.fina ? Math.max(1, t >> 1) : t);
    }
  }

  const esc = () => M.mascote / 230; // os efeitos acompanham o tamanho do mascote
  return {
    medir: medirTela,
    nova,
    congelar(ms) { congelado = performance.now() + ms / ritmo; },
    // emite enquanto não chamarem a função devolvida
    emitir(porSegundo, criar) {
      let resto = 0;
      const e = dt => { resto += dt * porSegundo; while (resto >= 1) { resto--; nova(criar()); } };
      emissores.add(e); acordar();
      return () => emissores.delete(e);
    },
    poeira(x, y, n = 14, forca = 1) {
      for (let i = 0; i < n; i++) {
        const l = i % 2 ? 1 : -1;
        nova({ x: x + l * entre(0, 20), y, vx: l * entre(40, 240) * forca * esc(), vy: entre(-90, -10) * forca * esc(), g: 60, atrito: 3, vida: entre(0.3, 0.7), tam: entre(2, 4.5), cresce: true, some: true, cor: ['#FFF3D6', '#E9D3A2', '#CFB27C'] });
      }
    },
    explosao(x, y, forca, cores) {
      const e = esc() * (0.6 + forca);
      nova({ forma: 'onda', x, y, raio: 190 * e, tam: 7, vida: 0.35, cor: '#fff' });
      if (forca > 0.35) nova({ forma: 'onda', x, y, raio: 300 * e, tam: 5, vida: 0.5, cor: cores[0] });
      for (let i = 0; i < 12 + 26 * forca; i++) {
        const a = entre(0, 7), v = entre(260, 760) * e;
        nova({ forma: 'risco', x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, atrito: 3, comp: 60 * e, vida: entre(0.2, 0.5), tam: 2, cor: cores[i % cores.length] });
      }
      for (let i = 0; i < 14 + 70 * forca; i++) {
        const a = entre(0, 7), v = entre(60, 520) * e;
        nova({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 120 * e, g: 900, piso: M.chao + entre(0, 30), vida: entre(0.5, 1.2), tam: entre(2, 5 + 3 * forca), cor: cores[i % cores.length] });
      }
    },
    confete(n) {
      for (let i = 0; i < n; i++) nova({ x: entre(0, M.W), y: entre(-160, M.lona), vx: entre(-40, 40), vy: entre(80, 220), g: 60, atrito: 0.5, vida: entre(2, 3.6), tam: entre(3, 5), fina: i % 2, cor: ['#D93A2B', '#FFC93C', '#3FBF4F', '#2E7FB8', '#fff'][i % 5] });
    },
  };
})();

const CORES = {
  proteina: ['#FF8A5C', '#FFE14D', '#D93A2B'], carboidrato: ['#FFE14D', '#FFFFFF', '#F2A516'], fibras: ['#7ED957', '#D9F2B0', '#3B9A57'],
  calorias: ['#F0541E', '#FFC93C', '#A92A10'], super: ['#FFD84A', '#FFFFFF', '#FF7AD9', '#7AF0FF'], empate: ['#FFFFFF', '#F0A020', '#E9D3A2'],
};

// ---------- barulhos do duelo (os outros vêm de sons.js) ----------

const Barulho = (() => {
  function tom(f0, f1, dur, { tipo = 'triangle', volume = 0.15, quando = 0 } = {}) {
    const ctx = Sons.ligado && Sons.liberarAudio();
    if (!ctx) return;
    const t = ctx.currentTime + quando, o = ctx.createOscillator(), g = ctx.createGain();
    o.type = tipo;
    o.frequency.setValueAtTime(f0, t);
    o.frequency.exponentialRampToValueAtTime(f1, t + dur);
    g.gain.setValueAtTime(volume, t);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    o.connect(g).connect(ctx.destination);
    o.start(t); o.stop(t + dur + 0.02);
  }
  function chiado(f0, f1, dur, { tipo = 'bandpass', volume = 0.2, quando = 0, q = 0.8 } = {}) {
    const ctx = Sons.ligado && Sons.liberarAudio();
    if (!ctx) return;
    const t = ctx.currentTime + quando, n = Math.floor(ctx.sampleRate * dur), buffer = ctx.createBuffer(1, n, ctx.sampleRate), d = buffer.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = Math.random() * 2 - 1;
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter(), g = ctx.createGain();
    s.buffer = buffer; f.type = tipo; f.Q.value = q;
    f.frequency.setValueAtTime(f0, t); f.frequency.exponentialRampToValueAtTime(f1, t + dur);
    g.gain.setValueAtTime(volume, t); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
    s.connect(f).connect(g).connect(ctx.destination); s.start(t);
  }
  return {
    pulo: () => tom(220, 620, 0.2, { volume: 0.12 }),
    conta: k => tom(260 + 760 * k, 280 + 780 * k, 0.07, { tipo: 'square', volume: 0.045 }),
    corda: () => { chiado(500, 1800, 0.3, { volume: 0.06 }); tom(1500, 1400, 0.5, { tipo: 'sine', volume: 0.07, quando: 0.3 }); },
    sobe: () => tom(120, 700, 0.5, { tipo: 'sawtooth', volume: 0.05 }),
    proteina: () => { for (let i = 0; i < 3; i++) tom(130 + 50 * i, 240 + 70 * i, 0.16, { tipo: 'square', volume: 0.08, quando: i * 0.17 }); },
    carboidrato: () => { for (let i = 0; i < 5; i++) tom(entre(900, 1900), entre(200, 500), 0.09, { tipo: 'sawtooth', volume: 0.06, quando: i * 0.08 }); },
    fibras: () => { for (let i = 0; i < 2; i++) chiado(900, 4200, 0.22, { volume: 0.2, quando: i * 0.24 }); },
    calorias: () => chiado(180, 1500, 0.7, { tipo: 'lowpass', volume: 0.45 }),
    super: () => Sons.tocar('superTrunfo'),
    vento: () => chiado(700, 2600, 0.22, { volume: 0.12 }),
    impacto(forca) {
      tom(190 - 70 * forca, 38, 0.2 + 0.35 * forca, { tipo: 'sine', volume: 0.35 + 0.3 * forca });
      chiado(2600, 180, 0.12 + 0.4 * forca, { tipo: 'lowpass', volume: 0.25 + 0.35 * forca });
    },
    caindo: () => tom(1300, 260, 0.55, { tipo: 'sine', volume: 0.1 }),
    tapa() { chiado(3800, 700, 0.1, { volume: 0.7, q: 0.5 }); tom(170, 55, 0.16, { tipo: 'sine', volume: 0.45 }); },
  };
})();

// ---------- cartas ----------

const cartas = {}; // por lado: { el, carta, momento }

function frenteDaCarta(carta) {
  const marca = carta.superTrunfo
    ? '<span class="moldura-super"></span><span class="selo-st"><b>★ Super PANC ★</b><small>vence qualquer hortaliça comum</small></span>'
    : carta.tipo === 'panc' ? '<span class="selo">PANC</span>' : '';
  const faixas = ATRIBUTOS.map(a => {
    const valor = carta.valores[a.chave].toLocaleString('pt-BR');
    return `<button type="button" class="faixa" data-chave="${a.chave}" tabindex="-1" aria-label="${a.nome}: ${valor} ${a.unidade}">` +
      `<span class="faixa-rotulo">${nomeCurto(a)}<i class="estrelas" style="--n:${carta.estrelas[a.chave]}"></i></span>` +
      `<b>${valor}<small>${a.unidade.replace('/100g', '')}</small></b></button>`;
  }).join('');
  return `<img alt="" src="${carta.imagemLimpa}">${marca}<div class="info" style="--tam-nome:${Math.min(10.5, 140 / carta.nome.length)}cqw">` +
    `<span class="nome">${carta.nome}</span><span class="esporte">${carta.esporte}</span><div class="faixas">${faixas}</div></div>`;
}

function criarCarta(lado, carta) {
  const el = document.createElement('div');
  el.className = `carta do-${lado} virada`;
  el.innerHTML = `<div class="carta-giro"><div class="face face-frente">${carta ? frenteDaCarta(carta) : ''}</div><div class="face face-verso"><img alt="" src="${VERSO}"></div></div>`;
  $('cartas').appendChild(el);
  return el;
}

function moverCarta(lado, momento, ms = 380, easing = 'cubic-bezier(.2, .9, .3, 1.1)') {
  cartas[lado].momento = momento;
  return animar(cartas[lado].el, [{ transform: transformar(poseDaCarta(lado, momento)) }], ms, easing);
}

// A carta sobe e desce com força na banca
async function baterCarta(lado) {
  const { el } = cartas[lado], p = poseDaCarta(lado, 'duelo');
  cartas[lado].momento = 'duelo';
  await animar(el, [{ transform: transformar({ ...p, y: p.y - M.ch * 0.14, s: p.s * 1.22, r: p.r * 5 }) }], 230, 'cubic-bezier(.2, .8, .4, 1)');
  await animar(el, [{ transform: transformar(p) }], 100, 'cubic-bezier(.7, 0, 1, .6)');
  Barulho.impacto(0.25);
  Sons.tocar('madeira');
  tremer(0.3);
  Efeitos.poeira(p.x, Math.min(M.H - 12, p.y + M.ch * p.s / 2), 16, 1.2);
}

const marcarAtributo = (lado, chave) => cartas[lado].el.querySelectorAll('.faixa').forEach(f => f.classList.toggle('escolhida', f.dataset.chave === chave));

// ---------- mascotes ----------

const atores = {}; // por lado: { el, corpo, img, carta }

function criarAtor(lado, carta) {
  const el = document.createElement('div');
  el.className = `ator do-${lado}`;
  el.innerHTML = '<span class="sombra"></span><div class="ator-corpo"><img class="ator-img" alt=""></div>';
  $('atores').appendChild(el);
  const ator = { el, corpo: el.querySelector('.ator-corpo'), img: el.querySelector('img'), sombra: el.querySelector('.sombra'), carta };
  ator.img.src = carta.mascote;
  return ator;
}

const centro = (lado, dx = 0) => ({ x: M.x[lado] + dx, y: M.chao - M.mascote * 0.42 });

// Um salto em arco de (x0, y0) até (x1, y1), medidos a partir do lugar do mascote na banca
async function saltar(ator, de, ate, altura, ms, { giro = 0, escala = [1, 1] } = {}) {
  const n = 14, quadros = [], sombra = [];
  for (let i = 0; i <= n; i++) {
    const k = i / n, x = de.x + (ate.x - de.x) * k, y = de.y + (ate.y - de.y) * k - altura * 4 * k * (1 - k);
    quadros.push({ transform: `translate(${x}px, ${y}px) rotate(${giro * k}deg) scale(${escala[0] + (escala[1] - escala[0]) * k})` });
    sombra.push({ transform: `translateX(${x}px) scale(${limitar(1 + y / (M.mascote * 2), 0.25, 1)})` });
  }
  animar(ator.sombra, sombra, ms, 'linear');
  await animar(ator.corpo, quadros, ms, 'linear');
}

async function amassar(ator, escala = 1, x = 0) { // pousou: achata e volta
  await animar(ator.corpo, [`scale(${1.22 * escala}, ${0.72 * escala})`, `scale(${0.92 * escala}, ${1.1 * escala})`, `scale(${escala})`]
    .map(t => ({ transform: `translate(${x}px, 0) ${t}` })), 260);
}

// O mascote salta de dentro da carta e cai na banca
async function entrarEmCena(lado) {
  const ator = atores[lado], c = poseDaCarta(lado, 'escolha');
  const de = { x: c.x - M.x[lado], y: Math.min(c.y - M.ch * c.s * 0.1, M.H) - M.chao };
  ator.el.style.zIndex = 41;
  Barulho.pulo();
  await saltar(ator, de, { x: 0, y: 0 }, M.mascote * 0.7, 480, { giro: 360 * (lado === JOGADOR ? 1 : -1), escala: [0.25, 1] });
  ator.el.style.zIndex = '';
  Efeitos.poeira(M.x[lado], M.chao, 12);
  Sons.tocar('madeira');
  await amassar(ator);
}

// ---------- Seu Zé, rádio e cartazes ----------

const rival = { // só o rosto e o corpo contam o que ele sente: o rival não fala
  mudar(expressao) { $('rival').src = `img/rivais/seu-ze-${expressao}.webp`; },
  pular(vezes = 2) { $('rival').animate([{ transform: 'none' }, { transform: 'translateY(-7%) scale(.97, 1.04)' }, { transform: 'scale(1.04, .95)' }, { transform: 'none' }], { duration: 300 / ritmo, iterations: vezes }); },
};

const falasUsadas = new Set();
async function locutor(quem, evento, atributo) {
  if (!Sons.vozLigada || !Sons.ligado) return;
  const fala = falaDoEvento(quem, evento, atributo, falasUsadas);
  $('radio').classList.add('falando');
  $('radio').src = 'img/feira/radio-falando.webp';
  await Sons.falar([audioDaFala(quem, fala)]);
  $('radio').classList.remove('falando');
  $('radio').src = 'img/feira/radio-ligado.webp';
}

// Um cartaz de preço batido na tela; some sozinho depois de "ms", ou quando chamarem a função devolvida
function cartaz(html, { x = M.W / 2, y, classe = '', ms = 0, tamanho = 1, giro = -3 } = {}) {
  const el = document.createElement('div');
  el.className = `cartaz ${classe}`;
  el.setAttribute('aria-hidden', 'true');
  el.style.fontSize = `${M.letra * tamanho}px`;
  el.innerHTML = html;
  palco.appendChild(el);
  const larg = el.offsetWidth, alt = el.offsetHeight;
  if (larg > M.W - 16) el.style.fontSize = `${M.letra * tamanho * (M.W - 16) / larg}px`;
  const meia = Math.min(larg, M.W - 16) / 2;
  const t = `translate(${limitar(x, meia + 8, M.W - meia - 8)}px, ${Math.max(y, alt / 2 + 6)}px) translate(-50%, -50%)`;
  el.style.transform = `${t} rotate(${giro}deg)`;
  el.animate([{ transform: `${t} rotate(${giro * 5}deg) scale(2.4)`, opacity: 0 }, { transform: `${t} rotate(${giro}deg) scale(.9)`, opacity: 1, offset: 0.7 }, { transform: `${t} rotate(${giro}deg) scale(1)` }], { duration: 230 / ritmo, easing: 'ease-in' });
  const tirar = () => animar(el, [{ transform: `${t} translateY(-40%) rotate(${giro}deg) scale(.7)`, opacity: 0 }], 160, 'ease-in').then(() => el.remove());
  if (ms) pausa(ms).then(tirar);
  return tirar;
}
const alturaDoCartaz = () => M.chao + M.letra * (M.emPe ? 1.7 : 2.1); // na frente da banca, sem tapar ninguém

// Se a criança demorar, a mão mostra onde tocar. Devolve a função que guarda a mão.
function chamarComMao(alvos, espera = 2600) {
  let ativo = true;
  (async () => {
    await pausa(espera);
    const mao = $('mao');
    for (let i = 0; ativo; i++) {
      const r = alvos[i % alvos.length].getBoundingClientRect(), x = r.x + r.width * 0.62, y = r.y + r.height * 0.6;
      const t = s => `translate(${x}px, ${y}px) translate(-40%, 0) rotate(-14deg) scale(${s})`;
      mao.src = 'img/duelo/mao-jogador.webp';
      mao.style.transformOrigin = '40% 0';
      mao.style.clipPath = 'inset(0 0 52% 0)'; // aqui, só a mão, sem o braço comprido
      mao.hidden = false;
      await animar(mao, [{ transform: t(0.5), opacity: 1 }, { transform: t(0.4), opacity: 1 }, { transform: t(0.5), opacity: 1 }], 620, 'ease-in-out');
      if (ativo) await pausa(140);
    }
  })();
  return () => { if (ativo) { ativo = false; $('mao').hidden = true; } };
}

// ---------- balança ----------

const Balanca = (() => {
  const partes = [$('balanca'), $('balanca-frente')], haste = document.querySelector('.balanca-haste');
  const pratos = Object.fromEntries(LADOS.map(lado => [lado, partes.map(p => p.querySelector(`[data-lado=${lado}]`))]));
  const etiqueta = lado => pratos[lado][1].querySelector('.etiqueta');
  const pesos = lado => pratos[lado][1].querySelector('.prato-pesos');
  const GRAUS = Math.asin(0.3) * 180 / Math.PI; // a inclinação toda (o "curso" de medir)
  let angulo = 0, vel = 0, alvo = 0, ligada = false, levando = false, antes = 0;

  function passo(agora) { // a haste é uma mola: passa do ponto e balança até parar
    const dt = limitar((agora - antes) / 1000, 0, 0.033) * ritmo;
    antes = agora;
    vel += ((alvo - angulo) * 90 - vel * 7) * dt;
    angulo += vel * dt;
    if (Math.abs(angulo) > GRAUS) { // o prato bateu na banca
      if (Math.abs(vel) > 40) { const lado = angulo < 0 ? JOGADOR : COMPUTADOR; Barulho.impacto(0.2); tremer(0.15); Efeitos.poeira(M.x[lado], M.chao + 8, 12); }
      angulo = Math.sign(angulo) * GRAUS;
      vel *= -0.35;
    }
    const a = angulo * Math.PI / 180;
    haste.style.transform = `rotate(${angulo}deg)`;
    for (const [lado, s] of [[JOGADOR, -1], [COMPUTADOR, 1]]) {
      const x = s * M.braco * Math.cos(a), y = s * M.braco * Math.sin(a);
      for (const p of pratos[lado]) p.style.transform = `translate(${x}px, ${y}px)`;
      if (levando) atores[lado].corpo.style.transform = `translate(${M.W / 2 + x - M.x[lado]}px, ${y - M.curso + 4 * M.b}px)`;
    }
    if (ligada) requestAnimationFrame(passo);
  }

  // Desce da lona e os dois mascotes sobem nos pratos
  async function descer() {
    for (const lado of LADOS) { pratos[lado].forEach(p => { p.className = 'prato'; }); pesos(lado).textContent = ''; etiqueta(lado).textContent = '0'; }
    angulo = vel = alvo = 0;
    if (!ligada) { ligada = true; antes = performance.now(); requestAnimationFrame(passo); }
    const fora = `translateY(${-M.chao - 60}px)`;
    Barulho.corda();
    const desce = partes.map(p => { p.classList.add('no-ar'); return animar(p, [{ transform: fora }, { transform: `translateY(${M.curso * 0.5}px)`, offset: 0.75 }, { transform: 'none' }], 420); });
    await pausa(150);
    Barulho.pulo();
    await Promise.all([...desce, ...LADOS.map(lado => saltar(atores[lado], { x: 0, y: 0 }, { x: 0, y: -M.curso + 4 * M.b }, M.mascote * 0.45, 400))]);
    levando = true;
    vel = 26;
    Sons.tocar('madeira');
  }
  // Sobe de volta, e quem estava no alto despenca
  async function subir() {
    levando = false;
    const sobe = partes.map(p => animar(p, [{ transform: `translateY(${-M.chao - 60}px)` }], 280, 'ease-in').then(() => p.classList.remove('no-ar')));
    await Promise.all(LADOS.map(async lado => {
      const y = new DOMMatrix(getComputedStyle(atores[lado].corpo).transform).f;
      await saltar(atores[lado], { x: 0, y }, { x: 0, y: 0 }, Math.min(40, -y * 0.3), 120 + limitar(-y, 0, 160));
      if (y < -M.curso) { Efeitos.poeira(M.x[lado], M.chao, 10); Sons.tocar('madeira'); await amassar(atores[lado]); }
    }));
    await Promise.all(sobe);
    ligada = false;
  }

  // Os dois valores crescem juntos: o menor para primeiro e o maior segue subindo, sozinho
  async function pesar(valores, atributo) {
    const a = ATRIBUTOS.find(x => x.chave === atributo);
    const maior = Math.max(...Object.values(valores)) || 1, menor = Math.min(...Object.values(valores));
    const casas = Math.max(...Object.values(valores).map(v => (String(v).split('.')[1] || '').length));
    const unidade = a.unidade.replace('/100g', '').replace('/h', '');
    const PESOS = 9, postos = { [JOGADOR]: 0, [COMPUTADOR]: 0 };
    const total = 1250 + 900 * (1 - menor / maior); // mais longa quando a diferença é grande
    let passoDoSom = 0;
    await new Promise(pronto => {
      const inicio = performance.now();
      (function quadro(agora) {
        const k = limitar((agora - inicio) * ritmo / total, 0, 1), nivel = maior * (1 - (1 - k) ** 1.7);
        for (const lado of LADOS) {
          const v = Math.min(valores[lado], nivel), fim = k === 1 || v === valores[lado];
          etiqueta(lado).innerHTML = `${v.toLocaleString('pt-BR', fim ? {} : { minimumFractionDigits: casas, maximumFractionDigits: casas })}<small>${unidade}</small>`;
          while (postos[lado] < Math.round(PESOS * v / maior)) {
            postos[lado]++;
            const img = new Image();
            img.src = imagemDoPoder(atributo);
            img.className = atributo;
            pesos(lado).appendChild(img);
          }
        }
        alvo = limitar((Math.min(valores[COMPUTADOR], nivel) - Math.min(valores[JOGADOR], nivel)) / maior * GRAUS * 1.5, -GRAUS * 1.1, GRAUS * 1.1);
        if (k * 16 >= passoDoSom) { passoDoSom++; Barulho.conta(nivel / maior); }
        if (k < 1) requestAnimationFrame(quadro); else pronto();
      })(inicio);
    });
    // por pouco também precisa pender, para dar para ver quem ganhou
    if (maior !== menor) alvo = (valores[COMPUTADOR] > valores[JOGADOR] ? 1 : -1) * Math.max(GRAUS * 0.45, Math.abs(alvo));
  }
  function marcar(vencedor) { if (vencedor !== EMPATE) for (const lado of LADOS) pratos[lado][1].classList.add(vencedor === lado ? 'ganhou' : 'perdeu'); }
  // A Super PANC vence as hortaliças comuns mesmo pesando menos: a estrela dela cai no prato e vira a balança
  async function estrelaDaSuper(lado) {
    const img = new Image();
    img.src = 'img/duelo/estrela.webp';
    img.className = 'estrela-super';
    pesos(lado).appendChild(img);
    Barulho.caindo();
    await pausa(380);
    alvo = (lado === COMPUTADOR ? 1 : -1) * GRAUS * 1.2;
    vel = alvo * 8;
    Barulho.impacto(0.7);
    Efeitos.explosao(M.x[lado], M.chao - M.mascote * 0.2, 0.35, CORES.super);
    tremer(0.5);
    await pausa(520);
  }
  return { descer, subir, pesar, marcar, estrelaDaSuper };
})();

// ---------- poder e golpe ----------

async function acender(x, y) { // raios girando atrás de quem ganhou
  $('raios').style.left = `${x}px`;
  $('raios').style.top = `${y}px`;
  await animar($('raios'), [{ opacity: 0 }, { opacity: 1 }], 200);
}
const apagar = () => animar($('raios'), [{ opacity: 0 }], 250);

function gritar(chave, lado) {
  const { frase, grito } = PODERES[chave];
  cartaz(`<span><small>${frase}</small>${grito}</span>`, { classe: `grito ${chave === 'super' ? 'ouro' : ''}`, y: alturaDoCartaz(), ms: 1500, tamanho: 1.35, giro: lado === JOGADOR ? -4 : 4 });
}

async function impacto(lado, forca, chave, dx = 0) { // "lado": quem apanha
  const p = centro(lado, dx), parada = 60 + 170 * forca;
  atores[lado].el.classList.add('clarao');
  Barulho.impacto(forca);
  Efeitos.explosao(p.x, p.y, forca, CORES[chave]);
  if (forca > 0.4) focar(p.x, p.y, 1.12 + 0.12 * forca, 60);
  await pausa(30);
  Efeitos.congelar(parada); // o instante congelado que dá peso ao golpe
  await pausa(parada);
  atores[lado].el.classList.remove('clarao');
  tremer(forca);
  abrirCamera(420);
}

// Quem perde: por pouco, tropeça e senta; por muito, some no céu e cai de volta
async function voar(lado, forca) {
  const ator = atores[lado], dir = lado === JOGADOR ? -1 : 1, zero = { x: 0, y: 0 };
  const cair = async f => {
    ator.img.src = ator.carta.mascoteDerrota;
    Efeitos.poeira(M.x[lado], M.chao, 10 + 18 * f, 0.8 + f);
    Barulho.impacto(0.15 + 0.3 * f);
    if (f > 0.4) tremer(0.35 * f);
    await amassar(ator);
  };
  if (forca < 0.4) {
    await saltar(ator, zero, { x: dir * M.mascote * 0.16, y: 0 }, M.mascote * (0.2 + forca), 340, { giro: dir * 25 });
    ator.corpo.style.transform = 'none';
    ator.sombra.style.transform = 'none';
    return cair(forca);
  }
  const alto = { x: dir * M.mascote * 0.3, y: -M.chao - M.mascote * 0.3 };
  Barulho.vento();
  ator.corpo.style.transformOrigin = '50% 55%'; // gira em volta da barriga
  await saltar(ator, zero, alto, 0, 330, { giro: dir * 720 });
  Efeitos.nova({ forma: 'onda', x: M.x[lado] + alto.x, y: M.lona * 0.6, raio: 60, tam: 4, vida: 0.4, cor: '#fff' }); // o brilho lá no alto
  await pausa(150 + 200 * forca);
  Barulho.caindo();
  await saltar(ator, alto, zero, 0, 400, { giro: dir * 360 });
  ator.corpo.style.transform = 'none';
  ator.corpo.style.transformOrigin = '';
  await cair(forca);
}

const golpes = {
  // Proteína: os muques crescem e o mascote, enorme, cai em cima do outro
  async proteina(ator, d, dist, bater) {
    for (const lado of ['esquerdo', 'direito']) {
      const m = new Image();
      m.src = imagemDoPoder('proteina');
      m.className = `muque ${lado}`;
      ator.corpo.appendChild(m);
      const vira = lado === 'esquerdo' ? -1 : 1;
      animar(m, [0, 0.7, 0.55, 1, 0.85, 1.3, 1.15].map(s => ({ transform: `scale(${s * vira}, ${s})` })), 560);
    }
    await animar(ator.corpo, [1, 1.16, 1.1, 1.3, 1.22, 1.48, 1.42].map(s => ({ transform: `scale(${s})` })), 560);
    Barulho.pulo();
    await saltar(ator, { x: 0, y: 0 }, { x: d * dist * 0.82, y: 0 }, M.mascote * 0.75, 420, { escala: [1.42, 1.5] });
    await bater(d * dist * 0.82, 1.5);
    ator.corpo.querySelectorAll('.muque').forEach(m => animar(m, [{ transform: 'scale(0)' }], 250).then(() => m.remove()));
  },
  // Carboidrato: carregado de eletricidade, atravessa a banca várias vezes
  async carboidrato(ator, d, dist, bater, lado) {
    const p = centro(lado);
    const parar = Efeitos.emitir(45, () => {
      const a = entre(0, 7), r = M.mascote * 0.62;
      return { forma: 'faisca', x: p.x + entre(-20, 20), y: p.y + entre(-20, 20), x2: p.x + Math.cos(a) * r, y2: p.y + Math.sin(a) * r, vida: 0.09, tam: 2, cor: Math.random() < 0.5 ? '#FFE14D' : '#fff' };
    });
    await animar(ator.corpo, Array.from({ length: 12 }, (_, i) => ({ transform: i === 11 ? 'none' : `translate(${entre(-5, 5)}px, ${entre(-3, 3)}px) scale(1.06)` })), 480, 'linear');
    parar();
    let x = 0;
    for (const [alvo, ms] of [[d * dist * 1.1, 120], [-d * dist * 0.1, 110], [d * dist * 1.1, 100], [0, 90], [d * dist * 0.85, 90]]) {
      const y = p.y + entre(-30, 30);
      for (let i = 0; i < 3; i++) Efeitos.nova({ forma: 'faisca', x: M.x[lado] + x, y: y + i * 14, x2: M.x[lado] + alvo, y2: y + i * 14, vida: 0.2, tam: 3 - i, cor: i ? '#FFE14D' : '#fff' });
      Barulho.vento();
      animar(ator.sombra, [{ transform: `translateX(${alvo}px)` }], ms, 'linear');
      await animar(ator.corpo, [{ transform: `translate(${alvo}px, 0) skewX(${alvo > x ? -14 : 14}deg)` }], ms, 'linear');
      x = alvo;
    }
    await bater(x);
  },
  // Fibras: a vassoura gigante varre a banca (e o adversário vai junto)
  async fibras(ator, d, dist, bater, lado) {
    const v = new Image();
    v.src = imagemDoPoder('fibras');
    v.className = 'vassoura';
    $('camera').appendChild(v);
    const larg = M.mascote * 0.62, alt = larg * 270 / 130;
    const t = (x, g, s = 1) => `translate(${x - larg / 2}px, ${M.chao - alt * 0.98}px) rotate(${g}deg) scale(${s})`;
    const x0 = M.x[lado] + d * M.mascote * 0.45, parar = Efeitos.emitir(70, () => ({
      x: posicao.x + entre(-30, 30), y: M.chao + entre(-10, 8), vx: d * entre(80, 420), vy: entre(-260, -20), g: 500, piso: M.chao + 14, vida: entre(0.3, 0.8), tam: entre(2, 5), cor: CORES.fibras[Math.floor(entre(0, 3))],
    }));
    const posicao = { x: x0 };
    v.style.transform = t(x0, 0, 0);
    await animar(v, [{ transform: t(x0, -d * 25, 1.15) }], 170);
    for (const [k, g] of [[0.05, 38], [0, -30], [0.12, 42], [0.05, -42]]) {
      posicao.x = x0 + d * dist * k;
      await animar(v, [{ transform: t(posicao.x, -d * g, 1.15) }], 105, 'ease-in-out');
    }
    posicao.x = M.x[outro(lado)];
    await animar(v, [{ transform: t(posicao.x - d * M.mascote * 0.35, -d * 48, 1.25) }], 170, 'ease-in');
    await bater(0);
    parar();
    await animar(v, [{ transform: t(M.W * (d > 0 ? 1.3 : -0.3), -d * 60, 1.2) }], 200, 'ease-in');
    v.remove();
  },
  // Calorias: esquenta, pega fogo e dispara em chamas
  async calorias(ator, d, dist, bater, lado) {
    const pos = { x: 0 };
    const parar = Efeitos.emitir(130, () => ({
      x: M.x[lado] + pos.x + entre(-0.28, 0.28) * M.mascote, y: M.chao - entre(0, 0.7) * M.mascote, vx: entre(-40, 40) - d * (pos.x ? 260 : 0), vy: entre(-330, -90), vida: entre(0.25, 0.6), tam: entre(4, 9), cor: ['#FFF3A0', '#FFC93C', '#F0541E', '#A92A10', '#5A3A30'],
    }));
    const suor = Efeitos.emitir(16, () => ({ x: M.x[lado] + pos.x, y: M.chao - M.mascote * 0.75, vx: entre(-260, 260), vy: entre(-260, -80), g: 900, vida: 0.6, tam: 3, cor: '#9FE3FF' }));
    await animar(ator.corpo, Array.from({ length: 9 }, (_, i) => ({ transform: i === 8 ? `translateX(${-d * 30}px)` : `translateY(${i % 2 ? -10 : 0}px) scale(${i % 2 ? 0.97 : 1.05}, ${i % 2 ? 1.05 : 0.95})` })), 600, 'linear');
    pos.x = d * dist * 0.45;
    animar(ator.sombra, [{ transform: `translateX(${d * dist * 0.85}px)` }], 190, 'ease-in');
    Barulho.vento();
    await animar(ator.corpo, [{ transform: `translateX(${d * dist * 0.85}px) rotate(${d * 14}deg)` }], 190, 'ease-in');
    pos.x = d * dist * 0.85;
    await bater(pos.x);
    parar(); suor();
  },
  // Super PANC: nem precisa encostar
  async super(ator, d, dist, bater, lado) {
    const p = centro(lado);
    const parar = Efeitos.emitir(60, () => { const a = entre(0, 7), r = M.mascote * 0.9; return { x: p.x + Math.cos(a) * r, y: p.y - M.mascote * 0.2 + Math.sin(a) * r, vx: -Math.cos(a) * r * 2.2, vy: -Math.sin(a) * r * 2.2, vida: 0.42, tam: 4, cor: CORES.super[Math.floor(entre(0, 4))] }; });
    await animar(ator.corpo, [{ transform: `translateY(${-M.mascote * 0.32}px) scale(1.3)` }], 800, 'ease-in-out');
    parar();
    for (let i = 0; i < 3; i++) Efeitos.nova({ forma: 'onda', x: p.x, y: p.y - M.mascote * 0.2, raio: dist * (1 + i * 0.35), tam: 8 - i * 2, vida: 0.5 + i * 0.1, cor: CORES.super[i] });
    await pausa(110);
    await bater(0, 1.3);
  },
};

async function duelo(r) {
  const lado = r.vencedor, perdedor = outro(lado), chave = r.motivo === 'superTrunfo' ? 'super' : r.atributo;
  const a = r.cartaJogador.valores[r.atributo], b = r.cartaComputador.valores[r.atributo];
  const forca = chave === 'super' ? 1 : limitar(Math.abs(a - b) / Math.max(a, b), 0.06, 1);
  const ator = atores[lado], d = lado === JOGADOR ? 1 : -1, dist = Math.abs(M.x[JOGADOR] - M.x[COMPUTADOR]);
  acender(centro(lado).x, centro(lado).y);
  gritar(chave, lado);
  Barulho[chave]();
  let caiu;
  await golpes[chave](ator, d, dist, async () => {
    await impacto(perdedor, forca, chave);
    caiu = voar(perdedor, forca);
  }, lado);
  // volta para o seu lugar e comemora
  const t = new DOMMatrix(getComputedStyle(ator.corpo).transform);
  await saltar(ator, { x: t.e, y: t.f }, { x: 0, y: 0 }, M.mascote * 0.35, 300, { escala: [Math.hypot(t.a, t.b), 1] });
  ator.img.src = ator.carta.mascoteVitoria;
  amassar(ator);
  await caiu;
  apagar();
}

// Empate: os dois correm, batem de frente e caem sentados; as cartas vão para a cesta
async function trombada() {
  const meio = (M.x[COMPUTADOR] - M.x[JOGADOR]) / 2 - M.mascote * 0.26;
  Barulho.vento();
  await Promise.all(LADOS.map(l => animar(atores[l].corpo, [{ transform: `translateX(${(l === JOGADOR ? -1 : 1) * 24}px)`, offset: 0.4 }, { transform: `translateX(${(l === JOGADOR ? 1 : -1) * meio}px) rotate(${l === JOGADOR ? 12 : -12}deg)` }], 420, 'ease-in')));
  Barulho.impacto(0.5);
  Efeitos.explosao(M.W / 2, centro(JOGADOR).y, 0.4, CORES.empate);
  tremer(0.5);
  cartaz('Empatou!', { y: alturaDoCartaz(), ms: 1300, tamanho: 1.4, classe: 'azul' });
  await Promise.all(LADOS.map(async l => {
    const s = l === JOGADOR ? 1 : -1;
    await saltar(atores[l], { x: s * meio, y: 0 }, { x: 0, y: 0 }, M.mascote * 0.4, 420, { giro: -s * 360 });
    atores[l].img.src = atores[l].carta.mascoteDerrota;
    Efeitos.poeira(M.x[l], M.chao, 10);
    await amassar(atores[l]);
  }));
}

// ---------- bafo ----------

// Espera o tapa: um toque em qualquer lugar (ou a tecla Enter). Se ninguém tocar, bate sozinho depois de um tempo.
function esperarToque(limite) {
  return new Promise(pronto => {
    const bafo = $('bafo');
    const fim = () => { clearTimeout(timer); bafo.onpointerdown = bafo.onclick = null; bafo.hidden = true; pronto(); };
    const timer = setTimeout(fim, limite / ritmo);
    bafo.hidden = false;
    bafo.onpointerdown = bafo.onclick = fim;
    bafo.focus({ preventScroll: true });
  });
}

async function baterBafo(r) {
  const ganhei = r.vencedor === JOGADOR, extras = [];
  for (let i = 2; i < r.cartasGanhas.length; i++) { // as que estavam na cesta
    const el = criarCarta(r.vencedor, r.cartasGanhas[i]);
    const c = $('cesta').getBoundingClientRect();
    el.style.transform = transformar({ x: c.x + c.width / 2, y: c.y + c.height / 2, s: c.width * 0.4 / M.cw, r: 0 });
    extras.push(el);
  }
  if (extras.length) { Sons.tocar('cesta'); $('cesta').hidden = true; }
  const todas = [cartas[COMPUTADOR].el, ...extras, cartas[JOGADOR].el], pilha = poseDaCarta(JOGADOR, 'pilha');
  Sons.tocar('virar');
  await Promise.all(todas.map((el, i) => {
    el.classList.add('virada');
    return animar(el, [{ transform: transformar({ ...pilha, x: pilha.x + entre(-9, 9), y: pilha.y - i * 4, r: entre(-11, 11) }) }], 360, 'cubic-bezier(.3, .8, .4, 1)');
  }));
  // a sua mão vem de baixo e a do Seu Zé, de cima
  const mao = $('mao'), g = ganhei ? 0 : 180;
  mao.src = `img/duelo/mao-${ganhei ? 'jogador' : 'rival'}.webp`;
  mao.style.transformOrigin = '46% 24.8%'; // a palma
  mao.style.opacity = 1;
  mao.style.clipPath = '';
  mao.hidden = false;
  const t = (dy, s) => `translate(${pilha.x}px, ${pilha.y + (ganhei ? 1 : -1) * dy}px) translate(-46%, -24.8%) rotate(${g}deg) scale(${s})`;
  const perto = M.ch * pilha.s * 0.5, longe = perto * 1.3; // paira abaixo das cartas, para elas aparecerem
  await animar(mao, [{ transform: t(M.H * 0.9, 1.1) }, { transform: t(perto, 1.1) }], 220);
  const paira = mao.animate([{ transform: t(perto, 1.1) }, { transform: t(longe, 1.2) }], { duration: 420 / ritmo, iterations: Infinity, direction: 'alternate', easing: 'ease-in-out' });
  if (ganhei) {
    const tirar = cartaz('Bate!', { y: pilha.y - M.ch * pilha.s * 0.5, classe: 'azul', tamanho: 0.9 });
    await esperarToque(7000);
    tirar();
  } else await pausa(650);
  paira.cancel();
  await animar(mao, [{ transform: t(longe, 1.3) }, { transform: t(M.ch * pilha.s * 0.1, 1) }], 80, 'cubic-bezier(.7, 0, 1, .6)');
  Barulho.tapa();
  tremer(0.35 + 0.1 * extras.length);
  Efeitos.poeira(pilha.x, pilha.y + M.ch * pilha.s * 0.4, 26, 1.6);
  cartaz('PÁ!', { x: pilha.x + M.letra * (ganhei ? 2 : -2), y: pilha.y - M.letra * 1.6, ms: 420, tamanho: 1.7, giro: 9 });
  await pausa(70);
  animar(mao, [{ transform: t(M.H * 0.9, 1.1) }], 420, 'ease-in').then(() => { mao.hidden = true; });
  // virou, ganhou: as cartas saltam, viram para cima e voam para o monte de quem levou
  const monte = poseDaCarta(r.vencedor, 'monte');
  await Promise.all(todas.map(async (el, i) => {
    const aberto = (i - (todas.length - 1) / 2) * Math.min(M.cw * 0.62, M.W / (todas.length + 1));
    const no_ar = { x: pilha.x + aberto, y: pilha.y - M.ch * 0.3, s: pilha.s * 0.95, r: aberto * 0.06 };
    el.classList.remove('virada');
    await animar(el, [{ transform: transformar(no_ar) }], 330, 'cubic-bezier(.1, .8, .3, 1)');
    await pausa(260 + i * 70);
    await animar(el, [{ transform: transformar(monte) }], 300, 'cubic-bezier(.6, 0, .9, .6)');
    el.remove();
    Sons.tocar('clique');
    contarMontes({ [r.vencedor]: 1 });
  }));
}

async function guardarNaCesta() {
  const cesta = $('cesta');
  if (cesta.hidden) {
    cesta.hidden = false;
    Sons.tocar('madeira');
    await animar(cesta, [{ transform: 'translateY(-200%)' }, { transform: 'none', offset: 0.7 }, { transform: 'scale(1.15, .8)', offset: 0.85 }, { transform: 'none' }], 360, 'ease-in');
  }
  const c = cesta.getBoundingClientRect();
  await Promise.all(LADOS.map(async (l, i) => {
    cartas[l].el.classList.add('virada');
    await pausa(i * 120);
    await animar(cartas[l].el, [{ transform: transformar({ x: c.x + c.width / 2, y: c.y - c.height * 0.5, s: c.width * 0.4 / M.cw, r: 0 }) }, { transform: transformar({ x: c.x + c.width / 2, y: c.y + c.height * 0.45, s: c.width * 0.36 / M.cw, r: 8 }) }], 480, 'ease-in-out');
    cartas[l].el.remove();
    Sons.tocar('cesta');
  }));
}

// ---------- placar da feira ----------

const contagem = {};
function contarMontes(mais = {}) {
  for (const lado of LADOS) {
    if (!mais[lado]) continue;
    contagem[lado] += mais[lado];
    const n = $(`monte-${lado}`).querySelector('b');
    n.textContent = contagem[lado];
    n.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.35) rotate(8deg)' }, { transform: 'scale(1)' }], { duration: 220 / ritmo });
  }
}

function pintarBandeirinha(rodada, vencedor) {
  const b = $('bandeirinhas').children[rodada - 1];
  b.className = vencedor;
  b.animate([{ transform: 'scale(2.6) rotate(-20deg)' }, { transform: 'scale(.9)' }, { transform: 'none' }], { duration: 380 / ritmo, easing: 'ease-out' });
}

// ---------- a rodada ----------

let estado = null, rodando = false, palpites = 0, seguidas = { lado: null, n: 0 };
const dizer = texto => { $('aviso').textContent = texto; }; // só para leitor de tela

// Toque num de vários elementos; devolve o valor do escolhido
function escolherUm(opcoes) { // [[elemento, valor], ...]
  return new Promise(pronto => {
    for (const [el, valor] of opcoes) {
      el.tabIndex = 0;
      el.onclick = () => { for (const [e] of opcoes) { e.onclick = null; e.tabIndex = -1; } pronto(valor); };
    }
  });
}

async function escolhaDoJogador() {
  const { el } = cartas[JOGADOR];
  rival.mudar('neutro');
  el.classList.add('de-escolher');
  dizer('Sua vez. Escolha um atributo da sua carta.');
  const botoes = [...el.querySelectorAll('.faixa')];
  const guardar = chamarComMao(botoes, estado.rodada === 1 ? 1400 : 5000);
  const chave = await escolherUm(botoes.map(b => [b, b.dataset.chave]));
  guardar();
  el.classList.remove('de-escolher');
  Sons.tocar('clique');
  marcarAtributo(JOGADOR, chave);
  return chave;
}

// Na vez do Seu Zé, ele mostra o cartaz do atributo e a criança aposta em quem ganha
async function vezDoRival() {
  rival.mudar('pensando');
  await pausa(700);
  const chave = escolherAtributo(cartaDoTopo(estado, COMPUTADOR), 'facil');
  const nome = nomeCurto(ATRIBUTOS.find(a => a.chave === chave));
  rival.mudar('neutro');
  rival.pular();
  Sons.tocar('madeira');
  const tirar = cartaz(`<img src="${imagemDoPoder(chave)}" class="${chave}" alt=""><span>${nome}<small>quem ganha?</small></span>`, { y: alturaDoCartaz(), tamanho: 1.1, giro: 3, classe: 'pergunta' });
  marcarAtributo(JOGADOR, chave);
  dizer(`Seu Zé escolheu ${nome}. Quem ganha?`);
  const botoes = LADOS.map(lado => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'ator-toque';
    b.setAttribute('aria-label', lado === JOGADOR ? `${atores[lado].carta.nome}, a sua carta` : 'A carta do Seu Zé');
    atores[lado].el.appendChild(b);
    atores[lado].el.classList.add('escolhivel');
    return b;
  });
  const guardar = chamarComMao(botoes, palpites ? 5000 : 1600);
  const palpite = await escolherUm(botoes.map((b, i) => [b, LADOS[i]]));
  guardar();
  botoes.forEach(b => b.remove());
  for (const lado of LADOS) atores[lado].el.classList.remove('escolhivel');
  Sons.tocar('clique');
  const marca = new Image(); // a estrela da aposta fica com quem a criança escolheu
  marca.src = 'img/duelo/estrela.webp';
  marca.className = 'aposta';
  atores[palpite].corpo.appendChild(marca);
  animar(marca, [{ transform: 'scale(3) rotate(-60deg)', opacity: 0 }, { transform: 'none', opacity: 1 }], 240, 'ease-in');
  tirar();
  return { chave, palpite, marca };
}

async function conferirPalpite({ palpite, marca }, vencedor) {
  const de = marca.getBoundingClientRect();
  marca.remove();
  if (palpite !== vencedor) return;
  palpites++;
  const placar = $('estrelas');
  placar.hidden = false;
  const ate = placar.querySelector('img').getBoundingClientRect(), voo = new Image();
  voo.src = 'img/duelo/estrela.webp';
  voo.className = 'estrela-voando';
  voo.style.width = `${de.width}px`;
  palco.appendChild(voo);
  Barulho.sobe();
  await animar(voo, [{ transform: `translate(${de.x}px, ${de.y}px)` }, { transform: `translate(${(de.x + ate.x) / 2}px, ${(de.y + ate.y) / 2 - 60}px) scale(1.7) rotate(200deg)`, offset: 0.5 }, { transform: `translate(${ate.x}px, ${ate.y}px) scale(${ate.width / de.width}) rotate(360deg)` }], 620, 'ease-in-out');
  voo.remove();
  placar.querySelector('b').textContent = palpites;
  Sons.tocar('clique');
}

const adiantar = carta => [carta.mascote, carta.mascoteVitoria, carta.mascoteDerrota, carta.imagemLimpa].forEach(src => { new Image().src = src; });

async function rodada() {
  const n = estado.rodada, minhaVez = estado.vez === JOGADOR;
  const topo = { [JOGADOR]: cartaDoTopo(estado, JOGADOR), [COMPUTADOR]: cartaDoTopo(estado, COMPUTADOR) };
  for (const lado of LADOS) { adiantar(topo[lado]); if (estado.maos[lado][1]) adiantar(estado.maos[lado][1]); }
  $('bandeirinhas').children[n - 1].className = 'agora';
  palco.style.setProperty('--tarde', (n - 1) / (MODOS.rapido.limiteRodadas - 1)); // o dia passa junto com a partida
  if (n === MODOS.rapido.limiteRodadas - 1) { cartaz('Hora da xepa!', { y: alturaDoCartaz(), ms: 1300, tamanho: 1.3 }); Sons.tocar('apito'); await pausa(900); }

  // as cartas saem dos montes e os mascotes saltam delas; o do rival é só uma sombra
  $('atores').textContent = '';
  for (const lado of LADOS) {
    cartas[lado] = { el: criarCarta(lado, topo[lado]), carta: topo[lado], momento: 'monte' };
    cartas[lado].el.style.transform = transformar(poseDaCarta(lado, 'monte'));
    contarMontes({ [lado]: -1 });
  }
  Sons.tocar('virar');
  const chegaram = LADOS.map(lado => moverCarta(lado, 'escolha', 420));
  await pausa(160);
  cartas[JOGADOR].el.classList.remove('virada');
  await Promise.all(chegaram);
  for (const lado of LADOS) atores[lado] = criarAtor(lado, topo[lado]);
  atores[COMPUTADOR].el.classList.add('silhueta');
  if (topo[JOGADOR].superTrunfo) { Musica.mudarTema('magia'); Sons.tocar('superTrunfo'); Efeitos.explosao(M.x[JOGADOR], centro(JOGADOR).y, 0.5, CORES.super); }
  const entraram = entrarEmCena(JOGADOR);
  await pausa(170);
  await Promise.all([entraram, entrarEmCena(COMPUTADOR)]);

  const jogada = minhaVez ? { chave: await escolhaDoJogador() } : await vezDoRival();
  const r = jogarRodada(estado, jogada.chave);
  seguidas = r.vencedor === seguidas.lado ? { lado: r.vencedor, n: seguidas.n + 1 } : { lado: r.vencedor, n: 1 };

  // a carta bate na banca e a do rival vira
  await baterCarta(JOGADOR);
  marcarAtributo(COMPUTADOR, r.atributo);
  cartas[COMPUTADOR].el.classList.remove('virada');
  Sons.tocar('virar');
  await moverCarta(COMPUTADOR, 'duelo', 300);
  for (const lado of LADOS) cartas[lado].el.classList.add('resolvida');
  atores[COMPUTADOR].el.classList.replace('silhueta', 'clarao');
  Efeitos.explosao(M.x[COMPUTADOR], centro(COMPUTADOR).y, 0.08, ['#fff', '#FFE14D']);
  if (r.cartaComputador.superTrunfo) { Musica.mudarTema('magia'); Sons.tocar('superTrunfo'); }
  await pausa(120);
  atores[COMPUTADOR].el.classList.remove('clarao');
  await pausa(260);

  // a balança pesa
  await Balanca.descer();
  await Balanca.pesar({ [JOGADOR]: r.cartaJogador.valores[r.atributo], [COMPUTADOR]: r.cartaComputador.valores[r.atributo] }, r.atributo);
  await pausa(420);
  if (r.motivo === 'superTrunfo') await Balanca.estrelaDaSuper(r.vencedor);
  Balanca.marcar(r.vencedor);
  Sons.tocar('madeira');
  await pausa(480);
  await Balanca.subir();
  const evento = eventoDaRodada(r, seguidas.n);
  dizer(r.vencedor === EMPATE ? 'Empatou!' : r.vencedor === JOGADOR ? 'Você ganhou a rodada!' : 'Seu Zé ganhou a rodada.');

  if (r.vencedor === EMPATE) {
    await trombada();
    if (!estado.fim) locutor(NARRADOR, evento, r.atributo);
    jogada.marca?.remove();
    pintarBandeirinha(n, EMPATE);
    await pausa(250);
    await guardarNaCesta();
  } else {
    await duelo(r);
    const ganhei = r.vencedor === JOGADOR;
    rival.mudar(ganhei ? 'frustrado' : 'comemorando');
    if (!ganhei) rival.pular(3);
    Sons.tocar(ganhei ? 'vitoria' : 'decepcao');
    if (!estado.fim) locutor(NARRADOR, evento, r.atributo);
    pintarBandeirinha(n, r.vencedor);
    if (jogada.palpite) await conferirPalpite(jogada, r.vencedor);
    else await pausa(350);
    await baterBafo(r);
  }
  if (r.motivo === 'superTrunfo' || topo[JOGADOR].superTrunfo || topo[COMPUTADOR].superTrunfo) Musica.mudarTema('samba');
  rival.mudar('neutro');
  await Promise.all(LADOS.map(async (lado, i) => { // pulam para fora da banca
    await pausa(i * 60);
    await saltar(atores[lado], { x: 0, y: 0 }, { x: (lado === JOGADOR ? -1 : 1) * M.W * 0.5, y: M.mascote * 0.3 }, M.mascote * 0.6, 300);
  }));
  $('atores').textContent = '';
}

async function partida() {
  if (rodando) return;
  rodando = true;
  Sons.liberarAudio();
  Musica.tocar();
  Musica.mudarNivel('jogo');
  Musica.mudarTema('samba');
  for (const id of ['abertura', 'fim', 'cesta', 'estrelas']) $(id).hidden = true;
  estado = novaPartida(CARTAS, 'rapido');
  palpites = 0;
  seguidas = { lado: null, n: 0 };
  $('estrelas').querySelector('b').textContent = 0;
  for (const lado of LADOS) { contagem[lado] = 0; contarMontes({ [lado]: estado.maos[lado].length }); $(`monte-${lado}`).hidden = false; }
  montarBandeirinhas();
  Sons.tocar('apito');
  locutor(NARRADOR, 'inicio_partida');
  rival.mudar('comemorando');
  rival.pular(2);
  await pausa(700);
  while (!estado.fim) await rodada();
  await fimDePartida();
  rodando = false;
}

async function fimDePartida() {
  const { campeao } = estado;
  const [titulo, som, evento, cara] = {
    [JOGADOR]: ['Você ganhou!', 'fimVitoria', 'fim_vitoria', 'frustrado'],
    [COMPUTADOR]: ['Seu Zé ganhou!', 'fimDerrota', 'fim_derrota', 'comemorando'],
    [EMPATE]: ['Empatou!', 'fimEmpate', 'fim_empate', 'neutro'],
  }[campeao];
  rival.mudar(cara);
  if (campeao === COMPUTADOR) rival.pular(5);
  Sons.tocar(som);
  locutor(NARRADOR, evento);
  $('fim-titulo').textContent = titulo;
  dizer(titulo);
  // as cartas que ele tem no fim desfilam: os mascotes do seu monte comemoram com você
  const time = estado.maos[campeao === COMPUTADOR ? COMPUTADOR : JOGADOR].slice(-2);
  LADOS.forEach((lado, i) => {
    if (!time[i]) return;
    atores[lado] = criarAtor(lado, time[i]);
    atores[lado].img.src = time[i].mascoteVitoria;
    entrarEmCena(lado);
  });
  if (campeao === JOGADOR) { Efeitos.confete(220); tremer(0.4); }
  $('fim').hidden = false;
  animar($('fim'), [{ transform: 'translateY(-120%)' }, { transform: 'translateY(6%)', offset: 0.7 }, { transform: 'none' }], 520);
  await pausa(600);
  $('de-novo').focus({ preventScroll: true });
}

function montarBandeirinhas() {
  $('bandeirinhas').innerHTML = Array.from({ length: MODOS.rapido.limiteRodadas }, (_, i) => `<i style="--i:${i}"></i>`).join('');
}

// ---------- começo ----------

$('jogar').onclick = partida;
$('de-novo').onclick = () => { $('atores').textContent = ''; partida(); };
$('som').onclick = () => {
  const ligar = $('som').getAttribute('aria-pressed') !== 'true';
  $('som').setAttribute('aria-pressed', ligar);
  Sons.ligado = Sons.vozLigada = Musica.ligada = ligar;
};
Sons.aoFalar = Musica.abafar;
Musica.volume = 0.7;
addEventListener('resize', medir);
montarBandeirinhas();
medir();
// na abertura, dois atletas já estão na banca
LADOS.forEach((lado, i) => { atores[lado] = criarAtor(lado, CARTAS[(Math.floor(Math.random() * 16)) * 2 + i]); });
for (const p of ['musculo', 'raio', 'chama', 'vassoura', 'estrela', 'mao-jogador', 'mao-rival']) new Image().src = `img/duelo/${p}.webp`;
