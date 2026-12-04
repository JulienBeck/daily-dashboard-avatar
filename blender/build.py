import gzip
import importlib
import json
import math
import sys

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector


def enable_mpfb():
    # A background Blender only loads extensions that are switched on in saved
    # preferences; switch MPFB on for this run whatever the preferences say.
    import addon_utils
    for module in addon_utils.modules():
        name = module.__name__
        if name == "mpfb" or name.endswith(".mpfb"):
            if name not in bpy.context.preferences.addons:
                addon_utils.enable(name, default_set=True)
            return
    raise ValueError("MPFB is not installed in this Blender")


enable_mpfb()


def mpfb(package, key):
    for name in list(sys.modules):
        if name.endswith(package):
            return getattr(importlib.import_module(name), key)
    raise ValueError(f"MPFB not loaded: {package}")


HumanService = mpfb("mpfb.services.humanservice", "HumanService")
AssetService = mpfb("mpfb.services.assetservice", "AssetService")
TargetService = mpfb("mpfb.services.targetservice", "TargetService")

# Heroic proportions and a face with more character, shaped on top of the
# macros. "{}" stands for the side: the target is set on the left and the right.
MALE_STYLE = {
    "torso-vshape-incr": 0.7, "measure-shoulder-dist-incr": 0.6, "torso-muscle-pectoral-incr": 0.6,
    "torso-muscle-dorsi-incr": 0.5, "measure-waist-circ-decr": 0.25, "stomach-tone-incr": 0.5,
    "neck-scale-horiz-incr": 0.5, "neck-scale-depth-incr": 0.4,
    "{}-upperarm-muscle-incr": 0.7, "{}-upperarm-shoulder-muscle-incr": 0.8, "{}-lowerarm-muscle-incr": 0.7,
    "{}-lowerarm-scale-horiz-incr": 0.35, "{}-hand-scale-incr": 0.8, "{}-hand-fingers-diameter-incr": 0.5,
    "{}-upperleg-muscle-incr": 0.8, "{}-upperleg-scale-horiz-incr": 0.35, "{}-upperleg-scale-depth-incr": 0.3,
    "{}-lowerleg-muscle-incr": 0.8, "{}-lowerleg-scale-horiz-incr": 0.25, "{}-foot-scale-incr": 0.4,
    "lowerlegs-height-decr": 0.2,
    "head-scale-vert-incr": 0.35, "head-scale-horiz-incr": 0.35, "head-scale-depth-incr": 0.3,
    "head-square": 0.6, "chin-width-incr": 0.6, "chin-prominent-incr": 0.5, "chin-height-incr": 0.2,
    "{}-cheek-bones-incr": 0.5, "eyebrows-trans-forward": 0.5, "eyebrows-trans-down": 0.3,
    "nose-scale-vert-incr": 0.2, "nose-hump-incr": 0.3, "mouth-scale-horiz-incr": 0.15,
    # nothing anatomical for the cloth that follows the skin to trace
    "nipple-point-decr": 1.0, "nipple-size-decr": 1.0, "bulge-decr": 1.0,
}
FEMALE_STYLE = {
    "torso-vshape-incr": 0.3, "measure-waist-circ-decr": 0.45, "measure-shoulder-dist-incr": 0.25,
    "stomach-tone-incr": 0.5,
    "{}-upperarm-muscle-incr": 0.35, "{}-upperarm-shoulder-muscle-incr": 0.4, "{}-lowerarm-muscle-incr": 0.3,
    "{}-hand-scale-incr": 0.35, "{}-upperleg-muscle-incr": 0.35, "{}-lowerleg-muscle-incr": 0.3,
    "head-scale-vert-incr": 0.25, "head-scale-horiz-incr": 0.25, "head-scale-depth-incr": 0.2,
    "{}-eye-scale-incr": 1.0, "{}-cheek-bones-incr": 0.6, "chin-prominent-incr": 0.2,
    "nose-scale-horiz-decr": 0.2, "nose-point-up": 0.3, "mouth-lowerlip-volume-incr": 0.3,
    "nipple-point-decr": 1.0, "nipple-size-decr": 1.0,
}

FEMALE_LOOK = {
    "macro": {"gender": 0.0, "age": 0.42, "muscle": 0.62, "weight": 0.52, "proportions": 1.0, "height": 0.62,
              "cupsize": 0.5, "firmness": 0.65},
    "skin": "young_caucasian_female",
    "style": FEMALE_STYLE,
    "assets": [("eyes", "low-poly", "Eyes"), ("eyebrows", "eyebrow003", "Eyebrows"),
               ("eyelashes", "eyelashes02", "Eyelashes"), ("hair", "braid01", "Hair")],
}
MALE_LOOK = {
    "macro": {"gender": 1.0, "age": 0.48, "muscle": 1.0, "weight": 0.62, "proportions": 1.0, "height": 0.72,
              "cupsize": 0.5, "firmness": 0.5},
    "skin": "young_caucasian_male",
    "style": MALE_STYLE,
    "assets": [("eyes", "low-poly", "Eyes"), ("eyebrows", "eyebrow012", "Eyebrows"),
               ("eyelashes", "eyelashes01", "Eyelashes"), ("hair", "short02", "Hair")],
}
LOOKS = {"female": FEMALE_LOOK, "male": MALE_LOOK}


def arguments():
    raw = sys.argv[sys.argv.index("--") + 1:]
    return dict(zip(raw[::2], raw[1::2]))


def human(body):
    look = LOOKS[body]
    macro = dict(look["macro"], race={"african": 0.0, "asian": 0.0, "caucasian": 1.0})
    mesh = HumanService.create_human(macro_detail_dict=macro)
    # before the rig and the assets, so the bones and the eyes, brows and hair fit the new shape
    style(mesh, look["style"])
    skin =AssetService.find_asset_absolute_path(look["skin"] + ".mhmat", asset_subdir="skins")
    HumanService.set_character_skin(skin, mesh, skin_type="GAMEENGINE")
    rig = HumanService.add_builtin_rig(mesh, "game_engine")
    parts = {"body": mesh}
    for folder, name, kind in look["assets"]:
        path = AssetService.find_asset_absolute_path(name + ".mhclo", asset_subdir=folder)
        parts[folder] = HumanService.add_mhclo_asset(path, mesh, asset_type=kind, material_type="GAMEENGINE",
                                                    subdiv_levels=0)
    for obj in parts.values():
        settle(obj)
    return rig, parts


def style(mesh, targets):
    for name, weight in targets.items():
        for target in ([name.format(side) for side in "lr"] if "{}" in name else [name]):
            path = TargetService.target_full_path(target)
            if not path or not path.endswith(f"{target}.target.gz"):
                raise ValueError(f"no target called {target}")
            TargetService.load_target(mesh, path, weight=weight)


def activate(obj):
    bpy.ops.object.mode_set(mode="OBJECT") if bpy.context.object and bpy.context.object.mode != "OBJECT" else None
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def settle(obj):
    activate(obj)
    if obj.data.shape_keys:
        bpy.ops.object.shape_key_remove(all=True, apply_mix=True)
    for modifier in list(obj.modifiers):
        if modifier.type == "SUBSURF":
            obj.modifiers.remove(modifier)
        elif modifier.type == "MASK":
            bpy.ops.object.modifier_apply(modifier=modifier.name)
    for group in list(obj.vertex_groups):
        if group.name.startswith(("helper-", "joint-")) or group.name in ("Mid", "Left", "Right", "body",
                                                                        "HelperGeometry", "JointCubes"):
            obj.vertex_groups.remove(group)


def aim(rig, name, direction, twist=0.0):
    bpy.context.view_layer.update()
    pose = rig.pose.bones[name]
    rest = pose.bone.matrix_local.to_3x3()
    frame = rest
    if pose.parent:
        frame = pose.parent.matrix.to_3x3() @ pose.parent.bone.matrix_local.to_3x3().inverted() @ rest
    local = (frame.inverted() @ Vector(direction)).normalized()
    pose.rotation_mode = "QUATERNION"
    pose.rotation_quaternion = Vector((0, 1, 0)).rotation_difference(local) @ Quaternion((0, 1, 0), math.radians(twist))
    bpy.context.view_layer.update()


def bend(rig, name, x=0.0, y=0.0, z=0.0):
    pose = rig.pose.bones[name]
    pose.rotation_mode = "QUATERNION"
    pose.rotation_quaternion = pose.rotation_quaternion @ Quaternion((1, 0, 0), math.radians(x)) \
        @ Quaternion((0, 1, 0), math.radians(y)) @ Quaternion((0, 0, 1), math.radians(z))
    bpy.context.view_layer.update()


FINGERS = ("index", "middle", "ring", "pinky")


def stance(rig, phase):
    breath = math.sin(phase)
    sway = math.sin(phase * 0.5)
    for pose in rig.pose.bones:
        pose.rotation_mode = "QUATERNION"
        pose.rotation_quaternion = Quaternion()
    bend(rig, "spine_02", x=-1.2 * breath)
    bend(rig, "spine_03", x=-1.0 * breath)
    bend(rig, "neck_01", x=0.8 * breath)
    bend(rig, "head", z=2.5 * sway, x=-1.0)
    bend(rig, "pelvis", y=0.8 * sway)
    for side, sign in (("l", 1), ("r", -1)):
        aim(rig, f"upperarm_{side}", (sign * 0.3, 0.02 + 0.015 * breath, -1), twist=sign * -10)
        aim(rig, f"lowerarm_{side}", (sign * 0.16, -0.3 - 0.02 * sway, -1))
        for finger in FINGERS:
            for joint, angle in (("01", 38), ("02", 52), ("03", 34)):
                bend(rig, f"{finger}_{joint}_{side}", x=angle)
        bend(rig, f"thumb_02_{side}", x=18)
        bend(rig, f"thumb_03_{side}", x=22)


