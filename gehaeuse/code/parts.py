"""PilzBot-Gehäuse: alle Druckteile als SDF-Modelle (nur numpy).
Jede Funktion gibt ein dict {teilname: (V, T)} zurück (Weltkoordinaten, mm)."""
import math, numpy as np
from sdf import Grid, Frame, Prim, box, cyl, cone, sphere, prism, WORLD
from params import *

# ------------------------------------------------------------------ Hilfen
def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0); return np.maximum(a, b) + h * h / (4 * k)
def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0); return np.minimum(a, b) - h * h / (4 * k)

def _pchip(xs, ys, xq):
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    h = np.diff(xs); d = np.diff(ys) / h
    m = np.zeros_like(ys); m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(xs) - 1):
        if d[i - 1] * d[i] > 0:
            w1, w2 = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (w1 + w2) / (w1 / d[i - 1] + w2 / d[i])
    idx = np.clip(np.searchsorted(xs, xq) - 1, 0, len(xs) - 2)
    t = (xq - xs[idx]) / h[idx]
    h00, h10, h01, h11 = 2*t**3 - 3*t**2 + 1, t**3 - 2*t**2 + t, -2*t**3 + 3*t**2, t**3 - t**2
    return h00*ys[idx] + h10*h[idx]*m[idx] + h01*ys[idx+1] + h11*h[idx]*m[idx+1]

_ZT = np.arange(-5, STEM_TOP + 5, 0.05)
_RT = _pchip([p[0] for p in STEM_PROFILE], [p[1] for p in STEM_PROFILE], np.clip(_ZT, 0, STEM_TOP))
_DT = np.gradient(_RT, _ZT)
def stem_r(z):
    return np.interp(z, _ZT, _RT)

def stem_outer(X, Y, Z, off=0.0):
    """Abstand zur Stiel-Außenfläche (negativ innen), ohne oben/unten zu begrenzen. off>0 = nach innen versetzt."""
    r = np.sqrt(X * X + Y * Y); R = np.interp(Z, _ZT, _RT) - off; D = np.interp(Z, _ZT, _DT)
    return (r - R) / np.sqrt(1 + D * D)

def frame_on_stem(angle_deg, z, outward=True):
    """Lokales System auf der Stiel-Oberfläche: ez = Flächennormale nach außen (folgt auch der Schräge),
    ex = waagrecht, ey = entlang der Fläche nach oben. angle 0 = vorne (+y)."""
    a = math.radians(angle_deg)
    R = float(stem_r(z)); D = float(np.interp(z, _ZT, _DT))
    n = np.array([math.sin(a), math.cos(a), -D]); n /= np.linalg.norm(n)
    ex = np.array([-math.cos(a), math.sin(a), 0.0]); ey = np.cross(n, ex)
    o = (math.sin(a) * R, math.cos(a) * R, z)
    return Frame(o, ex, ey), R

def sag(R, rho):
    return R - math.sqrt(max(R * R - rho * rho, 0))

def ellipse_cyl(frame, a, b):
    def f(x, y, z):
        k = np.sqrt((x / a) ** 2 + (y / b) ** 2)
        return (k - 1) * min(a, b)
    return Prim(f, (-a, -b, -20), (a, b, 20), frame)

def ring_slots(n, r0, r1, w, a0=0, a1=360, z0=-1, z1=1):
    out = []
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * (i + 0.5) / n)
        f = Frame((0, 0, 0), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))
        out.append(box((r0, -w / 2, z0), (r1, w / 2, z1), f, r=min(w / 2 - 0.01, 1.0)))
    return out

def full(G):
    X = G.ax[0][:, None, None]; Y = G.ax[1][None, :, None]; Z = G.ax[2][None, None, :]
    return X, Y, Z

LAST = {}
def keep(name, F, G):
    LAST[name] = (F.copy(), G.lo.copy(), G.h)

def mesh_of(F, G):
    from sdf import surface_nets
    return surface_nets(F, G.lo, G.h)

