"""Lots fictifs fournis avec le logiciel. Les pièces et le corrigé sont rangés dans deux dossiers distincts et ne se rejoignent qu'ici."""
from __future__ import annotations

import datetime as dt
import hashlib
import json

from backend.config import RACINE
from backend.domain.erreurs import Introuvable, Invalide

from . import campagnes

BASE = RACINE / "fixtures" / "evaluation"


def disponibles() -> list[dict]:
    return [{"lot": n, "cas": len(json.loads((BASE / n / "cas.json").read_text(encoding="utf-8"))["cas"]), "usage": u}
            for n, u in (("pilote", "Mise au point du dispositif."), ("reserve", "Lot tenu à l'écart du développement. Ne l'ouvrez que pour une campagne avec des lecteurs, une seule fois."))
            if (BASE / n / "cas.json").is_file()]


def deposer(a: campagnes.Acces, lot: str) -> list[str]:
    if lot != a.campagne.lot:
        raise Invalide("Le lot pilote et le lot de réserve ne se mélangent pas dans une campagne.")
    f = BASE / lot / "cas.json"
    if not f.is_file():
        raise Introuvable("Lot introuvable.")
    res = []
    for c in json.loads(f.read_text(encoding="utf-8"))["cas"]:
        cote = json.loads((BASE / "corriges" / lot / f"{c['code']}.json").read_text(encoding="utf-8"))
        pieces, octets = [], []
        for p in c.pop("pieces"):
            brut = (BASE / lot / c["code"] / p["fichier"]).read_bytes()
            octets.append(hashlib.sha256(brut).hexdigest())
            pieces.append({"texte": brut.decode(), "disponible_le": dt.date.fromisoformat(p["disponible_le"])})
        pieces += [{"texte": p["texte"], "disponible_le": dt.date.fromisoformat(p["disponible_le"]), "reservee": True, "nom": p["nom"]} for p in cote["pieces"]]
        res.append(campagnes.ajouter_cas(a, campagnes.CasCommun(**c, corrige=cote["corrige"]), pieces, octets=octets).code)
    return res
