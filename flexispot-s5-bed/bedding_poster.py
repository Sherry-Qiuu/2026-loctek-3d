# -*- coding: utf-8 -*-
"""
FlexiSpot S5 温馨卧室海报场景
------------------------------------------------------------
用法：
    "D:/Blender/blender.exe" -b -P bedding_poster.py          # 全套出图
    TEST=1 "D:/Blender/blender.exe" -b -P bedding_poster.py   # 只出一张草稿

依赖 build_flexispot_s5.py 的建模结果（NO_RENDER=1 复用，原模型文件不受影响）。
新增内容：床品（被子/枕头/抱枕/盖毯）、卧室环境（木地板/墙/地毯/床头柜/台灯/绿植/挂画）、
暖色氛围灯 + 景深虚化，输出 4 张成品图与一个独立 .blend。
"""

import os
import math
import runpy
import bpy
from mathutils import Vector, noise

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "renders_cozy")
os.makedirs(OUT, exist_ok=True)
TEST = os.environ.get("TEST") == "1"

# ---------------------------------------------------------------- 复用基础模型
os.environ["NO_RENDER"] = "1"
G = runpy.run_path(os.path.join(ROOT, "build_flexispot_s5.py"), run_name="bed_base")

scene = G["scene"]
pose = G["pose"]
MM = G["MM"]
W, L = G["W"], G["L"]
DECK_TOP, MAT_T = G["DECK_TOP"], G["MAT_T"]
LEG_H, FRAME_H = G["LEG_H"], G["FRAME_H"]
MAT_W = W - 10 * MM
MAT_TOP = DECK_TOP + MAT_T
Y_HINGE_HEAD = G["Y_HINGE_HEAD"]
mat_pbr = G["mat_pbr"]

# 拆掉原来的中性影棚（地面 / 灯 / 相机）
for ob in list(G["C_STUDIO"].objects):
    bpy.data.objects.remove(ob, do_unlink=True)
bpy.data.collections.remove(G["C_STUDIO"])

HEAD_DEG = 22.0          # 床头抬起的阅读角度
pose(HEAD_DEG, 0)
TAN_H = math.tan(math.radians(HEAD_DEG))


def surf_z(y):
    """22° 抬头姿态下床垫上表面高度"""
    if y <= Y_HINGE_HEAD:
        return MAT_TOP
    return MAT_TOP + (y - Y_HINGE_HEAD) * TAN_H


def new_coll(name):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


C_BED = new_coll("05_Bedding")
C_HOME = new_coll("10_Home")
C_LIGHT = new_coll("20_Lights")
C_CAM = new_coll("30_Cameras")

# ---------------------------------------------------------------- 材质
M_DUVET = mat_pbr("Duvet_WashedLinen", (0.720, 0.675, 0.610), rough=0.94, bump=0.55, sheen=0.35)
M_SHEET = mat_pbr("Sheet_Cotton", (0.815, 0.790, 0.745), rough=0.92, bump=0.35, sheen=0.3)
M_PILLOW = mat_pbr("Pillow_Cotton", (0.845, 0.815, 0.770), rough=0.93, bump=0.40, sheen=0.3)
M_TERRA = mat_pbr("Cushion_Terracotta", (0.082, 0.022, 0.015), rough=0.90, bump=0.6, sheen=0.30)
M_OLIVE = mat_pbr("Cushion_Olive", (0.200, 0.190, 0.115), rough=0.90, bump=0.6, sheen=0.5)
M_THROW = mat_pbr("Throw_KnitRust", (0.095, 0.026, 0.019), rough=0.95, bump=1.0, sheen=0.25)
M_FLOOR = mat_pbr("Floor_Oak", (0.125, 0.080, 0.050), rough=0.42, bump=0.15)
M_WALL = mat_pbr("Wall_WarmGreige", (0.395, 0.355, 0.310), rough=0.92, bump=0.12)
M_RUG = mat_pbr("Rug_Wool", (0.345, 0.315, 0.275), rough=0.96, bump=0.8)
M_WOOD = mat_pbr("Wood_Walnut", (0.150, 0.088, 0.055), rough=0.45, bump=0.2)
M_METAL = mat_pbr("Brass_Warm", (0.520, 0.400, 0.230), metallic=0.9, rough=0.32)
M_SHADE = mat_pbr("LampShade_Linen", (0.900, 0.760, 0.560), rough=0.85,
                  emission=(1.0, 0.66, 0.36), strength=9.0)
