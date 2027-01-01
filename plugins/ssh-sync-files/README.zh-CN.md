# SSH 同步文件

[English](README.md) · 简体中文

Winc 声明式插件：把本地目录作为远端目录的**稀疏镜像**，在本地搜索、编辑文件后，可通过 SSH 上传、下载、同步或比较文件，也可打开交互式远程终端。传输不依赖 `scp`，远端也不需要 SFTP 子系统。

## 快速上手

1. **准备环境。** 需要 Winc 0.4.408 或更高版本、本机 macOS 或 Linux、本机 `ssh`（OpenSSH）和 `python3`，以及可 SSH 登录并执行 POSIX shell 的远端主机。

   文件和文件夹传输以非交互方式运行，请使用 SSH 密钥、ssh-agent 或 `~/.ssh/config`；`SSH: 打开远程终端` 仍可交互输入密码和密钥口令。只有当 `diffCommand` 留空、使用 `SSH: 与远端文件比较` 打开 Winc 内置差异视图时，才需要 `winc` 命令行工具；上传、下载和同步不依赖它。
2. **创建配置。** 在 Winc 中打开用来存放本地同步文件的目录（它会作为项目根目录映射到远端 `remote_path`），然后从命令面板运行 `SSH: 创建同步配置`。Winc 会创建并打开 `.winc/ssh-sync-files.json`。至少填写：
   ```json
   {
     "host": "example.com",
     "remote_path": "/srv/app/config"
   }
   ```
   `host` 可以填主机名、IP 地址或 `~/.ssh/config` 中的 `Host` 别名。`user`、`port` 和 `ssh_key_file` 都是可选的，省略时沿用 OpenSSH 配置或默认值；需要时再填写即可。保存后即可使用 SSH 命令。
3. **传输文件。** 项目根目录对应 `remote_path`，文件相对路径一一对应。例如本地 `<项目>/app.ini` 对应远端 `/srv/app/config/app.ini`。在文件上右键可上传、下载、同步或与远端比较；在文件夹上右键可上传/下载对应文件夹。在命令面板搜索 `SSH:` 可找到全部命令。

本地只需保留常用文件，不需要先下载整个远端目录。详细配置和命令见下文。

## 命令

大部分命令出现在右键菜单和命令面板中；右键菜单条目统一收在 `SSH 同步文件` 子菜单中，`SSH: 创建同步配置` 仅在命令面板中提供。传输和终端类命令在 Winc 终端面板中运行（终端模块未启用时回退为后台通知）；`SSH: 创建同步配置` 在后台运行并打开创建的文件。

| 命令 | macOS | Linux | 需要确认 | 作用 |
|---|---|---|---|---|
| SSH: 创建同步配置 | — | — | — | 把插件自带的示例复制为 `.winc/ssh-sync-files.json` 并打开；不覆盖已有配置 |
| SSH: 上传文件 | Cmd+Ctrl+U, Cmd+Ctrl+F | Ctrl+Alt+U, Ctrl+Alt+F | — | 先保存，再上传当前文件到远端对应路径 |
| SSH: 下载文件 | Cmd+Ctrl+U, Cmd+Ctrl+O | Ctrl+Alt+U, Ctrl+Alt+O | 是 | 用远端文件覆盖当前本地文件 |
| SSH: 同步文件 | Cmd+Ctrl+U, Cmd+Ctrl+B | Ctrl+Alt+U, Ctrl+Alt+B | 是 | 先保存，再让修改时间较新的一侧覆盖较旧的一侧 |
| SSH: 与远端文件比较 | Cmd+Ctrl+U, Cmd+Ctrl+I | Ctrl+Alt+U, Ctrl+Alt+I | — | 下载远端副本到缓存，用 `diffCommand` 或 `winc -d` 打开差异 |
| SSH: 打开远程终端 | Cmd+Ctrl+U, Cmd+Ctrl+T | Ctrl+Alt+U, Ctrl+Alt+T | — | 使用配置的主机信息，在终端面板中打开交互式 SSH 终端 |
| SSH: 从远端下载文件… | — | — | 是 | 输入远端文件或目录路径，下载到本地对应位置并打开 |
| SSH: 上传文件夹 | Cmd+Ctrl+U, Cmd+Ctrl+R | Ctrl+Alt+U, Ctrl+Alt+R | 是 | 上传文件夹中远端缺失或本地较新的文件；保留远端较新的文件，不删除远端其他文件 |
| SSH: 下载文件夹 | Cmd+Ctrl+U, Cmd+Ctrl+E | Ctrl+Alt+U, Ctrl+Alt+E | 是 | 下载对应远端文件夹；写入本地缺失或较旧的文件，保留本地较新的文件 |

行为说明：

