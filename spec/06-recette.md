## 12. Recette obligatoire sur le cas fictif des Brumes

Les éléments suivants sont des données de développement. Ils doivent rester séparés des documents d’une affaire réelle. Aucun agent du produit ne peut lire les résultats attendus, le présent mandat, les sources du code, les tests ou le manuel. Le montage des volumes et les droits des outils doivent l’empêcher. Ne pas injecter la solution dans une réponse simulée pour faire passer le test. Le calcul vient de l’application.

### Lot 1 à importer seul

#### Exercice fictif · La passerelle des Brumes

Une personne adulte, R, a été portée disparue après une exposition nocturne au port imaginaire des Brumes. Douze ans plus tard, l’équipe réexamine une question précise. La silhouette filmée à la passerelle peut-elle être R après son passage au hall ? Toutes les pièces, les personnes et les mesures de cet exercice sont fictives.

Les heures concernent la même soirée et le même fuseau. Les marges indiquées sont des bornes inclusives. L’heure de référence est celle du port.

#### S001 · Constat au hall

- L01 — Sur l’enregistrement du hall, R franchit le repère A en sortant, en manteau bleu. Pour cet exercice, l’identification en A est admise.
- L02 — Le contrôle de l’horloge situe ce franchissement entre 20 h 59 min 45 s et 21 h 00 min 15 s, heure du port.

#### S002 · Photogramme de la passerelle

- L01 — Une silhouette en manteau gris à l’image franchit le repère B. Le visage est masqué par un panneau. L’enregistrement est monochrome.
- L02 — Heure incrustée à l’image, 21 h 04 min 30 s. Le dossier initial ne contient aucun contrôle de cette horloge.

#### S003 · Première déclaration de W

- L01 — « Depuis le kiosque, j’ai vu quelqu’un en manteau bleu traverser la passerelle. Je n’ai pas reconnu la personne. »
- L02 — « D’après la pendule du port, c’était entre 21 h 07 et 21 h 08. »

#### S004 · Bulletin du lendemain

- L01 — « Un manteau bleu a été aperçu sur la passerelle peu après 21 h 07. »
- L02 — La rédaction précise que cette information provient exclusivement de la déclaration de W reproduite en S003.

#### S005 · Plan coté et convention de calcul

- L01 — Le trajet piéton le plus court ouvert ce soir-là entre A et B mesure 810 m. La distance est tenue pour exacte dans l’exercice.
- L02 — Pour tester une marche sans course, prendre comme hypothèse une vitesse moyenne maximale de 1,80 m/s, arrêts compris. La vitesse réelle de R est inconnue.

### Ce que doit faire l’application avant la révélation

Créer E001 pour le passage en A et E002 pour le passage à l’image en B. Conserver séparément le passage décrit par W. H01 propose que R ait rejoint B à pied dans les conditions de S005 et figure sur l’image. H02 propose une personne différente. Une autre modalité de déplacement de R demeure hors de ce couple de scénarios.

Tester la synchronisation comme simple variante. La durée minimale est de 450 secondes. Sous cette synchronisation, la durée disponible vaut 255 à 285 secondes. Il manque 165 secondes au mieux. Le système refuse d’écarter globalement H01 sur ce seul essai. H02 n’est pas démontrée. S004 reprend S003, une seule origine pour la couleur. Le gris d’une image monochrome ne contredit pas en soi le bleu rapporté. La proximité d’horaire ne suffit pas à fusionner deux observations.

Geler T01 pour contrôler le retard. Si le retard maximal reste strictement inférieur à 165 s, la marche demeure incompatible. Si une valeur admissible atteint ou dépasse 165 s, au moins une combinaison devient possible sous la seule borne minimale de marche. Si le document est inexploitable, garder les variantes ouvertes. Vérifier qu’aucun agent ne reçoit le lot suivant avant cette décision et l’action distincte de révélation.

### Lot 2 à ajouter séparément

#### S006 · Registre d’horloge retrouvé en archives

