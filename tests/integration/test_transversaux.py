"""Contrôles transversaux qui traversent plusieurs chantiers."""
import os
import re
import subprocess
import sys

import pytest

from tests.conftest import RACINE

ORI = "2014-10-25T00:00:00+02:00"


def _trajet(c, dep, arr, duree):
    f = c.op("M20.1", {"depart": {"evenement": dep}, "arrivee": {"evenement": arr}, "duree": {"min": duree, "libre": True, "hypothese": True}})["code"]
    c.op("M20.2", {}, f)
    return f, c.op("M20.3", {}, f)["sections"]["3"]["sortie"]


@pytest.mark.transversal("Q12")
def test_horloge_partagee_minuit_et_heure_ambigue(client):
    c = client
    c.importer("cam.txt", "L01 — Caméra : 23 h 58 min, passage.\nL02 — Caméra : 0 h 03 min, retour.\nL03 — La caméra retarde de 1 à 3 min.\nL04 — Horloge : 2 h 30 dans la nuit du changement d'heure.")
    e = c.op("M19.1", {"origine": ORI, "actions": [
        {"libelle": "passage", "debut_min": "23 h 58", "debut_max": "23 h 58", "citation": "S001@1:L01"},
        {"libelle": "retour", "debut_min": "0 h 03 (+1 j)", "debut_max": "0 h 03 (+1 j)", "citation": "S001@1:L02"}]})["crees"]
    h = c.op("M18.1", {"nom": "Caméra", "date": "2014-10-25", "fuseau": "Europe/Paris", "ordre_ecrit": True, "lectures": [
        {"cle": "a", "affichage": "23 h 58", "libelle": "passage", "citation": "S001@1:L01"}, {"cle": "b", "affichage": "0 h 03", "libelle": "retour", "citation": "S001@1:L02"}]})["code"]
    ret = {"sens": "retarde", "ecart_min": "1 min", "ecart_max": "3 min", "citation": "S001@1:L03"}
    c.op("M18.2", ret, h)
    c.op("M18.5", {"evenements": [{"evenement": x} for x in e], "paires": [{"premiere": "a", "seconde": "b"}]}, h)
    # Les deux lectures partagent l'erreur : l'écart reste exactement de 300 s, malgré minuit et la marge de 120 s.
    _, r = _trajet(c, *e, "300")
    assert r["verdict"] == "compatible" and (r["duree_disponible"]["min"], r["duree_disponible"]["max"]) == (300, 300)
    _, r = _trajet(c, *e, "301")
    assert (r["verdict"], r["deficit"]) == ("incompatible", 1)
    # Une correction déjà posée ne s'ajoute pas une seconde fois.
    avant = c.get(f"/objects/{e[0]}")["donnees"]
    c.op("M18.5", {"evenements": [{"evenement": e[0]}]}, h, statut=(200, 409, 422))
    assert c.get(f"/objects/{e[0]}")["donnees"]["min_s"] == avant["min_s"]
    # 2 h 30 existe deux fois la nuit du 26 octobre 2014 : deux variantes, aucune choisie.
    from backend.analysis.temps import instants_locaux
    v = instants_locaux("2014-10-26", 9000, "Europe/Paris")
    assert len(v.get("variantes") or v.get("instants")) == 2


@pytest.mark.transversal("Q06")
def test_acces_revoque_partout(compte):
    a, b = compte(), compte()
    a.dossier()
    a.importer("a.txt", "L01 — marqueur QZXWK")
    f = a.op("M09.1", {"citation": "S001@1:L01"})["code"]
    code = a.post("/exports", {"genre": "json"})["code"]
    a.envoyer("PUT", "/members", {"login": b.login, "role": "responsable"})
    b.case = a.case
    chemins = ["", "/sources/S001/units", "/sources/S001/original", "/search?q=QZXWK", f"/fiches/{f}", f"/exports/{code}/fichier", "/events", "/revisions", "/coverage", "/impacts", "/resume"]
    for ch in chemins:
        assert b.http.get(b.url(ch)).status_code == 200, ch
    a.envoyer("DELETE", f"/members/{b.login}")
    for ch in chemins:
        r = b.http.get(b.url(ch))
        assert r.status_code == 404 and "QZXWK" not in r.text, ch


@pytest.mark.transversal("Q17")
def test_fonctionne_reseau_coupe(compte):
    """Tout le lot initial et un calcul, dans un espace réseau sans aucune interface. La base passe par un socket Unix."""
    if subprocess.run(["unshare", "-rn", "true"], capture_output=True).returncode:
        pytest.skip("Espaces réseau indisponibles sur cette machine")
    c = compte()
    script = f"""
import socket, sys
from backend.cli import demo
import argparse
try:
    socket.create_connection(("1.1.1.1", 53), 1); sys.exit("le réseau répond")
except OSError: pass
assert demo(argparse.Namespace(jeu="brumes", compte={c.login!r}, question="?")) == 0
"""
    r = subprocess.run(["unshare", "-rn", "--map-current-user", sys.executable, "-c", script], cwd=RACINE, env=os.environ, capture_output=True, text=True)
    assert r.returncode == 0 and "S005 pret" in r.stdout, r.stdout + r.stderr


@pytest.mark.transversal("Q17")
def test_aucune_ressource_distante_dans_l_interface():
    dist = RACINE / "frontend" / "dist"
    if not (dist / "index.html").is_file():
        pytest.fail("Interface non construite : make build")
    for f in dist.rglob("*"):
        if f.suffix in (".html", ".css"):
            t = f.read_text(encoding="utf-8")
            assert not re.search(r"(?:src|href)=[\"']https?://|url\([\"']?https?://|@import\s+[\"']?https?://", t), f


@pytest.mark.transversal("Q19")
def test_code_metier_sans_nom_ni_resultat_du_cas():
    interdits = re.compile(r"brumes|passerelle|76[05]\d\d|\b(?:165|195|255|285)\b", re.I)
    noms = re.compile(r"brumes|passerelle", re.I)  # dans l'interface, 255 est d'abord une couleur
    fautes = []
    for f in [*RACINE.glob("backend/**/*.py"), *RACINE.glob("frontend/src/**/*.ts*")]:
        if f.name == "cli.py":  # la commande de démonstration nomme le jeu qu'elle charge
            continue
        for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            if (interdits if f.suffix == ".py" else noms).search(ligne):
                fautes.append(f"{f.relative_to(RACINE)}:{n} {ligne.strip()[:90]}")
    assert not fautes, "\n".join(fautes)


@pytest.mark.transversal("Q19")
@pytest.mark.parametrize("distance, vitesse, ecart", [(700, 2, 349), (701, 2, 351), (1000, 3, 333), (999, 3, 333)])
def test_le_moteur_reagit_a_des_valeurs_inedites(client, distance, vitesse, ecart):
    b = lambda s: {"min": f"{s} s" if s >= 60 else "0 h 00", "max": f"{s} s" if s >= 60 else "0 h 00", "hypothese": True}  # noqa: E731
    h = f"0 h {ecart // 60:02d} min {ecart % 60:02d} s"
    f = client.op("M20.1", {"depart": b(0), "arrivee": {"min": h, "max": h, "hypothese": True}, "duree": {"distance": str(distance), "vitesse_max": str(vitesse), "libre": True, "hypothese": True}})["code"]
    client.op("M20.2", {}, f)
    r = client.op("M20.3", {}, f)["sections"]["3"]["sortie"]
    assert (r["verdict"] == "compatible") == (ecart * vitesse >= distance)
