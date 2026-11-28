---
name: game-3d-asset-production
display_name: "3D 游戏资产生产流水线"
display_name_en: "Game 3D Asset Production"
description: "通过 Tripo Studio 批量生产游戏 3D 角色/怪物/NPC/道具：**纯文字也能开工** —— 站内自动生成正面全身图 → 生成四视图 → 多视图 Smart Mesh 建模 → 智能减面 → 按类型决定绑骨 → Text-to-Motion 动作 → 带动画 GLB 导出 → 质检 → 交接游戏工程。所有步骤可断点续跑，产物落在项目自己的 art_output/ 下，含 manifest.json、逐件 qa.md 和生产检查点 batch_progress.json，供其他 Agent 继承。当用户提到 3D 建模、角色模型、怪物模型、NPC 模型、游戏道具建模、Tripo 建模、批量资产生产、绑骨、骨骼动画、蒙皮、GLB 导出、多视图参考图、四视图、文生图再建模、没有参考图、只有文字描述要建模，或说「继续建模」「补动作」「导出模型」「做质检」时使用。"
agent_created: true
version: 1.2.0
---

# 3D 游戏资产生产流水线

一句话定位：**把「美术需求文档」变成「引擎能直接加载的带动画 GLB」，中间每一步都落盘、可续跑、可交接。**

## 这个 Skill 管什么、不管什么

| 管 | 不管 |
|---|---|
| 生产流程、工具调用参数、质检阈值、落盘与检查点契约 | 某个游戏的怪物长什么样、多高、几个动作 |
| 跨项目复用的 API 用法与踩坑 | 具体资产清单（属于项目，放在项目自己的 `monster_jobs.json`） |

**硬边界**：`projects/` 目录下每个文件是**一个具体项目的实例记录**，只作参考，不是规范。
接新游戏时**必须重新读该游戏自己的美术需求**，不得把后室怪物的尺寸、骨骼、动作要求套过去。

## 八步标准流程

| # | 步骤 | 做什么 | 落盘 | 可否跳 |
|---|---|---|---|---|
| 1 | 读需求 | 读项目的资产规格表，确认每个资产的 `height_m` / `triangle_limit` / `texture_size` / `rig` / 动作清单 | `monster_jobs.json` | 否 |
| 2 | 参考图 | **先查手里有没有合格四视图**；没有就站内自动造：`gen_image_v2` 正面全身 → audit → `gen_multiview` 四视图。**必须正面、全身入画、A-pose、四视图一致** | `art_output/<id>/images/` + `source-front.json` / `source-multiview.json` | 否 |
| 3 | 建模 | 有 4 视图 → `multiview_to_model`；只有 1 张 → `image_to_model`；都带 Smart Mesh + 面数上限 → 导出 raw GLB | `art_output/<id>/raw/` | 否 |
| 4 | 网格与贴图 | Smart Mesh 自动拓扑；PBR 贴图 1024/2048 内嵌；面数超限则重设 `face_limit` 重跑 | 同上 | 否 |
| 5 | 绑骨（按类型决定） | 人形 → `biped`；四足/鸟/鱼 → 先跑 `pre_rig_check` 确认可绑；纯道具、可动性无要求的场景物件 → **跳过** | 骨架记录进检查点 | 是 |
| 6 | 动作 | 按游戏实际需求生成，**全部原地**；`motion/generate` → `retarget_model` | 每 clip 的 `retarget_op` 进检查点 | 是 |
| 7 | 导出与质检 | 一次导出多 clip GLB；跑 `deliver.py` 出 `qa.md` + `manifest.json`；`render_glb.py` 目视复核 | `release/` `qa.md` `manifest.json` | 否 |
| 8 | 交接 | 把 `manifest.json` + `release/*.glb` 交给游戏工程 Agent，附 `uniform_scale` | — | 否 |

## 第 2 步展开：没有参考图也能开工（Tripo 站内全自动）

**这条路径是默认路径**。项目给一段美术描述文字就够，不需要外部生图工具，更不允许因为「缺参考图」停下来。

```
四视图合格 → 直接用
    ↓ 没有
正面全身图合格 → 直接 gen_multiview
    ↓ 没有
只有文字 → gen_image_v2 → audit → gen_multiview → multiview_to_model
```

四条硬规则：

