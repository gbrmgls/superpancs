// Testes da explicação de cada rodada e das estrelas das cartas. Rodar com: node --test testes/*.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const { CARTAS, ATRIBUTOS } = require('../js/cartas.js');
const { JOGADOR, COMPUTADOR, EMPATE } = require('../js/jogo.js');
// no navegador, estes vêm do <script> de jogo.js
Object.assign(globalThis, { JOGADOR, COMPUTADOR, EMPATE });
const { CARTAS_FEMININAS, ESPORTES_FEMININOS, explicarRodada, textoCorrido, marcarSuperPanc } = require('../js/explicacao.js');

const carta = nome => CARTAS.find(c => c.nome === nome);

// Uma rodada como as que jogarRodada devolve (só os campos que a explicação usa).
function rodada({ jogador, rival, atributo, vencedor, motivo = 'atributo', escolheu = JOGADOR, daCesta = 0 }) {
  const cartaJogador = carta(jogador);
  const cartaComputador = carta(rival);
  const ganhas = vencedor === EMPATE ? [] : [cartaJogador, cartaComputador, ...CARTAS.slice(0, daCesta)];
  return { atributo, vencedor, motivo, escolheu, cartaJogador, cartaComputador, cartasGanhas: ganhas };
}

const explicar = r => {
  const e = explicarRodada(r, 'Seu Zé');
  return { ...e, frase: textoCorrido(e.partes), notas: e.notas.map(textoCorrido) };
};

test('estrelas: de 1 a 3, e mais estrelas nunca perdem no número para menos estrelas', () => {
  for (const { chave } of ATRIBUTOS) {
    for (const a of CARTAS) {
      assert.ok([1, 2, 3].includes(a.estrelas[chave]), `${a.nome}: ${chave}`);
      for (const b of CARTAS) {
        if (a.valores[chave] > b.valores[chave]) {
          assert.ok(a.estrelas[chave] >= b.estrelas[chave], `${chave}: ${a.nome} (${a.valores[chave]}) tem menos estrelas que ${b.nome} (${b.valores[chave]})`);
        }
      }
    }
  }
});

test('todas as cartas e esportes entram nas frases com o artigo certo', () => {
  const nomes = new Set(CARTAS.map(c => c.nome));
  const esportes = new Set(CARTAS.map(c => c.esporte));
  for (const nome of CARTAS_FEMININAS) assert.ok(nomes.has(nome), `carta desconhecida: ${nome}`);
  for (const esporte of ESPORTES_FEMININOS) assert.ok(esportes.has(esporte), `esporte desconhecido: ${esporte}`);
  assert.equal(CARTAS_FEMININAS.size, 16);
});

test('vitória por nutriente: valor das duas cartas, e a PANC explicada', () => {
  const e = explicar(rodada({ jogador: 'Azedinha', rival: 'Caruru', atributo: 'proteina', vencedor: COMPUTADOR, escolheu: COMPUTADOR }));
  assert.equal(e.resultado, 'Seu Zé leva!');
  assert.equal(e.escolha, 'Seu Zé escolheu proteína');
  assert.equal(e.pergunta, 'Por que o Caruru ganhou?');
  assert.equal(e.frase, 'O Caruru (planta alimentícia não convencional) tem 5,58 gramas de proteína a cada 100 gramas! ' +
    'Por isso ele ganhou da Azedinha, que tem 2,07 gramas de proteína.');
  assert.deepEqual(e.notas, []);
});

test('vitória por nutriente de uma hortaliça comum: sem o parêntese da PANC e com "grama" no singular abaixo de 2', () => {
  const e = explicar(rodada({ jogador: 'Couve', rival: 'Tomate', atributo: 'proteina', vencedor: JOGADOR }));
  assert.equal(e.resultado, 'Você leva!');
  assert.equal(e.escolha, 'Você escolheu proteína');
  assert.equal(e.pergunta, 'Por que a Couve ganhou?');
  assert.equal(e.frase, 'A Couve tem 2,87 gramas de proteína a cada 100 gramas! Por isso ela ganhou do Tomate, que tem 1,04 grama de proteína.');
});

test('vitória por calorias: explica pelo esporte da carta', () => {
  const e = explicar(rodada({ jogador: 'Caruru', rival: 'Azedinha', atributo: 'calorias', vencedor: JOGADOR }));
  assert.equal(e.escolha, 'Você escolheu calorias gastas');
  assert.equal(e.frase, 'O Funcional, esporte do Caruru, gasta 700 calorias a cada hora! ' +
    'Por isso ele ganhou do Pilates (esporte da Azedinha), que gasta 250 calorias.');
  const zumba = explicar(rodada({ jogador: 'Rúcula', rival: 'Peixinho-da-horta', atributo: 'calorias', vencedor: COMPUTADOR }));
  assert.equal(zumba.frase, 'A Zumba, esporte do Peixinho-da-horta, gasta 450 calorias a cada hora! ' +
    'Por isso ela ganhou do Futebol (esporte da Rúcula), que gasta 325 calorias.');
});

