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

orig_vt, orig_look = ds.view_transform, ds.look
candidates = ["Standard", "Khronos PBR Neutral", "AgX", "Filmic", "Filmic Log", "False Color", "Raw"]
ok = [vt for vt in candidates if try_set(ds, "view_transform", vt)]

# 同一场景、同一帧、同一份渲染数据，每种变换各出一张对照图
for vt in ok:
    ds.view_transform = vt
    ds.look = "None"
    sc.render.filepath = OUT + "/cm_" + vt.replace(" ", "_") + ".png"
    bpy.ops.render.render(write_still=True)

ds.view_transform, ds.look = orig_vt, orig_look            # 恢复
```

实测：7 种变换全部试赋值成功并各落盘一张 PNG。Look 要用全名（`AgX - Medium High Contrast`，不是 `Medium High Contrast`）。对照图交给用户挑，或让 Agent 读高光区两个像素的 RGB 验证裁剪差异（案例 1）。

## 2. 质量与效率：参数内省 + 同条件 A/B ✅（属性）/ ◇（计时预算）

```python
sc = bpy.context.scene
try_set(sc.render, "engine", "CYCLES")          # 引擎枚举可能只列 EEVEE，但赋值可成功；回读确认
cy = sc.cycles
for attr in ("samples", "use_adaptive_sampling", "adaptive_threshold",
             "use_denoising", "denoiser", "max_bounces", "device"):
    print("CYC", attr, getattr(cy, attr, None))  # 实测默认: 4096 / True / 0.01 / True / OPENIMAGEDENOISE / 12 / CPU

# 降噪 A/B：同机位同区域同采样，只切降噪开关（实测结构跑通）
import time
for flag in (False, True):
    cy.use_denoising = flag
    sc.render.filepath = OUT + "/denoise_" + str(flag) + ".png"
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    print("DENOISE_AB", flag, round(time.perf_counter() - t0, 3), "s")
```

◇ 动画预算骨架（未本机执行；数字必须来自当前场景连续帧，见案例 2）：

```python
# 先暖机一帧丢弃，再连续渲 N 帧统计稳定均值；首帧含着色器编译/缓存预热，不能外推
times = []
for f in range(start, start + n):
    sc.frame_set(f)
    t0 = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    times.append(time.perf_counter() - t0)
print("FIRST", times[0], "STABLE_MEAN", sum(times[1:]) / max(1, len(times) - 1))
```

计时注意：记录是否含写盘/合成；基线与候选交叉顺序重复；低分辨率测量必须标缩放比例和不确定性。EEVEE/Workbench 只调当前版本真实存在的采样/阴影/反射/体积/简化属性，先内省再赋值。

## 3. 局部试渲：Render Border 与 Crop ✅

```python
r = sc.render
orig = (r.use_border, r.use_crop_to_border,
        r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y)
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

(r.use_border, r.use_crop_to_border,
 r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y) = orig   # 恢复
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
orig_engine = sc.render.engine

# --- 引擎与质量（测试用小值；正式值由模块 2 的 A/B 决定）---
try_set(sc.render, "engine", "CYCLES")
sc.cycles.samples = 16
sc.cycles.use_denoising = False
sc.render.resolution_x, sc.render.resolution_y = 160, 120
sc.render.resolution_percentage = 100

# --- 灯光组：集合用 .add（没有 .new）；组名写在物体上，不是灯数据 ---
vl.lightgroups.add(name="Key")
vl.lightgroups.add(name="Rim")
for obj in sc.objects:
    if obj.type == "LIGHT":
        obj.lightgroup = "Key"     # 按你的灯光分组赋值；实测 obj.lightgroup 可写
# 渲染后 Render Layers 节点会出现 Combined_Key / Combined_Rim 输出

# --- 通道：只开后期真正需要的 ---
for p in ("use_pass_cryptomatte_object", "use_pass_cryptomatte_material",
          "use_pass_mist", "use_pass_normal", "use_pass_z"):
    try_set(vl, p, True)
if sc.world:                        # Mist 范围：5.x 是 start+depth，没有 end
    try_set(sc.world.mist_settings, "start", 0.1)
    try_set(sc.world.mist_settings, "depth", 20.0)

# --- 场景主输出：MultiLayer 可能赋不上（实测无界面下失败），失败就退 PNG ---
isi = sc.render.image_settings
if not try_set(isi, "file_format", "OPEN_EXR_MULTILAYER"):
    try_set(isi, "file_format", "PNG")
sc.render.filepath = OUT + "/"      # 目录式路径；File Output 的输出目录跟随这里

# --- 合成器侧车：5.x 入口 ---
tree = bpy.data.node_groups.new("Preflight", "CompositorNodeTree")
sc.compositing_node_group = tree
sc.render.use_compositing = True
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

# --- 恢复 ---
sc.render.use_compositing = False
sc.compositing_node_group = None
bpy.data.node_groups.remove(tree)
try_set(sc.render, "engine", orig_engine)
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

## 5. 合成：可绕过、可回退 ✅（入口与恢复）/ ◇（效果节点）

```python
sc = bpy.context.scene
orig_group = getattr(sc, "compositing_node_group", None)   # 5.x；⚠️ 4.x 是 sc.node_tree + use_nodes
orig_use_comp = sc.render.use_compositing

tree = bpy.data.node_groups.new("PreflightGrade", "CompositorNodeTree")
sc.compositing_node_group = tree
sc.render.use_compositing = True
rl = tree.nodes.new("CompositorNodeRLayers")
comp = tree.nodes.new("CompositorNodeComposite")
# ◇ 效果节点示例（未本机执行；节点类型/属性以当前版本内省为准）：
# glare = tree.nodes.new("CompositorNodeGlare")
# tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
# tree.links.new(glare.outputs["Image"], comp.inputs["Image"])
tree.links.new(rl.outputs["Image"], comp.inputs["Image"])   # 旁路：先直连，保证可绕过

bpy.ops.render.render(write_still=True)

# 恢复原状（实测成功）
sc.compositing_node_group = orig_group
sc.render.use_compositing = orig_use_comp
bpy.data.node_groups.remove(tree)
```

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

## 运行方式

```powershell
& "C:\path\to\blender.exe" -b --factory-startup -P script.py
```

`--factory-startup` 排除用户配置干扰；正式任务改用副本场景/独立进程，避免污染原文件。脚本末尾打印完成标记，渲染后清点目录、解析输出、恢复原值，再按 SKILL.md 的报告模板交付。
