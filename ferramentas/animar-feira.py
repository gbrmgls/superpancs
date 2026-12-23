#!/usr/bin/env python3
"""Rivais (Seu Zé e Dona Cida), narradores (Agrião Bueno e Tião da Xepa) e o cenário da banca (lona, moldura e
feltro da mesa, cesta, caixote, balcão e o radinho) em 3D low poly, no estilo do PlayStation 1, como os mascotes das cartas.

Uso:
    python3 ferramentas/animar-feira.py               # tudo
    python3 ferramentas/animar-feira.py seu-ze cesta  # só alguns (nomes abaixo, em TRABALHOS)

Saída:
  img/rivais/<rival>-<expressão>.webp     busto animado de cada expressão (neutro, pensando, comemorando,
                                          frustrado), com fundo transparente
  img/narradores/<quem>-<estado>.webp     narrador e comentarista parados e falando
  img/feira/<objeto>.webp                 cesta do empate (fundo e frente), caixote do rival, balcão da vitrine, lona
                                          (trecho que se repete), moldura e feltro da mesa, e o rádio ligado,
                                          falando e desligado
Requer: numpy, Pillow e ImageMagick (com o librsvg, para ler os SVGs).

Como funciona:
  O motor (render em baixa resolução, vértices presos na grade, textura afim, flat shading, dither) é o mesmo
  dos mascotes, em ferramentas/animar-cartas.py. Os personagens são montados com as formas dos desenhos SVG que
  o jogo já usava (img/rivais/*.svg e img/narradores/*.svg): cada parte do desenho (tronco, cabeça, chapéu,
  braço...) é desenhada sozinha e vira textura de 64 px, projetada de frente numa peça low poly (elipsoide,
  disco, tubo ou molde inflado do contorno). As expressões trocam a textura do rosto; braços, balões, gotas de
  suor e brilhos vêm de cada desenho.

Coordenadas: as do desenho (x para a direita, y para baixo) e as do mundo, com a origem num ponto do desenho
(ORIGEM de cada personagem), x para a direita, y para cima e z saindo da tela.
"""
import importlib.util
import math
import os
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image, ImageDraw

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
_spec = importlib.util.spec_from_file_location('motor', os.path.join(AQUI, 'animar-cartas.py'))
motor = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(motor)

TEX = motor.TEX
SAIDA_RIVAIS = os.path.join(RAIZ, 'img', 'rivais')
SAIDA_NARRADORES = os.path.join(RAIZ, 'img', 'narradores')
SAIDA_FEIRA = os.path.join(RAIZ, 'img', 'feira')
ESCALA_SVG = 3          # o desenho é lido 3× maior que o viewBox (as texturas saem dele)
ICO = {s: motor.icosfera(s) for s in (0, 1)}


# ---------- desenho (SVG) ----------

def ler_svg(texto):
    """viewBox e elementos do desenho, na ordem, cada um com o transform dos grupos e as classes deles."""
    raiz = ET.fromstring(texto)
    viewbox = [float(v) for v in raiz.get('viewBox').split()]
    elems = []

    def visitar(no, transform, classes):
        for filho in no:
            tag = filho.tag.split('}')[-1]
            if tag == 'g':
                t = filho.get('transform')
                visitar(filho, f'{transform} {t}'.strip() if t else transform,
                        classes + filho.get('class', '').split())
            else:
                a = {k: v for k, v in filho.attrib.items()}
                # atributos herdados do grupo (traço, cor) que o elemento não tem
                for k in ('stroke', 'stroke-width', 'fill'):
                    if k not in a and no.get(k) is not None:
                        a[k] = no.get(k)
                elems.append(dict(tag=tag, a=a, t=transform, classes=classes, i=len(elems)))

    visitar(raiz, '', [])
    return viewbox, elems


def svg_de(elems, viewbox, escala=ESCALA_SVG, estilo=''):
    """Um SVG só com estes elementos (para desenhar uma parte sozinha)."""
    partes = []
    for e in elems:
        attrs = ' '.join(f'{k}="{v}"' for k, v in e['a'].items())
        el = f'<{e["tag"]} {attrs}/>'
        if e.get('t'):
            el = f'<g transform="{e["t"]}">{el}</g>'
        partes.append(el)
    x, y, w, h = viewbox
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x} {y} {w} {h}" width="{w * escala:.0f}" '
            f'height="{h * escala:.0f}"><g stroke="#1A1A1A" stroke-width="3" stroke-linejoin="round" '
            f'stroke-linecap="round" {estilo}>{"".join(partes)}</g></svg>')


def rasterizar_svg(texto):
    with tempfile.TemporaryDirectory() as tmp:
        a, b = os.path.join(tmp, 'a.svg'), os.path.join(tmp, 'b.png')
        with open(a, 'w') as f:
            f.write(texto)
        subprocess.run(['magick', '-background', 'none', a, b], check=True)
        return np.array(Image.open(b).convert('RGBA')).astype(float)


def camada(elems, viewbox, sem_transform=False):
    """A parte desenhada sozinha (RGBA, ESCALA_SVG pixels por unidade do desenho)."""
    if sem_transform:
        elems = [dict(e, t='') for e in elems]
    return rasterizar_svg(svg_de(elems, viewbox))


def tamanho(e):
    """Área da caixa em volta do elemento (só formas com coordenadas absolutas; as outras são detalhes pequenos)."""
    a = e['a']
    if e['tag'] in ('ellipse', 'circle'):
        return 4 * float(a.get('rx', a.get('r', 0))) * float(a.get('ry', a.get('r', 0)))
    if e['tag'] != 'path' or re.search(r'[a-y]', a.get('d', '')):
        return 0
    pts = np.array(numeros(a['d']))
    return float(np.prod(np.ptp(pts, axis=0))) if len(pts) else 0


def sem_contorno(elems, area):
    """As formas grandes (rosto, cabelo, roupa, chapéu) ganham o traço da própria cor: o contorno preto do desenho
    não vai para a textura, só os detalhes de dentro (olhos, boca, óculos). Contorno sozinho, sem cor, sai."""
    saida = []
    for e in elems:
        fill = e['a'].get('fill', 'none')
        if tamanho(e) >= area and e['a'].get('stroke', '#1A1A1A') in ('#1A1A1A', 'none'):
            if fill == 'none':
                if 'Z' not in e['a'].get('d', ''):
                    saida.append(e)
                continue
            e = dict(e, a=dict(e['a'], stroke=fill))
        saida.append(e)
    return saida


def textura(rgba, viewbox, caixa):
    """Textura TEX×TEX da caixa (x0, y0, lado) do desenho (a cor de dentro é espalhada até a borda: os lados das
    peças, que a projeção de frente estica, ficam na cor certa)."""
    e = ESCALA_SVG
    valido = motor.erodir(rgba[..., 3] > 200, e)
    if not valido.any():
        valido = rgba[..., 3] > 200
    x0, y0, lado = caixa
    t = motor.reduzir(rgba[..., :3], valido, ((x0 - viewbox[0]) * e, (y0 - viewbox[1]) * e, lado * e, lado * e))
    return t


def mascara(rgba, viewbox):
    """Silhueta da parte em unidades do desenho (1 pixel por unidade), para o molde."""
    a = Image.fromarray((rgba[..., 3] > 120).astype(np.uint8) * 255)
    w, h = int(viewbox[2]), int(viewbox[3])
    return np.array(a.resize((w, h), Image.BOX)) > 127


def cor_lisa(c):
    t = np.zeros((TEX, TEX, 3))
    t[:] = motor.cor(c) if isinstance(c, str) else c
    return t


# ---------- peças low poly ----------

def osso(rx=0.0, ry=0.0, rz=0.0, pivo=(0, 0, 0), mover=(0, 0, 0), pai=None):
    """Transformação rígida: gira em volta do pivô e desloca; com pai, aplica a do pai depois."""
    R = motor.rot(rx, ry, rz)
    pivo, mover = np.array(pivo, float), np.array(mover, float)

    def aplicar(p):
        q = pivo + mover + R @ (np.asarray(p, float) - pivo)
        return pai(q) if pai else q
    aplicar.R = R if pai is None else pai.R @ R
    return aplicar


def planar(origem, caixa):
    """uv de um ponto em repouso (mundo) projetado de frente na textura da caixa (x0, y0, lado) do desenho."""
    ox, oy = origem
    x0, y0, lado = caixa
    k = TEX / lado
    return lambda p: (min(max((p[0] + ox - x0) * k, 0), TEX - 0.01), min(max((oy - p[1] - y0) * k, 0), TEX - 0.01))


def elipsoide(saida, centro, raios, aplicar, amostra, uv, sub=1, amostra_tras=None):
    """Elipsoide low poly (icosaedro subdividido). Os triângulos de trás (z < centro) podem ter outra textura."""
    c, r = np.array(centro, float), np.array(raios, float)
    meio = aplicar(c)
    for tri in ICO[sub]:
        rep = [c + r * p for p in tri]
        am = amostra_tras if amostra_tras and np.mean([p[2] for p in tri]) < -0.55 else amostra
        motor.adicionar(saida, [(aplicar(q), uv(q)) for q in rep], am, meio)


