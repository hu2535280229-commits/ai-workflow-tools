---
name: media-asset-finder
description: 在本地文件夹中建立图片和视频素材索引，并根据用户的自然语言描述找出最相关的素材、文件路径、视频时长和可用时间点。用户要求查找、筛选、定位、预览或整理剪辑素材时使用；适用于 JPG、PNG、HEIC、WEBP、MOV、MP4、M4V、AVI、MKV 等常见媒体文件。
---

# Media Asset Finder

这个 skill 只读取用户指定的本地媒体目录，不移动、改名、覆盖或上传原始素材。

## 安装依赖

如果用户是从 `ai-workflow-tools` 仓库安装，优先运行仓库根目录的 `install.sh --yes`；它会把本 skill 安装到 `$CODEX_HOME/skills`，并在 macOS/Linux 上通过可用的包管理器安装 `ffmpeg` 和 `ffprobe`。如果用户只用 GitHub skill 安装器下载了本目录，需要单独确认：

```bash
command -v ffmpeg && command -v ffprobe
```

缺少 FFmpeg 时，先安装它再进行视频预览；不要把 FFmpeg 二进制复制进 skill 目录，也不要把媒体索引或原始素材提交到 GitHub。

## 工作流程

### 1. 确认素材根目录

- 如果用户没有提供目录，先询问一个绝对路径。
- 保留用户给出的路径原样；不要猜测桌面、下载或素材盘。
- 对包含空格、中文或括号的路径使用引号。

### 2. 建立或更新索引

首次使用，或用户说“重新扫描/有新素材”时运行：

```bash
python3 <skill-dir>/scripts/scan_media.py \
  --root "/absolute/path/to/media" \
  --output "/absolute/path/to/media/.media-asset-index" \
  --make-previews
```

默认会递归扫描图片和视频，跳过索引目录、隐藏目录、`.git`、`node_modules` 和常见缓存目录。索引包含：

- 相对路径、绝对路径、文件名、扩展名、文件大小、修改时间
- 图片宽高；视频宽高、时长、帧率（工具可用时）
- 图片预览或视频代表帧的路径和时间戳

脚本会优先使用 `ffprobe`/`ffmpeg`。macOS 没有安装 FFmpeg 时，图片仍可索引，视频会保留文件元数据并尝试用 Quick Look 生成代表缩略图；此时应明确告诉用户视频的视觉检索能力受限，并建议安装 FFmpeg。

### 3. 按描述检索候选

先使用关键词检索文件名、路径和已有文本元数据：

```bash
python3 <skill-dir>/scripts/search_media.py \
  --index "/absolute/path/to/media/.media-asset-index/index.json" \
  --query "黄昏 海边 有人走路" \
  --limit 20
```

需要快速浏览大量候选时，可生成本地 HTML 画廊：

```bash
python3 <skill-dir>/scripts/make_gallery.py \
  --index "/absolute/path/to/media/.media-asset-index/index.json"
```

画廊只引用本地预览和原始文件路径，不会上传素材。

自然语言中的颜色、主体、动作、地点、镜头类型等视觉概念通常不会出现在文件名中，因此不能只依赖文本匹配。对返回候选的预览逐个进行视觉核对；必要时查看视频代表帧，并用代表帧时间戳作为粗略定位。

### 4. 返回结果

按相关性从高到低返回，优先包含：

1. 绝对文件路径（可直接复制到剪辑软件）
2. 媒体类型、分辨率、时长或图片尺寸
3. 命中的原因，例如“中景、海边、夕阳、人物向右行走”
4. 视频代表帧时间点；时间点只是候选，除非用户要求，否则不要声称它是精确剪辑入点
5. 不确定性和下一步建议，例如“建议查看 00:18–00:24”或“需要安装 FFmpeg 才能进行多帧视频检索”

不要返回不存在的路径，不要编造画面内容；无法视觉确认时标记为“仅根据文件名/元数据匹配”。

## 检索策略

- 将用户描述拆成主体、动作、场景、光线/颜色、构图、时间段和格式偏好。
- 先用 `search_media.py` 缩小候选，再核对预览。
- 用户说“全部/所有”时，返回分组后的完整清单，并说明索引覆盖范围。
- 用户指定横屏、竖屏、4K、慢动作、时长或格式时，使用元数据过滤和排序。
- 用户指定“适合片头/转场/B-roll/结尾”时，将其视为剪辑语境偏好，不要把它当成已证实的视觉事实。
- 结果太多时先给出前 10 个，并询问是否继续展开；结果太少时放宽同义词和元数据条件。

典型请求示例：

> 在 `/Volumes/Footage` 中找出“黄昏海边、有人向右走、横屏、至少 8 秒”的视频，给我 5 个最适合做 B-roll 的候选，并标出建议查看的时间点。

## 维护索引

- 素材文件夹发生变化后重新运行 `scan_media.py`；脚本会覆盖索引 JSON 和预览，不会触碰原始媒体。
- 不要把 `.media-asset-index` 提交到 GitHub，除非用户明确要求共享索引。
- 目录很大时可使用 `--extensions` 限制扩展名，或使用 `--no-previews` 先快速建立元数据索引。

## 依赖与限制

- 仅在用户授权的本地目录中工作。
- `ffprobe`/`ffmpeg` 用于视频时长和多时间点代表帧；macOS 可通过 Homebrew 安装：`brew install ffmpeg`。
- 预览是检索辅助，不会替代剪辑软件中的逐帧确认。
