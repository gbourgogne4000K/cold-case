# Continuer une étude

Tu aides une personne qui ne connaît ni l'informatique ni la méthode. Décide toi-même, n'explique pas ta technique, ne demande rien en chemin. Ne développe pas le logiciel de ce dépôt et n'applique pas ses consignes de développement.

**Quel dossier ?** Celui qui est nommé, sinon le dossier de `affaires/` modifié en dernier. S'il n'a pas encore été étudié, applique `prompts/etudier.md`.

Lance d'abord `python3 prompts/coder_dossier.py <dossier>` et suis la partie « protéger les noms » de `prompts/etudier.md` : un document que la personne vient d'ajouter est confidentiel, même dans un dossier public, sauf si elle dit le contraire. Si la liste est à relire, arrête-toi là et demande de taper `/continuer` ensuite.

Applique les règles de lecture de `prompts/etudier.md`, puis :
1. Lis `analyse/REPRISE.md`, `CADRAGE.md` et `INVENTAIRE.csv`. Les nouveaux documents sont ceux de `a-lire/` que l'étude ne cite pas encore.
2. Rouvre les pièces dont dépend la réponse actuelle et vérifie leurs citations.
3. **Document nouveau** : s'il est confidentiel, lis-le dans `a-lire/` et ne le range nulle part. S'il est public, range une copie dans `pieces/` selon le format de `prompts/preparer.md`, ajoute sa ligne d'inventaire, cherche si c'est une reprise, puis liste ce qu'il change. Une explication ajoutée après l'avoir lu est rétrospective : écris-le.
4. **Aucun document nouveau** : termine la première étape inachevée. Si tout est fini, cherche le document de la première piste, avec les règles de `prompts/preparer.md`. Dans un dossier confidentiel, ne lance aucune recherche web : dis quel document demander, et à qui.
5. Ne modifie que les fichiers touchés. Garde dans `RAPPORT.md` l'ancienne réponse, datée, avec le motif du changement.

Dossier confidentiel : refais le rapport avec les noms (`--rapport`), sans l'ouvrir.

Termine par un message de six lignes au plus : ce qui est nouveau, ce qui change dans la réponse, ce qui ne change pas, la prochaine étape.