- 文件命令作用于当前文件。文件夹命令作用于右键选中的文件夹；在项目根目录触发或从项目菜单触发时，作用于整个项目根目录 ↔ `remote_path`；两者都不会越出所选子树。
- 文件夹上传/下载逐个文件比较修改时间：只传输缺失或较新的一侧；另一侧较新的文件会保留、计数，并在末尾列出（相对项目根目录），方便按需单独处理。
- `SSH: 从远端下载文件…` 接受相对 `remote_path` 的路径或 `remote_path` 内的绝对路径。路径以 `/` 结尾时下载目录（`./` 表示整个 `remote_path`），写入本地缺失或较旧的文件，保留本地较新的文件。单个文件不会覆盖已存在的本地文件。
- `SSH: 打开远程终端` 会在 `remote_path` 中启动登录 shell；如果远端目录不存在或无法进入，会静默回退到 home 目录。该命令可从文件、编辑器、标签页、文件夹和项目右键菜单以及命令面板使用。它需要终端面板，终端模块未启用时会提示错误，而不会启动会话。

## 配置

可以通过以下任一方式在项目根目录创建 `.winc/ssh-sync-files.json`：

- 从命令面板运行 `SSH: 创建同步配置`。它会把插件自带的示例复制并打开新文件，不会覆盖已有配置。该命令不加入右键菜单，避免干扰尚未使用本插件的项目。
- 手动打开 **Settings → Plugins → Add Plugin → Open Plugins Folder**（设置 → 插件 → 添加插件 → 打开插件文件夹），进入 `silverzhaojr.ssh-sync-files/` 文件夹，把 `ssh-sync-files.json.example` 复制到项目根目录的 `.winc/ssh-sync-files.json`。默认插件目录：macOS 为 `~/Library/Application Support/winc/plugins/`，Linux 为 `${XDG_CONFIG_HOME:-~/.config}/winc/plugins/`。示例文件在插件安装或打包时都会包含。

配置文件支持 `//`、`/* */` 注释和尾随逗号。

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
| `host` | 主机名、IP 地址，或 `~/.ssh/config` 中的 `Host` 别名 |
| `user` | 用户名；与 `host` 拼成 `user@host`。可省略，省略时使用 SSH 配置中的 `User` 或默认用户名 |
| `port` | SSH 端口，可省略；省略时使用 SSH 配置中的 `Port`（默认 22） |
| `remote_path` | 远端对应的根目录，例如 `/srv/app/config`；末尾的 `/` 可写可不写 |
| `ssh_key_file` | SSH 私钥路径，支持 `~`；省略时使用 ssh-agent 或 `~/.ssh/config` 中的 `IdentityFile` |
| `remote_time_offset_in_hours` | 可选，远端时钟偏移小时数，远端时间 = 本地时间 + 该值，可为小数（如 `5.5`）；远端快 2 小时填 `2`，慢 1 小时填 `-1`，省略为 0。用于比较/同步 mtime，并在上传和下载时换算 |
| `ignore_regexes` | 忽略规则，正则数组；匹配相对于项目根目录、前面加 `/` 的路径（目录末尾再加 `/`），例如 `"/\\.git/"`、`"\\.bak$"`。仅用于过滤文件夹命令和目录遍历，不阻止对显式打开的单个文件执行命令。默认不忽略任何文件，常见规则见 `ssh-sync-files.json.example` |

## 插件设置

以下选项在 Winc 的插件设置页配置。默认对所有项目生效，也可以在设置页开启“本项目单独设置”后按项目覆盖。

| 设置 | 说明 |
|---|---|
| `diffCommand` | 可选，外部比较命令，例如 `meld {remote} {local}`；`{local}` 替换为本地文件路径，`{remote}` 替换为远端副本路径。留空使用 `winc -d` |
| `debug` | 调试日志级别：关闭（默认）、基础（1，输出 `ssh` 命令、退出码、字节数和 stderr）、详细（2，额外给 `ssh` 加 `-v`） |
| `debugLogFile` | 可选，调试信息和最终错误信息追加写入的文件路径，支持 `~`；仅在开启 `debug` 时生效，留空则只在终端面板中显示调试输出 |

## 支持的平台

| 位置 | 支持的平台 |
|---|---|
| 本机 | macOS、Linux |
| 远端 | 提供 GNU/BusyBox 工具的 Linux / OpenWrt，以及提供 BSD `stat` 的 macOS / BSD（FreeBSD/OpenBSD 未做机器实测） |

- 需要 **Winc 0.4.408 或更高版本**。
- **本机 Windows 暂不支持。** 插件清单只声明 `macos` 和 `linux`。
- **远端 Windows 不支持。** 远端必须提供 POSIX shell 和 POSIX 工具。
- **命令仅在本机 Winc 项目中使用。** 命令使用插件目录中的本地脚本，在 Winc 远程 SSH 或 WSL 项目中不可用；插件会自行通过 `ssh` 连接远端。

