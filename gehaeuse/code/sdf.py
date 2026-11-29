"""Minimaler SDF-CAD-Kern: CSG auf einem Voxelgitter + Surface-Nets-Mesher.
Nur numpy. Einheiten: mm."""
import numpy as np, math, struct

def _norm(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

class Frame:
    """Lokales Koordinatensystem: Ursprung o, Achsen ex, ey, ez (Welt)."""
    def __init__(self, o=(0, 0, 0), ex=(1, 0, 0), ey=(0, 1, 0), ez=None):
        self.o = np.asarray(o, float); ex = _norm(ex); ey = _norm(ey)
        ez = np.cross(ex, ey) if ez is None else _norm(ez)
        self.R = np.stack([ex, ey, ez], 1)  # Spalten = Achsen
    def local(self, X, Y, Z):
        dx, dy, dz = X - self.o[0], Y - self.o[1], Z - self.o[2]
        R = self.R
        return (dx * R[0, 0] + dy * R[1, 0] + dz * R[2, 0],
                dx * R[0, 1] + dy * R[1, 1] + dz * R[2, 1],
                dx * R[0, 2] + dy * R[1, 2] + dz * R[2, 2])
    def world_bbox(self, lo, hi):
        c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        w = c @ self.R.T + self.o
        return w.min(0), w.max(0)
    def sub(self, o=(0, 0, 0), ex=(1, 0, 0), ey=(0, 1, 0)):
        """Unter-Frame in lokalen Koordinaten dieses Frames."""
        o = self.R @ np.asarray(o, float) + self.o
        return Frame(o, self.R @ np.asarray(ex, float), self.R @ np.asarray(ey, float))

WORLD = Frame()

# ---------------------------------------------------------------- Primitive
class Prim:
    def __init__(self, fn, lo, hi, frame=WORLD):
        self.fn, self.frame = fn, frame
        self.lo, self.hi = frame.world_bbox(lo, hi)
    def d(self, X, Y, Z):
        return self.fn(*self.frame.local(X, Y, Z))

def box(lo, hi, frame=WORLD, r=0.0):
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    c = (lo + hi) / 2; hs = (hi - lo) / 2 - r
    def f(x, y, z):
        qx = np.abs(x - c[0]) - hs[0]; qy = np.abs(y - c[1]) - hs[1]; qz = np.abs(z - c[2]) - hs[2]
        out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        return out + np.minimum(np.maximum(np.maximum(qx, qy), qz), 0) - r
    return Prim(f, lo, hi, frame)

def cyl(c, axis, r, z0, z1, frame=WORLD):
    """Zylinder: Achse durch c (lokal) entlang 'x','y' oder 'z', von z0 bis z1 entlang der Achse."""
    c = np.asarray(c, float); ai = 'xyz'.index(axis)
    def f(x, y, z):
        p = [x, y, z]; a = p[ai]
        o = [p[i] - c[i] for i in range(3) if i != ai]
        rad = np.sqrt(o[0] ** 2 + o[1] ** 2) - r
        ax = np.maximum(z0 - a, a - z1)
        return np.minimum(np.maximum(rad, ax), 0) + np.sqrt(np.maximum(rad, 0) ** 2 + np.maximum(ax, 0) ** 2)
    lo = c.copy(); hi = c.copy()
    for i in range(3):
        if i == ai: lo[i], hi[i] = z0, z1
        else: lo[i] -= r; hi[i] += r
    return Prim(f, lo, hi, frame)

def cone(c, axis, r0, r1, z0, z1, frame=WORLD):
    """Kegelstumpf (Radius r0 bei z0, r1 bei z1), nicht exakt aber vorzeichenrichtig."""
    c = np.asarray(c, float); ai = 'xyz'.index(axis)
    k = (r1 - r0) / (z1 - z0); s = 1 / math.sqrt(1 + k * k)
    def f(x, y, z):
        p = [x, y, z]; a = p[ai]
        o = [p[i] - c[i] for i in range(3) if i != ai]
        rr = r0 + k * (np.clip(a, z0, z1) - z0)
        rad = (np.sqrt(o[0] ** 2 + o[1] ** 2) - rr) * s
        ax = np.maximum(z0 - a, a - z1)
        return np.maximum(rad, ax)
    R = max(r0, r1); lo = c.copy(); hi = c.copy()
    for i in range(3):
        if i == ai: lo[i], hi[i] = z0, z1
        else: lo[i] -= R; hi[i] += R
    return Prim(f, lo, hi, frame)

def sphere(c, r, frame=WORLD):
    c = np.asarray(c, float)
    return Prim(lambda x, y, z: np.sqrt((x - c[0]) ** 2 + (y - c[1]) ** 2 + (z - c[2]) ** 2) - r, c - r, c + r, frame)

def poly2d(P, x, y):
    P = np.asarray(P, float); n = len(P)
    d = (x - P[0, 0]) ** 2 + (y - P[0, 1]) ** 2; s = np.ones_like(x)
    for i in range(n):
        j = i - 1
        ex, ey = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1]
        wx, wy = x - P[i, 0], y - P[i, 1]
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        bx, by = wx - ex * t, wy - ey * t
        d = np.minimum(d, bx * bx + by * by)
        c1 = y >= P[i, 1]; c2 = y < P[j, 1]; c3 = ex * wy > ey * wx
        flip = (c1 & c2 & c3) | (~c1 & ~c2 & ~c3)
        s = np.where(flip, -s, s)
    return s * np.sqrt(d)

