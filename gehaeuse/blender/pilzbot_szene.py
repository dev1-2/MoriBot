"""PilzBot in Blender: Baugruppe laden, Materialien (leuchtender Hut, Display-Augen), Licht, Kamera, Animation.

Aufruf (Blender als Flatpak), Datei liegt neben pilzbot_baugruppe.glb und szene_info.json:
  flatpak run org.blender.Blender --python ~/3d-objets/kicad/PilzBot/gehaeuse/blender/pilzbot_szene.py
Öffnet Blender mit der fertigen Szene und speichert pilzbot_szene.blend daneben.
In Blender: Leertaste = Animation, Numpad 0 = Kamera, Z -> Rendered = schöne Vorschau.

Video rendern (Eevee, ca. 5–15 min):
  flatpak run org.blender.Blender --background --python .../pilzbot_szene.py -- --render
Hochformat (1080x1920) für Reels/Status:
  flatpak run org.blender.Blender --background --python .../pilzbot_szene.py -- --render --hoch
"""
import bpy, os, sys, json, math
import numpy as np
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__)) if '__file__' in globals() else os.getcwd()
GLB = os.path.join(HERE, 'pilzbot_baugruppe.glb')
INFO = json.load(open(os.path.join(HERE, 'szene_info.json')))
ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
HOCH = '--hoch' in ARGS
FPS, SECONDS = 30, 14
MM = 0.001

def log(*a): print('[pilzbot]', *a)

# ------------------------------------------------------------ leere Szene
scene = bpy.context.scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.images, bpy.data.actions):
    for d in list(coll):
        if d.users == 0:
            coll.remove(d)
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, FPS * SECONDS

bpy.ops.import_scene.gltf(filepath=GLB)
def obj(name):
    for o in bpy.data.objects:
        if o.name == name or o.name.startswith(name + '.'):
            return o
    raise SystemExit('Objekt fehlt: ' + name)
P = {n: obj(n) for n in ('Stiel', 'Stiel_Baeckchen', 'Stiel_Mund', 'Hut', 'Hut_Punkte', 'Hutboden', 'Joch', 'Drehteller', 'Bodenplatte')}
for o in P.values():
    if o.parent:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
    for p in o.data.polygons:
        p.use_smooth = True

# ------------------------------------------------------------ Materialien
def bsdf(mat):
    mat.use_nodes = True
    for n in mat.node_tree.nodes:
        if n.type == 'BSDF_PRINCIPLED':
            return n
def setin(node, names, val):
    for nm in (names if isinstance(names, (list, tuple)) else [names]):
        if nm in node.inputs:
            try:
                node.inputs[nm].default_value = val; return True
            except Exception:
                pass
    return False
def material(name, color, rough=0.5, sss=0.0, trans=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); b = bsdf(m)
    setin(b, 'Base Color', (*color, 1)); setin(b, 'Roughness', rough)
    setin(b, ['Subsurface Weight', 'Subsurface'], sss)
    setin(b, ['Subsurface Radius'], (0.02, 0.01, 0.006))
    setin(b, ['Subsurface Scale'], 0.01)
    setin(b, ['Transmission Weight', 'Transmission'], trans)
    if emit:
        setin(b, ['Emission Color', 'Emission'], (*emit, 1)); setin(b, 'Emission Strength', strength)
    return m
def assign(o, m):
    o.data.materials.clear(); o.data.materials.append(m)

M = {
    'Stiel':           material('Stiel creme', (0.93, 0.86, 0.74), 0.55, sss=0.15),
    'Stiel_Baeckchen': material('Bäckchen', (1.0, 0.45, 0.52), 0.6, sss=0.2),
    'Stiel_Mund':      material('Mund', (0.18, 0.08, 0.06), 0.6),
    'Hut':             material('Hut rot leuchtend', (0.85, 0.12, 0.08), 0.35, sss=0.6, trans=0.15, emit=(1.0, 0.35, 0.2), strength=0.0),
    'Hut_Punkte':      material('Punkte', (1.0, 0.97, 0.9), 0.45, sss=0.5, emit=(1.0, 0.9, 0.75), strength=0.0),
    'Hutboden':        material('Lamellen', (0.97, 0.86, 0.70), 0.6, sss=0.4, emit=(1.0, 0.7, 0.45), strength=0.0),
    'Joch':            material('Mechanik', (0.25, 0.25, 0.27), 0.5),
    'Drehteller':      material('Mechanik2', (0.25, 0.25, 0.27), 0.5),
    'Bodenplatte':     material('Boden', (0.4, 0.4, 0.42), 0.6),
}
for n, m in M.items():
    assign(P[n], m)