# How far a held weapon leans from across the fist towards the fingers: its tip dips
# forward and down instead of sticking straight out in front.
GRIP_TILT = 40
PALM_DEPTH = 0.012
FINGER_DEPTH = 0.009
CLENCH = {"01": 84, "02": 96, "03": 58}
THUMB_CLENCH = {"01": (0, 0, 0), "02": (32, 0, 0), "03": (48, 0, 0)}


def clench(rig, side):
    for finger in FINGERS:
        for joint, angle in CLENCH.items():
            name = f"{finger}_{joint}_{side}"
            rig.pose.bones[name].rotation_quaternion = Quaternion()
            bend(rig, name, x=angle)
    for joint, (x, y, z) in THUMB_CLENCH.items():
        name = f"thumb_{joint}_{side}"
        rig.pose.bones[name].rotation_quaternion = Quaternion()
        bend(rig, name, x=x, y=y, z=z)


def idle(rig, frames=96):
    rig.animation_data_create()
    action = bpy.data.actions.new("idle")
    rig.animation_data.action = action
    for frame in range(0, frames + 1, 6):
        stance(rig, 2 * math.pi * frame / frames)
        for pose in rig.pose.bones:
            pose.keyframe_insert("rotation_quaternion", frame=frame + 1)
    hands = [rig.pose.bones[name] for side, _ in SIDES for name in HAND(side) if name != f"hand_{side}"]
    grip = bpy.data.actions.new("grip")
    rig.animation_data.action = grip
    for frame in (1, frames + 1):
        stance(rig, 0.0)
        for side, _ in SIDES:
            clench(rig, side)
        for pose in hands:
            pose.keyframe_insert("rotation_quaternion", frame=frame)
    track = rig.animation_data.nla_tracks.new()
    track.name = "grip"
    track.strips.new("grip", 1, grip)
    track.mute = True
    rig.animation_data.action = action
    bpy.context.scene.frame_start, bpy.context.scene.frame_end = 1, frames + 1
    stance(rig, 0.0)


def bone_weights(obj):
    bones = {bone.name for bone in obj.parent.data.bones} if obj.parent and obj.parent.type == "ARMATURE" else None
    names = {group.index: group.name for group in obj.vertex_groups if bones is None or group.name in bones}
    return [{names[g.group]: g.weight for g in vertex.groups if g.weight > 0 and g.group in names} for vertex in obj.data.vertices]


def bone_head(rig, name):
    return rig.data.bones[name].head_local.copy()


def bone_tail(rig, name):
    return rig.data.bones[name].tail_local.copy()


def along(rig, name, t):
    return bone_head(rig, name).lerp(bone_tail(rig, name), t)


def axis(rig, name):
    return (bone_tail(rig, name) - bone_head(rig, name)).normalized()


def duplicate(obj, name):
    copy = obj.copy()
    copy.data = obj.data.copy()
    copy.name = name
    copy.data.name = name
    bpy.context.scene.collection.objects.link(copy)
    for modifier in list(copy.modifiers):
        if modifier.type != "ARMATURE":
            copy.modifiers.remove(modifier)
    return copy


def shell(body, name, bones, offset, cuts=(), keep=None, threshold=0.35, uv_scale=None, detail=0.5):
    obj = duplicate(body, name)
    weights = bone_weights(obj)
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    mesh.verts.ensure_lookup_table()
    names = sorted({bone for w in weights for bone in w})
    layer = mesh.verts.layers.int.new("dominant")
    for vertex in mesh.verts:
        w = weights[vertex.index]
        vertex[layer] = names.index(max(w, key=w.get)) if w else -1
    doomed = [v for v in mesh.verts
              if sum(w for b, w in weights[v.index].items() if b in bones) < threshold
              or (keep is not None and not keep(v.co))]
    bmesh.ops.delete(mesh, geom=doomed, context="VERTS")
    for cut in cuts:
        point, normal, only = cut if len(cut) == 3 else (*cut, None)
        allowed = {names.index(n) for n in only if n in names} if only else None
        faces = [f for f in mesh.faces if allowed is None or all(v[layer] in allowed for v in f.verts)]
        edges = list({e for f in faces for e in f.edges})
        verts = list({v for f in faces for v in f.verts})
        bmesh.ops.bisect_plane(mesh, geom=verts + edges + faces, plane_co=point, plane_no=normal, clear_outer=True)
    loose = [v for v in mesh.verts if not v.link_faces]
    bmesh.ops.delete(mesh, geom=loose, context="VERTS")
    mesh.normal_update()
    for vertex in mesh.verts:
        vertex.co += vertex.normal * offset
    if uv_scale:
        layer = mesh.loops.layers.uv.active
        for face in mesh.faces:
            for loop in face.loops:
                loop[layer].uv *= uv_scale
    mesh.to_mesh(obj.data)
    mesh.free()
    obj.data.attributes.remove(obj.data.attributes["dominant"])
    obj.data.materials.clear()
    if detail < 1:
        modifier = obj.modifiers.new("decimate", "DECIMATE")
        modifier.ratio = detail
        obj.modifiers.move(len(obj.modifiers) - 1, 0)
        apply_modifiers(obj)
    return obj


