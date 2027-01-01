## 4. Architecture à construire

### Choix par défaut pour un projet vierge

Construire une application web locale, utilisable sur un poste Linux, avec services séparés en conteneurs. Prévoir un déploiement privé ultérieur sans l’effectuer. Privilégier la simplicité opérationnelle. Le serveur sert l’interface et l’API derrière une seule origine. Exposer uniquement l’adresse de boucle locale en configuration initiale. Un dépôt existant peut conserver une technologie équivalente si les mêmes contrats, transactions, tests et garanties d’accès sont démontrés.

- Interface React, TypeScript strict et Vite. Client généré depuis OpenAPI, cache de requêtes invalidable, formulaires typés et flux d’événements SSE avec reprise. Utiliser PDF.js ou équivalent pour la page exacte, un composant de graphe adapté aux données volumineuses et Three.js pour les scènes en trois dimensions. Polices et ressources locales.
- API Python, FastAPI, Pydantic, SQLAlchemy et Alembic. Séparer logique métier, persistance, services applicatifs, contrats HTTP et adaptateurs techniques. Les calculs reçoivent des structures typées et produisent des résultats reproductibles hors interface.
- PostgreSQL pour les données relationnelles, la recherche plein texte initiale, les liens de dépendance, la file durable et la publication transactionnelle d’événements. Un graphe relationnel indexé suffit au départ. Éviter d’imposer un second moteur uniquement pour dessiner des nœuds. Ajouter la recherche vectorielle locale facultative si elle apporte un bénéfice mesuré, toujours avec les mêmes restrictions d’accès.
- Stockage de fichiers privé par dossier avec identifiants opaques, hors répertoire web et hors Git. Conserver les octets reçus en lecture seule pour les traitements. Les index, miniatures, transcriptions, rendus et traductions sont des dérivés régénérables.
- Travailleurs Python séparés pour orchestration, opérations CPU et inférences. Deux travailleurs capables de se chevaucher dès le profil de démonstration. Tâches média en processus isolé avec quotas de mémoire, temps et espace disque. Un blocage OCR ne doit pas immobiliser la validation d’un texte.
- Extraction PDF native avec représentation par page et coordonnées, OCR local optionnel via Tesseract avec langues française et anglaise, images via bibliothèque maintenue, inspection audio/vidéo via FFprobe et FFmpeg isolés. Détecter chaque capacité au démarrage. Contrôler les licences des bibliothèques et documenter les dépendances système.
- Docker Compose, fichiers de verrouillage, `.env.example` sans secret, point de santé par service et migrations explicites. Fournir des commandes documentées `make setup`, `make up`, `make demo`, `make test`, `make test-e2e`, `make verify`, `make backup`, `make restore-check` et leurs équivalents sans Make. `make demo` ne charge que le lot initial. `make verify` ne doit pas masquer les modules absents.
- Profil léger avec deux tâches simultanées et OCR limité, profil standard avec quatre, réglage par catégorie de ressource et par dossier. Une limite plus basse du fournisseur doit prévaloir. Aucune hypothèse de GPU ni de clé payante pour installer et tester.

### Organisation indicative

```text
backend/
  domain/             # objets, politiques et invariants
  api/                # contrats publics, droits, SSE
  storage/            # dépôts SQL et fichiers privés
  documents/          # import, OCR, index et localisateurs
  analysis/           # temps, espace, textes, traces et scénarios
  agents/             # rôles, contexte, outils, fournisseurs, validations
  jobs/               # planification, baux, reprises et événements
  reports/            # documents, expurgation et sauvegardes
  migrations/
frontend/src/
  app/  components/  features/  api/  accessibility/
spec/                 # référentiel versionné et lisible par machine
fixtures/             # données fictives uniquement, lots séparés
tests/
  unit/  integration/  contracts/  e2e/  agents/  performance/
docs/
  installation.md  exploitation.md  methodologie.md  securite.md
  avancement.md  decisions.md  risques.md  couverture.json
```

### Règles d’identité et de version

Conserver un identifiant interne global opaque, un identifiant de dossier et un code humain stable. Les codes S001 et H01 de deux affaires ne sont pas interchangeables. Les préfixes ne limitent pas le volume. Une contrainte d’unicité couvre le dossier, la catégorie et le code. Les identifiants affichés ne sont ni secrets ni jetons d’accès.

