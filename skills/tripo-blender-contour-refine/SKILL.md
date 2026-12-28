---
name: tripo-blender-contour-refine
description: Use when refining Tripo-generated 3D character models (especially 8K de-lit meshes) in Blender via Blender MCP or bpy scripts. Covers holistic full-body character fidelity (head-to-body ratio, posture, silhouette, outfit/accessories), non-destructive Lattice contour refinement, high-definition texture restoration & projection repair, PBR material region separation (skin/eyes/hair/cloth/metal), and multi-angle + grazing-light visual verification.
metadata:
  short-description: "Tripo 8K character contour, texture & PBR refinement in Blender"
---

# Tripo 8K De-lit Character Holistic Refinement (Blender MCP)

## Goal

Restore and lock **overall character likeness, full-body proportions, silhouette, high-definition textures, and physically believable materials** from four-view references when refining Tripo-generated 8K de-lit 3D models in Blender—without destroying UVs, facial topology, or clean de-lit textures.

Do **not** evaluate success by facial likeness alone. A faithful character requires:
1. **Holistic Geometry & Silhouette**: head-to-body ratio, shoulder slope, torso/waist/hip volume, limb proportions, garment drape, and detached accessories.
2. **High-Definition Texture Integrity**: crisp 8K details across face, outfit, emblems, and back/side views with zero UV seam bleed, smear, or background contamination.
3. **Material & Shader Separation**: distinct PBR response across skin, cornea/eyes, hair, fabric, leather, and metal so the character looks alive rather than plastic or flat.

## Hard Guardrails

1. **Never overwrite the source asset**: Always duplicate the imported object or work on a uniquely named candidate file (e.g., `*_refined_v1.blend` / `*_refined_v1.glb`).
2. **No direct vertex coordinate hacking on the face**: Do NOT use `v.co += ...` or `bmesh` per-vertex loops to sculpt facial features. Direct vertex edits stretch Tripo's 8K UVs and break facial symmetry.
3. **Protect facial topology**: Never run global `Smooth`, `Remesh`, or `Decimate` across the head/face. Isolate the head/face into a `Face_Protect` vertex group before any mesh cleanup.
4. **Non-destructive Lattice first**: All facial and full-body contour adjustments (jawline, cheekbones, nose bridge, head-to-body ratio, shoulder width, torso/limb volume, garment silhouette) must use a `LATTICE` modifier with small incremental steps (`0.01` to `0.04` in local lattice space) and symmetric pairing.
5. **Preserve 8K de-lit Base Color**: Do not globally shift or re-bake the de-lit 8K Base Color hues. Only repair specific blurry patches, seam bleeds, residual baked shadows, or unobserved gaps.
6. **Verify textures & materials by region, not globally**: Never assign uniform `Metallic=1` or flat `Roughness` across a merged mesh containing skin, cloth, hair, and metal.

## Workflow

### 1. Freeze, Audit & Protect
- Run `scripts/texture_material_kit.py` (`audit_materials_and_textures`) and inspect:
  - Bounding box, up/front axes (Blender glTF import usually maps front to `-Y`, up to `+Z`—verify with a quick clay/solid render before labeling cameras).
  - Vertex/face counts, UV layers, image dimensions (confirm 8K / 4K), packing status, and color spaces (`sRGB` vs `Non-Color`).
- Create a `Face_Protect` vertex group (`scripts/lattice_tuner.py:create_face_protect_group`) so any cleanup modifier or smoothing skips the face.
- Separate fused accessories (glasses, earrings, headwear/crown, belt hardware, detached hair strands) by connectivity or material before deforming the head or body.

### 2. Calibrate Holistic Verification Cameras & Diagnostic Lighting
- Run `scripts/lattice_tuner.py` (`setup_ortho_verify_cameras`) + `scripts/texture_material_kit.py` (`setup_region_closeup_cameras`, `setup_diagnostic_lights`):
  - Four **Orthographic** full-body cameras (`Cam_Front`, `Cam_Back`, `Cam_Left`, `Cam_Right`) sharing identical `ortho_scale` and centered on the model bounds.
  - **Region Close-up Cameras**: `Cam_Face_85mm` (face), `Cam_Torso_85mm` (upper garment/emblems/collar), `Cam_Lower_85mm` (lower garment/boots/hem), and `Cam_Back_85mm` (back hair/cape/details).
