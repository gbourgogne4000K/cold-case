# Contrats communs (gelés par le coordinateur)

À lire en entier avant d'écrire. Exemple complet : `backend/modules/m09_assertions.py` et `tests/integration/test_l1_premiere_traversee.py`.

## Règles de chantier
- Un seul auteur par fichier. Ne modifier que les chemins attribués. Le coordinateur détient `backend/storage/models.py`, `backend/storage/depot.py`, `backend/modules/cadre.py`, `backend/api/{app,commun,routes_dossiers,routes_modules}.py`, `backend/migrations`, `tests/conftest.py`, `docs/`. Besoin d'un changement là : le décrire dans le rapport ; s'il est bloquant et minime (quelques lignes), le faire et le signaler explicitement.
- Nouvelles routes : nouveau fichier `backend/api/routes_<sujet>.py` exposant `router` (découvert automatiquement, préfixe `/api/v1`). Dépendances typées `Lecture, Ecriture, Revue, Decision, Administration, Export, Lancement, Cle` et `idempotent` dans `backend/api/commun.py`.
- Code et commentaires en français, sobres. **Jamais de tiret cadratin (—) dans un texte produit** (interface, messages, documentation, commentaires), sauf pour lire les pièces fournies.
- Le code métier ne contient ni le nom du cas fictif, ni ses valeurs, ni ses résultats attendus. Jamais de résultat constant ni de bouton sans effet.
- Pas de sous-agent. Pas de serveur laissé ouvert. Fichiers temporaires dans `var/`, pas dans `/tmp`. Poste de 14 Go : pytest avec `-n 4` au plus, un seul navigateur à la fois.
- Git : commits fréquents sur `main`, uniquement ses propres fichiers (`git add <chemins>` explicites, jamais `-A`), aucun push. En cas de verrou d'index, attendre et réessayer.
- Lancer : `.venv/bin/python -m pytest tests/<x> -n 4`. Base PostgreSQL privée démarrée par `scripts/pg.sh start` (le conftest s'en charge).

## Un module
- Fichier `backend/modules/mNN_<sujet>.py`, importé automatiquement. Cinq `@operation("Mnn.k", ModeleEntree)`, chacune avec une vraie règle métier tirée de la consigne (`spec/modules.json`), et un `@vues("Mnn")`.
- Entrée : sous-classe de `Entree`, champs avec `title` en français (c'est le formulaire de l'interface) et `description` utile. Indice d'affichage : `json_schema_extra={"widget": ...}` parmi `citation`, `ref:A`, `ref:E`, `ref:H`… (catégorie d'objet), `source`, `heure`, `texte_long`.
- Une fiche = un objet `MOD` (`M20-01`) ; `op.section(k)` lit la section k déjà faite ou met l'opération en attente avec un motif.
- Manque une donnée ou une décision : `raise EnAttente("…")`. Entrée incohérente ou interdite : `raise Invalide("…")`. Résultat incomplet : `Sortie(..., "partielle", motif)`. Ne jamais inventer.
- Toute donnée factuelle porte une citation (`op.citer`) ou une référence d'objet (`op.objet`). Un résultat qui dépend d'une recherche ou d'une absence déclare son périmètre (`op.lister` ou nature `perimetre`).
- Calcul décisif : fonction pure de `backend/analysis`, enregistrée par `op.calcul(moteur, version, parametres, resultat)`.
- `rejouable=False` pour un geste humain (gel, décision, approbation). Les autres sections sont recalculées par `cadre.rejouer` avec la même entrée : lire les objets à leur révision courante au lieu de recopier leurs valeurs dans l'entrée.
- Objets partagés typés dans `backend/domain/objets.py` : A, G, E, D, H, T. Autres catégories libres : ENT (entité), HOR (horloge), SCENE, MEDIA, OBJ (scellé), ENTR (entretien), CORPUS, VAR (variante), CONF (cellule de confrontation), CONCL.
- Interdits de méthode : classement de suspects, score de sincérité ou de culpabilité, somme de signes, attribution automatique, moyenne d'heures, envoi ou contact extérieur.

## Blocs de vue (`@vues` renvoie une liste de dictionnaires)
Cellule = texte, nombre, null, `{"ref": "A001"}`, `{"ref": "S001@1:L02"}` ou `{"etat": "contestee", "texte": "…"}`.

