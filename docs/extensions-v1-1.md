# Complément V1.1 : analyse des écarts et planning

Source : `spec/complement-v1-1.md`. Les 52 modules, les 260 opérations et les 16 rôles ne changent pas. Les extensions X01 à X06 sont suivies à part dans `docs/extensions-v1-1.json`. Les rôles cités pour chaque extension disent qui est concerné par son sujet : X01 à X05 se remplissent à la main, aucun agent ne les propose encore.

| Besoin | Déjà couvert par | Écart à combler |
|---|---|---|
| Liste commune des pistes | M45 (ordre et trois actions au plus), journal J, impacts | objet PISTE commun, nouveauté, regroupement, non-réapparition après rejet, écran « Pistes à vérifier » |
| X01 réponse exacte | M33 (objet, face, fraction), M28 (plages), M05.4 (annexes absentes) | décomposition d'une demande en lignes, états par ligne, rapprochement déterministe, renvois à une annexe |
| X02 précision ajoutée | M08 (reprises), M17 (heure devenue exacte), M09 (certitude) | comparaison champ par champ le long de la chaîne, premier passage fautif, appui indépendant |
| X03 fragments | M05, M25 (recadrages), transcriptions versionnées | moteur de contraintes sur caractères inconnus, candidats écartés avec motif |
| X04 reconstitution inverse | `analysis/geometrie.py` (M23), M22 (déplacements) | recherche de positions compatibles, maillage, variantes |
| X05 choix de la prochaine pièce | M37 (relations entre branches), M39 (issues), M45 | taille du pire cas, doublons de branches, stratégie conditionnelle |
| X06 évaluation à l'aveugle | M04, M39, M43, capture des requêtes | dispositif séparé des dossiers, conditions comparées, double évaluation |

Ordre : jalon en cours (corrections après audit, interface), socle des pistes, X01, X02, X06 en parallèle, puis X03 à X05, puis écrans.
