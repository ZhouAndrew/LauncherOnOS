#!/usr/bin/env python3
"""Merge timestamped MKV recordings from the command line or Tkinter."""

import argparse
from dataclasses import dataclass
from datetime import datetime
import json
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread
from typing import Optional

STAMP = re.compile(r"^(\d{4}-\d{2}-\d{2} \d{2}-\d{2}-\d{2})$")
STAMP_FORMAT = "%Y-%m-%d %H-%M-%S"
STREAM_FIELDS = (
    "codec_type", "codec_name", "time_base", "width", "height", "pix_fmt",
    "sample_rate", "channels", "channel_layout", "extradata_hash",
)


class MergeError(Exception):
    pass


class MergeCancelled(MergeError):
    pass


@dataclass(frozen=True)
class Clip:
    path: Path
    start: float = 0
    end: Optional[float] = None


def file_stamp(path):
    match = STAMP.fullmatch(path.stem)
    if match:
        try:
            return datetime.strptime(match[1], STAMP_FORMAT)
        except ValueError:
            pass
    return None


def ordered_files(values, chronological=True):
    dated = []
    seen = set()
    for value in values:
        path = Path(value).expanduser().absolute()
        if path.suffix.lower() != ".mkv":
            raise MergeError(f"请选择 MKV 文件：{path.name}")
        try:
            resolved = path.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise MergeError(f"无法读取文件：{path}") from error
        if not resolved.is_file():
            raise MergeError(f"无法读取文件：{path}")
        if resolved in seen:
            raise MergeError(f"同一个文件已选过：{path.name}")
        seen.add(resolved)
        dated.append((file_stamp(path), path))
    if chronological:
        dated.sort(key=lambda item: item[0] or datetime.max)
    return [path for _, path in dated]


def default_output(files):
    days = sorted({stamp.date() for path in files if (stamp := file_stamp(path))})
    if not days:
        return files[0].with_name("merged.mkv")
    name = str(days[0]) if len(days) == 1 else f"{days[0]}-to-{days[-1]}"
    return files[0].with_name(f"{name}-merged.mkv")


def parse_time(value):
    text = value.strip()
    parts = text.split(":")
    if (len(text) > 16 or len(parts) > 3 or not re.fullmatch(r"\d+(?:\.\d{1,3})?", parts[-1])
            or any(not part.isdigit() for part in parts[:-1])
            or (len(parts) > 1 and float(parts[-1]) >= 60)
            or (len(parts) == 3 and int(parts[1]) >= 60)):
        raise MergeError(f"时间格式无效：{text}。请用秒数或 HH:MM:SS.mmm。")
    seconds = 0
    for part in parts[:-1]:
        seconds = seconds * 60 + int(part)
    return seconds * 60 + float(parts[-1])


def make_clip(path, start_text, end_text, duration=None):
    start = parse_time(start_text) if start_text.strip() else 0
    end = parse_time(end_text) if end_text.strip() not in ("", "-") else None
    if end is not None and end <= start:
        raise MergeError("结束时间必须晚于开始时间。")
    if duration is not None and (start >= duration or (end is not None and end > duration)):
        raise MergeError(f"时间范围超出 {path.name} 的时长（{format_time(duration)}）。")
    return Clip(path, start, end)


def format_time(seconds):
    milliseconds = round(seconds * 1000)
    hours, remainder = divmod(milliseconds, 3600000)
    minutes, remainder = divmod(remainder, 60000)
    seconds, fraction = divmod(remainder, 1000)
    text = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    return f"{text}.{fraction:03d}" if fraction else text


def run_media(arguments, cancelled):
    with subprocess.Popen(arguments, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, encoding="utf-8",
                          errors="replace") as process:
        try:
            while not cancelled.is_set():
                try:
                    stdout, stderr = process.communicate(timeout=0.2)
                except subprocess.TimeoutExpired:
                    continue
                if process.returncode:
                    raise MergeError(stderr.strip() or f"{arguments[0]} 运行失败。")
                return stdout
            raise MergeCancelled("已取消合并。")
        finally:
            if process.poll() is None:
                process.kill()
                process.communicate()