| type | champs |
|---|---|
| `citation` | `titre, ref, texte, locuteur?` |
| `texte` | `titre, paragraphes: [str]` |
| `liste` | `titre, elements: [cellule]` |
| `tableau` | `titre, colonnes: [str], lignes: [[cellule]]` |
| `frise` | `titre, origine: ISO ou null, unite: "s", pistes: [{nom, elements: [{libelle, min, max, ref?, etat?, suppose?: bool, brut?: {min,max}}]}]` ; min ou max null = borne inconnue |
| `graphe` | `titre, noeuds: [{id, libelle, type, ref?}], aretes: [{de, vers, libelle, type, incertain?: bool}]` |
| `matrice` | `titre, lignes: [str], colonnes: [str], cellules: [[{etat, texte, refs?: [str]}]]` |
| `comparaison` | `titre, gauche: {titre, blocs: [bloc]}, droite: {titre, blocs: [bloc]}` |
| `plan` | `titre, unite, niveaux: [str], points: [{id, x, y, z?, niveau?, libelle, suppose?}], segments: [{de:[x,y], a:[x,y], type, libelle?, suppose?, hauteur?, niveau?}], zones: [{points:[[x,y]], libelle, etat?}]` |
| `coupe` | `titre, unite, oeil: [x,z], cible: [x,z], obstacles: [{x, bas, haut, libelle}], resultat: {degage: bool, ...}` |
| `scene3d` | `titre, unite, oeil: [x,y,z], cible: [x,y,z], volumes: [{min:[x,y,z], max:[x,y,z], libelle, suppose?}], lignes: [{de, a, degage}], mention: "Illustration, pas une observation"` |
| `bandes` | `titre, unite, total: n ou null, pistes: [{nom, plages: [[debut, fin]]}]` |
| `calcul` | `titre, code: "CALC001", entrees: {nom: valeur}, resultat: {nom: valeur}, phrase` |

## Nombres et temps
- Calculs en `Fraction` ou entiers, jamais de flottant avant une décision de compatibilité. Transport JSON : entier, ou chaîne `"91/2"` pour un rationnel, `null` pour inconnu, `"libre"` pour une durée maximale sans plafond.
- E (événement) : `origine` ISO + `min_s`/`max_s` en secondes depuis cette origine. Correction d'horloge = référence moins affichage, à ajouter à l'heure brute.

## Tests et preuves
Un test déclare ce qu'il prouve ; l'enregistreur de `tests/conftest.py` alimente la matrice de conformité.

```python
@pytest.mark.couvre("M20.1", "M20.2")   # contrôle positif de ces opérations
@pytest.mark.limite("M20.3")            # condition d'échec ou d'attente
@pytest.mark.recette("M20")             # scénario de recette du module, avec les valeurs exactes de la spécification
@pytest.mark.transversal("Q12")         # contrôle Q01 à Q20
```
Chaque opération a au moins un `couvre` et un `limite`, par la route HTTP réelle (`client.op("M20.1", {...})`). Un test qui marque plusieurs opérations contient une assertion propre à chacune. Chaque module a un `recette`, et un de ses tests relit la fiche par une nouvelle requête après validation de la transaction. Les tests des modules vont dans `tests/modules/test_mNN.py`.

