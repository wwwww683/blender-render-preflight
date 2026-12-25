# 即用代码片段（bpy）

按 SKILL.md 五个模块组织的可复制代码。每段标注证据等级：

- ✅ **已实测**：Blender 5.2.5 LTS，Windows，无界面 `blender -b --factory-startup -P script.py`，CPU，160×120 测试场景真实跑通并验证输出。
- ⚠️ **旧版写法**：4.x 及更早的 API，未在本机验证，使用前必须先内省当前版本。
- ◇ **结构示例**：逻辑骨架，未在本机执行，参数和节点名以当前版本为准。

运行约定：

- 无界面执行时**退出码不可靠**（实测出现过输出完整但 exit 1 的瞬时现象）。以脚本末尾的完成标记（如 `print("DONE")`）和实际落盘文件判断成败。
- 所有赋值走 `try_set`：试赋值 → 异常捕获 → 回读。浮点属性按 float32 存储，回读比较要带容差，否则 `0.1` 会被误判为 MISMATCH（实测 `0.1 -> 0.10000000149011612`）。
- 试验输出进独立目录，开始前清空旧文件（注意：失败的路径拼接可能留下**同名目录**，清理时要一并处理）。
- 片段只改渲染设置与合成流程，不擅自改构图、模型、灯光、材质外观；结束恢复原值。
- **循环渲染必须每轮写唯一文件名**（帧号或候选名）。`write_still=True` 原样使用 `filepath`，既不补帧号也不替换 `####` 占位符；复用同一路径会只剩最后一帧，还会覆盖上一步的对照图。
- 所有临时改动用 `try/finally` 恢复，异常路径也要回滚，恢复后回读确认。灯光组、通道开关、节点组属于场景持久改动，同样要回滚。

## 0. 通用工具 ✅

```python
import bpy, os, struct

def try_set(obj, attr, value):
    """试赋值 + 回读。返回是否成功；失败打印原值和异常，不静默跳过。"""
    old = getattr(obj, attr, None)
    try:
        setattr(obj, attr, value)
        new = getattr(obj, attr)
        if isinstance(value, float) and isinstance(new, (int, float)):
            ok = abs(new - value) <= 1e-5 * max(1.0, abs(value))  # float32 容差
        else:
            ok = new == value
        print("TRYSET", attr, "OK" if ok else "MISMATCH", repr(old), "->", repr(new))
        return ok
    except Exception as e:
        print("TRYSET_FAIL", attr, repr(value), repr(e))
        return False

def enum_leak(obj, attr):
    """静态枚举只返回 ['NONE'] 时的兜底：故意赋非法值，
    TypeError 消息里会列出真实可写全集。实测 5.2.5 有效。"""
    try:
        setattr(obj, attr, "__nope__")
    except Exception as e:
        print("REAL_ENUM", attr, str(e))

def png_size(path):
    """纯 Python 读 PNG IHDR，验证实际输出尺寸（不依赖图像库）。"""
    with open(path, "rb") as f:
        head = f.read(26)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])

def clean_dir(out):
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(out):
        p = os.path.join(out, name)
        if os.path.isfile(p):
            os.remove(p)
        # 目录残留（失败路径拼接的产物）按需 shutil.rmtree，先确认是本次试验目录
```

实测 `enum_leak` 在 5.2.5 读出的真实全集：

- `view_settings.view_transform`：Standard, ACES 1.3, ACES 2.0, Khronos PBR Neutral, AgX, Filmic, Filmic Log, False Color, Raw
- `view_settings.look`（AgX 下）：None, AgX - Punchy, AgX - Greyscale, AgX - Very High Contrast, AgX - High Contrast, AgX - Medium High Contrast, AgX - Base Contrast, AgX - Medium Low Contrast, AgX - Low Contrast, AgX - Very Low Contrast
- `display_settings.display_device`：sRGB, Display P3, Rec.1886, Rec.2020, Rec.2100-PQ, Rec.2100-HLG

## 1. 色彩管理对照 ✅

