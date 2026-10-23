# 2026 乐歌商赛 · FlexiSpot 轻快闪店+主会场 3D 建模

休息室方案：**40㎡（8m × 5m）· 四壁玻璃幕墙 · 无天花板**

## 布局

- 单人床 × 2（2.0m × 1.0m，中右区并排，含床头柜台灯）
- 按摩椅 × 2（米色布艺，左侧沿墙纵向排列）
- 咖啡吧台（2.4m 台面，红色咖啡机 + 吧凳 × 2 + 吊灯）
- FlexiSpot 升降桌 × 1（右墙展示位）+ 绿植点缀

## 文件

所有项目文件在 `flexispot-popup/` 文件夹内：

| 文件 | 说明 |
|---|---|
| `flexispot-popup/flexispot_popup_model.html` | 交互式 3D 模型（浏览器打开，环绕/俯视/入店三视角，含"导出透明PNG"按钮） |
| `flexispot-popup/flexispot_popup_transparent.png` | 透明背景渲染图（1600×1000 RGBA，无尺寸标注） |
| `flexispot-popup/flexispot_popup.glb` | AI 文生 3D 参考模型（GLB） |
| `flexispot-popup/flexispot_popup_obj.zip` | 同上 OBJ 格式 + 贴图（可导入 Blender/Unity） |
| `flexispot-popup/generated_model_viewer.html` | GLB 在线预览页 |
| `flexispot-popup/preview.png` | AI 生成模型预览图 |

> 交互模型基于 Three.js（CDN 加载），纯浏览器运行；`.glb/.obj` 为早期 AI 生成参考，精确方案以交互式模型为准。

---

## FlexiSpot S5 电动可调床 · 参数化建模（`flexispot-s5-bed/`）

FlexiSpot 家具线最具代表性的产品——**S5 电动可调床架**（Queen 尺码 2032 × 1524mm）的单品精细建模，作为闪店休息室床品的升级方案。Blender 5.2 参数化建模 + Cycles 渲染。

**还原要点**：头段 0–60° / 腿段 0–45° 双电机调节、零重力预设（头 15° + 腿 35°）、六腿钢架、床下 LED 氛围灯、床尾 FlexiSpot 丝印；床垫为整体网格程序化弯折（沿真实铰点弧长积分变形，弯折处连续无缝），可调任意姿态出图。

| 文件 / 目录 | 说明 |
|---|---|
| `build_flexispot_s5.py` | 参数化建模脚本（顶部 `PARAMS` 可换 Twin XL / Full / King 尺码与腿高；`QUICK=1` 草稿模式） |
| `flexispot_s5_base.blend` | 基础模型源文件（52 对象 / 1.3 万面，四集合组织） |
| `bedding_poster.py` | 温馨卧室副本场景：程序化床品 + 黄金时刻布光 + 微水泥墙/木地板/织物织纹 |
| `flexispot_s5_cozy.blend` | 温馨卧室场景源文件 |
| `compose_posters.py` | Pillow 海报排版脚本（改文案可重新出图） |
| `renders/` | 基础建模 7 图：平躺主视 + 正/侧/俯三视图 + 零重力 + 头段 45° |
| `renders_cozy/` | 温馨卧室场景 4 图（暖光 + 景深虚化） |
| `posters/` | 成品海报 3 张（竖版 ×2 + 横版 ×1，含中文文案） |

**运行方式**：`blender -b -P build_flexispot_s5.py`（需 Blender 5.x）；海报合成 `python compose_posters.py`（需 Pillow）。

---

## 房间空间建模（`room-space-models/`）

按手绘草图 1:1 还原的空间体块建模，全部墙体垂直，纯留白不放家具。Three.js（CDN 加载），浏览器直接打开，左键旋转 / 右键平移 / 滚轮缩放。

| 文件 | 说明 |
|---|---|
| `room-space-models/room-corner-model.html` | 墙角空间建模：左墙凹龛 A（1.0×1.8×0.4m）、后墙凹龛 B、角部落地空间 C（1.0×2.2×0.5m），带字母标签与尺寸参数 |
| `room-space-models/room-plan-model.html` | 房间整体建模：按平面图草图 1px=1cm 提取轮廓（约 8.5m 宽 × 5.3m 深，层高 2.8m），ShapeGeometry 剖分地板 + 逐边立墙，含角点标记与尺寸标注 |

---

## 商赛场地版 · 四区展厅（`flexispot-venue-3d/`）

完整商赛场地展厅：按自绘场地模型等比 ×2（≈17.0 × 10.6 m），正面全开 + 背面折线墙（截断至 2.8 m），未建模背景渲染纯白。家具紧凑收进四个展区：**卧室**（EB011 + S6 双智能床，一床演示 28° 升起、一床零重力姿态）/ **客厅**（沙发面向挂墙电视）/ **健身**（走步机 ×2 + 垫 + 振动板 + 健身椅）/ **工作区**（5 桌 5 椅）。长绒毛地毯、微水泥墙面、黄昏金布光，宣传主视角一镜全收三展区。

| 文件 | 说明 |
|---|---|
| `build_flexispot_venue.py` | 全参数化建模脚本（Blender 5.2，材质/灯光/相机/合成一体） |
| `flexispot_venue.blend` | 最新模型源文件 |
| `preview_venue_{hero,angle,top}.png` | 宣传主视角 / 3/4 视角 / 顶视布局图 |

**运行方式**：`blender -b -P build_flexispot_venue.py`（全量重建约 3 分钟）；`blender -b -P patch_top.py`（只补渲俯视图）。
