"""
Genera los SVG del logo de Robix Technologies vectorizando el logo original
(assets/img/logo-reference.jpg, 1254x1254), para que el SVG sea fiel a la imagen.

Requisitos:  pip install -r tools/requirements.txt   (vtracer, Pillow, numpy, fonttools)
Uso:         python tools/build_logo.py

Proceso
  - Gato: se aísla su silueta, se limpia el ruido JPEG y se vectoriza por facetas de color
    (vtracer, modo polígono sobre la imagen ampliada para que las aristas salgan rectas).
  - Triángulo: se ajustan por mínimos cuadrados las tres rectas a los píxeles lavanda y se
    dibuja como un trazo limpio, recortado alrededor del gato como en el original.
  - ROBIX: se vectoriza la máscara del texto blanco y del acento lavanda.
  - TECHNOLOGIES: es Roboto Regular (tools/fonts, licencia SIL OFL). Se mide en la imagen tamaño,
    línea base y espaciado de "TECNOLOGIES" y se compone "TECHNOLOGIES" con los contornos reales.

Salida (assets/logo/):
  robix-logo.svg           Logo completo (símbolo + ROBIX + TECHNOLOGIES)
  robix-mark.svg           Solo el símbolo (gato + triángulo)
  robix-mark-animated.svg  Símbolo animado: se dibuja el triángulo, aparece el gato y parpadea
  index.html               Se incrusta el símbolo animado en el hero (marcadores LOGO:START/END)
"""
import re
from pathlib import Path

import numpy as np
import vtracer
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "img" / "logo-reference.jpg"
OUT = ROOT / "assets" / "logo"
UP = 3                      # ampliación para vectorizar la silueta
TEXT_UP = 6                 # ampliación para vectorizar el texto (bordes más suaves)



# ------------------------------------------------------------------ utilidades
def load():
    im = np.asarray(Image.open(SRC).convert("RGB")).astype(np.int16)
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    lum = (r + g + b) / 3.0
    blue = np.clip(b - r, 0, 255)          # el lavanda tiene b >> r; los grises no
    return im, lum, blue


def shift_or(m, r):
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if dx * dx + dy * dy <= r * r:
                out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def dilate(m, r):
    return shift_or(m, r) if r > 0 else m.copy()


def erode(m, r):
    return ~shift_or(~m, r) if r > 0 else m.copy()


def flood(mask, seed):
    """Píxeles conectados a seed dentro de mask (bool)."""
    img = Image.fromarray(np.where(mask, 255, 0).astype(np.uint8)).copy()   # copia escribible
    ImageDraw.floodfill(img, seed, 128)
    return np.asarray(img) == 128


def trace(img, **cfg):
    """Vectoriza una imagen PIL y devuelve [(d, fill, (tx, ty))] de cada trazado."""
    rgba = img.convert("RGBA")
    svg = vtracer.Config(**cfg).convert_pixels(rgba.tobytes(), rgba.width, rgba.height)
    paths = []
    for m in re.finditer(r'<path d="([^"]+)" fill="([^"]+)"(?: transform="translate\(([-\d.]+),([-\d.]+)\)")?', svg):
        d, fill, tx, ty = m.groups()
        paths.append((d, fill, (float(tx or 0), float(ty or 0))))
    return paths


def scale_path(d, s, ox=0.0, oy=0.0, tx=0.0, ty=0.0):
    """Lleva un trazado de vtracer (M/L/C/Z absolutos o relativos) a coordenadas finales:
    absoluto -> (v + t) * s + o ; relativo -> v * s."""
    tokens = re.findall(r"[MmLlCcZz]|-?(?:\d+\.?\d*|\.\d+)", d)   # vtracer escribe ".8" sin cero
    out, cmd, nums = [], None, []

    def flush():
        if cmd is None:
            return
        if cmd in "MLC":
            vals = [(float(v) + (tx if i % 2 == 0 else ty)) * s + (ox if i % 2 == 0 else oy) for i, v in enumerate(nums)]
        else:
            vals = [float(v) * s for v in nums]
        out.append(cmd + " ".join("{:g}".format(round(v, 2)) for v in vals))

    for t in tokens:
        if t.isalpha():
            flush()
            cmd, nums = t, []
            if t in "Zz":
                out.append("Z")
                cmd = None
        else:
            nums.append(t)
    flush()
    return "".join(out)


