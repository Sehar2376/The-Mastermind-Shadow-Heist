"""Blender (bpy) tool: turn an approved room model into a game room skin.
Fits the floor plan to W x D game units (X 0..W, Y -D..0), floor at Z=0, removes stray far-away parts, cuts everything
above CUT (a cut-away 'dollhouse' view for the top-down camera), decimates to MAXTRIS and shrinks textures to <=1024.
Usage: python fit_room.py IN.glb OUT.glb [W D CUT MAXTRIS]
"""
import sys, math
import bpy, bmesh
import numpy as np
from mathutils import Vector, Matrix

src, dst = sys.argv[1], sys.argv[2]
W, D, CUT, MAXTRIS = (float(sys.argv[3]) if len(sys.argv) > 3 else 7.0, float(sys.argv[4]) if len(sys.argv) > 4 else 5.0,
                      float(sys.argv[5]) if len(sys.argv) > 5 else 1.6, int(sys.argv[6]) if len(sys.argv) > 6 else 60000)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
# meshes only, transforms applied, no armatures/animation
for o in list(bpy.data.objects):
    if o.type == "MESH":
        for m in list(o.modifiers):
            if m.type == "ARMATURE":
                o.modifiers.remove(m)
for o in list(bpy.data.objects):
    if o.type == "MESH":
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
for o in list(bpy.data.objects):
    if o.type != "MESH":
        bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
for o in meshes:
    o.data = o.data.copy() if o.data.users > 1 else o.data
    o.data.transform(o.matrix_world)
    o.matrix_world = Matrix.Identity(4)
    if o.data.shape_keys:
        o.shape_key_clear()
# robust bounds: 2..98 percentile of all vertices, then drop objects whose centre lies far outside
pts = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in meshes if len(o.data.vertices)])
lo, hi = np.percentile(pts, 2, axis=0), np.percentile(pts, 98, axis=0)
span = hi - lo
for o in meshes:
    if not len(o.data.vertices):
        bpy.data.objects.remove(o, do_unlink=True); continue
    c = np.array([v.co[:] for v in o.data.vertices]).mean(axis=0)
    if np.any(c < lo - 0.25 * span) or np.any(c > hi + 0.25 * span):
        bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
pts = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in meshes])
lo, hi = pts.min(axis=0), pts.max(axis=0)
w, d, h = hi - lo
rot = d > w * 1.05  # long side along X
T = Matrix.Translation(Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
R = Matrix.Rotation(math.pi / 2, 4, "Z") if rot else Matrix.Identity(4)
if rot:
    w, d = d, w
sx, sy = W / w, D / d
sz = (sx + sy) / 2
S = Matrix.Diagonal(Vector((sx, sy, sz, 1)))
M = Matrix.Translation(Vector((W / 2, -D / 2, 0))) @ S @ R @ T
for o in meshes:
    o.data.transform(M)
    o.data.update()
# cut away everything above CUT (or lower for low rooms, so the ceiling always goes)
CUT = min(CUT, 0.55 * h * sz)
for o in meshes:
    bm = bmesh.new(); bm.from_mesh(o.data)
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, plane_co=(0, 0, CUT), plane_no=(0, 0, 1), clear_outer=True)
    bm.to_mesh(o.data); bm.free()
# the near (south) wall would hide the room from the default camera: drop what stands high there
for o in meshes:
    bm = bmesh.new(); bm.from_mesh(o.data)
    kill = [f for f in bm.faces if all(v.co.y < -D + 0.45 for v in f.verts) and min(v.co.z for v in f.verts) > 0.35]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(o.data); bm.free()
for o in list(meshes):
    if not len(o.data.polygons):
        bpy.data.objects.remove(o, do_unlink=True)
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
if tris > MAXTRIS:
    # decimate only dense objects; floors, walls and other big flat parts keep their shape
    def ntri(o): return sum(len(p.vertices) - 2 for p in o.data.polygons)
    dense = [o for o in meshes if ntri(o) > 800]
    keep = tris - sum(ntri(o) for o in dense)
    ratio = max(0.05, (MAXTRIS - keep) / max(1, sum(ntri(o) for o in dense)))
    for o in dense:
        mod = o.modifiers.new("dec", "DECIMATE"); mod.ratio = ratio
        bpy.context.view_layer.objects.active = o
        with bpy.context.temp_override(object=o, active_object=o):
            bpy.ops.object.modifier_apply(modifier="dec")
tris2 = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in meshes)
for img in bpy.data.images:
    if img.size[0] > 0:
        big = max(img.size)
        if big > 1024 or (img.size[0] & (img.size[0] - 1)) or (img.size[1] & (img.size[1] - 1)):
            nx = min(1024, 1 << int(math.log2(max(img.size[0], 1))))
            ny = min(1024, 1 << int(math.log2(max(img.size[1], 1))))
            img.scale(max(nx, 4), max(ny, 4))
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_image_format="JPEG", export_jpeg_quality=80,
                          export_animations=False, export_skins=False, export_morph=False)
print(f"ROOMFIT {src} cut={CUT:.2f} rot={rot} size_in={w:.2f}x{d:.2f}x{h:.2f} tris {tris}->{tris2} meshes {len(meshes)}")
