# -*- coding: utf-8 -*-
"""
FlexiSpot · 一镜到底的开放大宅（三个区，单机位一次拍全）
用法:
  "D:/Blender/blender.exe" --background --python build_flexispot_home.py

设计逻辑：
  ① 场地 16.4 × 20.7 m ≈ 339 ㎡（保留上一版"减半"的尺度），顶棚 + 五道横梁做出室内感
  ② **没有一个到顶的内墙**：分区靠 1.15 m 电视矮墙、矮边柜、软包床头板、地板材质变化完成，
     所以站在西南角的 hero 机位（21mm / 1.88 m 高）能一次拍到全部三个区
  ③ 三区沿对角线由近及远：客厅（近）→ 卧室（中）→ 工作 · 健身（远），
     前景沙发、中景床、远景书桌与走步机形成三层景深
  ④ 家具朝向全部打散（rz 从 -155° 到 +252°），不朝一个方向
  ⑤ 氛围：傍晚斜阳 18° 从西南打进窗、室内暖光补光、黄昏渐变天光、轻景深 + 微光晕
"""
import bpy, math, os

HERE = os.path.dirname(os.path.abspath(__file__)) if "__file__" in globals() else os.getcwd()

S = 1.0                 # 本版按真实米制设计，不做整体缩放
WALL_H = 5.60           # 层高（HTML 场地 2.8 m × 2）
WALL_T = 0.12
STRUCT_PREFIX = ('地面',)   # 无需缩放的静态构筑物

def _struct(name):
    return any(name.startswith(p) for p in STRUCT_PREFIX)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

# ================================================================ 材质：程序化真实纹理
_mats = {}

def _srgb(hexcol):
    """hex -> 线性 RGB。Blender 的颜色插槽是线性空间，直接塞 sRGB 数值会整场发灰。"""
    r, g, b = (int(hexcol[1:3], 16)/255, int(hexcol[3:5], 16)/255, int(hexcol[5:7], 16)/255)
    f = lambda c: c/12.92 if c <= 0.04045 else ((c + 0.055)/1.055)**2.4
    return (f(r), f(g), f(b), 1.0)

def _tint(col, k):
    """在线性空间提亮/压暗一个颜色"""
    return (col[0]*k, col[1]*k, col[2]*k, 1.0)

def _N(nt, typ, loc=(0, 0)):
    n = nt.nodes.new(typ)
    n.location = loc
    return n

def _I(node, name, v):
    try:
        node.inputs[name].default_value = v
    except Exception:
        pass