1. **先探建模池，再出图。** 建模池没额度时（提交返回 `2010`），图出了也建不了。图不白出 —— 图在共享 bucket，换个号带上同样的 `bucket/key + image_audit_result` 就能建。
2. **每张图都要 audit。** 少这一步下游全报 `11002`；而且 `gen_multiview` 与 `multiview_to_model` 读的是**入参里的 `image_audit_result`**，光审计过不传回去也没用。
3. **四视图（正/左/背/右）比单图建模质量高一档**，优先四视图。四视图不一致就重出，别硬建。
4. **提示词三段固定**（STYLE / FRAMING / NEG）+ 项目设计段。朝向锁 `STRICT FRONT VIEW … Never a back view` 必须带，缺了会出背面（建出来的模型没脸）。
5. **驼背 / 前倾 / 侧向剪影是特征的角色，锚点图换成 3/4 侧前**（`--angle threequarter`）。正面图读不出脊柱弧度，会把怪异姿态拉直成平庸站姿。

```bash
python scripts/imagegen.py front     --asset faceless_tenant --n 1 --ratio 2:3
python scripts/imagegen.py front     --asset faceless_tenant --angle threequarter   # 驼背/前倾角色
python scripts/imagegen.py multiview --asset faceless_tenant
python scripts/imagegen.py model     --asset faceless_tenant --face-limit 8000
```

设计提示词写在项目 `monster_jobs.json` 的 `design_prompt` 字段（技能不持有任何角色设定）。
接口细节、模板 id、错误码对照表见 `references/tripo-imagegen.md`。

**外部生图（ImageGen 等）只是兜底**：Tripo 生图池也见底、或客户指定画风时才用，用完仍要 audit 才能进 Tripo。

## 第 5 步的判据（最容易做错的一步）

绑骨不是无脑全绑，按资产类型分：

| 资产类型 | 是否绑骨 | 原因 |
|---|---|---|
| 人形角色 / 怪物 / NPC（两臂两腿） | 绑 `biped` | 要跑 idle/walk/run |
| 蹲伏、爬行、多足生物 | 先 `pre_rig_check`；**参考图必须给分开的四肢和可辨识关节** | 蹲太深、四肢糊成一团会绑不上 |
| 漂浮体、无腿幽灵 | 只绑上半身或跳过，改程序化摆动 | 骨骼树不匹配会出怪姿势 |
| 静态道具（箱子、家具、道具） | **不绑** | 白花额度 |
| 可破坏 / 可拾取物件 | 不绑，靠引擎刚体 | 同上 |

**Step 5 之前必须看一遍 raw GLB 的渲染图**（`render_glb.py`）。参考图出了问题，这里能第一时间发现，比绑完骨再返工便宜得多。

## 关键参数（全流程复用）

```python
MODEL_VERSION = "v3.5-20261108"
# 建模
{"model_version": MODEL_VERSION, "smart_poly": True, "quad": False,
 "face_limit": <spec.triangle_limit>, "pbr": True, "texture_quality": "standard"}
# 绑骨
{"project_id": pid, "rig_type": "biped"}
# 动作（body 只有这两个字段，不要塞 project_id）
{"segments": [{"prompt": "...", "duration_seconds": 4}]}   # 1~10 秒
# 重定向（把动作套到具体模型）
{"project_id": pid, "rig_type": "biped", "model_version": MODEL_VERSION,
 "motion_asset_id": <motion asset_id>}
# 导出
{"with_animation": True, "enable_bake_animation": False,   # ← 必须 False
 "animate_in_place": True, "animations": [<retarget operator_id>],
 "format": "gltf", "texture_packaging": "embedded", "texture_size": 1024}
```

**两个致命坑**（详细见 `references/tripo-studio-api.md`）：

1. `enable_bake_animation` 传 `True` 会得到一个**没有骨骼也没有动画**的 GLB，而且不报错。
2. 导出时 `animations` 要填 **retarget 的 operator_id**，不是 motion 的 asset_id；填错报 `1004 Invalid parameter`。

**一个隐蔽坑**：对已经做完动作的模型**重新绑骨**，会让该项目上所有既有 retarget 一起失效，
导出立刻报 `1004`。重绑之后必须把全部 clip 重新 retarget 一遍 —— 动作资产还在
（`motion/list_assets` 能列出来），只是重定向上套一遍，不产生新的动作生成费用。

