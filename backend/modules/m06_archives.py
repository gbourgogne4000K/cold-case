"""M06 • Rechercher les archives ouvertes. Le logiciel prépare et consigne ; l'humain consulte. Aucune requête ne part d'ici."""
from __future__ import annotations

import datetime as dt
import re
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.documents import plages_source
from backend.documents.partage import citer, lignes
from backend.documents.recherche import chercher, sans_accent
from backend.domain.erreurs import EnAttente, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.storage import depot
from backend.storage.models import CorrespondanceIdentite, Source

S = {"widget": "source"}
_ARTICLE = re.compile(r"^(le|la|les|l['’]|un|une|des|du|de la|the|a|an)\s*", re.I)


def _date(v: str, champ: str, futur: bool = False) -> dt.date:
    try:
        d = dt.date.fromisoformat(v)
    except ValueError:
        raise Invalide(f"{champ} : date attendue au format AAAA-MM-JJ.", recu=v) from None
    if not futur and d > dt.date.today():
        raise Invalide(f"{champ} : cette date est à venir, la consultation n'a pas eu lieu.", recu=v)
    return d


class Titre(Entree):
    texte: str = Field(min_length=2, title="Titre")
    langue: str = Field(title="Langue", description="Code court : fr, en, de…", max_length=10)


class Lacune(Entree):
    question: str = Field(min_length=8, title="Lacune précise", description="Ce qui manque, et ce que le document trancherait")
    organisme: str | None = Field(None, title="Organisme producteur")
    cote: str | None = Field(None, title="Cote")
    epoque_debut: int | None = Field(None, title="Époque, première année", ge=1000, le=2200)
    epoque_fin: int | None = Field(None, title="Époque, dernière année", ge=1000, le=2200)
    langue_origine: str = Field("fr", title="Langue d'origine du document")
    titres: list[Titre] = Field(default=[], title="Titres connus")
    mentionne_par: str | None = Field(None, title="Passage qui mentionne le document", json_schema_extra={"widget": "citation"})


def _variantes(t: str) -> list[str]:
    nu = _ARTICLE.sub("", t).strip()
    return [v for v in dict.fromkeys([t, nu, sans_accent(nu), re.sub(r"[-'’]", " ", sans_accent(nu))]) if v]


@operation("M06.1", Lacune)
def lacune(op: Op, e: Lacune) -> Sortie:
    if not (e.cote or e.titres or e.organisme):
        raise EnAttente("Il faut au moins une cote, un titre ou l'organisme producteur pour que la recherche vise un document.")
    if e.epoque_debut and e.epoque_fin and e.epoque_fin < e.epoque_debut:
        raise Invalide("Époque renversée.")
    passage, alertes = citer(op, e.mentionne_par) if e.mentionne_par else (None, [])
    titres = [{"texte": t.texte, "langue": t.langue, "variantes": _variantes(t.texte)} for t in e.titres]
    if titres and not any(t["langue"] == e.langue_origine for t in titres):
        alertes.append(f"Aucun titre dans la langue d'origine ({e.langue_origine}) : une recherche sur un titre traduit manque souvent le document.")
    # Le document est peut-être déjà au dossier : chercher dedans avant de chercher dehors.
    deja = {}
    for forme in [x for x in (e.cote, *(t.texte for t in e.titres)) if x]:
        r = chercher(op.ctx, forme, exact=True, limite=5, voisins=0)
        if r["resultats"]:
            deja[forme] = [x["ref"] for x in r["resultats"]]
    connues = [s.code for s in op.ctx.db.scalars(select(Source).where(Source.id.in_(depot.sources_visibles(op.ctx)), Source.cote.is_not(None)))
               if e.cote and s.cote.strip().lower() == e.cote.strip().lower()]
    for c in connues:
        op.source(c, "perimetre")
    if connues:
        alertes.append(f"Une pièce du dossier porte déjà cette cote : {', '.join(connues)}.")
    if deja:
        alertes.append("Le document est nommé dans le dossier. Une mention n'est pas le document.")
    manque = [n for n, v in (("organisme producteur", e.organisme), ("cote", e.cote), ("époque", e.epoque_debut or e.epoque_fin), ("titre", titres)) if not v]
    return Sortie({"question": e.question, "organisme": e.organisme, "cote": e.cote, "epoque": [e.epoque_debut, e.epoque_fin], "langue_origine": e.langue_origine,
                   "titres": titres, "passage": passage, "mentions_au_dossier": deja, "pieces_de_meme_cote": connues, "inconnus": manque},
                  alertes=alertes, titre=f"Recherche : {e.question[:120]}")


