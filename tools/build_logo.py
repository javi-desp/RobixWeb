"""
Genera los SVG del logo de Robix Technologies a partir del logo original
(assets/img/logo-reference.jpg, 1254x1254).

Requisitos:  pip install -r tools/requirements.txt   (Pillow, numpy, fonttools)
Uso:         python tools/build_logo.py

Cómo se construye cada parte
  - Gato: geometría low-poly SIMÉTRICA definida aquí como datos (CAT_VERTICES, CAT_FACES).
    Los vértices de la mitad izquierda se midieron sobre el original (eje de simetría x = 627.5);
    la mitad derecha es su reflejo exacto. Las facetas comparten vértices, así que encajan sin
    huecos. Los colores son los medidos en el original (promedio de cada faceta y su simétrica,
    salvo la frente, cuyas dos mitades tienen distinta luz en el diseño original).
  - Triángulo: se ajustan las tres rectas a los píxeles lavanda y se centra en el eje del gato.
  - ROBIX: reconstruido geométricamente (trazo de grosor constante, esquinas de radio constante)
    con las medidas del original; el acento lavanda de la X prolonga uno de sus trazos.
  - TECHNOLOGIES: Roboto Regular (tools/fonts, licencia SIL OFL) con el tamaño y espaciado
    medidos en el original ("TECNOLOGIES"), centrado en el eje.

Salida (assets/logo/):
  robix-logo.svg           Logo completo (símbolo + ROBIX + TECHNOLOGIES)
  robix-mark.svg           Solo el símbolo (gato + triángulo)
  robix-mark-animated.svg  Símbolo animado: se dibuja el triángulo, aparece el gato y parpadea
  robix-mark-roar.svg      Animación aparte: rugido majestuoso (alza la cabeza, abre la boca
                           enseñando los colmillos) y vuelta a la pose del logo, en bucle
  index.html               Se incrusta el símbolo animado en el bloque de contacto (marcadores LOGO:START/END)
"""
import re
from pathlib import Path

import numpy as np
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "img" / "logo-reference.jpg"
OUT = ROOT / "assets" / "logo"
FONT = Path(__file__).resolve().parent / "fonts" / "Roboto-Regular-subset.ttf"   # SIL OFL 1.1
AX = 627.5                  # eje de simetría del logo (px del original)


# ================================================================== gato (geometría)
# Vértices de la mitad izquierda, medidos en el original. Los del eje tienen x = AX.
CAT_VERTICES = {
    "ear_tip": (372, 347), "ear_out": (399, 489), "ear_in": (502, 486), "head_j": (544, 457),
    "top": (AX, 443),
    "eb1": (440, 549), "eb2": (424, 565), "temple": (414, 571), "cheek_w": (393, 636),
    "eye_o": (485, 622), "eye_t": (542, 637), "eye_i": (568, 675), "eye_b": (512, 665),
    "brow_i": (576, 636), "fh_b": (593, 618), "nose_s": (595, 630),
    "bridge": (AX, 571), "bridge2": (AX, 578),
    "jaw1": (419, 680), "jaw2": (496, 745), "jaw3": (557, 811),
    "ck1": (484, 679), "ck2": (581, 681),
    "nose_b": (597, 752), "nose_c": (AX, 707), "nose_bc": (AX, 752),
    "mouth": (AX, 793), "chin_l": (586, 819), "chin_b": (AX, 840),
}