# =================================================================== STIEL
def stem(h=H):
    G = Grid((-68, -68, 0), (68, 68, STEM_TOP + 3), h)
    X, Y, Z = full(G)
    fo = stem_outer(X, Y, Z)
    outer = smax(np.maximum(fo, -Z), Z - STEM_TOP, 6.0)               # oben weich verrundet
    fc = stem_outer(X, Y, Z, WALL)
    cav = smax(fc, Z - (STEM_TOP - SHOULDER_T), 3.0)                   # Hohlraum (unten offen)
    cav = np.maximum(cav, -(Z + 5)).astype(np.float32)
    G.F = np.maximum(outer, -cav).astype(np.float32)

    # ---- innere Verstärkungen: werden vom Hohlraum "ausgenommen"
    bosses = []
    # Gesicht: Augen
    eyes = []
    for s in (-1, 1):
        fr, R = frame_on_stem(s * EYE_ANGLE, EYE_Z); eyes.append((fr, R))
        bosses.append(cyl((0, 0, 0), 'z', EYE_MODULE_D / 2 + 3.5, -16, 0, fr))
    frn, Rn = frame_on_stem(0, NOSE_Z)
    bosses.append(box((-15, -14, -13), (15, 14, 0), frn, r=3))       # Kamera-Sitz
    for s in (-1, 1):                                                   # Mikrofone
        fr, R = frame_on_stem(s * 90, MIC_Z)
        bosses.append(cyl((0, 0, 0), 'z', 11.5, -11, 0, fr))
    frs, Rs = frame_on_stem(180, SPEAKER_Z)
    bosses.append(cyl((0, 0, 0), 'z', SPEAKER_D / 2 + 3.0, -7, 0, frs))   # Lautsprecher-Ring
    # Schrauben-Dome für die Bodenplatte (4x M3-Einschmelzmutter)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        f = Frame((0, 0, 0), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))
        bosses.append(cyl((52, 0, 0), 'z', 4.6, BASE_T, 15, f))
        bosses.append(box((52, -2.2, BASE_T), (66, 2.2, 15), f))
    # Dome unter der Schulter für die Laschen des Dreh-Servos
    body_c = (-(SV_L - SV_SHAFT) + SV_SHAFT) / 2
    for dy in (-SV_TAB_HOLE / 2, SV_TAB_HOLE / 2):
        bosses.append(cyl((0, body_c + dy, 0), 'z', 3.6, STEM_TOP - 12, STEM_TOP))
    Fb = np.full(G.F.shape, 1e3, np.float32)
    for p in bosses:
        sl = G._sl(p, 3 * h)
        if sl: Fb[sl] = np.minimum(Fb[sl], G._eval(p, sl))
    G.F = np.minimum(G.F, np.maximum(Fb, outer)).astype(np.float32)     # nur innerhalb der Außenhaut

    # ---- Augen: Fenster, Fase, Display-Tasche
    for fr, R in eyes:
        rw = EYE_WINDOW_D / 2; rm = EYE_MODULE_D / 2
        front = -(sag(R, rm) + 1.0)
        G.sub(cyl((0, 0, 0), 'z', rw, -30, 5, fr))
        G.sub(cone((0, 0, 0), 'z', rw - 0.01, rw + 2.6, -1.6 - sag(R, rw), 1.0, fr))
        G.sub(cyl((0, 0, 0), 'z', rm + 0.3, -40, front, fr))
        G.sub(box((-6, -rm - 6, -40), (6, -rm + 2, front), fr))         # Flachkabel/Stecker nach unten
    # ---- Mund + Kamera
    G.sub(cyl((0, 0, 0), 'z', CAM_LENS_D / 2, -30, 5, frn))
    seat = -(sag(Rn, 13.5) + 1.6)
    G.sub(box((-13.2, -12.7, -40), (13.2, 12.7, seat), frn))
    cam_pins = [cyl((hx, hy, 0), 'z', 0.9, seat - 3.0, seat + 0.5, frn) for hx, hy in CAM_HOLES]   # Stifte für die Kamera-Löcher
    G.add(*cam_pins)
    # ---- Mikrofone: 3 kleine Löcher + Tasche für INMP441
    for s in (-1, 1):
        fr, R = frame_on_stem(s * 90, MIC_Z)
        for dx, dy in ((0, 0), (-2.6, 0), (2.6, 0)):
            G.sub(cyl((dx, dy, 0), 'z', 0.8, -20, 5, fr))
        G.sub(box((-7.8, -7.8, -30), (7.8, 7.8, -(sag(R, 11) + 1.4)), fr))
    # ---- Lautsprecher-Gitter (Sechseck-Lochmuster) + Sitz
    rr = SPEAKER_D / 2 - 3
    for i in range(-5, 6):
        for j in range(-5, 6):
            px, py = 4.2 * (i + 0.5 * (j % 2)), 3.64 * j
            if px * px + py * py < rr * rr:
                G.sub(cyl((px, py, 0), 'z', 1.3, -20, 5, frs))
    G.sub(cyl((0, 0, 0), 'z', SPEAKER_D / 2 + 0.3, -30, -(sag(Rs, SPEAKER_D / 2) + 1.2), frs))
    # ---- USB-C (hinten) mit weicher Fase
    fru = Frame((USB_C[0], 0, USB_C_Z), (1, 0, 0), (0, 0, 1))          # ez = -y (nach hinten)
    G.sub_smooth(1.2, box((-6.6, -4.2, 40), (6.6, 4.2, 75), fru, r=2.5))
    # ---- Lüftungsschlitze hinten (für den Pi 5) und in der Schulter
    for adeg in (213, 227, 241, 285, 299, 313, 327):
        a = math.radians(adeg)
        f = Frame((0, 0, 0), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))
        G.sub(box((50, -1.6, 26), (72, 1.6, 52), f, r=1.5))
    G.sub(*ring_slots(8, 31, 39, 3.0, 20, 340, STEM_TOP - 10, STEM_TOP + 5))
    # ---- Schulter: Dreh-Servo + Kabeldurchlass
    G.sub(box((-SV_W / 2 - 0.25, -(SV_L - SV_SHAFT) - 0.25, STEM_TOP - 20), (SV_W / 2 + 0.25, SV_SHAFT + 0.25, STEM_TOP + 5)))
    for dy in (-SV_TAB_HOLE / 2, SV_TAB_HOLE / 2):
        G.sub(cyl((0, body_c + dy, 0), 'z', 1.0, STEM_TOP - 11, STEM_TOP + 5))
    G.sub(box((10, -14, STEM_TOP - 20), (17, 2, STEM_TOP + 5), r=2.5))   # Kabel zum Kopf
    # ---- Bodenplatten-Schrauben (M3-Einschmelzmutter Ø4.0, 6 tief)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        G.sub(cyl((52 * math.cos(a), 52 * math.sin(a), 0), 'z', 2.0, -1, BASE_T + 6.5))
    body = G.F.copy(); keep('Stiel', body, G)

    # ---- Mehrfarbig: Bäckchen + Mund als eigene Teile (bündig, 1.2 mm tief)
    reg_cheek = np.full(G.F.shape, 1e3, np.float32)
    for s in (-1, 1):
        fr, R = frame_on_stem(s * CHEEK_ANGLE, CHEEK_Z)
        p = ellipse_cyl(fr, CHEEK[0] / 2, CHEEK[1] / 2); sl = G._sl(p, 3 * h)
        reg_cheek[sl] = np.minimum(reg_cheek[sl], G._eval(p, sl))
    # Mund: Lächel-Bogen um die Kamera
    def smile_f(x, y, z):
        cx, cy, rad = 0.0, 11.0, 12.5
        d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) - rad
        band = np.abs(d) - 1.4
        ang = np.arctan2(y - cy, x - cx)
        cut = np.maximum(-(ang + math.radians(150)), ang + math.radians(30))   # nur unterer Bogen
        tip = np.minimum(np.sqrt((x - cx - rad * math.cos(math.radians(-150))) ** 2 + (y - cy - rad * math.sin(math.radians(-150))) ** 2),
                         np.sqrt((x - cx - rad * math.cos(math.radians(-30))) ** 2 + (y - cy - rad * math.sin(math.radians(-30))) ** 2)) - 1.4
        return np.minimum(np.maximum(band, cut), tip)
    p = Prim(smile_f, (-15, -4, -20), (15, 26, 20), frn); sl = G._sl(p, 3 * h)
    reg_mouth = np.full(G.F.shape, 1e3, np.float32); reg_mouth[sl] = G._eval(p, sl)
    skin = (-1.2 - fo).astype(np.float32)                              # innerhalb 1.2 mm unter der Haut
    cheek = np.maximum(np.maximum(body, skin), reg_cheek)
    mouth = np.maximum(np.maximum(body, skin), reg_mouth)
    body = np.maximum(body, -np.minimum(np.maximum(skin, reg_cheek), np.maximum(skin, reg_mouth)))
    return {'Stiel': mesh_of(body, G), 'Stiel_Baeckchen': mesh_of(cheek.astype(np.float32), G),
            'Stiel_Mund': mesh_of(mouth.astype(np.float32), G)}

