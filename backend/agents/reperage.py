"""Repérage des données personnelles probables dans un texte : noms, téléphones, courriels, adresses, identifiants.

Bibliothèque standard seulement, aucun appel extérieur : ce fichier sert aussi au script `prompts/coder_dossier.py`. Il préfère signaler trop que pas
assez, et il laisse pourtant passer des noms : il aide une relecture, il ne la remplace pas.
"""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache

JOINT = r"[\s\-\u2010-\u2015_.,]+"   # espaces de toute sorte, traits d'union, point d'initiale, virgule de « Martelin, Jean »
MAJ = "A-ZÀ-ÖØ-ÞŒŸ"
CODE = re.compile(r"[A-Z]{1,6}-?\d{1,5}[a-z]?")   # P-01, S001, M09, RUN-01 : codes du dossier, jamais des noms


def sans_accent(t: str) -> str:
    """Même réduction que la recherche du dossier, longueur conservée : les positions restent valables dans le texte d'origine."""
    res = []
    for c in t:
        d = unicodedata.normalize("NFD", c)[0]
        res.append("'" if c == "’" else d.lower() if len(d.lower()) == 1 else d)
    return "".join(res)


def reduire(t: str) -> str:
    """Forme de comparaison d'un terme : sans casse, accents, ni différences d'espaces, de traits d'union ou de points."""
    return " ".join(x for x in re.split(JOINT, sans_accent(t)) if x)


@lru_cache(maxsize=4096)
def motif_nom(valeur: str) -> re.Pattern:
    """Toutes les écritures d'un même nom : accents, casse, espacement, trait d'union, et nom de famille placé devant ou derrière."""
    mots = [re.escape(m) for m in re.split(JOINT, sans_accent(valeur).strip()) if m] or [re.escape(sans_accent(valeur))]
    ordres = {JOINT.join(x) for x in (mots, [mots[-1], *mots[:-1]], [*mots[1:], mots[0]])}
    return re.compile(rf"(?<!\w)(?:{'|'.join(sorted(ordres, key=lambda x: (-len(x), x)))})(?!\w)", re.IGNORECASE)


def remplacer(t: str, identites: Iterable[tuple[str, str]]) -> tuple[str, list[tuple[int, int, int, int]]]:
    """Met les codes à la place des valeurs, dans l'ordre donné (les plus longues d'abord). Rend aussi l'endroit de chaque code : (début, fin) après, puis avant."""
    reduit, pris = sans_accent(t), []
    for valeur, code in identites:
        for m in motif_nom(valeur).finditer(reduit):
            if not any(m.start() < f and d < m.end() for d, f, _ in pris):
                pris.append((*m.span(), code))
    res, fin, coupes = "", 0, []
    for d, f, code in sorted(pris):
        res += t[fin:d]
        coupes.append((len(res), len(res) + len(code), d, f))
        res, fin = res + code, f
    return res + t[fin:], coupes


# --- Vocabulaire ------------------------------------------------------------------------------------
# Écrit à la main. Un mot absent d'ici est signalé quand il porte une majuscule ; un nom de famille répandu qui est aussi un mot
# courant (Petit, Marchand, Fontaine, Boucher…) n'y figure pas exprès.

def _mots(t: str) -> frozenset[str]:
    return frozenset(reduire(m) for m in t.split())


