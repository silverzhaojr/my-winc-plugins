#!/usr/bin/env python3
"""SSH Sync Files for Winc: mirror a sparse local subset of a remote directory.

Reads .winc/ssh-sync-files.json in the project root. Transfers use ssh and
POSIX shell commands, plus remote tar for downloading a directory.
"""
import hashlib
import io
import json
import math
import os
import posixpath
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time


CONFIG_FILE = ".winc/ssh-sync-files.json"
PLUGIN_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCALES_DIR = os.path.join(PLUGIN_DIR, "locales")


def skip_jsonc_trivia(text, i):
    """Skip whitespace and // or /* */ comments starting at i."""
    n = len(text)
    while i < n:
        if text[i] in " \t\r\n":
            i += 1
        elif text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                return n
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                line = text.count("\n", 0, i) + 1
                column = i - text.rfind("\n", 0, i)
                raise ValueError(
                    "unterminated block comment at line %d column %d" % (line, column)
                )
            i = j + 2
        else:
            break
    return i


def strip_jsonc(text):
    """Replace comments outside strings and trailing commas with spaces.

    Output has the same length as input and keeps every newline, so offsets
    and line/column numbers reported by json.loads match the original text.
    """
    out = []
    i = 0
    n = len(text)
    in_string = False
    escaped = False
    while i < n:
        c = text[i]
        blank_end = None
        if in_string:
            if escaped:
                escaped = False
            elif c == "\\":
                escaped = True
            elif c == '"':
                in_string = False
        elif c == '"':
            in_string = True
        elif c == "\ufeff" and i == 0:
            # Replace a leading BOM with a space to keep offsets unchanged.
            c = " "
        elif c == "/":
            j = skip_jsonc_trivia(text, i)
            if j > i:
                blank_end = j
        elif c == ",":
            j = skip_jsonc_trivia(text, i + 1)
            if j < n and text[j] in "}]":
                blank_end = j
        if blank_end is not None:
            out.append("".join(ch if ch in "\r\n" else " " for ch in text[i:blank_end]))
            i = blank_end
        else:
            out.append(c)
            i += 1
    return "".join(out)


def language_from_tag(value):
    tag = str(value or "").strip().lower().replace("_", "-")
    if not tag or tag in ("auto", "c", "posix"):
        return None
    if tag.startswith("zh") or tag.startswith("yue"):
        return "zh-CN"
    if tag.startswith("en"):
        return "en-US"
    return None


