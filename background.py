"""Rimozione dello sfondo, eseguita interamente sul computer (rembg + BiRefNet)."""
import os
from pathlib import Path

from images import open_image, prepare
from system import one_at_a_time

MODEL = "birefnet-general-lite"
# rembg salva il modello in <U2NET_HOME>/models/
os.environ["U2NET_HOME"] = str(Path(__file__).resolve().parent)


def new_session():
    """Carica il modello; la prima volta lo scarica (circa 215 MB)."""
    import onnxruntime
    import rembg

    # Senza queste cache il modello occupa circa 1 GB di RAM in meno.
    options = onnxruntime.SessionOptions()
    options.enable_cpu_mem_arena = False
    options.enable_mem_pattern = False
    return rembg.new_session(MODEL, sess_opts=options)


def remove_background(source: Path, destination: Path) -> None:
    """Scrive un PNG con lo sfondo trasparente (delle animazioni, il primo fotogramma)."""
    with one_at_a_time("sfondo"):
        import rembg
        from PIL import ImageChops

        with open_image(source) as image:
            picture, options = prepare(image)
            picture = picture.convert("RGBA")
        mask = rembg.remove(picture.convert("RGB"), session=new_session(), only_mask=True)
        # La maschera si somma alla trasparenza già presente; i colori restano quelli originali.
        picture.putalpha(ImageChops.multiply(picture.getchannel("A"), mask.convert("L")))
        picture.save(destination, "PNG", **options)
