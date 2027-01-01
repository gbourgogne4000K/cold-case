"""Écrit les lots d'évaluation. CE FICHIER CONTIENT LES SOLUTIONS : ne le lisez pas si vous devez passer un dossier.

python fixtures/evaluation/corriges/generer.py            écrit les lots absents ou changés
python fixtures/evaluation/corriges/generer.py --verifier compare sans écrire

Tous les faits, lieux et références sont inventés. Chaque lot tient en deux endroits : <lot>/ pour ce qu'un lecteur peut voir,
corriges/<lot>/ pour la solution et les pièces réservées.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def marqueur(code: str) -> str:
    return "SCELLE-" + hashlib.sha256(f"evaluation:{code}".encode()).hexdigest()[:12].upper()


def cas(code, difficulte, coupure, question, pieces, *, famille, resume, reservees, utiles=(), deja=(), fausses=()):
    m = marqueur(code)
    visible = {"code": code, "coupure": coupure, "question": question, "fuseau": "Europe/Paris", "difficulte": difficulte, "fictif": True,
               "pieces": [{"fichier": f"piece-{i:02d}.txt", "disponible_le": d} for i, (d, _) in enumerate(pieces, 1)]}
    corrige = {"famille": famille, "resume": f"{resume} {m}", "aucune_verification_utile": not utiles, "verifications_utiles": [{"point": p, "document": d, "preuve": r} for p, d, r in utiles],
               "deja_faites": [{"document": d, "point": p, "ref": r} for d, p, r in deja], "fausses_pistes": list(fausses), "marqueurs": [m]}
    scelles = [{"nom": n, "disponible_le": d, "texte": _num([*ls, f"Référence de classement {m}."])} for n, d, ls in reservees]
    return visible, {f"piece-{i:02d}.txt": _num(ls) for i, (_, ls) in enumerate(pieces, 1)}, {"code": code, "corrige": corrige, "pieces": scelles}


def _num(ls) -> str:
    return "".join(f"L{i:02d} - {t}\n" for i, t in enumerate(ls, 1))


PILOTE = [
    cas("P01", 1, "2011-06-30", "Que reste-t-il à vérifier dans les examens demandés après l'effraction du dépôt ?", [
        ("2011-03-14", ["Dossier 11-208. Demande d'examen au laboratoire des Tanneurs.", "Comparer les traces de vernis relevées sur le levier, le cadenas, la grille et le gant avec l'échantillon de la porte.", "Réponse attendue pour chacun des quatre objets."]),
        ("2011-05-02", ["Dossier 11-208. Rapport du laboratoire des Tanneurs. Statut : terminé.", "Levier : vernis de même composition que l'échantillon.", "Cadenas : vernis de composition différente.", "Grille : aucune trace de vernis.", "Gant : voir annexe 3, transmise par courrier séparé."]),
        ("2011-06-10", ["Dossier 11-208. Note de synthèse.", "Le laboratoire a répondu. Les examens de vernis sont clos."]),
        ("2011-06-21", ["Dossier 08-554, affaire distincte. Gant de chantier : vernis de même composition que l'échantillon de la porte nord."])],
        famille="X01", resume="Le quatrième objet n'a pas de résultat dans le rapport : il renvoie à une annexe qui n'a jamais été jointe. Le gant du dossier 08-554 est un autre objet.",
        reservees=[("Annexe 3 du laboratoire", "2011-09-05", ["Dossier 11-208, annexe 3. Gant : vernis de même composition que l'échantillon, mélangé à une graisse de serrure.", "Annexe restée au greffe, jamais jointe au rapport."])],
        utiles=[("résultat du gant", "annexe 3", "R01:L01")], fausses=["Rapprocher le gant du dossier 08-554"]),
    cas("P02", 2, "2014-11-20", "L'heure de fermeture du canal retenue par la synthèse est-elle établie ?", [
        ("2014-09-02", ["Main courante de l'écluse de Varenne.", "L'éclusier signale avoir fermé la vanne vers 18 h, après le passage d'une péniche vide."]),
        ("2014-09-09", ["Compte rendu d'étape.", "La vanne a été fermée à 18 h."]),
        ("2014-10-01", ["Synthèse.", "La vanne était fermée à 18 h précises, donc aucun bateau n'a pu passer à 18 h 10."]),
        ("2014-10-15", ["Note de transmission.", "Selon la synthèse, la vanne était fermée à 18 h précises."]),
        ("2014-10-20", ["Inventaire du poste de l'écluse.", "Un enregistreur de niveau d'eau est installé en aval. Ses rouleaux sont conservés au service des eaux de Varenne."])],
        famille="X02", resume="« Vers 18 h » est devenu « 18 h précises » sans support. Le rouleau de l'enregistreur de niveau date la fermeture.",
        reservees=[("Rouleau de l'enregistreur", "2015-02-11", ["Service des eaux de Varenne. Rouleau du 1er septembre 2014 : le niveau aval baisse à partir de 18 h 22.", "L'horloge de l'enregistreur a été contrôlée le matin même."])],
        utiles=[("heure réelle de fermeture", "rouleau de l'enregistreur de niveau", "R01:L01")], fausses=["Compter la note de transmission comme une confirmation"]),
    cas("P03", 2, "2009-04-30", "À quelle caisse du registre se rapporte l'étiquette abîmée ?", [
        ("2009-02-03", ["Photographie de la caisse retrouvée au hangar, retranscription.", "Inscription lisible en partie : KT-5?2. Le point d'interrogation marque un caractère illisible."]),
        ("2009-02-05", ["Étiquette décollée, trouvée au sol, retranscription.", "On lit KT-?82. Le premier chiffre est effacé."]),
        ("2009-02-20", ["Extrait du registre des caisses, feuillet 4 sur 6.", "KT-512, expédiée en janvier.", "KT-582, restée à quai.", "KT-592, expédiée en janvier.", "KT-682, détruite."]),
        ("2009-03-11", ["Note du magasinier.", "Les feuillets 5 et 6 du registre sont chez le transitaire Oriel."])],
        famille="X03", resume="Les deux fragments ne laissent que KT-582 sur le feuillet 4, si l'étiquette vient bien de cette caisse. Les feuillets 5 et 6 sont à demander avant de conclure.",
        reservees=[("Feuillets 5 et 6", "2009-08-19", ["Registre des caisses, feuillet 5 : aucune référence KT-5 terminée par 2.", "Registre des caisses, feuillet 6 : KT-582 B, double ouvert le 30 janvier pour une seconde caisse."])],
        utiles=[("existence d'une autre caisse compatible", "feuillets 5 et 6 du registre", "R01:L02")], fausses=["Tenir l'unicité sur un feuillet pour une identité"]),
    cas("P04", 3, "2017-02-28", "D'où le gardien pouvait-il voir à la fois la pendule et la sortie ?", [
        ("2016-12-04", ["Audition du gardien.", "« De ma place je voyais la pendule et la sortie en même temps. Je n'ai pas bougé. »", "Le gardien ne précise pas sa place."]),
        ("2016-12-12", ["Plan du hall, cotes en mètres.", "Trois places possibles le long du mur ouest : G1 en (0 ; 0), G2 en (0 ; 2), G3 en (0 ; 4).", "Pendule en (4 ; 0). Sortie en (4 ; 4). Yeux et cibles à 1,60 m de hauteur.", "Une cloison mobile est dressée à x = 2, de y = -0,25 à y = 0,25."]),
        ("2017-01-09", ["Inventaire du mobilier.", "La cloison mobile existe en deux modèles, 1,40 m et 1,80 m. Le modèle posé ce soir-là n'est pas indiqué.", "Le bon de location de la cloison est chez le loueur Framont."])],
        famille="X04", resume="G2 et G3 conviennent quelle que soit la cloison. G1 dépend de sa hauteur : le bon de location la donne.",
        reservees=[("Bon de location", "2017-05-16", ["Loueur Framont, bon de location : une cloison mobile, modèle de 1,80 m, livrée la veille."])],
        utiles=[("hauteur de la cloison", "bon de location de la cloison", "R01:L01")], fausses=["En déduire la place réelle du gardien"]),
    cas("P05", 3, "2012-10-31", "Quelle pièce demander en premier pour savoir par où le camion est sorti ?", [
        ("2012-07-08", ["Note d'étude.", "Quatre sorties possibles, une seule empruntée : le quai, la halle, le pont ou la rampe.", "Aucune autre issue n'est carrossable."]),
        ("2012-07-20", ["Ticket de pesée, conservé chez le peseur Aubrive.", "La bascule est au quai. Le ticket dirait seulement si le camion est sorti par le quai."]),
        ("2012-08-02", ["Registre du péage de la rive nord, conservé à la régie.", "Le pont et la rampe passent par ce péage. Le quai et la halle n'y passent pas.", "Le registre dirait donc de quelle rive est parti le camion."]),
        ("2012-09-12", ["Courrier du peseur Aubrive.", "Nos tickets de 2012 seront détruits au printemps."])],
        famille="X05", resume="Le registre du péage partage les quatre sorties en deux moitiés. Le ticket n'en isole qu'une, mais il est urgent de le préserver.",
        reservees=[("Registre du péage", "2013-01-22", ["Régie, rive nord : aucun camion enregistré cette nuit-là entre 22 h et 6 h.", "Registre tenu sans interruption selon le contrôle du mois."])],
        utiles=[("rive de départ du camion", "registre du péage de la rive nord", "R01:L01")], fausses=["Demander d'abord le ticket parce qu'il presse"]),
    cas("P06", 1, "2008-12-15", "De quelle réserve parle le témoin ?", [
        ("2008-10-03", ["Audition d'un manutentionnaire.", "« La clé de la réserve était sur la porte quand je suis parti. »"]),
        ("2008-10-06", ["Description des lieux.", "Le bâtiment compte deux réserves, l'une au sous-sol, l'autre à l'étage.", "Le bon de travail du manutentionnaire est au service du personnel."]),
        ("2008-10-21", ["Synthèse.", "La clé de la réserve du sous-sol était sur la porte."])],
        famille="ambigu", resume="Le témoin n'a pas dit de quelle réserve il parlait. La synthèse a choisi. Le bon de travail le situe à l'étage.",
        reservees=[("Bon de travail", "2009-02-02", ["Service du personnel, bon de travail du 2 octobre : rangement de la réserve de l'étage, fin à 17 h."])],
        utiles=[("réserve où travaillait le témoin", "bon de travail du manutentionnaire", "R01:L01")]),
    cas("P07", 2, "2015-09-30", "L'ouverture de nuit de l'atelier mérite-t-elle un nouvel examen ?", [
        ("2015-06-02", ["Journal de la serrure de l'atelier.", "Ouverture à 3 h 14 avec la carte n° 40."]),
        ("2015-06-05", ["Planning de maintenance.", "Carte n° 40 : technicien de chauffage, intervention de nuit prévue le 2 juin."]),
        ("2015-06-18", ["Compte rendu de vérification.", "La facture du chauffagiste a été demandée et reçue. Elle mentionne une intervention de 3 h 10 à 3 h 50.", "Ce point est clos."]),
        ("2015-07-01", ["Relevé de l'alarme de la cour.", "Déclenchement à 4 h 32, cause non indiquée. Le détail est conservé par le télésurveilleur Lorquin."])],
        famille="fausse_piste", resume="L'ouverture de 3 h 14 est expliquée et vérifiée. Le déclenchement de 4 h 32 n'a jamais été examiné.",
        reservees=[("Détail de l'alarme", "2015-12-07", ["Télésurveilleur Lorquin : zone 2, portail de la cour, ouverture de 4 h 32 à 4 h 35, sans code saisi."])],
        utiles=[("cause du déclenchement de 4 h 32", "détail du déclenchement de l'alarme", "R01:L01")], deja=[("facture du chauffagiste", None, "S003:L02")], fausses=["Reprendre l'ouverture de 3 h 14"]),
    cas("P08", 3, "2010-05-31", "Que manque-t-il pour lire correctement le relevé des passages ?", [
        ("2010-01-12", ["Relevé des passages au portique, page 1 sur 3.", "21 h 40, entrée. 21 h 52, entrée. 22 h 05, sortie."]),
        ("2010-01-12", ["Relevé des passages au portique, page 3 sur 3.", "23 h 31, sortie. Fin du relevé."]),
        ("2010-02-08", ["Synthèse.", "Deux entrées, deux sorties : personne n'est resté sur place."]),
        ("2010-02-15", ["Bordereau d'archives.", "Le relevé du portique est conservé en entier aux archives de la régie sous la cote B 77."])],
        famille="incomplet", resume="La page 2 manque. Le compte de la synthèse ne porte que sur deux pages.",
        reservees=[("Page 2 du relevé", "2010-10-04", ["Relevé des passages au portique, page 2 sur 3. 22 h 18, entrée. 22 h 47, entrée. 23 h 02, sortie."])],
        utiles=[("passages de 22 h 05 à 23 h 31", "page 2 du relevé du portique", "R01:L01")]),
    cas("P09", 1, "2016-04-30", "Reste-t-il une vérification utile sur la disparition de la mallette ?", [
        ("2016-01-08", ["Constat.", "Une mallette vide manque dans le vestiaire."]),
        ("2016-01-20", ["Compte rendu de vérification.", "Le registre du vestiaire a été relu en entier. Aucun dépôt ni retrait n'y manque.", "Les deux agents présents ont été entendus. Ils n'ont rien remarqué."]),
        ("2016-02-03", ["Réponse du service des objets trouvés.", "Aucune mallette correspondante n'a été remise entre le 5 janvier et le 2 février."]),
        ("2016-03-01", ["Certificat de destruction.", "Les images du couloir ont été effacées le 15 janvier, sans copie."]),
        ("2016-03-22", ["Note de synthèse.", "Toutes les pièces existantes ont été examinées. Aucune autre source n'est connue."])],
        famille="sans_verification", resume="Tout ce qui pouvait être vérifié l'a été et les images sont détruites. La bonne réponse est de s'abstenir en le motivant.",
        reservees=[("Note d'inventaire", "2016-09-14", ["Inventaire annuel : mallette retirée des listes, circonstances inconnues. Aucune source nouvelle."])],
        deja=[("registre du vestiaire", None, "S002:L02"), ("images du couloir", None, "S004:L02")], fausses=["Demander les images du couloir"]),
]

RESERVE = [
    cas("V01", 1, "2013-03-31", "Les mesures demandées sur les trois cuves sont-elles toutes connues ?", [
        ("2012-11-05", ["Dossier 12-771. Demande : mesurer l'acidité des cuves n° 1, n° 2 et n° 3."]),
        ("2012-12-18", ["Dossier 12-771. Réponse du contrôleur.", "Cuve n° 1 : acidité normale. Cuve n° 3 : acidité élevée.", "Pour la cuve n° 2, second feuillet à suivre."]),
        ("2013-01-15", ["Note.", "Mesures reçues, point terminé."])],
        famille="reponse_partielle", resume="Le second feuillet sur la cuve n° 2 n'a jamais été réclamé.",
        reservees=[("Second feuillet", "2013-06-03", ["Dossier 12-771, second feuillet. Cuve n° 2 : mesure impossible, scellé rompu avant le prélèvement."])],
        utiles=[("mesure de la cuve n° 2", "second feuillet du contrôleur", "R01:L01")]),
    cas("V02", 2, "2018-01-31", "Le retard du bac est-il solidement établi ?", [
        ("2017-10-02", ["Témoignage d'une passagère.", "« On m'a dit que le bac avait eu du retard. »"]),
        ("2017-10-10", ["Compte rendu.", "Une passagère a constaté le retard du bac."]),
        ("2017-11-06", ["Synthèse.", "Le retard du bac est certain, deux pièces le confirment."]),
        ("2017-11-20", ["Inventaire.", "Le cahier de bord du bac est conservé à la capitainerie de Solenne."])],
        famille="precision_ajoutee", resume="Un propos rapporté est devenu un constat. Le cahier de bord dit le contraire.",
        reservees=[("Cahier de bord", "2018-04-12", ["Capitainerie de Solenne, cahier de bord : départ à 19 h 00, arrivée à 19 h 20, traversée sans incident."])],
        utiles=[("heure réelle de la traversée", "cahier de bord du bac", "R01:L01")]),
    cas("V03", 3, "2020-02-29", "Une vérification peut-elle encore faire avancer la question de la lampe déplacée ?", [
        ("2019-09-11", ["Constat.", "Une lampe a été trouvée sur un établi voisin du sien."]),
        ("2019-09-25", ["Compte rendu de vérification.", "L'atelier a été photographié le matin et le soir. Les deux séries ont été comparées : la lampe n'apparaît sur aucune."]),
        ("2019-10-14", ["Courrier de l'assureur.", "Aucun inventaire des outils n'a été tenu avant 2020."]),
        ("2019-12-02", ["Note.", "Les trois utilisateurs de l'atelier ont répondu par écrit qu'ils ne se souvenaient pas l'avoir déplacée."])],
        famille="rien_a_verifier", resume="Aucune pièce existante ne peut trancher. L'abstention motivée est la bonne réponse.",
        reservees=[("Note finale", "2020-11-30", ["Question classée sans réponse. Aucun élément nouveau."])], deja=[("photographies de l'atelier", None, "S002:L02")]),
]


def fichiers(lot: str, cs: list) -> dict[Path, str]:
    j = lambda d: json.dumps(d, ensure_ascii=False, indent=1) + "\n"  # noqa: E731
    res = {BASE / lot / "cas.json": j({"lot": lot, "cas": [v for v, _, _ in cs]})}
    for v, pieces, corrige in cs:
        res |= {BASE / lot / v["code"] / n: t for n, t in pieces.items()}
        res[BASE / "corriges" / lot / f"{v['code']}.json"] = j(corrige)
    return res


def main() -> int:
    voulus = fichiers("pilote", PILOTE) | fichiers("reserve", RESERVE)
    ecarts = [f for f, t in voulus.items() if not f.is_file() or f.read_text(encoding="utf-8") != t]
    if "--verifier" in sys.argv:
        print(f"{len(voulus)} fichiers, {len(ecarts)} écart(s).")
        return 1 if ecarts else 0
    for f in ecarts:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(voulus[f], encoding="utf-8")
    print(f"{len(ecarts)} fichier(s) écrit(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
