# tools/

本目录用于放置运行与构建时所需的第三方工具，其中最重要的是 **FFmpeg**。

## FFmpeg

白龙娘使用 FFmpeg 解码透明 VP9 WebM 动画、生成磁盘帧缓存。程序按以下顺序查找可执行文件：

1. `tools/ffmpeg.exe`
2. `tools/ffmpeg`
3. `work/video-deps/ffmpeg/ffmpeg-*-essentials_build/bin/ffmpeg.exe`（旧构建布局）
4. 系统 `PATH` 中的 `ffmpeg`

FFmpeg 可执行文件约 87 MB，**不随 Git 仓库提交**（`.gitignore` 已忽略）。获取方式：

- 从 [gyan.dev FFmpeg builds](https://www.gyan.dev/ffmpeg/builds/) 下载 `ffmpeg-release-essentials.zip`，解压后把 `bin\ffmpeg.exe` 复制到 `tools\ffmpeg.exe`；或
- 使用 Release 便携包中的 `tools\ffmpeg.exe`（`v0.5.1-codex-lowmem.2` 随附的是 FFmpeg 7.1 essentials build）。

> FFmpeg 是独立的第三方项目（https://ffmpeg.org/），按 GPL-3.0-or-later 授权；许可证文本与来源说明见 `licenses/`。仅用于本地运行/构建时，不必提交到 Git。
