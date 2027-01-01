# Installation sur un poste Linux

Parcours vérifié : Ubuntu 26.04, PostgreSQL 18, Python 3.14, Node 22. Aucun droit administrateur n'est nécessaire si ces outils sont présents.

| Besoin | Paquet Ubuntu | Sans lui |
|---|---|---|
| Base de données | `postgresql` (les programmes suffisent, le service système n'est pas utilisé) | rien ne démarre |
| Python 3.12 ou plus, avec venv | `python3-venv` | rien ne démarre |
| Construction de l'interface | `nodejs`, `npm` | l'API fonctionne seule |
| Lecture des scans | `tesseract-ocr`, `tesseract-ocr-fra` | les scans restent « partiels » et se transcrivent à la main |

```bash
make setup     # dépendances verrouillées et interface
make up        # http://127.0.0.1:8730
```

Au premier accès, l'écran demande de créer le compte administrateur. Aucun mot de passe n'est fourni d'avance. Ensuite, dans un autre terminal, `make demo` ajoute un dossier fictif.

Sans Make, chaque cible du `Makefile` affiche la commande correspondante.

## Arrêt, mise à jour, reprise
- Arrêt : Ctrl+C, puis `make down` pour arrêter la base.
- Mise à jour : `make backup`, remplacer le code, `make setup`, `make up`. Les migrations s'appliquent au démarrage.
- Reprise : `make up`. Tout est en base ; aucun historique d'assistant n'est nécessaire.

## Ajouter un modèle
L'application fonctionne sans modèle, en mode manuel. Les réglages d'un serveur local compatible OpenAI ou du fournisseur Anthropic sont décrits dans `backend/agents/LISEZ-MOI.md`. La clé d'un fournisseur distant se donne dans l'environnement du serveur, jamais dans l'interface ni dans un fichier du projet.

## Docker
`docker-compose.yml` est fourni mais **n'a pas été essayé** : le poste de développement n'a pas Docker.
