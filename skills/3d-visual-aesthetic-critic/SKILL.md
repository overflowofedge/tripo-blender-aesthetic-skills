---
name: 3d-visual-aesthetic-critic
description: Proactive visual aesthetic critic and technical health auditor for 3D character models in Blender. Evaluates models like a senior character artist across 6 dimensions (1-5 rubric) using Clay, Neutral, and Grazing-light batch renders, detects floating islands, UV issues, color space errors, and single-material plastic syndrome, and outputs prioritized P0-P3 fix tickets.
metadata:
  short-description: "Proactive 3D character aesthetic critic & health auditor"
---

# 3D Visual Aesthetic Critic

## Goal

Actively inspect, diagnose, and score 3D character models in Blender—combining **automated geometry/UV/material telemetry** with **senior character artist visual critique**—and produce a concrete, prioritized **P0–P3 Fix Ticket** without waiting for the user to point out flaws.

## Execution Boundary

- **Read-Only Critic**: This skill audits, renders, scores, and prescribes fixes. It does **not** perform destructive mesh edits or overwrite source assets.
- **Single-Pass Batch Rendering**: Use `scripts/aesthetic_inspector.py:render_diagnostic_suite(...)` to render multiple cameras and lighting modes (`neutral`, `grazing`, `clay`) in one Blender execution at fast preview settings (`16 samples`, `1024x1024`) to maximize MCP efficiency.

## Protocol

### 1. Run Automated Technical & Material Audit
Run `scripts/aesthetic_inspector.py`:
- `inspect_mesh_health(obj_name)`: Check vertex/face counts, unapplied transforms, ground contact (`Z_min`), loose/floating islands, and zero-area UV faces.
- `inspect_material_syndrome(obj_name)`: Detect "Single-Material Plastic Syndrome" (all faces sharing 1 material with uniform roughness/metallic), `sRGB` vs `Non-Color` color space bugs, and texture resolution/packing.

### 2. Run Multi-Mode Batch Diagnostic Render
Render the character under **three diagnostic lenses**:
1. **`clay`** (grey `Roughness=0.55` override): Strips away 8K texture illusions to expose flat skulls, melted facial planes, stiff posture, and balloon-like cloth/hair.
2. **`neutral`** (balanced 3-point light): Checks 4-view reference fidelity, head-to-body ratio, Base Color cleanliness, and UV seam bleed.
3. **`grazing`** (raking rim light): Exposes dead eyes (missing catchlights), plastic skin, flat cloth roughness, and blocky normal artifacts.

### 3. Score Against the Master Rubric (1–5 Scale)
Read `references/aesthetic-rubric.md` and score all 6 dimensions:
1. **Proportion & Silhouette** (head-to-body ratio, shoulder/hip balance, 4-view silhouette match, CSI rhythm).
2. **Anatomy & Plane Clarity** (occiput/cranium volume, brow/cheek/jaw plane breaks, neck/clavicle structure).
3. **Garment Drapery & Accessory Separation** (tension-driven folds, crisp edge thickness, non-fused glasses/straps/jewelry).
4. **Texture HD & UV Integrity** (sharpness on face/emblems/back, zero projection smear, zero black seam bleed).
5. **PBR Material Separation & Eye Life** (cornea catchlights, subtle skin SSS, matte cloth vs anisotropic hair vs `Metallic=1` hardware).
6. **Technical & Export Readiness** (grounded `Z=0`, zero floating noise islands, clean transforms, correct color spaces).

### 4. Output Prioritized P0–P3 Fix Ticket
Always report findings as an actionable repair list:
- **P0 (Blocker)**: Wrong facing/scale, floating mesh debris, missing UV/textures, `Non-Color` applied to Base Color or `sRGB` applied to Normal/Roughness.
- **P1 (Major Likeness / Form)**: Head-to-body mismatch, flat back of head, wide/narrow jaw, fused accessories, blurry face/emblem texture.
- **P2 (Material / Look-Dev)**: Single-material plastic look, dead eyes without catchlights, missing cloth/metal PBR separation, UV seam bleed.
- **P3 (Polish)**: Micro-roughness breakup, subtle cloth weave/leather grain bump, minor silhouette CSI rhythm polish.

Each ticket item must specify: `[Priority] Target Region | Evidence Camera | Root Cause | Recommended Fix Tool` (e.g., `Body_Lattice`, `Head_Lattice`, `fix_texture_colorspaces`, `apply_pbr_region_preset`, or calibrated projection bake).