M_GLOW = mat_pbr("WindowGlow", (0.95, 0.88, 0.76), rough=1.0,
                 emission=(1.0, 0.70, 0.45), strength=3.0)
M_LEAF = mat_pbr("Leaf_Green", (0.075, 0.110, 0.055), rough=0.75, bump=0.2)
M_POT = mat_pbr("Pot_Clay", (0.290, 0.185, 0.130), rough=0.85, bump=0.4)
M_ART = mat_pbr("Art_Muted", (0.310, 0.205, 0.150), rough=0.9, bump=0.2)
M_FRAME = mat_pbr("Frame_Oak", (0.230, 0.150, 0.090), rough=0.55)

# ---------------------------------------------------------------- 几何工具
def _link(ob, coll):
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)


def _smooth(ob):
    for p in ob.data.polygons:
        p.use_smooth = True


def mk_box(name, size, loc, mat, coll, bevel=0.004, seg=2, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        md = ob.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = seg
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(40)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=md.name)
    if rot:
        ob.rotation_euler = rot
    ob.data.materials.append(mat)
    _link(ob, coll)
    return ob


def mk_cyl(name, r1, r2, depth, loc, mat, coll, rot=None, verts=32, bevel=0.0):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r1, radius2=r2,
                                    depth=depth, location=loc)
    ob = bpy.context.object
    ob.name = name
    if rot:
        ob.rotation_euler = rot
    if bevel > 0:
        md = ob.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = 3
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=md.name)
    _smooth(ob)
    ob.data.materials.append(mat)
    _link(ob, coll)
    return ob


def mk_sphere(name, radius, loc, mat, coll, scale=(1, 1, 1), rot=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = scale
    if rot:
        ob.rotation_euler = rot
    _smooth(ob)
    ob.data.materials.append(mat)
    _link(ob, coll)
    return ob


def soften(ob, solid=0.018, subdiv=1):
    """布料：加厚 + 细分，让边缘有织物厚度与圆润感"""
    if solid > 0:
        md = ob.modifiers.new("Solidify", "SOLIDIFY")
        md.thickness = solid
        md.offset = -1.0
    if subdiv > 0:
        md = ob.modifiers.new("Subsurf", "SUBSURF")
        md.levels = subdiv
        md.render_levels = subdiv
        md.use_limit_surface = True
    bpy.context.view_layer.objects.active = ob
    for md in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=md.name)
    _smooth(ob)


