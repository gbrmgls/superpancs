// Protótipo da rodada em duelo (prototipo.html): a planta salta da carta e disputa a rodada em cima da banca.
// As regras são as do jogo (jogo.js, ia.js, cartas.js); aqui fica só a tela, sem bibliotecas: animações com a Web
// Animations API do navegador e partículas num canvas de baixa resolução, para combinar com o 3D dos mascotes.
//
// Uma rodada: a sua carta chega → a escolha (na sua vez) ou o cartaz do rival (na vez dele) → a sua carta bate na banca, o
// rival joga a dele e o mascote salta de dentro dela → a balança pesa os dois valores → o poder do atributo e o golpe → a lousa diz por quê e o bafo leva as
// cartas. Regras da tela: todo efeito informa alguma coisa (quanto maior a diferença, maior o golpe); cada informação
// aparece sozinha e só quando o jogo está parado, esperando a criança; cartaz é ação e lousa é informação.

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
  super:       { imagem: 'coroa',    frase: 'Super PANC',       grito: 'Venceu!' },
};
const imagemDoPoder = chave => `img/duelo/${PODERES[chave].imagem}.webp`;
const nomeCurto = atributo => atributo.nome.split(' ')[0];
const estrelasDe = n => `<i class="estrelas" style="--n:${n}"></i>`;

// A dificuldade é quem está do outro lado da banca
const RIVAIS = {
  'seu-ze':    { id: 'seu-ze', nome: 'Seu Zé', ele: 'ele', dificuldade: 'facil', vitoria: 'comemorando' },
  'dona-cida': { id: 'dona-cida', nome: 'Dona Cida', ele: 'ela', dificuldade: 'dificil', vitoria: 'olhar' },
};
let oponente = RIVAIS['seu-ze'];
let modo = 'rapido';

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
    W, H, emPe, lona, bandeira, px, chao, rival: Math.min(W * 0.5, (chao - 45 * px - lona) * 0.82), margem, ch, cw, mascote, b, braco, eixo, curso, banca: chao - 45 * px,
    corrente: chao - curso - eixo,                         // com a balança inclinada, o prato de quem ganha toca a banca
    x: { [JOGADOR]: W / 2 - braco, [COMPUTADOR]: W / 2 + braco },
    letra: limitar(Math.min(W, H) * 0.085, 26, 70),
  });
  // em cima da banca: o monte do rival no fundo, ao lado dele; o seu na frente, do seu lado; a cesta do empate no centro
  const noFundo = M.rival * 0.23, naFrente = noFundo * 1.2, radio = mascote * 0.4;
  M.montes = {
    [JOGADOR]: { x: emPe ? naFrente / 2 + 8 : margem + cw + naFrente / 2 + 12, y: M.banca + 77 * px, l: naFrente },
    [COMPUTADOR]: { x: Math.min(M.x[COMPUTADOR] + mascote * 0.38, W - noFundo / 2 - 10), y: M.banca + 40 * px, l: noFundo },
  };
  M.cesta = { x: W / 2, y: M.banca + 58 * px, l: mascote * 0.5 };
  M.cesta.a = M.cesta.l * 184 / 190;
  const opcao = Math.min(W * 0.44, (M.banca - lona - bandeira) * 0.82); // os dois rivais, na hora de escolher
  // a lousa do bafo: no canto de baixo, ao lado das cartas; em pé, entre a banca e as cartas
  const lousaL = emPe ? Math.min(W - 24, 620) : W / 2 - margem - cw * 0.34 - 18;
  M.lousaLetra = limitar(emPe ? W * 0.05 : lousaL * 0.054, 14, 34);
  const vars = {
    '--px': px, '--banca': `${M.banca}px`, '--chao': `${chao}px`, '--lona-h': `${lona}px`, '--bandeira': `${bandeira}px`,
    '--mascote': `${mascote}px`, '--x-jogador': `${M.x[JOGADOR]}px`, '--x-computador': `${M.x[COMPUTADOR]}px`,
    '--rival': `${M.rival}px`, '--retrato': M.rival / 160, '--rival-x': `${W / 2}px`, '--radio': `${radio}px`, '--corrente': `${M.corrente}px`,
    '--radio-x': `${lateral + radio * (emPe ? 0.62 : 0.8)}px`, '--radio-y': `${M.banca + 22 * px}px`, '--cesta-l': `${M.cesta.l}px`, '--cesta-y': `${M.cesta.y}px`,
    '--cw': `${cw}px`, '--letra': `${M.letra}px`,
    '--rival-opcao': `${opcao}px`, '--rival-longe': `${emPe ? W * 0.25 : Math.max(opcao * 0.62, W * 0.16)}px`,
    '--lousa-l': `${lousaL}px`, '--lousa-x': `${emPe ? (W - lousaL) / 2 : margem}px`, '--lousa-y': `${emPe ? chao + M.letra * 0.7 : H - margem}px`,
    '--lousa-sobe': emPe ? '0' : '-100%', '--lousa-letra': `${M.lousaLetra}px`, '--mao': `${Math.min(W * 0.5, H * 0.42)}px`,
  };
  for (const [nome, valor] of Object.entries(vars)) palco.style.setProperty(nome, valor);
  palco.classList.toggle('em-pe', emPe);
  for (const lado of LADOS) for (const [nome, valor] of Object.entries(M.montes[lado])) $(`monte-${lado}`).style.setProperty(`--${nome}`, `${valor}px`);
  for (const parte of [$('balanca'), $('balanca-frente')]) { parte.style.setProperty('--b', b); parte.style.top = `${eixo}px`; }
  Efeitos.medir();
  for (const lado of LADOS) if (cartas[lado]) cartas[lado].el.style.transform = transformar(poseDaCarta(lado, cartas[lado].momento));
}

// Onde cada carta fica (centro, escala e giro) em cada momento da rodada
function poseDaCarta(lado, momento) {
  const { W, H, emPe, margem, ch, cw, chao } = M;
  const meu = lado === JOGADOR;
  if (momento === 'monte') return { ...topoDoMonte(lado), s: M.montes[lado].l / cw, r: 0, v: 0.62 }; // (deitada na banca)
  if (momento === 'pilha') return { x: W / 2 + (meu ? -8 : 8), y: emPe ? Math.min(H - ch * 0.36, chao + M.letra + M.lousaLetra * 6.4 + ch * 0.3) : H - ch * 0.3, s: emPe ? 0.6 : 0.56, r: meu ? -7 : 6 };
  const topo = chao + (momento === 'escolha' ? 30 : M.letra * 2.1); // (em pé: as cartas ficam embaixo da banca)
  const s = momento === 'escolha' ? (meu ? 1 : emPe ? 0.5 : 0.7) : emPe ? Math.min(1, (W / 2 - 18) / cw, (H - topo - 12) / ch) : 0.82;
  const x = !emPe ? margem + cw * s / 2 : momento === 'escolha' ? W / 2 : W * 0.25; // (em pé, na escolha só há a sua carta)
  const r = (momento === 'duelo' ? cartas[lado]?.torto : null) ?? (meu ? -1.2 : 1.2); // (a carta pode ter caído torta)
  const a = Math.abs(r) * Math.PI / 180, sobraX = (Math.cos(a) * cw + Math.sin(a) * ch - cw) * s / 2, sobraY = (Math.cos(a) * ch + Math.sin(a) * cw - ch) * s / 2;
  const dentro = emPe ? 0 : Math.max(0, sobraX * 0.8 - margem); // torta, a carta ocupa mais: vem para dentro da tela
  return { x: meu ? x + dentro : W - x - dentro, y: emPe ? topo + ch * s / 2 : H - margem - ch * s / 2 - sobraY * 0.7, s, r };
}
const transformar = ({ x, y, s, r, v = 1 }) => `translate(${x - M.cw / 2}px, ${y - M.ch / 2}px) rotate(${r}deg) scale(${s}, ${s * v})`;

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

function tremer(forca) { // 0 a 1 (o braço do rival, que está fora da câmera, treme junto)
  if (calmo) return;
  const base = doFoco({ ...foco, z: Math.max(foco.z, 1.04) });
  const n = 7 + Math.round(forca * 6), quadros = [];
  for (let i = 0; i <= n; i++) {
    const f = (4 + 20 * forca) * (1 - i / n);
    quadros.push({ transform: i === n ? doFoco(foco) : `translate(${entre(-f, f)}px, ${entre(-f, f)}px) ${base}` });
  }
  for (const el of [camera, $('rival-alcance-camera')]) el.animate(quadros, { duration: (220 + 330 * forca) / ritmo });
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
    pousa() { tom(300, 180, 0.09, { tipo: 'sine', volume: 0.22 }); chiado(1600, 500, 0.07, { volume: 0.1 }); },
    tique() { tom(1250, 1150, 0.06, { tipo: 'sine', volume: 0.16 }); },
    sino() { tom(1568, 1560, 0.7, { tipo: 'sine', volume: 0.16 }); tom(2349, 2340, 0.5, { tipo: 'sine', volume: 0.07, quando: 0.02 }); },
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
  await animar(el, [{ transform: transformar({ ...p, y: p.y - M.ch * 0.14, s: p.s * 1.22, r: p.r - 5 }) }], 230, 'cubic-bezier(.2, .8, .4, 1)');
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
  el.innerHTML = '<span class="sombra"></span><div class="ator-corpo"><img class="ator-img" decoding="sync" alt=""></div>';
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
  const ator = atores[lado], c = poseDaCarta(lado, cartas[lado]?.momento ?? 'escolha');
  const de = { x: c.x - M.x[lado], y: Math.min(c.y - M.ch * c.s * 0.1, M.H) - M.chao };
  ator.el.style.zIndex = 41;
  Barulho.pulo();
  await saltar(ator, de, { x: 0, y: 0 }, M.mascote * 0.7, 480, { giro: 360 * (lado === JOGADOR ? 1 : -1), escala: [0.25, 1] });
  ator.el.style.zIndex = '';
  Efeitos.poeira(M.x[lado], M.chao, 12);
  Sons.tocar('madeira');
  await amassar(ator);
}

