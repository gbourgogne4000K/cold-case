"""M13 • Replacer chaque entretien dans son contexte. Crée l'objet ENTR partagé par M14, M15 et M16 (forme : documents/recits.py)."""
from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.documents import recits
from backend.documents.partage import citer, enrichir, lignes, piece, sans_jugement
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import Unite

C = {"widget": "citation"}
MAX_UNITES = 3000
TYPES = Literal["souvenir_spontane", "relance_ouverte", "reponse_a_question_fermee", "choix_impose", "reformulation", "acquiescement_ambigu"]


def _jour(v: str | None, champ: str) -> dt.date | None:
    try:
        return dt.date.fromisoformat(v) if v else None
    except ValueError:
        raise Invalide(f"{champ} : date attendue au format AAAA-MM-JJ. Laissez vide si elle est inconnue.", recu=v) from None


class Participant(Entree):
    code: str = Field(min_length=1, title="Personne codée")
    role: Literal["entendu", "enqueteur", "interprete", "avocat", "accompagnant", "autre"] = Field(title="Rôle")


class Situer(Entree):
    source: str = Field(title="Support de l'entretien", json_schema_extra={"widget": "source"})
    date: str | None = Field(None, title="Date de l'entretien", description="AAAA-MM-JJ. Vide si inconnue.")
    date_faits: str | None = Field(None, title="Date des faits évoqués")
    participants: list[Participant] = Field(min_length=1, title="Participants")
    langue: str | None = Field(None, title="Langue parlée")
    langue_support: str | None = Field(None, title="Langue du support")
    support: Literal["complet", "extrait", "inconnu"] = Field("inconnu", title="Étendue du support")
    conservation: str | None = Field(None, title="Conditions de conservation connues")


@operation("M13.1", Situer, rejouable=False)
def situer(op: Op, e: Situer) -> Sortie:
    s = op.source(e.source)
    entendus = [p.code for p in e.participants if p.role == "entendu"]
    if len(entendus) != 1:
        raise Invalide("Une fiche porte sur une seule personne entendue. Faites une fiche par personne, même pour un entretien commun.", entendus=entendus)
    codes = [p.code for p in e.participants]
    if len(set(codes)) != len(codes):
        raise Invalide("Une même personne figure deux fois parmi les participants.")
    d, f = _jour(e.date, "Date de l'entretien"), _jour(e.date_faits, "Date des faits")
    if d and f and d < f:
        raise Invalide("L'entretien précède les faits qu'il évoque. Vérifiez les deux dates.")
    interprete = next((p.code for p in e.participants if p.role == "interprete"), None)
    alertes = []
    if e.langue and e.langue_support and e.langue != e.langue_support and not interprete:
        alertes.append("Le support n'est pas dans la langue parlée et aucun interprète n'est indiqué : la traduction n'a pas d'auteur connu.")
    if e.support == "extrait":
        alertes.append("Extrait seulement : ce qui précède et ce qui suit manque, les questions aussi peut-être.")
    donnees = {"personne": entendus[0], "source": s.code, "date": e.date, "date_faits": e.date_faits, "delai_jours": (d - f).days if d and f else None,
               "participants": [p.model_dump() for p in e.participants], "langue": e.langue, "langue_support": e.langue_support, "interprete": interprete,
               "support": e.support, "conservation": e.conservation}
    titre = f"Entretien de {entendus[0]}" + (f", {e.date}" if e.date else ", date inconnue")
    if deja := op.art.sortie(1):
        v = op.objet(deja["entretien"], "ENTR")
        if v.donnees["source"] != s.code:
            raise Invalide("Cette fiche porte sur un autre support. Ouvrez une nouvelle fiche.")
        v = enrichir(op, v, {**v.donnees, **donnees}, titre=titre)
    else:
        autres = [v.code for v in op.lister("ENTR") if v.donnees["source"] == s.code and v.donnees["personne"] == entendus[0]]
        if autres:
            raise Invalide(f"Cet entretien est déjà décrit : {', '.join(autres)}.")
        v = op.creer("ENTR", {**donnees, "segments": [], "details": [], "expositions": [], "vulnerabilite": None}, titre=titre, etat="a_examiner", deps=[s.code])
    manque = [n for n, x in (("date de l'entretien", e.date), ("date des faits", e.date_faits), ("langue", e.langue), ("étendue du support", e.support != "inconnu"),
                             ("conditions de conservation", e.conservation)) if not x]
    return Sortie({"entretien": v.code, **donnees, "inconnus": manque}, "partielle" if manque else "realisee", f"Inconnu : {', '.join(manque)}." if manque else "", alertes, titre=titre)


