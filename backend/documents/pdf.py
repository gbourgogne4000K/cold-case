"""PDF : texte natif, rectangles de mots, rotation, page imprimée, et repérage des pages à lire par OCR.

Coordonnées : points, origine en haut à gauche de la page telle qu'elle s'affiche (rotation appliquée).
Un mot = [debut, fin, x0, y0, x1, y1] ; debut et fin sont des points de code dans le texte de l'unité.
"""
from __future__ import annotations

import re
from pathlib import Path

from .extraction import Extraction, UniteExtraite, lecteur
from .isolement import Douteux, Protege

MAX_PAGES = 5000
MAX_PIXELS = 40_000_000
_PAGE_IMPRIMEE = re.compile(r"^\W*(?:page|p\.?|folio|f°)?\s*(\d{1,5})\s*(?:(?:/|sur|de)\s*\d{1,5})?\W*$", re.IGNORECASE)
_ACTIFS = {b"/JavaScript": "script", b"/Launch": "lancement de programme", b"/EmbeddedFile": "fichier joint", b"/RichMedia": "contenu multimédia"}


def _ouvrir(chemin: Path):
    import pypdfium2 as pdfium
    try:
        return pdfium.PdfDocument(str(chemin))
    except pdfium.PdfiumError as e:
        if "password" in str(e).lower():
            raise Protege("PDF protégé par un mot de passe. Aucun texte n'a été lu.") from None
        raise Douteux("PDF endommagé ou mal formé.") from None


def _lire_page(page) -> tuple[str, list[list], dict]:
    import ctypes

    import pypdfium2.raw as c
    rot = page.get_rotation() % 360
    gauche, bas, droite, haut = page.get_cropbox()
    lp, hp = droite - gauche, haut - bas

    def afficher(x0, y0, x1, y1):
        # Repère de page (origine en bas) vers la page affichée.
        x0, x1, y0, y1 = x0 - gauche, x1 - gauche, y0 - bas, y1 - bas
        a, b, d, e = {0: (x0, hp - y1, x1, hp - y0), 90: (y0, x0, y1, x1), 180: (lp - x1, y0, lp - x0, y1),
                      270: (hp - y1, lp - x1, hp - y0, lp - x0)}[rot]
        return [round(a, 1), round(b, 1), round(d, 1), round(e, 1)]

    tp = page.get_textpage()
    texte, mots, courant = [], [], None
    g, d, b, h = (ctypes.c_double() for _ in range(4))
    haute = None
    for i in range(tp.count_chars()):
        u = c.FPDFText_GetUnicode(tp.raw, i)
        if 0xD800 <= u < 0xDC00:
            haute = u
            continue
        if 0xDC00 <= u < 0xE000:
            u = 0x10000 + ((haute - 0xD800) << 10) + (u - 0xDC00) if haute else 0xFFFD
        haute = None
        car = {2: "-", 13: "", 0: ""}.get(u, chr(u))
        if not car:
            continue
        if car.isspace():
            courant = None
        else:
            c.FPDFText_GetCharBox(tp.raw, i, g, d, b, h)
            r = (g.value, b.value, d.value, h.value)
            if courant is None:
                courant = [len(texte), len(texte), *r]
                mots.append(courant)
            courant[1] = len(texte) + 1
            courant[2:] = [min(courant[2], r[0]), min(courant[3], r[1]), max(courant[4], r[2]), max(courant[5], r[3])]
        texte.append(car)
    tp.close()
    l, ht = page.get_size()
    return "".join(texte), [[m[0], m[1], *afficher(*m[2:])] for m in mots], {"largeur": round(l, 1), "hauteur": round(ht, 1), "rotation": rot, "unite": "pt"}


def _part_image(page) -> float:
    import pypdfium2.raw as c
    l, h = page.get_size()
    aire = 0.0
    for o in page.get_objects(filter=[c.FPDF_PAGEOBJ_IMAGE], max_depth=3):
        x0, y0, x1, y1 = o.get_bounds() if hasattr(o, "get_bounds") else o.get_pos()
        aire += max(0.0, x1 - x0) * max(0.0, y1 - y0)
    return min(1.0, aire / (l * h)) if l and h else 0.0


