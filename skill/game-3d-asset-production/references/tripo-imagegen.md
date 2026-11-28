# Tripo 站内参考图全自动生产（纯文字 → 四视图 → Smart Mesh）

适用场景：**项目只给了美术文字描述，没有参考图**。
整条链路跑在 Tripo 自己的生图额度上，不依赖任何外部生图工具。

外部生图（ImageGen 等）**只作为兜底**：Tripo 生图额度也耗尽、或客户明确指定画风时才用。
**不得因为「没有参考图」就停下任务** —— 按下面的路径自己造图。

## 决策树（先判后做，别重复烧额度）

```
有合格的四视图文件夹  ──是──> 直接用 multiview_to_model
        │
        否
        ↓
有合格的正面全身图    ──是──> 跳 front，直接 gen_multiview
        │
        否
        ↓
只有文字描述          ────> gen_image_v2(front) → audit → gen_multiview → multiview_to_model
```

「合格」的定义：正面、全身入画、有脸（无脸角色除外）、四肢分开、A-pose、材质清晰。
**任何一条不满足就在这一层重出，不要带着坏图去建模** —— 建模是一次性消耗，参考图是廉价消耗。

## 三个接口的精确 body

### 1) 正面全身图

```python
POST /v2/studio/image/gen_image_v2
{
  "if_upload": true,            # 必须 true，图才会落到 Tripo 存储并回传 bucket/key
  "sketch_to_render": false,
  "t_pose": false,              # 人形需要 T/A-pose 时可置 true（模板 id 见下）
  "model_version": "gemini_2.5_flash_image_preview",
  "gen_image_model_version": "gemini_2.5_flash_image_preview",
  "prompt": "<设计描述>\n\n<STYLE>\n\n<FRAMING>\n\n<NEG>",
  "aspect_ratio": "2:3",        # 竖版，全身人形用 2:3 最稳
  "num_images": 1               # 实测返回 1 张；要多候选就多调几次
}
→ {code:0, data:{asset_id, task_id, remaining_free_count}}
```

轮询：`POST /v2/studio/image/get_image_asset {"asset_id": <id>}` → `data.status` 为 `success` 时
`data.output.data[i] = {bucket, key, url, image_audit_result}`。

`remaining_free_count` 就是生图池余额，每次提交都回传，**顺手记录下来**，不用另外查。

### 2) 审计（不调必挂）

```python
POST /v2/studio/audit/image
{"image": {"bucket": "...", "key": "...", "image_source": "generate", "image_audit_result": "pass"}}
→ {code:0, data:{result:"pass"}}
```

- `image_source` 只有两个值：`generate`（站内生成） / `upload`（用户上传）。**漏了它会记错档案**。
- 审计是**按 bucket+key 落的戳**，不审计下游统一报 `11002 Image audit result not found`。

### 3) 四视图

```python
POST /v2/studio/image/gen_multiview
{"image": {"bucket": "...", "key": "...", "image_source": "generate", "image_audit_result": "pass"}}
→ {code:0, data:{task_id, asset_id}}
```

- `image` 是**对象**（单张正面图），不是数组。
- **必须把 `image_audit_result` 一起带回来**，否则即便审计过了也报 11002（服务端在这里读的是入参，不是回查库）。
- 返回 4 张，顺序固定 `front / left / back / right`，key 形如
  `tripo-studio/<date>/<task>/multiview_<i>_<task>.jpeg`，**建model 时按这个顺序传**。

### 4) 多视图建模

```python
POST /v2/studio/operation/multiview_to_model
{
  "image": [ 4 × {"bucket","key","image_source":"generate","image_audit_result":"pass"} ],
  "model_version": "v3.5-20261108",
  "smart_poly": true, "quad": false,
  "geometry_quality": "detailed", "texture_quality": "detailed",
  "face_limit": 8000            # 可选，按项目 triangle_limit
}
→ {code:0, data:{project_id}}
```

- 字段名是**单数 `image`，值是长度为 4 的数组**。传 `images` / `{front:...}` 都报 `1004 type mismatch for field "image"`。
- 少传 `model_version` 报 `1004 invalid modelVersion`。
- 每张图都要带 `image_audit_result`，否则 `11002`。

之后的绑骨 / 动作 / 重定向 / 导出与**单图建模完全一致**，见 `tripo-studio-api.md`。