// ---------- o rival: corpo, braços e a carta na mão ----------

// O rival tira uma carta do monte por rodada, segura só essa e joga com os próprios braços. O corpo é um retrato sem braços; cada braço são três
// peças (braço, antebraço e mão) presas no ombro. As medidas são em px do retrato (160 × 160), e "k" diz quanto uma junta
// está perto da tela: o braço engrossa da manga até a mão quando ele se estica por cima da banca.
// Ele não fala: só o rosto e os braços contam o que ele sente.
const rival = (() => {
  const RETRATO = 160, PECA = 0.4;                             // as peças têm 2,5 px para cada px do retrato
  const CARTA = { l: 30, a: 50 };                              // a carta na mão dele
  const caixas = [$('rival'), $('rival-frente')], segurada = $('segurada'), naMao = $('segurada-carta');
  const suave = t => t * t * (3 - 2 * t), entra = t => t ** 3, sai = t => 1 - (1 - t) ** 3;
  const mistura = (a, b, t) => a + (b - a) * t;
  const rodar = (x, y, graus) => { const a = graus * Math.PI / 180; return [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]; };
  const PIVO = [79, 154]; // o pé da carta que ele segura
  const CONTATO = { segura: [0, 13], lapis: [0, 13], aberta: [0, 13], aponta: [5.5, 28] }; // do pulso até o ponto que encosta nas coisas
  const DESCANSO = {
    e: { m: [58, 148], c: [23, 148], mao: 'segura' },
    d: { m: [99, 148], c: [136, 148], mao: 'segura' },
  };
  let vez = 0, rodandoBracos = false, dono = 'e', torta = 0, levaCesta = false, ultimoTorto = 0;

  // do retrato para a tela (o corpo se inclina e anda de lado quando ele joga)
  function matriz() {
    const R = M.rival;
    return new DOMMatrix().translate(M.W / 2, M.banca + 8).multiply(new DOMMatrix(getComputedStyle(caixas[1]).transform)).translate(-R / 2, -R).scale(R / RETRATO);
  }
  const naTela = ([x, y], mat = matriz()) => { const p = mat.transformPoint(new DOMPoint(x, y)); return [p.x, p.y]; };
  const noRetrato = ([x, y], mat = matriz()) => naTela([x, y], mat.inverse());

  // ---- braços ----

  // Estica uma peça de A até B, com a largura "a" em A e "b" em B (um trapézio: é a perspectiva do braço que se aproxima)
  function esticar(el, [ax, ay], [bx, by], a, b, larg, alt) {
    const L = Math.max(1, Math.hypot(bx - ax, by - ay)), g = (a / b - 1) / alt, c = L * (1 + g * alt) / alt;
    el.style.transform = `translate(${ax}px, ${ay}px) rotate(${Math.atan2(by - ay, bx - ax) * 180 / Math.PI - 90}deg) matrix3d(${a * PECA},0,0,0, 0,${c},0,${g}, 0,0,1,0, 0,0,0,1) translateX(${-larg / 2}px)`;
  }

  function criarBraco(lado) {
    const s = lado === 'd' ? 1 : -1, ombro = [78 + s * 43, 122];
    const el = document.createElement('div'), p = {};
    for (const peca of ['ombro', 'braco', 'cotovelo', 'antebraco', 'carta', 'mao']) {
      p[peca] = new Image();
      p[peca].alt = '';
      p[peca].decoding = 'sync'; // (sem isso, a imagem pode piscar quando muda de tamanho)
      p[peca].className = `peca peca-${peca}`;
      el.appendChild(p[peca]);
    }
    p.carta.src = 'img/duelo/carta-mao.webp';
    p.carta.hidden = true;
    $('rival-tras').appendChild(el);
    const b = { lado, el, p, ombro, k: 1, kc: 1, g: 0, rc: 0, deita: 1, ...DESCANSO[lado], mov: null, espelho: s < 0, leva: null, frente: false };

    // o cotovelo, quando a pose não diz onde ele fica: para cima e para fora
    function cotovelo([x, y]) {
      const dx = x - ombro[0], dy = y - ombro[1], d = Math.hypot(dx, dy) || 1;
      let n = [-dy / d, dx / d];
      if (n[0] * s * 0.6 - n[1] * 0.8 < 0) n = [-n[0], -n[1]];
      return [ombro[0] + dx * 0.46 + n[0] * d * 0.17, ombro[1] + dy * 0.46 + n[1] * d * 0.17];
    }
    b.trocarMao = (mao, espelho = s < 0) => {
      b.mao = mao;
      b.espelho = espelho;
      p.mao.src = `img/duelo/${oponente.id}-mao-${mao}.webp`;
    };
    b.vestir = () => {
      p.ombro.src = p.cotovelo.src = `img/duelo/${oponente.id}-junta.webp`;
      p.braco.src = `img/duelo/${oponente.id}-braco.webp`;
      p.antebraco.src = `img/duelo/${oponente.id}-antebraco.webp`;
      b.trocarMao('segura');
    };
    // o ponto da mão que encosta (os dedos que seguram, a palma ou a ponta do dedo), com o pulso em m
    const contato = (m, c, g, k) => {
      const [x, y] = CONTATO[b.mao], [dx, dy] = rodar((b.espelho ? -x : x) * k, -y * k, Math.atan2(m[1] - c[1], m[0] - c[0]) * 180 / Math.PI + 90 + g);
      return [m[0] + dx, m[1] + dy];
    };
    b.contato = () => contato(b.m, b.c, b.g, b.k);
    // pulso e cotovelo de uma pose; se ela diz só o ponto a tocar, procura o pulso que leva a mão até ele
    function resolver(v, mat) {
      const toca = v.tela ? noRetrato(v.tela, mat) : v.toca;
      if (!toca) return [v.m, v.c ?? cotovelo(v.m)];
      let m = toca, c = v.c ?? cotovelo(m);
      for (let i = 0; i < 14; i++) { // (aos poucos: de uma vez, a mão fica indo e voltando quando o ponto está perto do ombro)
        const [x, y] = contato(m, c, v.g, v.k);
        m = [m[0] + (toca[0] - x) * 0.6, m[1] + (toca[1] - y) * 0.6];
        c = v.c ?? cotovelo(m);
      }
      return [m, c];
    }
    // Leva a mão até uma pose. O lugar é o pulso no retrato ("m"), o ponto a tocar no retrato ("toca") ou na tela ("tela");
    // "g" gira a mão, "rc" gira a carta que ela segura e "deita" (0,62) põe a carta deitada na banca
    b.mover = (pose, ms, curva = suave, arco = 0) => {
      b.mov?.pronto();
      if (pose.mao) b.trocarMao(pose.mao, pose.espelho);
      return new Promise(pronto => {
        b.mov = { de: { m: b.m, c: b.c, k: b.k, kc: b.kc, g: b.g, rc: b.rc, deita: b.deita }, para: { k: 1, kc: 1, g: 0, rc: 0, deita: 1, ...pose }, t0: performance.now(), ms: ms / ritmo, curva, arco, pronto };
        acordar();
      });
    };
    b.passo = (agora, mat) => {
      const v = b.mov;
      if (v) {
        const t = limitar((agora - v.t0) / v.ms, 0, 1), f = v.curva(t), [alvo, c] = resolver(v.para, mat);
        b.m = [mistura(v.de.m[0], alvo[0], f), mistura(v.de.m[1], alvo[1], f) - v.arco * Math.sin(Math.PI * t)];
        b.c = [mistura(v.de.c[0], c[0], f), mistura(v.de.c[1], c[1], f)];
        for (const n of ['k', 'kc', 'g', 'rc', 'deita']) b[n] = mistura(v.de[n], v.para[n], f);
        b.leva?.(f, mat);
        if (t === 1 && !v.chegou) { v.chegou = true; v.pronto(); }
        if (t === 1 && !v.para.tela && b.mov === v) b.mov = null; // (na mesa, a mão continua no lugar enquanto o corpo se mexe)
      }
      const camada = b.frente || b.k > 1.25 || b.leva ? $('rival-alcance') : $('rival-tras'); // por cima da banca e das cartas, ou atrás da banca
      if (el.parentNode !== camada) camada.appendChild(el);
      desenhar();
    };
    function desenhar() {
      const bola = (img, [x, y], k, raio) => { img.style.transform = `translate(${x}px, ${y}px) scale(${k * PECA * raio}) translate(-22px, -22px)`; };
      bola(p.ombro, ombro, 1, 1.02);
      bola(p.cotovelo, b.c, b.kc, 0.94);
      esticar(p.braco, ombro, b.c, 1, b.kc, 48, 100);
      esticar(p.antebraco, b.c, b.m, b.kc, b.k, 48, 100);
      const giro = Math.atan2(b.m[1] - b.c[1], b.m[0] - b.c[0]) * 180 / Math.PI + 90 + b.g;
      p.mao.style.transform = `translate(${b.m[0]}px, ${b.m[1]}px) rotate(${giro}deg) scale(${b.k * PECA * (b.espelho ? -1 : 1)}, ${b.k * PECA}) translate(-38px, -72px)`;
      if (!p.carta.hidden) { const [x, y] = b.contato(); p.carta.style.transform = `translate(${x}px, ${y}px) rotate(${b.rc}deg) scale(${b.k}, ${b.k * b.deita}) translate(${-CARTA.l / 2}px, -5px)`; }
    }
    b.descansar = (ms = 300) => b.mover(DESCANSO[lado], ms).then(() => { if (!b.mov) { b.frente = false; b.passo(performance.now()); } });
    return b;
  }
  const bracos = { e: criarBraco('e'), d: criarBraco('d') };

  function acordar() { if (!rodandoBracos) { rodandoBracos = true; requestAnimationFrame(passo); } }
  function passo(agora) {
    const ativos = Object.values(bracos).filter(b => b.mov), mat = ativos.some(b => b.mov.para.tela) ? matriz() : null;
    for (const b of ativos) b.passo(agora, mat);
    porCarta();
    if (levaCesta) porCesta();
    rodandoBracos = ativos.length > 0;
    if (rodandoBracos) requestAnimationFrame(passo);
  }
  const inclinar = (transform, ms, curva = 'ease-in-out') => Promise.all(caixas.map(c => animar(c, [{ transform }], ms, curva)));

  // ---- a carta que ele segura ----

  function porCarta() { const [x, y] = [0, 1].map(i => PIVO[i] + bracos[dono].m[i] - DESCANSO[dono].m[i]); segurada.style.transform = `translate(${x}px, ${y}px)`; }
  async function passarCarta(para) { // de uma mão para a outra, quando ela chegar
    while (bracos[para].mov) await pausa(20);
    dono = para;
  }
  function segurar(sim) { // Seu Zé segura de qualquer jeito; a Dona Cida, retinha
    torta = oponente.id === 'seu-ze' ? entre(-9, 9) : 0;
    naMao.style.rotate = `${torta}deg`;
    naMao.hidden = !sim;
  }
  const noTopo = () => { const [dx, dy] = rodar(0, 5 - CARTA.a, torta); return { toca: [PIVO[0] + dx, PIVO[1] + dy], c: [139, 142], g: -12, rc: torta, mao: 'segura' }; }; // a mão no alto da carta
  const abanar = (vezes, graus = 13) => animar(naMao, Array.from({ length: vezes * 2 + 1 }, (_, i) => ({ transform: i === vezes * 2 ? 'none' : `rotate(${i % 2 ? graus : -graus}deg)` })), vezes * 260, 'ease-in-out');

  // Tira a carta de cima do monte, que fica na banca, ao lado dele
  async function comprar() {
    const meu = ++vez, b = bracos.d, { x, y } = topoDoMonte(COMPUTADOR), ze = oponente.id === 'seu-ze';
    $('rival-corpo').src = `img/rivais/${oponente.id}-neutro.webp`;
    bracos.e.descansar(200);
    b.frente = true;
    inclinar(`translateX(3%) rotate(${ze ? 4 : 2}deg)`, 260);
    await b.mover({ tela: [x - M.montes[COMPUTADOR].l * 0.1, y - M.montes[COMPUTADOR].l * 0.4], k: 1.25, kc: 1.12, deita: 0.62, mao: 'segura' }, ze ? 240 : 320);
    b.p.carta.hidden = false;
    contarMontes({ [COMPUTADOR]: -1 });
    Sons.tocar('virar');
    segurar(false); // (já sorteia o jeito de segurar)
    inclinar('none', 320);
    await b.mover(noTopo(), ze ? 300 : 380, suave, 12);
    b.p.carta.hidden = true;
    naMao.hidden = false;
    if (meu === vez) mudar('neutro');
  }

  // ---- o que ele sente ----

  const gestos = {
    'seu-ze': {
      async neutro(vale) { // de vez em quando, se abana com a carta
        while (true) {
          await pausa(entre(2400, 4600));
          if (!vale() || naMao.hidden) return;
          await bracos.e.mover({ m: [52, 132], c: [20, 146] }, 260);
          if (!vale()) return;
          await abanar(4);
          if (!vale()) return;
          await bracos.e.descansar(260);
        }
      },
      async pensando(vale) { // coça o queixo
        await bracos.d.mover({ m: [101, 112], c: [130, 141], g: -14 }, 260);
        while (vale()) await bracos.d.mover({ m: [101 + entre(-2, 2), 112 + entre(-3, 3)], c: [130, 141], g: -14 }, 130);
      },
      async comemorando(vale) { // os dois braços para cima
        bracos.e.mover({ m: [16, 88], c: [10, 126], mao: 'aberta', espelho: false }, 240, sai);
        await bracos.d.mover({ m: [140, 84], c: [146, 124], mao: 'aberta', espelho: true }, 240, sai);
        while (vale()) {
          bracos.e.mover({ m: [18, 94], c: [10, 128] }, 260);
          await bracos.d.mover({ m: [142, 76], c: [147, 121] }, 260);
          if (!vale()) return;
          bracos.e.mover({ m: [14, 80], c: [9, 123] }, 260);
          await bracos.d.mover({ m: [138, 90], c: [146, 126] }, 260);
        }
      },
      async frustrado(vale) { // põe a mão na testa
        await bracos.d.mover({ toca: [94, 60], c: [142, 100], mao: 'aberta', espelho: false }, 320);
        while (vale()) { await bracos.d.mover({ toca: [91, 61], c: [141, 101] }, 380); if (vale()) await bracos.d.mover({ toca: [97, 59], c: [143, 99] }, 380); }
      },
    },
    'dona-cida': {
      async neutro(vale) { // de vez em quando, dois toques para alinhar o monte
        while (true) {
          await pausa(entre(2600, 5000));
          if (!vale() || naMao.hidden || $('atores').children.length) return;
          await alinhar(vale);
        }
      },
      async pensando(vale) { // faz a conta com o lápis
        await bracos.d.mover({ m: [108, 118], c: [134, 144], g: -8, mao: 'lapis' }, 300);
        while (vale()) { await bracos.d.mover({ m: [107, 113], c: [134, 143], g: -16 }, 170); if (vale()) await bracos.d.mover({ m: [109, 119], c: [134, 144], g: -4 }, 170); }
      },
      async comemorando(vale) {
        while (vale()) { await bracos.d.mover({ m: [138, 88], c: [145, 126], mao: 'aberta', espelho: true, g: -14 }, 300); if (vale()) await bracos.d.mover({ m: [138, 88], c: [145, 126], g: 14 }, 300); }
      },
      async olhar() { await bracos.d.descansar(300); },
      async frustrado(vale) { // arruma os óculos
        await bracos.d.mover({ m: [110, 91], c: [136, 128], mao: 'aponta', g: -22 }, 320);
        if (vale()) await bracos.d.mover({ m: [109, 86], c: [136, 126], g: -22 }, 130);
        await pausa(260);
        if (vale()) await bracos.d.descansar(320);
      },
    },
  };
  async function alinhar(vale) {
    const b = bracos.d, { x, y, } = topoDoMonte(COMPUTADOR), { l } = M.montes[COMPUTADOR], cartasDoMonte = $(`monte-${COMPUTADOR}`).firstElementChild;
    const perto = d => ({ tela: [x - l * (0.45 + d), y - l * 0.1], k: 1.25, kc: 1.12, mao: 'aberta', espelho: false });
    b.frente = true;
    await b.mover(perto(0.5), 380);
    for (let i = 0; i < 2 && vale(); i++) {
      await b.mover(perto(0), 90, entra);
      if (!vale()) return;
      animar(cartasDoMonte, [{ transform: 'translateX(4%)' }, { transform: 'none' }], 140);
      Barulho.tique();
      await b.mover(perto(0.35), 170);
    }
    if (vale()) { b.trocarMao('segura'); await b.descansar(360); }
  }

  function mudar(expressao) {
    const meu = ++vez, vale = () => meu === vez;
    $('rival-corpo').src = expressao === 'neutro' ? `img/rivais/${oponente.id}-neutro.webp` : `img/duelo/${oponente.id}-${expressao}.webp`;
    for (const b of Object.values(bracos)) if (calmo || expressao === 'neutro' || b.lado === 'e') b.descansar(300);
    if (!calmo) gestos[oponente.id][expressao](vale);
  }
  const pular = (vezes = 2) => caixas.forEach(c => c.animate([{ transform: 'none' }, { transform: 'translateY(-7%) scale(.97, 1.04)' }, { transform: 'scale(1.04, .95)' }, { transform: 'none' }], { duration: 300 / ritmo, iterations: vezes }));

  function vestir() {
    for (const b of Object.values(bracos)) { b.vestir(); Object.assign(b, DESCANSO[b.lado], { k: 1, kc: 1, g: 0, mov: null, leva: null, frente: false }); b.p.carta.hidden = true; b.passo(0); }
    dono = 'e';
    levaCesta = false;
    cestaDele.hidden = true;
    segurar(false);
    porCarta();
  }

  // ---- a jogada ----

  const escalaNaMao = k => CARTA.l * k * M.rival / RETRATO / M.cw; // a carta de verdade do tamanho da que está na mão

  async function pegar(ms) { // a outra mão pega a carta que ele segura
    vez++; // (larga o gesto que estava fazendo)
    const b = bracos.d;
    bracos.e.descansar(ms);
    await b.mover(noTopo(), ms);
    b.frente = false;
    naMao.hidden = true;
    b.p.carta.hidden = false;
    return b;
  }

  // O ângulo em que a carta do Seu Zé cai: sempre torta, para qualquer lado, e nunca parecida com a última
  function sortearTorto() {
    const [min, max] = M.emPe ? [4, 9] : [6, 16];
    let g;
    do g = entre(min, max) * (Math.random() < 0.5 ? -1 : 1); while (Math.abs(g - ultimoTorto) < 4);
    return (ultimoTorto = g);
  }

  const jogadas = {
    // Seu Zé arremessa: a carta voa girando, vira no ar e cai torta
    async 'seu-ze'(carta) {
      const b = await pegar(170);
      inclinar('translateX(-3%) rotate(-6deg)', 260);
      await b.mover({ m: [150, 92], c: [148, 126], k: 1.2, kc: 1.1, g: 14, rc: 46 }, 300, sai);
      await pausa(70);
      cartas[COMPUTADOR] = { el: criarCarta(COMPUTADOR, carta), carta, momento: 'duelo', torto: sortearTorto() };
      const { el } = cartas[COMPUTADOR], p = poseDaCarta(COMPUTADOR, 'duelo'), o = naTela(b.ombro);
      el.style.opacity = 0;
      inclinar('translateX(4%) rotate(6deg) scale(1.06)', 130, 'ease-in');
      await b.mover({ tela: [o[0] + (p.x - o[0]) * 0.36, o[1] + (p.y - o[1]) * 0.3], k: 2, kc: 1.5, rc: 70, mao: 'aberta' }, 130, entra);
      b.p.carta.hidden = true;
      el.style.opacity = '';
      Barulho.vento();
      const [x0, y0] = naTela(b.contato()), s0 = escalaNaMao(2), gira = Math.sign(p.r) * -1, n = 16;
      const voo = Array.from({ length: n + 1 }, (_, i) => {
        const k = i / n, alto = Math.sin(Math.PI * k);
        return { transform: transformar({ x: mistura(x0, p.x, k), y: mistura(y0, p.y, k) - M.H * 0.16 * alto, s: mistura(s0, p.s, k) + p.s * 0.3 * alto, r: p.r + (1 - k) * 430 * gira }) };
      });
      pausa(140).then(() => el.classList.remove('virada'));
      pausa(120).then(() => { b.descansar(420); b.trocarMao('segura'); inclinar('none', 380); });
      await animar(el, voo, 430, 'linear');
      Barulho.impacto(0.3);
      Sons.tocar('madeira');
      tremer(0.35);
      Efeitos.poeira(p.x, Math.min(M.H - 12, p.y + M.ch * p.s / 2), 20, 1.4);
      animar(el, [{ transform: transformar({ ...p, y: p.y - 12, r: p.r - gira * 5 }) }, { transform: transformar(p) }], 190); // ainda dá uma quicada
    },
    // Dona Cida leva a carta até o lugar e pousa, retinha. Caprichando, ainda acerta um fio com a ponta do dedo.
    async 'dona-cida'(carta, caprichar) {
      const b = await pegar(280);
      cartas[COMPUTADOR] = { el: criarCarta(COMPUTADOR, carta), carta, momento: 'duelo', torto: 0 };
      const { el } = cartas[COMPUTADOR], p = poseDaCarta(COMPUTADOR, 'duelo'), K = 2.5, s0 = escalaNaMao(1), r1 = caprichar ? 2.2 : 0;
      const pega = (r, s, gx) => rodar(gx * M.cw * s, -0.46 * M.ch * s, r); // do meio da carta até onde os dedos seguram
      const [px, py] = pega(r1, p.s, -0.3), rumo = p.x - naTela(b.ombro)[0], r0 = b.rc;
      b.leva = (f, mat) => {
        const [x, y] = naTela(b.contato(), mat), r = mistura(r0, r1, f), s = mistura(s0, p.s, f), [gx, gy] = pega(r, s, mistura(0, -0.3, f));
        el.style.transform = transformar({ x: x - gx, y: y - gy, s, r });
      };
      b.leva(0, matriz()); // (a carta já nasce na mão dela)
      b.p.carta.hidden = true;
      inclinar(`translateX(${rumo * 0.3}px) rotate(4deg) scale(1.04)`, 620);
      pausa(240).then(() => el.classList.remove('virada'));
      await b.mover({ tela: [p.x + px, p.y + py], k: K, kc: 1.5, mao: 'segura' }, 680, suave, 10);
      b.leva = null;
      el.style.transform = transformar({ ...p, r: r1 });
      Barulho.pousa();
      if (caprichar) {
        await pausa(130);
        const canto = (r, longe) => { const [x, y] = rodar(-0.2 * M.cw * p.s, -0.47 * M.ch * p.s, r); return [p.x + x - longe, p.y + y - longe]; };
        inclinar(`translateX(${rumo * 0.1}px) rotate(2deg)`, 260);
        await b.mover({ tela: canto(r1, 16), k: 2.1, kc: 1.5, mao: 'aponta', espelho: false }, 260);
        await pausa(90);
        b.mover({ tela: canto(0, 0), k: 2.1, kc: 1.5 }, 120, entra);
        await animar(el, [{ transform: transformar(p) }], 130, 'ease-in');
        Barulho.tique();
        await pausa(160);
      }
      b.descansar(460);
      b.trocarMao('segura');
      inclinar('none', 460);
    },
  };

  // A mania da Dona Cida: se a sua carta caiu torta, ela estica o outro braço e endireita
  async function endireitar() {
    const b = bracos.e, { el } = cartas[JOGADOR], torta = poseDaCarta(JOGADOR, 'duelo'), K = 2.4;
    const meu = ++vez;
    await passarCarta('d');
    const canto = r => { const [x, y] = rodar(0.46 * M.cw * torta.s, -0.36 * M.ch * torta.s, r); return [torta.x + x, torta.y + y]; };
    const anda = (canto(0)[0] - naTela(b.ombro)[0]) * 0.28;
    inclinar(`translateX(${anda}px) rotate(-4deg) scale(1.03)`, 420);
    await b.mover({ tela: canto(torta.r), k: K, kc: 1.5, mao: 'aponta', espelho: true }, 440);
    await pausa(140);
    cartas[JOGADOR].torto = 0;
    const reta = poseDaCarta(JOGADOR, 'duelo');
    b.mover({ tela: canto(0), k: K, kc: 1.5 }, 210);
    await animar(el, [{ transform: transformar(reta) }], 220, 'ease-in-out');
    Barulho.tique();
    await pausa(180);
    inclinar('none', 420);
    b.trocarMao('segura');
    b.descansar(420).then(() => { dono = 'e'; if (meu === vez) mudar('neutro'); });
  }

  // ---- o bafo dele: ergue a mão, espera o toque e bate com o próprio braço ----

  async function erguer() {
    const meu = ++vez, b = bracos.d, ze = oponente.id === 'seu-ze';
    const alto = dy => ({ m: [ze ? 145 : 139, (ze ? 82 : 96) + dy], c: [148, 124], k: 1.15, kc: 1.05, g: ze ? dy * 1.6 : dy * 2.4 });
    await b.mover({ ...alto(0), mao: ze ? 'aberta' : 'aponta', espelho: true }, 260, sai);
    while (meu === vez) { await b.mover(alto(-6), ze ? 240 : 420); if (meu === vez) await b.mover(alto(4), ze ? 240 : 420); }
  }
  async function bater(pilha) {
    vez++;
    const b = bracos.d, ze = oponente.id === 'seu-ze', K = ze ? 3 : 2.5, meio = [pilha.x, pilha.y];
    if (ze) {
      inclinar('rotate(-5deg) translateY(-3%)', 160);
      await b.mover({ m: [152, 58], c: [152, 110], k: 1.2, kc: 1.1, g: -10 }, 170, sai);
      inclinar('translateY(5%) scale(1.1)', 110, 'ease-in');
      await b.mover({ tela: meio, k: K, kc: 1.8, mao: 'aberta', espelho: false }, 110, entra);
    } else { // um toque de um dedo só
      inclinar('translateY(3%) scale(1.06)', 420);
      await b.mover({ tela: [pilha.x, pilha.y - M.ch * pilha.s * 0.22], k: K, kc: 1.6, mao: 'aponta', espelho: false }, 420);
      await pausa(160);
      await b.mover({ tela: meio, k: K, kc: 1.6 }, 90, entra);
    }
  }
  function recolher() {
    bracos.d.descansar(420);
    bracos.d.trocarMao('segura');
    inclinar('none', 400);
  }

  // ---- a cesta do empate: mora no chão, atrás da banca ----

  const cestaDele = document.createElement('div');
  cestaDele.className = 'cesta-na-mao';
  cestaDele.hidden = true;
  cestaDele.innerHTML = '<img src="img/feira/cesta-fundo.webp" decoding="sync" alt=""><img src="img/feira/cesta-frente.webp" decoding="sync" alt="">';
  function porCesta() { // entre as duas mãos: elas dizem o lugar e o tamanho
    const [a, b] = [bracos.e.contato(), bracos.d.contato()], camada = bracos.d.el.parentNode;
    if (cestaDele.parentNode !== camada) camada.prepend(cestaDele);
    cestaDele.style.transform = `translate(${(a[0] + b[0]) / 2}px, ${(a[1] + b[1]) / 2}px) scale(${(b[0] - a[0]) / 0.92 / 190}) translate(-95px, -83px)`;
  }
  const asDuas = (poses, ms, curva) => Promise.all(['e', 'd'].map((l, i) => bracos[l].mover(poses(i ? 1 : -1), ms, curva)));
  const noPeito = y => s => ({ toca: [PIVO[0] + s * 27, y], c: [79 + s * 59, y + 24], mao: 'segura' });
  const naBanca = s => ({ tela: [M.cesta.x + s * M.cesta.l * 0.46, M.cesta.y - M.cesta.a * 0.55], k: 1.45, kc: 1.2, mao: 'segura' });
  const abaixar = ms => inclinar('translateY(70%)', ms, 'ease-in'); // some atrás da banca: só o chapéu (ou o coque) aparece
  const naFrente = sim => Object.values(bracos).forEach(b => { b.frente = sim; b.passo(performance.now()); });
  const mostrarCestaDele = sim => { levaCesta = sim; porCesta(); cestaDele.hidden = !sim; $('cesta').hidden = sim || $('cesta').hidden; };

  async function buscarCesta() {
    const meu = ++vez;
    $('rival-corpo').src = `img/rivais/${oponente.id}-neutro.webp`;
    asDuas(s => ({ m: [PIVO[0] + s * 22, 158], c: [79 + s * 52, 156] }), 200);
    await abaixar(320);
    Sons.tocar('cesta');
    await Promise.all([asDuas(noPeito(119), 200), inclinar('translateY(73%) rotate(3deg)', 110).then(() => inclinar('translateY(70%) rotate(-2deg)', 110))]);
    mostrarCestaDele(true);
    await inclinar('none', 340, 'cubic-bezier(.2, .9, .3, 1.15)');
    await asDuas(noPeito(112), 120);
    naFrente(true);
    porCesta();
    inclinar('translateY(3%) scale(1.04)', 340);
    await asDuas(naBanca, 340);
    mostrarCestaDele(false);
    $('cesta').hidden = false;
    $('cesta').classList.add('vazia');
    Sons.tocar('madeira');
    animar($('cesta'), [{ transform: 'scale(1.08, .88)' }, { transform: 'none' }], 160);
    inclinar('none', 320);
    Promise.all(Object.values(bracos).map(b => b.descansar(320))).then(() => { if (meu === vez) mudar('neutro'); });
  }
  async function guardarCesta() {
    vez++;
    naFrente(true);
    inclinar('translateY(3%) scale(1.04)', 320);
    await asDuas(naBanca, 320);
    mostrarCestaDele(true);
    $('cesta').hidden = true;
    Sons.tocar('cesta');
    inclinar('none', 300);
    await asDuas(noPeito(108), 320);
    naFrente(false);
    porCesta();
    await abaixar(320);
    Sons.tocar('madeira');
    mostrarCestaDele(false);
    Object.values(bracos).forEach(b => b.descansar(200));
    await inclinar('none', 320, 'cubic-bezier(.2, .9, .3, 1.15)');
  }
  // Ele ganhou o que estava na cesta: a mão entra nela e sai com as cartas
  async function tirarDaCesta(els, destino) {
    vez++;
    const b = bracos.d, s0 = M.cesta.l * 0.4 / M.cw;
    b.frente = true;
    inclinar('translateY(3%) scale(1.05)', 300);
    await b.mover({ tela: [M.cesta.x, M.cesta.y - M.cesta.a * 0.72], k: 1.7, kc: 1.3, mao: 'segura' }, 320);
    Sons.tocar('cesta');
    $('cesta').classList.add('vazia');
    b.leva = (f, mat) => {
      const [x, y] = naTela(b.contato(), mat), s = mistura(s0, destino.s, f);
      els.forEach((el, i) => { el.style.transform = transformar({ x: x + leque(els, i) * s, y: y + M.ch * s * 0.4, s, r: leque(els, i) * 0.12 }); });
    };
    b.leva(0, matriz());
    els.forEach(el => { el.style.opacity = ''; });
    await b.mover({ tela: [destino.x, destino.y - M.ch * destino.s * 0.4], k: 2.3, kc: 1.5 }, 460, suave, 34);
    b.leva = null;
    inclinar('none', 300);
    b.descansar(320);
  }

  return {
    mudar, pular, vestir, segurar, comprar, erguer, bater, recolher, endireitar, buscarCesta, guardarCesta, tirarDaCesta,
    jogar: (carta, caprichar) => jogadas[oponente.id](carta, caprichar).then(() => mudar('neutro')),
  };
})();

