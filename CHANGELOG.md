# Changelog

## Unreleased

- 修复动画预算示例逐帧覆盖同一文件的缺陷：改为帧号唯一文件名 + 独立目录，渲染后断言帧数，并用 `try/finally` 恢复输出路径、格式、降噪开关、分辨率百分比和当前帧
- 修复降噪 A/B 未恢复 `use_denoising` 与输出路径，导致设置泄漏到后续片段并覆盖对照图
- 修复合成示例在 5.x 崩溃：`CompositorNodeComposite` 已移除，改用节点组接口声明 + `NodeGroupOutput`；效果参数改在输入插槽设置
- 色彩对照、局部试渲、多通道 EXR、合成片段统一改为 `try/finally` 恢复；多通道片段补齐灯光组、通道开关、Mist、采样、分辨率和输出格式的回滚
- 动画预算与合成效果节点从结构示例升级为本机已执行；snippets.md 全部 9 段代码在 5.2.5 无界面跑通并核对恢复
- 陷阱清单新增：逐帧覆盖、`write_still` 不替换 `####`、异常未恢复、灯光组/通道持久改动、`CompositorNodeComposite` 缺失、效果参数搬到插槽、目录式输出的 `Untitled.png` 旁产物
- SKILL.md 增加唯一文件名、`try/finally` 回滚、帧数核对与输出节点版本内省规则
- 新增 references/case-studies.md：五模块来源案例（量级参考）+ Blender 5.2.5 本机复核记录
- 新增 references/snippets.md：五模块即用 bpy 片段、multipart EXR 解析器、实测陷阱清单
- 修复 SKILL.md 与 prompt.txt 中指向不存在「附件」的悬空引用
- README 仓库内容表补充 references/，并说明证据分级
- 增加证据等级和输出卫生规则
- 增加 Blender 版本相关的合成 API 和上下文枚举处理
- 区分场景输出格式与 Compositor Output File 格式
- 要求从最终 EXR 验证真实通道
- 增加缓存、暖机、局部裁剪和低分辨率动画预算边界

## 0.1.0

- 发布通用 Blender 渲染前置审查技能
- 覆盖色彩管理、质量效率、局部试渲、通道和合成五个模块