def cut(obj, point, normal):
    """Cuts `obj` along a plane and keeps what lies behind the normal."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    geom = mesh.verts[:] + mesh.edges[:] + mesh.faces[:]
    bmesh.ops.bisect_plane(mesh, geom=geom, plane_co=point, plane_no=normal, clear_outer=True)
    mesh.to_mesh(obj.data)
    mesh.free()


def relax(obj, iterations, factor=0.6):
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    inner = [v for v in mesh.verts if not v.is_boundary]
    for _ in range(iterations):
        bmesh.ops.smooth_vert(mesh, verts=inner, factor=factor, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    mesh.to_mesh(obj.data)
    mesh.free()


def solidify(obj, thickness, rim=True):
    modifier = obj.modifiers.new("solid", "SOLIDIFY")
    modifier.thickness = thickness
    modifier.offset = 1.0
    modifier.use_rim = rim
    modifier.use_even_offset = False
    modifier.use_quality_normals = True
    obj.modifiers.move(len(obj.modifiers) - 1, 0)
    apply_modifiers(obj, keep_armature=True)


def apply_modifiers(obj, keep_armature=True):
    activate(obj)
    for modifier in list(obj.modifiers):
        if keep_armature and modifier.type == "ARMATURE":
            continue
        bpy.ops.object.modifier_apply(modifier=modifier.name)


def smooth(obj, angle=50):
    activate(obj)
    obj.data.shade_smooth()
    obj.data.set_sharp_from_angle(angle=math.radians(angle))


def material(name, colour, roughness=0.7, metallic=0.0, normal=None, rough_map=None, alpha=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*srgb(colour), 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if normal:
        image = nodes.new("ShaderNodeTexImage")
        image.image = normal
        image.image.colorspace_settings.name = "Non-Color"
        node = nodes.new("ShaderNodeNormalMap")
        links.new(image.outputs["Color"], node.inputs["Color"])
        links.new(node.outputs["Normal"], bsdf.inputs["Normal"])
    if rough_map:
        image = nodes.new("ShaderNodeTexImage")
        image.image = rough_map
        image.image.colorspace_settings.name = "Non-Color"
        links.new(image.outputs["Color"], bsdf.inputs["Roughness"])
    if alpha:
        image = nodes.new("ShaderNodeTexImage")
        image.image = alpha
        image.image.colorspace_settings.name = "Non-Color"
        links.new(image.outputs["Color"], bsdf.inputs["Alpha"])
        mat.blend_method = "CLIP"
    return mat


def srgb(colour):
    def channel(value):
        value /= 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4
    colour = colour.lstrip("#")
    return tuple(channel(int(colour[i:i + 2], 16)) for i in (0, 2, 4))


def paint(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def bind(obj, rig, bone):
    obj.vertex_groups.clear()
    group = obj.vertex_groups.new(name=bone)
    group.add(range(len(obj.data.vertices)), 1.0, "REPLACE")
    modifier = obj.modifiers.new("rig", "ARMATURE")
    modifier.object = rig
    obj.parent = rig


def blend(obj, rig, bones):
    obj.vertex_groups.clear()
    groups = {name: obj.vertex_groups.new(name=name) for name in bones}
    heads = {name: (bone_head(rig, name), bone_tail(rig, name)) for name in bones}
    for vertex in obj.data.vertices:
        distances = {}
        for name, (head, tail) in heads.items():
            segment = tail - head
            t = max(0.0, min(1.0, (vertex.co - head).dot(segment) / segment.length_squared))
            distances[name] = (vertex.co - (head + segment * t)).length
        weights = {name: 1.0 / max(d, 1e-4) ** 4 for name, d in distances.items()}
        total = sum(weights.values())
        for name, weight in weights.items():
            if weight / total > 0.02:
                groups[name].add([vertex.index], weight / total, "REPLACE")
    modifier = obj.modifiers.new("rig", "ARMATURE")
    modifier.object = rig
    obj.parent = rig


def join(objects, name):
    activate(objects[0])
    for obj in objects[1:]:
        obj.select_set(True)
    bpy.ops.object.join()
    result = bpy.context.view_layer.objects.active
    result.name = name
    result.data.name = name
    return result


def primitive(kind, **options):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(**options)
    return bpy.context.view_layer.objects.active


def place(obj, matrix):
    obj.matrix_world = matrix @ obj.matrix_world
    activate(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def texture(name, size, height, strength=2.0):
    import numpy as np
    field = height(np.mgrid[0:size, 0:size].astype(np.float32) / size)
    dx = (np.roll(field, -1, axis=1) - np.roll(field, 1, axis=1)) * strength * size / 64
    dy = (np.roll(field, -1, axis=0) - np.roll(field, 1, axis=0)) * strength * size / 64
    normal = np.dstack([-dx, -dy, np.ones_like(field)])
    normal /= np.linalg.norm(normal, axis=2, keepdims=True)
    pixels = np.dstack([normal * 0.5 + 0.5, np.ones_like(field)]).astype(np.float32)
    image = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    image.pixels.foreach_set(pixels.ravel())
    image.pack()
    return image


def noise(shape, scale, seed):
    import numpy as np
    rng = np.random.default_rng(seed)
    coarse = rng.random((scale, scale)).astype(np.float32)
    reps = shape // scale
    big = np.kron(coarse, np.ones((reps, reps), dtype=np.float32))
    for _ in range(2):
        big = (big + np.roll(big, 1, 0) + np.roll(big, -1, 0) + np.roll(big, 1, 1) + np.roll(big, -1, 1)) / 5
    return big


def textures():
    import numpy as np
    size = 256

    def weave(grid):
        y, x = grid
        warp = np.sin(x * 2 * np.pi * 32) * np.sign(np.sin(y * 2 * np.pi * 16))
        weft = np.sin(y * 2 * np.pi * 32) * np.sign(np.sin(x * 2 * np.pi * 16 + np.pi / 2))
        return 0.5 * (np.abs(warp) + np.abs(weft)) + 0.3 * noise(size, 32, 1)

    def grain(_grid):
        return noise(size, 64, 2) * 0.7 + noise(size, 16, 3) * 0.6

    def rings(grid):
        y, x = grid
        n = 16
        out = np.zeros_like(x)
        for shift in (0.0, 0.5):
            cx = ((x * n + shift) % 1) - 0.5
            cy = ((y * n * 0.8 + shift) % 1) - 0.5
            r = np.sqrt(cx ** 2 + cy ** 2)
            out = np.maximum(out, np.clip(1 - np.abs(r - 0.36) / 0.12, 0, 1))
        return out

    def planks(grid):
        y, x = grid
        seams = np.clip(np.abs(((x * 5) % 1) - 0.5) * 2 - 0.92, 0, 1) * -8
        lines = np.sin((y * 3 + noise(size, 8, 4) * 0.6) * 2 * np.pi * 9) * 0.25
        return seams + lines + noise(size, 64, 5) * 0.3

    def hammered(_grid):
        return noise(size, 16, 6) * 0.6 + noise(size, 64, 7) * 0.2

    return {
        "cloth": texture("cloth", size, weave, 1.2),
        "leather": texture("leather", size, grain, 1.4),
        "chain": texture("chain", size, rings, 5.0),
        "wood": texture("wood", size, planks, 1.5),
        "metal": texture("metal", size, hammered, 0.5),
    }


def kuwahara(image, radius):
    """Oil-paint filter: every pixel takes the mean of the calmest of the four squares
    around it, so pores and stubble become soft strokes while edges stay put."""
    import numpy as np
    n = radius + 1
    padded = np.pad(image, ((radius, radius), (radius, radius), (0, 0)), mode="edge")
    luma = padded @ np.array([0.299, 0.587, 0.114], dtype=np.float32)

    def means(a):
        c = np.cumsum(np.cumsum(a, 0, dtype=np.float64), 1)
        c = np.pad(c, ((1, 0), (1, 0)) + ((0, 0),) * (a.ndim - 2))
        return (c[n:, n:] - c[:-n, n:] - c[n:, :-n] + c[:-n, :-n]) / (n * n)

    colour, spread = means(padded), means(luma ** 2) - means(luma) ** 2
    h, w = image.shape[:2]
    corners = [(0, 0), (0, radius), (radius, 0), (radius, radius)]
    colours = np.stack([colour[y:y + h, x:x + w] for y, x in corners])
    pick = np.argmin(np.stack([spread[y:y + h, x:x + w] for y, x in corners]), axis=0)
    return np.take_along_axis(colours, pick[None, ..., None], axis=0)[0].astype(np.float32)


def bake_occlusion(obj, size, distance=0.12, samples=48):
    import numpy as np
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.world = scene.world or bpy.data.worlds.new("bake")
    scene.world.light_settings.distance = distance
    scene.render.bake.margin = 16
    scene.render.bake.use_clear = False
    image = bpy.data.images.new("occlusion", size, size, alpha=False, float_buffer=True)
    # untouched texels count as open, so the seams never pick up a dark border
    image.pixels.foreach_set(np.ones(size * size * 4, dtype=np.float32))
    tree = obj.data.materials[0].node_tree
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    tree.nodes.active = node
    activate(obj)
    bpy.ops.object.bake(type="AO")
    occlusion = np.empty(size * size * 4, dtype=np.float32)
    image.pixels.foreach_get(occlusion)
    tree.nodes.remove(node)
    bpy.data.images.remove(image)
    return occlusion.reshape(size, size, 4)[..., 0]


def iron(obj, centre, radius, iterations):
    """Smooths the skin within `radius` of `centre`; the rim of the patch stays put."""
    mesh = bmesh.new()
    mesh.from_mesh(obj.data)
    patch = [v for v in mesh.verts if (v.co - centre).length < radius]
    for _ in range(iterations):
        bmesh.ops.smooth_vert(mesh, verts=patch, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    mesh.to_mesh(obj.data)
    mesh.free()


def plain(body):
    """Irons out what cloth that follows the skin would otherwise trace: the crotch and
    the nipples. The figure always wears its undershirt and shorts over them."""
    weights = bone_weights(body)
    points = [v.co.copy() for v in body.data.vertices]
    dominant = [max(w, key=w.get) if w else "" for w in weights]
    crotch = min((p for p, d in zip(points, dominant) if abs(p.x) < 0.012 and d in ("pelvis", "thigh_l", "thigh_r")),
                 key=lambda p: p.z)
    iron(body, crotch + Vector((0, -0.02, 0.04)), 0.08, 20)
    # the nipples are the vertices MakeHuman's own nipple target moves; only that small
    # patch is ironed, a wider one would pull the breast itself into a point
    with gzip.open(TargetService.target_full_path("nipple-size-incr"), "rt") as target:
        nipple = [int(line.split()[0]) for line in target if line.strip() and not line.startswith("#")]
    for sign in (1, -1):
        side = [points[i] for i in nipple if points[i].x * sign > 0]
        centre = sum(side, Vector()) / len(side)
        iron(body, centre, max((p - centre).length for p in side) + 0.006, 40)


def painted_skin(body, parts, size=1024):
    """Repaints the photographed skin: soft strokes instead of pores, a little richer
    colour, and the creases (eye sockets, under the jaw, between the fingers) shaded
    warm as a painter would, from occlusion baked on the figure itself."""
    import numpy as np
    photo = body.data.materials[0].node_tree.nodes["DiffuseTexture"].image
    photo.scale(size, size)
    pixels = np.empty(size * size * 4, dtype=np.float32)
    photo.pixels.foreach_get(pixels)
    pixels = pixels.reshape(size, size, 4)
    colour = kuwahara(pixels[..., :3], SKIN_STROKE)
    # shade with the reds held back, so shadows on skin turn warm rather than grey;
    # eyes and lashes would ring the eyes in black, only the hair may shade the scalp
    for name in ("eyes", "eyebrows", "eyelashes"):
        parts[name].hide_render = True
    gap = 1.0 - bake_occlusion(body, size)[..., None]
    for name in ("eyes", "eyebrows", "eyelashes"):
        parts[name].hide_render = False
    colour *= 1.0 - gap * np.array(SKIN_SHADE, dtype=np.float32)
    luma = colour @ np.array([0.299, 0.587, 0.114], dtype=np.float32)
    colour = luma[..., None] + (colour - luma[..., None]) * SKIN_RICHNESS
    pixels[..., :3] = np.clip(colour, 0.0, 1.0)
    photo.pixels.foreach_set(pixels.ravel())
    photo.pack()


class Body:
    def __init__(self, rig, mesh, hair=None):
        self.rig = rig
        self.mesh = mesh
        self.weights = bone_weights(mesh)
        self.points = [v.co.copy() for v in mesh.data.vertices]
        self.dominant = [max(w, key=w.get) if w else "" for w in self.weights]
        self.hair = [hair.matrix_world @ v.co for v in hair.data.vertices] if hair else []
        import numpy as np
        self.array = np.array([tuple(p) for p in self.points], dtype=np.float64)
        self.edges = np.array([e.vertices[:] for e in mesh.data.edges], dtype=np.int64)
        self.masks = {}

    def head(self, bone):
        return bone_head(self.rig, bone)

    def tail(self, bone):
        return bone_tail(self.rig, bone)

    def at(self, bone, t):
        return along(self.rig, bone, t)

    def axis(self, bone):
        return axis(self.rig, bone)

    def extent(self, bones, direction):
        d = Vector(direction).normalized()
        return max(p.dot(d) for p, b in zip(self.points, self.dominant) if b in bones)

    def support(self, centre, normal, basis, bones, band, angles):
        """How far the body reaches in each direction within the plane through `centre`:
        from the vertices close to the plane and from every edge that crosses it, so the
        outline holds even between the rings of a coarse limb."""
        import numpy as np
        key = frozenset(bones)
        if key not in self.masks:
            self.masks[key] = np.array([d in bones for d in self.dominant])
        mask = self.masks[key]
        offsets = self.array - np.array(tuple(centre))
        side = offsets @ np.array(tuple(normal))
        a, b = self.edges[:, 0], self.edges[:, 1]
        crossing = (mask[a] | mask[b]) & ((side[a] > 0) != (side[b] > 0))
        a, b = a[crossing], b[crossing]
        t = (side[a] / (side[a] - side[b]))[:, None]
        slice_ = np.concatenate([offsets[mask & (np.abs(side) < band)], offsets[a] + (offsets[b] - offsets[a]) * t])
        if len(slice_) == 0:
            return None
        u, v = basis
        flat = np.stack([slice_ @ np.array(tuple(u)), slice_ @ np.array(tuple(v))])
        directions = np.array([(math.cos(angle), math.sin(angle)) for angle in angles])
        return (directions @ flat).max(axis=1).tolist()


def basis(normal, reference):
    n = Vector(normal).normalized()
    ref = Vector(reference)
    u = (ref - n * ref.dot(n)).normalized()
    return u, n.cross(u)


def tube(body, name, stations, bones, offset, segments=40, arc=None, band=0.015, cap=None, tile=0.06, base=None):
    start, stop = arc if arc else (0.0, 2 * math.pi)
    closed = arc is None
    count = segments if closed else segments + 1
    angles = [start + (stop - start) * i / (segments if closed else segments) for i in range(count)]
    rings = []
    last = None
    for centre, normal, reference, extra, scale in stations:
        centre, normal = Vector(centre), Vector(normal).normalized()
        u, v = basis(normal, reference)
        radii = body.support(centre, normal, (u, v), bones, band, angles) or last
        if radii is None:
            continue
        last = radii
        ring = [centre + (u * math.cos(a) + v * math.sin(a)) * (r * scale + offset + extra) for a, r in zip(angles, radii)]
        rings.append(ring)
    mesh = bmesh.new()
    verts = [[mesh.verts.new(p) for p in ring] for ring in rings]
    uv = mesh.loops.layers.uv.new("UVMap")
    lengths = [0.0]
    for a, b in zip(rings, rings[1:]):
        lengths.append(lengths[-1] + (sum(a, Vector()) / len(a) - sum(b, Vector()) / len(b)).length)
    radius = sum((p - sum(rings[0], Vector()) / len(rings[0])).length for p in rings[0]) / len(rings[0])
    for r in range(len(verts) - 1):
        for i in range(count if closed else count - 1):
            j = (i + 1) % count
            face = mesh.faces.new((verts[r][i], verts[r][j], verts[r + 1][j], verts[r + 1][i]))
            for loop, (ii, rr) in zip(face.loops, ((i, r), (i + 1, r), (i + 1, r + 1), (i, r + 1))):
                loop[uv].uv = (ii / count * 2 * math.pi * radius / tile, lengths[rr] / tile)
    for point, ring in ((cap, verts[-1]), (base, verts[0])):
        if point is None:
            continue
        pole = mesh.verts.new(point)
        for i in range(count if closed else count - 1):
            mesh.faces.new((ring[i], ring[(i + 1) % count], pole))
    bmesh.ops.recalc_face_normals(mesh, faces=mesh.faces[:])
    data = bpy.data.meshes.new(name)
    mesh.to_mesh(data)
    mesh.free()
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    return obj


def bone_stations(body, bone, ts, reference, extras=None, scales=None):
    extras = extras or [0.0] * len(ts)
    scales = scales or [1.0] * len(ts)
    return [(body.at(bone, t), body.axis(bone), reference, e, s) for t, e, s in zip(ts, extras, scales)]


def vertical_stations(x, y, zs, extras=None, scales=None):
    extras = extras or [0.0] * len(zs)
    scales = scales or [1.0] * len(zs)
    return [(Vector((x, y, z)), Vector((0, 0, -1)), Vector((1, 0, 0)), e, s) for z, e, s in zip(zs, extras, scales)]


# Painted skin: brush size in texels of the 1024 map, how much each channel darkens
# in the creases, and the colour boost.
SKIN_STROKE = 4
SKIN_SHADE = (0.4, 0.62, 0.68)
SKIN_RICHNESS = 1.1
TORSO = {"pelvis", "spine_01", "spine_02", "spine_03", "clavicle_l", "clavicle_r", "neck_01"}
ARM = lambda side: {f"upperarm_{side}", f"lowerarm_{side}"}
HAND = lambda side: {f"hand_{side}"} | {f"{f}_{j}_{side}" for f in FINGERS + ("thumb",) for j in ("01", "02", "03")}
LEG = lambda side: {f"thigh_{side}", f"calf_{side}"}
FOOT = lambda side: {f"foot_{side}", f"ball_{side}"}
SIDES = (("l", 1), ("r", -1))
UNDERSHIRT = "#e4dccb"
SHORTS = "#3f4c63"
UNDERWEAR_LEG = {"male": 0.4, "female": 0.12}
SHIELD_CLEARANCE = 0.012
# How far the boot soles reach below the bare feet.
BOOT_FLOOR = -0.012
# Weapons and shields a size up from life, as heroes carry them: (thickness, length).
WEAPON_SIZE = (1.15, 1.3)
SHIELD_SIZE = 1.2
ARMHOLE_INSET = 0.05
ARMHOLE_SLANT = 0.45


class Wardrobe:
    def __init__(self, body, items, maps):
        self.body = body
        self.rig = body.rig
        self.items = {item["id"]: item for item in items}
        self.maps = maps

    def mat(self, item, role, roughness=0.7, metallic=0.0, normal=None):
        colour = self.items[item][role] if role in ("primary", "secondary") else role
        name = f"{item}.{role}" if role in ("primary", "secondary") else f"{item}.{role.lstrip('#')}"
        return material(name, colour, roughness, metallic, self.maps.get(normal) if normal else None)

    def finish(self, item, objects):
        result = join(objects, f"item_{item}") if len(objects) > 1 else objects[0]
        result.name = f"item_{item}"
        result.data.name = f"item_{item}"
        result.parent = self.rig
        smooth(result, 40)
        return result

    def skin_shell(self, *args, **kwargs):
        obj = shell(self.body.mesh, *args, **kwargs)
        obj.parent = self.rig
        return obj

    def torso_cuts(self, sleeve_bone, sleeve_t, neck_t, hem_z):
        b = self.body
        cuts = [(b.at("neck_01", neck_t), Vector((0, 0, 1))), (Vector((0, 0, hem_z)), Vector((0, 0, -1)))]
        for side, _ in SIDES:
            bone = f"{sleeve_bone}_{side}"
            cuts.append((b.at(bone, sleeve_t), b.axis(bone), ARM(side) | HAND(side)))
        return cuts

    def hip(self):
        return self.body.head("pelvis").z - 0.02

    def waist(self):
        return self.body.at("spine_01", 0.3).z

    def skirt(self, item, role, top, bottom, flare, offset, normal, roughness=0.8, metallic=0.0):
        b = self.body
        zs = [top + (bottom - top) * i / 6 for i in range(7)]
        extras = [flare * (i / 6) ** 1.6 for i in range(7)]
        centre = (b.head("thigh_l") + b.head("thigh_r")) / 2
        obj = tube(b, f"{item}.skirt", vertical_stations(centre.x, centre.y, zs, extras),
                   TORSO | LEG("l") | LEG("r"), offset, segments=56, band=0.02)
        solidify(obj, 0.004)
        paint(obj, self.mat(item, role, roughness, metallic, normal))
        blend(obj, self.rig, ["pelvis", "thigh_l", "thigh_r"])
        return obj

    def belt(self, item, z, role, width=0.045, offset=0.02):
        b = self.body
        centre = (b.head("thigh_l") + b.head("thigh_r")) / 2
        obj = tube(b, f"{item}.belt", vertical_stations(centre.x, centre.y, [z + width / 2, z - width / 2]),
                   TORSO | LEG("l") | LEG("r"), offset, segments=56, band=0.025)
        solidify(obj, 0.006)
        paint(obj, self.mat(item, role, 0.55, 0.0, "leather"))
        front = b.extent(TORSO, (0, -1, 0))
        buckle = primitive("cube", size=1)
        buckle.scale = (0.05, 0.012, width * 1.15)
        buckle.location = (0, -front - offset - 0.012, z)
        bevel(buckle, 0.004)
        paint(buckle, self.mat(item, "#c9a24a", 0.3, 1.0))
        objs = [obj, buckle]
        blend(obj, self.rig, ["pelvis", "spine_01"])
        bind(buckle, self.rig, "pelvis")
        return objs

    def linen_tunic(self, item):
        b = self.body
        hem = b.at("thigh_l", 0.45).z
        torso = self.skin_shell(f"{item}.torso", TORSO | ARM("l") | ARM("r"), 0.009,
                                cuts=self.torso_cuts("upperarm", 0.5, 0.05, self.hip() - 0.06), uv_scale=24)
        solidify(torso, 0.003)
        paint(torso, self.mat(item, "primary", 0.9, 0.0, "cloth"))
        skirt = self.skirt(item, "primary", self.hip() + 0.05, hem, 0.05, 0.014, "cloth", 0.9)
        parts = [torso, skirt, *self.belt(item, self.waist() - 0.03, "secondary")]
        for side, _ in SIDES:
            cuff = tube(b, f"{item}.cuff{side}", bone_stations(b, f"upperarm_{side}", [0.46, 0.52], Vector((0, -1, 0))),
                        ARM(side), 0.016, segments=24)
            solidify(cuff, 0.004)
            paint(cuff, self.mat(item, "secondary", 0.8, 0.0, "cloth"))
            blend(cuff, self.rig, [f"upperarm_{side}"])
            parts.append(cuff)
        return self.finish(item, parts)

    def chain_mail(self, item):
        b = self.body
        hem = b.at("thigh_l", 0.7).z
        torso = self.skin_shell(f"{item}.torso", TORSO | ARM("l") | ARM("r"), 0.012,
                                cuts=self.torso_cuts("lowerarm", 0.25, 0.45, self.hip() - 0.06), uv_scale=22)
        solidify(torso, 0.004)
        paint(torso, self.mat(item, "primary", 0.68, 0.9, "chain"))
        skirt = self.skirt(item, "primary", self.hip() + 0.05, hem, 0.06, 0.018, "chain", 0.68, 0.9)
        collar = tube(b, f"{item}.collar", bone_stations(b, "neck_01", [-0.1, 0.25, 0.5], Vector((1, 0, 0)), [0.03, 0.015, 0.012]),
                      TORSO | {"neck_01", "head"}, 0.012, segments=40)
        solidify(collar, 0.006)
        paint(collar, self.mat(item, "primary", 0.68, 0.9, "chain"))
        blend(collar, self.rig, ["neck_01", "spine_03"])
        parts = [torso, skirt, collar, *self.belt(item, self.waist() - 0.03, "secondary", 0.05, 0.03)]
        for side, _ in SIDES:
            hem_ring = tube(b, f"{item}.sleeve{side}", bone_stations(b, f"lowerarm_{side}", [0.2, 0.26], Vector((0, -1, 0))),
                            ARM(side), 0.02, segments=24)
            solidify(hem_ring, 0.004)
            paint(hem_ring, self.mat(item, "secondary", 0.6, 0.0, "leather"))
            blend(hem_ring, self.rig, [f"lowerarm_{side}"])
            parts.append(hem_ring)
        return self.finish(item, parts)

    def trousers(self, item, role, normal, roughness, offset=0.007):
        b = self.body
        bones = {"pelvis", "spine_01"} | LEG("l") | LEG("r")
        cuts = [(Vector((0, 0, self.waist())), Vector((0, 0, 1)))]
        for side, _ in SIDES:
            cuts.append((b.at(f"calf_{side}", 0.93), b.axis(f"calf_{side}")))
        legs = self.skin_shell(f"{item}.legs", bones, offset, cuts=cuts, uv_scale=24)
        solidify(legs, 0.003)
        paint(legs, self.mat(item, role, roughness, 0.0, normal))
        return legs

    def wool_trousers(self, item):
        b = self.body
        legs = self.trousers(item, "primary", "cloth", 0.95)
        band = tube(b, f"{item}.band", vertical_stations(0, b.head("pelvis").y, [self.waist() + 0.005, self.waist() - 0.03]),
                    TORSO | LEG("l") | LEG("r"), 0.014, segments=56, band=0.02)
        solidify(band, 0.004)
        paint(band, self.mat(item, "secondary", 0.8, 0.0, "cloth"))
        blend(band, self.rig, ["pelvis"])
        return self.finish(item, [legs, band])

    def iron_greaves(self, item):
        b = self.body
        parts = [self.trousers(item, "secondary", "cloth", 0.9, 0.008)]
        for side, sign in SIDES:
            thigh, calf = f"thigh_{side}", f"calf_{side}"
            front = Vector((0, -1, 0))
            cuisse = tube(b, f"{item}.cuisse{side}", bone_stations(b, thigh, [0.12, 0.35, 0.6, 0.86], front),
                          LEG(side), 0.02, segments=20, arc=(-1.9, 1.9))
            solidify(cuisse, 0.005)
            paint(cuisse, self.mat(item, "primary", 0.3, 1.0, "metal"))
            blend(cuisse, self.rig, [thigh])
            greave = tube(b, f"{item}.greave{side}", bone_stations(b, calf, [0.1, 0.3, 0.55, 0.82], front, [0.02, 0.016, 0.012, 0.014]),
                          LEG(side), 0.016, segments=28)
            solidify(greave, 0.005)
            paint(greave, self.mat(item, "primary", 0.3, 1.0, "metal"))
            blend(greave, self.rig, [calf])
            knee = primitive("uv_sphere", segments=24, ring_count=12, radius=0.06)
            knee.scale = (1.0, 0.55, 1.1)
            front = self.front_of(LEG(side), b.head(calf))
            knee.location = Vector((b.head(calf).x, front - 0.03, b.head(calf).z))
            paint(knee, self.mat(item, "primary", 0.25, 1.0, "metal"))
            bind(knee, self.rig, calf)
            parts += [cuisse, greave, knee, *self.rivets(item, [Vector((b.head(calf).x + sign * 0.04, front - 0.02, b.head(calf).z))])]
        return self.finish(item, parts)

    def front_of(self, bones, point, band=0.03):
        ys = [p.y for p, d in zip(self.body.points, self.body.dominant) if d in bones and abs(p.z - point.z) < band]
        return min(ys)

    def rivets(self, item, points, radius=0.006, bone=None):
        result = []
        for point in points:
            rivet = primitive("uv_sphere", segments=10, ring_count=6, radius=radius, location=point)
            paint(rivet, self.mat(item, "#e6e0d0", 0.3, 1.0))
            nearest = bone or self.nearest_bone(point)
            bind(rivet, self.rig, nearest)
            result.append(rivet)
        return result

    def nearest_bone(self, point):
        index = min(range(len(self.body.points)), key=lambda i: (self.body.points[i] - point).length_squared)
        return self.body.dominant[index]

    def foot_span(self, side):
        ys = [p.y for p, d in zip(self.body.points, self.body.dominant) if d in FOOT(side)]
        return max(ys), min(ys)

    def foot(self, name, side, offset, flat=BOOT_FLOOR):
        """A closed boot foot from heel to toe, slice by slice across the foot: each slice is
        the outline round the foot, so the toes vanish into one rounded cap."""
        b = self.body
        points = [p for p, d in zip(b.points, b.dominant) if d in FOOT(side)]
        heel, toe = self.foot_span(side)
        stations = []
        for i in range(10):
            y = heel + (toe - heel) * (0.03 + 0.94 * i / 9)
            near = [p for p in points if abs(p.y - y) < 0.012]
            if near:
                centre = sum(near, Vector()) / len(near)
                stations.append((Vector((centre.x, y, centre.z)), Vector((0, -1, 0)), Vector((1, 0, 0)), 0.0, 1.0))
        first, last = stations[0][0], stations[-1][0]
        shoe = tube(b, name, stations, FOOT(side), offset, segments=28, band=0.012,
                    base=first + Vector((0, offset + 0.012, 0)), cap=last - Vector((0, offset + 0.016, 0)))
        # standing flat on its sole
        for vertex in shoe.data.vertices:
            vertex.co.z = max(vertex.co.z, flat)
        blend(shoe, self.rig, [f"foot_{side}", f"ball_{side}"])
        return shoe

    def boots(self, item, role, normal, roughness, metallic, top_t, offset):
        b = self.body
        parts = []
        for side, _ in SIDES:
            calf = f"calf_{side}"
            # on down past the ankle into the foot, so no gap opens at the heel
            ts = [top_t + (1.1 - top_t) * i / 7 for i in range(8)]
            shaft = tube(b, f"{item}.shaft{side}", bone_stations(b, calf, ts, Vector((1, 0, 0))), LEG(side), offset, segments=28)
            solidify(shaft, 0.006)
            blend(shaft, self.rig, [calf])
            shoe = self.foot(f"{item}.foot{side}", side, offset)
            for piece in (shaft, shoe):
                paint(piece, self.mat(item, role, roughness, metallic, normal))
                parts.append(piece)
        return parts

    def leather_boots(self, item):
        b = self.body
        parts = self.boots(item, "primary", "leather", 0.6, 0.0, 0.42, 0.014)
        for side, _ in SIDES:
            calf = f"calf_{side}"
            cuff = tube(b, f"{item}.cuff{side}", bone_stations(b, calf, [0.34, 0.41, 0.47], Vector((1, 0, 0)), [0.03, 0.032, 0.04]),
                        LEG(side), 0.014, segments=28)
            solidify(cuff, 0.008)
            bevel(cuff, 0.002)
            paint(cuff, self.mat(item, "secondary", 0.6, 0.0, "leather"))
            blend(cuff, self.rig, [calf])
            sole = self.foot(f"{item}.sole{side}", side, 0.022, BOOT_FLOOR - 0.008)
            cut(sole, Vector((0, 0, BOOT_FLOOR + 0.018)), Vector((0, 0, 1)))
            solidify(sole, 0.01)
            paint(sole, self.mat(item, "#2a1c10", 0.8))
            parts += [cuff, sole]
        return self.finish(item, parts)

    def iron_sabatons(self, item):
        b = self.body
        parts = self.boots(item, "secondary", "leather", 0.6, 0.0, 0.5, 0.012)
        steel = self.mat(item, "primary", 0.3, 1.0, "metal")
        for side, _ in SIDES:
            calf = f"calf_{side}"
            heel, toe = self.foot_span(side)
            length = heel - toe
            # a steel shell over instep and toes, and three plates overlapping across it
            shell = self.foot(f"{item}.shell{side}", side, 0.02)
            cut(shell, Vector((0, 0, 0.025)), Vector((0, 0, -1)))
            solidify(shell, 0.006)
            pieces = [shell]
            for i in range(3):
                front = toe + length * (0.14 + 0.16 * i)
                plate = self.foot(f"{item}.plate{side}{i}", side, 0.028)
                cut(plate, Vector((0, front, 0)), Vector((0, -1, 0)))
                cut(plate, Vector((0, front + length * 0.13, 0)), Vector((0, 1, 0)))
                cut(plate, Vector((0, 0, 0.03)), Vector((0, 0, -1)))
                solidify(plate, 0.006)
                pieces.append(plate)
            ankle = tube(b, f"{item}.ankle{side}", bone_stations(b, calf, [0.72, 0.86, 0.98], Vector((1, 0, 0)), [0.014, 0.012, 0.02]),
                         LEG(side) | FOOT(side), 0.022, segments=28)
            solidify(ankle, 0.007)
            bevel(ankle, 0.002)
            blend(ankle, self.rig, [calf])
            pieces.append(ankle)
            for piece in pieces:
                paint(piece, steel)
            parts += pieces
        return self.finish(item, parts)

    def gloves(self, item, role, normal, roughness, metallic, cuff_role, cuff_flare, cuff_metallic):
        b = self.body
        parts = []
        for side, _ in SIDES:
            lower = f"lowerarm_{side}"
            hand = self.skin_shell(f"{item}.hand{side}", HAND(side) | {lower}, 0.006,
                                   cuts=[(b.at(lower, 0.8), -b.axis(lower))], uv_scale=30, detail=0.3)
            solidify(hand, 0.003)
            paint(hand, self.mat(item, role, roughness, metallic, normal))
            cuff = tube(b, f"{item}.cuff{side}", bone_stations(b, lower, [0.62, 0.72, 0.84, 0.92], Vector((0, 0, 1)),
                                                               [cuff_flare, cuff_flare * 0.6, 0.006, 0.004]),
                        ARM(side), 0.012, segments=28)
            solidify(cuff, 0.004)
            paint(cuff, self.mat(item, cuff_role, 0.4 if cuff_metallic else 0.65, cuff_metallic,
                                 "metal" if cuff_metallic else "leather"))
            blend(cuff, self.rig, [lower])
            parts += [hand, cuff]
        return parts

    def leather_gloves(self, item):
        return self.finish(item, self.gloves(item, "primary", "leather", 0.6, 0.0, "secondary", 0.018, 0.0))

    def steel_gauntlets(self, item):
        b = self.body
        parts = self.gloves(item, "secondary", "leather", 0.5, 0.0, "primary", 0.035, 1.0)
        for side, _ in SIDES:
            hand = f"hand_{side}"
            plate = tube(b, f"{item}.plate{side}", bone_stations(b, hand, [0.0, 1.0, 2.2, 3.4], Vector((0, 0, 1)),
                                                                  [0.012, 0.014, 0.012, 0.01]),
                         HAND(side), 0.01, segments=14, arc=(-1.3, 1.3), band=0.012)
            solidify(plate, 0.004)
            paint(plate, self.mat(item, "primary", 0.3, 1.0, "metal"))
            bind(plate, self.rig, hand)
            parts.append(plate)
        return self.finish(item, parts)

    def flare(self, side, stretch, pieces):
        """Grows shoulder pieces about the shoulder, more upwards and outwards than down:
        oversized like a hero's, while the arm still moves them as before."""
        joint = self.body.head(f"upperarm_{side}")
        pivot = Vector((joint.x * 0.85, joint.y, joint.z))
        for obj, bones in pieces:
            activate(obj)
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            for vertex in obj.data.vertices:
                d = vertex.co - pivot
                vertex.co = pivot + Vector((d.x * stretch[0], d.y * stretch[1], d.z * stretch[2]))
            blend(obj, self.rig, bones)
        return [obj for obj, _ in pieces]

    def leather_pads(self, item):
        b = self.body
        parts = []
        for side, sign in SIDES:
            upper = f"upperarm_{side}"
            out = Vector((sign, 0, 0.4))
            lames = []
            for i, (t0, t1) in enumerate(((0.0, 0.2), (0.12, 0.32), (0.24, 0.44))):
                lame = tube(b, f"{item}.lame{side}{i}", bone_stations(b, upper, [t0, (t0 + t1) / 2, t1], out,
                                                                       [0.03 - i * 0.004, 0.028 - i * 0.004, 0.024 - i * 0.004]),
                            ARM(side), 0.02 + 0.005 * (2 - i), segments=20, arc=(-1.5, 1.5), band=0.02)
                solidify(lame, 0.01)
                bevel(lame, 0.003)
                paint(lame, self.mat(item, "primary", 0.6, 0.0, "leather"))
                lames.append((lame, [upper, f"clavicle_{side}"] if i == 0 else [upper]))
            parts += self.flare(side, (1.12, 1.15, 1.2), lames)
            # the strap round the arm stays put, only the plates grow
            strap = tube(b, f"{item}.strap{side}", bone_stations(b, upper, [0.4, 0.47], out), ARM(side), 0.022, segments=24)
            solidify(strap, 0.006)
            paint(strap, self.mat(item, "secondary", 0.6, 0.0, "leather"))
            blend(strap, self.rig, [upper])
            parts.append(strap)
        return self.finish(item, parts)

    def steel_pauldrons(self, item):
        b = self.body
        parts = []
        for side, sign in SIDES:
            upper = f"upperarm_{side}"
            shoulder = [upper, f"clavicle_{side}"]
            joint = b.head(upper)
            tilt = (0, sign * math.radians(-28), 0)
            dome = primitive("uv_sphere", segments=32, ring_count=16, radius=1)
            mesh = bmesh.new()
            mesh.from_mesh(dome.data)
            bmesh.ops.delete(mesh, geom=[v for v in mesh.verts if v.co.z < -0.15], context="VERTS")
            mesh.to_mesh(dome.data)
            mesh.free()
            dome.scale = (0.11, 0.115, 0.085)
            dome.rotation_euler = tilt
            dome.location = joint + Vector((sign * 0.02, 0, 0.035))
            solidify(dome, 0.008)
            paint(dome, self.mat(item, "primary", 0.25, 1.0, "metal"))
            # a raised ridge from front to back over the crown of the plate
            # a ring standing in the plane through front, top and back; the turn about y
            # maps its local x onto -z, so the half kept is the upper one
            ridge = primitive("torus", major_segments=40, minor_segments=8, major_radius=1, minor_radius=0.05)
            mesh = bmesh.new()
            mesh.from_mesh(ridge.data)
            bmesh.ops.delete(mesh, geom=[v for v in mesh.verts if v.co.x > 0.15], context="VERTS")
            mesh.to_mesh(ridge.data)
            mesh.free()
            ridge.scale = (0.095, 0.125, 0.16)
            ridge.rotation_euler = (0, math.pi / 2 + tilt[1], 0)
            ridge.location = dome.location
            paint(ridge, self.mat(item, "primary", 0.22, 1.0, "metal"))
            out = Vector((sign, 0, 0.2))
            pieces = [(dome, shoulder), (ridge, shoulder)]
            for i, t in enumerate((0.16, 0.3, 0.44)):
                lame = tube(b, f"{item}.lame{side}{i}", bone_stations(b, upper, [t, t + 0.12], out, [0.034 - i * 0.004, 0.03 - i * 0.004]),
                            ARM(side), 0.018, segments=22, arc=(-1.7, 1.7))
                solidify(lame, 0.008)
                bevel(lame, 0.0025)
                paint(lame, self.mat(item, "primary", 0.25, 1.0, "metal"))
                pieces.append((lame, [upper]))
            trim = primitive("torus", major_segments=32, minor_segments=8, major_radius=1, minor_radius=0.06)
            trim.scale = (0.112, 0.117, 0.09)
            trim.rotation_euler = tilt
            trim.location = joint + Vector((sign * 0.02, 0, 0.023))
            paint(trim, self.mat(item, "secondary", 0.6, 0.0, "leather"))
            pieces.append((trim, shoulder))
            parts += self.flare(side, (1.12, 1.1, 1.18), pieces)
        return self.finish(item, parts)

    def wool_hood(self, item):
        b = self.body
        head = b.head("head")
        crown = b.extent({"head"}, (0, 0, 1))
        front = b.extent({"head"}, (0, -1, 0))
        face_z = head.z + (crown - head.z) * 0.35
        opening = (Vector((0, -front + 0.065, face_z)), Vector((0, -1, -0.35)).normalized())
        # slice by slice round head and neck: cloth that passes smoothly over the ears
        bottom = b.at("neck_01", 0.1).z
        zs = [bottom + (crown - bottom) * i / 13 for i in range(14)]
        centre = Vector((0, head.y + 0.01, 0))
        hood = tube(b, f"{item}.hood", vertical_stations(centre.x, centre.y, zs), {"head", "neck_01"}, 0.03,
                    segments=48, band=0.012, cap=Vector((0, centre.y + 0.01, crown + 0.03)))
        cut(hood, *opening)
        self.clear_head(hood)
        solidify(hood, 0.008)
        paint(hood, self.mat(item, "primary", 0.95, 0.0, "cloth"))
        blend(hood, self.rig, ["head", "neck_01"])
        cowl = tube(b, f"{item}.cowl", bone_stations(b, "neck_01", [0.05, -0.2, -0.45, -0.7], Vector((1, 0, 0)),
                                                     [0.018, 0.02, 0.024, 0.028], [1.0, 0.96, 0.9, 0.85]),
                    {"neck_01", "spine_03", "clavicle_l", "clavicle_r"}, 0.02, segments=48, band=0.02)
        solidify(cowl, 0.006)
        paint(cowl, self.mat(item, "primary", 0.95, 0.0, "cloth"))
        blend(cowl, self.rig, ["neck_01", "spine_03"])
        trim = tube(b, f"{item}.trim", bone_stations(b, "neck_01", [-0.55, -0.65], Vector((1, 0, 0)), [0.045, 0.045], [0.86, 0.85]),
                    {"neck_01", "spine_03", "clavicle_l", "clavicle_r"}, 0.02, segments=48, band=0.02)
        solidify(trim, 0.006)
        paint(trim, self.mat(item, "secondary", 0.9, 0.0, "cloth"))
        blend(trim, self.rig, ["spine_03"])
        return self.finish(item, [hood, cowl, trim])

    def clear_head(self, obj, clearance=0.024):
        """Smoothing sinks the hood's crown into the skull and the hair pokes through: every
        vertex over the skull goes back out until it clears head and hair, per direction."""
        b = self.body
        head = b.head("head")
        centre = head + Vector((0, 0.01, 0.055))
        rows, cols = 18, 36

        def cell(d):
            col = int((math.atan2(d.x, d.y) / math.pi + 1) / 2 * cols) % cols
            row = min(rows - 1, int((math.asin(max(-1.0, min(1.0, d.z))) / math.pi + 0.5) * rows))
            return row, col

        reach = [[0.0] * cols for _ in range(rows)]
        for p in b.points + b.hair:
            d = p - centre
            r = d.length
            if p.z < head.z - 0.07 or not 0 < r < 0.2:
                continue
            row, col = cell(d / r)
            reach[row][col] = max(reach[row][col], r)
        # close the gaps between sampled directions
        wide = [[max(reach[e][(c + dc) % cols] for e in range(max(0, row - 1), min(rows, row + 2)) for dc in (-1, 0, 1))
                 for c in range(cols)] for row in range(rows)]
        for vertex in obj.data.vertices:
            d = vertex.co - centre
            r = d.length
            row, col = cell(d / r)
            clear = wide[row][col] + clearance
            if not wide[row][col] or r >= clear:
                continue
            # only the cap over the skull moves; under the chin and at the collar the cowl keeps its fit
            weight = min(1.0, max(0.0, (d.z / r + 0.3) / 0.2)) * min(1.0, max(0.0, (vertex.co.z - (head.z - 0.1)) / 0.08))
            vertex.co = centre + d * ((r + (clear - r) * weight) / r)

    def iron_helm(self, item):
        b = self.body
        head = b.head("head")
        crown = b.extent({"head"}, (0, 0, 1))
        brow = head.z + (crown - head.z) * 0.44
        zs = [brow + (crown - brow) * i / 8 for i in range(8)]
        centre = Vector((0, head.y + 0.01, 0))
        dome = tube(b, f"{item}.dome", vertical_stations(centre.x, centre.y, zs, [0.0, 0.0, 0.0, 0.002, 0.005, 0.008, 0.01, 0.012]),
                    {"head"}, 0.03, segments=40, band=0.012, cap=Vector((0, centre.y + 0.005, crown + 0.075)))
        # the hair stays on under the helm, so the helm goes over it
        self.clear_head(dome)
        solidify(dome, 0.006)
        paint(dome, self.mat(item, "primary", 0.28, 1.0, "metal"))
        band = tube(b, f"{item}.band", vertical_stations(centre.x, centre.y, [brow + 0.03, brow - 0.006]), {"head"}, 0.036,
                    segments=40, band=0.012)
        self.clear_head(band, 0.03)
        ring = [v.co.copy() for v in band.data.vertices]
        solidify(band, 0.006)
        paint(band, self.mat(item, "secondary", 0.35, 1.0, "metal"))

        def outside(angle, z, gap):
            """The point on the outer face of the band in the direction `angle` (0 is the front)."""
            d = Vector((math.sin(angle), -math.cos(angle), 0))
            reach = max((p - centre).to_2d().dot(d.to_2d()) for p in ring)
            return Vector((centre.x, centre.y, z)) + d * (reach + 0.003 + gap)

        nasal = primitive("cube", size=1)
        nasal.scale = (0.022, 0.008, 0.085)
        nasal.location = outside(0.0, brow - 0.035, 0.004)
        bevel(nasal, 0.003)
        paint(nasal, self.mat(item, "primary", 0.28, 1.0, "metal"))
        parts = [dome, band, nasal]
        for obj in parts:
            bind(obj, self.rig, "head")
        parts += self.rivets(item, [outside(i * math.pi / 5 - math.pi * 0.8, brow + 0.012, 0.0) for i in range(9)], 0.005, "head")
        return self.finish(item, parts)

    def fist(self, side, radius):
        rig = self.rig
        knuckles = [bone_head(rig, f"{finger}_01_{side}") for finger in FINGERS]
        tips = [bone_tail(rig, f"{finger}_01_{side}") for finger in FINGERS]
        root = sum(knuckles, Vector()) / len(knuckles)
        palm = rig.data.bones[f"middle_01_{side}"].matrix_local.to_3x3().col[2].normalized()
        forward = sum(tips, Vector()) / len(tips) - root
        forward = (forward - palm * forward.dot(palm)).normalized()
        across = forward.cross(palm)
        if across.dot(knuckles[0] - knuckles[-1]) < 0:
            across = -across
        axis = (across + forward * math.tan(math.radians(GRIP_TILT))).normalized()
        thin = (palm - axis * palm.dot(axis)).normalized()
        frame = Matrix((thin.cross(axis), thin, axis)).transposed().to_4x4()
        frame.translation = root + palm * (PALM_DEPTH + radius) - forward * (FINGER_DEPTH + radius)
        return frame

    def short_sword(self, item):
        steel = self.mat(item, "primary", 0.22, 1.0)
        grip = self.mat(item, "secondary", 0.6, 0.0, "leather")
        gold = self.mat(item, "#c9a24a", 0.3, 1.0)
        blade = primitive("cube", size=1)
        blade.scale = (0.05, 0.009, 0.62)
        blade.location = (0, 0, 0.42)
        taper_top(blade, 0.15)
        bevel(blade, 0.003)
        paint(blade, steel)
        fuller = primitive("cube", size=1)
        fuller.scale = (0.012, 0.0105, 0.42)
        fuller.location = (0, 0, 0.38)
        paint(fuller, self.mat(item, "#7c858d", 0.3, 1.0))
        guard = primitive("cube", size=1)
        guard.scale = (0.2, 0.026, 0.024)
        guard.location = (0, 0, 0.1)
        bevel(guard, 0.008)
        paint(guard, gold)
        handle = primitive("cylinder", vertices=16, radius=0.017, depth=0.15, location=(0, 0, 0.02))
        paint(handle, grip)
        pommel = primitive("uv_sphere", segments=16, ring_count=10, radius=0.03, location=(0, 0, -0.065))
        paint(pommel, gold)
        return self.weapon(item, [blade, fuller, guard, handle, pommel], "r", grip=0.02, radius=0.017)

    def flanged_mace(self, item):
        steel = self.mat(item, "primary", 0.3, 1.0, "metal")
        wood = self.mat(item, "secondary", 0.6, 0.0, "wood")
        shaft = primitive("cylinder", vertices=16, radius=0.018, depth=0.62, location=(0, 0, 0.18))
        paint(shaft, wood)
        head = primitive("cylinder", vertices=16, radius=0.032, depth=0.16, location=(0, 0, 0.5))
        paint(head, steel)
        parts = [shaft, head]
        for i in range(7):
            flange = primitive("cube", size=1)
            flange.scale = (0.075, 0.01, 0.15)
            taper_top(flange, 0.55, axis="x")
            flange.location = (0.035, 0, 0.5)
            flange.rotation_euler = (0, 0, 2 * math.pi * i / 7)
            bevel(flange, 0.003)
            paint(flange, steel)
            flange.location = (math.cos(2 * math.pi * i / 7) * 0.035, math.sin(2 * math.pi * i / 7) * 0.035, 0.5)
            parts.append(flange)
        cap = primitive("uv_sphere", segments=16, ring_count=8, radius=0.03, location=(0, 0, 0.6))
        paint(cap, steel)
        wrap = primitive("cylinder", vertices=16, radius=0.021, depth=0.16, location=(0, 0, 0.0))
        paint(wrap, self.mat(item, "#3a2614", 0.7, 0.0, "leather"))
        knob = primitive("uv_sphere", segments=12, ring_count=8, radius=0.026, location=(0, 0, -0.1))
        paint(knob, steel)
        return self.weapon(item, parts + [cap, wrap, knob], "r", grip=0.0, radius=0.021)

    def parrying_dagger(self, item):
        steel = self.mat(item, "primary", 0.22, 1.0)
        gold = self.mat(item, "secondary", 0.3, 1.0)
        blade = primitive("cube", size=1)
        blade.scale = (0.036, 0.008, 0.3)
        blade.location = (0, 0, 0.26)
        taper_top(blade, 0.1)
        bevel(blade, 0.002)
        paint(blade, steel)
        guard = primitive("cylinder", vertices=12, radius=0.008, depth=0.2, location=(0, 0, 0.1), rotation=(0, math.pi / 2, 0))
        paint(guard, gold)
        ring = primitive("torus", major_segments=20, minor_segments=8, major_radius=0.03, minor_radius=0.005,
                         location=(0, -0.01, 0.12), rotation=(math.pi / 2, 0, 0))
        paint(ring, gold)
        handle = primitive("cylinder", vertices=14, radius=0.015, depth=0.12, location=(0, 0, 0.03))
        paint(handle, self.mat(item, "#3a2614", 0.7, 0.0, "leather"))
        pommel = primitive("uv_sphere", segments=14, ring_count=8, radius=0.022, location=(0, 0, -0.04))
        paint(pommel, gold)
        return self.weapon(item, [blade, guard, ring, handle, pommel], "l", grip=0.03, radius=0.015)

    def wooden_shield(self, item):
        b = self.body
        wood = self.mat(item, "primary", 0.75, 0.0, "wood")
        iron = self.mat(item, "secondary", 0.35, 1.0, "metal")
        board = primitive("cylinder", vertices=48, radius=0.3, depth=0.022)
        paint(board, wood)
        rim = primitive("torus", major_segments=48, minor_segments=8, major_radius=0.3, minor_radius=0.014)
        paint(rim, iron)
        boss = primitive("uv_sphere", segments=24, ring_count=12, radius=0.075)
        mesh = bmesh.new()
        mesh.from_mesh(boss.data)
        bmesh.ops.delete(mesh, geom=[v for v in mesh.verts if v.co.z < -0.005], context="VERTS")
        mesh.to_mesh(boss.data)
        mesh.free()
        boss.scale = (1, 1, 0.6)
        boss.location = (0, 0, 0.011)
        paint(boss, iron)
        parts = [board, rim, boss]
        for i in range(10):
            a = 2 * math.pi * i / 10
            stud = primitive("uv_sphere", segments=10, ring_count=6, radius=0.009,
                             location=(math.cos(a) * 0.265, math.sin(a) * 0.265, 0.012))
            paint(stud, iron)
            parts.append(stud)
        for x in (-0.12, 0.12):
            strap = primitive("cube", size=1, location=(x, 0, 0.0))
            strap.scale = (0.028, 0.56, 0.026)
            paint(strap, iron)
            parts.append(strap)
        shield = join(parts, f"item_{item}")
        out = Vector((1, 0.25, 0)).normalized()
        arm = b.axis("lowerarm_l")
        z = out
        y = (arm - z * arm.dot(z)).normalized()
        x = y.cross(z)
        frame = Matrix((x, y, z)).transposed().to_4x4()
        socket = self.fist("l", 0.016)
        reach = max((socket.col[2].xyz * end).dot(out) for end in (-0.058, 0.058))
        frame.translation = socket.translation + out * (reach + 0.016 + SHIELD_CLEARANCE + 0.011)
        place(shield, frame @ Matrix.Diagonal((SHIELD_SIZE, SHIELD_SIZE, 1.0, 1.0)))
        bar = primitive("cylinder", vertices=16, radius=0.016, depth=0.13)
        paint(bar, self.mat(item, "#3a2614", 0.7, 0.0, "leather"))
        place(bar, socket)
        parts = [shield, bar]
        inner = frame.translation - out * 0.011
        turn = out.to_track_quat("Z", "Y").to_matrix().to_4x4()
        for end in (-0.058, 0.058):
            start = socket.translation + socket.col[2].xyz * end
            gap = (inner - start).dot(out)
            if gap <= 0:
                raise ValueError(f"{item}: grip lies outside the board")
            post = primitive("cylinder", vertices=10, radius=0.008, depth=gap)
            paint(post, iron)
            place(post, Matrix.Translation(start + out * (gap / 2)) @ turn)
            parts.append(post)
        shield = join(parts, f"item_{item}")
        bind(shield, self.rig, "hand_l")
        return self.finish(item, [shield])

    def weapon(self, item, parts, side, grip, radius):
        obj = join(parts, f"item_{item}")
        wide, long = WEAPON_SIZE
        size = Matrix.Diagonal((wide, wide, long, 1.0))
        place(obj, self.fist(side, radius * wide) @ Matrix.Translation((0, 0, -grip * long)) @ size)
        bind(obj, self.rig, f"hand_{side}")
        return self.finish(item, [obj])

    def undershirt(self):
        b = self.body
        cuts = self.torso_cuts("upperarm", 0.05, -0.25, self.hip() + 0.03)
        for side, sign in SIDES:
            shoulder = b.head(f"upperarm_{side}")
            cuts.append((shoulder + Vector((-sign * ARMHOLE_INSET, 0, 0.05)), Vector((sign, 0, ARMHOLE_SLANT))))
        shirt = self.skin_shell("undershirt", TORSO | ARM("l") | ARM("r"), 0.004, cuts=cuts, uv_scale=28)
        solidify(shirt, 0.002)
        paint(shirt, material("undershirt.cloth", UNDERSHIRT, 0.95, 0.0, self.maps["cloth"]))
        return shirt

    def shorts(self, leg_t):
        b = self.body
        cuts = [(Vector((0, 0, self.waist() + 0.01)), Vector((0, 0, 1)))]
        for side, _ in SIDES:
            cuts.append((b.at(f"thigh_{side}", leg_t), b.axis(f"thigh_{side}")))
        shorts = self.skin_shell("shorts", {"pelvis", "spine_01"} | LEG("l") | LEG("r"), 0.006, cuts=cuts, uv_scale=28)
        solidify(shorts, 0.002)
        paint(shorts, material("shorts.cloth", SHORTS, 0.9, 0.0, self.maps["cloth"]))
        return shorts

    def underwear(self, body):
        for obj in (self.undershirt(), self.shorts(UNDERWEAR_LEG[body])):
            obj.data.name = obj.name
            smooth(obj, 40)

    BUILDERS = {
        "hood": "wool_hood", "helm": "iron_helm", "pads": "leather_pads", "pauldrons": "steel_pauldrons",
        "tunic": "linen_tunic", "mail": "chain_mail", "leather": "leather_gloves", "gauntlets": "steel_gauntlets",
        "trousers": "wool_trousers", "greaves": "iron_greaves", "boots": "leather_boots", "sabatons": "iron_sabatons",
        "sword": "short_sword", "mace": "flanged_mace", "shield": "wooden_shield", "dagger": "parrying_dagger",
    }

    def build(self, item):
        return getattr(self, self.BUILDERS[item["kind"]])(item["id"])


