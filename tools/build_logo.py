"""
Genera los SVG del logo de Robix Technologies a partir de una geometria low-poly
trazada sobre el logo original (assets/img/logo-reference.jpg, lienzo 1254x1254).

Uso:  python tools/build_logo.py

Salida (assets/logo/):
  robix-logo.svg           Logo completo (simbolo + ROBIX + TECHNOLOGIES)
  robix-mark.svg           Solo el simbolo (gato + triangulo)
  robix-mark-animated.svg  Simbolo animado: el gato abre la boca y vuelve a la pose del logo
  index.html               Se incrusta el simbolo animado en el hero (marcadores LOGO:START/END)

El gato es simetrico: solo se definen los vertices de la mitad izquierda y se reflejan.
"""
from pathlib import Path

W = 1254                 # ancho del lienzo de referencia
CX = W / 2               # eje de simetria
LAVENDER = "#8186d1"     # color de acento del logo
WHITE = "#ffffff"
OUT = Path(__file__).resolve().parent.parent / "assets" / "logo"

# ---------------------------------------------------------------- geometria
# Vertices de la mitad izquierda (los del eje central llevan x = CX)
V = {
    "A": (373, 347),   # punta oreja
    "B": (548, 455),   # base interior oreja
    "C": (CX, 443),    # parte superior de la cabeza
    "D": (432, 470),   # pliegue interno de la oreja
    "E": (410, 568),   # mejilla superior exterior
    "F": (548, 520),   # frente
    "G": (CX, 572),    # arranque del puente nasal
    "H": (550, 628),   # lagrimal
    "I": (393, 642),   # mejilla (punto mas ancho)
    "Q": (500, 706),   # bajo el ojo
    "J": (452, 730),   # mandibula lateral
    "L": (590, 690),   # lateral del hocico
    "N": (CX, 736),    # punta de la nariz
    "K": (536, 766),   # comisura
    "M": (CX, 776),    # centro de la boca
    "P": (586, 812),   # barbilla lateral
    "O": (CX, 838),    # barbilla
}


def pt(name, side):
    x, y = V[name]
    if side == "R" and x != CX:
        x = W - x
    return (x, y)


# Triangulos de la cara (mitad izquierda) con su tono; la derecha se refleja algo mas oscura.
FACE = [
    ("ABD", 0x40), ("ADE", 0x2c), ("DBF", 0x36), ("DFE", 0x27),     # oreja
    ("BCF", 0x3b), ("CGF", 0x2e),                                    # frente
    ("EFH", 0x39), ("FGH", 0x22), ("EHI", 0x30),                     # pomulo
    ("IHQ", 0x3c), ("IQJ", 0x2a), ("HLQ", 0x45), ("HGL", 0x27),      # bajo el ojo
    ("GNL", 0x4c), ("QLK", 0x31), ("JQK", 0x20), ("LNK", 0x1c),      # hocico
    ("KNM", 0x24), ("JKP", 0x1d),                                    # labio / lateral
]
JAW = [("KMP", 0x2b), ("PMO", 0x15)]                                 # mandibula (se mueve)

SILHOUETTE = ["A", "B", "C", "B'", "A'", "E'", "I'", "J'", "P'", "O", "P", "J", "I", "E"]


def hexgray(v):
    v = max(0, min(255, v))
    return "#{0:02x}{0:02x}{0:02x}".format(v)


def fmt(p):
    return "{:g},{:g}".format(round(p[0], 1), round(p[1], 1))


def poly(names, side, color, extra=""):
    pts = " ".join(fmt(pt(n, side)) for n in names)
    # trazo del mismo color para evitar finas lineas entre facetas
    return '<polygon points="{}" fill="{c}" stroke="{c}" stroke-width="1.2" stroke-linejoin="round"{e}/>'.format(
        pts, c=color, e=extra)


def faces(tris):
    out = []
    for names, shade in tris:
        out.append(poly(names, "L", hexgray(shade)))
        out.append(poly(names, "R", hexgray(shade - 9)))
    return "\n    ".join(out)


def silhouette_points():
    pts = []
    for n in SILHOUETTE:
        side = "R" if n.endswith("'") else "L"
        pts.append(fmt(pt(n.rstrip("'"), side)))
    return " ".join(pts)