def probe(path, cancelled):
    try:
        info = json.loads(run_media(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format",
             "-show_data_hash", "sha256", "-of", "json", str(path)], cancelled
        ))
    except MergeCancelled:
        raise
    except (MergeError, ValueError) as error:
        raise MergeError(f"无法读取 {path.name} 的媒体轨道。\n{error}") from error
    streams = info.get("streams", [])
    if "matroska" not in info.get("format", {}).get("format_name", "").split(","):
        raise MergeError(f"文件内容不是 MKV：{path.name}")
    if not any(stream.get("codec_type") == "video" for stream in streams):
        raise MergeError(f"文件没有视频轨道：{path.name}")
    try:
        duration = float(info["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        duration = None
    return streams, duration


def signature(streams):
    return [tuple(stream.get(field) for field in STREAM_FIELDS) for stream in streams]


def copy_tracks(files, work, partial, cancelled):
    # The concat manifest only contains controlled relative names.
    entries = ["ffconcat version 1.0"]
    for index, path in enumerate(files, 1):
        name = f"clip-{index:06d}.mkv"
        (work / name).symlink_to(path.resolve(strict=True))
        entries.append(f"file {name}")
    manifest = work / "clips.ffconcat"
    manifest.write_text("\n".join(entries) + "\n", encoding="ascii")
    run_media(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-xerror", "-nostdin",
         "-f", "concat", "-safe", "1", "-i", str(manifest),
         "-map", "0", "-c", "copy", str(partial)], cancelled,
    )


def cut_tracks(clips, sources, partial, cancelled):
    first_video = next(stream for stream in sources[0] if stream["codec_type"] == "video")
    width = (first_video["width"] + 1) // 2 * 2
    height = (first_video["height"] + 1) // 2 * 2
    audio_count = sum(stream["codec_type"] == "audio" for stream in sources[0])
    args = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-xerror", "-nostdin",
            "-filter_complex_threads", "1"]
    filters, segments = [], []
    for index, (clip, streams) in enumerate(zip(clips, sources)):
        kinds = [stream["codec_type"] for stream in streams]
        if sorted(kinds) != ["audio"] * audio_count + ["video"]:
            raise MergeError("裁切要求每段有一个视频轨道和相同数量的音频轨道，"
                             f"请检查其他轨道：{clip.path.name}")
        if clip.start:
            args.extend(["-ss", f"{clip.start:.3f}"])
        args.extend(["-i", str(clip.path)])
        duration = f"=duration={clip.end - clip.start:.3f}" if clip.end is not None else ""
        video_filter = f"trim{duration}," if duration else ""
        audio_filter = f"atrim{duration}," if duration else ""
        filters.append(
            f"[{index}:v:0]{video_filter}setpts=PTS-STARTPTS,"
            f"scale={width}:{height}:force_original_aspect_ratio=decrease:force_divisible_by=2,"
            f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1[v{index}]"
        )
        segments.append(f"[v{index}]")
        for audio in range(audio_count):
            filters.append(
                f"[{index}:a:{audio}]{audio_filter}asetpts=PTS-STARTPTS[a{index}_{audio}]"
            )
            segments.append(f"[a{index}_{audio}]")

    outputs = ["[video]"] + [f"[audio{index}]" for index in range(audio_count)]
    filters.append(
        f"{''.join(segments)}concat=n={len(clips)}:v=1:a={audio_count}{''.join(outputs)}"
    )
    args.extend(["-filter_complex", ";".join(filters)])
    for output in outputs:
        args.extend(["-map", output])
    args.extend(["-map_chapters", "-1", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "18", "-pix_fmt", "yuv420p", "-fps_mode", "vfr"])
    if audio_count:
        args.extend(["-c:a", "aac", "-b:a", "192k"])
    run_media([*args, str(partial)], cancelled)
    return ["video"] + ["audio"] * audio_count