def disco(saida, centro, raios, altura, aplicar, amostra, uv, n=12, cima=True, baixo=True):
    """Cilindro achatado (aba de chapéu, tampa): raios (x, z), altura em y."""
    c = np.array(centro, float)
    anel = lambda y: [c + (raios[0] * math.cos(2 * math.pi * k / n), y, raios[1] * math.sin(2 * math.pi * k / n))
                      for k in range(n)]
    A, B = anel(altura / 2), anel(-altura / 2)
    meio = aplicar(c)
    for k in range(n):
        k2 = (k + 1) % n
        q = [A[k], A[k2], B[k2], B[k]]
        motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (q[0], q[1], q[2])], amostra, meio)
        motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (q[0], q[2], q[3])], amostra, meio)
        if cima:
            topo = c + (0, altura / 2, 0)
            motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (topo, A[k], A[k2])], amostra,
                            aplicar(c - (0, altura, 0)))
        if baixo:
            fundo = c - (0, altura / 2, 0)
            motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (fundo, B[k2], B[k])], amostra,
                            aplicar(c + (0, altura, 0)))


def domo(saida, base, raios, altura, aplicar, amostra, uv, n=10, aneis=3, achatado=0.35):
    """Copa de chapéu ou coque: da base (raios x, z) até o topo, arredondada."""
    c = np.array(base, float)
    linhas = []
    for j in range(aneis + 1):
        s = j / aneis
        f = math.cos(s * math.pi / 2) ** achatado if j < aneis else 0.0
        y = altura * math.sin(s * math.pi / 2)
        linhas.append([c + (raios[0] * f * math.cos(2 * math.pi * k / n), y, raios[1] * f * math.sin(2 * math.pi * k / n))
                       for k in range(n)])
    meio = aplicar(c + (0, altura * 0.35, 0))
    for j in range(aneis):
        A, B = linhas[j], linhas[j + 1]
        for k in range(n):
            k2 = (k + 1) % n
            if j == aneis - 1:
                motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (A[k], A[k2], B[k])], amostra, meio)
            else:
                motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (A[k], A[k2], B[k2])], amostra, meio)
                motor.adicionar(saida, [(aplicar(p), uv(p)) for p in (A[k], B[k2], B[k])], amostra, meio)


def tubo(saida, pts, amostra, n=5, ref=(0, 0, 1.0)):
    """Tubo low poly com textura de cor lisa: pts = [(centro no mundo, raio)]."""
    motor.tubo(saida, [(np.array(c, float), r, i / max(1, len(pts) - 1)) for i, (c, r) in enumerate(pts)],
               (0, TEX), np.array(ref, float), n=n, amostra=amostra)


def molde(saida, m, aplicar, amostra, amostra_tras, uv):
    V = [aplicar(v) for v in m['V']]
    for (a, b, c), s in zip(m['T'], m['S']):
        tri = [(V[i], uv(m['V'][i])) for i in (a, b, c)]
        saida.append((np.array([t[0] for t in tri]), np.array([t[1] for t in tri]),
                      amostra if s == 'carta' else amostra_tras))


def braco(saida, ombro, alvo, l1, l2, polo, raio, manga, pele, mao=1.15):
    """Braço de duas partes (IK de motor) com a mão fechada na ponta."""
    S, A = np.array(ombro, float), np.array(alvo, float)
    E, P = motor.ik(S, A, l1, l2, np.array(polo, float))
    tubo(saida, [(S - (E - S) * 0.05, raio), (E, raio * 0.92)], manga)
    tubo(saida, [(E - (P - E) * 0.08, raio * 0.92), (P, raio * 0.8)], manga)
    elipsoide(saida, P + (P - E) / np.linalg.norm(P - E) * raio * 0.9, (raio * mao,) * 3,
              lambda p: p, pele, lambda p: (8, 8), sub=0)
    return E, P


# ---------- render ----------

def camera(largura, altura, viewbox, origem, guinada=14.0, inclinacao=4.0, margem=1.0, centro=None):
    """Câmera que enquadra o viewBox do desenho no quadro (o desenho ocupa o quadro como no SVG)."""
    motor.LARG, motor.ALT = largura, altura
    cam = motor.Camera(guinada=guinada, inclinacao=inclinacao)
    x0, y0, w, h = viewbox
    cx, cy = centro or (x0 + w / 2, y0 + h / 2)
    p = lambda x, y: np.array([[x - origem[0], origem[1] - y, 0]])
    xa, _, _ = cam.bruto(p(x0, cy))
    xb, _, _ = cam.bruto(p(x0 + w, cy))
    cam.k = largura / float(xb[0] - xa[0]) * margem
    mx, my, _ = cam.bruto(p(cx, cy))
    cam.dx = largura / 2 - cam.k * float(mx[0])
    cam.dy = altura / 2 - cam.k * float(my[0])
    return cam


