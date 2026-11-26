---
name: code-video
description: 视频任务总入口（优先于 hyperframes / remotion-* / lemo-opuscar 技能先读）。任何"做视频/动画/片头/宣传片/知识科普视频/渲染 MP4/配 BGM/卡点"的请求，或点名某种画风（水墨、浮世绘、皮影、绢本、拼贴贴纸、卫星简报、产品拆解……）时，先读本技能：按场景在 sy-styles-20（随技能自带 + 肖雄 MIT 60 种风格扩展）、lemo-opuscar 2.0（99 种完整风格 + 98 种提示词）、Remotion、HyperFrames 里选一个；先定配乐再卡点；走四步法（定规格→卡点→配音效→试片逐段推进）；过六道机器质检闸与独立评委打分交付。
---

# 视频总调度（code-video）

本技能目录（下文记作 `<技能目录>`，Codex 为 `~/.agents/skills/code-video`，Claude Code 为 `~/.claude/skills/code-video`）里：
- `engines/sy-styles-20/`：随技能自带的 sy-styles-20 引擎（MIT，作者肖雄 XIAOXIONG，已修 Windows 盘符 bug；上游扩展的 21–60 号非遗/国风/工艺风格与 60 支行业广告模板见 `references/sy-styles.md`）。首次使用前运行一次 `install.ps1` / `install.sh` 装依赖。
- `beats.py`：卡点分析（八度速度消歧、线性拍格拟合 `grid`、三频段鼓点 `drums`、`--fps` 帧号）；`tools/`：整片构建（`build.js`，支持 `--jobs` 并行）、配乐与旁白混音（`mixbgm.py`，支持 `voice_gaps` 插真静默）、配音生成与逐字对齐（`narr.py`、`align.py`）、换配乐不重渲（`rewarp.py`）、加封面不重渲（`addcover.py`，支持 `--music-under-cover` 第 0 秒起音）、白底贴纸保白边抠图（`cutgen.py`）、构图与字幕笔画字高测量（`frame_metrics.py`，支持视频与静帧图片）、成片六道自动质检闸（`qa_gate.py`）、素材搜索与调色（`assets.py`）、视频联系表（`contact.py`）、选曲（`bgmcard.py`）、测调（`keydetect.py`）、模型转 glTF（`to_gltf.py`）。
- `templates/`：项目模板（`three-title`：3D 中文片名；`three-multishot`：多镜头叠化 + 逐字字幕 + 年份滚轮 + 颗粒暗角），用 `tools/newproj.js` 新建；`blender-smash/scene.py`：Blender 刚体砸字 + 子弹时间招牌镜头。
- `references/`：`voice.md`（**配音：火山 seed-audio 旁白、逐字时间戳对齐、多音字单字切片核验、真静默插入**）、`directing.md`（**导演方法：对标、创意方案、历史人物三列法、讲概念机器、代入手段、交付自查，开工前必读**）、`composition.md`（**构图与光硬规则：主角 ≥1/4 帧高、空场判据、字幕最低字高**）、`review.md`（**独立评委打分 + 四段可检验风格规格，交付前必走**）、`motion-cards/`（11 张验收过的动效卡，用卡必读参考源码）、`sy-styles.md`（肖雄 MIT 01–60 号风格与 60 支行业广告模板目录）、`lemo-styles.md`（lemo-opuscar 2.0：99 种完整风格 + 98 种风格提示词中文目录）、`bgm-workflow.md`（成品配乐 + 卡点 + 动效音效全流程）、`three.md`（Three.js 3D 用法、光强参考值、多镜头叠化、档案卡片）、`blender.md`（Blender 无头渲染招牌镜头、模型转 glTF）、`assets.md`（图像/视频素材：Commons、Pexels、Pixabay 搜索下载与授权）、`viral-study.md`（抖音爆款 Claude 视频逐帧拆解：真实感三路线、转场清单、提示词模板）、`lessons.md`（判例式实战经验与渲染排障）、`xiaofeng-method.md`（小冯不意why「Vibe 知识大赏」教程整理）。**开工前先读 directing.md；做完整片前先读 bgm-workflow.md 和 lessons.md。**
- 视频项目放在用户自己的工作目录（例如 `D:\AI\claude视频制作\<项目名>`），不要放进技能目录。

## 第 0 步：选引擎

