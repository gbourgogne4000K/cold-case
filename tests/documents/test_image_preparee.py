"""Image préparée pour les agents : rectangles fondus dans des pixels neufs, aucune métadonnée, confirmation d'une personne, sort lié à l'original."""
import base64
import io
import json
import struct

import pytest
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

from tests.documents.fabrique import pdf
from tests.domain.test_automate import creer_ia
from tests.reports.test_reprise import archive, restaurer

VISAGE = (200, 30, 40)
MASQUE = {"x": 10, "y": 20, "largeur": 25, "hauteur": 30}
CHOIX = {"confirmation": True, "droit": "autorise", "transmissible": True}


def croquis(format_="PNG", taille=(800, 600), **kw) -> bytes:
    """Un croquis inventé : un « visage » rouge à 10-35 % de la largeur et 20-50 % de la hauteur, une barque bleue à 60-80 % et 50-60 %."""
    im = Image.new("RGB", taille, (250, 250, 240))
    d, (l, h) = ImageDraw.Draw(im), taille
    d.rectangle((l * .1, h * .2, l * .35 - 1, h * .5 - 1), fill=VISAGE)
    d.rectangle((l * .6, h * .5, l * .8 - 1, h * .6 - 1), fill=(20, 60, 200))
    f = io.BytesIO()
    im.save(f, format_, **kw)
    return f.getvalue()


def morceaux(png: bytes) -> set[str]:
    """Blocs réellement présents dans le fichier PNG."""
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    res, i = [], 8
    while i < len(png):
        n, nom = struct.unpack(">I4s", png[i:i + 8])
        res.append(nom.decode())
        i += n + 12
    return set(res)


def apercu(c, source, masques=(MASQUE,), statut=200, **kw):
    return c.post(f"/sources/{source}/image-preparee/apercu", {"masques": list(masques), **kw}, statut=statut)


def preparer(c, source, masques=(MASQUE,), statut=201, page=None, **kw):
    a = apercu(c, source, masques, page=page)
    return c.post(f"/sources/{source}/image-preparee", {"masques": list(masques), "page": page, "empreinte": a["empreinte"], **CHOIX, **kw}, statut=statut)


def octets(c, source) -> bytes:
    r = c.http.get(c.url(f"/sources/{source}/original"))
    assert r.status_code == 200, r.text
    return r.content


def verifier_masque(png: bytes, m=MASQUE):
    im = Image.open(io.BytesIO(png)).convert("RGB")
    l, h = im.size
    zone = im.crop((int(m["x"] * l / 100), int(m["y"] * h / 100), int((m["x"] + m["largeur"]) * l / 100), int((m["y"] + m["hauteur"]) * h / 100)))
    assert zone.getcolors() == [(zone.width * zone.height, (0, 0, 0))]
    assert not [p for _, p in im.getcolors(1 << 24) if p[0] > 120 and p[1] < 100 and p[2] < 100]   # plus un pixel de « visage », bord compris


def test_pixels_noirs_et_aucune_metadonnee(client):
    exif = Image.Exif()
    exif[0x010E], exif[0x013B] = "SECRET description", "SECRET auteur"
    infos = PngInfo()
    infos.add_text("Comment", "SECRET commentaire")
    for nom, contenu in (("a.jpg", croquis("JPEG", (3000, 2000), exif=exif, comment=b"SECRET", quality=95)), ("b.png", croquis(pnginfo=infos, exif=exif, dpi=(300, 300)))):
        s = client.importer(nom, contenu)["source"]
        avant = client.get(f"/sources/{s}")
        r = preparer(client, s)
        png = octets(client, r["source"])
        verifier_masque(png)
        assert morceaux(png) == {"IHDR", "IDAT", "IEND"} and b"SECRET" not in png
        assert max(Image.open(io.BytesIO(png)).size) <= 1568
        assert octets(client, s) == contenu and client.get(f"/sources/{s}") == avant   # l'original n'a pas bougé


