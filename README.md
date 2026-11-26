# code-video · 让 Codex / Claude Code 用代码做视频的总调度技能

同时支持 **OpenAI Codex**（`~/.agents/skills/code-video`）与 **Claude Code**（`~/.claude/skills/code-video`）的商用级代码出片总调度技能。你说“帮我做一个 xx 宣传片 / 知识科普视频 / 竖屏国学系列 / 片头”，它会：

1. 在四大开源引擎里按场景选一个：**sy-styles-20**（随仓自带 40 种质感风格 + 可随取肖雄 MIT 21–60 号非遗/工艺风格与 60 支行业广告模板，内置 Three.js 与 Blender 招牌镜头桥接）、**lemo-opuscar 2.0**（99 种完整画风 + 98 种奥斯卡风格提示词）、**Remotion**（React 系列化模板）、**HyperFrames**（HTML+GSAP，录屏/Figma/网页转视频）；
2. 先做导演案 `TREATMENT.md`（对标拆解、构图硬规则、11 张已验收动效卡、知识片 `FACTS.md` 事实表），先定成品配乐，用 `beats.py` 做速度八度消歧、线性拍格拟合与三频段鼓点分析，`keydetect.py` 测调；
3. 配音支持火山 `seed-audio` 逐字时间戳对齐、多音字单字切片核验与不重录插入戏剧真静默（`voice_gaps`）；动效音效自动吸附配乐调性、温润木琴/低音柔化混响；
4. 按“四步法”推进：定规格 → 卡点 → 配音效 → 先出 10 秒试片再逐段做；
5. 交付前强制过 **六道机器质检闸（`tools/qa_gate.py`）** + **干净上下文子代理独立评委 7 维打分（`references/review.md`）**。

## 安装（两步）

```bash
# 1. 克隆到技能目录（Windows 下 ~ 是 C:\Users\<你的用户名>）
# OpenAI Codex：
git clone https://github.com/zk719774885/code-video-skill.git ~/.agents/skills/code-video
# Claude Code：
git clone https://github.com/zk719774885/code-video-skill.git ~/.claude/skills/code-video

# 2. 运行一次安装脚本（自动装 numpy/scipy/Pillow、引擎依赖、无头浏览器）
powershell -ExecutionPolicy Bypass -File install.ps1                  # Windows（默认精简安装）
powershell -ExecutionPolicy Bypass -File install.ps1 -Lemo            # 同时安装/更新 lemo-opuscar 2.0
bash install.sh [--lemo] [--remotion] [--hyperframes]                 # macOS / Linux
```

前置：Node 18+、Python 3.10+、ffmpeg（脚本会检查）。
可选：加 `-Lemo -Remotion -HyperFrames`（Windows）或 `--lemo --remotion --hyperframes`（macOS/Linux）按需安装对应引擎；`-VideoHome <目录>` / `--video-home <目录>` 指定视频项目存放目录。

**sy-styles-20 引擎已经随本仓库自带**（`engines/sy-styles-20`），不用另外下载。

## 仓库里有什么

| 路径 | 内容 |
|---|---|
| `SKILL.md` | 技能本体：选引擎、四步法、配乐与音效规则、构建命令与交付质量闸 |
| `engines/sy-styles-20/` | 渲染引擎与 40 种风格（作者肖雄 XIAOXIONG，MIT，已修 Windows 盘符 bug） |
| `templates/` | 项目起步模板：`three-title`（3D 中文片名）、`three-multishot`（多镜头叠化）、`blender-smash`（刚体物理子弹时间） |
| `beats.py` | 卡点分析：BPM 八度消歧、线性拍格 `grid`、每拍/小节首拍帧号、重音与 `kicks/snares/hihat` 三频段鼓点 |
| `tools/build.js` | 一条命令出整片（预估耗时、`--jobs` 多进程分段渲染 + 配乐混音 + 合成） |
| `tools/mixbgm.py` | 成品配乐 + 旁白自动闪避 + `voice_gaps` 真静默插入 + 调内温润动效音效混音 |
| `tools/narr.py` / `align.py` | 火山 `seed-audio` 旁白生成与逐字时间戳精确对齐 |
| `tools/cutgen.py` | 纯 numpy/scipy 四边 LAB 泛洪白底贴纸抠图（完整保留白色贴纸描边，不吃白衣眼白） |
| `tools/frame_metrics.py` | 构图主角占比、空场检测、字幕真实笔画字高测量（支持 mp4 与静帧图片/通配符） |
| `tools/qa_gate.py` | 交付前六道自动质检闸（规格码率、LUFS 与第 0 秒静音、黑帧、`>3s` 静止段、空场与字高、卡点与配音余量） |
| `tools/addcover.py` / `rewarp.py` | 不重渲正片溶接封面（支持第 0 秒垫入配乐）、不重渲换配乐分段时间重映射 |
| `tools/assets.py` / `contact.py` | 公有领域史料搜索下载与统一调色（`duo/ink/warm`）、带时间码抽帧联系表 |
| `tools/bgmcard.py` / `keydetect.py` | 候选配乐批量分析试听页、配乐调性检测 |
| `tools/to_gltf.py` / `newproj.js` | Blender 无头转 FBX/OBJ 为 glb、中文路径安全的模板建项目工具 |
| `tools/mixplan.py` | 纯代码合成配乐（兜底） |
| `references/` | 导演方法（`directing.md`）、构图硬规则（`composition.md`）、独立评委与四段风格规格（`review.md`）、11 张动效卡（`motion-cards/`）、风格目录（`sy-styles.md`、`lemo-styles.md`）、配音（`voice.md`）、配乐（`bgm-workflow.md`）、Three.js / Blender / 素材 / 爆款拆解 / 判例式经验库（`lessons.md`） |

## 用法

在 Codex 或 Claude Code 里直接说（也可显式点名 `$code-video`），例如：

> 帮我做一部 60 秒的产品宣传片，主题是 xxx，1920×1080，不配音、中文字幕，风格要赛博 HUD。先帮我找几首高级感的免费配乐让我挑，再做开头 10 秒给我看。

## 更新

```bash
git -C ~/.agents/skills/code-video pull   # Codex
git -C ~/.claude/skills/code-video pull   # Claude Code
```

## 授权与致谢

- 本仓库：MIT。
- `engines/sy-styles-20` 及 `references/sy-styles.md` 索引的扩展风格库：MIT，Copyright (c) 2026 肖雄 XIAOXIONG（`xiaoxiong20xx-code/sy-styles-20`、`sy-style-100`、`sy-style-new20`、`sy-style-more20`），原 LICENSE 保留在该目录。
- 独立评委量表与可检验风格规格参考 `Vincentwei1021/mg-styles-15`（MIT）与 `Vincentwei1021/video-shotcraft`（Apache-2.0），按各自许可证保留署名说明。
- `lemomo-ai/lemo-opuscar`（由安装脚本按需下载，未收录在本仓库）：2.0 版 `core/tools/demo` 代码为 MIT，用其制作的商业影片 100% 归创作者所有且免署名；其 `.md` 文档为 CC BY-NC 4.0 + 商业成片豁免，本仓库仅提供原创中文检索目录，未复制其 `.md` 文本。
- HyperFrames：Apache-2.0；Remotion：个人及 ≤3 人公司免费商用，更大的营利公司需购买 Company License（二者由安装脚本从官方下载，未收录在本仓库）。
- 四步法与「Vibe 知识大赏」范式参考博主 小冯不意why 的教程，整理见 `references/xiaofeng-method.md`。
- 配乐请遵守各曲库授权；本仓库不含任何音乐文件。
