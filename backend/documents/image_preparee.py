"""Image destinée aux agents, refaite dans le processus isolé : rectangles noirs fondus dans des pixels neufs, sans métadonnée, taille bornée.

Rien du fichier d'origine n'est recopié, sinon des pixels : ni EXIF, ni commentaire, ni profil, ni vignette, ni couleur cachée sous une transparence.
"""
from __future__ import annotations

from pathlib import Path

from .isolement import Douteux

COTES = (1568, 1344, 1120, 896, 640)   # plus grand côté, réduit jusqu'à tenir dans la taille permise
TAILLE_MAX = 3 * 1024 * 1024
PPP = 200


def _aplatir(im):
    """Pixels visibles seulement, sur fond blanc."""
    from PIL import Image
    if im.mode.startswith("I"):   # 16 bits par pixel : ramenés à 8 au lieu d'être écrêtés
        im = im.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    if im.mode in ("RGBA", "LA", "PA") or "transparency" in im.info:
        im = im.convert("RGBA")
        fond = Image.new("RGB", im.size, "white")
        fond.paste(im, mask=im.getchannel("A"))
        return fond
    return im.convert("RGB")


def _noircir(im, masques: list[dict]) -> None:
    """Bords arrondis vers l'extérieur : aucun pixel touché par un rectangle ne garde sa couleur."""
    import math

    from PIL import ImageDraw
    d = ImageDraw.Draw(im)
    for m in masques:
        x0, y0 = math.floor(m["x"] * im.width / 100), math.floor(m["y"] * im.height / 100)
        x1, y1 = math.ceil((m["x"] + m["largeur"]) * im.width / 100), math.ceil((m["y"] + m["hauteur"]) * im.height / 100)
        d.rectangle((x0, y0, max(x0, x1 - 1), max(y0, y1 - 1)), fill=(0, 0, 0))


def preparer(chemin: str, mime: str, page: int | None, masques: list[dict]) -> dict:
    """`masques` : rectangles en pourcentage de l'image telle qu'elle s'affiche."""
    import base64
    import io

    from PIL import Image, ImageOps
    if mime == "application/pdf":
        from .pdf import image_page
        im, _ = image_page(Path(chemin), page, PPP)
    else:
        from .image import ouvrir
        im = ImageOps.exif_transpose(ouvrir(Path(chemin)))
    im = _aplatir(im)
    _noircir(im, masques)   # avant la réduction, pour qu'aucune couleur masquée ne se mêle à ses voisines
    for cote in COTES:
        k = min(1, cote / max(im.size))
        taille = (max(1, round(im.width * k)), max(1, round(im.height * k)))
        neuve = Image.new("RGB", taille)
        neuve.paste(im if k == 1 else im.resize(taille, Image.Resampling.LANCZOS))
        _noircir(neuve, masques)   # après, parce que la réduction adoucit les bords
        f = io.BytesIO()
        neuve.save(f, "PNG", compress_level=6)
        if f.tell() <= TAILLE_MAX:
            return {"png": base64.b64encode(f.getvalue()).decode(), "largeur": neuve.width, "hauteur": neuve.height}
    raise Douteux("Image trop lourde, même réduite.")