| 引擎 | 位置 | 配套技能 | 选它的场景 |
|---|---|---|---|
| **sy-styles-20**（及肖雄 MIT 扩展库） | `<技能目录>/engines/sy-styles-20`（或环境变量 `SY_STYLES`） | 本技能（`references/sy-styles.md`） | 要**极强质感**的片头/宣传片/风格短片；40 条自带风格 + 上游 21–60 号非遗/国风/工艺风格与 60 支行业广告模板可随取；纯代码画面；`tools/` 一条命令出整片；要 **3D 中文片名 / SVG Logo 挤出 / GLTF 模型 / 大量 3D 粒子** 时用内置 Three.js 桥接（`references/three.md`）；上千刚体碰撞、路径追踪的「像实拍」招牌镜头用 Blender 渲出序列帧当素材（`references/blender.md`） |
| **lemo-opuscar 2.0**（代码 MIT，成片商用免署名） | `D:\AI\claude视频制作\lemo-opuscar`（环境变量 `LEMO`；`install.ps1 -Lemo` 安装/升级） | 本技能（`references/lemo-styles.md`） | 用户**点名某种画风**（水墨、浮世绘、皮影、木刻、默片、像素 RPG、卫星简报、点云测绘、产品拆解、积木玩具、拼贴贴纸、绢本画卷……）或题材正好对上其中一种；**99 种完整风格**（风格卡 + 示例源码）+ 98 种 OPUSCAR 风格提示词 |
| **Remotion** 4.x（React） | 用户工作目录下 `remotion-studio`（`install --remotion` 生成） | `remotion-best-practices` → `remotion-*` | **系列化/模板化**、数据驱动批量出片、Studio 可视化拖时间轴 |
| **HyperFrames**（HTML + GSAP） | 用户工作目录下 `hyperframes-studio`（`install --hyperframes` 生成） | `hyperframes` → `-core/-animation/...`、`media-use`、`figma` | **有素材**（录屏、实拍、Logo）、要 **AI 配音 / 自动字幕**、网站/Figma 转视频、约 400 个现成组件 |

判断规则：
- 用户点名哪个就用哪个；点名某种画风先查 `references/lemo-styles.md`，有就用 lemo-opuscar；没点名：素材/配音/URL/Figma → HyperFrames；系列化模板 → Remotion；要特定画风质感 → 从 lemo-opuscar 和 sy-styles-20 里各挑一两种给用户选；否则 → sy-styles-20。拿不准就一句话说明理由后直接开工。
- 可以混搭：sy-styles-20 渲质感片段，作为素材放进 HyperFrames/Remotion。
- **授权**：Remotion 个人和 ≤3 人公司免费商用，更大的营利公司要买 Company License，给公司做时开工前提一句。`sy-styles-20` 与肖雄系扩展仓库（MIT）、HyperFrames（Apache-2.0）无此限制。`lemo-opuscar` 2.0 的 `core/`、`tools/`、`demo/` 源码为 MIT，用它制作的商业成片 100% 归创作者且无需署名；但 `*.md` 文档为 CC BY-NC 4.0 + 商业成片豁免，**禁止把 `.md` 原文直接搬进公开仓库分发**，且严禁复用其中的 `Clawd` 形象与第三方品牌界面。
- HyperFrames 的找 BGM、云渲染需要 HeyGen 账号或 key，**不要主动登录或填 key**；本地 TTS、音效无需账号。

常用命令：
```
# Remotion（在 remotion-studio 里）
npx remotion studio | npx remotion still MyComp out/x.png --frame=45 | npx remotion render MyComp out/x.mp4 [--frames=0-299]
# HyperFrames（在 hyperframes-studio 里）
npm run dev / npm run check / npm run render ; npx hyperframes beats 音乐.mp3 ; npx hyperframes tts / transcribe
```
新项目：`npx create-video@latest --yes --blank 名字`；`npx hyperframes init 名字 --example blank --non-interactive [--resolution portrait]`。

---

## 四步法（不管选哪个引擎都适用；来自小冯不意why 教程，详见 references/xiaofeng-method.md）
**接到做视频的任务，默认按四步走，不要一口气生成整片。**