def config_language():
    home = os.path.expanduser("~")
    if sys.platform == "darwin":
        base = os.path.join(home, "Library", "Application Support")
    elif os.name == "nt":
        base = os.environ.get("APPDATA") or os.path.join(home, "AppData", "Roaming")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(home, ".config")
    path = os.path.join(base, "winc", "config.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.loads(strip_jsonc(f.read()))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return language_from_tag(data.get("language"))


def detect_language():
    language = config_language()
    if language:
        return language
    for key in ("WINC_LOCALE", "LC_ALL", "LC_MESSAGES", "LANG"):
        language = language_from_tag(os.environ.get(key))
        if language:
            return language
    return "en-US"


def load_messages():
    messages = {}
    for language in ("en-US", detect_language()):
        path = os.path.join(LOCALES_DIR, language + ".json")
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            messages.update({k: v for k, v in data.items() if isinstance(v, str)})
    return messages


MESSAGES = load_messages()


def t(key, **values):
    text = MESSAGES.get(key, key)
    try:
        return text.format(**values)
    except (KeyError, ValueError):
        return text


DEBUG_LEVELS = {"": 0, "0": 0, "1": 1, "2": 2}


class Logger:
    def __init__(self):
        raw = os.environ.get("SSH_SYNC_FILES_DEBUG", "").strip()
        self.invalid_debug = raw if raw not in DEBUG_LEVELS else None
        self.level = DEBUG_LEVELS.get(raw, 0)
        path = os.environ.get("SSH_SYNC_FILES_DEBUG_LOG_FILE", "").strip()
        self.path = os.path.expanduser(path) if path else ""

    def write_file(self, text):
        if not self.path:
            return None
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(time.strftime("[%Y-%m-%d %H:%M:%S] ") + text + "\n")
            return None
        except OSError as e:
            return e

    def debug(self, message):
        if self.level <= 0:
            return
        text = str(message)
        for line in text.splitlines() or [""]:
            print("ssh-sync-files debug: " + line)
        error = self.write_file(text)
        if error is not None:
            print(t("script.debug.log_failed", path=self.path, error=error))
            self.path = ""

    def error(self, message):
        if self.level <= 0 or not self.path:
            return
        if self.write_file(str(message)) is not None:
            self.path = ""


LOGGER = Logger()


def fail(message):
    print(message)
    LOGGER.error(message)
    raise SystemExit(1)


def detail_text(value):
    return t("script.detail", detail=value) if value else ""


def format_command(args):
    return " ".join(shlex.quote(str(arg)) for arg in args)


class RemoteMissing(Exception):
    pass


class Config:
    def __init__(self, root):
        self.target = os.path.realpath(root)
        self.path = os.path.join(self.target, CONFIG_FILE)
        if not os.path.isfile(self.path):
            fail(t("script.config.missing"))
        try:
            with open(self.path, encoding="utf-8") as f:
                raw = json.loads(strip_jsonc(f.read()))
        except (OSError, ValueError) as e:
            fail(t("script.config.read", error=e))
        if not isinstance(raw, dict):
            fail(t("script.config.not_object"))

        host = str(raw.get("host") or "").strip()
        user = str(raw.get("user") or "").strip()
        if not host:
            fail(t("script.config.missing_host"))
        self.host = (user + "@" + host) if user else host

        port = raw.get("port")
        if port in (None, ""):
            self.port = None
        else:
            try:
                self.port = int(port)
            except (TypeError, ValueError):
                fail(t("script.config.invalid_port", port=port))
            if not 1 <= self.port <= 65535:
                fail(t("script.config.invalid_port", port=self.port))

        key = str(raw.get("ssh_key_file") or "").strip()
        self.key = os.path.expanduser(key) if key else ""

        remote = str(raw.get("remote_path") or "").strip()
        if not remote:
            fail(t("script.config.missing_remote_path"))
        self.remote = remote.rstrip("/") or "/"

        offset = raw.get("remote_time_offset_in_hours")
        if offset in (None, ""):
            self.remote_offset = 0
        else:
            try:
                hours = float(offset)
            except (TypeError, ValueError):
                fail(t("script.config.invalid_time_offset", value=offset))
            if not math.isfinite(hours):
                fail(t("script.config.invalid_time_offset", value=offset))
            self.remote_offset = int(round(hours * 3600))

        if LOGGER.invalid_debug is not None:
            fail(t("script.config.invalid_debug", value=LOGGER.invalid_debug))

        diff = os.environ.get("SSH_SYNC_FILES_DIFF_COMMAND", "")
        if not diff.strip():
            self.diff_command = []
        else:
            try:
                self.diff_command = shlex.split(diff)
            except ValueError as e:
                fail(t("script.config.invalid_diff_command", value=diff, error=e))

        pats = raw.get("ignore_regexes") or []
        if not isinstance(pats, list):
            pats = []
        self._compiled = []
        for p in pats:
            if not isinstance(p, str):
                continue
            try:
                self._compiled.append(re.compile(p))
            except re.error as e:
                message = t("script.invalid_regex", pattern=repr(p), error=e)
                sys.stderr.write(message + "\n")
                LOGGER.error(message)

    def ignored(self, rel, is_dir=False):
        rel = rel.replace("\\", "/").replace(os.sep, "/").strip("/")
        if not rel:
            return False
        probe = "/" + rel + ("/" if is_dir else "")
        return any(r.search(probe) for r in self._compiled)


def ssh_cmd(cfg, remote_command):
    command = ["ssh", "-T"]
    if LOGGER.level >= 2:
        command.append("-v")
    if cfg.port is not None:
        command += ["-p", str(cfg.port)]
    command += [
        "-o", "BatchMode=yes",
        "-o", "ClearAllForwardings=yes",
        "-o", "RemoteCommand=none",
        "-o", "ForwardAgent=no",
        "-o", "ForwardX11=no",
        "-o", "PermitLocalCommand=no",
    ]
    if cfg.key:
        command += ["-i", cfg.key]
    command += [cfg.host, remote_command]
    return command


def ssh_run(cfg, remote_command, data=None, stdin_file=None):
    command = ssh_cmd(cfg, remote_command)
    LOGGER.debug(format_command(command))
    if LOGGER.level >= 2:
        if data is not None:
            LOGGER.debug("stdin: %d bytes" % len(data))
        elif stdin_file is not None:
            try:
                size = os.fstat(stdin_file.fileno()).st_size
                LOGGER.debug("stdin: %d bytes" % size)
            except OSError:
                pass
    try:
        if stdin_file is not None:
            proc = subprocess.run(
                command,
                stdin=stdin_file,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
        else:
            proc = subprocess.run(
                command,
                input=data,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
    except FileNotFoundError:
        fail(t("script.ssh.missing"))
    except OSError as e:
        fail(t("script.ssh.start_failed", error=e))
    LOGGER.debug(
        "exit %d, stdout %d bytes, stderr %d bytes"
        % (
            proc.returncode,
            len(proc.stdout or b""),
            len(proc.stderr or b""),
        )
    )
    if proc.stderr:
        LOGGER.debug("stderr:\n" + proc.stderr.decode("utf-8", "replace").strip())
    return proc


def error_text(proc):
    raw = proc.stderr or b""
    if not raw:
        raw = proc.stdout or b""
    return raw.decode("utf-8", "replace").strip()


def join_remote(cfg, rel):
    rel = rel.replace("\\", "/").lstrip("/")
    return posixpath.join(cfg.remote, rel)


def local_path(cfg, rel):
    path = os.path.abspath(os.path.join(cfg.target, *rel.split("/")))
    try:
        if os.path.commonpath([path, cfg.target]) != cfg.target:
            fail(t("script.path.outside", path=rel))
    except ValueError:
        fail(t("script.path.outside", path=rel))
    return path


def ensure_local_dir(cfg, rel_dir):
    if not rel_dir:
        return
    current = cfg.target
    for part in rel_dir.split("/"):
        if not part or part == ".":
            continue
        current = os.path.join(current, part)
        if not os.path.isdir(current):
            os.mkdir(current)


def relative_path(cfg, local):
    path = os.path.realpath(local)
    rel = os.path.relpath(path, cfg.target)
    if rel == ".." or rel.startswith(".." + os.sep):
        fail(t("script.path.outside", path=path))
    return rel.replace(os.sep, "/")


def folder_relative(cfg, local):
    path = os.path.realpath(os.path.abspath(local))
    try:
        inside = os.path.commonpath([path, cfg.target]) == cfg.target
    except ValueError:
        inside = False
    if not inside:
        fail(t("script.path.outside", path=local))
    rel = os.path.relpath(path, cfg.target).replace(os.sep, "/")
    if rel == ".":
        return ""
    if cfg.ignored(rel, is_dir=True):
        fail(t("script.folder.ignored", path=rel))
    return rel


def normalize_remote_path(cfg, value, allow_root=False):
    text = value.strip().replace("\\", "/")
    if not text or (allow_root and text in (".", "./")):
        if allow_root:
            return ""
        fail(t("script.remote.empty_path"))
    root = cfg.remote
    if text.startswith("/"):
        if root != "/":
            if text == root:
                if allow_root:
                    return ""
                fail(t("script.remote.root_is_dir", path=root))
            if not text.startswith(root + "/"):
                fail(t("script.remote.outside_root", path=root))
            text = text[len(root) + 1:]
        else:
            text = text.lstrip("/")
    rel = posixpath.normpath(text)
    if rel in ("", "."):
        if allow_root:
            return ""
        fail(t("script.remote.invalid_path", path=value.strip()))
    if rel == ".." or rel.startswith("../") or rel.startswith("/"):
        fail(t("script.remote.invalid_path", path=value.strip()))
    return rel


def fetch_remote(cfg, remote):
    """Return (bytes, mtime or None, mode or None) from one ssh connection."""
    q = shlex.quote(remote)
    command = (
        "if [ ! -f %s ]; then exit 44; fi; "
        "meta=$(stat -c '%%Y %%a' %s 2>/dev/null || "
        "stat -f '%%m %%Lp' %s 2>/dev/null || echo '0 0'); "
        "printf '%%s\\n' \"$meta\"; "
        "cat -- %s"
    ) % (q, q, q, q)
    proc = ssh_run(cfg, command)
    if proc.returncode == 44:
        raise RemoteMissing(remote)
    if proc.returncode != 0:
        fail(t("script.download.failed", path=remote, detail=detail_text(error_text(proc))))
    line, sep, data = proc.stdout.partition(b"\n")
    if not sep:
        fail(t("script.download.invalid_data"))
    fields = line.decode("ascii", "ignore").split()
    mtime = None
    mode = None
    if fields and fields[0].isdigit():
        value = int(fields[0])
        if value > 0:
            mtime = value - cfg.remote_offset
    if len(fields) > 1 and fields[1].isdigit():
        try:
            parsed = int(fields[1], 8) & 0o777
            if parsed:
                mode = parsed
        except ValueError:
            pass
    return data, mtime, mode


def write_local_stream(cfg, rel, source, mtime=None, mode=None):
    dest = local_path(cfg, rel)
    existing_mode = None
    try:
        existing_mode = stat.S_IMODE(os.stat(dest).st_mode)
    except OSError:
        pass
    tmp = dest + ".winc-tmp"
    try:
        ensure_local_dir(cfg, posixpath.dirname(rel))
        with open(tmp, "wb") as f:
            shutil.copyfileobj(source, f, 64 * 1024)
        chosen = mode if mode is not None else existing_mode
        if chosen is not None:
            try:
                os.chmod(tmp, chosen)
            except OSError:
                pass
        os.replace(tmp, dest)
    except OSError as e:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        fail(t("script.local.write_failed", error=e))
    if mtime:
        try:
            os.utime(dest, (mtime, mtime))
        except OSError:
            pass
    return dest


def write_local(cfg, rel, data, mtime=None, mode=None):
    return write_local_stream(cfg, rel, io.BytesIO(data), mtime=mtime, mode=mode)


def upload_file(cfg, local, remote):
    if not os.path.isfile(local):
        fail(t("script.local.file_missing", path=local))
    try:
        source = open(local, "rb")
    except OSError as e:
        fail(t("script.local.read_failed", error=e))
    with source:
        try:
            mtime = int(os.fstat(source.fileno()).st_mtime)
        except OSError:
            mtime = 0
        q = shlex.quote(remote)
        directory = shlex.quote(posixpath.dirname(remote) or "/")
        remote_time = mtime + cfg.remote_offset if mtime else 0
        stamp = (
            time.strftime("%Y%m%d%H%M.%S", time.gmtime(remote_time))
            if remote_time
            else ""
        )
        touch = ":"
        if remote_time:
            touch = (
                "touch -d @{mtime} {target} 2>/dev/null || "
                "TZ=UTC touch -t {stamp} {target} 2>/dev/null || true"
            ).format(mtime=remote_time, stamp=stamp, target=q)
        command = (
            "{{ mkdir -p {directory} || exit 1; "
            "mode=$(stat -c %a {target} 2>/dev/null || "
            "stat -f %Lp {target} 2>/dev/null || true); "
            "tmp={target}.winc-tmp.$$; "
            "cat > \"$tmp\" || exit 1; "
            "if [ -n \"$mode\" ]; then chmod \"$mode\" \"$tmp\" 2>/dev/null || true; fi; "
            "mv \"$tmp\" {target} || exit 1; "
            "{touch}; }} 2>&1"
        ).format(
            directory=directory,
            target=q,
            touch=touch,
        )
        proc = ssh_run(cfg, command, stdin_file=source)
    if proc.returncode != 0:
        raw = proc.stdout or proc.stderr or b""
        detail = raw.decode("utf-8", "replace").strip()
        fail(t("script.upload.failed", path=remote, detail=detail_text(detail)))


def remote_mtime(cfg, remote):
    q = shlex.quote(remote)
    command = (
        "if [ -e {target} ]; then "
        "stat -c %Y {target} 2>/dev/null || "
        "stat -f %m {target} 2>/dev/null || true; "
        "else echo MISSING; fi"
    ).format(target=q)
    proc = ssh_run(cfg, command)
    if proc.returncode != 0:
        fail(t("script.remote.status_failed", path=remote, detail=detail_text(error_text(proc))))
    raw = proc.stdout.decode("utf-8", "replace").strip()
    if raw == "MISSING":
        return None
    if raw.isdigit():
        return int(raw) - cfg.remote_offset
    fail(t("script.remote.mtime_failed", path=remote))


def list_local_files(cfg, start=""):
    base = local_path(cfg, start) if start else cfg.target
    files = []
    for dirpath, dirnames, filenames in os.walk(base):
        rel_dir = os.path.relpath(dirpath, cfg.target)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        kept = []
        for name in dirnames:
            rel = (rel_dir + "/" + name).lstrip("/")
            if not cfg.ignored(rel, is_dir=True):
                kept.append(name)
        dirnames[:] = kept
        for name in filenames:
            rel = (rel_dir + "/" + name).lstrip("/")
            if not cfg.ignored(rel):
                files.append(rel)
    return sorted(files)


def winc_cli():
    return shutil.which("winc")


def run_winc(args):
    winc = winc_cli()
    if not winc:
        return False
    try:
        subprocess.run(
            [winc] + args,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=30,
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def start_diff_command(cfg, local, cached):
    args = [
        re.sub(
            r"\{local\}|\{remote\}",
            lambda match: local if match.group(0) == "{local}" else cached,
            arg,
        )
        for arg in cfg.diff_command
    ]
    LOGGER.debug("diff " + format_command(args))
    options = {
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if os.name == "nt":
        options["creationflags"] = getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(
            subprocess, "CREATE_NEW_PROCESS_GROUP", 0
        )
    else:
        options["start_new_session"] = True
    try:
        proc = subprocess.Popen(args, **options)
    except OSError as e:
        fail(t("script.compare.diff_command_failed", command=cfg.diff_command[0], error=e))
    if LOGGER.level >= 2:
        LOGGER.debug("diff pid %d" % proc.pid)
    return True


def cmd_upload_file(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="upload-file"))
    local = os.path.realpath(local)
    rel = relative_path(cfg, local)
    remote = join_remote(cfg, rel)
    upload_file(cfg, local, remote)
    print(t("script.uploaded", local=local, remote=remote))


def cmd_download_file(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="download-file"))
    local = os.path.realpath(local)
    rel = relative_path(cfg, local)
    remote = join_remote(cfg, rel)
    try:
        data, mtime, mode = fetch_remote(cfg, remote)
    except RemoteMissing:
        fail(t("script.remote.file_missing", path=remote))
    dest = write_local(cfg, rel, data, mtime=mtime, mode=mode)
    print(t("script.downloaded", remote=remote, local=dest))


def cmd_sync_file(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="sync-file"))
    local = os.path.realpath(local)
    if not os.path.isfile(local):
        fail(t("script.local.file_missing", path=local))
    rel = relative_path(cfg, local)
    remote = join_remote(cfg, rel)
    local_mtime = int(os.path.getmtime(local))
    remote_time = remote_mtime(cfg, remote)
    if remote_time is None:
        upload_file(cfg, local, remote)
        print(t("script.sync.remote_missing_uploaded", local=local, remote=remote))
        return
    if local_mtime > remote_time:
        upload_file(cfg, local, remote)
        print(t("script.sync.local_newer", local=local, remote=remote))
    elif remote_time > local_mtime:
        try:
            data, mtime, mode = fetch_remote(cfg, remote)
        except RemoteMissing:
            upload_file(cfg, local, remote)
            print(t("script.sync.remote_missing_uploaded", local=local, remote=remote))
            return
        dest = write_local(cfg, rel, data, mtime=mtime or remote_time, mode=mode)
        print(t("script.sync.remote_newer", remote=remote, local=dest))
    else:
        print(t("script.sync.same"))


COMPARE_CACHE_MAX_AGE = 7 * 24 * 60 * 60


def compare_cache_root():
    return os.path.join(tempfile.gettempdir(), "winc-ssh-sync-files")


def remote_copy_filename(name):
    # Keep the original name and extension for syntax highlighting, but prefix
    # a marker so Winc's diff tab title shows which side is the remote copy.
    return "REMOTE@" + name


def compare_cache_path(cfg, rel):
    root = compare_cache_root()
    # Keep projects with the same relative file names from sharing a cache slot.
    slot = re.sub(r"[^A-Za-z0-9_.-]", "_", cfg.host + "_" + os.path.basename(cfg.target))
    digest = hashlib.sha1(cfg.target.encode("utf-8")).hexdigest()[:12]
    parts = rel.split("/")
    parts[-1] = remote_copy_filename(parts[-1])
    return os.path.join(root, slot + "_" + digest, *parts)


def cleanup_compare_cache():
    root = compare_cache_root()
    cutoff = time.time() - COMPARE_CACHE_MAX_AGE
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                if os.path.islink(path) or os.path.getmtime(path) >= cutoff:
                    continue
                os.unlink(path)
            except OSError:
                pass
        for name in dirnames:
            path = os.path.join(dirpath, name)
            try:
                if not os.path.islink(path):
                    os.rmdir(path)
            except OSError:
                pass


def cmd_compare_file(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="compare-file"))
    local = os.path.realpath(local)
    rel = relative_path(cfg, local)
    remote = join_remote(cfg, rel)
    try:
        data, mtime, mode = fetch_remote(cfg, remote)
    except RemoteMissing:
        fail(t("script.compare.missing", path=remote))
    cached = compare_cache_path(cfg, rel)
    os.makedirs(os.path.dirname(cached), exist_ok=True)
    tmp = cached + ".winc-tmp"
    try:
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, cached)
    except OSError as e:
        fail(t("script.compare.cache_failed", error=e))
    cleanup_compare_cache()
    if cfg.diff_command:
        start_diff_command(cfg, local, cached)
        print(t("script.compare.opened_external", local=local, remote=remote))
    elif run_winc(["-d", cached, local]):
        print(t("script.compare.opened", local=local, remote=remote))
    else:
        print(t("script.compare.no_winc", path=cached))