5.x 注意：View Transform / Look / 曝光 / 伽马都在 `scene.view_settings`；`scene.display_settings` 只剩 `display_device` 和 `emulation`。⚠️ 4.x 同样是 `view_settings.view_transform`（`display_settings.display_transform` 是显示设备变换，不是 View Transform，别混）。

```python
sc = bpy.context.scene
ds = sc.view_settings
print("VT_NOW", ds.view_transform, "LOOK_NOW", ds.look)   # 实测静态枚举=['NONE']，当前值 AgX
enum_leak(ds, "view_transform")                            # 拿真实全集

orig_vt, orig_look, orig_path = ds.view_transform, ds.look, sc.render.filepath
candidates = ["Standard", "Khronos PBR Neutral", "AgX", "Filmic", "Filmic Log", "False Color", "Raw"]
ok = [vt for vt in candidates if try_set(ds, "view_transform", vt)]

# 同一场景、同一帧、同一份渲染数据，每种变换各出一张对照图
try:
    for vt in ok:
        ds.view_transform = vt
        ds.look = "None"
        sc.render.filepath = OUT + "/cm_" + vt.replace(" ", "_") + ".png"   # 每种变换唯一文件名
        bpy.ops.render.render(write_still=True)
finally:
    ds.view_transform, ds.look = orig_vt, orig_look        # 恢复（异常路径也恢复）
    sc.render.filepath = orig_path
```

实测：7 种变换全部试赋值成功并各落盘一张 PNG。Look 要用全名（`AgX - Medium High Contrast`，不是 `Medium High Contrast`）。对照图交给用户挑，或让 Agent 读高光区两个像素的 RGB 验证裁剪差异（案例 1）。

## 2. 质量与效率：参数内省 + 同条件 A/B + 动画预算 ✅

```python
sc = bpy.context.scene
try_set(sc.render, "engine", "CYCLES")          # 引擎枚举可能只列 EEVEE，但赋值可成功；回读确认
cy = sc.cycles
for attr in ("samples", "use_adaptive_sampling", "adaptive_threshold",
             "use_denoising", "denoiser", "max_bounces", "device"):
    print("CYC", attr, getattr(cy, attr, None))  # 实测默认: 4096 / True / 0.01 / True / OPENIMAGEDENOISE / 12 / CPU

# 降噪 A/B：同机位同区域同采样，只切降噪开关（实测结构跑通）
# 临时改动必须 try/finally 恢复，否则 use_denoising 和 filepath 会泄漏到后面的片段
import time
orig_denoise, orig_path = cy.use_denoising, sc.render.filepath
try:
    for flag in (False, True):
        cy.use_denoising = flag
        sc.render.filepath = OUT + "/denoise_" + str(flag) + ".png"   # 每个候选唯一文件名
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print("DENOISE_AB", flag, round(time.perf_counter() - t0, 3), "s")
finally:
    cy.use_denoising = orig_denoise
    sc.render.filepath = orig_path
```

动画预算（本机跑通；数字必须来自当前场景连续帧，见案例 2）：

```python
import os, time
# 逐帧渲染必须每帧写唯一文件名：write_still=True 原样使用 filepath，
# 不自动补帧号，也不替换 #### 占位符（实测生成字面量 frame_####.png）。
# 复用同一路径只会剩最后一帧，还会覆盖上一步的降噪对照图。
orig = {"filepath": sc.render.filepath,
        "file_format": sc.render.image_settings.file_format,
        "use_denoising": sc.cycles.use_denoising,
        "frame_current": sc.frame_current,
        "resolution_percentage": sc.render.resolution_percentage}
anim_dir = OUT + "/anim_budget"        # 预算帧单独目录，不与对照图混放
os.makedirs(anim_dir, exist_ok=True)
start, n = sc.frame_start, 3           # 1 帧暖机 + n 帧稳定；正式预算按场景加长
times = []
try:
    for f in range(start, start + n + 1):        # 多渲一帧作暖机，统计时丢弃
        sc.frame_set(f)
        sc.render.filepath = "%s/frame_%04d.png" % (anim_dir, f)   # Python 侧格式化帧号
        t0 = time.perf_counter()
        bpy.ops.render.render(write_still=True)
        times.append(time.perf_counter() - t0)
finally:
    sc.render.filepath = orig["filepath"]
    sc.render.image_settings.file_format = orig["file_format"]
    sc.cycles.use_denoising = orig["use_denoising"]
    sc.render.resolution_percentage = orig["resolution_percentage"]
    sc.frame_set(orig["frame_current"])

stable = times[1:]                   # 首帧含着色器编译/缓存预热，不能外推
print("WARMUP", round(times[0], 3), "STABLE_MEAN", round(sum(stable) / len(stable), 3))
got = sorted(os.listdir(anim_dir))
print("FRAME_FILES", len(got), got)
assert len(got) == n + 1, "帧序列数量不符：可能发生覆盖"   # 覆盖在这里暴露，而不是交付后
```

