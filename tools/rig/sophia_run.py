"""Give Sophia a run clip (16 Dec 2026). sophia.glb has only idle and walk, so at running speed the game had to play the
walk far too fast (feet sliding). Ryan's run is transferred bone by bone (different skeleton: a name map); each bone
turns from its rest pose as Ryan's bone does, in Sophia's facing direction. Her mesh, weights, materials and her own
idle / walk are kept (re-baked 1:1). Run: python sophia_run.py -- <sophia.glb> <ryan.glb> <out.glb>"""
import math
import sys
import bpy
from mathutils import Matrix, Quaternion

soph_path, ryan_path, out_path = sys.argv[-3], sys.argv[-2], sys.argv[-1]
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def imported(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]


s_objs = imported(soph_path)
src = next(o for o in s_objs if o.type == "ARMATURE")
meshes = [o for o in s_objs if o.type == "MESH"]
own = list(bpy.data.actions)
for o in (src,):
    if o.animation_data:
        for t in list(o.animation_data.nla_tracks):
            o.animation_data.nla_tracks.remove(t)
print("sophia", src.name, [m.name for m in meshes], [a.name for a in own])

# target: the same skeleton in metres without object transform (as Panda's loader reads the re-written meshes)
arm = src.copy(); arm.data = src.data.copy(); scene.collection.objects.link(arm); arm.animation_data_clear()
for m in meshes:
    mw = m.matrix_world.copy(); m.parent = arm; m.matrix_world = mw
    for mod in m.modifiers:
        if mod.type == "ARMATURE":
            mod.object = arm
for o in bpy.data.objects:
    o.select_set(o == arm)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

# 1. her own clips, copied 1:1 (each bone copies the same bone of the original rig in world space)
for pb in arm.pose.bones:
    c = pb.constraints.new("COPY_TRANSFORMS"); c.target = src; c.subtarget = pb.name
    c.target_space = c.owner_space = "WORLD"
src.animation_data_create()
baked = []
for act in own:
    src.animation_data.action = act
    if hasattr(src.animation_data, "action_slot") and act.slots:
        src.animation_data.action_slot = act.slots[0]
    f0, f1 = int(round(act.frame_range[0])), int(round(act.frame_range[1]))
    arm.animation_data_create(); arm.animation_data.action = None
    for o in bpy.data.objects:
        o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="POSE"); bpy.ops.pose.select_all(action="SELECT")
    bpy.ops.nla.bake(frame_start=f0, frame_end=f1, only_selected=True, visual_keying=True, clear_constraints=False,
                     use_current_action=False, bake_types={"POSE"})
    bpy.ops.object.mode_set(mode="OBJECT")
    new = arm.animation_data.action; name = act.name; act.name = name + "_src"; new.name = name
    new.use_fake_user = True; baked.append(new); print("baked own", name, f0, f1)
for pb in arm.pose.bones:
    for c in list(pb.constraints):
        pb.constraints.remove(c)
src.animation_data.action = None

def forward(o, act, foot):
    """The direction a lifted foot swings in: the way the character faces (horizontal unit vector)."""
    o.animation_data.action = act
    if hasattr(o.animation_data, "action_slot") and act.slots:
        o.animation_data.action_slot = act.slots[0]
    pts = []
    for f in range(int(act.frame_range[0]), int(act.frame_range[1]) + 1):
        scene.frame_set(f)
        pts.append((o.matrix_world @ o.pose.bones[foot].head).copy())
    zlow = min(p.z for p in pts); zr = max(p.z for p in pts) - zlow
    v = [0.0, 0.0]
    for a, b in zip(pts, pts[1:]):
        if a.z > zlow + 0.4 * zr:  # lifted: swinging forward
            v[0] += b.x - a.x; v[1] += b.y - a.y
    n = math.hypot(*v) or 1.0
    return (v[0] / n, v[1] / n)

walk_src = next(a for a in bpy.data.actions if a.name == "walk_src")
fs_dir = forward(src, walk_src, "L_Foot_2")
src.animation_data.action = None
print("sophia forward", [round(c, 2) for c in fs_dir])

# 2. Ryan's run through the name map
r_objs = imported(ryan_path)
ryan = next(o for o in r_objs if o.type == "ARMATURE")
for o in r_objs:
    if o is not ryan:
        bpy.data.objects.remove(o, do_unlink=True)
if ryan.animation_data:
    for t in list(ryan.animation_data.nla_tracks):
        ryan.animation_data.nla_tracks.remove(t)
else:
    ryan.animation_data_create()
run = next(a for a in bpy.data.actions if a.name.split(".")[0] == "run")
MAP = {"Hips": "Hip_39", "Spine": "Waist_38", "Spine1": "Spine01_37", "Spine2": "Spine02_36", "Neck": "NeckTwist01_19",
       "Head": "Head_17"}