# =================================================================== BODENPLATTE
def base(h=H):
    Rb = float(stem_r(0)) - WALL - 0.3
    G = Grid((-Rb, -Rb, 0), (Rb, Rb, HAT_Z + 1), h)
    G.add(cyl((0, 0, 0), 'z', Rb, 0, BASE_T))
    bx, by, bh = BATTERY
    # Akku-Wanne
    G.add(box((-bx / 2 - 2.4, BATTERY_Y - by / 2 - 2.4, 0), (bx / 2 + 2.4, BATTERY_Y + by / 2 + 2.4, BASE_T + 9), r=1.5))
    G.sub(box((-bx / 2 - 0.4, BATTERY_Y - by / 2 - 0.4, BASE_T), (bx / 2 + 0.4, BATTERY_Y + by / 2 + 0.4, 40)))
    G.sub(box((-30, BATTERY_Y - 12, BASE_T + 3), (30, BATTERY_Y + 12, 40)))        # seitlich offen (Klettband, Kabel)
    for sy in (-1, 1):                                                                # Schlitze für Klettband
        G.sub(box((-bx / 2 - 6, BATTERY_Y + sy * 22 - 1.6, -1), (-bx / 2 - 3, BATTERY_Y + sy * 22 + 1.6, 5)))
        G.sub(box((bx / 2 + 3, BATTERY_Y + sy * 22 - 1.6, -1), (bx / 2 + 6, BATTERY_Y + sy * 22 + 1.6, 5)))
    # Abstandsbolzen-Sockel für den Pi (M2.5 von unten, versenkt)
    for x, y in PI_HOLES:
        G.add(cyl((x, y, 0), 'z', 3.4, 0, BASE_T + 2))
    for x, y in HAT_EXTRA_HOLES:                       # Stützen für den HAT-Überhang (direkt gedruckt)
        G.add(cone((x, y, 0), 'z', 6.0, 3.6, 0, HAT_Z - 4)); G.add(cyl((x, y, 0), 'z', 3.6, HAT_Z - 4, HAT_Z))
        G.sub(cyl((x, y, 0), 'z', 1.05, HAT_Z - 9, HAT_Z + 1))
    for x, y in PI_HOLES:
        G.sub(cyl((x, y, 0), 'z', 1.4, -1, 10)); G.sub(cone((x, y, 0), 'z', 2.9, 1.4, -0.01, 1.6))
    # Schrauben zum Stiel (M3 Senkkopf)
    for k in range(4):
        a = math.radians(45 + 90 * k); x, y = 52 * math.cos(a), 52 * math.sin(a)
        G.sub(cyl((x, y, 0), 'z', 1.7, -1, 10)); G.sub(cone((x, y, 0), 'z', 3.2, 1.7, -0.01, 1.6))
    # Lüftung vorne (unter dem Pi-Prozessor) und Füße
    G.sub(*ring_slots(10, 41, 50, 3.0, 20, 160, -1, BASE_T + 1))
    G.sub(*ring_slots(4, 41, 50, 3.0, 200, 340, -1, BASE_T + 1))
    for k in range(4):
        a = math.radians(90 * k); G.sub(cyl((44 * math.cos(a), 44 * math.sin(a), 0), 'z', 5.2, -1, 1.0))
    G.sub(box((-4, -Rb - 1, -1), (4, -Rb + 7, BASE_T + 1), r=1.5))   # Kerbe zum Öffnen
    V, T = G.mesh()
    return {'Bodenplatte': (V, T)}