# Facetas de la mitad izquierda: (vértices, color izquierda, color derecha). Se reflejan solas.
# Un nombre con sufijo _R se refiere al vértice simétrico (facetas que cruzan el eje).
CAT_FACES = [
    (['ear_tip', 'head_j', 'ear_in'], '#1c1c1c', '#1c1c1c'),
    (['ear_tip', 'ear_in', 'ear_out'], '#404040', '#404040'),
    (['ear_out', 'ear_in', 'eb1'], '#040406', '#040406'),
    (['head_j', 'top', 'bridge', 'fh_b'], '#3d3d3d', '#313131'),      # frente: luz desde la izquierda
    (['ear_out', 'eb1', 'eb2', 'temple'], '#222222', '#222222'),
    (['ear_in', 'head_j', 'fh_b', 'nose_s'], '#121211', '#121211'),
    (['ear_in', 'nose_s', 'brow_i', 'eb2', 'eb1'], '#2e2e2e', '#2e2e2e'),
    (['fh_b', 'bridge', 'fh_b_R', 'bridge2'], '#080808', '#080808'),  # uve oscura del entrecejo
    (['temple', 'eb2', 'brow_i', 'eye_t', 'eye_o'], '#060606', '#060606'),
    (['fh_b', 'bridge2', 'nose_s'], '#060606', '#060606'),
    (['temple', 'ck1', 'cheek_w'], '#262626', '#262626'),
    (['temple', 'eye_o', 'eye_b', 'ck1'], '#4c4c4c', '#4c4c4c'),
    (['nose_s', 'bridge2', 'nose_c'], '#1d1d1c', '#1d1d1c'),
    (['eye_o', 'eye_t', 'eye_i', 'eye_b'], '#ffffff', '#ffffff'),      # ojo
    (['eye_t', 'brow_i', 'ck2', 'eye_i'], '#050506', '#050506'),
    (['brow_i', 'nose_s', 'nose_b', 'ck2'], '#0e0e0e', '#0e0e0e'),
    (['eye_i', 'ck2', 'ck1', 'eye_b'], '#303030', '#303030'),
    (['cheek_w', 'ck1', 'ck2', 'jaw2', 'jaw1'], '#1a1a1a', '#1a1a1a'),
    (['nose_s', 'nose_c', 'nose_b'], '#3b3b3b', '#3b3b3b'),
    (['jaw2', 'ck2', 'nose_b'], '#333333', '#333333'),
    (['nose_b', 'nose_c', 'nose_bc'], '#4a4a4a', '#4a4a4a'),
    (['nose_b', 'nose_bc', 'mouth'], '#040406', '#040406'),
    (['jaw2', 'nose_b', 'jaw3'], '#3e3e3e', '#3e3e3e'),
    (['jaw3', 'nose_b', 'mouth'], '#2a2a2a', '#2a2a2a'),
    (['mouth', 'chin_b', 'chin_l'], '#161616', '#161616'),
    (['jaw3', 'mouth', 'chin_l'], '#060608', '#060608'),          # sombra entre mandíbula y barbilla
]
EYE_COLOR = "#ffffff"


def cat_point(name, side):
    """Coordenadas de un vértice. side='L' para la faceta original, 'R' para su reflejo."""
    if name.endswith("_R"):
        name, side = name[:-2], ("R" if side == "L" else "L")
    x, y = CAT_VERTICES[name]
    return (2 * AX - x, y) if side == "R" else (x, y)


def build_cat():
    """Devuelve facetas [(puntos, color)], ojos [(puntos, color)] y la silueta (anillo de puntos)."""
    faces, eyes = [], []
    for names, col_l, col_r in CAT_FACES:
        left = [cat_point(n, "L") for n in names]
        right = [cat_point(n, "R") for n in names][::-1]
        variants = [(left, col_l)]
        if sorted(right) != sorted(left):            # las facetas centrales simétricas van una vez
            variants.append((right, col_r))
        for pts, col in variants:
            (eyes if col == EYE_COLOR else faces).append((pts, col))

    # silueta = aristas que pertenecen a una sola faceta, encadenadas
    count = {}
    for pts, _ in faces + eyes:
        for a, b in zip(pts, pts[1:] + pts[:1]):
            k = tuple(sorted((a, b)))
            count[k] = count.get(k, 0) + 1
    boundary = [k for k, c in count.items() if c == 1]
    nxt = {}
    for a, b in boundary:
        nxt.setdefault(a, []).append(b)
        nxt.setdefault(b, []).append(a)
    start = min(nxt, key=lambda p: (p[1], p[0]))
    ring, prev, cur = [start], None, start
    while True:
        cand = [p for p in nxt[cur] if p != prev]
        prev, cur = cur, cand[0]
        if cur == start:
            break
        ring.append(cur)
    assert len(ring) == len(boundary), "la silueta del gato no es un único contorno cerrado"
    return faces, eyes, ring


def poly_d(pts):
    return "M" + "L".join("{:g},{:g}".format(round(x, 2), round(y, 2)) for x, y in pts) + "Z"


# ================================================================== utilidades raster
def load():
    im = np.asarray(Image.open(SRC).convert("RGB")).astype(np.int16)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    lum = (r + g + b) / 3.0
    blue = np.clip(b - r, 0, 255)          # el lavanda tiene b >> r; los grises no
    return im, lum, blue


