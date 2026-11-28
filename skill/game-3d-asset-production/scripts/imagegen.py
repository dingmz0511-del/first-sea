"""Tripo 站内参考图全自动生产：纯文字 -> 正面全身图 -> 四视图 -> 多视图建模。

不需要任何外部生图工具。整条链路都跑在 Tripo 自己的额度里（生图池与建模池分开）。

三个子命令，全部可断点续跑（结果写到 art_output/<asset>/images/*.json）：

    python imagegen.py front  --asset faceless_tenant [--n 1] [--ratio 2:3] [--tpose]
    python imagegen.py multiview --asset faceless_tenant        # 读 source-front.json 里已审计的正面图
    python imagegen.py model  --asset faceless_tenant [--face-limit 8000]

设计提示词从 monster_jobs.json 的 `design_prompt` 字段读（没有就用 --prompt 直接给）。
脚本会自动拼上 STYLE / FRAMING / NEG 三段，所以项目里只写角色本身长什么样。
"""
import argparse, json, os, sys, time

import config
import tb

MODEL_VERSION = "v3.5-20261108"
IMG_MODEL = "gemini_2.5_flash_image_preview"      # 便宜、稳定、支持 t_pose
T_POSE_TEMPLATE = "df794819-9d0d-483f-a932-f701828402ab"   # /v2/studio/image/available_templates

# ---------------------------------------------------------------- prompt 装配
# 这三段是跨项目复用的「镜头与工艺约束」，和具体怪物无关。
STYLE = (
    "AAA horror game character key art, photoreal 3D render, game-ready sculpt with clean topology, "
    "physically based materials, soft three-point studio lighting with a subtle cool rim light. "
    "Plain neutral light-gray seamless studio backdrop, single character only."
)

FRAMING = (
    "STRICT FRONT VIEW. The camera faces the character head-on and we see the FRONT of the body: "
    "the face, the chest and the front of both legs point directly at the viewer. "
    "Never a back view, never a rear view, never turned away, head not bowed down, no over-the-shoulder angle. "
    "Full body from the top of the head to the soles of both feet, whole figure inside the frame, "
    "standing centered, arms hanging slightly away from the torso so the silhouette is readable, "
    "evenly lit so the surface detail and material are clearly visible."
)

NEG = (
    "No text, no watermark, no logo, no frame border, no second character, no scenery, no props, "
    "no duplicate or extra limbs, no floating detached parts disconnected from the body, "
    "no bony spikes along the spine, no dorsal fins, no horns, no extra hands, no third arm, "
    "no blur, no motion blur, no low-detail flat shading, no sketch lineart, no cartoon or chibi style, "
    "no back view, no rear view, no faceless blank head."
)


# 驼背 / 前倾 / 侧向剪影是特征的角色，正面图读不出脊柱弧度，必须换锚点视角。
THREEQUARTER = (
    "STRICT THREE-QUARTER FRONT VIEW from the character's left side, camera at about 40 degrees: "
    "we read the face, the chest and the whole curve of the spine in profile at the same time. "
    "The hunched upper back, the forward-thrust neck and the hanging head must be clearly visible as a curved "
    "silhouette against the backdrop. Never a straight back, never a symmetric head-on angle, never a back view. "
    "Full body from the top of the head to the soles of both feet, whole figure inside the frame, "
    "arms hanging clear of the torso, evenly lit so surface detail is readable."
)

PROFILE = (
    "STRICT LEFT PROFILE VIEW, camera exactly 90 degrees from the character's left side so the spine reads as a "
    "single silhouette line. The hunched upper back, forward neck and hanging head must form an unmistakable "
    "curve. Only one arm and one leg visible, the other pair hidden behind. Never a front view, never a back view. "
    "Full body from the top of the head to the soles of the feet, whole figure inside the frame."
)

ANGLES = {"front": FRAMING, "threequarter": THREEQUARTER, "side": PROFILE}


def assemble(design_prompt, angle="front", neg_extra=""):
    parts = [design_prompt.strip(), STYLE, ANGLES[angle], NEG]
    if neg_extra and neg_extra.strip():
        parts.append(neg_extra.strip())
    return "\n\n".join(parts)