// ---------- rádio e cartazes ----------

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

// A mão que aponta. No computador, ela é o mouse na hora de escolher. Sozinha, ela só aparece na primeira rodada:
// passa pelos quatro atributos e mostra o toque no mais forte, até o mouse entrar na carta ou a criança tocar.
const Dedo = (() => {
  const el = $('dedo'), mouse = { x: 0, y: 0, tem: false };
  let seguindo = false, demonstrando = 0;
  const pose = (x, y, s = 1) => `translate(${x}px, ${y}px) translate(-25%, -3%) rotate(${seguindo ? -42 : -24}deg) scale(${s})`;
  const livre = () => !document.querySelector('dialog[open]');

  function atualizar() {
    if (!seguindo) return;
    el.hidden = !mouse.tem || !livre();
    el.style.transform = pose(mouse.x, mouse.y);
  }
  function lembrar(e) { if (e.pointerType === 'mouse') Object.assign(mouse, { x: e.clientX, y: e.clientY, tem: true }); }
  function seguir(evento) {
    if (evento) lembrar(evento);
    if (!mouse.tem) return; // na tela de toque não há o que seguir
    demonstrando++;
    el.getAnimations().forEach(a => a.cancel());
    seguindo = true;
    palco.classList.add('sem-mouse');
    atualizar();
  }
  function guardar() {
    seguindo = false;
    demonstrando++;
    el.hidden = true;
    palco.classList.remove('sem-mouse');
  }
  async function demonstrar(alvos, forte) {
    const minha = ++demonstrando, vale = () => minha === demonstrando;
    const ponto = alvo => { const r = alvo.getBoundingClientRect(); return [r.x + r.width * 0.56, r.y + r.height * 0.55]; };
    el.style.transform = pose(M.W / 2, M.H * 1.1);
    while (vale()) {
      for (const alvo of [...alvos, forte]) {
        if (!vale()) return;
        el.hidden = !livre();
        await animar(el, [{ transform: pose(...ponto(alvo)) }], 420, 'ease-in-out');
        if (vale()) await pausa(alvo === forte ? 60 : 190);
      }
      for (let i = 0; i < 2 && vale(); i++) { // o toque
        await animar(el, [{ transform: pose(...ponto(forte), 0.8) }, { transform: pose(...ponto(forte)) }], 320, 'ease-in-out');
      }
      if (vale()) await pausa(900);
    }
  }
  addEventListener('pointermove', e => {
    lembrar(e);
    atualizar();
  });
  addEventListener('pointerdown', e => {
    if (e.pointerType !== 'mouse') { mouse.tem = false; return; } // computador com tela de toque: vale o último usado
    if (seguindo) el.animate([{ transform: pose(mouse.x, mouse.y, 0.78) }, { transform: pose(mouse.x, mouse.y) }], 160);
  });
  document.documentElement.addEventListener('mouseleave', () => { if (seguindo) el.hidden = true; });
  return { seguir, guardar, demonstrar, atualizar };
})();

