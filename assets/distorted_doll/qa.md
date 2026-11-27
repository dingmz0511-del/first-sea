# QA report · distorted_doll

Generated: 2026-11-28 04:28
Deliverable: `art_output/distorted_doll/release/distorted_doll-textured-rigged-animated.glb`
Tooling: `scripts/deliver.py` (GLB header / JSON chunk / accessor parse)

## 1. Container

| Check | Result |
|---|---|
| magic == glTF | PASS |
| version == 2 | 2 |
| header total == file size | PASS (1,899,084) |
| needs meshopt/draco | no |

## 2. Geometry

| Item | Value | Spec | Verdict |
|---|---|---|---|
| triangles | 6,437 | <= 7,000 | PASS |
| meshes | 1 | 1 (batch friendly) | PASS |
| bbox W x H x D | 0.3809 x 0.998 x 0.2129 m | height 1.65 m | scale 1.6533x |
| pivot on floor | min.y = -0.0 | bottom center | PASS |

**Scale**: Tripo normalises every model to 1 m tall and is not metric. Apply
`uniform_scale = 1.6533` in the engine; do not re-export to fix size.

## 3. Texture and material

| Item | Value |
|---|---|
| embedded images | 3 (baseColor / normal / ORM) |
| materials | 1 |
| packaging | embedded (no external files) |

## 4. Rig

| Item | Value |
|---|---|
| skins | 1 |
| joints | 78 |
| rig type | humanoid_biped |

## 5. Animation

All clips are baked in place (`animate_in_place`), no root translation, no accumulated
root yaw. Locomotion is driven by game AI, not by clip root motion.

Clips: 7 total — idle, walk, run, alert, investigate, search, capture

## 6. Remaining work

- Engine must apply uniform_scale 1.6533x.
- Visual pass: open `previews/anim-<clip>.png` and confirm skinning on the worst pose.