for side, s in (("Left", "L"), ("Right", "R")):
    MAP.update({f"{side}Shoulder": None, f"{side}Arm": None})
    num = {"L": {"Clavicle": 27, "Upperarm": 26, "Forearm": 23, "Hand": 22, "Thigh": 8, "Calf": 5, "Foot": 2},
           "R": {"Clavicle": 35, "Upperarm": 34, "Forearm": 33, "Hand": 32, "Thigh": 15, "Calf": 14, "Foot": 11}}[s]
    MAP.update({f"{side}Shoulder": f"{s}_Clavicle_{num['Clavicle']}", f"{side}Arm": f"{s}_Upperarm_{num['Upperarm']}",
                f"{side}ForeArm": f"{s}_Forearm_{num['Forearm']}", f"{side}Hand": f"{s}_Hand_{num['Hand']}",
                f"{side}UpLeg": f"{s}_Thigh_{num['Thigh']}", f"{side}Leg": f"{s}_Calf_{num['Calf']}",
                f"{side}Foot": f"{s}_Foot_{num['Foot']}"})
MAP = {k: v for k, v in MAP.items() if v and k in ryan.pose.bones and v in arm.pose.bones}
print("mapped", len(MAP))
# Ryan scaled to her hip height; facing: the yaw between their feet (toes point forward)
bpy.context.view_layer.update()
def wpos(o, bone):
    return o.matrix_world @ o.data.bones[bone].head_local
ryan.scale = ryan.scale * (wpos(arm, MAP["Hips"]).z / wpos(ryan, "Hips").z)
bpy.context.view_layer.update()
def yaw(o, foot, knee):
    d = wpos(o, foot) - wpos(o, knee)  # not used for yaw (vertical); use the foot bone direction instead
    b = o.data.bones[foot]
    v = (o.matrix_world.to_3x3() @ (b.tail_local - b.head_local))
    return math.atan2(v.y, v.x)
fr_dir = forward(ryan, run, "LeftFoot")
ryan.animation_data.action = None
print("ryan forward", [round(c, 2) for c in fr_dir])
dyaw = math.atan2(fs_dir[1], fs_dir[0]) - math.atan2(fr_dir[1], fr_dir[0])
F = Matrix.Rotation(dyaw, 3, "Z")
print("facing difference (deg)", round(math.degrees(dyaw), 1))

ryan.animation_data.action = run
if hasattr(ryan.animation_data, "action_slot") and run.slots:
    ryan.animation_data.action_slot = run.slots[0]
rest_r = {k: (ryan.matrix_world @ ryan.data.bones[k].matrix_local).to_3x3() for k in MAP}
hips_rest_r = wpos(ryan, "Hips")
arm.animation_data.action = None
out = bpy.data.actions.new("run"); out.use_fake_user = True
arm.animation_data.action = out
order = [k for k in MAP]  # parents before children: MAP is filled from the hips outward
order.sort(key=lambda k: len(arm.pose.bones[MAP[k]].parent_recursive))
f0, f1 = int(round(run.frame_range[0])), int(round(run.frame_range[1]))
for pb in arm.pose.bones:
    pb.rotation_mode = "QUATERNION"; pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0)
for f in range(f0, f1 + 1):
    scene.frame_set(f)
    for pb in arm.pose.bones:  # start every frame from rest
        pb.rotation_quaternion = Quaternion(); pb.location = (0, 0, 0)
    bpy.context.view_layer.update()
    for k in order:
        tb = arm.pose.bones[MAP[k]]
        cur_r = (ryan.matrix_world @ ryan.pose.bones[k].matrix).to_3x3()
        delta = F @ (cur_r @ rest_r[k].inverted()) @ F.inverted()
        damp = 0.4 if any(t in k for t in ("Shoulder", "Arm", "Hand")) else (0.85 if "UpLeg" in k else 1.0)
        if damp < 1.0:  # her arms rest differently from Ryan's: a softer swing keeps the hands out of the dress
            delta = Quaternion().slerp(delta.to_quaternion(), damp).to_matrix()
        rest_t = (arm.matrix_world @ arm.data.bones[MAP[k]].matrix_local).to_3x3()
        want = delta @ rest_t
        head = tb.matrix.to_translation()
        if k == "Hips":
            moved = F @ (wpos_pose := (ryan.matrix_world @ ryan.pose.bones["Hips"].head) - hips_rest_r)
            head = head + arm.matrix_world.inverted().to_3x3() @ moved
        tb.matrix = Matrix.Translation(head) @ (arm.matrix_world.inverted().to_3x3() @ want).to_4x4()
        bpy.context.view_layer.update()
        tb.keyframe_insert("rotation_quaternion", frame=f)
        if k == "Hips":
            tb.keyframe_insert("location", frame=f)
baked.append(out); print("baked run from Ryan", f0, f1)
run.name = "run_ryan_src"
bpy.data.objects.remove(ryan, do_unlink=True)
bpy.data.objects.remove(src, do_unlink=True)
for act in list(bpy.data.actions):
    if act not in baked:
        bpy.data.actions.remove(act)
arm.animation_data.action = None
out.name = "run"
for act in baked:
    tr = arm.animation_data.nla_tracks.new(); tr.name = act.name
    tr.strips.new(act.name, int(act.frame_range[0]), act)
for o in bpy.data.objects:
    o.select_set(o in [arm, *meshes])
bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", use_selection=True, export_animations=True,
                          export_animation_mode="NLA_TRACKS", export_force_sampling=True, export_skins=True,
                          export_yup=True, export_apply=False)
print("EXPORTED", out_path)