## 检查点契约（别的 Agent 靠这个接手）

`art_output/batch_progress.json` 是唯一事实来源。任何时候中断，重跑同一命令即可续上，不会重复扣费。

```jsonc
{
  "batch": "...", "phase": "round3_...", "updated_at": "ISO8601",
  "jobs": [{
    "asset_id": "distorted_doll",
    "status": "delivered",              // not_started / reference_ready / delivered
    "tripo_project_id": "...",          // 有了就绝不再提交建模
    "model_operator": "...",
    "rig_project": "...",
    "clips": {                          // 每个动作三级状态
      "idle": {"task_id": "...", "asset_id": "...", "retarget_op": "...", "retarget_ok": true}
    },
    "files": {"raw": "...", "rig": "...", "release": "..."},
    "release_clips": ["idle", "walk", "..."],
    "uniform_scale": 1.6533
  }]
}
```

规则：**先写检查点再往下走**。提交成功立刻把 operator_id 落盘，哪怕后面崩了也不会重复提交。

## 脚本

脚本都在 `scripts/`，只用标准库 + Pillow + playwright（仅渲染用）。

```bash
export G3D_PROJECT_DIR="/path/to/MyGame_AssetProduction"   # 含 monster_jobs.json 和 art_output/
export TRIPO_PROXY="http://127.0.0.1:7897"                  # 需要代理时
export G3D_JWT_FILE="$G3D_PROJECT_DIR/jwt.txt"              # Tripo 会话 JWT

python scripts/imagegen.py front --asset <id> --n 1 --ratio 2:3   # 正面全身图（含 audit）
python scripts/imagegen.py multiview --asset <id>                 # 四视图（含 audit）
python scripts/imagegen.py model --asset <id> --face-limit 8000   # 四视图建模 → project_id
python scripts/pipeline.py --stage model --only smiler      # 建模（含 raw 导出）
python scripts/pipeline.py --stage rig   --only smiler      # 绑骨
python scripts/pipeline.py --stage motion --clips idle,walk,run,alert
python scripts/pipeline.py --stage release --only smiler    # 多 clip 一体化导出
python scripts/deliver.py                                   # qa.md + manifest.json
python scripts/render_glb.py in.glb out.png                 # 无头渲染复核
```

批量补动作时用两阶段跑（先全提交、再统一轮询、最后串行 retarget），比一个一个跑快 3 倍：

```bash
python scripts/motion_batch.py            # 见 references/pipeline-scripts.md
```

会话获取：`python scripts/sess.py <email> <password> jwt.txt`（Kratos 登录换 JWT，走 `TRIPO_PROXY`）。

## 质检阈值

| 项 | 通过线 |
|---|---|
| 面数 | ≤ 项目 `triangle_limit`（通常 6k~15k） |
| 网格数 | 1（便于合批） |
| 轴心 | min.y = 0，XZ 居中 |
| 扩展依赖 | 无 meshopt / draco（否则引擎要额外解码器） |
| 骨骼 | 人形 78 关节量级 |
| 动作 | 每 clip `retarget_ok == true`，且全部原地 |
| 贴图 | 内嵌、PBR、与 `texture_size` 一致 |

失败就如实写进 `qa.md` 的 Remaining work，不要标成 PASS。

## 常见返工原因（按发生率排序）

1. **参考图是背面 / 头没脸** —— 提示词要有硬朝向锁，见 `references/reference-prompting.md`。
2. **建模 prompt 与参考图打架** —— 图改了脸，prompt 里还留着 `faceless` / `blank head`，模型会被拉回旧样子。
3. **蹲伏姿态导致绑不上骨** —— 参考图阶段就要给分开的腿。
4. **导出没骨骼** —— `enable_bake_animation` 写了 True。
5. **动作名是一整段提示词** —— 云端 clip 名就是 prompt，交付前统一改成 `idle/walk/run`，见 `references/pipeline-scripts.md` 的改名段。

## 项目实例

- `projects/backrooms-monsters.md` —— 《弗鲁姆比的七夜》五只怪物，五只全部 7 clip 交付。这是本 Skill 的第一个完整实例，可作为格式参考，**不要当规范照抄**。
