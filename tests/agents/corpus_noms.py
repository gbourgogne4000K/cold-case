"""Textes inventés, écrits pour mesurer le repérage. Aucune personne, adresse ni numéro réels. Entre ⟦ et ⟧ : ce qui doit être repéré."""
import re

TEXTES = {
    "procès-verbal": """PROCÈS-VERBAL D'AUDITION DE TÉMOIN
Le vingt-trois mars à quatorze heures dix, devant nous, ⟦Solange Ferrandoux⟧, officier de police judiciaire, se présente la personne ci-après nommée.
Nom : ⟦TREVALEC⟧. Prénom : ⟦Yannig⟧. Né le 4 août 1959 à ⟦Plouvorn-sur-Mer⟧. Demeurant ⟦14 rue des Tanneurs⟧.
Téléphone : ⟦06 00 11 22 33⟧.
Je connais ⟦Mathurin Delcroze⟧ depuis l'enfance. Le soir des faits, j'ai vu M. ⟦Delcroze⟧ sortir du garage avec une lampe.
⟦Trevalec⟧ précise qu'il pleuvait. ⟦Ferrandoux⟧ lui présente une photographie. Lecture faite, persiste et signe.""",
    "messages": """t'as vu ⟦karim⟧ hier soir ? il devait passer chez ⟦mathurin delcroze⟧ vers 22h
non mais ⟦jean⟧ m'a dit que ⟦kevin⟧ avait pris la voiture de sa mère
ok je demande à mme ⟦trevalec⟧ demain. appelle moi au ⟦0600112234⟧
au fait ⟦bixente⟧ il t'a rendu les clés ?
écris lui : ⟦b.etche@exemple.fr⟧""",
    "presse": """Le corps de la disparue a été retrouvé mardi matin près de la rivière. Selon le procureur ⟦Aurélien Castagnède⟧, rien ne permet de conclure.
La famille ⟦Delcroze⟧ attend des réponses. « Nous ne dormons plus », confie ⟦Huguette⟧, la grand-mère.
Castor et ragondins pullulent sur la rive. Me ⟦Lopes da Silva⟧, avocat de la partie civile, demande une reconstitution.
⟦Aurélien Castagnède⟧ n'a pas souhaité répondre. Une marche blanche partira dimanche de la place ⟦Gambardou⟧.""",
    "mots courants": """⟦Petit⟧ est arrivé le premier. M. ⟦Petit⟧ tenait une boucherie. ⟦Marchand⟧ dit le contraire de ce que dit ⟦Boucher⟧.
Chez ⟦Rose Fontaine⟧, la porte était ouverte. Le voisin, ⟦Pierre Blanc⟧, dormait.
⟦Doré⟧, entendu le lendemain, ne se souvient de rien. ⟦Maison⟧ est parti en retraite.
Le gardien ⟦Lavoie⟧ a fermé la grille. Monsieur ⟦Lacour⟧ aussi.""",
    "liste": """Personnes convoquées
⟦MARCHETTI, Lorenzo⟧
⟦OUEDRAOGO Salif⟧
⟦Nguyen Thi Hoa⟧
⟦El Mansouri, Nadia⟧
⟦d'Arcambal⟧ Hugues
⟦Zbigniew Wojcik⟧
Absents : ⟦J.-P. Quérouil⟧ et ⟦A. Brandao⟧""",
    "scan mal lu": """Le nomme ⟦MART1NELLI⟧ a ete entendu. ⟦Guer1n⟧ n'a rien vu. Mme ⟦Sch neider⟧ confirme.
Adresse : ⟦3 bis, avenue du Generai Kellerec⟧. Vehicule immatricule ⟦AB-123-CD⟧. Ancien : ⟦1234 XY 58⟧""",
    "anglais": """Statement of ⟦Margaret Holloway⟧, taken on 12 May. She saw Mr ⟦Pritchard⟧ near the harbour. ⟦Pritchard⟧ was alone.
Her neighbour, ⟦Siobhan O'Dwyer⟧, heard a noise. The officer, ⟦DS Ackroyd⟧, closed the door.""",
    "rapport": """Synthèse. Le véhicule a quitté le parking entre 21 h 07 et 21 h 12. Aucune trace exploitable n'a été relevée sur la poignée.
Deux prélèvements ont été placés sous scellés. L'analyse ADN est en cours au laboratoire. Un relevé SNCF confirme l'horaire du train.
Compte ouvert au nom de ⟦Mathurin Delcroze⟧, IBAN ⟦FR76 3000 4000 0312 3456 7890 143⟧. Numéro de sécurité sociale : ⟦1 59 08 29 155 002 11⟧.
Interrogé une seconde fois, il maintient. Confronté à la vidéo, il se tait. Silencieux pendant dix minutes, il demande à boire.
Épuisée, la témoin quitte la salle. Curieusement, personne ne s'en étonne. Parmi les sacs, l'un porte l'étiquette « ⟦Yannig⟧ ».""",
}
_MARQUE = re.compile(r"⟦(.+?)⟧")


def nettoyer(t: str) -> str:
    return _MARQUE.sub(r"\1", t)


def attendus(t: str) -> list[tuple[int, int, str]]:
    """Positions des données à repérer, dans le texte sans ses marques."""
    return [(m.start() - 2 * n, m.start() - 2 * n + len(m[1]), m[1]) for n, m in enumerate(_MARQUE.finditer(t))]
