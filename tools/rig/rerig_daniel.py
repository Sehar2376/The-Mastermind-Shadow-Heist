"""Re-rig Daniel (16 Dec 2026). The supplied daniel.glb has a skeleton that does not fit its mesh (arm bones horizontal
at chest height while the mesh arms hang lower from shoulders 17 cm higher; neck and head 20 cm low) and skin weights
that tie jacket and holster pieces to the arm and thumb bones. At rest nothing shows; any clip tears the arms off.

Here: bones moved to the mesh, weights recomputed (Blender automatic weights), and the idle / walk clips re-baked so
every bone keeps the same world orientation as in the original clip. Meshes, materials and textures are untouched.
Run: python rerig_daniel.py -- <in.glb> <out.glb>"""
import sys
import bpy
from mathutils import Vector

src_path, out_path = sys.argv[-2], sys.argv[-1]
RYAN = src_path.replace("daniel.glb", "ryan.glb")
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src_path)
scene = bpy.context.scene
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
stray = [o for o in bpy.data.objects if o.type == "MESH" and o.parent != arm]
actions = list(bpy.data.actions)
print("meshes", [m.name for m in meshes], "stray", [m.name for m in stray], "actions", [a.name for a in actions])

# the original armature, kept with its clips as the source of the motion (copied before the scale is applied below)
src = arm.copy(); src.data = arm.data.copy(); src.name = "SRC"; scene.collection.objects.link(src)
src.animation_data_create()
for o in (arm, src):  # the imported NLA tracks would mix every clip together: clips are played one at a time below
    if o.animation_data:
        for t in list(o.animation_data.nla_tracks):
            o.animation_data.nla_tracks.remove(t)
# the target armature in metres, no rotation (Panda's loader reads the re-weighted meshes in armature space)
for o in bpy.data.objects:
    o.select_set(o == arm)
bpy.context.view_layer.objects.active = arm
arm.animation_data.action = None if arm.animation_data else None
bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

# ---- 1. fit the bones of the target armature to the mesh (world positions, metres; z up) ----
P = "mixamorig:"
targets = {  # bone: (head, tail) in world space; None keeps that end
    "Spine": ((0, 0.0, 1.07), (0, 0.0, 1.20)),
    "Spine1": ((0, 0.0, 1.20), (0, 0.0, 1.36)),
    "Spine2": ((0, 0.0, 1.36), (0, 0.0, 1.58)),
    "Neck": ((0, 0.0, 1.58), (0, 0.0, 1.70)),
    "Head": ((0, 0.0, 1.70), (0, 0.0, 1.94)),
}
for side, s in (("Left", 1), ("Right", -1)):
    targets[side + "Shoulder"] = ((s * 0.045, 0.03, 1.50), (s * 0.19, 0.04, 1.49))
    targets[side + "Arm"] = ((s * 0.19, 0.04, 1.49), (s * 0.43, 0.035, 1.40))
    targets[side + "ForeArm"] = ((s * 0.43, 0.035, 1.40), (s * 0.625, -0.045, 1.31))
    targets[side + "Hand"] = ((s * 0.625, -0.045, 1.31), (s * 0.70, -0.08, 1.27))

bpy.context.view_layer.objects.active = arm
for o in bpy.data.objects:
    o.select_set(o == arm)
bpy.ops.object.mode_set(mode="EDIT")
mw_inv = arm.matrix_world.inverted()
eb = arm.data.edit_bones
# children that are not refitted move with their parent's head (fingers with the hand)
moved = {}
for name, (h, t) in targets.items():
    b = eb[P + name]
    old_head = b.head.copy()
    b.head = mw_inv @ Vector(h)
    b.tail = mw_inv @ Vector(t)
    moved[name] = (old_head, b.head.copy(), b)
for side in ("Left", "Right"):
    hand = eb[P + side + "Hand"]
    old_head = moved[side + "Hand"][0]
    delta = hand.head - old_head
    for c in hand.children_recursive:
        c.head += delta; c.tail += delta
bpy.ops.object.mode_set(mode="OBJECT")

# ---- 2. new weights: automatic (bone heat) from the fitted bones ----
# the original weights, kept for the head and hair (they were right there) and for any vertex bone heat cannot solve
orig = {}
for m in meshes:
    names = {g.index: g.name for g in m.vertex_groups}
    orig[m.name] = [[(names[e.group], e.weight) for e in v.groups if e.weight > 0] for v in m.data.vertices]
for m in meshes:
    m.vertex_groups.clear()
    for mod in list(m.modifiers):
        if mod.type == "ARMATURE":
            m.modifiers.remove(mod)
# one merged copy of the whole body gets the bone-heat weights; every layer then takes the weights of the nearest
# surface of that copy, so jacket, shirt and trousers that lie on top of each other bend together (no poke-through)
bpy.ops.object.select_all(action="DESELECT")
copies = []
for m in meshes:
    c = m.copy(); c.data = m.data.copy(); scene.collection.objects.link(c); copies.append(c)