OUTILS = _mots("""
le la les l un une des du de d au aux a à et ou où ni mais or car donc si que qu qui quoi dont quel quelle quels quelles lequel laquelle lesquels lesquelles duquel auquel
je j tu il elle on nous vous ils elles me m te t se s lui leur leurs y en ce c cet cette ces ceci cela ça celui celle ceux celles mon ma mes ton ta tes son sa ses notre nos votre vos
ne n pas plus moins point jamais rien aucun aucune nul nulle personne chaque chacun chacune tout toute tous toutes quelque quelques plusieurs certains certaines autre autres même mêmes tel telle tels telles
dans par pour sur sous sans avec chez vers contre entre parmi depuis pendant durant avant après dès jusque jusqu selon malgré sauf hormis outre envers hors près loin derrière devant dessus dessous dedans dehors
est sont était étaient été être suis es sommes êtes étais étions fut furent sera seront serait seraient soit soient ai as avons avez ont avait avaient avais avions aura auront aurait auraient eu eut ait aient ayant étant avoir
fait font faisait faire dit disent disait dire va vont allait aller peut peuvent pouvait pouvoir doit doivent devait devoir veut voulait vouloir faut fallait
quand lorsque lorsqu comme comment pourquoi combien puisque puisqu quoique parce afin tandis alors ainsi aussi encore déjà toujours souvent parfois peu beaucoup très trop assez presque environ enfin ensuite puis
ici là voici voilà oui non hier demain maintenant aujourd hui aujourd'hui tard tôt soudain cependant pourtant toutefois néanmoins or sinon plutôt surtout notamment seul seule seuls seules
the a an and or but if of in on at to from by with without for as is are was were be been has have had he she it we they you i his her its our their this that these those there here when where who what which how why not no yes
after before during while then than so such only also one two three all any some each every both other another
""")
TITRES = _mots("""
maire président présidente directeur directrice procureur procureure juge greffier greffière ministre préfet préfète sénateur député avocat avocate docteur docteure médecin professeur professeure
commissaire inspecteur inspectrice capitaine lieutenant brigadier adjudant gendarme gendarmes policier policiers policière officier agent agents major commandant colonel général sergent maréchal expert experte
""")
COMMUNS = _mots("""
lundi mardi mercredi jeudi vendredi samedi dimanche janvier février mars avril mai juin juillet août septembre octobre novembre décembre
monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october november december
français française français anglais anglaise europe état états
affaire affaires dossier dossiers pièce pièces document documents page pages ligne lignes feuille feuillet annexe annexes article articles alinéa chapitre section titre numéro numéros n° cote cotes référence objet sujet
date heure heures minute minutes jour jours semaine mois an ans année années matin midi soir soirée nuit minuit fin début milieu suite fois moment temps période
rapport rapports procès verbal verbaux audition auditions interrogatoire déposition dépositions déclaration déclarations témoignage témoignages témoin témoins victime victimes enquête enquêtes enquêteur enquêteurs enquêtrice plainte
constat constatation constatations expertise expertises examen examens analyse analyses résultat résultats conclusion conclusions résumé synthèse note notes remarque remarques observation observations liste tableau
question questions réponse réponses demande demandes lettre courrier message messages courriel téléphone mobile fax adresse nom noms prénom prénoms profession domicile nationalité signature signé signée copie original transcription traduction
tribunal cour parquet justice police gendarmerie brigade commissariat prison hôpital mairie préfecture ministère service services bureau unité section équipe cabinet laboratoire institut école université société association
république code pénal procédure loi décret arrêt arrêté jugement ordonnance réquisition mandat garde vue
véhicule voiture camion camionnette moto vélo bateau barque train bus avion plaque immatriculation route rue avenue boulevard place chemin quai gare parking garage maison appartement immeuble étage porte fenêtre chambre
cuisine salon cave jardin cour escalier couloir toit mur sol terrain forêt champ village ville commune quartier région département pays nord sud est ouest centre
homme hommes femme femmes enfant enfants fille filles garçon père mère frère sœur fils mari épouse époux épouses parents parent famille cousin cousine oncle tante voisin voisine voisins voisines ami amie amis collègue collègues compagnon
monsieur madame mademoiselle messieurs mesdames maître individu individus inconnu inconnue personnes corps sang arme armes couteau fusil pistolet trace traces empreinte empreintes photo photos photographie photographies image images
vidéo caméra caméras enregistrement enregistrements appel appels relevé relevés facture carte compte banque argent euros francs euro franc sac clé clés vêtement vêtements chemise pantalon veste manteau chaussures
aucune absence présence accès arrivée départ trajet distance durée vitesse retour passage passages contact silence bruit cri cris lumière pluie neige brouillard vent
premier première premiers deuxième second seconde troisième dernier dernière derniers deux trois quatre cinq six sept huit neuf dix onze douze quinze vingt trente quarante cinquante cent cents mille
bon bonne bonjour bonsoir merci mal mieux pire vrai vraie faux fausse nouveau nouvelle nouveaux ancien ancienne autant ailleurs autour ensemble environ dedans vite longtemps récemment finalement seulement également immédiatement
peut-être d'abord d'après c'est-à-dire vis-à-vis au-delà au-dessus au-dessous ci-dessous ci-dessus ci-joint ci-après rendez-vous procès-verbal procès-verbaux compte-rendu compte rendu
lecture écriture entendu entendue entendus interrogé interrogée interrogés questionné questionnée invité invitée convoqué convoquée placé placée présenté présentée présents présent arrivé arrivée arrivés parti partie partis
trouvé trouvée trouvés découvert découverte vu vue vus reçu reçue remis remise rédigé rédigée établi établie fait faite faits lu lue clos close persiste signe précise précisons déclare déclarons indique ajoute affirme confirme nie
constatons entendons mentionnons disons notons poursuivons regardez voyez écoutez savez pensez pouvez avez êtes attendez dites donnez expliquez décrivez vient viennent venait reste restent restait semble semblait paraît manque
source sources origine version versions preuve preuves indice indices élément éléments fait hypothèse hypothèses piste pistes scénario scène lieu lieux événement événements chronologie contexte détail détails information informations
recherche recherches vérification vérifications contrôle contrôles mention mentions motif motifs raison cause conséquence conséquences effet différence écart écarts accord refus retrait ajout perte vol meurtre homicide disparition
demeurant domicilié domiciliée absent absents absente absentes convoqués accident incendie décès mort morte blessure blessures autopsie prélèvement prélèvements échantillon scellé scellés saisie perquisition fouille surveillance filature arrestation
attention urgent confidentiel secret public privé privée vide néant total partiel complet inconnu divers général générale national nationale judiciaire criminelle criminel municipal municipale
selon concernant suivant relatif relative malgré vers cordialement respectueusement sincèrement veuillez salutations
journal journaux bulletin plan plans planche planches schéma carnet agenda calendrier horaire horaires courbe graphique presse radio télévision internet site registre registres archive archives livre livres fichier fichiers texte textes phrase mot mots citation extrait extraits
fourchette intervalle borne bornes calcul valeur valeurs seuil écrit écrite oral orale direct indirect probable possible impossible certain certaine incertain incertaine établi contesté contestée ouvert ouverte fermé fermée
revue entretien visibilité couverture périmètre séquence étape étapes action actions décision décisions règle règles méthode méthodes risque risques limite limites cas type types forme formes nature état statut rôle
malheureusement heureusement apparemment visiblement effectivement évidemment certes lecteur lectrice auteur auteure signataire destinataire expéditeur propriétaire locataire gardien gardienne chauffeur conducteur conductrice passager passagère employé employée
report statement witness police officer interview question answer yes no mr mrs ms dear sincerely regards north south east west street road
""")
LEXIQUE = OUTILS | TITRES | COMMUNS
SIGLES = _mots("""sncf ratp adn arn sms mms gps pdf ocr qpc opj apj cpp cpc cni rib iban tva ttc hlm edf gdf usb dvd url http https www html csv json xml tgi tji cea cdd cdi smur samu bac igpn igas crs gign raid ircgn dna
utc gmt usa urss onu ue otan nc rn cd id ok pv sa sas sarl sci eurl nir insee caf cpam urssaf faed fnaeg taj inps sim imei ip bp cp tél tel réf ref art al cf etc ps rdv""")
PRENOMS = _mots("""
adam adele adrien agathe agnes ahmed aime alain albert alberto alex alexandra alexandre alexis ali alice aline alison alphonse amandine amelie amina amine anais andre andrea andree andrew angela angele anne annie anthony antoine antonio
ariane armand arnaud arthur astrid aude audrey auguste augustin aurelie aurelien axel aymeric baptiste barbara barnabe bastien beatrice benedicte benjamin benoit bernadette bernard bertrand bilal blaise blanche boris brahim brandon brice brigitte bruno
camille carine carla carlos carole caroline catherine cecile cedric celine chantal charles charline charlotte chloe christelle christian christiane christine christophe claire clara clarisse claude claudine claudette clemence clement clotilde colette constance constant coralie corentin corinne cyril
damien daniel daniele danielle david deborah delphine denis denise denys desire didier dimitri dominique dorothee driss edgar edith edmond edouard edward eleonore elias elisabeth elise elizabeth ella elodie eloise elsa emeline emile emilie emma emmanuel emmanuelle enzo eric estelle esther etienne eugene eugenie eva eve evelyne
fabien fabienne fabrice fanny farid fatima fatou felicie felix fernand fernande flavien florence florent florian franck francine francis francisco francois francoise frederic frederique gabriel gabrielle gael gaelle gaetan gaston gauthier genevieve geoffroy george georges georgette gerald geraldine gerard germaine ghislaine gilbert gilberte gilles ginette giovanni gisele giulia gregoire gregory guillaume gustave guy gwenaelle
hamid hamza hassan helene henri henriette henry herve honore honorine hubert hugo hugues ibrahim ines irene iris isabelle isaac ismael ivan jack jacky jacob jacqueline jacques jade james jamila jan jane janine jason jean jeanine jeanne jeannine jennifer jeremie jeremy jerome jessica joao joel joelle johan johanna john jonathan jordan jose joseph josephine josette josiane joshua juan jules julia julian julie julien juliette justin justine
kamel karim karine karl katia kevin khadija khaled killian laetitia laura laure laurence laurent laurie lea leila lena leo leon leonard leonie leopold leslie leyla liam lila lilian liliane lina line linda lionel lisa loic lola lorenzo louis louise luc lucas lucie lucien lucienne lucille ludivine ludovic luis lydia lydie lydia
madeleine magali malika manon manuel marc marcel marceline marcelle margaux margot marguerite maria mariam marianne marie marina marine mario marion marius marjorie marlene marthe martial martin martine mary maryse mateo mathias mathieu mathilde matteo matthias matthieu maud maurice max maxence maxime maximilien mehdi melanie melissa michael michel michele micheline miguel mireille mohamed mohammed monique morgane mounir mourad moussa muriel mustapha myriam
nadege nadia nadine nathalie nathan nicolas nicole noa noe noel noemie nora norbert nordine odette odile olga olivia olivier omar oscar pablo pascal pascale patrice patricia patrick paul paule paulette pauline pedro peter philippe pierre pierrette quentin rachel rachid raoul raphael raphaelle raymond raymonde rebecca regine regis remi remy renaud rene renee richard robert roberte robin rodolphe rodrigue roger roland romain romane romuald ronan rosa rosalie rose roxane ryan
sabine sabrina said salim salome samia samir samira samuel sandra sandrine sara sarah sebastien serge sergio severine sidonie simon simone sofia sofiane solange solene sonia sophie stanislas stephane stephanie steve steven suzanne suzette sylvain sylvestre sylvia sylviane sylvie
tanguy tatiana teresa theo theodore therese thibault thibaut thierry thomas tiffany timothee tom tony tristan ulysse urbain ursule valentin valentine valerie vanessa vera veronique victor victoire victoria vincent violette virginie viviane vladimir walid walter werner wilfried william xavier yacine yann yannick yasmina yasmine yohan yolande youssef yves yvette yvon yvonne zacharie zoe zohra
""")
# Prénoms qui sont aussi des mots : en minuscules, ils ne sont pas signalés.
AMBIGUS = _mots("""aime blanche claire clement constant constance desire eve felix iris jade line marine max pierre prudence rose tom victoire violette noel german honore martial olive urbain sylvestre ella baptiste marguerite
camille tony robin jean jack manuel jordan said lea tel martin""") - {"jean"}
PARTICULES = _mots("de du des la le les di da del della dos das van von der den ten ter zu el al ben bin ibn bint abou abu dit dite mac mc st saint sainte y e")
CIVILITES = _mots("m mr mrs ms mme mlle mmes mm monsieur madame mademoiselle maître me dr pr docteur professeur veuve vve sieur dame née né capitaine lieutenant brigadier adjudant gendarme commissaire inspecteur inspectrice juge commandant colonel major sergent abbé père sœur frère oncle tante")
CIVILITES_SURES = _mots("mr mme mlle monsieur madame mademoiselle née")   # un nom peut les suivre même en minuscules
ABREVIATIONS = _mots("m mr mrs ms mme mlle dr pr me st ste art al cf no n p pp av bd vol éd ed tél tel réf ref")
_SUITES = frozenset("à au aux par sur en dans le la les l un une des du de d vers hier ce cette sous chez pour avec sans depuis que qu comme son sa ses leur".split())   # après « Interrogé », « Arrivé »
_ROMAIN = re.compile(r"(?=[IVXLCDM]{2,}$)M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})$")

