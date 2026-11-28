"""Asset production pipeline: reference -> model -> rig -> motion -> export.

Everything is resumable through art_output/batch_progress.json. A stage never
re-submits work that is already recorded, so re-running the script after a crash
or a new session costs nothing.

Usage:
    export G3D_PROJECT_DIR=/path/to/MyGame_AssetProduction
    python pipeline.py --stage model   [--only <asset_id>]
    python pipeline.py --stage rig     [--only <asset_id>]
    python pipeline.py --stage motion  [--only <asset_id>] [--clips idle,walk,run,alert]

Job spec lives in $G3D_PROJECT_DIR/monster_jobs.json:
{
  "jobs": [{
    "asset_id": "...",
    "spec": {"height_m": 2.0, "triangle_limit": 8000, "texture_size": 1024,
             "rig": "humanoid_biped", "skeleton_preset": "mixamo"},
    "model_prompt": "text describing the silhouette, materials, pose",
    "motions": {"idle": {"prompt": "...", "duration_seconds": 4, "play": "loop"}}
  }]
}
Reference images are resolved from art_output/selected_references.json:
    {"<asset_id>": {"bucket": "tripo-data", "key": "generate-image/.../image.png"}}
"""
import argparse, json, os, time
import tb
from config import ART, JOBS_FILE, PROGRESS

JOBS = {j["asset_id"]: j for j in json.load(open(JOBS_FILE, encoding="utf-8"))["jobs"]}
REFS_PATH = os.path.join(ART, "selected_references.json")
REFS = json.load(open(REFS_PATH, encoding="utf-8")) if os.path.exists(REFS_PATH) else {}
MV = "v3.5-20261108"


# ---------------------------------------------------------------- checkpoint
def load():
    if os.path.exists(PROGRESS):
        return json.load(open(PROGRESS, encoding="utf-8"))
    return {"batch": os.path.basename(os.path.dirname(PROGRESS)), "phase": "init", "jobs": []}


