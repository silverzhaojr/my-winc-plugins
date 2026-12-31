# SSH Sync Files

English · [简体中文](README.zh-CN.md)

Winc declarative plugin: maps a **sparse mirror** of a local directory to a remote directory, uploads, downloads, syncs and compares files over SSH, and opens an interactive remote terminal. Typical use: keep only the remote config files you need locally, preserve the same relative paths as the remote directory, search and edit locally in Winc, then right-click to upload or compare with the remote side.

Transfers **do not rely on `scp`**, and the **remote side does not need an SFTP subsystem**. You need `ssh` (OpenSSH client) and `python3` available in `PATH` locally, and a remote POSIX shell reachable over SSH. The `winc` command-line tool is only needed by the default diff when `diffCommand` is left empty.

- Single-file operations use `ssh` plus standard remote shell commands (`cat`, `stat`, `mkdir`, `mv`, etc.);
- Directory downloads stream a tarball with remote `tar`;
- Plugin UI text and command output support Chinese / English and follow the Winc UI language (or system locale).

## Supported platforms

| Side | Supported systems |
|---|---|
| Local host | macOS and Linux |
| Remote host | Linux / OpenWrt with GNU or BusyBox tools, and macOS / BSD with BSD `stat` |

- **Winc 0.4.0 or later** is required.
- **Local Windows is not supported yet.** The plugin manifest declares only `macos` and `linux`, so its commands do not apply on local Windows.
- **Remote Windows is not supported.** The remote side must provide a POSIX shell and POSIX tools.
- **Commands run only in local Winc projects.** They use the plugin's local script and are unavailable in Winc Remote SSH or WSL projects; the plugin opens its own SSH connection instead.

## Remote requirements

The remote side needs an SSH-accessible POSIX shell and the following standard commands:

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

## Configuration

Create `.winc/ssh-sync-files.json` in the project root in either of these ways:

- Run `SSH: Create Sync Config` from the command palette. It copies the bundled example to `.winc/ssh-sync-files.json` in the current project and opens the new file in Winc; an existing configuration is never overwritten. It is intentionally not added to context menus so it does not clutter projects that do not use this plugin.
- Manually open **Settings → Plugins → Add Plugin → Open Plugins Folder**, open the `silverzhaojr.ssh-sync-files/` folder, and copy `ssh-sync-files.json.example` to `.winc/ssh-sync-files.json` in the project root. The default plugin folders are `~/Library/Application Support/winc/plugins/` on macOS and `${XDG_CONFIG_HOME:-~/.config}/winc/plugins/` on Linux.

The configuration file supports `//` and `/* */` comments and trailing commas. The example file is included when the plugin is installed or packed.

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
| `user` | Username; combined with `host` as `user@host`. Optional; when omitted, uses `User` from the ssh config or the default username |
| `port` | SSH port, optional; when omitted, uses `Port` from the ssh config (default 22) |
| `remote_path` | Root directory on the remote side, for example `/srv/app/config`; a trailing `/` is optional |
| `ssh_key_file` | SSH private key path, supports `~`; omit to use ssh-agent or `IdentityFile` from `~/.ssh/config` |
| `remote_time_offset_in_hours` | Optional; means "remote time = local time + value" in hours, decimals allowed (for example `5.5`), may be negative. For example, set `2` when the remote clock is 2 hours fast, or `-1` when 1 hour slow; omitted means 0. Used to convert mtimes for comparison/sync, added when writing remote mtimes on upload and subtracted when restoring local mtimes on download |
| `ignore_regexes` | Ignore rules, array of regexes; matched against paths relative to the project root prefixed with `/` (directories also end with `/`), for example `"/\\.git/"`, `"\\.bak$"`. Only filters folder commands and directory traversal; it does not block single-file commands on an explicitly opened file. Nothing is ignored by default; see `ssh-sync-files.json.example` for common rules |

Mapping rules: the configuration file's directory (the project root) maps to `remote_path`, and files correspond one-to-one by relative path. For example, if the project root is `~/app-config` containing `app.ini` and `database.ini`, setting `"remote_path": "/srv/app/config"` maps them to remote `/srv/app/config/app.ini` and `/srv/app/config/database.ini`.

