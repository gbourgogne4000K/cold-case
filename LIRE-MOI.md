# Cold Case • Kit à ouvrir dans Claude Code

Ce dossier contient le mandat de développement complet. Le logiciel reste à construire.

## Lancement

Extraire l’archive dans un dossier de travail distinct. Se placer dans le dossier contenant ce fichier et `CLAUDE.md`. Vérifier que Claude Code est installé et authentifié dans l’environnement de développement souhaité. Le kit ne contient ni clé ni installateur. Le sous-dossier masqué `.claude/agents` contient six fichiers de consignes, sans hooks automatiques.

Lancer depuis ce dossier dans un terminal.

```bash
claude "Lis CLAUDE.md et spec/01-pilotage.md. Développe le logiciel maintenant. Commence par L0 et L1, répartis les travaux indépendants entre tes sous-agents, teste chaque lot et poursuis jusqu’aux 52 modules. Tiens à jour le journal de reprise."
```

Si Claude Code est déjà ouvert dans ce dossier, coller seulement la demande entre les guillemets. Le prompt intégral peut également être utilisé seul. Dans ce cas, joindre le fichier ou le placer dans le dossier de projet et demander de le lire par sections. La version intégrale contient les 260 opérations et le cas de recette.

## Reprise d’une session

```text
Lis CLAUDE.md, docs/avancement.md et docs/couverture.json. Vérifie le code et les tests existants. Reprends le premier critère inachevé, sans recommencer les modules qui fonctionnent. Poursuis le développement et documente les limites restantes.
```

## Inventaire

| Emplacement | Usage |
|---|---|
| Cold-Case-Claude-Code.md | Prompt intégral et autonome. |
| CLAUDE.md | Instructions courtes à conserver à la racine du projet. |
| .claude/agents | Six profils pour les chantiers de développement. |
| spec | Chapitres techniques, rôles, modules, schémas JSON et 13 phases en Markdown. |
| docs/couverture.json | 260 lignes initiales pour suivre le développement et ses tests. |
| fixtures/brumes | Mandat fictif, cinq pièces initiales et une pièce à révéler. |
| recette | Résultats attendus des calculs et 52 scénarios fonctionnels, à conserver hors de l’index des affaires. |
| sources | Guide original, prompt de méthode et registre Excel vierge. |
| verifier_kit.py | Vérification locale de la cohérence du kit avec la bibliothèque standard Python. |

Le contrôle `python3 verifier_kit.py` ne se connecte à aucun service. Il vérifie les ressources de conception, les identifiants, les affectations, la couverture initiale en identifiants et les valeurs de l’exercice. Il ne valide pas une future application.

La proposition technique privilégie un serveur local Linux, PostgreSQL, Python et une interface React. Les paramètres peuvent être adaptés par le développeur si un projet existe déjà. Seize rôles ne signifient pas seize appels simultanés. La concurrence du produit doit dépendre des ressources et du budget, avec deux tâches simultanées pour le test minimal.

Aucun paiement ni dossier réel n’est nécessaire pour le parcours de démonstration. La validation d’un modèle réel et la revue de sécurité devront être consignées séparément avant utilisation sur des données sensibles.
