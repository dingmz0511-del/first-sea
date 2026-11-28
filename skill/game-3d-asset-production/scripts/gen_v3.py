"""v3 reference images: fix facing/camera direction, horror tone and asymmetry.

Targets only the three rejected monsters:
    distorted_doll  -> front-facing, cracked porcelain face with painted features
    pool_lurker     -> crouched predatory amphibian, wet and unsettling
    anomaly_boss    -> truly asymmetric broken-construct silhouette
"""
import json, os, sys, time
import tb

tb.JWT_FILE = os.path.join(tb.BASE_DIR, "jwtM2.txt")
ROOT = "D:/buddy CN/2026-11-26-02-41-49/Backrooms_Monster_Batch_Skill/art_output"

STYLE = (
    "AAA horror game character key art, photoreal 3D render, game-ready sculpt with clean topology, "
    "physically based materials, soft three-point studio lighting with a subtle cool rim light. "
    "Plain neutral light-gray seamless studio backdrop, single character only."
)

# hard camera lock: this is what produced the back-view doll last time
FRAMING = (
    "STRICT FRONT VIEW. The camera faces the character head-on and we see the FRONT of the body: "
    "the face, the chest and the front of both legs point directly at the viewer. "
    "Both eyes (or the face plate) fully visible and readable. "
    "Never a back view, never a rear view, never turned away, head not bowed down, no over-the-shoulder angle. "
    "Full body from the top of the head to the soles of both feet, whole figure inside the frame, "
    "standing centered, arms hanging slightly away from the torso so the silhouette is readable, "
    "evenly lit so the surface detail and material are clearly visible."
)

NEG = (
    "No text, no watermark, no logo, no frame border, no second character, no scenery, no props, "
    "no duplicate or extra limbs, no floating detached parts disconnected from the body, "
    "no blur, no motion blur, no low-detail flat shading, no sketch lineart, no cartoon or chibi style, "
    "no back view, no rear view, no faceless blank head."
)

DESIGNS = {
    "distorted_doll": (
        "Life-sized abandoned wooden marionette standing upright and facing the viewer. "
        "Head of cracked ivory porcelain with a faint glossy glaze: the face has painted features - two thin "
        "painted black eyes, one of them split by a hairline crack running down from the forehead, and a small "
        "painted closed mouth. Keep the face unmistakably a painted doll face, eerie and doll-like, not a human face. "
        "The head sits slightly tilted to one side on a thin wooden neck peg. "
        "Clearly visible spherical polished brown wooden ball joints at both shoulders, elbows, wrists, hips, "
        "knees and ankles, with thin dark gaps between the separate limb segments. "
        "Worn muted rose and beige vintage fabric dress with a frayed torn hem and visible coarse woven texture. "
        "Carved wooden hands with individual fingers, rounded wooden shoes. "
        "Varnished dark honey-brown wood with rubbed-off patches showing bare pale wood at the joints. "
        "Slight asymmetrical posture: one shoulder a little lower than the other. No strings, no puppeteer."
    ),
    "pool_lurker": (
        "Crouched amphibian humanoid predator, low and wide, torso hunched forward toward the viewer, "
        "weight on bent powerful legs, long heavy arms hanging down with the knuckles near the ground. "
        "Pale dead blue-gray skin, slick and wet with a glossy damp sheen and scattered mottled teal patches, "
        "loose folds of skin at the throat. Elongated broad skull with a wide flat mouth, "
        "small deep-set pale eyes with no visible pupil, nostril slits on top of the snout, "
        "three ribbed gill slits on each side of the thick neck. "
        "Long webbed fingers and long webbed toes with translucent gray-green webbing between them. "
        "Broad bony shoulder mass, narrow waist, visible spine ridge along the back edge of the silhouette. "
        "Menacing lurking posture, unsettling and predatory, not friendly and not cute. No tail."
    ),
    "anomaly_boss": (
        "Massive asymmetric humanoid construct, an aggregation of corrupted assets fused into one body, "
        "standing and facing the viewer. "
        "Left arm and left shoulder are clearly oversized, built from thick broken ivory mannequin shell plates; "
        "the right arm is thinner and made of mismatched smaller shell fragments held by rusted iron bands, "
        "so the two halves do not match in scale or shape. "
        "Torso of cracked ivory mannequin shells intergrown with torn strips of aged yellow floral wallpaper, "
        "the seams misaligned and overlapping, plates jutting out at different depths. "
        "Rusted orange-brown circular mechanical joint rings at shoulders, elbows, knees and hips, "
        "some rings offset and not concentric. Thick matte black cables and hoses running across the chest, "
        "around one thigh and hanging loose from the oversized shoulder. "
        "Small blank porcelain face fragment embedded off-center in the upper chest, tilted. "
        "The head is a narrow cracked mannequin skull, aligned slightly off the spine, "
        "with a rusted collar ring around the neck. "
        "Mismatched heavy legs, one shin plated with wallpaper-covered shell, the other mostly bare cable and frame. "
        "Broad slab feet. Broken, patched, wrong-looking silhouette - clearly assembled from scavenged failures, "
        "yet still a readable bipedal humanoid with two arms and two legs."
    ),
}


def submit(key, n=4, ratio="2:3"):
    prompt = " ".join([DESIGNS[key], STYLE, FRAMING, NEG])
    body = {"if_upload": True, "sketch_to_render": False, "t_pose": False,
            "model_version": "gemini_2.5_flash_image_preview",
            "gen_image_model_version": "gemini_2.5_flash_image_preview",
            "prompt": prompt, "aspect_ratio": ratio, "num_images": n}
    r = tb.api("/v2/studio/image/gen_image_v2", body)
    if r.get("code") != 0:
        return {"key": key, "error": json.dumps(r)[:250]}
    return {"key": key, "asset_id": r["data"]["asset_id"],
            "free_left": r["data"].get("remaining_free_count")}


def wait_and_fetch(asset_id, tries=80):
    for _ in range(tries):
        d = tb.api("/v2/studio/image/get_image_asset", {"asset_id": asset_id})
        data = d.get("data") or {}
        st = str(data.get("status", "")).lower()
        if st.startswith("succ"):
            return data["output"]["data"]
        if st.startswith(("fail", "expire")):
            return {"error": json.dumps(d)[:300]}
        time.sleep(5)
    return {"error": "timeout"}


def save(key, outs, tag="v3"):
    d = os.path.join(ROOT, key, "images")
    os.makedirs(d, exist_ok=True)
    rec = []
    for j, o in enumerate(outs):
        p = os.path.join(d, "%s-cand%d.png" % (tag, j + 1))
        n = tb.download(o["url"], p)
        rec.append({"path": p, "bytes": n, "bucket": o["bucket"], "key": o["key"]})
        print("   saved", os.path.basename(p), n, flush=True)
    json.dump({"asset": key, "tag": tag, "images": rec},
              open(os.path.join(d, "source-%s.json" % tag), "w"), indent=2)
    return rec


if __name__ == "__main__":
    keys = [k for k in sys.argv[1:] if k in DESIGNS] or list(DESIGNS)
    jobs = []
    for k in keys:
        r = submit(k)
        print("submit", r, flush=True)
        if "asset_id" in r:
            jobs.append(r)
        time.sleep(2)
    for j in jobs:
        print("wait", j["key"], flush=True)
        outs = wait_and_fetch(j["asset_id"])
        if isinstance(outs, dict):
            print("  fail", outs, flush=True)
            continue
        save(j["key"], outs)
    print("done")