def dilate(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


# ================================================================== triángulo
def build_triangle(blue, cat_ring):
    core = blue > 40
    core[860:] = False
    ys, xs = np.nonzero(core)
    w = blue[ys, xs].astype(float)
    bottom = ys > 820
    yb = np.average(ys[bottom], weights=w[bottom])
    top = (~bottom) & (ys < 200)
    apex_x = np.average(xs[top], weights=w[top])
    left, right = (~bottom) & (xs < apex_x), (~bottom) & (xs > apex_x)
    al, cl = np.polyfit(ys[left], xs[left], 1, w=w[left])           # x = a*y + c
    ar, cr = np.polyfit(ys[right], xs[right], 1, w=w[right])
    ya = (cr - cl) / (al - ar)
    half = ((ar * yb + cr) - (al * yb + cl)) / 2                     # semibase
    tri = [(AX, ya), (AX - half, yb), (AX + half, yb)]               # centrado en el eje del gato
    band = blue[800:860, 300:560] > blue[800:860, 300:560].max() * 0.5
    width = float(band.sum(0).mean())
    rgb = np.asarray(Image.open(SRC).convert("RGB"))
    color = np.median(rgb[(blue > blue.max() * 0.6) & (np.arange(1254)[:, None] < 860)], axis=0).astype(int)
    # hueco entre el gato y el trazo, medido en el original
    m = Image.new("L", (1254, 1254), 0)
    ImageDraw.Draw(m).polygon(cat_ring, fill=1)
    cat = np.asarray(m).astype(bool)
    gap = next(k for k in range(1, 30) if (dilate(cat, k) & core).sum() > 15)
    return tri, width, "#{:02x}{:02x}{:02x}".format(*color), gap


# ================================================================== texto
# Medidas de ROBIX tomadas del original (px). Todas las letras comparten trazo y radios.
WM_TOP, WM_BASE = 898.0, 1001.3          # altura de mayúsculas
WM_STROKE = 14.3                         # grosor del trazo
WM_RO, WM_RI = 18.0, 7.0                 # radio exterior / interior de las esquinas


def _f(v):
    return "{:g}".format(round(v, 2))


def _arc(r, x, y):
    return "A{0},{0} 0 0 1 {1},{2}".format(_f(r), _f(x), _f(y))


def _rrect(x0, y0, x1, y1, r):
    """Rectángulo con esquinas redondeadas (sentido horario)."""
    return ("M{},{}".format(_f(x0 + r), _f(y0)) + "H" + _f(x1 - r) + _arc(r, x1, y0 + r) + "V" + _f(y1 - r)
            + _arc(r, x1 - r, y1) + "H" + _f(x0 + r) + _arc(r, x0, y1 - r) + "V" + _f(y0 + r) + _arc(r, x0 + r, y0) + "Z")


def build_wordmark():
    """ROBIX reconstruido geométricamente: trazos rectos de grosor constante y esquinas de radio
    constante, con las medidas del original. Devuelve (trazado blanco, acento lavanda de la X)."""
    T, Bl, s, Ro, ri = WM_TOP, WM_BASE, WM_STROKE, WM_RO, WM_RI
    d = []

    # R: barra superior con remate en diagonal, lóbulo, travesaño, asta inferior y pierna
    x0, xr = 257.0, 372.0                       # remate izquierdo / borde exterior derecho
    mt, mb = 948.7, 948.7 + s                   # travesaño
    st0 = 263.3                                 # asta (solo bajo el travesaño)
    leg_slope = 0.70                            # dx/dy de la pierna
    leg_r_top = xr + 1.7 - leg_slope * (Bl - mb)    # borde derecho de la pierna a la altura de mb
    d.append("M{},{}".format(_f(x0), _f(T)) + "H" + _f(xr - Ro) + _arc(Ro, xr, T + Ro)
             + "V" + _f(mb - Ro) + _arc(Ro, xr - Ro, mb) + "H" + _f(leg_r_top)
             + "L{},{}".format(_f(xr + 1.7), _f(Bl)) + "H" + _f(xr + 1.7 - 20.0)
             + "L{},{}".format(_f(xr + 1.7 - 20.0 - leg_slope * (Bl - mb)), _f(mb))
             + "H" + _f(st0 + s) + "V" + _f(Bl) + "H" + _f(st0) + "V" + _f(mt)
             + "H" + _f(xr - s - ri) + "A{0},{0} 0 0 0 {1},{2}".format(_f(ri), _f(xr - s), _f(mt - ri))
             + "V" + _f(T + s + ri) + "A{0},{0} 0 0 0 {1},{2}".format(_f(ri), _f(xr - s - ri), _f(T + s))
             + "H" + _f(x0 + 10.8) + "Z")

    # O
    d.append(_rrect(437.0, T, 558.3, Bl, Ro) + _rrect(437.0 + s, T + s, 558.3 - s, Bl - s, ri))

    # B: lóbulo superior abierto a la izquierda (como la R), muesca en la cintura y lóbulo inferior
    bl, br = 623.7, 737.8
    mt, mb = 942.2, 942.2 + s
    rw = 12.0                                   # radio de los arcos que forman la muesca
    wy = 949.0                                  # altura de la muesca
    wx = br - rw + (rw ** 2 - (rw - 10.3) ** 2) ** 0.5     # x de la muesca
    cy_up = wy - (rw ** 2 - (wx - (br - rw)) ** 2) ** 0.5
    d.append("M{},{}".format(_f(bl), _f(T)) + "H" + _f(br - Ro) + _arc(Ro, br, T + Ro)
             + "V" + _f(cy_up) + _arc(rw, wx, wy) + _arc(rw, br, 2 * wy - cy_up)
             + "V" + _f(Bl - Ro) + _arc(Ro, br - Ro, Bl) + "H" + _f(bl) + "V" + _f(mt)
             + "H" + _f(br - s - ri) + "A{0},{0} 0 0 0 {1},{2}".format(_f(ri), _f(br - s), _f(mt - ri))
             + "V" + _f(T + s + ri) + "A{0},{0} 0 0 0 {1},{2}".format(_f(ri), _f(br - s - ri), _f(T + s))
             + "H" + _f(bl) + "Z"
             + _rrect(bl + s + 0.7, mb, br - s, Bl - s, ri))

    # I
    d.append("M{0},{1}H{2}V{3}H{0}Z".format(_f(811.5 - s / 2), _f(T), _f(811.5 + s / 2), _f(Bl)))

    # X: dos trazos cruzados; la mitad izquierda forma "›", la pierna inferior derecha y el acento
    # lavanda (superior derecho) se cortan en perpendicular a la misma distancia del centro
    k = 101.3 / (Bl - T)                        # dx/dy de los trazos
    xl, w = 875.0, 20.0                         # x izquierda del trazo arriba/abajo y ancho horizontal
    ym = (T + Bl) / 2
    cx = xl + w / 2 + k * (ym - T)              # centro del cruce
    n = (1 + k * k) ** 0.5
    hw = w / 2 / n                              # medio grosor perpendicular
    cut = 20.6                                  # distancia del corte al centro (sobre el eje)
    d.append("M{},{}".format(_f(xl), _f(T)) + "H" + _f(xl + w)
             + "L{},{}".format(_f(xl + w + k * (ym - T)), _f(ym))
             + "L{},{}".format(_f(xl + w), _f(Bl)) + "H" + _f(xl)
             + "L{},{}".format(_f(xl + k * (ym - T)), _f(ym)) + "Z")

    def arm(down):
        """Medio trazo desde el corte (a 'cut' del centro) hasta la línea base (down) o la de mayúsculas."""
        if down:                                 # pierna inferior derecha: eje (k, 1)
            u, v, yend = (k / n, 1 / n), (1 / n, -k / n), Bl
        else:                                    # acento superior derecho: eje (k, -1)
            u, v, yend = (k / n, -1 / n), (1 / n, k / n), T
        pc = (cx + u[0] * cut, ym + u[1] * cut)
        xe = cx + k * abs(yend - ym)             # centro del trazo en la línea final
        pts = [(pc[0] - v[0] * hw, pc[1] - v[1] * hw), (pc[0] + v[0] * hw, pc[1] + v[1] * hw),
               (xe + w / 2, yend), (xe - w / 2, yend)]
        return "M" + "L".join("{},{}".format(_f(x), _f(y)) for x, y in pts) + "Z"

    d.append(arm(True))
    accent = arm(False)

    # centrar la palabra en el eje del logo
    dx = AX - (x0 + 996.3) / 2
    return "".join(_shift_path(p, dx) for p in d), _shift_path(accent, dx)


def _shift_path(path, dx):
    """Desplaza en x un trazado con comandos M, L, H, V, A, Z absolutos."""
    out = []
    for cmd, args in re.findall(r"([MLHVAZ])([^MLHVAZ]*)", path):
        nums = [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd in "ML":
            nums = [v + dx if i % 2 == 0 else v for i, v in enumerate(nums)]
        elif cmd == "H":
            nums = [v + dx for v in nums]
        elif cmd == "A":
            nums[5] += dx
        if cmd == "A":
            out.append("A{},{} 0 {} {} {},{}".format(_f(nums[0]), _f(nums[1]), int(nums[3]), int(nums[4]), _f(nums[5]), _f(nums[6])))
        elif cmd == "Z":
            out.append("Z")
        elif cmd in "ML":
            out.append(cmd + "{},{}".format(_f(nums[0]), _f(nums[1])))
        else:
            out.append(cmd + _f(nums[0]))
    return "".join(out)


def _word(font, text, scale, track):
    """Glifos de text con su x (unidades de fuente) y el ancho de tinta en px."""
    gs, cmap = font.getGlyphSet(), font.getBestCmap()
    placed, x, ink_l, ink_r = [], 0.0, None, None
    for ch in text:
        g = cmap[ord(ch)]
        bp = BoundsPen(gs)
        gs[g].draw(bp)
        if bp.bounds:
            ink_l = x + bp.bounds[0] if ink_l is None else ink_l
            ink_r = x + bp.bounds[2]
        placed.append((g, x))
        x += gs[g].width + track / scale
    return placed, ink_l, (ink_r - ink_l) * scale


def build_tagline(blue):
    """'TECHNOLOGIES' en Roboto Regular con el tamaño y espaciado medidos en el original
    ('TECNOLOGIES'), centrado en el eje, y las dos rayas laterales simétricas."""
    from fontTools.ttLib import TTFont
    font = TTFont(str(FONT))
    gs = font.getGlyphSet()

    ink = blue[1035:1090] > 18
    rows = np.nonzero(ink[:, 350:905].any(1))[0]
    cap_top, baseline = 1035 + rows.min(), 1035 + rows.max() + 1
    cols = np.nonzero(ink[:, 350:905].any(0))[0]
    text_l, text_r = 350 + cols.min(), 350 + cols.max() + 1
    scale = (baseline - cap_top) / font["OS/2"].sCapHeight

    lo, hi = -20.0, 80.0                                               # espaciado por bisección
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _word(font, "TECNOLOGIES", scale, mid)[2] < text_r - text_l else (lo, mid)
    track = (lo + hi) / 2

    placed, ink_l, width = _word(font, "TECHNOLOGIES", scale, track)
    left = AX - width / 2
    d = ""
    for g, x in placed:
        pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, left + (x - ink_l) * scale, baseline)))
        d += pen.getCommands()

    # rayas: mismo grosor y separación con el texto; extremos exteriores simétricos
    line_rows = np.nonzero((blue[1050:1070, 264:340] > 18).mean(1) > 0.9)[0]
    ly0, ly1 = 1050 + line_rows.min(), 1050 + line_rows.max() + 1
    lcols = np.nonzero((blue[ly0:ly1, :] > 18).all(0))[0]
    outer = ((AX - lcols.min()) + (lcols.max() + 1 - AX)) / 2
    sep = ((text_l - (lcols[lcols < text_l].max() + 1)) + (lcols[lcols > text_r].min() - text_r)) / 2
    for a, b in ((AX - outer, left - sep), (left + width + sep, AX + outer)):
        d += "M{0:g},{2:g}H{1:g}V{3:g}H{0:g}Z".format(round(a, 2), round(b, 2), ly0 - 0.4, ly1 + 0.4)
    return d