## T Pose 模板

```
GET /v2/studio/image/available_templates
T Pose          df794819-9d0d-483f-a932-f701828402ab   (Nano Banana, image-to-image, ar 1:1)
3d Enhance      129eaf59-0635-49e9-8c64-ab9e928bf90f
Character Completion  2ef4957e-c5cc-48b1-90ed-7bdc445ab163
```

两条路都行：
- **直接要 T/A-pose**：`gen_image_v2` 里 `t_pose: true`，最省一步。
- **已有站姿图要转 T-pose**：走模板 `df794819...`（image-to-image），再 audit 再四视图。

人形资产优先 A-pose（自然下垂、手臂离体侧），比严格 T-pose 更好绑 —— T-pose 肩部容易粘连。

## 提示词装配：三段固定 + 一段项目

项目只写「角色本身长什么样」，镜头与工艺约束用固定段，避免每个项目重新踩朝向坑。

| 段 | 作用 | 关键句 |
|---|---|---|
| 设计段（项目） | 造型、比例、材质、剪影特征、四肢数量 | `exactly two arms and two legs, clearly separated limbs` |
| STYLE（固定） | 渲染质量，防止灰模/线稿 | `photoreal 3D render, PBR materials, game-ready sculpt` |
| FRAMING（固定） | **硬朝向锁** | `STRICT FRONT VIEW … Never a back view` |
| NEG（固定） | 排除项 | `no back view, no rear view, no text, no second character` |

「无脸角色」是唯一例外：`NEG` 里的 `no faceless blank head` 要按角色去掉或改成
`featureless smooth head is intended`，否则模型会硬给一张脸。

## 多视图验收清单（不一致就重出，别省钱）

| 检查项 | 通过标准 |
|---|---|
| 朝向 | 4 张分别是 正 / 左 / 背 / 右，**没有两张同向** |
| 造型 | 头型、耳朵、肢体数量、剪影特征在 4 个视角一致 |
| 姿势 | 都是同一套 A-pose，没有某张突然蹲下或抬臂 |
| 比例 | 身高比、头身比、四肢长度一致（拼一张横排对比图目视） |
| 材质 | 肤色/花纹/贴图风格一致，没有某张变成另一种材质 |
| 背景 | 纯色无场景；有场景的视图会把背景建进模型 |

拼接对比图（最省事的验收入口）：

```python
from PIL import Image
ims = [Image.open(f"view-{i}.png").convert("RGB") for i in range(4)]
w = 380
ims = [im.resize((w, int(im.height * w / im.width))) for im in ims]
H = max(i.height for i in ims)
sheet = Image.new("RGB", (w * 4, H), (255, 255, 255))
for i, im in enumerate(ims):
    sheet.paste(im, (i * w, 0))
sheet.save("views-sheet.png")
```

## 常见错误码

| code | message | 真正原因 | 处理 |
|---|---|---|---|
| `1002` | Authentication failed | JWT 过期（**不是参数错**，别去改 body） | 重跑 `sess.py` 换 JWT |
| `1000` | `"image" is not set` | body 少了 `image` 包裹层 | 套成 `{"image": {...}}` |
| `1000` | `field "image.bucket" is not set` | 只给了 `asset_id` | bucket + key 都要给 |
| `11002` | Image audit result not found | 没审计，或没把 `image_audit_result` 传回去 | 先 audit，再把戳塞进入参 |
| `1004` | `type mismatch for field "image"` | 建模时 `image` 不是数组 | 改成 4 元数组 |
| `1004` | `invalid modelVersion:` | 少 `model_version` | 补 `v3.5-20261108` |
| `2010` | Insufficient credits | **建模池**用尽（生图池是另一条线） | 换账号 / 等刷新，见下 |

## 额度是两条线，分开算

| 池 | 什么时候扣 | 怎么读余额 |
|---|---|---|
| 生图池 | `gen_image_v2` / `gen_multiview` | 提交响应里的 `remaining_free_count` |
| 建模池 | `image_to_model` / `multiview_to_model` | 只能靠提交看是否 `2010`；无查询接口 |