# --- Formes fixes -----------------------------------------------------------------------------------
_VOIE = (r"(?i:rue|avenue|av\.|boulevard|bd\.?|bld|place|pl\.|chemin|ch\.|route|rte|impasse|all[ée]es?|quai|cours|square|passage|sentier|ruelle|r[ée]sidence|hameau|lieu-?dit|lotissement|faubourg|"
         r"mont[ée]e|traverse|esplanade|clos|villa|cit[ée])")
_PETITS = r"(?:(?i:de|du|des|la|le|les|à|aux|en|sur|sous|et)[ \u00a0]+|[dDlL]['’])"
_NOMME = rf"[{MAJ}][\w’'\-]*"
_VILLE = rf"\d{{5}}[ \u00a0]+{_NOMME}(?:[ \u00a0\-]+(?:{_PETITS})*{_NOMME})*"
FORMES: list[tuple[str, re.Pattern]] = [
    ("courriel", re.compile(r"[\w.+\-]+[ ]?@[ ]?[\w\-]+(?:\.[\w\-]+)+")),
    ("compte", re.compile(r"(?<![\w@])@[^\W\d][\w.]{2,}")),
    ("identifiant", re.compile(r"(?<!\w)[A-Z]{2}\d{2}(?:[ \u00a0]?[A-Z0-9]{4}){3,7}(?:[ \u00a0]?[A-Z0-9]{1,3})?(?!\w)")),                                      # IBAN
    ("identifiant", re.compile(r"(?<!\d)[12][ .\u00a0]?\d{2}[ .\u00a0]?(?:0[1-9]|1[0-2]|[2-9]\d)[ .\u00a0]?(?:\d{2}|2[AB])[ .\u00a0]?\d{3}[ .\u00a0]?\d{3}(?:[ .\u00a0/]{0,3}\d{2})?(?!\d)")),   # sécurité sociale
    ("identifiant", re.compile(r"(?<!\d)(?:\d{4}[ \-]){3}\d{4}(?!\d)")),                                                                                     # carte bancaire
    ("identifiant", re.compile(r"(?<![\w-])[A-HJ-NP-TV-Z]{2}[ \-]?\d{3}[ \-]?[A-HJ-NP-TV-Z]{2}(?![\w-])")),                                                  # plaque
    ("identifiant", re.compile(r"(?<![\w-])\d{1,4}[ \-](?!KM|KG|CM|MM|ML|HT|TTC|EUR|AM|PM)[A-Z]{2,3}[ \-](?:\d{2}|2[AB])(?![\w-])")),                          # ancienne plaque
    ("telephone", re.compile(r"(?<![\w+])(?!\d{2}[.\-]\d{2}[.\-]\d{4})(?:(?:\+|00)33[ .\-\u00a0]?(?:\(0\)[ ]?)?|0)[1-9](?:[ .\-\u00a0\u202f]{0,2}\d{2}){4}(?!\d)")),
    ("telephone", re.compile(r"(?<![\w+])\+\d{1,3}(?:[ .\-()\u00a0]{0,2}\d){7,12}(?!\d)")),
    ("telephone", re.compile(r"(?<![\w(])\(?\d{3}\)?[ .\-]\d{3}[.\-]\d{4}(?!\d)")),
    ("adresse", re.compile(rf"(?<!\w)\d{{1,4}}[ \u00a0]?(?:bis|ter|quater|[a-dA-D](?=[ ,]))?,?[ \u00a0]+{_VOIE}[ \u00a0]+(?:{_PETITS})*(?:{_NOMME}(?:[ \u00a0\-]+(?:{_PETITS})*{_NOMME})*|[^\W\d_]{{3,}})"
                           rf"(?:[ ,\u00a0\-]+{_VILLE})?")),
    ("adresse", re.compile(rf"(?<!\w){_VOIE}[ \u00a0]+(?:{_PETITS})*{_NOMME}(?:[ \u00a0\-]+(?:{_PETITS})*{_NOMME})*(?:[ ,\u00a0\-]+{_VILLE})?")),
    ("adresse", re.compile(rf"(?<!\w){_VILLE}")),
]
_MOT = re.compile(r"[^\W_]+(?:['’\-\u2010\u2011][^\W_]+)*")
_ELISION = re.compile(r"(?:d|l|qu|n|s|j|m|t|c|jusqu|lorsqu|puisqu|quoiqu)['’](?=\w)", re.IGNORECASE)
_BLANC = re.compile(r"[^\S\n]{1,3}")