def merge(clips, target, cancelled=None):
    files = ordered_files((clip.path for clip in clips), chronological=False)
    if len(files) < 2:
        raise MergeError("请选择至少两个 MKV 文件。")
    target = Path(target).expanduser().absolute() if target else default_output(files)
    if target.suffix.lower() != ".mkv":
        raise MergeError("输出文件名必须以 .mkv 结尾。")
    if os.path.lexists(target):
        raise MergeError(f"输出文件已存在，请使用其他文件名：{target}")
    for program in ("ffmpeg", "ffprobe"):
        if not shutil.which(program):
            raise MergeError(f"找不到 {program}。请安装 ffmpeg 软件包。")

    cancelled = cancelled if cancelled is not None else Event()
    metadata = [probe(path, cancelled) for path in files]
    sources = [streams for streams, _ in metadata]
    trimming = any(clip.start or clip.end is not None for clip in clips)
    if trimming:
        for clip, (_, duration) in zip(clips, metadata):
            if duration is not None and (
                clip.start >= duration or (clip.end is not None and clip.end > duration)
            ):
                raise MergeError(f"时间范围超出 {clip.path.name} 的时长（{format_time(duration)}）。")
    else:
        expected = signature(sources[0])
        for path, streams in zip(files[1:], sources[1:]):
            if signature(streams) == expected:
                continue
            raise MergeError(
                f"轨道格式不一致，无法直接合并。\n{files[0].name}\n{path.name}"
            )

    with TemporaryDirectory(prefix=".mkv-merge-", dir=target.parent) as directory:
        work = Path(directory)
        partial = work / "output.mkv"
        if trimming:
            expected_types = cut_tracks(clips, sources, partial, cancelled)
        else:
            copy_tracks(files, work, partial, cancelled)
            expected_types = [stream["codec_type"] for stream in sources[0]]
        streams, _ = probe(partial, cancelled)
        if [stream["codec_type"] for stream in streams] != expected_types:
            raise MergeError("输出轨道校验失败。")
        if cancelled.is_set():
            raise MergeCancelled("已取消合并。")
        try:
            os.link(partial, target)
        except FileExistsError as error:
            raise MergeError(f"输出文件已存在：{target}") from error
    return target


