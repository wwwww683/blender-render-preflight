# Blender Render Preflight

[简体中文](README.md) | English

An Agent Skill for AI-assisted Blender rendering. Before committing to a long render, ask your agent to inspect the scene, plan test renders, verify outputs, and estimate time and storage.

This repository provides a skill, a copyable prompt, and bpy reference snippets. Your AI tool needs access to Blender to inspect scenes or run renders. With screenshots alone, it can suggest checks and identify unknowns.

## What it covers

Choose the modules your scene needs:

- Color management: compare available view transforms and check highlights, shadows, and output encoding.
- Quality and efficiency: compare sampling, denoising, and light paths under consistent test conditions.
- Detail checks: inspect selected regions at the final pixel scale before rendering the whole frame.
- Passes and EXR: choose passes for your post-production needs and verify the actual output channels.
- Compositing: build or review a reversible node setup with a bypass to the original render.

For animation, the workflow also calls for consecutive test frames, separate warm-up and stable timings, unique output filenames, and measured storage estimates.

## Get started

### With a tool that supports Agent Skills

1. Download or clone the entire repository into your tool's skills directory, using `blender-render-preflight` as the folder name. The directory location depends on your tool.
2. Load or explicitly invoke `blender-render-preflight`.
3. Provide access to the Blender scene and state your goal and allowed changes.

The skill and reference material are currently written in Chinese. You can request the report in English.

### With a chat AI

Copy the full contents of [prompt.txt](prompt.txt) into your chat, then provide your scene information or screenshots. A chat tool without Blender access can return a checklist and questions; actual renders require a connected Blender workflow.

### Start with a read-only review

After loading the skill or prompt, try:

```text
Use blender-render-preflight to review my current Blender scene.
Read the settings first. Do not change the scene or start a render yet.
List the Blender version, engine, resolution, frame range, output path, and main risks.
Propose the smallest useful test-render plan for my goal and list any settings
that need my confirmation. Mark anything you cannot inspect or verify as unknown.
Write the report in English.
```

Once you have agreed on a plan, authorize the test renders you want the agent to run.

## What the report should establish

The workflow distinguishes reading a setting, reading it back after a change, producing a render, parsing the output file, and inspecting the image. Each conclusion should say which checks actually happened.

For example, an `.exr` extension alone does not establish that the required channels exist. The workflow asks the agent to read the real channel list. Animation estimates should state resolution, sample conditions, warm-up behavior, and the uncertainty in extrapolating to the full sequence.

The skill asks agents to preserve the original scene, isolate test outputs, restore temporary settings, and keep failed or discarded files out of the delivery manifest.

## Scope and compatibility

These files guide an agent's work. Execution depends on the agent's tools, Blender access, engine, and version. The workflow requires inspecting available properties and node APIs before changing them. It does not prescribe a single view transform, renderer, pass list, or sampling preset for every scene.

The repository records local snippet checks on Blender 5.2.5 LTS, Windows, headless CPU rendering, with a 160 × 120 test scene. See [case studies](references/case-studies.md) and [snippets](references/snippets.md) for the recorded conditions and limitations. These records are separate from the external case-study performance figures, which were not reproduced in that environment. Other setups need their own checks.

Render time, storage, and quality trade-offs must be measured on your scene. The example timings are background references and do not establish a speedup for your project.

## Repository contents

| File | Purpose |
| --- | --- |
| [SKILL.md](SKILL.md) | Agent Skill instructions and report structure |
| [prompt.txt](prompt.txt) | Prompt for use in a chat AI |
| [references/case-studies.md](references/case-studies.md) | Source examples and documented local checks, with evidence boundaries |
| [references/snippets.md](references/snippets.md) | bpy snippets and version-specific notes |
| [scripts/validate_package.py](scripts/validate_package.py) | Basic package checks using the Python standard library |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution and verification requirements |
| [CHANGELOG.md](CHANGELOG.md) | Change history |

## Validate the package

Run from the repository root:

```sh
python scripts/validate_package.py
```

This checks required files, skill frontmatter, and unfinished placeholders in `SKILL.md`. It does not run Blender or validate rendered output.

## Feedback and support

If this workflow helps your Blender work, a Star makes it easy to find again. For compatibility problems or missing checks, [open an issue](https://github.com/wwwww683/blender-render-preflight/issues) with your Blender version, engine, reproduction steps, and actual error messages. Describe which checks ran and which remain unverified.

## License

[MIT](LICENSE).
