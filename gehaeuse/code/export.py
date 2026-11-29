"""Erzeugt alle Druckteile (STL + 3MF), die Baugruppe als GLB für Blender und einen Prüfbericht.
Aufruf:  python3 export.py <zielordner>      (nur Python 3 + numpy)"""
import os, sys, json, math, time, zipfile, numpy as np
import parts, check_motion
from params import *
from sdf import write_stl, check, rotx, to_bed
from glb import write_glb

OUT = sys.argv[1] if len(sys.argv) > 1 else 'export'
os.makedirs(OUT, exist_ok=True)
t0 = time.time()
M = {}
for fn in (parts.stem, parts.base, parts.turntable, parts.yoke, parts.cap, parts.plate):
    M.update(fn())
    print('erzeugt', fn.__name__, round(time.time() - t0), 's', flush=True)

# ------------------------------------------------------------ Druckausrichtung
FLIP = rotx(math.pi)
def placed(names, flip):
    """Mehrere Teile gemeinsam auf das Bett legen (gleiche Verschiebung für alle)."""
    Vs = [(M[n][0] @ FLIP.T if flip else M[n][0]) for n in names]
    allv = np.concatenate(Vs); mn, mx = allv.min(0), allv.max(0)
    sh = np.array([(mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]])
    return [(n, V - sh, M[n][1]) for n, V in zip(names, Vs)]

PRINT = {   # Datei: (Teile, kopfüber?, Material-Hinweis)
    '01_Stiel':       (['Stiel', 'Stiel_Baeckchen', 'Stiel_Mund'], True,  'PLA/PETG creme; Bäckchen rosa, Mund dunkelbraun (AMS) – kopfüber, ohne Stützen'),
    '02_Hut':         (['Hut', 'Hut_Punkte'], False, 'Hut: transparentes/rotes PETG (leuchtet), Punkte: weiß – Rand nach unten, Baumstützen nur innen oben'),
    '03_Hutboden':    (['Hutboden'], False, 'creme oder weiß transluzent, Lamellen nach unten, ohne Stützen'),
    '04_Joch':        (['Joch'], True, 'PETG, Brücke nach unten, ohne Stützen'),
    '05_Drehteller':  (['Drehteller'], False, 'PETG, ohne Stützen (Horn-Tasche unten)'),
    '06_Bodenplatte': (['Bodenplatte'], False, 'PETG, ohne Stützen'),
}

def write_3mf_parts(path, name, items):
    """Ein Objekt mit mehreren Teilen (Bambu/Orca: jedem Teil eine Farbe zuweisen)."""
    from threemf import _mesh_xml, compact
    res, comps = [], []
    for i, (pn, V, T) in enumerate(items, 1):
        V, T = compact(V, T)
        res.append(f'<object id="{i}" name="{pn}" type="model">{_mesh_xml(V, T)}</object>')
        comps.append(f'<component objectid="{i}"/>')
    oid = len(items) + 1
    res.append(f'<object id="{oid}" name="{name}" type="model"><components>{"".join(comps)}</components></object>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" '
             'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n<metadata name="Application">pilzbot-cad</metadata>\n'
             f'<resources>{"".join(res)}</resources>\n<build><item objectid="{oid}" transform="1 0 0 0 1 0 0 0 1 90 90 0"/></build>\n</model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr('[Content_Types].xml', ct); z.writestr('_rels/.rels', rels); z.writestr('3D/3dmodel.model', model)

report = {}
for fname, (names, flip, hint) in PRINT.items():
    items = placed(names, flip)
    allv = np.concatenate([v for _, v, _ in items])
    size = (allv.max(0) - allv.min(0)).round(1).tolist()
    for pn, V, T in items:
        write_stl(os.path.join(OUT, f'{fname}_{pn}.stl'), V, T, pn.encode())
    write_3mf_parts(os.path.join(OUT, f'{fname}.3mf'), fname, items)
    report[fname] = dict(teile={pn: check(V, T) for pn, V, T in items}, groesse_mm=size,
                         passt_A1mini=bool(max(size[0], size[1]) <= 178 and size[2] <= 178), hinweis=hint)
    print(fname, size, flush=True)

# ------------------------------------------------------------ Bewegungsprüfung
report['bewegung'] = [dict(neigen=t, drehen=p, abstand_stiel_mm=a, abstand_drehteller_mm=b)
                      for t, p, a, b in check_motion.run(M)]
json.dump(report, open(os.path.join(OUT, 'pruefbericht.json'), 'w'), indent=1, ensure_ascii=False, default=float)

# ------------------------------------------------------------ Baugruppe für Blender (GLB, Namen = Objekte)
COL = {'Stiel': (0.95, 0.90, 0.80), 'Stiel_Baeckchen': (1.0, 0.52, 0.60), 'Stiel_Mund': (0.30, 0.18, 0.16),
       'Hut': (0.90, 0.22, 0.17), 'Hut_Punkte': (1.0, 0.97, 0.90), 'Hutboden': (0.98, 0.88, 0.74),
       'Joch': (0.35, 0.35, 0.38), 'Drehteller': (0.35, 0.35, 0.38), 'Bodenplatte': (0.55, 0.55, 0.55)}
write_glb(os.path.join(OUT, 'pilzbot_baugruppe.glb'), [(n, M[n][0], M[n][1], COL[n]) for n in COL])
print('fertig', round(time.time() - t0), 's')

# ------------------------------------------------------------ Szenen-Infos für Blender (Augen, Drehpunkte, LED)
info = {'einheit': 'mm', 'tilt_z': TILT_Z, 'pan_z': TT_Z0, 'tilt_max': TILT_MAX, 'led_z': YOKE_Z0 + YOKE_T + 2,
        'cap_top': CAP_Z0 + CAP_C, 'eyes': []}
for s in (-1, 1):
    fr, R = parts.frame_on_stem(s * EYE_ANGLE, EYE_Z)
    n = fr.R[:, 2]; o = fr.o - n * (parts.sag(R, EYE_MODULE_D / 2) + 1.2)
    info['eyes'].append({'center': o.round(2).tolist(), 'normal': n.round(4).tolist(), 'up': fr.R[:, 1].round(4).tolist(),
                         'radius': EYE_WINDOW_D / 2 + 0.6})
json.dump(info, open(os.path.join(OUT, 'szene_info.json'), 'w'), indent=1)