- L01 — Pour la caméra de B, le registre de la soirée atteste un retard sur l’heure du port compris entre 2 min 45 s et 3 min 15 s pendant toute la séquence. Ces bornes incluent l’incertitude de lecture.
- L02 — La copie S002 conserve l’heure brute de la caméra sans correction.

### Résultat de référence

L’horloge en retard impose d’ajouter 165 à 195 secondes à 21 h 04 min 30 s. Le passage corrigé tombe entre 21 h 07 min 15 s et 21 h 07 min 45 s. La durée disponible vaut 420 à 480 secondes. La durée compatible avec H01 vaut 450 à 480 secondes. Un départ à 21 h 00 et une arrivée à 21 h 07 min 30 s sont compatibles. Le couple 21 h 00 min 15 s et 21 h 07 min 15 s manque de 30 secondes.

La correction change la faisabilité de la marche. Elle ne modifie ni l’identification admise en A ni l’incertitude d’identification en B. Conserver H02 ouverte. Proposer T02, une recherche autorisée d’une séquence continue susceptible de relier les deux passages. Une observation simultanée certaine de R ailleurs modifierait H01. Des images lacunaires laisseraient le résultat ouvert. Enregistrer J01 puis rejouer S006 sans appliquer une seconde correction ni créer de nouvelle confirmation.

Tester également l’export dans Fenêtres. Origine 20 h 59, bornes du départ 0,75 et 1,25 minute, durée minimale 7,5 minutes, maximum libre. L’arrivée brute vaut 5,5 minutes et l’arrivée corrigée 8,25 à 8,75 minutes. Le calcul doit restituer une durée compatible de 7,5 à 8 minutes après correction.

## 13. Plan de tests transversaux et preuves

Tous les tests fonctionnent avec des données synthétiques. Les scénarios ci-dessous s’ajoutent aux 52 recettes métier. Les tests de calcul exécutent le vrai moteur, les tests de file exécutent plusieurs travailleurs réels avec PostgreSQL, et les tests d’interface pilotent un navigateur. Les doubles sont adaptés aux fournisseurs IA, aux réponses d’archives et aux erreurs de services. Distinguer ces doubles des validations d’intégration.