# ================================================================== SVG
ANIMATION_CSS = """<style>
    .rx-triangle { stroke-dasharray: 100; stroke-dashoffset: 100; animation: rx-draw 1.2s .1s cubic-bezier(.65,0,.35,1) forwards; }
    .rx-cat { transform-box: view-box; transform-origin: 627.5px 600px; opacity: 0; animation: rx-in .8s .35s ease-out forwards; }
    .rx-eye { opacity: 0;
              animation: rx-on .5s 1s ease-out forwards, rx-flash 6s 3s ease-in-out infinite; }
    @keyframes rx-draw { to { stroke-dashoffset: 0; } }
    @keyframes rx-in { from { opacity: 0; transform: scale(.94); } to { opacity: 1; transform: scale(1); } }
    /* los ojos se encienden con un destello y luego "blinkean" (destello de luz, sin cerrarse) */
    @keyframes rx-on { 0% { opacity: 0; } 40% { opacity: 1; } 55% { opacity: .35; } 100% { opacity: 1; } }
    @keyframes rx-flash { 0%, 90%, 100% { opacity: 1; } 93% { opacity: .35; } 96% { opacity: 1; } }
    @media (prefers-reduced-motion: reduce) {
      .rx-triangle, .rx-cat, .rx-eye { animation: none; opacity: 1; stroke-dashoffset: 0; }
    }
  </style>"""