def _build_material(name, hexcol, rough, emit, kind, scale):
    """按 kind 生成节点图：木 / 布 / 皮 / 金属 / 漆面 / 地毯 / 水磨石 / 混凝土 / 玻璃 / 屏幕 / 纸"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    out = nt.nodes['Material Output']
    bsdf = _N(nt, 'ShaderNodeBsdfPrincipled', (-300, 0))
    nt.links.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
    base = _srgb(hexcol)

    # 世界坐标（跨物体尺度一致，纹理不会随模型大小被拉伸）
    geo = _N(nt, 'ShaderNodeNewGeometry', (-1400, 0))
    mp = _N(nt, 'ShaderNodeMapping', (-1200, 0))
    _I(mp, 'Scale', (scale, scale, scale))
    nt.links.new(geo.outputs['Position'], mp.inputs['Vector'])
    V = mp.outputs['Vector']

    _I(bsdf, 'Roughness', rough)
    _I(bsdf, 'Base Color', base)
    if emit > 0:
        _I(bsdf, 'Emission Color', base)
        _I(bsdf, 'Emission Strength', emit)

    height = None          # 供 Bump 使用的高度输出
    h_str, h_dist = 0.0, 0.02

    if kind == 'wood':
        # 沿 X 拉伸的噪声 = 木纹条痕（比 Wave 条纹抗锯齿，不会出摩尔纹）
        mp2 = _N(nt, 'ShaderNodeMapping', (-1150, -320))
        _I(mp2, 'Scale', (0.32, 2.4, 2.4))
        nt.links.new(geo.outputs['Position'], mp2.inputs['Vector'])
        nz2 = _N(nt, 'ShaderNodeTexNoise', (-960, -320))
        _I(nz2, 'Scale', 24.0)
        _I(nz2, 'Detail', 6.0)
        _I(nz2, 'Roughness', 0.62)
        nt.links.new(mp2.outputs['Vector'], nz2.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-700, 120))
        ramp.color_ramp.elements[0].position = 0.38
        ramp.color_ramp.elements[0].color = _tint(base, 0.80)
        ramp.color_ramp.elements[1].position = 0.66
        ramp.color_ramp.elements[1].color = _tint(base, 1.10)
        nt.links.new(nz2.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        _I(bsdf, 'Roughness', max(rough, 0.5))
        _I(bsdf, 'Specular IOR Level', 0.3)
        nz = _N(nt, 'ShaderNodeTexNoise', (-960, -560))
        _I(nz, 'Scale', 90.0 * scale)
        _I(nz, 'Detail', 8.0)
        _I(nz, 'Roughness', 0.7)
        nt.links.new(V, nz.inputs['Vector'])
        height = nz.outputs['Fac']
        h_str, h_dist = 0.10, 0.004

    elif kind == 'fabric':
        # 亚麻粗纺：底色柔和色变 + 经纬双向拉伸噪声叠加出编织凹凸
        nz = _N(nt, 'ShaderNodeTexNoise', (-1160, 260))
        _I(nz, 'Scale', 60.0 * scale)
        _I(nz, 'Detail', 5.0)
        nt.links.new(V, nz.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-940, 260))
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = _tint(base, 0.90)
        ramp.color_ramp.elements[1].position = 0.70
        ramp.color_ramp.elements[1].color = _tint(base, 1.07)
        nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        # 经纱（沿 Y 拉长）
        mpw1 = _N(nt, 'ShaderNodeMapping', (-1160, -80))
        _I(mpw1, 'Scale', (1.0, 5.0, 5.0))
        nt.links.new(V, mpw1.inputs['Vector'])
        w1 = _N(nt, 'ShaderNodeTexNoise', (-980, -80))
        _I(w1, 'Scale', 620.0 * scale)
        _I(w1, 'Detail', 2.0)
        nt.links.new(mpw1.outputs['Vector'], w1.inputs['Vector'])
        # 纬纱（沿 X 拉长）
        mpw2 = _N(nt, 'ShaderNodeMapping', (-1160, -320))
        _I(mpw2, 'Scale', (5.0, 1.0, 5.0))
        nt.links.new(V, mpw2.inputs['Vector'])
        w2 = _N(nt, 'ShaderNodeTexNoise', (-980, -320))
        _I(w2, 'Scale', 620.0 * scale)
        _I(w2, 'Detail', 2.0)
        nt.links.new(mpw2.outputs['Vector'], w2.inputs['Vector'])
        addw = _N(nt, 'ShaderNodeMath', (-760, -180))
        addw.operation = 'ADD'
        nt.links.new(w1.outputs['Fac'], addw.inputs[0])
        nt.links.new(w2.outputs['Fac'], addw.inputs[1])
        height = addw.outputs['Value']
        h_str, h_dist = 0.60, 0.003
        _I(bsdf, 'Sheen Weight', 0.62)
        _I(bsdf, 'Sheen Roughness', 0.3)
        _I(bsdf, 'Specular IOR Level', 0.18)

    elif kind == 'leather':
        vo = _N(nt, 'ShaderNodeTexVoronoi', (-980, -120))
        vo.feature = 'DISTANCE_TO_EDGE'
        _I(vo, 'Scale', 120.0 * scale)
        nt.links.new(V, vo.inputs['Vector'])
        height = vo.outputs['Distance']
        h_str, h_dist = 0.55, 0.003
        nz = _N(nt, 'ShaderNodeTexNoise', (-980, 200))
        _I(nz, 'Scale', 12.0)
        _I(nz, 'Detail', 4.0)
        nt.links.new(V, nz.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-700, 200))
        ramp.color_ramp.elements[0].position = 0.35
        ramp.color_ramp.elements[0].color = _tint(base, 0.82)
        ramp.color_ramp.elements[1].position = 0.75
        ramp.color_ramp.elements[1].color = _tint(base, 1.12)
        nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        _I(bsdf, 'Coat Weight', 0.15)
        _I(bsdf, 'Sheen Weight', 0.2)

    elif kind == 'metal':
        _I(bsdf, 'Metallic', 1.0)
        _I(bsdf, 'Roughness', min(rough, 0.42))
        nz = _N(nt, 'ShaderNodeTexNoise', (-980, -120))
        _I(nz, 'Scale', 900.0 * scale)
        _I(nz, 'Detail', 4.0)
        nt.links.new(V, nz.inputs['Vector'])
        height = nz.outputs['Fac']
        h_str, h_dist = 0.10, 0.002
        _I(bsdf, 'Anisotropic', 0.55)

    elif kind == 'carpet':
        # 黄麻编织：细条织纹（Wave）+ 绒点（Voronoi），完全哑光
        wv = _N(nt, 'ShaderNodeTexWave', (-1160, -80))
        wv.wave_type = 'BANDS'
        wv.bands_direction = 'DIAGONAL'
        _I(wv, 'Scale', 220.0 * scale)
        _I(wv, 'Distortion', 1.2)
        _I(wv, 'Detail', 1.0)
        nt.links.new(V, wv.inputs['Vector'])
        vo = _N(nt, 'ShaderNodeTexVoronoi', (-1160, -320))
        _I(vo, 'Scale', 300.0 * scale)
        nt.links.new(V, vo.inputs['Vector'])
        addh = _N(nt, 'ShaderNodeMath', (-900, -200))
        addh.operation = 'ADD'
        nt.links.new(wv.outputs['Fac'], addh.inputs[0])
        nt.links.new(vo.outputs['Distance'], addh.inputs[1])
        height = addh.outputs['Value']
        h_str, h_dist = 0.85, 0.006
        nz = _N(nt, 'ShaderNodeTexNoise', (-1160, 220))
        _I(nz, 'Scale', 55.0)
        _I(nz, 'Detail', 4.0)
        nt.links.new(V, nz.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-940, 220))
        ramp.color_ramp.elements[0].color = _tint(base, 0.90)
        ramp.color_ramp.elements[1].color = _tint(base, 1.08)
        nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        _I(bsdf, 'Roughness', 1.0)
        _I(bsdf, 'Sheen Weight', 0.32)
        _I(bsdf, 'Specular IOR Level', 0.1)

    elif kind == 'shag':
        # 长毛绒地毯：双尺度绒头凹凸（细密 Voronoi + 大团 Noise 变色）+ 强 Sheen
        v1 = _N(nt, 'ShaderNodeTexVoronoi', (-1160, -80))
        v1.feature = 'F1'
        _I(v1, 'Scale', 260.0 * scale)
        nt.links.new(V, v1.inputs['Vector'])
        v2 = _N(nt, 'ShaderNodeTexVoronoi', (-1160, -320))
        v2.feature = 'SMOOTH_F1'
        _I(v2, 'Scale', 110.0 * scale)
        nt.links.new(V, v2.inputs['Vector'])
        addf = _N(nt, 'ShaderNodeMath', (-940, -160))
        addf.operation = 'ADD'
        nt.links.new(v1.outputs['Distance'], addf.inputs[0])
        nt.links.new(v2.outputs['Distance'], addf.inputs[1])
        height = addf.outputs['Value']
        h_str, h_dist = 0.55, 0.005
        nz2 = _N(nt, 'ShaderNodeTexNoise', (-1160, 260))
        _I(nz2, 'Scale', 7.0)
        _I(nz2, 'Detail', 3.0)
        _I(nz2, 'Roughness', 0.6)
        nt.links.new(V, nz2.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-940, 260))
        ramp.color_ramp.elements[0].color = _tint(base, 0.94)
        ramp.color_ramp.elements[1].color = _tint(base, 1.07)
        nt.links.new(nz2.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        _I(bsdf, 'Roughness', 1.0)
        _I(bsdf, 'Sheen Weight', 0.55)
        _I(bsdf, 'Sheen Roughness', 0.28)
        _I(bsdf, 'Specular IOR Level', 0.05)

    elif kind == 'fur':
        # 绒毛发丝专用：均匀哑光、无凹凸，几何立绒负责质感
        _I(bsdf, 'Roughness', 1.0)
        _I(bsdf, 'Sheen Weight', 0.25)
        _I(bsdf, 'Specular IOR Level', 0.03)

    elif kind == 'stone':
        vo = _N(nt, 'ShaderNodeTexVoronoi', (-980, 160))
        _I(vo, 'Scale', 26.0 * scale)
        nt.links.new(V, vo.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-700, 160))
        ramp.color_ramp.elements[0].position = 0.18
        ramp.color_ramp.elements[0].color = _tint(base, 0.90)
        ramp.color_ramp.elements[1].position = 0.55
        ramp.color_ramp.elements[1].color = _tint(base, 1.14)
        nt.links.new(vo.outputs['Distance'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        height = vo.outputs['Distance']
        h_str, h_dist = 0.08, 0.004
        _I(bsdf, 'Roughness', 0.55)

    elif kind == 'concrete':
        nz = _N(nt, 'ShaderNodeTexNoise', (-980, 160))
        _I(nz, 'Scale', 22.0 * scale)
        _I(nz, 'Detail', 8.0)
        nt.links.new(V, nz.inputs['Vector'])
        ramp = _N(nt, 'ShaderNodeValToRGB', (-700, 160))
        ramp.color_ramp.elements[0].color = _tint(base, 0.88)
        ramp.color_ramp.elements[1].color = _tint(base, 1.10)
        nt.links.new(nz.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], bsdf.inputs['Base Color'])
        height = nz.outputs['Fac']
        h_str, h_dist = 0.12, 0.01

    elif kind == 'glass':
        _I(bsdf, 'Transmission Weight', 0.92)
        _I(bsdf, 'Roughness', 0.06)
        _I(bsdf, 'IOR', 1.45)
        _I(bsdf, 'Base Color', _tint(base, 1.6))

    elif kind == 'screen':
        em = _N(nt, 'ShaderNodeEmission', (-700, 160))
        em.inputs['Color'].default_value = (0.05, 0.36, 0.52, 1)
        _I(em, 'Strength', max(emit, 0.8))
        nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
        _I(bsdf, 'Roughness', 0.12)
        _I(bsdf, 'Base Color', (0.008, 0.010, 0.013, 1))

    elif kind == 'paper':
        nz = _N(nt, 'ShaderNodeTexNoise', (-980, -120))
        _I(nz, 'Scale', 700.0 * scale)
        _I(nz, 'Detail', 6.0)
        nt.links.new(V, nz.inputs['Vector'])
        height = nz.outputs['Fac']
        h_str, h_dist = 0.25, 0.002

    else:   # paint：微水泥 / 黏土墙——大尺度手工抹面色变 + 细颗粒（参考图墙面质感）
        nb = _N(nt, 'ShaderNodeTexNoise', (-1160, 160))
        _I(nb, 'Scale', 1.35)
        _I(nb, 'Detail', 5.0)
        _I(nb, 'Roughness', 0.55)
        nt.links.new(V, nb.inputs['Vector'])
        rb = _N(nt, 'ShaderNodeValToRGB', (-940, 160))
        rb.color_ramp.elements[0].position = 0.30
        rb.color_ramp.elements[0].color = _tint(base, 0.93)
        rb.color_ramp.elements[1].position = 0.72
        rb.color_ramp.elements[1].color = _tint(base, 1.05)
        nt.links.new(nb.outputs['Fac'], rb.inputs['Fac'])
        nt.links.new(rb.outputs['Color'], bsdf.inputs['Base Color'])
        nz = _N(nt, 'ShaderNodeTexNoise', (-980, -160))
        _I(nz, 'Scale', 130.0 * scale)
        _I(nz, 'Detail', 7.0)
        nt.links.new(V, nz.inputs['Vector'])
        height = nz.outputs['Fac']
        h_str, h_dist = 0.18, 0.005

    if height is not None and h_str > 0:
        bump = _N(nt, 'ShaderNodeBump', (-480, -220))
        _I(bump, 'Strength', h_str)
        _I(bump, 'Distance', h_dist)
        nt.links.new(height, bump.inputs['Height'])
        nt.links.new(bump.outputs['Normal'], bsdf.inputs['Normal'])
    return m


def mat_for(hexcol, rough=0.85, emit=0.0, kind='paint', scale=1.0):
    key = (hexcol, round(rough, 2), round(emit, 2), kind, round(scale, 2))
    if key in _mats:
        return _mats[key]
    m = _build_material("m_%s_%s" % (kind, hexcol.strip('#')), hexcol, rough, emit, kind, scale)
    _mats[key] = m
    return m


def _apply_scale(ob):
    """把缩放烘进网格，这样倒角宽度是按米算的（否则会被非等比缩放拉变形）"""
    bpy.ops.object.select_all(action='DESELECT')
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)


def _bevel(ob, w, seg=2, angle=40):
    if w <= 0:
        return ob
    md = ob.modifiers.new('Bevel', 'BEVEL')
    md.width = w
    md.segments = seg
    md.limit_method = 'ANGLE'
    md.angle_limit = math.radians(angle)
    for attr in ('use_clamp_overlap', 'clamp_overlap'):
        try:
            setattr(md, attr, True)
            break
        except Exception:
            continue
    return ob


def box(name, x, y, z, sx, sy, sz, color, rz=0.0, emit=0.0, rough=0.85,
        kind=None, bev=None, seg=2, rx=0.0, ry=0.0, scale=1.0):
    """圆角实体：默认按最小边自适应倒角，所有家具不再是硬邦邦的方块"""
    X, Y = x*S, y*S
    if _struct(name):
        sx, sy = sx*S, sy*S
    bpy.ops.mesh.primitive_cube_add(size=1, location=(X, Y, z + sz/2))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    _apply_scale(ob)
    ob.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    bw = bev if bev is not None else min(0.012, 0.18*min(sx, sy, sz))
    _bevel(ob, bw, seg)
    ob.data.materials.append(mat_for(color, rough=rough, emit=emit,
                                    kind=kind or 'paint', scale=scale))
    return ob


def cyl(name, x, y, z, r, h, color, n=32, emit=0.0, rough=0.35, kind='metal', scale=1.0):
    X, Y = x*S, y*S
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=(X, Y, z + h/2))
    ob = bpy.context.active_object
    ob.name = name
    for p in ob.data.polygons:          # 只把侧面设为平滑，端面保持硬边
        p.use_smooth = abs(p.normal.z) < 0.7
    _bevel(ob, min(0.004, h*0.1), 2)
    ob.data.materials.append(mat_for(color, rough=rough, emit=emit, kind=kind, scale=scale))
    return ob


def cone(name, x, y, z, r1, r2, h, color, n=24, rough=0.35, kind='metal', scale=1.0):
    """锥台：桌腿 / 椅脚 / 灯罩"""
    X, Y = x*S, y*S
    bpy.ops.mesh.primitive_cone_add(vertices=n, radius1=r1, radius2=r2, depth=h,
                                    location=(X, Y, z + h/2))
    ob = bpy.context.active_object
    ob.name = name
    for p in ob.data.polygons:
        p.use_smooth = abs(p.normal.z) < 0.7
    ob.data.materials.append(mat_for(color, rough=rough, kind=kind, scale=scale))
    return ob


def blob(name, x, y, z, sx, sy, sz, color, rz=0.0, rx=0.0, rough=0.9,
         kind='fabric', seg=32, ring=16, scale=1.0):
    """压扁的球体：软体坐垫 / 靠枕 / 床垫 / 头枕 —— 用来替掉"方盒子" """
    X, Y = x*S, y*S
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=ring, radius=0.5,
                                         location=(X, Y, z + sz/2))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = (sx, sy, sz)
    _apply_scale(ob)
    ob.rotation_euler = (math.radians(rx), 0, math.radians(rz))
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat_for(color, rough=rough, kind=kind, scale=scale))
    return ob


def slab(name, x, y, z, sx, sy, sz, color, rz=0.0, rough=0.9, kind='fabric',
         bev=0.045, seg=4, rx=0.0, scale=1.0):
    """厚倒角软包板：坐垫 / 靠背 / 床垫 —— 边缘饱满，不像方块"""
    return box(name, x, y, z, sx, sy, sz, color, rz=rz, rough=rough, kind=kind,
               bev=min(bev, 0.45*min(sx, sy, sz)), seg=seg, rx=rx, scale=scale)

# ================================================================ 字体 / 价签
FONT_PATH = r"C:\Windows\Fonts\msyh.ttc"
font = None
try:
    font = bpy.data.fonts.load(FONT_PATH)
except Exception:
    try:
        font = bpy.data.fonts.load(r"C:\Windows\Fonts\simhei.ttf")
    except Exception:
        font = None

def _text(body, x, y, z, rz, size):
    c = bpy.data.curves.new(type="FONT", name=body[:20])
    c.body = body
    c.size = size
    c.extrude = 0.003
    c.align_x = 'CENTER'
    c.align_y = 'CENTER'
    if font:
        c.font = font
    ob = bpy.data.objects.new(body[:20], c)
    ob.location = (x*S, y*S, z)
    ob.rotation_euler = (math.radians(90), 0, math.radians(rz))
    scene.collection.objects.link(ob)
    return ob

def _tw(text, size):
    """粗略估文本宽度（米）"""
    w = 0.0
    for ch in text:
        w += size * (1.0 if ord(ch) > 0x2E80 else 0.56)
    return w

SHOW_TAGS = False       # 产品型号牌总开关（False = 场内不摆签子）

def tag(text, x, y, rz=0, size=0.15):
    """大件型号价签：亚光白卡 + 深色文字，立在展品前方"""
    if not SHOW_TAGS:
        return
    w = _tw(text, size) + 0.10
    box('签_%s' % text[:10], x, y, 0.052, w, 0.028, 0.20, '#FAF8F3', rz,
        rough=0.95, kind='paper', bev=0.008, seg=3)
    box('签座_%s' % text[:10], x, y + 0.005, 0.028, w*0.55, 0.045, 0.028, '#C9C4B8', rz,
        rough=0.7, kind='paint', bev=0.008, seg=3)
    _text(text, x, y - 0.014*math.cos(math.radians(rz)), 0.115, rz, size)

# ================================================================ 通用几何小工具
def _rot(dx, dy, deg):
    """把局部偏移按 rz 旋转成世界偏移"""
    a = math.radians(deg)
    return (dx*math.cos(a) - dy*math.sin(a), dx*math.sin(a) + dy*math.cos(a))

def P(x, y, dx, dy, rz):
    """局部坐标 -> 世界坐标"""
    ox, oy = _rot(dx, dy, rz)
    return (x + ox, y + oy)

# ================================================================ 产品建模（全部支持任意朝向）
def desk(tag_, x, y, w, d, top, frame, model, rz=0, legs=2, lshape=False, drawer=False,
         rgb=False, h=1.05, do_tag=False, tag_dy=None):
    """升降桌：圆角桌面 + 两节锥形升降柱 + 钢管横梁，腿随桌身一起旋转"""
    if not (lshape and w <= 0):
        box(tag_+'_桌面', x, y, h, w, d, 0.042, top, rz, rough=0.42, kind='wood',
            bev=0.009, seg=3)
    offs = [(-1, 0), (1, 0)] if legs == 2 else [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    for i, (sx_, sy_) in enumerate(offs):
        ox = sx_ * (w/2 - 0.10)
        oy = (sy_ * (d/2 - 0.10)) if legs == 4 else 0.0
        lx, ly = P(x, y, ox, oy, rz)
        cyl('%s_外管%d' % (tag_, i), lx, ly, 0.05, 0.042, h*0.52, frame, rough=0.28, kind='metal')
        cyl('%s_内柱%d' % (tag_, i), lx, ly, h*0.50, 0.029, h*0.47, frame, rough=0.20, kind='metal')
        box('%s_脚板%d' % (tag_, i), lx, ly, 0.0, 0.115,
            (d*0.55 if legs == 2 else 0.115), 0.05, frame, rz=rz,
            rough=0.28, kind='metal', bev=0.014, seg=3)
    if legs == 2:
        box(tag_+'_横梁', x, y, h - 0.145, w - 0.32, 0.065, 0.05, frame, rz=rz,
            rough=0.28, kind='metal', bev=0.010, seg=3)
    hx, hy = P(x, y, w/2 - 0.23, -d/2 + 0.045, rz)
    box(tag_+'_手控', hx, hy, h - 0.058, 0.17, 0.042, 0.055, '#2A2A2A', rz=rz,
        rough=0.38, kind='plastic', bev=0.010, seg=3)
    if drawer:
        dx_, dy_ = P(x, y, -w/2 + 0.35, -d/2 + 0.16, rz)
        box(tag_+'_抽屉', dx_, dy_, h - 0.20, 0.55, 0.42, 0.16, top, rz=rz,
            rough=0.45, kind='wood', bev=0.014, seg=3)
        gx, gy = P(x, y, -w/2 + 0.35, -d/2 + 0.015, rz)
        box(tag_+'_拉手', gx, gy, h - 0.135, 0.30, 0.018, 0.016, '#B8B8B8', rz=rz,
            rough=0.22, kind='metal', bev=0.006, seg=3)
    if rgb:
        box(tag_+'_灯带', x, y, h - 0.040, w*0.94, 0.018, 0.012, '#4FC3FF', rz=rz,
            emit=2.2, kind='paint', bev=0.004)
        for s in (-1, 1):
            bx, by = P(x, y, s*(w/2 - 0.03), -d/2 + 0.03, rz)
            box('%s_跑马灯%d' % (tag_, s), bx, by, h - 0.05, 0.02, d*0.8, 0.012,
                '#B14CFF', rz=rz, emit=2.0, kind='paint', bev=0.004)
    if lshape:
        rx_, ry_ = w/2, d/2 + 0.42
        cx, cy = P(x, y, -w/2 + 0.45, d/2 + 0.42, rz)
        box(tag_+'_转角台面', cx, cy, h, 0.90, 0.85, 0.042, top, rz=rz,
            rough=0.42, kind='wood', bev=0.009, seg=3)
        lx, ly = P(x, y, -w/2 + 0.10, d/2 + 0.80, rz)
        cyl(tag_+'_转角外管', lx, ly, 0.05, 0.042, h*0.52, frame, rough=0.28, kind='metal')
        cyl(tag_+'_转角内柱', lx, ly, h*0.50, 0.029, h*0.47, frame, rough=0.20, kind='metal')
    if do_tag:
        tx, ty = P(x, y, 0, tag_dy if tag_dy is not None else -d/2 - 0.30, rz)
        tag(model, tx, ty, rz, 0.11)

def chair(tag_, x, y, color, model, rz=0, headrest=False, arms=True, back_h=0.55, do_tag=False):
    """办公椅：五爪脚 + 球形脚轮 + 气杆 + 饱满坐垫/靠背"""
    cyl(tag_+'_五爪心', x, y, 0.045, 0.075, 0.045, '#262626', n=24, rough=0.35, kind='metal')
    for i in range(5):
        a = 2*math.pi*i/5 + math.radians(rz)
        box('%s_爪%d' % (tag_, i), x + 0.14*math.cos(a), y + 0.14*math.sin(a), 0.05,
            0.21, 0.048, 0.032, '#262626', rz=math.degrees(a) + 90, rough=0.35,
            kind='metal', bev=0.012, seg=3)
        blob('%s_轮%d' % (tag_, i), x + 0.285*math.cos(a), y + 0.285*math.sin(a), 0.0,
             0.052, 0.052, 0.062, '#1C1C1C', rough=0.45, kind='plastic', seg=16, ring=10)
    cyl(tag_+'_气杆', x, y, 0.09, 0.042, 0.14, '#3A3A3A', rough=0.3, kind='metal')
    cyl(tag_+'_气杆芯', x, y, 0.22, 0.024, 0.21, '#9AA0A6', rough=0.18, kind='metal')
    slab(tag_+'_坐垫', x, y, 0.415, 0.50, 0.47, 0.10, color, rz=rz, rough=0.92,
         kind='fabric', bev=0.045, seg=4)
    bx, by = P(x, y, 0, 0.245, rz)
    slab(tag_+'_靠背', bx, by, 0.495, 0.47, 0.085, back_h, color, rz=rz, rough=0.92,
         kind='fabric', bev=0.042, seg=4, rx=-7)
    lx, ly = P(x, y, 0, 0.185, rz)
    slab(tag_+'_腰托', lx, ly, 0.545, 0.34, 0.09, 0.16, color, rz=rz, rough=0.92,
         kind='fabric', bev=0.045, seg=4)
    if headrest:
        hx, hy = P(x, y, 0, 0.245, rz)
        blob(tag_+'_头枕', hx, hy, 0.50 + back_h - 0.02, 0.34, 0.10, 0.17, color,
             rz=rz, rx=-10, rough=0.92, kind='fabric')
    if arms:
        for s in (-1, 1):
            ax, ay = P(x, y, s*0.265, 0.02, rz)
            box('%s_扶手%d' % (tag_, s), ax, ay, 0.545, 0.075, 0.28, 0.055, '#2B2B2B',
                rz=rz, rough=0.5, kind='plastic', bev=0.022, seg=3)
            cyl('%s_扶手杆%d' % (tag_, s), ax, ay, 0.44, 0.018, 0.11, '#3A3A3A',
                rough=0.3, kind='metal')
    if do_tag:
        tx, ty = P(x, y, 0, -0.42, rz)
        tag(model, tx, ty, rz + 180, 0.11)

def walkpad(tag_, x, y, color, model, w=0.70, d=1.55, folded=False, rz=0, do_tag=False):
    box(tag_+'_机身', x, y, 0.035, w, d, 0.105, color, rz=rz, rough=0.5,
        kind='plastic', bev=0.020, seg=3)
    box(tag_+'_跑带', x, y, 0.138, w-0.15, d-0.34, 0.022, '#2E2E2E', rz=rz,
        rough=0.95, kind='carpet', bev=0.010, seg=3)
    for s in (-1, 1):
        sx_, sy_ = P(x, y, s*(w/2 - 0.035), 0, rz)
        box('%s_侧轨%d' % (tag_, s), sx_, sy_, 0.140, 0.05, d-0.16, 0.020, '#B8BCC2',
            rz=rz, rough=0.24, kind='metal', bev=0.008, seg=3)
    fx, fy = P(x, y, 0, d/2 - 0.10, rz)
    box(tag_+'_前罩', fx, fy, 0.035, w-0.02, 0.20, 0.125, color, rz=rz, rough=0.45,
        kind='plastic', bev=0.028, seg=3)
    if folded:
        hx, hy = P(x, y, 0, d/2 - 0.09, rz)
        box(tag_+'_折叠扶手', hx, hy, 0.09, w-0.12, 0.09, 0.16, color, rz=rz,
            rough=0.45, kind='plastic', bev=0.030, seg=3)
    else:
        for s in (-1, 1):
            px, py = P(x, y, s*(w/2 - 0.06), d/2 - 0.12, rz)
            cyl('%s_立柱%d' % (tag_, s), px, py, 0.155, 0.018, 0.85, '#8A8F95',
                rough=0.22, kind='metal')
        hx, hy = P(x, y, 0, d/2 - 0.20, rz)
        box(tag_+'_扶手', hx, hy, 0.99, w-0.06, 0.045, 0.035, '#8A8F95', rz=rz,
            rough=0.22, kind='metal', bev=0.014, seg=3)
        cx, cy = P(x, y, 0, d/2 - 0.14, rz)
        box(tag_+'_表头', cx, cy, 1.00, 0.34, 0.075, 0.17, '#1A1D21', rz=rz,
            rough=0.3, kind='plastic', bev=0.020, seg=3)
        box(tag_+'_屏幕', cx, cy, 1.05, 0.26, 0.012, 0.11, '#4FC3FF', rz=rz,
            emit=0.9, kind='screen', bev=0.004)
    if do_tag:
        tx, ty = P(x, y, 0, -d/2 - 0.24, rz)
        tag(model, tx, ty, rz, 0.11)

def bed(tag_, x, y, wood, model, w=1.6, d=2.0, hb=0.95, rz=0, do_tag=False,
        quilt='#DCD5C6', soft='#EDE7DC'):
    """床：实木床架 + 锥形木脚 + 圆角软包床头 + 鼓胀床垫 + 被子 + 两只枕头"""
    box(tag_+'_床架', x, y, 0.14, w, d, 0.18, wood, rz=rz, rough=0.55, kind='wood',
        bev=0.012, seg=3)
    for s in (-1, 1):
        sx_, sy_ = P(x, y, s*(w/2 - 0.035), 0, rz)
        box('%s_侧板%d' % (tag_, s), sx_, sy_, 0.06, 0.07, d, 0.26, wood, rz=rz,
            rough=0.55, kind='wood', bev=0.010, seg=3)
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            lx, ly = P(x, y, sx_*(w/2 - 0.10), sy_*(d/2 - 0.12), rz)
            cone('%s_床脚%d%d' % (tag_, sx_, sy_), lx, ly, 0.0, 0.045, 0.030, 0.10, wood,
                 n=16, rough=0.5, kind='wood')
    hx, hy = P(x, y, 0, d/2 - 0.05, rz)
    box(tag_+'_床头', hx, hy, 0.05, w, 0.09, hb - 0.05, wood, rz=rz, rough=0.55,
        kind='wood', bev=0.014, seg=3)
    cx, cy = P(x, y, 0, d/2 - 0.135, rz)
    slab(tag_+'_床头软包', cx, cy, 0.36, w*0.86, 0.075, hb - 0.52, soft, rz=rz,
         rough=0.95, kind='fabric', bev=0.05, seg=4)
    slab(tag_+'_床垫', x, y, 0.32, w-0.06, d-0.12, 0.22, '#F5F3ED', rz=rz,
         rough=0.95, kind='fabric', bev=0.075, seg=4)
    dx_, dy_ = P(x, y, 0, -0.16, rz)
    slab(tag_+'_被子', dx_, dy_, 0.50, w-0.02, d*0.56, 0.11, quilt, rz=rz,
         rough=0.97, kind='fabric', bev=0.06, seg=4)
    for s in (-1, 1):
        px, py = P(x, y, s*w*0.21, d/2 - 0.30, rz)
        blob('%s_枕头%d' % (tag_, s), px, py, 0.48, w*0.34, 0.42, 0.16, '#FBF9F4',
             rz=rz, rough=0.96, kind='fabric')
    if do_tag:
        tx, ty = P(x, y, 0, -d/2 - 0.26, rz)
        tag(model, tx, ty, rz, 0.12)

def smart_bed(tag_, x, y, rz=145, w=1.05, d=2.05, head_deg=0.0,
              quilt='#54789B', foot_deg=0.0, base_col='#1E2126',
              pocket=False):
    """FlexiSpot 可调节电动床架：黑色钢架分段底座 + 电动升降床头/床脚
    + 床底暖光 LED 灯带；head_deg/foot_deg>0 时演示零重力姿态。
    pocket=True 时加遥控边袋（S6 特征）。
    注意：box/slab/blob 的 z 参数是"底部高度"，绕自身中心旋转。"""
    th = math.radians(head_deg)
    cth, sth = math.cos(th), math.sin(th)
    tf = math.radians(foot_deg)
    ctf, stf = math.cos(tf), math.sin(tf)
    leg_h, base_t, mt = 0.14, 0.10, 0.18
    Lh, Lf = d*0.32, d*0.28
    Lm = d - Lh - Lf
    b_h = d/2 - Lh            # 头段铰链（local +b 朝床头）
    b_f = -d/2 + Lf           # 尾段铰链
    z0 = leg_h
    # 钢架腿 ×6
    for sx in (-1, 0, 1):
        for sb in (-1, 1):
            lx, ly = P(x, y, sx*(w/2 - 0.08), sb*(d/2 - 0.15), rz)
            box('%s_钢腿%d%d' % (tag_, sx, sb), lx, ly, 0.0, 0.05, 0.05, leg_h,
                '#26282C', rz=rz, rough=0.35, kind='metal')
    # 中段：底座与床垫平铺（z 参数=底部）
    bc = (b_f + b_h)/2
    bx, by = P(x, y, 0, bc, rz)
    box('%s_底座中' % tag_, bx, by, z0, w - 0.02, Lm - 0.008, base_t,
        base_col, rz=rz, rough=0.4, kind='metal', bev=0.008, seg=2)
    slab('%s_床垫中' % tag_, bx, by, z0 + base_t, w - 0.10, Lm - 0.02, mt,
         '#F5F3ED', rz=rz, rough=0.95, kind='fabric', bev=0.06, seg=4)
    # 尾段：foot_deg>0 时绕铰链抬起
    if foot_deg > 0:
        fbc = b_f - (Lf/2)*ctf
        fbz = z0 + (Lf/2)*stf
        fx, fy = P(x, y, 0, fbc, rz)
        box('%s_底座尾' % tag_, fx, fy, fbz, w - 0.02, Lf - 0.008, base_t,
            base_col, rz=rz, rough=0.4, kind='metal', bev=0.008, seg=2,
            rx=-foot_deg)
        fmz = z0 + base_t*ctf + (Lf/2)*stf + (mt/2)*ctf - mt/2
        slab('%s_床垫尾' % tag_, fx, fy, fmz, w - 0.10, Lf - 0.02, mt,
             '#F5F3ED', rz=rz, rough=0.95, kind='fabric', bev=0.06, seg=4,
             rx=-foot_deg)
    else:
        fx, fy = P(x, y, 0, b_f + Lf/2, rz)
        box('%s_底座尾' % tag_, fx, fy, z0, w - 0.02, Lf - 0.008, base_t,
            base_col, rz=rz, rough=0.4, kind='metal', bev=0.008, seg=2)
        slab('%s_床垫尾' % tag_, fx, fy, z0 + base_t, w - 0.10, Lf - 0.02, mt,
             '#F5F3ED', rz=rz, rough=0.95, kind='fabric', bev=0.06, seg=4)
    # 头段底座：绕铰链抬起（盒子中心放在旋转后的截面中心，rx 使其倾斜）
    hb_c = b_h + (Lh/2)*cth
    hb_z = z0 + (Lh/2)*sth                      # 中心=hb_z+base_t/2
    hx, hy = P(x, y, 0, hb_c, rz)
    box('%s_底座头' % tag_, hx, hy, hb_z, w - 0.02, Lh - 0.008, base_t,
        base_col, rz=rz, rough=0.4, kind='metal', bev=0.008, seg=2,
        rx=head_deg)
    # 头段床垫：贴在倾斜底座上表面
    hm_c = b_h + (Lh/2)*cth
    hm_z = z0 + base_t*cth + (Lh/2)*sth + (mt/2)*cth - mt/2
    slab('%s_床垫头' % tag_, hx, hy, hm_z, w - 0.10, Lh - 0.03, mt, '#F5F3ED',
         rz=rz, rough=0.95, kind='fabric', bev=0.06, seg=4, rx=head_deg)
    # 蓝色被子（止于任一铰链前，避免穿模）
    q0 = (b_f + 0.02) if foot_deg > 0 else (-d/2 + 0.06)
    q1 = b_h + 0.02
    qc = (q0 + q1)/2
    qx, qy = P(x, y, 0, qc, rz)
    slab('%s_被子' % tag_, qx, qy, z0 + base_t + mt - 0.03, w - 0.02,
         q1 - q0, 0.10, quilt, rz=rz, rough=0.97, kind='fabric', bev=0.05,
         seg=4)
    # 枕头（抬升时随头段斜面倾斜）
    if head_deg > 0:
        s = (d/2 - 0.42) - b_h                   # 沿斜面距铰链的距离
        pb = b_h + s*cth
        pzl = z0 + base_t*cth + s*sth - 0.06
        blob('%s_枕头' % tag_, P(x, y, 0, pb, rz)[0], P(x, y, 0, pb, rz)[1],
             pzl, w*0.62, 0.40, 0.15, '#FBF9F4', rz=rz, rx=head_deg,
             rough=0.96, kind='fabric')
    else:
        px_, py_ = P(x, y, 0, d/2 - 0.20, rz)
        blob('%s_枕头' % tag_, px_, py_, z0 + base_t + mt - 0.06, w*0.62,
             0.40, 0.15, '#FBF9F4', rz=rz, rough=0.96, kind='fabric')
    # 床底暖光 LED 灯带（两侧）
    for s2 in (-1, 1):
        lx, ly = P(x, y, s2*(w/2 - 0.05), 0, rz)
        box('%s_灯带%d' % (tag_, s2), lx, ly, 0.035, 0.035, d - 0.30, 0.022,
            '#FFC98A', rz=rz, emit=4.0, kind='paint')
    # S6 遥控边袋（床头右侧，挂在床垫侧面）
    if pocket:
        kx, ky = P(x, y, (w/2 + 0.025), b_h - 0.18, rz)
        box('%s_边袋' % tag_, kx, ky, z0 + base_t + mt*0.35, 0.05, 0.16, 0.11,
            '#26282C', rz=rz, rough=0.7, kind='fabric', bev=0.012, seg=2)

def sofa(tag_, x, y, color, model, w=2.4, rz=0, do_tag=False):
    """沙发：实木锥脚 + 饱满座垫 + 后倾靠包 + 圆角扶手 + 抱枕（默认面朝 +Y）"""
    box(tag_+'_座箱', x, y, 0.14, w, 0.92, 0.30, color, rz, rough=0.93,
        kind='leather', bev=0.035, seg=4)
    for s in (-1, 1):
        for sy_ in (-1, 1):
            lx, ly = P(x, y, s*(w/2 - 0.14), sy_*0.34, rz)
            cone('%s_脚%d%d' % (tag_, s, sy_), lx, ly, 0.0, 0.040, 0.026, 0.14,
                 '#6B4A2E', n=14, rough=0.5, kind='wood')
    for i in (-1, 1):
        cx, cy = P(x, y, i*w*0.235, 0.05, rz)
        slab('%s_座垫%d' % (tag_, i), cx, cy, 0.43, w*0.455, 0.80, 0.14, color, rz=rz,
             rough=0.93, kind='leather', bev=0.06, seg=4)
    for i in (-1, 1):
        bx, by = P(x, y, i*w*0.235, -0.33, rz)
        slab('%s_靠包%d' % (tag_, i), bx, by, 0.50, w*0.45, 0.22, 0.48, color, rz=rz,
             rough=0.93, kind='leather', bev=0.065, seg=4, rx=12)
    for s in (-1, 1):
        ax, ay = P(x, y, s*(w/2 - 0.10), 0.02, rz)
        slab('%s_扶手%d' % (tag_, s), ax, ay, 0.30, 0.20, 0.90, 0.30, color, rz=rz,
             rough=0.93, kind='leather', bev=0.07, seg=4)
    for i, (dx_, rz2, col) in enumerate(((-0.30, 22, '#E4D6C3'), (0.32, -18, '#B9A08A'))):
        px, py = P(x, y, dx_, -0.24, rz)
        blob('%s_抱枕%d' % (tag_, i), px, py, 0.52, 0.34, 0.30, 0.20, col,
             rz=rz + rz2, rx=8, rough=0.96, kind='fabric')
    if do_tag:
        tx, ty = P(x, y, 0, -0.70, rz)
        tag(model, tx, ty, rz, 0.12)

def recliner(tag_, x, y, color, model, rz=0, footrest=True, swivel=False, do_tag=False):
    """单椅 / 躺椅（默认面朝 +Y）"""
    if swivel:
        cyl(tag_+'_旋转底', x, y, 0.0, 0.40, 0.055, '#3A3A3C', rough=0.28, kind='metal')
        cyl(tag_+'_旋转柱', x, y, 0.05, 0.09, 0.10, '#4A4A4C', rough=0.25, kind='metal')
    else:
        for s in (-1, 1):
            lx, ly = P(x, y, s*0.42, 0, rz)
            box('%s_脚%d' % (tag_, s), lx, ly, 0.0, 0.075, 0.68, 0.10, '#3A3A3C',
                rz=rz, rough=0.3, kind='metal', bev=0.014, seg=3)
    cx, cy = P(x, y, 0, 0.10, rz)
    slab(tag_+'_座', cx, cy, 0.14, 0.94, 0.78, 0.26, color, rz=rz, rough=0.94,
         kind='fabric', bev=0.075, seg=4)
    bx, by = P(x, y, 0, -0.34, rz)
    slab(tag_+'_靠背', bx, by, 0.40, 0.94, 0.30, 0.72, color, rz=rz, rough=0.94,
         kind='fabric', bev=0.08, seg=4, rx=14)
    hx, hy = P(x, y, 0, -0.44, rz)
    blob(tag_+'_头枕', hx, hy, 1.02, 0.68, 0.26, 0.22, color, rz=rz, rx=-8,
         rough=0.94, kind='fabric')
    for s in (-1, 1):
        ax, ay = P(x, y, s*0.51, 0.10, rz)
        slab('%s_扶手%d' % (tag_, s), ax, ay, 0.40, 0.13, 0.78, 0.24, color, rz=rz,
             rough=0.94, kind='fabric', bev=0.05, seg=4)
    if footrest:
        fx, fy = P(x, y, 0, 0.86, rz)
        slab(tag_+'_脚踏', fx, fy, 0.22, 0.80, 0.54, 0.18, color, rz=rz, rough=0.94,
             kind='fabric', bev=0.06, seg=4)
    if do_tag:
        tx, ty = P(x, y, 0, -0.95, rz)
        tag(model, tx, ty, rz, 0.11)

def side_table(tag_, x, y, color, model, c_shape=False, rz=0, do_tag=False):
    if c_shape:
        box(tag_+'_台面', x, y, 0.56, 0.52, 0.42, 0.032, color, rz=rz, rough=0.45,
            kind='wood', bev=0.012, seg=3)
        cx, cy = P(x, y, -0.20, 0, rz)
        box(tag_+'_C架', cx, cy, 0.03, 0.045, 0.40, 0.56, '#3A3A3C', rz=rz,
            rough=0.28, kind='metal', bev=0.012, seg=3)
        bx, by = P(x, y, -0.01, 0, rz)
        box(tag_+'_底座', bx, by, 0.0, 0.42, 0.38, 0.032, '#3A3A3C', rz=rz,
            rough=0.28, kind='metal', bev=0.012, seg=3)
    else:
        box(tag_+'_台面', x, y, 0.42, 0.60, 0.60, 0.032, color, rz=rz, rough=0.45,
            kind='wood', bev=0.014, seg=3)
        for sx_ in (-0.22, 0.22):
            for sy_ in (-0.22, 0.22):
                lx, ly = P(x, y, sx_, sy_, rz)
                cone('%s_腿%d%d' % (tag_, int(sx_*10), int(sy_*10)), lx, ly, 0.0,
                     0.022, 0.016, 0.42, '#3A3A3C', n=12, rough=0.3, kind='metal')
    if do_tag:
        tx, ty = P(x, y, 0, -0.40, rz)
        tag(model, tx, ty, rz, 0.11)

def mat(tag_, x, y, color, model, w=0.9, d=1.9, rz=0, do_tag=False):
    box(tag_+'_垫', x, y, 0.06, w, d, 0.035, color, rz=rz, rough=0.98, kind='carpet',
        bev=min(0.09, d*0.24), seg=4)
    if do_tag:
        tx, ty = P(x, y, 0, -d/2 - 0.18, rz)
        tag(model, tx, ty, rz, 0.10)

def wall_mount(tag_, x, y, color, model, screens=1, rz=0):
    """壁挂显示器支架（贴墙）"""
    box(tag_+'_夹', x, y, 1.62, 0.10, 0.10, 0.10, '#333333', rough=0.28, kind='metal',
        bev=0.020, seg=3)
    box(tag_+'_臂', x, y + 0.22, 1.60, 0.055, 0.34, 0.045, color, rough=0.24,
        kind='metal', bev=0.016, seg=3)
    box(tag_+'_屏', x, y + 0.40, 1.42, 0.50, 0.028, 0.32, '#1A1D21', rough=0.25,
        kind='plastic', bev=0.008, seg=3)
    box(tag_+'_屏面', x, y + 0.415, 1.45, 0.47, 0.006, 0.29, '#2A6E8A', emit=0.8,
        kind='screen', bev=0.003)
    if screens == 2:
        box(tag_+'_臂2', x + 0.34, y + 0.22, 1.60, 0.055, 0.34, 0.045, color,
            rough=0.24, kind='metal', bev=0.016, seg=3)
        box(tag_+'_屏2', x + 0.34, y + 0.40, 1.42, 0.50, 0.028, 0.32, '#1A1D21',
            rough=0.25, kind='plastic', bev=0.008, seg=3)
        box(tag_+'_屏面2', x + 0.34, y + 0.415, 1.45, 0.47, 0.006, 0.29, '#2A6E8A',
            emit=0.8, kind='screen', bev=0.003)

def pod(tag_, x, y, model, w=1.15, d=1.15, h=2.15, rz=0):
    box(tag_+'_舱体', x, y, 0.0, w, d, h, '#E6E3DC', rz=rz, rough=0.85, kind='fabric',
        bev=0.030, seg=3)
    gx, gy = P(x, y, 0, -d/2 - 0.012, rz)
    box(tag_+'_玻璃门', gx, gy, 0.10, w-0.20, 0.024, h-0.40, '#BFDCEA', rz=rz,
        rough=0.06, kind='glass', bev=0.010, seg=3)
    hx, hy = P(x, y, w/2 - 0.22, -d/2 - 0.035, rz)
    cyl(tag_+'_拉手', hx, hy, 0.95, 0.016, 0.42, '#8A8F95', rough=0.24, kind='metal')
    box(tag_+'_顶盖', x, y, h, w+0.05, d+0.05, 0.09, '#C9C5BC', rz=rz, rough=0.7,
        kind='paint', bev=0.024, seg=3)
    tx, ty = P(x, y, 0, 0.18, rz)
    box(tag_+'_内部台面', tx, ty, 0.72, w-0.24, 0.34, 0.032, '#B08968', rz=rz,
        rough=0.45, kind='wood', bev=0.010, seg=3)
    cyl(tag_+'_内灯', x, y, h-0.22, 0.10, 0.05, '#F6E7C8', emit=3.0, kind='paint')
    tag(model, x, y - d/2 - 0.30, rz, 0.11)

# ================================================================ 居家道具
def plant(name, x, y, s=1.0, pot='#B08A63', leaf='#4E7A4A', rz=0):
    """绿植：锥台花盆 + 土壤 + 一丛错落的叶片球"""
    cone(name+'_盆', x, y, 0.0, 0.20*s, 0.26*s, 0.34*s, pot, n=20, rough=0.65, kind='stone')
    cyl(name+'_土', x, y, 0.30*s, 0.235*s, 0.05*s, '#3A2E24', n=20, rough=0.98, kind='concrete')
    seeds = [(0.00, 0.02, 0.62, 0.34), (0.16, 0.05, 0.86, 0.26), (-0.15, -0.06, 0.82, 0.24),
             (0.05, -0.15, 0.74, 0.22), (-0.06, 0.14, 0.96, 0.20), (0.13, 0.14, 0.70, 0.18)]
    for i, (dx, dy, hz, r) in enumerate(seeds):
        px, py = P(x, y, dx*s, dy*s, rz)
        blob('%s_叶%d' % (name, i), px, py, hz*s, r*s*1.5, r*s*1.5, r*s*1.15,
             leaf, rz=rz + i*37, rough=0.9, kind='fabric', seg=20, ring=12)
    cyl(name+'_秆', x, y, 0.30*s, 0.022*s, 0.42*s, '#5A4632', n=10, rough=0.9, kind='wood')

def art(name, x, y, w=0.9, h=0.66, z=1.55, rz=0, tone='#D9CFC0'):
    """挂画：细边框 + 画面"""
    box(name+'_框', x, y, z, w, 0.035, h, '#3A342C', rz=rz, rough=0.5, kind='wood',
        bev=0.006, seg=2)
    ny = y - 0.018 if rz == 0 else y
    box(name+'_面', x, y - 0.020, z + 0.035, w-0.06, 0.012, h-0.07, tone, rz=rz,
        rough=0.85, kind='paper', bev=0.003, seg=2)
    box(name+'_块', x + w*0.12, y - 0.028, z + 0.035, w*0.40, 0.008, h*0.42, '#8C6E4E',
        rz=rz, rough=0.9, kind='paper', bev=0.002, seg=2)

def curtain(name, x, y, w=1.0, rz=0, color='#E8E2D6'):
    """窗帘：两根垂布 + 罗马杆"""
    cyl(name+'_杆', x, y, WALL_H - 0.28, 0.016, w, '#5A5148', n=12, rough=0.3, kind='metal')
    for s in (-1, 1):
        px, py = P(x, y, s*w*0.36, 0, rz)
        box('%s_布%d' % (name, s), px, py, 0.06, w*0.26, 0.03, WALL_H - 0.36, color,
            rz=rz, rough=0.98, kind='fabric', bev=0.012, seg=3)

def shelf(name, x, y, w=1.0, h=1.8, d=0.32, rz=0, wood='#C9A87C', books=True):
    """开放书架 / 收纳架"""
    for s in (-1, 1):
        px, py = P(x, y, s*(w/2 - 0.02), 0, rz)
        box('%s_侧板%d' % (name, s), px, py, 0.0, 0.035, d, h, wood, rz=rz, rough=0.55,
            kind='wood', bev=0.006, seg=2)
    box(name+'_背板', x, y + d/2 - 0.01, 0.0, w, 0.02, h, '#B99C74', rz=rz,
        rough=0.6, kind='wood', bev=0.004, seg=2)
    for i in range(4):
        box('%s_层板%d' % (name, i), x, y, 0.06 + i*0.52, w-0.02, d, 0.028, wood,
            rz=rz, rough=0.55, kind='wood', bev=0.005, seg=2)
    if books:
        cols = ['#8C5A4A', '#3E5A6E', '#7A6A3E', '#4E6B57', '#6B4A6B']
        for i in range(5):
            for j in range(3):
                if (i + j) % 3 == 0:
                    continue
                px, py = P(x, y, -w*0.32 + i*w*0.15, 0, rz)
                box('%s_书%d%d' % (name, i, j), px, py, 0.09 + j*0.24,
                    0.035 + (i % 2)*0.01, d*0.62, 0.20 + (j % 2)*0.04,
                    cols[(i + j) % 5], rz=rz, rough=0.85, kind='paper', bev=0.004, seg=2)

def pendant(name, x, y, z=WALL_H - 0.02, drop=0.55, color='#2E2A26'):
    """吊灯：吊线 + 灯罩 + 灯泡（带真实光源）"""
    cyl(name+'_线', x, y, z - drop, 0.006, drop, color, n=8, rough=0.6, kind='plastic')
    cone(name+'_罩', x, y, z - drop - 0.20, 0.06, 0.19, 0.20, color, n=24, rough=0.4,
         kind='metal')
    cyl(name+'_灯泡', x, y, z - drop - 0.19, 0.055, 0.07, '#FFF1D6', emit=6.0, kind='paint')
    d = bpy.data.lights.new(name + '_L', 'POINT')
    d.energy = 55
    d.color = (1.0, 0.92, 0.82)
    d.shadow_soft_size = 0.12
    ob = bpy.data.objects.new(name + '_L', d)
    ob.location = (x, y, z - drop - 0.22)
    scene.collection.objects.link(ob)

def ceiling_lamp(name, x, y):
    cyl(name+'_吸顶', x, y, WALL_H - 0.09, 0.26, 0.07, '#EDE8DE', n=24, rough=0.7,
        kind='paint')
    cyl(name+'_光盘', x, y, WALL_H - 0.11, 0.22, 0.02, '#FFF6E6', emit=5.0, kind='paint')
    d = bpy.data.lights.new(name + '_L', 'AREA')
    d.energy = 45
    d.size = 0.5
    d.color = (1.0, 0.93, 0.85)
    ob = bpy.data.objects.new(name + '_L', d)
    ob.location = (x, y, WALL_H - 0.15)
    scene.collection.objects.link(ob)

def wardrobe(name, x, y, w=1.6, d=0.60, h=2.30, rz=0, color='#E8E2D6'):
    box(name+'_柜体', x, y, 0.0, w, d, h, color, rz=rz, rough=0.7, kind='wood',
        bev=0.008, seg=3)
    for s in (-1, 1):
        px, py = P(x, y, s*w*0.25, -d/2 - 0.008, rz)
        box('%s_门%d' % (name, s), px, py, 0.04, w*0.47, 0.020, h-0.08, color, rz=rz,
            rough=0.62, kind='wood', bev=0.006, seg=2)
        hx, hy = P(x, y, s*0.055, -d/2 - 0.025, rz)
        cyl('%s_把手%d' % (name, s), hx, hy, 1.05, 0.010, 0.24, '#8A8F95', n=10,
            rough=0.25, kind='metal')

def rug(name, x, y, w=2.8, d=2.0, rz=0, color='#C7B49A', fuzz=True):
    box(name, x, y, 0.055, w, d, 0.022, color, rz=rz, rough=0.99, kind='shag',
        bev=0.03, seg=3)
    if fuzz:
        # 毛茸茸：头发粒子立绒（父代+插值子代），绒毛用提亮一档的同色材质
        ob = bpy.data.objects.get(name)
        if ob:
            fur = mat_for(color, rough=1.0, kind='fur')
            fur.name = name + '_绒毛'
            ob.data.materials.append(fur)
            ob.modifiers.new('绒毛', 'PARTICLE_SYSTEM')
            ps = ob.particle_systems[-1]
            st = ps.settings
            st.type = 'HAIR'
            st.material = 2
            st.count = 2500
            st.hair_length = 0.022
            st.hair_step = 2
            st.use_even_distribution = True
            st.child_type = 'INTERPOLATED'
            st.child_percent = 20
            st.rendered_child_count = 90
            st.clump_factor = 0.15
            st.roughness_1 = 0.03
            st.roughness_1_size = 0.012
            st.radius_scale = 1.0
            st.particle_size = 0.0028
            st.root_radius = 1.0
            st.tip_radius = 0.0

def stool(name, x, y, color='#B08968', h=0.45, rz=0):
    cyl(name+'_面', x, y, h-0.05, 0.17, 0.05, color, n=20, rough=0.7, kind='wood')
    for i in range(3):
        a = 2*math.pi*i/3 + math.radians(rz)
        cone('%s_腿%d' % (name, i), x + 0.12*math.cos(a), y + 0.12*math.sin(a), 0.0,
             0.018, 0.014, h-0.05, '#6B4A2E', n=10, rough=0.6, kind='wood')

def clutter(name, x, y, z, rz=0):
    """桌面杂物：杯子 / 书 / 笔筒，打破"展品无生活痕迹"的假感"""
    cyl(name+'_杯', x, y, z, 0.035, 0.09, '#E8E2D6', n=14, rough=0.4, kind='paint')
    box(name+'_书', x + 0.16, y + 0.02, z, 0.14, 0.20, 0.022, '#7A5C6B', rz=rz,
        rough=0.85, kind='paper', bev=0.003, seg=2)
    box(name+'_书2', x + 0.16, y + 0.02, z + 0.023, 0.13, 0.18, 0.018, '#3E5A6E',
        rz=rz + 6, rough=0.85, kind='paper', bev=0.003, seg=2)

# ================================================================ 建筑：墙 / 门洞 / 窗
WALL_C = '#F0EBE1'
WALL_C2 = '#E4DCCE'
BASE_C = '#DED7C9'

def _seg(name, x0, x1, y0, y1, z0, z1, color=WALL_C, rough=0.9):
    if x1 - x0 < 0.03 or y1 - y0 < 0.03 or z1 - z0 < 0.03:
        return
    box(name, (x0+x1)/2, (y0+y1)/2, z0, x1-x0, y1-y0, z1-z0, color,
        rough=rough, kind='paint', bev=0.006, seg=2)

def wall_h(name, x0, x1, y, h=WALL_H, t=WALL_T, ops=(), color=WALL_C):
    """沿 X 的墙；ops = [(a, b, z0, z1), ...] 开洞（门/窗）"""
    cur = x0
    for i, (a, b, z0, z1) in enumerate(sorted(ops)):
        _seg('%s_%d' % (name, i), cur, a, y-t/2, y+t/2, 0, h, color)
        _seg('%s_%d下' % (name, i), a, b, y-t/2, y+t/2, 0, z0, color)
        _seg('%s_%d上' % (name, i), a, b, y-t/2, y+t/2, z1, h, color)
        cur = b
    _seg('%s_end' % name, cur, x1, y-t/2, y+t/2, 0, h, color)
    # 踢脚线
    for i, (a, b, z0, z1) in enumerate(sorted(ops)):
        pass
    box(name+'_踢脚', (x0+x1)/2, y, 0.0, x1-x0, t+0.026, 0.10, BASE_C,
        rough=0.75, kind='paint', bev=0.006, seg=2)

def wall_v(name, y0, y1, x, h=WALL_H, t=WALL_T, ops=(), color=WALL_C):
    cur = y0
    for i, (a, b, z0, z1) in enumerate(sorted(ops)):
        _seg('%s_%d' % (name, i), x-t/2, x+t/2, cur, a, 0, h, color)
        _seg('%s_%d下' % (name, i), x-t/2, x+t/2, a, b, 0, z0, color)
        _seg('%s_%d上' % (name, i), x-t/2, x+t/2, a, b, z1, h, color)
        cur = b
    _seg('%s_end' % name, x-t/2, x+t/2, cur, y1, 0, h, color)
    box(name+'_踢脚', x, (y0+y1)/2, 0.0, t+0.026, y1-y0, 0.10, BASE_C,
        rough=0.75, kind='paint', bev=0.006, seg=2)

def window_fill(name, x0, x1, y, z0, z1, axis='h'):
    """窗：玻璃 + 竖梃 + 窗台"""
    if axis == 'h':
        box(name+'_玻璃', (x0+x1)/2, y, z0, x1-x0, 0.02, z1-z0, '#CFE4EF',
            rough=0.05, kind='glass', bev=0.004, seg=2)
        for i in range(1, 3):
            box('%s_梃%d' % (name, i), x0 + (x1-x0)*i/3, y, z0, 0.035, 0.05, z1-z0,
                '#E8E2D6', rough=0.6, kind='paint', bev=0.004, seg=2)
        box(name+'_台', (x0+x1)/2, y, z0-0.03, x1-x0+0.16, 0.16, 0.03, '#E8E2D6',
            rough=0.7, kind='stone', bev=0.006, seg=2)
    else:
        box(name+'_玻璃', y, (x0+x1)/2, z0, 0.02, x1-x0, z1-z0, '#CFE4EF',
            rough=0.05, kind='glass', bev=0.004, seg=2)
        for i in range(1, 3):
            box('%s_梃%d' % (name, i), y, x0 + (x1-x0)*i/3, z0, 0.05, 0.035, z1-z0,
                '#E8E2D6', rough=0.6, kind='paint', bev=0.004, seg=2)

def door_frame(name, a, b, y=None, x=None, h=2.10):
    """门套：两侧竖框 + 上横框"""
    if y is not None:
        for p in (a, b):
            box('%s_框%s' % (name, p), p, y, 0, 0.06, WALL_T+0.03, h, '#E8E2D6',
                rough=0.6, kind='paint', bev=0.004, seg=2)
        box(name+'_上框', (a+b)/2, y, h, b-a+0.06, WALL_T+0.03, 0.055, '#E8E2D6',
            rough=0.6, kind='paint', bev=0.004, seg=2)
    else:
        for p in (a, b):
            box('%s_框%s' % (name, p), x, p, 0, WALL_T+0.03, 0.06, h, '#E8E2D6',
                rough=0.6, kind='paint', bev=0.004, seg=2)
        box(name+'_上框', x, (a+b)/2, h, WALL_T+0.03, b-a+0.06, 0.055, '#E8E2D6',
            rough=0.6, kind='paint', bev=0.004, seg=2)

def floor_patch(name, x0, x1, y0, y1, color, kind='wood'):
    box(name, (x0+x1)/2, (y0+y1)/2, 0.0, x1-x0, y1-y0, 0.045, color,
        rough=0.9, kind=kind, bev=0.004, seg=2)

# ================================================================ 场地：商赛场地（HTML 模型 ×2）
# 轮廓取自用户 HTML 模型的 10 顶点多边形，整体 ×2：≈17.0 × 10.6 m，层高 5.6 m
# 打叉的正面长墙删除 → 正面全开；背面折线墙保留，形成三个凹龛：
#   左龛 = A 卧室 / 中龛 = B 工作 / 右龛 = C 客厅；相机 30° 俯角从正面拍
import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon

PTS2 = [[x*2.0, y*2.0] for x, y in [
    [0.00, 5.27], [8.45, 5.32], [8.50, 2.47], [6.45, 0.12], [5.80, 1.22],
    [5.30, 0.02], [3.15, 0.00], [2.60, 1.37], [1.58, 0.27], [0.00, 2.17]]]
VH, VT = 2.8, 0.30          # 墙截断高度（用户红线 ≈ 半墙）/ 墙厚（×2）
FRONT = frozenset((0, 1))   # 打叉的正面长墙：跳过不建

box('地面外框', 8.5, 5.3, -0.045, 18.6, 12.4, 0.035, '#BFBAB0',
    rough=0.9, kind='concrete')

# 地板：多边形 → n-gon → 三角剖分
bm = bmesh.new()
verts = [bm.verts.new((x, y, 0.0)) for x, y in PTS2]
bm.faces.new(verts)
bmesh.ops.triangulate(bm, faces=bm.faces[:])
_me = bpy.data.meshes.new("地板多边形")
bm.to_mesh(_me)
bm.free()
_fob = bpy.data.objects.new("地板", _me)
scene.collection.objects.link(_fob)
_fob.data.materials.append(mat_for('#D8CFC2', rough=0.9, kind='concrete'))

# 墙体：沿每条轮廓边一段（跳过正面那条）
for _i in range(len(PTS2)):
    _j = (_i + 1) % len(PTS2)
    if {_i, _j} == FRONT:
        continue
    _x1, _y1 = PTS2[_i]
    _x2, _y2 = PTS2[_j]
    _dx, _dy = _x2 - _x1, _y2 - _y1
    _ln = math.hypot(_dx, _dy)
    if _ln < 0.12:
        continue
    box('墙_%d' % _i, (_x1+_x2)/2, (_y1+_y2)/2, 0.0, _ln + VT, VT, VH, '#F0EBE1',
        rz=math.degrees(math.atan2(_dy, _dx)), rough=0.92, kind='paint', bev=0.008, seg=2)

# ---------------- B 卧室（左龛 · 蓝框1）· 鼠尾草绿 ----------------
rug('A_地毯', 2.65, 5.60, 4.20, 5.20, 0, '#A7B39A')
smart_bed('A_智能床EB011', 2.15, 3.71, rz=145, head_deg=28, quilt='#54789B')
smart_bed('A_智能床S6', 3.55, 2.73, rz=145, head_deg=15, foot_deg=20,
          quilt='#54789B', base_col='#2A2F36', pocket=True)
side_table('A_床头柜E7Mini', 2.26, 2.38, '#E8E2D6', 'E7 Mini · 白 床头柜', rz=145)
desk('A_梳妆台E7Flow', 0.55, 5.30, 1.10, 0.55, '#EFEAE2', '#EDEBE4',
     'E7 Flow · 白 梳妆台', rz=90, do_tag=True)
chair('A_梳妆椅Sheer', 1.70, 5.30, '#C9B8A6', 'Sheer · 梳妆椅', rz=-90,
      back_h=0.50, do_tag=True)
box('A_镜子', 0.30, 5.30, 1.15, 0.04, 0.90, 1.10, '#DCE6EC', rough=0.05,
    kind='glass', bev=0.004, seg=2)

# ---------------- 客厅（中龛左半 · 蓝框2）· 暖陶土 ----------------
rug('C_地毯RGP1', 7.25, 3.05, 4.00, 3.60, 0, '#B9A08A')
# 电视挂到客厅/卧室之间的斜墙上（墙面从 (6.30,0) 指向 (5.20,2.74)，法线朝客厅）
# 墙体以轮廓线为中心、厚 0.30（内表面在 0.15），故家具偏移必须 >0.15
# 墙向单位向量 d=(-0.373,0.929)，室内法线 n=(0.929,0.373)，rz=112°
box('C_电视柜', 6.17, 1.40, 0.0, 1.90, 0.45, 0.42, '#C79A6B', rz=112, rough=0.55,
    kind='wood', bev=0.010, seg=3)
box('C_电视柜台面', 6.17, 1.40, 0.42, 1.96, 0.48, 0.03, '#B07E4E', rz=112, rough=0.5,
    kind='wood', bev=0.006, seg=2)
box('C_电视', 5.98, 1.32, 1.02, 1.42, 0.06, 0.80, '#15181C', rz=112, rough=0.25,
    kind='plastic', bev=0.008, seg=2)
box('C_电视屏面', 6.01, 1.33, 1.05, 1.36, 0.008, 0.74, '#2A6E8A', rz=112,
    emit=1.0, kind='screen', bev=0.003)
sofa('C_沙发Mova', 8.45, 1.80, '#7A5C42', 'Mova Hova · 三人沙发', w=2.40, rz=90,
     do_tag=True)
side_table('C_茶几CTS1', 7.25, 2.05, '#C79A6B', 'CTS1 · 茶几', rz=0)
side_table('C_边几H7白', 8.75, 3.25, '#E8E6E0', 'H7 · C 型边几 白', c_shape=True,
           rz=0, do_tag=False)
recliner('C_躺椅XL6', 6.25, 4.55, '#5E6E7A', 'XL6 Pro · 单人躺椅', rz=270,
         do_tag=True)
recliner('C_躺椅Lotus', 7.95, 4.55, '#A0785A', 'Lotus · 单人躺椅', rz=90,
         do_tag=True)
cyl('C_落地灯杆', 5.55, 2.45, 0.0, 0.018, 1.55, '#3A3A3A', n=12, rough=0.3,
    kind='metal')
cone('C_落地灯罩', 5.55, 2.45, 1.44, 0.05, 0.16, 0.22, '#E8E2D6', n=20, rough=0.5,
     kind='paint')
cyl('C_落地灯泡', 5.55, 2.45, 1.38, 0.045, 0.06, '#FFF1D6', n=12, emit=4.0,
    kind='paint')

# ---------------- C2 健身（中龛右半 · 蓝框3）· 青绿点缀 ----------------
walkpad('F_走步机PortaGo', 9.45, 1.90, '#2F2F2F', 'PortaGo · 黑 180°折叠',
        rz=0, do_tag=True)
walkpad('F_走步机MotionX', 10.65, 1.90, '#6E7378', 'MotionX · 灰', rz=0, do_tag=True)
mat('F_垫DM1', 9.45, 3.00, '#4FC3A1', 'DM1 · 抗疲劳垫', w=0.85, d=1.70, rz=0,
    do_tag=True)
mat('F_垫DM5', 10.65, 3.00, '#8C9198', 'DM5 · 按摩凸点', w=0.90, d=1.90, rz=0,
    do_tag=True)
box('F_VB1底', 11.85, 2.60, 0.06, 0.70, 0.50, 0.08, '#3A3A3A', rz=0, rough=0.5,
    kind='plastic', bev=0.010, seg=2)
box('F_VB1板', 11.85, 2.60, 0.14, 0.62, 0.42, 0.05, '#22252B', rz=0, rough=0.45,
    kind='plastic', bev=0.008, seg=2)
box('F_VB1带', 11.85, 2.60, 0.19, 0.50, 0.06, 0.03, '#FFD24A', emit=0.6,
    kind='paint', bev=0.004, seg=2)
tag('VB1 · 振动板', 11.85, 2.02, 0, 0.09)
chair('F_健身椅Sit2Go', 12.25, 5.00, '#5A6B7A', 'Sit2Go · 二合一健身椅', rz=225,
      back_h=0.52, do_tag=True)

# ---------------- A 工作区（右龛 · 蓝框4）· 石板灰 ----------------
rug('B_地毯', 15.00, 5.50, 4.20, 5.00, 0, '#8E9AA4')
desk('B_桌E7Pro', 14.60, 3.30, 1.52, 0.76, '#D8D4CC', '#2E2E2E',
     'E7 Pro · 灰白+黑 60×30', rz=180, do_tag=True)
wall_mount('B_支架F7', 14.60, 2.58, '#333333', 'F7 · 显示器支架', screens=1)
chair('B_椅C7Premium', 14.60, 4.15, '#252525', 'C7 Premium · 全黑', rz=0,
      headrest=True, back_h=0.58, do_tag=True)
desk('B_桌E2', 16.28, 6.20, 1.22, 0.61, '#F2F0EA', '#EDEBE4',
     'E2 Essential · 白+白 48×24', rz=-90, do_tag=True)
chair('B_椅C5', 15.62, 6.20, '#333333', 'C5 · 黑', rz=90, back_h=0.55, do_tag=True)
desk('B_电竞桌GD', 15.70, 7.20, 1.40, 0.70, '#1F1F1F', '#2E2E2E',
     'GD · 电竞桌 RGB', rz=0, rgb=True, do_tag=True)
chair('B_电竞椅GC5', 15.70, 6.85, '#22252B', 'GC5 · 电竞椅', rz=180,
      headrest=True, back_h=0.66, do_tag=True)
desk('B_新增桌1', 15.70, 4.80, 1.40, 0.70, '#D8D4CC', '#2E2E2E',
     'E7 Pro · 灰白+黑', rz=-90, do_tag=False)
chair('B_新增椅1', 15.00, 4.80, '#252525', 'C7 Premium · 全黑', rz=90,
      headrest=True, back_h=0.58, do_tag=False)
desk('B_新增桌2', 13.45, 2.05, 1.40, 0.70, '#F2F0EA', '#EDEBE4',
     'E2 Essential · 白+白', rz=229, do_tag=False)
chair('B_新增椅2', 12.88, 2.54, '#333333', 'C5 · 黑', rz=49, back_h=0.55,
      do_tag=False)


# ================================================================ 相机 / 灯光 / 世界 / 渲染
def make_cam(name, loc, target, lens=35, fstop=None):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cd.sensor_width = 36
    cam = bpy.data.objects.new(name, cd)
    cam.location = loc
    scene.collection.objects.link(cam)
    tgt = bpy.data.objects.new(name + "_tgt", None)
    tgt.location = target
    scene.collection.objects.link(tgt)
    con = cam.constraints.new('TRACK_TO')
    con.target = tgt
    con.track_axis = 'TRACK_NEGATIVE_Z'
    con.up_axis = 'UP_Y'
    if fstop:
        cd.dof.use_dof = True
        cd.dof.focus_object = tgt
        cd.dof.aperture_fstop = fstop
        cd.dof.aperture_blades = 7
    return cam

# ---- 光：傍晚斜射的暖阳（从西南低角度打进窗），室内暖光做补
sun_d = bpy.data.lights.new("Sun", 'SUN')
sun_d.energy = 15.0
sun_d.angle = math.radians(2.2)
sun_d.color = (1.0, 0.72, 0.44)
sun = bpy.data.objects.new("Sun", sun_d)
sun.rotation_euler = (math.radians(-72), 0, math.radians(28))
scene.collection.objects.link(sun)

def area(name, loc, energy, size, color=(1, 1, 1), rot=(0, 0, 0)):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy = energy
    d.size = size
    d.color = color
    ob = bpy.data.objects.new(name, d)
    ob.location = loc
    ob.rotation_euler = rot
    scene.collection.objects.link(ob)
    return ob

# 顶棚下的三盏大柔光（模拟大面积散射天光，压低"无影棚"的硬感）
area("Fill_A", (8.60, 5.20, WALL_H - 0.25), 170, 6.5, (1.0, 0.86, 0.70),
     (math.radians(2), 0, 0))
area("Fill_B", (15.00, 5.40, WALL_H - 0.25), 160, 7.0, (1.0, 0.86, 0.70),
     (math.radians(2), 0, 0))
area("Fill_C", (2.65, 5.30, WALL_H - 0.25), 150, 6.0, (1.0, 0.85, 0.68),
     (math.radians(2), 0, 0))
# 南窗方向的地面反光，让近景不死黑
area("Bounce_S", (7.60, -1.60, 1.30), 120, 8.0, (1.0, 0.84, 0.64),
     (math.radians(74), 0, 0))
# 西窗方向暖侧光，勾出餐区与走步机的轮廓
area("Rim_W", (-1.90, 7.60, 1.50), 150, 6.0, (1.0, 0.80, 0.58),
     (math.radians(76), 0, math.radians(-90)))

# ---- 世界：黄昏渐变天光
world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
wnt = world.node_tree
for n in list(wnt.nodes):
    if n.type != 'OUTPUT_WORLD':
        wnt.nodes.remove(n)
wout = wnt.nodes['World Output']
tc = wnt.nodes.new('ShaderNodeTexCoord')
gr = wnt.nodes.new('ShaderNodeTexGradient')
gr.gradient_type = 'QUADRATIC'
wnt.links.new(tc.outputs['Generated'], gr.inputs['Vector'])
ramp_w = wnt.nodes.new('ShaderNodeValToRGB')
ramp_w.color_ramp.elements[0].position = 0.10
ramp_w.color_ramp.elements[0].color = (1.00, 0.80, 0.58, 1)
ramp_w.color_ramp.elements[1].position = 0.85
ramp_w.color_ramp.elements[1].color = (0.36, 0.54, 0.80, 1)
wnt.links.new(gr.outputs['Fac'], ramp_w.inputs['Fac'])
bg = wnt.nodes.new('ShaderNodeBackground')
bg.inputs[1].default_value = 0.30
wnt.links.new(ramp_w.outputs['Color'], bg.inputs[0])
wnt.links.new(bg.outputs['Background'], wout.inputs['Surface'])

# 玻璃 / 窗帘不投影：否则 EEVEE 里阳光进不了屋（相机能看穿但阴影光线穿不过）
for ob in bpy.data.objects:
    if ob.type == 'MESH' and ('玻璃' in ob.name or ('窗帘' in ob.name and '布' in ob.name)):
        ob.visible_shadow = False
# 阴影池只有 2048 页：只保留太阳+三盏主补光的投影，
# 其余（吊灯/落地灯/氛围光）全部关投影，否则 Shadow buffer full → 阴影全丢、画面发灰
_SHADOW_KEEP = ('Sun', 'Fill_A', 'Fill_B', 'Fill_C')
for ob in bpy.data.objects:
    if ob.type == 'LIGHT' and ob.name not in _SHADOW_KEEP:
        try:
            ob.data.use_shadow = False
        except Exception:
            pass

blend_path = os.path.join(HERE, "flexispot_venue.blend")
bpy.ops.wm.save_as_mainfile(filepath=blend_path)
print("SAVED BLEND ->", blend_path)

# ---- 渲染参数
try:
    scene.render.filter_size = 1.8
except Exception:
    pass
try:
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Punchy'
except Exception:
    pass
scene.view_settings.exposure = -0.05

for eng in ('BLENDER_EEVEE_NEXT', 'BLENDER_EEVEE', 'CYCLES'):
    try:
        scene.render.engine = eng
        if eng.startswith('BLENDER_EEVEE'):
            try:
                scene.eevee.taa_render_samples = 128
                scene.eevee.use_raytracing = True
                scene.eevee.use_shadows = True
                try:
                    scene.eevee.shadow_pool_size = 8192
                except Exception:
                    pass
            except Exception:
                pass
        if eng == 'CYCLES':
            scene.cycles.device = 'CPU'
            scene.cycles.samples = 64
        print("ENGINE ->", eng)
        break
    except Exception:
        continue

# ---- 轻量光晕（灯罩 / 屏幕高光的氛围）+ 未建模区域垫纯白背景
#     film_transparent 让背景输出 alpha，合成器里垫一张纯白底色：
#     墙截断面以上没有建模的部分显示为纯白，世界天光仍保留用于照明
def build_comp_tree(cnt):
    rl = cnt.nodes.new('CompositorNodeRLayers')
    white = cnt.nodes.new('CompositorNodeRGB')
    # AgX 会把线性 1.0 压成浅灰，抬高底色数值让视图变换后显示为纯白
    white.outputs[0].default_value = (100.0, 100.0, 100.0, 1.0)
    ao = cnt.nodes.new('CompositorNodeAlphaOver')
    # 5.x 插槽名为 Background/Foreground/Factor；旧版为无名顺序插槽
    try:
        ao.inputs['Factor'].default_value = 1.0
        _fg, _bg = ao.inputs['Foreground'], ao.inputs['Background']
    except Exception:
        ao.inputs[0].default_value = 1.0
        _fg, _bg = ao.inputs[0], ao.inputs[1]
    cnt.links.new(rl.outputs['Image'], _fg)             # 前景：带 alpha 的渲染图
    cnt.links.new(white.outputs[0], _bg)                # 底色：纯白
    # 终端输出节点：Blender 5.x 用 Group Output，旧版用 Composite
    try:
        out = cnt.nodes.new('NodeGroupOutput')
        cnt.interface.new_socket('Image', in_out='OUTPUT',
                                 socket_type='NodeSocketColor')
    except Exception:
        out = cnt.nodes.new('CompositorNodeComposite')
    cnt.links.new(ao.outputs['Image'], out.inputs[0])

try:
    scene.render.film_transparent = True
    if hasattr(scene, 'compositing_node_group'):        # Blender 5.x
        ng = bpy.data.node_groups.new('合成', 'CompositorNodeTree')
        build_comp_tree(ng)
        scene.compositing_node_group = ng
    else:                                               # 旧版回退
        scene.use_nodes = True
        build_comp_tree(scene.node_tree)
except Exception as e:
    print("COMPOSITOR SKIP", e)

# ---- 机位：hero 是宣传主图（一个机位一次拍全三个区）
#      近景客厅 → 中景卧室 → 远景工作 / 健身，沿对角线层层退远
# 渲染设置就绪后再存一次，保证 blend 自带完整渲染状态
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

views = [
    ("hero",  (8.50, 18.40, 8.40), (8.50, 5.30, 1.10), 35, (2200, 1238), 10.0),
    ("angle", (-3.80, 16.20, 6.40), (9.50, 5.20, 0.80), 32, (1800, 1013), 9.0),
    ("top",   (8.50, 5.30, 26.0),  (8.50, 5.31, 0.0), 40, (1400, 1750), None),
]
for tag_, loc, tgt, lens, res, fstop in views:
    cam = make_cam("Cam_" + tag_, loc, tgt, lens, fstop)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = os.path.join(HERE, "preview_venue_%s.png" % tag_)
    try:
        bpy.ops.render.render(write_still=True)
        print("RENDERED", tag_)
    except Exception as e:
        print("RENDER FAIL", tag_, e)
print("DONE")