"""Minimaler 3MF-Schreiber (mehrere Objekte, eine Bauplatte). Bambu/Orca/Prusa lesen das."""
import zipfile, numpy as np, io

def _mesh_xml(V, T):
    vs = '\n'.join(f'<vertex x="{x:.3f}" y="{y:.3f}" z="{z:.3f}"/>' for x, y, z in V)
    ts = '\n'.join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in T)
    return f'<mesh><vertices>\n{vs}\n</vertices><triangles>\n{ts}\n</triangles></mesh>'

def compact(V, T):
    u, inv = np.unique(T.ravel(), return_inverse=True)
    return V[u], inv.reshape(T.shape)

def write_3mf(path, objects):
    """objects: Liste (name, V, T) oder (name, V, T, [(dx,dy), ...]) – Instanzen per Verschiebung."""
    parts, items = [], []
    for i, ob in enumerate(objects, 1):
        name, V, T = ob[:3]; inst = ob[3] if len(ob) > 3 else [(0, 0)]
        V, T = compact(V, T)
        parts.append(f'<object id="{i}" name="{name}" type="model">{_mesh_xml(V, T)}</object>')
        for dx, dy in inst:
            items.append(f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {dx:.3f} {dy:.3f} 0"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">\n'
             '<metadata name="Application">hexapod-podcad</metadata>\n'
             f'<resources>{"".join(parts)}</resources>\n<build>{"".join(items)}</build>\n</model>')
    ct = ('<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr('[Content_Types].xml', ct); z.writestr('_rels/.rels', rels); z.writestr('3D/3dmodel.model', model)
