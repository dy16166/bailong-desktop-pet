<div align="center">

<img src="docs/banner.png" alt="白龙娘 · Codex 桌宠 预览" width="720">

# 白龙娘 · Codex 独立桌宠

**一只住在 Windows 桌面上的白龙娘 —— 透明动画、可拖拽、可对话，也能替你跑 Codex 任务。**

[![Platform](https://img.shields.io/badge/platform-Windows%2010%20%2F%2011%20x64-6f5bd6)](#快速开始)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776ab)](requirements.txt)
[![License](https://img.shields.io/badge/code%20license-MIT-2ea44f)](LICENSE)
[![Release](https://img.shields.io/badge/release-v0.5.1--codex--lowmem.2-8a63c9)](../../releases)

</div>

## 项目简介

白龙娘是一个基于 **PySide6 / Qt** 的 Windows 桌面宠物。她可以是安静待在桌角的 32 段透明动画，也可以接入你本机的 **Codex**：双击查额度、打开对话模式聊天，或者让“工作”模式在你指定的文件夹里执行任务，并把进度以气泡提醒显示出来。

项目最初源于一次「把桌宠做成独立 Windows 程序」的改造：不依赖 DSH，不需要 Python 环境即可运行便携版，使用独立的设置、数据目录、单实例通信与可选的 Codex 自启动项，可以与原版桌宠并存。

> 本项目是非官方的爱好者项目，与 OpenAI 无关联；Codex / ChatGPT 是其各自权利人的商标。

![预览](docs/avatar.png)

## 亮点

- **32 段透明动画，共 3,761 帧**：6 段待机、15 段互动、5 段工作、3 段移动（走 / 跑 / 飞）、拖拽、落地和额度查询动画。
- **低内存播放**：动画按帧索引读取，磁盘缓存使用分块 gzip；内存中最多保留最近两段各 4 帧，外加 1 张固定的待机图。缓存缺失或损坏时自动回退到 FFmpeg 流式播放。
- **丝滑的桌面互动**：单击互动、双击查额度、按住拖拽并在松手后播放落地动画；支持吸边、多显示器边界、全屏自动隐藏和大小调节。
- **会自己玩**：闲置约 15 秒后交替触发特别待机与移动；靠近屏幕左侧优先向右走、靠近右侧优先向左走，走路有 1.5 秒、跑 / 飞有 3 秒的起势，不会“瞬移”。
- **Codex 对话与工作模式**：通过本机 `codex app-server` 通信；“聊天”使用只读会话，“工作”可在指定任务目录中执行任务，按界面提示确认需要审批的操作。
- **只读任务同步**：可同步本机 Codex 桌面任务的公开进度、结果和状态到气泡与历史记录，可随时关闭；不会替你发送消息。
- **贴心细节**：系统托盘图标、可选随 Codex / ChatGPT 自动启动、独立本地数据目录、闲置约一分钟后自动释放后台 Codex 进程，并从已保存的本机会话续聊。

## 预览

![动作预览](docs/banner.png)

仓库内附有一段 33 秒的动作预览视频：[docs/demo.mp4](docs/demo.mp4)（飞行动作见下方截图）。

## 快速开始

### 下载便携版（推荐）

1. 前往 [Releases](../../releases) 下载最新的 `BailongPet-Codex-v0.5.1-codex-lowmem.2-Windows-x64.zip`（约 205 MB）。
2. **完整解压** 到一个可写的本地文件夹（`.zip` 不能直接运行）。
3. 双击 `BailongPetCodexLowMemory.exe` 或 `启动白龙桌宠.cmd` 即可启动，无需安装 Python 或 DSH。

首次启动时白龙娘会出现在主屏幕左下方。离线动画、拖拽和互动都**不需要登录**；只有对话、工作任务和额度查询才需要本机已安装并登录的 Codex。

### 操作一览

| 操作 | 效果 |
| --- | --- |
| 单击 | 随机播放互动或工作动作 |
| 双击 | 查询本机 Codex 剩余额度（只读，不发送消息） |
| 按住拖动 | 移动桌宠，松手播放落地动画；拖到屏幕左右边缘可吸边，单击展开 |
| 右键 | 打开对话模式、历史记录、大小调节、动画菜单、显示 / 退出等选项 |
| 双击托盘图标 | 恢复被手动隐藏的桌宠；因全屏隐藏时请先退出全屏或取消“全屏时自动隐藏” |

> 右键 → “移动差分” 可手动预览走路、跑步、飞行。更完整的使用说明（吸边、对话模式、自启动、缓存生成、卸载等）见 [使用说明.txt](使用说明.txt)。

### 使用 Codex 功能

- 需要本机安装并登录 **Codex**（支持 `codex.exe` 在 `PATH` 中，或位于 WindowsApps / `%LOCALAPPDATA%\OpenAI\Codex\bin`）。安装位置特殊时，把环境变量 `BAILONG_CODEX` 设为本机 `codex.exe` 的完整路径即可。
- 右键 → “打开对话模式”：`Ctrl+Enter` 发送，`Enter` 换行；“聊天”是只读会话，“工作”在指定文件夹内执行任务；发送任务后“发送”变为“停止”，停止不会回滚已经发生的文件改动。
- 聊天、工作与额度查询都会正常消耗你的 Codex 额度，需要网络与登录；白龙娘不会内置或读取 API Key，所有凭据由本机 Codex 管理。

## 从源码运行

环境要求：Windows 10 / 11 x64、Python 3.10+（建议 3.10，与打包环境一致）。

```powershell
git clone https://github.com/dy16166/bailong-desktop-pet.git
cd bailong-desktop-pet

py -3.10 -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:PYTHONUTF8 = "1"
& $python -m pip install -r requirements.txt

# 透明 WebM 解码依赖 FFmpeg（需要 libvpx-vp9）。
# 将 ffmpeg.exe 放到 tools\ffmpeg.exe，或让 ffmpeg 在 PATH 中（见 tools/README.md）。
& $python app\pet.py
```

- 想先体验磁盘帧缓存、减少解码启动次数：`& $python app\prepare_assets.py`（会在 `app/cache/` 生成约 1.5 GiB 缓存；播放器也可在没有缓存时直接流式播放）。
- 运行测试：`& $python work\test_windows.py`（离线、隔离，不会改动你本机的桌宠数据或 Codex 数据；部分用例需要先执行 `app\prepare_assets.py`）。
- 演示前请确保 `tools\ffmpeg.exe` 存在：FFmpeg 是体积约 87 MB 的第三方二进制，不随 Git 仓库提交，请从 [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) 获取 `essentials` 构建，或将 Release 包中的 `tools\ffmpeg.exe` 复制过来。

## 构建 Windows 便携包

打包环境为 Windows 11 x64、Python 3.10.9、PySide6 6.9.2 和 PyInstaller 6.22.3，建议预留 6 GiB 以上空间（虚拟环境、帧缓存与发布目录）。在项目根目录执行：

```powershell
python -m venv .venv
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
$env:PYTHONUTF8 = "1"
& $python -m pip install -r requirements-build.txt
& $python work\adapt_dsh_movement.py
& $python app\prepare_assets.py
& $python app\prepare_assets.py --verify
& $python work\test_windows.py
& $python work\build_windows.py
& $python work\package_windows.py
```

输出位于 `发布包-CodexLowMemory/`，包括已带缓存的运行目录、可直接播放 WebM 的精简 Windows ZIP 和源码 ZIP。更多细节（关键实现、自检参数等）见 [DEVELOPMENT.md](DEVELOPMENT.md)。

## 目录结构

```
.
├── app/                    桌宠主程序（PySide6 界面、对话后端、帧缓存、配额、自启动等）
│   ├── pet.py              入口：窗口、动画调度、菜单、托盘
│   ├── chat_ui.py / chat_backend.py  对话界面与 Codex app-server 传输
│   ├── frame_cache.py / video_frames.py  磁盘帧缓存与 FFmpeg 解码
│   ├── desktop_task_sync.py  只读同步本机 Codex 任务进度
│   ├── quota.py            只读额度查询
│   └── test_*.py           单元测试与离线自测试
├── outputs/白龙桌宠素材/     动画清单（素材清单.json）与 32 段透明 WebM
├── work/                   构建 / 打包脚本与 3 段移动素材原片
├── tools/                  第三方工具放置目录（FFmpeg，不提交到 Git）
├── licenses/               第三方组件许可证与来源说明
├── docs/                   README 使用的预览图与演示视频
├── BUILD_INFO.json         构建清单与 SHA-256 校验值
├── DEVELOPMENT.md          开发、构建与自检说明
├── ASSETS.md               角色素材的说明与使用范围
└── 使用说明.txt            面向用户的详细使用手册
```

## 隐私与数据

- **无遥测、无云端服务**：项目本身不收集或上传任何数据。对话、额度查询与任务同步均通过你本机的 Codex CLI / app-server 及本地数据库完成，数据流向由 Codex 决定。
- **本地数据目录**：设置、历史、默认任务与日志保存在 `%LOCALAPPDATA%\BailongPetCodexLowMemory`（可用环境变量 `BAILONG_CODEX_LOWMEM_DATA_DIR` 覆盖），与 Codex 登录文件、数据库分开存放。
- **注意“工作”模式**：它可以在你指定的工作区内读写文件、执行任务；请留意界面上的审批提示，并在自己信任的目录中使用。
- **发布前清理**：请勿把用户数据目录、Codex 登录文件、数据库或历史记录提交进仓库（`.gitignore` 已忽略常见的本地运行产物）。

## 许可证与致谢

- 项目**源代码与文档**采用 [MIT License](LICENSE) 开源。
- **角色美术与动画素材**（`outputs/`、`work/movement-source/`、`app/white-dragon.ico` 等）来自原项目交接素材，其权利与使用范围见 [ASSETS.md](ASSETS.md)，不在 MIT 许可范围内。
- 第三方组件：PySide6 / Qt（LGPL-3.0 / GPL-3.0 / 商业许可，按适用情况）、FFmpeg 7.1 essentials（GPL-3.0-or-later）、Pillow（MIT-CMU）、psutil（BSD-3-Clause）、PyInstaller（GPL with bootloader exception）等，许可证与来源见 [licenses/](licenses/)。
- 点击音效为本项目原创程序合成（见 [app/sounds/来源.txt](app/sounds/来源.txt)）。
- 感谢 Qt、FFmpeg、Pillow、psutil、PyInstaller 等所有开源项目，以及为白龙娘绘制与制作动画的原作者。