def cmd_open_terminal(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="open-terminal"))
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        fail(t("script.terminal.no_tty"))
    if not shutil.which("ssh"):
        fail(t("script.ssh.missing"))
    target = cfg.remote
    remote_command = (
        "cd -- " + shlex.quote(target) + " 2>/dev/null || cd; "
        'exec "${SHELL:-/bin/sh}" -l'
    )
    command = ["ssh", "-t", "-o", "RemoteCommand=none"]
    if LOGGER.level >= 2:
        command.append("-v")
    if cfg.port is not None:
        command += ["-p", str(cfg.port)]
    if cfg.key:
        command += ["-i", cfg.key]
    command += [cfg.host, remote_command]
    LOGGER.debug(format_command(command))
    print(t("script.terminal.connecting", host=cfg.host, path=cfg.remote))
    sys.stdout.flush()
    try:
        os.execvp("ssh", command)
    except FileNotFoundError:
        fail(t("script.ssh.missing"))
    except OSError as e:
        fail(t("script.ssh.start_failed", error=e))


def cmd_download_remote(cfg, local, extra):
    if extra.strip().replace("\\", "/").endswith("/"):
        rel_dir = normalize_remote_path(cfg, extra, allow_root=True)
        remote_dir = join_remote(cfg, rel_dir) if rel_dir else cfg.remote
        download_remote_dir(cfg, rel_dir, remote_dir)
        return
    rel = normalize_remote_path(cfg, extra)
    dest = local_path(cfg, rel)
    if os.path.exists(dest):
        fail(t("script.download_remote.exists", path=dest))
    remote = join_remote(cfg, rel)
    try:
        data, mtime, mode = fetch_remote(cfg, remote)
    except RemoteMissing:
        fail(t("script.remote.file_missing", path=remote))
    dest = write_local(cfg, rel, data, mtime=mtime, mode=mode)
    print(t("script.downloaded", remote=remote, local=dest))
    if not run_winc([dest]):
        print(t("script.download_remote.no_winc", path=dest))