for c in copies:
    c.select_set(True)
bpy.context.view_layer.objects.active = copies[0]
bpy.ops.object.join()
proxy = copies[0]; proxy.name = "WEIGHT_PROXY"
mw_keep = proxy.matrix_world.copy()
proxy.parent = None
proxy.matrix_world = mw_keep
bpy.ops.object.select_all(action="DESELECT"); proxy.select_set(True); bpy.context.view_layer.objects.active = proxy
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
print("proxy size (m)", [round(v, 2) for v in proxy.dimensions])
proxy.vertex_groups.clear()
for mod in list(proxy.modifiers):
    proxy.modifiers.remove(mod)
# one closed shell (voxel remesh): bone heat needs a watertight surface, overlapping clothing layers make it fail
rm = proxy.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.02
bpy.context.view_layer.objects.active = proxy
for o in bpy.data.objects:
    o.select_set(o == proxy)
bpy.ops.object.modifier_apply(modifier=rm.name)
print("proxy shell", len(proxy.data.vertices), "verts")
bpy.ops.object.select_all(action="DESELECT")
proxy.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type="ARMATURE_AUTO")
arm.data.pose_position = "REST"  # copy the weights with the shell in its rest shape, not in a leftover pose
wsum = sum(1 for v in proxy.data.vertices if sum(e.weight for e in v.groups) > 1e-4)
print("proxy", len(proxy.data.vertices), "verts weighted", wsum, "groups", len(proxy.vertex_groups))
for m in meshes:
    dt = m.modifiers.new("wt", "DATA_TRANSFER")
    dt.object = proxy
    dt.use_vert_data = True
    dt.data_types_verts = {"VGROUP_WEIGHTS"}
    dt.vert_mapping = "POLYINTERP_NEAREST"
    dt.layers_vgroup_select_src = "ALL"
    dt.layers_vgroup_select_dst = "INDEX"
    bpy.context.view_layer.objects.active = m
    for o in bpy.data.objects:
        o.select_set(o == m)
    bpy.ops.object.datalayout_transfer(modifier=dt.name)
    bpy.ops.object.modifier_apply(modifier=dt.name)
    for i, g in enumerate(m.vertex_groups):  # the copy goes by index: give the groups their bone names back
        g.name = proxy.vertex_groups[i].name
    lo = min(m.data.vertices, key=lambda v: (m.matrix_world @ v.co).z)
    hi = max(m.data.vertices, key=lambda v: abs((m.matrix_world @ v.co).x))
    for tag, v in (("lowest", lo), ("widest", hi)):
        print("   ", m.name, tag, [round(c, 2) for c in (m.matrix_world @ v.co)], sorted(((round(e.weight, 2), m.vertex_groups[e.group].name) for e in v.groups), reverse=True)[:3])
    plo = min(proxy.data.vertices, key=lambda v: v.co.z)
    print("    proxy lowest", [round(c, 2) for c in plo.co], sorted(((round(e.weight, 2), proxy.vertex_groups[e.group].name) for e in plo.groups), reverse=True)[:3])
    print("transfer", m.name, sum(1 for v in m.data.vertices if sum(e.weight for e in v.groups) > 1e-4), "of", len(m.data.vertices))
    m.parent = arm
    m.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = m.modifiers.new("Armature", "ARMATURE"); mod.object = arm
bpy.data.objects.remove(proxy, do_unlink=True)
arm.data.pose_position = "POSE"
HEAD_Z = 1.64  # above the collar: original weights
for m in meshes:
    mw = m.matrix_world
    kept = 0
    for v in m.data.vertices:
        total = sum(e.weight for e in v.groups)
        if (mw @ v.co).z > HEAD_Z or total < 1e-4:
            for e in list(v.groups):
                m.vertex_groups[e.group].remove([v.index])
            for gname, w in orig[m.name][v.index]:
                g = m.vertex_groups.get(gname) or m.vertex_groups.new(name=gname)
                g.add([v.index], w, "REPLACE")
            kept += 1
    print("weights", m.name, len(m.data.vertices), "verts,", kept, "kept original")

bpy.context.view_layer.objects.active = arm
for o in bpy.data.objects:
    o.select_set(o == arm)
# ---- 3. re-bake every clip: each target bone copies the source bone's world rotation; the hips copy position ----
bpy.ops.object.mode_set(mode="POSE")
for pb in arm.pose.bones:
    c = pb.constraints.new("COPY_ROTATION"); c.target = src; c.subtarget = pb.name
    c.target_space = c.owner_space = "WORLD"
    if pb.name == P + "Hips":
        c2 = pb.constraints.new("COPY_LOCATION"); c2.target = src; c2.subtarget = pb.name
        c2.target_space = c2.owner_space = "WORLD"