def grid_mesh(name, rows, mat, coll, close_u=False):
    import bmesh
    bm = bmesh.new()
    vrows = [[bm.verts.new(p) for p in row] for row in rows]
    for i in range(len(vrows) - 1):
        r0, r1 = vrows[i], vrows[i + 1]
        n = len(r0)
        for j in range(n - 1):
            bm.faces.new((r0[j], r0[j + 1], r1[j + 1], r1[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    me.materials.append(mat)
    return ob


# ---------------------------------------------------------------- 床品：被子
D_TOP = MAT_TOP + 0.010
X_IN, X_OUT = 0.720, 0.880
DROP = 0.170
Y_DUVET_HEAD = 0.300
Y_DUVET_FOOT = -0.800


def duvet_z(x, y, seed=0.0, extra=0.0):
    ax = abs(x)
    if ax <= X_IN:
        z = D_TOP
        u = 0.0
    else:
        u = min((ax - X_IN) / (X_OUT - X_IN), 1.0)
        z = D_TOP - DROP * (math.sin(u * math.pi / 2) ** 1.25)
    n1 = noise.noise(Vector((x * 2.6, y * 2.0, seed)))
    n2 = noise.noise(Vector((x * 8.0, y * 6.5, seed + 13.0)))
    amp = 1.0 if ax <= X_IN else 0.55
    z += (0.030 * n1 + 0.010 * n2) * amp
    # 侧垂布料的竖向褶
    if u > 0:
        z += 0.008 * math.cos(u * math.pi * 4.0)
    return z + extra


def drape_body(name, y0, y1, x_in, x_out, drop, mat, ny=64, nx=78, seed=0.0,
               extra=0.0, thick=0.020):
    rows = []
    for i in range(ny + 1):
        y = y0 + (y1 - y0) * i / ny
        row = []
        for j in range(nx + 1):
            x = (-1 + 2 * j / nx) * x_out
            ax = abs(x)
            if ax <= x_in:
                z = D_TOP + extra
                u = 0.0
            else:
                u = min((ax - x_in) / (x_out - x_in), 1.0)
                z = D_TOP + extra - drop * (math.sin(u * math.pi / 2) ** 1.25)
            n1 = noise.noise(Vector((x * 2.6, y * 2.0, seed)))
            n2 = noise.noise(Vector((x * 8.0, y * 6.5, seed + 13.0)))
            z += (0.030 * n1 + 0.010 * n2) * (1.0 if ax <= x_in else 0.55)
            if u > 0:
                z += 0.008 * math.cos(u * math.pi * 4.0)
            row.append((x, y, z))
        rows.append(row)
    ob = grid_mesh(name, rows, mat, C_BED)
    soften(ob, thick, 1)
    return ob


def drape_foot(name, y_edge, x_half, drop, mat, ns=14, nx=64, seed=3.0, extra=0.0):
    """床尾垂布：从被沿往下挂，带波浪褶"""
    rows = []
    for i in range(ns + 1):
        s = i / ns
        z = D_TOP + extra - drop * (s ** 1.35)
        yy = y_edge - 0.018 * math.sin(math.pi * s) - 0.010 * s
        row = []
        for j in range(nx + 1):
            x = (-1 + 2 * j / nx) * x_half
            n1 = noise.noise(Vector((x * 3.0, s * 2.0, seed)))
            zz = z + 0.022 * n1 * (0.4 + s)
            row.append((x, yy, zz))
        rows.append(row)
    ob = grid_mesh(name, rows, mat, C_BED)
    soften(ob, 0.018, 1)
    return ob


duvet = drape_body("Duvet", Y_DUVET_FOOT, Y_DUVET_HEAD, X_IN, X_OUT, DROP, M_DUVET, seed=1.7)

# 被头翻折边 + 露出的床单
mk_box("Sheet_Lip", (MAT_W - 0.10, 0.130, 0.024), (0, Y_DUVET_HEAD + 0.03, D_TOP + 0.010),
       M_SHEET, C_BED, bevel=0.010, seg=3)

# ---------------------------------------------------------------- 床品：枕头
def pillow(name, size, x, y, yaw, mat, sink=0.030, roll=0.0):
    z = surf_z(y) + 0.5 * size[2] * math.cos(math.radians(HEAD_DEG)) - sink
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(x, y, z))
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    md = ob.modifiers.new("Bevel", "BEVEL")
    md.width = min(size) * 0.34
    md.segments = 5
    md.limit_method = "NONE"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=md.name)
    md = ob.modifiers.new("Sub", "SUBSURF")
    md.levels = 1
    bpy.ops.object.modifier_apply(modifier=md.name)
    ob.rotation_euler = (math.radians(HEAD_DEG) + roll, 0, math.radians(yaw))
    _smooth(ob)
    ob.data.materials.append(mat)
    _link(ob, C_BED)
    return ob


pillow("Pillow_A", (0.660, 0.450, 0.185), -0.355, 0.600, 4.0, M_PILLOW)
pillow("Pillow_B", (0.660, 0.450, 0.185), 0.360, 0.635, -6.0, M_PILLOW, sink=0.045, roll=0.03)
pillow("Cushion_Terra", (0.420, 0.400, 0.150), 0.150, 0.425, -14.0, M_TERRA, sink=0.028, roll=0.10)
pillow("Cushion_Olive", (0.340, 0.340, 0.130), -0.215, 0.400, 16.0, M_OLIVE, sink=0.026, roll=-0.06)

# ---------------------------------------------------------------- 床品：搭在床尾的针织盖毯
# 盖毯已移除：床尾掀开处直接展示钢架与 FlexiSpot 丝印

# ---------------------------------------------------------------- 卧室环境
bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "Floor"
floor.data.materials.append(M_FLOOR)
_link(floor, C_HOME)

bpy.ops.mesh.primitive_plane_add(size=24, location=(0, 2.62, 2.2),
                                 rotation=(math.radians(90), 0, 0))
wall = bpy.context.object
wall.name = "Wall"
wall.data.materials.append(M_WALL)
_link(wall, C_HOME)

bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0, -0.15, 0.006))
rug = bpy.context.object
rug.name = "Rug"
rug.scale = (3.5, 2.9, 1)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
md = rug.modifiers.new("Bevel", "BEVEL")
md.width = 0.03
md.segments = 2
bpy.context.view_layer.objects.active = rug
bpy.ops.object.modifier_apply(modifier=md.name)
rug.data.materials.append(M_RUG)
_link(rug, C_HOME)

