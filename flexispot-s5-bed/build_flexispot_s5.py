# -*- coding: utf-8 -*-
"""
FlexiSpot 电动可调床架（Adjustable Bed Base S5）基础建模脚本
------------------------------------------------------------
运行方式（无界面）：
    "D:/Blender/blender.exe" -b -P build_flexispot_s5.py

设计要点
1. 1 BU = 1 米，全部尺寸来自 PARAMS（毫米制换算），改参数即可换尺寸（Twin XL / Full / Queen / King）。
2. 三个可动分段：头段(Head) / 中段(Fixed) / 脚段(Foot)，各自独立对象，绕 X 轴的真实铰点旋转。
   - 头段 0~60°、脚段 0~45°，零重力预设 = 头 15° + 腿 35°（官方规格）。
3. 结构件按真实构造拆分：6 条方管腿（0/3/6/9" 可调）、边梁、横梁、床板、铰链、防滑挡板、
   控制盒、床下 LED 氛围灯，均单独命名，方便后续细化 / 绑定 / 出工程图。
"""

import bpy
import math
import os
from mathutils import Vector

# ----------------------------------------------------------------------------
# 0. 路径与参数
# ----------------------------------------------------------------------------
ROOT = os.path.dirname(os.path.abspath(__file__))
RENDERS = os.path.join(ROOT, "renders")
os.makedirs(RENDERS, exist_ok=True)

MM = 0.001

PARAMS = {
    # ---- 外形（Queen：60" x 80"）----
    "W": 1524 * MM,          # 宽度 X
    "L": 2032 * MM,          # 长度 Y（+Y 为床头方向）
    # ---- 高度 ----
    "LEG_H": 152 * MM,       # 腿高：3"/6"/9" 三档，此处取 6"
    "FRAME_H": 100 * MM,     # 钢架高度
    "DECK_T": 16 * MM,       # 床板厚度
    "MAT_T": 254 * MM,       # 床垫厚度 10"
    # ---- 分段位置（自床尾向床头量）----
    "FOOT_SEC": 616 * MM,    # 脚段长度
    "MID_SEC": 680 * MM,     # 中段长度
    "HEAD_SEC": 636 * MM,    # 头段长度
    # ---- 细节 ----
    "LEG_SIZE": 50 * MM,     # 方管腿截面
    "LEG_INSET_X": 100 * MM,
    "LEG_INSET_Y": 120 * MM,
    "GAP": 4 * MM,           # 分段缝隙（床垫折痕）
}

W = PARAMS["W"]
L = PARAMS["L"]
LEG_H = PARAMS["LEG_H"]
FRAME_H = PARAMS["FRAME_H"]
DECK_T = PARAMS["DECK_T"]
MAT_T = PARAMS["MAT_T"]

DECK_TOP = LEG_H + FRAME_H                  # 床板上表面 z
MAT_TOP = DECK_TOP + MAT_T                  # 床垫上表面 z
Y_FOOT_END = -L / 2
Y_HEAD_END = L / 2
Y_HINGE_FOOT = Y_FOOT_END + PARAMS["FOOT_SEC"]     # 脚段铰点
Y_HINGE_HEAD = Y_HEAD_END - PARAMS["HEAD_SEC"]     # 头段铰点

# ----------------------------------------------------------------------------
# 1. 清场
# ----------------------------------------------------------------------------
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "MILLIMETERS"
scene.unit_settings.scale_length = 1.0


def new_coll(name, parent=None):
    c = bpy.data.collections.new(name)
    (parent or scene.collection).children.link(c)
    return c


C_MODEL = new_coll("FlexiSpot_S5")
C_FRAME = new_coll("01_Frame", C_MODEL)
C_DECK = new_coll("02_Deck", C_MODEL)
C_MAT = new_coll("03_Mattress", C_MODEL)
C_DETAIL = new_coll("04_Details", C_MODEL)
C_STUDIO = new_coll("Studio")

