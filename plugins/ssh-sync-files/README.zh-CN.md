# SSH 同步文件

[English](README.md) · 简体中文

Winc 声明式插件：把本地目录的**稀疏镜像**映射到远端目录，通过 SSH 上传、下载、同步和比较文件，并可打开远程终端。典型用法是本地只放远端目录中常用的配置文件，与远端目录保持相同的相对路径，在 Winc 本地搜索、编辑，需要时直接右键上传或与远端比较。

传输**不依赖 `scp`**，远端也**不需要 SFTP 子系统**。本机需要 `PATH` 中有 `ssh`（OpenSSH 客户端）和 `python3`，远端能通过 SSH 执行普通 POSIX shell 命令。仅在 `diffCommand` 留空、使用默认差异功能时才需要 `winc` 命令行工具。

- 单文件操作走 `ssh` + 远端标准 shell 命令（`cat`、`stat`、`mkdir`、`mv` 等）；
- 下载目录用远端 `tar` 流式打包；
- 插件界面文案和命令输出支持中文 / 英文，跟随 Winc 界面语言（或系统语言环境）。

## 支持的平台

| 位置 | 支持的平台 |
|---|---|
| 本机 | macOS、Linux |
| 远端 | 提供 GNU/BusyBox 工具的 Linux / OpenWrt，以及提供 BSD `stat` 的 macOS / BSD |

- 需要 **Winc 0.4.0 或更高版本**。
- **本机 Windows 暂不支持。** 插件清单只声明 `macos` 和 `linux`，因此命令不适用于本机 Windows。
- **远端 Windows 不支持。** 远端必须提供 POSIX shell 和 POSIX 工具。
- **命令仅在本机 Winc 项目中使用。** 命令使用插件目录中的本地脚本，在 Winc 的远程 SSH 或 WSL 项目中不可用；插件会自行通过 `ssh` 连接远端。

## 远端需要的命令

远端需要一个可执行 SSH 命令的 POSIX shell 和下列标准命令：

| 命令 | 用途 |
|---|---|
| POSIX shell（如 `sh`） | 执行 SSH 命令；用到 `if`、`\|`、`&&`、`\|\|`、变量和命令替换 |
| `[`（`test`） | 检查远端文件或目录是否存在（`[ -f ... ]`、`[ -e ... ]`） |
| `stat` | 读取远端文件的修改时间和权限（GNU/BusyBox 的 `stat -c`，或 macOS/BSD 的 `stat -f`） |
| `cat` | 读取远端文件内容；接收上传数据写入临时文件 |
| `mkdir` | 上传文件前创建缺失的远端目录（`mkdir -p`） |
| `chmod` | 把远端已有文件的权限保留到上传后的新文件 |
| `mv` | 上传时用临时文件原子替换目标文件 |
| `touch` | 上传后恢复本地文件的修改时间（优先 `touch -d @时间戳`，不支持时回退到 `TZ=UTC touch -t`） |
| `printf` | 输入输出状态信息与文件内容（通常是 shell 内建命令） |
| `echo` | 输出文件缺失等标记（通常是 shell 内建命令） |
| `tar` | 仅下载目录时使用：`COPYFILE_DISABLE=1 tar -C <远端目录> -cf - .` 输出 tar 流（`COPYFILE_DISABLE` 避免 macOS 生成 AppleDouble 条目） |

除了 `tar` 只在下载目录时需要外，其他命令在对应操作中按需使用。

## 配置

可以通过以下任一方式在项目根目录创建 `.winc/ssh-sync-files.json`：

- 从命令面板运行 `SSH: 创建同步配置`。它会把插件自带的示例复制到当前项目的 `.winc/ssh-sync-files.json` 并在 Winc 中打开新文件，不会覆盖已有配置。该命令有意不加入右键菜单，避免干扰尚未使用本插件的项目。
- 手动打开 **Settings → Plugins → Add Plugin → Open Plugins Folder**（设置 → 插件 → 添加插件 → 打开插件文件夹），进入 `silverzhaojr.ssh-sync-files/` 文件夹，把 `ssh-sync-files.json.example` 复制到项目根目录的 `.winc/ssh-sync-files.json`。默认插件目录：macOS 为 `~/Library/Application Support/winc/plugins/`，Linux 为 `${XDG_CONFIG_HOME:-~/.config}/winc/plugins/`。

