# Sécurité : ce qui est couvert, ce qui ne l'est pas

## Couvert et testé
- Écoute sur la seule boucle locale ; base accessible par un socket privé, sans port réseau ni mot de passe stocké.
- Mots de passe Argon2id, sessions hachées en base, jeton anti-CSRF, contrôle d'origine, politique de contenu stricte, aucune ressource distante.
- Droits vérifiés par le serveur à chaque lecture, calcul, flux et téléchargement. Un dossier inaccessible répond « introuvable ». Ce qui dépend d'une pièce masquée est masqué aussi, jusque dans le journal.
- Pièce réservée : ni extraction, ni index, ni titre, ni nom de fichier avant la révélation, qui exige un test gelé.
- Lecture des fichiers complexes dans un processus isolé, borné en temps et en mémoire, sans réseau quand le noyau le permet.
- Contenu des pièces traité comme une donnée : une instruction écrite dans un document ne donne aucun droit à un agent.
- Formules d'un classeur importé jamais évaluées ; exports textuels neutralisés.

## À la charge de l'exploitant
- Chiffrement du disque et des sauvegardes : le logiciel ne chiffre pas les données au repos.
- Un administrateur du système d'exploitation peut lire la base et les fichiers.
- HTTPS et sauvegarde hors site pour tout usage au-delà du poste.

## Non fait
- Aucun audit de sécurité externe, aucune validation juridique ou forensique. **Ne pas y placer un dossier réel sensible avant ces revues.**
- Docker non essayé. Aucun essai avec un modèle réel.
