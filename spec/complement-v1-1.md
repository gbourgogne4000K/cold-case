# Cold Case • Complément de développement V1.1

**Objectif de décision** — Retrouver dans les pièces disponibles une vérification concrète susceptible de faire évoluer l’enquête, puis mesurer l’apport de cette recherche. Ce complément étend la spécification initiale. Il ne présume pas de l’état du code dans le dépôt.

## Instruction à Claude Code

Lis ce complément en conservant le chantier en cours. Examine d’abord le code, les tests, les migrations et le journal réels. N’interromps pas une migration ou une tâche active. Ne recommence pas le projet. Ne modifie pas les documents historiques ni les empreintes du kit initial.

Repère dans les 52 modules les fonctions déjà implémentées qui couvrent tout ou partie des besoins ci-dessous. Fais une courte analyse des écarts. Réutilise les services existants. Garde les identifiants M01 à M52, les 260 opérations et les rôles R01 à R16. Les identifiants X01 à X06 ci-dessous sont des extensions transversales. Suis leur état dans un fichier distinct, par exemple `docs/extensions-v1-1.json`.

Termine le jalon en cours et fais passer ses tests. Intègre ensuite X01 et X02 dès que les pièces, passages, assertions et décisions sont persistants. Construis en même temps le dispositif d’évaluation X06. Implémente X03 à X05 au fur et à mesure que leurs dépendances deviennent disponibles. Si une fonction existe déjà, prouve-le par un test. Ne duplique ni interface ni stockage. Ne déclare pas les critères initiaux satisfaits sur la seule base de ce complément.

Toutes les propositions qui suivent sont des exigences de conception à tester. Tous les exemples sont fictifs. L’efficacité sur des enquêtes réelles reste à mesurer.

## Une seule sortie commune pour les pistes

Depuis le tableau de bord, ouvrir « Pistes à vérifier ». Permettre le filtrage par acte, période, source, nouveauté, objection, accessibilité et état. Conserver en base toutes les pistes utiles à l’audit. Présenter en premier zéro à trois vérifications qui peuvent changer une décision. Ne pas remplir artificiellement les trois places.

Pour chaque proposition, afficher les informations suivantes.

- Question précise et décision antérieure à réexaminer, si elle existe.
- Pièce, version et repère de chaque prémisse. Un clic doit ouvrir l’extrait dans son contexte.
- Ce qui est directement documenté, ce qui est déduit et ce qui demeure inconnu.
- Origine de la découverte, modules, exécution, paramètres et familles de sources communes.
- État de nouveauté dans le périmètre examiné. Déjà traité, partiellement traité, élément nouveau depuis la dernière décision, ou traitement antérieur inconnu. Ne pas confondre « non trouvé dans le corpus » et « jamais examiné ».
- Meilleure explication ordinaire, élément à décharge et observation qui affaiblirait la piste.
- Action autorisée la plus limitée, document à obtenir ou passage à relire, coût et temps si connus. Séparer urgence de conservation et intérêt de recherche.
- Conséquence d’un résultat favorable, défavorable ou inexploitable. Préciser ce qui resterait indéterminé.
- Décision humaine, date, responsable, motif, situation des dépendances et condition de réouverture.

Grouper les propositions qui demandent le même document au même dépositaire pour le même point. Préserver leurs différents motifs. Une proposition rejetée ne réapparaît pas sans changement pertinent des données ou réouverture explicite. Une piste n’est pas une fiche d’accusation. Aucune prise de contact ni transmission automatisée.

## X01 • Vérifier la réponse exacte à chaque demande

**Rattachement** — M03, M05, M07, M28, M33, M45 et M49. R02 et R10 extraient séparément les demandes et les réponses. R13 cherche les explications concurrentes.

### Fonction

Décomposer les demandes, actes ordonnés et listes de questions en éléments attendus. Pour une demande comprenant cinq objets, construire cinq lignes. Relier chaque réponse candidate en contrôlant l’objet, la face, la fraction, l’examen, le lieu et la période. Une réponse groupée ne couvre plusieurs lignes que si la correspondance est démontrée.

Les deux extractions peuvent tourner en parallèle. Le lecteur de la demande fixe le périmètre à couvrir. Le lecteur du rapport relève uniquement ce que celui-ci traite, sans recevoir la conclusion attendue. Un rapprochement déterministe propose les cotes exactes. Les concordances incertaines passent en revue humaine.