TRIANGLE = "630,176 247,838 1011,838"
EYE_L = [(480, 624), (552, 630), (522, 669)]
EYE_R = [(W - x, y) for x, y in EYE_L]
NOSE = [(607, 722), (647, 722), (CX, 744)]
JAW_DROP = 42  # px que baja la mandibula al abrir la boca
MOUTH = [V["K"], V["M"], (W - V["K"][0], V["K"][1]),
         (W - V["K"][0], V["K"][1] + JAW_DROP), (CX, V["M"][1] + JAW_DROP), (V["K"][0], V["K"][1] + JAW_DROP)]
FANG_L = [(596, 772), (612, 774), (605, 800)]
FANG_R = [(W - x, y) for x, y in FANG_L]


def pts(lst):
    return " ".join(fmt(p) for p in lst)


def mark_body(uid):
    """Simbolo: triangulo (recortado por la silueta del gato) + gato."""
    return """<defs>
    <mask id="{u}-cut" maskUnits="userSpaceOnUse" x="0" y="0" width="{w}" height="{w}">
      <rect width="{w}" height="{w}" fill="#fff"/>
      <polygon points="{sil}" fill="#000" stroke="#000" stroke-width="44" stroke-linejoin="round"/>
    </mask>
    <radialGradient id="{u}-eye" cx="50%" cy="50%" r="60%">
      <stop offset="0" stop-color="#ffffff"/>
      <stop offset="1" stop-color="#d9dbff"/>
    </radialGradient>
  </defs>
  <polygon class="rx-triangle" points="{tri}" fill="none" stroke="{lav}" stroke-width="7"
           stroke-linejoin="miter" mask="url(#{u}-cut)" pathLength="100"/>
  <g class="rx-cat">
    <g class="rx-mouth">
      <polygon points="{mouth}" fill="#1b0f2b"/>
      <polygon points="{mouth}" fill="{lav}" opacity=".3"/>
    </g>
    <g class="rx-fangs">
      <polygon points="{fl}" fill="#f2f2ff"/>
      <polygon points="{fr}" fill="#f2f2ff"/>
    </g>
    <g class="rx-jaw">
    {jaw}
    </g>
    <g class="rx-head">
    {face}
    <polygon points="{nose}" fill="#0d0d0d"/>
    <g class="rx-eyes">
      <polygon points="{el}" fill="url(#{u}-eye)"/>
      <polygon points="{er}" fill="url(#{u}-eye)"/>
    </g>
    </g>
  </g>""".format(
        u=uid, w=W, sil=silhouette_points(), tri=TRIANGLE, lav=LAVENDER,
        mouth=pts(MOUTH), fl=pts(FANG_L), fr=pts(FANG_R),
        jaw=faces(JAW), face=faces(FACE), nose=pts(NOSE),
        el=pts(EYE_L), er=pts(EYE_R))


# Letras ROBIX dibujadas como trazos (altura de mayuscula 900-1000)
ROBIX_WHITE = " ".join([
    # R
    "M272,1000 V909 H354 Q372,909 372,927 V939 Q372,957 354,957 H281 M322,957 L376,1000",
    # O
    "M452,909 H530 Q546,909 546,925 V975 Q546,991 530,991 H452 Q436,991 436,975 V925 Q436,909 452,909 Z",
    # B
    "M618,991 V909 H696 Q712,909 712,925 V933 Q712,949 696,949 H627 M696,949 H700 Q716,949 716,965 V975 Q716,991 700,991 H618",
    # I
    "M781,900 V1000",
    # X (sin el brazo superior derecho, que va en lavanda)
    "M842,900 L986,1000 M842,1000 L914,950",
])
ROBIX_ACCENT = "M914,950 L986,900"


def wordmark():
    return """<g class="rx-wordmark" fill="none" stroke-width="18" stroke-linejoin="round">
    <path d="{w}" stroke="{white}"/>
    <path d="{a}" stroke="{lav}"/>
  </g>
  <g class="rx-tagline">
    <line x1="262" y1="1062" x2="322" y2="1062" stroke="{lav}" stroke-width="4"/>
    <line x1="932" y1="1062" x2="994" y2="1062" stroke="{lav}" stroke-width="4"/>
    <text x="636" y="1078" text-anchor="middle" fill="{lav}" font-size="46" letter-spacing="18"
          font-family="Montserrat, 'Segoe UI', Helvetica, Arial, sans-serif">TECHNOLOGIES</text>
  </g>""".format(w=ROBIX_WHITE, a=ROBIX_ACCENT, white=WHITE, lav=LAVENDER)


