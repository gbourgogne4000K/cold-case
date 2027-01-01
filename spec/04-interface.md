## 8. Interface et commandes métier

### Direction visuelle

Interface française sobre, adaptée à une journée de lecture. Encre bleu nuit, fonds clairs, vert canard pour les éléments contrôlés, rouille pour les écarts et ambre pour les points à revoir. Une icône et un libellé accompagnent la couleur. Préserver une densité utile, des tableaux filtrables, une typographie de lecture et des espaces cohérents. Éviter les écrans de marketing, les visuels criminels sensationnalistes et les animations qui retardent les actions.

Sur ordinateur, navigation repliable à gauche, surface d’analyse centrale et volet de preuve à droite. En haut, dossier, question, révision, traitement local ou distant et indicateur d’activité. Au clavier, pouvoir ouvrir une recherche, passer au passage suivant, créer une assertion et revenir à la vue précédente. Sur petit écran, conserver les fonctions de consultation et revue par panneaux successifs. Les commandes destructrices exigent une confirmation explicite. Pas de contenus personnels dans les URL, notifications ou titres de fenêtres.

### Écrans à relier réellement

| Écran | Comportement observable |
|---|---|
| Accueil des dossiers | Création, reprise, mode de confidentialité, dernières décisions, capacité installée et démonstration isolée. |
| Tableau de bord | Couverture par support, tâches actives, contrôles en attente, branches fragiles et prochaine action. Cliquer sur un indicateur applique le filtre correspondant. |
| Méthode | Treize phases dépliables, recherche parmi 52 modules, cinq opérations par module, entrées disponibles, lacunes, déclencheur et résultat. Chaque état possède son motif. |
| Bibliothèque | Import par lot, doublons, versions, OCR en attente, cotes, pièces réservées et accès aux passages en contexte. |
| Lecteur et assertions | Page ou média, sélection localisée, extrait et traduction, réserves, famille, décision et navigation bidirectionnelle. |
| Auditions et écarts | Deux passages synchronisés par thème, ordre des questions, corrections, référent, exposition et éléments susceptibles de résoudre l’écart. |
| Chronologie | Pistes par acteur, appareil et lieu. Barres d’incertitude, zoom, affichage brut ou corrigé, calculs, dépendances communes et variantes sans écrasement. |
| Graphe | Nœuds de types différents, liens orientés, provenance accessible, sous-graphe par question, profondeur limitée et vue tabulaire équivalente. Pas de mise en avant d’un individu par nombre de connexions. |
| Reconstitution | Plan 2D et volume 3D synchronisés, états successifs, éléments mesurés ou supposés, lignes de vue, parcours, conditions et export annoté. |
| Médias et écrits | Comparaison de vues, pellicules, séquences, spectre des horaires et corpus de textes avec paramètres de comparaison et contrôles négatifs. |
| Matière et expertises | Inventaire des objets, fractions et rapports avec arborescence des cotes, zones examinées, historique des manipulations et limites. |
| Hypothèses | Arbre par question et sous-actes, matrice des confrontations, rival choisi, avis contraires, retrait d’une famille et sensibilité des résultats. |
| Pistes et prédictions | Test, responsable, trois issues, ordre de priorité, gel daté, éventuelle révélation et suivi du résultat. |
| Centre des agents | Graphe d’exécution, file active, accès effectivement fournis, états et limites, reprise ciblée et propositions à arbitrer. |
| Journal et rapports | Différences entre révisions, versions historiques, synthèse des trois conclusions, contrôles, export et état de reprise. |
| Administration | Utilisateurs, permissions, modèles, capacités de calcul, plafonds, conservation, sauvegardes et tests de restauration. |

Prévoir des états vides utiles, erreurs lisibles, reprise après déconnexion, indicateurs de chargement honnêtes, annulation et conservation des filtres. Un module indisponible doit annoncer précisément la capacité absente. Les graphiques disposent d’un équivalent textuel ou tabulaire exportable. Vérifier la navigation au clavier, le contraste, le zoom et la lecture à 1 280 et 1 920 pixels de largeur.

### Palette de commandes métier

Créer une palette dans l’application et des boutons qui appellent les mêmes services. Ces commandes sont internes au logiciel et distinctes des commandes de l’éditeur. Pour chaque lancement, proposer un aperçu du plan, le périmètre, le nombre de tâches, les opérations adaptées, les droits et les coûts connus. Les contrôles courants autorisés peuvent ensuite s’exécuter sans demander confirmation à chaque tâche.