# ----------------------------------------------------------------------------
# 2. 材质
# ----------------------------------------------------------------------------
def mat_pbr(name, color, metallic=0.0, rough=0.5, emission=None, strength=0.0, bump=0.0, sheen=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    if sheen and "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = sheen
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    if bump > 0:
        noise = nt.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 260.0
        noise.inputs["Detail"].default_value = 6.0
        noise.location = (-600, -200)
        bmp = nt.nodes.new("ShaderNodeBump")
        bmp.inputs["Strength"].default_value = bump
        bmp.inputs["Distance"].default_value = 0.0015
        bmp.location = (-300, -200)
        nt.links.new(noise.outputs["Fac"], bmp.inputs["Height"])
        nt.links.new(bmp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


M_STEEL = mat_pbr("Steel_BlackPowder", (0.030, 0.032, 0.036), metallic=0.55, rough=0.48)
M_STEEL_DK = mat_pbr("Steel_Shadow", (0.018, 0.019, 0.021), metallic=0.7, rough=0.55)
M_DECK = mat_pbr("Deck_Board", (0.085, 0.088, 0.095), metallic=0.2, rough=0.72, bump=0.25)
M_RUBBER = mat_pbr("Rubber_Foot", (0.014, 0.014, 0.016), metallic=0.0, rough=0.85)
M_MATTRESS = mat_pbr("Mattress_Knit", (0.855, 0.840, 0.815), rough=0.92, bump=0.35, sheen=0.25)
M_MAT_SEAM = mat_pbr("Mattress_Seam", (0.700, 0.685, 0.660), rough=0.95, bump=0.3)
M_LOGO = mat_pbr("Logo_Ink", (0.55, 0.56, 0.58), metallic=0.6, rough=0.4)
M_LED = mat_pbr("Underbed_LED", (0.9, 0.8, 0.7), rough=0.4,
                emission=(1.0, 0.72, 0.42), strength=6.0)
M_FLOOR = mat_pbr("Studio_Floor", (0.60, 0.585, 0.565), rough=0.62)

# ----------------------------------------------------------------------------
# 3. 基础几何工具
# ----------------------------------------------------------------------------
def _finish(ob, mat, coll, bevel, seg):
    if bevel > 0:
        md = ob.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = seg
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(40)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=md.name)
    ob.data.materials.append(mat)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    coll.objects.link(ob)
    return ob


def box(name, size, loc, mat, coll, bevel=0.003, seg=2, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if rot:
        ob.rotation_euler = rot
    return _finish(ob, mat, coll, bevel, seg)


def cyl(name, radius, depth, loc, mat, coll, axis="X", verts=24, bevel=0.0):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    ob = bpy.context.object
    ob.name = name
    if axis == "X":
        ob.rotation_euler = (0, math.radians(90), 0)
    elif axis == "Y":
        ob.rotation_euler = (math.radians(90), 0, 0)
    return _finish(ob, mat, coll, bevel, 2)


# ----------------------------------------------------------------------------
# 4. 钢架（固定部分）
# ----------------------------------------------------------------------------
HEAD_OBJS, FOOT_OBJS = [], []       # 可动件登记表

frame_z = LEG_H + FRAME_H / 2

# 4.1 六条腿
leg_x = W / 2 - PARAMS["LEG_INSET_X"]
leg_y = L / 2 - PARAMS["LEG_INSET_Y"]
leg_pos = [(-leg_x, -leg_y), (leg_x, -leg_y), (-leg_x, leg_y), (leg_x, leg_y),
           (-leg_x, 0.0), (leg_x, 0.0)]
ls = PARAMS["LEG_SIZE"]
for i, (lx, ly) in enumerate(leg_pos):
    box(f"Leg_{i+1}_Tube", (ls, ls, LEG_H - 22 * MM), (lx, ly, (LEG_H - 22 * MM) / 2 + 22 * MM),
        M_STEEL, C_FRAME, bevel=0.004)
    box(f"Leg_{i+1}_Sleeve", (ls + 18 * MM, ls + 18 * MM, 62 * MM),
        (lx, ly, LEG_H - 42 * MM), M_STEEL_DK, C_FRAME, bevel=0.005)
    box(f"Leg_{i+1}_Pad", (ls + 30 * MM, ls + 30 * MM, 22 * MM),
        (lx, ly, 11 * MM), M_RUBBER, C_FRAME, bevel=0.008, seg=3)
    box(f"Leg_{i+1}_Bracket", (ls + 46 * MM, ls + 46 * MM, 12 * MM),
        (lx, ly, LEG_H + 6 * MM), M_STEEL, C_FRAME, bevel=0.004)

# 4.2 边梁 / 端梁
rail = 70 * MM
box("Rail_Left", (rail, L - 60 * MM, FRAME_H), (-(W / 2 - rail / 2), 0, frame_z),
    M_STEEL, C_FRAME, bevel=0.006)
box("Rail_Right", (rail, L - 60 * MM, FRAME_H), (W / 2 - rail / 2, 0, frame_z),
    M_STEEL, C_FRAME, bevel=0.006)
box("Rail_Head", (W - 2 * rail, rail, FRAME_H), (0, L / 2 - rail / 2, frame_z),
    M_STEEL, C_FRAME, bevel=0.006)
box("Rail_Foot", (W - 2 * rail, rail, FRAME_H), (0, -L / 2 + rail / 2, frame_z),
    M_STEEL, C_FRAME, bevel=0.006)

# 4.3 横梁（4 道）
for i, cy in enumerate([-0.72, -0.30, 0.28, 0.70]):
    box(f"CrossBeam_{i+1}", (W - 2 * rail, 56 * MM, FRAME_H - 24 * MM),
        (0, cy, frame_z - 6 * MM), M_STEEL_DK, C_FRAME, bevel=0.004)

# 4.4 控制盒 / 电源
box("ControlBox", (300 * MM, 180 * MM, 74 * MM), (60 * MM, 90 * MM, LEG_H + 74 * MM / 2 + 8 * MM),
    M_STEEL_DK, C_DETAIL, bevel=0.006)
box("PowerUnit", (120 * MM, 160 * MM, 44 * MM), (-(W / 2 - 300 * MM), Y_FOOT_END + 320 * MM,
    LEG_H + 30 * MM), M_STEEL_DK, C_DETAIL, bevel=0.005)

# 4.5 床下 LED 灯带
led_z = LEG_H + 3 * MM
for sx, nm in ((-1, "L"), (1, "R")):
    box(f"LED_{nm}", (14 * MM, L - 260 * MM, 6 * MM), (sx * (W / 2 - 34 * MM), 0, led_z),
        M_LED, C_DETAIL, bevel=0.002, seg=1)

# ----------------------------------------------------------------------------
# 5. 床板三分段 + 铰链
# ----------------------------------------------------------------------------
deck_w = W - 2 * rail - 12 * MM
deck_z = DECK_TOP - DECK_T / 2

secs = [
    ("Foot", Y_FOOT_END + 30 * MM, Y_HINGE_FOOT, FOOT_OBJS),
    ("Mid", Y_HINGE_FOOT, Y_HINGE_HEAD, []),
    ("Head", Y_HINGE_HEAD, Y_HEAD_END - 30 * MM, HEAD_OBJS),
]
for name, y0, y1, bucket in secs:
    cy = (y0 + y1) / 2
    ob = box(f"Deck_{name}", (deck_w, (y1 - y0) - 3 * MM, DECK_T), (0, cy, deck_z),
             M_DECK, C_DECK, bevel=0.003)
    if bucket is not None and name != "Mid":
        bucket.append(ob)

# 5.1 铰链：横贯床宽的两根圆管 + 中间合页块
for i, hy in enumerate((Y_HINGE_FOOT, Y_HINGE_HEAD)):
    hg = cyl(f"Hinge_{i+1}_Rod", 16 * MM, deck_w, (0, hy, DECK_TOP - DECK_T / 2), M_STEEL, C_DECK)
    (FOOT_OBJS if i == 0 else HEAD_OBJS).append(hg)
    for j, hx in enumerate((-deck_w / 2 + 60 * MM, 0.0, deck_w / 2 - 60 * MM)):
        blk = box(f"Hinge_{i+1}_Block_{j+1}", (90 * MM, 90 * MM, DECK_T + 16 * MM),
                  (hx, hy, DECK_TOP - DECK_T / 2), M_STEEL, C_DECK, bevel=0.006)
        (FOOT_OBJS if i == 0 else HEAD_OBJS).append(blk)

# ----------------------------------------------------------------------------
# 6. 床垫（整体网格 + 程序化弯折，真实还原可调床的连续形变）
# ----------------------------------------------------------------------------
import bmesh

mat_w = W - 10 * MM
MAT_MID_Z = DECK_TOP + MAT_T / 2
BEND_R = 100 * MM          # 折弯过渡区半弧长
MAT_SEG = 96               # 长度方向采样段数


def _rounded_rect(w, t, r, n=6):
    """圆角矩形截面点列 (x, z)，用于放样出带圆角的床垫"""
    pts = []
    hw, ht = w / 2 - r, t / 2 - r
    for cx, cz, a0 in ((hw, ht, 0.0), (-hw, ht, 90.0), (-hw, -ht, 180.0), (hw, -ht, 270.0)):
        for i in range(n + 1):
            a = math.radians(a0 + 90.0 * i / n)
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def build_mattress():
    pts = _rounded_rect(mat_w, MAT_T, 34 * MM)
    bm = bmesh.new()
    rows = []
    for i in range(MAT_SEG + 1):
        y = -L / 2 + L * i / MAT_SEG
        rows.append([bm.verts.new((x, y, MAT_MID_Z + zl)) for x, zl in pts])
    m = len(pts)
    for i in range(MAT_SEG):
        r0, r1 = rows[i], rows[i + 1]
        for j in range(m):
            j2 = (j + 1) % m
            bm.faces.new((r0[j], r0[j2], r1[j2], r1[j]))
    bm.faces.new(list(reversed(rows[0])))          # 床尾端面
    bm.faces.new(rows[-1])                         # 床头端面
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("Mattress")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("Mattress", me)
    C_MAT.objects.link(ob)
    me.materials.append(M_MATTRESS)
    global MAT_VFLAT
    MAT_VFLAT = [(v.co.x, v.co.y, v.co.z - MAT_MID_Z) for v in me.vertices]
    return ob


def _bend_angle(y, th_head, th_foot):
    """平放纵坐标 y 处的弯折角（弧度），头段上抬为正；铰点两侧 BEND_R 内平滑过渡。
    头段在头铰点外侧 (y > hy)，脚段在脚铰点外侧 (y < hy)。"""
    th = 0.0
    for hy, ang, side in ((Y_HINGE_HEAD, th_head, 1.0), (Y_HINGE_FOOT, -th_foot, -1.0)):
        d = (y - hy) * side               # >0 表示处于该铰点的外侧分段
        if d > BEND_R:
            th += ang
        elif d > -BEND_R:
            s = (d + BEND_R) / (2 * BEND_R)
            th += ang * (s * s * (3 - 2 * s))      # smoothstep
    return th


def _arc_table(th_head, th_foot, n=192):
    """沿床长对弯曲角积分，返回各采样站 (Y, Z, theta)。
    以中段（固定段）为锚：中段中线保持在 MAT_MID_Z / Y=0，两端自然抬起。"""
    ds = L / n
    Y, Z = -L / 2, MAT_MID_Z
    tab = [(Y, Z, _bend_angle(-L / 2, th_head, th_foot))]
    for i in range(n):
        th = _bend_angle(-L / 2 + (i + 0.5) * ds, th_head, th_foot)
        Y += math.cos(th) * ds
        Z += math.sin(th) * ds
        tab.append((Y, Z, th))
    oy, oz = tab[n // 2][0], tab[n // 2][1]
    return [(y - oy, z - oz + MAT_MID_Z, t) for y, z, t in tab]


MAT_OBJ = build_mattress()


def bend_mattress(th_head, th_foot):
    """按零重力 / 躺平角度对床垫做整体弯曲变形"""
    tab = _arc_table(th_head, th_foot)
    n = len(tab) - 1
    me = MAT_OBJ.data
    for v, (x, y0, zl) in zip(me.vertices, MAT_VFLAT):
        f = (y0 + L / 2) / L * n
        i0 = min(int(f), n - 1)
        fr = f - i0
        Y0, Z0, t0 = tab[i0]
        Y1, Z1, t1 = tab[i0 + 1]
        Yv = Y0 + (Y1 - Y0) * fr
        Zv = Z0 + (Z1 - Z0) * fr
        th = t0 + (t1 - t0) * fr
        ny, nz = -math.sin(th), math.cos(th)
        v.co = (x, Yv + zl * ny, Zv + zl * nz)
    me.update()

# ----------------------------------------------------------------------------
# 7. 床尾防滑挡板 + Logo
# ----------------------------------------------------------------------------
for i, bx in enumerate((-mat_w / 2 + 70 * MM, mat_w / 2 - 70 * MM)):
    box(f"Retainer_Post_{i+1}", (34 * MM, 34 * MM, 120 * MM),
        (bx, Y_FOOT_END + 44 * MM, DECK_TOP + 60 * MM), M_STEEL, C_DETAIL, bevel=0.005)
box("Retainer_Bar", (mat_w - 60 * MM, 30 * MM, 30 * MM),
    (0, Y_FOOT_END + 44 * MM, DECK_TOP + 120 * MM), M_STEEL, C_DETAIL, bevel=0.008, seg=3)

# Logo：床尾端梁上的丝印
bpy.ops.object.text_add(location=(0, Y_FOOT_END - 2 * MM, LEG_H + FRAME_H * 0.52))
logo = bpy.context.object
logo.name = "Logo_FlexiSpot"
logo.data.body = "FlexiSpot"
logo.data.size = 34 * MM
logo.data.align_x = "CENTER"
logo.data.align_y = "CENTER"
logo.data.extrude = 0.4 * MM
logo.rotation_euler = (math.radians(90), 0, 0)
bpy.ops.object.convert(target="MESH")
logo.data.materials.append(M_LOGO)
for c in list(logo.users_collection):
    c.objects.unlink(logo)
C_DETAIL.objects.link(logo)

# ----------------------------------------------------------------------------
# 8. 姿态控制
# ----------------------------------------------------------------------------
FLAT_LOC = {}                       # 平放位姿记录（懒登记：location + rotation）


def _reg(ob):
    if ob.name not in FLAT_LOC:
        FLAT_LOC[ob.name] = (ob.location.copy(), ob.rotation_euler.copy())


def pose(head_deg=0.0, foot_deg=0.0):
    """绕各自铰点旋转头段 / 脚段（含床垫与铰链件）"""
    for objs, pivot_y, ang in ((HEAD_OBJS, Y_HINGE_HEAD, head_deg),
                               (FOOT_OBJS, Y_HINGE_FOOT, -foot_deg)):
        a = math.radians(ang)
        ca, sa = math.cos(a), math.sin(a)
        pz = DECK_TOP - DECK_T / 2
        for ob in objs:
            _reg(ob)
            loc0, rot0 = FLAT_LOC[ob.name]
            dy, dz = loc0.y - pivot_y, loc0.z - pz
            ob.location = (loc0.x, pivot_y + dy * ca - dz * sa, pz + dy * sa + dz * ca)
            # 方盒类零件（平放时无旋转）随段转动；铰链圆管等自带旋转的件只平移
            if abs(rot0.y) < 0.01 and abs(rot0.z) < 0.01:
                ob.rotation_euler = (rot0.x + a, 0, 0)
            else:
                ob.rotation_euler = rot0
    # 床垫整体弯曲
    bend_mattress(math.radians(head_deg), math.radians(foot_deg))
    bpy.context.view_layer.update()


# ----------------------------------------------------------------------------
# 9. 影棚：地面 / 世界 / 灯光
# ----------------------------------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0))
floor = bpy.context.object
floor.name = "Studio_Floor"
floor.data.materials.append(M_FLOOR)
for c in list(floor.users_collection):
    c.objects.unlink(floor)
C_STUDIO.objects.link(floor)

world = bpy.data.worlds.new("Studio")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.30, 0.305, 0.315, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.72


def area_light(name, loc, size, energy, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = "RECTANGLE"
    ld.size = size[0]
    ld.size_y = size[1]
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    ob.location = loc
    C_STUDIO.objects.link(ob)
    d = Vector((0, 0, 0.42)) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


area_light("Key", (-2.3, 1.9, 3.0), (2.6, 2.0), 900, (1.0, 0.97, 0.93))
area_light("Fill", (2.9, -1.4, 1.9), (3.0, 2.4), 320, (0.93, 0.96, 1.0))
area_light("Rim", (0.6, -3.2, 2.6), (2.0, 1.4), 420, (1.0, 0.98, 0.95))
area_light("UnderFill", (0.0, -3.6, 0.30), (3.4, 1.2), 260, (1.0, 0.98, 0.95))

# ----------------------------------------------------------------------------
# 10. 相机
# ----------------------------------------------------------------------------
def camera(name, loc, target=(0, 0, 0.30), lens=58.0, ortho=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    if ortho:
        cd.type = "ORTHO"
        cd.ortho_scale = ortho
    ob = bpy.data.objects.new(name, cd)
    ob.location = loc
    C_STUDIO.objects.link(ob)
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return ob


CAMS = {
    "hero": camera("Cam_Hero", (2.85, -3.35, 1.70), (0, -0.04, 0.30), lens=56),
    "hero_pose": camera("Cam_HeroPose", (2.85, -3.35, 1.85), (0, -0.04, 0.42), lens=56),
    "side": camera("Cam_Side", (4.6, 0.0, 0.55), (0, 0, 0.46), ortho=2.55),
    "front": camera("Cam_Front", (0.0, -5.0, 0.62), (0, 0, 0.46), ortho=1.95),
    "top": camera("Cam_Top", (0, 0, 5.0), (0, 0, 0), ortho=2.45),
}

# ----------------------------------------------------------------------------
# 11. 渲染设置
# ----------------------------------------------------------------------------
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 96
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 6
scene.render.film_transparent = False
scene.render.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Base Contrast" if "AgX - Base Contrast" in \
    [i.identifier for i in scene.view_settings.bl_rna.properties["look"].enum_items] else "None"


def render(fname, cam, res=(1600, 1100), samples=96):
    scene.camera = CAMS[cam]
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    # 俯视图隐藏床垫，直接展示床板 / 铰链 / 腿位布局
    MAT_OBJ.hide_render = (cam == "top")
    scene.render.filepath = os.path.join(RENDERS, fname)
    bpy.ops.render.render(write_still=True)
    MAT_OBJ.hide_render = False
    print("[render]", fname)


# ----------------------------------------------------------------------------
# 12. 出图
# ----------------------------------------------------------------------------
QUICK = os.environ.get("QUICK") == "1"     # QUICK=1 时只出零重力侧视图草稿，快速验证姿态
NO_RENDER = os.environ.get("NO_RENDER") == "1"   # NO_RENDER=1 时只建模、不渲染不保存（供海报场景复用）

if NO_RENDER:
    print("[skip] NO_RENDER=1：仅构建模型，跳过渲染与保存")
elif QUICK:
    pose(15, 35)
    render("06_side_zero_gravity.png", "side", (900, 390), samples=24)
else:
    pose(0, 0)
    render("01_hero_flat.png", "hero", (1600, 1100))
    render("02_ortho_front_flat.png", "front", (1500, 800))
    render("03_ortho_side_flat.png", "side", (1800, 780))
    render("04_ortho_top_flat.png", "top", (1200, 1500))

    pose(15, 35)          # 零重力预设
    render("05_hero_zero_gravity.png", "hero_pose", (1600, 1100))
    render("06_side_zero_gravity.png", "side", (1800, 780))

    pose(45, 0)           # 头段半躺，检查铰链
    render("07_head_45deg.png", "hero_pose", (1400, 1000))

# 回到平放姿态再保存
if not NO_RENDER:
    pose(0, 0)
    blend_path = os.path.join(ROOT, "flexispot_s5_base.blend")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    print("[saved]", blend_path)

# 统计
import bpy as _b
n_tri = 0
n_obj = 0
for o in _b.data.objects:
    if o.type == "MESH" and any(c.name[:3] in ("01_", "02_", "03_", "04_") for c in o.users_collection):
        o.data.calc_loop_triangles()
        n_tri += len(o.data.loop_triangles)
        n_obj += 1
print("[stats] model objects: %d, triangles: %d" % (n_obj, n_tri))
