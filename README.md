# Tripo Blender Aesthetic Skills

一套面向 **AI Coding Agent（Codex / Claude Code）+ Blender MCP** 的角色模型精修与视觉审美技能套件，专门解决 **Tripo（8K 去光照）等四视图生成 3D 角色模型** 在精修过程中“容易改崩五官、只看脸不看整体、贴图局部发糊、材质像塑料假人”的痛点。

将顶级角色建模师的**“大形体优先 → 结构面转折 → 衣褶/发束体块 → 眼神光与材质分离 → 双灯光质检”**经验，固化为可自动执行的 **3 个互补 Skill + Blender Python 工具脚本**。

---

## 技能架构与职责边界

1. **`blender-aesthetic-auto-pipeline`（总控流水线）**
   - 严格控制执行顺序（Stage 0 体检 → Stage 1 全身/面部晶格轮廓 → Stage 2 贴图高清修复 → Stage 3 PBR 材质分区 → Stage 4 导出重导复检）。
   - 规定迭代预算、检查点回滚机制与 Stop Conditions，防止 AI 盲目试错。

2. **`3d-visual-aesthetic-critic`（视觉审美质检官）**
   - 融合顶级建模师的 1–5 分制审美评估标准（头身比、颅骨后脑勺体块、CSI 剪影节奏、衣褶张力与边缘厚度、眼神光与皮肤透光感）。
   - 内置 `scripts/aesthetic_inspector.py`：一键检查悬浮噪点、地面贴合、UV 零面积面、色彩空间错误、单材质综合症，并在单次调用内批量渲染多机位诊断图。

3. **`tripo-blender-contour-refine`（非破坏性精修执行器）**
   - 禁止直接改面部顶点坐标或全局 `Smooth/Remesh`，通过 `Face_Protect` 顶点组 + B-Spline `LATTICE` 对称微调保护 8K UV。区域晶格使用独立的顶点权重，范围外顶点不受该晶格影响；对称移动不会改变中心轴的 X 坐标。
   - 内置 `scripts/lattice_tuner.py` 与 `scripts/texture_material_kit.py`：提供正交四视图 + 4 组 85mm 局部特写相机、中性光/掠射高光切换、色彩空间自动修复与分区域 PBR 预设。

---

## 目录结构

```text
tripo-blender-aesthetic-skills/
├── install.ps1                                  # Windows 一键安装到 Codex / Agents skills
├── docs/pipeline-rules-and-boundaries.md        # 流水线规则、边界、质量与效率设计
└── skills/
    ├── blender-aesthetic-auto-pipeline/         # 总控编排 Skill
    ├── 3d-visual-aesthetic-critic/              # 审美评估与主动体检 Skill + 脚本
    └── tripo-blender-contour-refine/            # 轮廓/贴图/材质精修 Skill + 脚本
```

---

## 快速安装（Windows PowerShell）

```powershell
git clone https://github.com/overflowofedge/tripo-blender-aesthetic-skills.git
cd tripo-blender-aesthetic-skills
.\install.ps1
```

默认会安装到 `%USERPROFILE%\.codex\skills\`（如需同时安装到 `.agents\skills\`，可加 `-IncludeAgents` 参数）。

## 使用方式

在 Codex 中直接通过 `$` 调用对应 Skill：

- **跑完整自动流水线**：
  `使用 $blender-aesthetic-auto-pipeline 对当前 Tripo 角色模型进行全面体检、整体与面部轮廓校准、贴图高清修复、PBR 材质分区与导出复检。`
- **单独做审美主动挑刺与体检**：
  `使用 $3d-visual-aesthetic-critic 检查当前模型的比例、结构面、UV 与材质问题，给出 P0-P3 修复方案。`
- **单独做晶格轮廓与材质精修**：
  `使用 $tripo-blender-contour-refine 架设正交与特写相机，用 Lattice 对照四视图微调轮廓并优化眼神光与皮肤质感。`

## 晶格回归测试（无需模型、GPU 或 MCP）

在仓库根目录使用 Blender 的命令行运行：

```powershell
blender --background --factory-startup --python-exit-code 1 --python tests/test_lattice_tuner.py
```

测试基于合成网格，验证区域外顶点零位移、范围内晶格生效、UV/原始顶点坐标不变、对称中心轴、重复调用和非法参数。实际角色仍需要按技能流程进行四视图、贴图和材质验收。

已安装旧版技能的用户可在仓库执行 `git pull` 后重新运行 `install.ps1`。已有晶格在名称、连接、分辨率和几何边界都与新请求一致且未设置手工权重组时，可通过相同调用补充区域权重并保留原控制点；其他情况不会覆盖已有晶格，需使用新名称或先在副本中检查。