// ---------- explicações ----------

// Cada coisa é explicada uma vez, na hora em que acontece. "Jogar!" começa com as explicações (na feira, cada partida
// nova costuma ser de outra criança) e "De novo!", sem elas.
let ensinando = false;
const explicadas = new Set();
function primeiraVez(assunto) {
  if (!ensinando || explicadas.has(assunto)) return false;
  explicadas.add(assunto);
  return true;
}

// A primeira carta da aula é uma das três que têm o maior número do jogo em algum atributo: quem segue a mão ganha.
// As três são PANCs, então nem a Super PANC vence direto. A troca não muda quantas cartas cada um tem.
const CARTAS_DA_AULA = { Caruru: 'proteina', Pequi: 'carboidrato', 'Peixinho-da-horta': 'fibras' };
function prepararAula(partida) {
  const minha = partida.maos[JOGADOR], nomes = Object.keys(CARTAS_DA_AULA);
  if (minha[0].superTrunfo) [minha[0], minha[1]] = [minha[1], minha[0]]; // (a Super PANC continua entre as que saem)
  const nome = nomes[Math.floor(Math.random() * nomes.length)];
  for (const mao of Object.values(partida.maos)) {
    const i = mao.findIndex(c => c.nome === nome);
    if (i >= 0) { [mao[i], minha[0]] = [minha[0], mao[i]]; return; }
  }
}

