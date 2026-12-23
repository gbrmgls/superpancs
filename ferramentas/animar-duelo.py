#!/usr/bin/env python3
"""Cenário e objetos 3D do protótipo da rodada em duelo (prototipo.html), no mesmo estilo PlayStation 1 do resto.

Uso:
    python3 ferramentas/animar-duelo.py               # tudo
    python3 ferramentas/animar-duelo.py fundo balanca # só alguns (nomes em TRABALHOS)

Saída (img/duelo/): fundo (a feira de manhã, com o Pão de Açúcar e o calçadão), banca (a arena: grama de feira com as
linhas da quadra), balança (corpo, haste e prato, que o jogo mexe separados), a sua mão do bafo, a mão que aponta, a lousa
das informações, vassoura e os poderes dos atributos (músculo, raio, chama, a estrela da carta e a coroa da Super PANC).
Dos rivais: o corpo sem braços em cada expressão (o neutro é o de img/rivais/) e as peças dos braços (braço, antebraço,
junta e mãos), que o jogo prende nos ombros e leva até a mesa, e a carta que eles seguram no leque.
Requer: numpy e Pillow. Usa o motor de ferramentas/animar-cartas.py e as peças de ferramentas/animar-feira.py.
"""
import importlib.util
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('feira', os.path.join(AQUI, 'animar-feira.py'))
feira = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(feira)
motor, TEX = feira.motor, feira.TEX
SAIDA = os.path.join(feira.RAIZ, 'img', 'duelo')
cor_lisa, tabua, tubo, elipsoide = feira.cor_lisa, feira.tabua, feira.tubo, feira.elipsoide
V3 = lambda *p: np.array(p, float)
parado = lambda p: p
meio_uv = lambda p: (8, 8)
obj = lambda n: ('obj', n)


class CameraLivre(motor.Camera):
    """Câmera com perspectiva numa posição qualquer, olhando para um ponto."""

    def __init__(self, pos, alvo, foco):
        self.pos = V3(*pos)
        f = V3(*alvo) - self.pos
        self.f = f / np.linalg.norm(f)
        r = np.cross(self.f, [0, 1.0, 0])
        self.r = r / np.linalg.norm(r)
        self.u = np.cross(self.r, self.f)
        self.foco, self.k, self.dx, self.dy = foco, 1.0, motor.LARG / 2, motor.ALT / 2


def quad(tris, q, tex, longe, uvs=None):
    """Um quadrilátero (4 cantos em volta), virado para o lado oposto ao ponto "longe"."""
    t = TEX - 0.01
    uvs = uvs or [(0, 0), (t, 0), (t, t), (0, t)]
    for a, b, c in ((0, 1, 2), (0, 2, 3)):
        motor.adicionar(tris, ((q[a], uvs[a]), (q[b], uvs[b]), (q[c], uvs[c])), obj(tex), V3(*longe))