def fmt(p):
    return "{:g},{:g}".format(round(p[0], 2), round(p[1], 2))


def mark(uid, faces, eyes, ring, tri, tri_w, tri_color, gap):
    # Cada faceta lleva un trazo fino de su mismo color: tapa el antialias entre facetas vecinas
    # (que comparten vértices exactos) y evita líneas de separación visibles.
    art = "\n    ".join('<path d="{0}" fill="{1}" stroke="{1}"/>'.format(poly_d(p), c) for p, c in faces)
    eye_paths = "".join('<path class="rx-eye" d="{}" fill="{}"/>'.format(poly_d(p), c) for p, c in eyes)
    triangle = ('<polygon class="rx-triangle" points="{}" fill="none" stroke="{}" stroke-width="{:g}" '
                'stroke-linejoin="miter" mask="url(#{}-cut)" pathLength="100"/>').format(
        " ".join(fmt(p) for p in tri), tri_color, round(tri_w, 1), uid)
    return """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
      <rect width="1254" height="1254" fill="#fff"/>
      <path d="{sil}" fill="#000" stroke="#000" stroke-width="{gw}" stroke-linejoin="round"/>
    </mask>
  </defs>
  {tri}
  <g class="rx-cat" stroke-width=".8" stroke-linejoin="round">
    {art}
    <g class="rx-eyes">{eyes}</g>
  </g>""".format(u=uid, sil=poly_d(ring), gw=gap * 2, tri=triangle, art=art, eyes=eye_paths)