@dataclass
class Terme:
    affiche: str
    reduit: str
    genre: str                                                       # nom, telephone, courriel, adresse, compte, identifiant
    nombre: int = 0
    passages: list[dict] = field(default_factory=list)               # {"ref", "extrait"}, un par endroit où il paraît


@dataclass
class _Mot:
    debut: int
    fin: int
    t: str
    r: str                   # forme réduite
    maj: bool
    code: bool

    @property
    def capitales(self) -> bool:
        return len(self.t) > 1 and self.t.isupper()


def _decouper(t: str) -> list[_Mot]:
    res = []
    for m in _MOT.finditer(t):
        d, mot = m.start(), m[0]
        while e := _ELISION.match(mot):
            d, mot = d + e.end(), mot[e.end():]
        res.append(_Mot(d, m.end(), mot, reduire(mot), mot[0].isupper(), bool(CODE.fullmatch(mot)) or mot[0].isdigit()))
    return res


def _en_tete(t: str, mots: list[_Mot], i: int) -> bool:
    """Vrai si la majuscule de ce mot peut venir de sa seule place : début de texte, de ligne, de phrase, de citation ou d'intitulé."""
    avant = t[mots[i - 1].fin if i else 0:mots[i].debut]
    if i and re.fullmatch(r"\W*['’]", t[mots[i].debut - 2:mots[i].debut]) is None and re.fullmatch(r"\.[^\S\n]+", avant) and mots[i - 1].r in ABREVIATIONS:
        return False
    return not i or bool(re.search(r"[.!?…:;\n«“\"•\x00]", avant))


