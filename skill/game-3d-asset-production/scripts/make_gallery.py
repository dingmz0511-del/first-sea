"""Build a self-contained gallery comparing the reference art with the rigged model."""
import base64, json, os

ART = "D:/buddy CN/2026-11-26-02-41-49/Backrooms_Monster_Batch_Skill/art_output"
OUT = os.path.join(ART, "五怪成品对比.html")
ORDER = ["listener", "distorted_doll", "smiler", "pool_lurker", "anomaly_boss"]
CN = {"listener": ("窃听者", "The Listener", "N2 · N6"),
      "distorted_doll": ("异常木偶", "Distorted Doll", "N1 · N5"),
      "smiler": ("暗笑者", "The Smiler", "N3 · N7"),
      "pool_lurker": ("水下潜伏者", "Pool Lurker", "N4"),
      "anomaly_boss": ("错误聚合体", "Anomaly Boss", "N7")}
ACC = {"listener": "#7f9bb5", "distorted_doll": "#c09080", "smiler": "#8f8fb8",
       "pool_lurker": "#6fa8a0", "anomaly_boss": "#b8a06a"}


def b64(path):
    if not os.path.exists(path):
        return None
    return "data:image/png;base64," + base64.b64encode(open(path, "rb").read()).decode()


def main():
    man = json.load(open(os.path.join(ART, "manifest.json"), encoding="utf-8"))
    stats = {a["id"]: a.get("stats", {}) for a in man["assets"]}
    cards = []
    for aid in ORDER:
        ref = b64(os.path.join(ART, aid, "images", "front-final.png"))
        prev = b64(os.path.join(ART, aid, "previews", "anim-idle.png"))
        st = stats.get(aid, {})
        cn, en, nights = CN[aid]
        clips = list((st.get("clips") or {}).keys())
        meta = "%s · %s 面 · %s 骨骼 · %s 动作" % (
            en, "{:,}".format(st.get("triangles", 0)), st.get("joints", "-"), len(clips))
        cards.append(f"""
    <article class="card" style="--acc:{ACC[aid]}">
      <header><h2>{cn}</h2><span class="en">{en}</span><span class="nights">{nights}</span></header>
      <div class="duo">
        <figure><img src="{ref}" alt=""><figcaption>参考定稿</figcaption></figure>
        <figure><img src="{prev}" alt=""><figcaption>绑定 + 动作成品</figcaption></figure>
      </div>
      <p class="meta">{meta}</p>
      <p class="clips">{"".join(f'<b>{c}</b>' for c in clips)}</p>
    </article>""")

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>弗鲁姆比的七夜 · 五怪成品对比</title>
<style>
:root{{--bg:#111214;--panel:#191b1f;--line:#2a2d33;--tx:#e8e6e1;--dim:#9a968e}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--tx);
font-family:-apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}}
header.top{{padding:40px 24px 20px;text-align:center;border-bottom:1px solid var(--line)}}
header.top h1{{margin:0 0 8px;font-size:26px;letter-spacing:.04em}}
header.top p{{margin:0;color:var(--dim);font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(330px,1fr));
gap:20px;padding:24px;max-width:1400px;margin:0 auto}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:14px;
padding:16px;display:flex;flex-direction:column;gap:12px}}
.card header{{display:flex;align-items:baseline;gap:8px;flex-wrap:wrap;
border-left:3px solid var(--acc);padding-left:10px}}
.card h2{{margin:0;font-size:17px}}
.en{{color:var(--dim);font-size:12px}}
.nights{{margin-left:auto;font-size:11px;color:var(--acc);
border:1px solid var(--acc);border-radius:20px;padding:2px 9px;opacity:.85}}
.duo{{display:grid;grid-template-columns:1fr 1fr;gap:10px}}
figure{{margin:0;background:#0d0e10;border-radius:10px;overflow:hidden;
display:flex;flex-direction:column}}
figure img{{width:100%;display:block;object-fit:contain;background:#c9ccd1}}
figcaption{{font-size:11px;color:var(--dim);text-align:center;padding:6px 0}}
.meta{{margin:0;font-size:12px;color:var(--dim)}}
.clips{{margin:0;display:flex;gap:6px;flex-wrap:wrap}}
.clips b{{font-weight:500;font-size:11px;color:var(--tx);
background:#23262b;border:1px solid var(--line);border-radius:5px;padding:2px 7px}}
footer{{text-align:center;color:var(--dim);font-size:12px;padding:20px 24px 40px}}
</style></head><body>
<header class="top">
  <h1>弗鲁姆比的七夜 · 五怪成品对比</h1>
  <p>Tripo Studio 同批次生产 · Smart Mesh 拓扑 + biped 骨骼 + Text-to-Motion 原地动画 · 全量内嵌贴图 GLB</p>
</header>
<div class="grid">{"".join(cards)}
</div>
<footer>生成时间 2026-11-28 · 账号 marisamcdermotthlaao@outlook.com</footer>
</body></html>"""
    open(OUT, "w", encoding="utf-8").write(html)
    print("gallery ->", OUT, os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