The local directory may be a **sparse mirror**: only keep the files you use from the remote directory; you do not need to download the entire remote directory. Winc's project search only searches those local files.

File and folder commands pass `BatchMode=yes` to `ssh`, so they never hang on an interactive password prompt; use SSH keys, ssh-agent, or `~/.ssh/config` for them. They also pass `ClearAllForwardings=yes`, `RemoteCommand=none`, `ForwardAgent=no`, `ForwardX11=no` and `PermitLocalCommand=no`, so port forwarding, agent/X11 forwarding and `RemoteCommand`/`LocalCommand` settings in `~/.ssh/config` do not affect transfers. (`SSH: Open Remote Terminal` intentionally omits `BatchMode=yes`, so password, key passphrase and host key prompts work interactively; it keeps forwarding settings but clears `RemoteCommand` so its initial directory command can run.) Other SSH options (such as `ConnectTimeout`, `StrictHostKeyChecking`, `ProxyJump`) can be configured in `~/.ssh/config` as usual, with `host` set to the corresponding `Host` alias. If the host key is unknown on first connection, connect once in Winc's Remote SSH or log in with `ssh` first.

## Plugin settings

Configure these in Winc's plugin settings page. By default they apply to all projects; enable per-project settings on the settings page to override them for a project:

| Setting | Description |
|---|---|
| `diffCommand` | Optional external diff command, for example `meld {remote} {local}`; `{local}` is replaced with the local file path and `{remote}` with the downloaded remote copy path. Leave empty to use `winc -d` |
| `debug` | Debug log level: Off (default), Basic (1: logs `ssh` commands, exit codes, byte counts and stderr), Verbose (2: also adds `ssh -v`) |
| `debugLogFile` | Optional file path where debug output and error messages are appended; supports `~`; only used when `debug` is on. Leave empty to show debug output only in the terminal panel |

## Commands

Most commands appear in context menus and the command palette; some also have default keybindings, listed in the table below. No terminal command is needed, and no status bar button is added to avoid accidental uploads. Transfer and terminal commands run in Winc's terminal panel (the bottom panel by default) so command output stays visible and scrollable; the terminal tab stays open after the command exits, and if the terminal module is disabled, those commands fall back to background notifications. `SSH: Create Sync Config` runs in the background and opens the created file directly. Five commands show a native confirmation dialog before running. File commands act on the current file; folder commands act on the selected folder, or on the whole project when triggered on the project root (mapping the whole `remote_path`).

| Command | macOS | Linux | Action |
|---|---|---|---|
| SSH: Create Sync Config | — | — | Copy the bundled example to `.winc/ssh-sync-files.json` in the current local project and open it in Winc; an existing configuration is not overwritten |
| SSH: Upload File | Cmd+Ctrl+U, Cmd+Ctrl+F | Ctrl+Alt+U, Ctrl+Alt+F | Save, then upload the current file to the matching remote path |
| SSH: Download File | Cmd+Ctrl+U, Cmd+Ctrl+O | Ctrl+Alt+U, Ctrl+Alt+O | After confirmation, overwrite the current local file with the remote file |
| SSH: Sync File | Cmd+Ctrl+U, Cmd+Ctrl+B | Ctrl+Alt+U, Ctrl+Alt+B | Save, then after confirmation compare modification times; the newer side overwrites the older side |
| SSH: Diff Remote File | Cmd+Ctrl+U, Cmd+Ctrl+I | Ctrl+Alt+U, Ctrl+Alt+I | Download a remote copy to the cache and open a diff with `diffCommand` or `winc -d` |
| SSH: Open Remote Terminal | Cmd+Ctrl+U, Cmd+Ctrl+T | Ctrl+Alt+U, Ctrl+Alt+T | Open an interactive SSH terminal to the configured host in the terminal panel, using the same host, user, port and key settings |
| SSH: Download Remote File… | — | — | Enter a remote path (relative to `remote_path`, or an absolute path inside it), confirm, then download it into the matching local mirror position and open the file; a path ending with `/` downloads a directory (`./` means the whole `remote_path`), keeping newer local files; a single file does not overwrite an existing local file |
| SSH: Upload Folder | Cmd+Ctrl+U, Cmd+Ctrl+R | Ctrl+Alt+U, Ctrl+Alt+R | After confirmation, upload files in the selected folder (or project) that are missing remotely or newer locally; newer remote files are kept and other remote files are not deleted |
| SSH: Download Folder | Cmd+Ctrl+U, Cmd+Ctrl+E | Ctrl+Alt+U, Ctrl+Alt+E | After confirmation, download the remote directory corresponding to the selected folder with tar into the same local folder; locally missing or older files are written and newer local files are kept |