def _entretien(op: Op):
    return op.objet(op.section(1)["entretien"], "ENTR")


def _unites(op: Op, code: str) -> list[Unite]:
    s = depot.source(op.ctx, code)
    us = list(op.ctx.db.scalars(select(Unite).where(Unite.source_id == s.id, Unite.transcription_rev == s.transcription_rev, Unite.type.in_(("ligne", "paragraphe", "page", "segment", "cellule", "image")))
                                .order_by(Unite.type, Unite.numero).limit(MAX_UNITES)))
    if not any(u.texte.strip() for u in us):
        raise EnAttente(f"{code} n'a pas encore de texte. Transcrivez le support ou lancez sa lecture automatique.")
    return us


class Requalifier(Entree):
    passage: str = Field(title="Passage", json_schema_extra=C)
    role: Literal["question", "reponse", "hors_echange"] | None = Field(None, title="Rôle")
    type: TYPES | None = Field(None, title="Nature de la réponse")
    motif: str = Field(min_length=3, title="Motif")


class Distinguer(Entree):
    corrections: list[Requalifier] = Field(default=[], title="Corrections de la lecture proposée", description="Le découpage est proposé par le serveur ; vous le reprenez ici")


@operation("M13.2", Distinguer)
def distinguer(op: Op, e: Distinguer) -> Sortie:
    v = _entretien(op)
    us, fixes = [u for u in _unites(op, v.donnees["source"]) if u.texte.strip()], {}
    for c in e.corrections:
        fixes[op.citer(c.passage)["ref"]] = c
    segments, question, alertes = [], None, []
    for u in us:
        ref = f"{v.donnees['source']}@{u.transcription_rev}:{u.repere}"
        c, (loc, parole) = fixes.pop(ref, None), recits.locuteur(u.texte)
        role = c.role if c and c.role else "question" if recits.est_question(u.texte) else "reponse"
        if sum(li.rstrip().endswith("?") for li in u.texte.splitlines()) and len(u.texte.splitlines()) > 2:
            alertes.append(f"{u.repere} contient plusieurs échanges : découpez la transcription pour attribuer chaque réponse.")
        x = {"ref": ref, "role": role, "locuteur": loc, "type": None, "propose": None, "raison": None, "question": None, "nuances": recits.nuances(parole)}
        if role == "question":
            x["type"] = recits.genre_question(u.texte)
            question = (ref, u.texte)
        elif role == "reponse":
            x["propose"], x["raison"] = recits.classer(u.texte, question[1] if question else None)
            x["type"], x["question"] = x["propose"], question[0] if question else None
            if c and c.type:
                if c.type == "souvenir_spontane" and recits.est_ambigue(u.texte):
                    raise Invalide(f"{u.repere} : « {parole} » répond à une question par une formule incertaine. Ce n'est pas un souvenir spontané.")
                if c.type == "souvenir_spontane" and question and recits.genre_question(question[1]) in ("fermee", "choix", "reformulation"):
                    raise Invalide(f"{u.repere} suit une question {recits.genre_question(question[1])} : la réponse ne peut pas être qualifiée de spontanée.", question=question[0])
                if recits.est_ambigue(u.texte) and c.type != "acquiescement_ambigu" and x["propose"] == "acquiescement_ambigu":
                    alertes.append(f"{u.repere} : réponse ambiguë reclassée en « {c.type.replace('_', ' ')} », l'incertitude reste inscrite.")
                x["type"], x["raison"] = c.type, c.motif
        segments.append(x)
    if fixes:
        raise Invalide("Ces passages ne sont pas des unités entières de cet entretien.", passages=sorted(fixes))
    enrichir(op, v, {**v.donnees, "segments": segments})
    compte = {}
    for x in segments:
        if x["role"] == "reponse":
            compte[x["type"]] = compte.get(x["type"], 0) + 1
    sans_q = not any(x["role"] == "question" for x in segments)
    if sans_q:
        alertes.append("Aucune question repérée : le caractère spontané des propos ne peut pas être établi.")
    return Sortie({"segments": segments, "reponses_par_type": compte, "questions": sum(x["role"] == "question" for x in segments), "regles": recits.VERSION},
                  "partielle" if sans_q else "realisee", "Questions absentes du support : les réponses sont classées faute de contexte." if sans_q else "", alertes)