États distincts par ligne — résultat explicite, résultat négatif documenté, résultat non concluant, opération non réalisée explicitement, réponse partielle, renvoi à une annexe, cote ambiguë, hors périmètre, réponse non retrouvée. Une clôture administrative reste indépendante de la couverture réelle.

Chercher aussi les pistes nouvelles contenues dans une réponse. Une note « voir annexe 7 » ou « second enregistrement transmis séparément » ouvre une vérification documentaire reliée à l’original. Si le renvoi manque de précision, demander une clarification en interne.

### Recette

- S101 demande une comparaison sur les objets A, B, C, D et E. S102 est marqué « terminé », conclut sur A, B et C, donne un résultat négatif sur D et renvoie pour E à l’annexe 7 absente.
- Attendu — quatre objets sur cinq présentent un résultat explicite. D est couvert. Une seule piste cible l’annexe 7 pour E. L’interface ne prétend pas que l’analyse de E n’a pas été faite.
- Ajouter S103 portant sur un objet E d’une autre affaire. Aucun rapprochement. Ajouter ensuite l’annexe 7 correcte. Après vérification du repère, le résultat de E est rattaché, l’ancienne lacune reste visible au journal et la piste passe à revoir.
- Variante horaire — une demande de 18 h à 22 h reçoit des images couvrant 18 h à 20 h puis 20 h 30 à 22 h. Faire apparaître les trente minutes non couvertes sans prétendre qu’il ne s’est rien passé.

## X02 • Repérer les affirmations devenues plus précises que leur source

**Rattachement** — M08, M09, M11, M14, M17, M27, M34 et M49. R03 repère les formulations. R04 contrôle les identités. R13 cherche l’appui indépendant qui rendrait la précision légitime.

### Fonction

Comparer chaque affirmation décisive à sa chaîne de reprises et à la formulation antérieure disponible. Montrer une différence structurée pour le sujet, l’objet, le verbe, l’heure, l’intervalle, la polarité, le caractère direct ou rapporté, la localisation et le degré de certitude. Signaler le premier passage qui introduit une précision supplémentaire sans support retrouvé.

Examiner notamment les transformations « véhicule observé » vers « conducteur identifié », « badge utilisé » vers « titulaire présent », « possible » vers « certain », « vers 21 h » vers « 21 h exactement », « non observé » vers « absent », et « compatible avec » vers « provient de ». Signaler aussi les atténuations qui font disparaître une réserve ou un élément à décharge.

Rechercher une pièce indépendante qui justifie le changement. Afficher les décisions dépendantes et proposer leur réexamen dans une variante. Une synthèse raccourcie ne constitue pas à elle seule une erreur de l’enquête initiale.

### Recette

S201 indique « à 20 h 12, le badge B a ouvert la porte ». S202 indique « B est attribué au rôle P ». S203 conclut « P se trouvait dans le bâtiment de 20 h à 22 h ». Une quatrième note reprend S203.

Attendu — marquer deux questions distinctes, l’identité de l’utilisateur du badge et la durée de présence. La note dérivée ne compte pas comme corroboration. Une photographie indépendante identifiant P sur le seuil à 20 h 12 peut répondre au premier point de présence ponctuelle, mais elle ne documente pas les deux heures. Elle ne démontre pas non plus qui a manipulé le badge. Ne pas présenter P comme suspect du fait de cette lacune.

## X03 • Rapprocher des fragments de documents différents

**Rattachement** — M05, M08, M10, M25, M27, M31 et M33. R02, R08 et R09 travaillent sur des supports distincts avant comparaison.

### Fonction

Conserver les fragments exacts, les caractères illisibles, les variantes OCR et les zones d’image annotées. Chercher des rapprochements à partir de références partielles non nominatives, dates, lots, cotes, mesures ou identifiants d’objet. Combiner les contraintes compatibles. Garder la liste des candidats écartés avec la raison et le nombre de correspondances encore possibles.

Indiquer le volume de recherche, les critères ajoutés après exploration et les autres correspondances possibles. Une correspondance unique dans un registre incomplet ne suffit pas à identifier un objet. Ne pas fusionner automatiquement les entités. Interdire toute recherche nominative hors dossier et toute comparaison biométrique.

### Recette

Une photographie montre « AX-7?4 ». Une étiquette annotée séparément montre « AX-?34 ». Le registre contient AX-714, AX-734, AX-794 et AX-834. Le point d’interrogation désigne exactement un caractère inconnu. Le premier fragment donne trois candidats, le second deux et leur intersection un seul, AX-734, sous l’hypothèse qu’ils décrivent le même identifiant.