## 实现细节

### SSH 行为

- 文件和文件夹命令使用 `ssh -T`，并传入 `BatchMode=yes`、`ClearAllForwardings=yes`、`RemoteCommand=none`、`ForwardAgent=no`、`ForwardX11=no` 和 `PermitLocalCommand=no`。它们不会停在交互式密码提示上，`~/.ssh/config` 中的端口转发、agent/X11 转发以及 `RemoteCommand`/`LocalCommand` 也不会影响传输。
- `SSH: 打开远程终端` 有意不传 `BatchMode=yes`，以便交互式输入密码、密钥口令和确认主机密钥。它保留转发设置，但会清除 `RemoteCommand` 以便执行进入初始目录的命令。它在 Winc 终端标签中运行 `ssh -t`；终端模块未启用时会提示错误，而不会启动会话。
- 其他 OpenSSH 选项（如 `ConnectTimeout`、`StrictHostKeyChecking`、`ProxyJump`）可按常规方式写在 `~/.ssh/config` 中，并把 `host` 填为对应的 `Host` 别名。首次连接新主机如提示主机密钥未知，可先在 Winc Remote SSH 中连接一次，或提前用 `ssh` 登录一次。

### 远端需要的命令

远端需要一个可执行 SSH 命令的 POSIX shell 和以下标准命令：

| 命令 | 用途 |
|---|---|
| POSIX shell（如 `sh`） | 执行 SSH 命令；用到 `if`、`\|`、`&&`、`\|\|`、变量和命令替换 |
| `[`（`test`） | 检查远端文件或目录是否存在（`[ -f ... ]`、`[ -e ... ]`） |
| `stat` | 读取远端文件的修改时间和权限（GNU/BusyBox 的 `stat -c`，或 macOS/BSD 的 `stat -f`） |
| `cat` | 读取远端文件内容；接收上传数据并写入临时文件 |
| `mkdir` | 上传前创建缺失的远端目录（`mkdir -p`） |
| `chmod` | 把远端已有文件的权限保留到上传后的新文件 |
| `mv` | 上传时用临时文件原子替换目标文件 |
| `touch` | 上传后恢复本地文件的修改时间（优先 `touch -d @时间戳`，不支持时回退到 `TZ=UTC touch -t`） |
| `printf` | 输出状态信息与文件内容（通常是 shell 内建命令） |
| `echo` | 输出文件缺失等标记（通常是 shell 内建命令） |
| `tar` | 仅下载目录时使用：`COPYFILE_DISABLE=1 tar -C <远端目录> -cf - .` 输出 tar 流（`COPYFILE_DISABLE` 避免 macOS 生成 AppleDouble 条目） |

除了 `tar` 仅在下载目录时需要外，其他命令在对应操作中按需使用。

### 传输机制

- 单文件上传先写入远端临时文件，保留原文件权限后用 `mv` 替换目标，并尽量同步 mtime。失败时显示远端上传命令自身的错误输出，不混入远端登录 shell 的无关警告。
- 单文件下载先写入本地临时文件，再原子替换目标，并尽量保留远端权限和 mtime。
- 文件夹操作逐个文件比较 mtime，只传输缺失或较新的一侧，另一侧较新的文件会保留并报告。
- 目录下载（`Download Folder` 以及路径以 `/` 结尾的 `Download Remote File…`）通过一次 SSH 连接传输 tar 流，从 tar 恢复权限和 mtime，并跳过符号链接等特殊条目且进行计数。
- 差异副本保存在系统临时目录的 `winc-ssh-sync-files/` 下，超过 7 天的旧文件会在后续比较时清理。远端副本使用 `REMOTE@` 文件名前缀（例如 `REMOTE@app.ini`），以便差异标题区分两侧。`diffCommand` 留空时，`SSH: 与远端文件比较` 使用 `winc -d`；找不到 `winc` 时会保留下载的远端副本并显示路径。如果配置了 `diffCommand` 但无法启动，命令会报错。默认打开差异时远端副本在左、本地文件在右。
- 开启 `debug` 后，会以 `ssh-sync-files debug:` 前缀输出 `ssh` 命令和结果；级别 `2` 会给 `ssh` 加 `-v` 输出连接诊断。配置 `debugLogFile` 后，调试输出和最终错误信息会追加写入该文件；成功结果和交互式终端会话不会写入。调试日志保留原始 ssh stderr，包括无害的远端 shell 启动警告。

## 许可证

GPL-3.0-or-later，见 [LICENSE](LICENSE)。
