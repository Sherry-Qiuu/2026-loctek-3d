# 2026 乐歌商赛 · FlexiSpot 轻快闪店 3D 建模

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
