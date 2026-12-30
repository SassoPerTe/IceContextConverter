"""Tabella delle conversioni disponibili.

Per aggiungere un formato: scrivere una funzione (sorgente, destinazione),
inserirla in CONVERSIONS e rieseguire install.py.
"""
from background import remove_background
from documents import (
    docx_to_markdown, docx_to_pdf, markdown_to_docx, markdown_to_pdf,
    pdf_to_docx, pdf_to_jpg, pdf_to_markdown, pdf_to_png,
)
from media import to_gif, to_mp3, to_mp4, to_wav
from images import to_ico, to_jpg, to_pdf, to_png, to_webp
from reduce import REDUCTIONS

# estensione di origine -> {estensione di destinazione: funzione}
CONVERSIONS = {
    ".docx": {"pdf": docx_to_pdf, "md": docx_to_markdown},
    ".pdf": {"docx": pdf_to_docx, "md": pdf_to_markdown, "jpg": pdf_to_jpg, "png": pdf_to_png},
    ".md": {"docx": markdown_to_docx, "pdf": markdown_to_pdf},
    ".markdown": {"docx": markdown_to_docx, "pdf": markdown_to_pdf},
}

# Immagini: ogni formato verso JPG, PNG, WEBP e PDF, escluso quello di partenza.
IMAGE_TARGETS = {"jpg": to_jpg, "png": to_png, "webp": to_webp, "pdf": to_pdf}
for extension in (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif",
                  ".avif", ".bmp", ".tif", ".tiff", ".gif"):
    same = {".jpeg": "jpg"}.get(extension, extension[1:])
    CONVERSIONS[extension] = {t: f for t, f in IMAGE_TARGETS.items() if t != same}
    CONVERSIONS[extension]["ico"] = to_ico
CONVERSIONS[".gif"]["mp4"] = to_mp4

# Video: verso MP4, GIF e solo audio.
VIDEO_TARGETS = {"mp4": to_mp4, "gif": to_gif, "mp3": to_mp3}
for extension in (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".wmv"):
    CONVERSIONS[extension] = {t: f for t, f in VIDEO_TARGETS.items() if t != extension[1:]}

# Audio: verso MP3 e WAV.
AUDIO_TARGETS = {"mp3": to_mp3, "wav": to_wav}
for extension in (".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".aac", ".wma"):
    CONVERSIONS[extension] = {t: f for t, f in AUDIO_TARGETS.items() if t != extension[1:]}

# Voci a parte nel menu, oltre a "Converti in".
# "key" è il nome della chiave di registro; "files": estensione -> (funzione, estensione risultato).
ACTIONS = {
    "senza-sfondo": {
        "label": "Rimuovi sfondo",
        "key": "AppConversioniSfondo",
        "suffix": "senza sfondo",
        "files": {
            e: (remove_background, "png")
            for e, targets in CONVERSIONS.items()
            if targets.get("jpg", targets.get("png")) in (to_jpg, to_png)
        },
    },
    "riduci": {
        "label": "Riduci dimensione",
        "key": "AppConversioniRiduci",
        "suffix": "ridotto",
        "files": REDUCTIONS,
    },
}