def test_transparence_et_orientation(client):
    im = Image.new("RGBA", (400, 300), (*VISAGE, 0))   # couleur cachée sous une transparence totale
    f = io.BytesIO()
    im.save(f, "PNG")
    s = client.importer("t.png", f.getvalue())["source"]
    vu = Image.open(io.BytesIO(base64.b64decode(apercu(client, s, ())["image"])))
    assert vu.mode == "RGB" and vu.getcolors() == [(400 * 300, (255, 255, 255))]
    exif = Image.Exif()
    exif[0x0112] = 6   # appareil tenu de côté : les masques suivent l'image telle qu'elle s'affiche
    s = client.importer("o.jpg", croquis("JPEG", exif=exif))["source"]
    a = apercu(client, s, ())
    assert (a["largeur"], a["hauteur"]) == (600, 800)


def test_apercu_identique_a_ce_qui_est_enregistre(client):
    s = client.importer("a.png", croquis())["source"]
    a = apercu(client, s)
    r = preparer(client, s)
    assert base64.b64decode(a["image"]) == octets(client, r["source"])
    client.post(f"/sources/{s}/image-preparee", {"masques": [], "empreinte": a["empreinte"], **CHOIX}, statut=409)   # autres rectangles que ceux qui ont été vus


def test_page_de_pdf(client):
    s = client.importer("p.pdf", pdf(["Une page de texte.", croquis()]))["source"]
    png = octets(client, preparer(client, s, page=2)["source"])
    verifier_masque(png)
    apercu(client, s, page=3, statut=422)
    apercu(client, s, statut=422)   # la page se choisit


def test_piece_derivee_et_trace(client):
    s = client.importer("a.png", croquis(), titre="Nom révélateur")["source"]
    r = preparer(client, s)
    d = client.get(f"/sources/{r['source']}")
    assert (d["parent"], d["nature_version"], d["droit"], d["transmissible"], d["support"], d["etat"]) == (s, "reproduction", "autorise", True, "image", "pret")
    p = d["meta"]["preparation"]
    assert p["original"] == s and p["masques"] == [MASQUE] and p["par"] and p["le"] and p["sha256"] == d["sha256"]
    assert "révélateur" not in json.dumps(d)
    (u,) = client.get(f"/sources/{r['source']}/units")["unites"]
    assert u["repere"] == "img1" and u["texte"] == "" and u["geometrie"]["ocr"] == "sans_objet"


def test_confirmation_et_droits_explicites(client):
    s = client.importer("a.png", croquis())["source"]
    e = apercu(client, s)["empreinte"]
    bon = {"masques": [MASQUE], "empreinte": e, **CHOIX}
    for champ in ("confirmation", "droit", "transmissible"):
        client.post(f"/sources/{s}/image-preparee", {k: v for k, v in bon.items() if k != champ}, statut=422)
    client.post(f"/sources/{s}/image-preparee", {**bon, "confirmation": False}, statut=422)
    client.post(f"/sources/{s}/image-preparee", {**bon, "droit": "indetermine"}, statut=422)   # transmissible demande un droit qui le permet
    apercu(client, s, [{**MASQUE, "x": 90}], statut=422)   # hors de l'image
    assert [x["code"] for x in client.get("/sources")["sources"]] == [s]
    t = client.importer("t.txt", "L01 : un")["source"]
    apercu(client, t, statut=422)


def test_un_automate_ne_confirme_pas(client, compte):
    ia = creer_ia(compte(admin=True))
    client.envoyer("PUT", "/members", {"login": ia.login, "role": "analyste"})
    ia.case = client.case
    s = client.importer("a.png", croquis())["source"]
    r = preparer(ia, s, statut=403)
    assert "personne" in r["erreur"]["message"]
    analyste = compte()
    client.envoyer("PUT", "/members", {"login": analyste.login, "role": "analyste"})
    analyste.case = client.case
    preparer(analyste, s, statut=403)   # autoriser l'envoi revient au responsable
    assert preparer(analyste, s, transmissible=False)["source"] == "S002"


