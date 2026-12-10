# Stage Gates, Iteration Budgets & Rollback Rules

| Stage | Owner Skill | Max Budget | Primary Light Mode | Pass Gate | Rollback Trigger |
|---|---|---|---|---|---|
| **Stage 0: Audit & Baseline** | `3d-visual-aesthetic-critic` | 1 pass | `clay` + `neutral` + `grazing` | Axes verified, `Face_Protect` created, P0–P3 ticket logged | Missing source or ambiguous facing axis |
| **Stage 1: Contour & Proportions** | `tripo-blender-contour-refine` | 4 Lattice rounds | `clay` + `neutral` | Proportion >= 4/5, Anatomy >= 3.5/5, zero UV stretch | Silhouette worsens or 2 consecutive flat rounds |
| **Stage 2: HD Texture & Seams** | `tripo-blender-contour-refine` | 1 pass / patch | `neutral` | Texture HD >= 4/5, `sRGB`/`Non-Color` valid, 8-16px margin | Projection ghosting, hue shift, or seam bleed |
| **Stage 3: PBR & Eye Life** | `tripo-blender-contour-refine` | 2 Look-Dev rounds | `grazing` + `neutral` | PBR & Eye Life >= 4/5, zero plastic skin | Dead eyes, waxy SSS, or `Metallic=1` leak |
| **Stage 4: Export & Re-import** | `3d-visual-aesthetic-critic` | 1 pass | `neutral` + `grazing` | Re-imported GLB/FBX passes all checks; avg >= 4.0/5 | Export drops UVs, textures, or modifies scale |
