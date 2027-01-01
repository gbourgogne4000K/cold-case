"""M02 • Définir le périmètre et protéger les personnes. La fiche garde des codes, des repères et des décisions, jamais une identité ni un texte masqué."""
from __future__ import annotations

import re
import zoneinfo
from typing import Literal

from pydantic import Field
from sqlalchemy import select

from backend.agents import concordance, envoi
from backend.agents.fournisseurs import DISTANTS
from backend.agents.roles import QUESTION_NEUTRE, registre
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Interdit, Introuvable, Invalide
from backend.modules.cadre import Artefact, Entree, Op, Sortie, operation, vues
from backend.modules.dates import DateCivile
from backend.storage import depot
from backend.storage.models import CaseMember, Extrait, Source, Unite, User

DROIT = {"archive_publique": "public", "communiquee_avec_autorisation": "autorise", "extrait": "extrait", "sous_restriction": "restreint", "simple_mention": "mention"}
LIB = {"archive_publique": "Archive publique", "communiquee_avec_autorisation": "Communiquée avec autorisation", "extrait": "Extrait", "sous_restriction": "Sous restriction", "simple_mention": "Simple mention"}


def membre(ctx: Ctx, login: str) -> tuple[User, str]:
    """Compte actif et membre du dossier, avec son rôle."""
    x = ctx.db.execute(select(User, CaseMember.role).join(CaseMember, CaseMember.user_id == User.id)
                       .where(CaseMember.case_id == ctx.case.id, User.login == login.strip().lower(), User.actif)).first()
    if x is None:
        raise Introuvable(f"« {login} » n'est pas un membre actif de ce dossier.")
    return x[0], x[1]


# --- M02.1 -----------------------------------------------------------------------------------------

class Qualification(Entree):
    source: str | None = Field(None, title="Pièce", description="Vide pour un document seulement mentionné", json_schema_extra={"widget": "source"})
    libelle: str | None = Field(None, title="Document mentionné", description="S'il n'est pas dans le dossier")
    statut: Literal["archive_publique", "communiquee_avec_autorisation", "extrait", "sous_restriction", "simple_mention"] = Field(title="Statut")
    droits_connus: str = Field(min_length=3, title="Droits d'usage connus", description="Qui a autorisé quoi, et pour quel usage. Écrivez « inconnus » si rien n'est établi")
    appui: str | None = Field(None, title="Passage qui l'établit", json_schema_extra={"widget": "citation"})


class Qualifier(Entree):
    qualifications: list[Qualification] = Field(min_length=1, title="Statut de chaque document")


@operation("M02.1", Qualifier)
def qualifier(op: Op, e: Qualifier) -> Sortie:
    res, alertes, vues_ = [], [], set()
    for q in e.qualifications:
        if (q.source is None) == (q.libelle is None):
            raise Invalide("Indiquez une pièce du dossier ou un document mentionné, pas les deux.")
        if q.source is None:
            if q.statut != "simple_mention":
                raise Invalide(f"« {q.libelle} » n'est pas dans le dossier : c'est une simple mention, on ne peut pas dire l'avoir consulté.")
            res.append({"source": None, "libelle": q.libelle, "statut": q.statut, "droit_enregistre": None, "concorde": True, "droits_connus": q.droits_connus, "appui": None})
            continue
        s = op.source(q.source)
        if s.code in vues_:
            raise Invalide(f"{s.code} figure deux fois.")
        vues_.add(s.code)
        concorde = DROIT[q.statut] == s.droit
        if not concorde:
            alertes.append(f"{s.code} : vous décrivez « {LIB[q.statut]} », le droit enregistré est « {s.droit} ». Seul un responsable peut le changer.")
        res.append({"source": s.code, "libelle": None, "statut": q.statut, "droit_enregistre": s.droit, "concorde": concorde, "droits_connus": q.droits_connus,
                    "appui": op.citer(q.appui)["ref"] if q.appui else None})
    codes = list(op.ctx.db.scalars(select(Source.code).where(Source.id.in_(depot.sources_visibles(op.ctx))).order_by(Source.code)))
    for c in codes:
        op.dependre(c, "perimetre")
    manquent = [c for c in codes if c not in vues_]
    motifs = [f"Pièces sans statut : {', '.join(manquent)}."] if manquent else []
    motifs += [f"Droits à confirmer par un responsable : {', '.join(r['source'] for r in res if not r['concorde'])}."] if any(not r["concorde"] for r in res) else []
    return Sortie({"documents": res, "sans_statut": manquent}, "partielle" if motifs else "realisee", " ".join(motifs), alertes, titre="Périmètre et protection des personnes")