def test_retrait_retablissement_et_effacement_suivent(client):
    s = client.importer("a.png", croquis())["source"]
    d, seule = preparer(client, s)["source"], preparer(client, s, ())["source"]
    client.post(f"/sources/{seule}/retrait", {"motif": "essai"})
    client.post(f"/sources/{s}/retrait", {"motif": "essai"})
    client.get(f"/sources/{d}", statut=404)
    client.post(f"/sources/{d}/retablissement", {"motif": "essai"}, statut=409)   # pas sans son original
    client.post(f"/sources/{s}/retablissement", {"motif": "essai"})
    assert client.get(f"/sources/{d}")["etat"] == "pret"
    client.get(f"/sources/{seule}", statut=404)   # retirée pour elle-même, elle le reste
    client.post(f"/sources/{s}/retrait", {"motif": "essai"})
    assert client.get(f"/sources/{s}/effacement")["images_preparees_effacees"] == [d, seule]
    r = client.post(f"/sources/{s}/effacement", {"confirmation": s, "motif": "effacement"})
    assert r["images_preparees_effacees"] == [d, seule] and not r["pieces_derivees_conservees"]
    from sqlalchemy import select

    from backend.storage.base import transaction
    from backend.storage.models import Contenu, Source
    with transaction() as db:
        assert {x.etat for x in db.scalars(select(Source).where(Source.case_id == client.case))} == {"efface"}
        assert not list(db.scalars(select(Contenu).where(Contenu.case_id == client.case)))


def test_droits_resserres_suivent(client, compte):
    autre = compte()
    client.envoyer("PUT", "/members", {"login": autre.login, "role": "analyste"})
    autre.case = client.case
    s = client.importer("a.png", croquis(), droit="autorise", transmissible=True)["source"]
    d = preparer(client, s)["source"]
    autre.get(f"/sources/{d}")
    client.post(f"/sources/{s}/droits", {"restreinte_a": [client.login], "motif": "essai"})
    autre.get(f"/sources/{d}", statut=404)
    client.post(f"/sources/{s}/droits", {"restreinte_a": None, "motif": "essai"})
    autre.get(f"/sources/{d}")
    client.post(f"/sources/{s}/droits", {"droit": "restreint", "transmissible": False, "motif": "essai"})
    assert client.get(f"/sources/{d}")["transmissible"] is False


def test_zone_en_pourcentage(client):
    s = client.importer("a.png", croquis())["source"]
    d = preparer(client, s)["source"]
    c = client.get("/citation", params={"ref": f"{d}@1:img1#zone=60/50/20/10"})
    assert c["zone"] == {"type": "rectangle", "x": 480.0, "y": 300.0, "largeur": 160.0, "hauteur": 60.0, "unite": "px"}
    assert client.get("/citation", params={"ref": c["ref"]})["zone"] == c["zone"]   # la référence rendue se relit
    assert client.post(f"/sources/{d}/spans", {"ref": f"{d}@1:img1", "zone": c["zone"]})["ref"] == c["ref"]   # la même zone, tracée à la main
    for faux in ("zone=60/50/50/10", "zone=-1/0/10/10", "zone=0/0/0/10", "zone=a/b/c/d", "0123456789"):
        client.get("/citation", params={"ref": f"{d}@1:img1#{faux}"}, statut=422)


def test_une_archive_restauree_demande_une_nouvelle_verification(client):
    from sqlalchemy import select

    from backend.documents import preparation
    from backend.domain import contexte
    from backend.storage import depot
    from backend.storage.base import transaction
    from backend.storage.models import User
    s = client.importer("a.png", croquis())["source"]
    d = preparer(client, s)["source"]
    _, _, z = archive(client)
    ailleurs = restaurer(client, z)

    def refus(case):
        with transaction() as db:
            ctx = contexte.ouvrir(db, case, db.scalar(select(User).where(User.login == client.login)))
            return preparation.refus(ctx, depot.source(ctx, d))
    assert refus(client.case) is None and "de nouveau" in refus(ailleurs["dossier"])


@pytest.mark.parametrize("n", [51])
def test_nombre_de_rectangles_borne(client, n):
    s = client.importer("a.png", croquis())["source"]
    apercu(client, s, [MASQUE] * n, statut=422)
