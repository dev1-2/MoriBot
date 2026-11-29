import json, struct, numpy as np
def write_glb(path, items):
    """items: (name, V, T, rgb)  -> eine GLB mit je einem Knoten/Material pro Teil. Koordinaten mm -> m, z-up -> y-up."""
    buf = bytearray(); bviews = []; acc = []; meshes = []; nodes = []; mats = []
    def add(arr, target):
        nonlocal buf
        while len(buf) % 4: buf += b'\0'
        off = len(buf); b = arr.tobytes(); buf += b
        bviews.append(dict(buffer=0, byteOffset=off, byteLength=len(b), target=target)); return len(bviews) - 1
    for name, V, T, col in items:
        P = (V / 1000.0)[:, [0, 2, 1]].astype(np.float32); P[:, 2] *= -1
        idx = T.astype(np.uint32).ravel()
        bp = add(P, 34962); bi = add(idx, 34963)
        acc.append(dict(bufferView=bp, componentType=5126, count=len(P), type='VEC3', min=P.min(0).tolist(), max=P.max(0).tolist()))
        acc.append(dict(bufferView=bi, componentType=5125, count=len(idx), type='SCALAR'))
        mats.append(dict(name=name, pbrMetallicRoughness=dict(baseColorFactor=[*col, 1.0], metallicFactor=0.0, roughnessFactor=0.55)))
        meshes.append(dict(name=name, primitives=[dict(attributes=dict(POSITION=len(acc) - 2), indices=len(acc) - 1, material=len(mats) - 1)]))
        nodes.append(dict(name=name, mesh=len(meshes) - 1))
    while len(buf) % 4: buf += b'\0'
    js = dict(asset=dict(version='2.0', generator='hexapod-podcad'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))], nodes=nodes,
              meshes=meshes, materials=mats, accessors=acc, bufferViews=bviews, buffers=[dict(byteLength=len(buf))])
    j = json.dumps(js).encode(); j += b' ' * ((4 - len(j) % 4) % 4)
    with open(path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(j) + 8 + len(buf)))
        f.write(struct.pack('<II', len(j), 0x4E4F534A)); f.write(j)
        f.write(struct.pack('<II', len(buf), 0x004E4942)); f.write(buf)