# --- M02.2 -----------------------------------------------------------------------------------------

class Cadre(Entree):
    date_arret: DateCivile | None = Field(None, title="Date d'arrêt documentaire", description="Vide si elle n'est pas fixée")
    juridiction: str | None = Field(None, title="Juridiction", max_length=120)
    langue: str | None = Field(None, title="Langue de travail", max_length=20)
    fuseau: str | None = Field(None, title="Fuseau horaire", description="Par exemple Europe/Paris")
    precision: str | None = Field(None, title="Précision recherchée", description="Par exemple : à la minute, au jour")


@operation("M02.2", Cadre)
def cadrer(op: Op, e: Cadre) -> Sortie:
    if e.fuseau and e.fuseau not in zoneinfo.available_timezones():
        raise Invalide("Fuseau horaire inconnu.", champ="fuseau")
    c = op.ctx.case
    enregistre = {"date_arret": c.date_arret.isoformat() if c.date_arret else None, "juridiction": c.juridiction, "langue": c.langue, "fuseau": c.fuseau, "precision": None}
    champs = {k: {"valeur": v, "connu": v is not None, "au_dossier": enregistre[k]} for k, v in e.model_dump().items()}
    inconnus = [k for k, v in champs.items() if not v["connu"]]
    ecarts = [k for k, v in champs.items() if v["connu"] and v["au_dossier"] and v["au_dossier"] != v["valeur"]]
    return Sortie({"champs": champs, "inconnus": inconnus, "ecarts": ecarts}, "partielle" if inconnus else "realisee", f"Champs inconnus : {', '.join(inconnus)}." if inconnus else "",
                  [f"{k} : « {champs[k]['valeur']} » ici, « {champs[k]['au_dossier']} » dans le cadre du dossier." for k in ecarts])


# --- M02.3 -----------------------------------------------------------------------------------------

_COORDONNEES = {"téléphone": re.compile(r"(?<!\d)(?:\+33\s?|0)[1-9](?:[\s.-]?\d{2}){4}(?!\d)"), "adresse électronique": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+\w"),
                "adresse postale": re.compile(r"\b\d{1,4}\s?(?:bis|ter)?,?\s+(?:rue|avenue|boulevard|chemin|impasse|place|allée|route)\s+\w+", re.IGNORECASE),
                "numéro d'identité": re.compile(r"(?<!\d)[12]\s?\d{2}\s?(?:0[1-9]|1[0-2])\s?\d{2}\s?\d{3}\s?\d{3}(?:\s?\d{2})?(?!\d)")}
NATURES = {"coordonnees": "[coordonnées masquées]", "detail_intime": "[détail intime masqué]", "proche": "[donnée sur un proche masquée]", "autre": "[donnée masquée]"}


class Personne(Entree):
    code: str = Field(pattern=r"^[A-Z]{1,5}-\d{1,4}$", title="Code", description="Par exemple P-01. La concordance se saisit à part, par le responsable")
    qualite: str | None = Field(None, title="Qualité dans le dossier", description="Témoin, requérant, proche… sans nom")


class Masque(Entree):
    ref: str = Field(title="Passage à masquer", description="Repère avec sélection, par exemple S001@1:L02[10:24], ou l'unité entière", json_schema_extra={"widget": "citation"})
    nature: Literal["coordonnees", "detail_intime", "proche", "autre"] = Field(title="Nature")


class Proteger(Entree):
    personnes: list[Personne] = Field(default=[], title="Codes employés")
    masques: list[Masque] = Field(default=[], title="Passages à masquer", description="Donnez le repère seul, jamais la valeur")