class Preparer(Entree):
    contraire: str = Field(min_length=3, title="Ce qui contredirait la piste", description="Termes à chercher pour la mettre en défaut")
    termes_annexes: list[str] = Field(default=[], title="Annexes visées")
    termes_prives: list[str] = Field(default=[], title="Termes à ne jamais écrire dans une requête", description="Noms réels, adresses. Ils ne sont pas conservés.")


@operation("M06.2", Preparer)
def preparer(op: Op, e: Preparer) -> Sortie:
    s = op.section(1)
    titres = [v for t in s["titres"] for v in t["variantes"][:2]] or [" ".join(x for x in (s["organisme"], s["cote"]) if x)]
    a, b = s["epoque"]
    epoque = f" {a or ''}..{b or ''}" if a or b else ""
    corrige = {"fr": ("erratum", "rectificatif", "version modifiée"), "en": ("erratum", "corrigendum", "revised")}.get(s["langue_origine"], ("erratum", "corrigendum"))
    familles = {
        "document": [*(f'"{s["cote"]}"' for _ in [0] if s["cote"]), *(f'"{t}"{epoque}' for t in titres)],
        "annexes": [f'"{titres[0]}" {x}' for x in (e.termes_annexes or ["annexe", "pièce jointe"])],
        "corrections": [f'"{titres[0]}" {x}' for x in corrige],
        "inventaires": [" ".join(x for x in ("inventaire", s["organisme"], s["cote"] and f'"{s["cote"]}"') if x) + epoque],
        "contradiction": [f'"{titres[0]}" {e.contraire}', e.contraire + epoque],
    }
    interdits = [x for x in e.termes_prives if x.strip()] + list(op.ctx.db.scalars(select(CorrespondanceIdentite.valeur).where(CorrespondanceIdentite.case_id == op.ctx.case.id)))
    requetes = []
    for genre, qs in familles.items():
        for q in dict.fromkeys(x.strip() for x in qs):
            # Le motif du refus ne répète pas le terme protégé.
            if any(re.search(rf"(?<!\w){re.escape(sans_accent(x.strip()))}(?!\w)", sans_accent(q)) for x in interdits):
                raise Invalide(f"Une requête de la famille « {genre} » contiendrait un terme protégé. Reformulez la lacune, le titre ou la contradiction avec des termes publics.")
            requetes.append({"id": f"Q{len(requetes) + 1}", "famille": genre, "texte": q, "etat": "prevue"})
    return Sortie({"requetes": requetes, "mention": "Requêtes préparées, non envoyées. Leur exécution est manuelle."})


Resultat = Literal["document_accessible", "notice", "refus", "resultat_de_recherche", "non_executee"]


class Consultation(Entree):
    requete: str = Field(title="Requête", description="Q1, Q2…")
    resultat: Resultat = Field(title="Ce qui a été obtenu")
    autorisee: bool = Field(False, title="Accès autorisé et consultation faite")
    url: str | None = Field(None, title="Adresse ou lieu de consultation")
    date: str | None = Field(None, title="Date de consultation")
    page: str | None = Field(None, title="Page")
    auteur: str | None = Field(None, title="Auteur")
    limite: str | None = Field(None, title="Limite d'accès", description="Motif du refus, extrait seulement, inscription…")
    source: str | None = Field(None, title="Pièce importée", json_schema_extra=S)