1. **定规格 + 定配乐**：类型、主题、引擎、1920×1080 / 30fps / 16:9（竖屏 1080×1920）、配不配音（按用户对这个项目的偏好：国学系列默认女声旁白，其他默认不配、中文字幕讲清楚；配音读 `references/voice.md`，`tools/narr.py` 生成、`tools/align.py` 对齐到逐字时间）、时长、口径约束，写进项目 SPEC.md。**配乐最影响质感**：
   - 用户给了曲子就用；没给就按 `references/bgm-workflow.md` 去 Mixkit 等免费曲库挑 8–12 首候选，`tools/bgmcard.py` 生成试听页让用户挑（下载前告诉用户文件名、来源、大小并征得同意）。
   - 纯代码合成的配乐只作兜底（`tools/mixplan.py`），合成的高音“叮”容易刺耳。
   - **写创意方案 `TREATMENT.md`**（`references/directing.md` §4，构图按 `references/composition.md`；知识/历史片先列可核验事实底表 `FACTS.md`；要用现成手法先查 `references/motion-cards/`）：先找 1–2 部对标作品，三种候选结构选一，分镜表（含每镜主角、代入手段与独有点子）、卡点图、声音设计表；真人古画只做史料展陈不切嘴动画，需要角色演戏用白边贴纸换姿势 + `tools/cutgen.py` 抠图（`motion-cards/sticker-actor.md`）。
2. **卡点**：`python -P <技能目录>/beats.py 配乐.mp3 beats.json --fps 30` 得到经底鼓消歧的 BPM、线性拍格 `grid`（`steady` 判稳拍/散拍）、`downbeat_frames`、重音与三频段鼓点 `drums`（`kicks`/`snares`/`hihat_density`）；`python <技能目录>/tools/keydetect.py 配乐.mp3` 测调。规则：**配乐默认从第 0.00s 起音、整首连续不断**（可哥偏好；曲子不够长按整小节循环扩展），只选起点偏移让最重要的重拍落在片名上，结尾高潮铺满再做 4 秒左右长淡出；片名/重击对齐 `accents`/`onsets`/`drums.kicks`（真实起音，不是拍格理论值，否则会「双响」）；其余关键时刻用**分段时间映射**让画面去贴音乐（见 bgm-workflow.md 第 4 节），各段速度 0.85–1.25 倍，宁慢勿赶。
3. **配音效与混音**：**每个关键动作都要有声音**（元素出现、扫描、锁定、数据流、关卡、印章……），不要因为嫌吵就删掉。用了成品配乐时：有音高的音效一律吸附到配乐的调、温润木琴/拨弦音色、降一个八度；全部低通去刺 + 短混响；关键时刻加低频重音，Drop 前加上升音；音效总线比音乐低 5–9 dB；旁白压低默认 `voice_over_db: 5.5`、`duck_db: 5.5`，需要戏剧真静默用 `"voice_gaps": [[原时间, 秒数]]` 精确插空不重录。`tools/mixbgm.py` 已实现这些规则。
4. **试片，逐段推进**：先做开头 10 秒（still 抽帧 + 小样 mp4）给用户看，确认后再一段一段往下做；哪段不好只重做那段。用户明确说“一次做完”时可以整片做，但仍要先抽帧自查。
   - 交付前按 `references/directing.md` §11 自查：字幕阅读时长（中文 字数÷4.5+1.5 秒）、至少两处静默、至少四种运镜、从模板改的片子和模板比六项至少四项不同；附 `CREDITS`。

「Vibe 知识大赏」视觉范式（知识科普类可参考）：深蓝/近黑 + 金色；衬线大标题拉宽字距；点阵/细线图示；数字放大讲知识点；四角英文 HUD 小字；底部一行字幕关键词标黄；每幕一句诗意开场。

---

## 引擎一：sy-styles-20（随技能自带）
- 第一期 20 种风格在 `styles/`，第二期（新题材，带 4.5s 钩子和片名）在 `vol2/styles/`。仓库内 `AGENTS.md` 是完整规范（质量标准、场景契约、性能坑），**新做场景前先读它。**
- 上游肖雄 MIT 扩展风格（`sy-style-new20` 21–40 号油画/刺绣/年画/皮影、`sy-style-more20` 41–60 号青花瓷/金缮/榫卯/表芯、`sy-style-100` 60 支 15 秒行业广告片）与渲染耗时速查见 `references/sy-styles.md`，场景契约与自带引擎完全兼容。
- 原理：每个风格是一个 HTML 页，调用 `Reel.scene({duration, fps, setup, render(t), cues, frameKey})`，`render(t)` 只依赖 t；`render.js` 用无头 Chromium 逐帧截图，`--mb N` 子帧叠加出运动模糊；cues → `audio/synth.py` 合成音效。
- 单风格命令（在 `engines/sy-styles-20` 里）：`node make.js list | still 09 6.5 --hwgpu | style 09 --hwgpu | reel 03,09,11 mini | cues`。WebGL/3D 风格加 `--hwgpu`，纯 2D 走 `--nogpu`。
- **Three.js（3D 实体）**：`lib/three.min.js` + `lib/three-reel.js`（`Reel.three`），模板 `templates/three-title`。抽象质感、光影材质继续用手写着色器；具体物体、文字、模型、相机路径用 Three.js。**写之前先读 `references/three.md`**（确定性规则、全局 THREE 冲突、地板发灰等坑）。
- 新做场景：复制最接近的风格（2D：03-flat / 06-morph / 08-hud / 17-editorial；WebGL：09-collage / 18-ink；3D：11-bauhaus；等轴城市：02-isometric），引用 `<技能目录>/engines/sy-styles-20/lib/core.js`（相对路径即可）。