def rings(d, tx=0.0, ty=0.0):
    """Convierte un trazado poligonal de vtracer (M/m/L/l/Z) en anillos de puntos absolutos."""
    out, ring = [], []
    x = y = sx = sy = 0.0
    first = True
    for cmd, args in re.findall(r"([MmLlZz])([^MmLlZz]*)", d):
        nums = [float(v) for v in re.findall(r"-?(?:\d+\.?\d*|\.\d+)", args)]
        pairs = list(zip(nums[0::2], nums[1::2]))
        if cmd in "Zz":
            if ring:
                out.append(ring)
            ring = []
            x, y = sx, sy                      # tras Z el punto actual vuelve al inicio del subtrazado
            continue
        if cmd in "Mm" and ring:
            out.append(ring)
            ring = []
        for i, (a, b) in enumerate(pairs):
            if cmd in "ML" or (cmd == "m" and first):
                x, y = a + tx, b + ty
            else:
                x, y = x + a, y + b
            first = False
            if cmd in "Mm" and i == 0:
                sx, sy = x, y
            ring.append((x, y))
    if ring:
        out.append(ring)
    return out


def rdp(points, eps):
    """Douglas-Peucker: elimina los escalones de píxel y deja aristas rectas."""
    if len(points) < 3:
        return points
    a, b = np.array(points[0]), np.array(points[-1])
    pts = np.array(points)
    ab = b - a
    n = np.hypot(*ab)
    if n == 0:
        dist = np.hypot(*(pts - a).T)
    else:
        dist = np.abs(ab[0] * (pts[:, 1] - a[1]) - ab[1] * (pts[:, 0] - a[0])) / n
    i = int(dist.argmax())
    if dist[i] > eps:
        return rdp(points[:i + 1], eps)[:-1] + rdp(points[i:], eps)
    return [points[0], points[-1]]


def simplify_ring(ring, eps):
    if len(ring) < 4:
        return ring
    pts = np.array(ring)
    far = int(np.hypot(*(pts - pts[0]).T).argmax())       # parte el anillo por el punto más lejano
    half1 = rdp(ring[:far + 1], eps)
    half2 = rdp(ring[far:] + [ring[0]], eps)
    return half1[:-1] + half2[:-1]


def polygon_d(d, tx, ty, ox, oy, eps, s=1.0):
    """Anillos simplificados (eps en px de la imagen vectorizada) -> d en coordenadas finales (p*s + o)."""
    parts = []
    for ring in rings(d, tx, ty):
        r = simplify_ring(ring, eps)
        if len(r) >= 3:
            parts.append("M" + "L".join("{:g},{:g}".format(round(x * s + ox, 2), round(y * s + oy, 2)) for x, y in r) + "Z")
    return "".join(parts)


