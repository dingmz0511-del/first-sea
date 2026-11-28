# 参考图提示词：让模型能建、能绑、能认

参考图不是插画，是**建模的施工图**。一张好看但背对镜头、没有脸的图，建模出来就是废的。

## 四个必须写进 prompt 的块

```
[DESIGN]   造型描述：形体、比例、材质、颜色、非对称特征
[STYLE]    渲染质量：photoreal 3D render, game-ready sculpt, PBR, three-point lighting, neutral gray backdrop
[FRAMING]  朝向锁：STRICT FRONT VIEW ...
[NEG]      负面清单：no back view, no watermark, no extra limbs, no faceless blank head ...
```

## FRAMING 要写成硬约束

软描述会被忽略。实测有效：

```
STRICT FRONT VIEW. The camera faces the character head-on and we see the FRONT of the body:
the face, the chest and the front of both legs point directly at the viewer.
Both eyes (or the face plate) fully visible and readable.
Never a back view, never a rear view, never turned away, head not bowed down, no over-the-shoulder angle.
Full body from the top of the head to the soles of both feet, whole figure inside the frame,
standing centered, arms hanging slightly away from the torso so the silhouette is readable.
```

同时把 `no back view, no rear view, no faceless blank head` 抄进 NEG，两边都锁。

## 造型描述的三个反模式

| 反模式 | 后果 | 改法 |
|---|---|---|
| `completely faceless` / `blank head` | 建出来真的没脸，恐怖感变廉价 | 给**画上去**的五官：`thin painted eyes, small painted mouth, one hairline crack` |
| `weathered` / `aged` 不写具体 | 模型师会理解成霉斑、污渍 | 写材质行为：`rubbed-off patches showing bare pale wood at the joints` |
| `sunken chest, long arms` 单独堆 | 瘦成骷髅，没有体积 | 补体量词：`lean but healthy build with defined muscle` |

反过来，`not a gray clay render` / `fully textured` 这类**正向断言**要留着，能显著提升出图带材质的概率。

## 绑骨友好性

想绑 biped，参考图必须满足：

- 双腿分开、膝盖朝前（不要深蹲、不要盘腿）
- 手臂在体侧或微微张开（不要交叉在胸前）
- 四肢与躯干有清晰分界（不要糊成一坨）

蹲伏类怪物（水下潜伏者）要在"恐怖感"和"可绑骨"之间折中：**上身前倾、膝微屈、腿分开**就够了，
真的蹲到接近四足，人形骨骼套不上。

## 非对称 / 破碎类造型怎么写

不要写 `asymmetrical` 就完事，要给出**具体的不对称部位**：

```
Left arm and left shoulder are clearly oversized ... the right arm is thinner and made of
mismatched smaller shell fragments ... so the two halves do not match in scale or shape.
Rusted joint rings, some offset and not concentric.
Small blank porcelain face fragment embedded off-center in the chest, tilted.
```

堆到 3~4 处具体差异，出图才会有"崩坏感"而不是"手办感"。

## 出图后必须做的事

1. 逐张看图，检查：正面？有脸？四肢数量对？脚在画面内？
2. 不满意就重出 —— 生图额度通常远多于建模额度，**图不省**。
3. 定稿复制成 `images/front-final.png`，把 `bucket`/`key` 写进 `selected_references.json`。
4. **同步改 `model_prompt`**：图里的关键特征（有没有脸、站还是蹲）必须和建模文字一致，否则两边打架，模型退回旧样子。
