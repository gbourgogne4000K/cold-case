"""Synthèse expurgée : construite depuis une liste positive de champs, puis contrôlée sur le fichier produit.

On n'efface rien dans un document existant. On écrit un texte neuf avec les seuls champs autorisés, on remplace les noms par des codes,
et on relit l'artefact par extraction. Un terme interdit retrouvé bloque l'export.
"""
from __future__ import annotations

import io
import re
import unicodedata

from backend.documents.recherche import sans_accent
from backend.domain.contexte import Ctx
from backend.domain.erreurs import Invalide
from backend.modules import cadre
from backend.storage import depot

MOTIFS = {
    "adresse électronique": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "téléphone": re.compile(r"(?<![\w:])(?:\+\d{2}[ .]?|0)[1-9](?:[ .-]?\d{2}){4}(?!\d)"),
    "lien": re.compile(r"\b(?:https?://|www\.)\S+", re.I),
    "coordonnées": re.compile(r"(?<!\d)-?\d{1,3}\.\d{4,}\s*,\s*-?\d{1,3}\.\d{4,}"),
    "numéro d'identité": re.compile(r"(?<!\d)[12]\s?\d{2}\s?(?:0[1-9]|1[0-2]|[2-9]\d)\s?(?:\d{2}|2[AB])\s?\d{3}\s?\d{3}(?:\s?\d{2})?(?!\d)"),
    "plaque d'immatriculation": re.compile(r"(?<![\w-])(?:[A-HJ-NP-TV-Z]{2}[- ]?\d{3}[- ]?[A-HJ-NP-TV-Z]{2}|\d{1,4} ?[A-HJ-NP-TV-Z]{2,3} ?(?:\d{2}|2[AB]))(?![\w-])"),
    "date de naissance": re.compile(r"\b(?:n[ée](?:e|\(e\))?\s+le|naissance\s*(?::|le|du)?|ddn\s*:?)\s*(?:\d{1,2}(?:er)?[\s/.-]+(?:\d{1,2}|[a-zéû]+)[\s/.-]+\d{2,4}|\d{4}-\d{2}-\d{2})", re.I),
    "compte bancaire": re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,3})?\b"),
    "adresse postale": re.compile(r"\b\d{1,4}\s?(?:bis|ter)?,?\s(?:rue|avenue|boulevard|impasse|chemin|place|route|allée)\s", re.I),
}


