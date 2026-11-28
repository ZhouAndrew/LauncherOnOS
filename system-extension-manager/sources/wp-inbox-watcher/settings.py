#!/usr/bin/python3
"""Per-user settings and login launcher for the packaged inbox watcher."""
import argparse
from contextlib import contextmanager, redirect_stderr, redirect_stdout
import fcntl
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlsplit

from wp_inbox_watcher import build_parser as watcher_parser, main as watch

NAME = "WordPress Inbox Watcher"
PROGRAM = "/usr/bin/wp-inbox-watcher"
DESKTOP_NAME = "wp-inbox-watcher.desktop"
LEGACY_NAMES = {"wp_inbox_watcher.py", "wp_inbox_watcher_fixed.py"}
LOCK_NAME = ".wpi-managed.lock"
AUTOSTART = (
    "[Desktop Entry]\nType=Application\nName=WordPress Inbox Watcher\n"
    f"Exec={PROGRAM} --autostart\nTryExec={PROGRAM}\nTerminal=false\n"
)


def config_home():
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def settings_path():
    return config_home() / "wp-inbox-watcher/settings.json"


def startup_path():
    return config_home() / "autostart" / DESKTOP_NAME


def state_log():
    base = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state")
    return base / "wp-inbox-watcher/startup.log"


def atomic_write(path, content):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8",
                                     dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


def read_settings():
    path = settings_path()
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def startup_lines():
    try:
        return startup_path().read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return []


def manages_startup(lines):
    return f"Exec={PROGRAM} --autostart" in lines and f"TryExec={PROGRAM}" in lines


def startup_active(lines):
    disabled = {"hidden=true", "x-gnome-autostart-enabled=false", "x-mate-autostart-enabled=false"}
    return not any(line.strip().casefold() in disabled for line in lines)


def startup_enabled():
    lines = startup_lines()
    return manages_startup(lines) and startup_active(lines)


def legacy_startup():
    for item in startup_path().parent.glob("*.desktop"):
        if item.name == DESKTOP_NAME:
            continue
        try:
            lines = item.read_text(encoding="utf-8").splitlines()
        except (OSError, UnicodeError):
            continue
        if not startup_active(lines):
            continue
        if any(line.startswith("Exec=") and any(name in line for name in LEGACY_NAMES)
               for line in lines):
            return item
    return None


def legacy_processes(inbox):
    matches, unknown = [], []
    for entry in Path("/proc").iterdir():
        if not entry.name.isdecimal() or int(entry.name) == os.getpid():
            continue
        try:
            if entry.stat().st_uid != os.getuid():
                continue
            if not (entry / "exe").readlink().name.startswith(("python", "pypy")):
                continue
            argv = (entry / "cmdline").read_bytes().decode(errors="surrogateescape").split("\0")
            for index, arg in enumerate(argv[:-1]):
                if Path(arg).name not in LEGACY_NAMES:
                    continue
                directory = legacy_directory(entry, argv[index + 1:-1])
                if directory == inbox:
                    matches.append(int(entry.name))
                elif directory is None:
                    unknown.append(int(entry.name))
                break
        except (OSError, RuntimeError):
            continue
    return sorted(matches), sorted(unknown)


def legacy_directory(process, args):
    with redirect_stderr(io.StringIO()):
        try:
            options = watcher_parser().parse_args(args)
        except (SystemExit, ValueError):
            return None
    if options.directory:
        return ((process / "cwd").resolve(strict=True) / Path(options.directory).expanduser()).resolve()
    # A legacy watcher launched through the folder picker keeps its log open.
    try:
        for fd in (process / "fd").iterdir():
            try:
                path = fd.readlink()
            except OSError:
                continue
            if path.is_absolute() and path.name == "debug.log" and path.parent.name == "work":
                return path.parent.parent.resolve()
    except OSError:
        pass
    return None


