// Explicação de cada rodada, para a tela "Por que ganhou?" que aparece depois da comparação dos valores.
// Sem DOM, para poder ser testado com node. O texto vem em partes: strings, { destaque } (o que vai em negrito)
// e { superPanc } (o nome "Super PANC", que brilha em qualquer texto do jogo).
// Usa JOGADOR, COMPUTADOR e EMPATE de js/jogo.js.

// Cartas e esportes no feminino ("a Couve", "da Natação"); os outros são masculinos ("o Caruru", "do Funcional").
const CARTAS_FEMININAS = new Set([
  'Couve', 'Alface', 'Abobrinha', 'Chicória', 'Rúcula', 'Cebolinha', 'Salsa',
  'Serralha', 'Maria-gorda', 'Beldroega', 'Ora-pro-nóbis', 'Capuchinha', 'Bertalha', 'Taioba', 'Vinagreira', 'Azedinha',
]);
const ESPORTES_FEMININOS = new Set(['Natação', 'Capoeira', 'Zumba', 'Musculação', 'Yoga']);

const NOME_NA_FRASE = { proteina: 'proteína', carboidrato: 'carboidrato', fibras: 'fibras', calorias: 'calorias gastas' };

const FEMININO = { o: 'a', O: 'A', do: 'da', ele: 'ela' };
const MASCULINO = { o: 'o', O: 'O', do: 'do', ele: 'ele' };
const generoDaCarta = carta => (CARTAS_FEMININAS.has(carta.nome) ? FEMININO : MASCULINO);
const generoDoEsporte = esporte => (ESPORTES_FEMININOS.has(esporte) ? FEMININO : MASCULINO);

const numero = n => n.toLocaleString('pt-BR');
// "1,08 grama", "2,07 gramas": o plural começa no 2
const gramas = n => `${numero(n)} ${n >= 2 ? 'gramas' : 'grama'}`;
const calorias = n => `${numero(n)} calorias`;
const destaque = texto => ({ destaque: texto });

// Separa um texto qualquer em partes, com cada "Super PANC" (ou "Super PANCs") numa parte { superPanc }.
function marcarSuperPanc(texto) {
  return texto.split(/(Super PANCs?)/i).filter(Boolean).map(parte => (/^Super PANCs?$/i.test(parte) ? { superPanc: parte } : parte));
}

// As frases são curtas de propósito: só o valor de quem ganhou. O resto (o valor da outra carta, o tipo da
// planta) a pessoa vê nas cartas ao lado e nas fichas.

// "O Caruru tem 5,58 gramas de proteína a cada 100 gramas!"
function porNutriente(vencedora, chave) {
  return [
    `${generoDaCarta(vencedora).O} `, destaque(vencedora.nome),
    ' tem ', destaque(`${gramas(vencedora.valores[chave])} de ${NOME_NA_FRASE[chave]}`), ' a cada 100 gramas!',
  ];
}

// Calorias gastas são do esporte da carta, numa hora de treino: "O Funcional gasta 700 calorias a cada hora!"
function porCalorias(vencedora, perdedora) {
  const esporte = generoDoEsporte(vencedora.esporte);
  const gasta = [' gasta ', destaque(calorias(vencedora.valores.calorias)), ' a cada hora!'];
  if (vencedora.esporte === perdedora.esporte) {
    // o mesmo esporte com valores diferentes (a Zumba, como está nas cartas impressas): diz de qual carta é
    return [`Na carta ${generoDaCarta(vencedora).do} `, destaque(vencedora.nome), `, ${esporte.o} ${vencedora.esporte}`, ...gasta];
  }
  return [`${esporte.O} `, destaque(vencedora.esporte), ...gasta];
}

// "A Ora-pro-nóbis é a Super PANC: ela vence qualquer hortaliça comum!"
function porSuperPanc(vencedora) {
  const g = generoDaCarta(vencedora);
  return [`${g.O} `, destaque(vencedora.nome), ' é a ', { superPanc: 'Super PANC' }, `: ${g.ele} vence qualquer hortaliça comum!`];
}

function porEmpate(a, b, chave) {
  if (chave === 'calorias') {
    const valor = destaque(calorias(a.valores.calorias));
    if (a.esporte === b.esporte) {
      return [`${generoDoEsporte(a.esporte).O} `, destaque(a.esporte), ' das duas cartas gasta ', valor, ' a cada hora!'];
    }
    return [
      `${generoDoEsporte(a.esporte).O} `, destaque(a.esporte), ` e ${generoDoEsporte(b.esporte).o} `, destaque(b.esporte),
      ' gastam ', valor, ' a cada hora!',
    ];
  }
  return [
    `${generoDaCarta(a).O} `, destaque(a.nome), ` e ${generoDaCarta(b).o} `, destaque(b.nome),
    ' têm ', destaque(`${gramas(a.valores[chave])} de ${NOME_NA_FRASE[chave]}`), ' a cada 100 gramas!',
  ];
}

// Explica a rodada "r" (o resumo devolvido por jogarRodada). "nomeRival": "Seu Zé" ou "Dona Cida".
// Devolve { resultado, escolha, pergunta, partes, notas }: "partes" é a frase principal e "notas", frases extras
// (a cesta do empate, a Super PANC contra outra PANC), cada uma também em partes.
function explicarRodada(r, nomeRival) {
  const quem = lado => (lado === JOGADOR ? 'Você' : nomeRival);
  const resultado = r.vencedor === EMPATE ? 'Empate!' : `${quem(r.vencedor)} leva!`;
  const escolha = `${quem(r.escolheu)} escolheu ${NOME_NA_FRASE[r.atributo]}`;
  const notas = [];
  let pergunta;
  let partes;

  if (r.vencedor === EMPATE) {
    pergunta = 'Por que deu empate?';
    partes = porEmpate(r.cartaJogador, r.cartaComputador, r.atributo);
    notas.push(['As duas cartas vão para a ', destaque('cesta do empate'), ': quem vencer a próxima rodada leva tudo!']);
  } else {
    const [vencedora, perdedora] = r.vencedor === JOGADOR ? [r.cartaJogador, r.cartaComputador] : [r.cartaComputador, r.cartaJogador];
    pergunta = `Por que ${generoDaCarta(vencedora).o} ${vencedora.nome} ganhou?`;
    partes = r.motivo === 'superTrunfo' ? porSuperPanc(vencedora)
      : r.atributo === 'calorias' ? porCalorias(vencedora, perdedora)
      : porNutriente(vencedora, r.atributo);
    const daCesta = r.cartasGanhas.length - 2;
    if (daCesta > 0) {
      notas.push([`${quem(r.vencedor)} ainda leva `, destaque(`${daCesta} ${daCesta === 1 ? 'carta' : 'cartas'} da cesta do empate`), '!']);
    }
  }
  // a Super PANC só vence direto as hortaliças comuns: contra outra PANC, vale o número
  if (r.motivo === 'atributo' && (r.cartaJogador.superTrunfo || r.cartaComputador.superTrunfo)) {
    notas.push(marcarSuperPanc('A Ora-pro-nóbis é a Super PANC, mas contra outra PANC vale o atributo.'));
  }
  return { resultado, escolha, pergunta, partes, notas };
}

// A explicação em texto corrido (para leitores de tela e para os testes).
const textoCorrido = partes => partes.map(p => (typeof p === 'string' ? p : p.destaque ?? p.superPanc)).join('');

if (typeof module !== 'undefined') {
  module.exports = { CARTAS_FEMININAS, ESPORTES_FEMININOS, explicarRodada, textoCorrido, marcarSuperPanc };
}