Afficher ce résultat comme rapprochement à contrôler. Si les deux extraits sont des recadrages du même cliché, les attribuer à une origine commune. Si le « 3 » du second fragment est aussi illisible, la lecture devient « AX-??4 ». L’intersection doit alors revenir à trois candidats. Ne pas utiliser l’unicité dans ce registre comme preuve d’identité physique.

## X04 • Résoudre une reconstitution à l’envers

**Rattachement** — M19, M21, M22, M23 et M38. R06 et R07 utilisent les moteurs temporels et géométriques. R13 vérifie les hypothèses fragiles.

### Fonction

À partir de plusieurs détails positivement observés, rechercher les positions, intervalles et orientations qui les rendent compatibles. Séparer les observations simultanées de celles faites en plusieurs regards ou à des instants distincts. Pour les secondes, vérifier aussi les déplacements matériels entre les positions possibles.

Définir explicitement l’espace étudié, les paramètres variables, le pas du maillage, les limites d’angle, la hauteur, les états datés des obstacles et l’incertitude des cotes. Distinguer une zone compatible dans toutes les variantes testées d’une zone compatible seulement sous certaines conditions. Fournir une position témoin et les segments de visée pour chaque résultat positif. Un résultat vide sur échantillonnage reste « aucun point trouvé avec ces réglages ». Un point géométriquement compatible ne démontre ni présence ni perception effective.

### Recette géométrique

Toutes les positions sont en mètres, à hauteur commune de 1,60 m. Les observateurs candidats sont P1 = (0,0), P2 = (0,2), P3 = (0,4). Les deux cibles sont A = (4,0), B = (4,4). L’écran opaque vertical est situé à x = 2, entre y = −0,25 et y = 0,25, depuis le sol jusqu’à 1,80 m. Ne tester ici que les lignes de vue, sans contrainte de cadrage supplémentaire.

Attendu — à x = 2, les segments vers A traversent les ordonnées 0, 1 et 2, ceux vers B les ordonnées 2, 3 et 4. Seul P1 est masqué pour A. P2 et P3 permettent les deux vues. Si l’écran descend à 1,40 m, les trois positions deviennent compatibles. P2 et P3 restent donc compatibles dans les deux variantes. Ne déduire aucune position réelle du témoin.

## X05 • Choisir la prochaine pièce en fonction des scénarios qu’elle distingue

**Rattachement** — M37 à M42 et M45. R11 décrit les branches. R12 prépare la matrice des issues. R13 recherche les branches oubliées et les dépendances artificielles.

### Fonction

Comparer les tests sur une même question et sur des scénarios réellement distincts. Fusionner pour ce calcul les copies d’une même branche. Si les hypothèses se chevauchent ou si l’espace des possibilités est ouvert, afficher la comparaison par paire et renoncer au classement numérique global.

Pour chaque test autorisé, écrire les issues possibles et l’ensemble des branches encore compatibles avec chacune. Afficher la plus grande taille de ces ensembles parmi les issues interprétables. Une valeur faible indique un meilleur pouvoir de séparation dans le pire cas interprétable. Montrer séparément les issues inexploitables, leur conséquence, les délais, coûts, risques et urgences de conservation. Ne pas ignorer l’échec potentiel dans la recommandation finale.

Si plusieurs documents sont nécessaires, proposer aussi une stratégie conditionnelle « vérifier A, puis B seulement si l’issue le justifie ». Ne pas convertir le nombre de scénarios en probabilité et ne produire aucun score de personne.

### Recette

Quatre scénarios disjoints H01 à H04. Le test T01 peut laisser soit H01 seule, soit H02, H03 et H04. Le test T02 peut laisser soit H01 et H02, soit H03 et H04. T03 laisse les quatre dans toutes les issues. Chaque test peut aussi être inexploitable.

Attendu — le pire cas interprétable laisse respectivement 3, 2 et 4 scénarios. À conditions d’accès, de délai et de qualité égales, T02 sépare davantage. Une issue inexploitable laisse les quatre branches. Si l’archive de T01 risque de disparaître, recommander séparément sa préservation par le responsable habilité. Une copie de H02 ajoutée sous un autre code ne doit pas changer le choix.

## X06 • Évaluer l’utilité à l’aveugle

