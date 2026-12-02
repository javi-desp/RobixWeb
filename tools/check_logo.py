"""
Comprobaciones de calidad del logo (python tools/check_logo.py):

  1. Simetría: cada faceta del gato tiene su reflejo exacto respecto al eje (geometría y color;
     la única excepción permitida es la frente, con luz distinta a cada lado en el diseño).
  2. Cobertura: rasterizando a 4x, cada punto del interior de la silueta está cubierto por una
     y solo una faceta (ni huecos ni solapes entre facetas).
  3. Fidelidad: diferencia media de color de cada faceta respecto al logo original.

Termina con código 1 si alguna comprobación falla.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_logo as B                                     # noqa: E402

SS = 4                                                     # supermuestreo
ok = True

faces, eyes, ring = B.build_cat()
allf = faces + eyes

# 1. simetría --------------------------------------------------------------------------
def key(pts):
    return tuple(sorted((round(x, 3), round(y, 3)) for x, y in pts))

def mirror(pts):
    return [(2 * B.AX - x, y) for x, y in pts]

by_key = {key(p): c for p, c in allf}
asym = []
for p, c in allf:
    mk = key(mirror(p))
    if mk not in by_key:
        asym.append(("sin reflejo", p))
    elif by_key[mk] != c and not {c, by_key[mk]} == {"#3d3d3d", "#313131"}:
        asym.append(("color distinto", p, c, by_key[mk]))
sil_sym = key(ring) == key(mirror(ring))
print("1. Simetría: {} facetas, {} sin pareja exacta; silueta simétrica: {}".format(len(allf), len(asym), sil_sym))
ok &= not asym and sil_sym

# 2. cobertura ----------------------------------------------------------------------------
W = 1254 * SS
cnt = np.zeros((W, W), np.uint8)
for p, _ in allf:
    m = Image.new("L", (W, W), 0)
    ImageDraw.Draw(m).polygon([(x * SS, y * SS) for x, y in p], fill=1)
    cnt += np.asarray(m)
sil = Image.new("L", (W, W), 0)
ImageDraw.Draw(sil).polygon([(x * SS, y * SS) for x, y in ring], fill=1)
sil = np.asarray(sil).astype(bool)
# se ignoran los píxeles justo sobre aristas (ahí el rasterizador cuenta las dos caras)
edge = np.zeros_like(sil)
for p, _ in allf:
    e = Image.new("L", (W, W), 0)
    ImageDraw.Draw(e).line([(x * SS, y * SS) for x, y in p + p[:1]], fill=1, width=3)
    edge |= np.asarray(e).astype(bool)
inner = sil & ~edge
gaps = int((inner & (cnt == 0)).sum())
over = int((inner & (cnt > 1)).sum())
print("2. Cobertura: huecos {} px, solapes {} px (a {}x)".format(gaps, over, SS))
ok &= gaps == 0 and over == 0

# 3. fidelidad ----------------------------------------------------------------------------
orig = np.asarray(Image.open(B.SRC).convert("RGB")).astype(float)
errs = []
for p, c in allf:
    m = Image.new("L", (1254, 1254), 0)
    cx, cy = np.mean(p, 0)
    shrunk = [(cx + (x - cx) * 0.8, cy + (y - cy) * 0.8) for x, y in p]   # interior, lejos de aristas
    ImageDraw.Draw(m).polygon(shrunk, fill=1)
    m = np.asarray(m).astype(bool)
    if m.sum() < 10:
        continue
    col = np.array([int(c[i:i + 2], 16) for i in (1, 3, 5)], float)
    errs.append(np.abs(orig[m] - col).mean())
print("3. Fidelidad: error medio por faceta {:.1f} niveles (máx {:.1f}) sobre 255".format(np.mean(errs), np.max(errs)))
ok &= np.max(errs) < 12

print("RESULTADO:", "OK" if ok else "FALLA")
sys.exit(0 if ok else 1)
