# Avancement

Reprise : `scripts/pg.sh start && .venv/bin/python -m pytest -n 4 && .venv/bin/python -m scripts.conformite --strict`

## Pour une autre session
- Application : `.venv/bin/python -m backend.cli serveur`, puis http://127.0.0.1:8730. Vérifier d'abord qu'elle ne tourne pas déjà. Après un changement du serveur, la redémarrer.
- **Dossiers du propriétaire : réels, dans `var/donnees` et la base `coldcase`.** Ne pas y créer de dossier, ne pas les lire sans sa demande, ne jamais les mettre dans Git. Les essais vont dans les bases jetables des tests.
- Claude est le fournisseur `claude_code` : `backend/agents/fournisseurs/claude_code.py`, notice dans `backend/agents/LISEZ-MOI.md`.
- Regarder `git status` et `git log` avant de modifier : plusieurs chantiers peuvent être ouverts en même temps.
- Dépôt public, créé avec l'accord du propriétaire le 01/01/2027 : https://github.com/gbourgogne4000K/cold-case. Avant chaque envoi : ni secret, ni nom, ni pièce réelle dans ce qui part.

## État au 01/01/2027, 18 h
- **Serveur** : 52 modules, 260 opérations, 16 rôles, file durable, exports, sauvegarde, effacement.
- **Claude par Claude Code**, avec l'abonnement du poste : branché et activé. Essai réel sur les Brumes : R02, R03 et R04, 63 propositions, 3 écartées. Les 13 autres rôles n'ont pas été essayés avec le vrai Claude.
- **Complément V1.1** : X01 à X06 faits côté serveur. X06 n'a pas encore d'écran.
- **Second audit** : `var/audit2/rapport.md`. Corrigés : C1, C2, C4, M1 à M4. Les autres constats sont en cours de correction (dont C3 : une archive de reprise avec exécutions d'agents ne se restaure pas).

## Reste
1. Finir les constats du second audit, puis redémarrer l'application.
2. Toute la suite, matrice stricte, tous les essais de navigateur, mesures au calme.
3. Écran de X06. `fixtures/evaluation/corriges` contient les solutions et se trouve dans le dépôt public : pour une vraie évaluation à l'aveugle, faire écrire d'autres cas.
4. Licence du dépôt, à choisir par le propriétaire.

## Non vérifié
Docker (absent du poste), API Anthropic directe et modèle local réels, efficacité sur des enquêtes réelles.