def extrudar(tris, pts, z0, z1, frente, lado):
    """Forma chata recortada (raio, chama, estrela) com espessura: pts = contorno em (x, y)."""
    P = [np.array(p, float) for p in pts]
    xs, ys = [p[0] for p in P], [p[1] for p in P]
    uv = lambda p: ((p[0] - min(xs)) / (max(xs) - min(xs)) * (TEX - 1), (max(ys) - p[1]) / (max(ys) - min(ys)) * (TEX - 1))
    if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) < 0:
        P = P[::-1]
    livres = list(range(len(P)))
    cr = lambda o, a, b: (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    while len(livres) > 2:            # triangulação por orelhas
        for i in range(len(livres)):
            a, b, c = livres[i - 1], livres[i], livres[(i + 1) % len(livres)]
            if cr(P[a], P[b], P[c]) <= 1e-9:
                continue
            if any(cr(P[a], P[b], P[k]) >= 0 and cr(P[b], P[c], P[k]) >= 0 and cr(P[c], P[a], P[k]) >= 0
                   for k in livres if k not in (a, b, c)):
                continue
            tri = [(V3(*P[k], z1), uv(P[k])) for k in (a, b, c)]
            motor.adicionar(tris, tri, obj(frente), V3(*(P[a] + P[b] + P[c]) / 3, z0 - 50))
            livres.pop(i)
            break
        else:
            break
    for a, b in zip(P, P[1:] + P[:1]):
        fora = V3(b[1] - a[1], a[0] - b[0], 0)
        m = V3(*(a + b) / 2, (z0 + z1) / 2)
        quad(tris, [V3(*a, z1), V3(*b, z1), V3(*b, z0), V3(*a, z0)], lado, m - fora)


# ---------- texturas ----------

def ruido(semente, celula, forca):
    al = np.random.default_rng(semente)
    n = TEX // celula
    return 1 + np.kron(al.uniform(-forca, forca, (n, n)), np.ones((celula, celula)))


def mancha(c, semente, forca=0.08, celula=4):
    return np.clip(cor_lisa(c) * ruido(semente, celula, forca)[..., None] * ruido(semente + 1, 1, forca / 2)[..., None], 0, 255)


def textura_calcadao():
    """As ondas de pedra portuguesa do calçadão de Copacabana."""
    y, x = np.mgrid[:TEX, :TEX]
    onda = ((y + 7 * np.sin(2 * np.pi * x / TEX)) // 16) % 2 == 0
    t = np.where(onda[..., None], motor.cor('#E9DFC6'), motor.cor('#4B4740')).astype(float)
    return np.clip(t * ruido(3, 2, 0.10)[..., None], 0, 255)


def textura_casa(c, semente):
    al = np.random.default_rng(semente)
    t = mancha(c, semente, 0.05, 8)
    for cy in (8, 36):
        for cx in (8, 38):
            if al.random() < 0.85:
                t[cy:cy + 16, cx:cx + 14] = motor.cor('#3D5A63' if al.random() < 0.7 else '#F3D27A')
                t[cy + 16:cy + 18, cx - 1:cx + 15] = motor.cor('#E8DCC2')
    return t


def textura_grama():
    al = np.random.default_rng(12)
    t = cor_lisa('#3F9A3C') * ruido(13, 8, 0.06)[..., None]
    for _ in range(420):
        x, y = al.integers(0, TEX), al.integers(0, TEX - 3)
        t[y:y + 3, x] = np.array(motor.cor('#57B64A' if al.random() < 0.55 else '#2F7F33'), float)
    return np.clip(t, 0, 255)


# ---------- cenário ----------

def barraca(tris, x, z, lado, cores, semente):
    """Uma barraca vizinha: quatro pés, lona listrada caída para o corredor e caixotes de frutas."""
    al = np.random.default_rng(semente)
    larg, prof, alt = 210, 190, 250
    for dx in (-1, 1):
        for dz in (-1, 1):
            tabua(tris, (x + dx * larg / 2, alt / 2, z + dz * prof / 2), (9, alt, 9), 'poste', 'frente lados')
    n = 6
    for i in range(n):                                   # lona: listras que acompanham o corredor
        za, zb = z + prof * 0.62 - prof * 1.24 * i / n, z + prof * 0.62 - prof * 1.24 * (i + 1) / n
        alto, baixo = x + lado * larg * 0.62, x - lado * larg * 0.74
        c = cores[i % 2]
        quad(tris, [V3(alto, alt + 70, za), V3(baixo, alt - 8, za), V3(baixo, alt - 8, zb), V3(alto, alt + 70, zb)], c, (x, 0, z))
        quad(tris, [V3(baixo, alt - 8, za), V3(baixo, alt - 8, zb), V3(baixo, alt - 40, zb), V3(baixo, alt - 40, za)], c, (x, alt, z))
    for i in range(n):                                   # a frente da lona, também listrada
        p = lambda t, desce: V3(x + lado * larg * (.62 - 1.36 * t), alt + 70 - 78 * t - desce, z + prof * .62)
        quad(tris, [p(i / n, 0), p((i + 1) / n, 0), p((i + 1) / n, 34), p(i / n, 34)], cores[i % 2], (x, alt, z - 400))
    tabua(tris, (x, 48, z), (larg - 6, 96, prof - 6), 'frente-barraca', 'frente lados cima')
    frutas = ['laranja', 'tomate', 'limao', 'banana', 'roxa', 'verde']
    for j in range(2):
        for i in range(3):
            fx = x - lado * (larg / 2 - 36 - 66 * j)
            fz = z + prof / 2 - 34 - 61 * i
            f = frutas[al.integers(0, len(frutas))]
            base = 104 + 24 * j
            tabua(tris, (fx, base, fz), (58, 20 + 24 * j, 54), 'caixote', 'frente lados cima')
            for a in range(3):
                for b in range(3):
                    p = V3(fx - 18 + 18 * a, base + 17 + 12 * j + al.uniform(0, 7), fz - 17 + 17 * b)
                    elipsoide(tris, p, (12, 12, 12), parado, obj(f), meio_uv, sub=0)


def gerar_fundo():
    motor.LARG, motor.ALT = 640, 360
    texs = {'poste': feira.textura_madeira('#8A5330', 1), 'frente-barraca': np.swapaxes(feira.textura_madeira('#9D6035', 2), 0, 1),
            'caixote': feira.textura_madeira('#C08350', 3), 'calcadao': textura_calcadao(),
            'vermelho': mancha('#D93A2B', 4, .05), 'creme': mancha('#F2E0BC', 5, .05), 'azul': mancha('#2E7FB8', 6, .05),
            'amarelo': mancha('#F2B632', 7, .05), 'verde-lona': mancha('#3B9A57', 8, .05),
            'laranja': cor_lisa('#F08A24'), 'tomate': cor_lisa('#DE3B2C'), 'limao': cor_lisa('#8CC63F'), 'banana': cor_lisa('#FFD43B'),
            'roxa': cor_lisa('#7B3F8C'), 'verde': cor_lisa('#3F9A3C'), 'tronco': cor_lisa('#8B6B4A'), 'folha': mancha('#2F8A4A', 9),
            'pedra': mancha('#6F9A97', 10, .07, 8), 'pedra2': mancha('#87B0A6', 11, .06, 8), 'mato': mancha('#4E9468', 14, .08, 8)}
    for i, c in enumerate(('#F2A65A', '#E8705F', '#7FC4B8', '#F3D06B', '#C98BB9', '#EFE3C8')):
        texs[f'casa{i}'] = textura_casa(c, 30 + i)
    tris = []
    # o chão, em placas (a textura sem perspectiva entorta demais em placas grandes)
    for i in range(-7, 7):
        for j in range(16):
            x, z = i * 110, 320 - j * 110
            quad(tris, [V3(x, 0, z), V3(x + 110, 0, z), V3(x + 110, 0, z - 110), V3(x, 0, z - 110)], 'calcadao', (x, -500, z))
    # Pão de Açúcar e o morro da Urca, com o casario embaixo
    elipsoide(tris, (170, 40, -2700), (250, 830, 200), parado, obj('pedra'), lambda p: ((p[0] * .1) % 63, (p[1] * .1) % 63), sub=1)
    elipsoide(tris, (-330, 0, -2600), (470, 400, 200), parado, obj('pedra2'), lambda p: ((p[0] * .1) % 63, (p[1] * .1) % 63), sub=1)
    for k, (x, y, r) in enumerate(((-900, -20, 420), (900, -60, 420), (-1500, -20, 500), (1500, -20, 520))):
        elipsoide(tris, (x, y, -2300), (r, 330, 200), parado, obj('mato'), lambda p: ((p[0] * .1) % 63, (p[1] * .1) % 63), sub=1)
    al = np.random.default_rng(21)
    for lado in (-1, 1):
        for i in range(12):
            x, z = lado * (330 + 95 * i), -1750 + al.uniform(-60, 60)
            for andar in range(1 + al.integers(1, 4)):
                tabua(tris, (x + al.uniform(-12, 12), 55 + 100 * andar, z - 40 * andar), (96, 108, 60), f'casa{al.integers(0, 6)}', 'frente cima lados')
    cores = (('vermelho', 'creme'), ('azul', 'creme'), ('amarelo', 'creme'), ('verde-lona', 'creme'))
    for i in range(4):
        barraca(tris, -390 - 8 * i, -60 - 290 * i, -1, cores[(i + 1) % 4], 50 + i)
        barraca(tris, 390 + 8 * i, -60 - 290 * i, 1, cores[(i + 2) % 4], 60 + i)
    for lado in (-1, 1):                                  # coqueiros
        base, topo = V3(lado * 215, 0, -1330), V3(lado * 190, 470, -1330)
        tubo(tris, [(base, 15), (topo, 9)], obj('tronco'), n=5)
        for k in range(7):
            a = 2 * math.pi * k / 7
            m = topo + V3(90 * math.cos(a), 34, 90 * math.sin(a))
            p = topo + V3(165 * math.cos(a), -46, 165 * math.sin(a))
            for l1, l2 in ((topo, m), (m, p)):
                q = [l1 + V3(0, 13, 14), l2 + V3(0, 13, 14), l2 - V3(0, 13, 14), l1 - V3(0, 13, 14)]
                quad(tris, q, 'folha', topo - V3(0, 0, 2000))
    cam = CameraLivre((0, 235, 900), (0, 232, -600), 470)
    cam.dy = 205
    cor_, alfa, z = np.zeros((360, 640, 3)), np.zeros((360, 640)), np.full((360, 640), np.inf)
    motor.rasterizar(tris, cam, {'obj': texs}, None, cor_, alfa, z)
    # céu da manhã, com nuvens chatas
    y, x = np.mgrid[:360, :640]
    s = np.clip(y / 215, 0, 1)[..., None]
    ceu = np.array(motor.cor('#3DAFC6'), float) * (1 - s) + np.array(motor.cor('#FFE2A6'), float) * s
    for cx, cy, r in ((120, 70, 46), (165, 78, 34), (470, 52, 40), (520, 62, 52), (330, 96, 26)):
        n = ((x - cx) / r) ** 2 + ((y - cy) / (r * .28)) ** 2 < 1
        ceu[n] = ceu[n] * .35 + 250 * .65
    # névoa: o que está longe fica mais claro (e o duelo, na frente, aparece)
    f = np.clip((np.where(np.isfinite(z), z, 0) - 900) / 2900, 0, .62)[..., None]
    cor_ = np.where(alfa[..., None] > 0, cor_ * (1 - f) + np.array(motor.cor('#CFE3CF'), float) * f, ceu)
    feira.salvar_parado(motor.dither(cor_, np.full((360, 640), 255.0)), os.path.join(SAIDA, 'fundo.webp'))


def gerar_banca():
    """A banca vista de frente e de cima: a grama de plástico das feiras vira quadra, com as linhas de giz."""
    motor.LARG, motor.ALT = 640, 380
    texs = {'grama': textura_grama(), 'giz': mancha('#F4F1E2', 5, .10, 2), 'beira': feira.textura_madeira('#B4773F', 41), 'sombra': cor_lisa('#2E1A10')}
    texs |= {f'frente{i}': np.swapaxes(feira.textura_madeira(c, 50 + i), 0, 1) for i, c in enumerate(('#A5673A', '#97592F', '#AC6E40', '#9D6035'))}
    tris = []
    for i in range(-6, 6):
        for j in range(2):
            quad(tris, [V3(i * 64, 0, -j * 64), V3(i * 64 + 64, 0, -j * 64), V3(i * 64 + 64, 0, -j * 64 - 64), V3(i * 64, 0, -j * 64 - 64)], 'grama', (0, -500, 0))
    faixa = lambda x0, z0, x1, z1: quad(tris, [V3(x0, .6, z0), V3(x1, .6, z0), V3(x1, .6, z1), V3(x0, .6, z1)], 'giz', (0, -500, 0))
    for z in (-14, -114):
        faixa(-300, z + 2.5, 300, z - 2.5)
    for x in (-300, 0, 300):
        faixa(x - 1.6, -14, x + 1.6, -114)
    n = 28
    for k in range(n):
        a, b = 2 * math.pi * k / n, 2 * math.pi * (k + 1) / n
        p = lambda t, r: V3(r * math.cos(t), .7, -64 + r * math.sin(t))
        quad(tris, [p(a, 33), p(b, 33), p(b, 29.5), p(a, 29.5)], 'giz', (0, -500, 0))
    tabua(tris, (0, -7, 3), (760, 14, 8), 'beira', 'frente cima')
    tabua(tris, (0, -200, -8), (760, 400, 4), 'sombra', 'frente')
    for y in (-128, -262):
        tabua(tris, (0, y, 3), (760, 20, 6), 'beira', 'frente cima')
    for i in range(-9, 9):
        for k in range(3):
            tabua(tris, (i * 40 + 20, -66 - 134 * k, -2), (37, 134, 4), f'frente{(i * 3 + k) % 4}', 'frente lados')
    cam = feira.CameraReta(inclinacao=38)
    q = feira.quadro_fixo(640, 380, cam, tris, texs, (0, 0, -128), (320, 0))
    q[..., 3] = 255
    feira.salvar_parado(q, os.path.join(SAIDA, 'banca.webp'))


# ---------- balança ----------

def textura_latao():
    t = mancha('#E0A83C', 70, .05, 8)
    t[:, 8:14] *= 1.18
    t[:, 40:52] *= .84
    return np.clip(t, 0, 255)


def gerar_balanca():
    texs = dict(latao=textura_latao(), escuro=cor_lisa('#6B4416'), corda=feira.textura_madeira('#C9A36A', 71, nos=False), corrente=cor_lisa('#B98A35'),
                mostrador=cor_lisa('#F8EBCB'), vermelho=cor_lisa('#D93A2B'), dentro=cor_lisa('#B7842B'))
    cam = lambda: feira.escala_da_camera(motor.Camera(guinada=0, inclinacao=12))
    # corpo: gancho, caixa redonda com o mostrador e o eixo onde a haste gira
    tris = []
    for a, b in ((V3(0, 150, 0), V3(0, 46, 0)),):
        tubo(tris, [(a, 4.5), (b, 4.5)], obj('corda'), n=5)
    c = V3(0, 0, 0)
    n, r = 14, 40
    for raio, z0, z1, tex in ((40, -12, 10, 'latao'), (32, 10, 12, 'mostrador')):
        anel = lambda z: [V3(raio * math.cos(2 * math.pi * k / n), raio * math.sin(2 * math.pi * k / n), z) for k in range(n)]
        A, B = anel(z0), anel(z1)
        for k in range(n):
            k2 = (k + 1) % n
            quad(tris, [A[k], A[k2], B[k2], B[k]], tex, c)
            motor.adicionar(tris, ((V3(0, 0, z1), (30, 30)), (B[k], (10, 10)), (B[k2], (50, 10))), obj(tex), V3(0, 0, z0 - 30))
    for k in range(-3, 4):                                # marcas do mostrador
        a = math.radians(90 - 22 * k)
        u, w = V3(math.cos(a), math.sin(a), 0), V3(-math.sin(a), math.cos(a), 0) * 1.5
        quad(tris, [u * 22 + w + V3(0, 0, 13), u * 29 + w + V3(0, 0, 13), u * 29 - w + V3(0, 0, 13), u * 22 - w + V3(0, 0, 13)],
             'vermelho' if k == 0 else 'escuro', (0, 0, -100))
    elipsoide(tris, (0, 46, 0), (9, 7, 7), parado, obj('latao'), meio_uv, sub=0)
    feira.salvar_parado(feira.quadro_fixo(100, 200, cam(), tris, texs, (0, 0, 0), (50, 154)), os.path.join(SAIDA, 'balanca-corpo.webp'))
    # haste: gira em volta do centro; nas pontas, os ganchos dos pratos
    tris = []
    for s in (-1, 1):
        tubo(tris, [(V3(0, 0, 0), 8), (V3(s * 70, 0, 0), 6.5), (V3(s * 140, 0, 0), 4.5)], obj('latao'), n=6)
        elipsoide(tris, (s * 144, 0, 0), (9, 9, 9), parado, obj('latao'), meio_uv, sub=0)
    elipsoide(tris, (0, 0, 6), (13, 13, 9), parado, obj('vermelho'), meio_uv, sub=1)
    tubo(tris, [(V3(0, 8, 8), 3.4), (V3(0, 30, 8), .8)], obj('vermelho'), n=4)          # o ponteiro
    feira.salvar_parado(feira.quadro_fixo(312, 80, cam(), tris, texs, (0, 0, 0), (156, 50)), os.path.join(SAIDA, 'balanca-haste.webp'))
    # prato: a bandeja e, à parte, as correntes (o jogo estica as correntes conforme a altura da tela)
    tris = []
    n, R = 18, 66
    anel = lambda raio, y: [V3(raio * math.cos(2 * math.pi * k / n), y, raio * .7 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    A, B, F = anel(R, 0), anel(R * .88, -13), anel(R * .5, -22)
    for k in range(n):
        k2 = (k + 1) % n
        quad(tris, [A[k], A[k2], B[k2], B[k]], 'latao', (0, -6, 0))
        quad(tris, [B[k], B[k2], F[k2], F[k]], 'latao', (0, 2, 0))
        motor.adicionar(tris, ((V3(0, -8, 0), (30, 30)), (A[k], (10, 10)), (A[k2], (50, 10))), obj('dentro'), V3(0, -300, 0))
    alta = feira.escala_da_camera(motor.Camera(guinada=0, inclinacao=17))
    feira.salvar_parado(feira.quadro_fixo(140, 52, alta, tris, texs, (0, 0, 0), (70, 18)), os.path.join(SAIDA, 'balanca-prato.webp'))
    tris = []
    for x, z in ((-R * .97, 0), (R * .97, 0), (0, -R * .6)):
        tubo(tris, [(V3(0, 0, z * .1), 2.2), (V3(x, -236, z), 2.2)], obj('corrente'), n=4)
    elipsoide(tris, (0, -3, 0), (7, 7, 7), parado, obj('latao'), meio_uv, sub=0)
    feira.salvar_parado(feira.quadro_fixo(140, 240, cam(), tris, texs, (0, 0, 0), (70, 6)), os.path.join(SAIDA, 'balanca-corrente.webp'))


# ---------- mãos, vassoura e poderes ----------

def mao_aberta(tris):
    """A mão esquerda aberta vista pelas costas, dedos para cima e o pulso em (0, -26)."""
    elipsoide(tris, (0, 0, 0), (34, 37, 13), parado, obj('pele'), lambda p: (abs(p[0]) % 60, abs(p[1]) % 60), sub=1)
    for x, dx, comp in ((-25, -13, 50), (-9, -4, 62), (8, 4, 60), (24, 13, 47)):
        a, b = V3(x, 22, 2), V3(x + dx, 22 + comp, 4)
        tubo(tris, [(a, 10.5), ((a + b) / 2, 10), (b, 8.4)], obj('pele'), n=6)
        elipsoide(tris, b, (8.6, 9, 8), parado, obj('pele'), meio_uv, sub=0)
    tubo(tris, [(V3(26, -12, 0), 11), (V3(50, 8, 5), 9.6), (V3(60, 27, 6), 8)], obj('pele'), n=6)
    elipsoide(tris, (60, 28, 6), (8.4, 9, 8), parado, obj('pele'), meio_uv, sub=0)


def mao_fechada(tris):
    """A mesma mão com os dedos dobrados por cima do que ela segura."""
    elipsoide(tris, (0, 0, 0), (31, 33, 15), parado, obj('pele'), lambda p: (abs(p[0] + 20) % 60, abs(p[1]) % 60), sub=1)
    for x, alto in ((-22, 43), (-7, 49), (8, 48), (22, 41)):
        tubo(tris, [(V3(x, 14, 8), 10), (V3(x * .95, alto - 9, 17), 9.6)], obj('pele'), n=6)
        elipsoide(tris, (x * .95, alto - 7, 16), (9.6, 10, 9.4), parado, obj('dobra'), meio_uv, sub=1)
    tubo(tris, [(V3(25, -12, 4), 10.5), (V3(41, 8, 10), 9.6), (V3(38, 27, 14), 8.6)], obj('pele'), n=6)
    elipsoide(tris, (37, 29, 14), (8.8, 9, 8.6), parado, obj('pele'), meio_uv, sub=0)


def gerar_maos():
    """A sua mão, vista de cima, com luva de feira: aberta para bater o bafo e fechada para tirar as cartas da cesta (a do
    rival é o braço dele)."""
    texs = dict(pele=mancha('#F28C28', 80, .05), dobra=mancha('#DE7A1C', 84, .05), punho=mancha('#FFF3DC', 81, .05), manga=mancha('#2F7A2B', 83, .07))
    for nome, dedos in (('mao-jogador', mao_aberta), ('mao-jogador-segura', mao_fechada)):
        tris = []
        dedos(tris)
        tubo(tris, [(V3(0, -26, 0), 25), (V3(0, -44, 0), 27)], obj('punho'), n=8)
        tubo(tris, [(V3(0, -42, 0), 23), (V3(0, -90, -4), 28), (V3(0, -820, -8), 30)], obj('manga'), n=8)   # comprida: some para fora da tela, mesmo quando alcança a cesta
        cam = feira.escala_da_camera(motor.Camera(guinada=-12, inclinacao=16))
        feira.salvar_parado(feira.quadro_fixo(170, 840, cam, tris, texs, (0, 0, 0), (78, 104)), os.path.join(SAIDA, f'{nome}.webp'))


# ---------- rivais: corpo sem braços e as peças dos braços ----------

VESTIR = {'seu-ze': dict(pele='#B87A4B', manga='#F4C430', estampa='#3F8E3A', punho='#E0AC22'),
          'dona-cida': dict(pele='#D9A27A', manga='#F6E7C8', listra='#E3C79A', punho='#FFF6E2')}


def textura_manga(c):
    t = mancha(c['manga'], 83, .05)
    if 'estampa' in c:                                    # as folhinhas da camisa do Seu Zé
        for x, y in ((6, 6), (34, 2), (20, 22), (50, 18), (4, 40), (36, 38), (18, 54), (52, 52)):
            for dx, dy in ((0, 1), (1, 0), (1, 1), (2, 0), (2, 1), (3, 0), (3, 1), (4, 0), (5, 1), (4, 1)):
                t[(y + dy) % TEX, (x + dx) % TEX] = motor.cor(c['estampa'])
    if 'listra' in c:
        t[:, ::9] = t[:, ::9] * .45 + np.array(motor.cor(c['listra']), float) * .55
    return t


def gerar_bracos():
    """Cada peça na vertical, com 2,5 px para cada px do retrato: o braço cresce quando vem para a frente. O jogo estica
    as duas partes do braço entre as juntas (ombro, cotovelo e pulso), então elas não têm ponta: a junta é uma bola."""
    cam = lambda k=1.0, g=0, i=0: escalar(feira.escala_da_camera(motor.Camera(guinada=g, inclinacao=i)), k)
    for nome, c in VESTIR.items():
        texs = dict(pele=mancha(c['pele'], 80, .05), dobra=mancha(c['pele'], 84, .05) * .9, manga=textura_manga(c), lisa=mancha(c['manga'], 83, .05), punho=mancha(c['punho'], 81, .04),
                    lapis=cor_lisa('#FFC93C'), ponta=cor_lisa('#E8C98A'), grafite=cor_lisa('#3A3A3A'))
        salvar = lambda peca, quadro: feira.salvar_parado(quadro, os.path.join(SAIDA, f'{nome}-{peca}.webp'))
        uv = lambda p: (abs(p[0] + 20) % 60, abs(p[1]) % 60)
        for peca, r0, r1 in (('braco', 20, 19), ('antebraco', 19, 15)):
            tris = []
            y1 = -100 if peca == 'braco' else -84
            tubo(tris, [(V3(0, 12, 0), r0), (V3(0, y1 / 2, 0), (r0 + r1) / 2), (V3(0, y1 - 12 * (peca == 'braco'), 0), r1)], obj('manga'), n=9)
            if peca == 'antebraco':
                tubo(tris, [(V3(0, -80, 0), r1 + 2.5), (V3(0, -93, 0), r1 + 2.5)], obj('punho'), n=9)
                tubo(tris, [(V3(0, -90, 0), 10.5), (V3(0, -112, 0), 10.5)], obj('pele'), n=7)
            salvar(peca, feira.quadro_fixo(48, 100, cam(), tris, texs, (0, 0, 0), (24, 0)))
        tris = []
        elipsoide(tris, (0, 0, 0), (20.5, 20.5, 20.5), parado, obj('lisa'), uv, sub=1)
        salvar('junta', feira.quadro_fixo(44, 44, cam(), tris, texs, (0, 0, 0), (22, 22)))
        tris = []
        mao_aberta(tris)
        salvar('mao-aberta', feira.quadro_fixo(88, 88, cam(.62, -12, 16), tris, texs, (0, -26, 0), (38, 76)))
        # segurando: os dedos dobrados por cima da carta
        for peca in ('segura', 'lapis')[:1 if nome == 'seu-ze' else 2]:
            tris = []
            mao_fechada(tris)
            if peca == 'lapis':
                a, b = V3(34, 10, 26), V3(-40, 78, 20)
                d = (b - a) / np.linalg.norm(b - a)
                tubo(tris, [(a, 5.5), (b, 5.5)], obj('lapis'), n=6)
                tubo(tris, [(b, 5.5), (b + d * 13, 1.6)], obj('ponta'), n=6)
                tubo(tris, [(b + d * 11, 2.4), (b + d * 17, .4)], obj('grafite'), n=5)
            salvar(f'mao-{peca}', feira.quadro_fixo(88, 88, cam(.62, -12, 16), tris, texs, (0, -26, 0), (38, 76)))
        if nome == 'seu-ze':
            continue
        # um dedo só: o ajuste e o toque da Dona Cida
        tris = []
        elipsoide(tris, (0, 0, 0), (31, 33, 15), parado, obj('pele'), uv, sub=1)
        tubo(tris, [(V3(18, 18, 4), 11), (V3(21, 52, 6), 10.4), (V3(22, 84, 6), 8.8)], obj('pele'), n=7)
        elipsoide(tris, (22, 85, 6), (9, 10, 8.6), parado, obj('pele'), meio_uv, sub=1)
        for x, y in ((-24, 20), (-9, 27), (6, 27)):
            elipsoide(tris, (x, y, 10), (9.4, 11, 11), parado, obj('dobra'), meio_uv, sub=1)
        tubo(tris, [(V3(27, -12, 8), 10), (V3(18, 4, 18), 9.4), (V3(0, 10, 21), 8)], obj('pele'), n=6)
        salvar('mao-aponta', feira.quadro_fixo(88, 88, cam(.62, -12, 16), tris, texs, (0, -26, 0), (38, 76)))


def escalar(cam, k):
    cam.k *= k
    return cam


def gerar_carta_da_mao():
    """O verso da carta em miniatura: em pé, na mão do rival, e deitada, para o jogo empilhar os montes em cima da banca."""
    with Image.open(os.path.join(feira.RAIZ, 'img', 'cartas', 'verso.webp')) as im:
        verso = im.convert('RGB')
    q = np.clip((np.array(verso.resize((54, 90), Image.LANCZOS), float) - 128) * 1.12 + 120, 0, 255)
    alfa = np.full((90, 54), 255.0)
    q[[0, -1], :] = q[:, [0, -1]] = motor.cor('#6E7F63')
    q[1, 1:-1] = q[1:-1, 1] = motor.cor('#FFFFFF')
    q[-2, 1:-1] = q[1:-1, -2] = motor.cor('#C9CDB6')
    for y in (0, -1):
        for x in (0, -1):
            alfa[y, x] = 0
    motor.LARG, motor.ALT = 54, 90
    feira.salvar_parado(motor.dither(q, alfa), os.path.join(SAIDA, 'carta-mao.webp'))
    topo = np.clip((np.array(verso.resize((TEX, TEX), Image.LANCZOS), float) - 128) * 1.12 + 124, 0, 255)
    topo[[0, -1], :] = topo[:, [0, -1]] = motor.cor('#8C9A80')
    texs = dict(topo=topo, beira=cor_lisa('#B9BFA6'))
    tris = []
    quad(tris, [V3(-27, 2, -45), V3(27, 2, -45), V3(27, 2, 45), V3(-27, 2, 45)], 'topo', (0, -500, 0))
    tabua(tris, (0, 0, 0), (54, 4, 90), 'beira', 'frente')
    feira.salvar_parado(feira.quadro_fixo(48, 50, feira.CameraReta(inclinacao=38, escala=.84), tris, texs, (0, 0, 0), (24, 24)), os.path.join(SAIDA, 'carta-deitada.webp'))


def gerar_corpo(nome):
    """O retrato do rival sem os braços, que no duelo são peças à parte."""
    r = feira.preparar_rival(nome)
    cfg, d = r['cfg'], r['desenhos']
    exprs = ['pensando', 'comemorando', 'frustrado']
    for e in exprs:
        d[e]['braco'] = []
    if nome == 'dona-cida':
        d['pensando']['lapis'] = []                       # está na mão dela
        # "olhar": a Dona Cida ganhou e espia você por cima dos óculos, com um meio sorriso
        olhar = dict(d['neutro'])
        linha = lambda caminho, cor_, larg: dict(tag='path', a={'d': caminho, 'fill': 'none', 'stroke': cor_, 'stroke-width': larg}, t='')
        olhar['cabeca'] = [e for e in olhar['cabeca'] if not e['a'].get('d', '').startswith(('M185,218', 'M162,148', 'M214,148'))]
        olhar['cabeca'] += [linha('M162,155 Q174,149 187,154', '#8E8E8E', '5'), linha('M213,147 Q226,138 239,144', '#8E8E8E', '5'),
                            linha('M184,216 Q204,229 220,210', '#1A1A1A', '3.5')]
        d['olhar'] = olhar
        r['texs']['rosto-olhar'] = feira.textura(feira.camada(feira.sem_contorno(olhar['cabeca'], feira.AREA_RIVAL), r['vb']), r['vb'], cfg['cabeca']['caixa'])
        exprs.append('olhar')
    for expr in exprs:
        cam = feira.camera(160, 160, r['vb'], feira.ORIGEM_RIVAL, margem=0.95)
        quadros = []
        for i in range(feira.N_RIVAL):
            tris, efeitos = feira.cena_rival(r, expr, i / feira.N_RIVAL)
            quadros.append(feira.desenhar(tris, cam, r['texs'] | {'obj': r['texs']}, efeitos))
        feira.salvar(quadros, os.path.join(SAIDA, f'{nome}-{expr}.webp'), feira.ATRASO_RIVAL)


def gerar_dedo():
    """A mão com a luva de feira apontando: é o "mouse" na hora de escolher e mostra onde tocar na primeira rodada."""
    texs = dict(pele=mancha('#F28C28', 80, .05), dobra=mancha('#DE7A1C', 84, .05), punho=mancha('#FFF3DC', 81, .05), manga=mancha('#2F7A2B', 83, .07))
    tris = []
    elipsoide(tris, (0, 0, 0), (33, 34, 15), parado, obj('pele'), lambda p: (abs(p[0]) % 60, abs(p[1]) % 60), sub=1)
    a, b = V3(-20, 18, 4), V3(-24, 88, 6)                                         # o indicador
    tubo(tris, [(a, 11.5), ((a + b) / 2, 11), (b, 9)], obj('pele'), n=7)
    elipsoide(tris, b, (9.2, 10, 8.6), parado, obj('pele'), meio_uv, sub=1)
    for x, y in ((-1, 27), (15, 24), (28, 15)):                                   # os outros, dobrados
        elipsoide(tris, (x, y, 12), (9.5, 12, 11), parado, obj('dobra'), meio_uv, sub=1)
    tubo(tris, [(V3(28, -14, 10), 10), (V3(14, 2, 21), 9.5), (V3(-6, 6, 23), 8)], obj('pele'), n=6)
    elipsoide(tris, (-7, 6, 23), (8.4, 8, 8), parado, obj('pele'), meio_uv, sub=0)
    tubo(tris, [(V3(0, -24, 0), 25), (V3(0, -42, 0), 27)], obj('punho'), n=8)
    tubo(tris, [(V3(0, -40, 0), 23), (V3(0, -92, 0), 27)], obj('manga'), n=8)
    cam = feira.escala_da_camera(motor.Camera(guinada=-10, inclinacao=8))
    feira.salvar_parado(feira.quadro_fixo(90, 210, cam, tris, texs, (0, 0, 0), (45, 104)), os.path.join(SAIDA, 'mao-aponta.webp'))


def gerar_lousa():
    """A lousa da feira, onde ficam as informações: moldura de madeira e o quadro com restos de giz. O CSS estica
    (border-image): os 14 px da beira são a moldura."""
    texs = dict(quadro=mancha('#23463A', 120, .05, 8), moldura=feira.textura_madeira('#B07240', 121, veios=4, nos=False))
    L, A = 120.0, 90.0
    tris = []
    quad(tris, [V3(-L / 2, A / 2, 0), V3(L / 2, A / 2, 0), V3(L / 2, -A / 2, 0), V3(-L / 2, -A / 2, 0)], 'quadro', (0, 0, -50))
    for s in (-1, 1):
        tabua(tris, (0, s * (A / 2 - 6), 4), (L, 12, 8), 'moldura', 'frente cima lados fundo')
        tabua(tris, (s * (L / 2 - 6), 0, 3), (12, A - 22, 7), 'moldura', 'frente lados')
    q = feira.quadro_fixo(120, 90, feira.CameraReta(inclinacao=0), tris, texs, (0, 0, 0), (60, 45))
    q[..., 3] = 255
    feira.salvar_parado(q, os.path.join(SAIDA, 'lousa.webp'))


def gerar_vassoura():
    palha = np.swapaxes(feira.textura_madeira('#D9A441', 90, veios=22, nos=False), 0, 1)
    texs = dict(cabo=feira.textura_madeira('#B0542F', 91, nos=False), palha=palha, fita=cor_lisa('#D93A2B'), ponta=palha * .8)
    tris = []
    tubo(tris, [(V3(0, 150, 0), 6), (V3(0, 0, 0), 6)], obj('cabo'), n=6)
    tubo(tris, [(V3(0, 14, 0), 11), (V3(0, -10, 0), 19)], obj('fita'), n=7)
    n = 12
    anel = lambda rx, rz, y, dente=0: [V3(rx * math.cos(2 * math.pi * k / n), y - (dente if k % 2 else 0), rz * math.sin(2 * math.pi * k / n)) for k in range(n)]
    A, B, C = anel(18, 12, -8), anel(40, 18, -48), anel(54, 20, -92, 12)
    for P, Q, t in ((A, B, 'palha'), (B, C, 'ponta')):
        for k in range(n):
            quad(tris, [P[k], P[(k + 1) % n], Q[(k + 1) % n], Q[k]], t, (0, (P[k][1] + Q[k][1]) / 2, 0),
                 [(5 * k % 59, 0), (5 * k % 59 + 5, 0), (5 * k % 59 + 5, 63), (5 * k % 59, 63)])
    cam = feira.escala_da_camera(motor.Camera(guinada=-18, inclinacao=8))
    feira.salvar_parado(feira.quadro_fixo(130, 270, cam, tris, texs, (0, 0, 0), (65, 158)), os.path.join(SAIDA, 'vassoura.webp'))


def gerar_poderes():
    """Um objeto por atributo: braço forte (proteína), raio (carboidrato), chama (calorias) e a estrela da Super PANC.
    (As fibras usam a vassoura.)"""
    texs = dict(pele=mancha('#E9975B', 100, .04), pele2=mancha('#DD8447', 101, .04), munheca=cor_lisa('#D93A2B'),
                raio=mancha('#FFD43B', 102, .04), raio2=cor_lisa('#D98A12'), fogo=mancha('#F0541E', 103, .06), fogo2=cor_lisa('#A92A10'),
                fogo3=mancha('#FFC93C', 104, .06), estrela=mancha('#FFD84A', 105, .05), estrela2=cor_lisa('#C98410'))
    cam = lambda g: feira.escala_da_camera(motor.Camera(guinada=g, inclinacao=8))
    # a coroa da Super PANC
    tris = []
    texs |= dict(veludo=cor_lisa('#D93A2B'), azul=cor_lisa('#3DAFC6'))
    extrudar(tris, [(-44, -34), (-54, 26), (-27, 0), (0, 42), (27, 0), (54, 26), (44, -34)], -10, 10, 'estrela', 'estrela2')
    tabua(tris, (0, -33, 0), (94, 15, 28), 'estrela2', 'frente cima lados')
    for x, y, t in ((-54, 30, 'veludo'), (0, 47, 'veludo'), (54, 30, 'veludo')):
        elipsoide(tris, (x, y, 0), (8, 8, 8), parado, obj(t), meio_uv, sub=1)
    for x, t in ((-28, 'azul'), (0, 'veludo'), (28, 'azul')):
        elipsoide(tris, (x, -33, 14), (6, 6, 4), parado, obj(t), meio_uv, sub=0)
    feira.salvar_parado(feira.quadro_fixo(128, 112, cam(-14), tris, texs, (0, 0, 0), (64, 60)), os.path.join(SAIDA, 'coroa.webp'))
    tris = []
    tubo(tris, [(V3(-46, -26, 0), 19), (V3(-18, -30, 0), 21), (V3(22, -28, 0), 17)], obj('pele'), n=7)
    elipsoide(tris, (-12, -8, 2), (27, 23, 21), parado, obj('pele'), meio_uv, sub=1)                       # o muque
    tubo(tris, [(V3(26, -32, 0), 17), (V3(26, 0, 2), 17), (V3(16, 24, 4), 11)], obj('pele2'), n=7)
    tubo(tris, [(V3(17, 20, 4), 14), (V3(14, 30, 4), 14)], obj('munheca'), n=7)
    elipsoide(tris, (11, 42, 4), (18, 16, 16), parado, obj('pele'), meio_uv, sub=1)
    feira.salvar_parado(feira.quadro_fixo(128, 128, cam(-14), tris, texs, (0, 0, 0), (68, 66)), os.path.join(SAIDA, 'musculo.webp'))
    raio = [(14, 58), (-34, -6), (-6, -6), (-20, -58), (36, 12), (8, 12), (30, 58)]
    chama = [(0, 60), (10, 34), (24, 40), (24, 22), (40, 0), (34, -34), (14, -52), (-14, -52), (-34, -34), (-40, -4), (-28, 14), (-22, 36), (-8, 26)]
    dentro = [(2, 22), (12, 2), (20, -18), (12, -40), (-10, -42), (-20, -24), (-12, -6)]
    estrela = [(r * math.sin(math.pi * k / 5), r * math.cos(math.pi * k / 5)) for k in range(10) for r in ((58, 27)[k % 2],)]
    for nome, formas in (('raio', [(raio, -9, 9, 'raio', 'raio2')]), ('chama', [(chama, -10, 8, 'fogo', 'fogo2'), (dentro, 8, 15, 'fogo3', 'fogo')]),
                         ('estrela', [(estrela, -9, 9, 'estrela', 'estrela2')])):
        tris = []
        for pts, z0, z1, f, l in formas:
            extrudar(tris, pts, z0, z1, f, l)
        feira.salvar_parado(feira.quadro_fixo(128, 128, cam(-22), tris, texs, (0, 0, 0), (64, 64)), os.path.join(SAIDA, f'{nome}.webp'))


TRABALHOS = {'fundo': gerar_fundo, 'banca': gerar_banca, 'balanca': gerar_balanca, 'maos': gerar_maos, 'dedo': gerar_dedo, 'lousa': gerar_lousa,
             'vassoura': gerar_vassoura, 'poderes': gerar_poderes, 'bracos': gerar_bracos, 'carta-mao': gerar_carta_da_mao,
             'seu-ze': lambda: gerar_corpo('seu-ze'), 'dona-cida': lambda: gerar_corpo('dona-cida')}


def trabalhar(nome):
    TRABALHOS[nome]()
    return nome


if __name__ == '__main__':
    nomes = sys.argv[1:] or list(TRABALHOS)
    errados = [n for n in nomes if n not in TRABALHOS]
    if errados:
        sys.exit(f'Nome desconhecido: {", ".join(errados)}. Use: {", ".join(TRABALHOS)}')
    with ProcessPoolExecutor() as fila:
        for nome in fila.map(trabalhar, nomes):
            print('ok', nome)