def dependency_problems(gui):
    problems = {}
    for name in ("ffmpeg", "ffprobe"):
        executable = shutil.which(name)
        if executable is None:
            problems.setdefault("ffmpeg", []).append(f"找不到 {name}")
            continue
        try:
            subprocess.run([executable, "-version"], stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           check=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            problems.setdefault("ffmpeg", []).append(f"{name} 无法运行")
    if gui:
        try:
            from tkinter import ttk
        except ImportError:
            problems["python3-tk"] = ["无法导入 Tkinter"]
    return problems


def install_dependencies(packages):
    apt = "/usr/bin/apt-get"
    if not os.access(apt, os.X_OK):
        raise MergeError("找不到 APT，无法自动安装依赖。")
    command = [apt, "--no-install-recommends", "--no-upgrade", "--no-remove"]
    environment = dict(os.environ, LC_ALL="C")
    plan = subprocess.run([*command, "--simulate", "install", *packages],
                          env=environment, capture_output=True, text=True)
    if plan.returncode:
        raise MergeError(f"APT 无法生成依赖安装方案。\n{plan.stderr.strip()}")
    for line in plan.stdout.splitlines():
        fields = line.split()
        if not fields:
            continue
        if fields[0] in {"Remv", "Purg"} or (
            fields[0] == "Inst" and len(fields) > 2 and (
                fields[2].startswith("[") or fields[1].startswith("linux-")
            )
        ):
            raise MergeError("APT 方案涉及改动已安装的软件包或内核，已停止。\n" + line)
    if os.geteuid() == 0:
        privilege = []
    elif sys.stdin.isatty() and os.access("/usr/bin/sudo", os.X_OK):
        privilege = ["/usr/bin/sudo", "--"]
    elif os.access("/usr/bin/pkexec", os.X_OK):
        privilege = ["/usr/bin/pkexec"]
    else:
        raise MergeError("无法请求管理员授权，请从桌面终端启动脚本。")
    print("正在安装依赖：" + "、".join(packages), file=sys.stderr, flush=True)
    result = subprocess.run([*privilege, *command, "-y", "install", *packages])
    if result.returncode:
        raise MergeError(f"APT 安装未完成（退出码 {result.returncode}）。")


def prepare_dependencies(gui):
    problems = dependency_problems(gui)
    if not problems:
        return
    install_dependencies(list(problems))
    # Tk was unavailable in this interpreter before APT installed its files.
    import importlib
    importlib.invalidate_caches()
    remaining = dependency_problems(gui)
    if remaining:
        details = [f"{package}：{'、'.join(errors)}" for package, errors in remaining.items()]
        raise MergeError("依赖复查未通过：\n" + "\n".join(details))


def open_window(initial_files, initial_output):
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    try:
        root = tk.Tk()
    except tk.TclError as error:
        raise MergeError("无法打开图形窗口。请在桌面会话启动，或从命令行传入 MKV 文件。") from error
    root.title("MKV 合并")
    root.minsize(600, 390)
    root.geometry("740x460")
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    frame = ttk.Frame(root, padding=14)
    frame.grid(sticky="nsew")
    frame.columnconfigure(0, weight=1)
    frame.rowconfigure(2, weight=1)
    clips = []
    output = tk.StringVar(value=str(initial_output or ""))
    status = tk.StringVar(value="选择要合并的录像。")
    results = SimpleQueue()
    cancelled = Event()
    busy = False
    automatic_output = ""

    def selected_index():
        selected = listing.selection()
        return int(selected[0]) if selected else None

    def update_controls(_event=None):
        index = selected_index()
        move_up.configure(state="normal" if not busy and index is not None and index > 0 else "disabled")
        move_down.configure(
            state="normal" if not busy and index is not None and index < len(clips) - 1 else "disabled"
        )
        range_button.configure(state="normal" if not busy and index is not None else "disabled")
        order_button.configure(state="normal" if not busy and len(clips) > 1 else "disabled")

    def render_list(selected=None):
        listing.delete(*listing.get_children())
        for index, clip in enumerate(clips):
            listing.insert("", "end", iid=str(index), values=(
                clip.path.name, format_time(clip.start),
                format_time(clip.end) if clip.end is not None else "结尾"
            ))
        if selected is not None:
            listing.selection_set(str(selected))
            listing.focus(str(selected))
            listing.see(str(selected))
        update_controls()

    def move_clip(direction):
        index = selected_index()
        destination = index + direction
        clips.insert(destination, clips.pop(index))
        render_list(destination)

    def auto_sort():
        clips.sort(key=lambda clip: file_stamp(clip.path) or datetime.max)
        render_list(0)

    def edit_range(_event=None):
        index = selected_index()
        if busy or index is None:
            return
        clip = clips[index]
        if not shutil.which("ffprobe"):
            messagebox.showerror("无法读取视频", "请安装 ffmpeg 软件包。", parent=root)
            return
        try:
            _, duration = probe(clip.path, Event())
        except (MergeError, OSError) as error:
            messagebox.showerror("无法读取视频", str(error), parent=root)
            return

        dialog = tk.Toplevel(root)
        dialog.title("设置片段范围")
        dialog.transient(root)
        panel = ttk.Frame(dialog, padding=14)
        panel.grid(sticky="nsew")
        ttk.Label(panel, text=clip.path.name).grid(row=0, column=0, columnspan=2, sticky="w")
        total = f"时长 {format_time(duration)}" if duration is not None else "时长未知"
        ttk.Label(panel, text=f"{total}。可输入秒数或 HH:MM:SS.mmm。").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(3, 10)
        )
        start_text = tk.StringVar(value=format_time(clip.start))
        end_text = tk.StringVar(value=format_time(clip.end) if clip.end is not None else "")
        ttk.Label(panel, text="开始时间").grid(row=2, column=0, sticky="w")
        start_entry = ttk.Entry(panel, textvariable=start_text, width=20)
        start_entry.grid(row=2, column=1, sticky="ew", padx=(10, 0))
        ttk.Label(panel, text="结束时间（留空至结尾）").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(panel, textvariable=end_text, width=20).grid(row=3, column=1, sticky="ew", padx=(10, 0))
        error_text = tk.StringVar()
        ttk.Label(panel, textvariable=error_text, wraplength=340).grid(
            row=4, column=0, columnspan=2, sticky="w"
        )

        def apply_range(_event=None):
            try:
                clips[index] = make_clip(clip.path, start_text.get(), end_text.get(), duration)
            except MergeError as error:
                error_text.set(str(error))
                return
            dialog.destroy()
            render_list(index)

        dialog_buttons = ttk.Frame(panel)
        dialog_buttons.grid(row=5, column=0, columnspan=2, sticky="e", pady=(10, 0))
        ttk.Button(dialog_buttons, text="取消", command=dialog.destroy).pack(side="left", padx=(0, 6))
        ttk.Button(dialog_buttons, text="应用", command=apply_range).pack(side="left")
        dialog.bind("<Return>", apply_range)
        dialog.bind("<Escape>", lambda _event: dialog.destroy())
        dialog.wait_visibility()
        dialog.grab_set()
        start_entry.focus_set()
        start_entry.selection_range(0, "end")

    def replace_files(values):
        nonlocal automatic_output
        try:
            selected = ordered_files(values)
        except (MergeError, OSError) as error:
            messagebox.showerror("无法选择文件", str(error), parent=root)
            return
        clips[:] = [Clip(path) for path in selected]
        if not output.get() or output.get() == automatic_output:
            automatic_output = str(default_output(selected))
            output.set(automatic_output)
        render_list(0)
        status.set(f"已选择 {len(clips)} 个文件。合并时使用列表当前顺序和范围。")
        start.configure(state="normal" if len(clips) >= 2 else "disabled")

    def select():
        selected = filedialog.askopenfilenames(
            parent=root, title="选择 MKV 文件", filetypes=[("MKV 视频", "*.mkv *.MKV")]
        )
        if selected:
            replace_files(selected)

    def choose_output():
        suggested = Path(output.get()) if output.get() else None
        selected = filedialog.asksaveasfilename(
            parent=root, title="保存合并视频", defaultextension=".mkv",
            initialdir=str(suggested.parent) if suggested else None,
            initialfile=suggested.name if suggested else None,
            filetypes=[("MKV 视频", "*.mkv")],
        )
        if selected:
            output.set(selected)

    def receive():
        nonlocal busy
        try:
            result = results.get_nowait()
        except Empty:
            root.after(100, receive)
            return
        busy = False
        progress.stop()
        for widget in (select_button, output_entry, browse_button, start):
            widget.configure(state="normal")
        cancel_button.configure(state="disabled")
        update_controls()
        if isinstance(result, MergeCancelled):
            status.set(str(result))
        elif isinstance(result, Exception):
            status.set("合并失败")
            messagebox.showerror("合并失败", str(result), parent=root)
        else:
            status.set(f"已保存 {result}")

    def begin():
        nonlocal busy
        if busy:
            return
        busy = True
        cancelled.clear()
        selection, target = list(clips), output.get().strip() or None
        for widget in (select_button, output_entry, browse_button, start):
            widget.configure(state="disabled")
        cancel_button.configure(state="normal")
        update_controls()
        status.set("正在裁切并合并…" if any(clip.start or clip.end is not None for clip in clips)
                   else "正在检查并合并轨道…")
        progress.start(18)

        def worker():
            try:
                results.put(merge(selection, target, cancelled))
            except (MergeError, OSError) as error:
                results.put(error)

        Thread(target=worker, daemon=False).start()
        root.after(100, receive)

    def close():
        if busy:
            cancelled.set()
            root.after(100, close)
        else:
            root.destroy()

    select_button = ttk.Button(frame, text="选择 MKV 文件…", command=select)
    select_button.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
    tools = ttk.Frame(frame)
    tools.grid(row=1, column=0, columnspan=3, sticky="w", pady=(0, 8))
    move_up = ttk.Button(tools, text="上移", command=lambda: move_clip(-1))
    move_down = ttk.Button(tools, text="下移", command=lambda: move_clip(1))
    order_button = ttk.Button(tools, text="按时间排序", command=auto_sort)
    range_button = ttk.Button(tools, text="设置片段范围…", command=edit_range)
    for widget in (move_up, move_down, order_button, range_button):
        widget.pack(side="left", padx=(0, 6))
    listing = ttk.Treeview(frame, columns=("video", "start", "end"), show="headings", selectmode="browse")
    listing.heading("video", text="视频（从上往下合并）")
    listing.heading("start", text="开始时间")
    listing.heading("end", text="结束时间")
    listing.column("video", width=410)
    listing.column("start", width=115, stretch=False)
    listing.column("end", width=115, stretch=False)
    listing.grid(row=2, column=0, columnspan=2, sticky="nsew")
    listing.bind("<<TreeviewSelect>>", update_controls)
    listing.bind("<Double-1>", edit_range)
    scrollbar = ttk.Scrollbar(frame, orient="vertical", command=listing.yview)
    scrollbar.grid(row=2, column=2, sticky="ns")
    listing.configure(yscrollcommand=scrollbar.set)
    ttk.Label(frame, text="输出文件").grid(row=3, column=0, sticky="w", pady=(10, 2))
    output_entry = ttk.Entry(frame, textvariable=output)
    output_entry.grid(row=4, column=0, sticky="ew", padx=(0, 6))
    browse_button = ttk.Button(frame, text="浏览…", command=choose_output)
    browse_button.grid(row=4, column=1, columnspan=2, sticky="ew")
    progress = ttk.Progressbar(frame, mode="indeterminate")
    progress.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(12, 5))
    ttk.Label(frame, textvariable=status, wraplength=480).grid(
        row=6, column=0, columnspan=3, sticky="w"
    )
    buttons = ttk.Frame(frame)
    buttons.grid(row=7, column=0, columnspan=3, sticky="e", pady=(12, 0))
    cancel_button = ttk.Button(buttons, text="取消合并", command=cancelled.set, state="disabled")
    cancel_button.pack(side="left", padx=(0, 6))
    start = ttk.Button(buttons, text="开始合并", command=begin, state="disabled")
    start.pack(side="left")
    root.protocol("WM_DELETE_WINDOW", close)
    update_controls()
    if initial_files:
        replace_files(initial_files)
    root.mainloop()
    return 0


