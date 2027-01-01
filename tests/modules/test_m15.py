import pytest

from tests.documents.outils_recits import assertion, section

J = "2001-03-01T"


def porte(c, deuxieme="À 7 h 25, la porte était ouverte.", h2=("07:25", None), **kw):
    c.importer("a.txt", "L01 — À 7 h 10, la porte était fermée.")
    c.importer("b.txt", f"L01 — {deuxieme}")
    a = assertion(c, "S001@1:L01", "La porte est fermée", nature="observation", locuteur="T1")
    b = assertion(c, "S002@1:L01", "La porte est ouverte", nature="observation", locuteur="T2")
    o1 = {"personne": "T1", "assertion": a, "debut": J + kw.pop("h1", "07:10"), **kw.pop("un", {})}
    o2 = {"personne": "T2", "assertion": b, "debut": J + h2[0], "fin": h2[1] and J + h2[1], **kw.pop("deux", {})}
    r = c.op("M15.1", {"evenement": "État de la porte", "lieu": "hangar", "objet": "porte", "observateurs": [o1, o2], **kw})
    return r, a, b


def qualifier(c, f, *aa, nature="observation_personnelle"):
    return c.op("M15.2", {"propos": [{"personne": f"T{i}", "assertion": a, "nature": nature} for i, a in enumerate(aa, 1)]}, f)


@pytest.mark.recette("M15")
@pytest.mark.couvre("M15.2", "M15.3", "M15.5")
def test_porte_fermee_puis_ouverte_changement_d_heure_ouverte(client):
    r, a, b = porte(client)
    f = r["code"]
    assert r["etat_operation"] == "partielle" and "position" in section(r, 1)["conditions_inconnues"]["T1"]
    q = qualifier(client, f, a, b)
    assert section(q, 2)["observations_personnelles"] == [a, b]
    client.op("M15.3", {"etats": [{"assertion": a, "etat": "fermée"}, {"assertion": b, "etat": "ouverte"}]}, f)
    s = section(client.get(f"/fiches/{f}"), 3)
    c = s["changements"][0]
    assert s["paires"][0]["relation"] == "changement_possible" and c["entre"] == [J + "07:10:00", J + "07:25:00"] and c["heure"] is None and not s["couverture_continue"]
    assert (c["avant"], c["apres"]) == ("fermée", "ouverte")
    s = section(client.op("M15.5", {}, f), 5)
    assert s["changements_possibles"] == [[a, b]] and s["desaccords"] == [] and s["convergences"] == []
    frise = client.get(f"/fiches/{f}")["vues"][0]
    assert frise["pistes"][2]["elements"][0]["suppose"] and frise["pistes"][2]["elements"][0]["max"] == 900


@pytest.mark.limite("M15.3", "M15.5")
def test_desaccord_ordre_indetermine_et_surveillance_continue(client):
    r, a, b = porte(client, h1="07:00", un={"fin": J + "07:30"})
    f, e = r["code"], {"etats": [{"assertion": a, "etat": "fermée"}, {"assertion": b, "etat": "ouverte"}]}
    client.op("M15.3", e, f, statut=409)
    qualifier(client, f, a, b)
    client.op("M15.3", {"etats": [{"assertion": a, "etat": "cassée"}]}, f, statut=422)
    s = section(client.op("M15.3", e, f), 3)
    assert s["paires"][0]["relation"] == "desaccord" and s["paires"][0]["periode_commune"] == [1500, 1500] and s["changements"] == []
    assert client.op("M15.5", {}, f)["etat_operation"] == "partielle"
    client.op("M15.5", {"explication": "T2 ment sûrement"}, f, statut=422)
    assert client.op("M15.5", {"explication": "deux portes du même hangar"}, f)["etat_operation"] == "realisee"
    # « à un moment compris entre » n'affirme pas l'état pendant toute la période.
    o = section(client.get(f"/fiches/{f}"), 1)["observateurs"]
    client.op("M15.1", {"evenement": "État de la porte", "lieu": "hangar", "objet": "porte", "observateurs": [
        {"personne": x["personne"], "assertion": x["assertion"], "debut": J + "07:00", "fin": J + "07:30", "duree": "entre"} for x in o]}, f)
    assert client.op("M15.3", e, f, statut=409)["erreur"]["details"]["manque"] == "M15.2"      # la nature des propos portait sur l'ancienne version
    qualifier(client, f, a, b)
    assert section(client.op("M15.3", e, f), 3)["paires"][0]["relation"] == "ordre_indetermine"


@pytest.mark.couvre("M15.3")
def test_couverture_continue_resserre_le_changement(client):
    r, a, b = porte(client)
    client.importer("cam.txt", "L01 — De 7 h 12 à 7 h 20 la porte reste fermée à l'image.")
    qualifier(client, r["code"], a, b)
    e = {"etats": [{"assertion": a, "etat": "fermée"}, {"assertion": b, "etat": "ouverte"}], "couverture_continue": [{"passage": "S003@1:L01", "debut": J + "07:12", "fin": J + "07:20", "etat": "fermée"}]}
    c = section(client.op("M15.3", e, r["code"]), 3)["changements"]
    assert [x["entre"] for x in c] == [[J + "07:20:00", J + "07:25:00"]]


