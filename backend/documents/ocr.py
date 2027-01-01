"""Lecture automatique par Tesseract, toujours après l'import et toujours dans une nouvelle révision de transcription.

Les anciennes unités restent en place : une citation faite sur la révision 1 garde son texte. `lire_image` tourne dans le
processus isolé ; `ocr` et `corriger` écrivent dans le dossier.
"""
from __future__ import annotations

import re
from pathlib import Path

from .isolement import OCR, Douteux, isoler

SEUIL_INCERTAIN = 60        # confiance Tesseract sur 100, en dessous : mot marqué incertain
SEUIL_SENSIBLE = 90         # exigence plus haute pour une heure, une négation ou une quantité
PAR_APPEL = 20
_NEGATION = re.compile(r"^\W*(ne|n['’].*|pas|plus|jamais|aucune?|rien|personne|non|sans|ni|not|no|never|none|nothing)\W*$", re.IGNORECASE)
_CHIFFRE = re.compile(r"\d")
_CHIFFRE_DOUTEUX = re.compile(r"^\W*(?=.*\d)[\dOoIlSB|.,:hH]+\W*$")


def sensible(mot: str) -> str | None:
    """Nature d'un mot dont une erreur de lecture change le sens."""
    if _NEGATION.match(mot):
        return "négation"
    if re.search(r"\d\s*[h:]\s*\d|\d+h$", mot, re.IGNORECASE):
        return "heure"
    if _CHIFFRE.search(mot) or _CHIFFRE_DOUTEUX.match(mot):
        return "quantité"
    return None


def lire_image(chemin: str, mime: str, page: int | None, langues: str = "fra", ppp: int = 300) -> dict:
    """Une page ou une image. Renvoie texte, mots situés avec confiance, mots incertains et mots à revoir à l'œil."""
    import io
    import subprocess
    if mime == "application/pdf":
        from .pdf import image_page
        im, echelle = image_page(Path(chemin), page, ppp)
        unite = "pt"
    else:
        from PIL import ImageOps

        from .image import ouvrir
        im, echelle, unite = ImageOps.exif_transpose(ouvrir(Path(chemin))), 1.0, "px"
    largeur, hauteur = im.size
    agrandi = 1.0
    if unite == "px" and max(im.size) < 1000:
        agrandi = 2.0   # petites images : Tesseract lit mal sous une vingtaine de pixels de haut
        im = im.resize((im.width * 2, im.height * 2))
    f = io.BytesIO()
    im.convert("L").save(f, "PNG", compress_level=1)
    try:
        r = subprocess.run(["tesseract", "stdin", "stdout", "-l", langues, "--dpi", str(ppp), "--psm", "3", "tsv"], input=f.getvalue(),
                           capture_output=True, timeout=OCR.delai_s - 20, check=False)
    except FileNotFoundError:
        raise Douteux("Tesseract n'est pas installé sur ce poste.") from None
    except subprocess.TimeoutExpired:
        raise Douteux("Lecture automatique interrompue : délai dépassé.") from None
    if r.returncode:
        raise Douteux("La lecture automatique a échoué sur cette page.")
    texte, mots, ligne_prec, bloc_prec = "", [], None, None
    for x in r.stdout.decode("utf-8", "replace").splitlines()[1:]:
        c = x.split("\t")
        if len(c) < 12 or c[0] != "5" or not c[11].strip():
            continue
        ligne, bloc = tuple(c[2:5]), tuple(c[2:4])
        if texte:
            texte += "\n\n" if bloc != bloc_prec else "\n" if ligne != ligne_prec else " "
        ligne_prec, bloc_prec = ligne, bloc
        g, h, l, ht = (int(v) / agrandi / echelle for v in c[6:10])
        debut = len(texte)
        texte += c[11].strip()
        mots.append([debut, len(texte), round(g, 1), round(h, 1), round(g + l, 1), round(h + ht, 1), round(float(c[10]))])
    incertains, revue = [], []
    for m in mots:
        t, s = texte[m[0]:m[1]], sensible(texte[m[0]:m[1]])
        if m[6] < SEUIL_INCERTAIN:
            incertains.append([m[0], m[1]])
        if s and m[6] < SEUIL_SENSIBLE:
            revue.append({"debut": m[0], "fin": m[1], "texte": t, "nature": s, "confiance": m[6]})
    # Une heure coupée par l'espacement (« 21 h 04 ») a un « h » isolé : s'il est mal lu, l'heure entière est à revoir.
    for a, b in zip(mots, mots[1:]):
        if re.fullmatch(r"\W*[hH]\W*", texte[b[0]:b[1]]) and b[6] < SEUIL_SENSIBLE and _CHIFFRE.search(texte[a[0]:a[1]]):
            revue.append({"debut": a[0], "fin": b[1], "texte": texte[a[0]:b[1]], "nature": "heure", "confiance": b[6]})
    return {"texte": texte, "mots": mots, "incertains": incertains, "revue": revue,
            "confiance_min": min((m[6] for m in mots), default=None), "largeur": round(largeur / echelle, 1), "hauteur": round(hauteur / echelle, 1),
            "unite": unite, "langues": langues, "ppp": ppp}