def prism(P, z0, z1, frame=WORLD, r=0.0):
    """2D-Polygon (lokal x,y) extrudiert von z0 bis z1 (lokal z). r = Kantenrundung."""
    P = np.asarray(P, float)
    def f(x, y, z):
        d2 = poly2d(P, x, y) + r
        dz = np.maximum(z0 + r - z, z - z1 + r)
        return np.minimum(np.maximum(d2, dz), 0) + np.sqrt(np.maximum(d2, 0) ** 2 + np.maximum(dz, 0) ** 2) - r
    lo = [P[:, 0].min(), P[:, 1].min(), z0]; hi = [P[:, 0].max(), P[:, 1].max(), z1]
    return Prim(f, lo, hi, frame)

def polytope(planes, lo, hi, frame=WORLD):
    """Konvexer Koerper aus Halbraeumen n.p <= d (n normiert)."""
    pl = [(np.asarray(n, float) / np.linalg.norm(n), d) for n, d in planes]
    def f(x, y, z):
        out = None
        for n, d in pl:
            v = n[0] * x + n[1] * y + n[2] * z - d
            out = v if out is None else np.maximum(out, v)
        return out
    return Prim(f, lo, hi, frame)

def hexagon(R, rot=0.0, cx=0.0, cy=0.0):
    return [(cx + R * math.cos(math.radians(rot + 60 * i)), cy + R * math.sin(math.radians(rot + 60 * i))) for i in range(6)]

# ---------------------------------------------------------------- Gitter
class Grid:
    def __init__(self, lo, hi, h, pad=3):
        self.h = h
        lo = np.asarray(lo, float) - pad * h; hi = np.asarray(hi, float) + pad * h
        self.n = np.ceil((hi - lo) / h).astype(int) + 1
        self.lo = lo
        self.ax = [lo[i] + np.arange(self.n[i], dtype=np.float32) * h for i in range(3)]
        self.F = np.full(tuple(self.n), 1e3, np.float32)
    def _sl(self, p, m):
        sl = []
        for i in range(3):
            a = int(math.floor((p.lo[i] - m - self.lo[i]) / self.h)); b = int(math.ceil((p.hi[i] + m - self.lo[i]) / self.h)) + 1
            a = max(a, 0); b = min(b, self.n[i])
            if a >= b: return None
            sl.append(slice(a, b))
        return tuple(sl)
    def _eval(self, p, sl):
        X = self.ax[0][sl[0]][:, None, None]; Y = self.ax[1][sl[1]][None, :, None]; Z = self.ax[2][sl[2]][None, None, :]
        X, Y, Z = np.broadcast_arrays(X, Y, Z)
        return p.d(X, Y, Z).astype(np.float32)
    def add(self, *ps):
        for p in ps:
            sl = self._sl(p, 3 * self.h)
            if sl: self.F[sl] = np.minimum(self.F[sl], self._eval(p, sl))
        return self
    def sub(self, *ps):
        for p in ps:
            sl = self._sl(p, 3 * self.h)
            if sl: self.F[sl] = np.maximum(self.F[sl], -self._eval(p, sl))
        return self
    def sub_smooth(self, k, *ps):
        """Abziehen mit verrundeter Kante (Radius ~k)."""
        for p in ps:
            sl = self._sl(p, 3 * self.h + k)
            if sl:
                a = self.F[sl]; b = -self._eval(p, sl)
                self.F[sl] = np.maximum(a, b) + np.maximum(k - np.abs(a - b), 0) ** 2 / (4 * k)
        return self
    def keep(self, p):
        """Schnittmenge mit p (ganzes Gitter)."""
        sl = tuple(slice(0, n) for n in self.n)
        self.F = np.maximum(self.F, self._eval(p, sl)); return self
    def mesh(self):
        return surface_nets(self.F, self.lo, self.h)

