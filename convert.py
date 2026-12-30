"""Uso: convert.py <formato_o_azione> <file>"""
import ctypes
import os
import sys
import tempfile
from pathlib import Path

from converters import ACTIONS, CONVERSIONS
from media import Cancelled


def reserve_output(source: Path, stem: str, extension: str) -> Path:
    """Crea un file vuoto con un nome libero, senza mai sovrascrivere nulla."""
    number = 0
    while True:
        suffix = f" ({number})" if number else ""
        candidate = source.with_name(f"{stem}{suffix}.{extension}")
        try:
            candidate.open("xb").close()
            return candidate
        except FileExistsError:
            number += 1


def place(temporary: Path, source: Path, stem: str, extension: str) -> Path:
    output = reserve_output(source, stem, extension)
    try:
        os.replace(temporary, output)
    except OSError:
        output.unlink(missing_ok=True)
        raise
    return output


def convert_pages(source: Path, extension: str, converter) -> Path:
    """Una pagina dà un file; più pagine danno una cartella con un file ciascuna."""
    with tempfile.TemporaryDirectory(dir=source.parent) as name:
        pages = Path(name) / "pagine"
        pages.mkdir()
        converter(source, pages)
        files = sorted(pages.iterdir())
        if len(files) == 1:
            return place(files[0], source, source.stem, extension)
        number = 0
        while True:
            suffix = f" ({number})" if number else ""
            folder = source.with_name(f"{source.stem} pagine{suffix}")
            if not folder.exists():
                try:
                    pages.rename(folder)
                    return folder
                except FileExistsError:
                    pass
            number += 1


def convert(source: Path, target: str) -> Path:
    extension, stem = target, source.stem
    if target in ACTIONS:
        action = ACTIONS[target]
        converter, extension = action["files"].get(source.suffix.lower(), (None, None))
        stem = f"{source.stem} {action['suffix']}"
    else:
        converter = CONVERSIONS.get(source.suffix.lower(), {}).get(target)
    if converter is None:
        raise ValueError(f"Operazione '{target}' non supportata per i file {source.suffix}")
    if getattr(converter, "makes_pages", False):
        return convert_pages(source, extension, converter)

    # Si scrive su un file temporaneo: se qualcosa va storto non resta un file a metà.
    handle, name = tempfile.mkstemp(dir=source.parent, suffix=".tmp")
    os.close(handle)
    temporary = Path(name)
    try:
        converter(source, temporary)
        return place(temporary, source, stem, extension)
    finally:
        temporary.unlink(missing_ok=True)


def main() -> int:
    # Con pythonw stdout/stderr non esistono: alcune librerie ci scrivono comunque.
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")
    try:
        target, path = sys.argv[1], Path(sys.argv[2])
        convert(path, target)
        return 0
    except Cancelled:
        return 0
    except Exception as error:
        # Avviato con pythonw non c'è una console: l'errore va mostrato in una finestra.
        message = f"{' '.join(sys.argv[2:])}\n\n{error}"
        ctypes.windll.user32.MessageBoxW(None, message, "Conversione non riuscita", 0x10)
        return 1


if __name__ == "__main__":
    sys.exit(main())
