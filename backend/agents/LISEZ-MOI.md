# Agents : routes, états et règles pour l'interface

Toutes les routes sont sous `/api/v1`. Les schémas complets de requête et de réponse sont dans OpenAPI (`Plan`, `Detail`, `TacheDetail`, `PropositionVue`…).
Le travail est fait par un processus séparé : `python -m backend.jobs.travailleur` (`--fils N`, `--une-fois`). Sans lui, les tâches restent « prêtes ».

## Parcours normal
1. `GET /commandes` : commandes de la palette qui donnent un plan, et gestes directs (`/GELER`, `/REGISTRE`, `/REPRISE`, `/MODULE`).
2. `POST /cases/{case}/plans` : aperçu, rien n'est écrit. Corps `Options` : `commande`, `sources`, `reperes`, `fournisseur` (`simule`, `local`, `anthropic`, `claude_code`, ou vide pour le
   travail manuel), `question`, `question_lecture` (neutre, seule transmise aux deux lecteurs cloisonnés), `branche`, budgets, `concurrence`.
   La réponse porte `taches` avec leurs `parents`, `operations`, `indisponibles`, `deja_faites`, `decisions_humaines`, `droits`, `refus_envoi`, `cout`, `budget`, `avertissements`, `empreinte`.
3. `POST /cases/{case}/runs` : mêmes champs, plus `empreinte` de l'aperçu accepté. 409 avec le nouveau plan dans `details.plan` si le dossier a changé. Accepte `Idempotency-Key`.
4. Destination distante seulement : `GET …/runs/{run}/envoi` (requêtes exactes, refus), puis `POST …/runs/{run}/accord {"empreinte"}`. Rien ne part avant.
5. Suivre par `GET …/runs/{run}` et le flux, puis arbitrer les propositions.

## Exécutions et tâches
| Route | Effet |
|---|---|
| `GET /cases/{case}/runs`, `GET …/runs/{run}` | Résumés ; détail avec `liste` des tâches, travailleurs actifs, budget, `dernier_evenement` |
| `POST …/runs/{run}/cancel`, `pause`, `resume` | Corps `{"branche": null}` : toute l'exécution, ou une branche |
| `POST …/runs/{run}/start` | Lance une exécution créée avec `demarrer: false` |
| `POST …/runs/{run}/budget` | `{"appels", "jetons"}`, relance ce que le budget avait arrêté |
| `GET …/runs/{run}/tasks/{task}` | Tentatives, consommation, `acces` réellement fournis, résultat |
| `POST …/tasks/{task}/cancel`, `pause`, `resume` | Une tâche, corps `{}` ou `{"motif"}` |
| `POST …/tasks/{task}/close` | Travail fait à la main, `{"motif"}` |
| `POST …/tasks/{task}/reconcile` | Appel distant d'issue inconnue : `{"decision": "relancer"}` ou `"abandonner"`, consommation relevée facultative |

États d'une tâche : `planifie`, `pret`, `actif`, `attente_entree`, `a_revoir`, `nouvelle_tentative`, `reussi`, `partiel`, `echoue`, `trop_ancien`, `annule`, `annule_dependance`, `pause`, `rapprochement`.
États d'une exécution : `planifie`, `actif`, `pause`, `termine`, `partiel`, `echoue`, `annule`. Une exécution peut être « terminée » avec des tâches `a_revoir` : il reste alors des propositions à lire.
`motif` est toujours une phrase affichable. `lot_masque` signale une tâche dont une partie n'est pas accessible au lecteur.

## Propositions
- `GET /cases/{case}/proposals?etat=a_examiner&run=RUN-01&operation=M09.1&role=R03&depuis=0&limite=100`, `GET …/proposals/{P001}` pour le détail (entrée, contrepoint, calculs, erreurs, changements).
- `POST …/proposals/{P001}/review` : `{"decision": "approuver" | "rejeter" | "corriger" | "garder_desaccord", "motif", "entree", "avec"}`. Motif exigé sauf pour approuver.
  La réponse porte la fiche produite. `corriger` exige aussi le droit d'écriture, parce que le relecteur écrit alors le contenu.
- `GET …/proposals/groupes?rubrique=releves&depuis=0&limite=20&autour=P012` : file de relecture, une fiche par groupe avec ses passages cités. Rubriques dans l'ordre de lecture : `conclusions`, `ecarts`, `analyses`, `releves`.
  Sans `rubrique`, la première qui a quelque chose à lire. `etat` vaut `a_examiner` par défaut, `tous` pour tout voir. Les droits se contrôlent en base : aucune page ne relit le dossier.
