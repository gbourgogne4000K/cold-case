"""Exports conservés : objet EXP versionné, fichier privé hors dépôt, obsolescence suivie par les dépendances."""
from __future__ import annotations

import hashlib
import io

from backend.domain import droits
from backend.domain.contexte import Ctx
from backend.domain.erreurs import EnAttente, Interdit, Introuvable, Invalide
from backend.storage import depot, fichiers
from backend.storage.depot import Dep

INTERNES = ("chemin", "manifeste")   # emplacement du fichier et contenu détaillé d'une archive : jamais rendus par les routes
TYPES = {"zip": "application/zip", "md": "text/markdown; charset=utf-8", "pdf": "application/pdf", "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
         "json": "application/json", "csv": "text/csv; charset=utf-8"}


def conserver(ctx: Ctx, genre: str, ext: str, octets: bytes, *, deps: list[str], expurge: bool, infos: dict | None = None) -> depot.Vue:
    """Le nom téléchargé ne porte que des codes : ni titre, ni pseudonyme."""
    ctx.exiger(droits.EXPORTER)
    tmp, sha, taille = fichiers.recevoir(ctx.case.id, io.BytesIO(octets))
    return depot.creer(ctx, "EXP", {"genre": genre, "ext": ext, "sha256": sha, "taille": taille, "chemin": fichiers.finaliser(ctx.case.id, tmp), "expurge": expurge,
                                    "revision_dossier": ctx.case.revision, "validation": None, **(infos or {})},
                       titre=genre, etat="a_relire" if expurge else "restreint", deps=[Dep(d, "derivation") for d in dict.fromkeys(deps)], motif=f"export {genre}")


def lire(ctx: Ctx, code: str) -> tuple[bytes, str, str]:
    """Droits revérifiés au téléchargement. Un export expurgé périmé ne sort plus sans nouvelle revue."""
    ctx.exiger(droits.EXPORTER)
    v = depot.objet(ctx, code)
    if v.objet.categorie != "EXP":
        raise Invalide(f"{code} n'est pas un export.")
    d = v.donnees
    if v.objet.a_reexaminer:
        raise EnAttente(f"{code} est périmé : {v.objet.motif_reexamen or 'une pièce a changé'}. Produisez une nouvelle version.")
    if not d.get("chemin") or not fichiers.du_dossier(ctx.case.id, d["chemin"]):
        raise Introuvable(f"Le fichier de {code} n'est pas dans cette copie du dossier. Produisez un nouvel export.")
    o = fichiers.ouvrir(d["chemin"]).read_bytes()
    if hashlib.sha256(o).hexdigest() != d["sha256"]:
        raise Interdit("Le fichier conservé a été altéré.")
    depot.auditer(ctx.db, "telechargement_export", user=ctx.user, case=ctx.case, objet=code, correlation=ctx.correlation)
    return o, TYPES[d["ext"]], f"{ctx.case.code}-{code}.{d['ext']}"
