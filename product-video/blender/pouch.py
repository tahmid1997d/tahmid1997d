"""CozyMama quilted boxy pouch — procedural Blender model + ad-style studio scene.

Run:
  blender -b -P blender/pouch.py -- --out out/3d/still.png --res 540 --samples 64 --frame 1
  blender -b -P blender/pouch.py -- --out out/3d/frames/f_#### --res 1080 --samples 40 --anim

All sizes in metres. Pouch measurements are estimated from the product photos
(approx. 24 x 11 x 13 cm) and can be changed in DIMS.
"""
import argparse, math, os, sys
import bpy, bmesh
from mathutils import Vector, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=os.path.join(HERE, "..", "out", "3d", "still.png"))
ap.add_argument("--res", type=int, default=540)          # width; height = 16:9 portrait
ap.add_argument("--samples", type=int, default=64)
ap.add_argument("--frame", type=int, default=1)
ap.add_argument("--anim", action="store_true")
ap.add_argument("--start", type=int, default=1)
ap.add_argument("--end", type=int, default=144)
ap.add_argument("--save-blend", default="")
args = ap.parse_args(argv)

# ---------------------------------------------------------------- settings
DIMS = dict(L=0.24, D=0.11, H=0.13)       # length (x), depth (y), height (z)
ROUND = 0.026                              # corner radius
TOP_TAPER = 0.34                           # top is narrower than the base
CHANNELS = 10                              # vertical quilting channels on each face
QUILT_DEPTH = 0.009
PUFF = 0.007
PRINT_TILE_M = 0.08                        # print texture covers 8 cm

BRAND = dict(
    backdrop=(0.957, 0.937, 0.910),        # warm cream  (#F5F0E8-ish)
    blush=(0.914, 0.702, 0.659),           # #E9B3A8
    rose=(0.651, 0.345, 0.412),            # #A65869
)

def srgb_to_lin(c):
    return tuple((x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)

# ---------------------------------------------------------------- reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def new_obj(name, mesh):
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    return ob

def smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True

# ---------------------------------------------------------------- materials
def mat_fabric():
    m = bpy.data.materials.new("Fabric")
    m.use_nodes = True
    nt = m.node_tree; N = nt.nodes; Lk = nt.links
    bsdf = N["Principled BSDF"]
    tc = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (1 / PRINT_TILE_M,) * 3
    img = N.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(os.path.join(HERE, "tex", "print.png"))
    img.projection = "BOX"; img.projection_blend = 0.25
    bimg = N.new("ShaderNodeTexImage"); bimg.image = bpy.data.images.load(os.path.join(HERE, "tex", "print_bump.png"))
    bimg.image.colorspace_settings.name = "Non-Color"; bimg.projection = "BOX"; bimg.projection_blend = 0.25
    Lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    Lk.new(mp.outputs["Vector"], img.inputs["Vector"]); Lk.new(mp.outputs["Vector"], bimg.inputs["Vector"])
    Lk.new(img.outputs["Color"], bsdf.inputs["Base Color"])
    # fine cotton weave
    wave1 = N.new("ShaderNodeTexWave"); wave1.inputs["Scale"].default_value = 1400; wave1.wave_type = "BANDS"
    wave2 = N.new("ShaderNodeTexWave"); wave2.inputs["Scale"].default_value = 1400; wave2.bands_direction = "Y"
    mix = N.new("ShaderNodeMath"); mix.operation = "ADD"
    Lk.new(tc.outputs["Object"], wave1.inputs["Vector"]); Lk.new(tc.outputs["Object"], wave2.inputs["Vector"])
    Lk.new(wave1.outputs["Fac"], mix.inputs[0]); Lk.new(wave2.outputs["Fac"], mix.inputs[1])
    b1 = N.new("ShaderNodeBump"); b1.inputs["Strength"].default_value = 0.08; b1.inputs["Distance"].default_value = 0.0004
    b2 = N.new("ShaderNodeBump"); b2.inputs["Strength"].default_value = 0.25; b2.inputs["Distance"].default_value = 0.0003
    Lk.new(mix.outputs[0], b1.inputs["Height"]); Lk.new(bimg.outputs["Color"], b2.inputs["Height"])
    Lk.new(b1.outputs["Normal"], b2.inputs["Normal"]); Lk.new(b2.outputs["Normal"], bsdf.inputs["Normal"])
    bsdf.inputs["Roughness"].default_value = 0.82
    bsdf.inputs["Sheen Weight"].default_value = 0.5
    bsdf.inputs["Sheen Roughness"].default_value = 0.4
    return m

def mat_simple(name, rgb, rough=0.5, metal=0.0, coat=0.0, srgb=True):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    c = srgb_to_lin(rgb) if srgb else rgb
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    return m

FABRIC = mat_fabric()
ZIP_TAPE = mat_simple("ZipTape", (0.93, 0.93, 0.92), rough=0.75)
ZIP_TEETH = mat_simple("ZipTeeth", (0.97, 0.97, 0.96), rough=0.3, coat=0.3)
METAL = mat_simple("Metal", (0.86, 0.86, 0.88), rough=0.22, metal=1.0)
CHARM = mat_simple("Charm", (0.98, 0.98, 0.97), rough=0.18, coat=0.8)

# ---------------------------------------------------------------- pouch body
L, D, H = DIMS["L"], DIMS["D"], DIMS["H"]
hx, hy, hz = L / 2, D / 2, H / 2
S = L / CHANNELS

def body_mesh():
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=2.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=56, use_grid_fill=True)
    inner = Vector((hx - ROUND, hy - ROUND, hz - ROUND))
    for v in bm.verts:
        p = Vector((v.co.x * hx, v.co.y * hy, v.co.z * hz))
        c = Vector((max(-inner.x, min(inner.x, p.x)), max(-inner.y, min(inner.y, p.y)), max(-inner.z, min(inner.z, p.z))))
        dlt = p - c
        n = dlt.normalized() if dlt.length > 1e-9 else Vector((0, 0, 1))
        q = c + n * ROUND
        x, y, z = q.x, q.y, q.z + hz            # base on the ground
        zn = z / H
        side_w = abs(n.y)                       # how much this point faces front/back
        # puffy front/back
        bulge = PUFF * math.sqrt(max(0.0, 1 - (x / hx) ** 2)) * math.sin(math.pi * min(1, max(0, zn))) ** 0.7
        # vertical quilting channels: dip at seams, puff between
        u = ((x + hx) / S) % 1.0
        puff = math.sin(math.pi * u) ** 0.22
        quilt = QUILT_DEPTH * (puff - 1.0) * (math.sin(math.pi * min(1, max(0, zn * 1.05))) ** 0.3)
        y += math.copysign(1, y) * side_w * (bulge + quilt)
        # taper toward the zipper and pinch the top slightly
        y *= 1 - TOP_TAPER * zn ** 1.6
        x *= 1 - 0.035 * zn
        # slight soft sag of the top between the end tabs
        z -= 0.004 * math.sqrt(max(0.0, 1 - (x / hx) ** 2)) * zn ** 4 * (1 - min(1, abs(y) / 0.02))
        v.co = (x, y, z)
    me = bpy.data.meshes.new("PouchBody"); bm.to_mesh(me); bm.free()
    return me

