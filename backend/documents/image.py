"""PNG et JPEG. L'EXIF est une métadonnée déclarée par l'appareil ou un logiciel, jamais une vérité sur la prise de vue."""
from __future__ import annotations

from pathlib import Path

from .extraction import Extraction, UniteExtraite, lecteur
from .isolement import Douteux

MAX_PIXELS = 100_000_000


def ouvrir(chemin: Path):
    from PIL import Image, UnidentifiedImageError
    Image.MAX_IMAGE_PIXELS = None  # le contrôle ci-dessous se fait avant tout décodage
    try:
        im = Image.open(chemin, formats=("PNG", "JPEG"))
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError):
        raise Douteux("Image endommagée ou d'un autre type que celui annoncé.") from None
    if im.width * im.height > MAX_PIXELS:
        raise Douteux(f"Image de {im.width} × {im.height} pixels, au-delà de la limite de {MAX_PIXELS}.")
    return im


@lecteur("image/png", "image/jpeg")
def lire(chemin: Path) -> Extraction:
    from PIL import ExifTags
    im = ouvrir(chemin)
    exif, orientation = {}, 1
    try:
        e = im.getexif()
        orientation = e.get(0x0112, 1)
        for bloc in (e, e.get_ifd(0x8769)):
            for k, v in bloc.items():
                nom = ExifTags.TAGS.get(k)
                if nom and isinstance(v, (str, int, float)) and nom not in ("ExifOffset", "GPSInfo"):
                    exif[nom] = str(v)[:200]
        gps = e.get_ifd(0x8825)
        if gps:
            exif["GPS"] = ", ".join(f"{ExifTags.GPSTAGS.get(k, k)} {v}" for k, v in gps.items() if not isinstance(v, bytes))[:300]
    except Exception:  # noqa: BLE001 - un EXIF illisible ne rend pas l'image illisible
        exif = {"lecture": "bloc EXIF illisible"}
    try:
        im.load()
    except (OSError, SyntaxError, ValueError):
        raise Douteux("Image tronquée : le décodage échoue avant la fin.") from None
    avert = ["Texte éventuel de l'image non lu : lecture automatique en attente."]
    if exif:
        avert.append("Métadonnées EXIF déclarées par le fichier : elles se modifient sans trace et ne datent ni ne situent rien à elles seules.")
    geo = {"largeur": im.width, "hauteur": im.height, "unite": "px", "orientation_exif": orientation, "ocr": "en_attente"}
    return Extraction("image", [UniteExtraite("image", 1, "img1", moteur="aucun", geometrie=geo)], "partiel", {"image": 1},
                      {"exif_declare": exif, "format": im.format, "mode": im.mode}, avert)