def download_remote_dir(cfg, rel_dir, remote_dir):
    command = "COPYFILE_DISABLE=1 tar -C %s -cf - ." % shlex.quote(remote_dir)
    args = ssh_cmd(cfg, command)
    LOGGER.debug(format_command(args))
    try:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except FileNotFoundError:
        fail(t("script.ssh.missing"))
    except OSError as e:
        fail(t("script.ssh.start_failed", error=e))
    downloaded = 0
    updated = 0
    kept = 0
    special = 0
    local_newer_files = []
    tar_error = None
    try:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
            for member in archive:
                name = member.name.replace("\\", "/")
                if name.startswith("./"):
                    name = name[2:]
                name = name.rstrip("/")
                if not name or name == ".":
                    continue
                rel_member = posixpath.normpath(name)
                if (
                    rel_member in ("", ".", "..")
                    or rel_member.startswith("../")
                    or rel_member.startswith("/")
                ):
                    continue
                rel = (rel_dir + "/" + rel_member) if rel_dir else rel_member
                if cfg.ignored(rel, member.isdir()):
                    continue
                dest = local_path(cfg, rel)
                if member.isdir():
                    ensure_local_dir(cfg, rel)
                    continue
                if not member.isfile():
                    special += 1
                    LOGGER.debug("skip special entry: " + rel)
                    continue
                remote_mtime_value = int(member.mtime or 0)
                if remote_mtime_value:
                    remote_mtime_value -= cfg.remote_offset
                exists = os.path.exists(dest)
                if exists:
                    try:
                        local_time = int(os.path.getmtime(dest))
                    except OSError:
                        local_time = None
                    if (
                        local_time is not None
                        and remote_mtime_value
                        and local_time >= remote_mtime_value
                    ):
                        kept += 1
                        if local_time > remote_mtime_value:
                            local_newer_files.append(rel)
                            LOGGER.debug("skip local newer: " + rel)
                        else:
                            LOGGER.debug("skip local same: " + rel)
                        continue
                source = archive.extractfile(member)
                if source is None:
                    special += 1
                    LOGGER.debug("skip special entry: " + rel)
                    continue
                mode = (member.mode & 0o777) or None
                write_local_stream(
                    cfg,
                    rel,
                    source,
                    mtime=remote_mtime_value or None,
                    mode=mode,
                )
                if exists:
                    updated += 1
                else:
                    downloaded += 1
    except (tarfile.TarError, OSError) as e:
        tar_error = e
    finally:
        try:
            proc.stdout.close()
        except OSError:
            pass
    try:
        stderr_data = proc.stderr.read()
    except OSError:
        stderr_data = b""
    try:
        proc.stderr.close()
    except OSError:
        pass
    code = proc.wait()
    LOGGER.debug("exit %d, downloaded %d, updated %d" % (code, downloaded, updated))
    if stderr_data:
        LOGGER.debug("stderr:\n" + stderr_data.decode("utf-8", "replace").strip())
    if code != 0:
        detail = stderr_data.decode("utf-8", "replace").strip()
        fail(t("script.download_dir.failed", path=remote_dir, detail=detail_text(detail)))
    if tar_error is not None:
        fail(t("script.download_dir.invalid_archive", error=tar_error))
    print(
        t(
            "script.download_dir.done",
            path=remote_dir,
            downloaded=downloaded,
            updated=updated,
            kept=kept,
            special=special,
        )
    )
    if local_newer_files:
        print(t("script.download_dir.local_newer_list"))
        for rel in sorted(local_newer_files):
            print("  " + rel)