def bevel(obj, width):
    modifier = obj.modifiers.new("bevel", "BEVEL")
    modifier.width = width
    modifier.segments = 2
    apply_modifiers(obj, keep_armature=False)


def taper_top(obj, ratio, axis="z"):
    activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mesh = obj.data
    index = "xyz".index(axis)
    top = max(v.co[index] for v in mesh.vertices)
    for vertex in mesh.vertices:
        if vertex.co[index] > top - 1e-6:
            for k in range(3):
                if k != index:
                    vertex.co[k] *= ratio


def surface(mat, cutout):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bsdf = next(node for node in nodes if node.type == "BSDF_PRINCIPLED")
    alpha = bsdf.inputs["Alpha"]
    source = alpha.links[0].from_socket if alpha.links else None
    for link in list(alpha.links):
        links.remove(link)
    mat.use_backface_culling = not cutout
    if cutout and source is not None:
        step = nodes.new("ShaderNodeMath")
        step.operation = "ROUND"
        links.new(source, step.inputs[0])
        links.new(step.outputs[0], alpha)


def tidy(rig, parts):
    for name, obj in parts.items():
        obj.name = name
        obj.data.name = name
        for mat in obj.data.materials:
            surface(mat, cutout=name in ("hair", "eyebrows", "eyelashes"))
    for image in bpy.data.images:
        if image.size[0] > 1024:
            image.scale(1024, 1024 * image.size[1] // image.size[0])
    for obj in bpy.data.objects:
        if obj.type == "MESH" and obj.parent is None:
            obj.parent = rig
    rig.name = "rig"


def export(path):
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_animations=True, export_skins=True,
                              export_morph=False, export_image_format="WEBP", export_image_quality=82,
                              export_def_bones=True, export_force_sampling=True, export_frame_range=True,
                              export_extras=False, export_apply=False, export_yup=True)


