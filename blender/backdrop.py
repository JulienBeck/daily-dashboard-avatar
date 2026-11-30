import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

WIDTH = 38.0
BOTTOM = -16.0
GAP = 1.0
UNIT = 100

LAYERS = {
    "banks": {"distance": 92, "stack": 0},
    "front-waves": {"distance": 98, "stack": 1},
    "back-waves": {"distance": 104, "stack": 2},
    "bridge": {"distance": 110, "stack": 3},
    "city": {"distance": 170, "stack": 4},
    "castle": {"distance": 240, "stack": 6},
    "hills": {"distance": 330, "stack": 7},
    "clouds": {"distance": 380, "stack": 8},
}

materials = {}


def arguments():
    raw = sys.argv[sys.argv.index("--") + 1:]
    return dict(zip(raw[::2], raw[1::2]))


def linear(channel):
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def colour(hex_value):
    hex_value = hex_value.lstrip("#")
    return tuple(linear(int(hex_value[i:i + 2], 16) / 255) for i in (0, 2, 4)) + (1.0,)


def paper(hex_value, glow=0.0):
    key = (hex_value, glow)
    if key in materials:
        return materials[key]
    mat = bpy.data.materials.new(f"paper {hex_value}")
    mat.use_nodes = True
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    shader = nodes["Principled BSDF"]
    shader.inputs["Roughness"].default_value = 0.92
    coords = nodes.new("ShaderNodeTexCoord")
    blotch = nodes.new("ShaderNodeTexNoise")
    blotch.inputs["Scale"].default_value = 0.35
    blotch.inputs["Detail"].default_value = 4
    fibre = nodes.new("ShaderNodeTexNoise")
    fibre.inputs["Scale"].default_value = 9
    fibre.inputs["Detail"].default_value = 12
    fibre.inputs["Roughness"].default_value = 0.7
    links.new(coords.outputs["Object"], blotch.inputs["Vector"])
    links.new(coords.outputs["Object"], fibre.inputs["Vector"])
    mix = nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 0.22
    mix.inputs["A"].default_value = colour(hex_value)
    links.new(blotch.outputs["Fac"], mix.inputs["B"])
    links.new(mix.outputs["Result"], shader.inputs["Base Color"])
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.35
    bump.inputs["Distance"].default_value = 0.02
    links.new(fibre.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    if glow:
        shader.inputs["Emission Color"].default_value = colour(hex_value)
        shader.inputs["Emission Strength"].default_value = glow
    materials[key] = mat
    return mat


def cut(layer, outline, mat, lift=0.0, thickness=0.08):
    curve = bpy.data.curves.new(f"{layer} piece", "CURVE")
    curve.dimensions = "2D"
    curve.fill_mode = "BOTH"
    curve.extrude = thickness / 2
    curve.bevel_depth = 0.012
    curve.bevel_resolution = 1
    spline = curve.splines.new("POLY")
    spline.points.add(len(outline) - 1)
    for point, (u, v) in zip(spline.points, outline):
        point.co = (u, v, 0, 1)
    spline.use_cyclic_u = True
    obj = bpy.data.objects.new(f"{layer} piece", curve)
    obj.rotation_euler = (math.pi / 2, 0, 0)
    obj.location = (0, LAYERS[layer]["stack"] * GAP - lift, 0)
    obj.data.materials.append(mat)
    obj["layer"] = layer
    bpy.context.scene.collection.objects.link(obj)
    return obj


def rect(u0, v0, u1, v1):
    return [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]


def arc(cu, cv, radius, start, end, steps=24):
    return [(cu + radius * math.cos(start + (end - start) * i / steps), cv + radius * math.sin(start + (end - start) * i / steps))
            for i in range(steps + 1)]


def triangle(u, base, half, rise):
    return [(u - half, base), (u + half, base), (u, base + rise)]


def ridge(heights, u0=-WIDTH, u1=WIDTH, steps=160):
    top = [(u0 + (u1 - u0) * i / steps, heights(u0 + (u1 - u0) * i / steps)) for i in range(steps + 1)]
    return [(u0, BOTTOM)] + top + [(u1, BOTTOM)]


WALLS = ["#ead6ae", "#dcbc8c", "#c99470", "#f1e3c4", "#bfa47e", "#d8a77f"]
ROOFS = ["#a8493a", "#8c4034", "#6f5c68", "#b4643f", "#7f4b3b"]
HAZE = "#f6cf9f"


def hazy(hex_value, amount):
    a = [int(hex_value.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(HAZE.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def house(layer, rng, u, base, width, height, haze, lift, scale):
    wall = hazy(rng.choice(WALLS), haze)
    roof = hazy(rng.choice(ROOFS), haze)
    timber = hazy("#5a3a2c", haze)
    window = hazy("#4a3838", haze)
    top = base + height
    cut(layer, rect(u - width / 2, BOTTOM, u + width / 2, top), paper(wall), lift)
    overhang = width * 0.12
    rise = width * (0.5 + rng.random() * 0.4)
    half = width / 2 + overhang
    cut(layer, triangle(u, top - 0.05, half, rise), paper(roof), lift + 0.05)
    for f in (0.33, 0.66):
        span = half * (1 - f) - 0.1 * scale
        level = top + rise * f
        cut(layer, rect(u - span, level - 0.04 * scale, u + span, level + 0.04 * scale), paper(hazy("#5e2e26", haze)), lift + 0.09, 0.03)
    if rng.random() < 0.5:
        cu = u + width * (0.15 + rng.random() * 0.15)
        cut(layer, rect(cu - 0.2 * scale, top + rise * 0.3, cu + 0.2 * scale, top + rise * 0.8), paper(roof), lift + 0.02)
    framed = rng.random() < 0.55
    floor = 1.8 * scale
    level = base + 0.5 * scale
    beam = 0.06 * scale
    while level + floor * 0.7 < top:
        columns = max(1, int(width / (1.3 * scale)))
        if framed:
            cut(layer, rect(u - width / 2, level - beam, u + width / 2, level + beam), paper(timber), lift + 0.07, 0.03)
            for c in range(columns + 1):
                pu = u - width / 2 + c * width / columns
                cut(layer, rect(pu - beam, level, pu + beam, min(top, level + floor)), paper(timber), lift + 0.07, 0.03)
            if columns > 1:
                pu = u - width / 2 + width / columns
                cut(layer, [(pu - beam, level), (pu + beam, level), (pu - width / columns + beam, level + floor), (pu - width / columns - beam, level + floor)],
                    paper(timber), lift + 0.07, 0.03)
        for c in range(columns):
            cu = u - width / 2 + (c + 0.5) * width / columns
            lit = rng.random() < 0.15
            cut(layer, rect(cu - 0.26 * scale, level + 0.45 * scale, cu + 0.26 * scale, level + 1.25 * scale),
                paper("#ffd27a" if lit else window, 1.2 if lit else 0.0), lift + 0.08, 0.03)
        level += floor
    if framed:
        cut(layer, rect(u - width / 2, top - beam * 2, u + width / 2, top), paper(timber), lift + 0.07, 0.03)


def row(layer, rng, u0, u1, base, heights, haze, lift, scale, skip=()):
    u = u0
    while u < u1:
        width = (2.4 + rng.random() * 2.4) * scale
        centre = u + width / 2
        if not any(a < centre < b for a, b in skip):
            house(layer, rng, centre, base, width, heights[0] + rng.random() * (heights[1] - heights[0]), haze, lift, scale)
        u += width + rng.random() * 0.25 * scale


def cloud(layer, u, v, width, mat, rng, lift=0.0):
    bumps = [(u - width / 2 + width * (i + 0.5) / 5 + (rng.random() - 0.5) * 0.6, width * (0.12 + rng.random() * 0.1)) for i in range(5)]

    def top(x):
        return max([v] + [v + math.sqrt(max(0.0, r * r - (x - c) ** 2)) for c, r in bumps])

    steps = 60
    outline = [(u - width / 2 + width * i / steps, top(u - width / 2 + width * i / steps)) for i in range(steps + 1)]
    cut(layer, [(u + width / 2, v - 0.4), (u - width / 2, v - 0.4)] + outline, mat, lift)


def clouds():
    rng = random.Random(3)
    for u, v, width, hex_value in [(-24, 12.5, 11, "#fbe6c8"), (-9, 15.5, 9, "#f6d6b0"), (20, 14.0, 12, "#fbe6c8"),
                                   (33, 10.5, 8, "#f3cda6"), (-34, 16.5, 7, "#f3cda6"), (6, 18.5, 8, "#fbe6c8")]:
        cloud("clouds", u, v, width, paper(hex_value), rng)
        cloud("clouds", u + width * 0.2, v - 0.6, width * 0.6, paper("#f0c49a"), rng, 0.06)


def hills():
    rng = random.Random(5)
    back = lambda u: 3.2 + 2.2 * math.sin(u * 0.11 + 1.3) + 1.2 * math.sin(u * 0.27)
    front = lambda u: 0.6 + 1.6 * math.sin(u * 0.15 + 0.4) + 0.8 * math.sin(u * 0.41 + 2)
    cut("hills", ridge(back), paper("#e9c39a"), 0.0)
    cut("hills", ridge(front), paper("#deae86"), 0.1)
    for _ in range(40):
        u = -WIDTH + rng.random() * WIDTH * 2
        v = front(u)
        size = 0.35 + rng.random() * 0.35
        cut("hills", rect(u - 0.06, v - 0.2, u + 0.06, v + size), paper("#b98666"), 0.13, 0.03)
        cut("hills", arc(u, v + size + size * 0.6, size * 0.75, 0, math.pi * 2, 16), paper("#c99a6e"), 0.15, 0.04)
    mill = -21.0
    base = front(mill)
    cut("hills", [(mill - 0.6, base - 0.2), (mill + 0.6, base - 0.2), (mill + 0.4, base + 2.4), (mill - 0.4, base + 2.4)], paper("#d8a47c"), 0.14)
    cut("hills", triangle(mill, base + 2.35, 0.55, 0.6), paper("#b8805f"), 0.16)
    for angle in (0.3, 0.3 + math.pi / 2, 0.3 + math.pi, 0.3 + 3 * math.pi / 2):
        cu, cv = mill, base + 2.2
        du, dv = math.cos(angle), math.sin(angle)
        nu, nv = -dv * 0.18, du * 0.18
        cut("hills", [(cu + nu, cv + nv), (cu + du * 2 + nu, cv + dv * 2 + nv), (cu + du * 2 - nu, cv + dv * 2 - nv), (cu - nu, cv - nv)],
            paper("#c48f6a"), 0.18, 0.03)


def castle():
    stone, dark, roof, glow = "#d59e78", "#c58c6a", "#a5634e", "#ffe3a0"
    hill = lambda u: -5.5 + 7.2 * math.exp(-((u - 5.0) / 7.5) ** 2) + 1.4 * math.exp(-((u + 20) / 9) ** 2)
    cut("castle", ridge(hill), paper("#cf9a76"), 0.0)
    towers = [(1.2, 1.6, 9.0, True), (4.6, 2.6, 12.5, False), (8.2, 1.6, 10.0, True), (10.6, 1.2, 6.5, True)]
    wall_top = 5.6
    outline = [(0.4, BOTTOM), (11.4, BOTTOM), (11.4, wall_top)]
    u = 11.4
    while u > 0.6:
        outline += [(u, wall_top), (u, wall_top + 0.45), (u - 0.35, wall_top + 0.45), (u - 0.35, wall_top)]
        u -= 0.7
    outline.append((0.4, wall_top))
    cut("castle", outline, paper(dark), 0.08)
    for u, width, height, spire in towers:
        top = 0.4 + height
        cut("castle", rect(u - width / 2, BOTTOM, u + width / 2, top), paper(stone), 0.14)
        if spire:
            cut("castle", triangle(u, top - 0.05, width * 0.7, width * 1.6), paper(roof), 0.18)
            cut("castle", [(u, top + width * 1.55), (u, top + width * 1.55 + 0.9), (u + 0.7, top + width * 1.55 + 0.7)], paper("#c4504a"), 0.2, 0.02)
        else:
            outline = [(u - width / 2, top - 0.1), (u + width / 2, top - 0.1)]
            x = u + width / 2
            while x > u - width / 2 + 0.1:
                outline += [(x, top + 0.5), (x - 0.3, top + 0.5), (x - 0.3, top), (x - 0.55, top)]
                x -= 0.55
            cut("castle", outline + [(u - width / 2, top + 0.5)], paper(stone), 0.18)
        for level in range(1, int(height // 2.2) + 1):
            cut("castle", arc(u, 0.4 + level * 2.2 - 0.6, 0.18, 0, math.pi, 8) + [(u + 0.18, 0.4 + level * 2.2 - 1.2), (u - 0.18, 0.4 + level * 2.2 - 1.2)],
                paper(glow, 1.2 if level % 2 else 0.0), 0.2, 0.02)


def city():
    rng = random.Random(11)
    row("city", rng, -WIDTH, WIDTH, -2.6, (2.2, 4.4), 0.35, 0.0, 0.55, ((-10.5, -3.5),))
    cathedral(-7.0)
    row("city", rng, -WIDTH, WIDTH, -4.2, (1.8, 3.4), 0.2, 0.3, 0.7, ((-9.5, -4.5),))
    cut("city", rect(-WIDTH, BOTTOM, WIDTH, -6.0), paper("#7d5b55"), 0.4)
    cut("city", rect(-WIDTH, BOTTOM, WIDTH, -7.4), paper("#5b8fc0"), 0.45)
    for v in (-8.6, -10.2, -12.0):
        for u in range(-38, 38, 5):
            start = u + rng.random() * 2
            cut("city", rect(start, v, start + 1.6 + rng.random(), v + 0.08), paper("#a9c3cf"), 0.48, 0.02)


def cathedral(u):
    stone, roof, glow = "#b48064", "#8a4c3d", "#ffd38a"
    cut("city", rect(u - 3.2, BOTTOM, u + 3.2, 4.0), paper(stone), 0.1)
    cut("city", triangle(u, 3.95, 3.6, 2.6), paper(roof), 0.14)
    cut("city", arc(u, 2.0, 1.0, 0, math.pi * 2, 24), paper(glow, 1.2), 0.16, 0.03)
    for i in range(4):
        angle = i * math.pi / 4
        du, dv = math.cos(angle), math.sin(angle)
        nu, nv = -dv * 0.05, du * 0.05
        cut("city", [(u - du + nu, 2.0 - dv + nv), (u + du + nu, 2.0 + dv + nv), (u + du - nu, 2.0 + dv - nv), (u - du - nu, 2.0 - dv - nv)],
            paper("#6f4232"), 0.18, 0.02)
    for side in (-1, 1):
        tu = u + side * 3.6
        height = 9.0 if side < 0 else 7.5
        cut("city", rect(tu - 1.1, BOTTOM, tu + 1.1, height), paper(stone), 0.12)
        cut("city", triangle(tu, height - 0.05, 1.3, 4.2), paper(roof), 0.16)
        for level in (height - 2.0, height - 4.5):
            cut("city", arc(tu, level, 0.35, 0, math.pi, 10) + [(tu + 0.35, level - 1.0), (tu - 0.35, level - 1.0)], paper(glow, 1.0), 0.17, 0.02)


def bridge():
    stone, light, dark, lamp = "#9a6a52", "#b88466", "#7a4f3e", "#ffd28a"
    deck = -2.3
    spring = -6.6
    arches = 11
    pitch = WIDTH * 2 / arches
    radius = pitch * 0.36
    outline = [(-WIDTH, BOTTOM)]
    for i in range(arches):
        centre = -WIDTH + pitch * (i + 0.5)
        outline += [(centre - radius, BOTTOM), (centre - radius, spring)]
        outline += arc(centre, spring, radius, math.pi, 0, 20)[1:-1]
        outline += [(centre + radius, spring), (centre + radius, BOTTOM)]
    outline += [(WIDTH, BOTTOM), (WIDTH, deck), (-WIDTH, deck)]
    cut("bridge", outline, paper(stone), 0.0)
    for i in range(arches):
        centre = -WIDTH + pitch * (i + 0.5)
        ring = arc(centre, spring, radius + 0.45, math.pi, 0, 20) + arc(centre, spring, radius, 0, math.pi, 20)
        cut("bridge", ring, paper(light), 0.06, 0.04)
        for v in (-9.0, -11.5, -14.0):
            cut("bridge", rect(centre + radius + 0.1, v, centre + pitch - radius - 0.1, v + 0.08), paper(dark), 0.06, 0.02)
    cut("bridge", rect(-WIDTH, deck - 0.1, WIDTH, deck + 0.35), paper(light), 0.08)
    outline = [(-WIDTH, deck + 0.3), (WIDTH, deck + 0.3)]
    u = WIDTH
    while u > -WIDTH:
        outline += [(u, deck + 1.0), (u - 0.25, deck + 1.0), (u - 0.25, deck + 0.55), (u - 0.6, deck + 0.55)]
        u -= 0.85
    cut("bridge", outline + [(-WIDTH, deck + 1.0)], paper(stone), 0.04)
    for i in range(1, arches):
        u = -WIDTH + pitch * i
        cut("bridge", rect(u - 0.08, deck + 0.9, u + 0.08, deck + 2.6), paper("#4a3229"), 0.1, 0.03)
        cut("bridge", rect(u - 0.3, deck + 2.6, u + 0.3, deck + 3.3), paper(lamp, 2.0), 0.1, 0.04)
        cut("bridge", triangle(u, deck + 3.28, 0.42, 0.35), paper("#4a3229"), 0.12, 0.03)


def waves(layer, crest, hex_value, foam, phase):
    shape = lambda u: crest + 0.35 * math.sin(u * 1.1 + phase) + 0.18 * math.sin(u * 2.7 + phase * 2)
    cut(layer, ridge(shape, steps=320), paper(hex_value), 0.0)
    rng = random.Random(int(phase * 10))
    for u in range(-38, 38, 3):
        start = u + rng.random() * 1.5
        v = shape(start) - 0.5 - rng.random() * 1.2
        cut(layer, [(start + 1.4 * i / 10, v + 0.12 * math.sin(i / 10 * math.pi)) for i in range(11)]
            + [(start + 1.4 * i / 10, v - 0.07 + 0.12 * math.sin(i / 10 * math.pi)) for i in range(10, -1, -1)], paper(foam), 0.05, 0.02)


def boat():
    u, v = 3.2, -8.3
    cut("back-waves", [(u - 1.6, v + 0.4), (u + 1.6, v + 0.4), (u + 1.1, v - 0.3), (u - 1.1, v - 0.3)], paper("#6e4232"), -0.02)
    cut("back-waves", rect(u - 0.05, v + 0.4, u + 0.05, v + 2.6), paper("#4a3229"), -0.03, 0.03)
    cut("back-waves", [(u + 0.1, v + 2.5), (u + 0.1, v + 0.7), (u + 1.3, v + 0.8)], paper("#f2e1c2"), -0.04)


def banks():
    rng = random.Random(17)
    row("banks", rng, -WIDTH, -8.6, -8.0, (2.2, 4.2), 0.0, 0.0, 0.95)
    row("banks", rng, 8.6, WIDTH, -8.0, (2.2, 4.2), 0.0, 0.0, 0.95)
    for side in (-1, 1):
        edge = side * 8.3
        far = side * WIDTH
        cut("banks", rect(min(edge, far), BOTTOM, max(edge, far), -7.8), paper("#a77c62"), 0.1)
        for v in (-9.2, -10.8, -12.4):
            u = min(edge, far)
            while u < max(edge, far):
                cut("banks", rect(u + 0.05, v, u + 1.1, v + 0.06), paper("#7a5444"), 0.12, 0.02)
                u += 1.2
        lamp = side * 9.0
        cut("banks", rect(lamp - 0.08, -7.8, lamp + 0.08, -4.6), paper("#3a2620"), 0.14, 0.03)
        cut("banks", rect(lamp - 0.3, -4.6, lamp + 0.3, -3.9), paper("#ffd28a", 2.0), 0.14, 0.04)


def scenery():
    clouds()
    hills()
    castle()
    city()
    bridge()
    waves("back-waves", -7.9, "#4f86bb", "#e3f0f4", 0.7)
    boat()
    waves("front-waves", -8.9, "#3c72a8", "#eef6f8", 2.1)
    banks()


def lights():
    scene = bpy.context.scene
    world = bpy.data.worlds.new("sky")
    world.use_nodes = True
    background = world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = colour("#e0b49a")
    background.inputs["Strength"].default_value = 0.5
    scene.world = world
    for name, energy, hex_value, direction in [("key", 4.2, "#ffd9a8", (-0.55, 0.55, -0.62)),
                                               ("rim", 2.0, "#ff9f5a", (-0.4, -0.85, -0.35))]:
        light = bpy.data.lights.new(name, "SUN")
        light.energy = energy
        light.color = colour(hex_value)[:3]
        light.angle = math.radians(3)
        obj = bpy.data.objects.new(name, light)
        obj.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(obj)


def bounds(objects):
    corners = []
    for obj in objects:
        corners += [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return (max(-WIDTH, min(c.x for c in corners)), min(WIDTH, max(c.x for c in corners)),
            BOTTOM, max(c.z for c in corners) + 0.3)


def render(folder, ppu, samples):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.0
    scene.render.image_settings.file_format = "WEBP"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.quality = 82
    camera = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    camera.data.type = "ORTHO"
    camera.data.clip_end = 200
    camera.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(camera)
    scene.camera = camera
    pieces = [obj for obj in scene.objects if "layer" in obj]
    manifest = []
    for name, layer in LAYERS.items():
        own = [obj for obj in pieces if obj["layer"] == name]
        for obj in pieces:
            other = LAYERS[obj["layer"]]["stack"]
            obj.hide_render = other > layer["stack"]
            obj.visible_camera = obj["layer"] == name
            obj.visible_diffuse = obj["layer"] == name
            obj.visible_glossy = obj["layer"] == name
            obj.visible_shadow = True
        u0, u1, v0, v1 = bounds(own)
        width, height = u1 - u0, v1 - v0
        scene.render.resolution_x = round(width * ppu)
        scene.render.resolution_y = round(height * ppu)
        camera.data.ortho_scale = max(width, height)
        camera.location = ((u0 + u1) / 2, -50, (v0 + v1) / 2)
        scene.render.filepath = str(Path(folder) / f"{name}.webp")
        bpy.ops.render.render(write_still=True)
        manifest.append({"name": name, "file": f"{name}.webp", "distance": layer["distance"],
                         "rect": [round(u0, 3), round(u1, 3), round(v0, 3), round(v1, 3)]})
    (Path(folder) / "layers.json").write_text(json.dumps({"unit": UNIT, "layers": manifest}, indent=2) + "\n")


def main():
    options = arguments()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scenery()
    lights()
    Path(options["out"]).mkdir(parents=True, exist_ok=True)
    render(options["out"], float(options.get("ppu", 28)), int(options.get("samples", 48)))


main()