**先探建模池再出图**：建模没额度时把图全出了也是干等。
一个账号建模池用尽（`2010`）后换号，**图不用重出** —— 图在共享 bucket 里，
新账号带上同样的 `bucket/key + image_audit_result` 就能直接建模。
## 驼背 / 前倾 / 侧向剪影是特征的角色：换锚点视角

正面图**读不出**脊柱弧度。驼背、弯腰、歪脖这类「怪异姿态」是卖点的角色，正面出图会得到一根笔直的
剪影，四视图再跟着拉直，建模出来就是最平庸的那个版本（无脸租客第一次就这么废的）。

正确做法：**用 3/4 侧前视角做锚点图**。

```bash
python scripts/imagegen.py front --asset faceless_tenant --angle threequarter --n 1
python scripts/imagegen.py multiview --asset faceless_tenant
```

- `--angle threequarter`：约 40°，同时读到脸、胸和整条脊柱曲线。
- `--angle side`：90° 纯侧，剪影最准，但脸和胸读不到，只适合纯侧向生物。
- 默认 `front` 只用于**本来就应该站直**的角色。

代价与注意：

| 项 | 说明 |
|---|---|
| 模型朝向 | 锚点是 3/4，建出来的模型会比世界轴偏 30~45°，接入时补一个 yaw 即可，**不要为此重新建模** |
| 四肢可读性 | 3/4 视角容易让两条腿叠在一起 → prompt 里必须写 `legs clearly apart, knee slightly bent` |
| 骨刺误加 | 弓背容易触发「脊椎骨刺」的生成习惯 → prompt 写 `one smooth rounded ridge with no bony spikes`，NEG 写 `no dorsal fins, no horns` |

验收标准不是「正不正」，而是**四张里每一张都能看出同一个驼背弧度**。做不到就换角度重出，别进建模。

## 贴图：`texture_model`（不重建模型也能补贴图）

`multiview_to_model` 如果漏了 `texture: true`，导出的 GLB **材质里没有任何贴图**，
查法是解 GLB 的 JSON chunk：`textures` 与 `images` 都是 0，`pbrMetallicRoughness` 只有 `baseColorFactor`。

不用重建模型，直接补：

```
POST /v2/studio/operation/texture_model
{"project_id": pid, "texture_quality": "detailed",
 "texture_alignment": "original_image",
 "image": {"bucket","key","image_source":"generate","image_audit_result":"pass"}}
```

- `texture_quality` 与 `texture_alignment` 都是**必填**，缺一个就 400（错误信息只会说缺哪个字段）。
- `texture_alignment` 目前只认 `original_image`。
- `image` 只收**单个对象**，传 4 元数组会 `400 type mismatch for field "image"`。
- 成功约 50 秒，**不新增项目、不影响骨骼** —— 但**会让该项目所有 retarget 失效**，
  导出立刻 `1004`。必须清空 `retarget_op` 重新定向（motion asset 还在，不重新生成、不扣费）。

## 姿势：驼背别折到 90°

参考姿势把躯干折成近 90°「鞠躬」时，重建模和绑骨都能过，但**重定向后角色会横躺**
（bind pose 与动画的脊柱旋转叠加）。表现是 three.js 渲染出来人躺在地上。

判据：**驼背 = 上半身约 40° 前倾、躯干整体仍竖直、髋在脚正上方**。
写 prompt 时明确 `the torso stays upright and vertical overall, hips directly above the feet`，
NEG 里加 `no folding over at the waist, no bending 90 degrees, no lying pose`。

## 过审向的「去骨感」写法

恐怖角色要表现消瘦，但游戏过审通常不能有外露骨骼。别写 `spine ridge readable through the skin`、
`ribcage visible` 这类词 —— 生成模型会照字面把肋骨和脊椎画成独立骨节。改成：

- 正向：`thinness reads only through soft rounded planes and shallow hollows`，
  `one ordinary smooth human back, continuous from neck to hips`
- 项目级负向（写在 `monster_jobs.json` 的 `neg_extra`，脚本会自动拼到 prompt 末尾）：
  `no exposed ribs, no rib striations, no visible backbone, no vertebra knobs, no exposed bone`
- 弓背 + 平滑容易诱发「背后长出管状附肢/尾巴」，必须显式写
  `no tail, no tube, no horn, nothing growing out of the back`

`neg_extra` 是项目字段，不进通用 `NEG`，别把某个游戏的过审要求塞给别的项目。