def _commun(m: _Mot, mots: list[_Mot], i: int, tete: bool, minuscules: set[str], milieu: set[str]) -> bool:
    """Mot ordinaire que sa majuscule ne distingue pas."""
    if m.r in LEXIQUE or (m.capitales and m.r in SIGLES):
        return True
    parts = m.r.split()
    if len(parts) > 1 and (all(p in LEXIQUE for p in parts) or (parts[-1] in {"il", "elle", "on", "ils", "elles", "je", "vous", "nous", "tu", "ce", "moi", "là"} and parts[0] not in PRENOMS)):
        return True
    if m.r in PRENOMS or any(p in PRENOMS for p in parts):
        return False
    if (tete or m.capitales) and m.r in minuscules and m.r not in milieu:
        return True
    if tete and not m.capitales and m.r not in milieu:
        suivant = mots[i + 1].t.lower() if i + 1 < len(mots) else ""   # « à » et « a » se distinguent
        if len(m.r) > 6 and re.search(r"(?:ement|amment|emment|tion|tions|sion|sions|aient)$", m.r):
            return True
        if suivant in _SUITES and re.search(r"(?:é|ée|és|ées|ant|ants|ait|ons|ez)$", m.t):
            return True
    return False


def _suite(t: str, mots: list[_Mot], i: int) -> list[int]:
    """Rangs des mots d'un même nom à partir de i : « Jean de La Tour », « MARTELIN, Jean », « J.-P. Martelin »."""
    res = [i]
    while True:
        j = res[-1] + 1
        if j >= len(mots) or mots[j].code:
            return res
        avant, m = mots[res[-1]], mots[j]
        entre = t[avant.fin:m.debut]
        elision = re.fullmatch(r"[^\S\n]{1,3}(?:[dDlL]|[dD][eE][^\S\n][lL])['’]", entre)
        simple = _BLANC.fullmatch(entre) or elision or (len(avant.t) == 1 and re.fullmatch(r"\.?[\-\u2011]?[^\S\n]{0,2}", entre))
        inverse = avant.capitales and len(avant.t) > 2 and re.fullmatch(r",[^\S\n]{0,2}", entre) and m.maj and not m.capitales and (m.r in PRENOMS or len(res) == 1 and m.r not in LEXIQUE)
        if m.maj and m.r not in CIVILITES and (simple or inverse) or m.maj and elision:
            res.append(j)
            continue
        if simple and m.r in PARTICULES:   # particules : seulement si un mot à majuscule suit
            k = j + 1
            while k < len(mots) and mots[k].r in PARTICULES and _BLANC.fullmatch(t[mots[k - 1].fin:mots[k].debut]):
                k += 1
            if k < len(mots) and mots[k].maj and not mots[k].code and re.fullmatch(r"[^\S\n]{1,3}(?:[dDlL]['’])?", t[mots[k - 1].fin:mots[k].debut]):
                res += range(j, k + 1)
                continue
        return res