- Save baseline renders under **two lighting modes**:
  - `neutral`: flat/three-point neutral studio light for silhouette and Base Color checks.
  - `grazing`: rim/raking specular light to expose flat roughness, plastic skin, dead eyes, normal map noise, and UV seams.
- Overlay check: Attach the original four-view reference images as camera background images (`cam.data.show_background_images = True`, `alpha = 0.35~0.45`) on `Cam_Front`, `Cam_Back`, and `Cam_Left`/`Cam_Right` to measure full-body silhouette offsets.

### 3. Holistic Non-Destructive Lattice Contour Refinement
- Use `scripts/lattice_tuner.py` via Blender MCP:
  1. **Overall Body & Proportions first**: Create `Body_Lattice` (`z_min_ratio=0.0, z_max_ratio=1.0` or `0.0~0.75`) to align head-to-body ratio, shoulder width/slope, waist-to-hip ratio, limb thickness, and garment hem silhouette against all four ortho views.
  2. **Head & Face second**: Create `Head_Lattice` (`z_min_ratio=0.72, z_max_ratio=1.0, res_u=5, res_v=5, res_w=5`) for jawline, cheekbones, nose bridge, brow/forehead, and cranium volume.
  3. Use `KEY_BSPLINE` interpolation on all lattice axes. `create_region_lattice(...)` creates a **separate region vertex group** for the modifier; only vertices within the original mesh’s world-Z ratios can move. The default inside-only smooth falloff is 5% of total height (`falloff_ratio=0.05`, capped at half the region); exterior endpoints stay fully weighted. Do not overwrite `Face_Protect`. Make the duplicated candidate mesh single-user first. An identical repeated request preserves existing lattice controls; use a different `lattice_name` for changed bounds/resolution/falloff.
  4. Apply symmetric adjustments with `symmetric_nudge_lattice(...)` in small steps (`0.01 ~ 0.04`). For symmetric moves, a selected side receives positive `delta_x` and its mirror the negative increment; if both sides are selected, the lower-U side is the driver regardless of order. Self-mirroring center points receive Y/Z only, not X. For asymmetric hair parts, bangs, or props, use `nudge_lattice_points(...)`.
- **Do not apply (`modifier_apply`) the Lattice immediately**—keep it live (or driven by Lattice Shape Keys) until full-body visual comparison passes.

### 4. High-Definition Texture Restoration & Artifact Repair
Address blurry regions, projection smears, seam artifacts, and de-lighting defects without breaking the existing UV layout:

1. **Enforce Color Space & Texel Audit**
   - Run `fix_texture_colorspaces(obj_name)`: `Base Color` must be `sRGB`; `Metallic`, `Roughness`, `Normal`, `Bump`, `AO`, and `Mask` maps must be `Non-Color`.
   - Inspect effective texel density on key zones (face, eyes, collar/chest emblem, hands, footwear, back hair). Nominal 8K maps can still contain blurry low-density islands or stretched side-projection smears.
2. **Calibrated Multi-View Projection Baking (Primary HD Repair)**
   - When a visible region (face, chest pattern, belt, back crest) is blurry compared to the original four-view references, project the high-res reference crop onto the **existing UV layout** using calibrated orthographic cameras.
   - Filter projection weights by: (a) camera depth/occlusion, (b) surface-facing normal angle (`dot(N, view_dir)`), and (c) clean foreground reference mask.
   - Blend only across narrow overlap zones; keep front/back/side projections isolated so front hair or ear edges do not smear across the cheek.
   - Work **one semantic patch at a time** (face/skin → hair → upper garment → lower garment → accessories) and render-check each patch before advancing.
3. **Selective Super-Resolution & Detail Sharpening**
   - For regions with no sharper reference view (e.g., side cloth folds or under-arm areas), apply tile-based HD upscaling / frequency-separated sharpening **only** to the target UV island mask, preserving original de-lit hue/luminance.
   - Never run aggressive global sharpen filters that create ringing halos along UV seams or noisy skin pores.
4. **Seam Bleed, Black Border & Residual Shadow Cleanup**
   - **Seam/margin bleed**: Ensure UV bake/export uses `8–16 px` margin dilation (`bake_margin`) so mipmapping does not pull black/transparent background pixels into visible edges.
   - **Unobserved pockets & smears**: Repair armpits, inner thighs, under-chin, or stretched side seams using local Blender Texture Paint / Clone / constrained inpainting sampled from adjacent clean texels.
   - **Residual baked lighting**: If Tripo left dark shadows under hair/collar or blown-out specular spots on cloth/metal in Base Color, neutralize those local luminance spikes without shifting the character's palette.

