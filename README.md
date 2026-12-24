# Blender Render Preflight

一个面向 Blender Agent 和创作者的通用渲染前置审查技能。

它帮助你在静帧或动画正式渲染前完成以下工作

- 场景事实摸底和 Blender 版本适配
- 色彩管理检查
- 采样、降噪和光路试渲
- 局部高分辨率检查
- 按后期用途选择渲染通道和 EXR
- 可回退的 Compositor 合成
- 连续帧时间与容量预算
- 输出文件、通道和视觉结果验证

技能会根据当前引擎、版本和用户目标选择必要模块。它不会把 AgX、Cycles、MultiLayer EXR、Cryptomatte 或某个固定参数当成所有场景的默认答案。

## 仓库内容

| 文件 | 作用 |
| --- | --- |
| `SKILL.md` | Agent Skills 技能本体 |
| `prompt.txt` | 可复制到任意聊天 AI 的提示词 |
| `references/case-studies.md` | 来源案例与本机复核记录：为什么值得做 + 量级参考 |
| `references/snippets.md` | 即用 bpy 代码片段与 Blender 5.2.5 实测陷阱清单 |
| `scripts/validate_package.py` | 不依赖第三方库的基础包校验脚本 |
| `LICENSE` | MIT 许可证 |
| `CONTRIBUTING.md` | 贡献和验证要求 |
| `CHANGELOG.md` | 版本变更记录 |

## 使用方式

### 支持 Agent Skills 的工具

把整个仓库目录放入目标工具的 skills 目录。显式调用 `blender-render-preflight`，或让工具根据描述自动选择技能。

### 任意聊天 AI

复制 `prompt.txt` 的完整内容，并附上 Blender 场景或截图。AI 无法访问 Blender 时，只能生成检查清单和待验证项，不能声称已经渲染完成。

## 关键设计

技能把证据分为已读取、已回读、已渲染、已读取验证、已视觉检查和未执行。属性设置成功、文件扩展名和枚举列表都不能单独证明最终输出正确。

场景 Render Settings 和 Compositor Output File 的输出能力分别验证。EXR 需要读取真实通道清单。动画预算优先使用目标分辨率的连续帧，低分辨率测量必须说明校准依据和不确定性。

每轮试验使用隔离目录。失败、调试和废弃文件不能混入交付 manifest。

参考资料分开标注证据：`references/case-studies.md` 的来源数字是作者实测、未在技能环境复现，只作量级参考；本机复核记录绑定 Blender 5.2.5 LTS。`references/snippets.md` 的片段按已实测 / 旧版写法 / 结构示例分级，执行前仍须按当前版本内省。

## 本地校验

在仓库根目录运行

```powershell
python scripts/validate_package.py
```

如果目标环境提供 Codex 的 skill validator，也可以运行

```powershell
python <skill-creator>/scripts/quick_validate.py .
```

## 许可证

本项目采用 MIT License。详见 `LICENSE`。
