"""Mesures publiées : des effectifs, jamais un test statistique ni un taux de résolution. Le calcul est une fonction pure des passages."""
from __future__ import annotations

from collections import Counter
from itertools import combinations
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import campagnes, jugements, passages, scelle
from .modeles import Campagne, Participant, Passage
from .version import CONDITIONS

MESURE = "Dossiers comportant au moins une piste nouvelle, sourcée, réalisable et utile parmi les trois premières, ou une abstention motivée quand aucune vérification utile n'existait."
ESSAI = "Essai du dispositif avec des lecteurs simulés. Il montre que le circuit fonctionne. Il ne mesure l'efficacité de rien."


def verdict(r: dict) -> str:
    """« reussi », « echec » ou « inconnu ». Le doute n'est jamais compté comme un succès ni comme un échec."""
    if r["etat"] != "gele":
        return "inconnu"
    if not r["pistes"]:
        if not r["aucune_utile"]:
            return "echec"
        j = r["abstention_justifiee"]
        return {"oui": "reussi", "non": "echec"}.get(j, "inconnu")
    doute = False
    for p in r["pistes"]:
        socle = [p[k] for k in ("nouveaute", "fondement", "faisabilite")]
        if "non" in socle or p["issue"] in jugements.FAUSSES:
            continue
        if all(v == "oui" for v in socle) and p["issue"] in jugements.UTILES:
            return "reussi"
        doute = True
    return "inconnu" if doute else "echec"


def exclusions(r: dict) -> list[str]:
    return [*(["exposition antérieure"] if r["expose"] else []), *(f"écart au protocole : {e}" for e in r["ecarts"])]


def _effectifs(rs: list[dict]) -> dict:
    n = Counter(verdict(r) for r in rs)
    rendus = [r for r in rs if r["etat"] == "gele"]
    juges = [p["issue"] for r in rendus for p in r["pistes"] if p["issue"]]
    fausses = [sum(p["issue"] in jugements.FAUSSES for p in r["pistes"]) for r in rendus if all(p["issue"] for p in r["pistes"])]
    ta, tv = [r["duree_s"] / 60 for r in rendus if r["duree_s"] is not None], [r["verification_min"] for r in rendus if r["verification_min"] is not None]
    couts = [r["consommation"] for r in rendus]
    m = lambda v: round(float(median(v)), 1) if v else None  # noqa: E731
    return {"passages": len(rs), "dossiers": len({r["cas"] for r in rs}), "lecteurs": len({r["lecteur"] for r in rs}),
            "reussis": n["reussi"], "echecs": n["echec"], "inconnus": n["inconnu"], "non_rendus": len(rs) - len(rendus),
            "abstentions": sum(not r["pistes"] for r in rendus), "abstentions_justifiees": sum(not r["pistes"] and verdict(r) == "reussi" for r in rendus),
            "pistes": sum(len(r["pistes"]) for r in rendus), "issues": {k: juges.count(k) for k in jugements.ISSUES},
            "fausses_alertes": {"total": sum(fausses), "dossiers_juges": len(fausses), "maximum_par_dossier": max(fausses, default=0)},
            "depots_refuses": dict(sum((Counter(r["refus"]) for r in rs), Counter())),
            "minutes_analyste": {"mediane": m(ta), "total": round(sum(ta), 1), "connus": len(ta)}, "minutes_verification": {"mediane": m(tv), "total": sum(tv), "connus": len(tv)},
            "calcul": {"appels": sum(c.get("appels", 0) for c in couts), "jetons": sum(c.get("jetons", 0) for c in couts), "secondes": round(sum(c.get("calcul_s", 0) for c in couts), 1),
                       "cout": None if any(c.get("cout") is None for c in couts) else round(sum(c["cout"] for c in couts), 6), "appels_sans_tarif": sum(c.get("appels_sans_tarif", 0) for c in couts)}}


def _comparer(rs: list[dict], conditions) -> dict:
    """À dossier identique : les mêmes pièces vues par des personnes différentes, sous deux conditions."""
    par: dict[str, dict] = {}
    for r in rs:
        x = par.setdefault(r["cas"], {"cas": r["cas"], "difficulte": r["difficulte"], "conditions": {}})
        k = x["conditions"].setdefault(r["condition"], {"reussis": 0, "echecs": 0, "inconnus": 0})
        k[{"reussi": "reussis", "echec": "echecs", "inconnu": "inconnus"}[verdict(r)]] += 1
    paires = []
    for a, b in combinations(conditions, 2):
        n = Counter()
        for x in par.values():
            p, q = x["conditions"].get(a), x["conditions"].get(b)
            if not p or not q or not p["reussis"] + p["echecs"] or not q["reussis"] + q["echecs"]:
                n["non_comparables"] += 1
                continue
            # Proportions comparées en produits croisés, pour que les groupes puissent différer en taille.
            d = p["reussis"] * (q["reussis"] + q["echecs"]) - q["reussis"] * (p["reussis"] + p["echecs"])
            n["premiere_meilleure" if d > 0 else "seconde_meilleure" if d < 0 else "identiques"] += 1
        paires.append({"premiere": a, "seconde": b, **{k: n[k] for k in ("premiere_meilleure", "seconde_meilleure", "identiques", "non_comparables")}})
    return {"par_dossier": sorted(par.values(), key=lambda x: x["cas"]), "paires": paires}


