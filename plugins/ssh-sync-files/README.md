# SSH Sync Files

English · [简体中文](README.zh-CN.md)

Declarative Winc plugin that keeps a **sparse local mirror** of a remote directory: edit and search files locally, then upload, download, sync or compare them over SSH, or open an interactive remote terminal. Transfers do not rely on `scp`, and the remote side does not need an SFTP subsystem.

## Quick Start

1. **Prepare your environment.** You need Winc 0.4.408 or later, local macOS or Linux, local `ssh` (OpenSSH) and `python3`, and SSH access to a remote POSIX shell.

   File transfers run non-interactively, so use SSH keys, ssh-agent or `~/.ssh/config`; `SSH: Open Remote Terminal` can still prompt for passwords and key passphrases. The `winc` command-line tool is only needed by `SSH: Diff Remote File` when `diffCommand` is left empty so it can open Winc's built-in diff; upload, download and sync work without it.
2. **Create the config.** Open the folder that will hold your local sync files in Winc (it becomes the project root mapped to the remote `remote_path`), then run `SSH: Create Sync Config` from the command palette. Winc creates `.winc/ssh-sync-files.json` and opens it. Set at least:
   ```json
   {
     "host": "example.com",
     "remote_path": "/srv/app/config"
   }
   ```
   `host` can be a hostname, IP address, or a `Host` alias in `~/.ssh/config`. `user`, `port` and `ssh_key_file` are optional and fall back to OpenSSH config/defaults; set them only when needed. Save the file and the SSH commands become available.
3. **Transfer files.** The project root maps to `remote_path`, and relative paths match one-to-one. For example, local `<project>/app.ini` maps to remote `/srv/app/config/app.ini`. Right-click a file to upload, download, sync or compare it, or right-click a folder to upload/download that folder. Search `SSH:` in the command palette to find all commands.

