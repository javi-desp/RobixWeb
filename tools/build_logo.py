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
  robix-mark-bite.svg      Animación aparte: el gato abre la boca enseñando los colmillos y
                           vuelve a la pose del logo (en bucle, cada 4 s)
  index.html               Se incrusta el símbolo animado en el hero (marcadores LOGO:START/END)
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


# ================================================================== animación de mordisco
# El gato abre la boca enseñando los colmillos, como si fuera a morder, y la cierra de golpe
# volviendo a la pose del logo. Las comisuras (jaw3) hacen de bisagra: el centro de la mandíbula
# es lo que más baja, así la boca se abre en "V" como la de un gato de frente.
# Todo con SMIL (animate / animateTransform): funciona igual incrustado o cargado como <img>, y
# todas las piezas comparten la misma curva, así que encajan en cada fotograma.
BITE_OPEN = 48                                    # apertura máxima en el centro de la boca (px)
BITE_MOVE = {"mouth": 1.0, "chin_l": 0.8, "chin_b": 0.65}   # cuánto baja cada vértice (x apertura)
BITE_CHIN = [['mouth', 'chin_b', 'chin_l'], ['jaw3', 'mouth', 'chin_l']]   # facetas de la mandíbula
# colmillos de la mitad izquierda: base exterior, base media, base interior, punta
BITE_UPPER_FANG = [(597, 797.8), (605, 795.75), (613, 793.7), (607, 826)]   # cuelgan del labio
BITE_LOWER_FANG = [(577, 810.9), (583.5, 809.3), (590, 807.6), (584, 789)]  # suben con la mandíbula
BITE_MOUTH = "#22090e"
BITE_FANG = ("#ffffff", "#d6d6dc")               # dos caras por colmillo (luz / sombra)
BITE_LUNGE = 1.02                                 # el gato "avanza" un poco al abrir
BITE_TIMING = dict(dur="4s", begin="0.8s", repeatCount="indefinite", calcMode="spline",
                   keyTimes="0;0.12;0.3;0.37;1",
                   keySplines=".2 .8 .3 1;0 0 1 1;.6 0 1 1;0 0 1 1")
BITE_STEPS = (0, 1, 1, 0, 0)                      # apertura relativa en cada keyTime


def _smil(tag, attr, values, extra=""):
    t = " ".join('{}="{}"'.format(k, v) for k, v in BITE_TIMING.items())
    return '<{} attributeName="{}" values="{}" {} {}/>'.format(tag, attr, ";".join(values), t, extra)


def bite_mark(uid, faces, eyes, ring, tri, tri_w, tri_color, gap):
    d = BITE_OPEN
    jaw3, mouth, jaw3_r = cat_point("jaw3", "L"), cat_point("mouth", "L"), cat_point("jaw3", "R")
    move = {cat_point(n, s): k for n, k in BITE_MOVE.items() for s in "LR"}

    def at(pts, a):
        """Puntos con la mandíbula abierta una fracción a (0 = cerrada, 1 = abierta del todo)."""
        return [(x, y + move.get((x, y), 0) * d * a) for x, y in pts]

    def anim_path(pts, fill, attrs=""):
        vals = [poly_d(at(pts, a)) for a in BITE_STEPS]
        return '<path d="{}" fill="{f}" stroke="{f}"{}>{}</path>'.format(vals[0], attrs, _smil("animate", "d", vals), f=fill)

    chin_faces = []
    for names in BITE_CHIN:
        for s in "LR":
            pts = [cat_point(n, s) for n in names]
            chin_faces.append(next(f for f in faces if sorted(f[0]) == sorted(pts)))
    static = [f for f in faces if f not in chin_faces]

    # interior de la boca: entre el labio superior (fijo) y el labio inferior (que baja)
    top = [jaw3, (mouth[0], mouth[1] - 3), jaw3_r]
    low = [jaw3_r, (mouth[0], mouth[1] + 4), jaw3]
    band_vals = [poly_d(top + [(x, y + (d * a if x == AX else 0)) for x, y in low]) for a in BITE_STEPS]
    band = '<path d="{}" fill="{}">{}</path>'.format(band_vals[0], BITE_MOUTH, _smil("animate", "d", band_vals))

    def fang(pts, side):
        b0, bm, b1, tip = pts if side == "L" else [(2 * AX - x, y) for x, y in pts]
        return ('<path d="{}" fill="{c0}" stroke="{c0}"/><path d="{}" fill="{c1}" stroke="{c1}"/>'
                .format(poly_d([b0, bm, tip]), poly_d([bm, b1, tip]), c0=BITE_FANG[0], c1=BITE_FANG[1]))

    # los colmillos inferiores siguen al labio inferior en su posición (bisagra en las comisuras)
    k_low = (BITE_LOWER_FANG[1][0] - jaw3[0]) / (AX - jaw3[0])
    low_move = _smil("animateTransform", "transform", ["0 {:g}".format(round(k_low * d * a, 2)) for a in BITE_STEPS],
                     'type="translate"')
    lunge = _smil("animateTransform", "transform", ["{:g}".format(1 + (BITE_LUNGE - 1) * a) for a in BITE_STEPS],
                  'type="scale"')
    paint = lambda fs: "\n    ".join('<path d="{0}" fill="{1}" stroke="{1}"/>'.format(poly_d(p), c) for p, c in fs)
    eye_paths = "".join('<path d="{}" fill="{}"/>'.format(poly_d(p), c) for p, c in eyes)
    triangle = ('<polygon points="{}" fill="none" stroke="{}" stroke-width="{:g}" stroke-linejoin="miter" '
                'mask="url(#{}-cut)"/>').format(" ".join(fmt(p) for p in tri), tri_color, round(tri_w, 1), uid)
    sil_vals = [poly_d(at(ring, a)) for a in BITE_STEPS]
    return """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
      <rect width="1254" height="1254" fill="#fff"/>
      <path d="{sil0}" fill="#000" stroke="#000" stroke-width="{gw}" stroke-linejoin="round">{sil_anim}</path>
    </mask>
  </defs>
  {tri}
  <g transform="translate({ax} 760)"><g>{lunge}<g transform="translate({nax} -760)" stroke-width=".8" stroke-linejoin="round">
    {band}
    {uf}
    <g>{low_move}{lf}</g>
    {chin}
    {art}
    {eyes}
  </g></g></g>""".format(
        u=uid, gw=gap * 2, tri=triangle, ax=AX, nax=-AX, lunge=lunge,
        sil0=sil_vals[0], sil_anim=_smil("animate", "d", sil_vals), band=band,
        uf=fang(BITE_UPPER_FANG, "L") + fang(BITE_UPPER_FANG, "R"),
        low_move=low_move, lf=fang(BITE_LOWER_FANG, "L") + fang(BITE_LOWER_FANG, "R"),
        chin="\n    ".join(anim_path(p, c) for p, c in chin_faces), art=paint(static), eyes=eye_paths)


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
        "robix-mark-bite.svg": svg("{:g} 150 812 740".format(AX - 406), bite_mark("rb", faces, eyes, ring, tri, tri_w, tri_color, gap), "Robix Technologies"),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print("ok", OUT / name, "{:.1f} KB".format(len(content) / 1024))
    inject_into_index(files["robix-mark-animated.svg"])


if __name__ == "__main__":
    main()