实测（5.2.5，64×48，Cycles 4 采样，立方体旋转关键帧）：修复前连渲 3 帧得到 0 个帧文件，`denoise_True.png` 哈希被改写；修复后得到 4 个互不相同的帧文件，预置对照图哈希不变，`filepath` / `file_format` / `use_denoising` / `frame_current` / `resolution_percentage` 全部回读复原，模拟中途抛异常时 `finally` 仍完成恢复。

编号行为对照（实测）：`bpy.ops.render.render(animation=True)` 会按 `filepath` 前缀自动补帧号（`frame_0001`…）；`write_still=True` 不会，`####` 保持字面量。要逐帧控参数就用 Python 格式化帧号，要整段交给 Blender 就用 `animation=True`。

计时注意：记录是否含写盘/合成；基线与候选交叉顺序重复；低分辨率测量必须标缩放比例和不确定性。EEVEE/Workbench 只调当前版本真实存在的采样/阴影/反射/体积/简化属性，先内省再赋值。

## 3. 局部试渲：Render Border 与 Crop ✅

```python
r = sc.render
orig = (r.use_border, r.use_crop_to_border,
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y, r.filepath)
try:
    try_set(r, "use_border", True)
    try_set(r, "border_min_x", 0.25); try_set(r, "border_max_x", 0.75)   # 归一化 0–1
    try_set(r, "border_min_y", 0.25); try_set(r, "border_max_y", 0.75)

    try_set(r, "use_crop_to_border", False)      # 完整画布，区域外黑边
    r.filepath = OUT + "/border_full.png"
    bpy.ops.render.render(write_still=True)
    print("FULL_SIZE", png_size(OUT + "/border_full.png"))    # 实测 160×120 不变

    try_set(r, "use_crop_to_border", True)       # 输出尺寸真的变小
    r.filepath = OUT + "/border_crop.png"
    bpy.ops.render.render(write_still=True)
    print("CROP_SIZE", png_size(OUT + "/border_crop.png"))    # 实测 80×60
finally:
    (r.use_border, r.use_crop_to_border, r.border_min_x, r.border_max_x,
     r.border_min_y, r.border_max_y, r.filepath) = orig   # 恢复，含输出路径
```

按最终输出分辨率设 `resolution_x/y` 后再框区域，才是「最终像素尺度」的局部检查（案例 3：8K 画幅下头纱 34s/宝石 18s/面部 113s，来源数字未复现）。动画至少查首段/稳定段/复杂段代表帧；局部结果不能代替全帧运动稳定性。

## 4. 多通道 EXR：5.x 完整可跑脚本 ✅

这是本机端到端验证过的完整流程：灯光组 → 通道开关 → Mist → 合成器 File Output 节点级 MultiLayer EXR（DWAA）→ 渲染 → 解析验证 → 恢复。实测产出 13 part 的 multipart EXR，Cryptomatte manifest 齐全。