# 床头柜 + 台灯 + 书
NX, NY = 1.20, 0.62
mk_box("Nightstand", (0.520, 0.430, 0.500), (NX, NY, 0.250), M_WOOD, C_HOME, bevel=0.008, seg=3)
mk_box("NightstandTop", (0.545, 0.455, 0.030), (NX, NY, 0.512), M_WOOD, C_HOME, bevel=0.006)
mk_box("Book_1", (0.240, 0.170, 0.030), (NX - 0.10, NY - 0.06, 0.545), M_ART, C_HOME,
       bevel=0.004, rot=(0, 0, math.radians(9)))
mk_box("Book_2", (0.215, 0.155, 0.026), (NX - 0.10, NY - 0.06, 0.573), M_OLIVE, C_HOME,
       bevel=0.004, rot=(0, 0, math.radians(-4)))
mk_cyl("Lamp_Base", 0.085, 0.075, 0.022, (NX + 0.10, NY + 0.02, 0.539), M_METAL, C_HOME, verts=32)
mk_cyl("Lamp_Stem", 0.012, 0.012, 0.330, (NX + 0.10, NY + 0.02, 0.715), M_METAL, C_HOME, verts=16)
mk_cyl("Lamp_Shade", 0.175, 0.115, 0.200, (NX + 0.10, NY + 0.02, 0.905), M_SHADE, C_HOME,
       verts=40, bevel=0.004)

# 绿植
PX, PY = -1.58, 0.98
mk_cyl("Pot", 0.135, 0.115, 0.280, (PX, PY, 0.140), M_POT, C_HOME, verts=28, bevel=0.006)
for i in range(7):
    a = math.radians(i * 51.0 + 12)
    tilt = math.radians(12 + (i % 3) * 9)
    h = 0.55 + (i % 4) * 0.11
    mk_cyl(f"Stem_{i+1}", 0.006, 0.004, h, (PX + 0.05 * math.cos(a), PY + 0.05 * math.sin(a),
                                            0.28 + h / 2), M_LEAF, C_HOME,
           rot=(tilt * math.sin(a), tilt * math.cos(a), 0), verts=8)
    for k in range(3):
        zz = 0.34 + h * (0.45 + 0.22 * k)
        mk_sphere(f"Leaf_{i+1}_{k+1}", 0.055, (PX + 0.11 * math.cos(a + k), PY + 0.11 * math.sin(a + k), zz),
                  M_LEAF, C_HOME, scale=(1.0, 0.75, 0.35),
                  rot=(math.radians(20 * k), 0, a + math.radians(35 * k)))

