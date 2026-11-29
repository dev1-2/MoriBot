import numpy as np, math
from PIL import Image, ImageDraw, ImageFont

def _look(elev, azim):
    e, a = math.radians(elev), math.radians(azim)
    fwd = -np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])  # Blickrichtung
    right = np.cross(fwd, [0, 0, 1]); right /= np.linalg.norm(right)
    up = np.cross(right, fwd)
    return fwd, right, up

def render(items, out, elev=25, azim=-60, W=1200, H=900, title=None, sub=None, bg=(24, 27, 33), fit=None, ssaa=2):
    """Z-Buffer-Rasterizer. items: (V, T, rgb 0..1)."""
    fwd, right, up = _look(elev, azim)
    Wp, Hp = W * ssaa, H * ssaa
    allv = np.concatenate([it[0] for it in items])
    pts2 = np.stack([allv @ right, allv @ up], 1)
    if fit is None:
        mn, mx = pts2.min(0), pts2.max(0)
    else:
        mn, mx = fit
    sc = 0.86 * min(Wp / (mx[0] - mn[0]), Hp / (mx[1] - mn[1])); c = (mn + mx) / 2
    zb = np.full((Hp, Wp), np.inf, np.float32); img = np.zeros((Hp, Wp, 3), np.float32); img[:] = np.array(bg) / 255
    light = -fwd * 0.55 + np.array([0.35, -0.25, 0.8]); light /= np.linalg.norm(light)
    for V, T, col in items:
        sx = (V @ right - c[0]) * sc + Wp / 2; sy = Hp / 2 - (V @ up - c[1]) * sc; sz = V @ fwd
        tri = V[T]; n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        front = (n @ fwd) < 0
        sh = 0.28 + 0.6 * np.clip(n @ light, 0, 1) + 0.25 * np.clip(-(n @ fwd), 0, 1) ** 8
        col = np.asarray(col, np.float32)
        X = sx[T]; Y = sy[T]; Z = sz[T]
        x0 = np.clip(np.floor(X.min(1)).astype(int), 0, Wp - 1); x1 = np.clip(np.ceil(X.max(1)).astype(int), 0, Wp - 1)
        y0 = np.clip(np.floor(Y.min(1)).astype(int), 0, Hp - 1); y1 = np.clip(np.ceil(Y.max(1)).astype(int), 0, Hp - 1)
        for i in np.nonzero(front)[0]:
            if x1[i] < x0[i] or y1[i] < y0[i]: continue
            xs = np.arange(x0[i], x1[i] + 1) + 0.5; ys = np.arange(y0[i], y1[i] + 1) + 0.5
            px, py = np.meshgrid(xs, ys)
            (ax_, bx_, cx_), (ay_, by_, cy_) = X[i], Y[i]
            d = (by_ - cy_) * (ax_ - cx_) + (cx_ - bx_) * (ay_ - cy_)
            if abs(d) < 1e-9: continue
            l1 = ((by_ - cy_) * (px - cx_) + (cx_ - bx_) * (py - cy_)) / d
            l2 = ((cy_ - ay_) * (px - cx_) + (ax_ - cx_) * (py - cy_)) / d
            l3 = 1 - l1 - l2
            m = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if not m.any(): continue
            z = l1 * Z[i, 0] + l2 * Z[i, 1] + l3 * Z[i, 2]
            sl = (slice(y0[i], y1[i] + 1), slice(x0[i], x1[i] + 1))
            zz = zb[sl]; m &= z < zz
            zz[m] = z[m]; img[sl][m] = col * sh[i]
    img = np.clip(img, 0, 1)
    im = Image.fromarray((img * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    if title or sub:
        dr = ImageDraw.Draw(im)
        try:
            f1 = ImageFont.truetype('DejaVuSans-Bold.ttf', 30); f2 = ImageFont.truetype('DejaVuSans.ttf', 18)
        except Exception:
            f1 = f2 = ImageFont.load_default()
        if title: dr.text((28, 22), title, fill=(235, 235, 235), font=f1)
        if sub: dr.text((30, 62), sub, fill=(160, 166, 176), font=f2)
    im.save(out)