body = new_obj("PouchBody", body_mesh())
body.data.materials.append(FABRIC)
smooth(body)
sub = body.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.render_levels = 2

TOP_Z = H - 0.0015   # flat top height (approx.)

# ---------------------------------------------------------------- zipper
def box(name, size, loc, mat, bevel=0.0005, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object; ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = ob.modifiers.new("bev", "BEVEL"); bv.width = bevel; bv.segments = 3
    ob.data.materials.append(mat); smooth(ob)
    return ob

zip_len = L * (1 - 0.035) - 0.03
tape = box("ZipTape", (zip_len, 0.017, 0.0016), (0, 0, TOP_Z + 0.0002), ZIP_TAPE, bevel=0.0006)
tooth = box("ZipTooth", (0.0012, 0.0062, 0.0018), (-zip_len / 2, 0, TOP_Z + 0.0012), ZIP_TEETH, bevel=0.0004)
arr = tooth.modifiers.new("arr", "ARRAY"); arr.use_relative_offset = False; arr.use_constant_offset = True
arr.constant_offset_displace = (0.0021, 0, 0); arr.count = int(zip_len / 0.0021)
# gentle sag of the zipper to follow the soft top
for ob in (tape, tooth):
    sd = ob.modifiers.new("sag", "SIMPLE_DEFORM"); sd.deform_method = "BEND"; sd.deform_axis = "Y"
    sd.angle = math.radians(-6)

# slider + pull + heart charm at the left end
sx = -zip_len / 2 + 0.012
box("Slider", (0.013, 0.0085, 0.0045), (sx, 0, TOP_Z + 0.0032), METAL, bevel=0.0012)
bpy.ops.mesh.primitive_torus_add(major_radius=0.0032, minor_radius=0.0007, location=(sx - 0.011, 0, TOP_Z + 0.002),
                                 rotation=(math.radians(90), 0, 0))
ring = bpy.context.active_object; ring.name = "PullRing"; ring.data.materials.append(METAL); smooth(ring)

def heart_obj(size, loc):
    cu = bpy.data.curves.new("heart", "CURVE"); cu.dimensions = "2D"; cu.fill_mode = "BOTH"
    sp = cu.splines.new("BEZIER"); sp.bezier_points.add(3)
    P = [((0, -1.0), (-0.35, -0.55), (0.35, -0.55)),
         ((-0.95, 0.25), (-0.9, -0.3), (-1.0, 0.85)),
         ((0, 0.45), (-0.25, 1.0), (0.25, 1.0)),
         ((0.95, 0.25), (1.0, 0.85), (0.9, -0.3))]
    for bp, (co, hl, hr) in zip(sp.bezier_points, P):
        bp.co = (*co, 0); bp.handle_left = (*hl, 0); bp.handle_right = (*hr, 0)
        bp.handle_left_type = bp.handle_right_type = "FREE"
    sp.use_cyclic_u = True
    cu.extrude = 0.18; cu.bevel_depth = 0.12; cu.bevel_resolution = 4; cu.resolution_u = 24
    ob = bpy.data.objects.new("HeartCharm", cu); scene.collection.objects.link(ob)
    ob.scale = (size, size, size); ob.location = loc
    ob.rotation_euler = (math.radians(90), 0, math.radians(90))
    ob.data.materials.append(CHARM)
    return ob

heart = heart_obj(0.0085, (-hx * (1 - 0.035) - 0.009, 0, TOP_Z - 0.03))
# little jump ring between pull and heart
bpy.ops.mesh.primitive_torus_add(major_radius=0.0026, minor_radius=0.0006,
    location=(-hx * (1 - 0.035) - 0.009, 0, TOP_Z - 0.019), rotation=(0, math.radians(90), 0))
jr = bpy.context.active_object; jr.data.materials.append(METAL); smooth(jr)
# short chain/strap from ring down the end
box("PullStrap", (0.0025, 0.0015, 0.016), (-hx * (1 - 0.035) - 0.006, 0, TOP_Z - 0.008), METAL, bevel=0.0005,
    rot=(0, math.radians(-25), 0))

# fabric end tabs (folded loops) at both zipper ends
for sgn in (-1, 1):
    tab = box(f"Tab{sgn}", (0.034, 0.015, 0.0055), (sgn * (hx * (1 - 0.035) + 0.004), 0, TOP_Z + 0.004), FABRIC,
              bevel=0.002, rot=(0, math.radians(-sgn * 38), 0))
    tab.modifiers["bev"].segments = 4
    s2 = tab.modifiers.new("sub", "SUBSURF"); s2.levels = 1; s2.render_levels = 2

# group everything under one empty so the pouch can be animated as a unit
pouch = bpy.data.objects.new("Pouch", None); scene.collection.objects.link(pouch)
for ob in list(scene.collection.objects):
    if ob is not pouch and ob.type in {"MESH", "CURVE"}:
        ob.parent = pouch

# ---------------------------------------------------------------- studio set
def cyclorama():
    bm = bmesh.new()
    W, depth, height, rad, seg = 8.0, 3.0, 4.0, 0.7, 24
    prof = [(-depth, 0.0)]
    for i in range(seg + 1):          # quarter-circle from floor up into the wall
        t = (math.pi / 2) * i / seg
        prof.append((rad * math.sin(t), rad - rad * math.cos(t)))
    prof.append((rad, height))
    rows = []
    for xs in (-W / 2, W / 2):
        rows.append([bm.verts.new((xs, y, z)) for (y, z) in prof])
    for i in range(len(prof) - 1):
        bm.faces.new((rows[0][i], rows[1][i], rows[1][i + 1], rows[0][i + 1]))
    me = bpy.data.meshes.new("Cyc"); bm.to_mesh(me); bm.free()
    ob = new_obj("Cyclorama", me); smooth(ob)
    ob.location = (0, 0.55, 0)
    m = bpy.data.materials.new("Backdrop"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.95
    # soft blush gradient rising up the backdrop
    tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0; ramp.color_ramp.elements[0].color = (*srgb_to_lin(BRAND["backdrop"]), 1)
    ramp.color_ramp.elements[1].position = 1.0; ramp.color_ramp.elements[1].color = (*srgb_to_lin((0.95, 0.83, 0.79)), 1)
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = 0.0; mr.inputs["From Max"].default_value = 1.4
    nt.links.new(tc.outputs["Object"], sep.inputs[0]); nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    ob.data.materials.append(m)
    return ob

cyclorama()

# round pedestal in brand blush
bpy.ops.mesh.primitive_cylinder_add(vertices=128, radius=0.17, depth=0.06, location=(0, 0, -0.03))
ped = bpy.context.active_object; ped.name = "Pedestal"; smooth(ped)
bv = ped.modifiers.new("bev", "BEVEL"); bv.width = 0.006; bv.segments = 4; bv.harden_normals = True
ped.data.materials.append(mat_simple("Pedestal", BRAND["blush"], rough=0.6))
# lift everything so the pouch sits on the pedestal; set floor below
for ob in (ped,):
    ob.location.z += 0.06
pouch.location = (0, 0, 0.06)

# ---------------------------------------------------------------- lights
def area(name, loc, size, energy, color=(1, 1, 1), target=(0, 0, 0.12)):
    ld = bpy.data.lights.new(name, "AREA"); ld.size = size; ld.energy = energy; ld.color = color
    ld.shape = "DISK"
    ob = bpy.data.objects.new(name, ld); scene.collection.objects.link(ob)
    ob.location = loc
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob

area("Key", (-0.7, -0.75, 0.85), 0.9, 34, (1.0, 0.96, 0.92))
area("Fill", (0.9, -0.6, 0.35), 1.4, 9, (0.95, 0.97, 1.0))
area("Rim", (0.45, 0.65, 0.7), 0.5, 30, (1.0, 0.9, 0.85))
area("Top", (0, -0.1, 1.3), 1.0, 6)

world = bpy.data.worlds.new("W"); scene.world = world; world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*srgb_to_lin((0.96, 0.94, 0.92)), 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.22

# ---------------------------------------------------------------- camera + animation
cam_d = bpy.data.cameras.new("Cam"); cam_d.lens = 62
cam_d.dof.use_dof = True; cam_d.dof.aperture_fstop = 3.2
cam = bpy.data.objects.new("Cam", cam_d); scene.collection.objects.link(cam); scene.camera = cam
focus = bpy.data.objects.new("Focus", None); scene.collection.objects.link(focus); focus.location = (0, 0, 0.13)
cam_d.dof.focus_object = focus
rig = bpy.data.objects.new("CamRig", None); scene.collection.objects.link(rig)
rig.location = (0, 0, 0.13); cam.parent = rig
cam.location = (0, -0.95, 0.24)
tr = cam.constraints.new("TRACK_TO"); tr.target = focus; tr.track_axis = "TRACK_NEGATIVE_Z"; tr.up_axis = "UP_Y"

scene.frame_start, scene.frame_end = args.start, args.end
scene.render.fps = 24
F0, F1 = 1, args.end
# slow orbit + gentle push-in (ad-style), eased with Bezier keys
rig.rotation_euler = (0, 0, math.radians(-40)); rig.keyframe_insert("rotation_euler", frame=F0)
rig.rotation_euler = (0, 0, math.radians(22)); rig.keyframe_insert("rotation_euler", frame=F1)
cam.location = (0, -0.92, 0.40); cam.keyframe_insert("location", frame=F0)
cam.location = (0, -0.80, 0.27); cam.keyframe_insert("location", frame=F1)
for ob in (rig, cam):
    for fc in ob.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "BEZIER"; kp.easing = "AUTO"
            kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
# idle float of the pouch (sin) so it never feels static
drv = pouch.driver_add("location", 2).driver
drv.expression = "0.06 + 0.004*sin(frame/14)"

# ---------------------------------------------------------------- render settings
r = scene.render
r.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = args.samples
# Ubuntu's Blender build has no OpenImageDenoise; use it only when available.
scene.cycles.use_denoising = False
try:
    import _cycles
    if getattr(_cycles, "with_openimagedenoise", False):
        scene.cycles.use_denoising = True
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception:
    pass
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.02
scene.cycles.sample_clamp_indirect = 3.0
scene.cycles.blur_glossy = 1.0
scene.cycles.max_bounces = 6
r.resolution_x = args.res
r.resolution_y = int(args.res * 16 / 9)
r.resolution_percentage = 100
r.film_transparent = False
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
scene.view_settings.exposure = -0.55
r.image_settings.file_format = "PNG"
r.threads_mode = "AUTO"
# resumable animation renders: skip frames that already exist
r.use_overwrite = False
r.use_placeholder = True

if args.save_blend:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save_blend))

os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
r.filepath = os.path.abspath(args.out)
if args.anim:
    bpy.ops.render.render(animation=True)
else:
    scene.frame_set(args.frame)
    bpy.ops.render.render(write_still=True)