# ================================================================== animación de rugido
# Gesto majestuoso, de bravura: el gato alza la cabeza, echa las orejas atrás y abre la boca
# despacio y con fuerza enseñando los colmillos; en el punto álgido le brillan los ojos y el
# triángulo emite una onda. Después cierra la boca con calma y vuelve exactamente a la pose
# del logo. Las comisuras hacen de bisagra: la boca se abre en "V", como un felino de frente.
# Todo con SMIL (animate / animateTransform): funciona igual incrustado o cargado como <img>, y
# todas las piezas comparten la misma curva, así que encajan en cada fotograma.
ROAR_DUR = 6.0                                    # duración del ciclo (s); se repite en bucle
ROAR_BEGIN = 0.6
# keyTimes del gesto: reposo -> abre (lento, con fuerza) -> sostiene -> cierra (con calma) -> reposo
ROAR_TIMES = "0;0.22;0.42;0.58;1"
ROAR_SPLINES = ".45 0 .2 1;.4 0 .6 1;.4 0 .2 1;0 0 1 1"
ROAR_STEPS = (0, 1, 1.03, 0, 0)                   # apertura relativa (al sostener, un leve "empuje")
# Desplazamiento (dx, dy) de cada vértice de la mitad izquierda con la boca abierta del todo;
# el lado derecho usa el reflejo (-dx, dy).
ROAR_HEAD = {"ear_tip": (-16, 24), "jaw3": (-12, 10)}                       # orejas atrás, comisuras
ROAR_JAW = {"mouth": (0, 66), "chin_l": (-6, 54), "chin_b": (0, 44)}      # solo la mandíbula
ROAR_JAW_FACES = [['mouth', 'chin_b', 'chin_l'], ['jaw3', 'mouth', 'chin_l']]
# colmillos de la mitad izquierda: base exterior, base media, base interior, punta;
# 'tip' = cuánto crece la punta al abrir (los colmillos se "desenvainan")
ROAR_UPPER_FANG = dict(pts=[(597, 797.8), (605, 795.75), (613, 793.7), (607, 826)], tip=(1, 18))
ROAR_LOWER_FANG = dict(pts=[(577, 810.9), (583.5, 809.3), (590, 807.6), (584, 789)], tip=(1, -12))
ROAR_MOUTH = "#22090e"
ROAR_FANG = ("#ffffff", "#d6d6dc")               # dos caras por colmillo (luz / sombra)
ROAR_RISE = (1.05, -12)
# al abrirse, la mandíbula recibe luz (si no, sería casi negra y la boca parecería flotar)
ROAR_JAW_LIT = {"#060608": "#202024", "#161616": "#2e2e2e"}                           # escala y subida de la cabeza en el punto álgido


def _timing(times=ROAR_TIMES, splines=ROAR_SPLINES):
    return ('dur="{:g}s" begin="{:g}s" repeatCount="indefinite" calcMode="spline" keyTimes="{}" '
            'keySplines="{}"').format(ROAR_DUR, ROAR_BEGIN, times, splines)


def _smil(tag, attr, values, extra="", times=ROAR_TIMES, splines=ROAR_SPLINES):
    return '<{} attributeName="{}" values="{}" {} {}/>'.format(tag, attr, ";".join(values), _timing(times, splines), extra)