```python
import bpy, os

OUT = "D:/preflight_test"          # 换成你的隔离目录
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene
vl = bpy.context.view_layer
r = sc.render
PASS_FLAGS = ("use_pass_cryptomatte_object", "use_pass_cryptomatte_material",
              "use_pass_mist", "use_pass_normal", "use_pass_z")

# --- 先存下所有会被改动的状态：通道开关、灯光组、Mist 都是场景持久改动 ---
orig = {
    "engine": r.engine, "filepath": r.filepath,
    "file_format": r.image_settings.file_format,
    "res": (r.resolution_x, r.resolution_y, r.resolution_percentage),
    "samples": sc.cycles.samples, "denoise": sc.cycles.use_denoising,
    "use_comp": r.use_compositing,
    "group": getattr(sc, "compositing_node_group", None),
    "passes": {p: getattr(vl, p) for p in PASS_FLAGS},
    "lightgroups": [g.name for g in vl.lightgroups],
    "obj_lg": {o.name: o.lightgroup for o in sc.objects if o.type == "LIGHT"},
    "mist": (sc.world.mist_settings.start, sc.world.mist_settings.depth) if sc.world else None,
}
tree = None
try:
    # --- 引擎与质量（测试用小值；正式值由模块 2 的 A/B 决定）---
    try_set(r, "engine", "CYCLES")
    sc.cycles.samples = 16
    sc.cycles.use_denoising = False
    r.resolution_x, r.resolution_y = 160, 120
    r.resolution_percentage = 100

    # --- 灯光组：集合用 .add（没有 .new）；组名写在物体上，不是灯数据 ---
    vl.lightgroups.add(name="Key")
    vl.lightgroups.add(name="Rim")
    for obj in sc.objects:
        if obj.type == "LIGHT":
            obj.lightgroup = "Key"     # 按你的灯光分组赋值；实测 obj.lightgroup 可写
    # 渲染后 Render Layers 节点会出现 Combined_Key / Combined_Rim 输出

    # --- 通道：只开后期真正需要的 ---
    for p in PASS_FLAGS:
        try_set(vl, p, True)
    if sc.world:                        # Mist 范围：5.x 是 start+depth，没有 end
        try_set(sc.world.mist_settings, "start", 0.1)
        try_set(sc.world.mist_settings, "depth", 20.0)

    # --- 场景主输出：MultiLayer 可能赋不上（实测无界面下失败），失败就退 PNG ---
    isi = r.image_settings
    if not try_set(isi, "file_format", "OPEN_EXR_MULTILAYER"):
        try_set(isi, "file_format", "PNG")
    r.filepath = OUT + "/"      # 目录式路径；File Output 的输出目录跟随这里

    # --- 合成器侧车：5.x 入口 ---
    tree = bpy.data.node_groups.new("Preflight", "CompositorNodeTree")
    sc.compositing_node_group = tree
    r.use_compositing = True
    rl = tree.nodes.new("CompositorNodeRLayers")
    of = tree.nodes.new("CompositorNodeOutputFile")
    try_set(of.format, "file_format", "OPEN_EXR_MULTILAYER")   # 节点级可写（实测）
    try_set(of.format, "exr_codec", "DWAA")                    # 动画必开压缩
    of.name = "Passes"
    of.file_name = "passes_{node_name}"   # 文件名模板，不是路径！绝对路径会被拼到场景路径后报错
    SOCK_MAP = {"VALUE": "FLOAT"}         # RL 标量插槽 .type='VALUE'，输出项枚举要 'FLOAT'
    for s in rl.outputs:
        if not s.enabled:
            continue
        of.file_output_items.new(SOCK_MAP.get(s.type, s.type), name=s.name)  # 两个参数都必填
        tree.links.new(s, of.inputs[s.name])

    bpy.ops.render.render(write_still=True)
finally:
    # --- 恢复：异常路径也回滚，并回读确认 ---
    try_set(r, "engine", orig["engine"])
    r.use_compositing = orig["use_comp"]
    if hasattr(sc, "compositing_node_group"):
        sc.compositing_node_group = orig["group"]
    if tree is not None:
        bpy.data.node_groups.remove(tree)
    for p, v in orig["passes"].items():
        try_set(vl, p, v)
    for g in list(vl.lightgroups):
        if g.name not in orig["lightgroups"]:
            try:
                vl.lightgroups.remove(g)
            except Exception as e:
                print("RESTORE_FAIL lightgroup", g.name, repr(e))
    for name, lg in orig["obj_lg"].items():
        obj = sc.objects.get(name)
        if obj:
            obj.lightgroup = lg
    if orig["mist"] and sc.world:
        sc.world.mist_settings.start, sc.world.mist_settings.depth = orig["mist"]
    r.resolution_x, r.resolution_y, r.resolution_percentage = orig["res"]
    sc.cycles.samples, sc.cycles.use_denoising = orig["samples"], orig["denoise"]
    try_set(r.image_settings, "file_format", orig["file_format"])
    r.filepath = orig["filepath"]
    print("RESTORED", r.engine == orig["engine"], r.filepath == orig["filepath"],
          [g.name for g in vl.lightgroups] == orig["lightgroups"],
          all(getattr(vl, p) == v for p, v in orig["passes"].items()))
print("DONE")
```