@lecteur("application/pdf")
def lire(chemin: Path) -> Extraction:
    doc = _ouvrir(chemin)
    total = len(doc)
    if total == 0:
        raise Douteux("PDF sans page.")
    avert, unites, attente = [], [], []
    octets = chemin.read_bytes()
    actifs = [nom for cle, nom in _ACTIFS.items() if cle in octets]
    if doc.count_attachments() and "fichier joint" not in actifs:
        actifs.append("fichier joint")
    if actifs:
        avert.append(f"Contenu actif ou joint présent ({', '.join(actifs)}) : jamais exécuté ni ouvert.")
    for i in range(min(total, MAX_PAGES)):
        u = UniteExtraite("page", i + 1, f"p{i + 1}")
        unites.append(u)
        try:
            page = doc[i]
            brut, mots, geo = _lire_page(page)
            part = _part_image(page)
        except Exception:  # noqa: BLE001 - une page abîmée ne condamne pas les autres
            u.illisible, u.geometrie = True, {"motif": "Page endommagée."}
            avert.append(f"p{i + 1} : page endommagée, non lue.")
            continue
        u.texte, u.brut, u.geometrie = brut.rstrip(), None, geo
        if mots:
            geo["mots"] = mots
        _page_imprimee(doc, i, u)
        if not u.texte.strip():
            if part > 0.02:
                u.moteur, geo["ocr"] = "aucun", "en_attente"
                attente.append(i + 1)
            else:
                geo["blanche"] = True
        elif part > 0.6:
            geo["texte_sur_image"] = True
        page.close()
    sur_image = [u.repere for u in unites if u.geometrie.get("texte_sur_image")]
    if sur_image:
        avert.append(f"Texte posé sur une image de page ({', '.join(sur_image[:10])}{'…' if len(sur_image) > 10 else ''}) : "
                     "il peut venir d'une lecture automatique antérieure, à contrôler sur l'image.")
    if attente:
        avert.append(f"{len(attente)} page(s) sans texte natif : lecture automatique en attente.")
    if total > MAX_PAGES:
        avert.append(f"Lecture arrêtée à {MAX_PAGES} pages sur {total}.")
    etat = "partiel" if attente or total > MAX_PAGES or any(u.illisible for u in unites) else "pret"
    if all(u.illisible for u in unites):
        etat = "illisible"
    meta = {"pages_fichier": total, "declare": {k: str(v)[:300] for k, v in doc.get_metadata_dict(skip_empty=True).items()}}
    return Extraction("pdf", unites, etat, {"page": total}, meta, avert)


def _page_imprimee(doc, i: int, u: UniteExtraite) -> None:
    """Numéro écrit sur la page, s'il est isolé en tête ou en pied. Une étiquette du fichier passe après l'écrit."""
    lignes = [x for x in u.texte.splitlines() if x.strip()]
    for candidat in ([lignes[-1], lignes[0]] if lignes else []):
        m = _PAGE_IMPRIMEE.match(candidat)
        if m:
            u.geometrie["imprimee"], u.geometrie["imprimee_par"] = m[1], "ligne isolée"
            return
    etiquette = doc.get_page_label(i)
    if etiquette:
        u.geometrie["imprimee"], u.geometrie["imprimee_par"] = etiquette[:20], "étiquette du fichier"


def image_page(chemin: Path, page: int, ppp: int):
    """Image Pillow d'une page, résolution réduite si la page est démesurée. Renvoie aussi les pixels par point."""
    doc = _ouvrir(chemin)
    if not 1 <= page <= len(doc):
        raise Douteux("Page hors du document.")
    p = doc[page - 1]
    l, h = p.get_size()
    echelle = ppp / 72
    if l * h * echelle ** 2 > MAX_PIXELS:
        echelle = (MAX_PIXELS / (l * h)) ** 0.5
    return p.render(scale=echelle).to_pil(), echelle


def rendre_page(chemin: str, page: int, ppp: int = 110) -> dict:
    """PNG d'une page, pour la revue visuelle."""
    import base64
    import io
    im, _ = image_page(Path(chemin), page, ppp)
    f = io.BytesIO()
    im.save(f, "PNG")
    return {"png": base64.b64encode(f.getvalue()).decode(), "largeur": im.width, "hauteur": im.height}