You only need to keep the files you use locally; there is no need to download the whole remote directory first. See [Configuration](#configuration) and [Commands](#commands) for details.

## Commands

Most commands appear in context menus and the command palette; context menu entries are grouped under the `SSH Sync Files` submenu, while `SSH: Create Sync Config` is available from the command palette only. Transfer and terminal commands run in Winc's terminal panel (falling back to background notifications when the terminal module is not enabled); `SSH: Create Sync Config` runs in the background and opens the created file.

| Command | macOS | Linux | Requires confirmation | Action |
|---|---|---|---|---|
| SSH: Create Sync Config | — | — | — | Copy the bundled example to `.winc/ssh-sync-files.json` and open it; never overwrites an existing config |
| SSH: Upload File | Cmd+Ctrl+U, Cmd+Ctrl+F | Ctrl+Alt+U, Ctrl+Alt+F | — | Save, then upload the current file to the matching remote path |
| SSH: Download File | Cmd+Ctrl+U, Cmd+Ctrl+O | Ctrl+Alt+U, Ctrl+Alt+O | Yes | Overwrite the local file with the remote file |
| SSH: Sync File | Cmd+Ctrl+U, Cmd+Ctrl+B | Ctrl+Alt+U, Ctrl+Alt+B | Yes | Save, then let the newer mtime side overwrite the older side |
| SSH: Diff Remote File | Cmd+Ctrl+U, Cmd+Ctrl+I | Ctrl+Alt+U, Ctrl+Alt+I | — | Download a remote copy to the cache and open a diff with `diffCommand` or `winc -d` |
| SSH: Open Remote Terminal | Cmd+Ctrl+U, Cmd+Ctrl+T | Ctrl+Alt+U, Ctrl+Alt+T | — | Open an interactive SSH terminal to the configured host in the terminal panel |
| SSH: Download Remote File… | — | — | Yes | Enter a remote file or directory path, then download it into the matching local path and open it |
| SSH: Upload Folder | Cmd+Ctrl+U, Cmd+Ctrl+R | Ctrl+Alt+U, Ctrl+Alt+R | Yes | Upload folder files missing remotely or newer locally; newer remote files are kept and other remote files are not deleted |
| SSH: Download Folder | Cmd+Ctrl+U, Cmd+Ctrl+E | Ctrl+Alt+U, Ctrl+Alt+E | Yes | Download the matching remote folder; write missing or older local files and keep newer local files |

Behavior notes:

- File commands act on the current file. Folder commands act on the selected folder, or on the whole project root ↔ `remote_path` when triggered on the project root or from the project menu; they never go outside the selected subtree.
- Folder upload/download compare mtimes file by file: only missing or newer files are transferred; files newer on the other side are kept, counted, and listed at the end (relative to the project root) so they can be handled individually.
- `SSH: Download Remote File…` accepts a path relative to `remote_path` or an absolute path inside it. A path ending with `/` downloads a directory (`./` means the whole `remote_path`), writing missing or older local files while keeping newer local files. A single file does not overwrite an existing local file.
- `SSH: Open Remote Terminal` starts the login shell in `remote_path`, silently falling back to the home directory if that directory is missing or inaccessible. It is available from file, editor, tab, folder and project context menus and the command palette. It requires the terminal panel and reports an error instead of starting a session when the terminal module is not enabled.

## Configuration

Create `.winc/ssh-sync-files.json` in the project root in either of these ways:

- Run `SSH: Create Sync Config` from the command palette. It copies the bundled example and opens the new file; an existing configuration is never overwritten. It is not added to context menus so it does not clutter projects that do not use this plugin.
- Manually open **Settings → Plugins → Add Plugin → Open Plugins Folder**, open the `silverzhaojr.ssh-sync-files/` folder, and copy `ssh-sync-files.json.example` to `.winc/ssh-sync-files.json` in the project root. Default plugin folders are `~/Library/Application Support/winc/plugins/` on macOS and `${XDG_CONFIG_HOME:-~/.config}/winc/plugins/` on Linux. The example is included when the plugin is installed or packed.

The file supports `//` and `/* */` comments and trailing commas.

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

| Field | Description |
|---|---|
| `host` | Hostname, IP address, or a `Host` alias in `~/.ssh/config` |
| `user` | Username; combined with `host` as `user@host`. Optional; defaults to `User` from SSH config or the default username |
| `port` | SSH port, optional; defaults to `Port` from SSH config (22 by default) |
| `remote_path` | Root directory on the remote side, for example `/srv/app/config`; a trailing `/` is optional |
| `ssh_key_file` | SSH private key path, supports `~`; omit to use ssh-agent or `IdentityFile` from `~/.ssh/config` |
| `remote_time_offset_in_hours` | Optional remote clock offset in hours; remote time = local time + value. Decimals allowed, for example `5.5`; set `2` when the remote clock is 2 hours fast, `-1` when 1 hour slow; omitted means 0. Used for mtime comparison/sync and converted when uploading or downloading |
| `ignore_regexes` | Ignore rules, array of regexes matched against paths relative to the project root prefixed with `/` (directories also end with `/`), for example `"/\\.git/"`, `"\\.bak$"`. Only filters folder commands and directory traversal; does not block single-file commands on an explicitly opened file. Nothing is ignored by default; see `ssh-sync-files.json.example` for common rules |

## Plugin Settings

Configure these in Winc's plugin settings page. By default they apply to all projects; enable per-project settings on that page to override them for a project.

| Setting | Description |
|---|---|
| `diffCommand` | Optional external diff command, for example `meld {remote} {local}`; `{local}` is replaced with the local file path and `{remote}` with the downloaded remote copy path. Leave empty to use `winc -d` |
| `debug` | Debug log level: Off (default), Basic (1: logs `ssh` commands, exit codes, byte counts and stderr), Verbose (2: also adds `ssh -v`) |
| `debugLogFile` | Optional file path where debug output and error messages are appended; supports `~`; only used when `debug` is on. Leave empty to show debug output only in the terminal panel |

## Supported Platforms

| Side | Supported systems |
|---|---|
| Local host | macOS and Linux |
| Remote host | Linux / OpenWrt with GNU or BusyBox tools, and macOS / BSD with BSD `stat` (FreeBSD/OpenBSD are not machine-tested) |

- **Winc 0.4.408 or later** is required.
- **Local Windows is not supported yet.** The manifest declares only `macos` and `linux`.
- **Remote Windows is not supported.** The remote side must provide a POSIX shell and POSIX tools.
- **Commands run only in local Winc projects.** They use the plugin's local script and are unavailable in Winc Remote SSH or WSL projects; the plugin opens its own SSH connection instead.

## Implementation Details

### SSH behavior

- File and folder commands pass `ssh -T` with `BatchMode=yes`, `ClearAllForwardings=yes`, `RemoteCommand=none`, `ForwardAgent=no`, `ForwardX11=no` and `PermitLocalCommand=no`. They never prompt for passwords, and port forwarding, agent/X11 forwarding and `RemoteCommand`/`LocalCommand` settings in `~/.ssh/config` do not affect transfers.
- `SSH: Open Remote Terminal` intentionally omits `BatchMode=yes`, so password, key passphrase and host key prompts work interactively. It keeps forwarding settings but clears `RemoteCommand` so its initial directory command can run. It runs `ssh -t` in a Winc terminal tab; if the terminal module is not enabled, it reports an error instead of starting a session.
- Other OpenSSH options such as `ConnectTimeout`, `StrictHostKeyChecking` and `ProxyJump` can be set in `~/.ssh/config`, with `host` set to the corresponding `Host` alias. If a host key is unknown on first connection, connect once in Winc Remote SSH or with `ssh` first.

### Remote requirements

The remote side needs an SSH-accessible POSIX shell and these standard commands:

| Command | Purpose |
|---|---|
| POSIX shell (such as `sh`) | Runs commands over SSH; uses `if`, `\|`, `&&`, `\|\|`, variables and command substitution |
| `[` (`test`) | Checks whether a remote file or directory exists (`[ -f ... ]`, `[ -e ... ]`) |
| `stat` | Reads remote file modification time and permissions (GNU/BusyBox `stat -c`, or BSD/macOS `stat -f`) |
| `cat` | Reads remote file contents; receives uploaded data and writes the temporary file |
| `mkdir` | Creates missing remote directories before uploading (`mkdir -p`) |
| `chmod` | Preserves existing remote file permissions on the uploaded replacement |
| `mv` | Atomically replaces the target file with a temporary file when uploading |
| `touch` | Restores the local modification time on upload (prefers `touch -d @timestamp`, falls back to `TZ=UTC touch -t`) |
| `printf` | Prints status metadata and file contents (usually a shell builtin) |
| `echo` | Prints markers such as file missing (usually a shell builtin) |
| `tar` | Used only for directory downloads: `COPYFILE_DISABLE=1 tar -C <remote-dir> -cf - .` streams a tar archive (`COPYFILE_DISABLE` avoids macOS AppleDouble entries) |

`tar` is only needed for directory downloads; the other commands are used as needed by their corresponding operations.

### Transfer mechanics

- Single-file upload writes a remote temporary file, preserves the original file permissions, replaces the target with `mv`, and syncs mtime when possible. Failures show the error output of the remote command itself, not unrelated warnings from the remote login shell.
- Single-file download writes a local temporary file and atomically replaces the destination, preserving remote permissions and mtime when possible.
- Folder operations compare mtimes file by file; only missing or newer files are transferred, while files newer on the other side are kept and reported.
- Directory downloads (`Download Folder` and `Download Remote File…` with a path ending in `/`) stream a tar archive over one SSH connection, restore permissions and mtimes from tar, skip special entries such as symlinks, and count them.
- Diff copies are stored under `winc-ssh-sync-files/` in the system temporary directory. Files older than 7 days are cleaned up during later comparisons. Remote copies use the `REMOTE@` filename prefix (for example `REMOTE@app.ini`) so diff titles distinguish the two sides. With an empty `diffCommand`, `SSH: Diff Remote File` uses `winc -d`; if `winc` is unavailable, the downloaded copy is kept and its path shown. If `diffCommand` is configured but cannot start, the command reports an error. By default the remote copy is on the left and the local file on the right.
- When `debug` is on, `ssh` commands and results are printed with the `ssh-sync-files debug:` prefix; level `2` adds `ssh -v` for connection diagnostics. When `debugLogFile` is set, debug output and final error messages are appended to that file; successful results and the interactive terminal session are not written. Debug logs keep raw ssh stderr, including harmless remote shell startup warnings.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