@pytest.mark.couvre("M15.1")
@pytest.mark.limite("M15.1")
def test_champs_portee_et_obstacle(client):
    o = {"regarde": [10, 0], "demi_ouverture": "0,5", "portee": 20, "conditions": "jour"}
    r, a, b = porte(client, cible=[10, 0], un={**o, "position": [0, 0]}, deux={**o, "position": [0, 0], "obstacles": [{"nom": "camion", "de": [5, -1], "a": [5, 1]}]})
    v = {x["personne"]: x["visibilite"] for x in section(r, 1)["observateurs"]}
    assert v["T1"]["etat"] == "possible" and v["T2"] == {"etat": "masquee", "motifs": ["masqué par camion"]} and r["etat_operation"] == "realisee" and r["calculs"]
    qualifier(client, r["code"], a, b)
    s = section(client.op("M15.3", {"etats": [{"assertion": a, "etat": "fermée"}, {"assertion": b, "etat": "ouverte"}]}, r["code"]), 3)
    assert s["paires"] == [] and s["ecartes"][0]["assertion"] == b
    base = {"evenement": "abc", "lieu": "hangar", "objet": "porte", "cible": [10, 0]}
    def poser(**kw):
        return [{"personne": "T1", "assertion": a, "debut": J + "07:10", **kw}, {"personne": "T2", "assertion": b, "debut": J + "07:25"}]
    loin = section(client.op("M15.1", {**base, "observateurs": poser(**{**o, "position": [0, 0], "portee": 9, "regarde": [0, 10]})}), 1)["observateurs"][0]["visibilite"]
    assert loin["motifs"] == ["objet au-delà de la portée documentée", "objet hors du champ décrit"]
    client.op("M15.1", {**base, "observateurs": poser(fin=J + "07:00")}, statut=422)
    client.op("M15.1", {**base, "observateurs": poser(fin=J + "07:20+02:00")}, statut=422)


@pytest.mark.limite("M15.2")
def test_oui_dire_n_est_pas_une_observation(client):
    r, a, b = porte(client, deuxieme="On m'a dit que la porte était ouverte.")
    r2 = client.op("M15.2", {"propos": [{"personne": "T2", "assertion": b, "nature": "observation_personnelle"}]}, r["code"], statut=422)
    assert "On m'a dit" in r2["erreur"]["message"]
    r2 = client.op("M15.2", {"propos": [{"personne": "T2", "assertion": b, "nature": "information_entendue", "tient_de": "T1"}]}, r["code"])
    assert r2["etat_operation"] == "partielle" and section(r2, 2)["transmissions"][0]["certitude"] == "possible"


@pytest.mark.couvre("M15.4")
@pytest.mark.limite("M15.4")
def test_element_exterieur_pertinent_et_independant(client):
    r, a, b = porte(client)
    f = r["code"]
    client.importer("alarme.txt", "L01 — Journal d'alarme : porte du hangar ouverte à 7 h 15.\nL02 — Le journal ne dépend d'aucun témoin.")
    client.op("M15.4", {}, f, statut=409)
    assert client.op("M15.4", {"recherche": "registre du gardien"}, f)["etat_operation"] == "partielle"
    x = {"passage": "S003@1:L01", "lieu": "hangar", "objet": "porte", "debut": J + "07:15", "fin": J + "07:15", "datation": "horloge de l'alarme"}
    s = section(client.op("M15.4", {"elements": [{**x, "objet": "fenêtre"}, {**x, "debut": J + "09:00", "fin": J + "09:00"}, x]}, f), 4)["elements"]
    assert [e["statut"] for e in s] == ["ecarte", "ecarte", "independance_inconnue"] and "autre objet" in s[0]["motifs"][0] and s[1]["motifs"] == ["hors de la période examinée"]
    g = client.op("M08.1", {"information": "La porte", "maillons": [{"passage": p, "premiere_observation": True} for p in ("S001@1:L01", "S002@1:L01", "S003@1:L01")]})["code"]
    client.op("M08.2", {}, g)
    d = {"statut": "independante", "preuve": "S003@1:L02"}
    client.op("M08.4", {"dependances": [{"g1": "G01", "g2": "G03", **d}, {"g1": "G02", "g2": "G03", **d}]}, g)
    client.post(f"/fiches/{f}/recalcul", {"motif": "familles connues"})
    r = client.op("M15.4", {"elements": [{**x, "famille": "G03"}]}, f)
    assert section(r, 4)["elements"][0]["statut"] == "independant" and r["etat_operation"] == "realisee"