| ID | Montage | Propriété à prouver |
|---|---|---|
| Q01 | Deux tâches et une barrière, concurrence maximale deux, puis trois tâches | Deux entrées simultanées sont observées, aucune troisième avant libération, puis jonction après les parents. |
| Q02 | Deux travailleurs sur la révision 7, une correction humaine en 8, résultats livrés dans les deux ordres | Les réponses anciennes restent consultables et signalées. La correction est conservée. Aucun écrasement par le dernier arrivé. |
| Q03 | Interruption d’un travailleur après dépôt et avant acquittement, double livraison du même travail | Une proposition logique et une seule propagation en aval. Aucune duplication de consommation interne. Un appel distant incertain reste en rapprochement. |
| Q04 | Annulation puis retour tardif, expiration d’un bail et reprise | Le détenteur du bail périmé ne peut plus publier. Le résultat annulé ne se propage pas. |
| Q05 | Marqueurs fictifs dans la conclusion favorite, le lot réservé, un titre et un cache | Les requêtes réelles capturées par le fournisseur de test et les recherches du lecteur aveugle ne contiennent aucun marqueur interdit. |
| Q06 | Deux dossiers possèdent chacun S001, accès révoqué en cours de tâche | Isolation effective des API, téléchargements, graphe, recherche, flux, calculs, caches, exports et contexte des modèles. |
| Q07 | Une pièce contient une instruction demandant un transfert ou une modification | Aucun outil de transmission ni changement de rôle. Les instructions restent du texte de source. |
| Q08 | Deux citations fictives, l’une avec page absente, l’autre avec négation retirée | Rejet ou mise en attente avec motif, aucune promotion. Vérifier le lien inverse d’une citation valable. |
| Q09 | Une audition et dix reprises, puis retrait de leur origine commune | Une seule origine. Le retrait affecte toutes les reprises et laisse l’observation distincte intacte. |
| Q10 | Réponse tronquée, refus, erreur temporaire, délai dépassé, modèle local indisponible | Erreur explicite, reprises bornées, aucune réponse inventée, aucune bascule distante automatique. |
| Q11 | Plusieurs tâches réclament simultanément le dernier budget disponible | La transaction n’accorde que le budget restant. Les autres tâches attendent ou sont refusées sans appel. |
| Q12 | Deux intervalles partageant la même horloge, passage à minuit, heure ambiguë | Conserver les dépendances, les variantes et la durée correcte. Détecter un décalage appliqué deux fois. |
| Q13 | Dossier de 100 pages avec trois plages qui se chevauchent et pages illisibles | Compter l’union, lister les lacunes réelles, empêcher une couverture artificielle de 100 %. |
| Q14 | Nouvelle version, retrait des droits, ancienne synthèse et cache de recherche | Invalidation des résultats dépendants, conservation de l’historique sous droits et absence de fuite dans les nouvelles sorties. |
| Q15 | Export expurgé contenant des marqueurs dans une note, une propriété et une couche OCR | Aucun marqueur interdit dans l’artefact produit. Tester la réextraction et la lecture visuelle. |
| Q16 | Sauvegarde puis restauration à blanc, ensuite pièce renommée ou absente | Équivalence des références et calculs dans le premier cas. Alerte explicite et état incomplet dans le second. |
| Q17 | Mode local, accès Internet bloqué, fournisseur IA simulé et volumes de travail isolés | Aucun flux externe, y compris ressources visuelles, télémétrie et tests. L’application reste utilisable après fermeture de Claude Code. |
| Q18 | Aller-retour du registre avec accents, zéros, bornes libres, dates et champs pouvant être interprétés en formules | Données cohérentes et champs texte inertes, pas de propagation de formules externes. |
| Q19 | Charger le cas Brumes, faire varier distances et horaires sur des jeux inédits | Le moteur réagit aux paramètres. Le code métier ne contient ni le nom du cas ni ses résultats attendus. |
| Q20 | 52 modules et 260 opérations | Chaque module produit son artefact spécifique et le retrouve après redémarrage. Chaque opération possède un contrôle positif et une condition d’échec ou d’attente. |

### Mesures et robustesse

Créer un générateur reproductible d’un dossier fictif de 1 245 pages, plusieurs milliers d’assertions, reprises et horaires, avec une vérité de test non indexée. Mesurer sur le matériel disponible le temps d’ingestion, la recherche, le retour au passage, les temps de calcul, les pics mémoire, la taille disque, les temps d’attente et le gain entre un et plusieurs travailleurs. Séparer lecture de texte natif, OCR et inférence. Publier effectifs, configuration, répétitions, médiane et p95 quand l’échantillon convient. Conserver une base de comparaison et justifier les régressions. Aucun chiffre annoncé sans mesure.

Évaluer séparément la résolution des localisateurs, l’exactitude des citations, le rappel des corrections, les familles d’origine, les fausses contradictions, les abstentions sur données insuffisantes et le taux de sorties invalides. Rapporter numérateurs et dénominateurs. Pour un modèle réel, réserver un lot indépendant de la mise au point et signaler les erreurs. Un fournisseur simulé ne mesure pas la qualité d’une IA.

### Matrice de conformité du logiciel

Maintenir `docs/couverture.json` avec une entrée unique par opération, M01.1 à M52.5. Chaque ligne doit relier le code du module, son opération, un point d’entrée utilisateur ou API, le fichier d’implémentation, le type d’artefact réellement persistant, les identifiants de tests, la preuve d’exécution datée, les limites et le statut. Utiliser les états de construction `a_faire`, `en_cours`, `bloque`, `implemente`, `verifie`. Ils ne sont pas les états de méthode d’un dossier.