- `POST …/proposals/acceptation` `{"codes": [...]}` : accepte ensemble des relevés simples (`examen.RELEVES`, 200 au plus). Un groupe qui contient autre chose est refusé en entier. Chaque proposition garde sa décision ;
  la réponse donne `acceptees` et `non_acceptees` avec leur motif. `attend` dit ce qu'il faut décider avant.
- `GET /cases/{case}/provisoires/{H5001}` : la proposition qui créerait cet élément, et l'élément validé s'il est né.
- `suite_de` : proposition à approuver d'abord (même fiche). `perime` : les entrées ont changé, l'approbation répondra 409. `simulation` et `exploratoire` sont à afficher.
- États : `a_examiner`, `invalide`, `approuvee`, `rejetee`, `remplacee`, `perimee`.

## Flux d'événements (SSE)
- `GET /cases/{case}/flux` et `GET /cases/{case}/runs/{run}/events`. Reprise par l'en-tête `Last-Event-ID` (automatique avec `EventSource`) ou `?apres=N`. `?une_fois=true` rend l'arriéré puis ferme.
- Chaque bloc : `id`, `event` (type), `data` = `{"id", "type", "donnees", "le"}`. Types utiles : `execution` `{run, etat}`, `tache` `{run, tache, etat, role, genre, branche, tentative}`,
  `proposition` `{proposition, tache, operation, etat}`, `operation`, `decision`, `impacts`, `gel`. Jamais de contenu de pièce.
- `event: acces_retire` : droits retirés ou session terminée. Fermer l'`EventSource`. Sinon le serveur coupe au bout de cinq minutes et le navigateur reprend seul.

## Administration
`GET /roles`, `GET /fournisseurs`, `PUT /fournisseurs/{nom}` (administrateur technique, aucune clé acceptée), `POST /fournisseurs/{nom}/verification`, `GET` et `PUT /capacites`.
- Local : `{"adresse": "http://127.0.0.1:8080/v1", "modele": "…", "actif": true}`. Boucle locale seulement.
- Anthropic : clé dans la variable `CC_ANTHROPIC_API_KEY` du serveur, modèle et tarif saisis par l'administrateur, dossier en mode `distant`, pièces `transmissible`, accord sur l'aperçu.
  La durée de conservation chez le fournisseur dépend du modèle et du contrat : à vérifier avant tout dossier sensible.
- Claude par Claude Code (`claude_code`) : `{"actif": true}` suffit, modèle `claude-opus-5-6` par défaut. Le serveur lance la commande `claude` du poste, qui se connecte
  elle-même avec l'abonnement de la personne ; aucun identifiant n'est lu ni copié. Un processus neuf par échange, sans outil, mémoire, réglage ni serveur MCP, dans un dossier vide.
  Destination distante : mêmes accords qu'`anthropic`. Claude Code ajoute de lui-même la date, le système et l'adresse de courriel du compte à ce qu'il envoie à Anthropic ;
  l'aperçu d'envoi ne montre pas ces lignes. Autre emplacement de la commande : `CC_CLAUDE_BIN`. Délai d'au moins 900 s et 16 000 jetons de sortie par appel.
  Essai avec le vrai Claude : `CC_ESSAI_CLAUDE=1 pytest tests/agents/test_claude_reel.py -s`, et avec `::test_croquis_masque` pour une seule image. Il consomme l'abonnement et ne mesure pas la qualité des analyses.
- Réglages d'environnement : `CC_TRAVAILLEURS` (2), `CC_BAIL_S` (60), `CC_FILE_PAUSE_S`, `CC_RECUL_S`, `CC_RECUL_MAX_S`, `CC_FLUX_PAUSE_S`, `CC_FLUX_DUREE_S`.