@operation("M02.3", Proteger)
def proteger(op: Op, e: Proteger) -> Sortie:
    if len({p.code for p in e.personnes}) != len(e.personnes):
        raise Invalide("Deux personnes portent le même code.")
    connus = concordance.codes(op.ctx)
    masques = []
    for m in e.masques:
        ref = op.citer(m.ref)["ref"]   # le texte sélectionné n'est pas recopié ici
        ex = op.ctx.db.scalar(select(Extrait).where(Extrait.case_id == op.ctx.case.id, Extrait.ref == ref))
        if ex.unite_debut != ex.unite_fin:
            raise Invalide("Masquez une unité à la fois, avec ou sans sélection.", ref=ref)
        masques.append({"ref": ref, "nature": m.nature, "mention": NATURES[m.nature]})
    bases = {m["ref"].split("[")[0] for m in masques}
    restes = []
    for s, u in op.ctx.db.execute(select(Source, Unite).join(Unite, (Unite.source_id == Source.id) & (Unite.transcription_rev == Source.transcription_rev))
                                  .where(Source.id.in_(depot.sources_visibles(op.ctx))).order_by(Source.code, Unite.numero)):
        op.dependre(s.code, "perimetre")
        ref = f"{s.code}@{u.transcription_rev}:{u.repere}"
        restes += [{"ref": ref, "nature": n} for n, motif in _COORDONNEES.items() if ref not in bases and motif.search(u.texte)]
    sans = [p.code for p in e.personnes if p.code not in connus]
    motifs = ([f"Codes sans concordance enregistrée : {', '.join(sans)}."] if sans else []) + ([f"{len(restes)} passage(s) portent encore des coordonnées apparentes."] if restes else [])
    return Sortie({"personnes": [{"code": p.code, "qualite": p.qualite, "concordance": p.code in connus} for p in e.personnes], "masques": masques, "a_examiner": restes,
                   "concordance": "tenue à part, lisible par le responsable seul, absente des exports"},
                  "partielle" if motifs else "realisee", " ".join(motifs), [f"{r['ref']} : {r['nature']} apparente, à masquer ou à justifier." for r in restes[:20]])


# --- M02.4 -----------------------------------------------------------------------------------------

Usage = Literal["transmettre", "relire", "citer", "diffuser"]
_USAGES = {"relire": {"public", "autorise", "restreint", "extrait"}, "citer": {"public", "autorise", "extrait"}, "transmettre": envoi.TRANSMISSIBLES, "diffuser": {"public"}}


class Transmettre(Entree):
    sources: list[str] = Field(min_length=1, max_length=100, title="Pièces", json_schema_extra={"widget": "source"})
    reperes: dict[str, list[str]] = Field(default={}, title="Passages retenus", description="Par pièce. Vide : la pièce entière")
    destination: Literal["simule", "local", "anthropic", "claude_code", "relecteur", "diffusion"] = Field(title="Destinataire ou outil")
    role: str = Field("R03", title="Rôle d'analyse", description="Pour un outil d'analyse")
    usage: Usage = Field("transmettre", title="Usage")
    finalite: str = Field(min_length=5, title="Finalité")
    fin: DateCivile | None = Field(None, title="Autorisation valable jusqu'au")


@operation("M02.4", Transmettre)
def transmettre(op: Op, e: Transmettre) -> Sortie:
    """Empreinte et repères de ce qui partirait maintenant. Un recalcul relit les droits du moment : une autorisation retirée fait échouer le lot."""
    if e.role not in registre():
        raise Invalide("Rôle d'analyse inconnu.")
    ctx, refus = op.ctx, []
    for c in dict.fromkeys(e.sources):
        s = op.source(c)
        if s.droit == "indetermine" and e.usage != "relire":
            refus.append({"source": c, "motif": "droit d'usage indéterminé"})
        elif s.droit not in _USAGES[e.usage] and s.droit != "indetermine":
            refus.append({"source": c, "motif": f"droit « {s.droit} » insuffisant pour {e.usage}"})
    if e.destination in DISTANTS:
        deja = {r["source"] for r in refus}
        refus += [r for r in envoi.refus_pieces(ctx, e.sources) if r["source"] not in deja] + [{"source": None, "motif": m} for m in envoi.refus_dossier(ctx, e.destination)]
    if e.destination == "simule" and not ctx.case.fictif:
        refus.append({"source": None, "motif": "le fournisseur simulé est réservé aux dossiers fictifs"})
    if refus:
        raise Invalide("Transfert refusé : " + " ; ".join(f"{r['source'] or 'dossier'}, {r['motif']}" for r in refus) + ". Travaillez sur des extraits autorisés.", refus=refus)
    x, lot = concordance.preparer(ctx, e.sources, e.reperes, e.role, [], QUESTION_NEUTRE)
    caracteres = sum(len(p.texte) for p in x.passages)
    return Sortie({"destination": e.destination, "distant": e.destination in DISTANTS, "usage": e.usage, "role": e.role, "finalite": e.finalite, "fin": e.fin, "etabli_a_la_revision": ctx.case.revision,
                   "lot": lot, "fragments": [p.ref for p in x.passages], "caracteres": caracteres, "substitutions": x.masques.appliques, "empreinte": x.empreinte(),
                   "pieces": [{"source": c, "droit": depot.source(ctx, c).droit} for c in dict.fromkeys(e.sources)], "reevaluation": "droits relus au moment de chaque envoi"},
                  alertes=["Cet accord de méthode ne vaut pas envoi : l'envoi a son propre aperçu et son propre accord."] if e.destination in DISTANTS else [])


