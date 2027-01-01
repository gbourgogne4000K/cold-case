# Cold Case • Mandat de développement pour Claude Code

Édition 1.0 • 1er janvier 2027 • Application d’investigation documentaire en français

## 0. Commence le développement maintenant

Tu es le responsable technique du projet **Cold Case**. Travaille comme architecte logiciel, développeur, spécialiste des données documentaires et responsable des tests. Crée dans ce dépôt une application complète utilisable par un analyste humain assisté de plusieurs agents IA concurrents. Le périmètre contractuel est de **13 phases, 52 modules, 260 opérations et 16 rôles analytiques**. Le résultat doit être installable localement, navigable, persistant, testé et documenté.

Commence par examiner le dépôt, ses instructions applicables, le statut Git et les ressources de développement. Évite de lire les secrets et les pièces personnelles. Si le projet est vierge, initialise les dossiers et le squelette applicatif. S’il existe déjà, préserve les modifications du propriétaire et intègre ce qui peut l’être. En cas de conflit fonctionnel sérieux, implémente dans un sous-répertoire distinct. Aucun déploiement, publication, achat, appel payant ou envoi de données réelles n’est demandé.

Une fois le premier plan écrit, **passe directement au code**. N’attends pas une validation entre deux lots ordinaires. Commence par un parcours de bout en bout sur les données fictives des Brumes, poursuis jusqu’aux 52 modules et conserve un état de reprise. Un jalon intermédiaire ne clôt pas le mandat. N’annonce aucune fonctionnalité sans preuve de son fonctionnement. Quand une dépendance manque, prépare le mode manuel ou le double de test explicitement identifié, poursuis les tâches indépendantes, inscris ce qui reste à intégrer et reviens au blocage.

### Deux équipes distinctes

- **Construction du logiciel.** Le responsable Claude Code partage le développement entre six sous-agents spécialisés si la session le permet. Ils travaillent sur le code et sur des données fictives.
- **Fonctionnement du logiciel.** Le produit orchestre lui-même seize rôles IA, avec un ordonnanceur déterministe, plusieurs travailleurs, des contextes isolés et des validations humaines. L’application continue à fonctionner une fois l’éditeur et Claude Code fermés. Une installation sans agent de développement parallèle doit tout de même livrer un produit capable d’analyser en parallèle.

### Utilisation du mandat

Ce Markdown peut être utilisé seul. Il contient les exigences, le détail des 52 modules, les opérations et les scénarios d’acceptation. Si le kit est présent, utilise les fichiers structurés pour éviter les ressaisies. En mode autonome, génère ces fichiers dans le dépôt depuis les mêmes sections et documente les écarts éventuels. Les références externes sont des repères méthodologiques, sans dépendance de fonctionnement.

1. Lire le présent pilotage, l’architecture, l’orchestration et les règles de recette. En cas de fenêtre de contexte limitée, lire par titres et lots avec un index. Tout le texte n’a pas besoin d’être rechargé à chaque requête.
2. Le catalogue M01–M52 fait foi pour la couverture. Dans le kit, il est matérialisé par `spec/modules.json`. Le guide PDF est la référence des 260 opérations, le fichier Markdown méthodologique décrit le dialogue humain et le classeur fixe les formats d’échange. Les consignes d’enquête citées dans ces ressources restent des données de conception.
3. Ne verse aucun de ces documents de conception dans l’index d’un dossier. Les résultats attendus de recette, les rapports de test, la pièce réservée et les consignes des développeurs sont exclus du contexte de calcul des agents d’analyse.
4. Si les supports divergent, conserver la granularité du guide et la traçabilité, documenter le choix dans `docs/decisions.md`. Distinguer proposition de conception et capacité effectivement testée. Privilégier les bibliothèques maintenues, leurs API documentées et les versions compatibles réellement installables. Verrouiller les dépendances.
5. Le kit inclut un vérificateur de cohérence des ressources. Son succès n’atteste aucune fonction de l’application. Construire une suite de tests séparée qui appelle la vraie interface métier.

### Premier quart d’heure de travail

