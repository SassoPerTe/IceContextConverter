"""Conversioni di audio e video con FFmpeg. Ogni funzione riceve (sorgente, destinazione)."""
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

from system import one_at_a_time

GIF_MAX_SECONDS = 60
# Video HDR (per esempio dall'iPhone): senza adattare i colori risulterebbero slavati.
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}
HDR_TO_SDR = (
    "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
    "tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,"
)


class Cancelled(Exception):
    """L'utente ha premuto Annulla."""


def find_tool(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    packages = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WinGet/Packages"
    for candidate in packages.glob(f"Gyan.FFmpeg*/*/bin/{name}.exe"):
        return str(candidate)
    raise RuntimeError("FFmpeg non trovato. Installarlo con: winget install Gyan.FFmpeg")


def probe(source: Path) -> dict:
    result = subprocess.run(
        [find_tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(source)],
        capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=60,
    )
    if result.returncode != 0:
        raise ValueError("File audio/video non leggibile (danneggiato?)")
    data = json.loads(result.stdout)
    streams = data.get("streams", [])
    return {
        "video": next((s for s in streams if s["codec_type"] == "video"
                       and not s.get("disposition", {}).get("attached_pic")), None),
        "audio": next((s for s in streams if s["codec_type"] == "audio"), None),
        "seconds": float(data.get("format", {}).get("duration", 0) or 0),
    }


def ffmpeg(source: Path, destination: Path, arguments: list, seconds: float, title: str = None) -> None:
    """Esegue FFmpeg. Con un titolo mostra la finestra di avanzamento."""
    command = [
        find_tool("ffmpeg"), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
        "-i", str(source), *arguments, "-progress", "pipe:1", "-nostats", str(destination),
    ]
    with tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=errors,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            if title:
                show_progress(process, seconds, title)
            else:
                process.communicate()
            process.wait()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if process.returncode != 0:
            errors.seek(0)
            raise RuntimeError(errors.read().decode("utf-8", "replace").strip()[-800:])


def show_progress(process: subprocess.Popen, seconds: float, title: str) -> None:
    import tkinter
    from tkinter import ttk

    lines = queue.Queue()

    def read():
        for line in process.stdout:
            lines.put(line.decode("ascii", "ignore").strip())
        lines.put(None)

    threading.Thread(target=read, daemon=True).start()
    cancelled = False

    def cancel():
        nonlocal cancelled
        cancelled = True
        process.kill()
        window.destroy()

    def update():
        while not lines.empty():
            line = lines.get()
            if line is None:
                window.destroy()
                return
            key, _, value = line.partition("=")
            if key == "out_time_us" and value.isdigit() and seconds:
                bar["value"] = min(100, int(value) / 1e6 / seconds * 100)
        window.after(200, update)

    window = tkinter.Tk()
    window.title("Conversione in corso")
    window.resizable(False, False)
    ttk.Label(window, text=title, wraplength=380).pack(padx=16, pady=(14, 8))
    bar = ttk.Progressbar(window, length=380, maximum=100)
    bar.pack(padx=16)
    ttk.Button(window, text="Annulla", command=cancel).pack(pady=12)
    window.protocol("WM_DELETE_WINDOW", cancel)
    window.after(200, update)
    window.mainloop()
    if cancelled:
        raise Cancelled()


def video_filters(video: dict, scale: str) -> str:
    """Filtri per un MP4 compatibile: colori SDR, dimensioni pari, 8 bit."""
    hdr = HDR_TO_SDR if video.get("color_transfer") in HDR_TRANSFERS else ""
    return f"{hdr}{scale},format=yuv420p"


def to_mp4(source: Path, destination: Path) -> None:
    info = probe(source)
    video, audio = info["video"], info["audio"]
    if video is None:
        raise ValueError("Il file non contiene video")
    arguments = ["-map", "0:V:0", "-map", "0:a:0?"]
    if video["codec_name"] == "h264" and video.get("pix_fmt") == "yuv420p":
        arguments += ["-c:v", "copy"]  # già compatibile: nessuna perdita, ed è immediato
    else:
        filters = video_filters(video, "scale=trunc(iw/2)*2:trunc(ih/2)*2")
        arguments += ["-vf", filters, "-c:v", "libx264", "-crf", "20", "-preset", "medium"]
    if audio and audio["codec_name"] == "aac":
        arguments += ["-c:a", "copy"]
    else:
        arguments += ["-c:a", "aac", "-b:a", "192k"]
    arguments += ["-movflags", "+faststart", "-f", "mp4"]
    with one_at_a_time("video"):
        ffmpeg(source, destination, arguments, info["seconds"], f"{source.name} → MP4")


def to_gif(source: Path, destination: Path) -> None:
    info = probe(source)
    if info["video"] is None:
        raise ValueError("Il file non contiene video")
    if info["seconds"] > GIF_MAX_SECONDS:
        raise ValueError(
            f"Il video dura {info['seconds']:.0f} secondi: una GIF è adatta a clip "
            f"di massimo {GIF_MAX_SECONDS} secondi (il file diventerebbe enorme)"
        )
    filters = (
        "fps=12,scale='min(640,iw)':-2:flags=lanczos,split[a][b];"
        "[a]palettegen[p];[b][p]paletteuse"
    )
    with one_at_a_time("video"):
        ffmpeg(source, destination, ["-vf", filters, "-loop", "0", "-f", "gif"],
               info["seconds"], f"{source.name} → GIF")


def extract_audio(source: Path, destination: Path, arguments: list) -> None:
    info = probe(source)
    if info["audio"] is None:
        raise ValueError("Il file non contiene audio")
    ffmpeg(source, destination, ["-map", "0:a:0", *arguments], info["seconds"])


def to_mp3(source: Path, destination: Path) -> None:
    extract_audio(source, destination, ["-c:a", "libmp3lame", "-q:a", "2", "-f", "mp3"])


def to_wav(source: Path, destination: Path) -> None:
    extract_audio(source, destination, ["-c:a", "pcm_s16le", "-f", "wav"])
