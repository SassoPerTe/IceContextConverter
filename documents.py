"""Conversioni tra Word (.docx), PDF e Markdown.

Ogni funzione riceve (sorgente, destinazione). Le librerie pesanti sono importate
dentro le funzioni, così install.py resta leggero.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import quote

TIMEOUT = 180

# La CSP impedisce a un documento di eseguire script o caricare altro in Edge.
PAGE_HEADER = """<meta http-equiv="Content-Security-Policy"
      content="default-src 'none'; img-src data:; style-src 'unsafe-inline'">
<style>
  @page { size: A4; margin: 20mm; }
  html { background: white; }
  body { font-family: Calibri, "Segoe UI", sans-serif; font-size: 11pt; line-height: 1.45;
         color: black; font-variant-ligatures: none; max-width: none; margin: 0; padding: 0; overflow-wrap: break-word; }
  h1, h2, h3, h4 { line-height: 1.2; break-after: avoid; }
  img { max-width: 100%; height: auto; }
  table { display: table; width: auto; border-collapse: collapse; margin: 1em 0; overflow: visible; }
  th, td { border: 1px solid #999; padding: 4px 8px; }
  tr, img { break-inside: avoid; }
  pre { background: #f4f4f4; padding: 8px; white-space: pre-wrap; }
  code { font-family: Consolas, monospace; font-size: 10pt; }
  blockquote { border-left: 3px solid #bbb; margin-left: 0; padding-left: 12px; color: #444; }
  a { color: #0645ad; }
</style>
"""


def run(command: list, cwd: Path = None) -> None:
    result = subprocess.run(
        command, cwd=cwd, capture_output=True, timeout=TIMEOUT,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", "replace").strip()[-800:])


def pandoc(*arguments, cwd: Path = None) -> None:
    import pypandoc

    run([pypandoc.get_pandoc_path(), *map(str, arguments)], cwd=cwd)


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


def find_edge() -> Path:
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        edge = Path(os.environ.get(variable, "")) / "Microsoft/Edge/Application/msedge.exe"
        if edge.is_file():
            return edge
    raise RuntimeError("Microsoft Edge non trovato: serve per creare i PDF")


def to_pdf(source: Path, input_format: str, destination: Path) -> None:
    """Documento -> pagina HTML (pandoc) -> PDF (stampa di Edge senza finestra)."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        work = Path(folder)
        header, page, pdf = work / "header.html", work / "page.html", work / "out.pdf"
        header.write_text(PAGE_HEADER, encoding="utf-8")
        if input_format != "docx":
            text = work / "input.md"
            text.write_text(read_text(source), encoding="utf-8")
        else:
            text = source
        pandoc(
            text, "-f", input_format, "-t", "html5", "--standalone", "--embed-resources",
            f"--resource-path={source.parent}", "--include-in-header", header,
            "--metadata", f"pagetitle={source.stem}", "-o", page, cwd=source.parent,
        )
        # Profilo separato: altrimenti un Edge già aperto può "rubare" il lavoro.
        run([
            str(find_edge()), "--headless", "--disable-gpu", "--no-first-run",
            f"--user-data-dir={work / 'profile'}", "--no-pdf-header-footer",
            f"--print-to-pdf={pdf}", page.as_uri(),
        ])
        if not pdf.is_file() or pdf.stat().st_size == 0:
            raise RuntimeError("Edge non ha prodotto il PDF")
        shutil.copyfile(pdf, destination)


def markdown_to_pdf(source: Path, destination: Path) -> None:
    to_pdf(source, "gfm", destination)


def docx_to_pdf(source: Path, destination: Path) -> None:
    to_pdf(source, "docx", destination)


def markdown_to_docx(source: Path, destination: Path) -> None:
    with tempfile.TemporaryDirectory() as folder:
        text = Path(folder) / "input.md"
        text.write_text(read_text(source), encoding="utf-8")
        pandoc(
            text, "-f", "gfm", "-t", "docx", f"--resource-path={source.parent}",
            "-o", destination, cwd=source.parent,
        )


def new_media_folder(source: Path) -> Path:
    """Crea una cartella nuova per le immagini, accanto al file."""
    number = 0
    while True:
        suffix = f" ({number})" if number else ""
        folder = source.with_name(f"{source.stem}_media{suffix}")
        try:
            folder.mkdir()
            return folder
        except FileExistsError:
            number += 1


def docx_to_markdown(source: Path, destination: Path) -> None:
    media = new_media_folder(source)
    try:
        # Percorso relativo: i collegamenti restano validi spostando file e cartella.
        pandoc(
            source, "-f", "docx", "-t", "gfm", "--wrap=none",
            f"--extract-media={media.name}", "-o", destination, cwd=source.parent,
        )
    except BaseException:
        shutil.rmtree(media, ignore_errors=True)
        raise
    if not any(media.iterdir()):
        media.rmdir()


def open_pdf(source: Path):
    """Apre il PDF e rifiuta quelli da cui non si può estrarre testo."""
    import pymupdf

    document = pymupdf.open(source)
    if document.needs_pass:
        document.close()
        raise ValueError("Il PDF è protetto da password")
    if not any(page.get_text().strip() for page in document):
        document.close()
        raise ValueError("Il PDF non contiene testo (forse è una scansione: servirebbe l'OCR)")
    return document


def pdf_to_markdown(source: Path, destination: Path) -> None:
    import pymupdf4llm

    # La modalità classica riconosce le tabelle meglio di quella "layout".
    pymupdf4llm.use_layout(False)

    with open_pdf(source) as document, tempfile.TemporaryDirectory() as folder:
        images = Path(folder).resolve().as_posix()
        text = pymupdf4llm.to_markdown(document, write_images=True, image_path=images)
        extracted = sorted(Path(folder).iterdir())
        if extracted:
            media = new_media_folder(source)
            for image in extracted:
                shutil.copy(image, media / image.name)
                for written in (f"{images}/{image.name}", str(Path(folder) / image.name)):
                    text = text.replace(written, f"{quote(media.name)}/{quote(image.name)}")
        destination.write_text(text, encoding="utf-8")


def pdf_to_images(source: Path, folder: Path, extension: str) -> None:
    """Un'immagine per pagina, a 200 DPI (meno per pagine molto grandi)."""
    import pymupdf

    with pymupdf.open(source) as document:
        if document.needs_pass:
            raise ValueError("Il PDF è protetto da password")
        digits = max(3, len(str(document.page_count)))
        for number, page in enumerate(document, 1):
            longest = max(page.rect.width, page.rect.height)
            zoom = min(200 / 72, 6000 / longest)
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            name = folder / f"{source.stem}-{number:0{digits}d}.{extension}"
            options = {"jpg_quality": 92} if extension == "jpg" else {}
            pixmap.save(str(name), **options)


def pdf_to_jpg(source: Path, folder: Path) -> None:
    pdf_to_images(source, folder, "jpg")


def pdf_to_png(source: Path, folder: Path) -> None:
    pdf_to_images(source, folder, "png")


# convert.py passa a queste funzioni una cartella invece di un file.
pdf_to_jpg.makes_pages = pdf_to_png.makes_pages = True


def fix_hyperlinks(path: Path) -> None:
    """pdf2docx annida i collegamenti dentro un "run": Word non lo ammette."""
    import docx
    from docx.oxml.ns import qn

    document = docx.Document(str(path))
    for link in list(document.element.iter(qn("w:hyperlink"))):
        run_element = link.getparent()
        if run_element.tag != qn("w:r"):
            continue
        run_element.addnext(link)
        if all(child.tag == qn("w:rPr") for child in run_element):
            run_element.getparent().remove(run_element)
    document.save(str(path))


def pdf_to_docx(source: Path, destination: Path) -> None:
    from pdf2docx import Converter

    open_pdf(source).close()
    converter = Converter(str(source))
    try:
        converter.convert(str(destination), ignore_page_error=False)
    finally:
        converter.close()
    fix_hyperlinks(destination)
