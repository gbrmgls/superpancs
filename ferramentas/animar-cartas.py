#!/usr/bin/env python3
"""Mascotes das cartas em 3D low poly, no estilo do PlayStation 1: cada personagem praticando o seu esporte,
comemorando (vitória) e desanimado (derrota).

Uso:
    python3 ferramentas/animar-cartas.py          # todas as cartas
    python3 ferramentas/animar-cartas.py 9 37     # só as cartas (arquivos) 9 e 37

Saída:
  img/mascotes/<arquivo>.webp, <arquivo>-vitoria.webp e <arquivo>-derrota.webp: WebP animados com fundo
    transparente, para o jogo (o esporte; a comemoração e o desânimo do resultado da rodada).
  img/animacoes/<arquivo>-<nome>.gif: o esporte em GIF com fundo branco.
  design/mascotes-3d/: o giro de 360° de cada um e a página index.html com todos, para conferir.
Requer: numpy, Pillow e ImageMagick.

Como funciona:
  1. Scan da carta (imagens-cartas-sem-texto/): o personagem é separado do fundo branco. A planta (o corpo)
     fica dentro de um laço dado na configuração; braços, pernas, a roupa deles e os objetos desenhados saem
     (pela cor e por caixas). O corpo pode ter peças que se mexem sozinhas (flor, botão, folhas...).
  2. Molde: o contorno de cada peça vira um polígono low poly, triangulado e "inflado" (grosso no meio, fino
     na borda), com frente e verso. A textura do molde é a própria arte da carta reduzida a 64 px; o rosto tem
     uma textura de 64 px só dele, repintada para cada expressão.
  3. Braços, mãos (punho ou luva), pernas e pés são tubos low poly; a roupa deles (mangas, calças, shorts,
     meias, sapatos, faixas) é pintada por código numa textura de 64 px. Os objetos (bolas, cesta, barra,
     bola de pilates, tapete, água) também são low poly, com textura pintada por código.
  4. Esqueleto próprio, tirado da carta: ombros, cotovelos e punhos (e quadris, joelhos e tornozelos, se a
     carta desenhou as pernas) ficam onde a carta desenhou; essa é a "pose da carta". Mãos e pés andam em
     linha reta entre as poses-chave e os cotovelos e joelhos se ajustam sozinhos (IK).
  5. Render em baixa resolução, sem suavização: vértices presos na grade de pixels, textura sem correção de
     perspectiva, flat shading (uma luz por triângulo), z-buffer e cores reduzidas com dither 4×4. O
     enquadramento é automático: o chão fica sempre na mesma altura do quadro e tudo o que o personagem faz
     cabe nele.

Coordenadas: as da carta são pixels do recorte (x para a direita, y para baixo). As do mundo têm a origem na
pelve, x para a direita, y para cima e z saindo da tela (o personagem olha para +z).
Ângulos dos braços: 0 = para baixo, 90 = direita, -90 = esquerda, 180 = para cima. "e" e "d" são os lados
esquerdo e direito da imagem.
"""
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections import deque
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTAS = os.path.join(RAIZ, 'imagens-cartas-sem-texto')
SAIDA_JOGO = os.path.join(RAIZ, 'img', 'mascotes')
SAIDA_GIF = os.path.join(RAIZ, 'img', 'animacoes')
SAIDA_GALERIA = os.path.join(RAIZ, 'design', 'mascotes-3d')

LARG, ALT = 240, 225     # resolução do render (a proporção 16:15 dos mascotes)
N_QUADROS = 42
ATRASO = 7               # centésimos de segundo por quadro (~14 quadros por segundo, 2,9 s por volta)
TEX = 64                 # lado das texturas
PASSO_COR = 16           # cores reduzidas a 16 níveis por canal, com dither
CHAO_TELA = 0.92         # altura do chão no quadro (fração da altura)
CONTORNO = (26, 26, 26)
BRANCO = (246, 246, 240)
PELE_CLARA, PELE_MEDIA, PELE_ESCURA = (232, 196, 166), (221, 180, 138), (123, 58, 28)