def _noms(t: str, mots: list[_Mot], minuscules: set[str], milieu: set[str]):
    i = 0
    while i < len(mots):
        m = mots[i]
        entre = t[mots[i - 1].fin:m.debut] if i else ""
        apres_civilite = bool(i) and mots[i - 1].r in CIVILITES and bool(re.fullmatch(r"\.?[^\S\n]{1,3}(?:[dDlL]['’])?|\.", entre)) and not (mots[i - 1].r == "me" and not mots[i - 1].maj) \
            and not (mots[i - 1].r == "m" and not entre.startswith("."))
        if m.code:
            if m.t[0].isalpha() and not CODE.fullmatch(m.t):
                yield m.debut, m.fin
            i += 1
            continue
        if not m.maj:
            sur = mots[i - 1].r in CIVILITES_SURES or (mots[i - 1].r == "m" and entre.startswith(".")) if i else False
            prenom = next((p for p in m.r.split() if p in PRENOMS - AMBIGUS), None) if len(m.r) > 2 else None
            if (apres_civilite and sur and m.r not in LEXIQUE and len(m.r) > 1) or prenom:
                fin = m.fin
                if m.r in PRENOMS and i + 1 < len(mots) and not mots[i + 1].code and mots[i + 1].r not in LEXIQUE and _BLANC.fullmatch(t[m.fin:mots[i + 1].debut]):
                    i += 1
                    fin = mots[i].fin
                yield m.debut, fin
            i += 1
            continue
        if m.r in CIVILITES and not apres_civilite and m.r in LEXIQUE | {"m", "mr", "mrs", "ms", "mme", "mlle", "mmes", "mm", "me", "dr", "pr", "vve"}:
            i += 1
            continue
        rangs = _suite(t, mots, i)
        suivant = rangs[-1] + 1
        tete = _en_tete(t, mots, i) and not apres_civilite
        bas = OUTILS | TITRES if apres_civilite else None

        def ordinaire(k: int, tete=tete, bas=bas, premier=i) -> bool:
            x = mots[k]
            if len(x.t) == 1 and t[x.fin:x.fin + 1] == ".":   # initiale
                return False
            if bas is not None:
                return x.r in bas
            return _commun(x, mots, k, tete and k == premier, minuscules, milieu)
        garde = list(rangs)
        while garde and ordinaire(garde[0]) and not (len(garde) > 1 and not tete and mots[garde[0]].r in PARTICULES and not ordinaire(garde[1])):
            garde.pop(0)
        while garde and (ordinaire(garde[-1]) or mots[garde[-1]].r in PARTICULES and len(garde) == 1):
            garde.pop()
        pleins = [k for k in garde if len(mots[k].t) > 1]
        if pleins and not (len(garde) == 1 and not apres_civilite and ((mots[garde[0]].capitales and len(mots[garde[0]].t) <= 2) or _ROMAIN.match(mots[garde[0]].t))):
            yield mots[garde[0]].debut, mots[garde[-1]].fin
        i = suivant


