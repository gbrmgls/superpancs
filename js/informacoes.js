// Fichas "Conheça a planta" e "Conheça o esporte": tudo o que está escrito numa carta, explicado, com uma
// curiosidade. A curiosidade da planta é a mesma do álbum (CURIOSIDADES, em js/album.js); a do esporte fica
// aqui, em ESPORTES. Sem DOM, para poder ser testado com node (testes/informacoes.test.js).
// Usa ATRIBUTOS (js/cartas.js), CARTAS_FEMININAS (js/explicacao.js) e CURIOSIDADES (js/album.js). Os scripts do jogo dividem os nomes globais:
// por isso, nada de nomes genéricos aqui fora das funções.

// O que cada nutriente faz no corpo (as cartas dão quanto há em 100 gramas da planta).
const NUTRIENTES = {
  proteina: 'Ajuda a construir e a recuperar os músculos, por isso é importante para quem treina.',
  carboidrato: 'É o principal combustível do corpo: dá energia para os músculos e para o cérebro.',
  fibras: 'Ajudam o intestino a funcionar bem e dão sensação de saciedade.',
};

const CALORIAS = 'Calorias medem a energia que o corpo gasta. É o gasto aproximado de uma pessoa em 1 hora de treino: ' +
  'muda com o peso e com o ritmo de cada um.';

const TIPOS = {
  comum: { nome: 'Hortaliça comum', texto: 'Fácil de achar na feira e no mercado.' },
  panc: {
    nome: 'PANC',
    texto: 'Planta alimentícia não convencional: dá para comer, mas pouca gente conhece ou costuma comprar.',
  },
  super: {
    nome: 'Super PANC',
    texto: 'A carta mais especial do jogo: uma PANC que vence qualquer hortaliça comum. Contra outra PANC, vale o número.',
  },
};

// As estrelas da carta dizem se o valor é baixo, médio ou alto perto das outras cartas do jogo.
const NIVEIS = { 1: 'baixo', 2: 'médio', 3: 'alto' };
const LEGENDA_ESTRELAS = 'As estrelas comparam com as outras cartas do jogo: 1 é baixo, 2 é médio e 3 é alto.';

// O que é cada esporte das cartas e uma curiosidade sobre ele.
const ESPORTES = {
  'Jiu-Jitsu': {
    descricao: 'Luta de agarrar, quase toda no chão: vence quem imobiliza o adversário ou faz ele desistir com uma chave.',
    curiosidade: 'Veio do Japão, mas foi no Brasil, com a família Gracie, que ganhou o jeito brasileiro famoso no mundo todo.',
  },
  Basquete: {
    descricao: 'Dois times de 5 jogadores quicam e passam a bola com as mãos para acertar a cesta do outro time.',
    curiosidade: 'Foi inventado em 1891, nos Estados Unidos, e as primeiras cestas eram cestos de pêssego, com fundo!',
  },
  'Natação': {
    descricao: 'Nadar movimenta o corpo inteiro, e a água amortece o impacto nas articulações.',
    curiosidade: 'Nas competições há quatro estilos: crawl (o nado livre), costas, peito e borboleta.',
  },
  Capoeira: {
    descricao: 'Mistura de luta, dança e música, jogada em roda ao som do berimbau, do pandeiro e das palmas.',
    curiosidade: 'Nasceu no Brasil, criada por africanos escravizados e seus descendentes. A roda de capoeira é ' +
      'Patrimônio Cultural Imaterial da Humanidade.',
  },
  Futebol: {
    descricao: 'Dois times de 11 jogadores tentam fazer gol sem usar as mãos (só o goleiro pode, dentro da área).',
    curiosidade: 'É o esporte mais popular do mundo, e o Brasil é o único país que jogou todas as Copas do Mundo.',
  },
  Handebol: {
    descricao: 'Dois times de 7 jogadores (com o goleiro) passam a bola com as mãos e arremessam no gol.',
    curiosidade: 'Com a bola na mão, o jogador pode dar no máximo três passos; depois precisa quicar, passar ou arremessar.',
  },
  Zumba: {
    descricao: 'Aula de ginástica com passos de dança, ao som de ritmos latinos como salsa, merengue e reggaeton.',
    curiosidade: 'Nasceu na Colômbia, nos anos 1990, quando um professor esqueceu as músicas da aula e improvisou ' +
      'com as fitas de ritmos latinos que tinha.',
  },
  'Vôlei': {
    descricao: 'Dois times de 6 jogadores, separados por uma rede, não podem deixar a bola cair na própria quadra.',
    curiosidade: 'Cada time pode tocar na bola no máximo três vezes antes de mandá-la para o outro lado (o bloqueio não conta).',
  },
  Yoga: {
    descricao: 'Prática que une posturas, respiração e relaxamento, para ganhar força, equilíbrio e flexibilidade.',
    curiosidade: 'Surgiu na Índia, há milhares de anos. Muitas posturas têm nome de bicho, como o cachorro, a cobra e o gato.',
  },
  Boxe: {
    descricao: 'Luta em que só valem socos, com luvas, da cintura para cima.',
    curiosidade: 'A luta é dividida em rounds, com um minuto de descanso entre eles para os lutadores respirarem.',
  },
  'Musculação': {
    descricao: 'Exercícios com pesos, aparelhos ou o peso do próprio corpo, para deixar os músculos mais fortes.',
    curiosidade: 'O músculo fica mais forte no descanso: é depois do treino, com comida boa e sono, que ele se recupera.',
  },
  'Muay Thai': {
    descricao: 'Luta da Tailândia que usa socos, chutes, joelhadas e cotoveladas.',
    curiosidade: 'É chamada de “arte das oito armas”: dois punhos, dois cotovelos, dois joelhos e duas pernas.',
  },
  Kickboxing: {
    descricao: 'Luta que junta os socos do boxe com chutes, sempre com luvas.',
    curiosidade: 'Surgiu no século 20, misturando o boxe com chutes de artes marciais como o caratê e o muay thai.',
  },
  Funcional: {
    descricao: 'Treino com movimentos do dia a dia, como agachar, empurrar, puxar e saltar, muitas vezes em circuito.',
    curiosidade: 'Quase não precisa de aparelhos: elásticos, cordas, bolas e o peso do próprio corpo já bastam.',
  },
  'Judô': {
    descricao: 'Luta japonesa de agarrar: vale derrubar o adversário de costas no chão ou imobilizá-lo.',
    curiosidade: 'Foi criado em 1882 por Jigoro Kano, e o nome quer dizer “caminho suave”.',
  },
  Pilates: {
    descricao: 'Exercícios lentos e controlados, com atenção à respiração e à postura, que fortalecem a barriga e as costas.',
    curiosidade: 'Tem o sobrenome do criador, o alemão Joseph Pilates, que inventou o método no começo do século 20.',
  },
};

