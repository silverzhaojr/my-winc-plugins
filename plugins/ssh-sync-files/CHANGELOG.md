# Changelog / 更新日志

[English](#english) · [中文](#中文)

## [0.1.0] - 2026-12-31

### English

First release.

#### Added

- Add `SSH: Create Sync Config` to create `.winc/ssh-sync-files.json` in the current local project from the bundled example and open it in Winc; it runs in the background, the example is included in packaged plugins, and an existing configuration is never overwritten.
- Upload, download, sync and compare files over SSH. The remote side only needs a POSIX shell and common standard commands; no `scp` or SFTP required.
- Download directories with remote `tar`, and upload folders incrementally based on modification times. Skipped newer files are listed at the end so they can be handled individually.
- Configure host, user, port, remote path, key, time offset and ignore rules in `.winc/ssh-sync-files.json`.
- Download a single file or directory from a remote path, and compare directly with a remote file.
- Open an interactive SSH terminal to the configured host in a Winc terminal tab; it starts in `remote_path`, silently falls back to the home directory if that directory is missing or inaccessible, uses the same SSH connection settings and allows normal interactive password, key passphrase and host key prompts. It clears any `RemoteCommand` from the SSH config so the initial directory command can run. The interactive session itself is not written to the debug log.
- Chinese and English interface and command output.
- Support remote macOS/BSD hosts with BSD `stat -f` fallback, and avoid macOS AppleDouble `._*` entries in tar directory downloads with `COPYFILE_DISABLE=1`.

#### Plugin settings

- `diffCommand`: external diff command using the `{local}` and `{remote}` placeholders; leave empty to use `winc -d`.
- `debug`: debug log level, supporting `0` (off), `1` (basic) and `2` (verbose, also adds `ssh -v`).
- `debugLogFile`: optional debug log file; when debug logging is on, appends debug output and final error messages.
- Comparison opens with the remote copy on the left and the local file on the right by default.

#### Other

- Transfer and terminal commands run in Winc's terminal panel so command output stays visible; if the terminal module is disabled, those commands fall back to background notifications. Open Remote Terminal requires the terminal panel and reports an error when it is disabled. `SSH: Create Sync Config` runs in the background and opens the created configuration directly.
- No status bar button is added, to avoid accidental uploads; commands remain available from context menus, the command palette and keybindings.
- Comparison cache files are stored under `winc-ssh-sync-files/` in the system temporary directory; files older than 7 days are cleaned up on later comparisons. Remote copies use the `REMOTE@` prefix so diff titles distinguish the two sides.
- Uploads use a remote temporary file and atomically replace the target; downloads use a local temporary file and atomically replace the destination, preserving file permissions and modification times when possible.
- File and folder commands clear SSH config port forwarding, agent/X11 forwarding, `RemoteCommand` and `LocalCommand` for predictable, side-effect-free transfers.
- Requires Winc 0.4.0 or later. The manifest declares local macOS and Linux support; local Windows and remote Windows are not supported yet.
- Commands run only in local Winc projects; they are unavailable in Winc Remote SSH or WSL projects because they use the plugin's local script.
- Upload failures show the error output of the upload command instead of unrelated warnings from the remote login shell.
- Debug output lists files skipped by folder upload/download with the reason.
- The Download Remote File path prompt is not remembered per project because it is usually a one-off path.
- Document that `ignore_regexes` only filters folder commands and directory traversal; explicit single-file commands are not blocked.

### 中文

首个正式发布版本。

#### 新增

- 新增 `SSH: 创建同步配置` 命令，可将插件自带的示例复制为当前本地项目的 `.winc/ssh-sync-files.json` 并在 Winc 中打开；该命令在后台运行，示例文件会随插件打包，已有配置不会被覆盖。
- 通过 SSH 上传、下载、同步和比较文件，远端仅需 POSIX shell 和常用标准命令，不依赖 `scp` 或 SFTP。
- 使用远端 `tar` 下载目录，以及按修改时间增量上传文件夹；被跳过的较新文件会在末尾列出，方便按需单独处理。
- 通过 `.winc/ssh-sync-files.json` 配置主机、用户、端口、远端路径、密钥、时间偏移和忽略规则。
- 支持从远端路径下载单个文件或目录，并支持直接与远端文件比较。
- 可在 Winc 终端标签中打开到配置主机的交互式 SSH 终端；会从 `remote_path` 启动，如果远端目录不存在或无法进入则静默回退到 home 目录；使用相同的 SSH 连接配置，并支持交互式密码、密钥口令和主机密钥确认。它会清除 SSH 配置中的 `RemoteCommand`，以便执行进入初始目录的命令。交互会话内容不会写入调试日志。
- 提供中文和英文界面及命令输出。
- 支持 macOS/BSD 远端：`stat -c` 不可用时回退到 BSD `stat -f`，并使用 `COPYFILE_DISABLE=1` 避免 macOS 在 tar 目录下载中生成 `._*` AppleDouble 条目。

#### 插件设置

- `diffCommand`：配置外部比较命令，使用 `{local}` 和 `{remote}` 占位符；留空时使用 `winc -d`。
- `debug`：调试日志级别，支持 `0`（关闭）、`1`（基础）和 `2`（详细，额外给 `ssh` 加 `-v`）。
- `debugLogFile`：可选调试日志文件；开启调试后追加写入调试输出和最终错误信息。
- 默认比较时远端副本在左、本地文件在右。

#### 其他

- 传输和终端类命令在 Winc 的终端面板中运行，输出会保留可见；终端模块关闭时，这些命令会回退为后台通知。打开远程终端需要终端面板，关闭时会提示错误。`SSH: 创建同步配置` 在后台运行并直接打开创建的配置文件。
- 不添加状态栏按钮，避免误触发上传；命令仍可通过右键菜单、命令面板和快捷键使用。
- 比较缓存在系统临时目录的 `winc-ssh-sync-files/` 下，超过 7 天的旧文件会在后续比较时自动清理。远端副本使用 `REMOTE@` 前缀，以便差异标题区分两侧。
- 上传使用远端临时文件并原子替换目标，下载使用本地临时文件并原子替换，尽量保留文件权限和修改时间。
- 文件和文件夹命令会清除 SSH 配置中的端口转发、agent/X11 转发、`RemoteCommand` 和 `LocalCommand`，使传输行为可预测且不产生额外副作用。
- 需要 Winc 0.4.0 或更高版本。清单声明本机支持 macOS 和 Linux；暂不支持本地 Windows 或远端 Windows。
- 命令仅在本机 Winc 项目中使用；由于使用插件目录中的本地脚本，在 Winc 的远程 SSH 或 WSL 项目中不可用。
- 上传失败时显示上传命令自身的错误输出，不再混入远端登录 shell 的无关警告。
- 调试输出会列出文件夹上传/下载中跳过的文件及原因。
- “从远端下载文件”的路径输入通常是一次性的，因此不按项目记住该值。
- 说明 `ignore_regexes` 只过滤文件夹命令和目录遍历，不阻止显式单文件命令。
