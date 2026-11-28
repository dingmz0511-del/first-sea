# 后室怪物 · 3D 资产交付 + 生产 Skill

《弗鲁姆比的七夜》敌对生物的 3D 资产，用 Tripo Studio 批量生产。
本仓库同时是 `game-3d-asset-production` skill 的**项目实例 01**，skill 源码就在 `skill/` 里。

## 交付清单（7 只，全部带贴图 / 骨骼 / 7 动作）

| 资产 | 三角面 | 骨骼 | 动作 | 文件 | 引擎缩放 |
|---|---|---|---|---|---|
| 窃听者 `listener` | 8,908 | 78 | 7 | 1.47 MB | ×2.0940 |
| 异常木偶 `distorted_doll` | 6,437 | 78 | 7 | 1.90 MB | ×1.6533 |
| 暗笑者 `smiler` | 5,322 | 78 | 7 | 1.25 MB | ×2.1543 |
| 水下潜伏者 `pool_lurker` | 7,080 | 78 | 7 | 1.82 MB | ×1.7034 |
| 错误聚合体 `anomaly_boss` | 14,772 | 78 | 7 | 2.87 MB | ×2.8056 |
| 无脸租客 `faceless_tenant` | 8,129 | 78 | 7 | 1.39 MB | ×1.9610 |
| 倾听者 `listener_v2` | 11,165 | 78 | 7 | 1.65 MB | ×1.8895 |

动作统一为 `idle / walk / run / alert / investigate / search / capture`。

## 直接接入

```js
// three.js 示例
const gltf = await new GLTFLoader().loadAsync('assets/smiler/release/smiler-textured-rigged-animated.glb');
const model = gltf.scene;
model.scale.setScalar(2.1543);          // Tripo 输出归一化到 1 m，必须按清单缩放
scene.add(model);

const mixer = new THREE.AnimationMixer(model);
const clip = THREE.AnimationClip.findByName(gltf.animations, 'idle');
mixer.clipAction(clip).play();
```

要点：

- **单文件自包含**：贴图已内嵌，无外部依赖。
- **无 meshopt / draco**：不需要额外解码器。
- **全部原地动画**：clip 内没有根位移，移动由游戏 AI 驱动。
- **轴心在脚底中心**：`min.y = 0`。
- **尺寸要缩放**：Tripo 不锁米制，每个模型都是 1 m 高，按上表 `uniform_scale` 放大。
- **动画名是动作描述句**，不是 `idle` 这类短名；顺序固定为
  `idle, walk, run, alert, investigate, search, capture`，按索引取更稳。

## 目录

```
skill/game-3d-asset-production/     ← 通用技能本体（SKILL.md + references + scripts）
assets/<id>/
├── release/<id>-textured-rigged-animated.glb   交付物
├── previews/anim-idle.png                      渲染复核图
├── images/*.png                                参考图 / 四视图
└── qa.md                                       逐件质检报告
data/
├── manifest.json          含 sha256、uniform_scale、逐 clip 状态
├── batch_progress.json    生产检查点（Tripo operator id 全在里面）
└── monster_jobs.json      本项目的资产规格与提示词
docs/
└── 五怪成品对比.html       参考图 vs 成品，自包含可直接打开
```

## 给接手的人 / Agent

`data/batch_progress.json` 是唯一事实来源。每条记录都带 Tripo 的
`tripo_project_id` / `model_operator` / 每个 clip 的 `retarget_op`，
所以补动作、重导出都不需要重新建模，也不重复扣费。

```bash
export G3D_PROJECT_DIR="<生产目录>"      # 需含 monster_jobs.json + art_output/
python skill/game-3d-asset-production/scripts/pipeline.py --stage motion --clips investigate
python skill/game-3d-asset-production/scripts/pipeline.py --stage release
python skill/game-3d-asset-production/scripts/deliver.py
```

## 生产中踩过的坑（详见 `skill/.../references`）

1. `export` 的 `enable_bake_animation` 必须是 `false`，否则 GLB 没骨骼没动画且不报错。
2. `export` 的 `animations` 填 **retarget operator_id**，不是 motion asset_id。
3. **重新绑骨、以及 `texture_model` 补贴图，都会让既有 retarget 全部失效**（导出 1004），必须重新定向。
4. `multiview_to_model` 必须显式传 `texture: true` / `pbr: true`，否则导出的模型没有任何贴图。
5. 参考姿势折到 90° 的驼背，重定向后角色会横躺；驼背控制在 40° 左右、躯干保持直立。
6. 参考图给了背面 / 没有脸，模型就真的没有脸；提示词要加硬朝向锁，建模 prompt 也要同步改。
7. 蹲伏姿态的参考图绑不上 biped，腿必须分开。
8. 项目归属账户；跨账号调用别号 project 一律 `1005 Insufficient permission`。

## 许可

私有资产，仅限本项目使用。