# =================================================================== DREHTELLER + NEIGE-GEHÄUSE
def turntable(h=0.3):
    z0 = TT_Z0; zf = z0 + TT_T; zb = TILT_Z
    G = Grid((-30, -30, z0), (30, 30, zb + 10), h)
    G.add(cyl((0, 0, 0), 'z', TT_R, z0, zf))
    # Gehäuse für den Neige-Servo (Achse = x, Servo liegt: Höhe entlang x, Länge entlang y)
    xb0, xt = 11.0 - SV_H, 11.0             # Servokörper x von -11.7 bis 11
    ytop = SV_SHAFT; ybot = -(SV_L - SV_SHAFT)
    bc = (ytop + ybot) / 2
    G.add(box((xb0 - 2.2, ybot - 2.2, zf - 0.5), (4.2, ytop + 2.2, zb + 7), r=1.0))
    G.add(box((0.0, bc - SV_TAB_L / 2 - 1.5, zf - 0.5), (4.2, bc + SV_TAB_L / 2 + 1.5, zb + 3.5), r=1.0))   # Laschen-Flansch
    G.add(box((-18.0, -7, zf - 0.5), (xb0 - 1.0, 7, zb + 7), r=1.0))                                       # Lager-Ohr
    G.sub(box((xb0 - 0.2, ybot - 0.25, zb - SV_W / 2 - 0.25), (xt + 5, ytop + 0.25, zb + 30)))             # Servo von oben einsetzen
    G.sub(box((xb0 - 0.2, ybot - 0.25, zb - SV_W / 2 - 0.25), (xb0 + 3, ytop + 0.25, zb + 30)))
    for dy in (-SV_TAB_HOLE / 2, SV_TAB_HOLE / 2):
        G.sub(cyl((0, bc + dy, zb), 'x', 0.95, -6, 5))
    G.sub(cyl((0, 0, zb), 'x', 2.0, -19, xb0 - 0.6))                    # M3-Einschmelzmutter (Lagerachse)
    # Unterseite: Tasche fürs Servohorn + Zugang für die Hornschraube
    G.sub(cyl((0, 0, 0), 'z', HORN_D / 2 + 0.3, z0 - 1, z0 + 1.5))
    G.sub(cyl((0, 0, 0), 'z', 3.2, z0 - 1, zb - SV_W / 2))             # Schraubendreher-Zugang durch den Boden
    for a in range(4):
        aa = math.radians(45 + 90 * a); G.sub(cyl((7.5 * math.cos(aa), 7.5 * math.sin(aa), 0), 'z', 0.8, z0, zf + 0.5))
    G.sub(box((10, 13, z0 - 1), (17, 20, zf + 1), r=2))                  # Kabel Neige-Servo
    keep('Drehteller', G.F, G)
    return {'Drehteller': G.mesh()}

