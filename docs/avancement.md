# Avancement

Reprise : `scripts/pg.sh start && .venv/bin/python -m pytest -n 4 && .venv/bin/python -m scripts.conformite --strict`

## État au 01/01/2027, 17 h
- **Serveur** : 52 modules, 260 opérations, 16 rôles, file durable, exports, sauvegarde, effacement.
- **Interface** : 17 écrans, essais de navigateur dans `frontend/e2e` (Brumes, tous les écrans, pistes, gestes rares).
- **Complément V1.1** : X01 à X05 et « Pistes à vérifier » faits et testés ; X06 (évaluation à l'aveugle) en cours. Suivi dans `docs/extensions-v1-1.json`.
- **Premier audit indépendant** : 4 critiques, 20 majeurs, 14 mineurs, corrigés avec tests. Second audit en cours.
- **Installation neuve essayée** : dépôt cloné, `make setup` en 30 s, compte, démonstration, sauvegarde vérifiée, arrêt, redémarrage avec travail conservé.

## Reste
1. Terminer X06 et corriger ce que trouve le second audit.
2. Toute la suite, matrice stricte, tous les essais de navigateur, mesures au calme.
3. Accord du propriétaire avant tout dépôt GitHub public.

## Non vérifié
Docker (absent du poste), fournisseur d'IA réel (aucun configuré), efficacité sur des enquêtes réelles.
