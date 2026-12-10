# 流水线规则、执行边界、质量与效率设计

## 1. 三层职责边界（Separation of Concerns）

| 层级 | Skill | 职责边界 | 严禁越界 |
|---|---|---|---|
| **编排层** | `blender-aesthetic-auto-pipeline` | 阶段路由、迭代预算控制、检查点与回滚、Pass Gate 放行 | 不在未经诊断的情况下直接修改网格或材质 |
| **审美质检层** | `3d-visual-aesthetic-critic` | 几何/UV/贴图健康审计、批量诊断渲染、1–5 分制大师审美打分、输出 P0–P3 修复单 | 不直接对资产执行破坏性修改或覆盖源文件 |
| **执行精修层** | `tripo-blender-contour-refine` | `Face_Protect` 保护组、非破坏性 `Body_Lattice`/`Head_Lattice`、标定投影修复、PBR 材质分区、导出复检 | 不对面部做 `v.co` 直改、不做全局 `Smooth`/`Remesh` |

## 2. 执行质量护栏

1. **主次顺序不可逆**：严格遵循「大轮廓与头身比 -> 头部结构面与领口衣褶 -> 8K 贴图高清投影与接缝清理 -> PBR 材质分区与眼神光 -> 导出重导复检」。
2. **源资产只读**：所有操作在副本（`*_v1.blend` / `*_refined.glb`）上进行。
3. **双灯光质检**：几何轮廓看 `Clay / Neutral`（排除贴图干扰），材质生命力看 `Grazing / Rim`（暴露塑胶皮肤与死鱼眼）。
4. **回滚即止损**：每次迭代若未提升评分或导致 UV 拉伸，立即回滚该步；同一阶段连续 2 次无效微调即触发 Stop Condition 重新诊断。

## 3. 执行效率设计

1. **单次批量渲染（Single-Pass Batch Render）**：`render_diagnostic_suite()` 在一次 Blender 调用内完成 Front/Side/Back/Face_85mm 等多机位出图，避免 MCP 反复单帧渲染的通信开销。
2. **低采样快速几何迭代**：轮廓微调阶段强制 EEVEE `16 samples / 1024x1024`，把算力留给最终质感验收与导出复检。
3. **迭代预算上限**：Stage 0 限 1 轮，Stage 1 限 4 轮 Lattice，Stage 2 按语义分区每块 1 轮，Stage 3 限 2 轮材质 Look-Dev。