Notes:

- `Upload Folder` and `Download Folder` only act on the selected folder; when the project root is selected or triggered from the project menu, they act on the whole project root ↔ `remote_path`. Neither goes outside the selected subtree.
- Single-file upload first writes a remote temporary file, preserves the original file permissions, then `mv` replaces the target; mtimes are synced when possible.
- Single-file download writes a local temporary file and atomically replaces the destination, preserving remote permissions and mtime.
- Folder upload/download compare mtimes file by file: only missing or newer files are transferred, while files newer on the other side are kept and counted in the report; the skipped newer files are listed at the end (relative to the project root) so they can be handled individually if needed.
- `Download Folder` and `Download Remote File…` with a path ending in `/` stream a tar archive of the specified remote directory over one SSH connection: locally missing files or files older than the remote copy are written, newer local files are kept; permissions and mtimes are restored from tar; special entries such as symlinks are skipped and counted.
- `ignore_regexes` matches paths relative to the project root (prefixed with `/`, directories also suffixed with `/`), not local absolute paths or remote absolute paths. It only applies to folder commands and directory downloads: ignored files are skipped during folder traversal, and ignored folders cannot be used as targets of folder commands. Single-file commands are not blocked—for example, if you explicitly open `.git/config`, you can still upload, download, sync or compare it. Nothing is ignored by default; the example config lists common rules for `.git/`, `.winc/`, VCS, Python caches, temporary files and system files, to add or remove as needed.
- With `remote_time_offset_in_hours`, mtimes are converted using "remote time = local time + offset": positive when the remote clock is fast, negative when slow. Used to decide newer/older for compare and sync, added when writing remote mtime on upload, subtracted when restoring local mtime on download.
- `SSH: Diff Remote File` uses the external tool when plugin setting `diffCommand` is configured (`{local}` is the local file, `{remote}` the remote temporary file); otherwise it relies on the `winc` command-line tool. By default the diff opens with the remote copy on the left and the local file on the right. Remote copies are kept under `winc-ssh-sync-files/` in the system temporary directory, and comparison files older than 7 days are cleaned up on later comparisons. The remote copy is prefixed with `REMOTE@` (for example `REMOTE@app.ini`) so diff titles distinguish it from the local file. If `diffCommand` is empty and the `winc` command is not available, the remote copy is kept and its path shown; if `diffCommand` is configured but cannot be started, the command reports an error.
- `SSH: Open Remote Terminal` opens a Winc terminal tab with an interactive `ssh -t` session to `host` (using `user`, `port` and `ssh_key_file`; omitted values fall back to OpenSSH config/defaults). Unlike file commands, it does not pass `BatchMode=yes`, so password, key passphrase and host key prompts work normally. It starts the normal login shell in `remote_path` (if that directory does not exist or cannot be entered, it silently falls back to the home directory). When debug logging is on, the `ssh` command line is logged, but the interactive session itself is not captured. If Winc's terminal module is disabled, the command reports that the terminal panel is required instead of starting a session. It is available from the file, editor, tab, folder and project context menus, and from the command palette.
- When plugin setting `debug` is on, `ssh` commands and results are printed in output with the `ssh-sync-files debug:` prefix; level `2` adds `-v` to `ssh` for detailed connection logs. When `debugLogFile` is configured, debug output and final error messages are appended to the log file; successful results are not written.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