# =================================================================== JOCH (Neigen) mit LED-Ring-Sitz
def yoke(h=0.3):
    zb = TILT_Z; z1 = YOKE_Z0 + YOKE_T
    G = Grid((-42, -42, zb - 13), (42, 42, z1), h)
    xa0 = 11.0 + HORN_PLANE - 1.5          # Innenfläche Arm A (Horn-Seite)
    for xa, xb in ((xa0, xa0 + 4.0), (-22.0, -18.5)):
        G.add(cyl((0, 0, zb), 'x', 12.0, xa, xb))
        G.add(box((xa, -12, zb), (xb, 12, YOKE_Z0 + 1), r=0.8))
    G.add(cyl((0, 0, 0), 'z', 41.0, YOKE_Z0, z1))
    G.sub(cyl((0, 0, zb), 'x', HORN_D / 2 + 0.3, xa0 - 1, xa0 + 1.5))   # Horn-Tasche innen
    G.sub(cyl((0, 0, zb), 'x', 1.7, xa0 - 1, xa0 + 6))                   # Hornschraube
    for a in range(4):
        aa = math.radians(45 + 90 * a); G.sub(cyl((0, 7.5 * math.cos(aa), zb + 7.5 * math.sin(aa)), 'x', 0.8, xa0, xa0 + 4.5))
    G.sub(cyl((0, 0, zb), 'x', 1.7, -23, -17))                           # M3-Achse
    G.sub(cyl((0, 0, 0), 'z', 14.0, YOKE_Z0 - 1, z1 + 1))                # Kabel / Licht nach oben
    G.sub(cyl((0, 0, 0), 'z', 33.3, z1 - 0.6, z1 + 1))                   # LED-Ring-Sitz (Ø 66)
    for k in range(2):                                                    # Schrauben zu den Säulen (auf der Neige-Achse)
        a = math.radians(180 * k); x, y = POST_R * math.cos(a), POST_R * math.sin(a)
        G.add(cyl((x, y, 0), 'z', 5.5, YOKE_Z0, z1))
        G.sub(cyl((x, y, 0), 'z', 1.7, YOKE_Z0 - 1, z1 + 1)); G.sub(cone((x, y, 0), 'z', 1.7, 3.3, z1 - 1.6, z1 + 0.01))
    keep('Joch', G.F, G)
    return {'Joch': G.mesh()}