def cmd_upload_dir(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="upload-dir"))
    rel_dir = folder_relative(cfg, local)
    base = local_path(cfg, rel_dir) if rel_dir else cfg.target
    if not os.path.isdir(base):
        fail(t("script.folder.missing", path=local))
    files = list_local_files(cfg, rel_dir)
    remote_dir = join_remote(cfg, rel_dir) if rel_dir else cfg.remote
    if not files:
        print(t("script.upload_dir.empty", path=remote_dir))
        return
    uploaded_new = 0
    uploaded_updated = 0
    same = 0
    remote_newer = 0
    remote_newer_files = []
    for rel in files:
        local_file = local_path(cfg, rel)
        remote = join_remote(cfg, rel)
        try:
            local_mtime = int(os.path.getmtime(local_file))
        except OSError:
            local_mtime = 0
        remote_time = remote_mtime(cfg, remote)
        if remote_time is None:
            upload_file(cfg, local_file, remote)
            uploaded_new += 1
        elif local_mtime > remote_time:
            upload_file(cfg, local_file, remote)
            uploaded_updated += 1
        elif remote_time > local_mtime:
            remote_newer += 1
            remote_newer_files.append(rel)
            LOGGER.debug("skip remote newer: " + rel)
        else:
            same += 1
            LOGGER.debug("skip unchanged: " + rel)
    print(
        t(
            "script.upload_dir.done",
            new=uploaded_new,
            updated=uploaded_updated,
            same=same,
            remote_newer=remote_newer,
            path=remote_dir,
        )
    )
    if remote_newer_files:
        print(t("script.upload_dir.remote_newer_list"))
        for rel in sorted(remote_newer_files):
            print("  " + rel)


