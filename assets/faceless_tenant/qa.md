# QA report · faceless_tenant

Generated: 2026-11-28 15:24
Deliverable: `art_output/faceless_tenant/release/faceless_tenant-textured-rigged-animated.glb`
Tooling: `scripts/deliver.py` (GLB header / JSON chunk / accessor parse)

## 1. Container

| Check | Result |
|---|---|
| magic == glTF | PASS |
| version == 2 | 2 |
| header total == file size | PASS (1,457,064) |
| needs meshopt/draco | no |

## 2. Geometry

| Item | Value | Spec | Verdict |
|---|---|---|---|
| triangles | 8,129 | <= 8,000 | OVER |
| meshes | 1 | 1 (batch friendly) | PASS |
| bbox W x H x D | 0.3353 x 0.9791 x 0.2855 m | height 1.92 m | scale 1.961x |
| pivot on floor | min.y = 0.0 | bottom center | PASS |

**Scale**: Tripo normalises every model to 1 m tall and is not metric. Apply
`uniform_scale = 1.961` in the engine; do not re-export to fix size.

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

- Engine must apply uniform_scale 1.961x.
- Visual pass: open `previews/anim-<clip>.png` and confirm skinning on the worst pose.