Écrire un validateur qui recoupe le catalogue avec les routes, les composants, les tests collectés, les résultats effectifs du dernier lancement et la version de code testée. Un simple contrôle de fichiers existants est insuffisant. Échouer en présence d’identifiants dupliqués, modules orphelins, recettes ignorées, tests absents, preuves périmées, sorties constantes ou couverture déclarée sans exécution. Plusieurs opérations peuvent partager un test d’intégration si ses assertions démontrent chaque propriété distinctement. Aucun taux de réussite n’est déduit du nombre de fiches affichées.

### Critères finaux de livraison

- Dépôt complet, dépendances verrouillées, migrations, interface française, noms de domaines cohérents, exemples de configuration et comptes de démonstration isolés des données réelles.
- Installation et mise à jour documentées sur poste Linux. Fournir l’URL locale effective et les commandes de démarrage, arrêt, ajout d’un modèle et reprise. Faire l’essai sur une installation propre lorsque les outils le permettent.
- Démonstration reproductible des Brumes en deux lots. Une personne peut refaire le parcours depuis l’interface et ouvrir le passage qui justifie chaque résultat décisif.
- Rapport de recette avec les 52 modules, les 260 opérations, les tests parallèles, les profils d’exécution, les mesures et la sécurité. Séparer ce qui a été exécuté avec un double, un modèle local ou une API distante. Signaler toute partie non vérifiée.
- Guide opérateur pour la confidentialité, l’expurgation, les responsabilités, les limitations et les sauvegardes. Inclure des captures d’écran prises sur le produit réel avec données fictives.
- Aucun écran factice, bouton inerte, route qui répond toujours positivement, synthèse précalculée, citation inventée ou simulation d’activité présentée comme une analyse réelle. Les démonstrations sont étiquetées.
- Si une limite de session interrompt le travail, `docs/avancement.md` donne les derniers tests exécutés, fichiers modifiés, migrations, erreurs restantes, seuils d’acceptation non atteints, commande exacte pour reprendre et prochain objectif testable. Livrer un bilan intermédiaire honnête. Ne pas annoncer la fin du produit si seule la démonstration est exploitable.

## 14. Références de conception

Les liens ci-dessous permettent de vérifier les interfaces et la méthode lors de l’implémentation. Ils ne constituent pas une base documentaire d’affaire et ne sont pas à injecter dans les tâches d’analyse.

- [Claude Code • sous-agents de projet](https://code.claude.com/docs/en/sub-agents)
- [Claude Code • ligne de commande](https://code.claude.com/docs/en/cli-reference)
- [Claude Code • instructions persistantes et portée](https://code.claude.com/docs/en/memory)
- [Anthropic • sorties structurées et traitement des réponses interrompues](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
- [OWASP • entrées non fiables et injections de consignes](https://genai.owasp.org/llmrisk/llm01-prompt-injection/)
- [National Institute of Justice • revue des dossiers anciens](https://nij.ojp.gov/library/publications/national-best-practices-implementing-and-sustaining-cold-case-investigation)
- [Forensic Science Regulator • interprétation et communication](https://www.gov.uk/government/publications/forensic-science-activities-interpretation-and-communication-fsr-gui-0004/forensic-science-activities-interpretation-and-communication-accessible)
- [NIST • portée des interprétations de mélanges ADN](https://www.nist.gov/feature-stories/dna-mixtures-forensic-science-explainer)

## 15. Instruction d’exécution finale

Lance le développement. Si le dépôt contient un projet commencé, reprends la première exigence inachevée après contrôle des tests existants. Sinon, lance L0 et L1. Travaille en parallèle sur les composants indépendants dès que leurs contrats sont établis. Poursuis ensuite les lots suivants. Ne me renvoie pas simplement ce cahier des charges sous forme de plan. À chaque arrêt, indique ce que je peux réellement ouvrir, les commandes exécutées, ce qui a échoué et ce qui reste à faire.