class Consulter(Entree):
    consultations: list[Consultation] = Field(min_length=1, title="Consultations")


@operation("M06.3", Consulter)
def consulter(op: Op, e: Consulter) -> Sortie:
    requetes = {q["id"]: q for q in op.section(2)["requetes"]}
    res, alertes = [], []
    for c in e.consultations:
        if c.requete not in requetes:
            raise Invalide(f"Requête {c.requete} inconnue.")
        x = {**c.model_dump(), "texte": requetes[c.requete]["texte"], "examine": False, "passages_verifies": 0}
        if not c.autorisee or c.resultat == "non_executee":
            if c.source:
                raise Invalide(f"{c.requete} : une pièce ne peut pas provenir d'une consultation non autorisée ou non faite.")
            res.append({**x, "statut": "prevue"})
            continue
        if not c.date or not c.url:
            raise Invalide(f"{c.requete} : une consultation faite a une date et une adresse ou un lieu.")
        _date(c.date, c.requete)
        if c.resultat == "refus" and not c.limite:
            raise Invalide(f"{c.requete} : notez la portée exacte du refus.")
        if c.resultat != "document_accessible" and c.source:
            raise Invalide(f"{c.requete} : une notice, un refus ou un résultat de recherche n'est pas le document. La pièce importée relève d'un document ouvert.")
        x["statut"] = {"document_accessible": "accessible_non_examine", "notice": "notice_seule", "refus": "refuse", "resultat_de_recherche": "resultat_seul"}[c.resultat]
        if c.source:
            # « Lu » se constate dans la couverture déclarée de la pièce, pas dans cette saisie.
            s = op.source(c.source)
            lues = sum(b["examine_lisible"] + sum(f - d + 1 for d, f in b["illisibles_controles"]) for b in plages_source.bilan(op.ctx, s))
            x["unites_examinees"] = lues
            if lues:
                x["statut"], x["examine"] = "examine", True
        elif c.resultat == "document_accessible":
            alertes.append(f"{c.requete} : document accessible mais pas importé. Il ne pourra pas être cité.")
        if not c.auteur or not c.page:
            alertes.append(f"{c.requete} : auteur ou page non relevés.")
        res.append(x)
    faites = {x["requete"] for x in res if x["statut"] != "prevue"}
    reste = [q for q in requetes if q not in faites]
    return Sortie({"consultations": res, "documents_lus": sum(x["examine"] for x in res), "documents_accessibles": sum(x["resultat"] == "document_accessible" and x["statut"] != "prevue" for x in res),
                   "notices": sum(x["statut"] == "notice_seule" for x in res), "refus": sum(x["statut"] == "refuse" for x in res), "requetes_prevues": reste},
                  "partielle" if reste else "realisee", f"Requêtes encore prévues : {', '.join(reste)}." if reste else "", alertes)


class Controle(Entree):
    source: str = Field(title="Document importé", json_schema_extra=S)
    site: Literal["officiel", "reprise", "inconnu"] = Field(title="Provenance du site")
    site_motif: str = Field(min_length=3, title="Comment la provenance a été contrôlée")
    version_lue: str | None = Field(None, title="Version du fichier lu")
    version_recente: str | None = Field(None, title="Version plus récente ou correctif repéré")
    contenu: str | None = Field(None, title="Passage vérifié", json_schema_extra={"widget": "citation"})
    contenu_texte: str | None = Field(None, title="Texte attendu de ce passage")
    source_citee: str | None = Field(None, title="Source que cette reprise cite")
    source_citee_piece: str | None = Field(None, title="Source citée, si elle est au dossier", json_schema_extra=S)


class Controler(Entree):
    controles: list[Controle] = Field(min_length=1, title="Contrôles séparés")


