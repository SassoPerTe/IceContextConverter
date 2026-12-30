"""Conversioni tra immagini. Ogni funzione riceve (sorgente, destinazione).

Pillow è importato dentro le funzioni, così install.py resta leggero.
"""
import io
from contextlib import contextmanager
from pathlib import Path

# Formati che possono essere animazioni. TIFF, MPO e HEIC con più immagini non lo sono.
ANIMATED = {"GIF", "PNG", "WEBP", "AVIF"}
# Formati senza perdita: verso WebP conviene restare senza perdita.
LOSSLESS = {"PNG", "BMP", "TIFF", "GIF"}


@contextmanager
def open_image(source: Path):
    from PIL import Image
    from pillow_heif import register_heif_opener

    register_heif_opener()
    with Image.open(source) as image:
        yield image


def is_animation(image) -> bool:
    return image.format in ANIMATED and getattr(image, "is_animated", False)


def prepare(image):
    """Fotogramma corrente, orientato, in RGB o RGBA (o grigio), con il profilo colore valido."""
    from PIL import ImageOps

    profile = image.info.get("icc_profile")
    picture = ImageOps.exif_transpose(image)
    if picture.mode.startswith("I") or picture.mode == "F":
        # Più di 8 bit: va ridotto in scala, altrimenti diventa tutto bianco.
        if picture.mode != "F":
            picture = picture.convert("I").point(lambda v: v / 256)
        picture = picture.convert("L")
        profile = None
    if picture.mode not in ("RGB", "RGBA"):
        # Il profilo colore di CMYK o grigio non è valido su un'immagine RGB.
        if picture.mode in ("CMYK", "L", "LA", "1"):
            profile = None
        picture = picture.convert("RGBA" if picture.has_transparency_data else "RGB")
    return picture, ({"icc_profile": profile} if profile else {})


def frames_of(image):
    frames, durations = [], []
    for index in range(image.n_frames):
        image.seek(index)
        image.load()
        frames.append(image.convert("RGBA"))
        durations.append(round(image.info.get("duration", 100)))
    return frames, durations


def save_animation(image, destination: Path, file_format: str, **options) -> None:
    loop = image.info.get("loop", 1 if image.format == "GIF" else 0)
    frames, durations = frames_of(image)
    frames[0].save(
        destination, file_format, save_all=True, append_images=frames[1:],
        duration=durations, loop=loop, **options,
    )


def to_png(source: Path, destination: Path) -> None:
    with open_image(source) as image:
        if is_animation(image):
            save_animation(image, destination, "PNG")  # PNG animato (APNG)
            return
        picture, options = prepare(image)
        picture.save(destination, "PNG", **options)


def to_webp(source: Path, destination: Path) -> None:
    with open_image(source) as image:
        # Per le foto già compresse con perdita basta qualità alta: senza perdita
        # il file diventerebbe molto più grande.
        quality = {"lossless": True} if image.format in LOSSLESS else {"quality": 90}
        if is_animation(image):
            save_animation(image, destination, "WEBP", **quality)
            return
        picture, options = prepare(image)
        picture.save(destination, "WEBP", **options, **quality)


def to_jpg(source: Path, destination: Path) -> None:
    from PIL import Image

    with open_image(source) as image:
        picture, options = prepare(image)  # delle animazioni resta il primo fotogramma
        if picture.mode == "RGBA":
            # JPG non ha trasparenza: si appoggia l'immagine su bianco.
            background = Image.new("RGB", picture.size, "white")
            background.paste(picture, mask=picture.getchannel("A"))
            picture = background
        picture.save(destination, "JPEG", quality=92, **options)


def page_size(image, width: int, height: int):
    """Dimensione della pagina in punti, dai DPI dell'immagine (96 se mancanti)."""
    dpi = image.info.get("dpi", (96, 96))
    x, y = (float(value) if 36 <= value <= 2400 else 96.0 for value in dpi)
    return width * 72 / x, height * 72 / y


def to_pdf(source: Path, destination: Path) -> None:
    import pymupdf

    with open_image(source) as image, pymupdf.open() as document:
        # Un TIFF può avere più pagine; delle animazioni si tiene il primo fotogramma.
        pages = image.n_frames if image.format == "TIFF" else 1
        for index in range(pages):
            if pages > 1:
                image.seek(index)
            # Un JPEG già dritto si inserisce così com'è, senza ricomprimerlo.
            if image.format in ("JPEG", "MPO") and image.mode == "RGB" and image.getexif().get(274, 1) == 1:
                data, size = source.read_bytes(), image.size
            else:
                picture, options = prepare(image)
                buffer = io.BytesIO()
                if image.format in LOSSLESS:
                    picture.save(buffer, "PNG", **options)
                else:
                    if picture.mode == "RGBA":
                        picture.save(buffer, "PNG", **options)
                    else:
                        picture.save(buffer, "JPEG", quality=92, **options)
                data, size = buffer.getvalue(), picture.size
            width, height = page_size(image, *size)
            page = document.new_page(width=width, height=height)
            page.insert_image(page.rect, stream=data)
        document.save(destination, garbage=3, deflate=True)


def to_ico(source: Path, destination: Path) -> None:
    from PIL import Image

    with open_image(source) as image:
        picture = prepare(image)[0].convert("RGBA")
    # Via i margini trasparenti, così il soggetto riempie tutta l'icona.
    box = picture.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if box is None:
        raise ValueError("L'immagine è completamente trasparente")
    picture = picture.crop(box)
    # Le icone sono quadrate: si centra l'immagine su uno sfondo trasparente.
    side = max(picture.size)
    square = Image.new("RGBA", (side, side))
    square.paste(picture, ((side - picture.width) // 2, (side - picture.height) // 2))
    if side < 256:
        square = square.resize((256, 256), Image.Resampling.LANCZOS)
    square.save(destination, "ICO", sizes=[(s, s) for s in (16, 24, 32, 48, 64, 128, 256)])