**Rattachement** — M04, M39, M43 et M52. Utiliser un dispositif de recette séparé des dossiers de travail. Aucun agent analytique ne reçoit les réponses attendues.

### Protocole proposé

1. Créer d’abord un petit lot pilote inédit, avec cas ambigus, fausses pistes, pièces incomplètes et dossiers où aucune vérification utile n’est possible. Réserver un deuxième lot qui n’aura pas servi au développement. Toute affaire réelle requiert une autorisation adaptée et un périmètre défini. Garder les affaires médiatisées hors du test principal.
2. Choisir une date de coupure par dossier. Retenir uniquement les informations disponibles à cette date. Isoler les solutions et les pièces tardives, y compris les noms de fichiers, métadonnées, index, caches et résumés. Enregistrer toute exposition antérieure connue. Les changements de noms seuls ne suffisent pas à établir une lecture aveugle.
3. Comparer recherche documentaire seule, application initiale et application augmentée. À durée et corpus égaux, répartir les dossiers entre lecteurs comparables. Équilibrer la difficulté et l’ordre. Un lecteur ne voit le même dossier que dans une seule condition. Disposer d’une version figée du logiciel initial pour la comparaison.
4. Avant révélation, enregistrer zéro à trois pistes, avec sources, action possible, prédictions et décision susceptible de changer. Geler les propositions. Deux évaluateurs qui ignorent la condition de production examinent séparément nouveauté au moment étudié, fondement, faisabilité et pouvoir de distinction. Conserver les désaccords et les arbitrages.
5. Ouvrir les pièces réservées. Distinguer « utile et confirmée », « utile pour écarter une branche », « déjà traitée », « sans fondement », « sans effet discriminant » et « impossible à vérifier ». Une vérification négative qui tranche une question peut être utile. Une concordance fortuite avec la solution ne suffit pas.
6. Mesurer en priorité la proportion de dossiers comportant au moins une piste nouvelle, sourcée, réalisable et utile parmi les trois premières. Publier effectifs, résultats inconnus, temps analyste, temps de vérification, fausses alertes par dossier, abstentions justifiées et coût informatique. Comparer les résultats à dossier comparable et indiquer les limites d’un petit échantillon. Ne pas présenter cette mesure comme un taux de résolution de crimes.

### Tests anti-contamination

Insérer des marqueurs de test dans les pièces réservées. Capturer les requêtes des fournisseurs factices et vérifier leur absence avant révélation. Rejouer un exercice avec une seule variable modifiée, par exemple le décalage d’horloge, et vérifier que le logiciel change de conclusion quand il le doit. Ajouter des cas sans anomalie à chaque extension. Toute recommandation qui invente une source ou une action déjà effectuée échoue à la recette.

## Conditions de livraison du complément

- Chaque extension activée peut être utilisée depuis l’interface et une API sous contrôle de droits. Il est possible de la désactiver pour les comparaisons de X06.
- Les exemples automatisés emploient les vrais moteurs, des services de test pour les fournisseurs IA et une base isolée. Les réponses et le corrigé ne figurent pas dans les pièces analysées.
- Les scénarios positifs, négatifs, ambigus et révisés sont testés. Un redémarrage conserve les réponses, objections et décisions. Un nouvel import identique ne crée pas de deuxième alerte.
- Afficher la couverture annexe X01–X06 séparément des 260 opérations historiques. Rapporter les tests effectivement lancés, les familles d’erreurs, les points non vérifiés et les dépendances manquantes.
- La première démonstration attendue fait apparaître le cinquième objet sans résultat dans le rapport disponible, ramène l’analyste à la demande initiale, puis résout la lacune à l’arrivée de l’annexe sans réécrire la décision passée.

## Repères documentaires

Le principe de réexaminer les actions laissées sans suite est décrit dans le guide du National Institute of Justice, page imprimée 18. Le chapitre 5 du référentiel britannique MIRSAP est utile pour la gestion des actions. Les six extensions et leurs critères sont des propositions de conception, sans validation institutionnelle.

- [National Institute of Justice, National Best Practices for Implementing and Sustaining a Cold Case Investigation Unit](https://www.ojp.gov/pdffiles1/nij/252016.pdf#page=32)
- [NPCC, Major Incident Room Standardised Administrative Procedures, chapitre 5](https://library.college.police.uk/docs/NPCC/MIRSAP_V1_Nov_2021.pdf#page=42)
