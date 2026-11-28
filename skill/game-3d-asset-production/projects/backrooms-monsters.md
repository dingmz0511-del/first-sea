# 项目实例 01 ·《弗鲁姆比的七夜》后室五怪

> 这是本 Skill 的**第一个完整实例**，用于展示产物格式和踩坑记录。
> 里面的高度、骨骼、动作数量都是这个项目的美术需求，**接别的游戏时不要照抄**。

## 项目背景

- 类型：第一人称后室恐怖，七个夜晚的分段关卡
- 需求：五个敌对生物，手机端，纯挂机也需要怪物自主巡逻/搜索/抓取
- 产出要求：单文件 GLB，带贴图、骨骼、原地动画，引擎直接加载

## 资产清单

| asset_id | 中文名 | 出场 | 身高 | 面数上限 | 动作 |
|---|---|---|---|---|---|
| `listener` | 窃听者 | N2 · N6 | 2.05 m | 8,000 | 7 |
| `distorted_doll` | 异常木偶 | N1 · N5 | 1.65 m | 7,000 | 7 |
| `smiler` | 暗笑者 | N3 · N7 | 2.15 m | 6,000 | 7 |
| `pool_lurker` | 水下潜伏者 | N4 | 1.70 m | 8,000 | 7 |
| `anomaly_boss` | 错误聚合体 | N7 | 2.80 m | 15,000 | 7 |

动作统一为：`idle / walk / run / alert / investigate / search / capture`。
前四个是移动与察觉，后三个对应游戏 AI 的搜索与抓取状态机。

## 实际交付

| asset_id | 三角面 | 骨骼 | clip | 文件大小 | uniform_scale |
|---|---|---|---|---|---|
| listener | 8,908 | 78 | 7 | 1.47 MB | 2.0950 |
| distorted_doll | 6,437 | 78 | 7 | 1.90 MB | 1.6533 |
| smiler | 5,322 | 78 | 7 | 1.25 MB | 2.1543 |
| pool_lurker | 7,080 | 78 | 7 | 1.82 MB | 1.7034 |
| anomaly_boss | 14,772 | 78 | 7 | 2.87 MB | 2.8056 |

全部：单网格、3 张内嵌贴图（baseColor/normal/ORM）、无 meshopt 依赖、动画全部原地。

## 产物位置

```
Backrooms_Monster_Batch_Skill/
├── monster_jobs.json              资产规格（本项目的）
├── art_output/
│   ├── batch_progress.json        检查点
│   ├── manifest.json              交付清单（sha256 + uniform_scale）
│   ├── 五怪成品对比.html           参考图 vs 成品对比页
│   └── <asset_id>/
│       ├── images/front-final.png 参考定稿
│       ├── raw/  rig/  animations/  release/  previews/
│       └── qa.md                  逐件质检报告
```

## 这个项目踩过的坑（按代价排序）

1. **导出 GLB 没骨骼没动画**：`enable_bake_animation: true` 静默失败，改成 `false` 才对。
   卡了整整一轮。
2. **木偶建出来没脸**：参考图是背面 + `blank head`，模型 prompt 里也写着 `faceless`，两边一起错。
   改成裂瓷脸 + 画上去的眼睛才解决。
3. **蛙人绑不上骨**：参考图蹲成四足，改出「上身前倾、膝微屈、腿分开」的 v4 才过。
4. **参考图"太丑"**：`weathered` 被画成霉斑，`sunken chest` 被画成骷髅。
   改成具体的材质行为描述 + 体量断言后一次过。
5. **建模额度用尽**：换了四个历史账号都是 0，隔一段时间再看 MarisaMcDermott 号已恢复。
   **不要凭旧记录断定没额度，先登录实测一次。**

## 复用方式

新游戏接进来时：

1. 复制 `templates/monster_jobs.example.json`，按自己的美术需求改。
2. 参考 `references/reference-prompting.md` 写自己的造型描述。
3. 规格表里的 `height_m` / `triangle_limit` / 动作清单全部按新游戏的需求填，**不要用上表**。

## 追加批次（2026-11-28 第五轮）：无脸租客 / 倾听者

这两只是**纯文字需求**进来的，走的就是 SKILL.md 的「第 2 步展开」链路，是本 Skill 的新流程首个实例：

| 资产 | nights | 高 | 参考图来源 | 状态 |
|---|---|---|---|---|
| `faceless_tenant` 无脸租客 | night1 | 1.92 m | 站内 gen_image_v2 → 四视图 | 四视图就绪，等建模额度 |
| `listener_v2` 倾听者 | night2 | 1.85 m | 站内 gen_image_v2 → 四视图 | 四视图就绪，等建模额度 |

要点（供后续 Agent 继承，但**不要照抄到别的游戏**）：

- 无脸角色必须把 `NEG` 里的 `no faceless blank head` 去掉，否则会硬塞一张脸；
  建模 prompt 也要写明 `no facial features at all`，否则建模会自己补五官。
- 倾听者的耳朵是**左右不对称**，四视图里必须保持一致；建模后要在 raw 渲染里确认没有镜像翻转。
- 两只的 7 个动作文案来自美术需求文档原文，已写进 `monster_jobs.json` 的 `motions`。