@operation("M06.4", Controler)
def controler(op: Op, e: Controler) -> Sortie:
    ouverts = {x["source"] for x in op.section(3)["consultations"] if x["source"]}
    if not ouverts:
        raise EnAttente("Aucun document n'a été ouvert et importé : il n'y a rien à contrôler.")
    res, alertes, restent = [], [], []
    for c in e.controles:
        if c.source not in ouverts:
            raise Invalide(f"{c.source} ne vient pas d'une consultation de cette fiche.")
        s = op.source(c.source)
        suite = [x.code for x in op.ctx.db.scalars(select(Source).where(Source.precedente_id == s.id, Source.id.in_(depot.sources_visibles(op.ctx))))]
        contenu = {"etat": "non_verifie", "passage": None}
        if c.contenu:
            if not c.contenu.startswith((f"{c.source}@", f"{c.source}:")):
                raise Invalide(f"Le passage vérifié doit venir de {c.source}.")
            p, a = citer(op, c.contenu, c.contenu_texte)
            alertes += a
            contenu = {"etat": "verifie", "passage": p}
        if c.site == "reprise" and not c.source_citee:
            raise Invalide(f"{c.source} est une reprise : indiquez la source qu'elle cite, ou qualifiez le site autrement.")
        remontee = None
        if c.source_citee:
            remontee = {"libelle": c.source_citee, "piece": c.source_citee_piece, "etat": "au_dossier" if c.source_citee_piece else "a_obtenir"}
            if c.source_citee_piece:
                op.source(c.source_citee_piece)
            else:
                restent.append(c.source_citee)
        version = "depassee" if suite or c.version_recente else "non_verifiee" if not c.version_lue else "lue_sans_plus_recente_connue"
        if version == "depassee":
            alertes.append(f"{c.source} : une version plus récente ou un correctif existe ({', '.join([*suite, *([c.version_recente] if c.version_recente else [])])}).")
        res.append({"source": c.source, "provenance": {"etat": c.site, "motif": c.site_motif}, "version": {"etat": version, "lue": c.version_lue, "plus_recente": c.version_recente, "au_dossier": suite},
                    "contenu": contenu, "remontee": remontee})
    sans = sorted(ouverts - {x["source"] for x in res}) + [x["source"] for x in res if x["contenu"]["etat"] != "verifie" or x["version"]["etat"] == "non_verifiee" or x["provenance"]["etat"] == "inconnu"]
    return Sortie({"controles": res, "a_obtenir": restent}, "partielle" if sans else "realisee",
                  f"Provenance, version ou contenu encore à vérifier : {', '.join(dict.fromkeys(sans))}." if sans else "", alertes)


_ABSENCE = re.compile(r"\b(n['’]existe (pas|plus)|n['’]a jamais exist\w+|inexistan\w+|d[ée]truit\w*|disparu\w*|perdu\w*|a été effac\w+|does not exist|destroyed)\b", re.I)


class Infructueuse(Entree):
    requete: str = Field(title="Requête")
    perimetre: str | None = Field(None, title="Périmètre exact", description="Catalogue, fonds, années, langue interrogés")
    date: str | None = Field(None, title="Date")
    resultat: Literal["vide", "refus", "notice_seule"] = Field("vide", title="Résultat")
    constat: str = Field("", title="Constat", description="Ce que la recherche montre, sans en tirer l'absence de la pièce")


class Consigner(Entree):
    infructueuses: list[Infructueuse] = Field(default=[], title="Recherches sans document")


