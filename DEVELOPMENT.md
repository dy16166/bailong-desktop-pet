# Windows x64 构建与复测

打包环境为 Windows 11 x64、Python 3.10.9、PySide6 6.9.2 和 PyInstaller 6.22.3。日常使用可直接运行便携版，不必搭建开发环境。

## 从源码包复现

在可写的短路径中完整解压。源文件、32 段透明动画、3 段原始移动素材、声音及程序图标都随附。**FFmpeg 不随 Git 仓库提交**：请先按 [tools/README.md](tools/README.md) 把 `ffmpeg.exe` 放到 `tools\ffmpeg.exe`（原源码发布 ZIP 中已随附 FFmpeg 7.1 essentials build）。下列命令从项目根目录运行。建议预留 6 GiB 以上空间容纳虚拟环境、帧缓存和发布目录。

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

打包脚本会刷新 BUILD_INFO.json，记录源文件、视频、清单和可执行文件的 SHA-256。输出在“发布包-CodexLowMemory”下，包括已缓存的运行目录、可直接播放 WebM 的精简 ZIP 和源码 ZIP。若发布目录已有成品，请通过 `--dest 新目录` 另选位置。构建时会从待机动画重新封装多分辨率图标。不同机器或不同时间生成的 EXE 不保证字节相同。

## 自检

可在解压的 Windows 便携目录使用 PowerShell 启动下列检查。检查报告默认写在 `%LOCALAPPDATA%\BailongPetCodexLowMemory\检查`。需要隔离数据时，先将当前 PowerShell 会话中的 `$env:BAILONG_CODEX_LOWMEM_DATA_DIR` 指向一个临时空目录。

```powershell
$exe = (Resolve-Path .\BailongPetCodexLowMemory.exe).Path
Start-Process -FilePath $exe -ArgumentList '--self-test' -Wait -PassThru
Start-Process -FilePath $exe -ArgumentList '--motion-test' -Wait -PassThru
```

- `--self-test` 离线遍历全部 3,761 帧，检查拖拽、落地、边界、菜单、任务气泡、对话框、假数据额度解析与显示隐藏。不会调用模型。
- `--motion-test` 打开独立测试窗口，约 53 秒完成走、跑、飞左右各一次并关闭。记录起步、刹停、坐标、帧索引和采样内存。测量仅限该进程。
- `--prepare-cache` 在本版 app/cache 下生成索引和独立 gzip 帧。建议先退出本版播放器，避免文件被占用。
- `--self-test --sync-only` 只读检查本机任务库。`--self-test --quota-only` 需要登录及网络，只读查询额度接口。
- `--self-test --chat-only` 会向本机 Codex 发送一条固定测试消息，消耗少量额度。请只在明确需要真实对话验收时运行。它使用临时只读会话，报告仅记录是否成功。
- `--diagnostics` 会正常打开桌宠，额外将窗口、同步状态和缓存帧数量写入数据目录的 app 子目录。通常启动无需此参数。

## 关键实现

- `work/adapt_dsh_movement.py` 获取移动原片真实 PTS。三段为可变间隔的视频，首帧透明，原画朝左。播放时以第二帧覆盖首帧停留时间，先统一朝右，再按运动方向镜像。
- `app/frame_cache.py` 使用分帧 gzip 与索引，通过内容摘要校验原片。每段至多驻留 4 个画面，最近 2 段参与淘汰，默认待机图另锁定 1 张。缺少缓存时，`app/video_frames.py` 通过 libvpx-vp9 按原帧间隔读取带透明度的 WebM。
- `app/desktop_task_sync.py` 通过 SQLite 只读连接查询本机 Codex 的公开进展与结果。数据库结构变化可能影响同步。进度和结果不作为桌宠的可续写对话。
- `app/chat_backend.py` 连接本机 Codex app-server。普通聊天使用只读模式，工作模式使用指定工作区。两种模式分开会话，外部审批按界面提示进行。
- 设置、对话、默认任务及日志均位于本版独立数据目录。请勿将该目录、Codex 登录文件、数据库或原版桌宠的私人记录打入发布包。