bpy.ops.object.mode_set(mode="OBJECT")
arm.animation_data_create()
baked = []
for act in actions:
    src.animation_data.action = act
    if hasattr(src.animation_data, "action_slot") and act.slots:
        src.animation_data.action_slot = act.slots[0]
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    arm.animation_data.action = None
    bpy.context.view_layer.objects.active = arm
    for o in bpy.data.objects:
        o.select_set(o == arm)
    bpy.ops.object.mode_set(mode="POSE")
    bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.nla.bake(frame_start=f0, frame_end=f1, only_selected=True, visual_keying=True,
                     clear_constraints=False, use_current_action=False, bake_types={"POSE"})
    bpy.ops.object.mode_set(mode="OBJECT")
    new = arm.animation_data.action
    name = act.name
    act.name = name + "_orig"
    new.name = name
    new.use_fake_user = True
    baked.append(new)
    import math
    spread = 0.0
    for fc in new.fcurves if hasattr(new, "fcurves") else []:
        if "LeftArm" in fc.data_path and "rotation" in fc.data_path:
            vals = [k.co[1] for k in fc.keyframe_points]
            spread = max(spread, max(vals) - min(vals))
    print("baked", name, f0, f1, "LeftArm rotation spread", round(spread, 3))
# ---- 3b. Daniel had no run clip (the game sped up his walk): Ryan's run, same Mixamo skeleton, re-baked the same way
# onto Daniel's fitted bones, Ryan's rig scaled to Daniel's hip height so the feet stay on the floor ----
for pb in arm.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=RYAN)
new_objs = [o for o in bpy.data.objects if o not in before]
ryan = next(o for o in new_objs if o.type == "ARMATURE")
for o in new_objs:
    if o is not ryan:
        bpy.data.objects.remove(o, do_unlink=True)
if ryan.animation_data:
    for t in list(ryan.animation_data.nla_tracks):
        ryan.animation_data.nla_tracks.remove(t)
else:
    ryan.animation_data_create()
ryan_hips = (ryan.matrix_world @ ryan.data.bones["Hips"].head_local).z
dan_hips = (arm.matrix_world @ arm.data.bones[P + "Hips"].head_local).z
ryan.scale = ryan.scale * (dan_hips / ryan_hips)
bpy.context.view_layer.update()
run_src = next(a for a in bpy.data.actions if a.name.split(".")[0] == "run")
for pb in arm.pose.bones:
    short = pb.name.replace(P, "")
    if short not in ryan.pose.bones:
        continue
    c = pb.constraints.new("COPY_ROTATION"); c.target = ryan; c.subtarget = short
    c.target_space = c.owner_space = "WORLD"
    if short == "Hips":
        c2 = pb.constraints.new("COPY_LOCATION"); c2.target = ryan; c2.subtarget = short
        c2.target_space = c2.owner_space = "WORLD"
ryan.animation_data.action = run_src
if hasattr(ryan.animation_data, "action_slot") and run_src.slots:
    ryan.animation_data.action_slot = run_src.slots[0]
f0, f1 = int(round(run_src.frame_range[0])), int(round(run_src.frame_range[1]))
arm.animation_data.action = None
bpy.context.view_layer.objects.active = arm
for o in bpy.data.objects:
    o.select_set(o == arm)
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.pose.select_all(action="SELECT")
bpy.ops.nla.bake(frame_start=f0, frame_end=f1, only_selected=True, visual_keying=True,
                 clear_constraints=False, use_current_action=False, bake_types={"POSE"})
bpy.ops.object.mode_set(mode="OBJECT")
run_new = arm.animation_data.action
run_src.name = "run_ryan_src"
run_new.name = "run"; run_new.use_fake_user = True
baked.append(run_new)
print("baked run from Ryan", f0, f1, "scale", round(dan_hips / ryan_hips, 3))
bpy.data.objects.remove(ryan, do_unlink=True)
for act in list(bpy.data.actions):
    if act not in baked and act.name not in [b.name for b in baked]:
        bpy.data.actions.remove(act)
# drop the constraints, the source rig and the original clips
for pb in arm.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
bpy.data.objects.remove(src, do_unlink=True)
for act in list(bpy.data.actions):
    if act.name.endswith("_orig"):
        bpy.data.actions.remove(act)
arm.animation_data.action = baked[0]
# NLA tracks so the exporter writes every clip by its name
for act in baked:
    tr = arm.animation_data.nla_tracks.new(); tr.name = act.name
    tr.strips.new(act.name, int(act.frame_range[0]), act)
arm.animation_data.action = None

# ---- 4. export (meshes, materials, textures as they were) ----
bpy.ops.object.select_all(action="DESELECT")
keep = [arm, *meshes, *stray]
for o in keep:
    o.select_set(True)
bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_skins=True,
                          export_yup=True, export_apply=False)
print("EXPORTED", out_path)