def cor(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


# ---------- máscaras (só numpy e Pillow) ----------

def preencher(mascara, xy):
    """Região da máscara ligada ao ponto xy = (x, y)."""
    assert mascara[xy[1], xy[0]], f'a semente {xy} precisa estar dentro da máscara'
    im = Image.fromarray(np.where(mascara, 255, 0).astype(np.uint8)).copy()
    ImageDraw.floodfill(im, xy, 128)
    return np.array(im) == 128


def dilatar(m, r):
    if r <= 0:
        return m.copy()
    h, w = m.shape
    p = np.pad(m, r)
    saida = np.zeros_like(m)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                saida |= p[r + dy:r + dy + h, r + dx:r + dx + w]
    return saida


def erodir(m, r):
    return ~dilatar(~m, r)


def fechar(m, r):
    return erodir(dilatar(m, r), r)


def componentes(m):
    rotulo = np.zeros(m.shape, int)
    n = 0
    for y0, x0 in zip(*np.nonzero(m)):
        if rotulo[y0, x0]:
            continue
        n += 1
        rotulo[y0, x0] = n
        fila = deque([(y0, x0)])
        while fila:
            y, x = fila.popleft()
            for yy, xx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= yy < m.shape[0] and 0 <= xx < m.shape[1] and m[yy, xx] and not rotulo[yy, xx]:
                    rotulo[yy, xx] = n
                    fila.append((yy, xx))
    return rotulo, n


def maior_componente(m):
    rotulo, n = componentes(m)
    if n <= 1:
        return m.copy()
    tam = np.bincount(rotulo.ravel())
    tam[0] = 0
    return rotulo == tam.argmax()


def manchas_grandes(m, area_min):
    rotulo, n = componentes(m)
    tam = np.bincount(rotulo.ravel())
    return np.isin(rotulo, [i for i in range(1, n + 1) if tam[i] >= area_min])


def mascara_poligono(pts, forma):
    im = Image.new('L', (forma[1], forma[0]), 0)
    ImageDraw.Draw(im).polygon([tuple(p) for p in pts], fill=255)
    return np.array(im) > 0


def mascara_caixa(c, forma):
    m = np.zeros(forma, bool)
    m[max(c[1], 0):c[3], max(c[0], 0):c[2]] = True
    return m


def mascara_regiao(r, forma):
    """Região dada como caixa (x0, y0, x1, y1) ou como polígono [(x, y), ...]."""
    if len(r) == 4 and all(isinstance(v, (int, float)) for v in r):
        return mascara_caixa(r, forma)
    return mascara_poligono(r, forma)


def dentro_da_caixa(caixa_comp, c):
    return c[0] <= caixa_comp[0] and c[1] <= caixa_comp[1] and caixa_comp[2] <= c[2] and caixa_comp[3] <= c[3]


# ---------- 1. scan da carta ----------

def escanear(cfg):
    """Separa a planta da carta em peças (máscaras) e guarda a arte sem os membros para as texturas."""
    img = Image.open(os.path.join(CARTAS, f'{cfg["arquivo"]}.png')).convert('RGB').crop(cfg['recorte'])
    rgb = np.array(img).astype(float)
    forma = rgb.shape[:2]
    branco = rgb.min(axis=2) > 225
    fundo = preencher(np.pad(branco, 1, constant_values=True), (0, 0))[1:-1, 1:-1]
    pers = preencher(~fundo, cfg['semente'])
    incluir = np.zeros(forma, bool)    # regiões que são do personagem mesmo brancas e sem contorno (uma cabeça)
    for poli in cfg['incluir']:
        incluir |= mascara_poligono(poli, forma)
    pers |= incluir
    rosto = mascara_caixa(cfg['rosto'], forma) if cfg['rosto'] else np.zeros(forma, bool)
    manter = ([cfg['rosto']] if cfg['rosto'] else []) + cfg['manter_brancos']
    # o tronco (pele, camisa...) faz parte do molde: a cor da pele não é tirada dele
    protegido = rosto.copy()
    for poli in cfg['tronco']:
        protegido |= mascara_poligono(poli, forma)

    # Brancos cercados por traço: luvas (nas caixas luvas_brancas) saem; os do rosto e das caixas de manter
    # ficam (olhos, dentes, pétalas brancas); os outros são vãos entre as partes (fundo).
    rotulo, n = componentes(branco & pers)
    tirar = np.zeros(forma, bool)
    vao = np.zeros(forma, bool)
    for i in range(1, n + 1):
        c = rotulo == i
        ys, xs = np.nonzero(c)
        caixa = (xs.min(), ys.min(), xs.max(), ys.max())
        if any(dentro_da_caixa(caixa, b) for b in cfg['luvas_brancas']):
            tirar |= c
        elif not any(dentro_da_caixa(caixa, b) for b in manter):
            vao |= c
    # membros e roupas pela cor (só manchas grandes: a borda de uma pétala pode ter a cor da pele)
    for c, tol, area_min in [(cfg['pele'], 24, 1500)] + cfg['remover']:
        m = (np.abs(rgb - np.array(c)).max(axis=2) < tol) & pers & ~protegido
        tirar |= manchas_grandes(m, area_min)
    for r in cfg['fora']:
        tirar |= mascara_regiao(r, forma) & pers
    membros = dilatar(tirar, 4) & pers & ~rosto        # com o traço preto em volta
    vao &= ~incluir
    solido = pers & ~vao & ~membros

    pecas = {}
    resto = solido.copy()
    for nome, p in cfg['pecas'].items():
        m = mascara_poligono(p['poligono'], forma) & resto
        if 'cor' in p:   # a peça é a cor dela (com o traço em volta) mais as regiões extras
            perto = (np.abs(rgb - np.array(p['cor'])).max(axis=2) < p.get('tolerancia', 70)) & m
            m = dilatar(fechar(perto, 3), 3) & m
            for extra in p.get('extras', []):
                m |= mascara_poligono(extra, forma) & resto
        pecas[nome] = maior_componente(m)
        resto &= ~pecas[nome]
    laco = cfg['corpo'].get('laco')
    if laco:
        resto &= mascara_poligono(laco, forma)
    # onde um membro desenhado cobria a planta, a planta continua (remendos dados na configuração)
    remendo = np.zeros(forma, bool)
    for poli in cfg['remendos']:
        remendo |= mascara_poligono(poli, forma)
    outras = np.zeros(forma, bool)
    for mp in pecas.values():
        outras |= mp
    corpo = fechar(resto | (remendo & pers & ~vao & ~outras), 3) & pers & ~outras
    for poli in cfg['atras']:   # o corpo continua atrás de uma peça que se mexe
        corpo |= mascara_poligono(poli, forma) & pers
    pecas = {'corpo': maior_componente(fechar(corpo, 2)), **pecas}
    # textura: só o miolo, sem a franja clara do traçado (mancharia as bordas); no rosto e nas caixas de
    # manter o branco fica
    claro = rgb.min(axis=2) > 190
    for b in manter:
        claro[b[1]:b[3], b[0]:b[2]] = False
    claro &= ~incluir
    valido = erodir(solido, 2) & ~claro
    return dict(img=img, rgb=rgb, valido=valido, pecas=pecas, membros=membros, outras=outras)


def espalhar(tex, cheio):
    """Preenche os texels vazios com a média dos vizinhos, em ondas, até cobrir a textura."""
    tex, cheio = tex.copy(), cheio.copy()
    h, w = cheio.shape
    if not cheio.any():
        return tex
    while not cheio.all():
        soma = np.zeros_like(tex)
        cont = np.zeros(cheio.shape)
        tp = np.pad(tex * cheio[..., None], ((1, 1), (1, 1), (0, 0)))
        cp = np.pad(cheio, 1)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy or dx:
                    soma += tp[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
                    cont += cp[1 + dy:1 + dy + h, 1 + dx:1 + dx + w]
        novos = ~cheio & (cont > 0)
        tex[novos] = soma[novos] / cont[novos, None]
        cheio |= novos
    return tex


def reduzir(rgb, valido, caixa):
    """Textura TEX×TEX da região caixa=(x, y, largura, altura) da carta: média das cores válidas de cada texel."""
    x0, y0, lw, lh = caixa
    ys, xs = np.nonzero(valido)
    sel = (xs >= x0) & (xs < x0 + lw) & (ys >= y0) & (ys < y0 + lh)
    xs, ys = xs[sel], ys[sel]
    tx = ((xs - x0) * TEX / lw).astype(int).clip(0, TEX - 1)
    ty = ((ys - y0) * TEX / lh).astype(int).clip(0, TEX - 1)
    tex = np.zeros((TEX, TEX, 3))
    peso = np.zeros((TEX, TEX))
    np.add.at(tex, (ty, tx), rgb[ys, xs])
    np.add.at(peso, (ty, tx), 1)
    cheio = peso > 0
    tex[cheio] /= peso[cheio, None]
    return espalhar(tex, cheio)


def cor_dominante(rgb, sel):
    """A cor mais comum (agrupada de 12 em 12) dos pixels selecionados."""
    px = rgb[sel]
    if not len(px):
        return (120, 160, 80)
    q = (px // 12).astype(int)
    chave = q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2]
    valores, contagem = np.unique(chave, return_counts=True)
    melhor = valores[contagem.argmax()]
    return tuple(px[chave == melhor].mean(axis=0))


def pintar_rosto(cfg, scan, expressao):
    """A arte do rosto da carta, com os olhos e a boca repintados para a expressão."""
    im = scan['img'].copy()
    d = ImageDraw.Draw(im)
    pele = tuple(int(v) for v in cfg['_cor_rosto'])
    for x0, y0, x1, y1 in cfg['olhos']:
        ym = (y0 + y1) // 2
        w = max(2, (y1 - y0) // 5)
        if expressao == 'piscada':
            d.rectangle((x0, y0, x1, y1), fill=pele)
            d.line((x0, ym, x1, ym), fill=CONTORNO, width=w)
        elif expressao == 'feliz':
            d.rectangle((x0, y0, x1, y1), fill=pele)
            d.arc((x0, ym - 2, x1, y1 + (y1 - y0) // 2 + 4), 200, 340, fill=CONTORNO, width=w)
        elif expressao == 'triste':
            d.rectangle((x0, y0, x1, ym + 1), fill=pele)
            d.line((x0, ym + 1, x1, ym + 1), fill=CONTORNO, width=w)
    if cfg['boca']:
        x0, y0, x1, y1 = cfg['boca']
        w = max(2, (x1 - x0) // 12)
        if expressao == 'feliz':
            d.ellipse((x0 - 3, y0 - 2, x1 + 3, y1 + (y1 - y0) // 2 + 6), fill=(80, 22, 24), outline=CONTORNO, width=w)
            d.chord((x0 + 1, y0, x1 - 1, y0 + (y1 - y0) // 2 + 6), 180, 360, fill=(250, 250, 245))
        elif expressao == 'triste':
            fundo_boca = tuple(int(v) for v in cfg.get('cor_boca') or pele)
            d.rectangle((x0, y0, x1, y1), fill=fundo_boca)
            d.arc((x0 + 2, y0 + (y1 - y0) // 2, x1 - 2, y1 + (y1 - y0) + 6), 200, 340, fill=CONTORNO, width=w)
    return np.array(im).astype(float)


def texturas_da_carta(cfg, scan):
    """Corpo (a arte da planta sem os membros), verso (sem o rosto) e o rosto em cada expressão, todos com 64 px."""
    todas = np.zeros_like(scan['valido'])
    for m in scan['pecas'].values():
        todas |= m
    ys, xs = np.nonzero(todas)
    lado = int(max(xs.max() - xs.min(), ys.max() - ys.min())) + 12
    x0 = int((xs.min() + xs.max()) / 2 - lado / 2)
    y0 = int((ys.min() + ys.max()) / 2 - lado / 2)
    corpo = reduzir(scan['rgb'], scan['valido'], (x0, y0, lado, lado))
    # o corpo sem as peças: o que aparece atrás de uma peça quando ela se mexe
    base = reduzir(scan['rgb'], scan['valido'] & ~dilatar(scan['outras'], 2), (x0, y0, lado, lado))
    if not cfg['rosto']:   # a carta não mostra o rosto
        return dict(corpo=corpo, base=base, verso=base * 0.82, rostos={}, caixa=(x0, y0, lado), rosto=None)
    rx0, ry0, rx1, ry1 = cfg['rosto']
    cheio = np.ones((TEX, TEX), bool)
    tx = lambda x: int((x - x0) * TEX / lado)
    ty = lambda y: int((y - y0) * TEX / lado)
    cheio[max(ty(ry0) - 2, 0):ty(ry1) + 3, max(tx(rx0) - 2, 0):tx(rx1) + 3] = False
    verso = espalhar(base, cheio) * 0.82
    sel = scan['valido'][ry0:ry1, rx0:rx1].copy()
    sub = scan['rgb'][ry0:ry1, rx0:rx1]
    sel &= (sub.mean(axis=2) > 60) & (sub.min(axis=2) < 205)
    cfg['_cor_rosto'] = cfg.get('cor_rosto') or cor_dominante(sub, sel)
    rostos = {}
    for expr in ('neutro', 'piscada', 'feliz', 'triste'):
        rgb = pintar_rosto(cfg, scan, expr) if expr != 'neutro' else scan['rgb']
        rostos[expr] = reduzir(rgb, scan['valido'], (rx0, ry0, rx1 - rx0, ry1 - ry0))
    return dict(corpo=corpo, base=base, verso=verso, rostos=rostos, caixa=(x0, y0, lado), rosto=cfg['rosto'])


# ---------- texturas pintadas por código: membros e objetos ----------

FAIXAS = dict(braco=(0, 16), perna=(16, 32), mao=(32, 48), pe=(48, 64))   # colunas de cada membro (v de 0 a 63)


def textura_dos_membros(cfg):
    """Braço (v: ombro → punho), perna (quadril → tornozelo), mão e pé, cada um numa faixa de 16 colunas."""
    t = np.zeros((TEX, TEX, 3))
    r = cfg['roupa']
    pele = np.array(cfg['pele'], float)
    sombra = np.array([1 - 0.14 * max(0.0, math.cos((u / 16 - 0.75) * 2 * math.pi)) for u in range(16)])

    def faixa(nome, v0, v1, c):
        a, b = FAIXAS[nome]
        t[int(v0 * TEX):int(v1 * TEX), a:b] = np.array(c, float)[None, None] * sombra[None, :, None]

    # braço: pele, manga, faixas no antebraço
    faixa('braco', 0, 1, pele)
    t[8:26, 3] = pele * 0.8          # linha do bíceps
    if 'manga' in r:
        c, f = r['manga']
        faixa('braco', 0, f, cor(c) if isinstance(c, str) else c)
        a, b = FAIXAS['braco']
        t[int(f * TEX) - 1, a:b] *= 0.7
    if r.get('faixas'):
        for v in range(50, 63, 3):
            faixa('braco', v / TEX, (v + 2) / TEX, BRANCO)
    # perna: pele da perna, calça/shorts, meia
    faixa('perna', 0, 1, np.array(cor(r['pele_perna']) if 'pele_perna' in r else pele))
    if 'meia' in r:
        c, ini = r['meia']
        faixa('perna', ini, 1, cor(c) if isinstance(c, str) else c)
        if r.get('meia_faixa'):   # a listra no alto da meia
            faixa('perna', ini, ini + 5 / TEX, cor(r['meia_faixa']))
    if 'calca' in r:
        c, f = r['calca']
        faixa('perna', 0, f, cor(c) if isinstance(c, str) else c)
        a, b = FAIXAS['perna']
        t[min(int(f * TEX), TEX) - 1, a:b] *= 0.7
        if r.get('barra'):
            t[max(int(f * TEX) - 4, 0):int(f * TEX) - 1, a:b] = cor(r['barra'])
        if r.get('listra'):
            t[0:int(f * TEX), a + 7:a + 9] = cor(r['listra'])
    # mão: luva (com cós) ou punho de pele
    a, b = FAIXAS['mao']
    if cfg['mao']['tipo'] == 'luva':
        c = np.array(cor(cfg['mao'].get('cor', '#F6F6F0')), float)
        faixa('mao', 0, 1, c)
        faixa('mao', 0, 0.3, np.array(cor(cfg['mao']['cor_cos']), float) if 'cor_cos' in cfg['mao'] else c * 0.9)
        t[int(0.3 * TEX), a:b] = c * 0.72
        t[4:10, a + 3:a + 8] = c * 0.78
    else:
        faixa('mao', 0, 1, pele)
        for v in (40, 46, 52):
            t[v, a + 2:a + 14] = pele * 0.78
        if r.get('faixas'):
            for v in (2, 12, 22, 34):
                faixa('mao', v / TEX, (v + 5) / TEX, BRANCO)
    # pé: sapato (com sola clara) ou pé descalço com dedos
    a, b = FAIXAS['pe']
    if 'sapato' in r:
        c = np.array(cor(r['sapato']), float)
        faixa('pe', 0, 1, c)
        t[52:64, a:b] = (c * 0.5 + 120).clip(0, 255)
        t[0:52, a + 7] = c * 0.75
    else:
        faixa('pe', 0, 1, np.array(cor(r['pele_perna']) if 'pele_perna' in r else pele))
        for v in (40, 46, 52):
            t[v:v + 1, a + 3:a + 13] *= 0.75
        if r.get('faixas_pe'):
            for v in (4, 20):
                faixa('pe', v / TEX, (v + 7) / TEX, BRANCO)
    if r.get('faixas_pe'):
        for v in (50, 57):
            faixa('perna', v / TEX, (v + 4) / TEX, BRANCO)
    return t


def textura_objeto(tipo, c=None):
    t = np.zeros((TEX, TEX, 3))
    yy, xx = np.mgrid[0:TEX, 0:TEX]
    u, v = xx / TEX, yy / TEX            # u = longitude (0..1), v = latitude (0 = polo de cima)
    if tipo == 'futebol':
        t[:] = BRANCO
        for k in range(5):
            for lat in (0.3, 0.7):
                cu = (k / 5 + (0.1 if lat > 0.5 else 0)) % 1
                d = np.hypot(np.minimum(abs(u - cu), 1 - abs(u - cu)) * 2.2, v - lat)
                t[d < 0.11] = CONTORNO
        t[(v < 0.07) | (v > 0.93)] = CONTORNO
    elif tipo == 'basquete':
        t[:] = cor('#E8742A')
        linha = (abs(v - 0.5) < 0.025) | (np.minimum(abs(u - 0.25), abs(u - 0.75)) < 0.02)
        linha |= abs(np.sin((u * 2 * math.pi)) * 0.3 + 0.5 - v) < 0.025
        t[linha] = (40, 24, 16)
    elif tipo == 'volei':
        t[:] = BRANCO
        faixa = ((u * 3 + v * 1.2) % 1)
        t[faixa < 0.33] = cor('#F2C230')
        t[(faixa > 0.66)] = cor('#2E6FC0')
        t[(abs(faixa - 0.33) < 0.03) | (abs(faixa - 0.66) < 0.03)] = (60, 60, 60)
    elif tipo == 'handebol':
        t[:] = (226, 224, 214)
        t[(abs(v - 0.5) < 0.04)] = cor('#C0392B')
        t[(np.minimum(abs(u - 0.3), abs(u - 0.8)) < 0.03)] = (150, 150, 145)
    elif tipo == 'pilates':
        t[:] = cor(c or '#2E9BD6')
        t[(abs(v - 0.5) < 0.02)] = np.array(cor(c or '#2E9BD6')) * 0.8
    elif tipo == 'metal':
        t[:] = (96, 98, 104)
        t[:, ::8] = (140, 142, 148)
    elif tipo == 'aro':
        t[:] = cor('#E2572B')
    elif tipo == 'rede':
        t[:] = BRANCO
        t[(xx + yy) % 8 < 2] = (170, 170, 165)
        t[(xx - yy) % 8 < 2] = (170, 170, 165)
    elif tipo == 'tabela':
        t[:] = BRANCO
        t[20:44, 20:44] = cor('#E2572B')
        t[23:41, 23:41] = BRANCO
        t[:3, :] = t[-3:, :] = t[:, :3] = t[:, -3:] = (60, 60, 60)
    elif tipo == 'saco':
        t[:] = cor('#2B3A67')
        t[6:12, :] = BRANCO
        t[13:15, :] = cor('#C0392B')
        t[56:, :] = np.array(cor('#2B3A67')) * 0.75
        t[:, ::16] = np.array(cor('#2B3A67')) * 0.85
    elif tipo == 'corrente':
        t[:] = (120, 122, 128)
        t[::4, :] = (70, 72, 78)
    elif tipo == 'tapete':
        t[:] = cor(c or '#7FB8A4')
        t[::6, :] = np.array(cor(c or '#7FB8A4')) * 0.86
    elif tipo.startswith('#'):   # cor lisa (hastes, botões de flor)
        t[:] = cor(tipo)
    elif tipo == 'agua':
        t[:] = cor('#3E9AD8')
        t[(np.sin(u * 2 * math.pi * 4 + v * 9) > 0.7)] = cor('#8CCBF2')
    return t


# ---------- 2. molde: contorno → polígono low poly → triângulos inflados ----------

VIZINHOS = [(0, -1), (-1, -1), (-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1)]   # (dy, dx), sentido horário


def contorno(m):
    """Contorno externo da máscara (Moore), na ordem, em coordenadas da carta."""
    m = np.pad(m, 1)
    ys, xs = np.nonzero(m)
    k = np.lexsort((xs, ys))[0]
    inicio = (ys[k], xs[k])
    atual, ref = inicio, 0
    pts = [inicio]
    for _ in range(int(m.sum()) * 4):
        for i in range(1, 9):
            d = (ref + i) % 8
            ny, nx = atual[0] + VIZINHOS[d][0], atual[1] + VIZINHOS[d][1]
            if m[ny, nx]:
                fy, fx = atual[0] + VIZINHOS[(d - 1) % 8][0], atual[1] + VIZINHOS[(d - 1) % 8][1]
                atual = (ny, nx)
                ref = VIZINHOS.index((fy - ny, fx - nx))
                break
        if atual == inicio:
            break
        pts.append(atual)
    return np.array([(x - 1, y - 1) for y, x in pts], float)


def douglas_peucker(pts, eps):
    manter = {0, len(pts) - 1}
    pilha = [(0, len(pts) - 1)]
    while pilha:
        i, j = pilha.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        ab = b - a
        comp = math.hypot(*ab)
        meio = pts[i + 1:j]
        if comp == 0:
            dist = np.hypot(*(meio - a).T)
        else:
            dist = np.abs(ab[0] * (meio[:, 1] - a[1]) - ab[1] * (meio[:, 0] - a[0])) / comp
        k = int(dist.argmax())
        if dist[k] > eps:
            m = i + 1 + k
            manter.add(m)
            pilha += [(i, m), (m, j)]
    return sorted(manter)


def simplificar(cont, alvo):
    """Polígono com cerca de `alvo` vértices que segue o contorno (as pontas ficam)."""
    longe = int(np.hypot(*(cont - cont[0]).T).argmax())

    def com(eps):
        a = douglas_peucker(cont[:longe + 1], eps)
        b = douglas_peucker(np.vstack([cont[longe:], cont[:1]]), eps)
        return a + [longe + i for i in b[1:-1]]

    lo, hi = 0.3, 300.0
    for _ in range(40):
        meio = (lo + hi) / 2
        if len(com(meio)) > alvo:
            lo = meio
        else:
            hi = meio
    return cont[com(hi)]


def area(p):
    return 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])


def cruz(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def dentro_tri(p, a, b, c):
    return cruz(a, b, p) > 1e-9 and cruz(b, c, p) > 1e-9 and cruz(c, a, p) > 1e-9


def orelhas(P):
    """Triangulação de um polígono simples em sentido anti-horário (ear clipping, a melhor orelha primeiro)."""
    idx = list(range(len(P)))
    tris = []
    while len(idx) > 3:
        melhor = None
        for k in range(len(idx)):
            a, b, c = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            if cruz(P[a], P[b], P[c]) <= 1e-9:
                continue
            if any(dentro_tri(P[j], P[a], P[b], P[c]) for j in idx if j not in (a, b, c)):
                continue
            lados = [math.dist(P[a], P[b]), math.dist(P[b], P[c]), math.dist(P[c], P[a])]
            q = cruz(P[a], P[b], P[c]) / max(lados) ** 2
            if melhor is None or q > melhor[0]:
                melhor = (q, k)
        k = melhor[1] if melhor else 0
        tris.append((idx[k - 1], idx[k], idx[(k + 1) % len(idx)]))
        del idx[k]
    tris.append(tuple(idx))
    return tris


def no_circulo(P, t, d):
    a, b, c = (P[i] for i in t)
    m = np.array([[a[0] - d[0], a[1] - d[1], (a[0] - d[0]) ** 2 + (a[1] - d[1]) ** 2],
                  [b[0] - d[0], b[1] - d[1], (b[0] - d[0]) ** 2 + (b[1] - d[1]) ** 2],
                  [c[0] - d[0], c[1] - d[1], (c[0] - d[0]) ** 2 + (c[1] - d[1]) ** 2]])
    return np.linalg.det(m) > 1e-6


def delaunay_com_borda(P, n_borda, tris):
    """Insere os pontos de dentro (índices ≥ n_borda) e vira arestas até a malha ficar Delaunay, sem mexer na borda."""
    tris = list(tris)
    for i in range(n_borda, len(P)):
        for ti, (a, b, c) in enumerate(tris):
            if cruz(P[a], P[b], P[i]) >= 0 and cruz(P[b], P[c], P[i]) >= 0 and cruz(P[c], P[a], P[i]) >= 0:
                tris[ti] = (a, b, i)
                tris += [(b, c, i), (c, a, i)]
                break
    borda = {frozenset((i, (i + 1) % n_borda)) for i in range(n_borda)}
    for _ in range(500):
        arestas = {}
        for ti, t in enumerate(tris):
            for k in range(3):
                arestas.setdefault(frozenset((t[k], t[(k + 1) % 3])), []).append((ti, k))
        virou = False
        for e, lista in arestas.items():
            if len(lista) != 2 or e in borda:
                continue
            (t1, k1), (t2, k2) = lista
            u, v, c = tris[t1][k1], tris[t1][(k1 + 1) % 3], tris[t1][(k1 + 2) % 3]
            d = tris[t2][(k2 + 2) % 3]
            if no_circulo(P, (u, v, c), P[d]) and cruz(P[u], P[d], P[c]) > 1e-9 and cruz(P[d], P[v], P[c]) > 1e-9:
                tris[t1], tris[t2] = (u, d, c), (d, v, c)
                virou = True
                break
        if not virou:
            break
    return tris


def dist_borda(pts, poli):
    a = poli
    b = np.roll(poli, -1, axis=0)
    ab = b - a
    ap = pts[:, None, :] - a[None]
    t = np.clip((ap * ab[None]).sum(-1) / np.maximum((ab * ab).sum(-1)[None], 1e-9), 0, 1)
    perto = a[None] + t[..., None] * ab[None]
    return np.hypot(*(pts[:, None, :] - perto).transpose(2, 0, 1)).min(axis=1)


def dentro_poligono(pts, poli):
    x, y = pts[:, 0][:, None], pts[:, 1][:, None]
    x0, y0 = poli[:, 0][None], poli[:, 1][None]
    x1, y1 = np.roll(poli[:, 0], -1)[None], np.roll(poli[:, 1], -1)[None]
    cruza = ((y0 > y) != (y1 > y)) & (x < (x1 - x0) * (y - y0) / np.where(y1 == y0, 1e-9, y1 - y0) + x0)
    return cruza.sum(axis=1) % 2 == 1


def molde(cfg, mascara, n_borda, n_dentro, espessura, z, osso, frente='carta', verso='verso'):
    """Malha fechada (frente e verso) de uma peça da carta."""
    pelve = np.array(cfg['pelve'], float)
    borda = simplificar(contorno(mascara), n_borda)          # coordenadas da carta
    mundo_b = np.column_stack([borda[:, 0] - pelve[0], pelve[1] - borda[:, 1]])
    if area(mundo_b) < 0:
        borda, mundo_b = borda[::-1], mundo_b[::-1]
    ys, xs = np.nonzero(mascara)
    dentro = np.zeros((0, 2))
    if n_dentro:   # pontos de dentro numa grade alternada, longe da borda
        for passo in np.linspace(160, 8, 140):
            cand = []
            for j, gy in enumerate(np.arange(ys.min(), ys.max() + 1, passo * 0.87)):
                for gx in np.arange(xs.min() + (passo / 2 if j % 2 else 0), xs.max() + 1, passo):
                    cand.append((gx, gy))
            cand = np.array(cand)
            mc = np.column_stack([cand[:, 0] - pelve[0], pelve[1] - cand[:, 1]])
            ok = dentro_poligono(mc, mundo_b) & (dist_borda(mc, mundo_b) > passo * 0.42)
            if ok.sum() >= n_dentro:
                dentro = cand[ok][:n_dentro]
                break
        if not len(dentro):   # peça fina: o ponto mais longe da borda
            centro = np.column_stack([xs, ys])[::7].astype(float)
            mc = np.column_stack([centro[:, 0] - pelve[0], pelve[1] - centro[:, 1]])
            ok = dentro_poligono(mc, mundo_b)
            if ok.any():
                centro, mc = centro[ok], mc[ok]
                dentro = centro[[int(dist_borda(mc, mundo_b).argmax())]]
    carta = np.vstack([borda, dentro])
    P = np.column_stack([carta[:, 0] - pelve[0], pelve[1] - carta[:, 1]])
    nb = len(borda)
    tris = delaunay_com_borda(P, nb, orelhas(P[:nb]))
    d = dist_borda(P, mundo_b)
    d[:nb] = 0
    dmax = max(d.max(), 1.0)
    altura = espessura * np.sqrt(np.clip(d * (2 * dmax - d), 0, None))
    nd = len(dentro)
    V = np.vstack([np.column_stack([P, z + altura]), np.column_stack([P[nb:], z - altura[nb:]])])
    UV = np.vstack([carta, carta[nb:]])
    atras = lambda i: i if i < nb else i + nd
    T, S = [], []
    for a, b, c in tris:
        T += [(a, b, c), (atras(a), atras(c), atras(b))]
        S += [frente, verso]
    return dict(V=V, UV=UV, T=np.array(T), S=S, osso=osso, borda=borda, dentro=dentro, tris2d=tris)


# ---------- 3. esqueleto ----------

def rot(rx=0.0, ry=0.0, rz=0.0):
    a, b, c = (math.radians(v) for v in (rx, ry, rz))
    Rx = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Ry = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Rz = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Rz @ Ry @ Rx


def no_mundo(cfg, xy, z=0.0):
    return np.array([xy[0] - cfg['pelve'][0], cfg['pelve'][1] - xy[1], z], float)


def angulo(de, para):
    """Ângulo (convenção dos braços) do segmento de→para, em coordenadas da carta."""
    return math.degrees(math.atan2(para[0] - de[0], para[1] - de[1]))


def ik(raiz, alvo, l1, l2, polo):
    d = alvo - raiz
    n = max(float(np.linalg.norm(d)), 1e-6)
    dist = float(np.clip(n, abs(l1 - l2) + 1, l1 + l2 - 0.5))
    eixo = d / n
    a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
    h = math.sqrt(max(l1 * l1 - a * a, 0))
    p = polo - eixo * np.dot(polo, eixo)
    if np.linalg.norm(p) < 1e-6:
        p = np.cross(eixo, [0, 0, 1.0])
        if np.linalg.norm(p) < 1e-6:
            p = np.array([1.0, 0, 0])
    p /= np.linalg.norm(p)
    return raiz + eixo * a + p * h, raiz + eixo * dist


def preparar_esqueleto(cfg):
    """Medidas do esqueleto tiradas da carta (braços, pernas, chão) e a pose da carta."""
    b = cfg['bracos']
    br = cfg['braco']
    if 'l1' not in br:
        br['l1'] = max(math.dist(b[l][0], b[l][1]) for l in 'ed')
        br['l2'] = max(math.dist(b[l][1], b[l][2]) for l in 'ed')
    br.setdefault('z', 8)
    l1 = br['l1']
    for k, f in (('r_ombro', 0.2), ('r_biceps', 0.22), ('r_cotovelo', 0.16), ('r_punho', 0.14)):
        br.setdefault(k, l1 * f)
    pr = cfg['perna']
    pn = cfg['pernas']
    tem_pernas = all(len(pn[l]) == 3 for l in 'ed')
    if tem_pernas and 'coxa' not in pr:
        pr['coxa'] = max(math.dist(pn[l][0], pn[l][1]) for l in 'ed')
        pr['canela'] = max(math.dist(pn[l][1], pn[l][2]) for l in 'ed')
    pr.setdefault('coxa', 62)
    pr.setdefault('canela', 58)
    for k, f in (('r_coxa', 0.24), ('r_joelho', 0.17), ('r_tornozelo', 0.12), ('tornozelo', 0.16), ('pe', 0.55)):
        pr.setdefault(k, pr['coxa'] * f)
    if 'pelve' not in cfg:
        cfg['pelve'] = tuple((np.array(pn['e'][0]) + np.array(pn['d'][0])) / 2)
    if 'chao' not in cfg:
        cfg['chao'] = -(pr['coxa'] + pr['canela']) * 0.96 - pr['tornozelo']
    # pose da carta: ângulos dos braços e pés/joelhos das pernas como foram desenhados
    carta = {}
    for l in 'ed':
        a1 = angulo(b[l][0], b[l][1])
        a2 = angulo(b[l][1], b[l][2])
        x1, x2 = cfg.get('frente_carta', {}).get(l, (0.0, 0.0))   # braço que a carta pôs na frente do corpo
        carta['b' + l] = (a1, x1, a2 - a1, x2)
        sinal = -1 if l == 'e' else 1
        if tem_pernas:
            q, j, t = (no_mundo(cfg, p) for p in pn[l])
            carta['p' + l] = (t[0], t[1] - (cfg['chao'] + pr['tornozelo']), 6 * sinal)
            dica = (j - q) / max(np.linalg.norm(j - q), 1e-6)
            carta['j' + l] = (dica[0] * 0.8 + sinal * 0.2, dica[1] * 0.8, 0.5)
        else:
            q = no_mundo(cfg, pn[l][0])
            carta['p' + l] = (q[0] + sinal * 22, 0.0, 8 * sinal * -1)
            carta['j' + l] = (sinal * 0.8, 0.0, 0.6)
    cfg['_carta'] = carta


def pose_base(cfg):
    """A pose da carta com todos os valores que uma pose tem."""
    p = dict(pos=(0, 0, 0), raiz=(0, 0, 0), corpo=(0, 0, 0), rosto='neutro', tonto=0.0, giro=0.0, t=0.0,
             pow_e=0.0, pow_d=0.0, pow_pe=0.0, pow_pd=0.0, pow_je=0.0, pow_jd=0.0, flutua=0.0,
             bola=(0, 0, 0), bola_e=0.0, bola_d=0.0, bola_giro=0.0, bola_pe=0.0, bolao=(0, 0, 0), sombra=1.0,
             saco=(0, 0, 0), ramos=(0, 0, 0))
    for nome in cfg['pecas']:
        p[nome] = (0, 0, 0)
    p.update(cfg['_carta'])
    return p


def com_maos(cfg, pose):
    """Mão e cotovelo de cada braço (em relação ao ombro, no corpo parado), calculados dos ângulos be/bd =
    (ombro, inclinação do ombro, cotovelo, inclinação do cotovelo), ou dados direto: me/md = posição do punho em
    relação ao ombro (x direita, y cima, z frente) e ce/cd = para onde o cotovelo aponta. Entre duas chaves o que
    se interpola é a posição da mão: o movimento anda em linha reta."""
    b = cfg['braco']
    for lado in 'ed':
        if pose.get('m' + lado) is not None:
            pose['mao_' + lado] = tuple(float(v) for v in pose['m' + lado])
            pose['cot_' + lado] = tuple(pose.get('c' + lado) or ((-1 if lado == 'e' else 1), -1.0, 0.0))
            continue
        r1, x1, r2, x2 = pose['b' + lado]
        R1 = rot(rx=x1, rz=r1)
        E = R1 @ np.array([0, -b['l1'], 0])
        P = E + R1 @ rot(rx=x2, rz=r2) @ np.array([0, -b['l2'], 0])
        pose['cot_' + lado] = tuple(E)
        pose['mao_' + lado] = tuple(P)
    return pose


def quadro_mao(E, P, frente):
    """Orientação do antebraço: x ao longo dele, z o mais perto possível da frente do corpo."""
    x = (P - E) / max(np.linalg.norm(P - E), 1e-6)
    z = frente - x * np.dot(frente, x)
    z = z / max(np.linalg.norm(z), 1e-6)
    return np.column_stack([x, np.cross(z, x), z])


def montar(cfg, pose):
    """Posições e orientações de tudo no quadro: ossos rígidos (moldes) e juntas dos membros."""
    ossos = {}

    def aplicar(nome, p):
        R, P, P0 = ossos[nome]
        return P + R @ (np.asarray(p, float) - P0)

    R_raiz = rot(*pose['raiz'])
    T = np.array(pose['pos'], float)
    ossos['raiz'] = (R_raiz, T, np.zeros(3))
    R_corpo = R_raiz @ rot(*pose['corpo'])
    ossos['corpo'] = (R_corpo, T, np.zeros(3))
    b = cfg['braco']
    juntas = {}
    for lado in 'ed':
        S = aplicar('corpo', no_mundo(cfg, cfg['bracos'][lado][0], b['z']))
        mao = S + R_corpo @ np.array(pose['mao_' + lado])
        E, P = ik(S, mao, b['l1'], b['l2'], R_corpo @ np.array(pose['cot_' + lado]))
        juntas['b' + lado] = (S, E, P, R_corpo[:, 2])
        # osso da mão: o que a carta desenhou na mão (uma flor...) acompanha o antebraço, a partir da pose da carta
        F = quadro_mao(E, P, R_corpo[:, 2])
        F0 = cfg.get('_mao0', {}).get(lado, F)
        ossos['mao_' + lado] = (F @ F0.T, P, no_mundo(cfg, cfg['bracos'][lado][2], b['z']))
    for nome, p in cfg['pecas'].items():
        P0 = no_mundo(cfg, p['pivo'], p['z'])
        pai = p.get('pai', 'corpo')
        ossos[nome] = (ossos[pai][0] @ rot(*pose[nome]), aplicar(pai, P0), P0)
    p = cfg['perna']
    for lado in ('' if cfg.get('sem_pernas') else 'ed'):   # sem pernas: a carta não tem (a abobrinha nada)
        H = aplicar('raiz', no_mundo(cfg, cfg['pernas'][lado][0]))
        px, py, pz = pose['p' + lado]
        alvo = np.array([px, cfg['chao'] + p['tornozelo'] + py, pz])
        polo = np.array(pose['j' + lado], float)
        if pose['flutua'] > 0.5:   # solto no ar: os pés acompanham o corpo em vez de ficarem presos no chão
            alvo, polo = T + R_raiz @ alvo, R_raiz @ polo
        K, F = ik(H, alvo, p['coxa'], p['canela'], polo)
        juntas['p' + lado] = (H, K, F, R_raiz)
    return ossos, juntas, aplicar


# ---------- geometria de cada quadro ----------

def base_ortogonal(eixo, ref):
    u = ref - eixo * np.dot(ref, eixo)
    if np.linalg.norm(u) < 1e-6:
        u = np.cross(eixo, [0, 1.0, 0]) if abs(eixo[1]) < 0.9 else np.cross(eixo, [1.0, 0, 0])
    u /= np.linalg.norm(u)
    return u, np.cross(eixo, u)


def adicionar(saida, tri, amostra, centro):
    p = np.array([t[0] for t in tri], float)
    uv = np.array([t[1] for t in tri], float)
    n = np.cross(p[1] - p[0], p[2] - p[0])
    if np.linalg.norm(n) < 1e-9:
        return
    if np.dot(n, p.mean(axis=0) - centro) < 0:
        p, uv = p[[0, 2, 1]], uv[[0, 2, 1]]
    saida.append((p, uv, amostra))


def tubo(saida, pts, faixa, ref, n=5, amostra='membros'):
    """Tubo low poly de n lados: pts = [(centro, raio, v)], com os lados para fora; raio 0 = ponta.
    faixa = colunas (a, b) da textura; v de 0 a 1 percorre a altura da textura."""
    a, b = faixa
    eixo = pts[-1][0] - pts[0][0]
    eixo = eixo / max(np.linalg.norm(eixo), 1e-6)
    u, w = base_ortogonal(eixo, ref)
    anel = lambda c, r: [c + r * (math.cos(2 * math.pi * k / n) * u + math.sin(2 * math.pi * k / n) * w) for k in range(n)]
    for (c1, r1, v1), (c2, r2, v2) in zip(pts, pts[1:]):
        A, B = anel(c1, r1), anel(c2, r2)
        meio = (c1 + c2) / 2
        for k in range(n):
            k2 = (k + 1) % n
            ua, ub = a + (b - a - 0.01) * k / n, a + (b - a - 0.01) * (k + 1) / n
            va, vb = (TEX - 0.01) * v1, (TEX - 0.01) * v2
            q = [(A[k], (ua, va)), (A[k2], (ub, va)), (B[k2], (ub, vb)), (B[k], (ua, vb))]
            if r2 == 0:
                adicionar(saida, (q[0], q[1], q[2]), amostra, meio)
            elif r1 == 0:
                adicionar(saida, (q[0], q[2], q[3]), amostra, meio)
            else:
                adicionar(saida, (q[0], q[1], q[2]), amostra, meio)
                adicionar(saida, (q[0], q[2], q[3]), amostra, meio)


def caixa(saida, centro, eixos, meias, faixa, amostra='membros', faces='frente cima lados fundo'):
    """Caixa low poly: eixos = 3 vetores unitários (x, y, z da caixa), meias = meias-medidas."""
    a, b = faixa
    c = np.array(centro, float)
    canto = lambda sx, sy, sz: c + sx * meias[0] * eixos[0] + sy * meias[1] * eixos[1] + sz * meias[2] * eixos[2]
    todas = dict(frente=[((-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1))],
                 tras=[((1, -1, -1), (-1, -1, -1), (-1, 1, -1), (1, 1, -1))],
                 cima=[((-1, 1, -1), (-1, 1, 1), (1, 1, 1), (1, 1, -1))],
                 lados=[((-1, -1, -1), (-1, -1, 1), (-1, 1, 1), (-1, 1, -1)), ((1, -1, 1), (1, -1, -1), (1, 1, -1), (1, 1, 1))],
                 fundo=[((-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1))])
    uvs = [(a + 0.5, TEX - 1), (b - 0.5, TEX - 1), (b - 0.5, 1), (a + 0.5, 1)]
    for nome in faces.split():
        for f in todas[nome]:
            q = [(canto(*k), uvs[i]) for i, k in enumerate(f)]
            adicionar(saida, (q[0], q[1], q[2]), amostra, c)
            adicionar(saida, (q[0], q[2], q[3]), amostra, c)


ICOSAEDRO = None


def icosfera(sub):
    global ICOSAEDRO
    f = (1 + 5 ** 0.5) / 2
    V = [(-1, f, 0), (1, f, 0), (-1, -f, 0), (1, -f, 0), (0, -1, f), (0, 1, f), (0, -1, -f), (0, 1, -f),
         (f, 0, -1), (f, 0, 1), (-f, 0, -1), (-f, 0, 1)]
    V = [np.array(v) / np.linalg.norm(v) for v in V]
    F = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6),
         (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10),
         (8, 6, 7), (9, 8, 1)]
    tris = [(V[a], V[b], V[c]) for a, b, c in F]
    for _ in range(sub):
        novos = []
        for a, b, c in tris:
            ab, bc, ca = [(x + y) / np.linalg.norm(x + y) for x, y in ((a, b), (b, c), (c, a))]
            novos += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        tris = novos
    return tris


ESFERAS = {}


def esfera(saida, centro, raio, giro, amostra, sub=1, piao=False):
    """Bola low poly (icosaedro subdividido) com textura em latitude/longitude, rolando (em torno de x) ou
    girando como pião, na ponta do dedo (em torno de y)."""
    if sub not in ESFERAS:
        ESFERAS[sub] = icosfera(sub)
    R = rot(ry=giro) if piao else rot(rx=giro, rz=giro * 0.3)
    c = np.array(centro, float)
    for tri in ESFERAS[sub]:
        uv = []
        for p in tri:
            uv.append([(math.atan2(p[2], p[0]) / (2 * math.pi)) % 1 * (TEX - 0.01),
                       math.acos(max(-1.0, min(1.0, p[1]))) / math.pi * (TEX - 0.01)])
        uv = np.array(uv)
        if uv[:, 0].max() - uv[:, 0].min() > TEX / 2:   # costura da longitude
            uv[uv[:, 0] < TEX / 2, 0] += TEX
        pts = [(c + raio * (R @ p), tuple(u)) for p, u in zip(tri, uv)]
        adicionar(saida, pts, amostra, c)


def broto(saida, centro, raio, amostra):
    """Botão de flor low poly: um octaedro (8 triângulos)."""
    c = np.array(centro, float)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                adicionar(saida, ((c + (sx * raio, 0, 0), (8, 8)), (c + (0, sy * raio, 0), (32, 8)),
                                  (c + (0, 0, sz * raio), (20, 40))), amostra, c)


def objetos(cfg, pose, juntas, tris, efeitos, ossos=None, aplicar=None):
    """Os objetos do esporte: bolas, cesta, barra, bola de pilates, tapete (a água é desenhada à parte)."""
    chao = cfg['chao']
    for ob in cfg['objetos']:
        tipo = ob['tipo']
        if tipo == 'bola':
            x, h, z = pose['bola']
            livre = np.array([x, chao + ob['raio'] + h, z])
            pos = livre
            for lado in 'ed':
                peso = pose['bola_' + lado]
                if peso > 0:
                    S, E, P, frente = juntas['b' + lado]
                    na_mao = P + (P - E) / np.linalg.norm(P - E) * ob['raio'] * 0.9 + frente * ob['raio'] * 0.4
                    pos = pos + (na_mao - pos) * peso
            if pose['bola_pe'] > 0:
                H, K, F, R = juntas['pd']
                no_pe = F + R @ np.array([0, -cfg['perna']['tornozelo'] * 0.2, cfg['perna']['pe'] * 0.9]) + np.array([0, ob['raio'] * 0.5, 0])
                pos = pos + (no_pe - pos) * pose['bola_pe']
            esfera(tris, pos, ob['raio'], pose['bola_giro'], ('obj', ob['textura']), sub=0 if ob['raio'] < 28 else 1,
                   piao=pose.get('bola_piao', 0) > 0.5)
            efeitos['bola'] = pos
        elif tipo == 'bolao':     # bola de pilates
            x, h, z = pose['bolao']
            esfera(tris, (x, chao + ob['raio'] + h, z), ob['raio'], pose.get('bolao_giro', 0.0), ('obj', 'pilates'), sub=1)
        elif tipo == 'halteres':  # um halter em cada mão, atravessado no punho
            for lado in 'ed':
                S, E, P, frente = juntas['b' + lado]
                F = quadro_mao(E, P, frente)
                c = P + F[:, 0] * ob.get('na_mao', 12)
                eixo = F[:, 1]
                meia = ob['comprimento'] / 2
                tubo(tris, [(c - eixo * meia, ob['raio_barra'], 0), (c + eixo * meia, ob['raio_barra'], 1)], (0, 64),
                     F[:, 2], n=4, amostra=('obj', 'metal'))
                for s_ in (-1, 1):
                    for d, r, l in ob['anilhas']:
                        cc = c + eixo * s_ * d
                        tubo(tris, [(cc - eixo * l / 2, r, 0), (cc + eixo * l / 2, r, 1)], (0, 64), F[:, 2], n=6,
                             amostra=('obj', 'metal'))
        elif tipo == 'barra':     # barra com anilhas entre as duas mãos
            Pe, Pd = juntas['be'][2], juntas['bd'][2]
            meio = (Pe + Pd) / 2
            eixo = Pd - Pe
            eixo /= max(np.linalg.norm(eixo), 1e-6)
            meia = ob['comprimento'] / 2
            tubo(tris, [(meio - eixo * meia, ob['raio_barra'], 0), (meio + eixo * meia, ob['raio_barra'], 1)],
                 (0, 64), np.array([0, 0, 1.0]), n=4, amostra=('obj', 'metal'))
            for s in (-1, 1):
                for k, (d, r, l) in enumerate(ob['anilhas']):
                    c = meio + eixo * s * d
                    tubo(tris, [(c - eixo * l / 2, r, 0), (c + eixo * l / 2, r, 1)], (0, 64), np.array([0, 0, 1.0]),
                         n=6, amostra=('obj', 'metal'))
        elif tipo == 'cesta':
            x, y, z = ob['pos']
            aro = np.array([x, chao + y, z])
            n = 8
            pts = [aro + ob['raio'] * np.array([math.cos(2 * math.pi * k / n), 0, math.sin(2 * math.pi * k / n)]) for k in range(n)]
            for k in range(n):   # aro (anel fino) e rede (cone aberto)
                a, b = pts[k], pts[(k + 1) % n]
                caixa(tris, (a + b) / 2, base3(b - a), (np.linalg.norm(b - a) / 2, 3, 3), (0, 64), ('obj', 'aro'), 'frente tras cima fundo')
                fundo_a = aro + (a - aro) * 0.6 + np.array([0, -ob['raio'] * 1.2, 0])
                fundo_b = aro + (b - aro) * 0.6 + np.array([0, -ob['raio'] * 1.2, 0])
                for q in ((a, b, fundo_b), (a, fundo_b, fundo_a)):
                    for ordem in (q, q[::-1]):
                        tris.append((np.array(ordem), np.array([(1, 1), (60, 1), (60, 60)], float), ('obj', 'rede')))
            if ob.get('tabela', True):
                tab = aro + np.array([ob['tabela_x'], ob['raio'] * 1.3, -ob['raio'] * 1.2])
                caixa(tris, tab, (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])),
                      (ob['raio'] * 1.8, ob['raio'] * 1.3, 4), (0, 64), ('obj', 'tabela'), 'frente tras lados cima')
        elif tipo == 'saco':      # saco de pancada pendurado por uma corrente (a corrente sai pelo alto do quadro)
            x, y, z = ob['pivo']
            topo = np.array([x, chao + y, z], float)
            R = rot(*pose['saco'])
            baixo = R @ np.array([0, -1.0, 0])
            frente = R @ np.array([0, 0, 1.0])
            a = topo + baixo * ob['corrente']
            fim = a + baixo * ob['comprimento']
            tubo(tris, [(topo + np.array([0, 400.0, 0]), 4, 0), (a, 4, 1)], (0, 64), frente, n=3, amostra=('obj', 'corrente'))
            r = ob['raio']
            tubo(tris, [(a, 0.0, 0.0), (a + baixo * 9, r * 0.9, 0.05), (a + baixo * 22, r, 0.12),
                        (fim - baixo * 18, r, 0.9), (fim, 0.0, 1.0)], (0, 64), frente, n=7, amostra=('obj', 'saco'))
            efeitos['saco'] = (a, fim)
        elif tipo == 'ramos':     # hastes finas com botões de flor presas ao corpo; dobram mais na ponta (pose 'ramos')
            osso = ob.get('osso', 'corpo')
            z = ob.get('z', 0.0)
            P0 = no_mundo(cfg, ob['pivo'], z)
            alcance = max(math.dist(ob['pivo'], xy) for h in ob['hastes'] for xy in h)
            dobra = np.array(pose['ramos'], float)

            def ponto(xy):
                q = no_mundo(cfg, xy, z)
                return aplicar(osso, P0 + rot(*(dobra * math.dist(ob['pivo'], xy) / alcance)) @ (q - P0))
            frente = ossos[osso][0][:, 2]
            for h in ob['hastes']:
                pts = [ponto(xy) for xy in h]
                for a, b in zip(pts, pts[1:]):
                    tubo(tris, [(a, ob['raio'], 0.0), (b, ob['raio'], 1.0)], (0, 64), frente, n=3,
                         amostra=('obj', ob['cor']))
            for xy, r, c in ob['botoes']:
                broto(tris, ponto(xy), r, ('obj', c))
        elif tipo == 'tapete':
            x0, x1, z0, z1 = ob['area']
            caixa(tris, ((x0 + x1) / 2, chao - 2, (z0 + z1) / 2), (np.array([1.0, 0, 0]), np.array([0, 1.0, 0]), np.array([0, 0, 1.0])),
                  ((x1 - x0) / 2, 3, (z1 - z0) / 2), (0, 64), ('obj', 'tapete'), 'cima frente lados')


def base3(eixo):
    eixo = eixo / max(np.linalg.norm(eixo), 1e-6)
    u, w = base_ortogonal(eixo, np.array([0, 1.0, 0]))
    return (eixo, u, w)


def geometria(cfg, malhas, pose):
    """Todos os triângulos do quadro em coordenadas do mundo: [(3×3 pontos, 3×2 uv, amostra)]."""
    ossos, juntas, aplicar = montar(cfg, pose)
    tris = []
    for m in malhas:
        R, P, P0 = ossos[m['osso']]
        V = P + (m['V'] - P0) @ R.T
        for (a, b, c), s in zip(m['T'], m['S']):
            tris.append((V[[a, b, c]], m['UV'][[a, b, c]], s))
    b = cfg['braco']
    mao = cfg['mao']
    for lado in 'ed':
        S, E, P, frente = juntas['b' + lado]
        tubo(tris, [(S - (E - S) * 0.12, b['r_ombro'], 0.0), (S + (E - S) * 0.5, b['r_biceps'], 0.25),
                    (E + (E - S) * 0.08, b['r_cotovelo'], 0.5)], FAIXAS['braco'], frente)
        tubo(tris, [(E - (P - E) * 0.1, b['r_cotovelo'], 0.5), (P, b['r_punho'], 1.0)], FAIXAS['braco'], frente)
        eixo = (P - E) / max(np.linalg.norm(P - E), 1e-6)
        if mao['tipo'] == 'luva':
            tubo(tris, [(P - eixo * 4, mao['r_cos'], 0.0), (P + eixo * mao['cos'], mao['r_mao'], 0.35),
                        (P + eixo * (mao['cos'] + mao['mao'] * 0.62), mao['r_mao'] * 0.92, 0.85),
                        (P + eixo * (mao['cos'] + mao['mao']), 0.0, 1.0)], FAIXAS['mao'], frente, n=6)
        else:
            r = b['r_punho']
            comp = mao.get('comprimento', r * 2.6)
            tubo(tris, [(P - eixo * 2, r, 0.0), (P + eixo * comp * 0.5, r * mao.get('largura', 1.35), 0.55),
                        (P + eixo * comp, 0.0, 1.0)], FAIXAS['mao'], frente)
    p = cfg['perna']
    for lado in ('' if cfg.get('sem_pernas') else 'ed'):
        H, K, F, R = juntas['p' + lado]
        cima = R[:, 1]
        tubo(tris, [(H + cima * p['r_coxa'] * 0.5, p['r_coxa'], 0.0), (K, p['r_coxa'] * 0.86, 0.5)], FAIXAS['perna'], R[:, 2])
        tubo(tris, [(K + (K - F) * 0.06, p['r_joelho'], 0.5), (F, p['r_tornozelo'], 1.0)], FAIXAS['perna'], R[:, 2])
        sinal = -1 if lado == 'e' else 1
        frente = R @ np.array([0.18 * sinal, 0, 1.0])
        frente /= np.linalg.norm(frente)
        lado_v = np.cross(cima, frente)
        lado_v /= np.linalg.norm(lado_v)
        caixa(tris, F - cima * p['tornozelo'] / 2 + frente * p['pe'] * 0.3, (lado_v, cima, frente),
              (p['r_tornozelo'] + 3, p['tornozelo'] / 2 + 2, p['pe'] / 2), FAIXAS['pe'], faces='frente cima lados')
    efeitos = {}
    objetos(cfg, pose, juntas, tris, efeitos, ossos, aplicar)
    return tris, ossos, juntas, aplicar, efeitos


# ---------- 4. render estilo PS1 ----------

BAYER = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + 0.5) / 16
LUZ = np.array([-0.45, 0.6, 0.66]) / np.linalg.norm([-0.45, 0.6, 0.66])


class Camera:
    def __init__(self, guinada=20.0, inclinacao=6.0, dist=2600.0, foco=700.0):
        g, i = math.radians(guinada), math.radians(inclinacao)
        self.pos = dist * np.array([math.sin(g) * math.cos(i), math.sin(i), math.cos(g) * math.cos(i)])
        self.f = -self.pos / np.linalg.norm(self.pos)
        r = np.cross(self.f, [0, 1.0, 0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.foco = foco
        self.k, self.dx, self.dy = 1.0, LARG / 2, ALT / 2

    def bruto(self, p):
        d = np.atleast_2d(p) - self.pos
        z = d @ self.f
        return self.foco * (d @ self.r) / z, -self.foco * (d @ self.u) / z, z

    def projetar(self, p):
        x, y, z = self.bruto(p)
        # vértices presos na grade de pixels (o "tremido" do PS1)
        return np.round(self.dx + self.k * x), np.round(self.dy + self.k * y), z


def amostrar(texs, amostra, u, v, rosto):
    if amostra == 'membros' or isinstance(amostra, tuple):
        t = texs['membros'] if amostra == 'membros' else texs['obj'][amostra[1]]
        return t[np.clip(v.astype(int), 0, TEX - 1), np.clip(u.astype(int) % TEX, 0, TEX - 1)]
    carta = texs['carta']
    x0, y0, lado = carta['caixa']
    base = carta[{'carta': 'corpo', 'base': 'base', 'verso': 'verso'}[amostra]]
    cor_ = base[np.clip(((v - y0) * TEX / lado).astype(int), 0, TEX - 1),
                np.clip(((u - x0) * TEX / lado).astype(int), 0, TEX - 1)]
    if amostra in ('carta', 'base') and carta['rosto']:
        rx0, ry0, rx1, ry1 = carta['rosto']
        f = (u >= rx0) & (u < rx1) & (v >= ry0) & (v < ry1)
        if f.any():
            t = carta['rostos'][rosto]
            cor_[f] = t[np.clip(((v[f] - ry0) * TEX / (ry1 - ry0)).astype(int), 0, TEX - 1),
                        np.clip(((u[f] - rx0) * TEX / (rx1 - rx0)).astype(int), 0, TEX - 1)]
    return cor_


def rasterizar(tris, cam, texs, rosto, cor, alfa, zbuf, pontilhado=False):
    for p, uv, amostra in tris:
        sx, sy, sz = cam.projetar(p)
        if (sz <= 1).any():
            continue
        ar = (sx[1] - sx[0]) * (sy[2] - sy[0]) - (sx[2] - sx[0]) * (sy[1] - sy[0])
        if ar >= 0:          # de costas (ou sem área depois de presa na grade)
            continue
        x0, x1 = int(max(sx.min(), 0)), int(min(sx.max(), LARG - 1))
        y0, y1 = int(max(sy.min(), 0)), int(min(sy.max(), ALT - 1))
        if x0 > x1 or y0 > y1:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        w0 = (sx[1] - X) * (sy[2] - Y) - (sx[2] - X) * (sy[1] - Y)
        w1 = (sx[2] - X) * (sy[0] - Y) - (sx[0] - X) * (sy[2] - Y)
        w2 = (sx[0] - X) * (sy[1] - Y) - (sx[1] - X) * (sy[0] - Y)
        dentro = (w0 <= 0) & (w1 <= 0) & (w2 <= 0)
        if pontilhado:    # transparência do PS1: só metade dos pixels, em xadrez
            dentro &= ((X.astype(int) + Y.astype(int)) % 2 == 0)
        if not dentro.any():
            continue
        b0, b1, b2 = w0 / ar, w1 / ar, w2 / ar
        z = b0 * sz[0] + b1 * sz[1] + b2 * sz[2]
        zona = zbuf[y0:y1 + 1, x0:x1 + 1]
        ok = dentro & (z < zona)
        if not ok.any():
            continue
        # textura sem correção de perspectiva (afim), como no PS1
        u = (b0 * uv[0, 0] + b1 * uv[1, 0] + b2 * uv[2, 0])[ok]
        v = (b0 * uv[0, 1] + b1 * uv[1, 1] + b2 * uv[2, 1])[ok]
        n = np.cross(p[1] - p[0], p[2] - p[0])
        n /= np.linalg.norm(n)
        luz = 0.74 + 0.42 * max(0.0, float(n @ LUZ))
        zona[ok] = z[ok]
        cor[y0:y1 + 1, x0:x1 + 1][ok] = amostrar(texs, amostra, u, v, rosto) * luz
        alfa[y0:y1 + 1, x0:x1 + 1][ok] = 255


def dither(cor_, alfa):
    """Reduz as cores a PASSO_COR níveis com o dither ordenado 4×4 (como o PS1 fazia na saída de vídeo)."""
    limiar = np.tile(BAYER, (ALT // 4 + 1, LARG // 4 + 1))[:ALT, :LARG, None]
    q = np.floor(np.clip(cor_, 0, 255) / PASSO_COR + limiar) * PASSO_COR
    return np.dstack([np.clip(q, 0, 255), alfa]).astype(np.uint8)


def estrela(desenho, x, y, r, pontas=8, cor_=(255, 216, 74)):
    pts = []
    for k in range(pontas * 2):
        a = math.pi * k / pontas
        rr = r if k % 2 == 0 else r * 0.5
        pts.append((x + rr * math.cos(a), y + rr * math.sin(a)))
    desenho.polygon(pts, fill=cor_, outline=CONTORNO)


def agua(cfg, pose):
    """Superfície da água: uma grade low poly com ondas, desenhada em pontilhado (meio transparente)."""
    ob = next(o for o in cfg['objetos'] if o['tipo'] == 'agua')
    x0, x1, z0, z1 = ob['area']
    nx, nz = 8, 3
    t = pose['t']
    grade = {}
    for i in range(nx + 1):
        for j in range(nz + 1):
            x = x0 + (x1 - x0) * i / nx
            z = z0 + (z1 - z0) * j / nz
            grade[i, j] = np.array([x, cfg['chao'] + ob['nivel'] + 6 * math.sin(2 * math.pi * (2 * t + i / 3 + j / 2)), z])
    tris = []
    for i in range(nx):
        for j in range(nz):
            a, b, c, d = grade[i, j], grade[i + 1, j], grade[i + 1, j + 1], grade[i, j + 1]
            uv = lambda ii, jj: (ii * 63.9 / nx, jj * 63.9 / nz)
            for q in (((a, uv(i, j)), (d, uv(i, j + 1)), (c, uv(i + 1, j + 1))), ((a, uv(i, j)), (c, uv(i + 1, j + 1)), (b, uv(i + 1, j)))):
                tris.append((np.array([q[0][0], q[1][0], q[2][0]]), np.array([q[0][1], q[1][1], q[2][1]]), ('obj', 'agua')))
    # a parede da frente: o que está dentro d'água aparece através dela
    fundo = cfg['chao'] + ob['nivel'] - ob.get('fundo', 300)
    for i in range(nx):
        a, b = grade[i, nz], grade[i + 1, nz]
        c, d = np.array([b[0], fundo, b[2]]), np.array([a[0], fundo, a[2]])
        ua, ub = i * 63.9 / nx, (i + 1) * 63.9 / nx
        for q in (((a, (ua, 0)), (b, (ub, 0)), (c, (ub, 63.9))), ((a, (ua, 0)), (c, (ub, 63.9)), (d, (ua, 63.9)))):
            for o in (q, q[::-1]):
                tris.append((np.array([o[0][0], o[1][0], o[2][0]]), np.array([o[0][1], o[1][1], o[2][1]]), ('obj', 'agua')))
    return tris


def render(cfg, malhas, texs, pose, cam):
    tris, ossos, juntas, aplicar, efeitos = geometria(cfg, malhas, pose)
    cor_ = np.zeros((ALT, LARG, 3))
    alfa = np.zeros((ALT, LARG))
    zbuf = np.full((ALT, LARG), np.inf)
    T = np.array(pose['pos'], float)
    # sombra no chão: um disco low poly achatado, sem suavização e meio transparente
    sombra = np.zeros((ALT, LARG))
    if pose['sombra'] > 0.05 and not any(o['tipo'] == 'agua' for o in cfg['objetos']):
        raio = cfg.get('raio_sombra', 150) * (1 - min(0.5, max(0.0, T[1] - cfg.get('altura_pose', 0)) / 300))
        pts = np.array([[T[0] + raio * math.cos(a), cfg['chao'], T[2] + raio * 0.55 * math.sin(a)]
                        for a in np.linspace(0, 2 * math.pi, 9)[:-1]])
        sx, sy, _ = cam.projetar(pts)
        im = Image.new('L', (LARG, ALT), 0)
        ImageDraw.Draw(im).polygon(list(zip(sx, sy)), fill=int(70 * pose['sombra']))
        sombra = np.array(im).astype(float)
    rasterizar(tris, cam, texs, pose['rosto'], cor_, alfa, zbuf)
    if any(o['tipo'] == 'agua' for o in cfg['objetos']):
        rasterizar(agua(cfg, pose), cam, texs, pose['rosto'], cor_, alfa, zbuf, pontilhado=True)
    # efeitos por cima: impacto dos golpes e estrelinhas de tonto
    efeito = Image.new('RGBA', (LARG, ALT), (0, 0, 0, 0))
    d = ImageDraw.Draw(efeito)
    for lado in 'ed':
        forca = (pose['pow_' + lado] - 0.8) / 0.2
        if forca > 0:
            S, E, P, _ = juntas['b' + lado]
            alc = cfg['mao'].get('cos', 0) + cfg['mao'].get('mao', 0) + 30
            ponta = P + (P - E) / np.linalg.norm(P - E) * alc
            sx, sy, _ = cam.projetar(ponta)
            estrela(d, sx[0], sy[0], (4 + 9 * forca) * cam.k)
        forca = (pose['pow_p' + lado] - 0.8) / 0.2
        if forca > 0:
            H, K, F, R = juntas['p' + lado]
            ponta = F + (F - K) / np.linalg.norm(F - K) * 40
            sx, sy, _ = cam.projetar(ponta)
            estrela(d, sx[0], sy[0], (4 + 9 * forca) * cam.k)
        forca = (pose['pow_j' + lado] - 0.8) / 0.2
        if forca > 0:   # joelhada
            H, K, F, R = juntas['p' + lado]
            sx, sy, _ = cam.projetar(K + R[:, 2] * 34 + R[:, 1] * 10)
            estrela(d, sx[0], sy[0], (4 + 9 * forca) * cam.k)
    if pose['tonto'] > 0.05:
        topo = aplicar('corpo', no_mundo(cfg, cfg['topo_cabeca'], 0))
        for k in range(3):
            a = pose['giro'] * 2 * math.pi + k * 2 * math.pi / 3
            p = topo + np.array([70 * math.cos(a), 10 + 8 * math.sin(2 * a), 45 * math.sin(a)])
            if math.sin(a) > -0.3:
                sx, sy, _ = cam.projetar(p)
                estrela(d, sx[0], sy[0], 7 * pose['tonto'] * cam.k, pontas=4)
    ef = np.array(efeito)
    tem = ef[..., 3] > 0
    cor_[tem] = ef[tem][:, :3]
    alfa[tem] = 255
    alfa = np.where((alfa == 0) & (sombra > 0), sombra, alfa)
    return dither(cor_, alfa)


def enquadrar(cfg, malhas, anims, cam):
    """Zoom e posição para que tudo caiba no quadro com o chão sempre na mesma altura (CHAO_TELA)."""
    xs, ys = [], []
    for poses in anims.values():
        for pose in poses[::3]:
            tris, _, _, aplicar, _ = geometria(cfg, malhas, pose)
            pts = np.array([p for t in tris if t[2] != ('obj', 'corrente') for p in t[0]])
            if pose['tonto'] > 0.05:   # as estrelinhas de tonto giram em volta da cabeça (ver render)
                topo = aplicar('corpo', no_mundo(cfg, cfg['topo_cabeca'], 0))
                pts = np.vstack([pts, topo + [[-80, 0, 0], [80, 0, 0], [0, 30, 0]]])
            x, y, _ = cam.bruto(pts)
            xs += [x.min(), x.max()]
            ys += [y.min()]
    if any(o['tipo'] == 'agua' for o in cfg['objetos']):
        ob = next(o for o in cfg['objetos'] if o['tipo'] == 'agua')
        x, y, _ = cam.bruto(np.array([[0, cfg['chao'] + ob['nivel'] - 60, 0]]))
        chao_y = y[0]
    else:
        _, y, _ = cam.bruto(np.array([[0, cfg['chao'], 0]]))
        chao_y = y[0]
    x0, x1, topo = min(xs) - 14, max(xs) + 14, min(ys) - 10
    k = min((CHAO_TELA - 0.03) * ALT / (chao_y - topo), 0.94 * LARG / (x1 - x0), cfg.get('zoom_max', 1.6))
    cam.k = k
    cam.dx = LARG / 2 - k * (x0 + x1) / 2
    cam.dy = CHAO_TELA * ALT - k * chao_y
    return cam


# ---------- 5. poses ----------

def chaves_para_pose(cfg, chaves, t):
    """Interpola as poses-chave (cada chave herda o que não mudou da anterior; a primeira parte da pose da
    carta; a última volta para a primeira)."""
    estados, atual = [], pose_base(cfg)
    for ti, d in chaves:
        atual = {**atual, **d}
        for l in 'ed':   # ângulos novos valem mais que a posição da chave anterior
            if 'b' + l in d and 'm' + l not in d:
                atual['m' + l] = atual['c' + l] = None
        estados.append((ti, com_maos(cfg, dict(atual))))
    for i, (ti, a) in enumerate(estados):
        tj, b = estados[i + 1] if i + 1 < len(estados) else (1.0 + estados[0][0], estados[0][1])
        if ti <= t < tj or i == len(estados) - 1:
            s = (t - ti) / (tj - ti) if tj > ti else 0.0
            s = min(max(s, 0.0), 1.0)
            s = s * s * (3 - 2 * s)
            pose = {}
            for k, va in a.items():
                vb = b.get(k, va)
                if isinstance(va, str) or va is None or vb is None:
                    pose[k] = va
                elif isinstance(va, tuple):
                    pose[k] = tuple(x + (y - x) * s for x, y in zip(va, vb))
                else:
                    pose[k] = va + (vb - va) * s
            pose['t'] = t
            return pose
    return dict(estados[0][1])


def animacoes(cfg, poses):
    anims = {}
    for nome in ('esporte', 'vitoria', 'derrota'):
        quadros = []
        for i in range(N_QUADROS):
            t = i / N_QUADROS
            pose = chaves_para_pose(cfg, poses[nome], t)
            pose['giro'] = t * 2
            if pose['rosto'] == 'neutro' and 0.90 < t < 0.95:
                pose['rosto'] = 'piscada'
            quadros.append(pose)
        anims[nome] = quadros
    # giro: o personagem inteiro flutua e gira (as pernas penduradas giram junto)
    base = chaves_para_pose(cfg, poses.get('giro', poses['esporte'][:1]), 0.0)
    giro = []
    for i in range(N_QUADROS):
        sinais = {}
        for l, s in (('e', -1), ('d', 1)):
            q = no_mundo(cfg, cfg['pernas'][l][0])
            sinais['p' + l] = (q[0] + s * 12, 30 + cfg['perna']['canela'] * 0.15, 0)
            sinais['j' + l] = (s * 0.5, 0, 0.8)
        pose = com_maos(cfg, dict(base, raiz=(0, 360 * i / N_QUADROS, 0), flutua=1.0, sombra=0.6,
                                  pos=(0, 30 + 6 * math.sin(4 * math.pi * i / N_QUADROS), 0), **sinais))
        pose['t'] = i / N_QUADROS
        giro.append(pose)
    anims['giro'] = giro
    return anims


def m(base, **kw):
    """Uma pose-chave: a base com alguns valores trocados."""
    return {**base, **kw}


# ---------- personagens ----------
# Cada personagem: onde ele está na carta, as peças, o rosto, os pontos do esqueleto (como a carta desenhou),
# medidas e roupa dos membros, objetos e as poses do esporte, da vitória e da derrota.

PERSONAGENS = {}


def personagem(arquivo, nome, esporte, poses, **kw):
    cfg = dict(arquivo=arquivo, nome=nome, esporte=esporte, poses=poses,
               corpo=dict(borda=52, dentro=5, espessura=0.3), pecas={}, remendos=[], remover=[], luvas_brancas=[],
               tronco=[], atras=[],
               fora=[], manter_brancos=[], incluir=[], olhos=[], boca=None, roupa={}, mao=dict(tipo='punho'), objetos=[],
               braco={}, perna={}, pele=PELE_CLARA)
    for k, v in kw.items():
        cfg[k] = {**cfg[k], **v} if isinstance(v, dict) and isinstance(cfg.get(k), dict) and k != 'pecas' else v
    PERSONAGENS[arquivo] = cfg


# --- Boxe ---

def poses_serralha(cfg, g):
    """Serralha: a guarda é a pose da carta (luva esquerda alta, direita na frente da barriga)."""
    abaixa = dict(pos=(0, -10, 0), flor=(0, 0, -5), botao=(0, 0, 4))
    jab = dict(pos=(-14, -2, 0), raiz=(0, -16, -4), be=(-92, -6, -4, 0), pow_e=1.0, flor=(0, 0, 12), botao=(0, 0, 8))
    direto = dict(pos=(14, -2, 0), raiz=(0, 16, 5), bd=(94, -6, 4, 0), pow_d=1.0, flor=(0, 0, -10), botao=(0, 0, -8))
    volta = dict(pow_e=0.0, pow_d=0.0, pos=(0, 0, 0), raiz=(0, 0, 0), be=g['be'], bd=g['bd'],
                 flor=(0, 0, 0), botao=(0, 0, 0))
    # esquiva: abaixa e inclina para o lado com a guarda no lugar (a flor vai junto, atrasada)
    esquiva = dict(pos=(-20, -24, 0), raiz=(0, -8, 12), flor=(0, 0, -16), botao=(0, 0, -12))
    esporte = [(0.00, {}), (0.08, abaixa), (0.16, dict(pos=(0, 0, 0))), (0.21, jab), (0.27, {}),
               (0.33, volta), (0.40, abaixa), (0.46, direto), (0.52, {}), (0.58, volta), (0.63, jab), (0.67, volta),
               (0.74, esquiva), (0.80, {}), (0.87, volta), (0.93, abaixa)]
    cima = dict(be=(-158, -10, -24, 0), bd=(158, -10, 24, 0))
    vitoria = [(0.00, dict(cima, rosto='feliz')),
               (0.12, dict(pos=(0, -18, 0), pe=(-70, 0, 8), pd=(70, 0, -8), flor=(0, 0, -8), botao=(0, 0, 6))),
               (0.24, dict(pos=(0, 46, 0), pe=(-60, 40, 8), pd=(60, 40, -8), flor=(0, 0, 10), botao=(0, 0, -8))),
               (0.36, dict(pos=(0, -16, 0), pe=(-70, 0, 8), pd=(70, 0, -8), flor=(0, 0, -6), botao=(0, 0, 5))),
               (0.46, dict(pos=(0, 0, 0), flor=(0, 0, 0), botao=(0, 0, 0))),
               (0.56, dict(be=(-118, -10, -62, 0), raiz=(0, -10, -4))),
               (0.64, dict(be=(-158, -10, -24, 0), raiz=(0, 0, 0))),
               (0.72, dict(bd=(118, -10, 62, 0), raiz=(0, 10, 4))),
               (0.80, dict(bd=(158, -10, 24, 0), raiz=(0, 0, 0))),
               (0.90, dict(rosto='piscada')), (0.93, dict(rosto='feliz'))]
    caido = dict(pos=(0, -24, 0), corpo=(22, 0, 0), be=(-14, -18, -8, -10), bd=(14, -18, 8, -10),
                 pe=(-74, 0, 10), pd=(74, 0, -6), flor=(0, 0, 38), botao=(0, 0, 26), rosto='triste', tonto=1.0)
    derrota = [(0.00, dict(caido, raiz=(0, 0, -4), pos=(-6, -24, 0))),
               (0.25, dict(pos=(0, -28, 0), raiz=(0, 0, 0), flor=(0, 0, 42))),
               (0.50, dict(raiz=(0, 0, 4), pos=(6, -24, 0), flor=(0, 0, 36))),
               (0.75, dict(pos=(0, -28, 0), raiz=(0, 0, 0), flor=(0, 0, 42)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    35, 'serralha', 'Boxe', poses_serralha,
    recorte=(140, 50, 580, 580), semente=(210, 330), pelve=(210, 476),
    pele=(226, 193, 170), cor_boca=(146, 74, 58),
    luvas_brancas=[(18, 198, 108, 312), (212, 338, 308, 420)],
    rosto=(190, 118, 312, 256), olhos=[(219, 137, 249, 155), (263, 143, 295, 161)], boca=(221, 195, 257, 216),
    topo_cabeca=(262, 70),
    corpo=dict(borda=52, dentro=5, espessura=0.32),
    pecas=dict(
        # a flor amarela fica na frente do botão; o cálice verde e a haste descem até a folha
        flor=dict(poligono=[(20, 58), (162, 58), (162, 162), (154, 236), (116, 234), (106, 188), (20, 188)],
                  cor=(250, 224, 60), extras=[[(108, 150), (160, 150), (156, 236), (118, 234)]],
                  borda=16, dentro=1, espessura=0.22, z=16, pivo=(140, 228)),
        botao=dict(poligono=[(118, 0), (210, 0), (210, 150), (192, 150), (192, 262), (160, 262), (160, 150), (118, 150)],
                   borda=11, dentro=1, espessura=0.6, z=-14, pivo=(176, 258)),
    ),
    # a folha continua por trás dos braços desenhados: liga as duas folhas de baixo e o meio atrás da luva
    remendos=[[(30, 330), (168, 318), (176, 412), (40, 418)],
              [(298, 300), (398, 326), (404, 424), (298, 424)],
              [(212, 344), (312, 344), (312, 422), (212, 422)]],
    bracos=dict(e=[(160, 330), (95, 385), (68, 300)], d=[(322, 328), (375, 410), (300, 386)]),
    frente_carta=dict(d=(-38, -10)),
    braco=dict(l1=91, l2=84, r_ombro=21, r_biceps=30, r_cotovelo=18, r_punho=16),
    mao=dict(tipo='luva', cos=18, r_cos=19, mao=62, r_mao=40),
    pernas=dict(e=[(176, 470)], d=[(244, 470)]),
    perna=dict(coxa=62, canela=58, tornozelo=12, pe=52, r_coxa=29, r_joelho=18, r_tornozelo=15),
    chao=-150,
    roupa=dict(calca=('#2B6CB0', 0.5)),
)


def poses_pimentao(cfg, g):
    """Pimentão: treina no saco de pancada só com a direita (dois jabs e um direto) e faz a pose da carta
    (o bíceps). Vence fazendo bíceps duplo e pulando com o punho no alto; perde ajoelhado, com as luvas no chão,
    enquanto o saco balança do lado."""
    guarda = dict(me=(35, -58, 85), ce=(-1, -1, 0.2), md=(-15, -58, 85), cd=(1, -1, 0.2), pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 12, 0), pow_d=0.0, cabo=(0, 0, 0))
    jab = dict(md=(137, 5, 10), cd=(0.3, -1, -0.3), pos=(12, -2, 0), corpo=(0, 0, -6), pow_d=1.0, cabo=(0, 0, 10))
    esporte = [(0.00, dict(guarda, saco=(0, 0, 0))),
               (0.07, dict(pos=(-4, -10, 0), cabo=(0, 0, -6))),
               (0.13, dict(jab, saco=(0, 0, 0))),
               (0.19, dict(guarda, saco=(0, 0, 11))),
               (0.25, dict(jab, saco=(0, 0, -1))),
               (0.31, dict(guarda, saco=(0, 0, 10))),
               (0.39, dict(pos=(-8, -18, 0), corpo=(0, 0, 8), raiz=(0, 4, 0), cabo=(0, 0, -12), saco=(0, 0, -4))),
               (0.47, dict(md=(150, 12, 0), cd=(0.3, -1, -0.3), pos=(24, -6, 0), corpo=(0, 0, -10), raiz=(0, 20, -4),
                           pow_d=1.0, cabo=(0, 0, 16), saco=(0, 0, 0))),
               (0.56, dict(guarda, saco=(0, 0, 18))),
               (0.66, dict(be=g['be'], bd=g['bd'], pos=(0, 6, 0), raiz=(0, 0, 0), cabo=(0, 0, -8), saco=(0, 0, -10))),
               (0.76, dict(pos=(0, 0, 0), cabo=(0, 0, 8), saco=(0, 0, 7))),
               (0.84, dict(pos=(0, 6, 0), cabo=(0, 0, -4), saco=(0, 0, -4))),
               (0.93, dict(guarda, saco=(0, 0, 2)))]
    duplo = dict(me=(-70, 85, 10), ce=(-1, -0.2, 0), md=(70, 85, 10), cd=(1, -0.2, 0))
    vitoria = [(0.00, dict(duplo, rosto='feliz', saco=(0, 0, 3))),
               (0.12, dict(pos=(0, -20, 0))),
               (0.22, dict(pos=(0, 55, 0), md=(10, 178, 5), cd=(1, 0, 0), cabo=(0, 0, 14))),
               (0.34, dict(pos=(0, -18, 0), cabo=(0, 0, -8))),
               (0.44, dict(duplo, pos=(0, 0, 0), cabo=(0, 0, 0))),
               (0.50, dict(saco=(0, 0, -3))),
               (0.54, dict(pos=(0, -20, 0))),
               (0.64, dict(pos=(0, 55, 0), me=(-10, 178, 5), ce=(-1, 0, 0), cabo=(0, 0, -14))),
               (0.76, dict(pos=(0, -18, 0), cabo=(0, 0, 8))),
               (0.86, dict(duplo, pos=(0, 0, 0), cabo=(0, 0, 0))),
               (0.92, dict(rosto='piscada')), (0.96, dict(rosto='feliz'))]
    maos_no_chao = dict(me=(15, -102, 78), ce=(-1, 0, -0.3), md=(-15, -102, 78), cd=(1, 0, -0.3))
    ajoelhado = dict(maos_no_chao, pos=(0, -60, 0), corpo=(24, 0, 0), pe=(-40, 0, -60), pd=(40, 0, -60),
                     je=(-0.1, 0, 1), jd=(0.1, 0, 1), rosto='triste', cabo=(0, 0, 30))
    derrota = [(0.00, dict(ajoelhado, saco=(0, 0, 14))),
               (0.25, dict(pos=(0, -64, 0), corpo=(28, 0, 0), cabo=(0, 0, 36), saco=(0, 0, -12))),
               (0.42, dict(pos=(0, -60, 0), corpo=(24, 0, 0), md=(-10, -50, 95), cabo=(0, 0, 30), saco=(0, 0, 4))),
               (0.52, dict(maos_no_chao, saco=(0, 0, 12))),
               (0.75, dict(pos=(0, -64, 0), corpo=(28, 0, 0), cabo=(0, 0, 36), saco=(0, 0, -12)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    19, 'pimentao', 'Boxe', poses_pimentao,
    recorte=(69, 45, 640, 747), semente=(300, 400), pelve=(285, 432),
    pele=(229, 197, 172),
    luvas_brancas=[(180, 305, 285, 385), (420, 145, 510, 262)], fora=[(430, 140, 515, 262)],
    rosto=(218, 208, 336, 311), olhos=[(227, 221, 261, 261), (291, 226, 329, 256)], boca=(258, 292, 300, 304),
    topo_cabeca=(290, 150),
    corpo=dict(borda=56, dentro=6, espessura=0.36),
    pecas=dict(
        # o cabinho verde, preso entre os gomos de cima
        cabo=dict(poligono=[(235, 55), (340, 55), (340, 168), (235, 168)], cor=(57, 156, 109), tolerancia=60,
                  borda=12, dentro=1, espessura=0.4, z=-8, pivo=(288, 160)),
    ),
    # o pimentão continua atrás do braço esquerdo (e da luva) e do braço direito
    remendos=[[(150, 240), (192, 240), (280, 310), (280, 382), (165, 382), (148, 335)],
              [(352, 250), (408, 248), (408, 335), (398, 368), (352, 368)]],
    bracos=dict(e=[(168, 275), (100, 345), (195, 345)], d=[(362, 272), (405, 352), (458, 245)]),
    frente_carta=dict(e=(-20, -40), d=(-35, 0)),
    braco=dict(l1=92, l2=90, r_ombro=22, r_biceps=32, r_cotovelo=21, r_punho=18),
    mao=dict(tipo='luva', cos=18, r_cos=20, mao=60, r_mao=38),
    pernas=dict(e=[(240, 432)], d=[(330, 432)]),
    perna=dict(coxa=62, canela=58, r_coxa=26, r_joelho=17, r_tornozelo=14, tornozelo=12, pe=50),
    roupa=dict(calca=('#2F7A52', 0.5)),
    objetos=[dict(tipo='saco', pivo=(330, 430, -10), corrente=60, comprimento=200, raio=44)],
)


# --- Muay Thai ---

def poses_agriao(cfg, g):
    """Agrião: da pose da carta (joelho alto, jab de esquerda) vai para a guarda, dá um chute circular de direita
    e duas joelhadas no clinche. Vence pulando de braços para cima e fazendo o wai kru (mãos juntas, reverência);
    perde exausto, curvado com as mãos nas coxas."""
    pes = dict(pe=(-45, 0, 10), pd=(35, 0, -5), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    guarda = dict(pes, me=(37, 50, 60), ce=(-0.5, -1, 0.3), md=(-18, 45, 60), cd=(0.5, -1, 0.3), pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), pow_pd=0.0, pow_je=0.0)
    clinche = dict(me=(75, 22, 100), ce=(-1, -0.4, 0), md=(-65, 22, 100), cd=(1, -0.4, 0))
    joelhada = dict(clinche, pe=(-30, 110, 70), je=(0, 0.5, 1), corpo=(-8, 0, 0), pos=(0, 4, 0), pow_je=1.0)
    esporte = [(0.00, {}),
               (0.10, guarda),
               (0.18, dict(pos=(0, -8, 0))),
               (0.30, dict(pd=(165, 225, 20), jd=(0.3, 1, 0.5), pe=(-40, 0, 0), pow_pd=1.0, corpo=(0, 0, 18),
                           raiz=(0, -20, 0), pos=(-10, -6, 0), md=(40, -110, -40), cd=(1, 0, -0.5))),
               (0.40, guarda),
               (0.48, dict(clinche, pos=(0, -10, 0))),
               (0.58, joelhada),
               (0.66, dict(clinche, **pes, corpo=(0, 0, 0), pos=(0, -10, 0), pow_je=0.0)),
               (0.76, joelhada),
               (0.86, dict(guarda))]
    cima = dict(me=(-40, 130, 10), ce=(-1, 0, 0), md=(40, 130, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **cima, rosto='feliz')),
               (0.12, dict(pos=(0, -20, 0))),
               (0.24, dict(pos=(0, 60, 0), pe=(-40, 70, 10), pd=(40, 70, 10))),
               (0.36, dict(pes, pos=(0, -18, 0))),
               (0.46, dict(pos=(0, 0, 0))),
               (0.56, dict(me=(70, 35, 70), ce=(-1, -1, 0), md=(-65, 30, 70), cd=(1, -1, 0), corpo=(25, 0, 0),
                           rosto='piscada')),
               (0.80, dict(corpo=(28, 0, 0))),
               (0.90, dict(cima, corpo=(0, 0, 0), rosto='feliz'))]
    curvado = dict(pos=(0, -50, 0), corpo=(30, 0, 0), pe=(-45, 0, 10), pd=(40, 0, 10), je=(-0.4, 0, 1), jd=(0.4, 0, 1),
                   me=(22, -113, 43), ce=(-1, 0, -0.3), md=(-28, -114, 43), cd=(1, 0, -0.3), rosto='triste')
    derrota = [(0.00, curvado),
               (0.25, dict(pos=(0, -56, 0), corpo=(34, 0, 0))),
               (0.50, dict(pos=(0, -50, 0), corpo=(30, 0, 0))),
               (0.75, dict(pos=(0, -56, 0), corpo=(34, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    23, 'agriao', 'Muay Thai', poses_agriao,
    recorte=(69, 45, 640, 747), semente=(330, 280), pelve=(312, 285),
    pele=(217, 179, 127),
    luvas_brancas=[(138, 162, 202, 218), (256, 138, 306, 196)],
    fora=[(168, 178, 202, 214), [(280, 170), (314, 170), (314, 202), (280, 202)]],
    manter_brancos=[(295, 35, 380, 66), (262, 235, 365, 322)],
    rosto=(300, 60, 380, 115), olhos=[(312, 76, 328, 89), (346, 71, 363, 84)], boca=(322, 97, 348, 106),
    topo_cabeca=(330, 25),
    corpo=dict(borda=60, dentro=6, espessura=0.3,
               laco=[(205, 40), (250, 15), (300, 20), (372, 38), (392, 55), (410, 70), (412, 150), (412, 215),
                     (375, 225), (362, 240), (362, 318), (305, 320), (305, 425), (262, 425), (262, 320), (268, 300),
                     (268, 238), (240, 232), (205, 215), (205, 120)]),
    # as folhas continuam atrás dos braços
    remendos=[[(222, 165), (285, 165), (285, 210), (222, 210)],
              [(262, 140), (400, 140), (405, 195), (380, 225), (300, 228), (262, 200)]],
    bracos=dict(e=[(250, 170), (215, 185), (190, 196)], d=[(385, 165), (328, 215), (298, 188)]),
    frente_carta=dict(e=(-50, -10), d=(-20, -30)),
    braco=dict(l1=72, l2=64),
    mao=dict(tipo='luva', cos=10, r_cos=12, mao=34, r_mao=20, cor_cos='#C62828'),
    pernas=dict(e=[(290, 280), (158, 258), (250, 395)], d=[(335, 290), (330, 362), (320, 478)]),
    perna=dict(coxa=92, canela=98, tornozelo=16, pe=40),
    chao=-206,
    roupa=dict(calca=('#BE1622', 0.3), barra='#F2F2F2'),
)


def poses_vinagreira(cfg, g):
    """Vinagreira: chute lateral (teep), cotovelada e a pose da carta (joelhada com soco de direita). Vence
    dançando o ram muay, de braços abertos como asas e um joelho no alto; perde sentada abraçando os joelhos,
    com as folhas murchas."""
    pes = dict(pe=(-40, 0, 5), pd=(40, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    guarda = dict(pes, me=(45, 20, 60), ce=(-0.5, -1, 0.3), md=(-30, 15, 60), cd=(0.5, -1, 0.3), pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), pow_pd=0.0, pow_d=0.0, pow_jd=0.0,
                  folha_e=(0, 0, 0), folha_d=(0, 0, 0))
    esporte = [(0.00, dict(folha_e=(0, 0, 0), folha_d=(0, 0, 0))),
               (0.10, guarda),
               (0.22, dict(pd=(175, 105, 30), jd=(1, 0.6, 0.3), pe=(-30, 0, 0), corpo=(0, 0, 16), pos=(-12, -4, 0),
                           pow_pd=1.0, folha_e=(0, 0, -10), folha_d=(0, 0, 12))),
               (0.34, guarda),
               (0.44, dict(me=(95, 12, 45), ce=(0.3, 0.3, 1), raiz=(0, 28, 0), pos=(6, -6, 0), folha_e=(0, 0, 10),
                           folha_d=(0, 0, -8))),
               (0.56, guarda),
               (0.66, dict(be=g['be'], bd=g['bd'], pd=g['pd'], jd=g['jd'], pow_d=1.0, pow_jd=1.0,
                           folha_e=(0, 0, -8), folha_d=(0, 0, 8))),
               (0.78, guarda)]
    asas = dict(me=(-120, 15, 0), ce=(0, -1, 0), md=(120, 15, 0), cd=(0, -1, 0), rosto='feliz')
    vitoria = [(0.00, dict(pes, **asas, pd=(50, 80, 30), jd=(0.5, 0.5, 1), raiz=(0, -25, 0),
                           folha_e=(0, 0, -16), folha_d=(0, 0, 16))),
               (0.25, dict(pes, raiz=(0, 0, 0), pos=(0, -12, 0), me=(-110, -20, 10), md=(110, -20, 10),
                           folha_e=(0, 0, 10), folha_d=(0, 0, -10))),
               (0.50, dict(pe=(-50, 80, 30), je=(-0.5, 0.5, 1), pd=(40, 0, 0), raiz=(0, 25, 0), pos=(0, 0, 0),
                           me=(-120, 15, 0), md=(120, 15, 0), folha_e=(0, 0, -16), folha_d=(0, 0, 16))),
               (0.75, dict(pes, raiz=(0, 0, 0), pos=(0, -12, 0), me=(-110, -20, 10), md=(110, -20, 10),
                           folha_e=(0, 0, 10), folha_d=(0, 0, -10))),
               (0.88, dict(rosto='piscada')), (0.92, dict(rosto='feliz'))]
    sentada = dict(pos=(0, -150, 0), corpo=(20, 0, 0), pe=(-30, 0, 70), pd=(30, 0, 70), je=(-0.2, 1, 0.3),
                   jd=(0.2, 1, 0.3), me=(30, -53, 40), ce=(-1, 0, 0), md=(-30, -53, 40), cd=(1, 0, 0),
                   rosto='triste', folha_e=(0, 0, 24), folha_d=(0, 0, -24))
    derrota = [(0.00, sentada),
               (0.50, dict(corpo=(28, 0, 0), folha_e=(0, 0, 30), folha_d=(0, 0, -30)))]
    for chaves in (esporte, vitoria, derrota):   # a folha de cima balança com a de baixo, um pouco menos
        for _, d in chaves:
            if 'folha_e' in d:
                d['folha_c'] = tuple(v * 0.7 for v in d['folha_e'])
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    59, 'vinagreira', 'Muay Thai', poses_vinagreira,
    recorte=(69, 45, 640, 747), semente=(300, 290),
    pele=(228, 197, 173),
    luvas_brancas=[(314, 165, 362, 214), (420, 194, 464, 240)],
    fora=[(306, 196, 330, 216), (406, 204, 434, 234),
          [(238, 168), (262, 163), (296, 212), (312, 198), (326, 212), (298, 238), (284, 236)]],
    tronco=[[(244, 160), (342, 165), (348, 258), (262, 258)]],
    manter_brancos=[(245, 52, 318, 90), (258, 245, 352, 332)],
    rosto=(262, 72, 330, 130), olhos=[(273, 84, 284, 94), (303, 85, 315, 96)], boca=(281, 111, 300, 121),
    topo_cabeca=(290, 40),
    corpo=dict(borda=58, dentro=6, espessura=0.3,
               laco=[(236, 30), (332, 30), (346, 140), (346, 175), (352, 255), (352, 332), (262, 332), (262, 258),
                     (222, 252), (218, 195), (245, 160), (238, 90)]),
    pecas=dict(
        # duas folhas à esquerda (a de cima e a de baixo) e uma à direita, todas atrás do corpo
        folha_c=dict(poligono=[(120, 80), (210, 105), (262, 150), (266, 188), (214, 165), (164, 143), (120, 125)],
                     cor=(130, 170, 135), tolerancia=70, borda=18, dentro=1, espessura=0.18, z=-14, pivo=(258, 180)),
        folha_e=dict(poligono=[(120, 130), (164, 147), (214, 170), (266, 192), (262, 250), (262, 262), (225, 270),
                               (185, 315), (120, 310)],
                     cor=(130, 170, 135), tolerancia=70, borda=24, dentro=2, espessura=0.18, z=-12, pivo=(258, 250)),
        folha_d=dict(poligono=[(324, 140), (392, 68), (428, 62), (425, 115), (382, 178), (344, 186), (326, 172)],
                     cor=(135, 190, 142), tolerancia=70, borda=18, dentro=1, espessura=0.18, z=-12, pivo=(332, 180)),
    ),
    remendos=[[(244, 160), (342, 165), (348, 258), (262, 258)], [(314, 168), (345, 168), (345, 214), (314, 214)]],
    bracos=dict(e=[(249, 175), (293, 226), (316, 208)], d=[(335, 178), (367, 201), (412, 218)]),
    frente_carta=dict(e=(-25, -30)),
    braco=dict(l1=62, l2=58),
    mao=dict(tipo='luva', cos=10, r_cos=11, mao=34, r_mao=19, cor_cos='#C8283C'),
    pernas=dict(e=[(288, 312), (290, 378), (298, 465)], d=[(330, 304), (401, 258), (360, 389)]),
    perna=dict(coxa=82, canela=88, tornozelo=14, pe=38),
    chao=-172,
    roupa=dict(calca=('#36A9DF', 0.32), barra='#F2F2F2'),
)


# --- Kickboxing ---

def poses_repolho(cfg, g):
    """Repolho (a carta não mostra o rosto): jab, direto e o chute lateral da carta. Vence com os punhos para o
    alto e um giro no ar; perde com um joelho no chão, o punho apoiado e o repolho caído para a frente."""
    pes = dict(pe=(-60, 0, 10), pd=(50, 0, 0), je=(-0.7, 0, 0.5), jd=(0.7, 0, 0.5))
    guarda = dict(pes, me=(40, -10, 80), ce=(-0.5, -1, 0), md=(-60, -10, 80), cd=(0.5, -1, 0), pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), pow_e=0.0, pow_d=0.0, pow_pe=0.0)
    camara = dict(pe=(-80, 120, 20), je=(-1, 0.5, 0.3), corpo=(0, 0, -6))
    esporte = [(0.00, guarda),
               (0.10, dict(me=(-150, 10, 30), ce=(-0.3, -1, 0), pow_e=1.0, raiz=(0, -10, 0))),
               (0.18, guarda),
               (0.26, dict(md=(-170, 10, 60), cd=(0.3, -1, 0), pow_d=1.0, raiz=(0, -30, 0), pos=(-15, 0, 0))),
               (0.36, guarda),
               (0.46, camara),
               (0.56, dict(pe=g['pe'], je=g['je'], be=g['be'], bd=g['bd'], corpo=(0, 0, 0), pow_pe=1.0)),
               (0.66, dict(pow_pe=0.0)),
               (0.74, dict(camara, me=(40, -10, 80), ce=(-0.5, -1, 0), md=(-60, -10, 80), cd=(0.5, -1, 0))),
               (0.84, guarda)]
    cima = dict(me=(-30, 140, 10), ce=(-1, 0, 0), md=(30, 140, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **cima)),
               (0.12, dict(pos=(0, -20, 0))),
               (0.22, dict(pos=(0, 60, 0), flutua=1.0, pe=(-40, 40, 0), pd=(40, 40, 0), raiz=(0, 0, 0))),
               (0.34, dict(raiz=(0, 180, 0), pos=(0, 70, 0))),
               (0.46, dict(raiz=(0, 359, 0), pos=(0, 40, 0))),
               (0.47, dict(raiz=(0, 0, 0))),
               (0.56, dict(pes, pos=(0, -20, 0), flutua=0.0)),
               (0.68, dict(pe=g['pe'], je=g['je'], be=g['be'], bd=g['bd'], pos=(0, 0, 0))),
               (0.84, dict(pes, **cima))]
    ajoelhado = dict(pos=(0, -75, 0), corpo=(26, 0, 0), pe=(-45, 0, -60), je=(0, 0, 1), pd=(45, 0, 70), jd=(0.2, 1, 0.6),
                     me=(10, -120, 60), ce=(-1, 0, -0.2), md=(-30, -80, 70), cd=(1, 0, -0.2))
    derrota = [(0.00, ajoelhado),
               (0.25, dict(pos=(0, -80, 0), corpo=(32, 0, 0))),
               (0.50, dict(pos=(0, -75, 0), corpo=(26, 0, 0))),
               (0.75, dict(pos=(0, -80, 0), corpo=(32, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    25, 'repolho', 'Kickboxing', poses_repolho,
    recorte=(69, 45, 640, 747), semente=(340, 100),
    pele=(122, 42, 12), remover=[((122, 42, 12), 40, 300)],
    rosto=None, topo_cabeca=(345, 20),
    tronco=[[(285, 168), (372, 168), (372, 212), (285, 212)]],
    manter_brancos=[(240, 185, 380, 295)],
    corpo=dict(borda=60, dentro=6, espessura=0.3,
               laco=[(228, 8), (462, 8), (468, 182), (372, 205), (366, 292), (248, 292), (248, 192), (292, 186),
                     (228, 125)]),
    fora=[[(240, 106), (305, 106), (305, 150), (240, 150)]],
    remendos=[[(300, 110), (418, 110), (418, 172), (300, 172)]],
    bracos=dict(e=[(280, 140), (205, 146), (140, 152)], d=[(430, 140), (445, 205), (405, 172)]),
    frente_carta=dict(d=(-40, -40)),
    braco=dict(l1=82, l2=76, r_ombro=18, r_biceps=18, r_cotovelo=15, r_punho=14),
    mao=dict(tipo='punho', comprimento=44, largura=1.6),
    pernas=dict(e=[(285, 235), (180, 232), (85, 240)], d=[(320, 270), (300, 370), (305, 455)]),
    perna=dict(coxa=100, canela=92, tornozelo=16, pe=50, r_coxa=25, r_joelho=18, r_tornozelo=13),
    chao=-219,
    roupa=dict(calca=('#165781', 0.3), barra='#F2F2F2', faixas=True, faixas_pe=True),
)


def poses_maria_gorda(cfg, g):
    """Maria-gorda: gancho de esquerda, o chute circular alto da carta, chute baixo e direto. Vence pulando com
    socos para o céu e a flor girando como um cata-vento; perde grogue, cambaleando com a flor e os olhos
    murchos."""
    pes = dict(pe=(-50, 0, 10), pd=(50, 0, -5), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    guarda = dict(pes, me=(30, 30, 70), ce=(-0.5, -1, 0), md=(-30, 30, 70), cd=(0.5, -1, 0), pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), pow_e=0.0, pow_d=0.0, pow_pe=0.0, pow_pd=0.0,
                  olhos=(0, 0, 0), flor=(0, 0, 0))
    esporte = [(0.00, guarda),
               (0.10, dict(me=(115, 40, 60), ce=(-0.2, 1, -0.3), raiz=(0, 25, 0), pow_e=1.0, olhos=(0, 0, -12))),
               (0.22, guarda),
               (0.34, dict(pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pow_pd=1.0, corpo=(0, 0, 8),
                           olhos=(0, 0, 14), flor=(0, 0, -8))),
               (0.46, dict(pow_pd=0.0, olhos=(0, 0, 4))),
               (0.54, guarda),
               (0.64, dict(pe=(-130, 45, 40), je=(-1, 0.3, 0.6), corpo=(0, 0, -10), pos=(8, -4, 0), pow_pe=1.0,
                           olhos=(0, 0, -10), flor=(0, 0, 6))),
               (0.74, guarda),
               (0.84, dict(md=(130, 10, 30), cd=(0.2, -1, 0), pow_d=1.0, raiz=(0, -15, 0), olhos=(0, 0, 8))),
               (0.92, guarda)]
    cima_e = dict(me=(-20, 150, 10), ce=(-1, 0, 0), md=(40, 90, 40), cd=(1, -0.3, 0))
    cima_d = dict(me=(-40, 90, 40), ce=(-1, -0.3, 0), md=(20, 150, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **cima_e, rosto='feliz', flor=(0, 0, 0), olhos=(0, 0, 0))),
               (0.15, dict(pos=(0, -20, 0), olhos=(0, 0, 10), flor=(0, 0, 12))),
               (0.28, dict(cima_d, pos=(0, 55, 0), pe=(-45, 45, 10), pd=(45, 45, 0), olhos=(0, 0, -12), flor=(0, 0, 24))),
               (0.42, dict(pes, pos=(0, -18, 0), olhos=(0, 0, 8), flor=(0, 0, 32))),
               (0.55, dict(cima_e, pos=(0, -20, 0), flor=(0, 0, 40))),
               (0.68, dict(pos=(0, 55, 0), pe=(-45, 45, 10), pd=(45, 45, 0), olhos=(0, 0, -12), flor=(0, 0, 52))),
               (0.82, dict(pes, pos=(0, -10, 0), olhos=(0, 0, 6), flor=(0, 0, 64))),
               (0.90, dict(rosto='piscada', pos=(0, 0, 0))), (0.94, dict(rosto='feliz')),
               (0.999, dict(flor=(0, 0, 72), olhos=(0, 0, 0)))]   # a flor tem 5 pétalas: 72° fecha a volta
    grogue = dict(pe=(-40, 0, 10), pd=(40, 0, 0), je=(0.3, 0, 1), jd=(-0.3, 0, 1), pos=(0, -24, 0),
                  be=(-8, -10, 0, 0), bd=(8, -10, 0, 0), rosto='triste', tonto=1.0, flor=(30, 0, 0), olhos=(0, 0, 38))
    derrota = [(0.00, dict(grogue, raiz=(0, 0, -6), corpo=(10, 0, -4))),
               (0.25, dict(pos=(0, -30, 0), raiz=(0, 0, 0), corpo=(14, 0, 0), olhos=(0, 0, 44))),
               (0.50, dict(pos=(0, -24, 0), raiz=(0, 0, 6), corpo=(10, 0, 4), olhos=(0, 0, 34))),
               (0.75, dict(pos=(0, -30, 0), raiz=(0, 0, 0), corpo=(14, 0, 0), olhos=(0, 0, 44)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    43, 'maria-gorda', 'Kickboxing', poses_maria_gorda,
    recorte=(69, 45, 640, 747), semente=(300, 300),
    pele=(228, 196, 171), cor_rosto=(232, 228, 96), cor_boca=(57, 163, 68),
    luvas_brancas=[(280, 166, 374, 218), (396, 183, 508, 247)],
    tronco=[[(235, 215), (345, 215), (350, 262), (240, 262)]],
    manter_brancos=[(240, 245, 355, 340)],
    rosto=(155, 62, 235, 130), olhos=[(160, 80, 190, 113), (197, 73, 230, 107)], boca=(199, 116, 218, 128),
    topo_cabeca=(200, 60),
    corpo=dict(borda=60, dentro=6, espessura=0.28,
               laco=[(150, 55), (382, 55), (382, 175), (356, 230), (352, 342), (240, 342), (240, 262), (150, 252)]),
    pecas=dict(
        # os olhos nos cabinhos (com a boca) e a flor rosa balançam sozinhos
        olhos=dict(poligono=[(150, 58), (240, 58), (240, 135), (215, 170), (195, 170), (150, 135)],
                   borda=20, dentro=1, espessura=0.3, z=4, pivo=(205, 165)),
        flor=dict(poligono=[(232, 62), (338, 62), (338, 178), (232, 178)], cor=(227, 122, 162), tolerancia=60,
                  borda=20, dentro=1, espessura=0.2, z=8, pivo=(284, 122)),
    ),
    remendos=[[(175, 176), (342, 176), (342, 220), (175, 220)]],
    bracos=dict(e=[(240, 215), (162, 205), (300, 195)], d=[(345, 212), (405, 214), (445, 215)]),
    frente_carta=dict(e=(-10, -45)),
    braco=dict(l1=78, l2=74, r_ombro=15, r_biceps=16, r_cotovelo=13, r_punho=12),
    mao=dict(tipo='punho', comprimento=36, largura=1.5),
    pernas=dict(e=[(265, 320), (300, 410), (295, 500)], d=[(330, 295), (415, 290), (490, 290)]),
    perna=dict(coxa=95, canela=90, tornozelo=15, pe=40),
    chao=-207,
    roupa=dict(calca=('#B42424', 0.3), barra='#1F1F1F', faixas=True, faixas_pe=True),
)


# --- Jiu-Jitsu ---

def poses_couve(cfg, g):
    """Couve: na base larga da carta, disputa a pegada (agarra e puxa a gola duas vezes) e entra numa queda
    (baixa e avança com os braços nas pernas do adversário). Vence apertando a faixa e pulando de braços para
    cima; perde batendo no chão (pedindo para parar), ajoelhada."""
    pegada = dict(me=(70, -15, 110), ce=(-1, -0.5, 0), md=(-70, -15, 110), cd=(1, -0.5, 0), corpo=(0, 0, 0),
                  pos=(0, 0, 0), no=(0, 0, 8))
    puxa = dict(me=(45, -40, 35), ce=(-1, -0.5, -0.5), md=(-45, -40, 35), cd=(1, -0.5, -0.5), corpo=(-10, 0, 0),
                pos=(0, -8, -10), no=(0, 0, -10))
    esporte = [(0.00, dict(no=(0, 0, 0))),
               (0.12, pegada),
               (0.22, puxa),
               (0.32, dict(pegada, pos=(0, 0, 10))),
               (0.42, puxa),
               (0.55, dict(pos=(0, -50, 30), corpo=(32, 0, 0), me=(40, -90, 90), md=(-40, -90, 90), no=(-20, 0, 0))),
               (0.68, dict(be=g['be'], bd=g['bd'], pos=(0, 0, 0), corpo=(0, 0, 0), no=(0, 0, -8))),
               (0.82, dict(no=(0, 0, 4)))]
    pes = dict(pe=(-70, 0, 10), pd=(70, 0, 0), je=(-0.7, 0, 0.5), jd=(0.7, 0, 0.5))
    no_no = dict(me=(85, -60, 60), ce=(-1, -0.6, 0), md=(-110, -60, 55), cd=(1, -0.6, 0), no=(0, 0, 0))
    aperta = dict(me=(25, -60, 60), ce=(-1, -0.6, 0), md=(-45, -60, 60), cd=(1, -0.6, 0), no=(8, 0, 0))
    cima = dict(me=(-30, 140, 10), ce=(-1, 0, 0), md=(30, 140, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **no_no, rosto='feliz')),
               (0.14, aperta),
               (0.28, no_no),
               (0.42, aperta),
               (0.56, dict(cima, pos=(0, 50, 0), pe=(-60, 40, 10), pd=(60, 40, 0), no=(0, 0, 18))),
               (0.70, dict(pes, pos=(0, -14, 0), no=(0, 0, -12))),
               (0.84, dict(pos=(0, 0, 0), no=(0, 0, 4))),
               (0.92, dict(rosto='piscada')), (0.96, dict(rosto='feliz'))]
    baixo = dict(me=(20, -125, 80), ce=(-1, 0, 0))
    cima_t = dict(me=(20, -80, 90), ce=(-1, 0, 0))
    ajoelhado = dict(baixo, pos=(0, -60, 0), corpo=(22, 0, 0), pe=(-60, 0, -60), pd=(60, 0, -60), je=(-0.3, 0, 1),
                     jd=(0.3, 0, 1), md=(-20, -110, 60), cd=(1, 0, -0.2), rosto='triste', no=(-22, 0, 0))
    derrota = [(0.00, ajoelhado), (0.08, cima_t), (0.16, baixo), (0.24, cima_t), (0.32, baixo), (0.40, cima_t),
               (0.48, baixo), (0.75, dict(pos=(0, -64, 0), corpo=(26, 0, 0), no=(-26, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    1, 'couve', 'Jiu-Jitsu', poses_couve,
    recorte=(69, 45, 640, 747), semente=(300, 250),
    pele=(230, 197, 170), remover=[((0, 159, 227), 60, 300)],
    fora=[(398, 252, 448, 300)],
    manter_brancos=[(170, 262, 418, 306), (248, 285, 314, 444)],
    rosto=(230, 128, 360, 235), olhos=[(236, 158, 272, 184), (310, 157, 340, 190)], boca=(256, 208, 312, 224),
    topo_cabeca=(300, 65),
    corpo=dict(borda=60, dentro=6, espessura=0.3,
               laco=[(155, 55), (450, 55), (455, 305), (415, 312), (405, 415), (300, 445), (250, 445), (168, 410),
                     (158, 300)]),
    pecas=dict(
        # as pontas da faixa branca, penduradas no nó
        no=dict(poligono=[(262, 284), (304, 284), (314, 304), (314, 444), (250, 444), (250, 304)],
                cor=(245, 245, 245), tolerancia=40, borda=16, dentro=1, espessura=0.25, z=12, pivo=(283, 298)),
    ),
    remendos=[[(398, 250), (425, 250), (425, 300), (398, 300)]],
    atras=[[(250, 284), (314, 284), (314, 400), (250, 400)]],
    bracos=dict(e=[(195, 230), (125, 232), (65, 225)], d=[(400, 225), (450, 250), (425, 285)]),
    frente_carta=dict(d=(-20, -30)),
    braco=dict(l1=72, l2=64, r_ombro=20, r_biceps=19, r_cotovelo=17, r_punho=15),
    mao=dict(tipo='punho', comprimento=34, largura=1.25),
    pernas=dict(e=[(230, 320), (150, 370), (125, 445)], d=[(360, 320), (440, 365), (445, 440)]),
    perna=dict(coxa=92, canela=84, tornozelo=15, pe=42, r_coxa=28, r_joelho=24, r_tornozelo=20),
    chao=-140,
    roupa=dict(manga=('#009FE3', 0.92), calca=('#009FE3', 0.9)),
)


def poses_jambu(cfg, g):
    """Jambu: da base da carta faz o treino de levantada técnica do jiu-jitsu (senta, apoia a mão, chuta, tira o
    quadril e levanta) e depois briga pela pegada com as mãos. Vence pulando com os punhos para o céu e a flor
    tremendo (o jambu faz a boca tremer); perde na posição de tartaruga, de quatro, se protegendo."""
    sentado = dict(pos=(0, -110, 0), corpo=(-15, 0, 0), me=(-40, -100, -50), ce=(-1, 0, 0), md=(-50, -20, 70),
                   cd=(1, -1, 0), pe=(-60, 0, 20), je=(-0.6, 0.6, 0.6), pd=(60, 30, 80), jd=(0.3, 1, 0.3), botao=(0, 0, 10),
                   no=(-75, 0, 0))
    esporte = [(0.00, dict(botao=(0, 0, 0), no=(0, 0, 0))),
               (0.15, sentado),
               (0.28, dict(pd=(60, 100, 110), botao=(0, 0, -8))),
               (0.40, dict(pos=(0, -70, -10), corpo=(10, 0, 0), pd=(40, 0, -60), jd=(0.3, 0, 1), botao=(0, 0, 8),
                           no=(-30, 0, 0))),
               (0.54, dict(be=g['be'], bd=g['bd'], pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], pos=(0, 0, 0),
                           corpo=(0, 0, 0), botao=(0, 0, 0), no=(0, 0, 10))),
               (0.64, dict(me=(60, 20, 100), ce=(-1, -1, 0), md=(-90, -10, 80), cd=(1, -1, 0), botao=(0, 0, -6))),
               (0.72, dict(me=(80, -10, 80), md=(-60, 20, 100), botao=(0, 0, 6))),
               (0.80, dict(me=(60, 20, 100), md=(-90, -10, 80), botao=(0, 0, -6))),
               (0.90, dict(be=g['be'], bd=g['bd'], botao=(0, 0, 0), no=(0, 0, -4)))]
    pes = dict(pe=(-60, 0, 10), pd=(60, 0, 0), je=(-0.7, 0, 0.5), jd=(0.7, 0, 0.5))
    cima_e = dict(me=(-10, 135, 10), ce=(-1, 0, 0), md=(40, 70, 50), cd=(1, -0.5, 0))
    cima_d = dict(me=(-40, 70, 50), ce=(-1, -0.5, 0), md=(10, 135, 10), cd=(1, 0, 0))
    treme = [(0.00, dict(pes, **cima_e, rosto='feliz', corpo=(0, 0, 0)))]
    for i in range(12):   # a flor treme de um lado para o outro
        t = 0.04 + i * 0.075
        pulo = dict(pos=(0, 50, 0), pe=(-50, 40, 10), pd=(50, 40, 0)) if i % 4 == 1 else \
            dict(pes, pos=(0, -16, 0)) if i % 4 == 2 else dict(pos=(0, 0, 0))
        bracos = cima_d if (i // 4) % 2 else cima_e
        treme.append((t, dict(pulo, **bracos, corpo=(0, 0, 5 if i % 2 else -5), botao=(0, 0, -12 if i % 2 else 12))))
    vitoria = treme + [(0.94, dict(rosto='piscada', corpo=(0, 0, 0))), (0.97, dict(rosto='feliz'))]
    tartaruga = dict(pos=(0, -100, 0), corpo=(42, 0, 0), pe=(-50, 0, -70), pd=(50, 0, -70), je=(-0.2, 0, 1),
                     jd=(0.2, 0, 1), me=(20, -110, 60), ce=(-1, 0, -0.3), md=(-20, -110, 60), cd=(1, 0, -0.3),
                     rosto='triste', botao=(0, 0, 30), no=(-110, 0, 0))
    derrota = [(0.00, tartaruga),
               (0.30, dict(pos=(0, -106, 0), corpo=(46, 0, 0), botao=(0, 0, 36))),
               (0.60, dict(pos=(0, -98, 0), corpo=(40, 0, 0), botao=(0, 0, 28)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    57, 'jambu', 'Jiu-Jitsu', poses_jambu,
    recorte=(69, 45, 640, 747), semente=(290, 290),
    pele=(229, 197, 172),
    fora=[[(158, 255), (218, 258), (218, 305), (204, 346), (150, 346)], (440, 236, 505, 312)],
    rosto=(240, 130, 330, 228), olhos=[(255, 155, 276, 181), (284, 149, 305, 173)], boca=(266, 191, 302, 211),
    topo_cabeca=(270, 70),
    corpo=dict(borda=64, dentro=6, espessura=0.28,
               laco=[(178, 58), (372, 58), (372, 148), (420, 148), (420, 218), (445, 228), (445, 346), (368, 346),
                     (368, 354), (340, 354), (340, 484), (245, 484), (245, 354), (214, 354), (214, 330), (160, 330),
                     (160, 180)]),
    pecas=dict(
        botao=dict(poligono=[(366, 146), (420, 146), (420, 218), (366, 218)], borda=16, dentro=1, espessura=0.4,
                   z=6, pivo=(374, 206)),
        no=dict(poligono=[(245, 338), (345, 338), (345, 484), (245, 484)], cor=(25, 25, 25), tolerancia=50,
                borda=16, dentro=1, espessura=0.25, z=12, pivo=(298, 340)),
    ),
    remendos=[[(168, 255), (215, 255), (215, 325), (175, 325)]],
    atras=[[(250, 338), (340, 338), (340, 352), (250, 352)]],
    bracos=dict(e=[(215, 265), (172, 298), (180, 330)], d=[(365, 262), (420, 270), (465, 262)]),
    braco=dict(l1=66, l2=58, r_ombro=18, r_biceps=17, r_cotovelo=15, r_punho=13),
    mao=dict(tipo='punho', comprimento=32, largura=1.3),
    pernas=dict(e=[(260, 355), (190, 410), (188, 482)], d=[(330, 355), (362, 408), (380, 475)]),
    perna=dict(coxa=85, canela=78, tornozelo=15, pe=40, r_coxa=26, r_joelho=22, r_tornozelo=18),
    chao=-140,
    roupa=dict(manga=('#3A5EBC', 0.92), calca=('#3A5EBC', 0.9)),
)


# --- Judô ---

def poses_salsa(cfg, g):
    """Salsa: treina a entrada do seoi-nage (pega na manga e na gola, gira, abaixa e puxa) duas vezes. Vence
    pulando de braços para cima e fazendo a reverência do judô; perde sentada no tatame depois da queda,
    batendo a mão no chão (o ukemi) e balançando a cabeça."""
    pegada = dict(me=(50, -20, 100), ce=(-1, -1, 0), md=(-40, 10, 100), cd=(1, -1, 0), raiz=(0, 0, 0),
                  pos=(0, 0, 0), corpo=(0, 0, 0), no=(0, 0, 0))
    entrada = dict(raiz=(0, 35, 0), pos=(0, -40, 0), corpo=(30, 0, -8), me=(80, -60, 70), md=(-10, -30, 90),
                   no=(0, 0, 15))
    esporte = [(0.00, dict(no=(0, 0, 0))),
               (0.10, pegada), (0.22, entrada), (0.34, pegada), (0.46, entrada), (0.58, pegada),
               (0.70, dict(be=g['be'], bd=g['bd'], no=(0, 0, -6))),
               (0.85, dict(pos=(0, -6, 0), no=(0, 0, 4)))]
    pes = dict(pe=(-55, 0, 10), pd=(55, 0, 0), je=(-0.7, 0, 0.5), jd=(0.7, 0, 0.5))
    cima = dict(me=(-30, 130, 10), ce=(-1, 0, 0), md=(30, 130, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **cima, rosto='feliz')),
               (0.15, dict(pos=(0, 50, 0), pe=(-50, 40, 10), pd=(50, 40, 0), no=(0, 0, 15))),
               (0.30, dict(pes, pos=(0, -12, 0), no=(0, 0, -8))),
               (0.42, dict(be=(-6, 0, 0, 0), bd=(6, 0, 0, 0), corpo=(35, 0, 0), pos=(0, 0, 0), rosto='piscada',
                           pe=(-30, 0, 0), pd=(30, 0, 0), no=(-35, 0, 0))),
               (0.62, dict(corpo=(38, 0, 0))),
               (0.75, dict(corpo=(0, 0, 0), no=(0, 0, 0), rosto='feliz')),
               (0.86, dict(pes, **cima))]
    sentada = dict(pos=(0, -110, 0), corpo=(-10, 0, 0), pe=(-40, 0, 90), pd=(40, 0, 90), je=(-0.3, 0.6, 0.6),
                   jd=(0.3, 0.6, 0.6), me=(-50, -95, 0), ce=(-1, 0, 0), md=(-30, -70, 80), cd=(1, -0.5, 0),
                   rosto='triste', no=(-60, 0, 0))
    derrota = [(0.00, sentada), (0.12, dict(me=(-60, -40, 0))), (0.24, dict(me=(-50, -95, 0))),
               (0.50, dict(corpo=(-10, 0, 0))), (0.60, dict(corpo=(-10, 0, 6))), (0.70, dict(corpo=(-10, 0, -6))),
               (0.80, dict(corpo=(-10, 0, 6))), (0.90, dict(corpo=(-10, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    29, 'salsa', 'Judô', poses_salsa,
    recorte=(69, 45, 640, 747), semente=(290, 250),
    pele=(214, 181, 133),
    rosto=(255, 78, 340, 165), olhos=[(268, 98, 291, 112), (307, 98, 333, 114)], boca=(279, 134, 318, 160),
    topo_cabeca=(290, 40),
    corpo=dict(borda=64, dentro=6, espessura=0.3,
               laco=[(218, 32), (362, 32), (362, 178), (422, 212), (422, 312), (347, 314), (347, 376), (250, 376),
                     (250, 314), (138, 312), (138, 212), (218, 178)]),
    pecas=dict(
        no=dict(poligono=[(250, 338), (347, 338), (347, 378), (250, 378)], cor=(20, 20, 20), tolerancia=50,
                borda=14, dentro=1, espessura=0.25, z=12, pivo=(290, 338)),
    ),
    atras=[[(250, 338), (347, 338), (347, 372), (250, 372)]],
    bracos=dict(e=[(215, 250), (160, 272), (130, 288)], d=[(345, 248), (408, 265), (455, 262)]),
    braco=dict(l1=62, l2=56, r_ombro=18, r_biceps=18, r_cotovelo=16, r_punho=12),
    mao=dict(tipo='punho', comprimento=34, largura=1.6),
    pernas=dict(e=[(255, 355), (200, 420), (190, 470)], d=[(325, 355), (365, 420), (372, 470)]),
    perna=dict(coxa=82, canela=66, tornozelo=14, pe=44, r_coxa=28, r_joelho=25, r_tornozelo=20),
    chao=-129,
    roupa=dict(manga=('#D8D4CB', 0.85), calca=('#D8D4CB', 0.88)),
)


def poses_taioba(cfg, g):
    """Taioba: pega a gola e a manga, entra com um passo e dá o osoto-gari (a perna vai para a frente e varre
    para trás). Vence fazendo o sinal de ippon (um braço reto para o alto) e pulando; perde ajoelhada em
    seiza, cabisbaixa."""
    pegada = dict(me=(50, -10, 90), ce=(-1, -1, 0), md=(-40, 15, 90), cd=(1, -1, 0), pos=(0, 0, 0), corpo=(0, 0, 0),
                  no=(0, 0, 0))
    esporte = [(0.00, dict(no=(0, 0, 0))),
               (0.12, pegada),
               (0.24, dict(pos=(0, -6, 20), pe=(-30, 0, 40), no=(0, 0, 6))),
               (0.36, dict(pd=(40, 70, 90), jd=(0.2, 0.3, 1), corpo=(10, 0, 0), no=(0, 0, -6))),
               (0.48, dict(pd=(40, 90, -90), jd=(0, -1, 0.5), corpo=(35, 0, 0), me=(40, -60, 60), md=(-30, -40, 70),
                           pow_pd=1.0, no=(-30, 0, 0))),
               (0.62, dict(pd=g['pd'], jd=g['jd'], pe=g['pe'], je=g['je'], corpo=(0, 0, 0), pos=(0, 0, 0), pow_pd=0.0,
                           no=(0, 0, 8))),
               (0.74, dict(pegada)),
               (0.86, dict(be=g['be'], bd=g['bd'], no=(0, 0, -4)))]
    pes = dict(pe=(-45, 0, 10), pd=(45, 0, 0), je=(-0.7, 0, 0.5), jd=(0.7, 0, 0.5))
    ippon = dict(md=(5, 150, 0), cd=(1, 0, 0), me=(30, -75, 30), ce=(-1, 0, -0.5))
    vitoria = [(0.00, dict(pes, **ippon, rosto='feliz')),
               (0.15, dict(pos=(0, 40, 0), pe=(-40, 35, 10), pd=(40, 35, 0), no=(0, 0, 12))),
               (0.30, dict(pes, pos=(0, -10, 0), no=(0, 0, -8))),
               (0.45, dict(pos=(0, 40, 0), pe=(-40, 35, 10), pd=(40, 35, 0), no=(0, 0, 12))),
               (0.60, dict(pes, pos=(0, -10, 0), no=(0, 0, -8))),
               (0.72, dict(me=(-30, 130, 10), ce=(-1, 0, 0), md=(30, 130, 10), cd=(1, 0, 0), pos=(0, 0, 0), no=(0, 0, 0))),
               (0.86, dict(ippon)),
               (0.93, dict(rosto='piscada')), (0.96, dict(rosto='feliz'))]
    seiza = dict(pos=(0, -60, 0), pe=(-35, 0, -70), pd=(35, 0, -70), je=(-0.1, 0, 1), jd=(0.1, 0, 1),
                 me=(20, -95, 35), ce=(-1, 0, 0), md=(-20, -95, 35), cd=(1, 0, 0), corpo=(18, 0, 0), rosto='triste',
                 no=(-18, 0, 0))
    derrota = [(0.00, seiza), (0.45, dict(corpo=(26, 0, 0), pos=(0, -64, 0), no=(-26, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    55, 'taioba', 'Judô', poses_taioba,
    recorte=(69, 45, 640, 747), semente=(290, 260),
    pele=(212, 181, 135),
    rosto=(235, 100, 325, 175), olhos=[(247, 117, 271, 140), (287, 113, 311, 137)], boca=(262, 150, 294, 166),
    topo_cabeca=(280, 60),
    corpo=dict(borda=64, dentro=6, espessura=0.3,
               laco=[(195, 55), (355, 55), (355, 200), (350, 215), (345, 290), (375, 300), (380, 340), (345, 345),
                     (345, 368), (232, 368), (232, 345), (188, 340), (190, 300), (230, 290), (228, 215), (205, 200)]),
    pecas=dict(
        no=dict(poligono=[(228, 322), (345, 322), (345, 370), (228, 370)], cor=(20, 20, 20), tolerancia=50,
                borda=14, dentro=1, espessura=0.25, z=12, pivo=(285, 322)),
    ),
    atras=[[(232, 322), (345, 322), (345, 345), (232, 345)]],
    bracos=dict(e=[(228, 235), (180, 262), (152, 282)], d=[(345, 232), (395, 255), (430, 258)]),
    braco=dict(l1=56, l2=50, r_ombro=17, r_biceps=17, r_cotovelo=15, r_punho=12),
    mao=dict(tipo='punho', comprimento=32, largura=1.6),
    pernas=dict(e=[(250, 340), (215, 385), (200, 418)], d=[(325, 340), (360, 385), (360, 418)]),
    perna=dict(coxa=62, canela=50, tornozelo=13, pe=40, r_coxa=24, r_joelho=21, r_tornozelo=17),
    chao=-92,
    roupa=dict(manga=('#DAD3CB', 0.85), calca=('#DAD3CB', 0.85)),
)


# --- Futebol ---

def poses_rucula(cfg, g):
    """Rúcula: da pose da carta (perna armada) chuta a bola por cima, mata no peito, deixa cair e ajeita com o pé
    direito. Vence fazendo o aviãozinho (braços abertos, inclinando de um lado para o outro); perde com as mãos na
    cabeça, como quem perdeu o gol."""
    pes = dict(pe=(-55, 0, 10), pd=(45, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    esporte = [(0.00, dict(bola=(-100, 0, 60), bola_giro=0.0, corpo=(0, 0, 0))),
               (0.12, dict(pe=(-100, 25, 60), je=(-0.5, 0.3, 1), pow_pe=1.0)),
               (0.30, dict(pe=(-60, 60, 90), je=(-0.3, 0.5, 1), pow_pe=0.0, bola=(-60, 180, 60), bola_giro=200)),
               (0.36, dict(pes)),
               (0.48, dict(bola=(-20, 200, 70), bola_giro=300, corpo=(-12, 0, 0), me=(-60, -40, 20), ce=(-1, -1, 0),
                           md=(60, -40, 20), cd=(1, -1, 0))),
               (0.60, dict(bola=(15, 164, 85), bola_giro=330, corpo=(-15, 0, 0))),
               (0.72, dict(bola=(0, 0, 80), bola_giro=420, corpo=(0, 0, 0))),
               (0.82, dict(pd=(10, 10, 70), jd=(0.3, 0, 1), bola=(0, 0, 80))),
               (0.92, dict(pd=(45, 0, 0), jd=(0.6, 0, 0.6), bola=(-90, 0, 65), bola_giro=700,
                           be=g['be'], bd=g['bd'])),
               (0.999, dict(bola=(-100, 0, 60), bola_giro=720))]
    aviao = dict(me=(-125, 5, 0), ce=(0, -1, 0), md=(125, 5, 0), cd=(0, -1, 0), rosto='feliz', bola=(-140, 0, 20))
    vitoria = [(0.00, dict(pes, **aviao, raiz=(0, 0, 14), pe=(-50, 40, 20))),
               (0.25, dict(pes, raiz=(0, 0, 0), pos=(0, -10, 0))),
               (0.50, dict(raiz=(0, 0, -14), pd=(45, 40, 20), pos=(0, 0, 0))),
               (0.75, dict(pes, raiz=(0, 0, 0), pos=(0, -10, 0))),
               (0.90, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    cabeca = dict(pes, me=(50, 95, 25), ce=(-1, 0.3, 0), md=(-65, 95, 25), cd=(1, 0.3, 0), corpo=(10, 0, 0),
                  rosto='triste', bola=(-140, 0, 20))
    derrota = [(0.00, dict(cabeca, raiz=(0, 0, 4))), (0.50, dict(raiz=(0, 0, -4), corpo=(14, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    9, 'rucula', 'Futebol', poses_rucula,
    recorte=(69, 45, 640, 747), semente=(340, 250),
    pele=(229, 197, 171), remover=[((203, 50, 49), 60, 100)],
    rosto=(318, 118, 400, 205), olhos=[(324, 136, 352, 158), (364, 145, 392, 164)], boca=(336, 166, 362, 186),
    topo_cabeca=(370, 20),
    corpo=dict(borda=56, dentro=6, espessura=0.3,
               laco=[(270, 15), (395, 15), (395, 190), (405, 280), (395, 355), (320, 355), (318, 420), (280, 420),
                     (282, 355), (212, 350), (215, 280), (275, 280), (278, 190)]),
    bracos=dict(e=[(285, 200), (232, 248), (222, 280)], d=[(405, 200), (458, 225), (478, 252)]),
    braco=dict(l1=66, l2=58),
    mao=dict(tipo='punho', comprimento=26, largura=1.2),
    pernas=dict(e=[(275, 330), (205, 365), (150, 370)], d=[(345, 335), (362, 398), (335, 458)]),
    perna=dict(coxa=72, canela=66, tornozelo=14, pe=44, r_coxa=20, r_joelho=15, r_tornozelo=12),
    chao=-140,
    roupa=dict(manga=('#CB3231', 0.3), calca=('#1F1F1F', 0.36), meia=('#F2F2F2', 0.55), meia_faixa='#CB3231',
               sapato='#4F4F4F'),
    objetos=[dict(tipo='bola', raio=36, textura='futebol')],
)


def poses_almeirao(cfg, g):
    """Almeirão-roxo: embaixadinhas (pé, pé, joelho, cabeça e de volta ao pé). Vence sambando, braços e quadril
    no ritmo; perde sentado na bola, com o queixo apoiado nas mãos."""
    pes = dict(pe=(-50, 0, 10), pd=(45, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    no_pe = dict(pd=(30, 25, 60), jd=(0.3, 0.5, 1), bola_pe=1.0)
    baixa = dict(pd=(35, 0, 20), jd=(0.6, 0, 0.6), bola_pe=0.0)
    bracos = dict(me=(-50, -70, 30), ce=(-1, -0.5, 0), md=(50, -70, 30), cd=(1, -0.5, 0))
    esporte = [(0.00, dict(pes, **no_pe, **bracos, bola=(30, 30, 70), bola_giro=0.0, corpo=(0, 0, 0))),
               (0.12, dict(baixa, bola=(30, 170, 70), bola_giro=180)),
               (0.24, dict(no_pe, bola_giro=360)),
               (0.36, dict(baixa, bola=(-10, 220, 65), bola_giro=540)),
               (0.48, dict(pe=(-40, 60, 50), je=(0, 1, 0.6), bola=(-35, 135, 60), bola_giro=640)),
               (0.60, dict(pes, bola=(-20, 260, 70), bola_giro=760)),
               (0.72, dict(bola=(-15, 365, 70), bola_giro=860, corpo=(-12, 0, 0))),
               (0.84, dict(bola=(30, 60, 70), bola_giro=1000, corpo=(0, 0, 0))),
               (0.95, dict(no_pe, bola_giro=1060)),
               (0.999, dict(bola_giro=1080))]
    b1 = dict(me=(-60, 100, 20), ce=(-1, 0, 0), md=(60, -60, 40), cd=(1, -0.5, 0))
    b2 = dict(me=(-60, -60, 40), ce=(-1, -0.5, 0), md=(60, 100, 20), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **b1, rosto='feliz', bola=(160, 0, 20), raiz=(0, 0, 6), pos=(-10, -8, 0),
                           pe=(-50, 20, 20))),
               (0.25, dict(b2, raiz=(0, 0, -6), pos=(10, -8, 0), pe=(-50, 0, 10), pd=(45, 20, 20))),
               (0.50, dict(b1, raiz=(0, 0, 6), pos=(-10, -8, 0), pe=(-50, 20, 20), pd=(45, 0, 0))),
               (0.75, dict(b2, raiz=(0, 0, -6), pos=(10, -8, 0), pe=(-50, 0, 10), pd=(45, 20, 20))),
               (0.90, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    sentado = dict(bola=(0, 0, -15), pos=(0, -42, -15), pe=(-40, 0, 60), pd=(40, 0, 60), je=(-0.4, 0.6, 1),
                   jd=(0.4, 0.6, 1), corpo=(25, 0, 0), me=(40, 40, 70), ce=(0, -1, 0.3), md=(-40, 40, 70),
                   cd=(0, -1, 0.3), rosto='triste')
    derrota = [(0.00, sentado), (0.50, dict(corpo=(29, 0, 0), pos=(0, -45, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    39, 'almeirao-roxo', 'Futebol', poses_almeirao,
    recorte=(69, 45, 640, 747), semente=(270, 240),
    pele=(229, 197, 172),
    rosto=(238, 118, 325, 192), olhos=[(245, 134, 275, 156), (290, 134, 318, 155)], boca=(272, 166, 310, 184),
    topo_cabeca=(270, 15),
    corpo=dict(borda=72, dentro=6, espessura=0.26,
               laco=[(100, 45), (205, 45), (205, 5), (435, 5), (435, 300), (350, 330), (350, 425), (215, 425),
                     (210, 330), (100, 300)]),
    remendos=[[(172, 205), (215, 205), (215, 250), (172, 250)], [(318, 210), (360, 210), (360, 270), (318, 270)]],
    bracos=dict(e=[(198, 215), (140, 242), (118, 268)], d=[(330, 222), (368, 280), (390, 300)]),
    braco=dict(l1=66, l2=56),
    mao=dict(tipo='punho', comprimento=26, largura=1.2),
    pernas=dict(e=[(260, 370), (238, 425), (262, 478)], d=[(330, 365), (395, 388), (445, 392)]),
    perna=dict(coxa=68, canela=60, tornozelo=14, pe=44, r_coxa=20, r_joelho=15, r_tornozelo=12),
    chao=-125,
    roupa=dict(manga=('#F2E35A', 0.28), calca=('#673481', 0.4), listra='#F2E35A', meia=('#F2F2F2', 0.55),
               sapato='#4F4D4E'),
    objetos=[dict(tipo='bola', raio=38, textura='futebol')],
)


# --- Basquete ---

def poses_alface(cfg, g):
    """Alface: bate a bola, junta, salta e arremessa (a pose da carta); a bola faz o arco, passa pelo aro e volta
    quicando. Vence girando a bola na ponta do dedo e acenando; perde arrastando os pés, com a bola abraçada."""
    pes = dict(pe=(-45, 0, 10), pd=(40, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    mao = dict(md=(25, -105, 50), cd=(1, 0, 0), bola_d=1.0)
    chao_ = dict(md=(25, -95, 50), cd=(1, 0, 0), bola_d=0.0, bola=(75, 0, 60))
    esporte = [(0.00, dict(pes, **mao, me=(-20, -100, 30), ce=(-1, 0, 0), pos=(0, 0, 0), bola_giro=0.0)),
               (0.08, dict(chao_, bola_giro=60)), (0.16, dict(mao, bola_giro=120)), (0.24, dict(chao_, bola_giro=180)),
               (0.32, dict(mao, bola_giro=240)),
               (0.42, dict(pos=(0, -30, 0), md=(-35, -25, 75), me=(45, -30, 75), bola_d=1.0, bola_giro=260,
                           je=(-0.6, 0.2, 1), jd=(0.6, 0.2, 1))),
               (0.52, dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 60, 0),
                           bola_giro=280)),
               (0.58, dict(bola_d=0.0, bola=(90, 497, 10), bola_giro=320)),
               (0.66, dict(pes, pos=(0, -20, 0), bola=(-60, 525, 5), bola_giro=400)),
               (0.76, dict(pos=(0, 0, 0), bola=(-190, 415, 0), bola_giro=480, be=(-10, 0, 0, 0), bd=(10, 0, 0, 0))),
               (0.82, dict(bola=(-190, 300, 0), bola_giro=520)),
               (0.90, dict(bola=(-150, 0, 30), bola_giro=600)),
               (0.96, dict(bola=(-20, 70, 50), bola_giro=680, md=(-10, -60, 80), cd=(1, 0, 0))),
               (0.999, dict(mao, bola_giro=720))]
    dedo = dict(md=(5, 150, 10), cd=(1, 0, 0), bola_d=1.0, bola_piao=1.0, rosto='feliz')
    vitoria = [(0.00, dict(pes, **dedo, me=(-80, 60, 20), ce=(-1, -0.5, 0), pos=(0, 0, 0), bola_giro=0.0)),
               (0.25, dict(me=(-90, 15, 30), pos=(0, 22, 0), pe=(-45, 20, 10), pd=(40, 20, 0), bola_giro=360)),
               (0.50, dict(pes, me=(-80, 60, 20), pos=(0, 0, 0), bola_giro=720)),
               (0.75, dict(me=(-90, 15, 30), pos=(0, 22, 0), pe=(-45, 20, 10), pd=(40, 20, 0), bola_giro=1080)),
               (0.88, dict(rosto='piscada')), (0.92, dict(rosto='feliz')),
               (0.999, dict(pes, me=(-80, 60, 20), pos=(0, 0, 0), bola_giro=1440))]
    abraco = dict(me=(37, -70, 50), ce=(-1, -0.5, 0), md=(-45, -75, 50), cd=(1, -0.5, 0), corpo=(12, 0, 0),
                  rosto='triste')
    derrota = [(0.00, dict(pes, **abraco, pe=(-45, 25, 15), pos=(0, -4, 0), bola=(0, 153, 55))),
               (0.25, dict(pes, pos=(0, -8, 0), bola=(0, 149, 55))),
               (0.50, dict(pd=(40, 25, 5), pos=(0, -4, 0), bola=(0, 153, 55))),
               (0.75, dict(pes, pos=(0, -8, 0), bola=(0, 149, 55)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    3, 'alface', 'Basquete', poses_alface,
    recorte=(69, 45, 640, 747), semente=(300, 330),
    pele=(206, 178, 138),
    rosto=(240, 158, 330, 245), olhos=[(249, 178, 273, 199), (292, 183, 320, 206)], boca=(259, 219, 294, 241),
    topo_cabeca=(300, 100),
    corpo=dict(borda=64, dentro=6, espessura=0.28,
               laco=[(168, 90), (352, 90), (360, 116), (445, 116), (445, 300), (372, 300), (372, 440), (255, 440),
                     (255, 300), (168, 300)]),
    # a alface continua atrás do braço erguido
    remendos=[[(345, 100), (402, 100), (394, 250), (358, 300), (340, 300)]],
    bracos=dict(e=[(270, 290), (250, 345), (232, 385)], d=[(352, 280), (378, 195), (388, 112)]),
    braco=dict(l1=78, l2=72),
    mao=dict(tipo='punho', comprimento=26, largura=1.2),
    pernas=dict(e=[(285, 400), (235, 368), (190, 395)], d=[(330, 430), (378, 456), (412, 445)]),
    perna=dict(coxa=64, canela=62, tornozelo=12, pe=42, r_coxa=19, r_joelho=14, r_tornozelo=11),
    roupa=dict(calca=('#D7D3CA', 0.38), meia=('#F2F2F2', 0.72), sapato='#555555'),
    objetos=[dict(tipo='cesta', pos=(-190, 410, 0), raio=56, tabela=False),
             dict(tipo='bola', raio=36, textura='basquete')],
)


def poses_dente_de_leao(cfg, g):
    """Dente-de-leão: corre, salta (a pose da carta) e enterra; fica pendurado no aro com as pernas balançando,
    solta, e volta buscando a bola. As flores das mãos acompanham os braços. Vence fazendo polichinelos com as
    flores como pompons; perde sentado com a bola no colo e as flores murchas."""
    pes = dict(pe=(-45, 0, 10), pd=(40, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    segura = dict(me=(15, -95, 45), ce=(-1, 0, 0), bola_e=1.0)
    solta = dict(md=(15, -90, 40), cd=(1, 0, 0))
    esporte = [(0.00, dict(pes, **segura, **solta, pos=(0, 0, 0), bola_giro=0.0, flutua=0.0, flor_e=(0, 0, 0),
                           flor_d=(0, 0, 0))),
               (0.10, dict(pos=(45, -5, 0), pe=(0, 25, 20), pd=(85, 0, 0), flor_d=(0, 0, 12))),
               (0.20, dict(pos=(95, -20, 0), pe=(50, 0, 10), pd=(135, 25, 10), flor_d=(0, 0, -12))),
               (0.30, dict(pos=(120, 110, 0), flutua=1.0, pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'],
                           be=g['be'], bd=g['bd'], flor_d=(0, 0, 0))),
               (0.40, dict(me=(107, 65, -60), ce=(-1, -0.5, 0), pow_e=1.0, pos=(120, 100, 0))),
               (0.46, dict(bola_e=0.0, bola=(170, 361, -60), bola_giro=120, me=(105, 50, -60), pow_e=0.0,
                           pos=(118, 90, 0), pe=(-40, 0, 10), pd=(40, 0, 0), je=(-0.3, 0, 1), jd=(0.3, 0, 1))),
               (0.54, dict(bola=(170, 240, -60), bola_giro=200, pe=(-40, 10, 40), pd=(40, 10, 40), flor_e=(0, 0, 10))),
               (0.62, dict(bola=(180, 0, -20), bola_giro=300, pe=(-40, 5, -20), pd=(40, 5, -20), flor_e=(0, 0, -10))),
               (0.70, dict(flutua=0.0, pos=(120, -25, 0), pe=(75, 0, 10), pd=(160, 0, 0), je=(-0.6, 0, 0.6),
                           jd=(0.6, 0, 0.6), me=(15, -90, 40), ce=(-1, 0, 0), bola=(170, 40, 20), bola_giro=380,
                           flor_e=(0, 0, 0))),
               (0.80, dict(pos=(80, 0, 0), pe=(30, 20, 10), pd=(120, 0, 0), bola=(120, 0, 50), bola_giro=500)),
               (0.90, dict(pos=(20, -5, 0), pe=(-25, 0, 10), pd=(60, 20, 0), bola=(40, 30, 50), bola_giro=620)),
               (0.999, dict(pes, **segura, pos=(0, 0, 0), bola_giro=720))]
    aberto = dict(me=(-60, 120, 10), ce=(-1, 0, 0), md=(60, 120, 10), cd=(1, 0, 0), pe=(-75, 0, 10), pd=(70, 0, 0),
                  flor_e=(0, 0, -15), flor_d=(0, 0, 15), pos=(0, 0, 0))
    fechado = dict(me=(10, -110, 20), ce=(-1, 0, 0), md=(-10, -110, 20), cd=(1, 0, 0), pe=(-30, 0, 10), pd=(25, 0, 0),
                   flor_e=(0, 0, 15), flor_d=(0, 0, -15), pos=(0, 0, 0))
    vitoria = [(0.00, dict(pes, **aberto, rosto='feliz', bola=(-150, 0, 30)))]
    for i in range(1, 12):
        if i % 2:
            vitoria.append((i / 12, dict(pos=(0, 30, 0), pe=(-50, 25, 10), pd=(45, 25, 0))))
        else:
            vitoria.append((i / 12, dict(fechado if i % 4 == 2 else aberto)))
    vitoria += [(0.90, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    vitoria.sort(key=lambda k: k[0])
    sentado = dict(pos=(0, -118, 0), corpo=(15, 0, 0), pe=(-40, 0, 85), pd=(40, 0, 85), je=(-0.3, 0.6, 0.6),
                   jd=(0.3, 0.6, 0.6), me=(45, -60, 70), ce=(-1, -0.5, 0), md=(-30, -60, 70), cd=(1, -0.5, 0),
                   bola=(0, 39, 60), flor_e=(0, 0, 40), flor_d=(0, 0, -40), rosto='triste')
    derrota = [(0.00, sentado), (0.50, dict(corpo=(20, 0, 0), flor_e=(0, 0, 58), flor_d=(0, 0, -58)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    37, 'dente-de-leao', 'Basquete', poses_dente_de_leao,
    recorte=(69, 45, 640, 747), semente=(200, 330),
    pele=(213, 181, 128),
    rosto=(150, 175, 225, 240), olhos=[(161, 182, 184, 213), (186, 180, 206, 210)], boca=(176, 216, 202, 233),
    topo_cabeca=(190, 156),
    corpo=dict(borda=64, dentro=6, espessura=0.26,
               laco=[(95, 150), (285, 150), (285, 375), (272, 440), (160, 440), (150, 375), (95, 370)]),
    pecas=dict(
        # as flores amarelas que ele segura vão com as mãos
        flor_e=dict(poligono=[(96, 100), (178, 100), (178, 152), (96, 152)], cor=(254, 233, 0), tolerancia=80,
                    borda=18, dentro=1, espessura=0.2, z=10, pivo=(125, 145), pai='mao_e'),
        flor_d=dict(poligono=[(250, 172), (358, 172), (358, 275), (250, 275)], cor=(254, 233, 0), tolerancia=80,
                    borda=22, dentro=1, espessura=0.2, z=10, pivo=(290, 240), pai='mao_d'),
    ),
    remendos=[[(140, 225), (170, 225), (170, 305), (140, 305)], [(255, 250), (285, 250), (285, 305), (255, 305)]],
    bracos=dict(e=[(160, 285), (140, 205), (125, 145)], d=[(255, 300), (275, 265), (290, 240)]),
    braco=dict(l1=72, l2=62),
    mao=dict(tipo='punho', comprimento=26, largura=1.2),
    pernas=dict(e=[(200, 430), (165, 478), (115, 468)], d=[(245, 410), (320, 385), (345, 410)]),
    perna=dict(coxa=72, canela=60, tornozelo=12, pe=42, r_coxa=20, r_joelho=14, r_tornozelo=11),
    roupa=dict(calca=('#E5E1D8', 0.38), meia=('#F2F2F2', 0.72), sapato='#3F3F3F'),
    objetos=[dict(tipo='cesta', pos=(170, 400, -60), raio=52, tabela=False),
             dict(tipo='bola', raio=38, textura='basquete')],
)


# --- Vôlei ---

def poses_quiabo(cfg, g):
    """Quiabo: manchete e toque, a bola subindo e descendo sem parar. Vence pulando num pé só como na carta
    (chutando e acenando), trocando de perna; perde curvado, de braços caídos e o chapéu tombado."""
    pes = dict(pe=(-35, 0, 10), pd=(35, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    manchete = dict(me=(23, -111, 75), ce=(-1, -0.3, 0), md=(-50, -100, 75), cd=(1, -0.3, 0), pos=(0, -25, 0),
                    je=(-0.5, 0, 1), jd=(0.5, 0, 1))
    toque = dict(me=(0, 125, 85), ce=(-1, 0.3, 0), md=(-10, 135, 85), cd=(1, 0.3, 0), pos=(0, -10, 0))
    esporte = [(0.00, dict(pes, **manchete, bola=(5, 135, 110), bola_giro=0.0, chapeu=(0, 0, -6))),
               (0.12, dict(pos=(0, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6), chapeu=(0, 0, 4))),
               (0.25, dict(toque, pos=(0, 0, 0), bola=(10, 520, 90), bola_giro=180)),
               (0.50, dict(toque, bola=(15, 425, 45), bola_giro=360, chapeu=(0, 0, 6))),
               (0.62, dict(pos=(0, 6, 0), me=(-5, 150, 60), md=(-5, 160, 60), chapeu=(0, 0, -4))),
               (0.75, dict(manchete, pos=(0, 0, 0), bola=(10, 560, 60), bola_giro=540)),
               (0.999, dict(manchete, bola=(5, 135, 110), bola_giro=720, chapeu=(0, 0, -6)))]
    acena = dict(be=(-130, 0, -30, 0), bd=(130, 0, 30, 0))
    vitoria = [(0.00, dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], rosto='feliz',
                           pos=(0, 10, 0), bola=(130, 0, 40), chapeu=(0, 0, 0))),
               (0.25, dict(acena, pos=(0, 40, 0), pe=(g['pe'][0], 40, g['pe'][2]), chapeu=(0, 0, 12))),
               (0.50, dict(be=g['be'], bd=g['bd'], pos=(0, 10, 0), pe=(-90, 60, 20), je=(-1, 0.3, 0.5), pd=(35, 0, 0),
                           jd=(0.6, 0, 0.6), chapeu=(0, 0, -10))),
               (0.75, dict(acena, pos=(0, 40, 0), pd=(35, 40, 0), chapeu=(0, 0, 12))),
               (0.90, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    curvado = dict(pes, corpo=(25, 0, 0), pos=(0, -12, 0), be=(-8, -20, 0, 0), bd=(8, -20, 0, 0), rosto='triste',
                   chapeu=(30, 0, 8), bola=(60, 0, 70))
    derrota = [(0.00, dict(curvado, raiz=(0, 0, 3))), (0.50, dict(raiz=(0, 0, -3), corpo=(29, 0, 0), chapeu=(34, 0, 10)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    15, 'quiabo', 'Vôlei', poses_quiabo,
    recorte=(69, 45, 640, 747), semente=(320, 300),
    pele=(208, 181, 134),
    rosto=(290, 128, 352, 195), olhos=[(295, 136, 311, 161), (327, 135, 346, 158)], boca=(297, 170, 330, 189),
    topo_cabeca=(325, 55),
    corpo=dict(borda=56, dentro=6, espessura=0.32,
               laco=[(270, 50), (380, 50), (392, 150), (390, 300), (372, 375), (348, 392), (330, 430), (300, 530),
                     (275, 530), (250, 430), (246, 300), (262, 150)]),
    pecas=dict(
        # o chapeuzinho do quiabo balança
        chapeu=dict(poligono=[(268, 48), (382, 48), (382, 138), (268, 138)], cor=(107, 164, 49), tolerancia=28,
                    borda=16, dentro=1, espessura=0.3, z=4, pivo=(325, 132)),
    ),
    atras=[[(280, 110), (372, 110), (372, 138), (280, 138)]],
    remendos=[[(248, 232), (292, 232), (292, 265), (248, 265)], [(345, 250), (388, 250), (388, 280), (345, 280)]],
    bracos=dict(e=[(285, 250), (230, 235), (188, 214)], d=[(358, 262), (395, 265), (410, 228)]),
    braco=dict(l1=58, l2=48),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(272, 425), (262, 452), (250, 470)], d=[(335, 398), (378, 388), (415, 378)]),
    perna=dict(coxa=58, canela=52, tornozelo=11, pe=36, r_coxa=13, r_joelho=11, r_tornozelo=9),
    chao=-125,
    roupa=dict(pele_perna='#5A9C6E', sapato='#C8A0A6'),
    objetos=[dict(tipo='bola', raio=30, textura='volei')],
)


def poses_capuchinha(cfg, g):
    """Capuchinha: segura a bola, levanta, arma o braço, salta (a pose da carta) e corta; a bola bate no chão e
    volta quicando para a mão. Vence rodopiando de braços abertos; perde murcha, a flor caída para a frente."""
    pes = dict(pe=(-40, 0, 10), pd=(40, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    segura = dict(me=(45, -25, 65), ce=(-1, -1, 0), bola_e=1.0)
    esporte = [(0.00, dict(pes, **segura, md=(-20, -60, 40), cd=(1, -0.5, 0), pos=(0, 0, 0), corpo=(0, 0, 0),
                           bola_giro=0.0, flutua=0.0)),
               (0.10, dict(me=(20, 120, 40), ce=(-1, 0, 0), bola_e=0.0, bola=(-10, 420, 50), bola_giro=90)),
               (0.20, dict(md=(25, 110, -50), cd=(1, 0.3, -0.5), corpo=(-12, 0, 0), pos=(0, -25, 0), bola=(0, 470, 50),
                           bola_giro=150)),
               (0.30, dict(pos=(0, 70, 0), flutua=1.0, pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'],
                           bola=(60, 470, 60), bola_giro=200)),
               (0.36, dict(md=(75, 95, 60), cd=(1, -0.3, 0), pow_d=1.0, corpo=(8, 0, 0), bola=(115, 385, 70),
                           bola_giro=240)),
               (0.46, dict(pes, flutua=0.0, pos=(0, -15, 0), corpo=(0, 0, 0), pow_d=0.0, be=(-12, 0, 0, 0),
                           bd=(12, 0, 0, 0), bola=(-180, 0, 90), bola_giro=380)),
               (0.60, dict(pos=(0, 0, 0), bola=(-120, 170, 80), bola_giro=480)),
               (0.76, dict(me=(45, -10, 70), ce=(-1, -1, 0), bola=(-30, 110, 70), bola_giro=600)),
               (0.88, dict(segura, md=(-20, -60, 40), cd=(1, -0.5, 0), bola_giro=690)),
               (0.999, dict(bola_giro=720))]
    abertos = dict(me=(-100, 20, 0), ce=(0, -1, 0), md=(100, 20, 0), cd=(0, -1, 0))
    vitoria = [(0.00, dict(pes, **abertos, rosto='feliz', flutua=1.0, pos=(0, 10, 0), raiz=(0, 0, 0), bola=(130, 0, 40))),
               (0.30, dict(raiz=(0, 180, 0), pos=(0, 25, 0))),
               (0.60, dict(raiz=(0, 359, 0), pos=(0, 10, 0))),
               (0.61, dict(raiz=(0, 0, 0))),
               (0.72, dict(me=(-40, 120, 10), ce=(-1, 0, 0), md=(40, 120, 10), cd=(1, 0, 0), pos=(0, 40, 0))),
               (0.84, dict(abertos, pos=(0, 10, 0))),
               (0.92, dict(rosto='piscada')), (0.96, dict(rosto='feliz'))]
    murcha = dict(pes, corpo=(22, 0, 8), pos=(0, -10, 0), be=(-6, -15, 0, 0), bd=(6, -15, 0, 0), rosto='triste',
                  bola=(110, 0, 40))
    derrota = [(0.00, murcha), (0.50, dict(corpo=(26, 0, -4)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    49, 'capuchinha', 'Vôlei', poses_capuchinha,
    recorte=(69, 45, 640, 747), semente=(290, 330),
    pele=(228, 196, 170), cor_rosto=(247, 230, 48),
    fora=[(165, 220, 210, 262), (325, 450, 365, 490)],
    rosto=(255, 145, 305, 198), olhos=[(264, 155, 280, 176), (282, 151, 299, 172)], boca=(261, 174, 300, 192),
    topo_cabeca=(280, 100),
    corpo=dict(borda=72, dentro=6, espessura=0.26,
               laco=[(125, 95), (355, 95), (380, 165), (380, 235), (345, 250), (340, 370), (360, 500), (330, 530),
                     (310, 530), (290, 380), (250, 375), (232, 330), (125, 330)]),
    bracos=dict(e=[(250, 282), (212, 275), (192, 250)], d=[(325, 275), (370, 255), (405, 228)]),
    braco=dict(l1=58, l2=50),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(262, 350), (228, 398), (200, 398)], d=[(312, 360), (330, 418), (342, 462)]),
    perna=dict(coxa=72, canela=70, tornozelo=12, pe=38, r_coxa=17, r_joelho=12, r_tornozelo=10),
    chao=-150,
    roupa=dict(manga=('#E6D262', 0.28), calca=('#1497C1', 0.36), sapato='#B4706F'),
    objetos=[dict(tipo='bola', raio=30, textura='volei')],
)


# --- Handebol ---

def poses_brocolis(cfg, g):
    """Brócolis: três passos, salta (a pose da carta, braço armado) e arremessa; a bola bate lá na frente e volta
    num passe. Vence socando o ar e pulando; perde sentado no chão, de pernas abertas, com a bola entre elas."""
    pes = dict(pe=(-45, 0, 10), pd=(45, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    segura = dict(me=(45, -35, 70), ce=(-1, -1, 0), md=(-55, -40, 70), cd=(1, -1, 0), bola_e=1.0)
    esporte = [(0.00, dict(pes, **segura, pos=(0, 0, 0), corpo=(0, 0, 0), bola_giro=0.0, flutua=0.0)),
               (0.10, dict(pos=(10, -6, 0), pe=(-35, 25, 20))),
               (0.20, dict(pos=(20, -6, 0), pe=(-25, 0, 10), pd=(65, 25, 10))),
               (0.30, dict(pos=(20, -25, 0), pd=(65, 0, 0), be=g['be'], md=(-30, -20, 60))),
               (0.40, dict(pos=(20, 80, 0), flutua=1.0, pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], bd=g['bd'])),
               (0.48, dict(me=(160, 40, 60), ce=(-1, -1, 0), corpo=(0, 0, -10), bola_e=0.6, bola=(200, 330, 60),
                           bola_giro=120)),
               (0.52, dict(bola_e=0.0, bola=(240, 300, 60), bola_giro=160)),
               (0.60, dict(pes, pos=(20, -20, 0), flutua=0.0, corpo=(0, 0, 0), bola=(320, 120, 40), bola_giro=260,
                           be=(-15, 0, 0, 0), bd=(15, 0, 0, 0))),
               (0.70, dict(pos=(0, 0, 0), bola=(300, 0, 40), bola_giro=360)),
               (0.82, dict(bola=(170, 150, 60), bola_giro=520, me=(60, -20, 80), ce=(-1, -1, 0))),
               (0.92, dict(segura, bola_giro=680)),
               (0.999, dict(bola_giro=720))]
    e_cima = dict(me=(-20, 130, 20), ce=(-1, 0, 0), md=(40, -60, 30), cd=(1, -0.5, 0))
    d_cima = dict(me=(-40, -60, 30), ce=(-1, -0.5, 0), md=(20, 130, 20), cd=(1, 0, 0))
    no_ar = dict(pos=(0, 35, 0), pe=(-45, 30, 10), pd=(45, 30, 0))
    vitoria = [(0.00, dict(pes, **e_cima, rosto='feliz', pos=(0, 0, 0), bola=(-130, 0, 40))),
               (0.15, no_ar), (0.30, dict(pes, **d_cima, pos=(0, 0, 0))), (0.45, no_ar),
               (0.60, dict(pes, me=(-30, 130, 10), ce=(-1, 0, 0), md=(30, 130, 10), cd=(1, 0, 0), pos=(0, 0, 0))),
               (0.75, no_ar), (0.88, dict(pes, **e_cima, pos=(0, 0, 0), rosto='piscada')), (0.93, dict(rosto='feliz'))]
    sentado = dict(pos=(0, -123, 0), pe=(-70, 0, 80), pd=(70, 0, 80), je=(-0.5, 0.5, 0.6), jd=(0.5, 0.5, 0.6),
                   corpo=(18, 0, 0), me=(-5, -105, 40), ce=(-1, 0, 0), md=(-63, -105, 40), cd=(1, 0, 0),
                   bola=(0, 0, 80), bola_giro=0.0, rosto='triste')
    derrota = [(0.00, sentado), (0.50, dict(corpo=(22, 0, 0), bola=(6, 0, 80), bola_giro=20)),
               (0.999, dict(corpo=(18, 0, 0), bola=(0, 0, 80), bola_giro=0.0))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    11, 'brocolis', 'Handebol', poses_brocolis,
    recorte=(69, 45, 640, 747), semente=(340, 250),
    pele=(216, 178, 128),
    rosto=(318, 158, 388, 205), olhos=[(323, 168, 344, 183), (358, 173, 380, 190)], boca=(336, 185, 360, 198),
    topo_cabeca=(360, 65),
    corpo=dict(borda=72, dentro=6, espessura=0.28,
               laco=[(270, 60), (460, 60), (460, 185), (410, 200), (400, 300), (375, 365), (265, 365), (285, 300),
                     (285, 205), (270, 185)]),
    bracos=dict(e=[(300, 215), (255, 228), (218, 195)], d=[(398, 222), (428, 262), (400, 278)]),
    braco=dict(l1=62, l2=58),
    mao=dict(tipo='punho', comprimento=26, largura=1.2),
    pernas=dict(e=[(285, 340), (232, 408), (190, 468)], d=[(345, 350), (375, 388), (310, 398)]),
    perna=dict(coxa=75, canela=70, tornozelo=12, pe=44, r_coxa=20, r_joelho=14, r_tornozelo=11),
    roupa=dict(manga=('#E6E2DA', 0.25), calca=('#E2DED6', 0.36), meia=('#F2F2F2', 0.62), sapato='#2E2E2E'),
    objetos=[dict(tipo='bola', raio=27, textura='handebol')],
)


def poses_major_gomes(cfg, g):
    """Major-gomes: quica a bola duas vezes, passa pela pose da carta, finta e arremessa; a bola quica lá do lado e
    volta num passe. Vence batendo continência (é major!) e pulando de punho no alto; perde com a mão na testa,
    balançando a cabeça, as hastes caídas."""
    pes = dict(pe=(-50, 0, 10), pd=(45, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    mao = dict(md=(25, -100, 50), cd=(1, 0, 0), bola_d=1.0)
    chao_ = dict(md=(25, -88, 50), cd=(1, 0, 0), bola_d=0.0, bola=(68, 0, 60))
    esporte = [(0.00, dict(pes, **mao, me=(-20, -95, 30), ce=(-1, 0, 0), pos=(0, 0, 0), corpo=(0, 0, 0),
                           bola_giro=0.0, ramos=(0, 0, 0))),
               (0.07, dict(chao_, bola_giro=60, ramos=(0, 0, 6))), (0.14, dict(mao, bola_giro=120, ramos=(0, 0, -4))),
               (0.21, dict(chao_, bola_giro=180, ramos=(0, 0, 6))), (0.28, dict(mao, bola_giro=240, ramos=(0, 0, 0))),
               (0.38, dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], bola_d=1.0,
                           bola_giro=260, ramos=(0, 0, -10))),
               (0.45, dict(md=(30, 45, 75), cd=(1, 0, 0), ramos=(-8, 0, 6))),
               (0.51, dict(bd=g['bd'], ramos=(0, 0, -12))),
               (0.59, dict(md=(-45, 0, 90), cd=(1, -0.5, 0), corpo=(10, 0, -6), bola_d=0.0, bola=(-110, 190, 120),
                           bola_giro=360, pe=(-75, 0, 35), pd=(50, 30, -15), je=(-0.6, 0, 1), jd=(0.6, 0, 0.6),
                           ramos=(10, 0, 14))),
               (0.70, dict(pes, corpo=(0, 0, 0), be=(-10, 0, 0, 0), bd=(10, 0, 0, 0), bola=(-240, 0, 60),
                           bola_giro=460, ramos=(0, 0, -4))),
               (0.82, dict(bola=(-110, 170, 70), bola_giro=560, md=(-5, -55, 85), cd=(1, -0.5, 0), ramos=(0, 0, 0))),
               (0.92, dict(mao, bola_giro=680)),
               (0.999, dict(bola_giro=720))]
    juntos = dict(pe=(-30, 0, 5), pd=(30, 0, 5), je=(-0.2, 0, 1), jd=(0.2, 0, 1))
    sentido = dict(juntos, be=(-6, 0, 0, 0), bd=(6, 0, 0, 0), pos=(0, 0, 0), corpo=(-4, 0, 0), ramos=(0, 0, 0))
    continencia = dict(md=(-42, 70, 45), cd=(1, 0.3, 0.2))
    vitoria = [(0.00, dict(sentido, bola=(150, 0, 40))),
               (0.12, dict(continencia)),
               (0.42, dict(continencia, ramos=(0, 0, 5))),
               (0.52, dict(sentido)),
               (0.60, dict(pos=(0, -25, 0), je=(-0.4, 0, 1), jd=(0.4, 0, 1), corpo=(8, 0, 0))),
               (0.70, dict(pos=(0, 60, 0), md=(15, 140, 20), cd=(1, 0, 0), me=(-30, -40, 40), ce=(-1, -0.5, 0),
                           corpo=(-6, 0, 0), rosto='feliz', ramos=(-18, 0, 0))),
               (0.80, dict(pos=(0, -10, 0), ramos=(12, 0, 0))),
               (0.88, dict(sentido, rosto='piscada')), (0.93, dict(rosto='feliz')), (0.98, dict(rosto='neutro'))]
    testa = dict(pes, md=(-45, 75, 55), cd=(1, -0.2, 0.4), me=(20, -95, 20), ce=(-1, 0.3, -0.2), rosto='triste',
                 bola=(140, 0, 50))
    derrota = [(0.00, dict(testa, corpo=(14, -8, 0), ramos=(35, 0, 8))),
               (0.25, dict(corpo=(14, 8, 0), ramos=(38, 0, -8))),
               (0.50, dict(corpo=(14, -8, 0), ramos=(35, 0, 8))),
               (0.75, dict(corpo=(14, 8, 0), ramos=(38, 0, -8)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


AMARELO_BOTAO, ROSA_FLOR = '#E6D84A', '#B0306E'

personagem(
    53, 'major-gomes', 'Handebol', poses_major_gomes,
    recorte=(69, 45, 640, 747), semente=(260, 300),
    pele=(224, 185, 156), cor_rosto=(250, 250, 250),
    # a cabeça é só o rosto desenhado no branco da carta, entre as hastes
    incluir=[[(206, 128), (252, 128), (262, 145), (260, 170), (250, 186), (212, 186), (202, 170), (200, 145)]],
    rosto=(202, 130, 260, 188), olhos=[(214, 145, 228, 158), (231, 144, 250, 157)], boca=(219, 168, 237, 177),
    topo_cabeca=(230, 128),
    corpo=dict(borda=64, dentro=6, espessura=0.3,
               laco=[(200, 126), (262, 126), (268, 165), (320, 165), (345, 200), (345, 280), (330, 300), (340, 345),
                     (318, 372), (268, 372), (250, 350), (232, 372), (205, 372), (208, 300), (185, 285), (150, 270),
                     (150, 200), (198, 160)]),
    fora=[[(152, 236), (176, 226), (186, 252), (160, 262)], (165, 258, 195, 285), (300, 195, 330, 222)],
    bracos=dict(e=[(180, 245), (132, 258), (172, 272)], d=[(312, 212), (352, 212), (385, 170)]),
    braco=dict(l1=52, l2=52),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(238, 345), (232, 412), (280, 380)], d=[(300, 340), (362, 410), (400, 468)]),
    perna=dict(coxa=85, canela=68, tornozelo=12, pe=42, r_coxa=19, r_joelho=13, r_tornozelo=10),
    roupa=dict(manga=('#DAD6CE', 0.28), calca=('#DAD3CC', 0.34), meia=('#F2F2F2', 0.85), sapato='#8E9494'),
    objetos=[dict(tipo='ramos', pivo=(230, 140), raio=2.2, cor='#9A9C96',
                  hastes=[[(229, 145), (231, 110), (232, 75), (227, 57)], [(232, 78), (218, 68), (211, 65)],
                          [(231, 112), (245, 100), (260, 88), (274, 60)], [(260, 88), (278, 76)],
                          [(240, 138), (270, 128), (303, 111)], [(270, 128), (279, 110)], [(229, 130), (207, 110)],
                          [(230, 120), (221, 99)], [(225, 138), (192, 121)], [(218, 141), (170, 141)]],
                  botoes=[((227, 55), 4, AMARELO_BOTAO), ((210, 63), 4, AMARELO_BOTAO), ((275, 58), 4, AMARELO_BOTAO),
                          ((281, 74), 7, ROSA_FLOR), ((307, 109), 7, ROSA_FLOR), ((280, 108), 4, AMARELO_BOTAO),
                          ((206, 108), 4, AMARELO_BOTAO), ((220, 97), 4, AMARELO_BOTAO),
                          ((191, 119), 4, AMARELO_BOTAO), ((167, 141), 4, AMARELO_BOTAO)]),
             dict(tipo='bola', raio=23, textura='handebol')],
)


# --- Natação ---

def poses_abobrinha(cfg, g):
    """Abobrinha: nada crawl em pé na água, como na carta: os braços giram alternados, o corpo vira para respirar
    e a ponta bate como nadadeira. Vence saltando da água como golfinho, dando uma estrela no ar; perde afundando
    devagar até a touca, de braços largados."""
    def roda(k, lado):   # o braço dá a volta: alto → frente → dentro d'água → atrás
        a = 2 * math.pi * k / 8
        r = 118
        z = r * math.sin(a) * (1 if math.sin(a) > 0 else 0.45)
        return ((-25 if lado == 'e' else 25), r * math.cos(a), z + 15)
    esporte = []
    for k in range(8):
        t = k / 8
        d = dict(me=roda(k, 'e'), ce=(-1, 0, 0), md=roda(k + 4, 'd'), cd=(1, 0, 0),
                 corpo=(0, 18 * math.sin(2 * math.pi * t), 0), pos=(0, 8 * math.sin(4 * math.pi * t), 0),
                 cauda=(22 if k % 2 else -22, 0, 0))
        if k == 0:
            d.update(raiz=(0, 0, 0), rosto='neutro')
        esporte.append((t, d))
    bracos_cima = dict(me=(-50, 130, 20), ce=(-1, 0, 0), md=(50, 130, 20), cd=(1, 0, 0))
    bate_e = dict(me=(-60, -20, 90), ce=(-1, 0, 0), md=(40, 120, 30), cd=(1, 0, 0))
    bate_d = dict(me=(-40, 120, 30), ce=(-1, 0, 0), md=(60, -20, 90), cd=(1, 0, 0))
    vitoria = [(0.00, dict(bate_e, pos=(0, 0, 0), raiz=(0, 0, 0), corpo=(0, 0, 0), rosto='feliz', cauda=(0, 0, 0))),
               (0.10, dict(bate_d, cauda=(20, 0, 0))), (0.20, dict(bate_e, cauda=(-20, 0, 0))),
               (0.30, dict(bate_d, cauda=(20, 0, 0))),
               (0.40, dict(bracos_cima, pos=(0, -50, 0), corpo=(10, 0, 0), cauda=(0, 0, 0))),
               (0.55, dict(pos=(0, 110, 0), corpo=(-12, 0, 0), cauda=(30, 0, 0))),
               (0.62, dict(pos=(0, 120, 0), corpo=(-6, 0, 0), cauda=(-30, 0, 0))),
               (0.76, dict(pos=(0, -55, 0), corpo=(10, 0, 0), cauda=(10, 0, 0))),
               (0.86, dict(bate_e, pos=(0, 0, 0), corpo=(0, 0, 0), rosto='piscada')), (0.92, dict(rosto='feliz'))]
    largados = dict(me=(-110, -35, 30), ce=(-1, 0, 0), md=(110, -35, 30), cd=(1, 0, 0), rosto='triste',
                    raiz=(0, 0, 0), corpo=(8, 0, 0))
    derrota = [(0.00, dict(largados, pos=(0, -40, 0), cauda=(8, 0, 0))),
               (0.50, dict(pos=(0, -175, 0), corpo=(12, 0, 4), cauda=(-8, 0, 0), me=(-115, 60, 30), md=(115, 60, 30)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    5, 'abobrinha', 'Natação', poses_abobrinha,
    recorte=(69, 45, 640, 747), semente=(300, 300),
    pele=(214, 180, 130), cor_rosto=(142, 196, 160), cor_boca=(142, 196, 160),
    rosto=(183, 105, 285, 198), olhos=[], boca=(233, 158, 271, 194),
    topo_cabeca=(235, 62),
    corpo=dict(borda=60, dentro=6, espessura=0.36),
    pecas=dict(
        # a ponta da abobrinha bate como nadadeira
        cauda=dict(poligono=[(268, 402), (300, 416), (338, 392), (405, 392), (405, 505), (268, 505)], borda=14,
                   dentro=1, espessura=0.3, z=0, pivo=(312, 408)),
    ),
    atras=[[(275, 385), (345, 385), (345, 412), (275, 412)]],
    bracos=dict(e=[(225, 226), (145, 233), (75, 240)], d=[(318, 190), (385, 172), (455, 180)]),
    braco=dict(l1=80, l2=70, z=10),
    mao=dict(tipo='punho', comprimento=28, largura=1.2),
    pernas=dict(e=[(300, 400)], d=[(330, 400)]), pelve=(315, 400), sem_pernas=True, chao=-120,
    objetos=[dict(tipo='agua', area=(-700, 700, -160, 150), nivel=185, fundo=320)],
)


def poses_bertalha(cfg, g):
    """Bertalha: nada borboleta, os dois braços girando juntos, o corpo ondulando e as folhas do caule batendo
    em onda, como nadadeiras. Vence num número de nado sincronizado: sobe girando de braços em V; perde
    debruçada na água, folhas murchas."""
    def roda(k, lado):
        a = 2 * math.pi * k / 8
        r = 100
        z = r * math.sin(a) * (1 if math.sin(a) > 0 else 0.45)
        return ((-25 if lado == 'e' else 25), r * math.cos(a), z + 15)
    onda = lambda t, fase, amp: (amp * math.sin(2 * math.pi * (t - fase)), 0, amp * 0.4 * math.sin(2 * math.pi * (t - fase)))
    esporte = []
    for k in range(8):
        t = k / 8
        d = dict(me=roda(k, 'e'), ce=(-1, 0, 0), md=roda(k, 'd'), cd=(1, 0, 0),
                 corpo=(12 * math.sin(2 * math.pi * t), 0, 0), pos=(0, 14 * math.cos(2 * math.pi * t), 0),
                 folha_e=onda(t, 0, 24), folha_d=onda(t, 0.2, 24), folha_b=onda(t, 0.4, 24))
        if k == 0:
            d.update(raiz=(0, 0, 0), rosto='neutro')
        esporte.append((t, d))
    v = dict(me=(-60, 115, 20), ce=(-1, 0, 0), md=(60, 115, 20), cd=(1, 0, 0))
    vitoria = [(0.00, dict(v, pos=(0, 0, 0), raiz=(0, 0, 0), corpo=(0, 0, 0), rosto='feliz', folha_e=(0, 0, -15),
                           folha_d=(0, 0, 15), folha_b=(0, 0, -15))),
               (0.25, dict(pos=(0, 35, 0), raiz=(0, 120, 0), folha_e=(0, 0, 15), folha_d=(0, 0, -15),
                           folha_b=(0, 0, 15))),
               (0.50, dict(pos=(0, 50, 0), raiz=(0, 240, 0), folha_e=(0, 0, -15), folha_d=(0, 0, 15),
                           folha_b=(0, 0, -15), me=(-100, 40, 20), md=(100, 40, 20))),
               (0.75, dict(pos=(0, 25, 0), raiz=(0, 359, 0), folha_e=(0, 0, 15), folha_d=(0, 0, -15),
                           folha_b=(0, 0, 15), me=(-60, 115, 20), md=(60, 115, 20))),
               (0.76, dict(raiz=(0, 0, 0))),
               (0.88, dict(pos=(0, 0, 0), rosto='piscada', folha_e=(0, 0, -15), folha_d=(0, 0, 15),
                           folha_b=(0, 0, -15))),
               (0.94, dict(rosto='feliz'))]
    debrucada = dict(me=(-20, -70, 70), ce=(-1, 0, 0), md=(20, -70, 70), cd=(1, 0, 0), rosto='triste', raiz=(0, 0, 0),
                     folha_e=(0, 0, 28), folha_d=(0, 0, -28), folha_b=(0, 0, 28))
    derrota = [(0.00, dict(debrucada, pos=(0, -10, 0), corpo=(24, 0, 0))),
               (0.50, dict(pos=(0, -30, 0), corpo=(30, 0, 3), folha_e=(0, 0, 34), folha_d=(0, 0, -34),
                           folha_b=(0, 0, 34)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    51, 'bertalha', 'Natação', poses_bertalha,
    recorte=(69, 45, 640, 747), semente=(320, 200),
    pele=(216, 181, 128), cor_rosto=(118, 181, 166), cor_boca=(118, 181, 166),
    fora=[(130, 158, 262, 198), (366, 196, 486, 226)],
    rosto=(292, 100, 392, 190), olhos=[], boca=(307, 154, 341, 183),
    topo_cabeca=(350, 85),
    corpo=dict(borda=64, dentro=6, espessura=0.3),
    pecas=dict(
        # as três folhas do caule batem como nadadeiras
        folha_e=dict(poligono=[(132, 220), (244, 220), (248, 302), (132, 308)], borda=16, dentro=1, espessura=0.22,
                     z=-4, pivo=(250, 300)),
        folha_d=dict(poligono=[(259, 320), (362, 316), (362, 450), (259, 450)], borda=16, dentro=1, espessura=0.22,
                     z=4, pivo=(258, 338)),
        folha_b=dict(poligono=[(118, 366), (236, 362), (236, 452), (118, 452)], borda=16, dentro=1, espessura=0.22,
                     z=-4, pivo=(238, 372)),
    ),
    bracos=dict(e=[(262, 182), (205, 170), (152, 185)], d=[(360, 207), (410, 210), (460, 215)]),
    braco=dict(l1=58, l2=55, z=10),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(280, 320)], d=[(300, 320)]), pelve=(290, 320), sem_pernas=True, chao=-165, zoom_max=2.1,
    objetos=[dict(tipo='agua', area=(-700, 700, -160, 150), nivel=235, fundo=320)],
)


# --- Capoeira ---

def poses_chicoria(cfg, g):
    """Chicória: ginga, solta uma meia-lua de frente, dá um passo e um aú (estrela) atravessando o quadro, e volta
    gingando. Vence batendo palmas no alto, gingando; perde agachada na cocorinha, o braço sobre a cabeça."""
    def ginga(lado, x=0.0):
        if lado == 'e':   # perna esquerda atrás, braço direito protegendo o rosto
            return dict(pe=(x - 45, 0, -55), pd=(x + 45, 0, 25), je=(-0.6, 0.2, 1), jd=(0.6, 0.2, 1),
                        md=(-45, 55, 55), cd=(1, -0.5, 0.3), me=(-35, -45, 25), ce=(-1, -0.3, 0),
                        pos=(x, -18, 0), corpo=(8, 14, 0), folha=(0, 0, 4))
        return dict(pe=(x - 45, 0, 25), pd=(x + 45, 0, -55), je=(-0.6, 0.2, 1), jd=(0.6, 0.2, 1),
                    me=(45, 55, 55), ce=(-1, -0.5, 0.3), md=(35, -45, 25), cd=(1, -0.3, 0),
                    pos=(x, -18, 0), corpo=(8, -14, 0), folha=(0, 0, -4))
    braco_alto = dict(me=(-40, 140, 0), ce=(-1, 0, 0), md=(40, 140, 0), cd=(1, 0, 0))
    esporte = [(0.00, dict(ginga('e'), flutua=0.0, raiz=(0, 0, 0))),
               (0.10, ginga('d')), (0.20, ginga('e')),
               (0.27, dict(pd=(60, 70, 70), jd=(0.6, 0.6, 1), pos=(0, -8, 0), corpo=(0, 0, 0))),
               (0.32, dict(pd=(5, 150, 85), jd=(0.3, 0.6, 1), pe=(-30, 0, -10), corpo=(-8, 0, 0))),
               (0.37, dict(pd=(-85, 115, 40), jd=(-0.3, 0.6, 1), corpo=(-6, -15, 0))),
               (0.43, dict(ginga('d', 60))),
               (0.50, dict(ginga('e', 110), pe=(70, 0, 0), pd=(150, 0, 0), je=(-1, 0, 0.3), jd=(1, 0, 0.3),
                           pos=(110, -25, 0), corpo=(0, 0, 0), **braco_alto)),
               (0.54, dict(flutua=1.0, pe=(-70, 25, 0), pd=(70, 25, 0), pos=(100, -10, 0))),
               (0.61, dict(raiz=(0, 0, 90), pos=(50, 45, 0))),
               (0.68, dict(raiz=(0, 0, 180), pos=(0, 65, 0), pe=(-85, 25, 0), pd=(85, 25, 0))),
               (0.75, dict(raiz=(0, 0, 270), pos=(-55, 45, 0))),
               (0.82, dict(raiz=(0, 0, 359), pos=(-110, -15, 0), pe=(-70, 25, 0), pd=(70, 25, 0))),
               (0.83, dict(raiz=(0, 0, 0), flutua=0.0, pe=(-180, 0, 0), pd=(-40, 0, 0), pos=(-110, -20, 0))),
               (0.91, dict(ginga('d', -55))),
               (0.999, dict(ginga('e')))]
    palmas = dict(me=(55, 140, 25), ce=(-1, 0, 0), md=(-55, 140, 25), cd=(1, 0, 0))
    abre = dict(me=(-30, 120, 25), ce=(-1, 0, 0), md=(30, 120, 25), cd=(1, 0, 0))
    vitoria = []
    for k in range(8):
        lado = 'e' if k // 2 % 2 == 0 else 'd'
        d = dict(ginga(lado), **(palmas if k % 2 == 0 else abre), rosto='feliz', raiz=(0, 0, 0), flutua=0.0)
        vitoria.append((k / 8, d))
    vitoria += [(0.90, dict(rosto='piscada')), (0.95, dict(rosto='feliz'))]
    vitoria.sort(key=lambda k: k[0])
    cocorinha = dict(pos=(0, -95, 0), pe=(-45, 0, 20), pd=(45, 0, 20), je=(-0.5, 0.5, 1), jd=(0.5, 0.5, 1),
                     corpo=(30, 0, 0), md=(-55, 75, 45), cd=(1, 0.3, 0.6), me=(10, -90, 50), ce=(-1, -0.3, 0),
                     rosto='triste', raiz=(0, 0, 0), folha=(0, 0, 10))
    derrota = [(0.00, dict(cocorinha, raiz=(0, 0, 3))), (0.50, dict(raiz=(0, 0, -3), corpo=(34, 0, 0), folha=(0, 0, 14)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    7, 'chicoria', 'Capoeira', poses_chicoria,
    recorte=(69, 45, 640, 747), semente=(190, 290),
    pele=(214, 180, 133),
    rosto=(146, 155, 227, 229), olhos=[(186, 175, 200, 195), (202, 192, 216, 216)], boca=(176, 201, 192, 220),
    topo_cabeca=(170, 152),
    corpo=dict(borda=48, dentro=5, espessura=0.32,
               laco=[(128, 150), (230, 150), (245, 240), (255, 300), (255, 372), (165, 372), (100, 305), (105, 250),
                     (128, 225)]),
    pecas=dict(
        # a folha grande vai atrás, como uma capa
        folha=dict(poligono=[(55, 60), (530, 60), (530, 510), (55, 510)], cor=(0, 102, 52), tolerancia=60,
                   borda=56, dentro=4, espessura=0.03, z=-40, pivo=(215, 240)),
    ),
    atras=[[(172, 212), (218, 212), (222, 262), (170, 262)]],   # o pescoço liga a cabeça à camisa
    bracos=dict(e=[(140, 290), (90, 340), (45, 382)], d=[(225, 280), (285, 235), (335, 195)]),
    braco=dict(l1=60, l2=58),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(200, 368), (205, 430), (205, 488)], d=[(245, 368), (300, 350), (200, 345)]),
    perna=dict(coxa=64, canela=62, tornozelo=12, pe=40, r_coxa=19, r_joelho=15, r_tornozelo=13),
    roupa=dict(manga=('#E6E2DA', 0.36), calca=('#ECE8E0', 0.97)),
)


def poses_beldroega(cfg, g):
    """Beldroega: ginga, gira numa armada (a perna estendida dando a volta), solta a bênção (a pose da carta) e
    desce numa negativa, com a mão no chão. Vence dançando a roda de braços abertos e girando; perde de cabeça
    baixa, chutando o chão, os braços caídos."""
    def ginga(lado):
        if lado == 'e':
            return dict(pe=(-45, 0, -55), pd=(45, 0, 25), je=(-0.6, 0.2, 1), jd=(0.6, 0.2, 1), md=(-40, 55, 55),
                        cd=(1, -0.5, 0.3), me=(-35, -45, 25), ce=(-1, -0.3, 0), pos=(0, -18, 0), corpo=(8, 14, 0),
                        ramo=(0, 0, 5))
        return dict(pe=(-45, 0, 25), pd=(45, 0, -55), je=(-0.6, 0.2, 1), jd=(0.6, 0.2, 1), me=(40, 55, 55),
                    ce=(-1, -0.5, 0.3), md=(35, -45, 25), cd=(1, -0.3, 0), pos=(0, -18, 0), corpo=(8, -14, 0),
                    ramo=(0, 0, -5))
    abertos = dict(me=(-100, 25, 15), ce=(-1, -0.3, 0), md=(100, 25, 15), cd=(1, -0.3, 0))
    esporte = [(0.00, dict(ginga('e'), flutua=0.0, raiz=(0, 0, 0))),
               (0.10, ginga('d')),
               (0.18, dict(abertos, flutua=1.0, pe=(-15, 0, 0), pd=(45, 0, -30), je=(-0.4, 0, 1), jd=(0.6, 0, 1),
                           pos=(0, -10, 0), corpo=(0, -30, 0))),
               (0.25, dict(raiz=(0, 120, 0), pd=(135, 80, 0), corpo=(0, 0, -10), ramo=(0, 0, -12))),
               (0.32, dict(raiz=(0, 240, 0), pd=(135, 80, 0))),
               (0.39, dict(raiz=(0, 359, 0), pd=(45, 0, 0), corpo=(0, 0, 0), ramo=(0, 0, 0))),
               (0.40, dict(raiz=(0, 0, 0), flutua=0.0, pe=(-15, 0, 0), pd=(45, 0, 0))),
               (0.48, dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 0, 0),
                           corpo=(-10, 0, 0), ramo=(0, 0, 8))),
               (0.56, dict(pe=(-50, 60, 90), je=(-0.4, 0.5, 1), pd=(45, 0, 0), corpo=(-14, 0, 0))),
               (0.64, ginga('e')),
               (0.72, dict(pos=(0, -95, 0), pd=(30, 0, 10), jd=(0.5, 0.4, 1), pe=(-150, 0, 30), je=(-1, 0.3, 0.3),
                           md=(15, -55, 15), cd=(1, 0.5, 0), me=(45, 60, 50), ce=(-1, -0.5, 0.3), corpo=(20, 0, -18),
                           ramo=(0, 0, 10))),
               (0.82, dict(pos=(0, -90, 0), corpo=(18, 8, -16))),
               (0.91, ginga('d')),
               (0.999, ginga('e'))]
    vitoria = [(0.00, dict(abertos, pe=(-45, 0, 10), pd=(45, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6),
                           corpo=(0, 0, 8), pos=(0, 0, 0), rosto='feliz', raiz=(0, 0, 0), flutua=0.0, ramo=(0, 0, 8))),
               (0.14, dict(corpo=(0, 0, -8), pos=(0, -10, 0), pe=(-45, 18, 10), ramo=(0, 0, -8))),
               (0.28, dict(corpo=(0, 0, 8), pos=(0, 0, 0), pe=(-45, 0, 10), pd=(45, 18, 0), ramo=(0, 0, 8))),
               (0.40, dict(corpo=(0, 0, 0), pd=(45, 0, 0), flutua=1.0, me=(-40, 135, 10), md=(40, 135, 10),
                           ramo=(0, 0, 0))),
               (0.55, dict(raiz=(0, 180, 0), pos=(0, 20, 0), ramo=(0, 0, -14))),
               (0.70, dict(raiz=(0, 359, 0), pos=(0, 0, 0), ramo=(0, 0, 0))),
               (0.71, dict(raiz=(0, 0, 0), flutua=0.0)),
               (0.80, dict(md=(10, 140, 10), cd=(1, 0, 0), me=(-40, -60, 30), ce=(-1, -0.5, 0))),
               (0.90, dict(rosto='piscada')), (0.95, dict(rosto='feliz'))]
    cabisbaixa = dict(corpo=(24, 0, 0), be=(-5, -10, 0, 0), bd=(5, -10, 0, 0), rosto='triste', pe=(-35, 0, 10),
                      je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6), raiz=(0, 0, 0), ramo=(0, 0, 14), pos=(0, -4, 0))
    derrota = [(0.00, dict(cabisbaixa, pd=(40, 0, 30))), (0.25, dict(pd=(40, 10, -20), corpo=(24, 5, 0))),
               (0.50, dict(pd=(40, 0, 30), corpo=(24, 0, 0))), (0.75, dict(pd=(40, 10, -20), corpo=(24, -5, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    45, 'beldroega', 'Capoeira', poses_beldroega,
    recorte=(69, 45, 640, 747), semente=(400, 175),
    pele=(97, 82, 74),
    rosto=(338, 175, 412, 243), olhos=[(359, 197, 371, 210), (348, 217, 360, 232)], boca=(370, 213, 381, 226),
    topo_cabeca=(390, 178),
    # a camisa fica; a manga comprida e a calça (o mesmo branco) saem
    tronco=[[(300, 282), (400, 262), (408, 338), (300, 340)]],
    remover=[((216, 212, 203), 24, 800)],
    corpo=dict(borda=64, dentro=6, espessura=0.28,
               laco=[(250, 40), (470, 40), (525, 200), (470, 320), (408, 342), (300, 342), (290, 255), (240, 200)]),
    pecas=dict(
        # o galho com as folhas, atrás do corpo
        ramo=dict(poligono=[(60, 195), (292, 195), (300, 300), (262, 345), (205, 470), (60, 470)], borda=40,
                  dentro=3, espessura=0.12, z=-30, pivo=(290, 245)),
    ),
    bracos=dict(e=[(305, 272), (250, 320), (200, 370)], d=[(395, 270), (430, 310), (480, 360)]),
    braco=dict(l1=66, l2=64),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(332, 338), (375, 322), (280, 335)], d=[(362, 338), (358, 398), (360, 452)]),
    perna=dict(coxa=64, canela=62, tornozelo=12, pe=40, r_coxa=19, r_joelho=15, r_tornozelo=13),
    roupa=dict(manga=('#ECE8E0', 0.9), calca=('#ECE8E0', 0.97)),
)


# --- Zumba ---

def poses_cebolinha(cfg, g):
    """Cebolinha: passo e toca para os dois lados bombeando os braços, pula girando de braços para o alto e
    sacode os ombros, voltando à pose da carta; o rabinho branco balança junto. Vence de braços para o alto,
    mandando ver de um lado para o outro, com dois pulos; perde murchando, o corpo tombando para a frente."""
    carta = dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 0, 0),
                 corpo=(0, 0, 0), raiz=(0, 0, 0), flutua=0.0, bulbo=(0, 0, 0))
    joelhos = dict(je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    cima_e = dict(me=(-20, 120, 20), ce=(-1, 0, 0), md=(40, -40, 40), cd=(1, -0.5, 0))
    cima_d = dict(me=(-50, -40, 30), ce=(-1, -0.5, 0), md=(20, 120, 20), cd=(1, 0, 0))
    esporte = [(0.00, carta),
               (0.08, dict(cima_e, **joelhos, pos=(25, -12, 0), pe=(-10, 0, 10), pd=(60, 0, 0), corpo=(0, 0, -8),
                           bulbo=(0, 0, 12))),
               (0.16, dict(cima_d, pos=(30, 0, 0), pe=(10, 12, 10), corpo=(0, 0, 8), bulbo=(0, 0, -12))),
               (0.24, dict(cima_e, pos=(-25, -12, 0), pe=(-60, 0, 10), pd=(10, 0, 0), corpo=(0, 0, 8),
                           bulbo=(0, 0, -12))),
               (0.32, dict(cima_d, pos=(-30, 0, 0), pd=(-10, 12, 0), corpo=(0, 0, -8), bulbo=(0, 0, 12))),
               (0.40, dict(pos=(0, -25, 0), pe=(-35, 0, 10), pd=(35, 0, 0), je=(-0.5, 0, 1), jd=(0.5, 0, 1),
                           me=(-30, -60, 40), md=(30, -60, 40), corpo=(10, 0, 0), bulbo=(0, 0, 0))),
               (0.46, dict(flutua=1.0, pos=(0, 55, 0), raiz=(0, 120, 0), me=(-40, 135, 10), md=(40, 135, 10),
                           corpo=(0, 0, 0), bulbo=(20, 0, 0))),
               (0.53, dict(raiz=(0, 240, 0), pos=(0, 60, 0))),
               (0.60, dict(raiz=(0, 359, 0), pos=(0, 0, 0), bulbo=(0, 0, 0))),
               (0.61, dict(raiz=(0, 0, 0), flutua=0.0)),
               (0.68, dict(me=(-95, 40, 20), ce=(-1, -0.5, 0), md=(95, 40, 20), cd=(1, -0.5, 0), corpo=(0, 16, 0),
                           pos=(0, -8, 0), bulbo=(0, 0, 10))),
               (0.74, dict(corpo=(0, -16, 0), bulbo=(0, 0, -10))), (0.80, dict(corpo=(0, 16, 0), bulbo=(0, 0, 10))),
               (0.86, dict(corpo=(0, -16, 0), bulbo=(0, 0, -10))),
               (0.94, carta)]
    teto = dict(me=(-10, 130, 25), ce=(-1, 0, 0), md=(10, 130, 25), cd=(1, 0, 0))
    vitoria = [(0.00, dict(teto, **joelhos, pe=(-40, 0, 10), pd=(40, 0, 0), pos=(0, 0, 0), corpo=(0, 0, 10),
                           rosto='feliz', bulbo=(0, 0, -14), raiz=(0, 0, 0), flutua=0.0)),
               (0.12, dict(corpo=(0, 0, -10), bulbo=(0, 0, 14), pos=(0, -10, 0))),
               (0.24, dict(corpo=(0, 0, 10), bulbo=(0, 0, -14), pos=(0, 0, 0))),
               (0.36, dict(corpo=(0, 0, -10), bulbo=(0, 0, 14), pos=(0, -10, 0))),
               (0.46, dict(corpo=(0, 0, 0), pos=(0, -22, 0), je=(-0.5, 0, 1), jd=(0.5, 0, 1), bulbo=(0, 0, 0))),
               (0.56, dict(pos=(0, 45, 0), pe=(-45, 25, 10), pd=(45, 25, 0), bulbo=(25, 0, 0),
                           me=(-60, 120, 20), md=(60, 120, 20))),
               (0.66, dict(pos=(0, -10, 0), pe=(-40, 0, 10), pd=(40, 0, 0), bulbo=(-10, 0, 0))),
               (0.76, dict(pos=(0, 45, 0), pe=(-45, 25, 10), pd=(45, 25, 0), bulbo=(25, 0, 0))),
               (0.86, dict(teto, pos=(0, 0, 0), pe=(-40, 0, 10), pd=(40, 0, 0), bulbo=(0, 0, 0), rosto='piscada')),
               (0.92, dict(rosto='feliz'))]
    murcha = dict(pe=(-35, 0, 10), pd=(35, 0, 0), je=(-0.5, 0, 1), jd=(0.5, 0, 1), be=(-4, -20, 0, 0),
                  bd=(4, -20, 0, 0), rosto='triste', raiz=(0, 0, 0), flutua=0.0)
    derrota = [(0.00, dict(murcha, pos=(0, -12, 0), corpo=(30, 0, 4), bulbo=(-10, 0, 0))),
               (0.50, dict(pos=(0, -40, 0), corpo=(42, 0, -4), bulbo=(-18, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    13, 'cebolinha', 'Zumba', poses_cebolinha,
    recorte=(69, 45, 640, 747), semente=(290, 250),
    pele=(212, 179, 133),
    rosto=(250, 148, 305, 202), olhos=[(255, 167, 273, 180), (282, 155, 299, 171)], boca=(271, 185, 290, 197),
    topo_cabeca=(270, 22),
    corpo=dict(borda=64, dentro=6, espessura=0.28),
    pecas=dict(
        # o rabinho branco da cebolinha, entre as pernas
        bulbo=dict(poligono=[(264, 352), (304, 352), (307, 530), (260, 530)], borda=14, dentro=1, espessura=0.25,
                   z=-6, pivo=(284, 354), verso='carta'),
    ),
    manter_brancos=[(258, 345, 310, 532)],
    remover=[((212, 179, 133), 30, 250)],   # os braços finos também saem
    bracos=dict(e=[(243, 233), (205, 281), (176, 227)], d=[(324, 205), (362, 171), (329, 138)]),
    braco=dict(l1=58, l2=55),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(252, 352), (243, 430), (250, 495)], d=[(305, 345), (342, 400), (330, 460)]),
    perna=dict(coxa=72, canela=62, tornozelo=12, pe=40, r_coxa=18, r_joelho=13, r_tornozelo=10),
    roupa=dict(calca=('#DAD6CE', 0.3), sapato='#525350'),
)


def poses_peixinho(cfg, g):
    """Peixinho-da-horta: marcha subindo os joelhos e socando o alto, roda o quadril com os braços em onda, faz o
    chá-chá-chá para a frente e para trás e para na pose da carta. Vence rodando o laço no alto, pulando num pé e
    no outro; perde emburrado, sentado de pernas cruzadas e braços cruzados, de cara virada."""
    carta = dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 0, 0),
                 corpo=(0, 0, 0), raiz=(0, 0, 0))
    pes = dict(pe=(-38, 0, 10), pd=(38, 0, 0), je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6))
    soco_e = dict(me=(-10, 130, 20), ce=(-1, 0, 0), md=(30, -30, 50), cd=(1, -0.5, 0))
    soco_d = dict(me=(-30, -30, 50), ce=(-1, -0.5, 0), md=(10, 130, 20), cd=(1, 0, 0))
    joelho_e = dict(pe=(-30, 75, 45), je=(-0.3, 0.3, 1), pd=(38, 0, 0), pos=(0, 6, 0))
    joelho_d = dict(pd=(30, 75, 45), jd=(0.3, 0.3, 1), pe=(-38, 0, 10), pos=(0, 6, 0))
    onda_cima = dict(me=(-70, 90, 30), ce=(-1, -0.3, 0), md=(70, 60, 30), cd=(1, -0.3, 0))
    onda_baixo = dict(me=(-70, 60, 30), ce=(-1, -0.3, 0), md=(70, 90, 30), cd=(1, -0.3, 0))
    esporte = [(0.00, carta),
               (0.08, dict(soco_e, **joelho_e)), (0.16, dict(soco_d, **joelho_d)),
               (0.24, dict(soco_e, **joelho_e)), (0.32, dict(soco_d, **joelho_d)),
               (0.40, dict(pes, **onda_cima, pos=(0, -10, 0), corpo=(8, 0, 0))),
               (0.46, dict(onda_baixo, corpo=(0, 0, 10))),
               (0.52, dict(onda_cima, corpo=(-8, 0, 0))),
               (0.58, dict(onda_baixo, corpo=(0, 0, -10))),
               (0.66, dict(pe=(-38, 0, 45), pd=(38, 0, 0), corpo=(0, 0, 0), pos=(0, -6, 15),
                           me=(-40, -10, 60), md=(40, -10, 60))),
               (0.72, dict(pe=(-38, 0, 10), pd=(38, 0, 20), pos=(0, -6, 5))),
               (0.78, dict(pe=(-38, 0, -20), pd=(38, 0, 0), pos=(0, -6, -10))),
               (0.84, dict(pes, pos=(0, 0, 0), me=(30, -50, 30), ce=(-1, 0, -0.5), md=(-30, -50, 30),
                           cd=(1, 0, -0.5))),
               (0.92, carta)]
    def laco(k):
        a = 2 * math.pi * k / 4
        return dict(md=(-15 + 45 * math.cos(a), 135, 20 + 45 * math.sin(a)), cd=(1, 0, 0))
    vitoria = []
    for k in range(8):
        pulo = dict(pe=(-38, 22, 10), pd=(38, 0, 0)) if k % 2 == 0 else dict(pe=(-38, 0, 10), pd=(38, 22, 0))
        d = dict(laco(k), **pulo, je=(-0.6, 0, 0.6), jd=(0.6, 0, 0.6), pos=(0, 10 if k % 2 == 0 else 0, 0),
                 me=(-30, -50, 40), ce=(-1, -0.5, 0), corpo=(0, 0, 6 if k % 2 == 0 else -6), rosto='feliz',
                 raiz=(0, 0, 0))
        vitoria.append((k / 8, d))
    vitoria += [(0.90, dict(rosto='piscada')), (0.95, dict(rosto='feliz'))]
    vitoria.sort(key=lambda k: k[0])
    emburrado = dict(pos=(0, -160, 0), pe=(30, 0, 60), pd=(-30, 0, 60), je=(-1, 0.5, 0.3), jd=(1, 0.5, 0.3),
                     me=(65, -55, 45), ce=(-1, -0.3, 0.3), md=(-65, -50, 55), cd=(1, -0.3, 0.3), rosto='triste',
                     raiz=(0, 0, 0))
    derrota = [(0.00, dict(emburrado, corpo=(6, -25, 0))), (0.50, dict(corpo=(8, -32, 3), pos=(0, -163, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    41, 'peixinho-da-horta', 'Zumba', poses_peixinho,
    recorte=(69, 45, 640, 747), semente=(270, 200),
    pele=(229, 196, 173),
    rosto=(248, 85, 302, 148), olhos=[(255, 98, 268, 114), (281, 96, 297, 114)], boca=(257, 122, 291, 146),
    topo_cabeca=(268, 45),
    corpo=dict(borda=56, dentro=6, espessura=0.3),
    remover=[((229, 196, 173), 30, 250)],
    bracos=dict(e=[(229, 162), (178, 108), (212, 68)], d=[(314, 157), (348, 205), (376, 143)]),
    braco=dict(l1=62, l2=55),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(243, 305), (200, 352), (224, 429)], d=[(305, 305), (314, 390), (329, 481)]),
    perna=dict(coxa=80, canela=86, tornozelo=12, pe=40, r_coxa=19, r_joelho=13, r_tornozelo=10),
    roupa=dict(calca=('#DAD6CE', 0.3)),
)


# --- Yoga ---

def poses_espinafre(cfg, g):
    """Espinafre: da árvore (a pose da carta) passa ao guerreiro II, desce no triângulo, volta ao guerreiro,
    fica na montanha de mãos unidas no alto e volta à árvore. Vence levitando em lótus, de mãos unidas e
    abrindo os braços; perde tentando a árvore: balança, agita os braços, põe o pé no chão e suspira."""
    arvore = dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), flutua=0.0)
    guerreiro = dict(pe=(-115, 0, 10), pd=(110, 0, 0), je=(-1, 0, 0.4), jd=(0.3, 0, 1), pos=(0, -32, 0),
                     me=(-112, 12, 0), ce=(0, -1, 0), md=(112, 12, 0), cd=(0, -1, 0), corpo=(0, 0, 0))
    triangulo = dict(pe=(-115, 0, 10), pd=(110, 0, 0), je=(0, 0, 1), jd=(0, 0, 1), pos=(0, -14, 0),
                     corpo=(0, 0, 42), me=(-15, -105, 15), ce=(-1, 0, 0), md=(15, 112, 15), cd=(1, 0, 0))
    montanha = dict(pe=(-30, 0, 10), pd=(30, 0, 0), je=(-0.2, 0, 1), jd=(0.2, 0, 1), pos=(0, 0, 0), corpo=(0, 0, 0),
                    me=(30, 125, 20), ce=(-1, 0, 0), md=(-30, 125, 20), cd=(1, 0, 0))
    esporte = [(0.00, arvore), (0.12, dict(raiz=(0, 0, 2), pos=(0, 4, 0))), (0.20, dict(raiz=(0, 0, 0), pos=(0, 0, 0))),
               (0.32, guerreiro), (0.42, dict(guerreiro, pos=(0, -36, 0))),
               (0.54, triangulo), (0.64, dict(triangulo, corpo=(0, 0, 46))),
               (0.74, guerreiro), (0.84, montanha), (0.92, arvore)]
    def lotus(y):
        return dict(flutua=1.0, pos=(0, y, 0), pe=(32, 140, 55), pd=(-32, 140, 55), je=(-1, 0.4, 0.4),
                    jd=(1, 0.4, 0.4), corpo=(0, 0, 0), raiz=(0, 0, 0))
    namaste = dict(me=(32, -15, 50), ce=(-1, -0.5, 0), md=(-32, -15, 50), cd=(1, -0.5, 0))
    abertos = dict(me=(-80, 95, 20), ce=(-1, -0.3, 0), md=(80, 95, 20), cd=(1, -0.3, 0))
    vitoria = [(0.00, dict(lotus(-120), **namaste, rosto='neutro')),
               (0.25, dict(pos=(0, -85, 0), rosto='feliz')),
               (0.50, dict(abertos, pos=(0, -60, 0))),
               (0.75, dict(namaste, pos=(0, -85, 0))),
               (0.86, dict(rosto='piscada')), (0.92, dict(rosto='feliz')), (0.98, dict(rosto='neutro'))]
    derrota = [(0.00, dict(arvore, rosto='neutro')),
               (0.14, dict(raiz=(0, 0, 9), me=(-95, 40, 10), ce=(0, -1, 0), md=(95, -15, 10), cd=(0, -1, 0))),
               (0.26, dict(raiz=(0, 0, -11), me=(-95, -15, 10), md=(95, 40, 10), rosto='triste')),
               (0.38, dict(raiz=(0, 0, 0), pos=(18, 14, 0), pd=(70, 0, 0), jd=(0.6, 0, 0.6), pe=(-20, 0, 10),
                           je=(-0.6, 0, 0.6))),
               (0.48, dict(pos=(10, -6, 0), be=(-6, -10, 0, 0), bd=(6, -10, 0, 0), corpo=(12, 0, 0))),
               (0.62, dict(corpo=(22, 0, 0), pos=(10, -12, 0))),
               (0.76, dict(corpo=(10, 0, 0), pos=(10, -4, 0))),
               (0.90, dict(arvore, rosto='neutro'))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    17, 'espinafre', 'Yoga', poses_espinafre,
    recorte=(69, 45, 640, 747), semente=(300, 300),
    pele=(209, 184, 140),
    rosto=(276, 120, 326, 175), olhos=[(279, 128, 298, 144), (301, 128, 321, 144)], boca=(288, 157, 308, 169),
    topo_cabeca=(300, 15),
    corpo=dict(borda=64, dentro=6, espessura=0.26),
    remover=[((28, 127, 163), 50, 150), ((209, 184, 140), 30, 100), ((165, 140, 114), 30, 100),
             ((112, 157, 177), 30, 150)],
    bracos=dict(e=[(267, 129), (229, 114), (286, 71)], d=[(329, 143), (362, 95), (303, 71)]),
    braco=dict(l1=62, l2=58),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(276, 305), (279, 390), (284, 486)], d=[(314, 305), (371, 333), (319, 414)]),
    perna=dict(coxa=80, canela=88, tornozelo=12, pe=38, r_coxa=17, r_joelho=12, r_tornozelo=10),
    roupa=dict(manga=('#1F86BE', 0.85), calca=('#2C8FC9', 0.7), sapato='#178AC3'),
)


def poses_pequi(cfg, g):
    """Pequi: da árvore (a pose da carta) vai à montanha de braços no alto, inclina em meia-lua para os dois lados,
    senta na cadeira e volta à árvore. Vence subindo numa parada de cabeça e abrindo as pernas; perde sentado,
    tentando alcançar os pés sem conseguir."""
    arvore = dict(pe=g['pe'], je=g['je'], pd=g['pd'], jd=g['jd'], be=g['be'], bd=g['bd'], pos=(0, 0, 0),
                  corpo=(0, 0, 0), raiz=(0, 0, 0), flutua=0.0)
    pes = dict(pe=(-30, 0, 10), pd=(30, 0, 0), je=(-0.2, 0, 1), jd=(0.2, 0, 1))
    alto = dict(me=(20, 125, 10), ce=(-1, 0, 0), md=(-20, 125, 10), cd=(1, 0, 0))
    esporte = [(0.00, arvore), (0.12, dict(raiz=(0, 0, -2), pos=(0, 4, 0))),
               (0.22, dict(pes, **alto, raiz=(0, 0, 0), pos=(0, 0, 0))),
               (0.34, dict(corpo=(0, 0, 24))), (0.44, dict(corpo=(0, 0, 0))), (0.54, dict(corpo=(0, 0, -24))),
               (0.62, dict(corpo=(0, 0, 0))),
               (0.72, dict(pos=(0, -48, 0), je=(-0.3, 0, 1), jd=(0.3, 0, 1), corpo=(18, 0, 0),
                           me=(10, 115, 50), md=(-10, 115, 50))),
               (0.82, dict(pos=(0, -52, 0))),
               (0.92, arvore)]
    namaste = dict(me=(35, -30, 50), ce=(-1, -0.5, 0), md=(-35, -30, 50), cd=(1, -0.5, 0))
    cabeca = dict(me=(15, 22, 50), ce=(-1, 0, 0), md=(-15, 22, 50), cd=(1, 0, 0))
    vitoria = [(0.00, dict(pes, **namaste, rosto='feliz', raiz=(0, 0, 0), pos=(0, 0, 0), corpo=(0, 0, 0), flutua=0.0)),
               (0.14, dict(cabeca, pos=(0, -30, 0), corpo=(20, 0, 0))),
               (0.17, dict(flutua=1.0, pe=(-25, 0, 0), pd=(25, 0, 0), je=(-0.2, 0, 1), jd=(0.2, 0, 1))),
               (0.32, dict(raiz=(0, 0, 180), pos=(0, -7, 0), corpo=(0, 0, 0))),
               (0.44, dict(pe=(-110, 50, 0), pd=(110, 50, 0))),
               (0.56, dict(pe=(-25, 0, 0), pd=(25, 0, 0))),
               (0.66, dict(pe=(-25, 0, 0))),
               (0.80, dict(raiz=(0, 0, 0), pos=(0, 0, 0), corpo=(20, 0, 0))),
               (0.82, dict(flutua=0.0, pe=(-30, 0, 10), pd=(30, 0, 0))),
               (0.90, dict(namaste, corpo=(0, 0, 0), rosto='piscada')), (0.95, dict(rosto='feliz'))]
    sentado = dict(pos=(0, -142, 0), pe=(-30, 0, 130), pd=(30, 0, 130), je=(-0.2, 1, 0.3), jd=(0.2, 1, 0.3),
                   corpo=(15, 0, 0), me=(15, -70, 85), ce=(-1, -0.3, 0), md=(-15, -70, 85), cd=(1, -0.3, 0),
                   rosto='triste', raiz=(0, 0, 0), flutua=0.0)
    derrota = [(0.00, sentado), (0.30, dict(corpo=(30, 0, 0), me=(15, -85, 110), md=(-15, -85, 110))),
               (0.45, dict(corpo=(32, 0, 0))),
               (0.65, dict(corpo=(8, 0, 0), be=(-8, -10, 0, 0), bd=(8, -10, 0, 0))),
               (0.85, dict(corpo=(12, 0, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    63, 'pequi', 'Yoga', poses_pequi,
    recorte=(69, 45, 640, 747), semente=(300, 230),
    pele=(146, 117, 84), cor_rosto=(206, 186, 116),
    rosto=(262, 152, 322, 192), olhos=[(270, 168, 290, 183), (294, 158, 311, 176)], boca=None,
    topo_cabeca=(290, 152),
    corpo=dict(borda=64, dentro=6, espessura=0.3),
    remover=[((217, 167, 179), 40, 200), ((100, 80, 118), 40, 200), ((13, 151, 210), 50, 100)],
    bracos=dict(e=[(236, 171), (233, 110), (276, 76)], d=[(329, 176), (329, 110), (290, 76)]),
    braco=dict(l1=64, l2=58),
    mao=dict(tipo='punho', comprimento=24, largura=1.2),
    pernas=dict(e=[(248, 305), (224, 343), (269, 405)], d=[(300, 305), (303, 381), (303, 467)]),
    perna=dict(coxa=72, canela=84, tornozelo=12, pe=40, r_coxa=17, r_joelho=12, r_tornozelo=10),
    roupa=dict(manga=('#D9A7B3', 0.85), calca=('#6E5A86', 0.97), sapato='#0D97D2'),
)


# --- Musculação ---

def poses_tomate(cfg, g):
    """Tomate: desenvolve a barra três vezes na frente da testa (a pose da carta), desce até o chão, arranca de
    volta ao peito e segura lá no alto tremendo. Vence pulando de barra erguida, virando de um lado para o outro;
    perde debruçado sobre a barra no chão, ofegante."""
    baixo = dict(me=(-40, 85, 45), ce=(-1, -0.5, 0), md=(40, 85, 45), cd=(1, -0.5, 0))
    alto = dict(me=(-40, 122, 85), ce=(-1, -0.5, 0), md=(40, 122, 85), cd=(1, -0.5, 0))
    peito = dict(me=(-40, 10, 85), ce=(-1, -1, 0), md=(40, 10, 85), cd=(1, -1, 0))
    chao_ = dict(me=(-40, -75, 95), ce=(-1, -0.5, 0), md=(40, -75, 95), cd=(1, -0.5, 0))
    esporte = [(0.00, dict(baixo, pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0))),
               (0.10, dict(alto, pos=(0, 6, 0))), (0.20, dict(baixo, pos=(0, 0, 0))),
               (0.30, dict(alto, pos=(0, 6, 0))), (0.40, dict(baixo, pos=(0, 0, 0))),
               (0.50, dict(peito)),
               (0.60, dict(chao_, corpo=(22, 0, 0))),
               (0.68, dict(chao_, corpo=(18, 0, 0), raiz=(0, 0, 2))),
               (0.76, dict(peito, corpo=(0, 0, 0), pos=(0, 18, 0), raiz=(0, 0, 0))),
               (0.84, dict(alto, pos=(0, 0, 0), raiz=(0, 0, 3))),
               (0.88, dict(raiz=(0, 0, -3))), (0.92, dict(raiz=(0, 0, 3))),
               (0.999, dict(baixo, raiz=(0, 0, 0)))]
    vitoria = [(0.00, dict(alto, pos=(0, 0, 0), raiz=(0, 0, 0), corpo=(0, 0, 0), rosto='feliz')),
               (0.12, dict(pos=(0, 40, 0), raiz=(0, -25, 0))), (0.25, dict(pos=(0, 0, 0))),
               (0.37, dict(pos=(0, 40, 0), raiz=(0, 25, 0))), (0.50, dict(pos=(0, 0, 0))),
               (0.62, dict(pos=(0, 40, 0), raiz=(0, -25, 0))), (0.75, dict(pos=(0, 0, 0))),
               (0.87, dict(pos=(0, 40, 0), raiz=(0, 0, 0), rosto='piscada')), (0.94, dict(pos=(0, 0, 0), rosto='feliz'))]
    derrota = [(0.00, dict(chao_, corpo=(26, 0, 0), pos=(0, 0, 0), raiz=(0, 0, 0), rosto='triste')),
               (0.25, dict(corpo=(20, 0, 0), pos=(0, 4, 0))), (0.50, dict(corpo=(26, 0, 0), pos=(0, 0, 0))),
               (0.75, dict(corpo=(20, 0, 0), pos=(0, 4, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    21, 'tomate', 'Musculação', poses_tomate,
    recorte=(69, 45, 640, 747), semente=(240, 400),
    pele=(229, 196, 172), cor_rosto=(221, 23, 56), cor_boca=(221, 23, 56),
    rosto=(160, 280, 300, 395), olhos=[(180, 305, 215, 333), (243, 303, 278, 333)], boca=(190, 358, 264, 385),
    topo_cabeca=(240, 130),
    corpo=dict(borda=60, dentro=6, espessura=0.32),
    fora=[(10, 190, 110, 300), (450, 230, 545, 310), (100, 212, 152, 252)],   # as anilhas e a mão da carta
    remover=[((96, 88, 80), 40, 100), ((111, 111, 111), 30, 100), ((117, 54, 62), 30, 60)],
    remendos=[[(140, 235), (345, 235), (345, 275), (140, 275)]],
    bracos=dict(e=[(150, 330), (85, 345), (122, 240)], d=[(330, 330), (410, 335), (438, 252)]),
    braco=dict(l1=75, l2=80, r_ombro=20, r_biceps=27, r_cotovelo=17, r_punho=12),
    mao=dict(tipo='punho', comprimento=26, largura=1.3),
    pernas=dict(e=[(220, 448)], d=[(258, 448)]), pelve=(238, 448), sem_pernas=True, chao=0,
    objetos=[dict(tipo='barra', comprimento=400, raio_barra=4, anilhas=[(168, 44, 14), (184, 34, 12)])],
)


def poses_ora_pro_nobis(cfg, g):
    """Ora-pro-nóbis: desenvolvimento alternado com os halteres (a pose da carta), elevação lateral e rosca dos
    dois braços. Vence girando como flor, de halteres no alto; perde murcha, os halteres arrastando no chão."""
    def press(lado_alto):
        e_alto = lado_alto == 'e'
        return dict(me=(-10, 125, 10) if e_alto else (-30, 40, 30), ce=(-1, 0, 0) if e_alto else (-1, -1, 0),
                    md=(10, 125, 10) if not e_alto else (30, 40, 30), cd=(1, 0, 0) if not e_alto else (1, -1, 0))
    lateral_baixo = dict(me=(-35, -55, 30), ce=(-1, 0, 0), md=(35, -55, 30), cd=(1, 0, 0))
    lateral_alto = dict(me=(-125, 10, 10), ce=(0, -1, 0), md=(125, 10, 10), cd=(0, -1, 0))
    rosca = dict(me=(-15, 20, 65), ce=(-0.3, -1, 0), md=(15, 20, 65), cd=(0.3, -1, 0))
    esporte = [(0.00, dict(be=g['be'], bd=g['bd'], pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0))),
               (0.10, press('e')), (0.20, press('d')), (0.30, press('e')), (0.40, press('d')),
               (0.50, lateral_baixo), (0.60, lateral_alto), (0.70, lateral_baixo),
               (0.78, rosca), (0.86, lateral_baixo), (0.94, rosca),
               (0.999, dict(be=g['be'], bd=g['bd']))]
    alto = dict(me=(-20, 125, 10), ce=(-1, 0, 0), md=(20, 125, 10), cd=(1, 0, 0))
    vitoria = [(0.00, dict(alto, raiz=(0, 0, 0), pos=(0, 0, 0), corpo=(0, 0, 0), rosto='feliz')),
               (0.20, dict(pos=(0, 30, 0), raiz=(0, 120, 0))), (0.40, dict(pos=(0, 30, 0), raiz=(0, 240, 0))),
               (0.60, dict(pos=(0, 0, 0), raiz=(0, 359, 0))), (0.61, dict(raiz=(0, 0, 0))),
               (0.75, dict(lateral_alto)), (0.88, dict(alto, rosto='piscada')), (0.94, dict(rosto='feliz'))]
    arrasta = dict(me=(-60, -60, 50), ce=(-1, 0, 0), md=(60, -85, 50), cd=(1, 0, 0), rosto='triste', raiz=(0, 0, 0))
    derrota = [(0.00, dict(arrasta, corpo=(18, 0, 6), pos=(0, 0, 0))),
               (0.50, dict(corpo=(24, 0, -6), pos=(0, -4, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    47, 'ora-pro-nobis', 'Musculação', poses_ora_pro_nobis,
    recorte=(69, 45, 640, 747), semente=(320, 290),
    pele=(229, 197, 172), cor_rosto=(250, 250, 250),
    # a flor é branca de contorno fino: o branco dela entra à força
    incluir=[[(314, 108), (332, 190), (362, 205), (470, 178), (452, 222), (392, 258), (448, 318), (400, 330),
              (352, 322), (345, 420), (318, 332), (268, 336), (205, 318), (248, 292), (238, 270), (188, 212),
              (262, 240), (244, 158), (300, 210)]],
    rosto=(262, 200, 365, 330), olhos=[(272, 228, 305, 250), (323, 207, 359, 231)], boca=None,
    topo_cabeca=(314, 112),
    corpo=dict(borda=72, dentro=6, espessura=0.24),
    fora=[(25, 225, 150, 320), (398, 180, 525, 272)],   # os halteres da carta
    remover=[((111, 111, 111), 30, 100), ((80, 80, 80), 30, 100)],
    bracos=dict(e=[(240, 318), (200, 320), (160, 262)], d=[(381, 286), (467, 305), (433, 224)]),
    braco=dict(l1=70, l2=70, r_ombro=18, r_biceps=24, r_cotovelo=15, r_punho=11),
    mao=dict(tipo='punho', comprimento=24, largura=1.3),
    pernas=dict(e=[(300, 419)], d=[(328, 419)]), pelve=(314, 419), sem_pernas=True, chao=0,
    objetos=[dict(tipo='halteres', comprimento=110, raio_barra=4, anilhas=[(42, 34, 12), (56, 26, 10)])],
)


# --- Funcional ---

def poses_pepino(cfg, g):
    """Pepino, de prancha (deitado, a cabeça à direita): duas flexões, escalador trazendo os joelhos e toques no
    ombro. Vence num burpee: pula da prancha, fica de pé e comemora pulando de braços para cima e socando o ar;
    perde tentando mais uma flexão, os braços tremem e ele desaba de cara no chão, tonto."""
    pes = dict(pe=(-78, 0, -22), pd=(-78, 0, 22), je=(0, -0.3, -1), jd=(0, -0.3, 1))
    maos = dict(me=(8, -96, -24), ce=(-1, 0, -0.3), md=(8, -96, 24), cd=(-1, 0, 0.3))
    baixo = dict(me=(8, -62, -30), ce=(-0.6, 0.2, -1), md=(8, -62, 30), cd=(-0.6, 0.2, 1), pos=(0, -34, 0))
    prancha = dict(pes, **maos, pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0))
    esporte = [(0.00, prancha), (0.10, baixo), (0.20, dict(maos, pos=(0, 0, 0))), (0.30, baixo),
               (0.40, dict(maos, pos=(0, 0, 0))),
               (0.48, dict(pe=(40, 28, -22), je=(0.6, -1, 0))), (0.56, dict(pe=(-78, 0, -22), je=(0, -0.3, -1),
                                                                         pd=(40, 28, 22), jd=(0.6, -1, 0))),
               (0.64, dict(pd=(-78, 0, 22), jd=(0, -0.3, 1), pe=(40, 28, -22), je=(0.6, -1, 0))),
               (0.72, dict(pes)),
               (0.80, dict(md=(-5, -30, -20), cd=(-1, 0, 1), raiz=(-5, 0, 0))), (0.86, dict(maos, raiz=(0, 0, 0))),
               (0.92, dict(me=(-5, -30, 20), ce=(-1, 0, -1), raiz=(5, 0, 0))), (0.999, prancha)]

    # de pé: o corpo gira até a cabeça apontar para cima; mãos e cotovelos são dados no mundo e passados para o corpo
    A = 77
    def no_corpo(angulo, **vetores):
        R = rot(rz=-angulo)
        return {k: tuple(R @ np.array(v, float)) for k, v in vetores.items()}
    de_pe = dict(raiz=(0, 0, A), pos=(120, 26, 0), pe=(106, 0, -16), pd=(134, 0, 16), je=(1, 0.2, -0.4),
                 jd=(1, 0.2, 0.4))
    cima = no_corpo(A, me=(10, 96, 16), ce=(-1, 0, 0.3), md=(48, 84, 34), cd=(1, 0, 0.6))
    peito = no_corpo(A, me=(34, 10, -34), ce=(0, -1, -0.6), md=(38, 14, 32), cd=(0, -1, 0.6))
    soco_d = no_corpo(A, md=(30, 96, 26), cd=(1, 0, 0.6))
    soco_e = no_corpo(A, me=(24, 96, -28), ce=(1, 0, -0.6))
    no_ar = lambda h: dict(pos=(120, 26 + h, 0), pe=(110, h - 14, -16), pd=(130, h - 14, 16))
    vitoria = [(0.00, dict(prancha, rosto='feliz')),
               (0.10, dict(raiz=(0, 0, 38), pos=(64, -6, 0), pe=(30, 0, -18), pd=(52, 0, 18), je=(1, 0.6, -0.2),
                           jd=(1, 0.6, 0.2), **no_corpo(38, me=(30, -50, -30), ce=(-1, 0, -0.4),
                                                        md=(34, -50, 30), cd=(-1, 0, 0.4)))),
               (0.20, dict(de_pe, **peito)), (0.28, dict(no_ar(58), **cima)), (0.38, dict(de_pe, **peito)),
               (0.46, dict(no_ar(58), **cima)), (0.56, dict(de_pe, **peito)),
               (0.62, dict(soco_d)), (0.68, dict(peito)), (0.74, dict(soco_e, rosto='piscada')),
               (0.80, dict(peito, rosto='feliz')),
               (0.90, dict(raiz=(0, 0, 38), pos=(64, -6, 0), pe=(30, 0, -18), pd=(52, 0, 18), je=(1, 0.6, -0.2),
                           jd=(1, 0.6, 0.2), **no_corpo(38, me=(30, -50, -30), ce=(-1, 0, -0.4),
                                                        md=(34, -50, 30), cd=(-1, 0, 0.4))))]

    # derrota: deitado de cara no chão, tonto; tenta mais uma flexão, os braços tremem e ele desaba de novo
    no_chao = dict(pes, pos=(0, -46, 0), raiz=(0, 0, -7), je=(0, -1, -0.3), jd=(0, -1, 0.3),
                   me=(70, -40, -44), ce=(0, 1, -1), md=(78, -36, 44), cd=(0, 1, 1), rosto='triste', tonto=1.0)
    empurra = dict(me=(8, -80, -26), ce=(-1, 0, -0.4), md=(8, -80, 26), cd=(-1, 0, 0.4), raiz=(0, 0, -2))
    derrota = [(0.00, no_chao), (0.16, dict(pos=(0, -42, 0))), (0.30, dict(pos=(0, -46, 0))),
               (0.42, dict(empurra, pos=(0, -24, 0))), (0.47, dict(pos=(0, -19, 0), raiz=(0, 0, -1))),
               (0.51, dict(pos=(0, -25, 0), raiz=(0, 0, -3))), (0.55, dict(pos=(0, -18, 0), raiz=(0, 0, -1))),
               (0.62, dict(no_chao, pos=(0, -50, 0))), (0.67, dict(pos=(0, -42, 0))), (0.72, dict(pos=(0, -46, 0))),
               (0.86, dict(pos=(0, -43, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    27, 'pepino', 'Funcional', poses_pepino,
    recorte=(69, 45, 640, 747), semente=(300, 300),
    pele=(229, 195, 169),
    rosto=(440, 212, 492, 268), olhos=[(446, 218, 474, 240)], boca=(454, 244, 478, 264),
    topo_cabeca=(424, 200),   # (as estrelinhas de tonto giram em cima da cabeça, não na ponta)
    corpo=dict(borda=56, dentro=6, espessura=0.3),
    remover=[((221, 108, 42), 40, 200), ((118, 88, 70), 40, 100), ((164, 152, 101), 25, 100)],
    bracos=dict(e=[(396, 284), (398, 334), (408, 388)], d=[(406, 290), (402, 336), (412, 390)]),
    braco=dict(l1=50, l2=52),
    mao=dict(tipo='punho', comprimento=22, largura=1.2),
    pernas=dict(e=[(160, 312), (124, 330), (92, 346)], d=[(160, 318), (124, 334), (92, 350)]), chao=-84,
    perna=dict(coxa=54, canela=52, tornozelo=11, pe=34, r_coxa=15, r_joelho=11, r_tornozelo=9),
    roupa=dict(manga=('#DD6C2A', 0.45), calca=('#A49865', 0.3), sapato='#76584A'),
    raio_sombra=230,
)


def poses_caruru(cfg, g):
    """Caruru, de prancha nos antebraços (a cabeça à esquerda): polichinelo de pernas, sobe para as mãos e volta
    aos antebraços, e empina o quadril; o galho balança. Vence pulando da prancha para ficar de pé, inclinado para
    trás de braços para o alto, e mostra os bíceps; perde desabando de barriga no chão e batendo o punho."""
    pes = dict(pe=(95, 0, -18), pd=(95, 0, 18), je=(0, -0.3, -1), jd=(0, -0.3, 1))
    antebraco = dict(me=(-55, -88, -26), ce=(1, -1, -0.3), md=(-55, -88, 26), cd=(1, -1, 0.3))
    maos = dict(me=(0, -88, -26), ce=(1, 0, -0.3), md=(0, -88, 26), cd=(1, 0, 0.3))
    prancha = dict(pes, **antebraco, pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0), ramo=(0, 0, 0))
    abertos = dict(pe=(95, 0, -62), pd=(95, 0, 62), pos=(0, 4, 0), ramo=(0, 0, 6))
    esporte = [(0.00, prancha), (0.08, abertos), (0.16, dict(pes, pos=(0, 0, 0), ramo=(0, 0, -6))), (0.24, abertos),
               (0.32, dict(pes, pos=(0, 0, 0), ramo=(0, 0, 0))),
               (0.42, dict(maos, pos=(0, 22, 0), ramo=(0, 0, -5))), (0.52, dict(maos, pos=(0, 22, 0))),
               (0.62, dict(antebraco, pos=(0, 0, 0), ramo=(0, 0, 5))),
               (0.74, dict(pos=(0, 40, 0), corpo=(0, 0, 0), raiz=(0, 0, -10), ramo=(0, 0, -8))),
               (0.86, dict(pos=(0, 0, 0), raiz=(0, 0, 0), ramo=(0, 0, 0))), (0.999, prancha)]

    # de pé (virado para a esquerda, inclinado para trás): o corpo gira até os ombros ficarem acima do quadril;
    # mãos e cotovelos são dados no mundo e passados para o corpo
    def no_corpo(angulo, **vetores):
        R = rot(rz=-angulo)
        return {k: tuple(R @ np.array(v, float)) for k, v in vetores.items()}
    A = -80
    de_pe = dict(raiz=(0, 0, A), pos=(-100, 16, 0), pe=(-114, 0, -16), pd=(-90, 0, 16), je=(-1, 0.2, -0.4),
                 jd=(-1, 0.2, 0.4))
    v_alto = no_corpo(A, me=(-58, 104, -30), ce=(-1, 0, -0.5), md=(46, 110, 30), cd=(1, 0, 0.5))
    biceps = no_corpo(A, me=(-30, 52, -34), ce=(-0.4, -1, -0.6), md=(-44, 48, 30), cd=(-0.4, -1, 0.6))
    agacha = dict(raiz=(0, 0, -40), pos=(-60, -8, 0), pe=(-20, 0, -18), pd=(0, 0, 18), je=(-1, 0.6, -0.2),
                  jd=(-1, 0.6, 0.2), **no_corpo(-40, me=(-30, -70, -30), ce=(1, 0, -0.4), md=(-24, -70, 30),
                                                cd=(1, 0, 0.4)))
    vitoria = [(0.00, dict(prancha, rosto='feliz')), (0.08, dict(maos, pos=(0, 22, 0))), (0.17, agacha),
               (0.27, dict(de_pe, **v_alto, ramo=(0, 0, 10))),
               (0.36, dict(raiz=(0, 0, -70), pos=(-100, 22, 0), ramo=(0, 0, -10))),
               (0.45, dict(raiz=(0, 0, A), pos=(-100, 16, 0), ramo=(0, 0, 10))),
               (0.54, dict(biceps, ramo=(0, 0, 0))), (0.60, dict(pos=(-100, 10, 0), ramo=(0, 0, -6))),
               (0.66, dict(pos=(-100, 16, 0), ramo=(0, 0, 4), rosto='piscada')),
               (0.72, dict(pos=(-100, 10, 0), ramo=(0, 0, -6), rosto='feliz')),
               (0.80, dict(v_alto, pos=(-100, 16, 0), ramo=(0, 0, 8))), (0.90, agacha)]

    # derrota: de barriga no chão, a cabeça baixa e o galho caído; bate o punho no chão duas vezes e suspira
    deitado = dict(pes, pos=(0, -50, 0), raiz=(0, 0, 7), je=(0, -1, -0.3), jd=(0, -1, 0.3), ramo=(0, 0, 22),
                   me=(-70, -44, -34), ce=(1, 1, -0.6), md=(-64, -40, 34), cd=(1, 1, 0.6), rosto='triste')
    punho_alto = dict(md=(-34, 44, 40), cd=(1, -0.6, 0.6))
    punho_chao = dict(md=(-66, -46, 36), cd=(1, 1, 0.6))
    derrota = [(0.00, dict(prancha, rosto='triste')), (0.06, dict(prancha, pos=(0, 6, 0), corpo=(0, 0, 2))),
               (0.10, dict(pos=(0, -2, 0), corpo=(0, 0, -2))), (0.14, dict(pos=(0, 4, 0), corpo=(0, 0, 0))),
               (0.22, deitado), (0.27, dict(pos=(0, -44, 0))), (0.31, dict(pos=(0, -50, 0))),
               (0.40, dict(punho_alto)), (0.45, dict(punho_chao)), (0.52, dict(punho_alto)), (0.57, dict(punho_chao)),
               (0.68, dict(pos=(0, -45, 0), raiz=(0, 0, 4))), (0.80, dict(pos=(0, -50, 0), raiz=(0, 0, 7))),
               (0.92, dict(pos=(0, -48, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    33, 'caruru', 'Funcional', poses_caruru,
    recorte=(69, 45, 640, 747), semente=(150, 290),
    pele=(229, 196, 170),
    rosto=(68, 204, 134, 270), olhos=[], boca=(72, 240, 92, 258),
    topo_cabeca=(60, 150),
    corpo=dict(borda=64, dentro=6, espessura=0.28),
    pecas=dict(
        # o galho de caruru com as folhas
        ramo=dict(poligono=[(188, 85), (425, 85), (425, 452), (188, 452)], cor=(90, 122, 85), tolerancia=45,
                  borda=40, dentro=3, espessura=0.06, z=22, pivo=(300, 300), verso='carta'),
    ),
    fora=[(468, 316, 532, 408)],   # o tênis
    atras=[[(90, 248), (400, 248), (400, 336), (90, 336)]],   # o corpo segue atrás do galho
    bracos=dict(e=[(120, 320), (122, 402), (80, 410)], d=[(130, 328), (128, 405), (86, 414)]),
    braco=dict(l1=80, l2=48),
    mao=dict(tipo='punho', comprimento=22, largura=1.2),
    pernas=dict(e=[(390, 300), (438, 306), (495, 320)], d=[(390, 310), (438, 316), (495, 330)]), chao=-112,
    perna=dict(coxa=62, canela=62, tornozelo=11, pe=36, r_coxa=16, r_joelho=12, r_tornozelo=10),
    roupa=dict(manga=('#E2945F', 0.45), calca=('#99595A', 0.4), sapato='#6C6C6C'),
    raio_sombra=230,
)


# --- Pilates ---

def poses_chuchu(cfg, g):
    """Chuchu, deitado com as pernas na bola (a pose da carta): ponte subindo o quadril, puxa a bola com os
    calcanhares e estica de novo. Vence erguendo a bola presa entre os tornozelos, de braços para o alto; perde
    com as pernas largadas no chão e a bola rolando para longe."""
    pes = dict(pe=(186, 246, -15), pd=(186, 246, 15), je=(0.3, 1, -0.2), jd=(0.3, 1, 0.2))
    bracos = dict(me=(95, -14, -22), ce=(0, -1, -0.3), md=(95, -14, 22), cd=(0, -1, 0.3))
    inicio = dict(pes, **bracos, bolao=(124, 0, 0), bolao_giro=0.0, pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0))
    ponte = dict(pos=(0, 35, 0), raiz=(0, 0, -6), me=(70, -72, -22), md=(70, -72, 22))
    puxa = dict(bolao=(76, 0, 0), bolao_giro=30.0, pe=(122, 176, -15), pd=(122, 176, 15))
    estica = dict(bolao=(124, 0, 0), bolao_giro=0.0, pe=(186, 246, -15), pd=(186, 246, 15))
    esporte = [(0.00, inicio), (0.15, ponte), (0.30, dict(bracos, pos=(0, 0, 0), raiz=(0, 0, 0))),
               (0.45, puxa), (0.60, estica), (0.75, dict(ponte, **puxa)),
               (0.90, dict(estica, **bracos, pos=(0, 0, 0), raiz=(0, 0, 0)))]
    def ergue(x, y):   # a bola presa entre os tornozelos, com o centro em (x, y)
        h = y - cfg['chao'] - 95
        py = y - (cfg['chao'] + cfg['perna']['tornozelo'])
        return dict(pe=(x, py, -88), pd=(x, py, 88), je=(0.3, 1, -0.4), jd=(0.3, 1, 0.4), bolao=(x, h, 0))
    v = dict(me=(80, 60, -45), ce=(0, -1, -0.3), md=(80, 60, 45), cd=(0, -1, 0.3))
    vitoria = [(0.00, dict(ergue(70, 195), **v, rosto='feliz', pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0),
                           bolao_giro=0.0)),
               (0.25, dict(ergue(150, 70), me=(95, -14, -22), md=(95, -14, 22))), (0.50, dict(ergue(70, 195), **v)),
               (0.75, dict(ergue(150, 70), me=(95, -14, -22), md=(95, -14, 22))),
               (0.88, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    largado = dict(pe=(200, 0, -22), pd=(200, 0, 22), je=(0, 1, -0.2), jd=(0, 1, 0.2), me=(-30, -60, -60),
                   ce=(0, -1, -1), md=(-30, -60, 60), cd=(0, -1, 1), rosto='triste', raiz=(0, 0, 0), corpo=(0, 0, 6))
    derrota = [(0.00, dict(largado, bolao=(300, 0, 40), bolao_giro=-8.0, pos=(0, 0, 0))),
               (0.50, dict(bolao=(306, 0, 40), bolao_giro=8.0, pos=(0, -3, 0), corpo=(0, 0, 8)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    31, 'chuchu', 'Pilates', poses_chuchu,
    recorte=(69, 45, 640, 747), semente=(150, 350),
    pele=(227, 197, 172),
    rosto=(105, 205, 170, 268), olhos=[(112, 219, 139, 236), (144, 224, 161, 240)], boca=(128, 248, 159, 262),
    topo_cabeca=(60, 180),
    corpo=dict(borda=60, dentro=6, espessura=0.3),
    fora=[[(395, 262), (470, 262), (519, 310), (519, 430), (470, 476), (395, 476), (329, 430), (329, 310)]],
    remover=[((165, 130, 200), 35, 150), ((227, 197, 172), 30, 150)],
    bracos=dict(e=[(226, 254), (276, 262), (322, 268)], d=[(232, 260), (280, 268), (326, 274)]),
    braco=dict(l1=55, l2=50),
    mao=dict(tipo='punho', comprimento=22, largura=1.2),
    pernas=dict(e=[(292, 340), (398, 273), (478, 211)], d=[(298, 346), (402, 279), (484, 217)]), chao=-129,
    perna=dict(coxa=110, canela=100, tornozelo=12, pe=38, r_coxa=18, r_joelho=13, r_tornozelo=10),
    roupa=dict(calca=('#A582C8', 0.9), sapato='#F2F2F2'),
    cor_bolao='#00A0E3', raio_sombra=220,
    objetos=[dict(tipo='bolao', raio=95)],
)


def poses_azedinha(cfg, g):
    """Azedinha, com as pernas na bola (a pose da carta): rola para trás de braços no alto e sobe esticando-se
    até os pés, puxando a bola. Vence num V equilibrado de braços abertos, balançando; perde deitada de costas,
    as pernas caídas no chão e a bola de lado."""
    pes = dict(pe=(-186, 228, -15), pd=(-186, 228, 15), je=(-0.3, 1, -0.2), jd=(-0.3, 1, 0.2))
    bracos = dict(me=(-100, 9, -22), ce=(0, -1, -0.3), md=(-100, 9, 22), cd=(0, -1, 0.3))
    inicio = dict(pes, **bracos, bolao=(-157, 0, 0), bolao_giro=0.0, pos=(0, 0, 0), corpo=(0, 0, 0), raiz=(0, 0, 0))
    deita = dict(corpo=(0, 0, -35), me=(0, 115, -22), ce=(-1, 0, 0), md=(0, 115, 22), cd=(-1, 0, 0))
    sobe = dict(corpo=(0, 0, 12), me=(-112, -12, -22), ce=(0, -1, -0.3), md=(-112, -12, 22), cd=(0, -1, 0.3),
                bolao=(-132, 0, 0), bolao_giro=-15.0, pe=(-162, 200, -15), pd=(-162, 200, 15))
    volta = dict(bolao=(-157, 0, 0), bolao_giro=0.0, pe=(-186, 228, -15), pd=(-186, 228, 15))
    esporte = [(0.00, inicio), (0.16, dict(deita, **volta)), (0.34, sobe), (0.48, dict(sobe, corpo=(0, 0, 16))),
               (0.64, dict(deita, **volta)), (0.82, sobe), (0.999, dict(inicio))]
    v = dict(me=(-60, 100, -45), ce=(-1, 0, -0.3), md=(-60, 100, 45), cd=(-1, 0, 0.3))
    pernas_alto = dict(pe=(-150, 290, -15), pd=(-150, 290, 15), je=(-0.3, 1, -0.2), jd=(-0.3, 1, 0.2))
    vitoria = [(0.00, dict(v, **pernas_alto, corpo=(0, 0, -10), raiz=(0, 0, 0), pos=(0, 0, 0), rosto='feliz',
                           bolao=(-290, 0, 70), bolao_giro=0.0)),
               (0.25, dict(raiz=(0, 0, 7))), (0.50, dict(raiz=(0, 0, -5))), (0.75, dict(raiz=(0, 0, 7))),
               (0.88, dict(rosto='piscada')), (0.94, dict(rosto='feliz'))]
    deitada = dict(corpo=(0, 0, -58), pe=(-200, 0, -22), pd=(-200, 0, 22), je=(0, 1, -0.2), jd=(0, 1, 0.2),
                   me=(-10, 50, -90), ce=(0, -1, -1), md=(-10, 50, 90), cd=(0, -1, 1), rosto='triste',
                   raiz=(0, 0, 0), bolao=(-250, 0, -60), bolao_giro=0.0)
    derrota = [(0.00, dict(deitada, pos=(0, 0, 0))), (0.50, dict(corpo=(0, 0, -55), pos=(0, 2, 0)))]
    return dict(esporte=esporte, vitoria=vitoria, derrota=derrota)


personagem(
    61, 'azedinha', 'Pilates', poses_azedinha,
    recorte=(69, 45, 640, 747), semente=(430, 300),
    pele=(222, 190, 165),
    rosto=(375, 200, 425, 268), olhos=[(382, 210, 411, 236)], boca=(380, 243, 410, 260),
    topo_cabeca=(440, 165),
    corpo=dict(borda=72, dentro=6, espessura=0.26),
    fora=[[(90, 243), (165, 243), (214, 290), (214, 400), (165, 433), (90, 433), (24, 400), (24, 290)]],
    remover=[((164, 130, 196), 35, 150), ((168, 153, 139), 30, 100), ((222, 190, 165), 30, 150)],
    bracos=dict(e=[(284, 249), (236, 246), (186, 243)], d=[(290, 255), (240, 252), (190, 249)]),
    braco=dict(l1=55, l2=52),
    mao=dict(tipo='punho', comprimento=22, largura=1.2),
    pernas=dict(e=[(272, 326), (190, 257), (88, 188)], d=[(280, 332), (196, 262), (94, 194)]), chao=-120,
    perna=dict(coxa=105, canela=115, tornozelo=12, pe=38, r_coxa=18, r_joelho=13, r_tornozelo=10),
    roupa=dict(calca=('#A582C8', 0.9), sapato='#7354A0'),
    cor_bolao='#36A9E0', raio_sombra=220,
    objetos=[dict(tipo='bolao', raio=95)],
)


# ---------- saída ----------

def preparar(cfg):
    preparar_esqueleto(cfg)
    # orientação dos antebraços na pose da carta (o zero dos ossos das mãos)
    cfg.pop('_mao0', None)
    _, juntas, _ = montar(cfg, com_maos(cfg, pose_base(cfg)))
    cfg['_mao0'] = {l: quadro_mao(juntas['b' + l][1], juntas['b' + l][2], juntas['b' + l][3]) for l in 'ed'}
    scan = escanear(cfg)
    c = cfg['corpo']
    malhas = [molde(cfg, scan['pecas']['corpo'], c['borda'], c['dentro'], c['espessura'], c.get('z', 0.0), 'corpo', 'base')]
    for nome, p in cfg['pecas'].items():
        malhas.append(molde(cfg, scan['pecas'][nome], p['borda'], p['dentro'], p['espessura'], p['z'], nome,
                            verso=p.get('verso', 'verso')))
    texs = dict(carta=texturas_da_carta(cfg, scan), membros=textura_dos_membros(cfg),
                obj={t: textura_objeto(t, cfg.get('cor_bolao')) for t in
                     ('futebol', 'basquete', 'volei', 'handebol', 'pilates', 'metal', 'aro', 'rede', 'tabela', 'tapete',
                      'agua', 'saco', 'corrente')})
    for ob in cfg['objetos']:
        if ob['tipo'] == 'ramos':
            for c in [ob['cor']] + [b[2] for b in ob['botoes']]:
                texs['obj'][c] = textura_objeto(c)
    return scan, malhas, texs


def salvar(quadros, webp=None, gif=None):
    tmp = tempfile.mkdtemp()
    try:
        pngs, brancos = [], []
        for i, q in enumerate(quadros):
            im = Image.fromarray(q, 'RGBA')
            png = os.path.join(tmp, f'q{i:03d}.png')
            im.save(png)
            pngs.append(png)
            if gif:
                fundo = Image.new('RGBA', im.size, (255, 255, 255, 255))
                fundo.alpha_composite(im)
                b = os.path.join(tmp, f'b{i:03d}.png')
                fundo.convert('RGB').save(b)
                brancos.append(b)
        if webp:
            subprocess.run(['magick', '-delay', str(ATRASO), '-loop', '0', '-dispose', 'Background', *pngs,
                            '-define', 'webp:lossless=true', '-define', 'webp:method=6', webp], check=True)
        if gif:
            subprocess.run(['magick', '-delay', str(ATRASO), '-loop', '0', *brancos, '+dither', '-colors', '128',
                            '-layers', 'Optimize', gif], check=True)
    finally:
        shutil.rmtree(tmp)


def gerar(arquivo):
    cfg = PERSONAGENS[arquivo]
    scan, malhas, texs = preparar(cfg)
    anims = animacoes(cfg, cfg['poses'](cfg, pose_base(cfg)))
    cam = enquadrar(cfg, malhas, anims, Camera())
    destinos = dict(esporte=dict(webp=os.path.join(SAIDA_JOGO, f'{arquivo}.webp'),
                                 gif=os.path.join(SAIDA_GIF, f'{arquivo}-{cfg["nome"]}.gif')),
                    vitoria=dict(webp=os.path.join(SAIDA_JOGO, f'{arquivo}-vitoria.webp')),
                    derrota=dict(webp=os.path.join(SAIDA_JOGO, f'{arquivo}-derrota.webp')),
                    giro=dict(webp=os.path.join(SAIDA_GALERIA, f'{arquivo}-giro.webp')))
    n_tris = len(geometria(cfg, malhas, anims['esporte'][0])[0])
    tamanhos = {}
    for nome, poses in anims.items():
        salvar([render(cfg, malhas, texs, p, cam) for p in poses], **destinos[nome])
        tamanhos[nome] = os.path.getsize(destinos[nome]['webp']) // 1024
    return arquivo, n_tris, tamanhos


def galeria(resultados):
    """Página com todos os mascotes (esporte, vitória, derrota e giro) ao lado da carta, para conferir."""
    linhas = []
    for arquivo, n_tris, kb in sorted(resultados):
        cfg = PERSONAGENS[arquivo]
        nome = cfg['nome'].replace('-', ' ').capitalize()
        fig = lambda src, legenda: f'<figure><img class="px" src="{src}" width="{LARG}" alt=""><figcaption>{legenda}</figcaption></figure>'
        linhas.append(f'''
  <section>
    <h2>{nome} <small>carta {arquivo} · {cfg["esporte"]} · {n_tris} triângulos</small></h2>
    <div class="linha">
      <figure><img src="../../img/cartas/{arquivo}.webp" height="{ALT}" alt=""><figcaption>Carta</figcaption></figure>
      {fig(f"../../img/mascotes/{arquivo}.webp", f"Esporte ({kb['esporte']} KB)")}
      {fig(f"../../img/mascotes/{arquivo}-vitoria.webp", f"Vitória ({kb['vitoria']} KB)")}
      {fig(f"../../img/mascotes/{arquivo}-derrota.webp", f"Derrota ({kb['derrota']} KB)")}
      {fig(f"{arquivo}-giro.webp", "Giro (só para conferir)")}
    </div>
  </section>''')
    html = f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mascotes 3D</title>
<style>
  body {{ margin: 0; font: 16px/1.45 system-ui, sans-serif; background: #F6E7C8; color: #1A1A1A; }}
  main {{ max-width: 1400px; margin: 0 auto; padding: 24px; }}
  h1 {{ margin: 0 0 4px; }}
  h2 {{ margin: 28px 0 8px; }}
  h2 small {{ font-weight: normal; color: #6E4022; font-size: 15px; }}
  .linha {{ display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-end; }}
  figure {{ margin: 0; text-align: center; }}
  figcaption {{ font-size: 14px; }}
  .px {{ image-rendering: pixelated; background: #fff8; border-radius: 8px; }}
</style>
</head>
<body>
<main>
  <h1>Mascotes 3D</h1>
  <p>Gerados por ferramentas/animar-cartas.py: molde tirado da arte de cada carta, esqueleto e poses próprios.</p>
{"".join(linhas)}
</main>
</body>
</html>
'''
    with open(os.path.join(SAIDA_GALERIA, 'index.html'), 'w') as f:
        f.write(html)


def main():
    for pasta in (SAIDA_JOGO, SAIDA_GIF, SAIDA_GALERIA):
        os.makedirs(pasta, exist_ok=True)
    escolhidas = [int(a) for a in sys.argv[1:]] or sorted(PERSONAGENS)
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex:
        resultados = list(ex.map(gerar, escolhidas))
    for arquivo, n_tris, kb in resultados:
        print(f'{arquivo}-{PERSONAGENS[arquivo]["nome"]}: {n_tris} triângulos; '
              + ', '.join(f'{k} {v} KB' for k, v in kb.items()))
    if len(escolhidas) == len(PERSONAGENS):
        galeria(resultados)
        print('página:', os.path.join(SAIDA_GALERIA, 'index.html'))


if __name__ == '__main__':
    main()
