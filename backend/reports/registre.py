"""Registre à dix onglets : aperçu, intégration, et export vers le modèle officiel ou des tables ouvertes.

Un fichier importé est une donnée non fiable : ses formules ne sont ni évaluées ni recopiées, ses colonnes calculées sont ignorées.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import re
import unicodedata
import zipfile
from decimal import Decimal, InvalidOperation
from fractions import Fraction

import openpyxl
from sqlalchemy import select

from backend.analysis.exact import exact, rendre
from backend.analysis.temps import secondes_du_jour
from backend.analysis.trajets import fenetre
from backend.config import RACINE
from backend.documents.isolement import REGISTRE, Douteux, Protege, isoler
from backend.domain import droits, objets
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Conflit, ErreurMetier, Invalide
from backend.modules import cadre
from backend.storage import depot, fichiers
from backend.storage.models import Couverture, Source

MODELE = RACINE / "sources" / "Cold-Case-Registre.xlsx"
# Onglet : colonnes saisies, dans l'ordre à partir de B. Les colonnes calculées du modèle n'y figurent pas.
ONGLETS: dict[str, list[str]] = {
    "Sources": ["Source", "Famille", "Référence et provenance", "Version", "Unité", "Attendu", "Indexé", "Examiné", "Vérifié", "Lacunes et repères", "Périmètre"],
    "Assertions": ["Code A", "Source", "Repère exact", "Locuteur", "Extrait exact", "Énoncé isolé", "Nature", "Statut", "Famille"],
    "Chronologie": ["Code E", "Événement", "Lieu", "Au plus tôt", "Au plus tard", "Horloge et décalage", "Énoncés A", "Réserves et heure brute"],
    "Écarts": ["Écart", "Énoncé 1", "Énoncé 2", "Type", "Motif du rapprochement", "Autre explication", "Test", "État"],
    "Hypothèses": ["Hypothèse", "Question ciblée", "Scénario", "Prérequis", "Observation attendue", "Condition de réfutation", "État"],
    "Confrontation": ["Hypothèse", "Rivale", "Énoncé ou famille", "Appréciation", "Justification comparative", "Limite ou dépendance", "Test"],
    "Tests": ["Test", "Hypothèses", "Pièce ou contrôle demandé", "Si positif", "Si négatif", "Si inexploitable", "Priorité", "État", "Retour et source"],
    "Fenêtres": ["Trajet E", "Origine et variante", "Départ min", "Départ max", "Durée min", "Durée max", "Arrivée min", "Arrivée max"],
    "Journal": ["Révision", "Date", "Objet et codes", "Avant", "Après", "Motif et pièce", "Conséquences", "Décision et auteur"],
}
COLONNE_IA = "Origine"   # ajoutée après les colonnes du modèle : « IA, non relu » ou « IA, relu »
CAPACITE = {"Sources": 300, "Assertions": 2000, "Chronologie": 750, "Écarts": 300, "Hypothèses": 100, "Confrontation": 2000, "Tests": 300, "Fenêtres": 200, "Journal": 500}
CODES = {"Sources": r"S\d+", "Assertions": r"A\d+", "Chronologie": r"E\d+", "Écarts": r"D\d+", "Hypothèses": r"H\d+", "Tests": r"T\d+", "Journal": r"J\d+"}
NATURES = {"Observation": "observation", "Déclaration": "declaration", "Question": "question", "Récit indirect": "propos_rapporte", "Expertise": "expertise", "Calcul": "calcul", "Déduction": "deduction", "Spéculation": "speculation", "Autre": "autre"}
STATUTS_A = {"À vérifier": "a_examiner", "Conforme à la pièce": "approuvee", "Contesté": "a_examiner", "Inaccessible": "a_examiner", "À réexaminer": "a_examiner", "Corrigé": "remplacee"}
ECARTS = {"Incompatibilité textuelle": "contradiction_stricte", "Divergence": "divergence", "Écart apparent": "apparence_resolue", "Omission": "omission", "Ambiguïté": "ambiguite", "Indéterminé": "non_comparable"}
ETATS_D = {"Ouvert": "ouvert", "À vérifier": "ouvert", "Expliqué": "resolu", "À réexaminer": "ouvert", "Indéterminé": "indetermine"}
ETATS_H = {"Ouverte": "ouverte", "En examen": "en_examen", "Fragilisée": "fragilisee", "Écartée sous condition": "ecartee_sous_condition", "À réexaminer": "a_reexaminer", "Indéterminée": "indeterminee"}
APPRECIATIONS = {"Appui relatif": "appui_relatif", "Compatible": "compatible", "Tension": "tension", "Réfutation conditionnelle": "refutation_conditionnelle", "Indéterminé": "indetermine"}
ETATS_T = {"À préparer": "brouillon", "Prêt": "brouillon", "En cours": "brouillon", "En attente": "en_attente", "Terminé": "realise", "Suspendu": "en_attente", "À réexaminer": "brouillon"}
UNITES = {"Page": "page", "Image": "image", "Ligne": "ligne", "Seconde": "segment", "Pièce": "piece"}
ACTIFS = ("=", "+", "-", "@", "\t", "\r")


def _cle(t: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", str(t).casefold()) if not unicodedata.combining(c)).replace("’", "'").split())


def _inverse(d: dict) -> dict:
    return {v: k for k, v in reversed(list(d.items()))}


# --- Lecture ---------------------------------------------------------------------------------------

def _grilles(ctx: Ctx, nom: str, octets: bytes) -> dict[str, list[list]]:
    """Le fichier est ouvert par un processus séparé, borné en mémoire et en temps. Ici n'arrive que du texte."""
    attente, _, _ = fichiers.recevoir(ctx.case.id, io.BytesIO(octets))
    try:
        return isoler("classeur", {"chemin": str(attente), "nom": nom}, REGISTRE)
    except (Douteux, Protege) as err:
        raise Invalide(f"Registre illisible ou hors limites. {err}") from None
    finally:
        attente.unlink(missing_ok=True)