实测输出（解析文件头确认，不是看扩展名）：13 个 part——Image、Alpha、Depth、Mist、Normal、CryptoObject00–02、CryptoMaterial00–02、Combined_Key、Combined_Rim；颜色层 DWAA、数据层 ZIP；Image part 含两组 cryptomatte 元数据（name/hash/manifest/conversion）。

⚠️ 4.x 分支（未本机验证，先内省再用）：

```python
# 4.x: sc.use_nodes = True; tree = sc.node_tree
# of.base_path = OUT + "/passes/"          # 4.x 节点自带目录
# of.file_slots.new("Image")               # 4.x 是 file_slots
# 4.x 场景主输出通常可直接设 OPEN_EXR_MULTILAYER；仍以试赋值+回读+真实文件为准
```

### EXR 验证：multipart 感知解析器 ✅

扩展名 `.exr` 不证明 MultiLayer；单部分解析器读 multipart 文件会**误报只剩 Image 一层**（本机第一版就踩了这个坑）。multipart 标志是 version 字段的 **0x1000** 位（0x10 是错的）。

```python
import struct

def read_exr_parts(path):
    """纯 Python 读 EXR 头，支持 multipart。返回每个 part 的通道/压缩/窗口/cryptomatte 元数据。"""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x76\x2f\x31\x01":
        raise ValueError("not an EXR file")
    flags = struct.unpack("<i", data[4:8])[0]
    multipart = bool(flags & 0x1000)          # 实测 5.2.5 输出 flags=0x1002
    pos, parts = 8, []
    while True:
        attrs = {}
        while True:
            end = data.index(b"\x00", pos); name = data[pos:end].decode(); pos = end + 1
            if name == "":
                break
            end = data.index(b"\x00", pos); typ = data[pos:end].decode(); pos = end + 1
            size = struct.unpack("<i", data[pos:pos + 4])[0]; pos += 4
            attrs[name] = (typ, data[pos:pos + size]); pos += size
        if not attrs:                          # 空 header = 所有 part 头结束
            break
        parts.append(attrs)
        if not multipart:
            break
    comp = {0:"NONE",1:"RLE",2:"ZIPS",3:"ZIP",4:"PIZ",5:"PXR24",6:"B44",7:"B44A",8:"DWAA",9:"DWAB"}
    out = []
    for attrs in parts:
        channels, buf = [], attrs.get("channels", ("", b""))[1]
        p = 0
        while p < len(buf) and buf[p] != 0:
            e = buf.index(b"\x00", p); cname = buf[p:e].decode(); p = e + 1
            ptype = struct.unpack("<i", buf[p:p + 4])[0]; p += 16   # 4字节类型+12字节保留
            channels.append((cname, {0:"UINT",1:"HALF",2:"FLOAT"}.get(ptype, str(ptype))))
        out.append({
            "part": attrs["name"][1].rstrip(b"\x00").decode() if "name" in attrs else "(single)",
            "channels": channels,
            "compression": comp.get(attrs["compression"][1][0], "?") if "compression" in attrs else "?",
            "dataWindow": struct.unpack("<4i", attrs["dataWindow"][1]) if "dataWindow" in attrs else None,
            "cryptomatte": [a for a in attrs if a.startswith("cryptomatte/")],
        })
    return out

for info in read_exr_parts(OUT + "/passes_Passes.exr"):
    print(info["part"], info["compression"], [c[0] for c in info["channels"]], len(info["cryptomatte"]))
```