def limites(rs: list[dict]) -> list[str]:
    d, n = len({r["cas"] for r in rs}), len({r["lecteur"] for r in rs})
    return [f"Échantillon : {d} dossier(s), {n} lecteur(s). Un ou deux dossiers de plus peuvent inverser l'ordre des conditions.",
            "Aucun test statistique n'est calculé : les passages d'un même lecteur et d'un même dossier ne sont pas indépendants, et l'effectif ne porterait pas de conclusion générale.",
            "Le lecteur connaît la condition où il travaille. Seuls les évaluateurs l'ignorent.",
            "Dossiers fictifs construits pour l'exercice, ou choisis par le responsable : leur répartition ne représente pas celle des enquêtes réelles.",
            "Ce résultat n'est pas un taux de résolution d'affaires. Il compte des vérifications documentaires utiles."]


def _bloc(rs: list[dict], conditions) -> dict:
    retenus = [r for r in rs if not exclusions(r)]
    ecartes = [r for r in rs if exclusions(r)]
    return {"conditions": {c: _effectifs([r for r in retenus if r["condition"] == c]) for c in conditions}, "a_dossier_comparable": _comparer(retenus, conditions),
            "comptes_a_part": {"passages": len(ecartes), "raisons": dict(Counter(e for r in ecartes for e in exclusions(r))),
                               "conditions": {c: {k: _effectifs(ls)[k] for k in ("passages", "reussis", "echecs", "inconnus")} for c in conditions if (ls := [r for r in ecartes if r["condition"] == c])}}}


def calculer(rs: list[dict], conditions=CONDITIONS) -> dict:
    humains, simules = ([r for r in rs if r["nature"] == n] for n in ("humain", "simule"))
    arb = [x for r in rs for x in r["arbitrages"]]
    return {"mesure": MESURE, "mesure_principale": _bloc(humains, conditions) if humains else None,
            "motif_sans_mesure": None if humains else "Aucun lecteur humain n'a participé : il n'y a rien à mesurer, seul le dispositif a été essayé.",
            "essai_du_dispositif": {"avertissement": ESSAI, **_bloc(simules, conditions)} if simules else None,
            "accord": {"points_juges_deux_fois": sum(r["points"] for r in rs), "desaccords": sum(r["desaccords"] for r in rs), "arbitrages": len(arb), "arbitrages_sans_aveugle": sum(not x for x in arb)},
            "limites": limites(humains or simules)}


def relever(db: Session, c: Campagne) -> list[dict]:
    """Un enregistrement par passage affecté, non rendus compris. Aucun nom, aucun contenu du corrigé."""
    noms, res = campagnes.noms_lecteurs(db, c), []
    for x in campagnes.liste_cas(db, c):
        aucune = scelle.pour_controle(db, x)["corrige"]["aucune_verification_utile"]
        for p in db.scalars(select(Passage).where(Passage.cas_id == x.id).order_by(Passage.condition, Passage.ordre)):
            av, iss = jugements.resolus(db, p, "aveugle"), jugements.resolus(db, p, "issue")
            pistes = [{"rang": g.rang, **{k: av.get(f"{g.rang}.{k}") for k in jugements.CRITERES}, "issue": iss.get(f"{g.rang}.issue")} for g in jugements.pistes(db, p)]
            ls = {ph: jugements.avis(db, p, ph) for ph in ("aveugle", "issue")}
            temps = [y.contenu["duree_min"] for y in [*ls["aveugle"], *ls["issue"]]]
            res.append({"cas": x.code, "difficulte": x.difficulte, "condition": p.condition, "lecteur": noms[p.lecteur_id], "nature": db.get(Participant, (c.id, p.lecteur_id)).nature, "ordre": p.ordre,
                        "etat": p.etat, "version": (p.version or "")[:16] or None, "expose": passages.expose(db, p), "ecarts": p.ecarts, "refus": p.refus, "pistes": pistes, "abstention_justifiee": av.get("abstention"),
                        "aucune_utile": aucune, "duree_s": round((p.fin_le - p.debut_le).total_seconds()) if p.fin_le and p.debut_le else None, "verification_min": sum(temps) if temps else None,
                        "consommation": p.consommation, "points": sum(len(jugements._points(v[0].contenu, ph)) for ph, v in ls.items() if len(v) == 2),
                        "desaccords": sum(len(jugements.bruts(db, p, ph)) for ph in ls), "arbitrages": [y.aveugle for ph in ls if (y := jugements.arbitrage(db, p, ph))]})
    return res


def resultats(a: campagnes.Acces) -> dict:
    c, rs = a.campagne, relever(a.db, a.campagne)
    pr = campagnes.protocole(a.db, c)
    return {"campagne": c.titre, "lot": c.lot, "close_le": c.close_le.isoformat(), "cloture_anticipee": c.motif_cloture or None, "graine": c.graine, "protocole": {"version": pr.version, "empreinte": pr.empreinte, **pr.contenu},
            "versions_du_logiciel": c.versions, "affectation": c.controle, **calculer(rs),
            "passages": [{k: r[k] for k in ("cas", "difficulte", "condition", "lecteur", "nature", "ordre", "etat", "version", "duree_s", "verification_min", "consommation", "refus")} | {"verdict": verdict(r), "exclusions": exclusions(r),
                         "issues": [p["issue"] for p in r["pistes"]]} for r in rs]}