# ---------------------------------------------------------------- 基础 IO
def _img_dir(asset):
    d = os.path.join(config.ART, asset, "images")
    os.makedirs(d, exist_ok=True)
    return d


def _jobs():
    if not os.path.exists(config.JOBS_FILE):
        return {}
    d = json.load(open(config.JOBS_FILE, encoding="utf-8"))
    return {j["asset_id"]: j for j in d.get("jobs", [])}


def design_prompt(asset, override=None):
    if override:
        return override
    j = _jobs().get(asset) or {}
    for k in ("design_prompt", "art_prompt", "reference_prompt"):
        if j.get(k):
            return j[k]
    raise SystemExit(
        f"{asset}: no design prompt. Add `design_prompt` to monster_jobs.json or pass --prompt."
    )


def design_neg(asset):
    """每条资产可选的额外负向词（项目级，不进通用 NEG）。"""
    j = _jobs().get(asset) or {}
    return j.get("neg_extra") or ""


def _save_json(path, obj):
    json.dump(obj, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def _load_json(path):
    return json.load(open(path, encoding="utf-8")) if os.path.exists(path) else None


# ---------------------------------------------------------------- 1. 正面图
def wait_image(asset_id, tries=90, gap=5):
    """轮询图片任务。返回 output.data 列表，失败返回 {'error':...}。"""
    last = ""
    for _ in range(tries):
        d = tb.api("/v2/studio/image/get_image_asset", {"asset_id": asset_id})
        data = d.get("data") or {}
        st = str(data.get("status", "")).lower()
        last = st
        if st.startswith("succ"):
            return data["output"]["data"]
        if st.startswith(("fail", "expire")):
            return {"error": json.dumps(d, ensure_ascii=False)[:300]}
        time.sleep(gap)
    return {"error": "timeout, last status=" + last}


def audit(image, source="generate"):
    """给一张图打审计戳。没这一步，下游一律报 11002。"""
    body = {"image": {"bucket": image["bucket"], "key": image["key"],
                      "image_source": source, "image_audit_result": "pass"}}
    r = tb.api("/v2/studio/audit/image", body)
    ok = r.get("code") == 0
    print(f"  audit {'pass' if ok else 'FAIL ' + str(r.get('message'))[:80]}")
    return ok


def gen_front(asset, n=1, ratio="2:3", t_pose=False, prompt=None, angle="front"):
    prompt = assemble(design_prompt(asset, prompt), angle, design_neg(asset))
    body = {
        "if_upload": True, "sketch_to_render": False, "t_pose": bool(t_pose),
        "model_version": IMG_MODEL, "gen_image_model_version": IMG_MODEL,
        "prompt": prompt, "aspect_ratio": ratio, "num_images": n,
    }
    print(f"[front] {asset} n={n} ratio={ratio} t_pose={t_pose}")
    r = tb.api("/v2/studio/image/gen_image_v2", body)
    if r.get("code") != 0:
        raise SystemExit(f"gen_image_v2 failed: {r.get('code')} {r.get('message')}")
    asset_id = r["data"]["asset_id"]
    print("  image task", asset_id, "| free_left", r["data"].get("remaining_free_count"))
    outs = wait_image(asset_id)
    if isinstance(outs, dict):
        raise SystemExit("image failed: " + str(outs))
    d = _img_dir(asset)
    rec = []
    for i, o in enumerate(outs):
        stem = "front" if angle == "front" else "anchor-" + angle
        p = os.path.join(d, "%s-cand%d.png" % (stem, i + 1))
        rec.append({"path": p, "bytes": tb.download(o["url"], p),
                    "bucket": o["bucket"], "key": o["key"],
                    "image_audit_result": o.get("image_audit_result")})
        audit(rec[-1])
        print("  saved", os.path.basename(p), rec[-1]["bytes"])
    _save_json(os.path.join(d, "source-front.json"),
               {"asset": asset, "image_asset_id": asset_id, "model": IMG_MODEL, "angle": angle,
                "t_pose": bool(t_pose), "ratio": ratio, "images": rec})
    print("  -> pick one, copy it to front-final.png, then run `multiview`")
    return rec


# ---------------------------------------------------------------- 2. 四视图
def gen_multiview(asset, pick=0):
    """正面图 -> 四视图（front / left / back / right 的顺序由服务端固定）。"""
    d = _img_dir(asset)
    src = _load_json(os.path.join(d, "source-front.json"))
    if not src:
        raise SystemExit("run `front` first (no source-front.json)")
    img = src["images"][pick]
    image = {"bucket": img["bucket"], "key": img["key"],
             "image_source": "generate", "image_audit_result": "pass"}
    print(f"[multiview] {asset} from {os.path.basename(img['path'])}")
    r = tb.api("/v2/studio/image/gen_multiview", {"image": image})
    if r.get("code") != 0:
        raise SystemExit(f"gen_multiview failed: {r.get('code')} {r.get('message')}")
    task = r["data"]["asset_id"]
    print("  task", task)
    outs = wait_image(task)
    if isinstance(outs, dict):
        raise SystemExit("multiview failed: " + str(outs))
    rec = []
    for i, o in enumerate(outs):
        p = os.path.join(d, "view-%d.png" % i)
        rec.append({"path": p, "index": i, "bytes": tb.download(o["url"], p),
                    "bucket": o["bucket"], "key": o["key"]})
        audit(rec[-1])
        print("  saved", os.path.basename(p))
    _save_json(os.path.join(d, "source-multiview.json"),
               {"asset": asset, "task_id": task, "order": ["front", "left", "back", "right"],
                "images": rec})
    print("  -> check consistency (shape / pose / proportions / material), then run `model`")
    return rec


# ---------------------------------------------------------------- 3. 多视图建模
def multiview_to_model(asset, face_limit=None, quality="detailed", extra_prompt=None):
    d = _img_dir(asset)
    mv = _load_json(os.path.join(d, "source-multiview.json"))
    if not mv or len(mv.get("images", [])) < 4:
        raise SystemExit("run `multiview` first (need 4 views)")
    images = [{"bucket": x["bucket"], "key": x["key"],
               "image_source": "generate", "image_audit_result": "pass"} for x in mv["images"][:4]]
    body = {
        "image": images,                 # ← 字段名是单数 image，值是数组
        "model_version": MODEL_VERSION,
        "smart_poly": True, "quad": False,
        "geometry_quality": quality, "texture_quality": quality,
        "texture": True, "pbr": True,      # 少了这两个，导出的 GLB 没有贴图（round8 踩过）
    }
    if face_limit:
        body["face_limit"] = int(face_limit)
    if extra_prompt:
        body["prompt"] = extra_prompt
    print(f"[model] {asset} 4 views -> Smart Mesh")
    r = tb.api("/v2/studio/operation/multiview_to_model", body)
    if r.get("code") != 0:
        raise SystemExit(f"multiview_to_model failed: {r.get('code')} {r.get('message')}")
    pid = r["data"].get("project_id") or r["data"].get("asset_id")
    print("  project", pid)
    _save_json(os.path.join(d, "source-model.json"), {"asset": asset, "project_id": pid})
    return pid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["front", "multiview", "model"])
    ap.add_argument("--asset", required=True)
    ap.add_argument("--prompt")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--ratio", default="2:3")
    ap.add_argument("--tpose", action="store_true")
    ap.add_argument("--angle", default="front", choices=["front", "threequarter", "side"])
    ap.add_argument("--pick", type=int, default=0)
    ap.add_argument("--face-limit", type=int)
    ap.add_argument("--quality", default="detailed")
    a = ap.parse_args()
    if a.cmd == "front":
        gen_front(a.asset, a.n, a.ratio, a.tpose, a.prompt, a.angle)
    elif a.cmd == "multiview":
        gen_multiview(a.asset, a.pick)
    else:
        multiview_to_model(a.asset, a.face_limit, a.quality)


if __name__ == "__main__":
    main()
