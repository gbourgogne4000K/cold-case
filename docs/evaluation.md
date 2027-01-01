# X06 : évaluer l'utilité à l'aveugle

## Ce que ce dispositif prouve, et ce qu'il ne prouve pas
À ce jour, **aucune mesure d'efficacité n'existe**. Les passages joués par les tests automatiques sont simulés : les réponses sont écrites d'avance, les mêmes sous les trois conditions. Ils montrent que le circuit fonctionne (isolement, gel, double avis, révélation, comptes). Ils ne disent rien de l'utilité de Cold Case. Une mesure demande des lecteurs et des évaluateurs humains, qui n'ont pas vu les dossiers.

Le logiciel applique cette règle : un lecteur déclaré « simulé » n'entre jamais dans la mesure principale. Sans lecteur humain, `mesure_principale` vaut `null` et le motif est donné. La nature d'un lecteur est une déclaration du responsable, que le logiciel ne peut pas vérifier.

## Rôles
Les droits sont propres à la campagne. L'administrateur technique n'a aucun accès particulier : sans rôle, la campagne est introuvable. Une personne n'a qu'un rôle par campagne.

| Rôle | Peut | Ne peut pas |
|---|---|---|
| Responsable (auteur de la campagne) | préparer, figer, révéler, clore, lire le corrigé | lire un passage comme lecteur, rendre un avis |
| Lecteur | passer ses dossiers, geler ses pistes | voir le corrigé, même après révélation ; voir la difficulté ou les dossiers à venir |
| Évaluateur | juger des travaux anonymes, puis leur issue ; arbitrer un travail qu'il n'a pas jugé | voir la condition, le lecteur, l'ordre ou la durée ; voir le corrigé avant révélation |