def _extrait(t: str, d: int, f: int, marge: int = 70) -> str:
    a, b = max(0, d - marge), min(len(t), f + marge)
    while a > 0 and a > d - marge - 15 and t[a - 1].isalnum():
        a -= 1
    while b < len(t) and b < f + marge + 15 and t[b].isalnum():
        b += 1
    return ("… " if a else "") + " ".join(t[a:b].split()) + (" …" if b < len(t) else "")


def reperer(textes: Iterable[tuple[str, str]], ecartes: Iterable[str] = (), connus: Iterable[str] = ()) -> list[Terme]:
    """Termes probables dans des textes nommés (repère, texte). `ecartes` : formes réduites déjà déclarées sans donnée personnelle, comparées en entier.
    `connus` : noms déjà codés, dont chaque partie est cherchée seule, même en minuscules."""
    ecartes, termes = set(ecartes), {}
    parties = {m for v in connus if "@" not in v for m in reduire(v).split() if len(m) > 2 and not m[0].isdigit()} - LEXIQUE - PARTICULES - AMBIGUS
    prepares, minuscules, milieu = [], set(), set()

    def noter(ref, t, d, f, genre):
        affiche = " ".join(t[d:f].split()).strip(" .,;:-")
        if not (r := reduire(affiche)) or r in ecartes:
            return
        x = termes.setdefault(r, Terme(affiche, r, genre))
        x.nombre += 1
        x.passages.append({"ref": ref, "extrait": _extrait(t, d, f)})
    for ref, t in textes:
        reste = t
        for genre, motif in FORMES:
            for m in motif.finditer(reste):
                if genre == "adresse" and re.match(r"\d{5}\s", m[0]) and reduire(m[0].split(None, 1)[1]) in LEXIQUE:   # « 10000 Euros »
                    continue
                noter(ref, t, m.start(), m.end(), genre)
                reste = reste[:m.start()] + "\x00" * (m.end() - m.start()) + reste[m.end():]
        mots = _decouper(reste)
        prepares.append((ref, t, reste, mots))
        for i, m in enumerate(mots):
            if not m.maj:
                minuscules.add(m.r)
            elif not m.capitales and not _en_tete(reste, mots, i):
                milieu.add(m.r)
    for ref, t, reste, mots in prepares:
        vus = list(_noms(reste, mots, minuscules, milieu))
        vus += [(m.debut, m.fin) for m in mots if parties & set(m.r.split()) and not any(d <= m.debut < f for d, f in vus)]
        for d, f in vus:
            noter(ref, t, d, f, "nom")
    return sorted(termes.values(), key=lambda x: (-x.nombre, x.reduit))


