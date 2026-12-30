"""Riduzione delle dimensioni. Ogni funzione riceve (sorgente, destinazione)."""
from pathlib import Path

from images import is_animation, open_image, prepare
from media import ffmpeg, probe, video_filters
from system import one_at_a_time

MAX_SIDE = 2560  # pixel, lato lungo delle foto


class NotSmaller(Exception):
    def __init__(self):
        super().__init__("Il file è già compatto: la riduzione non lo renderebbe più piccolo")


def check_smaller(source: Path, destination: Path) -> None:
    if destination.stat().st_size >= source.stat().st_size:
        raise NotSmaller()


def reduce_image(source: Path, destination: Path, file_format: str) -> None:
    from PIL import Image

    with open_image(source) as image:
        if is_animation(image):
            raise ValueError("Le immagini animate non si possono ridurre")
        picture, options = prepare(image)
    # Restano data di scatto e posizione; l'orientamento è già stato applicato.
    if picture.info.get("exif"):
        options["exif"] = picture.info["exif"]
    picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    if file_format == "JPEG":
        if picture.mode == "RGBA":
            background = Image.new("RGB", picture.size, "white")
            background.paste(picture, mask=picture.getchannel("A"))
            picture = background
        options.update(quality=80, optimize=True, progressive=True)
    elif file_format == "WEBP":
        options.update(quality=80, method=6)
    else:
        options.update(optimize=True)
    picture.save(destination, file_format, **options)
    check_smaller(source, destination)


def reduce_jpg(source: Path, destination: Path) -> None:
    reduce_image(source, destination, "JPEG")


def reduce_png(source: Path, destination: Path) -> None:
    reduce_image(source, destination, "PNG")


def reduce_webp(source: Path, destination: Path) -> None:
    reduce_image(source, destination, "WEBP")


def reduce_pdf(source: Path, destination: Path) -> None:
    """Ricomprime le immagini contenute nel PDF; il testo resta invariato."""
    import pymupdf

    with pymupdf.open(source) as document:
        if document.needs_pass:
            raise ValueError("Il PDF è protetto da password")
        document.rewrite_images(dpi_threshold=200, dpi_target=150, quality=70)
        document.save(destination, garbage=4, deflate=True, use_objstms=True)
    check_smaller(source, destination)


def reduce_video(source: Path, destination: Path) -> None:
    info = probe(source)
    if info["video"] is None:
        raise ValueError("Il file non contiene video")
    # Lato lungo al massimo 1280 pixel, senza mai ingrandire.
    scale = (
        "scale='trunc(iw*min(1,1280/max(iw,ih))/2)*2':"
        "'trunc(ih*min(1,1280/max(iw,ih))/2)*2'"
    )
    arguments = [
        "-map", "0:V:0", "-map", "0:a:0?", "-vf", video_filters(info["video"], scale),
        "-c:v", "libx264", "-crf", "28", "-preset", "medium",
        "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", "-f", "mp4",
    ]
    with one_at_a_time("video"):
        ffmpeg(source, destination, arguments, info["seconds"], f"Riduco {source.name}")
    check_smaller(source, destination)


# estensione di origine -> (funzione, estensione del risultato)
REDUCTIONS = {
    ".jpg": (reduce_jpg, "jpg"),
    ".jpeg": (reduce_jpg, "jpg"),
    ".png": (reduce_png, "png"),
    ".webp": (reduce_webp, "webp"),
    ".heic": (reduce_jpg, "jpg"),
    ".heif": (reduce_jpg, "jpg"),
    ".avif": (reduce_jpg, "jpg"),
    ".pdf": (reduce_pdf, "pdf"),
    **{e: (reduce_video, "mp4") for e in (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv")},
}