def watcher_busy(inbox):
    try:
        fd = os.open(inbox / LOCK_NAME, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return False
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("监视锁必须是普通文件。")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        return False
    finally:
        os.close(fd)


def process_conflicts(inbox):
    conflicts = []
    if watcher_busy(inbox):
        conflicts.append("该目录已有监视器在运行")
    matches, unknown = legacy_processes(inbox)
    if matches:
        conflicts.append("旧监视器正在处理此目录，PID " + "、".join(map(str, matches)))
    if unknown:
        conflicts.append("旧监视器的目录无法确认，PID " + "、".join(map(str, unknown)))
    return conflicts


def normalize(values):
    raw_directory = values.get("directory", "").strip()
    if not raw_directory:
        raise ValueError("请选择监视目录。")
    directory = Path(raw_directory).expanduser().resolve(strict=True)
    if not directory.is_dir() or not os.access(directory, os.R_OK | os.W_OK | os.X_OK):
        raise ValueError("监视目录需要读写权限。")
    delay = int(values.get("delay", 0))
    if not 0 <= delay <= 3600:
        raise ValueError("登录启动延迟应为 0–3600 秒。")
    saved = {"directory": str(directory), "delay": delay}
    for key, label in (("wp", "WP-CLI"), ("wp_path", "WordPress 安装目录")):
        raw = values.get(key, "").strip()
        if not raw:
            continue
        path = Path(raw).expanduser().resolve(strict=True)
        if key == "wp" and (not path.is_file() or not os.access(path, os.X_OK)):
            raise ValueError("WP-CLI 路径必须指向可执行文件。")
        if key == "wp_path" and not (path / "wp-load.php").is_file():
            raise ValueError("WordPress 安装目录必须包含 wp-load.php。")
        saved[key] = str(path)
    url = values.get("rest_url", "").strip()
    if url:
        parsed = urlsplit(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname or parsed.username is not None:
            raise ValueError("REST URL 应为 http:// 或 https:// 站点地址，且不含登录凭据。")
        saved["rest_url"] = url
    return saved


def save_settings(values, enable):
    current = normalize(values)
    existing = startup_path()
    owns_entry = manages_startup(startup_lines())
    if os.path.lexists(existing) and (existing.is_symlink() or not owns_entry):
        raise ValueError(f"启动文件由其他程序管理：{existing}")
    if enable and (old := legacy_startup()):
        raise ValueError(f"请先在系统「启动应用程序」里停用旧监视器：{old.name}")
    atomic_write(settings_path(), json.dumps(current, ensure_ascii=False, indent=2) + "\n")
    if enable:
        atomic_write(existing, AUTOSTART)
    elif owns_entry:
        existing.unlink()
    return current


@contextmanager
def watch_lock(inbox):
    fd = os.open(inbox / LOCK_NAME, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("监视锁必须是普通文件。")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise ValueError(f"该目录已有监视器在运行：{inbox}") from error
        matches, unknown = legacy_processes(inbox)
        if matches or unknown:
            pids = "、".join(map(str, matches + unknown))
            raise ValueError(f"发现可能重复的旧监视器（PID {pids}）。请先核对并关闭旧进程。")
        yield
    finally:
        os.close(fd)


def run_watcher(autostart):
    if autostart and not startup_enabled():
        return 0
    config = read_settings()
    if autostart:
        time.sleep(config.get("delay", 0))
        if not startup_enabled():
            return 0
        if old := legacy_startup():
            raise ValueError(f"旧登录启动项仍启用：{old.name}")
        config = read_settings()
    config = normalize(config)
    inbox = Path(config["directory"])
    args = [str(inbox)]
    if autostart:
        args.append("--no-gui")
    for key in ("wp", "wp_path", "rest_url"):
        if key in config:
            args.extend(["--" + key.replace("_", "-"), config[key]])
    with watch_lock(inbox):
        return watch(args)


def show_settings():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    config = read_settings()
    root = tk.Tk()
    root.title(NAME + " — 设置")
    root.minsize(590, 320)
    frame = ttk.Frame(root, padding=16)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(1, weight=1)
    defaults = {"directory": str(Path.home() / "Desktop/outbox"), "delay": "0"}
    fields = {}
    for row, (key, label) in enumerate((
        ("directory", "监视目录"), ("wp", "WP-CLI 路径（可选）"),
        ("wp_path", "WordPress 安装目录（可选）"), ("rest_url", "REST 站点地址（可选）"),
        ("delay", "登录启动延迟（秒）"),
    )):
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 10))
        fields[key] = variable = tk.StringVar(value=config.get(key, defaults.get(key, "")))
        ttk.Entry(frame, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
    def browse():
        selected = filedialog.askdirectory(parent=root, mustexist=True)
        if selected:
            fields["directory"].set(selected)
    ttk.Button(frame, text="浏览…", command=browse).grid(row=0, column=2, padx=(8, 0))
    enabled = tk.BooleanVar(value=startup_enabled())
    ttk.Checkbutton(frame, text="登录后自动监视", variable=enabled).grid(
        row=5, column=0, columnspan=3, sticky="w", pady=(8, 4)
    )
    ttk.Label(frame, text="登录启动使用已保存的连接设置；启动或连接失败会写入启动日志。",
              wraplength=550).grid(row=6, column=0, columnspan=3, sticky="w")
    status = tk.StringVar()
    ttk.Label(frame, textvariable=status, wraplength=550).grid(
        row=7, column=0, columnspan=3, sticky="w", pady=4
    )
    process_status = tk.StringVar()
    ttk.Label(frame, textvariable=process_status, wraplength=550).grid(
        row=8, column=0, columnspan=3, sticky="w", pady=4
    )

    def refresh_process_status():
        try:
            raw = fields["directory"].get().strip()
            inbox = Path(raw).expanduser().resolve() if raw else None
            if inbox is None or not inbox.is_dir():
                message, available = "请选择已存在的监视目录。", False
            else:
                conflicts = process_conflicts(inbox)
                message = "；".join(conflicts) if conflicts else "当前目录未发现重复监视进程。"
                available = not conflicts
        except (OSError, RuntimeError, ValueError) as error:
            message, available = f"无法检查监视进程：{error}", False
        process_status.set(message)
        start_button.configure(state="normal" if available else "disabled")
        root.after(2000, refresh_process_status)

    def save(start=False):
        try:
            values = {key: value.get() for key, value in fields.items()}
            if start:
                conflicts = process_conflicts(Path(normalize(values)["directory"]))
                if conflicts:
                    raise ValueError("；".join(conflicts))
            save_settings(values, enabled.get())
            status.set("设置已保存。自动启动设置将在下次登录生效。")
            if start:
                with watch_log() as output:
                    subprocess.Popen([sys.executable, "-Es", str(Path(__file__).resolve()), "--run"],
                                     stdin=subprocess.DEVNULL, stdout=output,
                                     stderr=subprocess.STDOUT, start_new_session=True)
                status.set(f"已请求启动监视。启动日志：{state_log()}")
        except (OSError, ValueError) as error:
            messagebox.showerror(NAME, str(error), parent=root)
    buttons = ttk.Frame(frame)
    buttons.grid(row=9, column=0, columnspan=3, sticky="e", pady=(8, 0))
    ttk.Button(buttons, text="保存设置", command=save).pack(side="left", padx=5)
    start_button = ttk.Button(buttons, text="保存并启动监视", command=lambda: save(True))
    start_button.pack(side="left")
    refresh_process_status()
    root.mainloop()
    return 0


def watch_log():
    path = state_log()
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_APPEND | os.O_CREAT | os.O_WRONLY | os.O_NOFOLLOW, 0o600)
    return os.fdopen(fd, "a", encoding="utf-8", buffering=1)


def main():
    parser = argparse.ArgumentParser(description=NAME)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--run", action="store_true", help="launch the configured graphical watcher")
    modes.add_argument("--autostart", action="store_true", help="start the configured watcher at login")
    args = parser.parse_args()
    try:
        if args.autostart:
            with watch_log() as log, redirect_stdout(log), redirect_stderr(log):
                try:
                    return run_watcher(True)
                except (ValueError, OSError) as error:
                    print(error, file=sys.stderr)
                    return 1
        return run_watcher(False) if args.run else show_settings()
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        if args.run:
            from tkinter import messagebox
            messagebox.showerror(NAME, str(error))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