def roar_mark(uid, faces, eyes, ring, tri, tri_w, tri_color, gap):
    def table(moves):
        t = {}
        for n, (dx, dy) in moves.items():
            t[cat_point(n, "L")] = (dx, dy)
            t[cat_point(n, "R")] = (-dx, dy) if CAT_VERTICES[n][0] != AX else (0, dy)
        return t
    head, jaw = table(ROAR_HEAD), table(ROAR_JAW)

    def at(pts, a, with_jaw):
        out = []
        for p in pts:
            dx, dy = head.get(p, (0, 0))
            if with_jaw:
                jx, jy = jaw.get(p, (0, 0))
                dx, dy = dx + jx, dy + jy
            out.append((p[0] + dx * a, p[1] + dy * a))
        return out

    def anim_poly(pts, fill, with_jaw):
        vals = [poly_d(at(pts, a, with_jaw)) for a in ROAR_STEPS]
        if len(set(vals)) == 1:
            return '<path d="{0}" fill="{1}" stroke="{1}"/>'.format(vals[0], fill)
        anim = _smil("animate", "d", vals)
        if with_jaw and fill in ROAR_JAW_LIT:
            cols = [fill, ROAR_JAW_LIT[fill], ROAR_JAW_LIT[fill], fill, fill]
            anim += _smil("animate", "fill", cols) + _smil("animate", "stroke", cols)
        return '<path d="{0}" fill="{1}" stroke="{1}">{2}</path>'.format(vals[0], fill, anim)

    jaw_faces = []
    for names in ROAR_JAW_FACES:
        for s in "LR":
            pts = [cat_point(n, s) for n in names]
            jaw_faces.append(next(f for f in faces if sorted(f[0]) == sorted(pts)))
    upper = [f for f in faces if f not in jaw_faces]

    jaw3, mouth, jaw3_r = cat_point("jaw3", "L"), cat_point("mouth", "L"), cat_point("jaw3", "R")

    # interior de la boca: entre el labio superior y el inferior (que baja con la mandíbula)
    def band(a):
        j, jr = at([jaw3], a, False)[0], at([jaw3_r], a, False)[0]
        m_low = at([mouth], a, True)[0]
        return poly_d([j, (mouth[0], mouth[1] - 3), jr, jr, (m_low[0], m_low[1] + 4), j])
    band_vals = [band(a) for a in ROAR_STEPS]

    def edge_offset(x, a, lower):
        """Desplazamiento vertical del labio (superior o inferior) a la altura x."""
        t = (x - jaw3[0]) / (AX - jaw3[0]) if x < AX else (2 * AX - x - jaw3[0]) / (AX - jaw3[0])
        corner = ROAR_HEAD["jaw3"][1]
        centre = ROAR_JAW["mouth"][1] if lower else 0
        return a * (corner * (1 - t) + (corner + centre) * t if lower else corner * (1 - t))

    def fang(spec, side, lower):
        pts = spec["pts"] if side == "L" else [(2 * AX - x, y) for x, y in spec["pts"]]
        vals = []
        for a in ROAR_STEPS:
            off = edge_offset(pts[1][0], a, lower)
            b0, bm, b1, tip = [(x, y + off) for x, y in pts]
            tip = (tip[0], tip[1] + spec["tip"][1] * a)
            vals.append((poly_d([b0, bm, tip]), poly_d([bm, b1, tip])))
        out = ""
        for i, col in enumerate(ROAR_FANG):
            v = [x[i] for x in vals]
            out += '<path d="{}" fill="{c}" stroke="{c}">{}</path>'.format(v[0], _smil("animate", "d", v), c=col)
        return out

    sc, rise = ROAR_RISE
    head_anim = (_smil("animateTransform", "transform", ["0 0", "0 {:g}".format(rise), "0 {:g}".format(rise), "0 0", "0 0"],
                       'type="translate"') +
                 _smil("animateTransform", "transform", ["1", "{:g}".format(sc), "{:g}".format(sc), "1", "1"],
                       'type="scale" additive="sum"'))

    # silueta para el hueco del triángulo: sigue a la cabeza (misma transformación) y a la mandíbula
    sil_vals = [poly_d(at(ring, a, True)) for a in ROAR_STEPS]

    # brillo de los ojos en el punto álgido
    glow_times, glow_spl = "0;0.16;0.24;0.42;0.54;1", ".4 0 .6 1;.4 0 .6 1;0 0 1 1;.4 0 .6 1;0 0 1 1"
    glow = _smil("animate", "opacity", ["0", "0", "1", "1", "0", "0"], "", glow_times, glow_spl)

    # onda que sale del triángulo (dos ecos)
    cx, cy = AX, sum(p[1] for p in tri) / 3

    def wave(t0):
        t1, t2 = t0 + 0.005, t0 + 0.26
        times = "0;{:g};{:g};{:g};1".format(t0, t1, t2)
        spl = "0 0 1 1;0 0 1 1;.3 .3 .5 1;0 0 1 1"
        return ('<g transform="translate({cx:g} {cy:g})"><g>{sc}<polygon points="{pts}" fill="none" stroke="{c}" '
                'stroke-width="{w:g}" stroke-linejoin="miter" vector-effect="non-scaling-stroke" opacity="0">{op}</polygon>'
                '</g></g>').format(
            cx=cx, cy=round(cy, 2), c=tri_color, w=round(tri_w, 1),
            pts=" ".join(fmt((x - cx, y - cy)) for x, y in tri),
            sc=_smil("animateTransform", "transform", ["1", "1", "1", "1.14", "1.14"], 'type="scale"', times, spl),
            op=_smil("animate", "opacity", ["0", "0", "1", "0", "0"], "", times, spl))

    triangle = '<polygon points="{}" fill="none" stroke="{}" stroke-width="{:g}" stroke-linejoin="miter"/>'.format(
        " ".join(fmt(p) for p in tri), tri_color, round(tri_w, 1))
    pivot = (AX, 800)
    head_open = '<g transform="translate({:g} {:g})"><g>{}<g transform="translate({:g} {:g})">'.format(
        pivot[0], pivot[1], head_anim, -pivot[0], -pivot[1])
    eye_paths = "".join('<path d="{}" fill="{}"/>'.format(poly_d(p), c) for p, c in eyes)
    return """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
      <rect width="1254" height="1254" fill="#fff"/>
      {ho}<path d="{sil0}" fill="#000" stroke="#000" stroke-width="{gw}" stroke-linejoin="round">{sil_anim}</path></g></g></g>
    </mask>
    <filter id="{u}-glow" x="-1" y="-1" width="3" height="3"><feGaussianBlur stdDeviation="11"/></filter>
  </defs>
  <g mask="url(#{u}-cut)">
    {tri}
    {w1}
    {w2}
  </g>
  {ho}<g stroke-width=".8" stroke-linejoin="round">
    <path d="{band0}" fill="{mc}">{band_anim}</path>
    {uf}
    {lf}
    {jaw}
    {art}
    <g fill="{gc}" filter="url(#{u}-glow)" opacity="0">{glow}{eyes_glow}</g>
    {eyes}
  </g></g></g></g>""".format(
        u=uid, gw=gap * 2, ho=head_open, sil0=sil_vals[0], sil_anim=_smil("animate", "d", sil_vals),
        tri=triangle, w1=wave(0.2), w2=wave(0.3),
        band0=band_vals[0], band_anim=_smil("animate", "d", band_vals), mc=ROAR_MOUTH,
        uf=fang(ROAR_UPPER_FANG, "L", False) + fang(ROAR_UPPER_FANG, "R", False),
        lf=fang(ROAR_LOWER_FANG, "L", True) + fang(ROAR_LOWER_FANG, "R", True),
        jaw="\n    ".join(anim_poly(p, c, True) for p, c in jaw_faces),
        art="\n    ".join(anim_poly(p, c, False) for p, c in upper),
        gc="#c9ccff", glow=glow, eyes_glow="".join('<path d="{}"/>'.format(poly_d(p)) for p, _ in eyes),
        eyes=eye_paths)


