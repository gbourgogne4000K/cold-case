# Avancement

Reprise : `scripts/pg.sh start && .venv/bin/python -m pytest -n 4 && .venv/bin/python -m scripts.conformite --strict`

## Pour une autre session
- Application : `.venv/bin/python -m backend.cli serveur`, puis http://127.0.0.1:8730. Vérifier d'abord qu'elle ne tourne pas déjà. Après un changement du serveur, la redémarrer.
- **Dossiers du propriétaire : réels, dans `var/donnees` et la base `coldcase`.** Ne pas y créer de dossier, ne pas les lire sans sa demande, ne jamais les mettre dans Git. Les essais vont dans les bases jetables des tests.
- Claude est le fournisseur `claude_code` : `backend/agents/fournisseurs/claude_code.py`, notice dans `backend/agents/LISEZ-MOI.md`.
- Regarder `git status` et `git log` avant de modifier : plusieurs chantiers peuvent être ouverts en même temps.
- Dépôt public, créé avec l'accord du propriétaire le 01/01/2027 : https://github.com/gbourgogne4000K/cold-case. Avant chaque envoi : ni secret, ni nom, ni pièce réelle dans ce qui part.

## État au 01/01/2027, 22 h
Les 18 modifications demandées après le premier essai réel sont faites, avec leurs tests sur des données inventées.
- **Noms** : un nom, un téléphone ou une adresse non traité bloque l'envoi d'un dossier réel. Le repérage laisse passer des noms, surtout sans majuscule : la relecture humaine reste nécessaire.
- **Rien n'est coupé en silence** : un registre long se répartit en quatre tâches au plus par rôle, le reste est nommé.
- **Comptes tenus par une IA** : écritures marquées « IA, non relu », aucun droit de décision.
- **Dépôts d'agents** : chaque rôle reçoit ce que ses opérations exigent ; seule la proposition fautive se corrige.
- **Étude enchaînée** : huit étapes, de la lecture à la synthèse, sur un espace provisoire. Pause à la limite de l'abonnement. Arrêt d'un filtre affiché sous son nom, jamais relancé d'office.
- **Relecture** : par fiche, conclusions d'abord, relevés simples acceptés ensemble. 5 000 propositions, page de cent en 0,03 s.
- **Conclusions** : citation par assertion, réserves qui suivent le calcul, couverture de onze sujets (extension X07), synthèse bloquée si un sujet est vide.
- **Images** : préparées et masquées à la main, choisies une par une. Essai réel réussi sur un croquis inventé.
- **Évaluation à l'aveugle** : écran complet.

## Reste
1. Étude complète avec le vrai Claude sur un dossier fictif de plus de 150 assertions : elle attend l'accord du propriétaire, parce qu'elle consomme son abonnement.
2. Seuls R02, R03, R04 et R08 ont tourné avec le vrai Claude. `/continuer`, la double lecture par sous-agents et la copie codée de `/etudier` n'ont pas été essayées avec lui.
3. Licence du dépôt, à choisir par le propriétaire.
4. Avant un dossier sensible : revue de sécurité, revue juridique, chiffrement du disque et des sauvegardes.

## Non vérifié
Docker (absent du poste), API Anthropic directe et modèle local réels, efficacité sur des enquêtes réelles.
