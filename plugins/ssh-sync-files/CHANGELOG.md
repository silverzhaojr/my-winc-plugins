# Changelog / 更新日志

[English](#english) · [中文](#中文)

## [0.1.0] - 2026-12-31

### English

First release.

#### Features

- Keep a sparse local mirror of a remote directory and work with files over SSH without `scp` or an SFTP subsystem; the remote side only needs a POSIX shell and common standard commands.
- Upload, download, sync and compare single files. Saves are handled before upload/sync where applicable, and destructive operations ask for native confirmation.
- Upload folders incrementally based on modification times, keeping newer remote files and listing skipped files at the end.
- Download folders through remote `tar`, keeping newer local files and reporting skipped files.
- Download a single file or directory by remote path (`SSH: Download Remote File…`); a single file never overwrites an existing local file, and a path ending with `/` downloads a directory.
- Compare a file with its remote copy using an external diff command or `winc -d`.
- Open an interactive SSH terminal to the configured host, starting in `remote_path` and silently falling back to the home directory when it is unavailable.
- Create `.winc/ssh-sync-files.json` from the bundled example with `SSH: Create Sync Config`, which opens the new file and never overwrites an existing configuration.
- Support Chinese and English UI and command output.
- Support Linux/OpenWrt with GNU or BusyBox tools and macOS/BSD remote hosts with BSD `stat -f`; directory downloads avoid macOS AppleDouble entries with `COPYFILE_DISABLE=1`.

#### Configuration

- Configure `.winc/ssh-sync-files.json` with `host`, optional `user`, `port`, `ssh_key_file`, `remote_path`, `remote_time_offset_in_hours` and `ignore_regexes`; omitted SSH details fall back to OpenSSH config/defaults.
- `ignore_regexes` matches project-relative paths prefixed with `/` and filters folder commands and directory traversal only; nothing is ignored by default.
- Configuration files support `//` and `/* */` comments and trailing commas.

#### Plugin settings

- `diffCommand`: external diff command using `{remote}` and `{local}` placeholders; leave empty to use `winc -d`. The remote copy is on the left and the local file on the right by default.
- `debug`: debug level `0` (off), `1` (basic: ssh commands, exit codes, byte counts and stderr) or `2` (verbose: also adds `ssh -v`).
- `debugLogFile`: optional file where debug output and final errors are appended when debug logging is on.

#### Behavior and requirements

- Transfer and terminal commands run in Winc's terminal panel (falling back to background notifications when the terminal module is not enabled); `SSH: Open Remote Terminal` requires the terminal panel. `SSH: Create Sync Config` runs in the background and opens the created file.
- Uploads use a remote temporary file and `mv` replacement; downloads use a local temporary file and atomic replacement, preserving permissions and modification times when possible.
- File and folder commands isolate transfers from user SSH config: port forwarding, agent/X11 forwarding, `RemoteCommand` and `LocalCommand` are disabled. Open Remote Terminal clears `RemoteCommand` but supports interactive password, key passphrase and host key prompts.
- Upload failures show the upload command's own error output; debug logs keep raw ssh stderr for troubleshooting.
- Diff cache files live under `winc-ssh-sync-files/` in the system temporary directory; files older than 7 days are cleaned up during later comparisons. Remote copies use the `REMOTE@` filename prefix.
- Debug output lists files skipped by folder upload/download with the reason.
- Requires Winc 0.4.408 or later. Local macOS and Linux are supported; local Windows and remote Windows are not supported.
- Commands work only in local Winc projects and are unavailable in Winc Remote SSH or WSL projects.

### 中文

首个版本。

#### 功能

- 把本地目录作为远端目录的稀疏镜像，通过 SSH 读写文件，不依赖 `scp` 或 SFTP 子系统；远端只需 POSIX shell 和常用标准命令。
- 支持单文件上传、下载、同步和比较；适用时会先保存，危险操作会弹出 Winc 原生确认框。
- 按修改时间增量上传文件夹，保留远端较新的文件，并在末尾列出跳过的文件。
- 使用远端 `tar` 下载文件夹，保留本地较新的文件并报告跳过的文件。
- 可通过远端路径下载单个文件或目录（`SSH: 从远端下载文件…`）；单个文件不会覆盖已有本地文件，路径以 `/` 结尾时下载目录。
- 使用外部比较命令或 `winc -d` 比较本地文件与远端副本。
- 打开到配置主机的交互式 SSH 终端，从 `remote_path` 启动；目录不可用时静默回退到 home 目录。
- 通过 `SSH: 创建同步配置` 从插件自带示例创建 `.winc/ssh-sync-files.json` 并打开新文件，不覆盖已有配置。
- 支持中文和英文界面及命令输出。
- 支持提供 GNU/BusyBox 工具的 Linux/OpenWrt，以及提供 BSD `stat -f` 的 macOS/BSD 远端；目录下载通过 `COPYFILE_DISABLE=1` 避免 macOS AppleDouble 条目。

#### 配置

- 在 `.winc/ssh-sync-files.json` 中配置 `host`、可选 `user`、`port`、`ssh_key_file`、`remote_path`、`remote_time_offset_in_hours` 和 `ignore_regexes`；省略的 SSH 参数沿用 OpenSSH 配置或默认值。
- `ignore_regexes` 匹配相对于项目根目录且以 `/` 开头的路径，仅用于过滤文件夹命令和目录遍历；默认不忽略任何文件。
- 配置文件支持 `//`、`/* */` 注释和尾随逗号。

#### 插件设置

- `diffCommand`：使用 `{remote}` 和 `{local}` 占位符的外部比较命令；留空使用 `winc -d`。默认远端副本在左、本地文件在右。
- `debug`：调试级别 `0`（关闭）、`1`（基础：ssh 命令、退出码、字节数和 stderr）或 `2`（详细：额外给 `ssh` 加 `-v`）。
- `debugLogFile`：开启调试日志后，调试输出和最终错误信息追加写入的文件。

#### 行为与要求

- 传输和终端命令在 Winc 终端面板中运行（终端模块未启用时回退为后台通知）；`SSH: 打开远程终端` 需要终端面板。`SSH: 创建同步配置` 在后台运行并打开创建的文件。
- 上传先写远端临时文件再用 `mv` 替换；下载先写本地临时文件再原子替换，尽量保留文件权限和修改时间。
- 文件和文件夹命令会隔离用户 SSH 配置：关闭端口转发、agent/X11 转发、`RemoteCommand` 和 `LocalCommand`。打开远程终端会清除 `RemoteCommand`，但支持交互式输入密码、密钥口令和确认主机密钥。
- 上传失败时显示上传命令自身的错误输出；调试日志保留原始 ssh stderr 便于排查。
- 差异缓存位于系统临时目录的 `winc-ssh-sync-files/` 下，超过 7 天的旧文件会在后续比较时清理。远端副本使用 `REMOTE@` 文件名前缀。
- 调试输出会列出文件夹上传/下载中跳过的文件及原因。
- 需要 Winc 0.4.408 或更高版本。本机支持 macOS 和 Linux；暂不支持本地 Windows 和远端 Windows。
- 命令仅在本机 Winc 项目中使用，在 Winc 远程 SSH 或 WSL 项目中不可用。
