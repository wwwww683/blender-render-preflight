# 案例参考：为什么这五个模块值得做

本文件提供两类内容，证据等级不同，引用时不得混淆：

- **来源案例**：原始文章作者的实测记录，硬件为 RTX 4060 / RTX 4090 D。这些数字**未在本技能环境复现**，只能作为量级参考和动机说明，不能当作当前任务的性能结论。
- **本机复核记录**：在 Blender 5.2.5 LTS（Windows，无界面 `-b --factory-startup`，CPU，160×120 测试场景）实际执行并验证的结果，按 SKILL.md 的证据等级标注。

来源文章：《我总结了5个让AI跑Blender渲染前必做项-附完整提示词》，https://www.douyin.com/article/7722466641098984738

## 案例 1：色彩管理对照（模块 1）

**场景**：写实人物「西域舞娘」，材质、灯光、曝光全部不变，只渲染一次。

**做法**：让 Agent 对同一份原始渲染数据套用 7 种 View Transform + 对比度组合，输出对照图。重点观察头发反光和肩膀金属饰品。

**结果**：原本颜色和亮度有明显区别的两个像素点，经 Standard 转换后全部变成纯白（高光溢出）；经 AgX 处理后高光之间的差异保留了下来。可以让 Agent 提取饰品附近两个像素点读 RGB 数值来验证，而不是凭感觉。作者最终采用 AgX + Medium High Contrast。

**为什么值得**：在反复让 Agent 调灯光和材质之前，先出一套色彩管理对照图——折腾半天想要的质感，可能换一个选项就有了。

**本机复核（已回读 + 已渲染）**：5.2.5 中 View Transform 位于 `scene.view_settings.view_transform`；静态 RNA 枚举只返回 `['NONE']`，但试赋值成功 7 项：Standard、Khronos PBR Neutral、AgX、Filmic、Filmic Log、False Color、Raw。真实全集还包含 ACES 1.3 和 ACES 2.0（通过故意赋非法值，从 TypeError 消息中读出完整枚举）。Look 的真实名称带前缀，如 `AgX - Medium High Contrast`、`AgX - Punchy`——文章里的「Medium High Contrast」在 5.x 中要用全名。同一场景 7 种变换各渲染一张对照图全部落盘成功。详见 snippets.md 模块 1。

## 案例 2：采样预算与动画预热（模块 2）

**场景**：雨中林道拉力赛动画，大量植被、体积雾、积水反射、玻璃折射、运动模糊，720 帧。

**数字（来源案例，未复现）**：
- 采样上限 128 vs 256，仅这一个参数之差，RTX 4060 上整段渲染时间相差约 **24 小时**。
- RTX 4090 D 上第一帧渲了 **224.91 秒**，后面连续 29 帧平均每帧只要 **70.71 秒**。拿第一帧耗时外推整段动画，预算会离谱。

**为什么值得**：参数取舍要用同帧多套参数的实测数据说话（耗时、画质、显存一起交给用户），「多花两分钟换这点细节值不值」由用户判断。动画预算必须连续试渲一小段，区分预热帧和稳定帧。

**本机复核（已回读 + 已渲染 + 已读取验证）**：Cycles 属性齐全——`samples`（默认 4096）、`use_adaptive_sampling`（默认 True）、`adaptive_threshold`（默认 0.01）、`use_denoising`、`denoiser`（OPENIMAGEDENOISE）、`max_bounces`（默认 12）、`device`。降噪 A/B 结构已跑通（同区域开关降噪各渲一张并计时）；测试场景极小，耗时数字不构成预算依据。

动画预算逐帧测量已在本机跑通，并暴露过一个真实缺陷：原示例循环里不改 `render.filepath`，连渲 3 帧后目录里 0 个帧文件，只剩最后一帧，还把上一步的 `denoise_True.png` 覆盖掉（哈希被改写）。原因是 `write_still=True` 原样使用输出路径，既不补帧号也不替换 `####`（实测落盘字面量 `frame_####.png`），而 `animation=True` 才会按前缀自动编号。修复后每帧写 `frame_%04d.png` 到独立目录，得到 4 个互不相同的帧文件，预置对照图哈希不变，输出路径/格式/降噪开关/分辨率百分比/当前帧全部回读复原，模拟中途抛异常时 `finally` 仍完成恢复。详见 snippets.md 模块 2。

## 案例 3：局部试渲（模块 3）

**场景**：人物有皮肤毛孔、面部绒毛、嘴唇纹路、衣服编织纹理、金属饰品微结构，但一千多像素宽的预览图里根本看不清。