# 墙面挂画
mk_box("ArtFrame", (0.760, 0.040, 0.960), (0.62, 2.585, 1.62), M_FRAME, C_HOME, bevel=0.006)
mk_box("ArtCanvas", (0.680, 0.020, 0.880), (0.62, 2.560, 1.62), M_ART, C_HOME, bevel=0.003)
mk_box("ArtLine", (0.680, 0.012, 0.020), (0.62, 2.548, 1.30), M_FRAME, C_HOME, bevel=0.002)

# 窗（发光面 + 窗框），位于左侧，提供方向性柔光
mk_box("Window_Glow", (0.020, 1.30, 1.75), (-2.85, 0.55, 1.62), M_GLOW, C_HOME, bevel=0)
for i, zz in enumerate((0.72, 1.62, 2.50)):
    mk_box(f"WindowFrame_H{i+1}", (0.060, 1.42, 0.060), (-2.80, 0.55, zz), M_FRAME, C_HOME, bevel=0.004)
mk_box("WindowFrame_V", (0.060, 0.060, 1.86), (-2.80, 0.55, 1.62), M_FRAME, C_HOME, bevel=0.004)

# ---------------------------------------------------------------- 灯光
def area(name, loc, aim, size, energy, color, shape="RECTANGLE"):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size[0]
    ld.size_y = size[1]
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    C_LIGHT.objects.link(ob)
    d = Vector(aim) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


# 窗外暖光（主光）
area("Key_Window", (-2.55, 0.55, 2.05), (0.1, -0.1, 0.45), (1.9, 1.7), 880, (1.0, 0.845, 0.700))
# 台灯暖光（点光，藏在灯罩里）
ld = bpy.data.lights.new("Lamp_Bulb", "POINT")
ld.energy = 40
ld.color = (1.0, 0.60, 0.32)
ld.shadow_soft_size = 0.045
lamp = bpy.data.objects.new("Lamp_Bulb", ld)
lamp.location = (NX + 0.10, NY + 0.02, 0.890)
C_LIGHT.objects.link(lamp)
# 环境补光（冷调，很弱）
area("Fill_Cool", (2.90, -1.50, 2.10), (0, 0.1, 0.45), (2.6, 1.8), 110, (0.88, 0.93, 1.0))
# 轮廓光（把床从墙里拉出来）
area("Rim_Warm", (0.30, 2.10, 1.55), (0, 0.2, 0.5), (1.6, 0.9), 180, (1.0, 0.86, 0.72))

# 世界环境：暖灰，低强度
w = scene.world
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.26, 0.225, 0.195, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.22

# 床下灯带增强一点氛围
led_bsdf = G["M_LED"].node_tree.nodes["Principled BSDF"]
led_bsdf.inputs["Emission Strength"].default_value = 9.0

# ----------------------------------------------------------------------------
# 黄金时刻改造：低角度夕阳 + 微水泥墙面 + 木地板纹理 + 织物织纹
# ----------------------------------------------------------------------------
def vdir(dx, dy, dz):
    return Vector((dx, dy, dz)).normalized().to_track_quat("-Z", "Y").to_euler()

# 1) 左墙（带窗洞）——阳光只能从窗口进来，在地面/床上投出窗形光斑
LW_X = -2.92
WY0, WY1, WZ0, WZ1 = -0.12, 1.22, 0.70, 2.52      # 窗洞范围（对齐现有窗框）
def wall_seg(name, sy0, sy1, sz0, sz1):
    mk_box(name, (0.07, sy1 - sy0, sz1 - sz0),
           (LW_X, (sy0 + sy1) / 2, (sz0 + sz1) / 2), M_WALL, C_HOME, bevel=0.004)
wall_seg("LeftWall_Below", -9, 9, -0.02, WZ0)
wall_seg("LeftWall_Above", -9, 9, WZ1, 14.0)
wall_seg("LeftWall_Front", -9, WY0, WZ0, WZ1)
wall_seg("LeftWall_Back", WY1, 9, WZ0, WZ1)

