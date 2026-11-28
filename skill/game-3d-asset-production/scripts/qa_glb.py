"""Full QA pass over a delivered .glb: header, bbox, tris, skin, textures, clips."""
import json, struct, sys, os

PNG_MAGIC = b"\x89PNG"


def qa(path):
    raw = open(path, "rb").read()
    size = len(raw)
    magic, ver, total = struct.unpack("<III", raw[:12])
    jlen, jtype = struct.unpack("<II", raw[12:20])
    doc = json.loads(raw[20:20 + jlen].decode("utf-8"))
    # locate BIN chunk to verify buffer
    off = 20 + jlen
    blen, btype = struct.unpack("<II", raw[off:off + 8])
    bin_ok = (btype == 0x004E4942) and (off + 8 + blen <= size)

    accs = doc.get("accessors", [])
    meshes = doc.get("meshes", [])
    tris = 0
    for m in meshes:
        for p in m.get("primitives", []):
            if "indices" in p:
                tris += accs[p["indices"]].get("count", 0) // 3
            else:
                pa = accs[p["attributes"]["POSITION"]]
                tris += pa.get("count", 0) // 3
    boxes = []
    for m in meshes:
        for p in m.get("primitives", []):
            a = accs[p["attributes"]["POSITION"]]
            if "min" in a:
                mn, mx = a["min"], a["max"]
                boxes.append({"min": [round(v, 4) for v in mn], "max": [round(v, 4) for v in mx],
                              "dims_m": [round(mx[i] - mn[i], 4) for i in range(3)]})
    lo = [min(b["min"][i] for b in boxes) for i in range(3)] if boxes else None
    hi = [max(b["max"][i] for b in boxes) for i in range(3)] if boxes else None
    skins = doc.get("skins", [])
    joints = len(skins[0].get("joints", [])) if skins else 0
    anims = [{"name": a.get("name"), "channels": len(a.get("channels", []))}
             for a in doc.get("animations", [])]
    imgs = doc.get("images", [])
    mats = doc.get("materials", [])
    return {
        "file": os.path.basename(path),
        "bytes": size,
        "mb": round(size / 1048576, 2),
        "header_ok": total == size,
        "bin_chunk_ok": bin_ok,
        "meshes": len(meshes),
        "nodes": len(doc.get("nodes", [])),
        "triangles": tris,
        "bbox_min": lo, "bbox_max": hi,
        "bbox_dims_m": [round(hi[i] - lo[i], 4) for i in range(3)] if boxes else None,
        "pivot_at_ground": abs(lo[1]) < 0.002 if lo else False,
        "pivot_centered_x": abs(lo[0] + hi[0]) < 0.01 if lo else False,
        "skins": len(skins), "joints": joints,
        "animations": anims,
        "images": len(imgs), "materials": len(mats),
        "extensions_used": doc.get("extensionsUsed"),
    }


if __name__ == "__main__":
    res = [qa(p) for p in sys.argv[1:]]
    print(json.dumps(res, indent=2, ensure_ascii=False))
    if len(sys.argv) > 1:
        out = sys.argv[1].rsplit(".", 1)[0] + "-qa.json"
        json.dump(res[0] if len(res) == 1 else res, open(out, "w"), indent=2)