**数字（来源案例，未复现）**：5464×8196 画幅下，RTX 4060 用 Render Region 单独渲染：头纱 **34 秒**、宝石 **18 秒**、面部 **113 秒**。不必为看清嘴唇纹路把整张 8K 渲出来。

**附带用途**：验证降噪是否抹掉材质细节——同一块丝绸面料、同分辨率同采样，一张开降噪一张关降噪，放大到 100% 直接对比。

**本机复核（已渲染 + 已读取验证）**：160×120 场景设 `use_border=True`、边界 0.25–0.75：
- `use_crop_to_border=False`：输出仍是完整画布 **160×120**（区域外为黑边）。
- `use_crop_to_border=True`：输出实际变为 **80×60**（用纯 Python 解析 PNG IHDR 确认）。
这正是 SKILL.md 模块 3 要求区分的两种行为。试渲后边界、裁剪、引擎全部恢复原值（已回读）。

## 案例 4：多通道渲染（模块 4，作者最推荐）

核心目的：直出图之后，**不重新渲染**也能进一步处理画面。

### 4a. 渲染后重新打光（Light Groups）

**场景**：Blender 里搭了摄影棚——主光、补光、轮廓光、眼神光、反光板、环境光、背景棚纸共 7 组光。渲染前让 Agent 用 Light Groups 把 7 组光分别拆分出来。

**做法**：渲染完成后，Agent 写了一个网页版分光台：拖滑块，人物身上的光影实时变化，全程不用打开 Blender。原理是线性光照数据运算：想把轮廓光增强 20%，就把该组光的线性数据乘以 1.2 再叠加回原画面。

**数字（来源案例，未复现）**：最终调整为主光 +29%、补光 −34%、轮廓光 +120%、背景棚纸亮度 −62%。这些数值不可能在渲染前预知，是拖着滑块对比原图才调出来的。而这张 4K 人物图在 RTX 4090 D 上单张渲染近 **27 分钟**——多通道让这一切不用重渲。

### 4b. 免抠图进 PS 精修（Cryptomatte）

**场景**：半透明头纱透着后面的皮肤衣服，还挂金边、丝线、小珠子——在 PS 里根本没法抠。但建模时就知道哪里是纱哪里是金边，没必要后期重新抠一遍。

**做法**：Cryptomatte 利用渲染时保留的物体/材质信息直接提取部件遮罩，**连半透明区域的覆盖权重也能保留**。作者让 Agent 直接产出带独立蒙版的 16-bit PSD：15 个曲线调整层分别处理肤色、眼神、唇色、头发、服装、金属饰品、头纱等，另给眉睫、唇纹、金饰做单独锐化层。

### 4c. 动画要按需裁剪通道

**数字（来源案例，未复现）**：舞娘人物那套多通道规格（45 个图层）单张近 **4GB**；720 帧动画照搬不可接受。赛车动画（24 秒 720 帧）提前只拆后期真正要用的：Cabin（车厢/驾驶员/雨刮器遮罩）、Road（路面及浅水区域遮罩）、Mist（远近关系），另保留降噪前画面和采样次数用于检查渲染质量。最终 720 帧多层 EXR 合计 **39.5GB**。评论区补充（作者认可）：EXR 记得开压缩（如 DWAA），无损多通道一张图可能到 1GB。

**本机复核（已渲染 + 已读取验证，5.2.5 完整跑通）**：
- 灯光组 API：`view_layer.lightgroups.add(name="Key")`（**没有 `.new`**）；组名写在**物体**上 `obj.lightgroup="Key"`（灯数据没有此属性）。渲染后 Render Layers 节点出现 `Combined_Key`、`Combined_Rim` 输出。
- 场景主输出 `image_settings.file_format='OPEN_EXR_MULTILAYER'` 在无界面环境下**赋值失败**（即使引擎已是 CYCLES、启用 cycles 插件后仍失败）；但 Compositor File Output **节点级** `node.format.file_format='OPEN_EXR_MULTILAYER'` 赋值成功并真实写盘。这实证了 SKILL.md「两处格式分别验证」的必要性。
- 5.x File Output 节点没有 `file_slots`/`base_path`，改用 `file_output_items.new(socket_type, name=...)` + `file_name` 文件名模板；输出目录跟随场景 `render.filepath`。
- 最终 EXR 为 **13 个 part 的 multipart 文件**：Image、Alpha、Depth、Mist、Normal、CryptoObject00–02、CryptoMaterial00–02、Combined_Key、Combined_Rim。颜色层压缩 DWAA、数据层 ZIP；Image part 内含两组 Cryptomatte 元数据（name/hash/manifest/conversion）。全部用纯 Python 解析文件头确认，不是只看扩展名。
- 完整可跑脚本与解析器见 snippets.md 模块 4。