配置文件支持 `//`、`/* */` 注释和尾随逗号。示例文件在插件安装或打包时都会包含。

```json
{
  "host": "example.com",
  "user": "deploy",
  "port": 22,
  "remote_path": "/srv/app/config",
  "ssh_key_file": "~/.ssh/id_ed25519",
  "ignore_regexes": [
    "/\\.git/",
    "^/\\.winc/",
    "\\.winc-tmp$",
    "/\\.svn/",
    "/\\.hg/",
    "/\\.venv/",
    "/__pycache__/",
    "\\.pyc$",
    "\\.DS_Store$",
    "Thumbs\\.db$",
    "desktop\\.ini$"
  ]
}
```

| 字段 | 说明 |
|---|---|
| `host` | 主机名、IP，或 `~/.ssh/config` 中的 `Host` 别名 |
| `user` | 用户名；与 `host` 拼成 `user@host`。可省略，省略时使用 ssh 配置中的 `User` 或默认用户名 |
| `port` | SSH 端口，可省略；省略时使用 ssh 配置中的 `Port`（默认 22） |
| `remote_path` | 远端对应的根目录，例如 `/srv/app/config`；末尾的 `/` 可写可不写 |
| `ssh_key_file` | SSH 私钥路径，支持 `~`，可省略以使用 ssh-agent 或 `~/.ssh/config` 中的 `IdentityFile` |
| `remote_time_offset_in_hours` | 可选，表示“远端时间 = 本地时间 + 该值”，单位为小时，可为小数（如 `5.5`），可为负数；例如远端时钟快 2 小时填 `2`，慢 1 小时填 `-1`，省略为 0。比较/同步 mtime 时按此换算，上传写回远端 mtime 时加上偏移，下载到本地时扣除偏移 |
| `ignore_regexes` | 忽略规则，正则数组；匹配对象是相对项目根目录的路径前面加 `/`（目录末尾再加 `/`），例如 `"/\\.git/"`、`"\\.bak$"`。仅用于过滤文件夹命令和目录遍历，不阻止对显式打开的单个文件执行命令。默认不忽略任何文件，可按需参考 `ssh-sync-files.json.example` |

映射规则：配置文件所在目录（项目根）对应 `remote_path`，文件按相对路径一一对应。例如项目根是 `~/app-config`，里面有 `app.ini`、`database.ini`，设置 `"remote_path": "/srv/app/config"` 后分别对应远端 `/srv/app/config/app.ini` 和 `/srv/app/config/database.ini`。

本地目录可以是**稀疏镜像**：只放常用文件即可，不需要把远端目录完整下载下来。Winc 的项目搜索只搜索本地这些文件。

文件和文件夹命令会给 `ssh` 传 `BatchMode=yes`，不会卡在交互式密码提示上，请为这些命令使用 SSH key、ssh-agent 或 `~/.ssh/config`。它们还会传 `ClearAllForwardings=yes`、`RemoteCommand=none`、`ForwardAgent=no`、`ForwardX11=no` 和 `PermitLocalCommand=no`，因此 `~/.ssh/config` 中的端口转发、agent/X11 转发以及 `RemoteCommand`/`LocalCommand` 设置不会影响传输。（`SSH: Open Remote Terminal` 有意不传 `BatchMode=yes`，以便交互式输入密码、密钥口令和确认主机密钥；它会保留转发设置，但会清除 `RemoteCommand` 以便执行进入初始目录的命令。）其他 SSH 选项（例如 `ConnectTimeout`、`StrictHostKeyChecking`、`ProxyJump`）可按 OpenSSH 的常规方式写在 `~/.ssh/config` 中，并把 `host` 写成对应的 `Host` 别名。首次连接新主机时如提示主机密钥未知，可以先在 Winc 的 Remote SSH 里连接一次，或提前用 `ssh` 登录一次。