核对清单：part 数与链接的输出数一致；通道名/位深（HALF/FLOAT）符合预期；压缩生效；Cryptomatte 有 manifest；dataWindow 等于目标分辨率。动画容量 = 实测单帧大小 × 帧数 + 临时文件余量（案例 4c：720 帧只留 Cabin/Road/Mist 仍 39.5GB，来源数字未复现）。

## 5. 合成：可绕过、可回退 ✅（入口、组输出、效果节点与恢复）

```python
sc = bpy.context.scene
orig_group = getattr(sc, "compositing_node_group", None)   # 5.x；⚠️ 4.x 是 sc.node_tree + use_nodes
orig_use_comp = sc.render.use_compositing
orig_path = sc.render.filepath

tree = None
try:
    tree = bpy.data.node_groups.new("PreflightGrade", "CompositorNodeTree")
    # 5.x 没有 CompositorNodeComposite：组输出 = interface 声明 + NodeGroupOutput
    tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    sc.compositing_node_group = tree
    sc.render.use_compositing = True
    rl = tree.nodes.new("CompositorNodeRLayers")
    go = tree.nodes.new("NodeGroupOutput")
    tree.links.new(rl.outputs["Image"], go.inputs["Image"])   # 旁路：先直连，保证可绕过

    sc.render.filepath = OUT + "/bypass.png"
    bpy.ops.render.render(write_still=True)

    # 效果节点独立插入，随时可摘掉回到旁路（实测 Exposure 改变了输出哈希）
    exp = tree.nodes.new("CompositorNodeExposure")
    exp.inputs["Exposure"].default_value = 2.0        # 5.x 参数在输入插槽上，不是节点属性
    for l in list(tree.links):
        if l.to_node == go:
            tree.links.remove(l)
    tree.links.new(rl.outputs["Image"], exp.inputs["Image"])
    tree.links.new(exp.outputs["Image"], go.inputs["Image"])
    sc.render.filepath = OUT + "/graded.png"          # 候选另存，不覆盖旁路图
    bpy.ops.render.render(write_still=True)

    # 辉光同理（实测可跑）：CompositorNodeGlare 的 Strength/Threshold/Size 都是输入插槽
    # gl = tree.nodes.new("CompositorNodeGlare")
    # gl.inputs["Strength"].default_value = 1.0
finally:
    # 恢复原状（实测成功；异常路径也恢复）
    sc.compositing_node_group = orig_group
    sc.render.use_compositing = orig_use_comp
    sc.render.filepath = orig_path
    if tree is not None:
        bpy.data.node_groups.remove(tree)
```

实测（5.2.5）：`CompositorNodeComposite` 报 `RuntimeError: Error: Node type CompositorNodeComposite undefined`，必须改用 `tree.interface.new_socket(..., in_out="OUTPUT", socket_type="NodeSocketColor")` + `NodeGroupOutput`。旁路图、加 Exposure 的候选图、再加 Glare 的候选图三者哈希互不相同，证明效果真的进了输出而不是只建了节点。`CompositorNodeGlare` 的 `glare_type`/`quality`/`threshold`/`size` 属性在 5.2.5 全部不存在（`hasattr` 均为 False），参数改在输入插槽上设置。⚠️ 4.x 才有 `CompositorNodeComposite`。

原则：保留原始 Render Layers 直连作为旁路；调光/调色/辉光/雾效拆成独立可检查节点；每个 Output File 用唯一 `file_name` 模板（5.x 目录跟随场景输出路径，⚠️ 4.x 可用 `base_path` 独立目录）；渲染后清点旁产物。动画避免单帧随机值，连续帧检查后才能标「已视觉检查」。

## 6. 实测陷阱清单（5.2.5，错误原文可 grep）

