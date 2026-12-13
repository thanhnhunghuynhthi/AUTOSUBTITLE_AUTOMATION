import ctypes
import hashlib
import os
import shutil
import sqlite3
import subprocess
import tempfile
import textwrap
import threading
import time
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

ROOT = Path(__file__).resolve().parent
for folder in ("input", "output", "logs", "docs", "temp"):
    (ROOT / folder).mkdir(exist_ok=True)
DB = ROOT / "logs/history.sqlite"
EXT = {".mp4", ".mov", ".avi", ".mkv"}


def now():
    return datetime.now().isoformat(sep=" ", timespec="seconds")


def ffmpeg(*args, cwd=None):
    result = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-v", "error",
                             *args], cwd=cwd, capture_output=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace").strip()[-600:])
    return result.stdout


def stamp(t):
    minutes, ms = divmod(round(t * 1000), 60000)
    h, m = divmod(minutes, 60)
    sec, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{sec:02},{ms:03}"


def speech_start(audio, start, end):
    # Trim leading silence only within the first half second of a cue.
    offset = int(start * 16000)
    samples = audio[offset:int(min(start + .5, end - .15) * 16000)]
    blocks = len(samples) // 320
    if blocks:
        energy = np.mean(samples[:blocks * 320].reshape(-1, 320) ** 2, axis=1)
        active = np.flatnonzero(energy > 0.0001)
        if active.size:
            return start + max(0, int(active[0]) - 3) * .02
    return start


def captions(segments, width):
    group = []
    for segment in segments:
        for word in segment.words or []:
            if group and (word.end - group[0].start > 5 or word.start - group[-1].end > .65
                          or len(textwrap.wrap("".join(w.word for w in group + [word]), width)) > 2):
                yield group
                group = []
            group.append(word)
            if word.word.rstrip().endswith((".", "?", "!", "。")):
                yield group
                group = []
    if group:
        yield group


@contextmanager
def read_lock(path):
    # Windows refuses this shared read handle while another process has write access.
    if os.name != "nt":
        yield
        return
    from ctypes import wintypes as wt
    create = ctypes.windll.kernel32.CreateFileW
    create.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD, wt.LPVOID, wt.DWORD, wt.DWORD, wt.HANDLE]
    create.restype = wt.HANDLE
    handle = create(str(path), 0x80000000, 1, None, 3, 0, None)
    if handle == wt.HANDLE(-1).value:
        raise PermissionError(path)
    try:
        yield
    finally:
        ctypes.windll.kernel32.CloseHandle(wt.HANDLE(handle))