## 插件设置

以下选项在 Winc 的插件设置页配置，默认对所有项目生效，也可以在设置页开启“本项目单独设置”后按项目覆盖：

| 设置 | 说明 |
|---|---|
| `diffCommand` | 可选，外部比较命令，例如 `meld {remote} {local}`；`{local}` 替换为本地文件路径，`{remote}` 替换为远端临时文件路径，留空使用 `winc -d` |
| `debug` | 调试日志级别：关闭（默认）、基础（1，输出 `ssh` 命令、退出码、字节数和 stderr）、详细（2，额外给 `ssh` 加 `-v`） |
| `debugLogFile` | 可选，调试信息和错误信息追加写入的文件路径，支持 `~`；仅在开启 `debug` 时生效，留空则只在终端面板中显示调试输出 |

## 命令

大部分命令出现在右键菜单和命令面板中；部分命令带有默认快捷键，见下表。不需要在终端敲命令；不添加状态栏按钮，避免误触发上传。传输和终端类命令在 Winc 的终端面板（默认在底部）中运行，输出会保留并可滚动查看，命令结束后终端标签会保持打开；终端模块关闭时，这些命令会回退为后台通知。`SSH: 创建同步配置` 在后台运行并直接打开创建的文件。有五个命令在运行前会弹出 Winc 原生确认框。文件类命令作用于当前文件；文件夹类命令作用于右键选中的文件夹，在项目根目录上使用时作用于整个项目（对应整个 `remote_path`）。

| 命令 | macOS | Linux | 作用 |
|---|---|---|---|
| SSH: Create Sync Config | — | — | 把插件自带的示例复制到当前本地项目的 `.winc/ssh-sync-files.json` 并在 Winc 中打开；不覆盖已有配置 |
| SSH: Upload File | Cmd+Ctrl+U, Cmd+Ctrl+F | Ctrl+Alt+U, Ctrl+Alt+F | 先保存，再上传当前文件到远端对应路径 |
| SSH: Download File | Cmd+Ctrl+U, Cmd+Ctrl+O | Ctrl+Alt+U, Ctrl+Alt+O | 确认后用远端文件覆盖当前本地文件 |
| SSH: Sync File | Cmd+Ctrl+U, Cmd+Ctrl+B | Ctrl+Alt+U, Ctrl+Alt+B | 先保存，确认后比较修改时间，较新一侧覆盖较旧一侧 |
| SSH: Diff Remote File | Cmd+Ctrl+U, Cmd+Ctrl+I | Ctrl+Alt+U, Ctrl+Alt+I | 下载远端副本到缓存，用 `diffCommand` 或 `winc -d` 打开差异 |
| SSH: Open Remote Terminal | Cmd+Ctrl+U, Cmd+Ctrl+T | Ctrl+Alt+U, Ctrl+Alt+T | 使用相同的 host、user、port 和密钥配置，在终端面板中打开到远端的交互式 SSH 终端 |
| SSH: Download Remote File… | — | — | 输入远端路径（相对 `remote_path`，或 `remote_path` 内的绝对路径）并确认，下载到本地镜像相同位置并打开文件；路径以 `/` 结尾时按目录下载（`./` 表示整个 `remote_path`），本地较新的文件会保留；单个文件不会覆盖已存在的本地文件 |
| SSH: Upload Folder | Cmd+Ctrl+U, Cmd+Ctrl+R | Ctrl+Alt+U, Ctrl+Alt+R | 确认后上传所选文件夹（或项目）中远端缺失或本地较新的文件；远端较新的文件会保留，不删除远端其他文件 |
| SSH: Download Folder | Cmd+Ctrl+U, Cmd+Ctrl+E | Ctrl+Alt+U, Ctrl+Alt+E | 确认后用 tar 下载所选文件夹对应的远端目录到本地镜像同一文件夹；本地缺失或较旧的文件写入，本地较新的文件保留 |