# ---------------------------------------------------------------- Surface Nets
def surface_nets(F, lo, h):
    F = F.copy(); F[0, :, :] = F[-1, :, :] = F[:, 0, :] = F[:, -1, :] = F[:, :, 0] = F[:, :, -1] = 1.0
    nx, ny, nz = F.shape; inside = F < 0
    ncy, ncz = ny - 1, nz - 1
    cid_all, pts_all, quads = [], [], []
    for ax in range(3):
        sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3
        sl0[ax] = slice(0, -1); sl1[ax] = slice(1, None)
        cross = inside[tuple(sl0)] != inside[tuple(sl1)]
        idx = np.nonzero(cross)
        if len(idx[0]) == 0: continue
        i, j, k = [a.astype(np.int64) for a in idx]
        f0 = F[tuple(sl0)][idx]; f1 = F[tuple(sl1)][idx]
        t = f0 / (f0 - f1)
        p = np.stack([lo[0] + i * h, lo[1] + j * h, lo[2] + k * h], 1).astype(np.float64)
        p[:, ax] += t * h
        # die 4 Zellen um die Kante
        a1, a2 = [(1, 2), (2, 0), (0, 1)][ax]
        offs = [(0, 0), (1, 0), (1, 1), (0, 1)]  # (da1,db) -> Zellindex = idx - 1 + off
        cells = []
        for da, db in offs:
            c = [i, j, k]
            c = [c[0].copy(), c[1].copy(), c[2].copy()]
            c[a1] = c[a1] - 1 + da; c[a2] = c[a2] - 1 + db
            cells.append(c[0] * ncy * ncz + c[1] * ncz + c[2])
        for c in cells:
            cid_all.append(c); pts_all.append(p)
        q = np.stack(cells, 1)
        flip = ~inside[tuple(sl0)][idx]  # innen auf der niedrigen Seite -> Normale +ax
        q[flip] = q[flip][:, ::-1]
        quads.append(q)
    cid = np.concatenate(cid_all); P = np.concatenate(pts_all)
    uniq, inv = np.unique(cid, return_inverse=True)
    cnt = np.bincount(inv)
    V = np.stack([np.bincount(inv, P[:, d]) / cnt for d in range(3)], 1)
    Q = np.searchsorted(uniq, np.concatenate(quads))
    # Quads diagonal so teilen, dass die kuerzere Diagonale genommen wird
    d02 = np.linalg.norm(V[Q[:, 0]] - V[Q[:, 2]], axis=1); d13 = np.linalg.norm(V[Q[:, 1]] - V[Q[:, 3]], axis=1)
    a = d02 <= d13
    T = np.concatenate([Q[a][:, [0, 1, 2]], Q[a][:, [0, 2, 3]], Q[~a][:, [0, 1, 3]], Q[~a][:, [1, 2, 3]]])
    return V, T

# ---------------------------------------------------------------- Mesh-Werkzeuge
def write_stl(path, V, T, name=b'pod'):
    tri = V[T].astype(np.float32)
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); ln = np.linalg.norm(n, axis=1, keepdims=True); ln[ln == 0] = 1; n = (n / ln).astype(np.float32)
    rec = np.zeros(len(T), dtype=[('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')])
    rec['n'] = n; rec['v'] = tri
    with open(path, 'wb') as f:
        f.write(name.ljust(80, b' ')[:80]); f.write(struct.pack('<I', len(T))); f.write(rec.tobytes())

def check(V, T):
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    key = np.sort(e, 1); k = key[:, 0].astype(np.int64) * (len(V) + 1) + key[:, 1]
    _, c = np.unique(k, return_counts=True)
    vol = np.sum(np.einsum('ij,ij->i', V[T[:, 0]], np.cross(V[T[:, 1]], V[T[:, 2]]))) / 6
    return dict(tris=len(T), nonmanifold_edges=int(np.sum(c != 2)), volume_cm3=round(vol / 1000, 1),
                bbox=[round(float(x), 1) for x in np.r_[V.min(0), V.max(0)]])

def transform(V, R=np.eye(3), t=(0, 0, 0)):
    return V @ np.asarray(R).T + np.asarray(t)

def mirror(V, T, axis):
    V = V.copy(); V[:, axis] *= -1
    return V, T[:, ::-1].copy()

def rotz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def rotx(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
def roty(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])

def to_bed(V):
    """Teil auf das Druckbett legen (z=0) und in xy zentrieren."""
    mn, mx = V.min(0), V.max(0)
    return V - np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
