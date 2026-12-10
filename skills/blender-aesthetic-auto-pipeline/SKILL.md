---
name: blender-aesthetic-auto-pipeline
description: End-to-end orchestrator for AI-assisted 3D character refinement in Blender (Tripo 8K de-lit models). Enforces strict stage order (Audit -> Holistic Lattice Contour -> HD Texture Repair -> PBR Material Separation -> Export Re-import Check), iteration budgets, checkpoint rollbacks, and Pass Gates by coordinating 3d-visual-aesthetic-critic and tripo-blender-contour-refine.
metadata:
  short-description: "Gated 5-stage 3D aesthetic refinement pipeline orchestrator"
---

# Blender Aesthetic Auto Pipeline

## Goal

Coordinate `3d-visual-aesthetic-critic` and `tripo-blender-contour-refine` in a disciplined, high-efficiency 5-stage pipeline so AI agents never tweak details out of order, waste MCP calls on redundant renders, or corrupt source assets.

## Pipeline Rules & Execution Boundaries

1. **Strict Stage Order**: Never fix textures before geometry contour passes, and never tune shaders before textures and color spaces are clean.
2. **Separation of Concerns**:
   - `3d-visual-aesthetic-critic`: Audits, batch-renders (`clay` / `neutral` / `grazing`), scores 1–5, and emits P0–P3 tickets.
   - `tripo-blender-contour-refine`: Executes non-destructive Lattice, projection/seam repair, and PBR separation.
3. **Checkpoint Before Every Stage**: Save `*_stage0.blend`, `*_stage1.blend`, etc., before advancing.
4. **Rollback on Regression**: If a refinement lowers any rubric score or introduces UV stretching/seams, revert immediately.

## 5-Stage Execution Flow (With Budgets & Gates)

### Stage 0: Freeze, Audit & Baseline (Budget: 1 pass)
- Duplicate source asset; never overwrite original `.glb`/`.blend`.
- Run `aesthetic_inspector.py` (`inspect_mesh_health`, `inspect_material_syndrome`) and `texture_material_kit.py` (`audit_materials_and_textures`, `fix_texture_colorspaces`).
- Set up ortho 4-view + 4 region 85mm cameras (`Cam_Face_85mm`, `Cam_Torso_85mm`, `Cam_Lower_85mm`, `Cam_Back_85mm`).
- Run `render_diagnostic_suite(..., modes=("clay", "neutral", "grazing"))`.
- **Pass Gate**: Facing/axes verified, `Face_Protect` vertex group created, baseline P0–P3 ticket generated.

### Stage 1: Holistic Contour & Proportion (Budget: max 4 Lattice iterations)
- Follow **Primary -> Secondary** order: `Body_Lattice` (head-to-body ratio, shoulders, torso, limbs) first, `Head_Lattice` (jaw, cheekbones, nose bridge, occiput) second.
- Inspect in `clay` + `neutral` (with ortho reference background overlay).
- **Pass Gate**: Proportion & Silhouette >= 4/5, Anatomy & Planes >= 3.5/5, zero visible UV stretch.

### Stage 2: HD Texture Restoration & Seam Cleanup (Budget: 1 pass per semantic patch)
- Process one semantic patch at a time: Face/Skin -> Hair -> Upper Garment -> Lower Garment -> Accessories.
- Apply calibrated orthographic projection baking for blurry regions, UV-masked selective sharpening where needed, and `8–16 px` margin dilation.
- **Pass Gate**: Texture HD & UV Integrity >= 4/5, zero black seam bleed or projection ghosting.

### Stage 3: PBR Material Separation & Eye Life (Budget: max 2 Look-Dev rounds)
- Separate semantic material response (`eyes`, `skin`, `hair`, `cloth`, `silk`, `leather`, `metal`) using `apply_pbr_region_preset` or semantic masks.
- Inspect under `grazing` light to confirm cornea catchlights, subtle crisp skin SSS, and non-plastic cloth.
- **Pass Gate**: PBR Material & Eye Life >= 4/5.

### Stage 4: Export & Re-import Verification (Budget: 1 pass)
- Export candidate `.glb` / `.fbx` with `Apply Modifiers` enabled.
- Re-import into a clean Blender scene and verify UV layers, 8K/4K textures, color spaces, scale, and final renders.
- **Final Gate**: Critic average >= 4.0/5 and no dimension < 3.5/5.

## Stop Conditions

- **2 consecutive failed iterations** in the same stage: halt edits, revert to last checkpoint, and re-run `3d-visual-aesthetic-critic` to re-diagnose root cause.
- **Ambiguous facing axis or broken UV**: stop immediately before Lattice or texture projection.