// ---------- ficha, regras e álbum (na lousa) ----------

const guarda = (() => { try { return window.localStorage; } catch { return null; } })();
const CHAVE_DO_PROTOTIPO = `${CHAVE_ALBUM}:prototipo`; // separado do álbum do jogo, que é por e-mail
const album = carregarAlbum(guarda, CHAVE_DO_PROTOTIPO);

function abrirPainel(id) {
  const painel = $(id);
  if (!painel.open) painel.showModal();
  painel.scrollTop = 0;
  Dedo.atualizar();
  Sons.tocar('virar');
}
for (const painel of document.querySelectorAll('dialog')) {
  painel.querySelector('.fechar').onclick = () => painel.close();
  painel.addEventListener('click', e => { if (e.target === painel) { const r = painel.getBoundingClientRect(); if (e.clientX < r.x || e.clientX > r.right || e.clientY < r.y || e.clientY > r.bottom) painel.close(); } });
  painel.addEventListener('close', Dedo.atualizar);
}

function abrirFicha(carta, aba = 'planta') {
  const f = aba === 'planta' ? fichaDaPlanta(carta) : fichaDoEsporte(carta);
  $('ficha-mascote').src = carta.mascote;
  $('ficha-titulo').textContent = f.titulo;
  $('ficha-tipo').textContent = aba === 'planta' ? f.tipoNome : `o esporte ${CARTAS_FEMININAS.has(carta.nome) ? 'da' : 'do'} ${carta.nome}`;
  $('ficha-corpo').innerHTML = `<p>${aba === 'planta' ? f.tipoTexto : f.descricao}</p>` +
    f.linhas.map(l => `<div class="ficha-linha"><img src="${imagemDoPoder(l.chave)}" alt=""><b>${l.nome}${estrelasDe(l.estrelas)}<span class="so-leitor">, ${l.nivel}</span></b><b>${l.valor}</b><p>${l.texto}</p></div>`).join('') +
    `<p class="sabia"><b>Você sabia?</b> ${f.curiosidade}</p>`;
  for (const nome of ['planta', 'esporte']) {
    $(`aba-${nome}`).setAttribute('aria-pressed', nome === aba);
    $(`aba-${nome}`).onclick = () => abrirFicha(carta, nome);
  }
  abrirPainel('ficha');
}