class Exposition(Entree):
    nature: Literal["document_montre", "echange", "publication", "question_suggestive", "autre"] = Field(title="Voie d'exposition")
    description: str = Field(min_length=3, title="Ce qui a été montré, lu ou entendu")
    ref: str | None = Field(None, title="Passage correspondant", description="La pièce montrée, l'article lu, le récit entendu", json_schema_extra=C)
    etablie_par: str | None = Field(None, title="Passage qui établit l'exposition", json_schema_extra=C)
    date: str | None = Field(None, title="Date de l'exposition")
    statut: Literal["etabli", "possible", "inconnu"] = Field("inconnu", title="Certitude")


class Relever(Entree):
    details: list[str] = Field(min_length=1, title="Détails à remonter", description="Un objet, une couleur, une heure : mots tels qu'ils sont dits")
    expositions: list[Exposition] = Field(default=[], title="Expositions avant l'entretien")


@operation("M13.3", Relever)
def relever(op: Op, e: Relever) -> Sortie:
    v = _entretien(op)
    roles = {x["ref"]: x for x in op.section(2)["segments"]}
    textes = [(f"{v.donnees['source']}@{u.transcription_rev}:{u.repere}", u.texte) for u in _unites(op, v.donnees["source"]) if u.texte.strip()]
    anterieurs = [o for o in op.lister("ENTR") if o.code != v.code and o.donnees["personne"] == v.donnees["personne"] and o.donnees["date"] and v.donnees["date"] and o.donnees["date"] < v.donnees["date"]]
    res, absents, alertes = [], [], []
    for d in e.details:
        occ = [r for r, t in textes if recits.porte(t, d)]
        if not occ:
            absents.append(d)
            continue
        p = roles[occ[0]]
        op.citer(occ[0])
        suite = [roles[r] for r in occ[1:]]
        reponse = next((x for x in roles.values() if x["question"] == occ[0]), None)
        x = {"detail": d, "premiere_occurrence": occ[0], "initiateur": p["role"], "locuteur": p["locuteur"], "reprises": occ[1:],
             "repris_par_la_personne": any(y["role"] == "reponse" for y in suite), "reponse_immediate": reponse and {"ref": reponse["ref"], "type": reponse["type"], "nuances": reponse["nuances"]},
             "deja_dit_dans": [o.code for o in anterieurs if any(recits.porte(t.texte, d) for t in _unites(op, o.donnees["source"]))]}
        x["constat"] = ("Introduit par la question. Il ne vaut pas souvenir spontané." if p["role"] == "question" else "Apporté par la personne, " + ("sans question juste avant." if p["type"] == "souvenir_spontane" else "en réponse à une question qui ne le nommait pas."))
        if p["role"] == "question" and not x["repris_par_la_personne"]:
            alertes.append(f"« {d} » : la personne n'a jamais prononcé ces mots, seule la question les contient.")
        res.append(x)
    exps, entretien = [], _jour(v.donnees["date"], "Date de l'entretien")
    for x in e.expositions:
        j = _jour(x.date, "Date de l'exposition")
        if j and entretien and j > entretien:
            raise Invalide(f"« {x.description} » est postérieur à l'entretien ({x.date}) : il n'a pas pu l'influencer.")
        if x.statut == "etabli" and not x.etablie_par:
            raise Invalide(f"« {x.description} » : une exposition établie exige le passage qui l'établit. Sinon elle reste possible ou inconnue.")
        exps.append({**x.model_dump(), "ref": op.citer(x.ref)["ref"] if x.ref else None, "etablie_par": op.citer(x.etablie_par)["ref"] if x.etablie_par else None})
    suggerees = [{"nature": "question_suggestive", "description": f"« {x['detail']} » nommé par la question", "ref": x["premiere_occurrence"], "etablie_par": x["premiere_occurrence"], "date": v.donnees["date"], "statut": "etabli"}
                 for x in res if x["initiateur"] == "question"]
    enrichir(op, v, {**v.donnees, "details": res, "expositions": [*exps, *suggerees]})
    ouvertes = [n for n in ("document_montre", "echange", "publication") if n not in {x["nature"] for x in exps if x["statut"] == "etabli"}]
    return Sortie({"details": res, "details_absents": absents, "expositions": [*exps, *suggerees], "voies_inconnues": ouvertes},
                  "partielle" if absents else "realisee", f"Détail introuvable dans le support : {', '.join(absents)}." if absents else "",
                  [*alertes, *(["Exposition inconnue, laissée ouverte : " + ", ".join(x.replace("_", " ") for x in ouvertes) + "."] if ouvertes else [])])


