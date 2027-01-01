# Cold Case

Application locale d'enquête documentaire : importer les pièces d'une affaire, relier chaque affirmation à son passage exact, comparer des hypothèses, et garder la trace de ce qui reste inconnu.

Tout tourne sur votre ordinateur. Rien n'en sort tant que vous ne l'avez pas autorisé.

![Centre des agents](docs/captures/28-agents-proposition.png)

## Ce qu'elle fait
- **Pièces** : textes, PDF, documents, classeurs, images, son, vidéo ; original conservé, empreinte, versions et citations vérifiées au mot près.
- **Méthode** : 52 modules et 260 opérations, des origines d'un récit jusqu'au bilan, et six extensions (réponse exacte à une demande, précision ajoutée sans support, rapprochement de fragments, etc.).
- **Prédictions gelées** : on écrit ce que l'on attend d'une pièce avant de l'ouvrir ; le reste est marqué comme rétrospectif.
- **Agents** : 16 rôles d'analyse, dont deux lectures séparées. Chaque proposition est contrôlée puis décidée par une personne.
- **Vues** : chronologie, graphe, reconstitution en volume, hypothèses, pistes à vérifier.

## Installer
Linux, avec PostgreSQL, Python 3.12 ou plus et Node 22.

```bash
make setup
make up        # http://127.0.0.1:8730
make demo      # dans un autre terminal : un dossier fictif
```

Détails : [installation](docs/installation.md), [méthode](docs/methodologie.md), [sécurité](docs/securite.md), [exploitation](docs/exploitation.md).

## Étudier une affaire avec Claude, sans rien configurer
Ouvrez ce dépôt dans Claude Code et tapez `/preparer` suivi d'un sujet, puis `/etudier`. Claude réunit les documents publics, les lit et écrit un rapport. [Mode d'emploi](prompts/README.md).

## L'intelligence artificielle est facultative
Sans modèle, tout le travail manuel et tous les calculs restent disponibles. Au choix : un modèle local, l'API Anthropic, ou Claude Code avec votre propre abonnement. Pour un modèle distant, l'application montre le texte exact avant l'envoi et attend votre accord. Voir la [notice des agents](backend/agents/LISEZ-MOI.md).

## État et limites
- Logiciel en développement : l'avancement, les défauts connus et ce qui n'a pas été vérifié sont dans [docs/avancement.md](docs/avancement.md).
- Son efficacité sur de vraies enquêtes n'a pas été mesurée. Un classement ou une proposition n'est pas une preuve, et n'accuse personne.
- Tous les cas fournis sont inventés. `fixtures/evaluation/corriges` contient les solutions des cas d'évaluation.

Ce logiciel a été développé avec Claude Code à partir du cahier des charges conservé dans [spec](spec) et [LIRE-MOI.md](LIRE-MOI.md).