@operation("M06.5", Consigner)
def consigner(op: Op, e: Consigner) -> Sortie:
    requetes = {q["id"]: q for q in op.section(2)["requetes"]}
    s3 = op.art.sortie(3) or {"consultations": []}
    abouties = {x["requete"] for x in s3["consultations"] if x["statut"] in ("examine", "accessible_non_examine")}
    journal = []
    for i in e.infructueuses:
        if i.requete not in requetes:
            raise Invalide(f"Requête {i.requete} inconnue.")
        if not i.perimetre or not i.date:
            raise Invalide(f"{i.requete} : une recherche vide sans périmètre ni date ne vaut rien. Renseignez les deux.")
        _date(i.date, i.requete)
        if m := _ABSENCE.search(i.constat):
            raise Invalide(f"« {m.group()} » : une recherche vide ne démontre ni l'absence ni la destruction d'une pièce.")
        if i.requete in abouties and i.resultat == "vide":
            raise Invalide(f"{i.requete} a donné un document : elle n'est pas infructueuse.")
        journal.append({**i.model_dump(), "texte": requetes[i.requete]["texte"], "famille": requetes[i.requete]["famille"]})
    faites = {x["requete"] for x in journal} | {x["requete"] for x in s3["consultations"] if x["statut"] != "prevue"}
    reste = [q for q in requetes if q not in faites]
    notices = [x["requete"] for x in s3["consultations"] if x["statut"] in ("notice_seule", "refuse", "resultat_seul")]
    lacunes = sorted({requetes[q]["famille"] for q in reste})
    return Sortie({"journal": journal, "executees": len(faites), "prevues": reste, "references_a_obtenir": [*notices, *((op.art.sortie(4) or {}).get("a_obtenir", []))],
                   "portee": f"{len(faites)} requête(s) exécutée(s) sur {len(requetes)}. Un résultat vide décrit le périmètre interrogé à sa date, rien de plus."},
                  "partielle" if reste else "realisee", f"Familles non cherchées : {', '.join(lacunes)}." if reste else "",
                  ["La recherche de ce qui contredirait la piste n'a pas été faite."] if "contradiction" in lacunes else [])


@vues("M06")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append({"type": "texte", "titre": "Lacune", "paragraphes": [s["question"], f"Organisme : {s['organisme'] or 'inconnu'}. Cote : {s['cote'] or 'inconnue'}."]})
        if s["passage"]:
            res.append({"type": "citation", "titre": "Mention dans le dossier", **s["passage"]})
    if s := art.sortie(2):
        faites = {x["requete"]: x["statut"] for x in (art.sortie(3) or {}).get("consultations", [])}
        res.append(lignes("Requêtes", ["N°", "Famille", "Texte", "État"], [[q["id"], q["famille"], q["texte"], {"etat": faites.get(q["id"], "prevue"), "texte": faites.get(q["id"], "prévue").replace("_", " ")}] for q in s["requetes"]]))
    if s := art.sortie(3):
        res.append(lignes("Consultations", ["Requête", "Statut", "Lieu", "Date", "Pièce", "Limite"],
                          [[x["requete"], x["statut"].replace("_", " "), x["url"], x["date"], {"ref": x["source"]} if x["source"] else None, x["limite"]] for x in s["consultations"]]))
        res.append({"type": "texte", "titre": "Bilan", "paragraphes": [f"Documents réellement lus : {s['documents_lus']}. Accessibles : {s['documents_accessibles']}. Notices : {s['notices']}. Refus : {s['refus']}."]})
    if s := art.sortie(4):
        res.append(lignes("Trois contrôles séparés", ["Pièce", "Provenance", "Version", "Contenu"],
                          [[{"ref": x["source"]}, x["provenance"]["etat"], x["version"]["etat"].replace("_", " "), {"ref": x["contenu"]["passage"]["ref"]} if x["contenu"]["passage"] else {"etat": "attente", "texte": "non vérifié"}] for x in s["controles"]]))
    if s := art.sortie(5):
        res.append(lignes("Recherches infructueuses", ["Requête", "Périmètre", "Date", "Résultat", "Constat"], [[x["texte"], x["perimetre"], x["date"], x["resultat"].replace("_", " "), x["constat"]] for x in s["journal"]]))
        res.append({"type": "texte", "titre": "Portée", "paragraphes": [s["portee"]]})
    return res
