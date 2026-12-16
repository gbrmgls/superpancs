#!/usr/bin/env python3
"""Cenário e objetos 3D do protótipo da rodada em duelo (prototipo.html), no mesmo estilo PlayStation 1 do resto.

Uso:
    python3 ferramentas/animar-duelo.py               # tudo
    python3 ferramentas/animar-duelo.py fundo balanca # só alguns (nomes em TRABALHOS)

Saída (img/duelo/): fundo (a feira de manhã, com o Pão de Açúcar e o calçadão), banca (a arena: grama de feira com as
linhas da quadra), balança (corpo, haste e prato, que o jogo mexe separados), mãos do bafo, vassoura e os poderes dos
atributos (músculo, raio, chama e estrela).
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

def gerar_maos():
    """A mão aberta que bate o bafo, vista de cima: a sua com luva de feira; a do Seu Zé, com a manga amarela."""
    for nome, pele, punho, manga in (('jogador', '#F28C28', '#FFF3DC', '#2F7A2B'), ('rival', '#9A623C', '#F2C230', '#F2C230')):
        texs = dict(pele=mancha(pele, 80, .05), palma=mancha(pele, 82, .05) * .95, punho=mancha(punho, 81, .05), manga=mancha(manga, 83, .07))
        tris = []
        elipsoide(tris, (0, 0, 0), (34, 37, 13), parado, obj('pele'), lambda p: (abs(p[0]) % 60, abs(p[1]) % 60), sub=1)
        for x, dx, comp in ((-25, -13, 50), (-9, -4, 62), (8, 4, 60), (24, 13, 47)):
            a, b = V3(x, 22, 2), V3(x + dx, 22 + comp, 4)
            tubo(tris, [(a, 10.5), ((a + b) / 2, 10), (b, 8.4)], obj('pele'), n=6)
            elipsoide(tris, b, (8.6, 9, 8), parado, obj('pele'), meio_uv, sub=0)
        tubo(tris, [(V3(26, -12, 0), 11), (V3(50, 8, 5), 9.6), (V3(60, 27, 6), 8)], obj('pele'), n=6)
        elipsoide(tris, (60, 28, 6), (8.4, 9, 8), parado, obj('pele'), meio_uv, sub=0)
        tubo(tris, [(V3(0, -26, 0), 25), (V3(0, -44, 0), 27)], obj('punho'), n=8)
        tubo(tris, [(V3(0, -42, 0), 23), (V3(0, -90, -4), 28), (V3(0, -400, -8), 30)], obj('manga'), n=8)   # comprida: some para fora da tela
        cam = feira.escala_da_camera(motor.Camera(guinada=-12, inclinacao=16))
        feira.salvar_parado(feira.quadro_fixo(170, 420, cam, tris, texs, (0, 0, 0), (78, 104)), os.path.join(SAIDA, f'mao-{nome}.webp'))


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


TRABALHOS = dict(fundo=gerar_fundo, banca=gerar_banca, balanca=gerar_balanca, maos=gerar_maos, vassoura=gerar_vassoura, poderes=gerar_poderes)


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