## Déroulement
1. **Préparer.** Protocole (durée, budget d'agents, définition des critères), versionné à chaque changement. Participants. Cas : lot fourni, saisie, ou copie d'un dossier dont on est responsable. Chaque pièce visible porte une date de disponibilité au plus tard égale à la date de coupure ; une date inconnue ou tardive oblige à la réserver. Une affaire réelle exige une autorisation écrite. Une affaire médiatisée est refusée.
2. **Figer.** Critères, cas, lecteurs, affectation et versions du logiciel sont fixés d'un geste. Rien ne change ensuite.
3. **Passer.** Le lecteur démarre ses passages dans l'ordre. Chacun crée une copie neuve du dossier : mêmes lignes, titres « Pièce 1 », « Pièce 2 », sans nom de fichier ni métadonnée d'origine. Il enregistre zéro à trois pistes, puis gèle. Après l'échéance, seul le dernier état enregistré à temps se gèle.
4. **Juger à l'aveugle.** Quand tous les passages d'un cas sont finis, deux évaluateurs notent séparément nouveauté, fondement, faisabilité et distinction. Un avis rendu ne change plus. Les désaccords restent enregistrés et sont arbitrés par un troisième évaluateur, ou à défaut par le responsable, ce qui se publie car il connaît la solution.
5. **Révéler, cas par cas.** Refusé tant qu'un passage, un avis ou un arbitrage manque. Les évaluateurs donnent alors l'issue de chaque piste.
6. **Clore.** Les résultats ne se lisent qu'après. Une clôture anticipée se motive et compte ce qui manque comme inconnu.

## Les trois conditions
| Condition | Ce que le serveur permet |
|---|---|
| `recherche_seule` | Lecture des pièces et recherche plein texte par les seules routes `/evaluations/passages/…`. Le lecteur n'est pas membre de la copie : toutes les routes `/cases/…` lui répondent 404. |
| `application_initiale` | Application complète sur la copie, extensions X01 à X05 désactivées. |
| `application_augmentee` | La même, extensions actives. |

Dans les deux dernières, le lecteur est « analyste » : il ne peut ni réactiver une extension, ni changer les membres, ni prendre une décision réservée au responsable (approuver une proposition d'agent, geler un test, statuer sur une piste).

L'application initiale est le code actuel sans ses extensions, pas une ancienne version archivée. Une empreinte est calculée par condition (code chargé, dépendances, interface construite, réglages des fournisseurs). Un passage refuse de démarrer si elle a changé depuis le figement. Modifier une extension ne touche que la condition augmentée.

## Affectation
La graine est publiée et redonne la même affectation. Il faut un nombre de lecteurs et un nombre de dossiers multiples de trois ; sinon le refus dit combien en ajouter ou en retirer. Chaque lecteur voit chaque dossier une fois. Dans chaque groupe de trois lecteurs, un dossier est vu sous les trois conditions par trois personnes, et chaque rang de passage comprend les trois conditions. Pour un même lecteur, la difficulté se répartit entre conditions à un dossier près.

## Exposition antérieure
Déclarée par le lecteur avant de commencer et au gel, ou par le responsable. Constatée par le serveur : membre du dossier source, pièce source ouverte, pièce identique dans un de ses dossiers, même cas dans une autre campagne. Le passage sort de la mesure principale et se compte à part. Il en va de même des écarts au protocole : budget dépassé, pièce ajoutée à la copie, travail dans un autre dossier pendant le passage, logiciel modifié.

## Mesure
Un passage réussit s'il contient au moins une piste nouvelle, fondée et faisable, dont l'issue est « utile et confirmée » ou « utile pour écarter une branche ». Quand le corrigé dit qu'aucune vérification utile n'existe, il réussit par une abstention motivée que les évaluateurs jugent justifiée. Le doute compte comme inconnu, jamais comme un succès ni un échec.

Le serveur refuse une issue « utile » si la piste était jugée sans fondement avant révélation (une concordance fortuite ne suffit pas), si l'action figure parmi celles déjà faites, ou sans passage réservé à l'appui. Il refuse au dépôt une citation inexistante, et compte ces refus.

Sont publiés : effectifs, inconnus, non rendus, exclusions et leurs raisons, issues, fausses alertes par dossier, abstentions justifiées, désaccords et arbitrages, temps d'analyse et de vérification, appels, jetons, temps de calcul et coût (inconnu si un tarif manque), comparaison à dossier identique, limites. Ni pourcentage, ni test statistique, ni taux de résolution.

## Étanchéité
Le corrigé et les pièces réservées sont dans la table `evaluation_scelles`, lue par `backend/evaluation/scelle.py` seulement. Ils n'entrent jamais dans un dossier, donc ni dans son index, ses recherches, ses agents, ses exports ou sa sauvegarde. Les tables d'évaluation ont leurs propres métadonnées SQLAlchemy : la sauvegarde d'un dossier ne les voit pas. Seule la sauvegarde complète de l'installation les contient, à protéger en conséquence.

Les tests placent des marqueurs dans le corrigé et les pièces réservées, capturent les requêtes du fournisseur factice, parcourent toutes les routes de l'API pour quatre comptes, les exports, l'archive de reprise, les journaux, chaque table et chaque fichier.

## Lots fournis
`fixtures/evaluation/pilote` : neuf dossiers fictifs (ambigu, fausse piste, pièces incomplètes, aucune vérification utile, et un par extension X01 à X05). `fixtures/evaluation/reserve` : trois dossiers non utilisés par les tests. Une réserve ne sert que dans une campagne. Les solutions sont sous `fixtures/evaluation/corriges`, avec le générateur : **quiconque ouvre ce dossier, ou publie le dépôt, n'est plus un lecteur aveugle**.

Le lot de réserve a été écrit par le même auteur que le lot pilote et le dispositif. Il n'a pas servi aux tests, mais il n'est pas indépendant. Pour une vraie mesure, faites écrire d'autres dossiers par une personne extérieure.

## Limites
- Pièces en texte seulement. Une image, un son ou une mise en page doivent être transcrits, ce qui désavantage les fonctions qui s'en servent.
- Le lecteur sait sous quelle condition il travaille. Le filtre des traces (codes M, X, R, noms d'outils) refuse les indices évidents ; un style de rédaction peut encore renseigner un évaluateur.
- Le logiciel ne voit ni une recherche faite sur un autre appareil, ni une conversation entre lecteurs.
- Le budget d'agents est contrôlé au gel, pas pendant le passage. Une tâche encore en cours au gel perd ses droits, et sa consommation peut manquer au compte.
- Le nombre de dossiers et de lecteurs d'un pilote ne permet aucune conclusion générale.

## L'écran
Le lien « Évaluations », sur la page des dossiers, mène une campagne de la création aux résultats sans ligne de commande. Le responsable apporte d'abord ses propres cas, avec un modèle de fichier à télécharger : les solutions des cas fournis sont publiées avec le code. Un dossier ajouté à une campagne ne s'en retire pas. Un évaluateur reçoit les citations en lignes entières, pour ne pas deviner la condition. Aucune vraie personne n'a encore essayé cet écran.
