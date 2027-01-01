"""États successifs d'un objet depuis des observations datées. Une vue masquée n'apporte aucun état."""
from __future__ import annotations

from collections.abc import Mapping, Sequence

from .exact import exact, rendre

VERSION = "1.0"


def encadrer(observations: Sequence[Mapping]) -> dict:
    """Encadre chaque changement entre le dernier état attesté et le premier état différent.

    Observation : {instant_min, instant_max, etat (None si l'objet n'était pas visible), ref}. Le changement a lieu entre l'instant
    le plus tôt de la dernière observation ancienne et le plus tard de la première nouvelle. Les vues sans état situées entre
    les deux sont listées mais ne resserrent rien. `borne` (« fin » ou « debut ») dit qu'une vue ferme ou ouvre une période : deux périodes
    qui se suivent exactement donnent un changement à cet instant, pas une contradiction.
    """
    obs = sorted(observations, key=lambda o: (exact(o["instant_min"]), exact(o["instant_max"]), {"fin": 0, "debut": 2}.get(o.get("borne"), 1)))
    attestees = [o for o in obs if o["etat"] is not None]
    changements, conflits = [], []
    for a, b in zip(attestees, attestees[1:], strict=False):
        if a["etat"] == b["etat"]:
            continue
        # Deux observations dont les instants se recouvrent et qui diffèrent ne donnent pas de sens au changement.
        bout_a_bout = (a.get("borne"), b.get("borne")) == ("fin", "debut") and exact(b["instant_min"]) == exact(a["instant_max"])
        if exact(b["instant_min"]) <= exact(a["instant_max"]) and not bout_a_bout:
            conflits.append({"refs": [a["ref"], b["ref"]], "etats": [a["etat"], b["etat"]]})
            continue
        muettes = [o["ref"] for o in obs if o["etat"] is None and exact(a["instant_min"]) <= exact(o["instant_min"]) <= exact(b["instant_max"])]
        changements.append({"avant": a["etat"], "apres": b["etat"], "min": rendre(exact(a["instant_min"])), "max": rendre(exact(b["instant_max"])),
                            "ref_avant": a["ref"], "ref_apres": b["ref"], "sans_visibilite": muettes})
    return {"dernier_etat": attestees[-1]["etat"] if attestees else None, "premier_etat": attestees[0]["etat"] if attestees else None,
            "changements": changements, "conflits": conflits, "sans_visibilite": [o["ref"] for o in obs if o["etat"] is None]}


def etat_a(observations: Sequence[Mapping], instant) -> dict:
    """Ce qu'on sait de l'objet à un instant : attesté, encadré par deux observations, ou seulement d'un côté. Rien n'est interpolé."""
    t = exact(instant)
    vues = [o for o in observations if o["etat"] is not None]
    ici = {o["etat"] for o in vues if exact(o["instant_min"]) == exact(o["instant_max"]) == t}
    if ici:
        return {"statut": "atteste" if len(ici) == 1 else "contradictoire", "etats": sorted(ici)}
    avant = max((o for o in vues if exact(o["instant_max"]) <= t), key=lambda o: exact(o["instant_max"]), default=None)
    apres = min((o for o in vues if exact(o["instant_min"]) >= t), key=lambda o: exact(o["instant_min"]), default=None)
    connus = [o["etat"] for o in (avant, apres) if o]
    return {"statut": "indetermine", "etats": sorted(set(connus)), "avant": avant and avant["ref"], "apres": apres and apres["ref"],
            "extremes_identiques": len(connus) == 2 and len(set(connus)) == 1}