# ------------------------------------------------------------ Display-Augen (Bild wird hier erzeugt)
def eye_image(name, iris=(0.55, 0.85, 1.0), size=256):
    img = bpy.data.images.new(name, size, size, alpha=False)
    y, x = np.mgrid[0:size, 0:size] / (size - 1) * 2 - 1
    r = np.sqrt(x * x + y * y)
    px = np.zeros((size, size, 4), np.float32); px[..., 3] = 1
    irisr = 0.78; m = r < irisr
    g = np.clip(1 - r / irisr, 0, 1) ** 0.5
    for c in range(3):
        px[..., c] = np.where(m, iris[c] * (0.55 + 0.45 * g), 0.0)
    pup = np.sqrt(x * x + (y + 0.02) ** 2) < 0.36
    px[pup, :3] = 0.02
    for cx, cy, rr in ((-0.2, 0.25, 0.14), (0.18, -0.12, 0.06)):     # Glanzlichter
        hl = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) < rr
        px[hl, :3] = 1.0
    img.pixels.foreach_set(px.ravel())
    img.pack()
    return img

eye_img = eye_image('Auge')
eye_mat = bpy.data.materials.new('Display-Auge'); eye_mat.use_nodes = True
nt = eye_mat.node_tree; nt.nodes.clear()
tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = eye_img
em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 2.5
out = nt.nodes.new('ShaderNodeOutputMaterial')
nt.links.new(tex.outputs['Color'], em.inputs['Color']); nt.links.new(em.outputs['Emission'], out.inputs['Surface'])

eyes = []
for i, e in enumerate(INFO['eyes']):
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=e['radius'] * MM, fill_type='NGON')
    ob = bpy.context.active_object; ob.name = f'Auge_{"links" if i == 0 else "rechts"}'
    n = Vector(e['normal']); up = Vector(e['up']); xx = up.cross(n)
    R = Matrix((xx, up, n)).transposed().to_4x4()
    ob.matrix_world = Matrix.Translation(Vector(e['center']) * MM) @ R
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.uv.smart_project(); bpy.ops.object.mode_set(mode='OBJECT')
    # UV exakt aus der Kreisform (smart_project als Fallback)
    uv = ob.data.uv_layers.active.data
    for loop in ob.data.loops:
        v = ob.data.vertices[loop.vertex_index].co
        uv[loop.index].uv = (v.x / (2 * e['radius'] * MM) + 0.5, v.y / (2 * e['radius'] * MM) + 0.5)
    ob.data.materials.append(eye_mat)
    eyes.append(ob)

# ------------------------------------------------------------ Gelenke: Drehen (z) und Nicken (x)
def empty(name, loc, parent=None):
    e = bpy.data.objects.new(name, None); scene.collection.objects.link(e)
    e.location = loc; e.empty_display_size = 0.03
    if parent: e.parent = parent
    return e
pan = empty('Gelenk_Drehen', (0, 0, INFO['pan_z'] * MM))
tilt = empty('Gelenk_Nicken', (0, 0, (INFO['tilt_z'] - INFO['pan_z']) * MM), pan)
bpy.context.view_layer.update()
def reparent(o, par):
    mw = o.matrix_world.copy(); o.parent = par; o.matrix_parent_inverse = par.matrix_world.inverted(); o.matrix_world = mw
reparent(P['Drehteller'], pan)
for n in ('Joch', 'Hutboden', 'Hut', 'Hut_Punkte'):
    reparent(P[n], tilt)

# LED-Ring im Hut als Licht
bpy.ops.object.light_add(type='POINT', location=(0, 0, INFO['led_z'] * MM))
led = bpy.context.active_object; led.name = 'LED_Ring'; led.data.shadow_soft_size = 0.03
led.data.energy = 6.0; led.data.color = (1.0, 0.55, 0.3)
reparent(led, tilt)

# ------------------------------------------------------------ Bühne: Tisch, Licht, Kamera
bpy.ops.mesh.primitive_plane_add(size=3, location=(0, 0, -0.0005))
tisch = bpy.context.active_object; tisch.name = 'Tisch'
assign(tisch, material('Holz hell', (0.62, 0.45, 0.30), 0.45))
world = scene.world or bpy.data.worlds.new('Welt'); scene.world = world; world.use_nodes = True
bg = world.node_tree.nodes.get('Background')
if bg:
    bg.inputs['Color'].default_value = (0.18, 0.16, 0.2, 1); bg.inputs['Strength'].default_value = 0.6
def area(name, loc, energy, size, color):
    bpy.ops.object.light_add(type='AREA', location=loc); l = bpy.context.active_object
    l.name = name; l.data.energy = energy; l.data.size = size; l.data.color = color
    d = Vector((0, 0, 0.11)) - l.location; l.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
area('Licht_Haupt', (0.45, 0.55, 0.55), 60, 0.6, (1.0, 0.93, 0.85))
area('Licht_Fuell', (-0.6, 0.35, 0.3), 18, 0.8, (0.8, 0.85, 1.0))
area('Licht_Kante', (-0.2, -0.6, 0.5), 40, 0.4, (1.0, 0.8, 0.7))