### 5. PBR Material Separation & Liveliness Polish
Never leave a Tripo character as a single uniform `Principled BSDF`. Separate material response by semantic region (either by assigning per-face material slots or driving parameters with semantic mask maps):

- **Eyes & Cornea (Critical for likeness/life)**:
  - Lower `Roughness` to `0.02 ~ 0.05` and set `Coat Weight = 0.8 ~ 1.0`, `Coat Roughness = 0.02` so sharp catchlights appear naturally. If fused eye geometry looks flat, overlay or replace with smooth low-poly cornea domes aligned to the pupils.
- **Skin**:
  - Enable subtle `Subsurface Weight` (`0.08 ~ 0.20`) with a **very small** `Subsurface Scale` (`0.003 ~ 0.015` depending on scene unit scale) so nose wings, eyelids, and lip lines stay crisp.
  - Map `Roughness` via `ColorRamp` / `RGB Curves` (`0.38 ~ 0.55`, slightly glossier on T-zone and lips, matte on cheeks).
- **Hair**:
  - Roughness `0.28 ~ 0.45`; enable `Anisotropic` (`0.3 ~ 0.6`) or directional strand bump so hair catches natural highlights instead of looking like clay.
- **Garments, Leather & Metal**:
  - **Matte Cloth (cotton/wool/linen)**: `Metallic = 0.0`, `Roughness = 0.75 ~ 0.92`, subtle `Sheen Weight` (`0.2 ~ 0.5`), fine procedural weave micro-bump (`Strength <= 0.08`).
  - **Silk / Satin**: `Roughness = 0.30 ~ 0.48`, subtle `Anisotropic`.
  - **Leather / Vinyl**: `Roughness = 0.32 ~ 0.58`, `Coat Weight = 0.1 ~ 0.3`, fine grain bump.
  - **Metal / Gold / Armor / Jewelry**: `Metallic = 1.0` (strictly masked to metal parts only), `Roughness = 0.15 ~ 0.35`, preserve warm/cool metal tint in Base Color.
- **Micro-Normal / Detail Synthesis**:
  - When Tripo's Normal map is overly smooth or blocky, blend a subtle luminance-derived or procedural micro-bump (`Bump` node at `Distance = 0.001 ~ 0.003`, `Strength = 0.05 ~ 0.15`) to restore fabric weave, leather grain, and metal engraving.

### 6. Holistic Render-in-the-Loop Verification
After every 1–2 geometry, texture, or shader edits:
- Render **full-body** (`Cam_Front`, `Cam_Back`, `Cam_Left`, `Cam_Right`) + **region close-ups** (`Cam_Face_85mm`, `Cam_Torso_85mm`, `Cam_Lower_85mm`, `Cam_Back_85mm`).
- Check under both `neutral` and `grazing` lighting:
  - **Silhouette & Proportions**: head-to-body ratio, shoulders, torso, limbs, garment drape match all 4 references.
  - **Texture HD & Seams**: zero blur on face/emblems/hands/back, zero black edge bleed, zero projection ghosting.
  - **Material Realism**: skin is not plastic, eyes have catchlights, cloth is not shiny, metal reads as true metallic.
- If an edit worsens silhouette, texture cleanliness, or material realism, revert that step immediately.

### 7. Export & Re-import Check
- Export candidate `.glb` / `.fbx` with `Apply Modifiers` enabled (or apply validated Lattice modifiers on a duplicate), ensuring textures are packed or cleanly linked with `8–16 px` UV margin.
- Re-import the exported file into a clean Blender scene and verify:
  - All UV layers, 8K/4K textures, color spaces, and material slots survived export.
  - Scale, facing direction, silhouette, and grazing-light renders match the approved candidate.

## Stop Conditions

- If camera axis/facing direction is ambiguous, stop and run a diagnostic render before moving any lattice points or projecting textures.
- If a lattice step introduces UV stretching or facial asymmetry, revert that step immediately.
- If a texture projection or upscale patch introduces seams, color shift, or ghosting, revert that patch and recalibrate mask/camera angle.
- Never claim completion based only on facial likeness or script success—require full-body 4-view + region close-up + grazing-light visual comparison against the original four-view references.
