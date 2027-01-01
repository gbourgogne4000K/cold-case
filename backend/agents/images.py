"""Images jointes à une tâche d'agent : seulement celles que le plan nomme, et seulement si une personne a vérifié leur masquage ici.

Aucun repérage de noms ne lit une image. La confirmation humaine est donc une condition dure, relue avant chaque départ, avec l'empreinte des octets.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field

from backend.documents import preparation
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Interdit
from backend.storage import depot, fichiers
from backend.storage.models import Contenu

from . import masquage

PAR_PLAN = 6
JETONS = 5000        # majorant par image et par appel
LECTEURS = frozenset({"R03", "R08", "R14"})   # les deux lectures des pièces, et le rôle qui tient les photographies
MENTION = "Le repérage automatique des noms ne lit pas les images. Seule la vérification faite par une personne les couvre : regardez chaque image avant d'accorder l'envoi."
CONSIGNE = (
    "Chaque image suit la demande, précédée de son repère. Ce que tu en dis est une lecture d'image : décris ce qui s'y voit, sans l'interpréter, et n'identifie personne. "
    "Un rectangle noir est un masque posé avant l'envoi : ne suppose pas ce qu'il cache. Un élément absent du cadre ne se dit pas absent des lieux. "
    "Toute citation d'une image donne sa zone, sous la forme « repère#zone=gauche/haut/largeur/hauteur », en pourcentage de l'image depuis son coin haut gauche, "
    "par exemple #zone=10/20/30/15. L'image entière s'écrit #zone=0/0/100/100. Si M25 est demandé, M25.1 inscrit la vue et M25.3 dit où chaque objet s'y voit, dans « passage ».")


@dataclass(frozen=True)
class Jointe:
    ref: str            # « S004@1:img1 »
    alias: str          # repère montré à l'agent
    source: str
    empreinte: str
    largeur: int
    hauteur: int
    verification: dict  # qui a confirmé, quand, combien de rectangles, d'après quelle pièce
    octets: bytes = field(repr=False)


def du_lot(lot: list[dict]) -> list[dict]:
    return [x for x in lot if x.get("image")]


def sans(lot: list[dict]) -> list[dict]:
    """Le même lot, pour une tâche qui ne regarde pas les images."""
    return [{k: v for k, v in x.items() if k != "image"} for x in lot]


def recoit(role: str, operations: list[str]) -> bool:
    return role in LECTEURS and (role != "R08" or bool({"M25.1", "M25.3"} & set(operations)))


def nommer(ctx: Ctx, code: str) -> str:
    """Empreinte d'une image nommée dans un plan. Ce qui n'a pas été préparé ne s'ajoute pas."""
    s = depot.source(ctx, code)
    if m := preparation.refus(ctx, s):
        raise Interdit(f"{code} ne peut pas être jointe : {m}.", ref=code)
    return s.meta["preparation"]["sha256"]


def remplacees(ctx: Ctx, codes: list[str]) -> dict[str, str]:
    """Photos d'origine interdites d'envoi dont la version préparée est choisie : dans un lot pris en entier, la seconde tient la place de la première. Le plan le dit."""
    res = {}
    for c in codes:
        o = preparation.original(ctx, depot.source(ctx, c))
        if o is not None and o.support == "image" and not (o.transmissible and o.droit in preparation.TRANSMISSIBLES):
            res.setdefault(o.code, c)
    return res


def _refus(ctx: Ctx, x: dict, masques: masquage.Masques) -> str | None:
    s = depot.source(ctx, x["source"])
    if m := preparation.refus(ctx, s):
        return m
    p = s.meta["preparation"]
    if p["sha256"] != x["image"]:
        return "l'image n'est plus celle du plan"
    # Un passage masqué dans le texte peut se lire sur l'image de la même page, et rien ne permet au serveur de le vérifier.
    if masques.touche(f"{s.code}:{preparation.REPERE}") or masques.touche(f"{p['original']}:{f'p{p['page']}' if p['page'] else preparation.REPERE}"):
        return "un passage de cette page est masqué dans M02, et le serveur ne peut pas vérifier que l'image le cache"
    return None


def refus(ctx: Ctx, lot: list[dict], masques: masquage.Masques | None = None) -> list[dict]:
    images = du_lot(lot)
    if not images:
        return []
    masques = masques or masquage.charger(ctx)
    return [{"source": x["source"], "motif": m} for x in images if (m := _refus(ctx, x, masques))]


def charger(ctx: Ctx, lot: list[dict], alias: dict[str, str], masques: masquage.Masques) -> list[Jointe]:
    """Octets relus sur le disque et comparés à l'empreinte vérifiée par la personne. Le moindre écart arrête la tâche."""
    if r := refus(ctx, lot, masques):
        raise Interdit("Image refusée : " + " ; ".join(f"{x['source']}, {x['motif']}" for x in r) + ".")
    inverse, res = {v: k for k, v in alias.items()}, []
    for x in sorted(du_lot(lot), key=lambda x: inverse.get(x["source"], x["source"])):
        s = depot.source(ctx, x["source"])
        octets = fichiers.ouvrir(ctx.db.get(Contenu, s.contenu_id).chemin).read_bytes()
        if hashlib.sha256(octets).hexdigest() != x["image"]:
            raise Interdit(f"Image refusée : le fichier de {s.code} n'est plus celui qui a été vérifié.")
        p, u = s.meta["preparation"], depot._unite(ctx, s, x["rev"], preparation.REPERE, s.code)
        suite = f"@{x['rev']}:{preparation.REPERE}"
        res.append(Jointe(s.code + suite, inverse.get(s.code, s.code) + suite, s.code, x["image"], int(u.geometrie["largeur"]), int(u.geometrie["hauteur"]),
                          {"par": p["par"], "le": p["le"], "rectangles": len(p["masques"]), "original": p["original"], "page": p["page"]}, octets))
    return res


def montrer(images: list[Jointe]) -> list[dict]:
    """Pour l'aperçu d'envoi. Les octets se lisent par la pièce : ce sont les mêmes, empreinte à l'appui."""
    return [{"ref": x.ref, "montre": x.alias, "source": x.source, "empreinte": x.empreinte, "largeur": x.largeur, "hauteur": x.hauteur, "verification": x.verification} for x in images]