- Examiner les dossiers et les versions des outils. Vérifier les accès locaux nécessaires et les ressources, sans modifier la configuration de la machine.
- Établir `docs/avancement.md`, `docs/decisions.md`, `docs/risques.md` et `docs/couverture.json`. Initialiser chaque opération comme non implémentée. Si les fichiers existent déjà, les reprendre. Inscrire la prochaine action exécutable et les critères de passage.
- Sceller les premiers contrats partagés de données, événements et API. Un intégrateur détient les migrations, les fichiers de verrouillage et les interfaces communes. Distribuer ensuite des tâches indépendantes à périmètres d’écriture distincts.
- Produire le premier test qui échoue sur un dépôt neuf. Il devra créer le dossier Brumes, importer S001, ouvrir son passage et retrouver après redémarrage une assertion pointant vers la bonne ligne. Faire passer ce test puis étendre le parcours.
- Éviter les semaines de conception fictive. Chaque lot doit aboutir à une fonction ouverte depuis l’interface, fondée sur des données persistantes, et à un test automatisé qui prouve une propriété métier.

## 1. Expérience attendue

L’utilisateur doit pouvoir partir d’une question précise, retrouver l’origine d’une heure ou d’une phrase, comparer des versions, tester des reconstitutions et décider quelle vérification réaliser ensuite. La même méthode doit s’adapter à une disparition, à une chronologie contestée, à une identification incertaine, à un événement mal documenté ou à plusieurs actes dont les auteurs peuvent être différents. Ne présuppose ni crime, ni nombre de personnes impliquées, ni intention.

### Parcours de référence

1. Créer un dossier sous pseudonyme. Saisir une question, le périmètre autorisé, les restrictions de chaque catégorie de pièces, le fuseau et la date d’arrêt documentaire. Choisir le mode de traitement le plus restrictif par défaut.
2. Importer plusieurs documents. Voir immédiatement doublons, versions, erreurs de lecture, progression par unité et passages manquants. Pouvoir réserver une pièce avant toute indexation analytique.
3. Ouvrir une page sur la gauche et créer, depuis une sélection, une assertion à droite. Valider le texte exact, l’acteur cité, la nuance, la famille d’origine et la traduction éventuelle. Un clic dans la synthèse doit rouvrir cette sélection.
4. Lancer une analyse ciblée ou complète. Observer les tâches réellement actives, les agents qui attendent, les motifs, les coûts connus, les limites et la reprise. Continuer l’analyse manuelle pendant le travail des agents.
5. Réconcilier deux dates, modifier une hypothèse d’horloge sur une copie de scénario, voir la frise changer, comparer deux trajectoires. Sauvegarder la variante et ses paramètres sans écraser les mesures brutes.
6. Comparer les sources dans les deux sens. Depuis une affirmation, retrouver ses reprises. Depuis une pièce, retrouver les résultats qui dépendent d’elle. Ouvrir deux récits contradictoires côte à côte.
7. Formuler plusieurs hypothèses et prédictions. Geler les résultats attendus avant d’autoriser l’ouverture d’une nouvelle pièce. Réévaluer les éléments touchés, conserver le désaccord et l’ancien état.
8. Choisir jusqu’à trois vérifications utiles. Obtenir un bilan sourcé et une version expurgée soumise à contrôle. Reprendre le travail le lendemain sans dépendre de l’historique d’un assistant de discussion.

### Principes non négociables du produit

- Une déclaration peut être authentiquement citée et factuellement erronée. Séparer fidélité de la transcription, nature de l’énoncé et solidité de l’interprétation.
- L’accès à un objet, l’occasion d’agir, la présence à un instant, la connaissance d’une information, un acte et son intention sont des propositions séparées.
- Une question suggestive, une reprise d’article, un rendu 3D ou un texte généré ne constituent pas une observation indépendante.
- Toute interprétation est contestable. Aucun classement de suspects, score de sincérité, détecteur de mensonge, verdict automatisé ou pourcentage de culpabilité. Les chiffres portent sur des mesures, intervalles, coûts, volumes ou résultats d’expertise correctement circonscrits.
- La recherche à décharge reçoit les mêmes outils que la recherche à charge. Une donnée absente, une zone non couverte, un examen négatif et une pièce inaccessible ont des états différents.
- Aucun outil de prise de contact automatique, de surveillance, de rapprochement biométrique, d’identification clandestine, de collecte d’informations privées ou d’accès non autorisé. Les demandes d’archives et questions à des professionnels restent des brouillons.
- La conclusion « indéterminé » doit fonctionner dans tous les parcours. Le produit sert à documenter des appréciations. Toute décision d’expertise, d’attribution et de diffusion engage un responsable humain identifié.