def icons(items, folder, size=128):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 32
    scene.cycles.device = "CPU"
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("icons")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.35, 0.33, 0.3, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    scene.world = world
    for name, place_at, energy in (("key", (2.0, -3.0, 2.6), 400), ("fill", (-2.5, -2.0, 1.4), 120), ("rim", (0.5, 3.0, 2.5), 300)):
        light = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        light.data.energy = energy
        light.data.size = 3
        light.location = place_at
        light.rotation_euler = (-Vector(place_at)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(light)
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    scene.collection.objects.link(camera)
    scene.camera = camera
    meshes = [obj for obj in bpy.data.objects if obj.type == "MESH"]
    depsgraph = bpy.context.evaluated_depsgraph_get()
    for item in items:
        target = bpy.data.objects[f"item_{item['id']}"]
        for obj in meshes:
            obj.hide_render = obj is not target
        evaluated = target.evaluated_get(depsgraph)
        points = [evaluated.matrix_world @ v.co for v in evaluated.to_mesh().vertices]
        evaluated.to_mesh_clear()
        if item["kind"] in ("leather", "gauntlets", "boots", "sabatons", "pads", "pauldrons"):
            side = 1 if item["kind"] in ("pads", "pauldrons") else -1
            points = [p for p in points if p.x * side > 0] or points
        low = Vector([min(p[k] for p in points) for k in range(3)])
        high = Vector([max(p[k] for p in points) for k in range(3)])
        centre = (low + high) / 2
        turn = math.radians(-28)
        direction = Vector((math.sin(turn), -math.cos(turn), 0.18)).normalized()
        camera.location = centre + direction * 4
        camera.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        camera.data.ortho_scale = max((high - low).length * (1.0 if item["slot"] in ("mainHand", "offHand") else 0.82), 0.12)
        scene.render.filepath = f"{folder}/{item['id']}.png"
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    options = arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    rig, parts = human(options["body"])
    plain(parts["body"])
    painted_skin(parts["body"], parts)
    body = Body(rig, parts["body"], parts.get("hair"))
    items = json.load(open(options["items"]))
    wardrobe = Wardrobe(body, items, textures())
    wardrobe.underwear(options["body"])
    only = options["only"].split(",") if options.get("only") else None
    for item in items:
        if only is None or item["id"] in only:
            wardrobe.build(item)
    tidy(rig, parts)
    idle(rig)
    if "blend" in options:
        bpy.ops.wm.save_as_mainfile(filepath=options["blend"])
    if "glb" in options:
        export(options["glb"])
    if "icons" in options:
        icons(items, options["icons"])