# --- Écriture dans le dossier ----------------------------------------------------------------------

def en_attente(ctx, s) -> list:
    from sqlalchemy import select

    from backend.storage.models import Unite
    us = ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev).order_by(Unite.type, Unite.numero))
    return [u for u in us if (u.geometrie or {}).get("ocr") == "en_attente"]


def ocr(ctx, source: str, unites: list[str] | None = None, *, langues: str | None = None, limite: int = PAR_APPEL) -> dict:
    """Lit les unités demandées, ou celles en attente. La lecture se fait avant de prendre le verrou du dossier."""
    from sqlalchemy import select

    from backend.domain import droits
    from backend.domain.erreurs import Invalide
    from backend.storage import depot, fichiers
    from backend.storage.models import Contenu, Unite

    from .revisions import nouvelle_revision
    ctx.exiger(droits.ECRIRE)
    s = depot.source(ctx, source)
    c = ctx.db.get(Contenu, s.contenu_id)
    if c.mime not in ("application/pdf", "image/png", "image/jpeg"):
        raise Invalide("La lecture automatique ne concerne que les pages PDF et les images.", support=s.support)
    langues = langues or {"en": "eng", "fr": "fra"}.get((s.langue or ctx.case.langue or "fr")[:2], "fra+eng")
    if langues not in ("fra", "eng", "fra+eng", "eng+fra"):
        raise Invalide("Langue de lecture indisponible.", disponibles=["fra", "eng", "fra+eng"])
    if unites is None:
        cibles = en_attente(ctx, s)
        if not cibles:
            return {"source": s.code, "rev": s.transcription_rev, "lues": [], "echecs": {}, "restantes": 0, "etat": s.etat, "impacts": []}
    else:
        trouvees = {u.repere: u for u in ctx.db.scalars(select(Unite).where(
            Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.repere.in_(unites), Unite.type.in_(("page", "image"))))}
        if inconnus := sorted(set(unites) - set(trouvees)):
            raise Invalide("Unités inconnues dans cette pièce.", unites=inconnus)
        cibles = [trouvees[r] for r in dict.fromkeys(unites)]
        corrigees = [u.repere for u in cibles if u.moteur == "correction"]
        if corrigees:
            raise Invalide("Une correction humaine ne peut pas être remplacée par une lecture automatique.", unites=corrigees)
    chemin, changees, echecs = str(fichiers.ouvrir(c.chemin)), {}, {}
    for u in cibles[:max(1, limite)]:
        try:
            r = isoler("ocr", {"chemin": chemin, "mime": c.mime, "page": u.numero if u.type == "page" else None, "langues": langues}, OCR)
        except Douteux as e:
            echecs[u.repere] = str(e)
            continue
        garde = {k: v for k, v in u.geometrie.items() if k in ("rotation", "orientation_exif", "imprimee", "imprimee_par", "texte_sur_image")}
        geo = {**garde, "largeur": r["largeur"], "hauteur": r["hauteur"], "unite": r["unite"], "ocr": "fait", "mots": r["mots"],
               "incertains": r["incertains"], "revue_visuelle": r["revue"], "langues": langues, "ppp": r["ppp"]}
        conf = r["confiance_min"]
        changees[(u.type, u.numero)] = {"texte": r["texte"], "moteur": "tesseract", "geometrie": geo, "illisible": False,
                                        "confiance": None if conf is None else conf / 100, "brut": u.texte or None}
    for u in cibles[:max(1, limite)]:
        if u.repere in echecs:
            changees[(u.type, u.numero)] = {"texte": u.texte, "moteur": u.moteur, "confiance": u.confiance, "brut": u.brut,
                                            "illisible": not u.texte.strip(), "geometrie": {**u.geometrie, "ocr": "echec", "motif": echecs[u.repere]}}
    res = nouvelle_revision(ctx, s, changees, motif="lecture automatique", garder_humain=True)
    return {"source": s.code, **res, "lues": [u.repere for u in cibles if (u.type, u.numero) in changees and u.repere not in echecs], "echecs": echecs,
            "restantes": len(en_attente(ctx, s)), "etat": s.etat}