class Rang(Entree):
    transcription: str = Field(title="Transcription", json_schema_extra=C)
    enregistrement: str | None = Field(None, title="Enregistrement", description="Segment du son ou de la vidéo", json_schema_extra=C)
    notes: str | None = Field(None, title="Notes", json_schema_extra=C)
    synthese: str | None = Field(None, title="Synthèse", json_schema_extra=C)


class Aligner(Entree):
    rangs: list[Rang] = Field(min_length=1, title="Passages alignés, dans l'ordre")


@operation("M13.4", Aligner)
def aligner(op: Op, e: Aligner) -> Sortie:
    v = _entretien(op)
    res, alertes, vus, precedent = [], [], set(), {}
    for r in e.rangs:
        x, textes = {}, {}
        for nom in ("transcription", "enregistrement", "notes", "synthese"):
            if ref := getattr(r, nom):
                c, a = citer(op, ref)
                x[nom], textes[nom] = c, c["texte"]
                alertes += a
        if len(x) < 2:
            raise Invalide(f"{x['transcription']['ref']} : un alignement met en regard au moins deux supports.")
        if piece(x["transcription"]["ref"]) != v.donnees["source"] and not any(piece(c["ref"]) == v.donnees["source"] for c in x.values()):
            raise Invalide(f"{x['transcription']['ref']} : aucun des supports alignés n'est celui de l'entretien.")
        x["marques"] = [{"support": n, **m} for n, t in textes.items() for m in recits.marques(t)]
        x["ecarts"] = [{"support": n, **d} for n, t in textes.items() if n != "transcription" and t.strip() for d in recits.ecarts_de_version(textes["transcription"], t)]
        x["locuteur"] = recits.locuteur(textes["transcription"])[0]
        x["changement_de_locuteur"] = bool(res) and x["locuteur"] != res[-1]["locuteur"]
        u = _unite_de(op, x["transcription"]["ref"])
        if precedent and u.numero < precedent["numero"] and piece(x["transcription"]["ref"]) == precedent["piece"]:
            raise Invalide("Les passages alignés ne suivent pas l'ordre de la transcription.")
        x["coupure_avant"] = None
        if "enregistrement" in x and precedent.get("son") is not None:
            s = _unite_de(op, x["enregistrement"]["ref"])
            if s.numero - precedent["son"] > 1:
                x["coupure_avant"] = f"{s.numero - precedent['son'] - 1} segment(s) de l'enregistrement sans transcription alignée"
        precedent = {"numero": u.numero, "piece": piece(x["transcription"]["ref"]), "son": _unite_de(op, x["enregistrement"]["ref"]).numero if "enregistrement" in x else precedent.get("son")}
        vus.add(x["transcription"]["ref"].split("[")[0])
        res.append(x)
    p = piece(res[0]["transcription"]["ref"])
    manquent = [u.repere for u in _unites(op, p) if u.texte.strip() and f"{p}@{u.transcription_rev}:{u.repere}" not in vus]
    perdus = [f"{x['transcription']['ref']} ({d['support']}, {d['genre']} {d['sens']})" for x in res for d in x["ecarts"]]
    if perdus:
        alertes.append("Négations, nombres ou heures qui diffèrent d'un support à l'autre : " + " ; ".join(perdus[:10]) + ".")
    coupures = [x["transcription"]["ref"] for x in res if x["coupure_avant"] or any(m["nature"] == "coupure" for m in x["marques"])]
    return Sortie({"rangs": res, "non_alignes": manquent, "coupures": coupures}, "partielle" if manquent else "realisee", f"{len(manquent)} passage(s) de la transcription non alignés." if manquent else "", alertes)