function contarAlbum() { $('album-contagem').textContent = `${album.size}/${CARTAS.length}`; }
function colarNoAlbum(ganhas) {
  if (colarFigurinhas(album, ganhas.map(c => c.id)).length) salvarAlbum(guarda, album, CHAVE_DO_PROTOTIPO);
  contarAlbum();
}
function abrirAlbum() {
  $('album-dica').textContent = album.size ? 'Toque numa figurinha para conhecer a planta.' : 'Ganhe cartas no bafo para colar as figurinhas!';
  $('album-grade').innerHTML = CARTAS.map(c => (album.has(c.id)
    ? `<button type="button" data-id="${c.id}" aria-label="${c.nome}"><img loading="lazy" src="${c.imagem}" alt=""></button>`
    : '<span role="img" aria-label="Figurinha que falta">?</span>')).join('');
  abrirPainel('album');
}
$('album-grade').onclick = e => {
  const b = e.target.closest('button');
  if (b) abrirFicha(CARTAS.find(c => c.id === Number(b.dataset.id)));
};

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
  // A Super PANC vence as hortaliças comuns mesmo pesando menos: a coroa dela cai no prato e vira a balança
  async function coroaDaSuper(lado) {
    const img = new Image();
    img.src = imagemDoPoder('super');
    img.className = 'coroa-super';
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
  return { descer, subir, pesar, marcar, coroaDaSuper };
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

// Espera o tapa: um toque em qualquer lugar (ou a tecla Enter). É a hora de ler a lousa, então só bate sozinho depois de
// muito tempo, se ninguém estiver com uma ficha aberta.
function esperarToque(limite) {
  return new Promise(pronto => {
    const bafo = $('bafo'), desde = performance.now();
    let timer;
    const fim = () => { clearTimeout(timer); bafo.onpointerdown = bafo.onclick = null; bafo.hidden = true; pronto(); };
    const contar = () => { timer = setTimeout(() => (document.querySelector('dialog[open]') ? contar() : fim()), limite / ritmo); };
    contar();
    bafo.hidden = false;
    bafo.onpointerdown = bafo.onclick = () => { if (performance.now() - desde > 350 / ritmo) fim(); }; // (toque repetido não pula a lousa)
    bafo.focus({ preventScroll: true });
  });
}

// A lousa diz por que a carta ganhou, numa frase (a mesma explicação do jogo, de js/explicacao.js)
const emHTML = partes => partes.map(p => (typeof p === 'string' ? p : `<em>${p.destaque ?? p.superPanc}</em>`)).join('');
function mostrarLousa(r) {
  const { partes, notas } = explicarRodada(r, oponente.nome);
  const carta = r.vencedor === JOGADOR ? r.cartaJogador : r.cartaComputador;
  $('lousa-texto').innerHTML = emHTML(partes) + notas.map(n => `<span class="nota">${emHTML(n)}</span>`).join('');
  $('lousa-quem').setAttribute('aria-label', `Conhecer: ${carta.nome}`);
  $('lousa-quem').onclick = () => abrirFicha(carta);
  $('lousa').hidden = false;
  dizer(textoCorrido(partes));
  animar($('lousa'), [{ transform: 'translateY(60vh) rotate(6deg)' }, { transform: 'translateY(-8px) rotate(-1.5deg)', offset: 0.75 }, { transform: 'none' }], 380);
}
const guardarLousa = () => animar($('lousa'), [{ transform: 'translateY(70vh) rotate(-5deg)' }], 260, 'ease-in').then(() => { $('lousa').hidden = true; });

function tapa(pilha, extras, lado) {
  Barulho.tapa();
  tremer(0.35 + 0.1 * extras);
  Efeitos.poeira(pilha.x, pilha.y + M.ch * pilha.s * 0.4, 26, 1.6);
  cartaz('PÁ!', { x: pilha.x + M.letra * 2 * lado, y: pilha.y - M.letra * 1.6, ms: 420, tamanho: 1.7, giro: 9 });
}

// A sua mão vem de baixo, de fora da tela, e paira até o toque
async function bafoDoJogador(pilha, extras) {
  const mao = $('mao');
  mao.style.transformOrigin = '46% 12.4%'; // a palma
  mao.style.opacity = 1;
  mao.hidden = false;
  const t = (dy, s) => `translate(${pilha.x}px, ${pilha.y + dy}px) translate(-46%, -12.4%) scale(${s})`;
  const perto = M.ch * pilha.s * 0.5, longe = perto * 1.3; // paira abaixo das cartas, para elas aparecerem
  await animar(mao, [{ transform: t(M.H * 0.9, 1.1) }, { transform: t(perto, 1.1) }], 220);
  const paira = mao.animate([{ transform: t(perto, 1.1) }, { transform: t(longe, 1.2) }], { duration: 420 / ritmo, iterations: Infinity, direction: 'alternate', easing: 'ease-in-out' });
  const novidade = primeiraVez('bafo');
  const tirar = cartaz(novidade ? '<span><small>As cartas são suas!</small>Bata para pegar!</span>' : 'Bate!', { y: Math.max(pilha.y - M.ch * pilha.s * 0.5, M.emPe ? $('lousa').offsetTop + $('lousa').offsetHeight + M.letra * 0.8 : 0), classe: 'azul', tamanho: novidade ? 0.72 : 0.9 });
  await esperarToque(25000);
  tirar();
  guardarLousa();
  paira.cancel();
  await animar(mao, [{ transform: t(longe, 1.3) }, { transform: t(M.ch * pilha.s * 0.1, 1) }], 80, 'cubic-bezier(.7, 0, 1, .6)');
  tapa(pilha, extras, 1);
  await pausa(70);
  animar(mao, [{ transform: t(M.H * 0.9, 1.1) }], 420, 'ease-in').then(() => { mao.hidden = true; });
}

// O rival bate com o próprio braço: ergue a mão, espera o toque e desce. Seu Zé dá um tapão; Dona Cida, um toque de um dedo.
async function bafoDoRival(pilha, extras) {
  const { ele } = oponente;
  rival.erguer();
  const tirar = cartaz(primeiraVez('bafoDele') ? `<span><small>Desta vez, ${ele} leva</small>Deixa ${ele} bater!</span>` : `Deixa ${ele} bater!`,
    { x: M.emPe ? M.W / 2 : M.W * 0.79, y: M.H - M.letra * 1.3, classe: 'azul', tamanho: 0.7 });
  await esperarToque(25000);
  tirar();
  guardarLousa();
  await rival.bater(pilha);
  if (oponente.id === 'seu-ze') {
    tapa(pilha, extras, -1);
    await pausa(110);
  } else {
    Barulho.sino();
    Efeitos.nova({ forma: 'onda', x: pilha.x, y: pilha.y, raio: M.ch * pilha.s * 0.6, tam: 4, vida: 0.45, cor: '#FFE14D' });
    cartaz('Tic!', { x: pilha.x - M.letra * 2, y: pilha.y - M.letra * 1.4, ms: 420, tamanho: 1, giro: -6 });
    await pausa(260); // por um instante, parece que não vai dar certo
  }
  rival.recolher();
}

// As cartas da cesta, abertas como um leque na mão de quem as tira
const leque = (els, i) => (i - (els.length - 1) / 2) * Math.min(70, 220 / els.length);

// Você ganhou o que estava na cesta: a sua mão entra nela e sai com as cartas
async function tirarDaCesta(els, destino) {
  const mao = $('mao'), s0 = M.cesta.l * 0.4 / M.cw, boca = M.cesta.y - M.cesta.a * 0.6, curva = 'cubic-bezier(.4, 0, .3, 1)';
  const t = (y, s) => `translate(${M.cesta.x}px, ${y}px) translate(-46%, -12.4%) scale(${s})`;
  const pose = (i, y, s) => transformar({ x: M.cesta.x + leque(els, i) * s, y, s, r: leque(els, i) * 0.12 });
  mao.style.transformOrigin = '46% 12.4%';
  mao.style.opacity = 1;
  mao.hidden = false;
  await animar(mao, [{ transform: t(M.H * 1.3, 1) }, { transform: t(boca, 0.7) }], 340, curva);
  mao.src = 'img/duelo/mao-jogador-segura.webp';
  Sons.tocar('cesta');
  $('cesta').classList.add('vazia');
  els.forEach((el, i) => { el.style.transform = pose(i, boca - M.ch * s0 * 0.3, s0); el.style.opacity = ''; });
  await pausa(90);
  const fim = destino.y + M.ch * destino.s * 0.3;
  await Promise.all([
    animar(mao, [{ transform: t(boca - M.cesta.a * 0.5, 0.75), offset: 0.3 }, { transform: t(fim, 1) }], 520, curva),
    ...els.map((el, i) => animar(el, [{ transform: pose(i, boca - M.cesta.a * 0.5 - M.ch * s0 * 0.3, s0), offset: 0.3 }, { transform: pose(i, destino.y, destino.s) }], 520, curva)),
  ]);
  mao.src = 'img/duelo/mao-jogador.webp';
  animar(mao, [{ transform: t(M.H * 1.3, 1) }], 260, 'ease-in').then(() => { mao.hidden = true; });
}

async function baterBafo(r) {
  const ganhei = r.vencedor === JOGADOR, extras = [];
  for (let i = 2; i < r.cartasGanhas.length; i++) { // as que estavam na cesta
    const el = criarCarta(r.vencedor, r.cartasGanhas[i]);
    el.style.opacity = 0;
    extras.push(el);
  }
  if (extras.length) { // quem ganhou tira as cartas com a mão, e o rival guarda a cesta no chão
    const pilha = poseDaCarta(JOGADOR, 'pilha'), espera = { ...pilha, y: M.emPe ? pilha.y : M.H - M.ch * pilha.s * 0.1 }; // (mais embaixo, para a cesta aparecer)
    await (ganhei ? tirarDaCesta : rival.tirarDaCesta)(extras, espera);
    await rival.guardarCesta();
    rival.mudar(ganhei ? 'frustrado' : oponente.vitoria);
  }
  const todas = [cartas[COMPUTADOR].el, ...extras, cartas[JOGADOR].el], pilha = poseDaCarta(JOGADOR, 'pilha');
  Sons.tocar('virar');
  await Promise.all(todas.map((el, i) => {
    el.classList.add('virada');
    return animar(el, [{ transform: transformar({ ...pilha, x: pilha.x + entre(-9, 9), y: pilha.y - i * 4, r: entre(-11, 11) }) }], 360, 'cubic-bezier(.3, .8, .4, 1)');
  }));
  mostrarLousa(r);
  await (ganhei ? bafoDoJogador : bafoDoRival)(pilha, extras.length);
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
  if ($('cesta').hidden) await rival.buscarCesta(); // (em dois empates seguidos, ela já está na banca)
  const { x, y, l, a } = M.cesta;
  await Promise.all(LADOS.map(async (lado, i) => {
    const { el } = cartas[lado];
    el.classList.add('virada');
    await pausa(i * 120);
    await animar(el, [{ transform: transformar({ x, y: y - a * 1.5, s: l * 0.4 / M.cw, r: 0 }) }, { transform: transformar({ x, y: y - a * 0.55, s: l * 0.36 / M.cw, r: 8 }) }], 480, 'ease-in-out');
    el.remove();
    $('cesta').classList.remove('vazia');
    Sons.tocar('cesta');
  }));
}

// ---------- placar da feira ----------

const VARAL = 10; // bandeirinhas
const contagem = {};

// Cada monte é uma pilha de cartas deitadas: a altura mostra quantas são
const GROSSURA = 0.022; // de cada carta, em relação à largura do monte
function topoDoMonte(lado) { // o meio da carta de cima
  const { x, y, l } = M.montes[lado];
  return { x, y: y - l * (0.52 + GROSSURA * contagem[lado]) };
}
function empilhar(lado) {
  const pilha = $(`monte-${lado}`).firstElementChild, bagunca = lado === JOGADOR ? 2 : oponente.id === 'seu-ze' ? 8 : 0; // (o da Dona Cida é retinho)
  while (pilha.children.length > contagem[lado]) pilha.lastChild.remove();
  while (pilha.children.length < contagem[lado]) {
    const c = new Image();
    c.alt = '';
    c.decoding = 'sync';
    c.src = 'img/duelo/carta-deitada.webp';
    c.style.cssText = `--i: ${pilha.children.length}; transform: translateX(${entre(-bagunca, bagunca) * 0.6}%) rotate(${entre(-bagunca, bagunca)}deg)`;
    pilha.appendChild(c);
  }
}
function contarMontes(mais = {}) {
  for (const lado of LADOS) {
    if (!mais[lado]) continue;
    contagem[lado] += mais[lado];
    empilhar(lado);
    const n = $(`monte-${lado}`).querySelector('b');
    n.textContent = contagem[lado];
    n.animate([{ transform: 'scale(1)' }, { transform: 'scale(1.35) rotate(8deg)' }, { transform: 'scale(1)' }], { duration: 220 / ritmo });
  }

}

const bandeirinha = rodada => $('bandeirinhas').children[(rodada - 1) % VARAL]; // (no modo sem limite, o varal recomeça)
function pintarBandeirinha(rodada, vencedor) {
  const b = bandeirinha(rodada);
  b.className = vencedor;
  b.animate([{ transform: 'scale(2.6) rotate(-20deg)' }, { transform: 'scale(.9)' }, { transform: 'none' }], { duration: 380 / ritmo, easing: 'ease-out' });
}

// ---------- a rodada ----------

let estado = null, rodando = false, seguidas = { lado: null, n: 0 };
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

// Na sua vez: os atributos da carta, o "?" da ficha e a mão
async function escolhaDoJogador() {
  const { el, carta } = cartas[JOGADOR];
  rival.mudar('neutro');
  const botoes = [...el.querySelectorAll('.faixa')];
  const quem = document.createElement('button');
  quem.type = 'button';
  quem.className = 'quem';
  quem.textContent = '?';
  quem.setAttribute('aria-label', `Conhecer: ${carta.nome}`);
  quem.onclick = () => abrirFicha(carta);
  el.appendChild(quem);
  animar(quem, [{ transform: 'scale(0) rotate(-90deg)' }, { transform: 'scale(1.3) rotate(10deg)', offset: 0.7 }, { transform: 'none' }], 300);
  el.classList.add('de-escolher');
  dizer('Sua vez. Escolha um atributo da sua carta.');
  let tirar = () => {};
  if (primeiraVez('escolha')) {
    tirar = cartaz(`<span><small>Escolha o seu</small>Número mais forte!<small>${estrelasDe(3)} = número alto</small></span>`, { y: alturaDoCartaz(), tamanho: 0.72, giro: -2 });
    const chave = CARTAS_DA_AULA[carta.nome];
    Dedo.demonstrar(botoes, botoes.find(b => b.dataset.chave === chave) || botoes[0]);
    el.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') Dedo.seguir(e); }, { once: true });
  } else {
    Dedo.seguir();
    if (estado.rodada > 1 && seguidas.lado === JOGADOR && primeiraVez('suaVez')) tirar = cartaz('<span><small>Você ganhou,</small>Você escolhe!</span>', { y: alturaDoCartaz(), tamanho: 0.8 });
  }
  const chave = await escolherUm(botoes.map(b => [b, b.dataset.chave]));
  Dedo.guardar();
  tirar();
  quem.remove();
  el.classList.remove('de-escolher');
  Sons.tocar('clique');
  marcarAtributo(JOGADOR, chave);
  return chave;
}

// Na vez do rival, ele põe o cartaz do atributo na banca
async function vezDoRival() {
  rival.mudar('pensando');
  if (primeiraVez('vezDele')) {
    const tirar = cartaz(`<span><small>${oponente.ele === 'ele' ? 'Ele' : 'Ela'} ganhou,</small>${oponente.ele} escolhe!</span>`, { y: alturaDoCartaz(), tamanho: 0.8 });
    await pausa(1900);
    await tirar();
  } else await pausa(700);
  const chave = escolherAtributo(cartaDoTopo(estado, COMPUTADOR), oponente.dificuldade);
  const nome = nomeCurto(ATRIBUTOS.find(a => a.chave === chave));
  rival.mudar('neutro');
  rival.pular();
  Sons.tocar('madeira');
  cartaz(`<img src="${imagemDoPoder(chave)}" class="${chave}" alt=""><span><small>${oponente.nome} escolheu</small>${nome}!</span>`, { y: alturaDoCartaz(), ms: 1400, tamanho: 1.05, giro: 3, classe: 'pergunta' });
  marcarAtributo(JOGADOR, chave);
  dizer(`${oponente.nome} escolheu ${nome}.`);
  await pausa(1300); // dá tempo de achar o número na sua carta
  return chave;
}

const adiantar = carta => [carta.mascote, carta.mascoteVitoria, carta.mascoteDerrota, carta.imagemLimpa].forEach(src => { new Image().src = src; });

async function rodada() {
  const n = estado.rodada, minhaVez = estado.vez === JOGADOR;
  const topo = { [JOGADOR]: cartaDoTopo(estado, JOGADOR), [COMPUTADOR]: cartaDoTopo(estado, COMPUTADOR) };
  for (const lado of LADOS) { adiantar(topo[lado]); if (estado.maos[lado][1]) adiantar(estado.maos[lado][1]); }
  const limite = MODOS[modo].limiteRodadas;
  if (n > 1 && n % VARAL === 1) montarBandeirinhas();
  bandeirinha(n).className = 'agora';
  // o dia passa junto com a partida (sem limite de rodadas, conforme as cartas de alguém vão acabando)
  palco.style.setProperty('--tarde', limite ? (n - 1) / (limite - 1) : 1 - Math.min(estado.maos[JOGADOR].length, estado.maos[COMPUTADOR].length, 16) / 16);
  if (n === limite - 1) { cartaz('Hora da xepa!', { y: alturaDoCartaz(), ms: 1300, tamanho: 1.3 }); Sons.tocar('apito'); await pausa(900); }

  // cada um tira a carta de cima do seu monte: a sua vem para perto de você; a do rival, para a mão dele
  $('atores').textContent = '';
  delete cartas[COMPUTADOR];
  const comprou = rival.comprar();
  cartas[JOGADOR] = { el: criarCarta(JOGADOR, topo[JOGADOR]), carta: topo[JOGADOR], momento: 'monte' };
  cartas[JOGADOR].el.style.transform = transformar(poseDaCarta(JOGADOR, 'monte'));
  contarMontes({ [JOGADOR]: -1 });
  Sons.tocar('virar');
  const chegou = moverCarta(JOGADOR, 'escolha', 460);
  await pausa(180);
  cartas[JOGADOR].el.classList.remove('virada');
  if (topo[JOGADOR].superTrunfo) { Musica.mudarTema('magia'); Sons.tocar('superTrunfo'); }
  await Promise.all([chegou, comprou]);

  const r = jogarRodada(estado, minhaVez ? await escolhaDoJogador() : await vezDoRival());
  seguidas = r.vencedor === seguidas.lado ? { lado: r.vencedor, n: seguidas.n + 1 } : { lado: r.vencedor, n: 1 };

  // quem escolheu joga primeiro. Só quando a carta bate na banca o mascote salta dela: antes, ninguém sabe a carta do outro
  // a mania da Dona Cida: na primeira rodada ela ajusta a carta dela com o dedo, e de três em três endireita a sua
  const cida = oponente.id === 'dona-cida', endireita = cida && n % 3 === 1;
  const entraram = [];
  const sair = lado => {
    marcarAtributo(lado, r.atributo);
    atores[lado] = criarAtor(lado, topo[lado]);
    if (topo[lado].superTrunfo) { Musica.mudarTema('magia'); if (lado === COMPUTADOR) Sons.tocar('superTrunfo'); Efeitos.explosao(M.x[lado], centro(lado).y, 0.5, CORES.super); }
    entraram.push(entrarEmCena(lado));
  };
  const jogadas = {
    async [JOGADOR]() {
      if (endireita) cartas[JOGADOR].torto = entre(5, 8) * (Math.random() < 0.5 ? -1 : 1);
      await baterCarta(JOGADOR);
    },
    [COMPUTADOR]: () => rival.jogar(topo[COMPUTADOR], cida && n === 1),
  };
  if (!minhaVez && M.emPe) await moverCarta(JOGADOR, 'duelo', 260); // (em pé, a sua carta está no caminho da dele)
  for (const lado of minhaVez ? [JOGADOR, COMPUTADOR] : [COMPUTADOR, JOGADOR]) { await jogadas[lado](); sair(lado); await pausa(minhaVez ? 60 : 160); }
  if (endireita) await rival.endireitar();
  await Promise.all(entraram);
  for (const lado of LADOS) cartas[lado].el.classList.add('resolvida');
  await pausa(200);

  // a balança pesa
  let tirarRegra = primeiraVez('balanca') ? cartaz('Quem tem mais, ganha!', { y: alturaDoCartaz(), tamanho: 0.72 }) : null;
  await Balanca.descer();
  await Balanca.pesar({ [JOGADOR]: r.cartaJogador.valores[r.atributo], [COMPUTADOR]: r.cartaComputador.valores[r.atributo] }, r.atributo);
  await pausa(420);
  if (r.motivo === 'superTrunfo') {
    tirarRegra?.(); // (a Super PANC é justamente a exceção)
    tirarRegra = null;
    await Balanca.coroaDaSuper(r.vencedor);
    if (primeiraVez('super')) { cartaz('<span><small>Super PANC vence</small>Hortaliça comum!</span>', { y: alturaDoCartaz(), ms: 1500, tamanho: 0.8, classe: 'ouro' }); await pausa(1500); }
  }
  Balanca.marcar(r.vencedor);
  Sons.tocar('madeira');
  await pausa(480);
  tirarRegra?.();
  await Balanca.subir();
  const evento = eventoDaRodada(r, seguidas.n);
  dizer(r.vencedor === EMPATE ? 'Empatou!' : r.vencedor === JOGADOR ? 'Você ganhou a rodada!' : `${oponente.nome} ganhou a rodada.`);

  if (r.vencedor === EMPATE) {
    await trombada();
    if (!estado.fim) locutor(NARRADOR, evento, r.atributo);
    pintarBandeirinha(n, EMPATE);
    await pausa(250);
    if (primeiraVez('empate')) { cartaz('<span><small>Quem ganhar a próxima</small>Leva tudo!</span>', { y: alturaDoCartaz(), ms: 2000, tamanho: 0.8 }); await Promise.all([guardarNaCesta(), pausa(1900)]); }
    else await guardarNaCesta();
  } else {
    await duelo(r);
    const ganhei = r.vencedor === JOGADOR;
    rival.mudar(ganhei ? 'frustrado' : oponente.vitoria);
    if (!ganhei) rival.pular(3);
    Sons.tocar(ganhei ? 'vitoria' : 'decepcao');
    if (!estado.fim) locutor(NARRADOR, evento, r.atributo);
    pintarBandeirinha(n, r.vencedor);
    await pausa(350);
    await baterBafo(r);
    if (ganhei) colarNoAlbum(r.cartasGanhas);
  }
  if (r.motivo === 'superTrunfo' || topo[JOGADOR].superTrunfo || topo[COMPUTADOR].superTrunfo) Musica.mudarTema('samba');
  rival.mudar('neutro');
  await Promise.all(LADOS.map(async (lado, i) => { // pulam para fora da banca
    await pausa(i * 60);
    await saltar(atores[lado], { x: 0, y: 0 }, { x: (lado === JOGADOR ? -1 : 1) * M.W * 0.5, y: M.mascote * 0.3 }, M.mascote * 0.6, 300);
  }));
  $('atores').textContent = '';
}

async function partida({ comAula }) {
  if (rodando) return;
  rodando = true;
  ensinando = comAula;
  explicadas.clear();
  Sons.liberarAudio();
  Musica.tocar();
  Musica.mudarNivel('jogo');
  Musica.mudarTema('samba');
  for (const id of ['abertura', 'rivais', 'fim', 'cesta']) $(id).hidden = true;
  $('atores').textContent = '';
  $('rival').hidden = false;
  rival.vestir();
  estado = novaPartida(CARTAS, modo);
  if (ensinando) prepararAula(estado);
  seguidas = { lado: null, n: 0 };
  for (const lado of LADOS) { contagem[lado] = 0; empilhar(lado); contarMontes({ [lado]: estado.maos[lado].length }); $(`monte-${lado}`).hidden = false; }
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
    [COMPUTADOR]: [`${oponente.nome} ganhou!`, 'fimDerrota', 'fim_derrota', 'comemorando'],
    [EMPATE]: ['Empatou!', 'fimEmpate', 'fim_empate', 'neutro'],
  }[campeao];
  rival.mudar(cara);
  if (campeao === COMPUTADOR) rival.pular(5);
  Sons.tocar(som);
  locutor(NARRADOR, evento);
  $('fim-titulo').textContent = titulo;
  dizer(titulo);
  // dois mascotes do monte de quem ganhou comemoram na banca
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
  $('bandeirinhas').innerHTML = Array.from({ length: VARAL }, (_, i) => `<i style="--i:${i}"></i>`).join('');
}