- Les droits portent sur un espace, un dossier, une pièce ou un sous-ensemble explicitement alloué. Une requête, un index, un graphe ou une tâche ne reçoit jamais implicitement tous les dossiers.
- Distinguer heure des faits, date de rédaction, moment où une information a été connue, instant d’import et instant de modification. Conserver les heures système en UTC et le texte d’origine, le fuseau et l’incertitude des événements. Prévoir années seules, périodes, dates approximatives et horaires locaux ambigus.
- Les objets citables ont une identité logique et des révisions immuables. Toute correction produit une révision liée à la précédente avec auteur, origine, motif et date. La dernière version approuvée ne gomme pas l’ancienne. Les fichiers sources modifiés reçoivent une nouvelle référence S liée à la précédente.
- Distinguer trois niveaux pour les fichiers. Une acquisition documente une remise, un contenu correspond aux octets reçus et une version S décrit la pièce citable. Un import rejoué avec la même clé de requête est idempotent. Une nouvelle remise des mêmes octets peut être enregistrée sans créer une nouvelle origine informative.
- Un compteur de révision analytique change lorsque des données pertinentes sont publiées, corrigées ou retirées. Les battements de cœur, états d’affichage ou propositions de travailleurs ne le font pas avancer. Comparer les versions exactes des dépendances avant promotion, y compris les résultats qui dépendent d’une recherche ou d’une absence.
- Pour chaque action acceptée, produire une décision J et un événement durable dans la même transaction. Une nouvelle décision peut inverser une précédente. Les politiques de conservation ou d’effacement autorisé s’appliquent aux données et à leurs dérivés. Ne pas promettre une inaltérabilité absolue.

## 5. Modèle de données minimal

Écrire des migrations, des contraintes et des tests de relations. Les noms techniques peuvent varier. Utiliser des champs relationnels pour les références, les droits et les critères de recherche. Réserver les structures JSON versionnées aux paramètres et résultats spécialisés validés. Éviter un unique champ libre par module.

| Objet | Éléments à persister |
|---|---|
| Dossier, membre, mandat | Pseudonyme, question, actes, langue, juridiction déclarée, responsable, rôle, accès, date d’arrêt documentaire, politiques de traitement, révision. |
| Acquisition, fichier, S | Provenance, détenteur déclaré, date, droits, contenu, empreinte SHA-256, taille, format détecté, dérivé de, version précédente, restrictions et état de quarantaine. |
| Unité, extrait, localisateur | Version S, page PDF et cote interne, segment ou ligne, texte exact, position, coordonnées de capture, moteur, qualité, langue, durée, type de support, version de transcription. |
| G et dépendances | Famille d’origine, membre au niveau du passage, origine commune certaine ou possible, parent, nature du lien, date de transmission et justification. |
| A | Assertion atomique, sujet, action, objet, lieu, temps, polarité, modalité, locuteur, question adjacente, extrait, nature, statut documentaire, interprétations concurrentes. |
| Entités et mentions | Personne pseudonymisée, lieu, objet, appareil, alias, intervalle de validité, mention dans la source, fusion ou scission réversible, ambiguïté documentée. |
| E et horloges | Événement, acteurs, actions, lieu, bornes, convention d’inclusion, fuseau, valeur brute, décalage, incertitude et groupe d’erreur commun. Contraintes entre événements. |
| Entretiens et D | Séquence, tour de parole, exposition à un détail, conditions, versions, deux assertions ou plus, classe d’écart, motif, autre explication, résolution et test. |
| Scènes et médias | Niveau, coordonnées et unités, origine, orientation, zones, obstacle, état par période, point de vue, transformation, support d’origine, séquence, paramètres et sortie d’essai. |
| Prélèvements et écrits | Objets, faces, fragments, codes de scellés, transferts, examens demandés et réalisés, avis et annexes. Versions de texte, passages, corpus comparatifs et transformations. |
| H, confrontation et variante | Question, rivale, relation logique, prérequis, étapes, objections, observations discriminantes, dépendances, explication alternative, hypothèses de calcul, état. |
| T et prédiction | Question résoluble, critère de lecture, sens de chaque issue, effets prévus, date du gel, périmètre aveugle, état d’exposition, urgence, faisabilité, retour et motif. |
| J et conclusion | Objet, état précédent et nouvel état, motif, auteur, repères, réserves, décision, dépendances, statut de réexamen, date et conditions de réouverture. |
| Exécution et proposition | Plan, tâches, dépendances, affectation, lot autorisé, révisions, configuration de rôle, fournisseur, consommation, événements, essais, sortie brute restreinte si nécessaire, sortie validée et arbitrage. |
| Module et opération | Version du guide, identifiant Mnn.k, applicabilité, état, responsable, références vérifiables des sorties, motif de blocage ou de non-applicabilité et état de revue. |

