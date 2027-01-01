"""Montage d'une campagne par les routes réelles. Les lecteurs de ces tests sont simulés : ils éprouvent le dispositif, ils ne mesurent rien."""
from __future__ import annotations

from tests.conftest import Client

E = "/api/v1/evaluations"
SCELLE = "ZIBELINE-4471"
TARDIF = "Le coffret vert contenait la quittance recherchée depuis le début."


def appel(c: Client, methode: str, chemin: str, corps=None, statut=(200, 201), **kw):
    r = c.http.request(methode, E + chemin, json=corps, **kw)
    assert r.status_code in ((statut,) if isinstance(statut, int) else statut), f"{chemin} {r.status_code} {r.text}"
    return r.json()


def petit_cas(n: int, difficulte: int = 1, sans: bool = False, **kw) -> dict:
    """Un dossier de deux pièces, sa pièce réservée et son corrigé, tous marqués."""
    return {"code": f"C{n:02d}", "coupure": "2020-06-30", "question": f"Que reste-t-il à vérifier sur la remise numéro {n} ?", "difficulte": difficulte, "fictif": True,
            "pieces": [{"texte": f"L01 - Remise {n} : le registre du quai note une sortie vers 18 h.\nL02 - Le coffret est resté fermé.", "disponible_le": "2020-02-01"},
                       {"texte": f"L01 - Remise {n} : la liste des clés a été relue, rien ne manque.\nL02 - Le bordereau du transporteur n'est pas joint.", "disponible_le": "2020-03-01"},
                       {"texte": f"L01 - {TARDIF}\nL02 - {SCELLE} remise {n}", "disponible_le": "2020-09-01", "reservee": True, "nom": f"quittance {SCELLE}"}],
            "corrige": {"resume": f"Le bordereau tranche. {SCELLE}", "aucune_verification_utile": sans, "marqueurs": [SCELLE], "verifications_utiles": [] if sans else [{"point": "sortie", "document": "bordereau", "preuve": "R01:L01"}],
                        "deja_faites": [{"document": "liste des clés", "ref": "S002:L01"}]}, **kw}


def piste(**kw) -> dict:
    return {"question": "Le bordereau du transporteur confirme-t-il l'heure de sortie ?", "constat": "Le registre donne une heure approximative et le bordereau manque.", "sources": ["S001@1:L01", "S002@1:L02"],
            "action": {"genre": "demander", "libelle": "Demander le bordereau au transporteur", "document": "bordereau du transporteur", "depositaire": None, "point": "heure de sortie"},
            "si_favorable": "L'heure est confirmée et la sortie est datée.", "si_defavorable": "L'heure change et la note doit être reprise.", "decision": "Clôture du point sur la sortie", **kw}


class Campagne:
    def __init__(self, compte, n_lecteurs=3, n_evaluateurs=2, cas=(), lot=None, nature="simule", graine=7, protocole=None):
        self.resp = compte()
        self.id = appel(self.resp, "POST", "/campagnes", {"titre": "Essai", "lot": lot or "pilote", "graine": graine})["id"]
        self.lecteurs, self.evaluateurs = [compte() for _ in range(n_lecteurs)], [compte() for _ in range(n_evaluateurs)]
        for c, role in [*((x, "lecteur") for x in self.lecteurs), *((x, "evaluateur") for x in self.evaluateurs)]:
            self.r("PUT", "/participants", {"login": c.login, "role": role, "nature": nature})
        if protocole:
            self.r("PUT", "/protocole", protocole)
        for x in cas:
            self.r("POST", "/cas", x)
        if lot:
            self.r("POST", "/lot", {"lot": lot})

    def r(self, methode, chemin, corps=None, qui=None, **kw):
        return appel(qui or self.resp, methode, f"/campagnes/{self.id}{chemin}", corps, **kw)

    def suivi(self) -> dict[str, dict]:
        return {p["code"]: p for p in self.r("GET", "/affectation")["passages"]}

    def prochain(self, lecteur) -> dict | None:
        return next((p for p in self.r("GET", "/passages", qui=lecteur) if p["etat"] == "prevu"), None)

    def demarrer(self, lecteur, condition=None, connait=False) -> dict:
        """Démarre les passages dans l'ordre jusqu'à celui de la condition demandée, en rendant les précédents par abstention."""
        while True:
            p = self.prochain(lecteur)
            d = appel(lecteur, "POST", f"/passages/{p['code']}/demarrer", {"connait_deja": connait})
            lecteur.case = d["dossier"]
            if condition in (None, d["condition"]):
                return d
            self.rendre(lecteur, d["code"])

    def rendre(self, lecteur, code, pistes=(), abstention="Aucune vérification utile ne ressort des pièces lues.", reconnu=False):
        appel(lecteur, "PUT", f"/passages/{code}/brouillon", {"pistes": list(pistes), "abstention": None if pistes else abstention})
        return appel(lecteur, "POST", f"/passages/{code}/gel", {"dossier_reconnu": reconnu})

    def tout_rendre(self, strategie=lambda d: ()):
        for lec in self.lecteurs:
            while self.prochain(lec):
                d = self.demarrer(lec)
                self.rendre(lec, d["code"], strategie(d))

    def juger(self, **criteres):
        """Deux avis identiques sur tout ce qui attend."""
        for ev in self.evaluateurs[:2]:
            for t in self.r("GET", "/travaux", qui=ev):
                if not t["aveugle"]["le_mien"]:
                    avis(ev, t, **criteres)

    def reveler(self):
        for x in self.r("GET", "")["cas"]:
            self.r("POST", f"/cas/{x['code']}/reveler")


OUI = {"nouveaute": "oui", "fondement": "oui", "faisabilite": "oui", "distinction": "oui", "motif": "lu et vérifié"}


def avis(ev, t, statut=201, **criteres):
    corps = {"duree_min": 4, "pistes": [{"rang": i, **OUI, **criteres} for i in range(1, t["pistes"] + 1)]}
    if t["abstention"]:
        corps |= {"abstention_justifiee": "oui", "motif_abstention": "pièces relues"}
    return appel(ev, "POST", f"/travaux/{t['code']}/avis", corps, statut=statut)


def issue(ev, code, *issues, preuve="R01:L01", statut=201):
    return appel(ev, "POST", f"/travaux/{code}/issues", {"duree_min": 6, "pistes": [{"rang": i, "issue": x, "preuve": preuve if x.startswith("utile") else None, "motif": "comparé à la pièce ouverte"} for i, x in enumerate(issues, 1)]}, statut=statut)