def main():
    parser = argparse.ArgumentParser(description="按文件名时间顺序合并 MKV 录像。")
    parser.add_argument("files", nargs="*", type=Path, help="形如 YYYY-MM-DD HH-MM-SS.mkv")
    parser.add_argument("-o", "--output", type=Path, help="输出 MKV")
    parser.add_argument("--gui", action="store_true", help="打开图形界面")
    parser.add_argument("--keep-order", action="store_true", help="按命令行传入的顺序合并整段")
    parser.add_argument("--clip", action="append", nargs=3, metavar=("FILE", "START", "END"),
                        help="按出现顺序合并片段，END 用 - 表示至结尾")
    args = parser.parse_args()
    try:
        if args.clip and (args.gui or args.files or args.keep_order):
            parser.error("--clip 请单独传入，可重复多次")
        gui = args.gui or not (args.files or args.clip)
        prepare_dependencies(gui)
        if gui:
            return open_window(args.files, args.output)
        else:
            if args.clip:
                paths = ordered_files((row[0] for row in args.clip), chronological=False)
                clips = [make_clip(path, row[1], row[2]) for path, row in zip(paths, args.clip)]
            else:
                clips = [Clip(path) for path in ordered_files(args.files, not args.keep_order)]
            for clip in clips:
                print(clip.path.name)
            print(f"已保存 {merge(clips, args.output)}")
    except KeyboardInterrupt:
        return 130
    except (MergeError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