## 案例 5：合成后期（模块 5）

**场景**：赛车动画的本地后期合成程序，720 帧**一帧都没重渲**。

**做法（来源案例，未复现）**：
1. 压低车手头盔和仪表台亮度，提亮窗外湿润路面的反光，用 Mist 调远处雨雾层次。
2. 给前挡风玻璃后期加雨：雨刮器原本就在动，后加的雨滴不能挂在原地不动——让 Agent 回 Blender 读出每帧雨刮转动角度、相机与车身位置关系，按行驶速度和横向加速度计算水滴在玻璃上的滑动；雨刮扫过就刮掉新水滴、留一点弧形水痕。
3. 前面调车厢亮度的 Cabin 遮罩顺便用来限制雨滴合成范围——不然雨就下到车手头盔上了。

**为什么值得**：一套节点搭好，几百帧动画复用。通道清单要在渲染前就想好（案例 4c），合成阶段才有原料。要求非破坏性：可独立调整、可随时还原、可绕过。

**本机复核（已回读 + 已渲染 + 已读取验证）**：5.x 合成器入口为 `bpy.data.node_groups.new(name, "CompositorNodeTree")` + `scene.compositing_node_group`；`Scene.node_tree` 已移除，`use_nodes` 触发弃用警告（预计 6.0 移除）。试验后 `compositing_node_group=None` + 删除临时节点树 + 引擎还原全部成功。

效果节点链也已在本机执行：`CompositorNodeComposite` 在 5.2.5 报 `Node type CompositorNodeComposite undefined`，改用 `tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")` + `NodeGroupOutput` 后跑通。旁路直连、插入 `CompositorNodeExposure`、再插入 `CompositorNodeGlare` 三次渲染的输出哈希互不相同，证明效果真的进了输出。`CompositorNodeGlare` 的 `glare_type`/`quality`/`threshold`/`size` 属性已全部不存在，参数改在输入插槽上设置。详见 snippets.md 模块 5。

## 附录：原始文章提示词（历史参考）

执行以本仓库 `prompt.txt` 为准；下面是来源文章的原始五段提示词，保留作对照：

> 在正式渲染之前，请根据当前Blender场景的实际情况，完成以下渲染优化工作：
> 1. 色彩管理：检查当前场景的色彩空间、View Transform、曝光及对比度，评估AgX等色彩管理方案，避免高光溢出及暗部细节丢失。
> 2. 渲染质量与效率：根据场景复杂程度和硬件性能，优化自适应采样（Adaptive Sampling）、光线反弹（Light Paths）及智能降噪（Denoising）参数，在保证画面质量的前提下缩短渲染时间。
> 3. 局部试渲：自动识别画面中对细节要求较高的区域，按照最终输出分辨率进行局部渲染（Render Region），检查材质、纹理、反射、透明物体及降噪造成的细节损失。
> 4. 多通道渲染：根据后期需求配置OpenEXR MultiLayer，按需启用Light Groups、光学分解、Cryptomatte、Mist、Normal及自定义AOV通道，保留线性光照数据，同时输出一份带色彩管理的16-bit PNG原图。
> 5. 合成后期：利用Blender Compositor搭建一套可独立调整、可随时还原的非破坏性后期合成流程，根据画面需要配置调光、调色、辉光及镜头效果。
>
> 以上工作根据当前渲染器、静帧或动画类型自适应配置，不擅自改变原有构图、模型、灯光及材质外观。正式渲染前，提供优化前后的试渲对比图、参数调整说明、预计渲染耗时及存储占用，待我确认后再执行最终渲染。

## 引用规则

- 来源案例的耗时、容量、硬件数字只能说明「量级」和「为什么值得做」，不得替代当前场景的测量（SKILL.md「测量与预算」）。
- 本机复核记录绑定 Blender 5.2.5 LTS / Windows / 无界面 / CPU；换版本、换引擎、换平台必须重新验证，尤其是枚举可写性和节点 API。
- 案例中「让 Agent 写网页分光台 / 16-bit PSD」属于下游应用思路，本技能只负责把线性通道和遮罩正确渲染出来，不承诺下游工具链。