def _unite_de(op: Op, ref: str) -> Unite:
    return op.ctx.db.get(Unite, depot.citer(op.ctx, ref).unite_debut)


MESURES = ("accompagnement", "professionnel_forme", "enregistrement", "langage_adapte", "duree_et_pauses")


class Mesure(Entree):
    mesure: Literal["accompagnement", "professionnel_forme", "enregistrement", "langage_adapte", "duree_et_pauses"] = Field(title="Condition")
    statut: Literal["documentee", "absente", "non_documentee"] = Field("non_documentee", title="Ce que disent les pièces")
    preuve: str | None = Field(None, title="Passage", json_schema_extra=C)


class Accompagner(Entree):
    situation: Literal["mineur", "vulnerable", "ni_l_un_ni_l_autre", "inconnue"] = Field(title="Situation au jour de l'entretien")
    age: int | None = Field(None, ge=0, le=130, title="Âge au jour de l'entretien")
    fondement: str | None = Field(None, title="Passage qui l'indique", json_schema_extra=C)
    mesures: list[Mesure] = Field(default=[], title="Conditions d'accompagnement")
    limites: str | None = Field(None, title="Limites documentées", description="Faits consignés dans les pièces, sans appréciation de la personne")


@operation("M13.5", Accompagner)
def accompagner(op: Op, e: Accompagner) -> Sortie:
    v = _entretien(op)
    sans_jugement(e.limites)
    if e.age is not None and (e.age < 18) != (e.situation == "mineur") and not (e.age >= 18 and e.situation in ("vulnerable", "ni_l_un_ni_l_autre", "inconnue")):
        raise Invalide(f"Âge de {e.age} ans et situation « {e.situation.replace('_', ' ')} » ne concordent pas.")
    if e.situation in ("mineur", "vulnerable") and not e.fondement:
        raise Invalide("La minorité ou la vulnérabilité se fonde sur une pièce, pas sur une impression de lecture.")
    mesures = {m: {"mesure": m, "statut": "non_documentee", "preuve": None} for m in MESURES}
    for m in e.mesures:
        if m.statut != "non_documentee" and not m.preuve:
            raise Invalide(f"{m.mesure.replace('_', ' ')} : « {m.statut} » exige le passage qui le dit. Le silence des pièces se note « non documentée ».")
        mesures[m.mesure] = {"mesure": m.mesure, "statut": m.statut, "preuve": op.citer(m.preuve)["ref"] if m.preuve else None}
    concerne = e.situation in ("mineur", "vulnerable")
    res = {"situation": e.situation, "age": e.age, "fondement": op.citer(e.fondement)["ref"] if e.fondement else None, "mesures": list(mesures.values()) if concerne else [], "limites": e.limites,
           "renvoi": "L'effet de ces conditions sur le récit relève d'un professionnel habilité. Le logiciel ne l'évalue pas."}
    enrichir(op, v, {**v.donnees, "vulnerabilite": res})
    ouvertes = [m["mesure"].replace("_", " ") for m in mesures.values() if m["statut"] == "non_documentee"] if concerne else []
    inconnue = e.situation == "inconnue"
    return Sortie(res, "partielle" if ouvertes or inconnue else "realisee", "Situation de la personne inconnue." if inconnue else f"Conditions non documentées : {', '.join(ouvertes)}." if ouvertes else "",
                  [f"Condition dite absente : {m['mesure'].replace('_', ' ')}." for m in mesures.values() if m["statut"] == "absente"] if concerne else [])