def ring_area(r):
    x, y = np.array(r).T
    return 0.5 * (np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def ring_perimeter(r):
    pts = np.array(r)
    return float(np.hypot(*(np.roll(pts, -1, 0) - pts).T).sum())


# ------------------------------------------------------------------ gato
def cat_mask(lum, blue):
    lav = dilate(blue > 18, 2)
    nonbg = (lum > 12) & ~lav
    closed = erode(dilate(nonbg, 4), 4)
    closed[860:] = False
    cat = flood(closed, (627, 600))
    outside = flood(~cat, (5, 5))
    # cierre: rellena las muescas donde las líneas oscuras entre facetas tocan el contorno
    return erode(dilate(~outside, 10), 10)


def build_cat(im, lum, blue):
    mask = cat_mask(lum, blue)
    ys, xs = np.nonzero(mask)
    x0, y0, x1, y1 = xs.min() - 8, ys.min() - 8, xs.max() + 9, ys.max() + 9

    # Los píxeles del contorno están oscurecidos por el antialias del JPEG. Se descartan (máscara
    # erosionada) y se prolonga hacia fuera el color de cada faceta; luego la silueta limpia recorta.
    # Mediana para quitar el ruido JPEG. Junto al contorno, además, un cierre en escala de grises
    # (máximo y luego mínimo, 7 px) borra las líneas oscuras finas que el original tiene en las
    # uniones entre facetas y que, al llegar al borde, dejaban muescas.
    src = Image.fromarray(im.astype(np.uint8))
    rgb_full = np.asarray(src.filter(ImageFilter.MedianFilter(5))).copy()
    closed = np.asarray(src.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.MedianFilter(5)))
    band = mask & ~erode(mask, 10)
    rgb_full[band] = closed[band]
    known = erode(mask, 4)
    for _ in range(12):
        # copia exacta del color de un vecino (sin promediar), para no crear tonos intermedios
        # que vtracer convertiría en franjas sueltas
        new = np.zeros_like(known)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            k = np.roll(np.roll(known, dy, 0), dx, 1) & ~known & ~new
            rgb_full[k] = np.roll(np.roll(rgb_full, dy, 0), dx, 1)[k]
            new |= k
        known |= new
    rgb = Image.fromarray(rgb_full).crop((x0, y0, x1, y1))
    alpha = Image.fromarray(np.where(dilate(mask, 4) & known, 255, 0).astype(np.uint8)).crop((x0, y0, x1, y1))
    paths = trace(Image.merge("RGBA", (*rgb.split(), alpha)), clustering="color-cluster", hierarchical="cutout",
                  mode="polygon", filter_speckle=6, color_precision=8, layer_difference=3,
                  corner_threshold=60, length_threshold=4.0, path_precision=1)
    faces = []
    for d, fill, (tx, ty) in paths:
        if int(fill[1:3], 16) > 200:
            continue                                   # los ojos se dibujan aparte, más limpios
        rs = [r for r in (simplify_ring(r, 1.8) for r in rings(d, tx, ty)) if len(r) >= 3]
        if not rs:
            continue
        area = abs(ring_area(rs[0])) - sum(abs(ring_area(r)) for r in rs[1:])
        per = ring_perimeter(rs[0])
        width = 2 * area / per if per else 0          # grosor medio de la región
        # astillas: franjas finas y alargadas que salen del borde difuminado entre facetas;
        # se eliminan y el hueco lo cubre el borde de las facetas vecinas
        if area < 80 or (width < 3.2 and per * per / max(area, 1) > 40):
            continue
        dd = "".join("M" + "L".join("{:g},{:g}".format(round(x + x0, 2), round(y + y0, 2)) for x, y in r) + "Z" for r in rs)
        faces.append((area, dd, fill))
    faces.sort(key=lambda f: -f[0])                    # grandes primero, detalles encima
    faces = [(dd, fill) for _, dd, fill in faces]
    eyes = build_eyes(lum, mask)

    # silueta (para recortar el triángulo alrededor del gato)
    # máscara suavizada (desenfoque + umbral) -> contorno recto; simplificación fina para no recortar facetas
    sil_img = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).crop((x0, y0, x1, y1))
    sil_img = sil_img.resize((sil_img.width * UP, sil_img.height * UP), Image.BICUBIC)
    sil_img = sil_img.filter(ImageFilter.GaussianBlur(1.5 * UP)).point(lambda v: 0 if v < 128 else 255)
    sil = trace(sil_img, clustering="bw", mode="polygon", filter_speckle=20 * UP, path_precision=1)
    sil_d = "".join(polygon_d(d, tx, ty, x0, y0, eps=4.0 * UP, s=1.0 / UP) for d, _, (tx, ty) in sil)
    return faces, eyes, sil_d, mask


def convex_hull(points):
    pts = sorted(set(map(tuple, points)))
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def build_eyes(lum, mask):
    """Cada ojo es un polígono blanco convexo: envolvente de sus píxeles (con media intensidad de borde)."""
    eyes = []
    bright = (lum > 140) & mask
    for xa, xb in ((370, 627), (627, 886)):
        ys, xs = np.nonzero(bright[:, xa:xb])
        # esquinas de cada píxel para que la envolvente cubra el área completa
        pts = np.concatenate([np.stack([xs + xa + dx, ys + dy], 1) for dx in (0, 1) for dy in (0, 1)])
        hull = simplify_ring([tuple(map(float, p)) for p in convex_hull(pts)], 1.0)
        eyes.append(("M" + "L".join("{:g},{:g}".format(x, y) for x, y in hull) + "Z", "#ffffff"))
    return eyes


