# Décisions de conception

| N° | Décision | Raison |
|---|---|---|
| 1 | Une opération Mnn.k = une fonction serveur typée et une route OpenAPI propre ; une fiche de module = un objet versionné dont chaque section garde l'entrée et la sortie | Rend les 260 opérations testables une à une et recalculables après une correction |
| 2 | Objets citables dans une table commune avec révisions immuables et liens relationnels ; contenus validés par Pydantic en JSONB | Un seul mécanisme de version, de droits et d'impact pour toutes les catégories |
| 3 | PostgreSQL local par socket Unix et authentification du système | Aucun mot de passe à stocker, aucun port ouvert |
| 4 | Une proposition d'agent porte l'entrée typée d'une opération, essayée à blanc puis exécutée après approbation | Un agent ne peut rien écrire que le serveur n'accepterait d'un humain |
| 5 | La matrice de conformité est calculée depuis les résultats réels et l'empreinte du code | Une preuve devient périmée dès que le code change |
| 6 | Docker absent du poste : installation native testée ici, fichiers Compose fournis mais signalés non essayés tant qu'ils ne l'ont pas été | Ne pas annoncer une capacité non vérifiée |
