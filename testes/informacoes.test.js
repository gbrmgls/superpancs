// Testes das fichas "Conheça a planta" e "Conheça o esporte". Rodar com: node --test testes/*.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const { CARTAS, ATRIBUTOS } = require('../js/cartas.js');
const { JOGADOR, COMPUTADOR, EMPATE } = require('../js/jogo.js');
Object.assign(globalThis, { JOGADOR, COMPUTADOR, EMPATE });
const { CARTAS_FEMININAS } = require('../js/explicacao.js');
const { CURIOSIDADES } = require('../js/album.js');
// no navegador, estes vêm dos <script> de cartas.js, explicacao.js e album.js
Object.assign(globalThis, { ATRIBUTOS, CARTAS_FEMININAS, CURIOSIDADES });
const { ESPORTES, fichaDaPlanta, fichaDoEsporte } = require('../js/informacoes.js');

const carta = nome => CARTAS.find(c => c.nome === nome);

test('todo esporte das cartas tem descrição e curiosidade, e não sobra esporte sem carta', () => {
  const esportes = new Set(CARTAS.map(c => c.esporte));
  for (const esporte of esportes) {
    assert.ok(ESPORTES[esporte]?.descricao, `sem descrição: ${esporte}`);
    assert.ok(ESPORTES[esporte]?.curiosidade, `sem curiosidade: ${esporte}`);
  }
  assert.deepEqual(Object.keys(ESPORTES).sort(), [...esportes].sort());
});

test('ficha da planta: tipo, os três nutrientes com estrelas e a curiosidade do álbum', () => {
  const jambu = fichaDaPlanta(carta('Jambu'));
  assert.equal(jambu.titulo, 'Jambu');
  assert.equal(jambu.tipoNome, 'PANC');
  assert.equal(jambu.tabela, 'Em 100 gramas de Jambu');
  assert.deepEqual(jambu.linhas.map(l => [l.nome, l.valor, l.estrelas, l.nivel]), [
    ['Proteína', '3,85 g', 3, 'alto'],
    ['Carboidrato', '4,37 g', 2, 'médio'],
    ['Fibras', '6,53 g', 2, 'médio'],
  ]);
  assert.equal(jambu.curiosidade, CURIOSIDADES[29]);
  assert.equal(fichaDaPlanta(carta('Couve')).tipoNome, 'Hortaliça comum');
  assert.equal(fichaDaPlanta(carta('Ora-pro-nóbis')).tipoNome, 'Super PANC');
  for (const c of CARTAS) assert.ok(fichaDaPlanta(c).curiosidade, `sem curiosidade: ${c.nome}`);
});

test('ficha do esporte: calorias da própria carta (a Zumba muda de carta para carta)', () => {
  const cebolinha = fichaDoEsporte(carta('Cebolinha'));
  const peixinho = fichaDoEsporte(carta('Peixinho-da-horta'));
  assert.equal(cebolinha.titulo, 'Zumba');
  assert.equal(cebolinha.tabela, 'Na carta da Cebolinha');
  assert.equal(peixinho.tabela, 'Na carta do Peixinho-da-horta');
  assert.equal(cebolinha.linhas[0].valor, '850 kcal em 1 hora');
  assert.equal(peixinho.linhas[0].valor, '450 kcal em 1 hora');
  assert.deepEqual([cebolinha.linhas[0].estrelas, peixinho.linhas[0].estrelas], [3, 2]);
});