class Engine(FileSystemEventHandler):
    def __init__(self, source, target, language, large, emit):
        self.source, self.target = source, target
        self.language, self.large, self.emit = language, large, emit
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.model = None
        self.pending = {}
        self.seen = {}

    def on_any_event(self, event):
        self.wake.set()

    def log(self, message):
        line = f"{now()}  {message}"
        with (ROOT / "logs/automation.log").open("a", encoding="utf8") as f:
            print(line, file=f)
        self.emit("log", line)

    def run(self):
        observer = Observer()
        try:
            if self.source.resolve() == self.target.resolve():
                raise ValueError("Hãy chọn hai thư mục khác nhau.")
            self.target.mkdir(parents=True, exist_ok=True)
            self.db = sqlite3.connect(DB)
            self.db.execute("""CREATE TABLE IF NOT EXISTS jobs
                (name TEXT, digest TEXT, started TEXT, ended TEXT, result TEXT, detail TEXT)""")
            self.totals()
            if b" subtitles " not in ffmpeg("-filters"):
                raise RuntimeError("FFmpeg thiếu bộ lọc subtitles. Kiểm tra imageio-ffmpeg.")
            observer.schedule(self, str(self.source))
            observer.start()
            self.log(f"Bắt đầu theo dõi {self.source}")
            self.emit("ready")
            while not self.stop.is_set():
                self.scan()
                self.wake.wait(.5 if self.pending else 5)
                self.wake.clear()
        except Exception as exc:
            self.log(f"Lỗi hệ thống: {exc}")
        finally:
            if observer.is_alive():
                observer.stop()
                observer.join()
            if hasattr(self, "db"):
                self.db.close()
            self.log("Đã dừng theo dõi")
            self.emit("off")

    def totals(self):
        counts = dict(self.db.execute("SELECT result,count(*) FROM jobs GROUP BY result"))
        self.emit("counts", counts.get("OK", 0), counts.get("ERROR", 0))

    def scan(self):
        files = {}
        for p in self.source.iterdir():
            if p.suffix.lower() not in EXT or not p.is_file():
                continue
            try:
                stat = p.stat()
            except OSError:
                continue
            files[p] = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
            if self.seen.get(p) != files[p]:
                if p not in self.pending:
                    self.log(f"Phát hiện {p.name}")
                self.pending[p] = time.monotonic()
                self.emit("row", p.name, "Chờ sao chép", 0)
        self.seen = files
        for p, since in list(self.pending.items()):
            if p not in files:
                self.pending.pop(p)
                self.emit("row", p.name, "Đã di chuyển", 0)
            elif time.monotonic() - since >= 2 and not self.stop.is_set():
                try:
                    with read_lock(p):
                        self.process(p)
                except PermissionError:
                    continue
                self.pending.pop(p)
                break

    def process(self, p):
        started, digest = now(), ""
        def stage(label, percent):
            self.emit("row", p.name, label, percent)
            self.log(f"{p.name} • {label}")
        try:
            stage("Kiểm tra", 5)
            with p.open("rb") as f:
                digest = hashlib.file_digest(f, "sha256").hexdigest()
            if self.db.execute("SELECT 1 FROM jobs WHERE digest=? AND result='OK'", (digest,)).fetchone():
                result, detail = "SKIP", "Bỏ qua bản trùng"
            else:
                detail = self.convert(p, stage)
                result = "OK"
        except Exception as exc:
            result, detail = "ERROR", str(exc) or type(exc).__name__
        with self.db:
            self.db.execute("INSERT INTO jobs VALUES (?,?,?,?,?,?)",
                            (p.name, digest, started, now(), result, detail))
        stage({"OK": "Hoàn tất", "ERROR": "Thất bại", "SKIP": "Bỏ qua bản trùng"}[result],
              0 if result == "ERROR" else 100)
        self.log(detail)
        self.totals()

    def convert(self, p, stage):
        with tempfile.TemporaryDirectory(dir=ROOT / "temp") as tmp:
            work = Path(tmp)
            stage("Trích âm thanh", 15)
            pcm = ffmpeg("-i", p, "-map", "0:a:0", "-ac", "1", "-ar", "16000",
                         "-f", "s16le", "pipe:1")
            audio = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
            if self.model is None:
                stage("Nạp mô hình base", 25)
                from faster_whisper import WhisperModel
                local = ROOT / "models/base"
                model = str(local) if (local / "model.bin").exists() else "base"
                self.model = WhisperModel(model, device="cpu", compute_type="int8",
                                          cpu_threads=4, download_root=str(ROOT / "models"))
            stage("Nhận diện giọng nói", 40)
            segments, _ = self.model.transcribe(audio, language=self.language,
                word_timestamps=True, vad_filter=True, condition_on_previous_text=False)
            width = 32 if self.large else 40
            cues = list(captions(segments, width))
            if not cues:
                raise ValueError("Không nhận diện được lời nói.")
            stage("Tạo SRT và TXT", 70)
            with (work / "sub.srt").open("w", encoding="utf8") as srt, \
                 (work / "sub.txt").open("w", encoding="utf8") as txt:
                end = 0
                for i, group in enumerate(cues, 1):
                    start = max(end, speech_start(audio, group[0].start, group[-1].end))
                    limit = cues[i][0].start if i < len(cues) else len(audio)/16000
                    end = max(start + .01, min(group[-1].end + .15, limit))
                    line = "".join(w.word for w in group).strip()
                    print(line, file=txt)
                    wrap = width
                    while wrap > 15 and len(textwrap.wrap(line, wrap - 1)) == 2 and len(line) > width:
                        wrap -= 1
                    print(i, f"{stamp(start)} --> {stamp(end)}", textwrap.fill(line, wrap),
                          "", sep="\n", file=srt)
            stage("Ghép phụ đề", 85)
            style = (f"FontName=Arial,FontSize={23 if self.large else 19},"
                     "PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=1.5,Shadow=0,MarginV=16")
            ffmpeg("-i", p, "-map", "0:v:0", "-map", "0:a:0", "-vf",
                   f"pad=ceil(iw/2)*2:ceil(ih/2)*2,subtitles=sub.srt:force_style='{style}'",
                   "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                   "-c:a", "aac", "-b:a", "160k", "sub.mp4", cwd=work)
            base = p.stem + "_sub"
            name, n = base, 1
            extensions = [".srt", ".txt", ".mp4"]
            while any((self.target / (name + ext)).exists() for ext in extensions):
                n += 1
                name = f"{base}_{n}"
            for ext in extensions:
                with (work / ("sub" + ext)).open("rb") as src, \
                     (self.target / (name + ext)).open("xb") as dst:
                    shutil.copyfileobj(src, dst)
            return str(self.target / (name + ".mp4"))