| 陷阱 | 实测证据 | 对策 |
| --- | --- | --- |
| 静态枚举骗人 | `view_transform`/`look` 枚举只返回 `['NONE']`，当前值却是 AgX | 试赋值+回读；`enum_leak` 读真实全集 |
| 场景级 MultiLayer 赋不上 | `TypeError: ... enum "OPEN_EXR_MULTILAYER" not found in ('AVIF','JPEG','OPEN_EXR','PNG',...)`，引擎已是 CYCLES、启用 cycles 插件后依旧 | 改走 Compositor File Output 节点级 `of.format`（实测可写）；两处分别验证 |
| `Scene.node_tree` 没了 | 5.x hasattr=False；`use_nodes` 弃用警告「expected to be removed in Blender 6.0」 | `bpy.data.node_groups.new(..., "CompositorNodeTree")` + `sc.compositing_node_group` |
| 灯光组 `.new` 不存在 | `AttributeError: bpy_prop_collection: attribute "new" not found` | `vl.lightgroups.add(name=...)`；组名在 `obj.lightgroup`，灯数据没有 |
| File Output 旧 API 没了 | 5.x 无 `file_slots`/`base_path` | `file_output_items.new(socket_type, name=...)` 两参必填；`file_name` 是模板 |
| 插槽类型名不一致 | RL 标量 `.type='VALUE'`，输出项枚举要 `'FLOAT'` | `SOCK_MAP={"VALUE":"FLOAT"}` |
| `file_name` 当路径用 | 绝对路径被拼到场景 filepath 后：`...main.png\D:\...exr` 保存失败，还留下同名**目录** | 场景 filepath 用目录式；`file_name` 只写模板如 `passes_{node_name}` |
| Mist 没有 `end` | `WorldMistSettings` 属性只有 start/depth/falloff/height/intensity/use_mist | 用 `start`+`depth` |
| float32 回读误报 | `0.1 -> 0.10000000149011612` | 容差比较（见 try_set） |
| EXR multipart 误判 | 标志位是 `0x1000`；用 `0x10` 或单部分解析会误报只有 Image 层 | 用上面的 multipart 解析器 |
| 引擎子类内省崩 | `RenderEngine.__subclasses__()` 含 HydraRenderEngine，无 `bl_idname` | `getattr(e, "bl_idname", e.__name__)` |
| 退出码不可靠 | 输出完整含 DONE 但 exit 1（瞬时） | 以完成标记+实际文件为准 |
| 逐帧覆盖同一文件 | 连渲 3 帧后目录里 0 个帧文件，且 `denoise_True.png` 哈希被改写（只剩最后一帧） | 每帧 `frame_%04d` 唯一名 + 独立目录；渲完断言文件数 == 帧数 |
| `write_still` 不替换 `####` | 落盘文件名字面量 `frame_####.png`；`animation=True` 才自动补帧号 | Python 侧格式化帧号，或整段交给 `animation=True` |
| 中途异常留下改过的设置 | 未包 `try/finally` 时 `use_denoising`/`filepath` 泄漏到下一片段，污染后续对照 | 全部临时改动进 `try/finally`，恢复后回读 |
| 灯光组/通道开关是持久改动 | 只恢复引擎和合成会留下 Key/Rim 组和已开通道 | 先存组名单与开关值，`finally` 里 `lightgroups.remove` + 逐项还原 |
| `CompositorNodeComposite` 没了 | `RuntimeError: Error: Node type CompositorNodeComposite undefined`（5.2.5） | `tree.interface.new_socket(name="Image", in_out="OUTPUT", socket_type="NodeSocketColor")` + `NodeGroupOutput` |
| 效果参数从属性搬到插槽 | `CompositorNodeGlare` 的 `glare_type`/`quality`/`threshold`/`size` 全部 `hasattr=False` | 改设 `gl.inputs["Strength"/"Threshold"/"Size"].default_value` |
| 目录式 filepath 的旁产物 | 场景输出设为目录后额外落一张 `Untitled.png` | 渲染后清点目录，把旁产物与交付物分开，别混进 manifest |

## 运行方式

```powershell
& "C:\path\to\blender.exe" -b --factory-startup -P script.py
```

`--factory-startup` 排除用户配置干扰；正式任务改用副本场景/独立进程，避免污染原文件。脚本末尾打印完成标记，渲染后清点目录、解析输出、恢复原值，再按 SKILL.md 的报告模板交付。