ANIMATION_CSS = """<style>
    .rx-triangle { stroke-dasharray: 100; stroke-dashoffset: 100; animation: rx-draw 1.1s .1s cubic-bezier(.65,0,.35,1) forwards; }
    .rx-cat { transform-box: view-box; transform-origin: 627px 640px; opacity: 0; animation: rx-in .7s .35s ease-out forwards; }
    .rx-eyes { opacity: 0; animation: rx-eyes 3.4s .35s forwards; }
    .rx-head { animation: rx-head 3.4s .35s ease-in-out forwards; }
    .rx-jaw  { animation: rx-jaw  3.4s .35s ease-in-out forwards; }
    .rx-mouth { transform-box: view-box; transform-origin: 627px 766px; transform: scaleY(0); animation: rx-mouth 3.4s .35s ease-in-out forwards; }
    .rx-fangs { opacity: 0; animation: rx-fangs 3.4s .35s ease-in-out forwards; }
    @keyframes rx-draw { to { stroke-dashoffset: 0; } }
    @keyframes rx-in { from { opacity: 0; transform: scale(.92); } to { opacity: 1; transform: scale(1); } }
    @keyframes rx-eyes { 0%,25% { opacity: 0; } 30% { opacity: 1; } 34% { opacity: .2; } 38%,100% { opacity: 1; } }
    @keyframes rx-head {
      0%,40% { transform: translateY(0); }
      50%,64% { transform: translateY(-10px); }
      78%,100% { transform: translateY(0); }
    }
    @keyframes rx-jaw {
      0%,40% { transform: translateY(0); }
      50% { transform: translateY(42px); }
      54% { transform: translateY(35px); }
      58% { transform: translateY(42px); }
      62% { transform: translateY(36px); }
      66% { transform: translateY(42px); }
      80%,100% { transform: translateY(0); }
    }
    @keyframes rx-mouth {
      0%,40% { transform: scaleY(0); }
      50% { transform: scaleY(1); }
      54% { transform: scaleY(.83); }
      58% { transform: scaleY(1); }
      62% { transform: scaleY(.86); }
      66% { transform: scaleY(1); }
      80%,100% { transform: scaleY(0); }
    }
    @keyframes rx-fangs { 0%,42% { opacity: 0; } 47%,72% { opacity: 1; } 78%,100% { opacity: 0; } }
    @media (prefers-reduced-motion: reduce) {
      .rx-triangle, .rx-cat, .rx-eyes, .rx-head, .rx-jaw, .rx-mouth, .rx-fangs { animation: none; opacity: 1; stroke-dashoffset: 0; }
      .rx-mouth { transform: scaleY(0); }
      .rx-fangs { opacity: 0; }
    }
  </style>"""


def svg(viewbox, body, title, extra=""):
    return """<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-labelledby="t">
  <title id="t">{title}</title>
  {extra}{body}
</svg>
""".format(vb=viewbox, body=body, title=title, extra=extra)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    mark_vb = "222 150 814 712"
    files = {
        "robix-logo.svg": svg("200 140 854 970", mark_body("rl") + "\n  " + wordmark(), "Robix Technologies"),
        "robix-mark.svg": svg(mark_vb, mark_body("rm"), "Robix Technologies"),
        "robix-mark-animated.svg": svg(mark_vb, mark_body("ra"), "Robix Technologies", ANIMATION_CSS + "\n  "),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding="utf-8")
        print("ok", OUT / name)
    inject_into_index(files["robix-mark-animated.svg"])


def inject_into_index(svg_markup):
    """Incrusta el simbolo animado en index.html (entre los marcadores LOGO:START / LOGO:END).
    Incrustado se puede reiniciar la animacion desde JS y no depende de como el navegador
    anime los SVG cargados como <img>."""
    index = OUT.parent.parent / "index.html"
    html = index.read_text(encoding="utf-8")
    start = html.index("-->", html.index("<!-- LOGO:START")) + 3
    end = html.index("<!-- LOGO:END -->")
    inline = svg_markup.strip().replace('role="img" aria-labelledby="t"', 'aria-hidden="true" focusable="false"', 1)
    inline = inline.replace('<title id="t">Robix Technologies</title>', "", 1)
    index.write_text(html[:start] + inline + html[end:], encoding="utf-8")
    print("ok", index, "(logo incrustado)")


if __name__ == "__main__":
    main()
