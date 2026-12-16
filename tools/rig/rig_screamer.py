"""Rig the Screamer (16 Dec 2026). female_zombie_b.glb is a static mesh (no skeleton, no clips): in the game it slid
around as a statue. Here it gets the Normal infected's Mixamo skeleton (zombie_draft.glb), scaled to its height, new
weights (bone heat on a closed voxel shell, copied to every layer), and that model's clips re-baked onto it.
Mesh, materials and textures are not changed. Run: python rig_screamer.py -- <female.glb> <rig.glb> <out.glb>"""
import sys
import bpy

mesh_path, rig_path, out_path = sys.argv[-3], sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def imported(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


body = imported(mesh_path)
meshes = [o for o in body if o.type == "MESH"]
rig_objs = imported(rig_path)
src = next(o for o in rig_objs if o.type == "ARMATURE")
for o in rig_objs:
    if o is not src:
        bpy.data.objects.remove(o, do_unlink=True)
actions = [a for a in bpy.data.actions]
if src.animation_data:
    for t in list(src.animation_data.nla_tracks):
        src.animation_data.nla_tracks.remove(t)
else:
    src.animation_data_create()

bpy.context.view_layer.update()
# world bounds of the static body (meshes may sit under empties: use world coordinates)
import mathutils
zs, xs = [], []
for m in meshes:
    for v in m.data.vertices:
        w = m.matrix_world @ v.co; zs.append(w.z); xs.append(w.x)
top, bottom = max(zs), min(zs)
bpy.context.view_layer.update()
# skeleton height: from the lowest toe bone to the head-top bone, in world space
heads = [src.matrix_world @ b.head_local for b in src.data.bones]
rig_bottom = min(h.z for h in heads)
rig_top = max((src.matrix_world @ b.head_local).z for b in src.data.bones if "HeadTop" in b.name)
scale = (top - bottom) / (rig_top - rig_bottom + 0.02)
src.scale = src.scale * scale
bpy.context.view_layer.update()
rig_bottom = min((src.matrix_world @ b.head_local).z for b in src.data.bones)
src.location.z += bottom + 0.03 - rig_bottom
bpy.context.view_layer.update()
print("body height", round(top - bottom, 3), "bottom", round(bottom, 3), "x", round(min(xs), 2), round(max(xs), 2), "rig scale", round(scale, 3))
for n in ("Hips", "Head", "LeftFoot", "LeftHand", "HeadTop_End"):
    b = src.data.bones.get("mixamorig:" + n)
    if b: print("  bone", n, [round(v, 3) for v in (src.matrix_world @ b.head_local)])
print("  src scale", [round(v, 4) for v in src.scale], "loc", [round(v, 3) for v in src.location])

# the target skeleton: a copy in metres with no object transform (what Panda's loader expects)
arm = src.copy(); arm.data = src.data.copy(); arm.name = "Armature"; scene.collection.objects.link(arm)
arm.animation_data_clear()
for o in bpy.data.objects:
    o.select_set(o == arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# weights: closed voxel shell of the whole body -> bone heat -> copied to every layer by nearest surface
copies = []
for m in meshes:
    c = m.copy(); c.data = m.data.copy(); scene.collection.objects.link(c); c.parent = None
    c.matrix_world = m.matrix_world.copy(); copies.append(c)
bpy.ops.object.select_all(action="DESELECT")
for c in copies:
    c.select_set(True)
bpy.context.view_layer.objects.active = copies[0]
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.join()
proxy = copies[0]
for mod in list(proxy.modifiers):
    proxy.modifiers.remove(mod)
rm = proxy.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.008
bpy.ops.object.modifier_apply(modifier=rm.name)
bpy.context.view_layer.update()
pz = [(proxy.matrix_world @ v.co) for v in proxy.data.vertices]
print("proxy x", round(min(p.x for p in pz), 2), round(max(p.x for p in pz), 2), "z", round(min(p.z for p in pz), 2), round(max(p.z for p in pz), 2))
print("arm bones", {n: [round(v, 2) for v in (arm.matrix_world @ arm.data.bones["mixamorig:" + n].head_local)] for n in ("Hips", "Head", "LeftHand", "LeftFoot")}, "arm scale", [round(v, 3) for v in arm.scale])
bpy.ops.object.select_all(action="DESELECT")
proxy.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
arm.data.pose_position = "REST"
if not any(v.groups for v in proxy.data.vertices):
    # bone heat found no solution (the body is open clothing layers): weights from the distance to the nearest
    # bones instead (1/d^4 over the 3 closest bone segments, normalised)
    import numpy as np
    bones = [b for b in arm.data.bones if b.use_deform and not b.name.endswith("_End")]
    H = np.array([arm.matrix_world @ b.head_local for b in bones]); T = np.array([arm.matrix_world @ b.tail_local for b in bones])
    V = np.array([proxy.matrix_world @ v.co for v in proxy.data.vertices])
    seg = T - H; L2 = np.maximum((seg ** 2).sum(1), 1e-9)
    D = np.empty((len(V), len(bones)))
    for k in range(len(bones)):
        t = np.clip(((V - H[k]) @ seg[k]) / L2[k], 0, 1)
        D[:, k] = np.linalg.norm(V - (H[k] + t[:, None] * seg[k]), axis=1)
    W = 1.0 / np.maximum(D, 0.005) ** 4
    top = np.argsort(-W, axis=1)[:, :3]
    groups = {b.name: (proxy.vertex_groups.get(b.name) or proxy.vertex_groups.new(name=b.name)) for b in bones}
    hips_k = next(k for k, b in enumerate(bones) if b.name.endswith("Hips"))
    hips_z = H[hips_k][2]
    hem = hips_z - 0.42 * (hips_z - min(h[2] for h in H))  # the skirt band: from the hips down to about the hem
    for i in range(len(V)):
        w = W[i, top[i]]; w = w / w.sum()
        ws = dict(zip(top[i].tolist(), w.tolist()))
        z = V[i][2]
        if hem < z < hips_z:  # skirt and upper thighs: mostly the hips, so the skirt sways instead of tearing
            f = 0.35 + 0.65 * (z - hem) / (hips_z - hem)
            ws = {k: wk * (1 - f) for k, wk in ws.items()}
            ws[hips_k] = ws.get(hips_k, 0.0) + f
        for k, wk in ws.items():
            if wk > 0.01:
                groups[bones[k].name].add([i], float(wk), "REPLACE")
    print("distance weights used")
print("shell", len(proxy.data.vertices), "weighted", sum(1 for v in proxy.data.vertices if v.groups))
for m in meshes:
    # every body mesh straight under the armature, in world metres
    mw = m.matrix_world.copy(); m.parent = None; m.matrix_world = mw
    bpy.ops.object.select_all(action="DESELECT"); m.select_set(True); bpy.context.view_layer.objects.active = m
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    m.vertex_groups.clear()
    dt = m.modifiers.new("wt", "DATA_TRANSFER"); dt.object = proxy
    dt.use_vert_data = True; dt.data_types_verts = {"VGROUP_WEIGHTS"}; dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"; dt.layers_vgroup_select_dst = "INDEX"
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)
    for i, g in enumerate(m.vertex_groups):
        g.name = proxy.vertex_groups[i].name
    m.parent = arm
    mod = m.modifiers.new("Armature", "ARMATURE"); mod.object = arm
    print("weights", m.name, sum(1 for v in m.data.vertices if v.groups), "of", len(m.data.vertices))
bpy.data.objects.remove(proxy, do_unlink=True)
arm.data.pose_position = "POSE"
for o in body:  # empties the meshes hung under
    if o.type != "MESH" and o.name in bpy.data.objects:
        bpy.data.objects.remove(o, do_unlink=True)

# clips: each bone copies the source bone's world rotation (hips: also position)
for pb in arm.pose.bones:
    c = pb.constraints.new("COPY_ROTATION"); c.target = src; c.subtarget = pb.name
    c.target_space = c.owner_space = "WORLD"
    if pb.name.endswith("Hips"):
        c2 = pb.constraints.new("COPY_LOCATION"); c2.target = src; c2.subtarget = pb.name
        c2.target_space = c2.owner_space = "WORLD"
arm.animation_data_create()
baked = []
for act in actions:
    src.animation_data.action = act
    if hasattr(src.animation_data, "action_slot") and act.slots:
        src.animation_data.action_slot = act.slots[0]
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    arm.animation_data.action = None
    bpy.ops.object.select_all(action="DESELECT"); arm.select_set(True); bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.nla.bake(frame_start=f0, frame_end=f1, only_selected=True, visual_keying=True,
                     clear_constraints=False, use_current_action=False, bake_types={"POSE"})
    bpy.ops.object.mode_set(mode="OBJECT")
    new = arm.animation_data.action
    name = act.name; act.name = name + "_src"; new.name = name; new.use_fake_user = True
    baked.append(new); print("baked", name, f0, f1)
for pb in arm.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
bpy.data.objects.remove(src, do_unlink=True)
for act in list(bpy.data.actions):
    if act not in baked:
        bpy.data.actions.remove(act)
for act in baked:
    tr = arm.animation_data.nla_tracks.new(); tr.name = act.name
    tr.strips.new(act.name, int(act.frame_range[0]), act)
arm.animation_data.action = None
bpy.ops.object.select_all(action="DESELECT")
for o in [arm, *meshes]:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_skins=True,
                          export_yup=True, export_apply=False)
print("EXPORTED", out_path)