def cmd_download_dir(cfg, local, extra):
    if extra:
        fail(t("script.extra_unexpected", action="download-dir"))
    rel_dir = folder_relative(cfg, local)
    remote_dir = join_remote(cfg, rel_dir) if rel_dir else cfg.remote
    download_remote_dir(cfg, rel_dir, remote_dir)


def cmd_create_config(root, template):
    target = os.path.join(os.path.realpath(root), CONFIG_FILE)
    if os.path.exists(target):
        fail(t("script.create_config.exists", path=target))
    if not template:
        template = os.path.join(PLUGIN_DIR, "ssh-sync-files.json.example")
    try:
        with open(template, encoding="utf-8", newline="") as f:
            example = f.read()
    except OSError as e:
        if not os.path.exists(template):
            fail(t("script.create_config.template_missing", path=template))
        fail(t("script.create_config.read_failed", error=e))
    try:
        os.makedirs(os.path.dirname(target), exist_ok=True)
    except OSError as e:
        fail(t("script.create_config.write_failed", path=target, error=e))
    created = False
    try:
        with open(target, "x", encoding="utf-8", newline="") as f:
            created = True
            f.write(example)
    except FileExistsError:
        fail(t("script.create_config.exists", path=target))
    except OSError as e:
        if created:
            try:
                os.unlink(target)
            except OSError:
                pass
        fail(t("script.create_config.write_failed", path=target, error=e))
    print(t("script.create_config.done", path=target))


def main():
    if len(sys.argv) < 4:
        fail(t("script.usage"))
    action = sys.argv[1]
    local = sys.argv[2]
    root = sys.argv[3]
    extra = sys.argv[4] if len(sys.argv) > 4 else ""
    if not os.path.isdir(root):
        fail(t("script.bad_root", path=root))
    if action == "create-config":
        cmd_create_config(root, extra)
        return
    cfg = Config(root)

    actions = {
        "upload-file": cmd_upload_file,
        "download-file": cmd_download_file,
        "sync-file": cmd_sync_file,
        "compare-file": cmd_compare_file,
        "open-terminal": cmd_open_terminal,
        "download-remote": cmd_download_remote,
        "download-dir": cmd_download_dir,
        "upload-dir": cmd_upload_dir,
    }
    handler = actions.get(action)
    if handler is None:
        fail(t("script.unknown_action", action=action))
    handler(cfg, local, extra)


if __name__ == "__main__":
    main()