def svg(viewbox, body, title, extra=""):
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-labelledby="t">
  <title id="t">{title}</title>
  {extra}{body}
</svg>
""".format(vb=viewbox, body=body, title=title, extra=extra)


def inject_into_index(svg_markup):
    """Incrusta el símbolo animado en index.html (entre los marcadores LOGO:START / LOGO:END).
    Incrustado se puede reiniciar la animación desde JS y no depende de cómo el navegador
    anime los SVG cargados como <img>."""
    index = ROOT / "index.html"
    html = index.read_text(encoding="utf-8")
    start = html.index("-->", html.index("<!-- LOGO:START")) + 3
    end = html.index("<!-- LOGO:END -->")
    inline = svg_markup.strip().replace('role="img" aria-labelledby="t"', 'aria-hidden="true" focusable="false"', 1)
    inline = inline.replace('<title id="t">Robix Technologies</title>', "", 1)
    index.write_text(html[:start] + inline + html[end:], encoding="utf-8")
    print("ok", index, "(logo incrustado)")


def main():
    im, lum, blue = load()
    faces, eyes, ring = build_cat()
    tri, tri_w, tri_color, gap = build_triangle(blue, ring)
    white_d, accent_d = build_wordmark()
    tagline_d = build_tagline(blue)
    print("gato: {} facetas + {} ojos, silueta de {} vértices | triángulo {} grosor {:.1f} color {} hueco {}px".format(
        len(faces), len(eyes), len(ring), [fmt(p) for p in tri], tri_w, tri_color, gap))

    words = """<g class="rx-wordmark">
    <path d="{w}" fill="#ffffff" fill-rule="evenodd"/>
    <path d="{a}" fill="{c}"/>
    <path class="rx-tagline" d="{t}" fill="{c}"/>
  </g>""".format(w=white_d, a=accent_d, t=tagline_d, c=tri_color)

    OUT.mkdir(parents=True, exist_ok=True)
    mark_vb = "{:g} 150 812 712".format(AX - 406)
    logo_vb = "{:g} 140 854 965".format(AX - 427)
    files = {
        "robix-logo.svg": svg(logo_vb, mark("rl", faces, eyes, ring, tri, tri_w, tri_color, gap) + "\n  " + words, "Robix Technologies"),
        "robix-mark.svg": svg(mark_vb, mark("rm", faces, eyes, ring, tri, tri_w, tri_color, gap), "Robix Technologies"),
        "robix-mark-animated.svg": svg(mark_vb, mark("ra", faces, eyes, ring, tri, tri_w, tri_color, gap), "Robix Technologies", ANIMATION_CSS + "\n  "),
        "robix-mark-roar.svg": svg("{:g} 110 920 790".format(AX - 460), roar_mark("rr", faces, eyes, ring, tri, tri_w, tri_color, gap), "Robix Technologies"),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print("ok", OUT / name, "{:.1f} KB".format(len(content) / 1024))
    inject_into_index(files["robix-mark-animated.svg"])


if __name__ == "__main__":
    main()
