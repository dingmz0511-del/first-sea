# QA report · listener_v2

Generated: 2026-11-28 15:24
Deliverable: `art_output/listener_v2/release/listener_v2-textured-rigged-animated.glb`
Tooling: `scripts/deliver.py` (GLB header / JSON chunk / accessor parse)

## 1. Container

| Check | Result |
|---|---|
| magic == glTF | PASS |
| version == 2 | 2 |
| header total == file size | PASS (1,732,624) |
| needs meshopt/draco | no |

## 2. Geometry

| Item | Value | Spec | Verdict |
|---|---|---|---|
| triangles | 11,165 | <= 8,000 | OVER |
| meshes | 1 | 1 (batch friendly) | PASS |
| bbox W x H x D | 0.3813 x 0.9791 x 0.1552 m | height 1.85 m | scale 1.8895x |
| pivot on floor | min.y = -0.0 | bottom center | PASS |

**Scale**: Tripo normalises every model to 1 m tall and is not metric. Apply
`uniform_scale = 1.8895` in the engine; do not re-export to fix size.

## 3. Texture and material

| Item | Value |
|---|---|
| embedded images | 1 (baseColor / normal / ORM) |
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

- Engine must apply uniform_scale 1.8895x.
- Visual pass: open `previews/anim-<clip>.png` and confirm skinning on the worst pose.