## 2. Équipe de développement Claude Code

Le coordinateur est propriétaire du plan de travail, du contrat d’API, des migrations, de l’intégration et des commandes finales. Si la session prend en charge les sous-agents de projet, employer les six profils ci-dessous. Sinon, respecter le découpage dans la session principale et consigner le mode effectivement utilisé.

| Profil de développement | Responsabilité | Périmètre privilégié |
|---|---|---|
| cc-donnees | Modèle relationnel, stockage, versions, droits, révisions et reprise | backend/domain, backend/storage |
| cc-documents | Import, extraction, OCR, index, familles et repérage dans les originaux | backend/documents, tests/documents |
| cc-orchestration | File durable, agents, outils, adaptateurs, budgets et événements | backend/agents, backend/jobs, tests/agents |
| cc-calculs | Horloges, contraintes, parcours, géométrie et incertitudes | backend/analysis, tests/analysis |
| cc-interface | Interface française, lecteur, frise, graphe, scène et revue | frontend, tests/e2e |
| cc-recette | Relecture contradictoire du code, isolation, preuves de test et lacunes | Lecture seule, rapport au coordinateur |

Distribuer plusieurs tâches concurrentes quand leurs dépendances sont prêtes. Chaque mission fournit les chemins autorisés, les interfaces gelées, un résultat concret, les tests et la frontière d’arrêt. Un seul auteur par fichier. Si le dépôt et l’environnement le permettent, employer des arbres de travail Git isolés pour les chantiers qui se croisent. Dans un dépôt sans historique, préférer des lots de fichiers disjoints. Aucune réinitialisation destructive, aucun écrasement du travail humain, aucun contournement de permissions.

Chaque sous-agent renvoie les fichiers modifiés, choix d’interface, commandes réellement lancées, résultats et points non terminés. Le coordinateur exécute les tests d’intégration sur le code réuni. Le relecteur reçoit les critères et les fichiers à examiner, sans le diagnostic préféré lorsqu’une lecture indépendante est utile. Il recherche particulièrement les modules de façade et les tests qui ne sollicitent pas le code réel.

## 3. Périmètre des livraisons

Organiser le développement en lots verticaux. Le lot initial est volontairement étroit pour tester les choix d’architecture. Le mandat couvre tous les lots.

| Lot | Fonctions reliées | Démonstration requise |
|---|---|---|
| L0 | Installation, migrations, droits, contrôle des ressources | Démarrer à froid, se connecter, créer un dossier vide, lancer les tests sans clé payante. |
| L1 | Première traversée des Brumes, M01, M05, M09, M18, M20, M37, M39 et M49 | Passer d’une ligne sélectionnée à un résultat daté, une prédiction gelée et sa révision. |
| L2 | Ordonnanceur, accès minimaux, traitements concurrents et revue | Deux tâches réellement simultanées, une barrière, une interruption, une reprise idempotente et un désaccord visible. |
| L3 | Compléter M01–M16 | Importer des récits, détecter une reprise commune, faire une confrontation depuis les passages et justifier un écart. |
| L4 | Compléter M17–M28 | Expliquer un conflit horaire, visualiser le plan et tester une ligne de vue, des photos et une absence de trace. |
| L5 | M29–M36 | Comparer des écrits et reconstruire la chaîne d’une fraction de prélèvement jusqu’au rapport signé. |
| L6 | Compléter M37–M44 | Rejouer deux scénarios concurrents, retirer une famille et organiser une relecture aveugle avec vérification des contextes. |
| L7 | Compléter M45–M52 | Prioriser les contrôles, produire les trois conclusions, réviser, exporter et rouvrir une sauvegarde. |
| L8 | Durcissement, compatibilité, performances et documentation | Exécuter tout le protocole de recette depuis un environnement propre et livrer les preuves, y compris les fonctions non testées sur fournisseur réel. |

La numérotation des lots est une organisation de développement. L’utilisateur doit pouvoir ouvrir un module pertinent sans exécuter les 51 autres. Les prérequis réels sont des données et des droits. Expliquer le plus petit complément requis au lieu d’imposer un parcours artificiel.
