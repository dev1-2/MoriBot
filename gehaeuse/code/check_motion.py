"""Prüft, ob Hut/Joch/Hutboden beim Nicken (Neige-Achse) und Drehen nirgends anstoßen."""
import math, numpy as np
import parts
from params import *
from sdf import rotx, rotz

def sample_F(name, P):
    F, lo, h = parts.LAST[name]
    idx = np.round((P - lo) / h).astype(int)
    ok = np.all((idx >= 0) & (idx < np.array(F.shape)), axis=1)
    out = np.full(len(P), 99.0)
    out[ok] = F[idx[ok, 0], idx[ok, 1], idx[ok, 2]]
    return out

def run(meshes):
    moving = np.concatenate([meshes[k][0] for k in ('Joch', 'Hutboden', 'Hut')])[::3]
    tt = meshes['Drehteller'][0][::2]
    piv = np.array([0, 0, TILT_Z])
    worst = []
    for tilt in (-TILT_MAX, -6, 0, 6, TILT_MAX):
        Pt = (moving - piv) @ rotx(math.radians(tilt)).T + piv        # relativ zum Drehteller
        d_tt = sample_F('Drehteller', Pt).min()
        for pan in (-30, 0, 30):
            Rz = rotz(math.radians(pan))
            Pw = Pt @ Rz.T
            d_stem = sample_F('Stiel', Pw).min()
            worst.append((tilt, pan, round(float(d_stem), 2), round(float(d_tt), 2)))
    # Drehteller gegen Stiel beim Drehen
    for pan in (-30, 0, 30):
        d = sample_F('Stiel', tt @ rotz(math.radians(pan)).T).min()
        worst.append(('Teller', pan, round(float(d), 2), None))
    return worst
