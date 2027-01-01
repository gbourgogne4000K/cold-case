# Étudier une affaire avec Claude

Ouvrez le dossier de ce dépôt dans Claude Code, puis tapez :

**1. Rassembler les documents**
```text
/preparer le vol de la Joconde en 1911
```
Claude cherche les documents publics, les enregistre et les range. Mettez le sujet que vous voulez.

**2. Les étudier**
```text
/etudier
```
Claude lit tout, compare les versions, teste plusieurs explications et écrit un rapport.

**3. Continuer plus tard, ou ajouter un document**
```text
/continuer
```

C'est tout. Claude choisit le reste et vous dit à la fin où se trouve le résultat.

## Vous avez déjà vos documents ?
Mettez-les dans un dossier, par exemple `affaires/mon-affaire`, puis tapez `/etudier mon-affaire`. Ne vous occupez pas des noms de fichiers.

Vos documents sont traités comme **confidentiels** :
1. Un programme de votre ordinateur cherche les noms, téléphones et adresses, et en fait une liste : `prive/NOMS-A-PROTEGER.csv`.
2. Vous la relisez. Chaque ligne a déjà un code. Écrivez **non** à côté de ce qui n'est pas une donnée personnelle, ajoutez les noms oubliés, mettez **oui** en face de LISTE RELUE.
3. Tapez `/etudier mon-affaire` de nouveau. Claude lit une copie où les codes ont remplacé les noms.

Ce repérage laisse passer des noms. Relisez aussi vos documents vous-même. Les images et les scans ne sont pas copiés : Claude vous dit combien. Dans vos messages à Claude et dans le nom du dossier, n'écrivez pas de vrai nom.

Vos documents sont déjà publics ? Dites-le à Claude, cette étape disparaît.

## Les voir dans l'application
1. Créez un **nouveau dossier** avec le traitement « Distant autorisé ».
2. Dans **Bibliothèque**, ouvrez les réglages, cochez « Les agents peuvent lire ces fichiers », puis déposez le contenu du dossier `pieces`.
3. Dans **Centre des agents**, choisissez `/LOT`, puis « Claude, avec votre abonnement ».
4. Avant l'envoi, l'application vous montre les noms trouvés. Pour chacun : « Remplacer par un code » ou « Ce n'est pas une donnée personnelle ».

## Sans les commandes
Dans une autre version de Claude qui peut chercher sur le web et écrire des fichiers, joignez [preparer.md](preparer.md) ou [etudier.md](etudier.md) et écrivez votre sujet.

## Bon à savoir
- Vos affaires restent dans `affaires/`, sur votre ordinateur. Elles ne partent pas sur GitHub. Ce que Claude lit passe par Anthropic : les documents publics tels quels, les vôtres en copie codée.
- Une recherche complète peut prendre du temps et consomme votre abonnement Claude.
- Public ne veut pas dire libre de droits : gardez ces documents pour votre étude.
- Claude peut se tromper. Avant de vous appuyer sur une citation, ouvrez la pièce. Une hypothèse n'accuse personne.