## Conventions ajoutées en cours de chantier
- **Lire un E** : toujours par `m18_horloges.lire_evenement(op, code)`. Sans `horloge`, ses bornes sont en heure de référence ; avec `horloge`, la fonction applique la calibration courante depuis la valeur brute, une seule fois.
- **Entrées numériques et horaires** : chaînes (« 1,60 », « 8/5 », « 21 h 04 min 30 s », « 2 min 45 s »), jamais de flottant JSON. Aides dans `m17_heures` (`Justifie`, `appui`, `Heure`, `Duree`, `calculer`) et `dates.py` (dates partielles « 2005 », « 2005-03 »).
- **ENTR** (entretien) : forme décrite en tête de `backend/documents/recits.py`.
- **Unités** : `ligne`, `page`, `paragraphe`, `cellule`, `image`, `segment`, `commentaire`, `note`.
- **Famille G** : une assertion rattachée à une famille devient invisible si la pièce d'origine de la famille est retirée.
- **Extrait tronqué** : `op.citer` ajoute seul une alerte si la sélection laisse de côté une négation ou une réserve de la même phrase.
- **Vues** : `coupe` accepte `x_fin` par obstacle ; `scene3d` accepte `forme` par volume. `tests/analysis/vues.py::verifier_vues(blocs, *types)` contrôle le format.
- **Fil d'événements** : `depot.codes_masques(ctx)` et `routes_dossiers.presenter_evenement` filtrent ce qu'un lecteur ne doit pas voir. Tout flux doit y passer.
- **Compte utilisé par une IA** (`users.automate`) : réglé par l'administrateur technique, jamais administrateur lui-même. Le serveur lit le compte, jamais la requête. `droits.role_effectif` ramène ses droits à lire, écrire et lancer, même si un rôle plus large est écrit en base : REVOIR, DECIDER, ADMINISTRER et EXPORTER lui sont refusés. Tester un droit par `ctx.exiger(action)` ou `ctx.peut(action)`, pas par `PERMISSIONS[rôle]`. Il n'est ni responsable, ni relecteur, n'ouvre ni ne restaure de dossier, et ne participe à une évaluation que comme lecteur simulé. Une route qui vérifie un de ces droits par sa dépendance entre seule dans `tests/domain/test_automate.py`.
- **Origine « ia »** : toute révision écrite sous ce compte la porte, recalcul du moteur et registre importé compris (`ctx.origine_ecrite`). Là où seul un nom est gardé, écrire `ctx.signature`, qui ajoute « (IA) ». Le passé ne change pas quand le compte change de main.
- **« IA, non relu »** : un élément dont une révision vient d'une IA est `non_relu` tant qu'une personne n'a pas relu cette révision ou une suivante. Deux gestes seulement valent relecture, et chacun laisse au journal une décision J humaine qui porte `relecture: <révision>` : « J'ai relu » (`POST /objects/{code}/relecture`, droit REVOIR, refusé si l'élément a changé entre-temps) et la révision directe de l'élément par une personne, sur sa version courante. Ne comptent pas : un recalcul, une autre opération sur la même fiche, le gel, un export. Si l'IA écrit de nouveau, l'élément redevient non relu. Une ligne du journal ne se relit pas. « Sans objet » déclaré par une IA se reprend en le déclarant soi-même. « Relu » ne veut dire ni approuvé, ni exact.
- **Lire la mention** : `Vue.ia` (`non_relu`, `relu` ou rien), rendu sous le champ `ia` par chaque route qui montre un élément ou son auteur, et par `EtiquetteIA` à l'écran. Une route nouvelle doit la transmettre.
- **Exports et reprise** : le JSON porte `ia`, le rapport et la synthèse l'écrivent en clair, le registre ajoute une colonne « Origine » après celles du modèle quand il y a lieu. Registre repris et archive restaurée gardent « IA » et redeviennent non relus : une relecture faite ailleurs est une décision, elle ne se vérifie pas. Une archive antérieure au schéma 0004 n'a pas cette origine, et aucune étiquette ne lui est ajoutée.

## Ajouts après le premier essai réel
- **Réserves d'un calcul** : `op.calcul(moteur, version, parametres, resultat, hypotheses=[...], reserves=[...])`. Une conclusion qui cite ce calcul reprend chaque réserve ou dit pourquoi elle est levée (`backend/modules/reserves.py`).
- **Champs de référence** : un champ qui attend un code porte `widget: "ref:H"` ou `objets: [...]`, et `fiches: [...]` pour les fiches utiles. `backend/agents/besoins.py` en déduit ce que chaque rôle reçoit. Un test échoue si une opération lit une catégorie non annoncée.
- **Espace provisoire** : dans une étude enchaînée, ce que produirait une proposition non relue est décrit dans la table `provisoires`, sous un code au-delà de 5000. Rien n'entre au registre avant une décision humaine ; l'approbation traduit ces codes (`backend/agents/provisoire.py`).
- **Extensions** : X01 à X05 et X07 peuvent être proposées par un agent. X07.3 revient à une personne, X07.4 au serveur.
- **Couverture de l'affaire** : M51.5 reste « partielle » tant que X07.1 a un sujet vide, que les scénarios portent sur moins de deux sujets, ou qu'une trace retenue manque à la conclusion.