@vues("M13")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append(lignes("Cadre de l'entretien", ["Élément", "Valeur"], [["Entretien", {"ref": s["entretien"]}], ["Support", {"ref": s["source"]}], ["Date", s["date"] or "inconnue"],
                          ["Délai depuis les faits", f"{s['delai_jours']} jours" if s["delai_jours"] is not None else "inconnu"], ["Langue", s["langue"] or "inconnue"], ["Interprète", s["interprete"] or "aucun indiqué"],
                          ["Étendue", s["support"]], ["Conservation", s["conservation"] or "inconnue"], *[[p["role"], p["code"]] for p in s["participants"]]]))
    if s := art.sortie(2):
        res.append(lignes("Questions et réponses", ["Passage", "Rôle", "Nature", "Question précédente", "Nuances"],
                          [[{"ref": x["ref"]}, x["role"].replace("_", " "), (x["type"] or "").replace("_", " "), {"ref": x["question"]} if x["question"] else None, ", ".join(n["mots"] for n in x["nuances"])] for x in s["segments"]]))
    if s := art.sortie(3):
        res.append(lignes("Qui a introduit le détail", ["Détail", "Première occurrence", "Introduit par", "Repris par la personne", "Constat"],
                          [[x["detail"], {"ref": x["premiere_occurrence"]}, {"etat": "contestee", "texte": "la question"} if x["initiateur"] == "question" else "la personne", "oui" if x["repris_par_la_personne"] else "non", x["constat"]] for x in s["details"]]))
        res.append(lignes("Expositions", ["Voie", "Description", "Date", "Certitude", "Passage"], [[x["nature"].replace("_", " "), x["description"], x["date"] or "inconnue", x["statut"], {"ref": x["ref"]} if x["ref"] else None] for x in s["expositions"]]))
    if s := art.sortie(4):
        res.append(lignes("Supports alignés", ["Transcription", "Enregistrement", "Notes", "Synthèse", "Écarts et marques"],
                          [[*({"ref": x[n]["ref"]} if n in x else None for n in ("transcription", "enregistrement", "notes", "synthese")),
                            " ; ".join([f"{d['support']} : {d['genre']} {d['sens']}" for d in x["ecarts"]] + [m["texte"] for m in x["marques"]] + ([x["coupure_avant"]] if x["coupure_avant"] else []))] for x in s["rangs"]]))
    if s := art.sortie(5):
        res.append(lignes("Conditions d'accompagnement", ["Condition", "Ce que disent les pièces", "Passage"], [[m["mesure"].replace("_", " "), m["statut"].replace("_", " "), {"ref": m["preuve"]} if m["preuve"] else None] for m in s["mesures"]]))
        res.append({"type": "texte", "titre": "Limite", "paragraphes": [s["renvoi"]]})
    return res