def plat(t: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFD", t.casefold()) if not unicodedata.combining(c)).replace("’", "'").split())


def noms_a_coder(ctx: Ctx) -> dict[str, str]:
    """Toutes les graphies connues d'une personne, vers son code. Les plus longues d'abord."""
    res = {}
    for v in depot.lister(ctx, "ENT"):
        d = v.donnees
        if d.get("type", "personne") != "personne":
            continue
        for n in [d.get("libelle") or d.get("nom") or "", *d.get("autres_noms", []), *(m["graphie"] for m in d.get("mentions", []))]:
            if len(n.strip()) > 1:
                res[n.strip()] = v.code
    return dict(sorted(res.items(), key=lambda x: -len(x[0])))


def identites(ctx: Ctx) -> dict[str, str]:
    """Concordance réelle et passages masqués, vers leur code ou leur mention. Lus pour retirer et contrôler, jamais rendus ni consignés."""
    from backend.agents import masquage
    m = masquage.charger(ctx)
    res = {v.strip(): c for v, c in m.identites if len(v.strip()) > 1}
    for zs in m.zones.values():
        for _, texte, *_, mention in zs:
            if len(texte.strip()) > 2:
                res.setdefault(texte.strip(), mention)
    return res


def coder(t: str, noms: dict[str, str]) -> str:
    """Remplace sans tenir compte de la casse, des accents ni de l'espacement."""
    for n, c in noms.items():
        mots = r"\s+".join(map(re.escape, sans_accent(n).split()))
        for m in reversed(list(re.finditer(rf"(?<!\w){mots}(?!\w)", sans_accent(t)))):   # longueur conservée : mêmes positions
            t = t[:m.start()] + c + t[m.end():]
    return t


def composer(ctx: Ctx, fiche: str, *, motifs_retires: list[str] = ()) -> dict:
    """Champs autorisés de M51 : propositions, prochaine vérification, attribution par acte, incertitudes, synthèse. Aucun extrait de pièce."""
    art = cadre.lire(ctx, fiche)
    if art.module != "M51":
        raise Invalide("La synthèse expurgée part d'une fiche M51.")
    s = {k: art.sortie(k) for k in range(1, 6)}
    if not (s[1] and s[2] and s[3] and s[5]):
        raise Invalide("La fiche M51 doit avoir ses trois conclusions et sa synthèse.")
    ps = [("titre", "Synthèse expurgée, proposition à relire"), *([("texte", f"{depot.IA[art.vue.ia]}.")] if art.vue.ia else []), ("texte", s[5]["resume"]), ("titre", "1. Mécanisme")]
    ps += [("puce", f"[{p['marque']}] {p['texte']}" + (f" Conditions : {', '.join(p['conditions'])}." if p["conditions"] else "") + f" Objection : {p['objection']}.") for p in s[1]["propositions"]]
    ps += [("titre", "2. Prochaine vérification"), ("texte", f"{s[2]['action']}. Document : {s[2]['document']}. Limite : {s[2]['limite']}."), ("titre", "3. Attribution, acte par acte")]
    ps += [("puce", f"{a['acte']} : " + ("identité indéterminée" if a["statut"] == "indeterminee" else "proposition soumise à contrôle, identité non publiée")) for a in s[3]["attributions"]]
    if s[4]:
        ps += [("titre", "Incertitudes"), *(("puce", i) for i in s[4]["incertitudes"])]
    from backend.agents import reconnaissance
    if reconnaissance.marques(ctx)["signal"]:
        ps.insert(1, ("texte", f"Attention. {reconnaissance.PHRASE}"))
    noms = dict(sorted({**noms_a_coder(ctx), **identites(ctx)}.items(), key=lambda x: -len(x[0])))
    res = []
    for g, t in ps:
        t = coder(t, noms)
        for m in motifs_retires:
            t = re.sub(rf"(?<!\w){re.escape(m)}(?!\w)", "[retiré]", t, flags=re.I)
        for nom, rx in MOTIFS.items():
            t = rx.sub(f"[{nom} retiré(e)]", t)
        res.append((g, t))
    perime = art.vue.objet.a_reexaminer
    return {"paragraphes": res, "interdits": [*noms, *motifs_retires], "perime": perime, "rev": art.vue.revision.rev}


def markdown(c: dict) -> bytes:
    f = {"titre": "## {}", "puce": "- {}", "texte": "{}"}
    return ("\n\n".join(f[g].format(t) for g, t in c["paragraphes"]) + "\n").encode()


def pdf(c: dict, titre: str = "Synthèse expurgée") -> bytes:
    from xml.sax.saxutils import escape
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    st, b = getSampleStyleSheet(), io.BytesIO()
    doc = SimpleDocTemplate(b, pagesize=A4, title=titre, author="", subject="", creator="", leftMargin=60, rightMargin=60, topMargin=60, bottomMargin=60)
    el = []
    for g, t in c["paragraphes"]:
        el += [Paragraph(("• " if g == "puce" else "") + escape(t), st["Heading2"] if g == "titre" else st["BodyText"]), Spacer(1, 4)]
    doc.build(el)
    return b.getvalue()


def relire(nom: str, octets: bytes) -> str:
    """Tout ce qu'un lecteur pourrait retrouver : texte, propriétés, annotations, pièces jointes, nom du fichier."""
    morceaux = [nom]
    if octets[:5] == b"%PDF-":
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(octets))
        morceaux += [str(v) for v in (r.metadata or {}).values()]
        morceaux += list(r.attachments)
        x = r.xmp_metadata
        morceaux.append(str(x.rdf_root.toxml()) if x else "")
        for p in r.pages:
            morceaux.append(p.extract_text() or "")
            morceaux += [str(a.get_object().get("/Contents", "")) for a in p.get("/Annots") or []]
            morceaux += [str(i.name) for i in p.images]
    elif octets[:4] == b"PK\x03\x04":
        import zipfile
        z = zipfile.ZipFile(io.BytesIO(octets))
        for i in z.infolist():
            morceaux += [i.filename, i.comment.decode("utf-8", "replace"), z.read(i).decode("utf-8", "replace")]
    else:
        morceaux.append(octets.decode("utf-8", "replace"))
    return "\n".join(morceaux)


def controler(nom: str, octets: bytes, interdits: list[str]) -> list[str]:
    """Liste les termes interdits et données personnelles retrouvés dans l'artefact. Vide = rien trouvé, pas une garantie."""
    brut = relire(nom, octets)
    t = plat(brut)
    res = [f"terme interdit ({i + 1})" for i, x in enumerate(interdits) if re.search(rf"(?<!\w){re.escape(plat(x))}(?!\w)", t)]
    # Une mise en page coupe les lignes : les motifs se cherchent aussi sur le texte remis d'un seul tenant.
    suivi = " ".join(brut.split())
    return res + [n for n, rx in MOTIFS.items() if rx.search(brut) or rx.search(suivi)]