# ------------------------------------------------------------------ triángulo
def build_triangle(blue, cat):
    core = blue > 40
    core[860:] = False
    ys, xs = np.nonzero(core)
    w = blue[ys, xs].astype(float)
    bottom = ys > 820
    yb = np.average(ys[bottom], weights=w[bottom])
    top = (~bottom) & (ys < 200)
    apex_x = np.average(xs[top], weights=w[top])
    left = (~bottom) & (xs < apex_x)
    right = (~bottom) & (xs > apex_x)
    # x = a*y + c para cada lado (ponderado por intensidad)
    al, cl = np.polyfit(ys[left], xs[left], 1, w=w[left])
    ar, cr = np.polyfit(ys[right], xs[right], 1, w=w[right])
    ya = (cr - cl) / (al - ar)
    apex = (al * ya + cl, ya)
    bl = (al * yb + cl, yb)
    br = (ar * yb + cr, yb)
    # grosor medio de la base (píxeles con más de media intensidad)
    band = blue[800:860, 300:560] > blue[800:860, 300:560].max() * 0.5
    width = float(band.sum(0).mean())
    rgb = np.asarray(Image.open(SRC).convert("RGB"))
    color = np.median(rgb[(blue > blue.max() * 0.6) & (np.arange(1254)[:, None] < 860)], axis=0).astype(int)
    # separación entre el gato y el trazo (en el original las líneas se cortan antes de tocarlo)
    gap = 1
    for k in range(1, 30):
        if (dilate(cat, k) & core).sum() > 15:
            gap = k
            break
    return [apex, bl, br], width, "#{:02x}{:02x}{:02x}".format(*color), gap


# ------------------------------------------------------------------ texto
def runs(cols):
    out, start = [], None
    for x, v in enumerate(list(cols) + [False]):
        if v and start is None:
            start = x
        elif not v and start is not None:
            out.append((start, x - 1))
            start = None
    return out


def trace_gray(gray, x0, y0, simplify=0.35):
    """gray: array 0..255 (255 = tinta). Devuelve el trazado d en coordenadas finales."""
    img = Image.fromarray(np.clip(255 - gray, 0, 255).astype(np.uint8))
    img = img.resize((img.width * TEXT_UP, img.height * TEXT_UP), Image.BICUBIC)
    img = img.filter(ImageFilter.GaussianBlur(TEXT_UP * 0.45))     # suaviza el ruido JPEG del borde
    paths = trace(img, clustering="bw", mode="polygon", filter_speckle=6 * TEXT_UP, path_precision=1)
    return "".join(polygon_d(d, tx, ty, x0, y0, eps=simplify * TEXT_UP, s=1.0 / TEXT_UP) for d, _, (tx, ty) in paths)


def build_wordmark(lum, blue):
    y0, y1, x0, x1 = 885, 1015, 245, 1010
    acc = blue[y0:y1, x0:x1].astype(float)
    accent_ink = np.clip((acc - 10) * 255.0 / 50, 0, 255)
    white_ink = np.clip((lum[y0:y1, x0:x1] - 30) * 255.0 / 170, 0, 255)
    white_ink[accent_ink > 60] = 0
    return trace_gray(white_ink, x0, y0), build_accent(blue)