| Commande | Effet attendu |
|---|---|
| /OUVRIR | M01 à M05, cadrer, inventorier et préparer les premiers lots. |
| /LOT | M05 à M12 sur un sous-ensemble précis, avec couverture incrémentale. |
| /EXPLORER | Premier cycle, de la question à deux branches utiles si elles existent, puis objection, test et état de reprise. |
| /AUDIT_COMPLET | Planifier les 52 modules, justifier les opérations sans objet et afficher les 260 statuts réels. |
| /CONFRONTER | M08, M09 et M13 à M16, avec sélection des extraits et hypothèses de résolution. |
| /HORLOGES | M17 à M20, recalage, propagation et seuil critique. |
| /RECONSTITUER | M17 à M26 et M38, parcours, états et perception, avec lacunes mesurables. |
| /TRACES | M25 à M28 et M33 à M36, examen technique et matériel documenté. |
| /ECRIT | M29 à M32, texte, corpus, fréquence et disponibilité de sources. |
| /HYPOTHESES | M37 à M40, scénarios, prédictions et matrice. |
| /GELER | M39, figer une version de prédiction après décision humaine, sans révéler la pièce. |
| /CONTRE | M41 à M44, rival, retrait des appuis, lecture distincte et contrôle des biais. |
| /PISTES | M45 à M48, priorités et brouillons non envoyés. |
| /NOUVEAU | M49 puis recalcul des dépendances touchées, comparaison de révisions et journalisation. |
| /BILAN | M50 à M52, constats, meilleure prochaine vérification, attribution, réserves et reprise. |
| /REGISTRE | Prévisualiser ou exporter les lignes correspondant au registre sélectionné. |
| /REPRISE et /SUIVANT | Restaurer l’état autorisé et aller au premier point ouvert sans relancer les travaux terminés. |
| /MODULE Mnn | Ouvrir un module particulier avec ses cinq opérations et ses seules dépendances utiles. |

### API et contrats

Exposer une API versionnée `/api/v1` documentée. Couvrir les familles de routes suivantes, avec une opération explicite par action sensible. Définir les schémas de requête, réponse, erreurs et événements. Les changements d’état passent par des requêtes d’écriture et des politiques serveur. Le client ne compose pas de SQL et ne choisit pas les droits de son rôle.

```text
/cases                                      /cases/{case}/members
/cases/{case}/sources                       /cases/{case}/imports
/cases/{case}/sources/{source}/spans        /cases/{case}/coverage
/cases/{case}/search                        /cases/{case}/assertions
/cases/{case}/entities                      /cases/{case}/interviews
/cases/{case}/discrepancies                 /cases/{case}/timeline
/cases/{case}/time-solves                   /cases/{case}/scenes
/cases/{case}/media                         /cases/{case}/exhibits
/cases/{case}/corpora                       /cases/{case}/graph
/cases/{case}/hypotheses                    /cases/{case}/comparisons
/cases/{case}/tests/{test}/freeze           /cases/{case}/holds/{hold}/release
/cases/{case}/modules/{module}              /cases/{case}/operations
/cases/{case}/plans                         /cases/{case}/runs
/cases/{case}/runs/{run}/events             /cases/{case}/runs/{run}/cancel
/cases/{case}/proposals/{proposal}/review   /cases/{case}/revisions
/cases/{case}/impacts                       /cases/{case}/reports
/cases/{case}/exports                       /cases/{case}/resume
```

Utiliser pagination stable, limites de volume, clés d’idempotence, contrôle optimiste de version et erreurs structurées avec identifiant de corrélation sans donnée privée. Une écriture concurrente conflictuelle présente une comparaison avant résolution. Une longue exécution retourne un identifiant consultable et un flux d’événements. Les flux, liens profonds et téléchargements revérifient l’autorisation. Contrôler aussi les traitements internes et les lots introduits via l’API sans passer par l’interface.

## 9. Confidentialité, administration et sécurité défensive

