# 后室五怪 · 3D 资产交付

《弗鲁姆比的七夜》敌对生物的 3D 资产，用 Tripo Studio 批量生产。
本仓库同时是 `game-3d-asset-production` skill 的**项目实例 01**。

## 交付清单

| 资产 | 三角面 | 骨骼 | 动作 | 文件 | 引擎缩放 |
|---|---|---|---|---|---|
| 窃听者 `listener` | 8,908 | 78 | 7 | 1.47 MB | ×2.0940 |
| 异常木偶 `distorted_doll` | 6,437 | 78 | 7 | 1.90 MB | ×1.6533 |
| 暗笑者 `smiler` | 5,322 | 78 | 7 | 1.25 MB | ×2.1543 |
| 水下潜伏者 `pool_lurker` | 7,080 | 78 | 7 | 1.82 MB | ×1.7034 |
| 错误聚合体 `anomaly_boss` | 14,772 | 78 | 7 | 2.87 MB | ×2.8056 |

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

- **单文件自包含**：贴图（baseColor / normal / ORM）已内嵌，无外部依赖。
- **无 meshopt / draco**：不需要额外解码器。
- **全部原地动画**：clip 内没有根位移，移动由游戏 AI 驱动，直接套在角色控制器上即可。
- **轴心在脚底中心**：`min.y = 0`，放到地面 y=0 就是站地上的。
- **尺寸要缩放**：Tripo 不锁米制，每个模型都是 1 m 高，按上表的 `uniform_scale` 放大到目标身高。

## 目录

```
assets/<id>/
├── release/<id>-textured-rigged-animated.glb   交付物（唯一需要进引擎的文件）
├── previews/anim-idle.png                      渲染复核图
├── images/front-final.png                      建模用的参考定稿
└── qa.md                                       逐件质检报告
data/
├── manifest.json          含 sha256、uniform_scale、逐 clip 状态
├── batch_progress.json    生产检查点（Tripo operator id 全在里面）
└── monster_jobs.json      本项目的资产规格
docs/
└── 五怪成品对比.html       参考图 vs 成品，自包含可直接打开
```

## 给接手的人 / Agent

`data/batch_progress.json` 是唯一事实来源。每条记录都带 Tripo 的
`tripo_project_id` / `model_operator` / 每个 clip 的 `retarget_op`，
所以补动作、重导出都不需要重新建模，也不重复扣费。

续跑用 `game-3d-asset-production` skill：

```bash
export G3D_PROJECT_DIR="<本仓库克隆目录>"
python ~/.workbuddy/skills/game-3d-asset-production/scripts/pipeline.py --stage motion --clips investigate
python ~/.workbuddy/skills/game-3d-asset-production/scripts/pipeline.py --stage release
python ~/.workbuddy/skills/game-3d-asset-production/scripts/deliver.py
```

注意：`monster_jobs.json` 需要的 `art_output/` 布局与本仓库的 `assets/` 不同，
续跑前按 `data/` 里的检查点重建目录，或直接把本仓库当作只读交付物、在原生产目录续跑。

## 生产中踩过的坑（详见 skill 的 references）

1. `export` 的 `enable_bake_animation` 必须是 `false`，否则导出的 GLB 没有骨骼也没有动画，且不报错。
2. 参考图给了背面 / 没有脸，模型就真的没有脸；提示词要加硬朝向锁，建模 prompt 也要同步改。
3. 蹲伏姿态的参考图绑不上 biped，腿必须分开。
4. 对已完成的模型重新绑骨，会让该项目所有既有 retarget 失效（导出报 1004），必须重新定向全部动作。

## 许可

私有资产，仅限本项目使用。
