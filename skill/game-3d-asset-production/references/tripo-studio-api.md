# Tripo Studio REST 接口速查

Base: `https://api.tripo3d.ai`
所有请求必须带：

```
Authorization: Bearer <jwt>
Origin: https://studio.tripo3d.ai
Referer: https://studio.tripo3d.ai/
User-Agent: <浏览器 UA>
Content-Type: application/json
```

少任何一个都可能 403，即使 JWT 有效。

## 会话获取

Studio 用 Kratos 登录，REST 用换出来的 JWT：

1. `GET https://studio.tripo3d.ai/self-service/login/browser` → 从 HTML/JSON 里取 `flow.id` + `csrf_token`
2. `POST https://studio.tripo3d.ai/self-service/login?flow=<id>`，body `{method:"password", identifier, password, csrf_token}`
3. `GET https://auth.tripo3d.ai/identity/session`（带 `X-Client-ID: homepage-web`）→ `data.jwt`

见 `scripts/sess.py`。JWT 约 596 字符，换文件即换号；`tb.JWT_FILE` 支持运行时热切换，多账号轮询靠这个。

## 生图

```
POST /v2/studio/image/gen_image_v2
{"if_upload": true, "sketch_to_render": false, "t_pose": false,
 "model_version": "gemini_2.5_flash_image_preview",
 "gen_image_model_version": "gemini_2.5_flash_image_preview",
 "prompt": "...", "aspect_ratio": "2:3", "num_images": 4}
```

- `if_upload: true` 让图片直接落进 Tripo 存储并回传 `bucket` / `key` —— **这就是免上传接口的入库路径**，Studio 没有独立的 upload/presign 端点。
- 计费走 `remaining_free_count`（响应里带），不是建模池。
- 轮询 `POST /v2/studio/image/get_image_asset {asset_id}`，`data.status` 以 `succ` 开头即完成，取 `data.output.data[]`（每项含 `url`/`bucket`/`key`）。
- `num_images: 4` 有时只回 1 张，不要按数量写死逻辑。

## 参考图审计（免费）

```
POST /v2/studio/audit/image {"image": {"bucket": "...", "key": "..."}}
```

建模前必须过这一关，然后把 `image.image_audit_result = "pass"` 一起提交。

## 建模

```
POST /v2/studio/operation/image_to_model
{"image": {"bucket","key","image_audit_result":"pass"},
 "prompt": "...", "model_version": "v3.5-20261108",
 "geometry_quality": "standard", "texture": true, "texture_quality": "standard",
 "pbr": true, "face_limit": 8000, "quad": false,
 "smart_poly": true, "generate_parts": false, "visibility": "private", "t_pose": false}
```

- 返回 `operator_id` + `project_id`，两个都要存。
- 计费池 `smart_mesh_v2`（`total` / `used` / `remaining`）。超了返回 `403 code 2010 Insufficient credits`。
- `smart_poly: true` 是 Smart Mesh 游戏拓扑，配合 `face_limit` 控面数。

## 绑骨

```
POST /v2/studio/operation/pre_rig_check  {"project_id": pid}     # 免费，先探
POST /v2/studio/operation/rigging_model  {"project_id": pid, "rig_type": "biped"}
```

`pre_rig_check` 返回 `{check_success, riggable, rig_type}`，`riggable: false` 就别浪费额度。
`rigging_model` 返回的 `project_id` 通常与原来相同（模型挂在同一 project 上）。

## 动作

```
POST /v2/studio/motion/generate
{"segments": [{"prompt": "Walk slowly, in place...", "duration_seconds": 4}]}
```

- **body 只有 `segments`**，不要塞 `project_id`。塞了会报参数错。
- `duration_seconds` 1~10。
- 返回 `task_id`；轮询 `POST /v2/studio/motion/get_task {task_id}` 直到出现 `asset_id`。
- 动作是账号级资产，与具体模型无关；套到模型上要走 retarget。
- `POST /v2/studio/motion/list_assets {}` 列出全部动作资产，字段含 `action_type` / `title` / `motion_url` —— **丢了 asset_id 时靠这个找回，不用重新生成**。

## 重定向

```
POST /v2/studio/operation/retarget_model
{"project_id": pid, "rig_type": "biped",
 "model_version": "v3.5-20261108", "motion_asset_id": "<motion asset_id>"}
```

四个字段缺一不可。返回新的 `operator_id`，这就是**导出时要填进 `animations` 的那个 id**。

`POST /v2/studio/operator/detail/<retarget_op>` 里有两个 url，别搞混：

| 字段 | 内容 |
|---|---|
| `data.model_url` | rigging 的 meshopt 模型，**没有动画** |
| `data.retarget[0].model_url` | **纯动画 clip**，0 面、78 关节、1 个 animation |

## 导出

```
POST /v2/studio/operation/export
{"project_id": pid, "name": "...", "format": "gltf",
 "texture_size": 1024, "texture_packaging": "embedded",
 "export_orientation": "-y", "with_animation": true,
 "enable_bake_animation": false,
 "animate_in_place": true, "animations": ["<retarget_op>", "..."],
 "bake_animation_frame": 0, "pack_uv": false,
 "export_vertex_colors": false, "fbx_preset": "blender", "model_version": "default"}
```

> **`enable_bake_animation` 必须 `false`。** 传 `true` 时返回的 GLB `skins: 0`、`animations: []`，
> 不报错，纯静默失败 —— 这是本项目踩过最久的一个坑。

轮询 `/v2/studio/progress {ids:[op]}`，成功后 `/v2/studio/operator/detail/<op>` 取 `model_url` 下载。

## 错误码

| code | 含义 | 处理 |
|---|---|---|
| `12003` | Failed to acquire lock | 同一 project 上 retarget/export 并发，串行 + 退避重试 |
| `2010` | Insufficient credits | 该计费池用尽，换号或充值 |
| `1004` | Invalid parameter | `animations` 填了 asset_id（应为 retarget op）；**或模型被重新绑骨后旧 retarget 已失效** |
| `13000` | 对象不存在 | 把 project_id 当 operator_id 用了 |

## 额度池

| 池 | 用途 | 耗尽表现 |
|---|---|---|
| `smart_mesh_v2` | 建模 | 403 / 2010 |
| `remaining_free_count` | 生图 | 生图接口直接拒 |
| 绑骨 / 动作 | rig / motion | **会 2010**（2026-11-28 round7 实测：新号只够建 1 个模型，rigging_model 立刻 2010） |
| 导出 | export | 免费，额度见底也能导 |

建模额度按订阅周期刷新，用尽后隔一段可能恢复 —— **重试前先登录看一眼，不要凭旧记录断定没额度**。