def save(p):
    p["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    os.makedirs(os.path.dirname(PROGRESS), exist_ok=True)
    json.dump(p, open(PROGRESS, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def jp(prog, aid):
    for j in prog["jobs"]:
        if j["asset_id"] == aid:
            return j
    j = {"asset_id": aid, "model": "not_started", "rig": "not_started", "clips": {}, "files": {}}
    prog["jobs"].append(j)
    return j


def wait_op(op_id, timeout=2400, interval=10):
    t0 = time.time()
    while time.time() - t0 < timeout:
        p = tb.api("/v2/studio/progress", {"ids": [op_id]})
        st = ((p.get("data") or [{}])[0] or {}).get("status", "")
        if st == "success":
            return {"ok": True}
        if st in ("failed", "cancelled", "expired"):
            return {"ok": False, "resp": p}
        time.sleep(interval)
    return {"ok": False, "resp": "timeout"}


# ------------------------------------------------------------------- export
def export_glb(project_id, name, with_animation=False, animations=None, texture_size=1024):
    """Export a GLB.

    CRITICAL: enable_bake_animation MUST be False. With True the service returns a
    file with no skin and no animation at all, silently. `animations` takes
    retarget operator ids (not motion asset ids).
    """
    body = {"animate_in_place": True, "animations": animations or [], "bake_animation_frame": 0,
            "enable_bake_animation": False, "export_orientation": "-y",
            "export_vertex_colors": False, "fbx_preset": "blender", "format": "gltf",
            "model_version": "default", "name": name, "pack_uv": False,
            "project_id": project_id, "texture_packaging": "embedded",
            "texture_size": texture_size, "with_animation": with_animation}
    r = None
    for attempt in range(4):
        r = tb.api("/v2/studio/operation/export", body)
        if r.get("code") == 0:
            break
        if r.get("code") == 12003:      # project lock held by retarget -> back off
            time.sleep(15 + attempt * 10)
            continue
        return {"error": r}
    else:
        return {"error": r}
    op = r["data"]["operator_id"]
    w = wait_op(op, timeout=1800, interval=8)
    if not w["ok"]:
        return {"error": w}
    d = tb.api("/v2/studio/operator/detail/%s" % op, None, "GET")
    return {"operator_id": op, "url": (d.get("data") or {}).get("model_url")}


def grab(url, out):
    return tb.download(url, out)


# -------------------------------------------------------------------- model
def stage_model(aid, prog):
    job, j = JOBS[aid], jp(prog, aid)
    if j.get("tripo_project_id"):
        print(aid, "model already exists:", j["tripo_project_id"])
        return
    if aid not in REFS:
        print(aid, "no reference registered in selected_references.json")
        return
    ref = REFS[aid]
    aud = tb.api("/v2/studio/audit/image", {"image": {"bucket": ref["bucket"], "key": ref["key"]}})
    if aud.get("code") != 0:
        print(aid, "audit failed:", json.dumps(aud)[:200])
        return
    spec = job["spec"]
    body = {"image": {"bucket": ref["bucket"], "key": ref["key"], "image_audit_result": "pass"},
            "prompt": job["model_prompt"], "model_version": MV,
            "geometry_quality": "standard", "texture": True, "texture_quality": "standard",
            "pbr": True, "face_limit": spec["triangle_limit"], "quad": False,
            "smart_poly": True, "generate_parts": False, "visibility": "private", "t_pose": False}
    r = tb.api("/v2/studio/operation/image_to_model", body)
    if r.get("code") != 0:
        print(aid, "MODEL SUBMIT FAILED", json.dumps(r)[:250])
        j["model"] = "blocked_%s" % r.get("code")
        j["model_error"] = json.dumps(r)[:300]
        save(prog)
        return
    op, pid = r["data"]["operator_id"], r["data"]["project_id"]
    j.update({"model": "generating", "model_operator": op, "tripo_project_id": pid})
    save(prog)
    print(aid, "model submitted", op, pid, flush=True)
    w = wait_op(op)
    if not w["ok"]:
        j["model"] = "failed"
        save(prog)
        print(aid, "generation failed", str(w)[:200])
        return
    j["model"] = "generated"
    save(prog)
    exp = export_glb(pid, "%s_raw" % aid, texture_size=JOBS[aid]["spec"].get("texture_size", 1024))
    if "error" in exp:
        j["model_export_error"] = str(exp)[:200]
        save(prog)
        return
    out = os.path.join(ART, aid, "raw", "%s_raw.glb" % aid)
    grab(exp["url"], out)
    j["files"]["raw"] = out
    save(prog)
    print(aid, "raw saved", out)


# ---------------------------------------------------------------------- rig
def stage_rig(aid, prog):
    j = jp(prog, aid)
    pid = j.get("tripo_project_id")
    if not pid:
        print(aid, "no model, skip rig")
        return
    # idempotent: a checkpoint written by an older run may only carry a status string
    rig_state = str(j.get("rig", ""))
    if j.get("rig_project") or rig_state.startswith(("done", "rigged")):
        print(aid, "rig exists, skip")
        return
    rig_type = "biped"
    rig_spec = JOBS[aid]["spec"].get("rig")
    if rig_spec in (None, "none"):
        print(aid, "spec.rig=none -> skipping rig on purpose")
        j["rig"] = "skipped_by_spec"
        save(prog)
        return
    pre = tb.api("/v2/studio/operation/pre_rig_check", {"project_id": pid})   # free, no credits
    ok = pre.get("code") == 0 and (pre.get("data") or {}).get("riggable")
    j["pre_rig"] = (pre.get("data") or {}) if pre.get("code") == 0 else pre
    save(prog)
    if not ok:
        print(aid, "not riggable", json.dumps(pre)[:200])
        j["rig"] = "not_riggable"
        save(prog)
        return
    r = None
    for attempt in range(3):
        r = tb.api("/v2/studio/operation/rigging_model", {"project_id": pid, "rig_type": rig_type})
        if r.get("code") == 0 or r.get("code") != 12003:
            break
        time.sleep(15)
    if r.get("code") != 0:
        print(aid, "rig blocked", json.dumps(r)[:200])
        j["rig"] = "blocked_%s" % r.get("code")
        save(prog)
        return
    op = r["data"]["operator_id"]
    j["rig"] = "rigging"
    save(prog)
    w = wait_op(op, timeout=2400)
    if not w["ok"]:
        j["rig"] = "failed"
        save(prog)
        print(aid, "rig failed")
        return
    j["rig"] = "rigged"
    j["rig_project"] = r["data"].get("project_id", pid)
    save(prog)
    print(aid, "rigged", flush=True)


# ------------------------------------------------------------------- motion
def stage_motion(aid, prog, clips):
    j = jp(prog, aid)
    pid = j.get("rig_project") or j.get("tripo_project_id")
    if not pid:
        print(aid, "no rig, skip motion")
        return
    for clip in clips:
        c = j["clips"].get(clip) or {}
        if c.get("retarget_op"):
            print(aid, clip, "already retargeted", c["retarget_op"])
            continue
        spec = JOBS[aid]["motions"][clip]
        if not c.get("asset_id"):
            dur = spec.get("duration_seconds")
            if not dur:
                ts = spec.get("target_seconds", 3)     # 允许 int 或 [lo, hi]
                if isinstance(ts, (list, tuple)):
                    lo, hi = (list(ts) + [3, 3])[:2]
                    dur = (lo + hi) / 2
                else:
                    dur = ts
                dur = max(1, min(10, int(round(dur))))
            r = tb.api("/v2/studio/motion/generate",
                       {"segments": [{"prompt": spec["prompt"], "duration_seconds": dur}]})
            if r.get("code") != 0:
                print(aid, clip, "motion submit FAILED", json.dumps(r)[:200])
                continue
            tid = r["data"].get("task_id") or r["data"].get("id")
            j["clips"][clip] = {"task_id": tid}
            save(prog)
            asset_id = None
            t0 = time.time()
            while time.time() - t0 < 1500:
                q = tb.api("/v2/studio/motion/get_task", {"task_id": tid})
                d = q.get("data") or {}
                if d.get("status") in ("success", "succeeded") or d.get("asset_id"):
                    asset_id = d.get("asset_id") or (d.get("asset") or {}).get("id")
                    break
                if d.get("status") in ("failed", "cancelled"):
                    break
                time.sleep(8)
            if not asset_id:
                print(aid, clip, "no asset id")
                continue
            c = j["clips"][clip] = {"task_id": tid, "asset_id": asset_id}
            save(prog)
        m = c["asset_id"]
        r = None
        for attempt in range(4):
            r = tb.api("/v2/studio/operation/retarget_model",
                       {"project_id": pid, "rig_type": "biped", "model_version": MV,
                        "motion_asset_id": m})
            if r.get("code") == 0 or r.get("code") != 12003:
                break
            time.sleep(12 + attempt * 8)
        if r.get("code") != 0:
            print(aid, clip, "retarget FAILED", json.dumps(r)[:200])
            continue
        rop = r["data"]["operator_id"]
        j["clips"][clip]["retarget_op"] = rop
        save(prog)
        w = wait_op(rop, timeout=1800)
        j["clips"][clip]["retarget_ok"] = w["ok"]
        save(prog)
        print(aid, clip, "retarget", "ok" if w["ok"] else "fail", rop, flush=True)


# ------------------------------------------------------------------ release
def stage_release(aid, prog, texture_size=None):
    from_export = export_glb
    j = jp(prog, aid)
    pid = j.get("rig_project") or j.get("tripo_project_id")
    order = ["idle", "walk", "run", "alert", "investigate", "search", "capture"]
    clips = j.get("clips") or {}
    ops = [clips[c]["retarget_op"] for c in order if (clips.get(c) or {}).get("retarget_op")]
    names = [c for c in order if (clips.get(c) or {}).get("retarget_op")]
    if not ops:
        print(aid, "no clips to export")
        return
    ts = texture_size or JOBS[aid]["spec"].get("texture_size", 1024)
    exp = from_export(pid, "%s_anim" % aid, with_animation=True, animations=ops, texture_size=ts)
    if "error" in exp:
        print(aid, "EXPORT FAILED", str(exp)[:250])
        return
    out = os.path.join(ART, aid, "release", "%s-textured-rigged-animated.glb" % aid)
    n = grab(exp["url"], out)
    j.setdefault("files", {})["release"] = out
    j["release_bytes"] = n
    j["release_clips"] = names
    j["status"] = "delivered"
    save(prog)
    print(aid, "release saved", out, n, "bytes", names)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=["model", "rig", "motion", "release", "all"])
    ap.add_argument("--only", default="")
    ap.add_argument("--clips", default="idle,walk,run,alert")
    a = ap.parse_args()
    tb.JWT_FILE = os.environ.get("G3D_JWT_FILE", tb.JWT_FILE)
    prog = load()
    ids = [x.strip() for x in a.only.split(",") if x.strip()] or list(JOBS)
    for aid in ids:
        print("==", aid, flush=True)
        if a.stage in ("model", "all"):
            stage_model(aid, prog)
        if a.stage in ("rig", "all"):
            stage_rig(aid, prog)
        if a.stage in ("motion", "all"):
            stage_motion(aid, prog, [c.strip() for c in a.clips.split(",") if c.strip()])
        if a.stage in ("release", "all"):
            stage_release(aid, prog)
    print("done")
