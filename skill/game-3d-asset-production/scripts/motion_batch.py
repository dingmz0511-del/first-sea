"""Batch-fill every clip declared in monster_jobs.json.

Two-phase, because Tripo renders motions server-side:
  1. submit every missing clip at once (they run concurrently on their side)
  2. poll all tasks, then retarget serially (retarget takes a per-project lock)

That beats one-clip-at-a-time by roughly 3x on a 5-model batch, and it is fully
resumable: anything with an asset_id or retarget_op is skipped.

    export G3D_PROJECT_DIR=/path/to/project
    python motion_batch.py                 # all assets, all missing clips
    python motion_batch.py --only smiler   # one asset
"""
import argparse, json, os, time
import tb
from config import ART, JOBS_FILE
from pipeline import jp, load, save, wait_op

JOBS = {j["asset_id"]: j for j in json.load(open(JOBS_FILE, encoding="utf-8"))["jobs"]}
MV = "v3.5-20261108"


def dur(spec):
    d = spec.get("duration_seconds")
    if d:
        return max(1, min(10, int(d)))
    lo, hi = spec.get("target_seconds", [3, 3])
    return max(1, min(10, int(round((lo + hi) / 2))))


def submit_all(prog, ids):
    pending = []
    for aid in ids:
        j = jp(prog, aid)
        if not (j.get("rig_project") or j.get("tripo_project_id")):
            print(aid, "no rig, skip")
            continue
        for clip, spec in JOBS[aid].get("motions", {}).items():
            c = j["clips"].setdefault(clip, {})
            if c.get("asset_id") or c.get("retarget_op"):
                continue
            r = tb.api("/v2/studio/motion/generate",
                       {"segments": [{"prompt": spec["prompt"], "duration_seconds": dur(spec)}]})
            if r.get("code") != 0:
                print("  SUBMIT FAIL", aid, clip, json.dumps(r)[:180])
                c["submit_error"] = json.dumps(r)[:200]
                continue
            tid = r["data"].get("task_id") or r["data"].get("id")
            c["task_id"] = tid
            pending.append((aid, clip, tid))
            print("  submitted", aid, clip, tid, flush=True)
            time.sleep(1)
    save(prog)
    return pending


def poll_all(prog, pending, timeout=1800):
    t0 = time.time()
    todo = {(a, c): t for a, c, t in pending}
    while todo and time.time() - t0 < timeout:
        for key in list(todo):
            aid, clip = key
            q = tb.api("/v2/studio/motion/get_task", {"task_id": todo[key]})
            d = q.get("data") or {}
            st = str(d.get("status", "")).lower()
            m = d.get("asset_id") or (d.get("asset") or {}).get("id")
            if m:
                jp(prog, aid)["clips"][clip]["asset_id"] = m
                print("  ready", aid, clip, m, flush=True)
                save(prog)
                todo.pop(key)
            elif st.startswith(("fail", "cancel", "expire")):
                jp(prog, aid)["clips"][clip]["motion_failed"] = json.dumps(q)[:200]
                print("  FAILED", aid, clip, st, flush=True)
                save(prog)
                todo.pop(key)
        if todo:
            time.sleep(8)
    return todo


def retarget_all(prog, ids):
    for aid in ids:
        j = jp(prog, aid)
        pid = j.get("rig_project") or j.get("tripo_project_id")
        if not pid:
            continue
        for clip in JOBS[aid].get("motions", {}):
            c = j["clips"].get(clip) or {}
            if c.get("retarget_op") or not c.get("asset_id"):
                continue
            r = None
            for attempt in range(4):
                r = tb.api("/v2/studio/operation/retarget_model",
                           {"project_id": pid, "rig_type": "biped",
                            "model_version": MV, "motion_asset_id": c["asset_id"]})
                if r.get("code") == 0 or r.get("code") != 12003:
                    break
                time.sleep(12 + attempt * 8)
            if r.get("code") != 0:
                print("  RETARGET FAIL", aid, clip, json.dumps(r)[:180])
                c["retarget_error"] = json.dumps(r)[:200]
                save(prog)
                continue
            rop = r["data"]["operator_id"]
            c["retarget_op"] = rop
            save(prog)
            w = wait_op(rop, timeout=1200)
            c["retarget_ok"] = w["ok"]
            save(prog)
            print("  retarget", aid, clip, "ok" if w["ok"] else "FAIL", rop, flush=True)
            time.sleep(2)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--jwt", default="")
    a = ap.parse_args()
    if a.jwt:
        tb.JWT_FILE = a.jwt
    prog = load()
    ids = [x.strip() for x in a.only.split(",") if x.strip()] or list(JOBS)
    pend = submit_all(prog, ids)
    if pend:
        print("polling", len(pend), "tasks", flush=True)
        left = poll_all(prog, pend)
        if left:
            print("still pending:", list(left))
    retarget_all(prog, ids)
    print("done")
