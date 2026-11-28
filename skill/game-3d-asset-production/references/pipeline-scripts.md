# 脚本清单与使用细节

## 依赖

```bash
python 3.10+
pip install pillow playwright      # playwright 仅用于 render_glb.py
python -m playwright install msedge   # 或用系统已装的 Edge（channel="msedge"）
```

不需要 requests / trimesh / bpy，全程标准库。

## 环境变量

| 变量 | 必填 | 说明 |
|---|---|---|
| `G3D_PROJECT_DIR` | 是 | 含 `monster_jobs.json` 与 `art_output/` 的项目目录 |
| `G3D_JWT_FILE` | 是 | Tripo JWT 文本文件路径 |
| `TRIPO_PROXY` | 否 | 如 `http://127.0.0.1:7897`，不设则直连 |

## 脚本职责

| 脚本 | 作用 |
|---|---|
| `sess.py` | Kratos 登录换 JWT：`python sess.py <email> <password> jwt.txt` |
| `tb.py` | REST 客户端（`api()` / `download()`），自动带 Origin/Referer |
| `config.py` | 路径解析，所有脚本从这读 |
| `pipeline.py` | 主流水线：`--stage model\|rig\|motion\|release\|all` |
| `motion_batch.py` | 动作批量补齐（两阶段并发） |
| `deliver.py` | 出 `qa.md` + `manifest.json`（含 sha256 / uniform_scale） |
| `qa_glb.py` | 单文件 GLB 全量体检，输出 JSON |
| `render_glb.py` | 无头 three.js 渲染 PNG，自动抠图裁剪 |
| `gen_v3.py` | 参考图批量出图（提示词模板） |
| `make_gallery.py` | 生成「参考图 vs 成品」自包含对比页 |

## 典型一次完整跑

```bash
export G3D_PROJECT_DIR="$PWD/MyGame_AssetProduction"
export G3D_JWT_FILE="$PWD/jwt.txt"
cd ~/.workbuddy/skills/game-3d-asset-production/scripts

python sess.py me@example.com 'password' "$G3D_JWT_FILE"   # 1. 会话
python gen_v3.py                                            # 2. 参考图（人工挑图后写 selected_references.json）
python pipeline.py --stage model                            # 3. 建模 + raw 导出
python render_glb.py ../../art_output/x/raw/x_raw.glb /tmp/x.png   # 4. 目视复核，不合格就回第 2 步
python pipeline.py --stage rig                              # 5. 绑骨
python motion_batch.py                                      # 6. 全部动作
python pipeline.py --stage release                          # 7. 多 clip 一体化导出
python deliver.py                                           # 8. 质检 + 清单
```

## 动作 clip 改名

云端返回的 clip 名就是提交的那段 prompt 全文，直接进引擎会很丑。改名在 GLB 的 JSON chunk 里做，
不需要重新导出：

```python
import json, struct
path = "art_output/x/release/x-textured-rigged-animated.glb"
raw = open(path, "rb").read()
magic, ver, total = struct.unpack("<III", raw[:12])
jlen, jtype = struct.unpack("<II", raw[12:20])
js = json.loads(raw[20:20 + jlen].decode("utf-8"))
NAMES = ["idle", "walk", "run", "alert", "investigate", "search", "capture"]
for anim, name in zip(js.get("animations", []), NAMES):
    anim["name"] = name
blob = json.dumps(js, separators=(",", ":")).encode()
while len(blob) % 4:
    blob += b" "
head = struct.pack("<III", magic, ver, 12 + 8 + len(blob) + (len(raw) - 20 - jlen))
head += struct.pack("<II", len(blob), jtype)
open(path, "wb").write(head + blob + raw[20 + jlen:])
```

顺序必须与导出时传入的 `animations` 数组顺序一致。

## 渲染取景的坑

skinned mesh 的几何包围盒和骨骼变换不一致：直接 `Box3.setFromObject` 取景会把模型裁掉一半。
`render_glb.py` 的解法是**大框正交相机**（x ±1.5 / y ±2.2）+ **PIL 自动裁剪非背景像素**，
对任何位置的模型都稳定。

另有两点：

- 必须 `channel="msedge"` 或已安装的 Chromium；裸 `playwright install` 在部分环境下载失败。
- 无头渲染 WebGL 要 `--enable-unsafe-swiftshader`，否则黑屏。

## 并发的边界

- 同一 project 上 `retarget_model` / `export` 会抢锁，报 `12003`。**串行 + 退避重试**。
- 不同 project 之间可以并行。
- `motion/generate` 无锁，可以一次提交几十个。
