# Avancement

## 01/01/2027, ouverture du chantier
- Socle posé : PostgreSQL privé (socket Unix, sans mot de passe), schéma versionné, droits, citations vérifiées par le serveur, réserve et révélation, cadre des modules, M09.
- Organisation : les six profils du kit sont employés à raison de deux à la fois. Le poste a 14 Go de mémoire et a déjà planté avec six agents.
- Prochaine étape : moteurs de calcul et chaîne documentaire (chantiers cc-calculs et cc-documents).

Reprise : `scripts/pg.sh start && .venv/bin/python -m pytest -n 4 && .venv/bin/python -m scripts.conformite`
