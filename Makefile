# Chaque cible affiche sa commande : elle peut être lancée sans Make.
PY = .venv/bin/python

setup:            ## installe les dépendances verrouillées et construit l'interface
	python3 -m venv .venv
	.venv/bin/pip install -q -r requirements.lock
	cd frontend && npm ci --no-audit --no-fund && npm run build
build:            ## reconstruit l'interface
	cd frontend && npm run build
up:               ## démarre base, travailleurs et application (Ctrl+C pour arrêter)
	$(PY) -m backend.cli serveur
down:             ## arrête la base privée
	scripts/pg.sh stop
demo:             ## dossier fictif, lot initial seul
	$(PY) -m backend.cli demo
test:             ## tests Python sur une vraie base
	$(PY) -m pytest -n 4 -m "not performance"
test-e2e:         ## parcours dans un navigateur
	cd frontend && npm run test:e2e
verify: test      ## matrice de conformité ; échoue s'il manque quoi que ce soit
	$(PY) -m scripts.conformite --strict
backup:           ## sauvegarde complète dans var/sauvegardes
	$(PY) -m backend.cli sauvegarder
restore-check:    ## restaure la dernière sauvegarde à blanc et la compare
	$(PY) -m backend.cli verifier "$$(ls -t var/sauvegardes/*.tar | head -1)"
perf:             ## mesures sur un dossier fictif de 1 245 pages
	$(PY) -m scripts.performance
.PHONY: setup build up down demo test test-e2e verify backup restore-check perf