bpy.ops.object.camera_add(location=(0.30, 0.62, 0.26))
cam = bpy.context.active_object; cam.name = 'Kamera'; scene.camera = cam
cam.data.lens = 55
target = empty('Kamera_Ziel', (0, 0, 0.105))
c = cam.constraints.new('TRACK_TO'); c.target = target; c.track_axis = 'TRACK_NEGATIVE_Z'; c.up_axis = 'UP_Y'
cam.data.dof.use_dof = True; cam.data.dof.focus_object = target; cam.data.dof.aperture_fstop = 4.0

# ------------------------------------------------------------ Animation
def key(ob, path, frame, value, idx=None):
    if idx is None:
        setattr(ob, path, value); ob.keyframe_insert(path, frame=frame)
    else:
        getattr(ob, path)[idx] = value; ob.keyframe_insert(path, index=idx, frame=frame)
s = lambda t: int(1 + t * FPS)
# Kopf: umsehen, nicken, zur Kamera drehen
for t, p_deg, t_deg in ((0, 0, 0), (1.5, 0, 0), (3, 22, -4), (4.5, 22, -4), (5.5, -18, 5), (7, -18, 5),
                        (8, 0, 0), (8.6, 0, 8), (9.0, 0, -6), (9.4, 0, 7), (9.8, 0, 0), (12, 12, -3), (14, 0, 0)):
    key(pan, 'rotation_euler', s(t), math.radians(p_deg), 2)
    key(tilt, 'rotation_euler', s(t), math.radians(t_deg), 0)
# Blinzeln (Augen-Display kurz zusammenstauchen)
for ob in eyes:
    for t in (2.2, 6.3, 10.4, 12.9):
        key(ob, 'scale', s(t) - 3, 1.0, 1); key(ob, 'scale', s(t), 0.08, 1); key(ob, 'scale', s(t) + 3, 1.0, 1)
# Licht: Atmen -> Regen (blau) -> Lagerfeuer (orange flackernd) -> warm
hut_b, pkt_b, bod_b = bsdf(M['Hut']), bsdf(M['Hut_Punkte']), bsdf(M['Hutboden'])
def glow(t, col, e_led, e_hut):
    f = s(t)
    led.data.color = col; led.data.keyframe_insert('color', frame=f)
    led.data.energy = e_led; led.data.keyframe_insert('energy', frame=f)
    for b, k in ((hut_b, 1.0), (pkt_b, 1.3), (bod_b, 0.8)):
        for nm in ('Emission Color', 'Emission'):
            if nm in b.inputs:
                b.inputs[nm].default_value = (*col, 1); b.inputs[nm].keyframe_insert('default_value', frame=f); break
        b.inputs['Emission Strength'].default_value = e_hut * k
        b.inputs['Emission Strength'].keyframe_insert('default_value', frame=f)
import random
random.seed(3)
glow(0, (1.0, 0.55, 0.3), 3, 0.05); glow(1.5, (1.0, 0.55, 0.3), 9, 0.35); glow(3, (1.0, 0.55, 0.3), 4, 0.12)
glow(4.5, (0.35, 0.55, 1.0), 10, 0.45); glow(7.5, (0.35, 0.6, 1.0), 8, 0.35)          # Regen
for i in range(30):                                                                     # Lagerfeuer
    t = 8.5 + i * 0.12; k = 0.7 + 0.3 * random.random()
    glow(t, (1.0, 0.42 * k + 0.1, 0.08), 12 * k, 0.5 * k)
glow(13, (1.0, 0.6, 0.35), 6, 0.2); glow(14, (1.0, 0.55, 0.3), 3, 0.05)

# ------------------------------------------------------------ Render-Einstellungen
for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE'):
    try:
        scene.render.engine = eng; break
    except Exception:
        pass
try:
    scene.eevee.use_raytracing = True
except Exception:
    pass
try:
    scene.eevee.use_bloom = True
except Exception:
    pass
scene.render.resolution_x, scene.render.resolution_y = (1080, 1920) if HOCH else (1920, 1080)
if HOCH:
    cam.location = (0.36, 0.75, 0.30); cam.data.lens = 45
scene.view_settings.view_transform = 'AgX' if 'AgX' in [i.identifier for i in scene.view_settings.bl_rna.properties['view_transform'].enum_items] else 'Filmic'

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, 'pilzbot_szene.blend'))
log('Szene gespeichert:', os.path.join(HERE, 'pilzbot_szene.blend'))

if '--render' in ARGS:
    scene.render.image_settings.file_format = 'FFMPEG'
    scene.render.ffmpeg.format = 'MPEG4'; scene.render.ffmpeg.codec = 'H264'
    scene.render.ffmpeg.constant_rate_factor = 'HIGH'
    scene.render.filepath = os.path.join(HERE, 'pilzbot_hochformat.mp4' if HOCH else 'pilzbot_vorschau.mp4')
    bpy.ops.render.render(animation=True)
    log('Video fertig:', scene.render.filepath)
