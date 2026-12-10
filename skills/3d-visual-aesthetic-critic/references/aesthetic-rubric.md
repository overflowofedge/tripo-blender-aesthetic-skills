# Master 3D Character Aesthetic Rubric (1–5 Scale)

Pass threshold for production delivery: **Average >= 4.0** and **no single dimension < 3.5**.

| Dimension | 1–2 (Reject / Major Rework) | 3 (Acceptable Draft) | 4–5 (Master Production Quality) |
|---|---|---|---|
| **1. Proportion & Silhouette** | Wrong head-to-body ratio, stiff/tilted posture, silhouette drifts noticeably from 4-view refs. | Basic proportions match front view, but side/back silhouette or shoulder slope feels flat or off. | Crisp 360-degree silhouette matching all 4 views; clear CSI (Curve-Straight-Intersection) rhythm. |
| **2. Anatomy & Plane Clarity** | "Melted clay" face, flat occiput/back of skull, missing jaw/cheekbone plane breaks, balloon limbs. | Recognizable face in front view, slight flatness in 3/4 or profile; neck/clavicle transitions soft. | Strong bony landmarks (brow, zygomatic arch, jaw angle, clavicle); natural cranial volume in 360 views. |
| **3. Garment Drapery & Accessories** | Uniform noisy wrinkles or puffy blobs; glasses/earrings/straps fused into skin or hair. | Major garments readable, but collar/cuff/belt edges lack crisp thickness or tension folds. | Tension-driven folds radiating from pinch points; clean edge thickness; separated crisp accessories. |
| **4. Texture HD & UV Integrity** | Blurry face/emblems, projection ghosting across cheek/ears, black UV seam bleed, baked hard shadows. | Face sharp, but torso/back/shoes blurry or minor seam smear under close-up inspection. | Crisp 8K/4K detail across face, emblems, hands, and back; clean de-lit albedo; 8-16px seam margin. |
| **5. PBR Material & Eye Life** | Single uniform plastic shader; dead matte eyes; `Metallic=1` leaking onto skin/cloth. | Basic skin/cloth separation, but eyes lack catchlight or fabric/leather feel uniform under grazing light. | Sharp cornea catchlights; subtle crisp SSS on skin; matte cloth sheen; anisotropic hair; true metal. |
| **6. Technical & Export** | Floating debris islands, unapplied non-uniform scale, wrong `sRGB`/`Non-Color` slots, broken export. | Clean mesh, minor `Z=0` contact offset or unpacked external texture paths. | Zero floating noise, grounded `Z=0`, clean transforms, verified color spaces, re-import tested. |