# =================================================================== HUT
SPOTS = [  # (Azimut ° von vorne, Höhe über Hutrand-Ebene in °, Radius)
    (0, 62, 13), (55, 40, 10), (-62, 44, 11.5), (120, 58, 9.5), (-130, 32, 12), (175, 50, 13),
    (92, 27, 8), (-95, 70, 8), (28, 26, 7.5), (-28, 28, 8.5), (148, 28, 8.5), (-170, 76, 7)]

def cap_f(X, Y, Z, a=CAP_A, c=CAP_C, n=CAP_N):
    r = np.sqrt(X * X + Y * Y); zc = np.maximum(Z - CAP_Z0, 0)
    k = ((r / a) ** n + (zc / c) ** 2) ** (1 / 2.0)
    return (k - 1) * min(a, c) * 0.92

def cap(h=H):
    G = Grid((-88, -88, CAP_RIM_Z), (88, 88, CAP_Z0 + CAP_C + 1), h)
    X, Y, Z = full(G)
    fo = cap_f(X, Y, Z)
    fi = cap_f(X, Y, Z, CAP_A - WALL, CAP_C - WALL)
    shell = smax(np.maximum(fo, -fi), CAP_RIM_Z - Z, 0.9).astype(np.float32)   # Unterkante leicht verrundet
    fo = smax(fo, CAP_RIM_Z - Z, 0.9)
    G.F = shell
    # 4 Dome für die Schrauben des Hutbodens: hängen an der Wand, unten 45° abgeschrägt (fast ohne Stützen)
    zt = PLATE_Z + PLATE_T
    for k in range(4):
        a = math.radians(45 + 90 * k)
        f = Frame((0, 0, 0), (math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))
        def bf(x, y, z):
            zb = zt - np.maximum(x - 80.0, 0)
            return np.maximum(np.maximum(np.abs(y) - 4.5, 74.0 - x), np.maximum(zb - z, z - (zt + 9)))
        p = Prim(bf, (73, -5, zt - 12), (86, 5, zt + 10), f); sl = G._sl(p, 3 * h)
        G.F[sl] = np.minimum(G.F[sl], np.maximum(G._eval(p, sl), fo[sl]))
        G.sub(cyl((78, 0, 0), 'z', 2.0, zt - 0.5, zt + 6.5, f))
    body = G.F.copy(); keep('Hut', body, G)
    # Punkte (mehrfarbig, ganze Wandstärke – leuchten heller)
    reg = np.full(G.F.shape, 1e3, np.float32)
    for az, el, rad in SPOTS:
        A, E = math.radians(az), math.radians(el)
        d = np.array([math.sin(A) * math.cos(E) * CAP_A, math.cos(A) * math.cos(E) * CAP_A, math.sin(E) * CAP_C])
        d /= np.linalg.norm(d)
        ex = np.cross([0, 0, 1], d); ex = ex / np.linalg.norm(ex) if np.linalg.norm(ex) > 1e-6 else np.array([1, 0, 0])
        ey = np.cross(d, ex)
        f = Frame((0, 0, CAP_Z0), ex, ey)
        p = cyl((0, 0, 0), 'z', rad, 20, 120, f); sl = G._sl(p, 3 * h)
        reg[sl] = np.minimum(reg[sl], G._eval(p, sl))
    spots = np.maximum(np.maximum(body, reg), (PLATE_Z + 14) - Z)       # nicht im Tragring
    body = np.maximum(body, -np.maximum(reg, (PLATE_Z + 14) - Z))
    return {'Hut': mesh_of(body.astype(np.float32), G), 'Hut_Punkte': mesh_of(spots.astype(np.float32), G)}