// Uma linha da tabela: o atributo, o valor escrito, as estrelas e o que ele quer dizer.
function linhaDaFicha(carta, chave, valor, texto) {
  return {
    chave,
    nome: ATRIBUTOS.find(a => a.chave === chave).nome,
    valor,
    estrelas: carta.estrelas[chave],
    nivel: NIVEIS[carta.estrelas[chave]],
    texto,
  };
}

// Ficha da planta: o tipo (comum, PANC ou Super PANC), os três nutrientes da carta, com as estrelas
// e o que cada um faz, e a curiosidade.
function fichaDaPlanta(carta) {
  const tipo = carta.superTrunfo ? 'super' : carta.tipo;
  return {
    titulo: carta.nome,
    tipo,
    tipoNome: TIPOS[tipo].nome,
    tipoTexto: TIPOS[tipo].texto,
    tabela: `Em 100 gramas de ${carta.nome}`,
    linhas: ['proteina', 'carboidrato', 'fibras'].map(chave =>
      linhaDaFicha(carta, chave, `${carta.valores[chave].toLocaleString('pt-BR')} g`, NUTRIENTES[chave])),
    legenda: LEGENDA_ESTRELAS,
    curiosidade: CURIOSIDADES[carta.id],
  };
}

// Ficha do esporte da carta: o que ele é, as calorias gastas (o valor da carta) e uma curiosidade.
function fichaDoEsporte(carta) {
  const esporte = ESPORTES[carta.esporte];
  return {
    titulo: carta.esporte,
    descricao: esporte.descricao,
    tabela: `Na carta ${CARTAS_FEMININAS.has(carta.nome) ? 'da' : 'do'} ${carta.nome}`,
    linhas: [linhaDaFicha(carta, 'calorias', `${carta.valores.calorias.toLocaleString('pt-BR')} kcal em 1 hora`, CALORIAS)],
    legenda: LEGENDA_ESTRELAS,
    curiosidade: esporte.curiosidade,
  };
}

if (typeof module !== 'undefined') {
  module.exports = { NUTRIENTES, TIPOS, NIVEIS, ESPORTES, fichaDaPlanta, fichaDoEsporte };
}
