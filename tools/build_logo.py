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
  robix-mark-animated.svg  Símbolo animado: el gato abre la boca y vuelve a la pose del logo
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

# Corte de la mandíbula (sigue las aristas de las facetas bajo la boca, en px del original)
JAW_CUT = [(536, 813), (560, 810), (628, 793), (698, 810), (722, 813)]
JAW_DROP = 34               # px que baja la mandíbula al rugir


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


# ------------------------------------------------------------------ gato
def cat_mask(lum, blue):
    lav = dilate(blue > 18, 2)
    nonbg = (lum > 12) & ~lav
    closed = erode(dilate(nonbg, 4), 4)
    closed[860:] = False
    cat = flood(closed, (627, 600))
    outside = flood(~cat, (5, 5))
    return ~outside


def build_cat(im, lum, blue):
    mask = cat_mask(lum, blue)
    ys, xs = np.nonzero(mask)
    x0, y0, x1, y1 = xs.min() - 4, ys.min() - 4, xs.max() + 5, ys.max() + 5

    rgb = Image.fromarray(im.astype(np.uint8)).crop((x0, y0, x1, y1)).filter(ImageFilter.MedianFilter(5))
    alpha = Image.fromarray(np.where(dilate(mask, 2), 255, 0).astype(np.uint8)).crop((x0, y0, x1, y1))
    paths = trace(Image.merge("RGBA", (*rgb.split(), alpha)), clustering="color-cluster", hierarchical="cutout",
                  mode="polygon", filter_speckle=6, color_precision=8, layer_difference=3,
                  corner_threshold=60, length_threshold=4.0, path_precision=1)
    faces = []
    for d, fill, (tx, ty) in paths:
        if int(fill[1:3], 16) > 200:
            continue                                   # los ojos se dibujan aparte, más limpios
        dd = polygon_d(d, tx, ty, x0, y0, eps=1.8)
        if dd:
            faces.append((dd, fill))
    eyes = build_eyes(lum, mask)

    # silueta (para recortar el triángulo alrededor del gato)
    sil_img = Image.fromarray(np.where(mask, 0, 255).astype(np.uint8)).crop((x0, y0, x1, y1))
    sil_img = sil_img.resize((sil_img.width * UP, sil_img.height * UP), Image.BICUBIC)
    sil = trace(sil_img, clustering="bw", mode="polygon", filter_speckle=20 * UP, path_precision=1)
    sil_d = "".join(polygon_d(d, tx, ty, x0, y0, eps=1.6 * UP, s=1.0 / UP) for d, _, (tx, ty) in sil)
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
    return trace_gray(white_ink, x0, y0), trace_gray(accent_ink, x0, y0)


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
    .rx-triangle { stroke-dasharray: 100; stroke-dashoffset: 100; animation: rx-draw 1.1s .1s cubic-bezier(.65,0,.35,1) forwards; }
    .rx-cat { transform-box: view-box; transform-origin: 627px 640px; opacity: 0; animation: rx-in .7s .35s ease-out forwards; }
    .rx-eyes { opacity: 0; animation: rx-eyes 3.4s .35s forwards; }
    .rx-jaw  { animation: rx-jaw 3.4s .35s ease-in-out forwards; }
    .rx-mouth { transform-box: view-box; transform-origin: 628px 793px; transform: scaleY(0); animation: rx-mouth 3.4s .35s ease-in-out forwards; }
    .rx-fangs { opacity: 0; animation: rx-fangs 3.4s .35s ease-in-out forwards; }
    @keyframes rx-draw { to { stroke-dashoffset: 0; } }
    @keyframes rx-in { from { opacity: 0; transform: scale(.92); } to { opacity: 1; transform: scale(1); } }
    @keyframes rx-eyes { 0%,25% { opacity: 0; } 30% { opacity: 1; } 34% { opacity: .2; } 38%,100% { opacity: 1; } }
    @keyframes rx-jaw {
      0%,40% { transform: translateY(0); }
      50%,58%,66% { transform: translateY(DROP1px); }
      54% { transform: translateY(DROP2px); }
      62% { transform: translateY(DROP3px); }
      80%,100% { transform: translateY(0); }
    }
    @keyframes rx-mouth {
      0%,40% { transform: scaleY(0); }
      50%,58%,66% { transform: scaleY(1); }
      54% { transform: scaleY(.83); }
      62% { transform: scaleY(.88); }
      80%,100% { transform: scaleY(0); }
    }
    @keyframes rx-fangs { 0%,43% { opacity: 0; } 48%,70% { opacity: 1; } 77%,100% { opacity: 0; } }
    @media (prefers-reduced-motion: reduce) {
      .rx-triangle, .rx-cat, .rx-eyes, .rx-jaw, .rx-mouth, .rx-fangs { animation: none; opacity: 1; stroke-dashoffset: 0; }
      .rx-mouth { transform: scaleY(0); }
      .rx-fangs { opacity: 0; }
    }
  </style>""".replace("DROP1", str(JAW_DROP)).replace("DROP2", str(round(JAW_DROP * .83))).replace("DROP3", str(round(JAW_DROP * .88)))


def fmt(p):
    return "{:g},{:g}".format(round(p[0], 1), round(p[1], 1))


def mark(uid, faces, eyes, sil_d, tri, tri_w, tri_color, gap, animated):
    art = "\n      ".join('<path d="{}" fill="{}"/>'.format(d, f) for d, f in faces)
    eye_paths = "".join('<path d="{}" fill="{}"/>'.format(d, f) for d, f in eyes)
    first, last = JAW_CUT[0], JAW_CUT[-1]
    jaw_poly = " ".join(fmt(p) for p in JAW_CUT) + " {:g},880 {:g},880".format(last[0], first[0])
    head_clip = "M0,0H1254V1254H0Z M" + " L".join(fmt(p) for p in JAW_CUT) + " L{:g},880 L{:g},880Z".format(last[0], first[0])
    (lx, ly), (cx, cy), (rx, ry) = JAW_CUT[1], JAW_CUT[2], JAW_CUT[3]
    D = JAW_DROP
    # la parte inferior de la boca sigue el borde superior de la barbilla (rombo bajo el hocico)
    mouth = " ".join(fmt(p) for p in [(lx, ly), (cx, cy), (rx, ry), (cx + 44, cy + 28 + D), (cx, cy + 2 + D), (cx - 45, cy + 28 + D)])
    fang_l = " ".join(fmt(p) for p in [(cx - 26, cy + 3.5), (cx - 12, cy + 0.5), (cx - 18, cy + 22)])
    fang_r = " ".join(fmt(p) for p in [(cx + 26, cy + 3.5), (cx + 12, cy + 0.5), (cx + 18, cy + 22)])

    defs = """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="1254" height="1254">
      <rect width="1254" height="1254" fill="#fff"/>
      <path d="{sil}" fill="#000" stroke="#000" stroke-width="{gw}" stroke-linejoin="round"/>
    </mask>
    <clipPath id="{u}-sil"><path d="{sil}"/></clipPath>""".format(u=uid, sil=sil_d, gw=gap * 2)
    if animated:
        defs += """
    <g id="{u}-art" clip-path="url(#{u}-sil)">
      {art}
    </g>
    <clipPath id="{u}-head"><path clip-rule="evenodd" d="{hc}"/></clipPath>
    <clipPath id="{u}-jaw"><polygon points="{jp}"/></clipPath>""".format(u=uid, art=art, hc=head_clip, jp=jaw_poly)
    defs += "\n  </defs>"

    triangle = ('<polygon class="rx-triangle" points="{}" fill="none" stroke="{}" stroke-width="{:g}" '
                'stroke-linejoin="miter" mask="url(#{}-cut)" pathLength="100"/>').format(
        " ".join(fmt(p) for p in tri), tri_color, round(tri_w, 1), uid)

    if animated:
        cat = """<g class="rx-cat">
    <g class="rx-mouth"><polygon points="{m}" fill="#1b0f2b"/><polygon points="{m}" fill="{c}" opacity=".3"/></g>
    <g class="rx-fangs"><polygon points="{fl}" fill="#f2f2ff"/><polygon points="{fr}" fill="#f2f2ff"/></g>
    <g class="rx-jaw" clip-path="url(#{u}-jaw)"><use href="#{u}-art" xlink:href="#{u}-art"/></g>
    <g class="rx-head" clip-path="url(#{u}-head)"><use href="#{u}-art" xlink:href="#{u}-art"/></g>
    <g class="rx-eyes">{eyes}</g>
  </g>""".format(m=mouth, c=tri_color, fl=fang_l, fr=fang_r, u=uid, eyes=eye_paths)
    else:
        cat = """<g class="rx-cat" clip-path="url(#{u}-sil)">
      {art}
      {eyes}
  </g>""".format(u=uid, art=art, eyes=eye_paths)
    return defs + "\n  " + triangle + "\n  " + cat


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
        "robix-logo.svg": svg("200 140 854 965", mark("rl", faces, eyes, sil_d, tri, tri_w, tri_color, gap, False) + "\n  " + words, "Robix Technologies"),
        "robix-mark.svg": svg(mark_vb, mark("rm", faces, eyes, sil_d, tri, tri_w, tri_color, gap, False), "Robix Technologies"),
        "robix-mark-animated.svg": svg(mark_vb, mark("ra", faces, eyes, sil_d, tri, tri_w, tri_color, gap, True), "Robix Technologies", ANIMATION_CSS + "\n  "),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print("ok", OUT / name, "{:.0f} KB".format(len(content) / 1024))
    inject_into_index(files["robix-mark-animated.svg"])


if __name__ == "__main__":
    main()