def build_accent(blue):
    """El trazo lavanda de la X es un rectángulo girado: se ajusta su eje (PCA), largo y ancho."""
    y0, y1, x0, x1 = 885, 960, 925, 1010
    w = np.clip((blue[y0:y1, x0:x1].astype(float) - 10) / 50.0, 0, 1)
    ys, xs = np.nonzero(w > 0.05)
    wt = w[ys, xs]
    pts = np.stack([xs + x0 + 0.5, ys + y0 + 0.5], 1)
    c = np.average(pts, 0, weights=wt)
    cov = np.cov((pts - c).T, aweights=wt)
    u = np.linalg.eigh(cov)[1][:, -1]                  # eje largo
    v = np.array([-u[1], u[0]])
    core = w[ys, xs] > 0.5
    proj = (pts[core] - c) @ u
    length = proj.max() - proj.min() + 1
    mid = (proj.max() + proj.min()) / 2
    width = wt.sum() / length                          # área / largo
    c = c + u * mid
    corners = [c + u * a * length / 2 + v * b * width / 2 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    return "M" + "L".join("{:g},{:g}".format(round(x, 2), round(y, 2)) for x, y in corners) + "Z"


FONT = Path(__file__).resolve().parent / "fonts" / "Roboto-Regular-subset.ttf"   # SIL OFL 1.1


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
    """'TECHNOLOGIES' con la tipografía real del logo (Roboto Regular) y las dos rayas.

    El original pone 'TECNOLOGIES': se mide en la imagen la altura de mayúsculas, la línea base y el
    ancho del texto, se calcula el espaciado entre letras que reproduce exactamente 'TECNOLOGIES'
    y con ese mismo espaciado se compone 'TECHNOLOGIES', centrado en el mismo punto."""
    from fontTools.ttLib import TTFont
    font = TTFont(str(FONT))
    gs = font.getGlyphSet()

    band = blue[1035:1090].astype(float)
    ink = band > 18
    rows = np.nonzero(ink[:, 350:905].any(1))[0]
    cap_top, baseline = 1035 + rows.min(), 1035 + rows.max() + 1          # en px del original
    cols = np.nonzero(ink[:, 350:905].any(0))[0]
    text_l, text_r = 350 + cols.min(), 350 + cols.max() + 1
    scale = (baseline - cap_top) / font["OS/2"].sCapHeight

    lo, hi = -20.0, 80.0                                                   # espaciado (px) por bisección
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _word(font, "TECNOLOGIES", scale, mid)[2] < text_r - text_l else (lo, mid)
    track = (lo + hi) / 2

    placed, ink_l, width = _word(font, "TECHNOLOGIES", scale, track)
    left = (text_l + text_r) / 2 - width / 2
    d = ""
    for g, x in placed:
        pen = SVGPathPen(gs)
        gs[g].draw(TransformPen(pen, (scale, 0, 0, -scale, left + (x - ink_l) * scale, baseline)))
        d += pen.getCommands()

    # rayas: mismo grosor, extremo exterior fijo y la misma separación con el texto
    line_rows = np.nonzero((blue[1050:1070, 264:340] > 18).mean(1) > 0.9)[0]
    ly0, ly1 = 1050 + line_rows.min(), 1050 + line_rows.max() + 1
    lcols = np.nonzero((blue[ly0:ly1, :] > 18).all(0))[0]
    outer_l, outer_r = lcols.min(), lcols.max() + 1
    inner_l = lcols[lcols < text_l].max() + 1
    inner_r = lcols[lcols > text_r].min()
    sep_l, sep_r = text_l - inner_l, inner_r - text_r
    for a, b in ((outer_l, left - sep_l), (left + width + sep_r, outer_r)):
        d += "M{0:g},{2:g}H{1:g}V{3:g}H{0:g}Z".format(round(a, 2), round(b, 2), ly0 - 0.4, ly1 + 0.4)
    return d


# ------------------------------------------------------------------ SVG
ANIMATION_CSS = """<style>
    .rx-triangle { stroke-dasharray: 100; stroke-dashoffset: 100; animation: rx-draw 1.2s .1s cubic-bezier(.65,0,.35,1) forwards; }
    .rx-cat { transform-box: view-box; transform-origin: 627px 600px; opacity: 0; animation: rx-in .8s .35s ease-out forwards; }
    .rx-eye { transform-box: fill-box; transform-origin: center; opacity: 0;
              animation: rx-on .5s 1s ease-out forwards, rx-intro .9s 1.8s ease-in-out, rx-blink 7s 4s ease-in-out infinite; }
    @keyframes rx-draw { to { stroke-dashoffset: 0; } }
    @keyframes rx-in { from { opacity: 0; transform: scale(.94); } to { opacity: 1; transform: scale(1); } }
    @keyframes rx-on { 0% { opacity: 0; } 40% { opacity: 1; } 55% { opacity: .35; } 100% { opacity: 1; } }
    @keyframes rx-intro { 0%, 100% { transform: scaleY(1); } 18% { transform: scaleY(.06); } 36% { transform: scaleY(1); }
                          58% { transform: scaleY(.06); } 76% { transform: scaleY(1); } }
    @keyframes rx-blink { 0%, 94%, 100% { transform: scaleY(1); } 97% { transform: scaleY(.06); } }
    @media (prefers-reduced-motion: reduce) {
      .rx-triangle, .rx-cat, .rx-eye { animation: none; opacity: 1; stroke-dashoffset: 0; }
    }
  </style>"""


def fmt(p):
    return "{:g},{:g}".format(round(p[0], 1), round(p[1], 1))


def mark(uid, faces, eyes, sil_d, tri, tri_w, tri_color, gap):
    # Dos pasadas del mismo arte: primero solo bordes gruesos (rellenan las juntas entre facetas)
    # y encima solo rellenos. Así no hay líneas oscuras entre facetas ni se engordan las finas.
    art = "\n      ".join('<path d="{0}" fill="{1}" stroke="{1}"/>'.format(d, f) for d, f in faces)
    eye_paths = "".join('<path class="rx-eye" d="{}" fill="{}"/>'.format(d, f) for d, f in eyes)
    triangle = ('<polygon class="rx-triangle" points="{}" fill="none" stroke="{}" stroke-width="{:g}" '
                'stroke-linejoin="miter" mask="url(#{}-cut)" pathLength="100"/>').format(
        " ".join(fmt(p) for p in tri), tri_color, round(tri_w, 1), uid)
    return """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
      <rect width="1254" height="1254" fill="#fff"/>
      <path d="{sil}" fill="#000" stroke="#000" stroke-width="{gw}" stroke-linejoin="round"/>
    </mask>
    <clipPath id="{u}-sil"><path d="{sil}"/></clipPath>
    <g id="{u}-art">
      {art}
    </g>
  </defs>
  {tri}
  <g class="rx-cat" clip-path="url(#{u}-sil)">
    <path d="{sil}" fill="#262626"/>
    <use href="#{u}-art" xlink:href="#{u}-art" stroke-width="16" stroke-linejoin="round"/>
    <use href="#{u}-art" xlink:href="#{u}-art" stroke-width="0"/>
    <g class="rx-eyes">{eyes}</g>
  </g>""".format(u=uid, sil=sil_d, gw=gap * 2, tri=triangle, art=art, eyes=eye_paths)


def svg(viewbox, body, title, extra=""):
    return """<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="{vb}" role="img" aria-labelledby="t">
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
    faces, eyes, sil_d, cat = build_cat(im, lum, blue)
    tri, tri_w, tri_color, gap = build_triangle(blue, cat)
    white_d, accent_d = build_wordmark(lum, blue)
    tagline_d = build_tagline(blue)
    print("gato: {} facetas, {} ojos | triángulo {} grosor {:.1f} color {} separación {}px".format(
        len(faces), len(eyes), [fmt(p) for p in tri], tri_w, tri_color, gap))

    words = """<g class="rx-wordmark">
    <path d="{w}" fill="#ffffff" fill-rule="evenodd"/>
    <path d="{a}" fill="{c}" fill-rule="evenodd"/>
    <path class="rx-tagline" d="{t}" fill="{c}"/>
  </g>""".format(w=white_d, a=accent_d, t=tagline_d, c=tri_color)

    OUT.mkdir(parents=True, exist_ok=True)
    mark_vb = "222 150 812 712"
    files = {
        "robix-logo.svg": svg("200 140 854 965", mark("rl", faces, eyes, sil_d, tri, tri_w, tri_color, gap) + "\n  " + words, "Robix Technologies"),
        "robix-mark.svg": svg(mark_vb, mark("rm", faces, eyes, sil_d, tri, tri_w, tri_color, gap), "Robix Technologies"),
        "robix-mark-animated.svg": svg(mark_vb, mark("ra", faces, eyes, sil_d, tri, tri_w, tri_color, gap), "Robix Technologies", ANIMATION_CSS + "\n  "),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print("ok", OUT / name, "{:.0f} KB".format(len(content) / 1024))
    inject_into_index(files["robix-mark-animated.svg"])


if __name__ == "__main__":
    main()