### Invariants et états distincts

1. **Opération de méthode.** À traiter, en cours, partielle, en attente, réalisée, sans objet ou à réexaminer. « Réalisée » exige une sortie vérifiable. « Sans objet » exige une raison. Le statut de développement du logiciel est suivi ailleurs.
2. **Proposition d’agent.** Brouillon, en validation technique, invalide, à examiner, approuvée par un humain, rejetée, remplacée ou périmée. L’approbation signifie que le document de travail a été contrôlé. Elle ne transforme pas le récit cité en vérité établie.
3. **Nature de l’information.** Observation, déclaration, question, récit indirect, expertise, calcul, déduction, spéculation ou autre. Conserver les marqueurs [Pièce], [Calcul], [Déduction], [Spéculation] et [Non vérifié] dans les bilans. Une référence introuvable bloque l’étiquette [Pièce].
4. **Hypothèse.** Ouverte, en examen, fragilisée, écartée sous condition, à réexaminer ou indéterminée. Toute mise à l’écart conserve la condition indispensable et le déclencheur de reprise.
5. **Matrice.** Appui relatif, compatible, tension, réfutation conditionnelle ou indéterminé. Représenter la comparaison orientée H face à sa rivale pour une assertion ou famille. Exiger une explication comparative. Aucun total de points.
6. **Écart.** Incompatibilité textuelle, divergence, écart apparent, omission, ambiguïté ou indéterminé. Pour déclarer une incompatibilité stricte, vérifier explicitement les référents, l’instant, le lieu, l’objet, la polarité et le sens des termes.
7. **Couverture.** Attendu, reçu, indexé, examiné en contexte et vérifié sur le support. Les plages se dédupliquent par union. Distinguer les opérations humaines et automatisées. Séparer pages, lignes, images, secondes et pièces. Un total inconnu n’est pas un zéro. Le pourcentage de couverture ne mesure ni la vérité ni la probabilité de résolution.

## 6. Chaîne documentaire et calculs

### Importer, rechercher et citer

