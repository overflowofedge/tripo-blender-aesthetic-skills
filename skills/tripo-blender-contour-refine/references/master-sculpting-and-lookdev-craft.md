# Master 3D Character Modeler Craft & Look-Dev Reference

Distilled from traditional ZBrush/Blender character production workflows for AI-assisted Tripo 8K refinement:

## 1. Primary -> Secondary -> Tertiary Hierarchy
- **Primary (Silhouette & Proportions)**: Head-to-body ratio, shoulder slope, ribcage-to-pelvis angle, limb taper, and overall 360-degree silhouette. **Never** tweak micro-details before primary forms read cleanly in a flat Clay render.
- **Secondary (Planes & Form Transitions)**: Bony landmarks (brow ridge, zygomatic arch, nasal bridge plane, gonion/jaw angle, clavicle, patella) and major drapery tension folds.
- **Tertiary (Micro-Surface)**: Fabric weave, leather grain, subtle skin pores, and fine hair flyaways. Keep tertiary bump subtle (`Strength <= 0.15`) so it never fights the primary read.

## 2. "Clay Never Lies" Rule
- High-resolution 8K de-lit textures mask weak geometry. Always inspect geometry under a **neutral grey Clay override** (`Roughness ~ 0.55`) and **Grazing Rim Light** before approving any contour edit.

## 3. CSI Rhythm & Anti-Ballooning
- Avoid uniform "inflated pillow" limbs, hair clumps, and cloth folds common in 3D AI generation.
- Look for **C-curves, S-curves, and Straight lines (CSI)** contrasting against each other: e.g., taut straight cloth over a bent knee vs. cascading gravity folds below; crisp jawline plane break vs. soft cheek curve.

## 4. Drapery & Tension Anchors
- Cloth folds radiate from **tension/pinch points** (shoulders, elbows, waistbands, belt clasps) rather than appearing as random noise.
- Ensure collars, cuffs, belts, and armor plates have readable **edge thickness** and a subtle contact shadow/ambient crease where they meet the body.

## 5. Hair Massing
- Treat hair in three tiers: (1) cranial cap volume (check back-of-head occiput so the skull isn't flat), (2) directional primary clumps following gravity/parting, (3) crisp silhouette tips. Avoid fused "helmet" edges along the forehead.

## 6. Eyes & Material Separation (The "Life" Pass)
- **Eyes**: A flat diffuse eye kills likeness faster than a 2mm nose error. Always give the cornea/eye surface `Roughness = 0.02~0.05` and `Coat Weight = 1.0` for sharp catchlights.
- **Skin SSS Discipline**: Keep `Subsurface Scale` very small (`0.003~0.015`). Oversized SSS turns ears/nose into wax and erases likeness.
- **Roughness Breakup**: Real characters have roughness contrast—glossier T-zone/lips (`0.32~0.42`), matte cheeks (`0.48~0.55`), matte wool/cotton (`0.78~0.92`), anisotropic hair (`0.30~0.42`), and true metallic hardware (`Metallic = 1.0`, `Roughness = 0.15~0.32`).