# --- M02.5 -----------------------------------------------------------------------------------------

Categorie = Literal["consultation_documentaire", "acte_reserve_a_une_autorite", "analyse_d_expert", "demarche_exterieure"]
_HORS = re.compile(r"\b(interroger|auditionner|convoquer|perquisition\w*|saisir|prélever|prélèvement|contacter|appeler|se rendre|analyser en laboratoire|expertiser)\b", re.IGNORECASE)


class Demarche(Entree):
    libelle: str = Field(min_length=3, title="Démarche")
    categorie: Categorie = Field(title="Catégorie")
    responsable: str | None = Field(None, title="Responsable habilité", description="Identifiant d'un responsable du dossier")


class Separer(Entree):
    demarches: list[Demarche] = Field(min_length=1, title="Démarches envisagées")


@operation("M02.5", Separer)
def separer(op: Op, e: Separer) -> Sortie:
    res, sans = [], []
    for d in e.demarches:
        reservee = d.categorie != "consultation_documentaire"
        if not reservee and (m := _HORS.search(d.libelle)):
            raise Invalide(f"« {m.group()} » n'est pas une consultation documentaire. Classez cette démarche parmi les actes réservés, les expertises ou les démarches extérieures.")
        if d.responsable:
            u, role = membre(op.ctx, d.responsable)
            if reservee and role != "responsable":
                raise Interdit(f"{u.login} n'est pas responsable de ce dossier : cette démarche ne peut pas lui être confiée.")
        elif reservee:
            sans.append(d.libelle)
        res.append({"libelle": d.libelle, "categorie": d.categorie, "responsable": d.responsable, "ouverte_au_logiciel": not reservee})
    return Sortie({"demarches": res, "reservees": [r["libelle"] for r in res if not r["ouverte_au_logiciel"]]}, "partielle" if sans else "realisee",
                  f"Sans responsable habilité : {' ; '.join(sans)}." if sans else "")


@vues("M02")
def _vues(art: Artefact) -> list[dict]:
    res = []
    if s := art.sortie(1):
        res.append({"type": "tableau", "titre": "Statut des documents", "colonnes": ["Document", "Statut", "Droit enregistré", "Droits connus"],
                    "lignes": [[{"ref": d["source"]} if d["source"] else d["libelle"], LIB[d["statut"]],
                                d["droit_enregistre"] if d["concorde"] else {"etat": "a_revoir", "texte": d["droit_enregistre"]}, d["droits_connus"]] for d in s["documents"]]})
    if s := art.sortie(2):
        res.append({"type": "tableau", "titre": "Cadre du travail", "colonnes": ["Champ", "Valeur"],
                    "lignes": [[k, v["valeur"] if v["connu"] else {"etat": "inconnu", "texte": "Inconnu"}] for k, v in s["champs"].items()]})
    if s := art.sortie(3):
        res.append({"type": "tableau", "titre": "Codes de substitution", "colonnes": ["Code", "Qualité", "Concordance"], "lignes": [[p["code"], p["qualite"], "Enregistrée" if p["concordance"] else "Manquante"] for p in s["personnes"]]})
        res.append({"type": "tableau", "titre": "Passages masqués ou à examiner", "colonnes": ["Passage", "Nature", "État"],
                    "lignes": [[{"ref": m["ref"]}, m["nature"], "Masqué"] for m in s["masques"]] + [[{"ref": r["ref"]}, r["nature"], {"etat": "a_revoir", "texte": "À examiner"}] for r in s["a_examiner"]]})
    if s := art.sortie(4):
        res.append({"type": "tableau", "titre": "Fragments transmissibles", "colonnes": ["Passage", "Destination", "Usage"], "lignes": [[{"ref": r}, s["destination"], s["usage"]] for r in s["fragments"]]})
        res.append({"type": "texte", "titre": "Empreinte du lot", "paragraphes": [s["empreinte"], f"{len(s['fragments'])} fragment(s), {s['substitutions']} substitution(s). {s['reevaluation'].capitalize()}."]})
    if s := art.sortie(5):
        res.append({"type": "tableau", "titre": "Démarches", "colonnes": ["Démarche", "Catégorie", "Responsable"], "lignes": [[d["libelle"], d["categorie"].replace("_", " "), d["responsable"]] for d in s["demarches"]]})
    return res