1. **Mode initial local.** Après installation des dépendances, démonstration et tâches locales doivent fonctionner réseau externe coupé. Désactiver télémétrie, ressources distantes, rapports d’erreur externes, mises à jour automatiques en cours d’analyse et CDN. Isoler les travailleurs de lecture des accès réseau non nécessaires.
2. **Authentification.** Initialiser un compte administrateur local sans mot de passe partagé ou codé en dur. Utiliser une bibliothèque maintenue d’authentification, des sessions adaptées, protections anti-CSRF et politiques d’origine strictes. Séparer administrateur technique, responsable du dossier, analyste, relecteur, consultation et compte de service. L’administration technique ne donne pas par défaut lecture des pièces.
3. **Moindre privilège.** Contrôle serveur par action et par dossier, politique de refus par défaut, tests de séparation des rôles et défense en profondeur au niveau des requêtes ou de PostgreSQL. Vérifier les permissions au lancement, en cours de tâche si elles changent, au chargement du résultat et à l’export. Purger les caches et suspendre les accès révoqués.
4. **Pièces réservées.** Stocker séparément les documents avant révélation. Aucun extrait, OCR analytique, index global, nom révélateur, cache, titre, miniature ni texte attendu ne doit apparaître dans les recherches ou le contexte d’un lecteur non autorisé. Un accès antérieur déjà connu rend la lecture informée. La révocation n’efface pas une exposition passée.
5. **Documents non fiables.** Considérer le texte récupéré comme des données. Rejeter les chemins sortant du stockage prévu, les liens actifs dangereux et les extractions hors quotas. Ne pas exécuter de macros, commandes contenues dans un document ni requêtes suggérées par les pièces. Nettoyer les rendus HTML et neutraliser les formules dans les exports textuels.
6. **Protection des données.** Séparer les identités réelles et les pseudonymes. Stocker les secrets hors code et journaux, recourir à des mécanismes de chiffrement éprouvés et documenter les prérequis réels de protection des volumes et sauvegardes. Aucun algorithme cryptographique maison. Présenter clairement ce que couvre l’installation et ce qui relève du poste hôte.
7. **Journal.** Conserver auteur, date, objet, action, résultat, référence de politique et identifiant de corrélation. Restreindre les traces de débogage. Les extraits de pièces, messages privés et jetons d’accès sont absents des journaux usuels. Protéger séparément les manifestes de contexte. Définir la rétention et l’effacement autorisé sans laisser des copies orphelines.
8. **Expurgation.** Générer une nouvelle représentation à partir d’une liste positive de champs autorisés. Éviter les caches visuels réversibles sur un texte intact. Contrôler contenu visible, calques, OCR, métadonnées, propriétés, commentaires, formules, liens, pièces jointes, originaux embarqués et noms de fichiers. Bloquer les éléments douteux. Un export expurgé est une proposition à relire.
9. **Interdossiers.** Par défaut, une affaire est isolée. Pour M44, créer un espace temporaire de comparaison exclusivement à partir des extraits explicitement autorisés par les responsables concernés. Aucun accès transversal automatique ni graphe global de personnes.
10. **Transmission.** Aucun envoi automatisé. Documenter les responsabilités de l’opérateur, les limites d’usage, les paramètres de conservation et les points nécessitant une validation juridique ou technique avant des dossiers réels. Ne pas déclarer une conformité juridique ou forensique sans audit compétent.

## 10. Import, export et continuité de travail

Pour le classeur historique, accepter les colonnes ci-dessous. Le modèle fourni emploie les en-têtes en ligne 7 et les données dès B8. Détecter les colonnes par nom et confirmer la correspondance. Les cellules calculées ne sont pas des preuves importées. Accepter le CSV ou TSV avec prévisualisation des types et unités. Traiter les formules déposées comme données non fiables, sans exécution. Ne pas perdre les zéros, les valeurs inconnues, les dates locales ou les accents.

```text
Accueil          synthèse calculée et code du dossier
Sources          S | G | référence | version | unité | attendu | indexé | examiné | vérifié | lacunes | périmètre
Assertions       A | S | repère | locuteur | extrait | énoncé | nature | statut | G
Chronologie      E | événement | lieu | au plus tôt | au plus tard | horloge | A | réserves
Écarts           D | A1 | A2 | type | motif | autre explication | T | état
Hypothèses       H | question | scénario | prérequis | observation attendue | réfutation | état
Confrontation    H | H rivale | A ou G | appréciation | justification | limite | T
Tests            T | H | contrôle | si positif | si négatif | si inexploitable | priorité | état | retour
Fenêtres         E | origine et variante | départ min | départ max | durée min | durée max | arrivée min | arrivée max
Journal          J | date | objet | avant | après | motif | conséquences | décision et auteur
```

- Pour Fenêtres, utiliser des minutes décimales continues depuis une origine civile explicitée. Accepter le mot « libre » uniquement pour une durée maximale sans plafond. Distinguer une borne inconnue. Convertir en durée interne sans arrondi décisionnel.
- Afficher les lignes invalides, conflits de code, pièces absentes et doublons. Offrir un aperçu, une confirmation d’intégration et un rapport de rapprochement. Importer d’abord dans une zone temporaire. Une ligne invalide ne doit pas produire de dépendances fantômes. Un nouvel import du même lot avec la même clé ne multiplie pas les données.
- Exporter un classeur neuf à dix onglets compatible avec le modèle, des tables ouvertes CSV ou TSV et une représentation JSON exhaustive versionnée. Générer les totaux depuis les données et le modèle officiel contrôlé, sans reprendre les macros ou formules importées. Signaler les données que le format historique ne sait pas représenter.
- Produire un rapport PDF lisible, une synthèse Markdown et un dossier de reprise. Pour chaque conclusion, inclure état, repères, réserves, meilleure objection, prochaine vérification et date. Séparer version interne et version expurgée. Un rapport obsolète doit être indiqué comme tel dans le logiciel.
- Prévoir une sauvegarde cohérente de la base, des fichiers originaux autorisés, configurations utiles sans secrets, paramètres et versions des modules. Fournir un manifeste avec tailles et empreintes. Vérifier la restauration d’abord dans un dossier ou une base vide. Tester les éléments manquants et l’absence de clés. Une sauvegarde de travail protégée et un export expurgé sont des fonctions distinctes.