## 引擎四：lemo-opuscar 2.0（99 种完整风格 + 98 种提示词）
- 是什么：[lemo-opuscar](https://github.com/lemomo-ai/lemo-opuscar)（Lemomo；`core/tools/demo` 源码 MIT，商业成片免署名）。2.0 版含 **99 种完整风格**，每种有 `$LEMO/styles/<目录名>/STYLE.md` 风格卡（材质、配色、字体、运动、镜头语法、声音调色板、独有招式、坑、变化空间）和示例源码 `demo/`；另有 98 种 OPUSCAR 风格提示词（`$LEMO/styleboard/opuscar98_styles.json`，按编号取 `prompt_zh`、`blend_zh`、`shots`、`direction_zh`，没有源码）。完整中文分类目录与 2.0 新风格速查见 `references/lemo-styles.md`。
- 怎么做：读 `$LEMO/AGENTS.md`（流程）、`references/directing.md`（导演方法）、`$LEMO/TECHNIQUE.md`、`$LEMO/core/README.md`。**STYLE.md 是不变量全部遵守，故事、结构、镜头全部按用户题材重新设计**；先写 `TREATMENT.md`，再看示例源码，只学技术不学故事，禁止直接复制 `.md` 原文或 `Clawd` 形象。项目放 `D:\AI\claude视频制作\<项目名>`，不要在 `$LEMO/styles/` 里做。可哥的默认值优先于它的默认值（国学系列女声旁白、其他默认不配音中文字幕、成品配乐从第 0 秒连续不断、30fps）。
- 页面契约（和 sy-styles-20 不同）：`window.DUR`、`window.render(t)`、`window.READY = true`；可选 `window.EV`（音效事件，转发给 `mixbgm` 时保留 `note` 等扩展字段）、`window.TEXTS(t)`（屏幕文字和位置，给阅读时长检查用）；建议自带 `?cover=1`（关模糊与漂移出封面静帧）和 `?from=秒`（局部补渲单章）。库文件用绝对路径 `/core/lib.js`、`/node_modules/three/build/three.module.js`。注意 CSS `filter` 会把父级 `preserve-3d` 拍扁（详见 `references/lessons.md`）。
- 命令（Git Bash，在 `$LEMO` 里执行，项目用绝对路径）：
  `node core/render/still.mjs <项目> 1.5 12 --range 0:50:2` 抽帧 → `node core/render/video.mjs <项目> --fps 30 --workers 6` 出画面（每个 worker 约占 1.5GB 内存：16GB 机器用 `--workers 4`，32GB+ 用 `6–8`）→ `node core/render/events.mjs <项目>` 导出事件 → `node core/render/readcheck.mjs <项目>` **字幕阅读时长检查** → 混音（推荐用我们的 `mixbgm.py`，cues 用 EV 转换并保留扩展音高字段；或它的 `core/audio/sfx.py`、`sampler.py` 真乐器采样）→ `sh core/render/mux.sh out/video.mp4 mix.wav 成片.mp4 30 2`（两遍响度标准化到 -14 LUFS + 胶片颗粒）。Python 用 `.venv/bin/python`（Windows 上是垫片，指向 `.venv/Scripts/python.exe`）。
- Windows 实测（2026-10-28，RTX 4070）：抽帧、并行出片、事件导出、阅读时长检查、mux 全部可用；3D 积木示例的景深和材质和官方参考帧一致。注意：
  - 示例里的字体和 HDRI 不在 git 里：HDRI 用 `sh tools/fetch.sh hdri`；字体按 TECHNIQUE.md §11 从 Google Fonts 下载到项目的 `fonts/`。示例源码本来就只供阅读，不是拿来直接渲的。
  - 中文 Windows 控制台是 GBK，Python 打印 ✓ 等符号会报错：垫片已设 `PYTHONUTF8=1`；自己直接调 Python 时加 `-X utf8`。
  - 配音（edge-tts 中文 + Kokoro 英文 + 自动转写校对）、真乐器采样库按需装：`.venv/bin/python -m pip install -r requirements-voice.txt`，`sh tools/fetch.sh instruments vsco2ce`（约 400MB，先问可哥）。
- 做系列、做竖屏、加封面：见 `references/lemo-styles.md`「做系列 / 做竖屏」。
- 交付按它的要求附 `CREDITS`（第三方素材、字体、乐器采样的来源和授权）；片子里不要出现 LemoLab 署名。

## 整片构建（tools/）
新项目可直接 `node <技能目录>/tools/newproj.js <项目目录> --tpl three-title` 从模板生成（自动填引擎路径、music.json、render.args）。
项目目录放：
- `index.html`：sy-styles-20 场景契约，`duration` = 整片时长，cues 写全片音效；
- `music.json`：`{"name": "成片名", "total": 60}`（纯合成配乐时再加 `"note"` 与 `"sections":[{"kind":"04","start":0,"dur":60}]`）；
- `bgm.json`（用成品配乐时）：`{"music": "配乐.mp3", "edit": [[起点, null]], "total": 60, "key": "C minor", "sfx_db": -6, "fade_in": 0.5, "fade_out": 4}`；
- 可选 `render.args`：WebGL 场景写 `--hwgpu`（默认 `--nogpu`）。

命令（在项目目录）：`node <技能目录>/tools/build.js still 3 8.5` 抽帧 → `... clip 0 10` 小样 → `... full --mb 3 --jobs 10` 整片（`out/<name>.mp4`；`--jobs` 分段并行，约取 CPU 线程数的 40%；长片会先试渲估算总时长）。
加封面（抖音取第一帧，且配乐从第 0 秒起音）：做一个 1.4–2.5 秒封面场景（或 `?cover=1` 静帧），`python -X utf8 <技能目录>/tools/addcover.py --cover frames/cover --frames frames/full --bgm bgm.json --cues out/cues.json --out out/成片_含封面.mp4`（已有 `mix.wav` 时加 `--music out/mix.wav --cover-bgm 配乐.mp3` 或 `--music-under-cover`，避免封面段静音）。
已经渲完才换配乐：`python <技能目录>/tools/rewarp.py anchors.json frames/full frames/warp --cues out/cues.json out/cues2.json`，不用重渲。
只改声音不用重渲画面：重跑 `python <技能目录>/tools/mixbgm.py bgm.json out/cues.json out/music.wav`，再 `ffmpeg -i 片.mp4 -i out/music.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 256k 新片.mp4`。

## 自查（交付前必须）
- **质量闸（每支片都要过）**：① `python -X utf8 <技能目录>/tools/qa_gate.py x.mp4 [--sub 字幕带 --beats beats.json --voice voice.json]` 六道机器质检闸全过（规格码率、响度与 `0.00s` 起音无静音、无意外黑帧、无 `>3s` 入场即停死画面、无空场且字幕笔画字高达标、硬切卡点与配音落位余量；试风格帧阶段可直接跑 `frame_metrics.py 风格帧/*.jpg`）；② 按 `references/review.md` 开干净上下文的子代理（Codex 用 `spawn_agent`，Claude Code 用 `Task`）当独立评委，按 7 维 + 代入感 + `FACTS.md` 事实核对打分，改一轮再评，**首检不交给可哥**；③ `references/lessons.md` 判例式准则逐条打 ✓/✗，写进项目 `REVIEW.md`。
- 抽帧看开头 / 钩子 / 高潮 / 结尾（Read 看图）；整片拼带时间码的联系表：`python -X utf8 <技能目录>/tools/contact.py x.mp4 --every 6 --cols 5`，查重叠、出界、遮挡。（自己写 ffmpeg drawtext 时必须指定 fontfile，否则 Windows 上会段错误。）
- 响度：`ffmpeg -i x.mp4 -af ebur128=peak=true -f null -`，目标 -14 ~ -16 LUFS，真峰值 ≤ -1 dBTP。
- 对齐：关键时刻抽帧确认落在音乐重音上；`mixbgm.py` 输出里有「双响风险」提示就按提示挪 cue。
- 更多经验见 `references/lessons.md`。