- Prendre en charge au minimum TXT, Markdown, CSV, PDF texte ou scanné, images PNG et JPEG, DOCX et XLSX, WAV et MP4. Pour chaque famille, produire un affichage métier et un système de renvoi. Signaler les formats non reconnus et garder l’original accessible selon les droits. Les macros, scripts, liens et contenus actifs ne sont pas exécutés.
- Créer une mise en attente sécurisée, vérifier taille, type réel et limites de décompression. Écrire sur support temporaire, calculer une empreinte, finaliser atomiquement et réparer les dépôts interrompus. L’empreinte documente une égalité d’octets. Elle ne dit rien de la véracité des faits.
- Conserver les limites naturelles de chaque support. Pour une page, enregistrer numéro physique, page imprimée, rectangle ou polygone et rotation. Pour le texte, garder un intervalle [début, fin[ en points de code Unicode après une normalisation documentée et un lien au brut. Pour un tableur, classeur, feuille et cellules. Pour les médias, piste et intervalle en temps du flux, avec timebase d’origine. Pour une image, zone et orientation.
- Garder le texte natif, les différentes lectures OCR et les corrections distincts. Marquer les segments incertains. Une transcription corrigée ne réécrit pas les citations antérieures. Exiger une revue visuelle pour les heures, négations ou quantités déterminantes issues d’un OCR fragile.
- Recherche plein texte accentuée ou non, expressions exactes, variantes, personne, date, phase, type et statut. Les concordances floues et vectorielles sont des suggestions. Afficher l’extrait dans son contexte, ses pages voisines, le nombre de candidats et les filtres. Un résultat vide décrit uniquement le corpus effectivement accessible et indexé.
- Fournir un journal de recherche d’archives. L’utilisateur peut saisir ses requêtes, importer les réponses et notices et enregistrer les refus. Une consultation en ligne éventuelle est séparée du traitement local, sur sources publiques autorisées, après décision explicite et sans requêtes contenant automatiquement des données sensibles. Aucun robot de recherche n’est exigé pour la revue hors ligne.
- Une référence décisive doit être résolue côté serveur. Vérifier la révision S, le localisateur, le texte exact ou la zone affichable, l’accès et la fidélité à l’extrait. Le serveur calcule les citations à partir de la sélection quand il le peut. Une référence valide ne suffit pas à démontrer que l’interprétation du passage est correcte.

### Temps, contraintes et variantes

Implémenter des fonctions pures testées. Utiliser des secondes ou sous-unités entières, des rationnels ou des décimaux contrôlés, et convertir uniquement pour l’affichage. Ne jamais arrondir avant de décider de la compatibilité. Pour les durées, absence de maximum, borne inconnue et zéro sont trois valeurs différentes.

- Définir la correction comme référence moins affichage. Si l’appareil retarde, ajouter le retard à l’heure brute. Garder la convention dans la sortie. Une correction déjà appliquée dans un export ne doit pas être rejouée.
- Pour des bornes indépendantes et inclusives, départ [a,b], durée [u,v] et arrivée observée [c,d], l’intervalle d’arrivée réalisable est [max(a+u,c), min(b+v,d)]. L’intervalle de durée réalisable est [max(u,c−b), min(v,d−a)]. Si la borne basse dépasse la borne haute, chiffrer le déficit et identifier le sens du conflit. Si elles coïncident, vérifier l’inclusion de l’instant. Si la durée maximale est libre, n’imposer aucun plafond arbitraire.
- Produire un couple réalisable en cas de compatibilité et le contrôler sur les données initiales. Une heure commune n’est pas une preuve d’identité. Gérer les passages à minuit, heures locales ambiguës et changements saisonniers par variantes explicites. Une heure de calendrier impossible est à revoir.
- Pour les séries, représenter les contraintes de différence entre instants dans un graphe. Tester la cohérence globale par un algorithme approprié, par exemple la recherche de cycle négatif pour un réseau temporel simple. Identifier les contraintes en conflit et fournir une séquence témoin. N’appeler un conflit « minimal » que si cette propriété a été vérifiée.
- Une erreur de calibration commune est une variable partagée. Si deux lectures proviennent d’une même horloge à décalage constant, ce décalage s’annule dans la différence. Pour les corrélations, alternatives et trajectoires qui dépassent le modèle simple, utiliser un solveur explicite ou une énumération bornée avec statut « calcul partiel ». Une expiration de temps n’établit pas l’impossibilité.
- Chaque scénario sauvegarde son jeu de paramètres, les unités et sources de chaque valeur, la version de l’algorithme et un résultat reproductible. Fournir un curseur de sensibilité, le premier seuil de bascule et la comparaison avant/après. La part de variantes réalisables ne ressemble pas à une probabilité statistique.

### Reconstitutions spatiales et audiovisuelles

Fournir un éditeur de plan à l’échelle avec points, segments, obstacles, zones, passages, étages et états datés. Calibrer une image sur une distance documentée ou signaler une échelle indéterminée. Relier lieu, acteur codé et événement à un même instant de la frise. Autoriser des variantes sans transformer une hypothèse en fait. Distinguer les segments observés et supposés par traits et libellés accessibles.

Permettre une coupe 2D et une vue 3D du même modèle. Définir position et hauteur de l’œil, angle, cible, ouverture et obstacles. Calculer l’occultation géométrique par intersection de segments avec les volumes avant la cible. Une surface visible doit préciser l’échantillonnage et le dénominateur. Contrôler côté serveur les résultats décisifs par un noyau de calcul testé, indépendamment du rendu graphique. Comparer deux vues à caméra identique. Un rendu sans données photométriques reste illustratif. Ne pas fabriquer de lux, de décibels ou de probabilité de reconnaissance.

Pour les médias, présenter les pistes sur une même frise, indiquer les discontinuités et permettre de sélectionner les repères communs. Conserver les fichiers d’origine, la transformation et ses paramètres. Une illustration synthétique doit porter une mention persistante dans les exports. Aucune reconstruction générative ne devient une observation de la scène.

### Révision incrémentale

Indexer les liens orientés de provenance entre versions, assertions, événements, écarts, hypothèses, calculs, tests et conclusions. Distinguer les liens de soutien, contradiction, dérivation, dépendance de calcul et appartenance à une famille. Les relations de calcul doivent être acycliques. Les graphes de relations ordinaires peuvent contenir des cycles.

En cas d’ajout ou de correction, calculer les descendants touchés, y compris les résultats reposant sur une recherche antérieure et un périmètre qui vient de changer. Marquer « à réexaminer », produire les différences avant/après et relancer les calculs concernés avec des clés idempotentes. Conserver l’ancienne décision. Les travaux sans dépendance affectée restent disponibles. Les conclusions et exports dérivés d’une source retirée ou interdite doivent être bloqués ou expurgés jusqu’à revue.