def _entetes(lignes: list[list], colonnes: list[str]) -> tuple[int, dict[str, int]] | None:
    attendues = {_cle(c): c for c in colonnes}
    for i, r in enumerate(lignes[:20]):
        m: dict[str, int] = {}
        for j, (v, _) in enumerate(r):
            if v and (c := attendues.get(_cle(v))) and c not in m:
                m[c] = j
        if len(m) >= max(3, len(colonnes) * 6 // 10):
            return i, m
    return None


def lire(ctx: Ctx, nom: str, octets: bytes, correspondance: dict[str, dict[str, str]] | None = None) -> dict:
    """Repère les onglets et les colonnes par leur nom. `correspondance` : {onglet: {colonne attendue: en-tête du fichier}}."""
    res, ignores = {}, []
    grilles = _grilles(ctx, nom, octets)
    for titre, lignes in grilles.items():
        cible = next((o for o in ONGLETS if _cle(o) == _cle(titre)), None)
        candidats = [cible] if cible else list(ONGLETS) if len(grilles) == 1 else []
        trouve = None
        for o in candidats:
            corr = (correspondance or {}).get(o, {})
            if corr:
                noms = {_cle(v): k for k, v in corr.items()}
                lignes = [[(noms.get(_cle(v), v) if v and i < 20 else v, f) for v, f in r] for i, r in enumerate(lignes)]
            if e := _entetes(lignes, ONGLETS[o]):
                trouve = (o, *e)
                break
        if not trouve:
            if _cle(titre) != "accueil":
                ignores.append(titre)
            continue
        o, i0, m = trouve
        ls, jia = [], next((j for j, (v, _) in enumerate(lignes[i0]) if v and _cle(v) == _cle(COLONNE_IA) and j not in m.values()), None)
        for n, r in enumerate(lignes[i0 + 1:], i0 + 2):
            d, formules = {}, []
            for c, j in m.items():
                v, f = r[j] if j < len(r) else (None, False)
                d[c] = v
                if f:
                    formules.append(c)
            if any(v is not None for v in d.values()):
                ls.append({"ligne": n, "valeurs": d, "formules": formules, "ia": jia is not None and jia < len(r) and _cle(r[jia][0] or "").startswith("ia,")})
        res[o] = {"lignes": ls, "colonnes_absentes": [c for c in ONGLETS[o] if c not in m]}
    if not res:
        raise Invalide("Aucun onglet reconnu. Indiquez la correspondance des colonnes.", onglets=list(grilles))
    return {"onglets": res, "ignores": ignores}


# --- Validation ligne à ligne ----------------------------------------------------------------------

def _nombre(v: str | None, champ: str) -> Fraction | None:
    if v is None:
        return None
    try:
        return Fraction(Decimal(v.replace(",", ".").replace("\u00a0", "").strip()))
    except InvalidOperation:
        raise Invalide(f"{champ} : nombre attendu, reçu « {v} ».") from None


def _instant(v: str | None, champ: str) -> dt.datetime | None:
    if v is None:
        return None
    for f in (None, "%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y"):
        try:
            return dt.datetime.fromisoformat(v) if f is None else dt.datetime.strptime(v, f)
        except ValueError:
            continue
    raise Invalide(f"{champ} : date complète attendue, reçu « {v} ».")


def _choix(v: str | None, table: dict, champ: str, defaut: str | None = None) -> str:
    if v is None:
        if defaut is None:
            raise Invalide(f"{champ} absent.")
        return defaut
    for k, x in table.items():
        if _cle(k) == _cle(v):
            return x
    raise Invalide(f"{champ} : valeur inconnue « {v} ».")


def _codes(v: str | None, rx: str) -> list[str]:
    return re.findall(rf"(?<![A-Z0-9]){rx}(?!\d)", v or "")


def _convertir(o: str, v: dict) -> dict:
    """Ligne vers contenu typé. Lève Invalide avec le motif."""
    g = v.get
    if o in CODES:
        code = (g(ONGLETS[o][0]) or "").strip()
        if not re.fullmatch(CODES[o], code):
            raise Invalide(f"Code absent ou inattendu : « {code} ».")
    if o == "Sources":
        q = {k: _nombre(g(k), k) for k in ("Attendu", "Indexé", "Examiné", "Vérifié")}
        for k, x in q.items():
            if x is not None and (x < 0 or x.denominator != 1):
                raise Invalide(f"{k} : entier positif ou nul attendu.")
        suite = [(k, x) for k, x in q.items() if x is not None]
        for (ka, a), (kb, b) in zip(suite, suite[1:]):
            if b > a:
                raise Invalide(f"{kb} ({b}) dépasse {ka} ({a}).")
        return {"code": code, "titre": g("Référence et provenance") or code, "version": g("Version"), "famille": g("Famille"), "unite": _choix(g("Unité"), UNITES, "Unité", "piece"),
                "quantites": {k: None if x is None else int(x) for k, x in q.items()}, "lacunes": g("Lacunes et repères"), "perimetre": g("Périmètre") or "Actif", "refs": []}
    if o == "Assertions":
        if not (g("Source") and g("Repère exact") and g("Extrait exact") and g("Énoncé isolé")):
            raise Invalide("Source, repère, extrait et énoncé sont nécessaires.")
        src = g("Source").strip()
        if not re.fullmatch(r"S\d+", src):
            raise Invalide(f"Une seule pièce par ligne, reçu « {src} ».")
        return {"code": code, "source": src, "repere": g("Repère exact"), "extrait": g("Extrait exact"), "enonce": g("Énoncé isolé"), "locuteur": g("Locuteur"), "nature": _choix(g("Nature"), NATURES, "Nature"),
                "etat": _choix(g("Statut"), STATUTS_A, "Statut", "a_examiner"), "statut": g("Statut"), "famille": g("Famille"), "refs": [src]}
    if o == "Chronologie":
        a, b = _instant(g("Au plus tôt"), "Au plus tôt"), _instant(g("Au plus tard"), "Au plus tard")
        if a and b and (a.tzinfo is None) != (b.tzinfo is None):
            raise Invalide("Une borne porte un fuseau et l'autre non.")
        if a and b and b < a:
            raise Invalide("Bornes inversées.")
        ori = a or b
        if ori is None:
            raise Invalide("Au moins une borne datée est nécessaire.")
        s = lambda x: None if x is None else str(rendre(Fraction((x - ori) // dt.timedelta(microseconds=1), 10**6)))  # noqa: E731
        return {"code": code, "libelle": g("Événement") or code, "lieu": g("Lieu"), "origine": ori.isoformat(), "min_s": s(a), "max_s": s(b), "assertions": _codes(g("Énoncés A"), r"A\d+"),
                "reserves": " ; ".join(x for x in (g("Réserves et heure brute"), g("Horloge et décalage") and f"Horloge : {g('Horloge et décalage')}") if x) or None, "refs": _codes(g("Énoncés A"), r"A\d+")}
    if o == "Écarts":
        if not (g("Énoncé 1") and g("Énoncé 2") and g("Motif du rapprochement")):
            raise Invalide("Deux énoncés et un motif sont nécessaires.")
        return {"code": code, "a1": g("Énoncé 1").strip(), "a2": g("Énoncé 2").strip(), "categorie": _choix(g("Type"), ECARTS, "Type"), "motif": g("Motif du rapprochement"), "autre_explication": g("Autre explication") or "non renseignée",
                "test": g("Test"), "statut": _choix(g("État"), ETATS_D, "État", "ouvert"), "refs": [*_codes(g("Énoncé 1"), r"A\d+"), *_codes(g("Énoncé 2"), r"A\d+"), *_codes(g("Test"), r"T\d+")]}
    if o == "Hypothèses":
        if not (g("Question ciblée") and g("Scénario")):
            raise Invalide("Question et scénario sont nécessaires.")
        return {"code": code, "question": g("Question ciblée"), "proposition": g("Scénario"), "prerequis": [g("Prérequis")] if g("Prérequis") else [], "observation_attendue": g("Observation attendue"),
                "refutation": g("Condition de réfutation"), "etat": _choix(g("État"), ETATS_H, "État", "ouverte"), "refs": []}
    if o == "Confrontation":
        h, r, x = ((g(k) or "").strip() for k in ("Hypothèse", "Rivale", "Énoncé ou famille"))
        if not (re.fullmatch(r"H\d+", h) and re.fullmatch(r"H\d+", r) and re.fullmatch(r"[AG]\d+", x)) or h == r:
            raise Invalide("Il faut deux hypothèses différentes et un seul code A ou G.")
        return {"h": h, "rivale": r, "ligne": x, "appreciation": _choix(g("Appréciation"), APPRECIATIONS, "Appréciation"), "explication": g("Justification comparative") or "", "limite": g("Limite ou dépendance"), "test": g("Test"),
                "refs": [h, r, x, *_codes(g("Test"), r"T\d+")]}
    if o == "Tests":
        hs = _codes(g("Hypothèses"), r"H\d+")
        if not hs or not g("Pièce ou contrôle demandé"):
            raise Invalide("Hypothèses et contrôle demandé sont nécessaires.")
        return {"code": code, "hypotheses": hs, "question": g("Pièce ou contrôle demandé"), "critere_lecture": "repris du registre", "si_favorable": g("Si positif") or "non renseigné", "si_defavorable": g("Si négatif") or "non renseigné",
                "si_inexploitable": g("Si inexploitable") or "non renseigné", "priorite": g("Priorité"), "retour": g("Retour et source"), "etat": _choix(g("État"), ETATS_T, "État", "brouillon"), "refs": hs}
    if o == "Fenêtres":
        n = {k: _nombre(g(k), k) for k in ("Départ min", "Départ max", "Durée min", "Arrivée min", "Arrivée max")}
        libre = (g("Durée max") or "").strip().casefold() == "libre"
        n["Durée max"] = None if libre else _nombre(g("Durée max"), "Durée max")
        s = lambda k: None if n[k] is None else rendre(n[k] * 60)  # noqa: E731
        d = {"depart": {"min": s("Départ min"), "max": s("Départ max")}, "duree": {"min": s("Durée min"), "max": "libre" if libre else s("Durée max")}, "arrivee": {"min": s("Arrivée min"), "max": s("Arrivée max")}}
        try:
            r = fenetre(d)
        except ValueError as err:
            raise Invalide(str(err)) from None
        return {"trajet": g("Trajet E"), "variante": g("Origine et variante") or "", "bornes": d, "resultat": r, "refs": []}
    return {"code": code, "date": g("Date"), "objet": g("Objet et codes"), "avant": g("Avant"), "apres": g("Après"), "motif": g("Motif et pièce") or "", "consequences": g("Conséquences"), "decision": g("Décision et auteur"), "refs": []}


# --- Aperçu et intégration -------------------------------------------------------------------------

def apercu(ctx: Ctx, nom: str, octets: bytes, correspondance: dict | None = None) -> dict:
    """Zone temporaire : un objet LOT. Aucune pièce, assertion ou dépendance n'est créée ici."""
    ctx.exiger(droits.ECRIRE)
    lu = lire(ctx, nom, octets, correspondance)
    lignes, vus = [], {}
    for o in ONGLETS:
        for x in lu["onglets"].get(o, {}).get("lignes", []):
            e = {"onglet": o, "ligne": x["ligne"], **({"ia": True} if x["ia"] else {}), "etat": "valide", "motifs": [f"Formule non évaluée, lue comme texte : {', '.join(x['formules'])}."] if x["formules"] else []}
            try:
                e["contenu"] = _convertir(o, x["valeurs"])
            except Invalide as err:
                e.update(etat="invalide", contenu=None, brut=x["valeurs"])
                e["motifs"].append(err.message)
            else:
                code = e["contenu"].get("code")
                e["code"] = code
                if code and (o, code) in vus:
                    e["etat"] = "doublon"
                    e["motifs"].append(f"Code déjà présent ligne {vus[o, code]}.")
                elif code:
                    vus[o, code] = x["ligne"]
            lignes.append(e)
    _references(ctx, lignes)
    n = {k: sum(x["etat"] == k for x in lignes) for k in ("valide", "invalide", "doublon", "conflit", "deja_present", "reference_absente")}
    v = depot.creer(ctx, "LOT", {"fichier": nom, "lignes": lignes, "nombres": n, "ignores": lu["ignores"], "colonnes_absentes": {o: d["colonnes_absentes"] for o, d in lu["onglets"].items() if d["colonnes_absentes"]}},
                    titre="Registre importé", etat="a_confirmer", motif="aperçu d'un registre", deps=_pieces_citees(ctx, lignes))
    return {"lot": v.code, "nombres": n, "ignores": lu["ignores"], "colonnes_absentes": v.donnees["colonnes_absentes"], "lignes": lignes}


def _pieces_citees(ctx: Ctx, lignes: list[dict]) -> list[str]:
    """Le lot recopie des extraits dès l'aperçu : il suit les droits, le retrait et l'effacement des pièces qu'il nomme."""
    return sorted(ctx.db.scalars(select(Source.code).where(Source.id.in_(depot.sources_visibles(ctx)), Source.code.in_(depot.codes_dans(lignes)))))


# Même phrase que l'élément soit visible ou non : elle ne dit pas ce qui occupe le numéro.
INDISPONIBLE = "Le numéro {} n'est pas disponible dans ce dossier. Attribuez-en un autre dans le registre."


def _pris(ctx: Ctx) -> set[str]:
    """Codes occupés, visibles ou non."""
    from backend.storage.models import Objet
    return {*ctx.db.scalars(select(Source.code).where(Source.case_id == ctx.case.id)),
            *ctx.db.scalars(select(Objet.code).where(Objet.case_id == ctx.case.id, Objet.categorie.notin_(("J", "JR"))))}


def _existe(ctx: Ctx, code: str) -> bool:
    try:
        depot.source(ctx, code) if code[0] == "S" and code[1:].isdigit() else depot.objet(ctx, code)
        return True
    except ErreurMetier:
        return False


def _references(ctx: Ctx, lignes: list[dict]) -> None:
    """Conflits de code, puis références absentes jusqu'au point fixe : aucune dépendance fantôme ne survit."""
    pris = _pris(ctx)
    for x in lignes:
        if x["etat"] == "valide" and x.get("code") in pris and x["onglet"] != "Journal":
            meme = _identique(ctx, x)
            x["etat"] = "deja_present" if meme else "conflit"
            x["motifs"].append("Déjà au dossier, à l'identique." if meme else INDISPONIBLE.format(x["code"]))
    while True:
        dispo = {x["code"] for x in lignes if x["etat"] in ("valide", "deja_present") and x.get("code")}
        perdu = False
        for x in lignes:
            if x["etat"] != "valide":
                continue
            fam = x["contenu"].get("famille")
            abs_ = [r for r in x["contenu"]["refs"] if r not in dispo and not (r[0] == "G" or _existe(ctx, r))]
            if abs_:
                x["etat"] = "reference_absente"
                x["motifs"].append(f"Référence absente : {', '.join(abs_)}.")
                perdu = True
            elif fam and not re.fullmatch(r"G\d+|\?", fam.strip()):
                x["motifs"].append(f"Famille non reconnue, ignorée : « {fam} ».") if not any("Famille" in m for m in x["motifs"]) else None
        if not perdu:
            return


def _identique(ctx: Ctx, x: dict) -> bool:
    c = x["contenu"]
    try:
        if x["onglet"] == "Sources":
            return depot.source(ctx, c["code"]).titre == c["titre"]
        d = depot.objet(ctx, c["code"]).donnees
    except ErreurMetier:
        return False
    cles = [k for k in c if k in d and k not in ("code", "refs", "famille")]
    return bool(cles) and all((d[k] or None) == (c[k] or None) for k in cles)


def integrer(ctx: Ctx, lot: str) -> dict:
    """Intègre les seules lignes valides. Un lot déjà intégré rend le même bilan."""
    ctx.exiger(droits.ECRIRE)
    depot.verrouiller(ctx.db, ctx.case)
    v = depot.objet(ctx, lot)
    if v.objet.categorie != "LOT":
        raise Invalide(f"{lot} n'est pas un registre importé.")
    if v.objet.etat == "integre":
        return v.donnees["bilan"]
    lignes = [x for x in v.donnees["lignes"] if x["etat"] == "valide"]
    avant = ctx.origine
    ctx.origine = "import"
    crees: list[str] = []
    try:
        pris = _pris(ctx)
        for x in lignes:  # un code pris depuis l'aperçu bloque tout : on recommence l'aperçu
            if x.get("code") and x["onglet"] != "Journal" and x["code"] in pris:
                raise Conflit(INDISPONIBLE.format(x["code"]) + " Refaites l'aperçu.")
        decideur = ctx.peut(droits.DECIDER)
        for x in lignes:  # un registre n'apporte pas une décision que son auteur ne peut pas prendre
            cat = {"Assertions": "A", "Hypothèses": "H", "Tests": "T"}.get(x["onglet"])
            if cat and not decideur and x["contenu"]["etat"] in objets.ETATS_DECISION[cat]:
                x["contenu"] = {**x["contenu"], "etat": objets.ETAT_A_REVOIR[cat]}
        par = {o: [x["contenu"] for x in lignes if x["onglet"] == o] for o in ONGLETS}
        d_ia = {id(x["contenu"]) for x in lignes if x.get("ia")}

        def origine(*cs: dict) -> None:
            """Une ligne écrite par une IA dans un autre dossier garde cette mention, et redevient à relire ici."""
            ctx.origine = "ia" if any(id(c) in d_ia for c in cs) else "import"
        for c in par["Sources"]:
            s = Source(case_id=ctx.case.id, code=c["code"], titre=c["titre"], etat="recu", droit="mention", nature_version="mention", support="mention",
                       meta={"registre": {k: c[k] for k in ("version", "famille", "unite", "quantites", "lacunes", "perimetre")}})
            ctx.db.add(s)
            ctx.db.flush()
            depot.journaliser(ctx, objet=s.code, avant=None, apres="mention", motif=f"registre {lot}")
            crees.append(s.code)
        ctx.oublier_droits()
        familles: dict[str, list[dict]] = {}
        for c in par["Assertions"]:
            f = (c["famille"] or "").strip()
            if re.fullmatch(r"G\d+", f) and not _existe(ctx, f):
                familles.setdefault(f, []).append(c)
        for g, cs in familles.items():
            if g in pris:
                raise Conflit(INDISPONIBLE.format(g))
            origine(*cs)
            depot.creer(ctx, "G", {"description": f"Famille {g} du registre", "origine": cs[0]["source"], "membres": [f"{c['source']}:{c['repere']}" for c in cs], "certitude": "possible", "justification": f"Regroupement déclaré dans le registre {lot}"},
                        code=g, titre=f"Famille {g}", deps=list(dict.fromkeys(c["source"] for c in cs)), motif=f"registre {lot}", journal=False)
            crees.append(g)
        for c in par["Assertions"]:
            origine(c)
            ref, dep, ok = f"{c['source']}:{c['repere']}", c["source"], False
            try:
                ex = depot.citer(ctx, ref, c["extrait"])
                ref, dep, ok = ex.ref, ex.ref, True
            except ErreurMetier:
                pass
            f = (c["famille"] or "").strip()
            fam = f if re.fullmatch(r"G\d+", f) and _existe(ctx, f) else None
            depot.creer(ctx, "A", {"enonce": c["enonce"], "citation": ref, "extrait": c["extrait"], "nature": c["nature"], "polarite": "indeterminee", "locuteur": c["locuteur"], "famille": fam,
                                   "reserve": None if ok else "Extrait repris d'un registre, non vérifié sur la pièce."}, code=c["code"], titre=c["enonce"][:200], etat=c["etat"] if ok else "a_examiner",
                        deps=[dep, *([fam] if fam else [])], motif=f"registre {lot}", journal=False)
            crees.append(c["code"])
        for c in par["Hypothèses"]:
            origine(c)
            crees.append(depot.creer(ctx, "H", {k: c[k] for k in ("question", "proposition", "prerequis", "observation_attendue", "refutation")}, code=c["code"], titre=c["proposition"][:200], etat=c["etat"], motif=f"registre {lot}", journal=False).code)
        for c in par["Tests"]:
            origine(c)
            crees.append(depot.creer(ctx, "T", {**{k: c[k] for k in ("hypotheses", "question", "critere_lecture", "si_favorable", "si_defavorable", "si_inexploitable", "priorite", "retour")}, "qualification": "retrospective"},
                                     code=c["code"], titre=c["question"][:200], etat=c["etat"], deps=c["hypotheses"], motif=f"registre {lot}", journal=False).code)
        for c in par["Chronologie"]:
            origine(c)
            crees.append(depot.creer(ctx, "E", {k: c[k] for k in ("libelle", "lieu", "origine", "min_s", "max_s", "assertions", "reserves")}, code=c["code"], titre=c["libelle"][:200], deps=c["assertions"], motif=f"registre {lot}", journal=False).code)
        for c in par["Écarts"]:
            origine(c)
            crees.append(depot.creer(ctx, "D", {k: c[k] for k in ("a1", "a2", "categorie", "motif", "autre_explication", "test", "statut")}, code=c["code"], titre=c["motif"][:200], etat=c["statut"], deps=c["refs"], motif=f"registre {lot}", journal=False).code)
        for o, cat in (("Confrontation", "CONF"), ("Fenêtres", "VAR"), ("Journal", "JR")):
            for c in par[o]:
                origine(c)
                crees.append(depot.creer(ctx, cat, {k: w for k, w in c.items() if k != "refs"}, titre=str(c.get("explication") or c.get("variante") or c.get("motif") or cat)[:200], etat="importe",
                                         deps=[r for r in c["refs"] if _existe(ctx, r)], motif=f"registre {lot}", journal=False).code)
    finally:
        ctx.origine = avant
    bilan = {"lot": lot, "integres": len(crees), "codes": crees, "ecartes": [{"onglet": x["onglet"], "ligne": x["ligne"], "etat": x["etat"], "motifs": x["motifs"]} for x in v.donnees["lignes"] if x["etat"] != "valide"]}
    # Le lot garde les lignes reçues, extraits compris : il suit désormais les droits des pièces qu'il a créées ou citées.
    sources = sorted({c["source"] for c in par["Assertions"]} | {c["code"] for c in par["Sources"]})
    depot.reviser(ctx, lot, {**v.donnees, "bilan": bilan}, etat="integre", motif=f"{len(crees)} éléments intégrés", propager_impacts=False, deps=sorted({*sources, *_pieces_citees(ctx, v.donnees["lignes"])}))
    return bilan


# --- Export ----------------------------------------------------------------------------------------

def _min(s) -> float | str | None:
    return s if s in (None, "libre") else float(exact(s) / 60)  # cellule numérique du modèle, en minutes décimales


class Ligne(list):
    """Cellules d'une ligne, et la mention de ce qu'une IA a écrit."""
    ia: str | None = None


def _marquee(cellules: list, v: depot.Vue) -> Ligne:
    x = Ligne(cellules)
    x.ia = depot.IA.get(v.ia)
    return x


def tables(ctx: Ctx) -> tuple[dict[str, list[list]], list[str]]:
    """Lignes de chaque onglet et liste de ce que le format historique ne sait pas représenter."""
    from backend.analysis import plages
    vis, res, perdus = depot.sources_visibles(ctx), {o: [] for o in ONGLETS}, []
    fam: dict[str, set] = {}
    for a in depot.lister(ctx, "A"):
        if a.donnees["famille"]:
            fam.setdefault(a.donnees["citation"].split("@")[0].split(":")[0], set()).add(a.donnees["famille"])
    inv = _inverse(UNITES)
    for s in ctx.db.scalars(select(Source).where(Source.case_id == ctx.case.id).order_by(Source.code)):
        if s.id not in vis:
            continue
        r, prov = s.meta.get("registre"), s.titre
        g = sorted(fam.get(s.code, set()))
        if len(g) > 1:
            perdus.append(f"{s.code} relève de plusieurs familles selon le passage : {', '.join(g)}.")
        if r:
            q = r["quantites"]
            res["Sources"].append([s.code, r["famille"] or "?", prov, r["version"] or "1", inv[r["unite"]], *(q[k] for k in ("Attendu", "Indexé", "Examiné", "Vérifié")), r["lacunes"], r["perimetre"]])
            continue
        par: dict[str, dict[str, list]] = {}
        for c in ctx.db.scalars(select(Couverture).where(Couverture.source_id == s.id)):
            if c.unite in inv and c.unite != "segment":
                par.setdefault(c.unite, {}).setdefault(c.etat, []).append((int(c.debut), int(c.fin)))
            else:
                perdus.append(f"{s.code} : couverture en « {c.unite} » sans équivalent dans le registre.")
        if len(par) > 1:
            perdus.append(f"{s.code} : plusieurs types d'unité, seul le principal est exporté.")
        u = next((x for x in ("page", "ligne", "image") if x in par), None)
        n = lambda et: plages.compter(plages.union(par[u].get(et, []))) if u else None  # noqa: B023, E731
        trous = plages.difference(par[u].get("recu", []), par[u].get("verifie", [])) if u else []
        # « Attendu » est le volume annoncé par un bordereau. Sans annonce, il reste vide : le nombre reçu ne le remplace pas.
        res["Sources"].append([s.code, g[0] if g else "?", prov, str(s.transcription_rev), inv[u] if u else "Pièce", n("attendu") if u and "attendu" in par[u] else None, n("indexe"), n("examine"), n("verifie"),
                               "À vérifier : " + ", ".join(f"{a} à {b}" for a, b in trous[:20]) if trous else None, "Actif"])
    for a in depot.lister(ctx, "A"):
        d = a.donnees
        src, _, rep = d["citation"].partition(":")
        res["Assertions"].append(_marquee([a.code, src.split("@")[0], rep, d["locuteur"], d["extrait"], d["enonce"], _inverse(NATURES).get(d["nature"], "Autre"),
                                  "À réexaminer" if a.objet.a_reexaminer else {"approuvee": "Conforme à la pièce", "remplacee": "Corrigé", "rejetee": "Contesté"}.get(a.objet.etat, "À vérifier"), d["famille"]], a))
        if d["polarite"] == "negative" or d["certitude"] not in ("non_precisee", "ferme"):
            perdus.append(f"{a.code} : polarité {d['polarite']} et certitude {d['certitude']} n'ont pas de colonne.")
    for e in depot.lister(ctx, "E"):
        d = e.donnees
        ori = dt.datetime.fromisoformat(d["origine"])
        t = lambda s: None if s is None else (ori + dt.timedelta(microseconds=int(exact(s) * 10**6))).isoformat()  # noqa: B023, E731
        res["Chronologie"].append(_marquee([e.code, d["libelle"], d["lieu"], t(d["min_s"]), t(d["max_s"]), d["horloge"], ", ".join(d["assertions"]), d["reserves"]], e))
    for x in depot.lister(ctx, "D"):
        d = x.donnees
        res["Écarts"].append(_marquee([x.code, d["a1"], d["a2"], _inverse(ECARTS)[d["categorie"]], d["motif"], d["autre_explication"], d["test"], "À réexaminer" if x.objet.a_reexaminer else _inverse({k: w for k, w in ETATS_D.items() if k not in ("À vérifier", "À réexaminer")})[d["statut"]]], x))
    for h in depot.lister(ctx, "H"):
        d = h.donnees
        res["Hypothèses"].append(_marquee([h.code, d["question"], d["proposition"], " ; ".join(d["prerequis"]), d["observation_attendue"], d["refutation"], "À réexaminer" if h.objet.a_reexaminer else _inverse(ETATS_H).get(h.objet.etat, "Ouverte")], h))
        if d["relations"]:
            perdus.append(f"{h.code} : relations avec {', '.join(r['avec'] for r in d['relations'])} sans colonne.")
    for art in cadre.artefacts(ctx, "M40"):
        mot = {m["ligne"]: m for m in (art.sortie(4) or {}).get("motifs", [])}
        for c in (art.sortie(3) or {}).get("cellules", []):
            res["Confrontation"].append(_marquee([c["h"], c["rivale"], c["ligne"], _inverse(APPRECIATIONS)[c["appreciation"]], c["explication"], c["condition"] or mot.get(c["ligne"], {}).get("limite"), mot.get(c["ligne"], {}).get("test")], art.vue))
    for c in depot.lister(ctx, "CONF"):
        d = c.donnees
        res["Confrontation"].append(_marquee([d["h"], d["rivale"], d["ligne"], _inverse(APPRECIATIONS)[d["appreciation"]], d["explication"], d["limite"], d["test"]], c))
    for t in depot.lister(ctx, "T"):
        d = t.donnees
        res["Tests"].append(_marquee([t.code, ", ".join(d["hypotheses"]), d["question"], d["si_favorable"], d["si_defavorable"], d["si_inexploitable"], d["priorite"] if d["priorite"] in ("Haute", "Normale", "Basse") else "À définir",
                             "À réexaminer" if t.objet.a_reexaminer else {"gele": "Prêt", "en_attente": "En attente", "realise": "Terminé"}.get(t.objet.etat, "À préparer"), d["retour"]], t))
        if t.objet.etat == "gele":
            perdus.append(f"{t.code} : gel de la prédiction (révision {t.objet.rev}) sans colonne.")
    for art in cadre.artefacts(ctx, "M20"):
        deja = set()
        for rev in depot.historique(ctx, art.code):
            s1 = (rev.donnees["sections"].get("1") or {}).get("sortie")
            if not s1:
                continue
            b = s1["bornes"]
            base = exact(b["depart"]["min"]) // 60 * 60 if b["depart"]["min"] is not None else 0
            k = lambda x, o=True: None if x is None else x if x == "libre" else rendre(exact(x) - (base if o else 0))  # noqa: B023, E731
            li = [k(b["depart"]["min"]), k(b["depart"]["max"]), k(b["duree"]["min"], False), k(b["duree"]["max"], False), k(b["arrivee"]["min"]), k(b["arrivee"]["max"])]
            if str(li) in deja:
                continue
            deja.add(str(li))
            h = int(base + (secondes_du_jour(s1["origine"]) if s1.get("origine") else 0))
            res["Fenêtres"].append(_marquee([art.code, f"Origine {h // 3600 % 24:02d}:{h // 60 % 60:02d}, révision {rev.rev}", *map(_min, li)], art.vue))
    for x in depot.lister(ctx, "VAR"):
        d = x.donnees.get("bornes")
        if d:
            res["Fenêtres"].append(_marquee([x.donnees["trajet"], x.donnees["variante"], *map(_min, (d["depart"]["min"], d["depart"]["max"], d["duree"]["min"], d["duree"]["max"], d["arrivee"]["min"], d["arrivee"]["max"]))], x))
    txt = lambda v: None if v is None else v if isinstance(v, str) else str(v)  # noqa: E731
    for j in sorted([*depot.lister(ctx, "JR"), *depot.lister(ctx, "J")], key=lambda v: v.revision.cree_le):
        d = j.donnees
        res["Journal"].append(_marquee([d.get("code") or j.code, d.get("date") or j.revision.cree_le.isoformat(timespec="seconds"), d["objet"], txt(d["avant"]), txt(d["apres"]), d["motif"], d["consequences"], " ; ".join(x for x in (d["decision"], d.get("auteur")) if x)], j))
    for o, ls in res.items():
        if len(ls) > CAPACITE[o]:
            perdus.append(f"{o} : {len(ls)} lignes, le modèle en accepte {CAPACITE[o]}. L'excédent figure dans les tables ouvertes.")
    autres = {c: n for c in ("G", "ENT", "HOR", "SCENE", "MOD") if (n := len(depot.lister(ctx, c)))}
    if autres:
        perdus.append("Sans onglet, présents dans l'export JSON : " + ", ".join(f"{k} ({n})" for k, n in autres.items()) + ".")
    return res, list(dict.fromkeys(perdus))


def xlsx(ctx: Ctx) -> tuple[bytes, list[str]]:
    """Part du modèle officiel du projet. Un texte reste un texte, même s'il ressemble à une formule."""
    ts, perdus = tables(ctx)
    w = openpyxl.load_workbook(MODELE)
    w["Accueil"]["C5"], w["Accueil"]["E5"], w["Accueil"]["G5"] = ctx.case.code, ctx.case.revision, dt.date.today()
    for o, ls in ts.items():
        s = w[o]
        cia = s.max_column + 1
        if any(getattr(r, "ia", None) for r in ls):
            s.cell(7, cia).value = COLONNE_IA
        for i, r in enumerate(ls[:CAPACITE[o]]):
            if getattr(r, "ia", None):
                s.cell(8 + i, cia).value = r.ia
            for j, v in enumerate(r):
                c = s.cell(8 + i, 2 + j)
                c.value = v
                if isinstance(v, str):
                    c.value = _propre(v)
                    c.data_type = "s"
                    c.quotePrefix = v[:1] in ACTIFS
    b = io.BytesIO()
    w.properties.creator = w.properties.lastModifiedBy = ""
    w.save(b)
    return b.getvalue(), perdus


def _propre(v: str) -> str:
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", v)[:32767]


def neutraliser(v) -> str:
    t = "" if v is None else str(v)
    return "'" + t if isinstance(v, str) and t[:1] in ACTIFS else t


def csv_zip(ctx: Ctx) -> tuple[bytes, list[str]]:
    ts, perdus = tables(ctx)
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for o, ls in ts.items():
            f = io.StringIO()
            e = csv.writer(f, delimiter=";", lineterminator="\r\n")
            ia = any(getattr(r, "ia", None) for r in ls)   # sans écriture d'IA, le fichier garde sa forme habituelle
            e.writerow([*ONGLETS[o], *([COLONNE_IA] if ia else [])])
            e.writerows([[*map(neutraliser, r), *([getattr(r, "ia", None) or ""] if ia else [])] for r in ls])
            z.writestr(f"{o}.csv", "\ufeff" + f.getvalue())
        z.writestr("non-representes.txt", "\n".join(perdus) or "Rien à signaler.")
    return b.getvalue(), perdus