// ---------- começo ----------

function abrirInicio() {
  for (const id of ['fim', 'rivais', 'cesta', 'monte-jogador', 'monte-computador']) $(id).hidden = true;
  $('abertura').hidden = $('rival').hidden = false;
  palco.style.setProperty('--tarde', 0);
  montarBandeirinhas();
  contarAlbum();
  rival.vestir();
  rival.segurar(true);
  rival.mudar('neutro');
  $('atores').textContent = '';
  LADOS.forEach((lado, i) => { atores[lado] = criarAtor(lado, CARTAS[(Math.floor(Math.random() * 16)) * 2 + i]); }); // dois atletas na banca
}
function escolherRival() {
  Sons.liberarAudio();
  Sons.tocar('clique');
  $('abertura').hidden = $('rival').hidden = true;
  $('atores').textContent = '';
  $('rivais').hidden = false;
}
$('jogar').onclick = escolherRival;
$('abrir-album').onclick = abrirAlbum;
$('abrir-regras').onclick = () => abrirPainel('regras');
for (const b of document.querySelectorAll('.rival-opcao')) {
  const img = b.querySelector('img'), cara = e => () => { img.src = `img/rivais/${b.dataset.rival}-${e}.webp`; };
  b.onpointerenter = b.onfocus = cara('comemorando');
  b.onpointerleave = b.onblur = cara('neutro');
  b.onclick = () => { oponente = RIVAIS[b.dataset.rival]; partida({ comAula: true }); };
}
for (const b of document.querySelectorAll('.modos button')) {
  b.onclick = () => {
    modo = b.dataset.modo;
    Sons.tocar('clique');
    document.querySelectorAll('.modos button').forEach(x => x.setAttribute('aria-pressed', x === b));
  };
}
$('de-novo').onclick = () => partida({ comAula: false });
$('voltar').onclick = () => { if (!rodando) abrirInicio(); };
$('som').onclick = () => {
  const ligar = $('som').getAttribute('aria-pressed') !== 'true';
  $('som').setAttribute('aria-pressed', ligar);
  Sons.ligado = Sons.vozLigada = Musica.ligada = ligar;
};
Sons.aoFalar = Musica.abafar;
Musica.volume = 0.7;
addEventListener('resize', medir);
medir();
abrirInicio();
const adiantarImagens = nomes => nomes.forEach(n => { new Image().src = `img/duelo/${n}.webp`; });
adiantarImagens(['musculo', 'raio', 'chama', 'vassoura', 'estrela', 'coroa', 'lousa', 'mao-jogador', 'mao-jogador-segura', 'mao-aponta', 'carta-mao', 'carta-deitada']);
for (const { id } of Object.values(RIVAIS)) adiantarImagens(['braco', 'antebraco', 'junta', 'mao-segura', 'mao-aberta', 'pensando', 'comemorando', 'frustrado'].map(p => `${id}-${p}`));
adiantarImagens(['mao-aponta', 'mao-lapis', 'olhar'].map(p => `dona-cida-${p}`));
