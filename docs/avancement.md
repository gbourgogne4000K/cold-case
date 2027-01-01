# Avancement

Reprise : `scripts/pg.sh start && .venv/bin/python -m pytest -n 4 && .venv/bin/python -m scripts.conformite --strict`

## Pour une autre session
- Application : `.venv/bin/python -m backend.cli serveur`, puis http://127.0.0.1:8730. Vérifier d'abord qu'elle ne tourne pas déjà. Après un changement du serveur, la redémarrer.
- **Dossiers du propriétaire : réels, dans `var/donnees` et la base `coldcase`.** Ne pas y créer de dossier, ne pas les lire sans sa demande, ne jamais les mettre dans Git. Les essais vont dans les bases jetables des tests.
- Claude est le fournisseur `claude_code` : `backend/agents/fournisseurs/claude_code.py`, notice dans `backend/agents/LISEZ-MOI.md`.
- Regarder `git status` et `git log` avant de modifier : plusieurs chantiers peuvent être ouverts en même temps.
- Dépôt public, créé avec l'accord du propriétaire le 01/01/2027 : https://github.com/gbourgogne4000K/cold-case. Avant chaque envoi : ni secret, ni nom, ni pièce réelle dans ce qui part.

## État au 01/01/2027, 19 h
- **Serveur** : 52 modules, 260 opérations, 16 rôles, file durable, exports, sauvegarde, effacement. Toute la suite passe, matrice stricte sans problème.
- **Interface** : 19 parcours de navigateur sur 19.
- **Claude par Claude Code**, avec l'abonnement du poste : branché. Essai réel sur les Brumes avec R02, R03 et R04.
- **Complément V1.1** : X01 à X06 faits côté serveur.
- **Deux audits indépendants** : tous les constats traités, avec tests.
- **Commandes `/preparer`, `/etudier`, `/continuer`** : les deux premières essayées sur le vol de la Joconde, six pièces, puis précisées.
- **Mesures** : `docs/mesures.json`, 1 245 pages, retour à un passage en 4 ms, recherche d'un mot rare en 24 ms.

## Reste
1. Écran de X06. `fixtures/evaluation/corriges` contient les solutions et se trouve dans le dépôt public : pour une vraie évaluation à l'aveugle, faire écrire d'autres cas.
2. Essayer les 13 autres rôles avec le vrai Claude, puis `/continuer` et la double lecture par sous-agents.
3. Licence du dépôt, à choisir par le propriétaire.

## Non vérifié
Docker (absent du poste), API Anthropic directe et modèle local réels, efficacité sur des enquêtes réelles.