# --- Codes proposés ---------------------------------------------------------------------------------
PREFIXES = {"nom": "P", "telephone": "T", "courriel": "C", "adresse": "L", "compte": "C", "identifiant": "I"}


def parents(a: str, b: str) -> bool:
    """Deux écritures qui désignent sans doute la même chose : mêmes mots, l'un contenu dans l'autre, ou mêmes chiffres."""
    x, y = set(reduire(a).split()) - PARTICULES, set(reduire(b).split()) - PARTICULES
    ca, cb = re.sub(r"\D", "", a), re.sub(r"\D", "", b)
    if len(ca) >= 8 or len(cb) >= 8:
        return ca[-9:] == cb[-9:]
    return bool(x and y) and (x <= y or y <= x)


def proposer(termes: list[tuple[str, str]], existants: list[tuple[str, str]]) -> dict[str, str]:
    """Un code par terme (affiche, genre) → code. « Martelin » reçoit le code de « Jean Martelin » s'il n'y a qu'un seul Martelin possible."""
    groupes: list[tuple[str, list[str]]] = []
    for valeur, code in existants:
        g = next((g for g in groupes if g[0] == code), None)
        if g is None:
            groupes.append(g := (code, []))
        g[1].append(valeur)
    pris, res = {c for c, _ in groupes}, {}

    def nouveau(prefixe: str) -> str:
        n = max((int(c.split("-")[1]) for c in pris if re.fullmatch(rf"{prefixe}-\d+", c)), default=0) + 1
        pris.add(f"{prefixe}-{n:02d}")
        return f"{prefixe}-{n:02d}"
    for affiche, genre in sorted(termes, key=lambda x: (-len(reduire(x[0]).split()), x[0])):   # les formes longues d'abord
        p = PREFIXES.get(genre, "P")
        proches = [g for g in groupes if (g[0].split("-")[0] not in {"L", "C", "I"} if p == "P" else g[0].startswith(f"{p}-")) and any(parents(affiche, v) for v in g[1])]
        if len(proches) == 1:
            proches[0][1].append(affiche)
            res[affiche] = proches[0][0]
        else:
            res[affiche] = nouveau(p)
            groupes.append((res[affiche], [affiche]))
    return res