## Noms à protéger avant un envoi distant
Un dossier non fictif ne part pas tant qu'un nom ou un identifiant probable reste en clair dans la requête. Contrôle à l'aperçu, à chaque départ et sur chaque réponse d'outil (`envoi.restes`, `reperage.py`).
- `GET …/runs/{run}/envoi` et `POST …/apercu-contexte` portent `a_traiter` `{"nombre", "termes"}`. Les termes et leurs passages ne sont donnés qu'au responsable, et seulement ceux des pièces qu'il peut lire.
- `GET /cases/{case}/termes` : `a_traiter` (avec `code_propose`), `codes`, `pas_personnels`. Responsable seulement, comme les trois routes suivantes.
- `POST …/termes/codes` `{"groupes": [{"termes": ["Jean Martelin", "Martelin"], "code": null}]}` : un groupe, un code. Plusieurs écritures peuvent porter le même code.
- `POST …/termes/declarations` `{"termes"}` : pas une donnée personnelle, pour ce terme exact. `POST …/termes/retour` `{"termes"}` : annule un code ou une déclaration.
- Le repérage laisse passer des noms, surtout en minuscules sans civilité ni prénom connu. `tests/agents/test_reperage.py` garde la mesure. Il ne remplace pas la relecture.

## Images (`images.py`, `documents/preparation.py`, `documents/image_preparee.py`)
Une image ne part que préparée, nommée dans le plan, montrée dans l'aperçu et accordée.
- `POST /cases/{case}/sources/{source}/image-preparee/apercu` `{"page", "masques": [{"x", "y", "largeur", "hauteur"}]}`, en pourcentage : l'image exacte, rien n'est écrit. `page` pour un PDF.
- `POST …/image-preparee`, mêmes champs, plus `empreinte` de l'aperçu vu, `confirmation: true`, `droit`, `transmissible`. 409 si l'image diffère de celle vérifiée. Refusé à un compte utilisé par une IA ;
  `transmissible: true` demande un responsable. Rend une pièce dérivée : PNG neuf, sans métadonnée, 1 568 pixels et 3 Mo au plus, trace dans `meta.preparation`.
- `Options.images` : codes des images préparées, six au plus. Elles vont aux lecteurs R03 et R14 et au rôle R08 quand M25.1 ou M25.3 est demandé, une seule fois chacun, jamais aux autres rôles.
- L'accord porte l'empreinte des octets. À chaque départ, le serveur relit la confirmation, le fichier, les droits, l'original (retiré, remplacé) et les passages masqués par M02. Un accord pour toute l'étude
  ne couvre que les images qu'il a montrées.
- L'image suit l'original : retrait, rétablissement, effacement, accès nominatif, droits resserrés. Une archive restaurée demande une nouvelle vérification.
- Citation : `S004@1:img1#zone=10/20/30/15`, soit gauche, haut, largeur, hauteur en pourcentage. Le serveur la convertit en pixels et rend la référence définitive `S004@1:img1#…`. Une proposition
  qui cite une zone porte `kind: "lecture_image"`. M25.1 inscrit la vue, M25.3 situe chaque objet dans `passage`.
- `claude_code` et `anthropic` lisent les images. `local` et `simule` les refusent.
- Aucun repérage de noms ne lit une image : la confirmation d'une personne est le seul contrôle.

## M02, M43, M44
- `POST /cases/{case}/apercu-contexte` : requête exacte qu'aurait un rôle sur un lot, substitutions faites.
- `GET`, `PUT /cases/{case}/correspondances`, `DELETE …/correspondances/{code}` : concordance des identités, responsable seulement. Ne jamais l'inclure dans un export.
- `GET`, `POST /cases/{case}/autorisations-comparaison` `{"destinataire": "DOS-0002", "refs": [...], "motif"}`, `POST …/{AUT01}/retrait`.
- `GET /cases/{case}/fiches/{M44-01}/extraits-compares` : textes relus sous les autorisations du moment ; la fiche n'en garde que les repères.

## Registre trop long pour une tâche (`partage.py`)
Une tâche reçoit 150 éléments et 40 fiches au plus. Hypothèses, tests, écarts et conclusions vont à chaque partie, puis ce dont ils dépendent, puis le reste, réparti sur quatre
tâches au plus par rôle. M38 a une tâche par hypothèse, sans limite de nombre. Ce qui ne part pas est nommé : `laisses_de_cote` dans le plan, `elements_laisses_de_cote` et
`elements_dans_une_autre_partie` dans le contrat remis à l'agent. Un registre long coûte donc jusqu'à quatre appels par rôle au lieu d'un.

## Règles tenues par le serveur
Un agent ne reçoit que son lot, sous les droits actuels de la personne qui a lancé. Consignes, contrat et données sont trois champs distincts. Aucun outil d'envoi, de droits ou d'effacement.
Toute sortie est contrôlée (tâche, opération, rôle, schéma, citations, calculs) puis essayée à blanc ; une seule correction est demandée. Rien n'est approuvé sans une personne.
Un fournisseur en panne ne se remplace jamais par un autre.