# =================================================================== HUTBODEN (Lamellen + Säulen)
def plate(h=0.35):
    R = CAP_A - WALL - 0.6; z0 = PLATE_Z; z1 = z0 + PLATE_T
    G = Grid((-R, -R, z0), (R, R, YOKE_Z0), h)
    G.add(cyl((0, 0, 0), 'z', R, z0, z1))
    for k in range(4):                                                    # Schrauben zu den Domen im Hut
        a = math.radians(45 + 90 * k); x, y = 78 * math.cos(a), 78 * math.sin(a)
        G.sub(cyl((x, y, 0), 'z', 1.7, z0 - 1, z1 + 1)); G.sub(cone((x, y, 0), 'z', 3.2, 1.7, z0 - 0.01, z0 + 1.6))
    G.sub(cyl((0, 0, 0), 'z', PLATE_HOLE_R, z0 - 1, z1 + 1))
    # Lamellen (Rillen auf der Unterseite)
    G.sub(*ring_slots(48, PLATE_HOLE_R + 5, R - 9, 1.8, 0, 360, z0 - 1, z0 + 1.3))
    for k in range(2):                                                    # Säulen zum Joch (auf der Neige-Achse)
        a = math.radians(180 * k); x, y = POST_R * math.cos(a), POST_R * math.sin(a)
        G.add(cone((x, y, 0), 'z', 6.0, 5.5, z1 - 0.5, z1 + 3)); G.add(cyl((x, y, 0), 'z', 5.5, z1, YOKE_Z0))
        G.sub(cyl((x, y, 0), 'z', 2.0, YOKE_Z0 - 7, YOKE_Z0 + 1))
    G.sub(box((-8, PLATE_HOLE_R - 2, z0 - 1), (8, PLATE_HOLE_R + 3, z1 + 1), r=2))   # Kabel Touch
    keep('Hutboden', G.F, G)
    return {'Hutboden': G.mesh()}
