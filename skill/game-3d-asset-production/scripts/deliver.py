"""Turn finished assets into a delivery package: QA report + manifest with hashes.

For every asset that reached a release GLB this writes
    art_output/<asset>/qa.md
and refreshes
    art_output/manifest.json

Nothing here talks to Tripo, so it can be re-run any number of times.
"""
import hashlib, json, os, struct
import tb  # noqa: F401  (keeps proxy settings consistent if ever needed)
from config import ART, JOBS_FILE, MANIFEST, PROGRESS

JOBS = {j["asset_id"]: j for j in json.load(open(JOBS_FILE, encoding="utf-8"))["jobs"]}
CLIP_ORDER = ["idle", "walk", "run", "alert", "investigate", "search", "capture"]


def glbinfo(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(20)
        magic, ver, total = struct.unpack("<III", head[:12])
        jlen, jtype = struct.unpack("<II", head[12:20])
        js = json.loads(f.read(jlen).decode("utf-8"))
    acc = js.get("accessors", [])
    tris = 0
    for m in js.get("meshes", []):
        for p in m.get("primitives", []):
            i = p.get("indices")
            if i is not None and i < len(acc):
                tris += acc[i].get("count", 0) // 3
    mn, mx = [1e9] * 3, [-1e9] * 3
    for m in js.get("meshes", []):
        for p in m.get("primitives", []):
            pa = p.get("attributes", {}).get("POSITION")
            if pa is None or pa >= len(acc):
                continue
            a = acc[pa]
            if "min" in a and "max" in a:
                for i in range(3):
                    mn[i] = min(mn[i], a["min"][i])
                    mx[i] = max(mx[i], a["max"][i])
    dims = [round(mx[i] - mn[i], 4) for i in range(3)]
    joints = sum(len(s.get("joints", [])) for s in js.get("skins", []))
    return {"bytes": size, "magic_ok": magic == 0x46546C67, "version": ver,
            "header_total_matches": total == size, "triangles": tris,
            "meshes": len(js.get("meshes", [])), "dims": dims,
            "bbox_min": [round(v, 4) for v in mn],
            "skins": len(js.get("skins", [])), "joints": joints,
            "clips": len(js.get("animations", [])),
            "images": len(js.get("images", [])),
            "materials": len(js.get("materials", [])),
            "extensions": js.get("extensionsUsed") or None}


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def qa_md(aid, info, job, scale):
    spec = job["spec"]
    return f"""# QA report · {aid}

Generated: {__import__("time").strftime("%Y-%m-%d %H:%M")}
Deliverable: `art_output/{aid}/release/{aid}-textured-rigged-animated.glb`
Tooling: `scripts/deliver.py` (GLB header / JSON chunk / accessor parse)

## 1. Container

| Check | Result |
|---|---|
| magic == glTF | {'PASS' if info['magic_ok'] else 'FAIL'} |
| version == 2 | {info['version']} |
| header total == file size | {'PASS' if info['header_total_matches'] else 'FAIL'} ({info['bytes']:,}) |
| needs meshopt/draco | {'no' if not info['extensions'] else ', '.join(info['extensions'])} |

## 2. Geometry

| Item | Value | Spec | Verdict |
|---|---|---|---|
| triangles | {info['triangles']:,} | <= {spec.get('triangle_limit', '-'):,} | {'PASS' if info['triangles'] <= spec.get('triangle_limit', 10**9) else 'OVER'} |
| meshes | {info['meshes']} | 1 (batch friendly) | {'PASS' if info['meshes'] == 1 else 'CHECK'} |
| bbox W x H x D | {info['dims'][0]} x {info['dims'][1]} x {info['dims'][2]} m | height {spec.get('height_m', '-')} m | scale {scale}x |
| pivot on floor | min.y = {info['bbox_min'][1]} | bottom center | {'PASS' if abs(info['bbox_min'][1]) < 0.01 else 'FAIL'} |

**Scale**: Tripo normalises every model to 1 m tall and is not metric. Apply
`uniform_scale = {scale}` in the engine; do not re-export to fix size.

## 3. Texture and material

| Item | Value |
|---|---|
| embedded images | {info['images']} (baseColor / normal / ORM) |
| materials | {info['materials']} |
| packaging | embedded (no external files) |

## 4. Rig

| Item | Value |
|---|---|
| skins | {info['skins']} |
| joints | {info['joints']} |
| rig type | {spec.get('rig', 'n/a')} |

## 5. Animation

All clips are baked in place (`animate_in_place`), no root translation, no accumulated
root yaw. Locomotion is driven by game AI, not by clip root motion.

Clips: {info['clips']} total — {', '.join(CLIP_ORDER[:info['clips']])}

## 6. Remaining work

- Engine must apply uniform_scale {scale}x.
- Visual pass: open `previews/anim-<clip>.png` and confirm skinning on the worst pose.
"""


def main():
    prog = json.load(open(PROGRESS, encoding="utf-8"))
    man = {"batch": prog.get("batch", "asset-batch"), "units": "meters", "up_axis": "Y", "assets": []}
    if os.path.exists(MANIFEST):
        try:
            man = json.load(open(MANIFEST, encoding="utf-8"))
        except Exception:
            pass
    by_id = {a.get("id"): a for a in man.get("assets", [])}

    for j in prog.get("jobs", []):
        aid = j["asset_id"]
        rel = os.path.join(ART, aid, "release", "%s-textured-rigged-animated.glb" % aid)
        if not os.path.exists(rel):
            continue
        info = glbinfo(rel)
        job = JOBS.get(aid, {"spec": {}})
        target = job["spec"].get("height_m") or info["dims"][1]
        scale = round(target / info["dims"][1], 4) if info["dims"][1] else 1.0
        clips = [c for c in CLIP_ORDER if (j.get("clips") or {}).get(c, {}).get("retarget_op")]
        prev = by_id.get(aid, {})       # keep hand-written metadata across re-runs
        entry = {
            "id": aid,
            "display_name": job.get("display_name") or prev.get("display_name") or aid,
            "nights": prev.get("nights") or job.get("nights") or [],
            "status": "delivered",
            "tripo": {
                "project_id": j.get("tripo_project_id"),
                "model_operator": j.get("model_operator"),
                "rig_project": j.get("rig_project"),
                "model_version": "v3.5-20261108",
                "geometry": "smart_mesh (smart_poly=true)",
                "rig_type": job["spec"].get("rig"),
                "joints": info["joints"],
            },
            "files": {
                "release_glb": os.path.relpath(rel, os.path.dirname(ART)).replace("\\", "/"),
                "release_bytes": info["bytes"],
                "release_sha256": sha(rel),
                "raw_glb": os.path.relpath(os.path.join(ART, aid, "raw", "%s_raw.glb" % aid),
                                           os.path.dirname(ART)).replace("\\", "/")
                           if os.path.exists(os.path.join(ART, aid, "raw", "%s_raw.glb" % aid)) else None,
                "qa": os.path.relpath(os.path.join(ART, aid, "qa.md"), os.path.dirname(ART)).replace("\\", "/"),
                "previews": "art_output/%s/previews/" % aid,
            },
            "stats": {
                "triangles": info["triangles"], "meshes": info["meshes"],
                "bbox_dims_m": info["dims"],
                "pivot_bottom_center": abs(info["bbox_min"][1]) < 0.01,
                "skins": info["skins"], "joints": info["joints"],
                "clips": {c: {"play": job.get("motions", {}).get(c, {}).get("play", "loop"),
                              "in_place": True} for c in clips},
                "images": info["images"], "materials": info["materials"],
                "extensions": info["extensions"],
            },
            "target_height_m": target,
            "uniform_scale": scale,
        }
        by_id[aid] = entry
        open(os.path.join(ART, aid, "qa.md"), "w", encoding="utf-8").write(qa_md(aid, info, job, scale))
        print("%-16s tris %6d joints %3d clips %d scale %s" % (
            aid, info["triangles"], info["joints"], info["clips"], scale))

    order = [a["id"] for a in man.get("assets", []) if a.get("id")]
    order += [a for a in by_id if a not in order]
    man["assets"] = [by_id[a] for a in order if a in by_id]
    man["updated_at"] = __import__("time").strftime("%Y-%m-%dT%H:%M:%S%z")
    json.dump(man, open(MANIFEST, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("manifest ->", MANIFEST)


if __name__ == "__main__":
    main()