说明：

- `Upload Folder` 和 `Download Folder` 只作用于右键选中的文件夹；如果选中的是项目根目录或从项目菜单触发，则作用于整个项目根目录 ↔ `remote_path`。两者都不会越出所选子树。
- 单文件上传时先写远端临时文件，再保留原文件权限并 `mv` 替换；mtimes 尽量同步。
- 单文件下载时写入本地临时文件再原子替换，并保留远端权限和 mtime。
- 文件夹上传/下载会逐个文件比较 mtime：只传输缺失或较新的一侧，另一侧较新的文件会保留并计数报告；被跳过的较新文件会在末尾列出（相对项目根目录的路径），方便按需单独处理。
- `Download Folder` 和路径以 `/` 结尾的 `Download Remote File…` 用一次 SSH 连接传输指定远端目录的 tar 流：本地缺失或比远端旧的文件会被写入，本地较新的文件保留；权限和 mtime 从 tar 恢复；符号链接等特殊条目会跳过并计数。
- `ignore_regexes` 匹配的是相对于项目根目录的路径（前面加 `/`，目录末尾再加 `/`），不是本地绝对路径，也不是远端绝对路径。它只作用于文件夹命令和目录下载：文件夹遍历时会跳过被忽略的文件，被忽略的文件夹不能作为文件夹命令目标。单文件命令不受限制——例如显式打开 `.git/config` 后，仍然可以上传、下载、同步或比较它。默认不忽略任何文件；示例配置列出了 `.git/`、`.winc/`、VCS、Python 缓存、临时文件和系统文件等常见规则，可按项目需要增删。
- 配置了 `remote_time_offset_in_hours` 时，按“远端时间 = 本地时间 + 偏移”换算 mtime：远端时钟快填正数、慢填负数。比较和同步时以此判断新旧，上传写回远端 mtime 时加上偏移，下载到本地时扣除偏移。
- `SSH: Diff Remote File`（与远端文件比较）在配置插件设置 `diffCommand` 时使用该外部工具（`{local}` 为本地文件，`{remote}` 为远端临时文件）；未配置时依赖 Winc 命令行 `winc`。默认打开差异时远端副本在左、本地文件在右。远端副本保存在系统临时目录的 `winc-ssh-sync-files/` 下，超过 7 天的旧比较文件会在之后比较时自动清理。远端副本会加上 `REMOTE@` 前缀（例如 `REMOTE@app.ini`），以便差异标题区分远端和本地文件。仅当 `diffCommand` 留空且找不到 `winc` 命令时，远端副本会保留并提示路径；如果配置了 `diffCommand` 但无法启动，命令会直接报错。
- `SSH: Open Remote Terminal`（打开远程终端）会在 Winc 终端标签中打开交互式 `ssh -t` 会话并登录到 `host`（使用 `user`、`port` 和 `ssh_key_file`，省略项沿用 OpenSSH 配置或默认值）。与文件命令不同，它不传 `BatchMode=yes`，因此密码、密钥口令和主机密钥提示都可以正常交互。它会在 `remote_path` 中启动普通登录 shell；如果远端目录不存在或无法进入，会静默回退到 home 目录。开启调试日志时会记录 `ssh` 命令行，但不会记录交互会话内容。如果 Winc 的终端模块未开启，命令会提示需要终端面板，而不会启动会话。该命令可从文件、编辑器、标签页、文件夹和项目右键菜单以及命令面板使用。
- 开启插件设置 `debug` 后会在输出中以 `ssh-sync-files debug:` 前缀打印 `ssh` 命令和结果，级别 `2` 会给 `ssh` 加上 `-v` 输出详细连接日志。配置 `debugLogFile` 后，调试输出和最终错误信息会追加写入日志文件；成功结果不会写入。

## 许可证

GPL-3.0-or-later，见 [LICENSE](LICENSE)。