test('calorias com o mesmo esporte e valores diferentes (Zumba): fala de cada carta', () => {
  const e = explicar(rodada({ jogador: 'Cebolinha', rival: 'Peixinho-da-horta', atributo: 'calorias', vencedor: JOGADOR }));
  assert.equal(e.frase, 'Na carta da Cebolinha, a Zumba gasta 850 calorias a cada hora! ' +
    'Na carta do Peixinho-da-horta, gasta 450 calorias. Por isso a Cebolinha ganhou.');
});

test('empates: nutriente, mesmo esporte e esportes diferentes, sempre com a cesta', () => {
  const nutriente = explicar(rodada({ jogador: 'Espinafre', rival: 'Pequi', atributo: 'proteina', vencedor: EMPATE }));
  assert.equal(nutriente.resultado, 'Empate!');
  assert.equal(nutriente.pergunta, 'Por que deu empate?');
  assert.equal(nutriente.frase, 'O Espinafre e o Pequi têm 2,24 gramas de proteína a cada 100 gramas: o mesmo valor!');
  assert.deepEqual(nutriente.notas, ['As duas cartas vão para a cesta do empate: quem vencer a próxima rodada leva tudo!']);

  const mesmoEsporte = explicar(rodada({ jogador: 'Couve', rival: 'Jambu', atributo: 'calorias', vencedor: EMPATE }));
  assert.equal(mesmoEsporte.frase, 'As duas cartas têm o mesmo esporte: o Jiu-Jitsu, que gasta 850 calorias a cada hora!');

  const outroEsporte = explicar(rodada({ jogador: 'Abobrinha', rival: 'Alface', atributo: 'calorias', vencedor: EMPATE }));
  assert.equal(outroEsporte.frase, 'A Natação e o Basquete gastam 600 calorias a cada hora: o mesmo valor!');
});

test('Super PANC contra hortaliça comum', () => {
  const e = explicar(rodada({ jogador: 'Tomate', rival: 'Ora-pro-nóbis', atributo: 'carboidrato', vencedor: COMPUTADOR, motivo: 'superTrunfo' }));
  assert.equal(e.pergunta, 'Por que a Ora-pro-nóbis ganhou?');
  assert.equal(e.frase, 'A Ora-pro-nóbis é a Super PANC: ela vence qualquer hortaliça comum! E o Tomate é uma hortaliça comum.');
  assert.deepEqual(e.notas, []);
  // o nome "Super PANC" vem numa parte própria, para brilhar na tela
  assert.ok(e.partes.some(p => p.superPanc === 'Super PANC'));
});

test('Super PANC contra outra PANC: vale o atributo, e a nota explica', () => {
  const e = explicar(rodada({ jogador: 'Ora-pro-nóbis', rival: 'Caruru', atributo: 'fibras', vencedor: COMPUTADOR }));
  assert.match(e.frase, /^O Caruru \(planta alimentícia não convencional\) tem 7,38 gramas de fibras/);
  assert.deepEqual(e.notas, ['A Ora-pro-nóbis é a Super PANC, mas contra outra PANC vale o atributo.']);
});

test('quem leva a cesta do empate ganha uma nota com a quantidade de cartas', () => {
  const minha = explicar(rodada({ jogador: 'Caruru', rival: 'Azedinha', atributo: 'fibras', vencedor: JOGADOR, daCesta: 2 }));
  assert.deepEqual(minha.notas, ['Você ainda leva 2 cartas da cesta do empate!']);
  const dele = explicar(rodada({ jogador: 'Azedinha', rival: 'Caruru', atributo: 'fibras', vencedor: COMPUTADOR, daCesta: 1 }));
  assert.deepEqual(dele.notas, ['Seu Zé ainda leva 1 carta da cesta do empate!']);
});

test('"Super PANC" é separado em qualquer texto (para brilhar), inclusive no plural e em maiúsculas', () => {
  assert.deepEqual(marcarSuperPanc('Registro oficial: Super PANC a seu favor.'),
    ['Registro oficial: ', { superPanc: 'Super PANC' }, ' a seu favor.']);
  assert.deepEqual(marcarSuperPanc('PANC, PANC! Super PANCs!'), ['PANC, PANC! ', { superPanc: 'Super PANCs' }, '!']);
  assert.deepEqual(marcarSuperPanc('SUPER PANC'), [{ superPanc: 'SUPER PANC' }]);
  assert.deepEqual(marcarSuperPanc('Só PANC aqui.'), ['Só PANC aqui.']);
  const nota = explicar(rodada({ jogador: 'Ora-pro-nóbis', rival: 'Caruru', atributo: 'fibras', vencedor: COMPUTADOR }));
  assert.deepEqual(nota.notas, ['A Ora-pro-nóbis é a Super PANC, mas contra outra PANC vale o atributo.']);
});
