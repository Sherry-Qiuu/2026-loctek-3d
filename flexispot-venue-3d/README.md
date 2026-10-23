# 商赛场地版 · 四区展厅 3D 建模

按自绘 HTML 场地模型等比 ×2（≈17.0 × 10.6 m），正面长墙删除形成全开入口、背面折线墙保留为三个凹龛；**墙高截断至 2.8 m**，未建模背景渲染为纯白。家具紧凑收进四个展区框（标注框不建模）：

| 展区 | 位置 | 内容 |
|---|---|---|
| **B 卧室**（鼠尾草绿） | 左龛 | FlexiSpot EB011 智能床（床头升起 28° 演示）+ S6 智能床（零重力姿态：头 15° + 腿 20°，带遥控边袋）、E7 Mini 床头柜、E7 Flow 梳妆台 + Sheer 梳妆椅 + 梳妆镜 |
| **客厅**（暖陶土） | 中龛左半 | Mova Hova 三人沙发（垂直于背墙、面向电视）、XL6 Pro / Lotus 单人躺椅、CTS1 茶几、H7 C 型边几、电视 + 橡木电视柜（挂侧斜墙）、落地灯 |
| **C2 健身**（青绿点缀） | 中龛右半 | PortaGo / MotionX 走步机、DM1 / DM5 垫、VB1 振动板、Sit2Go 二合一健身椅 |
| **A 工作区**（石板灰蓝） | 右龛 | E7 Pro / E2 Essential / GD 电竞桌 等 5 桌 5 椅，一桌一椅、椅面朝桌 |

**质感细节**
- 地毯：长绒毛茸茸质感（双尺度 Voronoi 绒头凹凸 + 25 万根头发粒子立绒 + Sheen 柔光），健身垫仍为编织材质
- 智能床：黑色合金钢三段分段底座 + 六腿钢架 + 床底暖光 LED 灯带，还原 EB011 / S6 电动床架真实结构
- 墙面：微水泥/黏土墙程序化材质（手工抹面色变 + 细颗粒）
- 光照：黄昏金阳光从入口射入 + 三盏暖色补光；EEVEE Next 渲染，AgX - Punchy 色彩管理

**机位**（一镜全收三展区）
- `preview_venue_hero.png` — 宣传主视角（正面 8.4 m 高俯瞰）
- `preview_venue_angle.png` — 东南 3/4 视角
- `preview_venue_top.png` — 顶视布局图

## 文件

| 文件 | 说明 |
|---|---|
| `build_flexispot_venue.py` | 全参数化建模脚本（Blender 5.2，含材质/灯光/相机/合成，一处改数重跑即可） |
| `flexispot_venue.blend` | 最新模型源文件 |
| `patch_top.py` | 从 blend 单独补渲俯视图的快速脚本（免全量重建） |
| `preview_venue_*.png` | 三机位渲染图 |

## 运行

```bash
blender -b -P build_flexispot_venue.py      # 全量重建 + 三视图渲染（约 3 分钟）
blender -b -P patch_top.py                  # 只补渲俯视图（约 20 秒）
```