def desenhar(tris, cam, texs, efeitos=()):
    """Um quadro: triângulos (motor.rasterizar), efeitos 2D por cima e o dither."""
    cor_ = np.zeros((motor.ALT, motor.LARG, 3))
    alfa = np.zeros((motor.ALT, motor.LARG))
    zbuf = np.full((motor.ALT, motor.LARG), np.inf)
    motor.rasterizar(tris, cam, texs, None, cor_, alfa, zbuf)
    if efeitos:
        im = Image.new('RGBA', (motor.LARG, motor.ALT), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for ef in efeitos:
            ef(d, cam)
        ef = np.array(im)
        tem = ef[..., 3] > 0
        cor_[tem] = ef[tem][:, :3]
        alfa[tem] = 255
    return motor.dither(cor_, alfa)


def projetar(cam, p):
    sx, sy, _ = cam.projetar(np.array([p], float))
    return float(sx[0]), float(sy[0])


def brilho(p, r, origem=None):
    """Estrelinha de quatro pontas (efeito 2D) no ponto p do mundo."""
    def ef(d, cam):
        if r > 0.5:
            x, y = projetar(cam, p)
            motor.estrela(d, x, y, abs(projetar(cam, p + np.array([r, 0, 0]))[0] - x), pontas=4)
    return ef


def tracos(linhas, cor_=(26, 26, 26), largura=2):
    """Riscos 2D (bufos de bronca): linhas = [(p1, p2)] no mundo."""
    def ef(d, cam):
        for a, b in linhas:
            d.line((*projetar(cam, a), *projetar(cam, b)), fill=cor_, width=largura)
    return ef


def salvar(quadros, caminho, atraso):
    motor.ATRASO = atraso
    motor.salvar(quadros, webp=caminho)


# ---------- rivais ----------

def suave(t):
    return t * t * (3 - 2 * t)


def onda(t, voltas=1.0, fase=0.0):
    return math.sin(2 * math.pi * (t * voltas + fase))


def piscar_svg(elems, olhos, raio=10):
    """O desenho com os olhos fechados: tira os olhos (elipses ou círculos brancos, pupilas e pálpebras) e põe
    um risco no lugar de cada um."""
    fora = []
    for e in elems:
        a = e['a']
        if e['tag'] in ('ellipse', 'circle'):
            cx, cy = float(a['cx']), float(a['cy'])
            if any(abs(cx - ox) <= raio + 2 and abs(cy - oy) <= raio + 2 for ox, oy in olhos) \
                    and a.get('fill') in ('#fff', '#FFFFFF', '#1A1A1A'):
                continue
        if e['tag'] == 'path' and a.get('stroke-width') in ('0', '3.2'):
            m = re.match(r'M([\d.]+),([\d.]+)', a.get('d', ''))
            if m and any(abs(float(m.group(1)) + 11 - ox) < 6 and abs(float(m.group(2)) - oy) < 6 for ox, oy in olhos):
                continue
        fora.append(e)
    for ox, oy in olhos:
        fora.append(dict(tag='path', a={'d': f'M{ox - raio},{oy + 1} Q{ox},{oy + raio / 2} {ox + raio},{oy + 1}',
                                        'fill': 'none', 'stroke': '#1A1A1A', 'stroke-width': f'{raio * 0.35:.1f}'}, t=''))
    return fora


def numeros(d):
    v = [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', d)]
    return list(zip(v[::2], v[1::2]))


def classificar(elems):
    """Separa o desenho de um rival nas partes do modelo 3D, pela forma e pela cor de cada elemento."""
    p = {k: [] for k in ('torso', 'orelhas', 'brincos', 'coque', 'cabeca', 'aba', 'copa', 'palito', 'lapis', 'braco',
                         'mao', 'brilhos', 'baloes', 'suor', 'bronca', 'palito_caido')}
    fase, chapeu = 'torso', False
    for e in elems:
        a, tag = e['a'], e['tag']
        fill, stroke, sw = a.get('fill', ''), a.get('stroke', ''), a.get('stroke-width', '')
        rx, ry = a.get('rx'), a.get('ry')
        if e['t']:   # o chapéu (o único grupo com transform)
            p['aba' if tag == 'ellipse' else 'copa'].append(e)
            chapeu = True
        elif tag == 'ellipse' and (rx, ry) in (('11', '17'), ('12', '18')):
            p['orelhas'].append(e)
            fase = 'cabeca'
        elif fase == 'torso' and tag == 'ellipse' and fill == '#C9C9C9':
            p['coque'].append(e)
            fase = 'coque'
        elif fase == 'coque' and tag == 'path' and sw == '2':
            p['coque'].append(e)
        elif fase == 'torso':
            p['torso'].append(e)
        elif tag == 'ellipse' and fill == '#FFC93C':
            p['brincos'].append(e)
        elif tag == 'path' and sw in ('34', '36', '28', '30'):
            p['braco'].append(e)
        elif (tag == 'ellipse' and (rx, ry) == ('19', '17')) or sw == '2.2':
            p['mao'].append(e)
        elif fill == '#FFC93C':
            p['brilhos'].append(e)
        elif tag == 'ellipse' and fill == '#fff' and rx == ry and float(a['cx']) > 270:
            p['baloes'].append(e)
        elif fill == '#8FD3F4':
            p['suor'].append(e)
        elif stroke == '#E8C98A' or (sw == '1.2' and not p['lapis'] and stroke == '#1A1A1A' and 'M214' in a.get('d', '')) \
                or (sw == '1.2' and chapeu):
            p['palito_caido' if chapeu else 'palito'].append(e)
        elif stroke == '#FFC93C' or (sw == '1.2' and p['lapis']) or (fill == '#E8C98A' and p['lapis']):
            p['lapis'].append(e)
        elif tag == 'path' and re.match(r'M2[4-9]\d,\d+ q', a.get('d', '')):
            p['bronca'].append(e)
        else:
            p['cabeca'].append(e)
    return p


RIVAIS = {
    'seu-ze': dict(
        pele='#B87A4B', nuca='#3A2618', manga='#F4C430', olhos=[(174, 168), (226, 168)],
        cabeca=dict(centro=(200, 168), raios=(66, 79, 58), caixa=(116, 84, 168)),
        copa=dict(base=(200, 110), raios=(62, 50), altura=56)),
    'dona-cida': dict(
        pele='#D9A27A', nuca='#B9B9B9', manga='#F6E7C8', olhos=[(174, 171), (226, 171)],
        cabeca=dict(centro=(200, 168), raios=(69, 79, 58), caixa=(116, 84, 168)),
        coque=dict(centro=(200, 76), raios=(34, 27, 28))),
}
EXPRESSOES = ('neutro', 'pensando', 'comemorando', 'frustrado')
ORIGEM_RIVAL = (200, 200)
N_RIVAL, ATRASO_RIVAL = 30, 7
AREA_RIVAL = 2500        # a partir desta área, a forma do desenho perde o contorno preto


def preparar_rival(nome):
    """Partes, texturas e moldes do rival a partir dos quatro desenhos dele."""
    cfg = RIVAIS[nome]
    vb = None
    desenhos = {}
    for expr in EXPRESSOES:
        with open(os.path.join(RAIZ, 'img', 'rivais', f'{nome}-{expr}.svg')) as f:
            vb, elems = ler_svg(f.read())
        desenhos[expr] = classificar(elems)
    base = desenhos['neutro']
    texs = {}
    # tronco (igual em todas as expressões): o molde inflado do contorno, estendido abaixo do quadro
    tronco = camada(sem_contorno(base['torso'], AREA_RIVAL), vb)
    corte = int(398 * ESCALA_SVG)
    tronco = np.vstack([tronco, np.repeat(tronco[corte - 1:corte], 40 * ESCALA_SVG, axis=0)])
    vb_tronco = [0, 0, 400, 440]
    texs['tronco'] = textura(tronco, vb_tronco, (30, 210, 340))
    texs['tronco-tras'] = texs['tronco'] * 0.8
    m_tronco = motor.molde(dict(pelve=ORIGEM_RIVAL), mascara(tronco, vb_tronco), 28, 8, 0.42, -6.0, 'tronco')
    # cabeça: uma textura por expressão (e o neutro piscando)
    c = cfg['cabeca']
    for expr in EXPRESSOES:
        texs[f'rosto-{expr}'] = textura(camada(sem_contorno(desenhos[expr]['cabeca'], AREA_RIVAL), vb), vb, c['caixa'])
    piscando = piscar_svg(sem_contorno(base['cabeca'], AREA_RIVAL), cfg['olhos'])
    texs['rosto-piscando'] = textura(camada(piscando, vb), vb, c['caixa'])
    texs['nuca'] = cor_lisa(cfg['nuca'])
    texs['pele'] = cor_lisa(cfg['pele'])
    texs['manga'] = cor_lisa(cfg['manga'])
    if base['orelhas']:
        texs['orelha'] = cor_lisa(cfg['pele'])
    if 'copa' in cfg:
        texs['aba'] = textura(camada(sem_contorno(base['aba'], AREA_RIVAL), vb, sem_transform=True), vb, (90, 80, 220))
        # (sem o vinco do topo: esticado na copa pela projeção de frente, vira uma mancha)
        copa = [e for e in base['copa'] if e['a'].get('fill') != 'none']
        texs['copa'] = textura(camada(sem_contorno(copa, AREA_RIVAL), vb, sem_transform=True), vb, (120, 40, 160))
    if 'coque' in cfg:
        texs['coque'] = textura(camada(sem_contorno(base['coque'], AREA_RIVAL), vb), vb, (160, 46, 80))
    for k, c_ in (('palito', '#E8C98A'), ('lapis', '#FFC93C'), ('ponta', '#E8C98A'), ('brinco', '#FFC93C'),
                  ('balao', '#FFFFFF'), ('suor', '#8FD3F4')):
        texs[k] = cor_lisa(c_)
    return dict(cfg=cfg, vb=vb, desenhos=desenhos, texs=texs, tronco=m_tronco)


def angulo_chapeu(elems):
    m = re.search(r'rotate\((-?[\d.]+)', elems[0]['t']) if elems else None
    return float(m.group(1)) if m else 0.0


def mundo(x, y, z=0.0):
    return np.array([x - ORIGEM_RIVAL[0], ORIGEM_RIVAL[1] - y, z], float)


def cena_rival(r, expr, t):
    """Triângulos e efeitos 2D de um quadro do rival na expressão, no instante t (0 a 1, em loop)."""
    cfg, d, texs = r['cfg'], r['desenhos'][expr], r['texs']
    tris, efeitos = [], []
    ob = lambda nome: ('obj', nome)
    # respiração e o jeito de cada expressão
    respira = 1.2 * onda(t)
    cab = dict(rx=0.0, ry=5 * onda(t), rz=2 * onda(t, 1, 0.25), mover=(0, 1.5 * onda(t, 2), 0))
    if expr == 'pensando':
        cab = dict(rx=-4 + 1.5 * onda(t), ry=8, rz=-5 + 2 * onda(t), mover=(0, 0, 0))
    elif expr == 'comemorando':
        cab = dict(rx=5 * onda(t, 2), ry=-4, rz=3 * onda(t, 1), mover=(0, 3 * abs(onda(t, 2)), 0))
    elif expr == 'frustrado':
        cab = dict(rx=4, ry=9 * onda(t, 2 if 'copa' in cfg else 1), rz=-2, mover=(0, -2, 0))
    elif expr == 'olhar':    # só no duelo (animar-duelo.py): a Dona Cida espia por cima dos óculos
        cab = dict(rx=11 + 1.5 * onda(t), ry=-3, rz=-3, mover=(0, -3, 0))
    o_tronco = osso(mover=(0, respira, 0))
    o_cab = osso(cab['rx'], cab['ry'], cab['rz'], pivo=mundo(200, 250), mover=cab['mover'], pai=o_tronco)
    # tronco
    uv_tronco = planar(ORIGEM_RIVAL, (30, 210, 340))
    molde(tris, r['tronco'], o_tronco, ob('tronco'), ob('tronco-tras'), uv_tronco)
    # cabeça, orelhas, brincos
    c = cfg['cabeca']
    rosto = 'rosto-piscando' if expr == 'neutro' and 0.80 <= t < 0.87 else f'rosto-{expr}'
    elipsoide(tris, mundo(*c['centro']), c['raios'], o_cab, ob(rosto), planar(ORIGEM_RIVAL, c['caixa']),
              amostra_tras=ob('nuca'))
    for e in d['orelhas']:
        a = e['a']
        elipsoide(tris, mundo(float(a['cx']), float(a['cy']), -4), (float(a['rx']), float(a['ry']), 9), o_cab,
                  ob('orelha'), lambda p: (8, 8), sub=0)
    for e in d['brincos']:
        a = e['a']
        elipsoide(tris, mundo(float(a['cx']), float(a['cy']), 4), (5, 5, 5), o_cab, ob('brinco'), lambda p: (8, 8),
                  sub=0)
    # chapéu (Seu Zé) ou coque (Dona Cida)
    if 'copa' in cfg:
        ang = -angulo_chapeu(d['aba'])
        pulo = 4 * abs(onda(t, 2)) if expr == 'comemorando' else 0.0
        o_ch = osso(rx=9, rz=ang, pivo=mundo(200, 110), mover=(0, pulo, 0), pai=o_cab)
        disco(tris, mundo(200, 112), (98, 80), 5, o_ch, ob('aba'), planar(ORIGEM_RIVAL, (90, 80, 220)), n=14)
        k = cfg['copa']
        domo(tris, mundo(*k['base']), k['raios'], k['altura'], o_ch, ob('copa'), planar(ORIGEM_RIVAL, (120, 40, 160)))
    if 'coque' in cfg:
        k = cfg['coque']
        elipsoide(tris, mundo(*k['centro'], -16), k['raios'], o_cab, ob('coque'), planar(ORIGEM_RIVAL, (160, 46, 80)))
    # palito na boca (balança) e lápis atrás da orelha
    if d['palito']:
        (x1, y1), (x2, y2) = numeros(d['palito'][0]['a']['d'])[:2]
        base_p = mundo(x1, y1, 44)
        o_p = osso(rz=10 * onda(t, 2), pivo=base_p, pai=o_cab)
        tubo(tris, [(o_p(base_p), 2.6), (o_p(mundo(x2, y2, 50)), 2.2)], ob('palito'), n=4)
    if d['lapis']:
        (x1, y1), (x2, y2) = numeros(d['lapis'][0]['a']['d'])[:2]
        a1, a2 = mundo(x1, y1, 16), mundo(x2, y2, 4)
        tubo(tris, [(o_cab(a1), 3.6), (o_cab(a2), 3.6)], ob('lapis'), n=5)
        ponta = a2 + (a2 - a1) / np.linalg.norm(a2 - a1) * 10
        tubo(tris, [(o_cab(a2), 3.6), (o_cab(ponta), 0)], ob('ponta'), n=5)
    if d['palito_caido']:
        (x1, y1), (x2, y2) = numeros(d['palito_caido'][0]['a']['d'])[:2]
        tubo(tris, [(o_tronco(mundo(x1, y1, 72)), 2.4), (o_tronco(mundo(x2, y2, 66)), 2.2)], ob('palito'), n=4)
    # braço: o ombro fica fora do quadro, embaixo; a mão vai para onde o desenho pôs
    if d['braco']:
        pts = numeros(d['braco'][0]['a']['d'])
        larg = max(float(e['a']['stroke-width']) for e in d['braco'])
        manga = next(e['a']['stroke'] for e in d['braco'] if e['a']['stroke'] != '#1A1A1A')
        texs['manga'] = cor_lisa(manga)
        mao = d['mao'][0]['a']
        z_mao = {'pensando': 64, 'frustrado': 58}.get(expr, 26)
        S = mundo(pts[0][0], pts[0][1] + 24, 20)
        E0 = mundo(*pts[1], 26)
        P0 = mundo(float(mao['cx']), float(mao['cy']), z_mao)
        l1, l2 = np.linalg.norm(E0 - S) * 1.02, np.linalg.norm(P0 - E0)
        alvo = P0.copy()
        if expr == 'comemorando':
            alvo += (0, -22 * (0.5 + 0.5 * onda(t, 2)), 0)
        elif expr == 'pensando':
            alvo += (3 * onda(t, 3), 2 * onda(t, 3, 0.25), 0)
            alvo = o_cab(alvo)
        elif expr == 'frustrado':
            alvo = o_cab(alvo + (0, 0, 0))
        polo = E0 - (S + P0) / 2
        braco(tris, o_tronco(S), alvo, l1, l2, polo, larg / 2 - 1, ob('manga'), ob('pele'),
              mao=float(mao['rx']) / (larg / 2 - 1))
    # balões de pensamento, gotas de suor, brilhos e bufos
    for i, e in enumerate(d['baloes']):
        a = e['a']
        s = 0.85 + 0.15 * onda(t, 1, i / 3)
        rr = float(a['rx']) * s
        elipsoide(tris, mundo(float(a['cx']), float(a['cy']) - 3 * onda(t, 1, i / 3), 30), (rr, rr, rr),
                  lambda p: p, ob('balao'), lambda p: (8, 8), sub=1 if rr > 8 else 0)
    for i, e in enumerate(d['suor']):
        pts = numeros(e['a']['d'])
        x, y = pts[0]
        fase_ = (t * 2 + i * 0.5) % 1
        y += 6 + 26 * fase_
        s = 1.0 - 0.6 * fase_
        elipsoide(tris, mundo(x, y, 50), (7 * s, 10 * s, 6 * s), o_cab, ob('suor'), lambda p: (8, 8), sub=0)
    for i, e in enumerate(d['brilhos']):
        pts = numeros(e['a']['d'])
        (x, y), (cx, cy) = pts[:2]   # a ponta de cima e o centro da estrelinha
        efeitos.append(brilho(mundo(cx, cy, 20), (cy - y) * (1.2 + 0.4 * onda(t, 2, i / 3))))
    if d['bronca'] and onda(t, 4) > -0.3:
        linhas = []
        for e in d['bronca']:
            (x, y), (dx, dy) = numeros(e['a']['d'])[:2]
            linhas.append((o_cab(mundo(x, y, 30)), o_cab(mundo(x + dx + 4, y + dy, 30))))
        efeitos.append(tracos(linhas, largura=2))
    return tris, efeitos


def gerar_rival(nome, so=None):
    r = preparar_rival(nome)
    saidas = {}
    for expr in so or EXPRESSOES:
        cam = camera(160, 160, r['vb'], ORIGEM_RIVAL, margem=0.95)
        quadros = []
        for i in range(N_RIVAL):
            tris, efeitos = cena_rival(r, expr, i / N_RIVAL)
            quadros.append(desenhar(tris, cam, r['texs'] | {'obj': r['texs']}, efeitos))
        caminho = os.path.join(SAIDA_RIVAIS, f'{nome}-{expr}.webp')
        salvar(quadros, caminho, ATRASO_RIVAL)
        saidas[expr] = caminho
    return saidas


# ---------- narradores (Agrião Bueno e Tião da Xepa) ----------

def curva_q(p0, p1, p2, n=4):
    """Pontos de uma curva quadrática (como o Q do SVG)."""
    return [tuple((1 - s) ** 2 * np.array(p0) + 2 * (1 - s) * s * np.array(p1) + s * s * np.array(p2))
            for s in np.linspace(0, 1, n + 1)]


NARRADORES = {
    # o narrador: cabeça de agrião (folhas em volta), fone com microfone, terno; aponta o dedo quando fala
    'narrador': dict(origem=(60, 96), olhos=[(49, 55), (71, 55)], raio_olho=6.5,
                     cabeca=dict(centro=(60, 60), raios=(29, 29, 24), caixa=(28, 28, 64)),
                     pele='#9BD16A', manga='#2B3A55', pescoco='#7FBF4D', folhas='#3F8E3A',
                     ombro=(90, 108), gesto=(-16, 10)),
    # o comentarista: chapéu de palha, bigode, regata; leva o pastel à boca quando fala
    'comentarista': dict(origem=(60, 96), olhos=[(50, 59), (70, 58)], raio_olho=7,
                         cabeca=dict(centro=(60, 63), raios=(28, 29, 23), caixa=(29, 31, 64)),
                         pele='#C68A5E', manga='#C68A5E', pescoco='#C68A5E',
                         ombro=(24, 124), gesto=(0, 24)),
}
ESTADOS = ('parado', 'falando')
N_NARRADOR, ATRASO_NARRADOR = 18, 7
AREA_NARRADOR = 500
BOCA_FALANDO = (0, 1, 2, 1, 0, 2, 1, 2, 0)   # aberturas da boca ao longo da volta


def partes_narrador(elems):
    p = {k: [] for k in ('corpo', 'braco', 'cabeca', 'boca', 'folhas', 'fone', 'microfone', 'pescoco', 'orelhas',
                         'copa', 'aba', 'pastel', 'mao')}
    for e in elems:
        a, cl = e['a'], e['classes']
        d = a.get('d', '')
        if 'p-corpo' in cl:
            p['corpo'].append(e)
        elif 'p-braco' in cl:
            if d.startswith('M8 86') or d.startswith('M12 84'):
                p['pastel'].append(e)
            elif e['tag'] == 'circle' or d.startswith('M99 78'):
                p['mao'].append(e)
            else:
                p['braco'].append(e)
        elif 'p-boca' in cl:
            p['boca'].append(e)
        elif d.startswith('M52 8'):
            p['pescoco'].append(e)
        elif e['tag'] == 'circle' and a.get('fill') in ('#3F8E3A', '#6DB34A'):
            p['folhas'].append(e)
        elif e['tag'] == 'rect' or d.startswith('M33 44'):
            p['fone'].append(e)
        elif d.startswith('M30 64') or (e['tag'] == 'circle' and a.get('cx') == '44'):
            p['microfone'].append(e)
        elif e['tag'] == 'ellipse' and a.get('cx') in ('31', '89'):
            p['orelhas'].append(e)
        elif d.startswith('M37 44') or d.startswith('M37 38'):
            p['copa'].append(e)
        elif d.startswith('M20 46'):
            p['aba'].append(e)
        else:
            p['cabeca'].append(e)
    return p


def boca_aberta(elems, s, y=74):
    """A boca (p-boca) achatada em y como no CSS antigo: s = 0.3 (fechada) a 1.05 (aberta)."""
    return [dict(e, t=f'translate(0 {y}) scale(1 {s}) translate(0 {-y})') for e in elems]


ABERTURAS = (0.3, 0.68, 1.05)


def preparar_narrador(nome):
    cfg = NARRADORES[nome]
    with open(os.path.join(RAIZ, 'img', 'narradores', f'{nome}.svg')) as f:
        vb, elems = ler_svg(f.read())
    d = partes_narrador(elems)
    texs = {}
    # tronco: o molde do contorno, estendido abaixo do quadro
    corpo = camada(sem_contorno(d['corpo'], AREA_NARRADOR), vb)
    corte = int(129 * ESCALA_SVG)
    corpo = np.vstack([corpo[:corte], np.repeat(corpo[corte - 1:corte], 30 * ESCALA_SVG, axis=0)])
    vb_c = [0, 0, 120, 159]
    texs['tronco'] = textura(corpo, vb_c, (0, 80, 120))
    texs['tronco-tras'] = texs['tronco'] * 0.8
    m_tronco = motor.molde(dict(pelve=cfg['origem']), mascara(corpo, vb_c), 22, 5, 0.42, -4.0, 'tronco')
    # rosto: a boca em três aberturas, e piscando
    c = cfg['cabeca']
    # (olhos com o traço mais fino: com 64 px, o contorno grosso do desenho engole o branco)
    cabeca = [dict(e, a=dict(e['a'], **{'stroke-width': '1.6'})) if e['a'].get('fill') == '#fff' else e
              for e in sem_contorno(d['cabeca'], AREA_NARRADOR)]
    for i, s in enumerate(ABERTURAS):
        texs[f'rosto-{i}'] = textura(camada(cabeca + boca_aberta(d['boca'], s), vb), vb, c['caixa'])
    texs['rosto-piscando'] = textura(camada(piscar_svg(cabeca, cfg['olhos'], cfg['raio_olho'])
                                            + boca_aberta(d['boca'], ABERTURAS[0]), vb), vb, c['caixa'])
    texs['nuca'] = texs['rosto-0'] * 0.82
    for k in ('pele', 'manga', 'pescoco'):
        texs[k] = cor_lisa(cfg[k])
    texs['folha'] = cor_lisa(cfg.get('folhas', '#3F8E3A'))
    texs['folha-clara'] = cor_lisa('#529F40')
    texs['folha-fundo'] = cor_lisa('#2F7330')
    texs['fone'] = cor_lisa('#1A1A1A')
    if d['copa']:
        texs['copa'] = textura(camada(sem_contorno(d['copa'], AREA_NARRADOR), vb), vb, (30, 10, 60))
        texs['aba'] = cor_lisa('#E7D2A8')
    m_pastel = None
    if d['pastel']:
        pastel = camada(sem_contorno(d['pastel'], AREA_NARRADOR), vb)
        texs['pastel'] = textura(pastel, vb, (4, 60, 38))
        texs['pastel-tras'] = texs['pastel'] * 0.85
        m_pastel = motor.molde(dict(pelve=cfg['origem']), mascara(pastel, vb), 12, 2, 0.5, 14.0, 'pastel')
    return dict(cfg=cfg, vb=vb, d=d, texs=texs, tronco=m_tronco, pastel=m_pastel)


def cena_narrador(n, estado, t):
    cfg, d = n['cfg'], n['d']
    O = cfg['origem']
    w = lambda x, y, z=0.0: np.array([x - O[0], O[1] - y, z], float)
    ob = lambda nome: ('obj', nome)
    tris = []
    falando = estado == 'falando'
    if falando:
        pula = 2.5 * abs(onda(t, 2))
        cab = dict(rz=-5 * onda(t, 1), ry=6 * onda(t, 1, 0.25), rx=2 * onda(t, 2))
        g0, g1 = cfg['gesto']
        if nome_de(cfg) == 'comentarista':   # leva o pastel à boca e volta (parado um pouco embaixo)
            s = max(0.0, onda(t, 1, -0.25))
            gesto = g0 + (g1 - g0) * s
        else:
            gesto = g0 + (g1 - g0) * (0.5 + 0.5 * onda(t, 2))
        abertura = BOCA_FALANDO[int(t * len(BOCA_FALANDO)) % len(BOCA_FALANDO)]
    else:
        pula = 0.6 * onda(t)
        cab = dict(rz=2 * onda(t, 1), ry=-4 * onda(t, 1, 0.25), rx=0)
        gesto, abertura = 0.0, 0
    o_corpo = osso(mover=(0, pula, 0))
    o_cab = osso(cab['rx'], cab['ry'], cab['rz'], pivo=w(60, 96), pai=o_corpo)
    molde(tris, n['tronco'], o_corpo, ob('tronco'), ob('tronco-tras'), planar(O, (0, 80, 120)))
    # pescoço
    tubo(tris, [(o_corpo(w(60, 100, 0)), 8), (o_corpo(w(60, 80, 0)), 8)], ob('pescoco'), n=6)
    # cabeça
    c = cfg['cabeca']
    rosto = 'rosto-piscando' if not falando and 0.78 <= t < 0.86 else f'rosto-{abertura}'
    elipsoide(tris, w(*c['centro']), c['raios'], o_cab, ob(rosto), planar(O, c['caixa']), amostra_tras=ob('nuca'))
    for e in d['orelhas']:
        a = e['a']
        elipsoide(tris, w(float(a['cx']), float(a['cy']), -2), (float(a['rx']), float(a['ry']), 4), o_cab, ob('pele'),
                  lambda p: (8, 8), sub=0)
    # folhas de agrião em volta da cabeça, com um fundo verde-escuro entre elas e o rosto
    if d['folhas']:
        elipsoide(tris, w(60, 50, -8), (30, 28, 22), o_cab, ob('folha-fundo'), lambda p: (8, 8))
    for i, e in enumerate(d['folhas']):
        a = e['a']
        r = float(a['r'])
        if r < 5:
            continue
        cx, cy = float(a['cx']), float(a['cy'])
        z = -6 - (60 - cy) * 0.1
        elipsoide(tris, w(cx, cy, z), (r, r, r * 0.8), o_cab, ob('folha-clara' if i in (2, 3, 6) else 'folha'), lambda p: (8, 8), sub=0)
    # fone (arco sobre a cabeça e conchas) e microfone
    if d['fone']:
        arco = curva_q((33, 44), (35, 22), (60, 21), 3)[:-1] + curva_q((60, 21), (85, 22), (87, 44), 3)
        pts = [(o_cab(w(x, y, 2)), 2.2) for x, y in arco]
        tubo(tris, pts[:4], ob('fone'), n=4)
        tubo(tris, pts[3:], ob('fone'), n=4)
        for e in d['fone']:
            if e['tag'] == 'rect':
                a = e['a']
                x, y, lw, lh = (float(a[k]) for k in ('x', 'y', 'width', 'height'))
                motor.caixa(tris, o_cab(w(x + lw / 2, y + lh / 2, 0)), [o_cab.R @ v for v in np.eye(3)],
                            (lw / 2 + 1, lh / 2, 7), (0, TEX), amostra=ob('fone'))
    if d['microfone']:
        haste = [(o_cab(w(x, y, z)), 1.6) for (x, y), z in zip(curva_q((30, 64), (31, 80), (42, 80), 3), (2, 8, 14, 18))]
        tubo(tris, haste, ob('fone'), n=4)
        elipsoide(tris, w(44, 80, 19), (4.5, 4.5, 4.5), o_cab, ob('fone'), lambda p: (8, 8), sub=0)
    # chapéu de palha (Tião)
    if d['copa']:
        o_ch = osso(rx=5, pivo=w(60, 46), mover=(0, 2, 0), pai=o_cab)
        disco(tris, w(60, 46, 0), (41, 29), 3, o_ch, ob('aba'), lambda p: (8, 8), n=12)
        domo(tris, w(60, 45), (23, 20), 29, o_ch, ob('copa'), planar(O, (30, 10, 60)), n=9)
    # braço (gira em volta do ombro, como no CSS antigo) com a mão e o pastel
    o_br = osso(rz=-gesto, pivo=w(*cfg['ombro'], 6), pai=o_corpo)
    pts = numeros(d['braco'][0]['a']['d']) if d['braco'] else []
    if pts:
        (x0, y0), (cx_, cy_), (x1, y1) = pts[:3]
        curva = curva_q((x0, y0), (cx_, cy_), (x1, y1), 3)
        larg = max(float(e['a'].get('stroke-width', 3)) for e in d['braco'])
        tubo(tris, [(o_br(w(x, y, 8 + 3 * i)), larg / 2) for i, (x, y) in enumerate(curva)], ob('manga'), n=5)
    for e in d['mao']:
        a = e['a']
        if e['tag'] == 'circle':
            r = float(a['r'])
            sobe = 2.5 if n['pastel'] else 0.0   # a mão do Tião encosta no pastel
            elipsoide(tris, w(float(a['cx']), float(a['cy']) - sobe, 18), (r + 0.8, r + 0.8, r), o_br, ob('pele'), lambda p: (8, 8),
                      sub=0)
        else:   # o dedo apontando
            tubo(tris, [(o_br(w(102.5, 76, 18)), 3.2), (o_br(w(102.5, 63, 18)), 2.6)], ob('pele'), n=4)
    if n['pastel']:
        molde(tris, n['pastel'], o_br, ob('pastel'), ob('pastel-tras'), planar(O, (4, 60, 38)))
    return tris, []


def nome_de(cfg):
    return next(k for k, v in NARRADORES.items() if v is cfg)


def gerar_narrador(nome, so=None):
    n = preparar_narrador(nome)
    saidas = {}
    for estado in so or ESTADOS:
        cam = camera(180, 195, n['vb'], n['cfg']['origem'], guinada=12 if nome == 'narrador' else -12)
        quadros = []
        for i in range(N_NARRADOR):
            tris, efeitos = cena_narrador(n, estado, i / N_NARRADOR)
            quadros.append(desenhar(tris, cam, n['texs'] | {'obj': n['texs']}, efeitos))
        caminho = os.path.join(SAIDA_NARRADORES, f'{nome}-{estado}.webp')
        salvar(quadros, caminho, ATRASO_NARRADOR)
        saidas[estado] = caminho
    return saidas


# ---------- objetos da banca (cesta do empate, caixote do rival, balcão) ----------

MADEIRA, MADEIRA_ESC, VIME, VIME_ESC = '#B07040', '#6E4022', '#C99A55', '#8A5F2C'


def textura_madeira(c, semente, veios=9, nos=True):
    """Tábua de 64 px: veios ao longo de u e um ou dois nós (nos tampos, vistos de lado, os nós viram pontinhos: sem)."""
    al = np.random.default_rng(semente)
    v = np.arange(TEX)
    linha = np.interp(v, np.linspace(0, TEX, veios * 2), al.uniform(0.86, 1.08, veios * 2))
    t = np.repeat(linha[:, None], TEX, axis=1)
    for _ in range(veios):   # riscos curtos no sentido do veio
        y, x, n = al.integers(0, TEX), al.integers(0, TEX - 12), al.integers(12, 40)
        t[y, x:x + n] *= 0.80
    for _ in range(al.integers(1, 3) if nos else 0):
        cy, cx = al.integers(10, TEX - 10), al.integers(8, TEX - 8)
        yy, xx = np.mgrid[:TEX, :TEX]
        t[((yy - cy) / 4.5) ** 2 + ((xx - cx) / 2.2) ** 2 < 1] *= 0.68
    return np.clip(t[..., None] * np.array(motor.cor(c), float), 0, 255)


def textura_vime():
    """Trançado: fitas claras por cima e por baixo, em xadrez, com as frestas escuras."""
    claro, escuro = np.array(motor.cor(VIME), float), np.array(motor.cor(VIME_ESC), float)
    t = np.zeros((TEX, TEX, 3))
    for y in range(TEX):
        for x in range(TEX):
            cx, cy = x // 8, y // 8
            fx, fy = x % 8, y % 8
            deitada = (cx + cy) % 2 == 0
            a, b = (fy, fx) if deitada else (fx, fy)      # a: atravessa a fita; b: ao longo dela
            f = 1.12 - 0.055 * abs(b - 3.5) * 2 if deitada else 0.94 - 0.04 * abs(b - 3.5) * 2
            t[y, x] = escuro * 0.75 if a in (0, 7) else claro * f
    return np.clip(t, 0, 255)


class CameraReta(motor.Camera):
    """Câmera sem perspectiva (ortográfica), um pouco de cima: o trecho do balcão se repete sem emenda."""

    def __init__(self, inclinacao, escala=1.0):
        super().__init__(guinada=0, inclinacao=inclinacao)
        self.k = escala

    def bruto(self, p):
        d = np.atleast_2d(p) - self.pos
        return d @ self.r, -(d @ self.u), d @ self.f


def quadro_fixo(largura, altura, cam, tris, texs, ponto, pixel):
    """Desenha um quadro com o ponto do mundo no pixel dado (a câmera já tem a escala)."""
    motor.LARG, motor.ALT = largura, altura
    cam.dx = cam.dy = 0.0
    x, y, _ = cam.bruto(np.array([ponto], float))
    cam.dx, cam.dy = pixel[0] - cam.k * float(x[0]), pixel[1] - cam.k * float(y[0])
    return desenhar(tris, cam, {'obj': texs})


def escala_da_camera(cam):
    """Pixels por unidade do mundo na origem (para a câmera com perspectiva ficar 1:1)."""
    x, _, _ = cam.bruto(np.array([[-50.0, 0, 0], [50.0, 0, 0]]))
    cam.k = 100 / float(x[1] - x[0])
    return cam


def tabua(tris, centro, medidas, tex, faces='frente cima lados'):
    """Tábua com o veio no sentido mais comprido da face (as em pé giram a textura)."""
    motor.caixa(tris, np.array(centro, float), np.eye(3), [m / 2 for m in medidas], (0, TEX), amostra=('obj', tex),
                faces=faces)


def salvar_parado(quadro, caminho):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    Image.fromarray(quadro, 'RGBA').save(caminho, lossless=True, method=6)


def gerar_cesta():
    """Cesta de vime em duas camadas do mesmo quadro: o fundo (a parede de dentro e a borda de trás), que o jogo põe
    atrás das cartas do monte, e a frente (a parede de fora, a borda da frente e a alça), por cima delas."""
    texs = dict(vime=textura_vime(), borda=textura_madeira('#E0B873', 3), alca=textura_madeira('#A7793A', 5))
    texs['dentro'] = texs['vime'] * 0.5
    n, aneis = 16, ((0, 58, 36), (-26, 66, 41), (-54, 77, 47), (-80, 84, 51))   # (y de cima para baixo é -), raios
    aneis = [(y, rx, rz) for (y, _, _), (_, rx, rz) in zip(aneis, reversed(aneis))]
    P = lambda j, k: np.array([aneis[j][1] * math.cos(2 * math.pi * k / n), aneis[j][0],
                               aneis[j][2] * math.sin(2 * math.pi * k / n)])
    fora, dentro = [], []
    for j in range(len(aneis) - 1):
        for k in range(n):
            q = [P(j, k), P(j, k + 1), P(j + 1, k + 1), P(j + 1, k)]
            u0, v0 = (k % 4) * 16, j * 21
            uv = [(u0, v0), (u0 + 15.9, v0), (u0 + 15.9, v0 + 20.9), (u0, v0 + 20.9)]
            meio = np.mean(q, axis=0)
            eixo = np.array([0, meio[1], 0])
            for a, b, c in ((0, 1, 2), (0, 2, 3)):
                tri = [(q[i], uv[i]) for i in (a, b, c)]
                motor.adicionar(fora, tri, ('obj', 'vime'), eixo)
                motor.adicionar(dentro, tri, ('obj', 'dentro'), meio + (meio - eixo))
    borda = lambda k0, k1: [(P(0, k), 5.0) for k in range(k0, k1 + 1)]
    frente, fundo = list(fora), list(dentro)
    tubo(frente, borda(0, n // 2), ('obj', 'borda'), n=5, ref=(0, 1, 0))        # z > 0: a metade da frente
    tubo(fundo, borda(n // 2, n), ('obj', 'borda'), n=5, ref=(0, 1, 0))
    arco = [np.array([80 * math.cos(a), -2 + 80 * math.sin(a), 0]) for a in np.linspace(0, math.pi, 11)]
    for a, b in zip(arco, arco[1:]):   # (trecho por trecho: cada um com a grossura certa no seu sentido)
        d = (b - a) * 0.08
        tubo(frente, [(a - d, 4.8), (b + d, 4.8)], ('obj', 'alca'), n=6)
    for parte, tris in (('fundo', fundo), ('frente', frente)):
        cam = escala_da_camera(motor.Camera(guinada=0, inclinacao=19))
        q = quadro_fixo(190, 184, cam, tris, texs, (0, -80, 0), (95, 162))
        salvar_parado(q, os.path.join(SAIDA_FEIRA, f'cesta-{parte}.webp'))


def gerar_caixote():
    """Caixote de feira virado de boca para baixo: tampo de ripas (onde a carta do rival fica em pé) e, na frente,
    três ripas deitadas entre os cantos."""
    cores = ('#B87745', '#A96A3B', '#BF8150', '#A4663A')
    texs = {f'ripa{i}': textura_madeira(c, 20 + i) for i, c in enumerate(cores)}
    texs |= {f'tampo{i}': textura_madeira(c, 24 + i, veios=4, nos=False) for i, c in enumerate(cores)}
    texs['canto'] = textura_madeira('#7A4A28', 31)
    texs['sombra'] = cor_lisa('#3A2214')
    tris = []
    L, A, P = 320.0, 58.0, 84.0      # largura, altura e profundidade
    tabua(tris, (0, -A / 2 - 2, 0), (L - 8, A - 4, P - 8), 'sombra')           # o escuro entre as ripas
    for i in range(3):               # tampo
        z = -P / 2 + P / 3 * (i + 0.5)
        tabua(tris, (0, 0, z), (L, 6, P / 3 - 8), f'tampo{i}')
    for i in range(3):               # frente
        tabua(tris, (0, -12 - 18.5 * i, P / 2 - 1), (L - 4, 15, 4), f'ripa{(i + 1) % 4}')
    for lado in (-1, 1):             # cantos, por cima das ripas
        tabua(tris, (lado * (L / 2 - 16), -A / 2 - 2, P / 2 + 2), (18, A - 4, 4), 'canto')
    cam = escala_da_camera(motor.Camera(guinada=0, inclinacao=24))
    q = quadro_fixo(336, 96, cam, tris, texs, (0, 0, 0), (168, 24))
    salvar_parado(q, os.path.join(SAIDA_FEIRA, 'caixote.webp'))


def gerar_balcao():
    """Um trecho do balcão que se repete na horizontal: o tampo (onde os mascotes pisam) e a frente de tábuas em pé."""
    texs = {f'tampo{i}': textura_madeira(c, 40 + i, veios=4, nos=False) for i, c in enumerate(('#C08350', '#B4773F', '#BC7D49'))}
    texs |= {f'frente{i}': np.swapaxes(textura_madeira(c, 50 + i), 0, 1)
             for i, c in enumerate(('#A5673A', '#97592F', '#AC6E40', '#9D6035'))}
    texs['beira'] = textura_madeira('#8A5330', 60)
    texs['sombra'] = cor_lisa('#3A2214')
    tris = []
    L, n = 384.0, 8                  # largura do trecho (= largura da imagem) e tábuas da frente
    for v in (-1, 0, 1):             # os vizinhos também, para a emenda ficar igual
        x0 = v * L
        tabua(tris, (x0 + L / 2, -60, -6), (L, 112, 4), 'sombra', 'frente')
        tabua(tris, (x0 + L / 2, 0, -42), (L, 2, 80), 'sombra', 'cima')          # o escuro entre as tábuas do tampo
        for i in range(3):           # tampo: três tábuas compridas, com as emendas desencontradas
            z = -66 + 24 * i
            corte = (L * 0.3, L * 0.75, L * 0.5)[i]
            tabua(tris, (x0 + corte - L / 4, 0, z), (L / 2 - 2, 8, 20), f'tampo{i}')
            tabua(tris, (x0 + corte + L / 4, 0, z), (L / 2 - 2, 8, 20), f'tampo{(i + 1) % 3}')
        tabua(tris, (x0 + L / 2, -8, 0), (L, 14, 8), 'beira', 'frente cima')
        for i in range(n):
            larg = L / n
            tabua(tris, (x0 + larg * (i + 0.5), -66, -2), (larg - 3, 104, 4), f'frente{(i * 3) % 4}')
    cam = CameraReta(inclinacao=24)
    q = quadro_fixo(int(L), 112, cam, tris, texs, (0, 4, -78), (0, 1))
    q[..., 3] = 255
    salvar_parado(q, os.path.join(SAIDA_FEIRA, 'balcao.webp'))


# ---------- cenário da mesa (lona, moldura, feltro) e o rádio ----------

def textura_pano(c, semente):
    """Pano de lona: trama fina, umas manchas bem leves e a costura clara perto das beiradas."""
    al = np.random.default_rng(semente)
    y, x = np.mgrid[:TEX, :TEX]
    t = 1 + 0.035 * ((x + y) % 2) - 0.035 * (y % 4 == 0)
    grosso = np.kron(al.uniform(0.94, 1.04, (8, 8)), np.ones((8, 8)))
    t = t * grosso
    for cx in (4, TEX - 5):   # pesponto
        t[(x == cx) & (y % 6 < 3)] *= 0.80
    return np.clip(t[..., None] * np.array(motor.cor(c), float), 0, 255)


def faixa_de_pano(tris, pontos, tex, x0, x1, n, onda_z, v=(0, TEX - 0.01)):
    """Uma tira de pano de x0 a x1 que desce por pontos = [(y, z)], com n gomos na largura (onda_z(i/n) = saliência)."""
    P = lambda i, j: np.array([x0 + (x1 - x0) * i / n, pontos[j][0], pontos[j][1] + onda_z(i / n, j)])
    m = len(pontos) - 1
    U = lambda i: (TEX - 0.01) * i / n
    V = lambda j: v[0] + (v[1] - v[0]) * j / m
    for j in range(m):
        for i in range(n):
            q = [(P(i, j), (U(i), V(j))), (P(i + 1, j), (U(i + 1), V(j))),
                 (P(i + 1, j + 1), (U(i + 1), V(j + 1))), (P(i, j + 1), (U(i), V(j + 1)))]
            atras = np.mean([a[0] for a in q], axis=0) - (0, 40, 60)
            for a, b, c in ((0, 1, 2), (0, 2, 3)):
                motor.adicionar(tris, (q[a], q[b], q[c]), ('obj', tex), atras)


def gerar_lona():
    """Um trecho da lona da barraca (quatro listras) que se repete na horizontal: o pano estufado que desce até a beira e,
    na frente, os gomos pendurados, cada um com a sua dobra."""
    texs = dict(vermelho=textura_pano('#D93A2B', 70), creme=textura_pano('#F2E0BC', 71))
    texs['vermelho-gomo'], texs['creme-gomo'] = texs['vermelho'] * 0.93, texs['creme'] * 0.93
    for k in ('vermelho-gomo', 'creme-gomo'):   # a sombra da beira em cima do gomo
        texs[k] = texs[k].copy()
        texs[k][:9] *= 0.62
    texs['beira-vermelho'], texs['beira-creme'] = cor_lisa('#B02C1F'), cor_lisa('#D9C08E')
    tris, listra = [], 56.0
    al = np.random.default_rng(7)
    dobra = al.uniform(0.75, 1.25, 4)
    for v in (-1, 0, 1):
        for i in range(4):
            x0 = (v * 4 + i) * listra
            c = ('vermelho', 'creme')[i % 2]
            f = dobra[i]
            # o pano: estufado no meio da listra, preso nas costuras
            faixa_de_pano(tris, [(66, -64), (34, -30), (4, 0)], c, x0, x0 + listra, 4,
                          lambda s, j, f=f: 13 * f * math.sin(math.pi * s) ** 0.8)
            # a beira dobrada
            faixa_de_pano(tris, [(7, 1), (-2, 3)], f'beira-{c}', x0, x0 + listra, 4,
                          lambda s, j, f=f: 13 * f * math.sin(math.pi * s) ** 0.8)
            # o gomo: meia-lua de sete pontas, com a barriga para a frente
            n = 6
            zg = lambda s, f=f: 9 * f * math.sin(math.pi * s) + 2.5 * math.sin(2 * math.pi * s + i)
            cima = [np.array([x0 + listra * k / n, 1, zg(k / n)]) for k in range(n + 1)]
            fundo = [np.array([x0 + listra * k / n, -3 - 24 * math.sin(math.pi * k / n) ** 0.62, zg(k / n) - 5])
                     for k in range(n + 1)]
            U = lambda k: (TEX - 0.01) * k / n
            Vy = lambda p: min(TEX - 0.01, (-1 - p[1]) / 28 * TEX)
            for k in range(n):
                q = [(cima[k], (U(k), 0)), (cima[k + 1], (U(k + 1), 0)), (fundo[k + 1], (U(k + 1), Vy(fundo[k + 1]))),
                     (fundo[k], (U(k), Vy(fundo[k])))]
                atras = np.mean([a[0] for a in q], axis=0) - (0, 0, 60)
                for a, b, d in ((0, 1, 2), (0, 2, 3)):
                    motor.adicionar(tris, (q[a], q[b], q[d]), ('obj', f'{c}-gomo'), atras)
    cam = CameraReta(inclinacao=8)
    q = quadro_fixo(224, 96, cam, tris, texs, (0, -27, 0), (0, 94))
    salvar_parado(q, os.path.join(SAIDA_FEIRA, 'lona.webp'))


def gerar_moldura():
    """A moldura de madeira da mesa, para o border-image: quatro tábuas chanfradas com os cantos em pé de mesa."""
    texs = {f'deitada{i}': textura_madeira(c, 80 + i, nos=i == 1) for i, c in enumerate(('#B07240', '#A5673A', '#BA7C49'))}
    texs |= {f'empe{i}': np.swapaxes(texs[f'deitada{i}'], 0, 1) for i in range(3)}
    texs['canto'] = textura_madeira('#8A5330', 84)
    texs['sombra'] = cor_lisa('#3A2214')
    tris, G, L = [], 16.0, 224.0      # grossura e lado do quadro

    def chanfrada(cx, cy, larg, alt, tex):
        """Tábua vista de frente, com as beiradas chanfradas (cada lado pega a luz de um jeito)."""
        c = 3.0
        fora = [(-larg / 2, -alt / 2), (larg / 2, -alt / 2), (larg / 2, alt / 2), (-larg / 2, alt / 2)]
        dentro = [(x - math.copysign(c, x), y - math.copysign(c, y)) for x, y in fora]
        uv = lambda x, y: ((x / larg + 0.5) * (TEX - 0.01), (0.5 - y / alt) * (TEX - 0.01))
        ponto = lambda p, z: (np.array([cx + p[0], cy + p[1], z]), uv(*p))
        centro = np.array([cx, cy, -20.0])
        A, B = [ponto(p, 0) for p in fora], [ponto(p, 3.5) for p in dentro]
        for a, b, d in ((0, 1, 2), (0, 2, 3)):
            motor.adicionar(tris, (B[a], B[b], B[d]), ('obj', tex), centro)
        for k in range(4):
            k2 = (k + 1) % 4
            motor.adicionar(tris, (A[k], A[k2], B[k2]), ('obj', tex), centro)
            motor.adicionar(tris, (A[k], B[k2], B[k]), ('obj', tex), centro)

    for lado in (-1, 1):
        tabua(tris, (0, lado * (L / 2 - G / 2), -3), (L, G, 2), 'sombra', 'frente')
        tabua(tris, (lado * (L / 2 - G / 2), 0, -3), (G, L, 2), 'sombra', 'frente')
        for i in range(3):
            x = -64 + 64 * i
            chanfrada(x, lado * (L / 2 - G / 2), 63, G, f'deitada{(i + (lado > 0)) % 3}')
            chanfrada(lado * (L / 2 - G / 2), x, G, 63, f'empe{(i + 2 * (lado > 0)) % 3}')
        for lado2 in (-1, 1):
            chanfrada(lado * (L / 2 - G / 2), lado2 * (L / 2 - G / 2), G, G, 'canto')
    cam = CameraReta(inclinacao=0)
    q = quadro_fixo(int(L), int(L), cam, tris, texs, (0, 0, 0), (L / 2, L / 2))
    salvar_parado(q, os.path.join(SAIDA_FEIRA, 'moldura.webp'))


def gerar_feltro():
    """O feltro da mesa: um azulejo de 256 px, com a trama grossa e o dither, que se repete sem emenda."""
    al = np.random.default_rng(90)
    n = 64                           # texels (cada um vira 4 px)
    fofo = sum(np.roll(al.uniform(-1, 1, (n, n)), (a, b), (0, 1)) for a, b in ((0, 0), (0, 1), (1, 0), (1, 1))) / 4
    grande = np.kron(al.uniform(-1, 1, (8, 8)), np.ones((8, 8)))
    grande = sum(np.roll(grande, (a, b), (0, 1)) for a in range(0, 8, 2) for b in range(0, 8, 2)) / 16
    t = 1 + 0.10 * fofo + 0.10 * grande
    rgb = np.kron(np.clip(t[..., None] * np.array(motor.cor('#24572F'), float), 0, 255), np.ones((4, 4, 1)))
    motor.LARG = motor.ALT = 4 * n
    passo, motor.PASSO_COR = motor.PASSO_COR, 8      # degraus menores: de perto, o dither não briga com as cartas
    q = motor.dither(rgb, np.full((4 * n, 4 * n), 255.0))
    motor.PASSO_COR = passo
    salvar_parado(q, os.path.join(SAIDA_FEIRA, 'feltro.webp'))


def textura_alto_falante():
    """Tela do alto-falante: furinhos escuros no creme."""
    y, x = np.mgrid[:TEX, :TEX]
    t = np.zeros((TEX, TEX, 3)) + motor.cor('#EAD7AE')
    t[((x // 4 + y // 4) % 2 == 0) & (x % 4 > 0) & (y % 4 > 0)] = motor.cor('#6B5632')
    return t


def textura_dial():
    t = np.zeros((TEX, TEX, 3)) + motor.cor('#FFD45E')
    for i in range(7):
        x = 7 + 8 * i
        t[8:(34 if i % 2 == 0 else 24), x:x + 3] = motor.cor('#4A3410')
    t[44:50, 6:58] = motor.cor('#C98F1E')
    return t


N_RADIO = 12
ESTADOS_RADIO = ('ligado', 'falando', 'desligado')


def cena_radio(estado, t):
    """O radinho: caixa vermelha com a faixa de madeira, alto-falante, dial com agulha, dois botões, antena e pés."""
    tris = []
    ob = lambda nome: ('obj', nome)
    apagado = estado == 'desligado'
    fala = estado == 'falando'
    sufixo = '-off' if apagado else ''
    v = lambda x, y, z=0.0: np.array([x - 50, 50 - y, z], float)   # coordenadas do desenho antigo (100 × 84)
    caixa_ = lambda c, m, tex, faces='frente cima lados': motor.caixa(
        tris, np.array(c, float), np.eye(3), [k / 2 for k in m], (0, TEX), amostra=ob(tex + sufixo), faces=faces)
    P = 34.0                                     # profundidade
    # corpo em três camadas (as quinas cortadas, de longe, parecem arredondadas)
    caixa_(v(50, 54.5), (92, 34, P), 'corpo')
    caixa_(v(50, 54.5), (86, 41, P - 3), 'corpo')
    caixa_(v(50, 31), (90, 10, P - 1), 'madeira')
    caixa_(v(50, 27), (84, 6, P - 4), 'madeira')
    # alto-falante: aro, tela (que pula quando falam)
    pulo = 2.6 * max(0.0, onda(t, 3)) if fala else 0.0
    def redondo(cx, cy, r, z0, z1, tex, aro, n=12):
        c0 = v(cx, cy, P / 2 + z0)
        anel = [np.array([r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), 0]) for k in range(n)]
        uv = lambda p: ((p[0] / r * 0.5 + 0.5) * (TEX - 0.01), (0.5 - p[1] / r * 0.5) * (TEX - 0.01))
        topo = c0 + (0, 0, z1 - z0)
        for k in range(n):
            a, b = anel[k], anel[(k + 1) % n]
            motor.adicionar(tris, ((topo, uv((0, 0))), (topo + a * 0.92, uv(a)), (topo + b * 0.92, uv(b))), ob(tex + sufixo), c0 - (0, 0, 30))
            motor.adicionar(tris, ((c0 + a, (2, 2)), (c0 + b, (9, 2)), (topo + b * 0.92, (9, 9))), ob(aro + sufixo), c0 - (0, 0, 8))
            motor.adicionar(tris, ((c0 + a, (2, 2)), (topo + b * 0.92, (9, 9)), (topo + a * 0.92, (2, 9))), ob(aro + sufixo), c0 - (0, 0, 8))
    redondo(31, 56, 17, 0, 3, 'aro', 'aro')
    redondo(31, 56, 13.5, 2.5, 4 + pulo, 'tela', 'aro')
    # dial com a agulha
    caixa_(v(72, 47, P / 2 + 1), (35, 15, 3), 'aro')
    caixa_(v(72, 47, P / 2 + 2.5), (31, 11.5, 2), 'dial')
    agulha = 70 + (9 * onda(t, 1) if fala else 0.0)
    caixa_(v(agulha, 47, P / 2 + 4), (2.4, 12.5, 1.5), 'agulha')
    # botões e a luz de "no ar"
    redondo(63, 66, 5.6, 0, 6, 'botao', 'aro', n=8)
    redondo(81, 66, 5.6, 0, 6, 'botao', 'aro', n=8)
    acesa = not apagado and (not fala or t * 4 % 1 < 0.5)
    motor.caixa(tris, v(13, 31, P / 2), np.eye(3), [2.6, 2.2, 1.6], (0, TEX), amostra=ob('luz' if acesa else 'luz-off'))
    # pés e antena (baixa quando está desligado)
    for x in (17, 83):
        caixa_(v(x, 78, 0), (9, 6, P - 10), 'agulha')
    base = v(72, 25, -6)
    ang = math.radians(8 if apagado else 52 + (3 * onda(t, 2) if fala else 0.0))
    ponta = base + (np.array([-math.cos(ang), math.sin(ang), 0]) * 44 if apagado else np.array([math.cos(ang), math.sin(ang), 0]) * 30)
    tubo(tris, [(base, 2.0), (ponta, 1.5)], ob('antena' + sufixo), n=5)
    elipsoide(tris, ponta, (4.2, 4.2, 4.2), lambda p: p, ob('bola' + sufixo), lambda p: (8, 8), sub=0)
    return tris


def gerar_radio():
    """O radinho da transmissão em três estados: ligado (parado), falando (animado) e desligado (apagado, antena baixa)."""
    texs = dict(corpo=textura_pano('#D93A2B', 95) * 0.5 + cor_lisa('#D93A2B') * 0.5, madeira=textura_madeira('#B07240', 96, nos=False),
                aro=cor_lisa('#4A2A18'), tela=textura_alto_falante(), dial=textura_dial(), agulha=cor_lisa('#2A1A12'),
                botao=cor_lisa('#E7D2A8'), luz=cor_lisa('#5BE36B'), antena=cor_lisa('#B9B4A8'), bola=cor_lisa('#FFC93C'))
    for k in list(texs):   # desligado: sem cor e mais escuro
        cinza = texs[k].mean(axis=2, keepdims=True)
        texs[f'{k}-off'] = (cinza * 0.72 + texs[k] * 0.28) * 0.78
    texs['luz-off'] = cor_lisa('#3A4A3A')
    for estado in ESTADOS_RADIO:
        quadros = []
        for i in range(N_RADIO if estado == 'falando' else 1):
            cam = escala_da_camera(motor.Camera(guinada=-16, inclinacao=14))
            cam.k *= 0.96
            quadros.append(quadro_fixo(112, 100, cam, cena_radio(estado, i / N_RADIO), texs, (0, -30, 0), (56, 92)))
        caminho = os.path.join(SAIDA_FEIRA, f'radio-{estado}.webp')
        if len(quadros) == 1:
            salvar_parado(quadros[0], caminho)
        else:
            salvar(quadros, caminho, 6)


# ---------- tudo ----------

TRABALHOS = {'seu-ze': (gerar_rival, 'seu-ze'), 'dona-cida': (gerar_rival, 'dona-cida'),
             'narrador': (gerar_narrador, 'narrador'), 'comentarista': (gerar_narrador, 'comentarista'),
             'cesta': (gerar_cesta,), 'caixote': (gerar_caixote,), 'balcao': (gerar_balcao,),
             'lona': (gerar_lona,), 'moldura': (gerar_moldura,), 'feltro': (gerar_feltro,), 'radio': (gerar_radio,)}


def trabalhar(nome):
    funcao, *args = TRABALHOS[nome]
    funcao(*args)
    return nome


def main():
    nomes = sys.argv[1:] or list(TRABALHOS)
    errados = [n for n in nomes if n not in TRABALHOS]
    if errados:
        sys.exit(f'Nome desconhecido: {", ".join(errados)}. Use: {", ".join(TRABALHOS)}')
    with ProcessPoolExecutor() as fila:
        for nome in fila.map(trabalhar, nomes):
            print('ok', nome)


if __name__ == '__main__':
    main()