# 2) 低角度夕阳（暖金，1.8° 半影 → 清晰但略柔的光斑边缘）
ld = bpy.data.lights.new("Sun_Golden", "SPOT")
ld.energy = 2600
ld.color = (1.0, 0.70, 0.42)
ld.spot_size = math.radians(52)
ld.spot_blend = 0.10
ld.shadow_soft_size = 0.10
sun = bpy.data.objects.new("Sun_Golden", ld)
sun.location = (-5.2, 0.55, 3.3)
_aim = Vector((1.0, -1.4, 0.1)) - Vector(sun.location)
sun.rotation_euler = _aim.normalized().to_track_quat('-Z', 'Y').to_euler()
C_LIGHT.objects.link(sun)

# 3) 微水泥墙面：大尺度云斑(颜色) + 双频颗粒(凹凸)
def plaster_mat(name, base):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.94
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-1100, 0)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.location = (-900, 0)
    n1 = nt.nodes.new("ShaderNodeTexNoise"); n1.location = (-660, 140)
    n1.inputs["Scale"].default_value = 2.4
    n1.inputs["Detail"].default_value = 8.0
    n1.inputs["Roughness"].default_value = 0.62
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (-440, 140)
    ramp.color_ramp.elements[0].color = (*(c * 0.80 for c in base), 1)
    ramp.color_ramp.elements[1].color = (*(min(1.0, c * 1.16) for c in base), 1)
    n2 = nt.nodes.new("ShaderNodeTexNoise"); n2.location = (-660, -200)
    n2.inputs["Scale"].default_value = 240.0
    n2.inputs["Detail"].default_value = 6.0
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.location = (-320, -200)
    bmp.inputs["Strength"].default_value = 0.38
    bmp.inputs["Distance"].default_value = 0.004
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n1.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], n2.inputs["Vector"])
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(n2.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m

M_WALL2 = plaster_mat("Wall_Plaster", (0.47, 0.415, 0.355))
for ob in C_HOME.objects:
    if ob.name == "Wall" or ob.name.startswith("LeftWall"):
        if ob.data.materials:
            ob.data.materials[0] = M_WALL2

# 4) 木地板：波纹板条(带扰动) + 细木纹颗粒 + 凹凸
def wood_floor_mat():
    m = bpy.data.materials.new("Floor_Wood")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.52
    tc = nt.nodes.new("ShaderNodeTexCoord"); tc.location = (-1100, 0)
    mp = nt.nodes.new("ShaderNodeMapping"); mp.location = (-900, 0)
    nd = nt.nodes.new("ShaderNodeTexNoise"); nd.location = (-700, -160)
    nd.inputs["Scale"].default_value = 5.5
    nd.inputs["Detail"].default_value = 6.0
    wave = nt.nodes.new("ShaderNodeTexWave"); wave.location = (-700, 120)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    wave.inputs["Scale"].default_value = 3.2        # 板宽约 0.3m
    wave.inputs["Distortion"].default_value = 4.5
    wave.inputs["Detail"].default_value = 3.0
    nt.links.new(nd.outputs["Fac"], wave.inputs["Distortion"])
    ramp = nt.nodes.new("ShaderNodeValToRGB"); ramp.location = (-460, 120)
    ramp.color_ramp.interpolation = "B_SPLINE"
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.078, 0.045, 0.027, 1)
    ramp.color_ramp.elements[1].position = 0.75
    ramp.color_ramp.elements[1].color = (0.165, 0.104, 0.063, 1)
    grain = nt.nodes.new("ShaderNodeTexNoise"); grain.location = (-700, -420)
    grain.inputs["Scale"].default_value = 420.0
    grain.inputs["Detail"].default_value = 8.0
    gmix = nt.nodes.new("ShaderNodeMixRGB"); gmix.location = (-240, 120)
    gmix.blend_type = "MULTIPLY"
    gmix.inputs["Fac"].default_value = 0.22
    bmp = nt.nodes.new("ShaderNodeBump"); bmp.location = (-240, -300)
    bmp.inputs["Strength"].default_value = 0.16
    bmp.inputs["Distance"].default_value = 0.0022
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], wave.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], grain.inputs["Vector"])
    nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], gmix.inputs["Color1"])
    nt.links.new(grain.outputs["Fac"], gmix.inputs["Color2"])
    nt.links.new(gmix.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(grain.outputs["Fac"], bmp.inputs["Height"])
    nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m

floor_ob = bpy.data.objects["Floor"]
floor_ob.data.materials[0] = wood_floor_mat()

# 5) 织物织纹加密（亚麻/棉/羊毛各自频率）
def tune_fabric(mat, scale, bump):
    for nd in mat.node_tree.nodes:
        if nd.type == "TEX_NOISE":
            nd.inputs["Scale"].default_value = scale
        if nd.type == "BUMP":
            nd.inputs["Strength"].default_value = bump
            nd.inputs["Distance"].default_value = 0.0022

tune_fabric(M_DUVET, 520, 0.95)
tune_fabric(M_SHEET, 560, 0.75)
tune_fabric(M_PILLOW, 560, 0.85)
tune_fabric(M_RUG, 240, 1.5)
tune_fabric(M_TERRA, 420, 1.0)
tune_fabric(M_OLIVE, 420, 1.0)
tune_fabric(G["M_MATTRESS"], 470, 0.7)

# 6) 灯光再平衡：压环境、让夕阳主导
for lname, energy, color in (("Key_Window", 260, (1.0, 0.80, 0.62)),
                             ("Fill_Cool", 40, None),
                             ("Rim_Warm", 80, None)):
    ob = bpy.data.objects.get(lname)
    if ob:
        ob.data.energy = energy
        if color:
            ob.data.color = color
gb = M_GLOW.node_tree.nodes["Principled BSDF"]
gb.inputs["Emission Strength"].default_value = 7.0
gb.inputs["Emission Color"].default_value = (1.0, 0.60, 0.34, 1)
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.15, 0.125, 0.105, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.18

# ---------------------------------------------------------------- 相机 + 景深
def camera(name, loc, aim, lens, fstop, focus, res):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    C_CAM.objects.link(ob)
    d = Vector(aim) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    ob["res"] = res
    ob["fstop"] = fstop
    ob["focus"] = focus
    return ob


SHOTS = [
    ("01_hero_warm", camera("Cam_Hero", (2.78, -3.38, 1.58), (0, 0.14, 0.52), 55, 2.8,
                            (0, 0.05, 0.55), (1500, 1000))),
    ("02_corner_soft", camera("Cam_Corner", (-2.35, -2.55, 0.98), (0.05, -0.10, 0.48), 68, 2.4,
                              (0, 0.10, 0.55), (1500, 1000))),
    ("03_vertical_top", camera("Cam_Vert", (1.72, -1.92, 1.86), (0, 0.36, 0.54), 55, 2.2,
                              (0, 0.40, 0.60), (1150, 1450))),
    ("04_detail_pillow", camera("Cam_Detail", (1.05, -1.05, 1.02), (0, 0.42, 0.66), 58, 2.2,
                               (0, 0.48, 0.66), (1150, 1450))),
]

for name, ob in SHOTS:
    cd = ob.data
    cd.dof.use_dof = True
    cd.dof.aperture_fstop = ob["fstop"]
    emp = bpy.data.objects.new(f"Focus_{name}", None)
    emp.location = ob["focus"]
    C_CAM.objects.link(emp)
    cd.dof.focus_object = emp

# ---------------------------------------------------------------- 渲染设置
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 72
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.caustics_reflective = False
scene.cycles.caustics_refractive = False
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.exposure = 0.45

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "flexispot_s5_cozy.blend"))
print("[saved] flexispot_s5_cozy.blend")

# ---------------------------------------------------------------- 出图
def render_shot(name, cam, res, samples=72):
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.cycles.samples = samples
    scene.render.filepath = os.path.join(OUT, name + ".png")
    bpy.ops.render.render(write_still=True)
    print("[render]", name)


if TEST:
    render_shot("test_" + SHOTS[0][0], SHOTS[0][1], (760, 500), 24)
else:
    for name, cam in SHOTS:
        render_shot(name, cam, cam["res"])
