// Fichier généré par scripts/generer-types.mjs depuis OpenAPI. Ne pas modifier à la main.

export interface Schemas {
  ACorriger: { evenement: string; lecture?: string | null }
  Abandon: { motif: string }
  Acceptation: { codes: Array<string> }
  Acceptations: { acceptees: Array<Schemas["Acceptee"]>; non_acceptees: Array<Schemas["NonAcceptee"]> }
  Acceptee: { proposition: string; fiche: string; alertes: Array<string> }
  "Acces-Output": { tentative: number; empreinte: string; le: string; fragments: Array<Record<string, unknown>>; requete: Record<string, unknown> | null }
  Accompagner: { situation: "mineur" | "vulnerable" | "ni_l_un_ni_l_autre" | "inconnue"; age?: number | null; fondement?: string | null; mesures?: Array<Schemas["backend__modules__m13_entretiens__Mesure"]>; limites?: string | null }
  Accord: { empreinte: string; etude?: boolean }
  Acquis: { niveau: "zone" | "objet" | "identification" | "souvenir"; citation: string }
  Actes: { actes: Array<Schemas["backend__modules__m01_questions__Acte"]> }
  ActionProposee: { genre: "relire" | "demander" | "clarifier" | "preserver" | "controler"; libelle: string; document?: string | null; depositaire?: string | null; point?: string | null }
  Activation: { inactives: Array<string> }
  Activite: { libelle: string; citation: string }
  Additionner: { parcours: Array<Schemas["Parcours"]> }
  Alternative: { acte: string; pas_eu_lieu: string; mal_date: string; ordinaire: string }
  Alternatives: { alternatives: Array<Schemas["Alternative"]> }
  Ambigues: { mentions?: Array<Schemas["Mention"]> }
  Ancien: { rapport: string; ancienne_question: string; methode?: string | null; resultat: string; limites?: string | null; nouvelle_question: string }
  Angle: { nom: string; direction: [string, string, string]; demi_largeur: string; motif: string }
  Annexe: { decharge?: Array<string>; incertitudes: Array<string>; corrections?: Array<string> }
  Annonce: { source: string; pages: number }
  Appel_Accompagner_: { donnees: Schemas["Accompagner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Actes_: { donnees: Schemas["Actes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Additionner_: { donnees: Schemas["Additionner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Alternatives_: { donnees: Schemas["Alternatives"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ambigues_: { donnees: Schemas["Ambigues"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ancien_: { donnees: Schemas["Ancien"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Annexe_: { donnees: Schemas["Annexe"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Appuyer_: { donnees: Schemas["Appuyer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Arbitrer_: { donnees: Schemas["Arbitrer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Attributions_: { donnees: Schemas["Attributions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Audit_: { donnees: Schemas["Audit"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_AvisListe_: { donnees: Schemas["AvisListe"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Avis_: { donnees: Schemas["backend__modules__m47_reexamen__Avis"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Basculer_: { donnees: Schemas["Basculer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Bilan_: { donnees: Schemas["Bilan"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Borne_: { donnees: Schemas["Borne"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Borner_: { donnees: Schemas["Borner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Brancher_: { donnees: Schemas["Brancher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Branches_: { donnees: Schemas["Branches"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Brouillon_: { donnees: Schemas["backend__modules__m46_demandes__Brouillon"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Calibrer_: { donnees: Schemas["Calibrer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Cellules_: { donnees: Schemas["Cellules"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Chaine_: { donnees: Schemas["Chaine"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Changements_: { donnees: Schemas["Changements"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Circuler_: { donnees: Schemas["Circuler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Classements_: { donnees: Schemas["Classements"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Coder_: { donnees: Schemas["Coder"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Commune_: { donnees: Schemas["Commune"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Comparabilite_: { donnees: Schemas["Comparabilite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Comparaisons_: { donnees: Schemas["Comparaisons"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_ComparerSituations_: { donnees: Schemas["ComparerSituations"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_ComparerVersions_: { donnees: Schemas["ComparerVersions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Conclusions_: { donnees: Schemas["Conclusions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Confronter_: { donnees: Schemas["Confronter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Consigner_: { donnees: Schemas["Consigner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Consulter_: { donnees: Schemas["Consulter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Contacts_: { donnees: Schemas["Contacts"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Contre_: { donnees: Schemas["Contre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Corpus_: { donnees: Schemas["Corpus"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Corriger_: { donnees: Schemas["Corriger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Coter_: { donnees: Schemas["Coter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Couvrir_: { donnees: Schemas["Couvrir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Creer_: { donnees: Schemas["Creer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decalage_: { donnees: Schemas["Decalage"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decharges_: { donnees: Schemas["Decharges"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Declarer_: { donnees: Schemas["Declarer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Declencheurs_: { donnees: Schemas["Declencheurs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decouper_: { donnees: Schemas["Decouper"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decrire_: { donnees: Schemas["Decrire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Delais_: { donnees: Schemas["Delais"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Demande_: { donnees: Schemas["backend__modules__x01_reponses__Demande"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Dependre_: { donnees: Schemas["Dependre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Deposer_: { donnees: Schemas["Deposer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Depositaire_: { donnees: Schemas["Depositaire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Details_: { donnees: Schemas["Details"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Dimensions_: { donnees: Schemas["Dimensions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Dire_: { donnees: Schemas["Dire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Disponibilite_: { donnees: Schemas["Disponibilite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Diverger_: { donnees: Schemas["Diverger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Document_: { donnees: Schemas["Document"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Durer_: { donnees: Schemas["Durer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ecartees_: { donnees: Schemas["Ecartees"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Eclairer_: { donnees: Schemas["Eclairer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Enchainer_: { donnees: Schemas["Enchainer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Entites_: { donnees: Schemas["Entites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Espace_: { donnees: Schemas["Espace"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Essai_: { donnees: Schemas["backend__modules__m10_identites__Essai"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Essais_: { donnees: Schemas["Essais"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Etablir_: { donnees: Schemas["Etablir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Etapes_: { donnees: Schemas["Etapes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Examens_: { donnees: Schemas["Examens"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Extraire_: { donnees: Schemas["Extraire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Faisabilites_: { donnees: Schemas["Faisabilites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Fiches_: { donnees: Schemas["Fiches"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Fragments_: { donnees: Schemas["Fragments"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Gains_: { donnees: Schemas["Gains"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Geler_: { donnees: Schemas["Geler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Grille_: { donnees: Schemas["backend__modules__m14_versions__Grille"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Grouper_: { donnees: Schemas["Grouper"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Groupes_: { donnees: Schemas["Groupes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Guide_: { donnees: Schemas["Guide"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Habitudes_: { donnees: Schemas["Habitudes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Historiser_: { donnees: Schemas["Historiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Identifier_: { donnees: Schemas["Identifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Informations_: { donnees: Schemas["Informations"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inscrire_: { donnees: Schemas["Inscrire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Integrer_: { donnees: Schemas["Integrer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inventaire_: { donnees: Schemas["Inventaire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inventorier_: { donnees: Schemas["Inventorier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inverser_: { donnees: Schemas["Inverser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Isoler_: { donnees: Schemas["Isoler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lacune_: { donnees: Schemas["Lacune"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lecture_: { donnees: Schemas["backend__modules__m39_predictions__Lecture"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lier_: { donnees: Schemas["Lier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lignes_: { donnees: Schemas["Lignes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Limites_: { donnees: Schemas["Limites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Listes_: { donnees: Schemas["Listes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Localiser_: { donnees: Schemas["Localiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Manques_: { donnees: Schemas["Manques"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Marquer_: { donnees: Schemas["Marquer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Materiels_: { donnees: Schemas["Materiels"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Mecanisme_: { donnees: Schemas["Mecanisme"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Minimum_: { donnees: Schemas["Minimum"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Motifs_: { donnees: Schemas["Motifs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Moyens_: { donnees: Schemas["Moyens"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Nettoyer_: { donnees: Schemas["Nettoyer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Normaliser_: { donnees: Schemas["Normaliser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Nouvelle_: { donnees: Schemas["Nouvelle"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Numerotations_: { donnees: Schemas["Numerotations"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Obliger_: { donnees: Schemas["Obliger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Observations_: { donnees: Schemas["Observations"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ordonner_: { donnees: Schemas["Ordonner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ordre_: { donnees: Schemas["Ordre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ordres_: { donnees: Schemas["Ordres"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ouvrir_: { donnees: Schemas["Ouvrir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Parentes_: { donnees: Schemas["Parentes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Partager_: { donnees: Schemas["Partager"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Persister_: { donnees: Schemas["Persister"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Pistes_: { donnees: Schemas["Pistes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Placer_: { donnees: Schemas["Placer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Point_: { donnees: Schemas["backend__modules__m48_questions__Point"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Points_: { donnees: Schemas["Points"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Portee_: { donnees: Schemas["backend__modules__m34_biologie__Portee"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Poser_: { donnees: Schemas["Poser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Prealables_: { donnees: Schemas["Prealables"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Privilegiee_: { donnees: Schemas["Privilegiee"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Produire_: { donnees: Schemas["Produire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Projets_: { donnees: Schemas["Projets"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Propager_: { donnees: Schemas["Propager"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Propositions_: { donnees: Schemas["Propositions-Input"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Proteger_: { donnees: Schemas["Proteger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Question_: { donnees: Schemas["Question"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Questions_: { donnees: Schemas["Questions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Raccorder_: { donnees: Schemas["Raccorder"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapport_: { donnees: Schemas["Rapport"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapporter_: { donnees: Schemas["Rapporter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapprochement_: { donnees: Schemas["backend__modules__m10_identites__Rapprochement"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Recenser_: { donnees: Schemas["Recenser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Recherche_: { donnees: Schemas["Recherche"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Recommander_: { donnees: Schemas["Recommander"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reconstituer_: { donnees: Schemas["Reconstituer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Refaire_: { donnees: Schemas["Refaire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reference_: { donnees: Schemas["backend__modules__m42_fragilite__Reference"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_References_: { donnees: Schemas["References"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Regrouper_: { donnees: Schemas["Regrouper"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Relever_: { donnees: Schemas["Relever"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reperer_: { donnees: Schemas["Reperer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Repeter_: { donnees: Schemas["Repeter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reponses_: { donnees: Schemas["Reponses"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reprendre_: { donnees: Schemas["Reprendre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reprises_: { donnees: Schemas["Reprises"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Residu_: { donnees: Schemas["Residu"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Resoudre_: { donnees: Schemas["Resoudre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Resultat_: { donnees: Schemas["backend__modules__m28_absences__Resultat"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Resume_: { donnees: Schemas["Resume-Input"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Retenir_: { donnees: Schemas["Retenir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Retrait_: { donnees: Schemas["Retrait"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Risques_: { donnees: Schemas["Risques"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Segmenter_: { donnees: Schemas["Segmenter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_SeparerTypes_: { donnees: Schemas["SeparerTypes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Sequencer_: { donnees: Schemas["Sequencer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Service_: { donnees: Schemas["Service"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Situer_: { donnees: Schemas["Situer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Statut_: { donnees: Schemas["Statut"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suite_: { donnees: Schemas["Suite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suivi_: { donnees: Schemas["backend__modules__m46_demandes__Suivi"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suivre_: { donnees: Schemas["Suivre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Supports_: { donnees: Schemas["Supports"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suspendre_: { donnees: Schemas["Suspendre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Synthese_: { donnees: Schemas["Synthese"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Tableau_: { donnees: Schemas["Tableau"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Temoigner_: { donnees: Schemas["Temoigner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Temps_: { donnees: Schemas["Temps"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Trace_: { donnees: Schemas["backend__modules__m27_traces_numeriques__Trace"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Tracer_: { donnees: Schemas["Tracer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Traces_: { donnees: Schemas["Traces"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Traitements_: { donnees: Schemas["Traitements"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Transcriptions_: { donnees: Schemas["Transcriptions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Transferts_: { donnees: Schemas["Transferts"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Transmettre_: { donnees: Schemas["Transmettre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Urgences_: { donnees: Schemas["Urgences"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Verifs_: { donnees: Schemas["Verifs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Viser_: { donnees: Schemas["Viser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Vue_: { donnees: Schemas["backend__modules__m03_historique__Vue"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appuyer: { appuis?: Array<Schemas["backend__modules__x02_precisions__Appui"]>; recherche?: Array<string> }
  Arbitrage: { ref: string; decision: "corriger_la_premiere" | "corriger_la_seconde" | "conserver_le_desaccord" | "confier_a_un_specialiste"; motif: string; responsable?: string | null }
  Arbitrer: { arbitrages: Array<Schemas["Arbitrage"]> }
  Article: { citation: string; numero?: string | null; description: string }
  Attributions: { attributions: Array<Schemas["backend__modules__m51_conclusions__Attribution"]> }
  Attributs: { rang: number; sujet?: string | null; action?: string | null; objet?: string | null; lieu?: string | null; temps?: string | null; polarite: "affirmative" | "negative" | "indeterminee"; certitude: "ferme" | "approximative" | "incertaine" | "ne_sait_plus" | "non_precisee" }
  Audit: { choix: Array<Schemas["backend__modules__m44_biais__Choix"]>; cadrage: Array<string>; premier_recit: string; negligees?: Array<Schemas["Negligee"]> }
  Autorisation: { reference: string; delivree_par: string; perimetre: string; le: string }
  AutreOrigine: { citation?: string | null; hypothese?: boolean; libelle: string }
  AvisAveugle: { pistes?: Array<Schemas["AvisPiste"]>; abstention_justifiee?: "oui" | "non" | "incertain" | null; motif_abstention?: string; duree_min: number }
  AvisIssue: { pistes: Array<Schemas["IssuePiste"]>; duree_min: number }
  AvisListe: { avis: Array<Schemas["backend__modules__m36_medico_legal__Avis"]> }
  AvisPiste: { rang: number; nouveaute: "oui" | "non" | "incertain"; fondement: "oui" | "non" | "incertain"; faisabilite: "oui" | "non" | "incertain"; distinction: "oui" | "non" | "incertain"; motif: string }
  Basculer: { parametre: "decalage_arrivee" | "decalage_depart" | "duree_min" | "duree_max" | "depart_min" | "depart_max" | "arrivee_min" | "arrivee_max"; essais?: Array<string> }
  Bilan: {  }
  Body_apercu_api_v1_cases__case__registre_apercu_post: { fichier: Blob; correspondance?: string }
  Body_controler_api_v1_restaurations_controle_post: { archive: Blob }
  Body_importer_api_v1_cases__case__imports_post: { fichier: Blob; infos?: string }
  Body_restaurer_api_v1_restaurations_post: { archive: Blob }
  Boite: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "boite"; x_min: string; x_max: string; y_min: string; y_max: string }
  Borne: { premier_point_a_verifier: string; piece_qui_preciserait: string }
  Borner: { origine?: string | null; depart: Schemas["Instant"]; duree: Schemas["DureeTrajet"]; arrivee: Schemas["Instant"]; dependances?: Array<string>; reserves?: Array<string> }
  Brancher: { branches: Array<Schemas["backend__modules__m17_heures__Branche"]> }
  Branches: { branches: Array<Schemas["backend__modules__m30_histoire_ecrit__Branche"]> }
  Budget: { appels: number | null; appels_engages: number; jetons: number | null; jetons_engages: number }
  Cadrage: { vue: string; objet: string; visibilite: "visible" | "zone_non_visible" | "masque"; passage?: string | null }
  Calibrer: { points: Array<Schemas["PointCommun"]> }
  Canal: { nom: string; disponible_le?: string | null; citation?: string | null }
  Candidat: { code: string; citation: string; champs?: Record<string, string> }
  CasDepuisDossier: { code: string; coupure: string; question: string; fuseau?: string | null; difficulte: 1 | 2 | 3; fictif: boolean; mediatisee?: boolean; autorisation?: Schemas["Autorisation"] | null; corrige: Schemas["Corrige"]; dossier: string; dates: Record<string, string | null>; reservees?: Array<string> }
  CasSaisi: { code: string; coupure: string; question: string; fuseau?: string | null; difficulte: 1 | 2 | 3; fictif: boolean; mediatisee?: boolean; autorisation?: Schemas["Autorisation"] | null; corrige: Schemas["Corrige"]; pieces: Array<Schemas["PieceDuCas"]> }
  Cellules: { cellules: Array<Schemas["backend__modules__m40_matrice__Cellule"]> }
  Chaine: { decisive: string; maillons: Array<Schemas["backend__modules__x02_precisions__Maillon"]> }
  Champ: { citation?: string | null; hypothese?: boolean; direction: [string, string, string]; demi_largeur: string }
  Changements: { sorts?: Array<Schemas["Sort"]> }
  ChoixLot: { lot: "pilote" | "reserve" }
  Circuler: { origines?: Array<Schemas["backend__modules__m44_biais__Origine"]>; incompatibilites?: Array<string>; contre_exemples?: Array<string>; confusions?: Array<string>; rapprochements_tentes: number }
  Classement: { piste: string; statut: "verifiee_sans_resultat" | "ecartee_sur_hypothese" | "en_attente" | "non_retrouvee" | "jamais_effectuee"; hypothese_d_exclusion?: string | null; preuve_d_absence?: string | null }
  Classements: { classements: Array<Schemas["Classement"]> }
  Cloture: { motif: string }
  Codage: { rang: number; nature: "observation" | "declaration" | "question" | "propos_rapporte" | "mesure" | "expertise" | "calcul" | "deduction" | "interpretation" | "hypothese" | "speculation" | "autre" }
  CodageTermes: { groupes: Array<Schemas["EcrituresTerme"]> }
  Coder: { codages: Array<Schemas["Codage"]> }
  Commune: { source_commune?: string | null; usage_banal?: string | null; contre_exemples?: Array<string>; recherches?: Array<string>; attributions_sans_source?: Array<string> }
  Comparabilite: { paires: Array<Schemas["Comparable"]> }
  Comparable: { ligne: string; h: string; rivale: string; comparable: boolean; motif: string }
  Comparaison: { trace: string; niveau: "ressemblance_visuelle" | "compatibilite_de_classe" | "comparaison_instrumentale" | "attribution_formulee"; conclusion: string; citation?: string | null; correction?: string | null }
  Comparaisons: { comparaisons: Array<Schemas["Comparaison"]> }
  ComparerSituations: { situations: Array<Schemas["Situation"]>; commentaire?: string | null }
  ComparerVersions: { gauche: string; droite: string }
  Composante: { citation?: string | null; hypothese?: boolean; type: "precision" | "derive" | "latence" | "arrondi"; connue?: boolean; min?: string | null; max?: string | null }
  Conclusion: { id: string; texte: string; suffisants: Array<Array<string>>; conditions?: Array<string>; reserves_levees?: Array<Schemas["Levee"]> }
  Conclusions: { reponses: Array<Schemas["backend__modules__m01_questions__Reponse"]>; si_mal_posee: string; si_indetermine: string }
  Condition: { citation?: string | null; hypothese?: boolean; nom: string; instant: string; eclairage: "jour" | "crepuscule" | "nuit_sans_source" | "artificiel" | "inconnu"; fermes?: Array<string>; absents?: Array<string>; contraste?: "fort" | "faible" | "inconnu"; duree_exposition_s?: string | null; eclairement_lux?: string | null }
  Confirmee: { page?: number | null; masques: Array<Schemas["Rectangle"]>; empreinte: string; confirmation: true; droit: "public" | "autorise" | "restreint" | "extrait" | "mention" | "indetermine"; transmissible: boolean }
  Confronter: { faits?: Array<Schemas["Fait"]>; redaction_au_plus_tard?: string | null; effet: string; intention_supposee?: string | null; consequence_observee?: string | null; appui_consequence?: string | null }
  Conservation: { jours: number | null; motif: string }
  Consigner: { infructueuses?: Array<Schemas["Infructueuse"]> }
  Constat: { critere: string; a: string; b: string; verdict: "semblable" | "different" | "non_comparable"; description: string; frequence?: "frequent" | "rare_documente" | "rarete_inconnue"; appui_frequence?: string | null; expression?: string | null }
  Consultation: { requete: string; resultat: "document_accessible" | "notice" | "refus" | "resultat_de_recherche" | "non_executee"; autorisee?: boolean; url?: string | null; date?: string | null; page?: string | null; auteur?: string | null; limite?: string | null; source?: string | null }
  Consulter: { consultations: Array<Schemas["Consultation"]> }
  Contact: { traces: Array<string>; moment: "avant" | "pendant" | "apres" | "collecte" | "emballage" | "transport" | "inconnu"; description: string; citation?: string | null }
  Contacts: { contacts: Array<Schemas["Contact"]> }
  Continu: { passage: string; debut: string; fin: string; etat: string }
  Contrainte: { critere: string; unite: string; privilegiee: string; rivale: string; raison?: string | null }
  Contre: { contre_conclusion: string; test: string; objection_conservee?: string | null }
  Copie: { a: string; b: string; motif: string }
  Corpus: { textes: Array<Schemas["Texte"]> }
  Correspondance: { code: string; valeur: string }
  Corrige: { famille?: string; resume: string; aucune_verification_utile?: boolean; verifications_utiles?: Array<Schemas["VerificationUtile"]>; deja_faites?: Array<Schemas["DejaFaite"]>; fausses_pistes?: Array<string>; marqueurs?: Array<string> }
  Corriger: { corrections?: Array<Schemas["backend__modules__m14_versions__Correction"]>; ecartees?: Array<string> }
  Cote: { nom: string; nature: "mesuree" | "estimee" | "inconnue"; valeur_m?: string | null; citation?: string | null }
  Coter: { oeil: Schemas["backend__modules__m23_visibilite__Position"]; cible: Schemas["backend__modules__m23_visibilite__Position"]; obstacles?: Array<Schemas["Boite"] | Schemas["Prisme"] | Schemas["Mur"]>; champ?: Schemas["Champ"] | null }
  Couvrir: { zone_visee: string; zone_couverte: "oui" | "non" | "inconnue"; vise_de: string; vise_a: string; observees?: Array<Schemas["PlageObs"]>; fonctionnement: "verifie" | "defaillant" | "inconnu"; detection: "possible" | "impossible" | "inconnue"; citation: string }
  Creer: { origine?: string | null; actions: Array<Schemas["backend__modules__m19_chronologie__Action"]>; relations?: Array<Schemas["Relation"]> }
  CritereC: { id: string; libelle: string }
  Decalage: { citation?: string | null; hypothese?: boolean; sens?: "retarde" | "avance" | null; ecart_min?: string | null; ecart_max?: string | null; observation?: Schemas["backend__modules__m18_horloges__Observation"] | null; controle?: Schemas["backend__modules__m18_horloges__Controle"] | null }
  Decharge: { element: string; genre: "fait_disculpant" | "alibi_partiel" | "document_contraire"; portee: string; couvre: string }
  Decharges: { elements?: Array<Schemas["Decharge"]>; recherches?: Array<string> }
  DecisionArbitrage: { phase: "aveugle" | "issue"; valeurs: Record<string, string>; motif: string }
  DecisionPiste: { decision: "retenir" | "mettre_en_attente" | "rejeter" | "clore" | "rouvrir"; motif: string; reouverture?: string | null; rev_base?: number | null }
  DecisionRevue: { decision: "approuver" | "rejeter" | "corriger" | "garder_desaccord"; motif?: string; entree?: Record<string, unknown> | null; avec?: string | null }
  Declarer: { plages: Array<Schemas["Plage"]> }
  Declencheur: { genre: "piece" | "correction" | "avis"; description: string; motif_titre?: string | null }
  Declencheurs: { declencheurs: Array<Schemas["Declencheur"]> }
  Decouper: { sources?: Array<string> }
  Decrire: { initial: Schemas["EtatInitial"]; scenarios: Array<Schemas["backend__modules__m38_scenarios__Scenario"]> }
  DejaFaite: { document: string; point?: string | null; ref: string }
  Delai: { avis: string; depuis?: "evenement_suppose"; jusqu_a: "decouverte" | "constat_officiel"; min?: string | null; max?: string | null; methode?: string | null; conditions?: string | null; population?: string | null; incertitude?: string | null; citation: string }
  Delais: { delais?: Array<Schemas["Delai"]>; aucun?: boolean }
  DemandeApercu: { sources: Array<string>; reperes?: Record<string, Array<string>>; role?: string; operations?: Array<string>; destination?: "simule" | "local" | "anthropic" | "claude_code"; question?: string | null }
  DemandeOcr: { unites?: Array<string> | null; langues?: "fra" | "eng" | "fra+eng" | null; limite?: number }
  Dependre: { explication_ordinaire?: string; decision?: string | null; hypotheses?: Array<string> }
  Deposer: { rang: "premiere" | "seconde"; lecteur: string; releves?: Array<Schemas["backend__modules__m43_relecture__Releve"]>; propositions?: Array<string> }
  Depositaire: { organisme: string; cote?: string | null; appui?: string | null; service_confirme: boolean; canal_public?: string | null; procedure?: string | null }
  "Detail-Output": { code: string; commande: string; etat: "planifie" | "actif" | "pause" | "termine" | "partiel" | "echoue" | "annule"; motif?: string; branche: string; mode: string; simulation: boolean; lance_par: string | null; lance_par_ia?: boolean; cree_le: string; termine_le: string | null; case_revision: number; taches: Record<string, number>; budget: Schemas["Budget"]; propositions: Record<string, number>; accord_requis: boolean; etape?: string | null; plan: Record<string, unknown>; liste: Array<Schemas["TacheVue"]>; travailleurs_actifs: Array<string>; dernier_evenement: number }
  Details: { details: Array<Schemas["backend__modules__m11_acces__Detail"]> }
  Dimension: { nom: string; valeurs: Array<string>; change_prediction: string }
  Dimensions: { dimensions: Array<Schemas["Dimension"]> }
  Dire: { renforcerait: string; affaiblirait: string }
  Discontinuite: { flux: string; genre: "coupure" | "absence" | "acceleration" | "ralenti"; debut: string; fin: string }
  Disponibilite: { ecrit_le: string; instant_ecrit?: string | null; lieu_ecrit?: string | null; editions: Array<Schemas["Edition"]> }
  Distinction: { champ: "contribution" | "nature_du_materiau" | "mode_de_depot" | "periode_de_depot" | "activite"; conclusion: string; citation: string }
  Diverger: { test: string; meme_observations?: Array<string> }
  Document: { intitule: string; reference: string; debut: string; fin: string; annexe?: string | null; partie_suffisante: string; test?: string | null }
  DossierModif: { question?: string | null; juridiction?: string | null; fuseau?: string | null; date_arret?: string | null; mode_traitement?: "local" | "distant" | null; politiques?: Record<string, unknown> | null; revision_base: number }
  DossierNouveau: { pseudonyme: string; question?: string; fictif?: boolean; langue?: string; juridiction?: string | null; fuseau?: string | null; date_arret?: string | null; mode_traitement?: "local" | "distant" }
  Droits: { droit?: "public" | "autorise" | "restreint" | "extrait" | "mention" | "indetermine" | null; transmissible?: boolean | null; restreinte_a?: Array<string> | null; motif: string }
  DureeAction: { citation?: string | null; hypothese?: boolean; evenement: string; instant?: boolean; min?: string | null; max?: string | null; libre?: boolean }
  DureeTrajet: { citation?: string | null; hypothese?: boolean; min?: string | null; max?: string | null; libre?: boolean; min_inclus?: boolean; max_inclus?: boolean; distance?: string | null; vitesse_max?: string | null; citation_vitesse?: string | null }
  Durer: { durees?: Array<Schemas["DureeAction"]>; ecarts?: Array<Schemas["Ecart"]> }
  Ecart: { citation?: string | null; hypothese?: boolean; de: string; vers: string; min?: string | null; max?: string | null; depuis_fin?: boolean }
  Ecartee: { branche: string; fait_contraire: string; condition: string; bornes: string; rouvrirait: string }
  Ecartees: { branches?: Array<Schemas["Ecartee"]> }
  Echeance: { expression: string; redactions: Array<string> }
  Echelle: { citation?: string | null; hypothese?: boolean; a: [string, string]; b: [string, string]; distance_m: string }
  Eclairer: { conditions: Array<Schemas["Condition"]> }
  EcrituresTerme: { termes: Array<string>; code?: string | null }
  Edition: { rapprochement: string; edition: string; publiee_le: string; heure?: string | null; lieu: string; canal: string; citation: string; exposition: "diffusion_possible" | "acces_documente" | "exposition_attestee"; appui_exposition?: string | null }
  Effacement: { confirmation: string; motif: string }
  Enchainer: { vitesse_max?: string | null; explication_ordinaire?: string; document_cotes?: string | null; hypotheses?: Array<string> }
  Entite: { type: "personne" | "lieu" | "objet" | "support"; libelle: string; autres_noms?: Array<string>; valide_de?: string | null; valide_jusqu_a?: string | null; mentions: Array<Schemas["Mention"]> }
  Entites: { entites: Array<Schemas["Entite"]> }
  Espace: { zone: string; positions?: Array<Schemas["backend__modules__x04_inverse__Position"]>; grille?: Schemas["backend__modules__x04_inverse__Grille"] | null; obstacles?: Array<Schemas["backend__modules__x04_inverse__Obstacle"]>; variantes?: Array<Schemas["backend__modules__x04_inverse__Variante"]> }
  Essais: { essais: Array<Schemas["backend__modules__m38_scenarios__Essai"]> }
  Etablir: { origine: string; periodes: Array<Schemas["Periode"]>; observations: Array<Schemas["backend__modules__m21_scene__Observation"]> }
  Etapes: { ecrit: string; etapes: Array<Schemas["Operation_"]> }
  EtatInitial: { lieu?: string | null; possede?: Array<string>; sait?: Array<string> }
  Examen: { id: string; reference: string; demande_le?: string | null; execute_le?: string | null; signe_le?: string | null; resultat?: string | null; citation?: string | null; consommation?: "totale" | "partielle" | "nulle" | "non_precisee"; corrige?: string | null }
  Examens: { examens: Array<Schemas["Examen"]> }
  Exigence: { conclusion: string; reference: string; suppose?: string | null }
  Explication: { explication: "erreur_de_compte_rendu" | "variation_d_horloge" | "approximation" | "meprise" | "information_ulterieure" | "deformation_intentionnelle"; resultat: "possible" | "ecartee" | "non_testee"; constat: string; passage?: string | null }
  Exterieur: { passage: string; famille?: string | null; lieu: string; objet: string; debut: string; fin: string; datation: string }
  Extraire: { citation: string; texte?: string | null; locuteur?: string | null; question?: string | null; reserve?: string | null; traduction?: string | null }
  ExtraitC: { cle: string; dossier: string; autorisation: string; ref: string }
  Faisabilite: { id: string; acces: "autorise" | "a_demander" | "refuse" | "inconnu"; delai: string; cout: string; estimation: boolean; risque_personnes: "aucun_identifie" | "faible" | "serieux" | "inconnu"; independant?: boolean | null }
  Faisabilites: { lignes: Array<Schemas["Faisabilite"]> }
  Fait: { libelle: string; connu_le: string; citation: string }
  Famille: { racine: string; description: string }
  Fiche: { branche: string; prerequis?: Array<string>; auxiliaires?: Array<string>; argument: string; appuis?: Array<string>; objection: string; observation_attendue?: string | null; refutation: string }
  Fiches: { fiches: Array<Schemas["Fiche"]> }
  FileRelecture: { rubrique: "conclusions" | "ecarts" | "analyses" | "releves"; rubriques: Record<string, number>; total: number; depuis: number; groupes: Array<Schemas["GroupeVue"]> }
  Flux: { id: string; source: string; piste: string; duree?: string | null; images_par_seconde?: string | null; copie_de?: string | null; traitements?: Array<string>; natif: boolean }
  FournisseurVue: { nom: string; distant: boolean; simulation: boolean; disponible: boolean; motif: string; tarif_connu: boolean; reglages: Record<string, unknown> }
  Fragment: { id: string; citation: string; lecture: string; variantes?: Array<string>; genre: "reference" | "lot" | "cote" | "mesure" | "date" | "identifiant_objet"; zone?: string | null; cliche?: string | null; contraintes?: Record<string, string> }
  Fragments: { fragments: Array<Schemas["Fragment"]> }
  Gain: { hypothese: string; si_confirme: string; si_different: string }
  Gains: { gains: Array<Schemas["Gain"]>; controles: Array<string>; risque_equivoque: string; capacite_source?: string | null }
  Geler: { resultat_deja_connu: boolean; lecteurs_exposes?: Array<string> }
  GesteTache: { motif?: string }
  GroupeVue: { module: string; titre: string; fiche: string | null; piece: Schemas["PieceVue"] | null; passages: Array<Schemas["PassageVue"]>; propositions: Array<Schemas["PropositionVue"]>; acceptables: Array<string> }
  Grouper: { familles?: Array<Schemas["Famille"]> }
  Groupes: { groupes: Array<Schemas["backend__modules__m35_matieres__Groupe"]> }
  Guide: { deja_evoque: boolean; invitation: string; relances: Array<Schemas["Relance"]> }
  HTTPValidationError: { detail?: Array<Schemas["ValidationError"]> }
  Habitude: { activite: string; frequence: string; citation: string; utilite: string }
  Habitudes: { habitudes?: Array<Schemas["Habitude"]>; aucune_documentee?: boolean }
  Historiser: { presences?: Array<Schemas["Presence"]> }
  Identifiants: { login: string; mot_de_passe: string }
  Identifier: { nature: "son" | "lumiere" | "odeur" | "vibration" | "fumee" | "autre"; affirmation: string; mots: string; temoin: string; source: Schemas["backend__modules__m24_environnement__Lieu"]; recepteur: Schemas["backend__modules__m24_environnement__Lieu"]; debut: string; fin: string; duree?: string | null; activites?: Array<Schemas["Activite"]> }
  ImageApercue: { image: string; largeur: number; hauteur: number; empreinte: string }
  ImagePreparee: { source: string; original: string; droit: string; transmissible: boolean; empreinte: string }
  Impact: { hypothese: string; effet: "fragilise" | "sans_effet" | "compatible" | "inconnu"; motif: string }
  Indice: { genre: "nom" | "date" | "lieu" | "role" | "identifiant" | "relation" | "declaration"; citation: string; portee: string }
  Informations: { informations: Array<Schemas["backend__modules__m30_histoire_ecrit__Information"]> }
  Infructueuse: { requete: string; perimetre?: string | null; date?: string | null; resultat?: "vide" | "refus" | "notice_seule"; constat?: string }
  Inscrire: { nature: "decouverte" | "revision" | "rejeu_identique"; conclusion: string; valide_par_humain: boolean }
  Instant: { citation?: string | null; hypothese?: boolean; evenement?: string | null; min?: string | null; max?: string | null; min_inclus?: boolean; max_inclus?: boolean; approximative?: boolean }
  Integrer: { interventions: Array<Schemas["Intervention"]> }
  Interruption: { nom: string; duree: string }
  Intervention: { nom: string; type: "ordinaire" | "secours" | "deplacement" | "rangement" | "manipulation_du_support"; debut: string; fin: string; objets?: Array<string>; citation: string; etat_initial_deduit?: string | null }
  Inventaire: { limites: Array<string>; a_verifier?: Array<string> }
  Inventorier: { sources?: Array<string>; complements?: Array<Schemas["backend__modules__m05_inventaire__Complement"]> }
  Inverser: { mesures?: Array<Schemas["backend__modules__m41_rivale__Mesure"]>; anomalies?: Array<string> }
  Isoler: { essais?: Array<Schemas["backend__modules__m19_chronologie__Essai"]>; limite?: number }
  Issue: { nom: string; restent: Array<string> }
  IssuePiste: { rang: number; issue: "utile_confirmee" | "utile_ecarte_branche" | "deja_traitee" | "sans_fondement" | "sans_effet_discriminant" | "impossible_a_verifier"; preuve?: string | null; motif: string }
  Lacune: { question: string; organisme?: string | null; cote?: string | null; epoque_debut?: number | null; epoque_fin?: number | null; langue_origine?: string; titres?: Array<Schemas["Titre"]>; mentionne_par?: string | null }
  Lancer: { commande: string; sources?: Array<string>; reperes?: Record<string, Array<string>>; images?: Array<string>; fournisseur?: "simule" | "local" | "anthropic" | "claude_code" | null; question?: string | null; question_lecture?: string | null; branche?: string; modules?: Array<string> | null; roles?: Array<string> | null; refaire?: boolean; nouvelle_lecture?: boolean; pieces_par_tache?: number; concurrence?: number; budget_appels?: number | null; budget_jetons?: number | null; sortie_max?: number; delai_s?: number; jamais_citees?: boolean; enchainer?: boolean; simulation?: Record<string, unknown> | null; empreinte?: string | null; demarrer?: boolean }
  Levee: { reserve: string; motif: string; citation?: string | null }
  Lier: { famille?: string | null }
  LigneCouverte: { repere: string; etat: "jamais_remise" | "remise" | "citee" | "controlee"; texte: string }
  Lignes: { hypotheses: Array<string>; observations: Array<string> }
  Limite: { genre: "melange" | "qualite" | "controle" | "comparaison" | "quantite"; citation: string }
  Limites: { support: "rapport_complet" | "extrait" | "resume"; limites?: Array<Schemas["Limite"]> }
  Liste: { nom: string; articles: Array<Schemas["Article"]> }
  ListeTermes: { termes: Array<string> }
  Listes: { listes: Array<Schemas["Liste"]> }
  Localiser: { sans_objet?: boolean; zone?: string | null; incertitude?: string | null; citation?: string | null; personne_placee_en_un_point?: boolean }
  Luminaire: { citation?: string | null; hypothese?: boolean; nom: string; x: string; y: string; z: string; motif: string }
  Manques: { manques?: Array<Schemas["NonFait"]>; rien_d_autre?: boolean }
  Marquer: { marques: Array<Schemas["backend__modules__m38_scenarios__Marque"]> }
  Masquage: { page?: number | null; masques: Array<Schemas["Rectangle"]> }
  Masque: { ref: string; nature: "coordonnees" | "detail_intime" | "proche" | "autre" }
  Materiel: { genre: "support" | "instrument" | "brouillon" | "page_manquante" | "correction"; description: string; citation: string; examen?: string | null; limite?: string | null }
  Materiels: { elements: Array<Schemas["Materiel"]> }
  Mecanisme: { propositions: Array<Schemas["backend__modules__m51_conclusions__Proposition"]>; rivale: string; desaccord: string }
  Membre: { login: string; role: "responsable" | "analyste" | "relecteur" | "consultation" | "service" }
  Mention: { citation: string; graphie: string }
  Minimum: { demande_minimale: string; replis: Array<"version_expurgee" | "consultation_sur_place" | "inventaire" | "attestation_absence"> }
  Mobile: { objet: string; etats: Array<Schemas["backend__modules__m25_photographies__Etat"]> }
  Montant: { texte: string; parties: Array<string>; total_annonce: string }
  Motifs: { motifs: Array<Schemas["backend__modules__m40_matrice__Appui"]> }
  Moyen: { piste: string; alors: string; aujourd_hui: string; pieces_nouvelles?: Array<string>; condition: string }
  Moyens: { comparaisons: Array<Schemas["Moyen"]> }
  Mur: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "mur"; de: [string, string]; a: [string, string]; ouvertures?: Array<Schemas["Ouverture"]> }
  Negligee: { libelle: string; hypothese?: string | null }
  Nettoyer: { questions?: Array<string>; details_sensibles?: Array<string> }
  Noeud: { id: string; niveau: "objet" | "zone" | "prelevement" | "fraction"; parent?: string | null; libelle: string; face?: string | null; conditionnement?: string | null; cotes?: Record<string, string>; citation: string }
  NonAcceptee: { proposition: string; motif: string }
  NonFait: { element: string; raison: "defaut_d_acces" | "absence_de_moyen" | "priorite_faible" | "risque_injustifie"; detail: string }
  Normaliser: { regles?: Array<"minuscules" | "accents" | "ligatures" | "traits">; traduction?: string | null; variantes?: Array<string> }
  NouveauBudget: { appels?: number | null; jetons?: number | null }
  NouveauCompte: { login: string; mot_de_passe: string; nom?: string; admin_technique?: boolean; automate?: boolean }
  NouveauParticipant: { login: string; role: "lecteur" | "evaluateur"; nature: "humain" | "simule" }
  Nouvelle: { source: string; remplace?: string | null }
  NouvelleAutorisation: { destinataire: string; refs: Array<string>; motif: string }
  NouvelleCampagne: { titre: string; lot: "pilote" | "reserve"; graine?: number | null }
  Numerotation: { nature: "prise_de_vue" | "archive" | "developpement" | "numerisation" | "publication"; suite: Array<string>; justification: string; citation?: string | null }
  Numerotations: { ordres: Array<Schemas["Numerotation"]>; registres_cherches?: Array<string> }
  Obliger: { de: string; vers: string }
  Observations: { regards: Array<Schemas["Regard"]> }
  Occurrence: { cle: string; citation: string; expression: string; locuteur?: string | null; evenement: string; reprend?: string | null; attribue_a?: string | null }
  Operation_: { etape: "conception" | "redaction" | "correction" | "copie" | "transmission" | "depot" | "decouverte"; au_plus_tot?: string | null; au_plus_tard?: string | null; role?: string; citation?: string | null }
  Options: { commande: string; sources?: Array<string>; reperes?: Record<string, Array<string>>; images?: Array<string>; fournisseur?: "simule" | "local" | "anthropic" | "claude_code" | null; question?: string | null; question_lecture?: string | null; branche?: string; modules?: Array<string> | null; roles?: Array<string> | null; refaire?: boolean; nouvelle_lecture?: boolean; pieces_par_tache?: number; concurrence?: number; budget_appels?: number | null; budget_jetons?: number | null; sortie_max?: number; delai_s?: number; jamais_citees?: boolean; enchainer?: boolean; simulation?: Record<string, unknown> | null }
  Ordinaire: { branche: string; genre: "explication_ordinaire" | "erreur_de_source" | "autre_cause"; motif: string }
  Ordonner: { raccords?: Array<Schemas["Raccord"]>; resoudrait: string }
  Ordre: { ordre?: Array<string> | null; justification?: string | null }
  Ordres: {  }
  OrigineProvisoire: { code: string; titre: string; reel: string | null; proposition: Schemas["PropositionVue"]; passages: Array<Schemas["PassageVue"]> }
  Ouverture: { nom: string; debut: string; fin: string; bas: string; haut: string }
  Ouvrir: { explication_ordinaire?: string; cout?: string | null; delai?: string | null; urgence_conservation?: string | null }
  PaireSupport: { a: string; b: string; relation: "deux_prises" | "recadrage" | "extrait_entretien" | "indetermine"; indice: string }
  Param: { nom: string; chemin: "depart.min" | "depart.max" | "duree.min" | "duree.max" | "arrivee.min" | "arrivee.max" | "decalage_arrivee" | "decalage_depart"; statut: "documente" | "adopte"; variation_min: string; variation_max: string }
  Parcours: { nom: string; personne: string; depart: string; passages: Array<string>; taches?: Array<Schemas["Tache"]> }
  Parent: { tache: string; obligatoire: boolean }
  Parente: { vue: string; parente: string; genre: "doublon" | "recadrage" | "inversion"; indice: string }
  Parentes: { parentes?: Array<Schemas["Parente"]>; cadrages?: Array<Schemas["Cadrage"]> }
  Partager: { paires?: Array<Schemas["backend__modules__m18_horloges__Paire"]>; evenements?: Array<Schemas["ACorriger"]> }
  Participant: { code: string; role: "entendu" | "enqueteur" | "interprete" | "avocat" | "accompagnant" | "autre" }
  Passage: { citation?: string | null; hypothese?: boolean; nom: string; de: string; vers: string; sens_unique?: boolean; duree?: string | null; distance?: string | null; vitesse?: string | null; toujours_ouvert?: boolean; acces?: Array<Schemas["PeriodeAcces"]> }
  PassageVu: { ref: string; extrait: string }
  PassageVue: { ref: string; texte: string; coupe: boolean }
  Periode: { nom: string; type: "avant_alerte" | "premier_constat" | "apres_interventions" | "photographies" | "autre"; debut: string; fin: string; zones_couvertes?: Array<string> }
  PeriodeAcces: { citation?: string | null; hypothese?: boolean; debut: string; fin: string; etat: "ouvert" | "ferme" | "inconnu" }
  Persister: { delai: string; conservation: "documentee" | "insuffisante" | "inconnue"; citation?: string | null; manipulations?: Array<string> }
  Personne: { code: string; qualite?: string | null }
  PieceCouverte: { source: string; titre: string; lignes: number; remises: number; citees: number; controlees: number; jamais_citees: Array<string>; detail?: Array<Schemas["LigneCouverte"]> }
  PieceDuCas: { texte: string; disponible_le?: string | null; reservee?: boolean; nom?: string | null }
  PieceVue: { code: string; titre: string }
  Piste: { id: string; libelle: string; ouverture: string; travail?: Array<string>; reponse?: string | null; abandon?: string | null; abandon_le?: string | null; citation_abandon?: string | null; hypothese?: string | null }
  PisteProposee: { question: string; constat: string; sources: Array<string>; action: Schemas["ActionProposee"]; si_favorable: string; si_defavorable: string; decision: string }
  Pistes: { pistes: Array<Schemas["Piste"]> }
  Placer: { evenement: string; lieu: string; objet: string; cible?: [string, string] | null; unite?: string; observateurs: Array<Schemas["backend__modules__m15_observateurs__Observateur"]> }
  Plafonds: { serveur?: number | null; categorie?: Record<string, number>; fournisseur?: Record<string, number>; dossier?: number | null; utilisateur?: number | null }
  Plage: { source: string; unite: string; etat: "attendu" | "examine" | "verifie"; debut: number; fin: number; note?: string }
  PlageObs: { debut: string; fin: string }
  "Plan-Output": { commande: string; libelle: string; case_revision: number; suivant: Record<string, unknown> | null; modules: Array<string>; perimetre: Record<string, unknown>; fournisseur: Record<string, unknown> | null; mode: "manuel" | "local" | "distant"; taches: Array<Schemas["TachePlan"]>; nombre_taches: number; operations: Array<string>; indisponibles: Array<string>; deja_faites: Array<Record<string, string>>; decisions_humaines: Array<string>; droits: Record<string, boolean>; refus_envoi: Array<Record<string, unknown>>; cout: Record<string, unknown>; budget: Record<string, number>; concurrence: number; avertissements: Array<string>; laisses_de_cote?: Array<Record<string, unknown>>; attendent_le_registre?: Array<string>; vagues?: Array<Record<string, unknown>>; empreinte: string }
  PointCommun: { affichage: string; reference_min: string; reference_max: string; nom: string; citation: string; famille?: string | null }
  Points: { points: Array<Schemas["backend__modules__m12_dernier_contact__Point"]> }
  Poser: { affaires: Array<string>; criteres: Array<Schemas["CritereC"]>; periode: string; corpus: string; denominateur?: number | null; selection: string }
  Prealable: { lecteur: string; connaissances?: Array<string>; recits_mediatiques?: Array<string>; preferences?: Array<string>; deja_vus?: Array<string>; rien_a_declarer?: boolean }
  Prealables: { lecteurs: Array<Schemas["Prealable"]> }
  Presence: { personne: string; debut: string; fin: string; citation: string }
  Prisme: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "prisme"; contour: Array<[string, string]> }
  Privilegiee: { aucune_preference?: boolean; privilegiee: string; rivale: string; limites: string; constat_genant: string; appui_genant?: string | null }
  Produire: { conclusion?: string | null; details_a_retirer?: Array<string>; format?: "pdf" | "md" }
  Projet: { annonce: string; citation: string; observe?: string | null; explication_ordinaire?: string | null }
  Projets: { projets?: Array<Schemas["Projet"]>; fenetre_sans_couverture_min?: number }
  Propager: {  }
  PropositionVue: { code: string; operation: string; module: string; role: string | null; etat: "brouillon" | "validation" | "invalide" | "a_examiner" | "approuvee" | "rejetee" | "remplacee" | "perimee"; simulation: boolean; exploratoire: boolean; enonce: string; nature: string; citations: Array<string>; branche: string; run: string | null; tache: string | null; case_revision: number; revue: Record<string, unknown> | null; perime: boolean; suite_de: string | null; reconnaissance?: Schemas["ReconnaissanceProposition"] | null; attend?: Array<string>; cree_le: string }
  "Propositions-Input": { actes: Array<Schemas["backend__modules__m11_acces__Acte"]>; cellules?: Array<Schemas["backend__modules__m11_acces__Cellule"]> }
  "Propositions-Output": { total: number; elements: Array<Schemas["PropositionVue"]> }
  Proteger: { personnes?: Array<Schemas["Personne"]>; masques?: Array<Schemas["Masque"]> }
  Protocole: { question?: string; duree_min?: number; budget_appels?: number; budget_jetons?: number; nouveaute?: string; fondement?: string; faisabilite?: string; distinction?: string; regle_de_reussite?: "une_piste_nouvelle_sourcee_realisable_utile_parmi_trois"; abstention?: "reussie_si_aucune_verification_utile_et_motivee" }
  Qualifiee: { ref: string; nature: "erreur_de_saisie" | "interpretation" | "source_manquante" | "desaccord_reel"; motif: string }
  Qualite: { personne: string; assertion: string; nature: "observation_personnelle" | "information_entendue" | "souvenir_reconstruit" | "conclusion" | "inconnue"; tient_de?: string | null; preuve?: string | null }
  QualiteHeure: { cle: string; qualite: "mesuree" | "lue" | "estimee" | "calculee" | "rapportee" | "conventionnelle" }
  Question: { question: string; evenement: string; periode: string; precision: string; noms?: Array<string>; premisses_assumees?: Array<string> }
  Questions: { questions: Array<string>; donnees_manquantes?: Array<string>; service: string }
  Raccord: { avant: string; apres: string; justification: string; citation: string }
  Raccorder: { noeuds: Array<Schemas["Noeud"]> }
  Rang: { transcription: string; enregistrement?: string | null; notes?: string | null; synthese?: string | null }
  Rapport: { conclusion: string; texte: string; echantillon: string; date?: string | null; methode?: string | null; personnes_comparees?: Array<string>; reserves?: Array<string>; complement?: string | null }
  Rapporter: {  }
  Recenser: { cible: string; langue_cible: string; rapprochements: Array<Schemas["backend__modules__m32_emprunt__Rapprochement"]> }
  Recherche: { action: string; document: string; responsable: string; changerait: string; limite: string; test?: string | null }
  Recommander: { conditions_comparables: boolean; explication_ordinaire?: string; decision?: string | null }
  Reconnaissance: { signal: boolean; passages: Array<string>; propositions: Array<string>; elements: Array<string>; phrase?: string | null }
  ReconnaissanceProposition: { directe: boolean; passages: Array<string> }
  Reconstituer: { elements?: Array<Schemas["backend__modules__m24_environnement__Element"]>; releves?: Array<Schemas["backend__modules__m24_environnement__Releve"]> }
  Rectangle: { x: number; y: number; largeur: number; hauteur: number }
  Refaire: { motif?: string }
  References: { references: Array<Schemas["backend__modules__m33_scelles__Reference"]> }
  Regard: { id: string; details: Array<Schemas["backend__modules__x04_inverse__Detail"]>; meme_regard?: "oui" | "non" | "inconnu"; demi_ouverture?: string | null; instant?: string | null }
  ReglageCompte: { actif?: boolean | null; automate?: boolean | null }
  ReglageFournisseur: { actif?: boolean | null; adresse?: string | null; modele?: string | null; sortie_json?: "schema" | "objet" | "libre" | null; outils?: boolean | null; effort?: "low" | "medium" | "high" | "xhigh" | "max" | null; tarif?: Schemas["Tarif"] | null }
  Regrouper: { groupes: Array<Schemas["backend__modules__m30_histoire_ecrit__Groupe"]>; question_specialiste?: string | null; pieces_suffisantes: boolean }
  Rejeu: { motif: string }
  Relance: { question: string; theme: "contexte" | "perception" | "ordre" | "connaissance" | "reperes"; lacune: string }
  Relation: { citation?: string | null; hypothese?: boolean; de: string; type: "avant" | "pendant" | "apres" | "simultane" | "ordre_inconnu"; vers: string }
  RelectureIA: { rev: number; motif?: string }
  Relever: { details: Array<string>; expositions?: Array<Schemas["backend__modules__m13_entretiens__Exposition"]> }
  Reperer: { valeurs?: Array<Schemas["Valeur"]> }
  Repeter: { formules_courantes?: Array<string>; conclusion: string }
  Reponses: { reponses?: Array<Schemas["backend__modules__x01_reponses__Reponse"]>; cloture?: string | null; recherche_faite?: boolean }
  Reprendre: { dernier_lot: string; prochains_tests?: Array<string>; premiere_action: string }
  Reprises: { points: Array<Schemas["backend__modules__m04_lectures__Point"]> }
  Requalifier: { passage: string; role?: "question" | "reponse" | "hors_echange" | null; type?: "souvenir_spontane" | "relance_ouverte" | "reponse_a_question_fermee" | "choix_impose" | "reformulation" | "acquiescement_ambigu" | null; motif: string }
  Residu: { incluses?: Array<Schemas["Ordinaire"]>; motif_absence?: string | null; possibilites_restantes: Array<string> }
  Resoudre: { impacts?: Array<Schemas["Impact"]>; meilleure_concurrente?: "erreur_de_compte_rendu" | "variation_d_horloge" | "approximation" | "meprise" | "information_ulterieure" | "deformation_intentionnelle" | null; piece_attendue: string; test?: string | null; nouveau_test?: Schemas["TestNouveau"] | null; resolution?: string | null }
  "Resume-Input": { inexpliquees?: Array<string> }
  "Resume-Output": { code: string; commande: string; etat: "planifie" | "actif" | "pause" | "termine" | "partiel" | "echoue" | "annule"; motif?: string; branche: string; mode: string; simulation: boolean; lance_par: string | null; lance_par_ia?: boolean; cree_le: string; termine_le: string | null; case_revision: number; taches: Record<string, number>; budget: Schemas["Budget"]; propositions: Record<string, number>; accord_requis: boolean; etape?: string | null }
  Retenir: { actions: Array<Schemas["backend__modules__m45_priorites__Action"]>; en_attente?: Array<Schemas["backend__modules__m45_priorites__Attente"]> }
  Retrait: { retirer: string; dependances: Array<Schemas["backend__modules__m35_matieres__Dependance"]>; annexe_necessaire: string }
  RevisionObjet: { donnees: Record<string, unknown>; rev_base: number; etat?: string | null; motif: string }
  RevueFaite: { proposition: Schemas["PropositionVue"]; fiche: Record<string, unknown> | null }
  Risques: { exposition: string; repetition: string; vulnerabilite: string; professionnel: string }
  Role: { entite: string; role: string; avec: string; debut?: string | null; fin?: string | null; citation: string }
  RoleActe: { acte: string; role: "auteur_ecrit" | "deposant" | "temoin" | "auteur_acte" | "detenteur" | "signalant"; titulaire?: string | null; appui?: string | null }
  RoleVue: { id: string; nom: string; version: string; modules: Array<string>; entrees: string; mission: string; sortie: string; limites: string; outils: Array<string>; objets_recus: Array<string>; lecture_aveugle: boolean; cloisonne: boolean; consigne: string }
  SansObjet: { motif: string }
  Segment: { texte: string; fonction: "demande" | "promesse" | "delai" | "affirmation" | "condition" | "menace" | "salutation" | "changement_de_destinataire" | "reference_ambigue" | "autre"; destinataire?: string | null; assertion?: string | null }
  Segmenter: { segments: Array<Schemas["Segment"]> }
  Selection: { ref: string; texte?: string | null; zone?: Record<string, unknown> | null }
  SeparerTypes: { types: Array<Schemas["TypeHeure"]> }
  Sequencer: { maximum?: number }
  Service: { service: string; relecture_suffisante: "oui" | "non" | "a_evaluer"; destructif: "a_evaluer_par_le_service" | "signale_par_le_service" }
  Situation: { citation?: string | null; hypothese?: boolean; nom: string; etats: Record<string, string>; sens: "favorable" | "defavorable" }
  Situer: { source: string; date?: string | null; date_faits?: string | null; participants: Array<Schemas["Participant"]>; langue?: string | null; langue_support?: string | null; support?: "complet" | "extrait" | "inconnu"; conservation?: string | null }
  Sort: { assertion: string; devenir: "maintenue" | "remplacee" | "retractee"; nouvelle_citation?: string | null; nouvel_enonce?: string | null; motif: string }
  Statut: { a_vu_les_conclusions?: boolean | null; meme_conversation?: boolean; elements_vus?: Array<string> }
  Suite: { demarches: Array<Schemas["backend__modules__m03_historique__Demarche"]> }
  Suivre: { motif?: string; elements?: Array<string> }
  Supports: { flux: Array<Schemas["Flux"]> }
  Surface: { citation?: string | null; hypothese?: boolean; coin: [string, string, string]; cote_u: [string, string, string]; cote_v: [string, string, string]; colonnes?: number; lignes?: number }
  Suspendre: { conclusions?: Array<Schemas["Exigence"]> }
  Synthese: { resume: string }
  Tableau: { lignes: Array<Schemas["backend__modules__x07_couverture__Ligne"]> }
  Tache: { citation?: string | null; hypothese?: boolean; nom: string; personne: string; lieu?: string | null; min: string; max?: string | null; parallele?: string | null }
  TacheDetail: { code: string; genre: string; role: string | null; libelle: string; etat: string; motif: string; branche: string; operations: Array<string>; lot: Array<Record<string, unknown>>; lot_masque: boolean; parents: Array<Schemas["Parent"]>; tentative: number; tentatives_max: number; travailleur: string | null; debut: string | null; fin: string | null; attente_s: number | null; appels_max: number; jetons_max: number; consommation: Record<string, number> | null; propositions: Array<string>; resultat: Record<string, unknown> | null; tentatives: Array<Record<string, unknown>>; acces: Array<Schemas["Acces-Output"]> }
  TachePlan: { code: string; genre: "agent" | "calcul" | "extraction" | "jonction" | "vague"; role: string | null; libelle: string; categorie: string; operations: Array<string>; branche: string; lot: Array<Record<string, unknown>>; parents: Array<Schemas["Parent"]>; appels_max: number; jetons_max: number; deja_faite: string | null }
  TacheVue: { code: string; genre: string; role: string | null; libelle: string; etat: string; motif: string; branche: string; operations: Array<string>; lot: Array<Record<string, unknown>>; lot_masque: boolean; parents: Array<Schemas["Parent"]>; tentative: number; tentatives_max: number; travailleur: string | null; debut: string | null; fin: string | null; attente_s: number | null; appels_max: number; jetons_max: number; consommation: Record<string, number> | null; propositions: Array<string> }
  Tarif: { entree: string; sortie: string; devise?: string }
  Temoigner: { complements?: Array<Schemas["backend__modules__m20_trajets__Complement"]> }
  Temps: { etape: "generation" | "envoi" | "reception" | "synchronisation" | "consultation" | "sauvegarde" | "inconnue"; brut: string; instant?: string | null; autres_etapes?: Record<string, string>; version_export: string; horloge: string }
  TermeATraiter: { terme: string; genre: "nom" | "telephone" | "courriel" | "adresse" | "compte" | "identifiant"; nombre: number; passages: Array<Schemas["PassageVu"]>; code_propose: string }
  TermeCode: { terme: string; code: string }
  TermeDeclare: { terme: string; par: string | null; le: string }
  Termes: { fictif: boolean; avertissement: string; a_traiter: Array<Schemas["TermeATraiter"]>; codes: Array<Schemas["TermeCode"]>; pas_personnels: Array<Schemas["TermeDeclare"]> }
  TestIssues: { test: string; issues: Array<Schemas["Issue"]>; si_inexploitable: string; risque_inexploitable: string; autorise: boolean; document: string; depositaire?: string | null; delai?: string | null; cout?: string | null; risques?: string | null; urgence_conservation?: string | null }
  TestNouveau: { question: string; critere_lecture: string; si_favorable: string; si_defavorable: string; si_inexploitable: string }
  Texte: { source: string; groupe: "reference" | "temoin_exterieur"; origine: "verifiee" | "texte_revise" | "attribution_incertaine"; date?: string | null; genre: string; langue: string }
  Theme: { theme: string; question: string; cellules: Array<Schemas["backend__modules__m14_versions__Cellule"]> }
  Titre: { texte: string; langue: string }
  Tracer: { reperes: Array<Schemas["backend__modules__m22_deplacements__Repere"]>; passages_attestes?: Array<Schemas["backend__modules__m22_deplacements__Suivi"]> }
  Traces: { traces: Array<Schemas["backend__modules__m35_matieres__Trace"]> }
  Traitement: { flux: string; derive: string; outil: string; reglages: Record<string, string>; genre: "recadrage" | "contraste" | "stabilisation" | "filtrage_audio" | "ralenti" | "reconstruction_generative" }
  Traitements: { traitements?: Array<Schemas["Traitement"]>; aucun?: boolean }
  Transcription: { flux: string; debut: string; fin: string; texte: string; incertain?: Array<string>; locuteur?: string; transcription_vue_avant: boolean; transcription_existante?: string | null }
  Transcriptions: { passages: Array<Schemas["Transcription"]> }
  Transfert: { element: string; date?: string | null; de?: string | null; a?: string | null; etat?: string | null; lieu?: string | null; citation: string }
  Transferts: { transferts?: Array<Schemas["Transfert"]>; aucun?: boolean }
  Transmettre: { sources: Array<string>; reperes?: Record<string, Array<string>>; destination: "simule" | "local" | "anthropic" | "claude_code" | "relecteur" | "diffusion"; role?: string; usage?: "transmettre" | "relire" | "citer" | "diffuser"; finalite: string; fin?: string | null }
  TypeHeure: { cle: string; type: "depart" | "arrivee" | "observation" | "enregistrement" | "appel" | "intervention" | "constat" | "redaction" | "publication" }
  Urgence: { id: string; expire_le?: string | null; appui_expiration?: string | null; departage?: Array<string> }
  Urgences: { date_du_jour: string; lignes: Array<Schemas["Urgence"]> }
  Valeur: { theme: string; entretien: string; valeur: string; polarite?: "affirmative" | "negative" | "indeterminee" }
  ValidationError: { loc: Array<string | number>; msg: string; type: string; input?: unknown; ctx?: Record<string, unknown> }
  Variation: { parametre: string; valeurs: Array<string>; motif: string }
  Verdict: { repere: string; element: string; lecture: string }
  Verif: { evenement: string; identite: "etablie" | "supposee" | "inconnue"; appui_identite?: string | null; independant?: boolean | null; horloge_controlee: boolean; automatisme: "exclu" | "possible" | "sans_objet" }
  VerificationUtile: { point: string; document?: string | null; preuve: string }
  Verifs: { verifications: Array<Schemas["Verif"]> }
  Viser: { surface?: Schemas["Surface"] | null }
  Zone: { nom: string; niveau: string; contour: Array<[string, string]> }
  backend__api__routes_agents__Portee: { branche?: string | null }
  backend__api__routes_agents__Rapprochement: { decision: "relancer" | "abandonner"; appels?: number | null; jetons_entree?: number; jetons_sortie?: number }
  backend__api__routes_documents__Controle: { ref: string; texte?: string | null }
  backend__api__routes_documents__Correction: { repere: string; texte: string; motif: string; rev_base?: number | null }
  backend__api__routes_documents__Declaration: { source: string; unite: string; etat: "attendu" | "examine" | "verifie"; debut: number; fin: number; note?: string }
  backend__api__routes_documents__Motif: { motif: string }
  backend__api__routes_dossiers__Gel: { rev_base?: number | null }
  backend__api__routes_dossiers__Resultat: { issue: "favorable" | "defavorable" | "inexploitable"; retour: string; rev_base?: number | null }
  backend__api__routes_evaluation__Exposition: { login: string; detail: string }
  backend__api__routes_evaluation__Motif: { motif?: string }
  backend__api__routes_exports__Demande: { genre: "registre" | "tables" | "json" | "rapport"; format?: "pdf" | "md" }
  backend__api__routes_modules__Appel_Aligner___1: { donnees: Schemas["backend__modules__m13_entretiens__Aligner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Aligner___2: { donnees: Schemas["backend__modules__m16_ecarts__Aligner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Aligner___3: { donnees: Schemas["backend__modules__m26_enregistrements__Aligner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Cadre___1: { donnees: Schemas["backend__modules__m02_perimetre__Cadre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Cadre___2: { donnees: Schemas["backend__modules__m37_branches__Cadre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Chercher___1: { donnees: Schemas["backend__modules__m15_observateurs__Chercher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Chercher___2: { donnees: Schemas["backend__modules__x04_inverse__Chercher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Choisir___1: { donnees: Schemas["backend__modules__x07_couverture__Choisir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Choisir___2: { donnees: Schemas["backend__modules__m39_predictions__Choisir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Classer___1: { donnees: Schemas["backend__modules__m16_ecarts__Classer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Classer___2: { donnees: Schemas["backend__modules__m42_fragilite__Classer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Combiner___1: { donnees: Schemas["backend__modules__m37_branches__Combiner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Combiner___2: { donnees: Schemas["backend__modules__m42_fragilite__Combiner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Combiner___3: { donnees: Schemas["backend__modules__x03_fragments__Combiner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___1: { donnees: Schemas["backend__modules__m05_inventaire__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___2: { donnees: Schemas["backend__modules__m15_observateurs__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___3: { donnees: Schemas["backend__modules__m17_heures__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___4: { donnees: Schemas["backend__modules__m43_relecture__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___5: { donnees: Schemas["backend__modules__x02_precisions__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___6: { donnees: Schemas["backend__modules__x05_separation__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___1: { donnees: Schemas["backend__modules__m15_observateurs__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___2: { donnees: Schemas["backend__modules__m23_visibilite__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___3: { donnees: Schemas["backend__modules__m28_absences__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___4: { donnees: Schemas["backend__modules__m44_biais__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conserver___1: { donnees: Schemas["backend__modules__m05_inventaire__Conserver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conserver___2: { donnees: Schemas["backend__modules__m09_assertions__Conserver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Continuite___1: { donnees: Schemas["backend__modules__m26_enregistrements__Continuite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Continuite___2: { donnees: Schemas["backend__modules__m38_scenarios__Continuite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Controler___1: { donnees: Schemas["backend__modules__m06_archives__Controler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Controler___2: { donnees: Schemas["backend__modules__m52_transmission__Controler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Controles___1: { donnees: Schemas["backend__modules__m04_lectures__Controles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Controles___2: { donnees: Schemas["backend__modules__m31_corpus__Controles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Controles___3: { donnees: Schemas["backend__modules__m45_priorites__Controles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___1: { donnees: Schemas["backend__modules__m08_familles__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___2: { donnees: Schemas["backend__modules__m11_acces__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___3: { donnees: Schemas["backend__modules__m20_trajets__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Decider___1: { donnees: Schemas["backend__modules__m10_identites__Decider"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Decider___2: { donnees: Schemas["backend__modules__m50_fermeture__Decider"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Definir___1: { donnees: Schemas["backend__modules__m28_absences__Definir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Definir___2: { donnees: Schemas["backend__modules__m31_corpus__Definir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___1: { donnees: Schemas["backend__modules__m05_inventaire__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___2: { donnees: Schemas["backend__modules__m13_entretiens__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___3: { donnees: Schemas["backend__modules__m24_environnement__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___4: { donnees: Schemas["backend__modules__m27_traces_numeriques__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___5: { donnees: Schemas["backend__modules__m34_biologie__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Eprouver___1: { donnees: Schemas["backend__modules__m16_ecarts__Eprouver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Eprouver___2: { donnees: Schemas["backend__modules__m22_deplacements__Eprouver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Formuler___1: { donnees: Schemas["backend__modules__m14_versions__Formuler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Formuler___2: { donnees: Schemas["backend__modules__m16_ecarts__Formuler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Issues___1: { donnees: Schemas["backend__modules__m39_predictions__Issues"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Issues___2: { donnees: Schemas["backend__modules__x05_separation__Issues"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Lots___1: { donnees: Schemas["backend__modules__m04_lectures__Lots"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Lots___2: { donnees: Schemas["backend__modules__m07_couverture__Lots"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Origine___1: { donnees: Schemas["backend__modules__m18_horloges__Origine"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Origine___2: { donnees: Schemas["backend__modules__m48_questions__Origine"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Plan___1: { donnees: Schemas["backend__modules__m04_lectures__Plan"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Plan___2: { donnees: Schemas["backend__modules__m21_scene__Plan"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Preparer___1: { donnees: Schemas["backend__modules__m06_archives__Preparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Preparer___2: { donnees: Schemas["backend__modules__m43_relecture__Preparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___1: { donnees: Schemas["backend__modules__m02_perimetre__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___2: { donnees: Schemas["backend__modules__m05_inventaire__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___3: { donnees: Schemas["backend__modules__m17_heures__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___4: { donnees: Schemas["backend__modules__m32_emprunt__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rapprocher___1: { donnees: Schemas["backend__modules__m07_couverture__Rapprocher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rapprocher___2: { donnees: Schemas["backend__modules__m44_biais__Rapprocher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rapprocher___3: { donnees: Schemas["backend__modules__x01_reponses__Rapprocher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Registre___1: { donnees: Schemas["backend__modules__m25_photographies__Registre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Registre___2: { donnees: Schemas["backend__modules__x03_fragments__Registre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Relier___1: { donnees: Schemas["backend__modules__m22_deplacements__Relier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Relier___2: { donnees: Schemas["backend__modules__m27_traces_numeriques__Relier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Remonter___1: { donnees: Schemas["backend__modules__m08_familles__Remonter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Remonter___2: { donnees: Schemas["backend__modules__m17_heures__Remonter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Reperes___1: { donnees: Schemas["backend__modules__m25_photographies__Reperes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Reperes___2: { donnees: Schemas["backend__modules__m36_medico_legal__Reperes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Retirer___1: { donnees: Schemas["backend__modules__m08_familles__Retirer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Retirer___2: { donnees: Schemas["backend__modules__m42_fragilite__Retirer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rivale___1: { donnees: Schemas["backend__modules__m39_predictions__Rivale"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rivale___2: { donnees: Schemas["backend__modules__m41_rivale__Rivale"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Roles___1: { donnees: Schemas["backend__modules__m01_questions__Roles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Roles___2: { donnees: Schemas["backend__modules__m11_acces__Roles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Scenarios___1: { donnees: Schemas["backend__modules__m34_biologie__Scenarios"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Scenarios___2: { donnees: Schemas["backend__modules__x05_separation__Scenarios"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___1: { donnees: Schemas["backend__modules__m02_perimetre__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___2: { donnees: Schemas["backend__modules__m08_familles__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___3: { donnees: Schemas["backend__modules__m09_assertions__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___4: { donnees: Schemas["backend__modules__m15_observateurs__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___5: { donnees: Schemas["backend__modules__m18_horloges__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Soumettre___1: { donnees: Schemas["backend__modules__m52_transmission__Soumettre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Soumettre___2: { donnees: Schemas["backend__modules__x03_fragments__Soumettre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Support___1: { donnees: Schemas["backend__modules__m29_message__Support"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Support___2: { donnees: Schemas["backend__modules__m47_reexamen__Support"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Tester___1: { donnees: Schemas["backend__modules__m14_versions__Tester"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Tester___2: { donnees: Schemas["backend__modules__m29_message__Tester"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Varier___1: { donnees: Schemas["backend__modules__m11_acces__Varier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Varier___2: { donnees: Schemas["backend__modules__m23_visibilite__Varier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Varier___3: { donnees: Schemas["backend__modules__m42_fragilite__Varier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___1: { donnees: Schemas["backend__modules__m07_couverture__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___2: { donnees: Schemas["backend__modules__m24_environnement__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___3: { donnees: Schemas["backend__modules__m50_fermeture__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__evaluation__passages__Brouillon: { pistes?: Array<Schemas["PisteProposee"]>; abstention?: string | null }
  backend__evaluation__passages__Declaration: { connait_deja: boolean; detail?: string }
  backend__evaluation__passages__Gel: { dossier_reconnu: boolean; detail?: string }
  backend__modules__m01_questions__Acte: { id: string; libelle: string; parent?: string | null; connus?: Record<string, string> }
  backend__modules__m01_questions__Reponse: { libelle: string; piece_minimale: string }
  backend__modules__m01_questions__Roles: { roles: Array<Schemas["RoleActe"]> }
  backend__modules__m02_perimetre__Cadre: { date_arret?: string | null; juridiction?: string | null; langue?: string | null; fuseau?: string | null; precision?: string | null }
  backend__modules__m02_perimetre__Demarche: { libelle: string; categorie: "consultation_documentaire" | "acte_reserve_a_une_autorite" | "analyse_d_expert" | "demarche_exterieure"; responsable?: string | null }
  backend__modules__m02_perimetre__Qualification: { source?: string | null; libelle?: string | null; statut: "archive_publique" | "communiquee_avec_autorisation" | "extrait" | "sous_restriction" | "simple_mention"; droits_connus: string; appui?: string | null }
  backend__modules__m02_perimetre__Qualifier: { qualifications: Array<Schemas["backend__modules__m02_perimetre__Qualification"]> }
  backend__modules__m02_perimetre__Separer: { demarches: Array<Schemas["backend__modules__m02_perimetre__Demarche"]> }
  backend__modules__m03_historique__Demarche: { id: string; genre: "signalement" | "recherche" | "entretien" | "saisie" | "analyse" | "revision" | "decision"; libelle: string; demandee_le?: string | null; faite_le?: string | null; consignee_le?: string | null; citation?: string | null }
  backend__modules__m03_historique__Information: { libelle: string; connue_le?: string | null; publique_le?: string | null; corrigee_le?: string | null; citation: string }
  backend__modules__m03_historique__Vue: { date: string; informations?: Array<Schemas["backend__modules__m03_historique__Information"]> }
  backend__modules__m04_lectures__Acces: { lecteur: string; lots: Array<string> }
  backend__modules__m04_lectures__Controle: { controle: "citations_decisives" | "conversions" | "elements_a_decharge" | "desaccords"; par: string; moment: string }
  backend__modules__m04_lectures__Controles: { controles: Array<Schemas["backend__modules__m04_lectures__Controle"]> }
  backend__modules__m04_lectures__Lot: { nom: string; sources: Array<string>; reperes?: Record<string, Array<string>>; priorite?: "conservation_urgente" | "original_decisif" | "ordinaire"; motif?: string | null; limite: string }
  backend__modules__m04_lectures__Lots: { lots: Array<Schemas["backend__modules__m04_lectures__Lot"]> }
  backend__modules__m04_lectures__Plan: { acces: Array<Schemas["backend__modules__m04_lectures__Acces"]>; reserves?: Array<string>; sans_reserve?: string | null }
  backend__modules__m04_lectures__Point: { lot: string; reprise: string; blocage?: string | null; questions_independantes?: Array<string> }
  backend__modules__m05_inventaire__Attendue: { libelle: string; cote?: string | null; source?: string | null; annoncee_par?: string | null }
  backend__modules__m05_inventaire__Comparer: { bordereau?: Array<Schemas["backend__modules__m05_inventaire__Attendue"]>; pages_annoncees?: Array<Schemas["Annonce"]> }
  backend__modules__m05_inventaire__Complement: { source: string; origine?: string | null; producteur?: string | null; date?: string | null; cote?: string | null; acces?: string | null }
  backend__modules__m05_inventaire__Conserver: { attendues?: Record<string, string> }
  backend__modules__m05_inventaire__Distinguer: { paires?: Array<Schemas["backend__modules__m05_inventaire__Paire"]> }
  backend__modules__m05_inventaire__Paire: { a: string; b: string; relation: "copie_identique" | "edition" | "derive" | "observation_distincte" | "inconnue"; justification: string }
  backend__modules__m05_inventaire__Qualification: { source: string; nature: "original" | "reproduction" | "scan" | "transcription" | "traduction" | "extrait" | "resume" | "edition"; parent?: string | null; parent_inconnu?: string | null }
  backend__modules__m05_inventaire__Qualifier: { qualifications: Array<Schemas["backend__modules__m05_inventaire__Qualification"]> }
  backend__modules__m06_archives__Controle: { source: string; site: "officiel" | "reprise" | "inconnu"; site_motif: string; version_lue?: string | null; version_recente?: string | null; contenu?: string | null; contenu_texte?: string | null; source_citee?: string | null; source_citee_piece?: string | null }
  backend__modules__m06_archives__Controler: { controles: Array<Schemas["backend__modules__m06_archives__Controle"]> }
  backend__modules__m06_archives__Preparer: { contraire: string; termes_annexes?: Array<string>; termes_prives?: Array<string> }
  backend__modules__m07_couverture__Lot: { debut: number; fin: number }
  backend__modules__m07_couverture__Lots: { source: string; unite?: string; lots: Array<Schemas["backend__modules__m07_couverture__Lot"]> }
  backend__modules__m07_couverture__Rapprocher: {  }
  backend__modules__m07_couverture__Verifier: { source: string; reperes?: Array<string>; verdicts?: Array<Schemas["Verdict"]> }
  backend__modules__m08_familles__Croiser: { dependances?: Array<Schemas["backend__modules__m08_familles__Dependance"]> }
  backend__modules__m08_familles__Dependance: { g1: string; g2: string; statut: "independante" | "dependante" | "possible" | "inconnue"; nature?: "echange" | "publication" | "question_suggestive" | "resume_commun" | "aucune_trace"; preuve?: string | null; explication?: string | null }
  backend__modules__m08_familles__Maillon: { passage: string; texte?: string | null; reprend?: Array<string>; lien?: "certain" | "possible" | "inconnu"; justification?: string | null; premiere_observation?: boolean }
  backend__modules__m08_familles__Point: { point: string; assertions: Array<string> }
  backend__modules__m08_familles__Remonter: { information: string; maillons: Array<Schemas["backend__modules__m08_familles__Maillon"]> }
  backend__modules__m08_familles__Retirer: { points: Array<Schemas["backend__modules__m08_familles__Point"]>; retirer?: Array<string> }
  backend__modules__m08_familles__Separer: { paires: Array<Schemas["PaireSupport"]> }
  backend__modules__m09_assertions__Conserver: { attributs: Array<Schemas["Attributs"]> }
  backend__modules__m09_assertions__Proposition: { enonce: string; citation?: string | null; fragment?: string | null }
  backend__modules__m09_assertions__Separer: { propositions: Array<Schemas["backend__modules__m09_assertions__Proposition"]> }
  backend__modules__m10_identites__Decider: { decision: "fusionner" | "annuler_la_fusion" | "scinder" | "garder_ambigu"; justification: string; libelle_scinde?: string | null }
  backend__modules__m10_identites__Essai: { sens: "reunir" | "scinder"; mentions_a_detacher?: Array<string>; entite?: string | null }
  backend__modules__m10_identites__Rapprochement: { a: string; b: string; concordances: Array<Schemas["Indice"]>; separations?: Array<string>; recherche_contre_indices: boolean; trancherait: string }
  backend__modules__m11_acces__Acte: { id: string; libelle: string; debut: string; fin: string }
  backend__modules__m11_acces__Cellule: { acte: string; entite: string; colonne: "droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action"; valeur: "oui" | "non" | "inconnu" | "conteste"; appui?: string | null; l_appui_montre?: "droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action" | null; date?: string | null; objection?: string | null }
  backend__modules__m11_acces__Critere: { acte: string; necessaires: Array<"droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action"> }
  backend__modules__m11_acces__Croiser: { criteres: Array<Schemas["backend__modules__m11_acces__Critere"]> }
  backend__modules__m11_acces__Detail: { detail: string; acte: string; premiere_diffusion?: string | null; citation_diffusion?: string | null; destinataires?: Array<string>; connaissance_anterieure?: string | null; date_connaissance?: string | null }
  backend__modules__m11_acces__Roles: { roles: Array<Schemas["Role"]> }
  backend__modules__m11_acces__Variante: { genre: "acces_occasionnel" | "partage_d_information" | "autre_canal"; acte: string; description: string; verification: string }
  backend__modules__m11_acces__Varier: { variantes: Array<Schemas["backend__modules__m11_acces__Variante"]> }
  backend__modules__m12_dernier_contact__Point: { genre: "contact_direct" | "signe_attribue" | "activite_appareil" | "evenement_inhabituel" | "signalement"; evenement: string; citation: string; appareil?: string | null }
  backend__modules__m13_entretiens__Aligner: { rangs: Array<Schemas["Rang"]> }
  backend__modules__m13_entretiens__Distinguer: { corrections?: Array<Schemas["Requalifier"]> }
  backend__modules__m13_entretiens__Exposition: { nature: "document_montre" | "echange" | "publication" | "question_suggestive" | "autre"; description: string; ref?: string | null; etablie_par?: string | null; date?: string | null; statut?: "etabli" | "possible" | "inconnu" }
  backend__modules__m13_entretiens__Mesure: { mesure: "accompagnement" | "professionnel_forme" | "enregistrement" | "langage_adapte" | "duree_et_pauses"; statut?: "documentee" | "absente" | "non_documentee"; preuve?: string | null }
  backend__modules__m14_versions__Cellule: { entretien: string; reponse?: string | null; texte?: string | null; question?: string | null }
  backend__modules__m14_versions__Correction: { theme: string; entretien: string; passage: string; valeur: string; polarite?: "affirmative" | "negative" | "indeterminee" }
  backend__modules__m14_versions__Essai: { theme: string; test: "referent" | "instant" | "traduction" | "contexte"; resultat: "explique" | "n_explique_pas" | "indetermine"; constat: string; passage?: string | null }
  backend__modules__m14_versions__Formuler: { themes?: Array<string> }
  backend__modules__m14_versions__Grille: { personne: string; entretiens?: Array<string>; themes: Array<Schemas["Theme"]> }
  backend__modules__m14_versions__Tester: { essais?: Array<Schemas["backend__modules__m14_versions__Essai"]> }
  backend__modules__m15_observateurs__Chercher: { elements?: Array<Schemas["Exterieur"]>; recherche?: string | null }
  backend__modules__m15_observateurs__Comparer: { etats: Array<Schemas["backend__modules__m15_observateurs__Etat"]>; couverture_continue?: Array<Schemas["Continu"]> }
  backend__modules__m15_observateurs__Conclure: { explication?: string | null; reserves?: Array<string> }
  backend__modules__m15_observateurs__Etat: { assertion: string; etat: string }
  backend__modules__m15_observateurs__Observateur: { personne: string; assertion: string; debut: string; fin?: string | null; duree?: "pendant" | "entre"; position?: [string, string] | null; regarde?: [string, string] | null; demi_ouverture?: string | null; portee?: string | null; obstacles?: Array<Schemas["backend__modules__m15_observateurs__Obstacle"]>; conditions?: string | null }
  backend__modules__m15_observateurs__Obstacle: { nom: string; de: [string, string]; a: [string, string] }
  backend__modules__m15_observateurs__Separer: { propos: Array<Schemas["Qualite"]> }
  backend__modules__m16_ecarts__Aligner: { a1: string; a2: string; criteres?: Array<Schemas["backend__modules__m16_ecarts__Critere"]> }
  backend__modules__m16_ecarts__Classer: { categorie: "contradiction_stricte" | "divergence" | "omission" | "ambiguite" | "apparence_resolue" | "non_comparable"; motif: string; autre_explication: string }
  backend__modules__m16_ecarts__Critere: { critere: "entite" | "objet" | "etat" | "instant" | "unites" | "sens"; verdict: "oui" | "non" | "inconnu"; motif?: string | null }
  backend__modules__m16_ecarts__Eprouver: { essais?: Array<Schemas["Explication"]> }
  backend__modules__m16_ecarts__Formuler: { proposition_1: string; proposition_2: string; objet: string; lieu?: string | null; instant: string }
  backend__modules__m17_heures__Branche: { cle: string; motif: string; document?: string | null }
  backend__modules__m17_heures__Comparer: {  }
  backend__modules__m17_heures__Qualifier: { qualites: Array<Schemas["QualiteHeure"]> }
  backend__modules__m17_heures__Remonter: { occurrences: Array<Schemas["Occurrence"]> }
  backend__modules__m18_horloges__Controle: { affichage: string; reference_min: string; reference_max: string; libelle: string; citation: string }
  backend__modules__m18_horloges__Lecture: { cle: string; affichage: string; libelle: string; citation: string; lecture?: "avant_changement" | "apres_changement" | null }
  backend__modules__m18_horloges__Observation: { affichage: string; reference_min: string; reference_max: string }
  backend__modules__m18_horloges__Origine: { nom: string; date: string; fuseau?: string; lectures: Array<Schemas["backend__modules__m18_horloges__Lecture"]>; ordre_ecrit?: boolean }
  backend__modules__m18_horloges__Paire: { premiere: string; seconde: string }
  backend__modules__m18_horloges__Separer: { citation?: string | null; hypothese?: boolean; composantes?: Array<Schemas["Composante"]>; export_corrige: "oui" | "non" | "inconnu" }
  backend__modules__m19_chronologie__Action: { cle?: string | null; evenement?: string | null; libelle?: string | null; lieu?: string | null; acteurs?: Array<string>; debut_min?: string | null; debut_max?: string | null; horloge?: string | null; assertions?: Array<string>; citation?: string | null; hypothese?: boolean }
  backend__modules__m19_chronologie__Essai: { nom: string; desactiver: Array<string> }
  backend__modules__m20_trajets__Complement: { citation?: string | null; hypothese?: boolean; libelle: string; min: string; max?: string | null }
  backend__modules__m20_trajets__Croiser: {  }
  backend__modules__m21_scene__Acces: { nom: string; de: string; vers: string; position?: [string, string] | null }
  backend__modules__m21_scene__Observation: { objet: string; instant_min: string; instant_max?: string | null; visibilite?: "visible" | "masque" | "hors_champ"; zone?: string | null; etat?: string | null; citation: string }
  backend__modules__m21_scene__Plan: { nom: string; date: string; citation: string; niveaux: Array<string>; zones: Array<Schemas["Zone"]>; acces?: Array<Schemas["backend__modules__m21_scene__Acces"]>; cotes?: Array<Schemas["Cote"]>; nord?: string | null; echelle?: Schemas["Echelle"] | null }
  backend__modules__m22_deplacements__Eprouver: { citation?: string | null; hypothese?: boolean; depart_min: string; arrivee_max: string; interruptions?: Array<Schemas["Interruption"]> }
  backend__modules__m22_deplacements__Lieu: { nom: string; niveau?: string; zone?: string | null; x?: string | null; y?: string | null }
  backend__modules__m22_deplacements__Relier: { scene?: string | null; lieux: Array<Schemas["backend__modules__m22_deplacements__Lieu"]>; passages: Array<Schemas["Passage"]> }
  backend__modules__m22_deplacements__Repere: { personne: string; lieu: string; au_plus_tot: string; au_plus_tard: string; presence: "entree_dans_le_lieu" | "regard_depuis_le_seuil" | "examen_complet"; seuil?: string | null; citation: string }
  backend__modules__m22_deplacements__Suivi: { personne: string; passage: string; citation: string }
  backend__modules__m23_visibilite__Conclure: { etablis?: Array<Schemas["Acquis"]> }
  backend__modules__m23_visibilite__Position: { citation?: string | null; hypothese?: boolean; x: string; y: string; z: string; incertitude_z?: string | null }
  backend__modules__m23_visibilite__Varier: { variations?: Array<Schemas["Variation"]>; angles?: Array<Schemas["Angle"]>; luminaires?: Array<Schemas["Luminaire"]> }
  backend__modules__m24_environnement__Distinguer: { etapes: Array<Schemas["backend__modules__m24_environnement__Etape"]>; autres_origines?: Array<Schemas["AutreOrigine"]>; recherche?: string | null }
  backend__modules__m24_environnement__Element: { nom: string; type: "ouverture" | "cloison" | "bruit_de_fond" | "trafic" | "relief" | "meteo" | "eclairage"; etat_epoque?: string | null; citation?: string | null; etat_actuel?: string | null }
  backend__modules__m24_environnement__Etape: { etape: "transmission" | "audibilite" | "reconnaissance" | "localisation" | "datation"; statut: "etablie" | "contredite" | "ouverte"; citation?: string | null }
  backend__modules__m24_environnement__Lieu: { citation?: string | null; hypothese?: boolean; libelle: string; x?: string | null; y?: string | null }
  backend__modules__m24_environnement__Observateur: { nom: string; x?: string | null; y?: string | null; present: "oui" | "non" | "inconnu"; en_mesure: "oui" | "non" | "inconnu"; interroge: "oui" | "non" | "inconnu"; reponse: "percu" | "non_percu" | "ne_sait_plus" | "sans_reponse"; citation?: string | null }
  backend__modules__m24_environnement__Releve: { station: string; grandeur: string; role?: "bruit_de_fond" | "attenuation" | "niveau_source" | "autre"; valeur: string; unite: string; instant: string; x?: string | null; y?: string | null; citation: string }
  backend__modules__m24_environnement__Verifier: { observateurs: Array<Schemas["backend__modules__m24_environnement__Observateur"]>; usage?: "descriptif" | "exclure_le_phenomene" }
  backend__modules__m25_photographies__Etat: { vue: string; etat: string }
  backend__modules__m25_photographies__Registre: { vues: Array<Schemas["backend__modules__m25_photographies__Vue"]> }
  backend__modules__m25_photographies__Reperes: { fixes: Array<string>; mobiles: Array<Schemas["Mobile"]> }
  backend__modules__m25_photographies__Vue: { id: string; libelle: string; support: string; auteur?: string | null; serie?: string | null; numero?: string | null; cote?: string | null; date_declaree?: string | null; lieu?: string | null }
  backend__modules__m26_enregistrements__Aligner: { flux_a: string; flux_b: string; reperes: Array<Schemas["backend__modules__m26_enregistrements__Repere"]>; tolerance?: string }
  backend__modules__m26_enregistrements__Continuite: { horodatages: Array<Schemas["backend__modules__m26_enregistrements__Marque"]>; discontinuites?: Array<Schemas["Discontinuite"]>; champ?: Record<string, string>; lecture_complete: boolean }
  backend__modules__m26_enregistrements__Marque: { flux: string; genre: "incruste" | "compteur_lecteur" | "heure_fichier" | "heure_reelle"; valeur: string; citation?: string | null }
  backend__modules__m26_enregistrements__Repere: { nom: string; a: string; b: string; marge?: string }
  backend__modules__m27_traces_numeriques__Attribution: { niveau: "compte" | "appareil" | "point_d_acces" | "utilisateur" | "action_humaine"; valeur: string; citation: string }
  backend__modules__m27_traces_numeriques__Distinguer: { attributions?: Array<Schemas["backend__modules__m27_traces_numeriques__Attribution"]>; appareil_partage: "oui" | "non" | "inconnu"; automatisme: "certain" | "possible" | "exclu" | "inconnu"; synchronisation_differee: "possible" | "exclue" | "inconnue"; donnee_dupliquee: "possible" | "exclue" | "inconnue"; exclusions?: string | null }
  backend__modules__m27_traces_numeriques__Relier: { trace_independante: string; moment: string; dans_le_perimetre: boolean; demande: string }
  backend__modules__m27_traces_numeriques__Trace: { brut: string; systeme: string; champ: string; signification?: string | null; documentation?: string | null; documentation_valable?: boolean }
  backend__modules__m28_absences__Attendue: { hypothese: string; attendue: boolean; mecanisme: string; sans_trace_si: string }
  backend__modules__m28_absences__Conclure: { controle_manquant: string }
  backend__modules__m28_absences__Definir: { trace: string; sous_hypotheses: Array<Schemas["backend__modules__m28_absences__Attendue"]> }
  backend__modules__m28_absences__Resultat: { genre: "negatif_explicite" | "non_concluant" | "recherche_inconnue" | "document_absent" | "publication_partielle"; citation?: string | null }
  backend__modules__m29_message__Support: { passages: Array<string>; pages?: number | null; ordre_etabli: boolean; langue: string; illisibles?: Array<string>; versions?: Array<string> }
  backend__modules__m29_message__Tester: { montants?: Array<Schemas["Montant"]>; echeances?: Array<Schemas["Echeance"]> }
  backend__modules__m30_histoire_ecrit__Branche: { nom: string; hypothese?: string | null; redaction_de?: string | null; redaction_a?: string | null; lieu?: "sur_place" | "ailleurs" | "inconnu"; canaux_retenus?: Record<string, Array<string>>; dissociation?: Record<string, string> }
  backend__modules__m30_histoire_ecrit__Groupe: { observations: Array<number>; dependance: string }
  backend__modules__m30_histoire_ecrit__Information: { detail: string; passage: string; canaux: Array<Schemas["Canal"]>; coincidence_possible: boolean }
  backend__modules__m31_corpus__Controles: { controle_positif: string; source_controle: string }
  backend__modules__m31_corpus__Definir: { cible: string; date_cible?: string | null; langue_cible?: string; suites: Array<string>; variantes?: Array<string>; regles?: Array<"minuscules" | "accents" | "ligatures" | "traits">; exploratoire: boolean }
  backend__modules__m32_emprunt__Qualifier: { narratif?: Array<string> }
  backend__modules__m32_emprunt__Rapprochement: { id: string; passage: string; langue: string; version: string }
  backend__modules__m33_scelles__Reference: { id: string; rapport: string; cote_citee: string; organisme: string; affectations: Array<string>; appui?: string | null }
  backend__modules__m34_biologie__Distinguer: { distinctions: Array<Schemas["Distinction"]> }
  backend__modules__m34_biologie__Portee: { exclusions?: Array<string>; chiffre?: string | null; propositions_d_origine?: Array<string>; citation_chiffre?: string | null; questions: Array<string> }
  backend__modules__m34_biologie__Scenario: { genre: "depot_pertinent" | "contact_ordinaire_anterieur" | "transfert_indirect" | "manipulation_ulterieure"; suppose: string; observation: string; appui?: string | null }
  backend__modules__m34_biologie__Scenarios: { scenarios: Array<Schemas["backend__modules__m34_biologie__Scenario"]> }
  backend__modules__m35_matieres__Dependance: { conclusion: string; hypothese?: string | null; appuis: Array<string> }
  backend__modules__m35_matieres__Groupe: { traces: Array<string>; transfert_commun: string; autres_sources: Array<string>; temoin: "teste" | "non_teste" | "inconnu" }
  backend__modules__m35_matieres__Trace: { id: string; description: string; collecte: string; compare_a?: string | null; citation: string }
  backend__modules__m36_medico_legal__Avis: { id: string; version: string; elements: Array<Schemas["backend__modules__m36_medico_legal__Element"]> }
  backend__modules__m36_medico_legal__Element: { nature: "constat" | "description" | "interpretation" | "mecanisme_propose" | "cause_retenue" | "reserve"; citation: string }
  backend__modules__m36_medico_legal__Repere: { genre: "dernier_signe_de_vie" | "evenement_suppose" | "decouverte" | "constat_officiel" | "heure_administrative"; debut?: string | null; fin?: string | null; citation: string; sert_de_borne?: boolean; justification_borne?: string | null }
  backend__modules__m36_medico_legal__Reperes: { origine: string; reperes: Array<Schemas["backend__modules__m36_medico_legal__Repere"]> }
  backend__modules__m37_branches__Branche: { nom: string; proposition: string; conditions: Record<string, Array<string>> }
  backend__modules__m37_branches__Cadre: { question: string; proposition: string; contraire: string; objet: string; lieu: string; periode: string; sujet?: "actes" | "acces" | "deplacements" | "traces_et_objets" | "avant" | "pendant" | "apres" | "decouverte" | "temoins" | "recherches_sans_resultat" | "auteur_des_actes" | null }
  backend__modules__m37_branches__Combiner: { branches: Array<Schemas["backend__modules__m37_branches__Branche"]> }
  backend__modules__m38_scenarios__Continuite: {  }
  backend__modules__m38_scenarios__Essai: { hypothese: string; favorable?: Record<string, string>; defavorable?: Record<string, string>; justification: string; auxiliaires?: Array<string> }
  backend__modules__m38_scenarios__Etape: { action: string; acteur: string; de?: string | null; vers?: string | null; duree_min?: string | null; duree_max?: string | null; disponible?: string | null; requiert?: Array<string>; donne?: Array<string>; observable?: string | null }
  backend__modules__m38_scenarios__Marque: { hypothese: string; etape: number; statut: "documentee" | "deduite" | "supposee" | "inconnue"; appuis?: Array<string> }
  backend__modules__m38_scenarios__Scenario: { hypothese: string; etapes: Array<Schemas["backend__modules__m38_scenarios__Etape"]> }
  backend__modules__m39_predictions__Attente: { hypothese: string; attendu: string }
  backend__modules__m39_predictions__Choisir: { question: string; attentes: Array<Schemas["backend__modules__m39_predictions__Attente"]>; conditions_communes: string }
  backend__modules__m39_predictions__Issues: { si_favorable: string; si_defavorable: string; si_inexploitable: string; cas_mixte?: string | null }
  backend__modules__m39_predictions__Lecture: { support: string; zone: string; periode: string; critere: string; facteurs_inutilisables: Array<string>; reserve?: string | null }
  backend__modules__m39_predictions__Rivale: { lecteur: string; prevision_rivale: string; difference: "distincte" | "confondue" }
  backend__modules__m40_matrice__Appui: { ligne: string; mecanisme: string; limite: string; contre_argument: string; test?: string | null; hypotheses_communes?: Array<string> }
  backend__modules__m40_matrice__Cellule: { ligne: string; h: string; rivale: string; appreciation: "appui_relatif" | "compatible" | "tension" | "refutation_conditionnelle" | "indetermine"; explication: string; condition?: string | null }
  backend__modules__m41_rivale__Mesure: { critere: string; requis: string; disponible_privilegiee: string; disponible_rivale: string }
  backend__modules__m41_rivale__Rivale: { version: string; contraintes: Array<Schemas["Contrainte"]>; auxiliaires_privilegiee?: Array<string>; auxiliaires_rivale?: Array<string> }
  backend__modules__m42_fragilite__Classer: {  }
  backend__modules__m42_fragilite__Combiner: { parametre: string; combinaisons?: Array<Record<string, string>> }
  backend__modules__m42_fragilite__Reference: { trajet?: string | null; parametres?: Array<Schemas["Param"]>; conclusions?: Array<Schemas["Conclusion"]> }
  backend__modules__m42_fragilite__Retirer: { retraits: Array<Array<string>> }
  backend__modules__m42_fragilite__Varier: { ordre_ou_etat?: Array<string> }
  backend__modules__m43_relecture__Comparer: { qualifications?: Array<Schemas["Qualifiee"]> }
  backend__modules__m43_relecture__Preparer: { sources: Array<string>; reperes?: Record<string, Array<string>>; question: string; termes_exclus?: Array<string>; conclusions_exclues?: Array<string> }
  backend__modules__m43_relecture__Releve: { citation: string; texte?: string | null; lecture: string; borne_min?: string | null; borne_max?: string | null; incertitude?: string | null; valeur?: string | null; heure?: string | null; negation?: boolean | null }
  backend__modules__m44_biais__Choix: { source: string; motif: string }
  backend__modules__m44_biais__Conclure: { hypothese_de_lien?: string | null; verification?: string | null; test_specifique?: string | null; valider?: boolean }
  backend__modules__m44_biais__Origine: { extrait: string; expression: string; reprises: Array<string> }
  backend__modules__m44_biais__Rapprocher: { extraits: Array<Schemas["ExtraitC"]>; constats: Array<Schemas["Constat"]> }
  backend__modules__m45_priorites__Action: { id: string; responsable: string; echeance: string; arret: string }
  backend__modules__m45_priorites__Attente: { id: string; motif: string; reprise: string }
  backend__modules__m45_priorites__Controle: { id: string; question: string; piece: string; evaluateur: string; changerait: string; test?: string | null; bloque_par?: Array<string> }
  backend__modules__m45_priorites__Controles: { controles: Array<Schemas["backend__modules__m45_priorites__Controle"]> }
  backend__modules__m46_demandes__Brouillon: { objet_neutre: string; termes_personnels?: Array<string> }
  backend__modules__m46_demandes__Suivi: { etape: "non_envoyee" | "envoyee_par_le_responsable" | "reponse_recue" | "refus" | "relance"; date?: string | null; interlocuteur?: string | null; reponse?: string | null; portee_refus?: string | null; justification_relance?: string | null }
  backend__modules__m47_reexamen__Avis: { autre_explication: string; donnees_a_reproduire: Array<string>; conditions: string }
  backend__modules__m47_reexamen__Support: { element: string; quantite_restante?: string | null; appui_quantite?: string | null; examens_passes?: Array<string>; conservation?: string | null; appui_conservation?: string | null }
  backend__modules__m48_questions__Origine: { comment_su: string; reperes_date: string; vecu_ou_appris: string }
  backend__modules__m48_questions__Point: { point: string; mots_cles: Array<string>; audition_complete_consultee: boolean }
  backend__modules__m50_fermeture__Decider: { decision: "suspendre" | "conclure" | "ecarter_sous_condition" | "maintenir_ouverte" | "rouvrir"; motif: string; indetermination?: string | null }
  backend__modules__m50_fermeture__Verifier: { cible: string; conclusion: "reponse_etayee" | "piste_possible" | "blocage_documentaire" | "refutation_sous_conditions"; issue: "favorable" | "defavorable" | "inexploitable" | "aucune"; resultat: string; appuis?: Array<string> }
  backend__modules__m51_conclusions__Attribution: { acte: string; personne?: string | null; periode?: string | null; lien?: string | null; confirmation?: string | null; decharge?: Array<string> }
  backend__modules__m51_conclusions__Proposition: { texte: string; marque: "Pièce" | "Calcul" | "Déduction" | "Spéculation" | "Non vérifié"; appuis?: Array<string>; conditions?: Array<string>; reserves_levees?: Array<Schemas["Levee"]>; objection: string }
  backend__modules__m52_transmission__Controler: { unites_et_signes_relus: boolean; conclusions_negatives_relues: boolean }
  backend__modules__m52_transmission__Soumettre: { decision: "valider_la_diffusion" | "refuser"; relue: boolean; motif: string; note_service?: string | null; appuis_note?: Array<string> }
  backend__modules__x01_reponses__Avis: { ligne: string; reponse: string; accepte: boolean; motif: string }
  backend__modules__x01_reponses__Demande: { question: string; affaire: string; lignes: Array<Schemas["backend__modules__x01_reponses__Ligne"]>; decision?: string | null; hypotheses?: Array<string>; depositaire?: string | null }
  backend__modules__x01_reponses__Ligne: { objet?: string | null; face?: string | null; fraction?: string | null; examen?: string | null; lieu?: string | null; debut?: string | null; fin?: string | null; id: string; citation: string }
  backend__modules__x01_reponses__Rapprocher: { avis?: Array<Schemas["backend__modules__x01_reponses__Avis"]> }
  backend__modules__x01_reponses__Reponse: { objet?: string | null; face?: string | null; fraction?: string | null; examen?: string | null; lieu?: string | null; debut?: string | null; fin?: string | null; id: string; citation: string; affaire?: string | null; nature: "resultat" | "resultat_negatif" | "non_concluant" | "non_realisee" | "partielle" | "renvoi"; contenu: string; objets_couverts?: Array<string>; renvoi_vers?: string | null; plages_fournies?: Array<Array<string>> }
  backend__modules__x02_precisions__Appui: { champ: "sujet" | "objet" | "verbe" | "heure" | "intervalle" | "polarite" | "mode" | "localisation" | "certitude"; maillon?: string | null; citation: string; famille?: string | null; documente: string; ne_documente_pas: string; debut?: string | null; fin?: string | null; repond: boolean }
  backend__modules__x02_precisions__Comparer: {  }
  backend__modules__x02_precisions__Maillon: { id: string; citation: string; assertion?: string | null; reprend?: Array<string>; sujet?: string | null; objet?: string | null; verbe?: string | null; localisation?: string | null; debut?: string | null; fin?: string | null; duree_affirmee?: boolean; marge?: boolean; polarite?: "affirmative" | "negative" | "indeterminee"; mode: "direct" | "rapporte"; certitude?: "inconnue" | "possible" | "probable" | "certain" }
  backend__modules__x03_fragments__Combiner: { meme_identifiant: boolean }
  backend__modules__x03_fragments__Registre: { nom: string; complet: "oui" | "non" | "inconnu"; appui_complet?: string | null; candidats: Array<Schemas["Candidat"]>; criteres_ajoutes?: Array<string> }
  backend__modules__x03_fragments__Soumettre: { explication_ordinaire?: string; controle: string; document: string; depositaire?: string | null; hypotheses?: Array<string>; decision?: string | null }
  backend__modules__x04_inverse__Chercher: {  }
  backend__modules__x04_inverse__Detail: { citation?: string | null; hypothese?: boolean; nom: string; x: string; y: string; z: string }
  backend__modules__x04_inverse__Grille: { x_min: string; x_max: string; y_min: string; y_max: string; pas: string; hauteur: string }
  backend__modules__x04_inverse__Obstacle: { citation?: string | null; hypothese?: boolean; nom: string; x1: string; y1: string; x2: string; y2: string; forme?: "mur" | "boite" | null; bas?: string; haut: string; depuis?: string | null; jusqu_a?: string | null }
  backend__modules__x04_inverse__Position: { nom: string; x: string; y: string; z: string }
  backend__modules__x04_inverse__Variante: { nom: string; changements: Record<string, string>; raison: string }
  backend__modules__x05_separation__Comparer: {  }
  backend__modules__x05_separation__Issues: { tests: Array<Schemas["TestIssues"]> }
  backend__modules__x05_separation__Scenarios: { question: string; hypotheses: Array<string>; copies?: Array<Schemas["Copie"]>; exclusifs: boolean; exhaustifs: boolean }
  backend__modules__x07_couverture__Choisir: { decisions: Array<Schemas["backend__modules__x07_couverture__Choix"]> }
  backend__modules__x07_couverture__Choix: { id: string; decision: "meme_objet" | "objets_differents" | "indetermine"; motif: string }
  backend__modules__x07_couverture__Ligne: { sujet: "actes" | "acces" | "deplacements" | "traces_et_objets" | "avant" | "pendant" | "apres" | "decouverte" | "temoins" | "recherches_sans_resultat" | "auteur_des_actes"; question?: string | null; abandon?: string | null; appuis?: Array<string>; scenario?: boolean }
}

export interface Routes {
  "GET /capacites": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "PUT /capacites": { chemin: Vide; requete: Vide; corps: Schemas["Plafonds"]; reponse: Record<string, unknown> }
  "GET /cases": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /cases": { chemin: Vide; requete: Vide; corps: Schemas["DossierNouveau"]; reponse: Record<string, unknown> }
  "GET /cases/{case}": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "PATCH /cases/{case}": { chemin: { case: string }; requete: Vide; corps: Schemas["DossierModif"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/apercu-contexte": { chemin: { case: string }; requete: Vide; corps: Schemas["DemandeApercu"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/assertions": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/autorisations-comparaison": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/autorisations-comparaison": { chemin: { case: string }; requete: Vide; corps: Schemas["NouvelleAutorisation"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/autorisations-comparaison/{code}/retrait": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["Cloture"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/calculations": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/citation": { chemin: { case: string }; requete: { ref: string }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/citation/controle": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Controle"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/comparisons": { chemin: { case: string }; requete: { module?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/conservation": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "PUT /cases/{case}/conservation": { chemin: { case: string }; requete: Vide; corps: Schemas["Conservation"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/corpora": { chemin: { case: string }; requete: { module?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/correspondances": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "PUT /cases/{case}/correspondances": { chemin: { case: string }; requete: Vide; corps: Schemas["Correspondance"]; reponse: Record<string, unknown> }
  "DELETE /cases/{case}/correspondances/{code}": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/coverage": { chemin: { case: string }; requete: { source?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/coverage": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Declaration"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/decisions": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/discrepancies": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/entities": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/events": { chemin: { case: string }; requete: { apres?: number }; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /cases/{case}/events-list": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/exhibits": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/exports": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /cases/{case}/exports": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_exports__Demande"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/exports/{code}/fichier": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: unknown }
  "GET /cases/{case}/extensions": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "PUT /cases/{case}/extensions": { chemin: { case: string }; requete: Vide; corps: Schemas["Activation"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/families": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/fiches/{code}": { chemin: { code: string; case: string }; requete: { rev?: number | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/fiches/{code}/extraits-compares": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/fiches/{code}/recalcul": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["Rejeu"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/flux": { chemin: { case: string }; requete: { apres?: number; une_fois?: boolean }; corps: undefined; reponse: unknown }
  "GET /cases/{case}/graph": { chemin: { case: string }; requete: { centre?: Array<string>; profondeur?: number; type?: Array<string>; perimetre?: boolean; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/holds/{hold}/release": { chemin: { hold: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/hors-circuit": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/hypotheses": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/impacts": { chemin: { case: string }; requete: { ref?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/imports": { chemin: { case: string }; requete: Vide; corps: FormData; reponse: Record<string, unknown> }
  "GET /cases/{case}/interviews": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/lignes-couvertes": { chemin: { case: string }; requete: { source?: string | null }; corps: undefined; reponse: Array<Schemas["PieceCouverte"]> }
  "GET /cases/{case}/media": { chemin: { case: string }; requete: { module?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/members": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "PUT /cases/{case}/members": { chemin: { case: string }; requete: Vide; corps: Schemas["Membre"]; reponse: Array<Record<string, unknown>> }
  "DELETE /cases/{case}/members/{login}": { chemin: { login: string; case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /cases/{case}/modules/M01/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Question_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M01/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Actes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M01/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Alternatives_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M01/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Roles___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M01/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Conclusions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M02/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M02/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Cadre___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M02/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Proteger_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M02/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Transmettre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M02/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M03/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suite_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M03/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Pistes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M03/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Classements_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M03/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Vue_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M03/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Moyens_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M04/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Prealables_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M04/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Lots___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M04/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Plan___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M04/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Controles___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M04/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reprises_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M05/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inventorier_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M05/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M05/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conserver___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M05/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M05/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M06/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lacune_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M06/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Preparer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M06/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Consulter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M06/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Controler___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M06/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Consigner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M07/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decouper_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M07/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Declarer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M07/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M07/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Lots___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M07/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rapprocher___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M08/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Remonter___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M08/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Grouper_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M08/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M08/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M08/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Retirer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M09/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Extraire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M09/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M09/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Coder_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M09/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conserver___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M09/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lier_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M10/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Entites_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M10/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ambigues_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M10/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapprochement_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M10/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Essai_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M10/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Decider___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M11/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Roles___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M11/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Propositions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M11/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Details_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M11/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M11/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Varier___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M12/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Habitudes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M12/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Points_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M12/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Verifs_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M12/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Projets_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M12/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Borne_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M13/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Situer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M13/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M13/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Relever_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M13/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Aligner___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M13/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Accompagner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M14/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Grille_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M14/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Formuler___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M14/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reperer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M14/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Corriger_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M14/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Tester___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M15/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Placer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M15/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___4"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M15/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M15/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Chercher___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M15/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M16/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Aligner___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M16/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Classer___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M16/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Formuler___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M16/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Eprouver___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M16/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Resoudre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M17/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Remonter___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M17/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_SeparerTypes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M17/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M17/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M17/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Brancher_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M18/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Origine___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M18/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decalage_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M18/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___5"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M18/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Calibrer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M18/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Partager_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M19/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Creer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M19/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Durer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M19/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Sequencer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M19/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Propager_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M19/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Isoler_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M20/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Borner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M20/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M20/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M20/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Temoigner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M20/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Basculer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M21/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Plan___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M21/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Etablir_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M21/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Historiser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M21/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Integrer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M21/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_ComparerVersions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M22/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Relier___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M22/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Tracer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M22/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Additionner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M22/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Eprouver___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M22/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Obliger_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M23/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Coter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M23/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Viser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M23/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Eclairer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M23/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Varier___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M23/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M24/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Identifier_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M24/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reconstituer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M24/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M24/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_ComparerSituations_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M24/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M25/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Registre___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M25/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Numerotations_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M25/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Parentes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M25/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Reperes___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M25/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ordonner_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M26/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Supports_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M26/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Continuite___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M26/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Transcriptions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M26/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Traitements_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M26/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Aligner___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M27/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Trace_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M27/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Temps_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M27/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___4"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M27/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Localiser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M27/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Relier___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M28/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Definir___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M28/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Persister_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M28/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Couvrir_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M28/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Resultat_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M28/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M29/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Support___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M29/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Normaliser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M29/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Segmenter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M29/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Tester___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M29/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Confronter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M30/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Etapes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M30/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Materiels_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M30/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Informations_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M30/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Branches_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M30/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Regrouper_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M31/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Definir___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M31/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Corpus_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M31/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Controles___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M31/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapporter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M31/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Repeter_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M32/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Recenser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M32/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___4"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M32/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Disponibilite_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M32/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Commune_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M32/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Dire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M33/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Raccorder_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M33/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Transferts_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M33/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_References_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M33/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Examens_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M33/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suspendre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M34/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapport_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M34/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___5"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M34/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Limites_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M34/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Scenarios___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M34/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Portee_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M35/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Traces_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M35/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Comparaisons_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M35/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Contacts_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M35/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Groupes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M35/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Retrait_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M36/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_AvisListe_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M36/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Reperes___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M36/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Delais_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M36/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ordres_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M36/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Questions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M37/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Cadre___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M37/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Dimensions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M37/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Combiner___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M37/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Residu_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M37/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Fiches_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M38/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decrire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M38/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Marquer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M38/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Continuite___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M38/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Essais_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M38/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Diverger_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M39/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Choisir___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M39/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lecture_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M39/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Issues___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M39/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Geler_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M39/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rivale___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M40/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lignes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M40/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Comparabilite_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M40/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Cellules_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M40/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Motifs_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M40/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Resume_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M41/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Privilegiee_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M41/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rivale___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M41/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decharges_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M41/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inverser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M41/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Contre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M42/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reference_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M42/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Retirer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M42/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Varier___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M42/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Combiner___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M42/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Classer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M43/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Preparer___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M43/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Deposer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M43/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Statut_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M43/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___4"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M43/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Arbitrer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M44/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Audit_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M44/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Poser_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M44/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rapprocher___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M44/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Circuler_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M44/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___4"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M45/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Controles___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M45/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Urgences_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M45/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Faisabilites_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M45/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ordre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M45/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Retenir_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M46/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Depositaire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M46/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Document_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M46/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Minimum_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M46/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Brouillon_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M46/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suivi_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M47/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ancien_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M47/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Support___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M47/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Gains_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M47/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Service_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M47/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Avis_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M48/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Point_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M48/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Guide_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M48/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Origine___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M48/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Nettoyer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M48/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Risques_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M49/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Nouvelle_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M49/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Changements_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M49/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suivre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M49/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Refaire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M49/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inscrire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M50/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M50/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ecartees_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M50/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Manques_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M50/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Declencheurs_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M50/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Decider___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M51/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Mecanisme_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M51/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Recherche_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M51/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Attributions_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M51/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Annexe_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M51/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Synthese_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M52/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inventaire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M52/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Controler___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M52/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Produire_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M52/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reprendre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/M52/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Soumettre___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X01/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Demande_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X01/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reponses_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X01/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rapprocher___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X01/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ouvrir_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X02/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Chaine_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X02/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___5"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X02/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Appuyer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X02/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Dependre_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X03/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Fragments_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X03/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Registre___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X03/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Combiner___3"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X03/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Soumettre___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X04/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Espace_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X04/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Observations_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X04/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Chercher___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X04/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Enchainer_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X05/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Scenarios___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X05/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Issues___2"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X05/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___6"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X05/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Recommander_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X07/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Tableau_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X07/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Listes_"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X07/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Choisir___1"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/modules/X07/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Bilan_"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/modules/{module}": { chemin: { module: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/objects/{code}": { chemin: { code: string; case: string }; requete: { rev?: number | null }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/objects/{code}/relecture": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["RelectureIA"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/objects/{code}/revisions": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /cases/{case}/objects/{code}/revisions": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["RevisionObjet"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/operations": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /cases/{case}/operations/{op}/sans-objet": { chemin: { op: string; case: string }; requete: Vide; corps: Schemas["SansObjet"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/pistes": { chemin: { case: string }; requete: { acte?: string | null; periode?: string | null; source?: string | null; nouveaute?: "deja_traite" | "partiellement_traite" | "nouveau_depuis_la_decision" | "traitement_anterieur_inconnu" | null; objection?: boolean | null; accessibilite?: "dans_le_dossier" | "a_demander" | null; etat?: "a_verifier" | "a_revoir" | "retenue" | "en_attente" | "rejetee" | "close" | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/pistes/{code}": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/pistes/{code}/decision": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["DecisionPiste"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/plans": { chemin: { case: string }; requete: Vide; corps: Schemas["Options"]; reponse: Schemas["Plan-Output"] }
  "GET /cases/{case}/proposals": { chemin: { case: string }; requete: { etat?: string | null; run?: string | null; operation?: string | null; role?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Schemas["Propositions-Output"] }
  "POST /cases/{case}/proposals/acceptation": { chemin: { case: string }; requete: Vide; corps: Schemas["Acceptation"]; reponse: Schemas["Acceptations"] }
  "GET /cases/{case}/proposals/groupes": { chemin: { case: string }; requete: { etat?: string; run?: string | null; role?: string | null; rubrique?: "conclusions" | "ecarts" | "analyses" | "releves" | null; autour?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Schemas["FileRelecture"] }
  "GET /cases/{case}/proposals/{proposal}": { chemin: { proposal: string; case: string }; requete: Vide; corps: undefined; reponse: Schemas["PropositionVue"] }
  "POST /cases/{case}/proposals/{proposal}/review": { chemin: { proposal: string; case: string }; requete: Vide; corps: Schemas["DecisionRevue"]; reponse: Schemas["RevueFaite"] }
  "GET /cases/{case}/provisoires/{code}": { chemin: { code: string; case: string }; requete: Vide; corps: undefined; reponse: Schemas["OrigineProvisoire"] }
  "GET /cases/{case}/reconnaissance": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Schemas["Reconnaissance"] }
  "POST /cases/{case}/registre/apercu": { chemin: { case: string }; requete: Vide; corps: FormData; reponse: Record<string, unknown> }
  "POST /cases/{case}/registre/{lot}/integrer": { chemin: { lot: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/reports": { chemin: { case: string }; requete: { module?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/resume": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/revisions": { chemin: { case: string }; requete: { depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/runs": { chemin: { case: string }; requete: Vide; corps: Schemas["Lancer"]; reponse: Schemas["Detail-Output"] }
  "GET /cases/{case}/runs": { chemin: { case: string }; requete: { limite?: number; depuis?: number }; corps: undefined; reponse: Array<Schemas["Resume-Output"]> }
  "GET /cases/{case}/runs/{run}": { chemin: { run: string; case: string }; requete: Vide; corps: undefined; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/accord": { chemin: { run: string; case: string }; requete: Vide; corps: Schemas["Accord"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/budget": { chemin: { run: string; case: string }; requete: Vide; corps: Schemas["NouveauBudget"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/cancel": { chemin: { run: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_agents__Portee"]; reponse: Schemas["Detail-Output"] }
  "GET /cases/{case}/runs/{run}/envoi": { chemin: { run: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/runs/{run}/events": { chemin: { case: string; run: string }; requete: { apres?: number; une_fois?: boolean }; corps: undefined; reponse: unknown }
  "POST /cases/{case}/runs/{run}/pause": { chemin: { run: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_agents__Portee"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/resume": { chemin: { run: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_agents__Portee"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/start": { chemin: { run: string; case: string }; requete: Vide; corps: undefined; reponse: Schemas["Detail-Output"] }
  "GET /cases/{case}/runs/{run}/tasks/{task}": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: undefined; reponse: Schemas["TacheDetail"] }
  "POST /cases/{case}/runs/{run}/tasks/{task}/cancel": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: Schemas["GesteTache"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/tasks/{task}/close": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: Schemas["Cloture"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/tasks/{task}/pause": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: Schemas["GesteTache"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/tasks/{task}/reconcile": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_agents__Rapprochement"]; reponse: Schemas["Detail-Output"] }
  "POST /cases/{case}/runs/{run}/tasks/{task}/resume": { chemin: { run: string; task: string; case: string }; requete: Vide; corps: Schemas["GesteTache"]; reponse: Schemas["Detail-Output"] }
  "GET /cases/{case}/scenes": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/search": { chemin: { case: string }; requete: { q: string; exact?: boolean; accents?: boolean; flou?: boolean; variante?: Array<string>; source?: Array<string>; type?: Array<string>; support?: Array<string>; droit?: Array<string>; producteur?: string | null; date?: string | null; personne?: string | null; phase?: number | null; statut?: Array<"pret" | "partiel" | "cite" | "non_cite" | "examine" | "non_examine" | "verifie">; depuis?: number; limite?: number; voisins?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/sources": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/sources/{source}": { chemin: { source: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/corrections": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Correction"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/droits": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Droits"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/sources/{source}/effacement": { chemin: { source: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/effacement": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Effacement"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/image-preparee": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Confirmee"]; reponse: Schemas["ImagePreparee"] }
  "POST /cases/{case}/sources/{source}/image-preparee/apercu": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Masquage"]; reponse: Schemas["ImageApercue"] }
  "POST /cases/{case}/sources/{source}/ocr": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["DemandeOcr"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/sources/{source}/original": { chemin: { source: string; case: string }; requete: Vide; corps: undefined; reponse: unknown }
  "GET /cases/{case}/sources/{source}/pages/{page}/image": { chemin: { source: string; page: number; case: string }; requete: { ppp?: number }; corps: undefined; reponse: unknown }
  "POST /cases/{case}/sources/{source}/relecture": { chemin: { source: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/retablissement": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Motif"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/retrait": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Motif"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/sources/{source}/spans": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Selection"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/sources/{source}/units": { chemin: { source: string; case: string }; requete: { rev?: number | null; depuis?: number; limite?: number; type?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/termes": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Schemas["Termes"] }
  "POST /cases/{case}/termes/codes": { chemin: { case: string }; requete: Vide; corps: Schemas["CodageTermes"]; reponse: Record<string, Array<string>> }
  "POST /cases/{case}/termes/declarations": { chemin: { case: string }; requete: Vide; corps: Schemas["ListeTermes"]; reponse: Record<string, number> }
  "POST /cases/{case}/termes/retour": { chemin: { case: string }; requete: Vide; corps: Schemas["ListeTermes"]; reponse: Record<string, number> }
  "GET /cases/{case}/tests": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined; reponse: Record<string, unknown> }
  "POST /cases/{case}/tests/{test}/freeze": { chemin: { test: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_dossiers__Gel"]; reponse: Record<string, unknown> }
  "POST /cases/{case}/tests/{test}/resultat": { chemin: { test: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_dossiers__Resultat"]; reponse: Record<string, unknown> }
  "GET /cases/{case}/time-solves": { chemin: { case: string }; requete: { module?: string | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/timeline": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/vues/activite": { chemin: { case: string }; requete: { apres?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/vues/objets": { chemin: { case: string }; requete: { categorie?: Array<string>; module?: Array<string>; etat?: string | null; a_reexaminer?: boolean | null; ia?: "non_relu" | "relu" | null; depuis?: number; limite?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/vues/pieces/{source}/usages": { chemin: { source: string; case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /cases/{case}/vues/tableau": { chemin: { case: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /commandes": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /demonstration": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /evaluations/campagnes": { chemin: Vide; requete: Vide; corps: Schemas["NouvelleCampagne"]; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}/affectation": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/cas": { chemin: { campagne: string }; requete: Vide; corps: Schemas["CasSaisi"]; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/cas/depuis-dossier": { chemin: { campagne: string }; requete: Vide; corps: Schemas["CasDepuisDossier"]; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/cas/{code}/expositions": { chemin: { campagne: string; code: string }; requete: Vide; corps: Schemas["backend__api__routes_evaluation__Exposition"]; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/cas/{code}/reveler": { chemin: { campagne: string; code: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}/cas/{code}/scelle": { chemin: { campagne: string; code: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/clore": { chemin: { campagne: string }; requete: Vide; corps: Schemas["backend__api__routes_evaluation__Motif"]; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/figer": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /evaluations/campagnes/{campagne}/lot": { chemin: { campagne: string }; requete: Vide; corps: Schemas["ChoixLot"]; reponse: Record<string, unknown> }
  "PUT /evaluations/campagnes/{campagne}/participants": { chemin: { campagne: string }; requete: Vide; corps: Schemas["NouveauParticipant"]; reponse: Record<string, unknown> }
  "DELETE /evaluations/campagnes/{campagne}/participants/{login}": { chemin: { campagne: string; login: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}/passages": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /evaluations/campagnes/{campagne}/passages/{code}/abandon": { chemin: { campagne: string; code: string }; requete: Vide; corps: Schemas["Abandon"]; reponse: Record<string, unknown> }
  "PUT /evaluations/campagnes/{campagne}/protocole": { chemin: { campagne: string }; requete: Vide; corps: Schemas["Protocole"]; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}/resultats": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/campagnes/{campagne}/travaux": { chemin: { campagne: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /evaluations/lots": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /evaluations/passages/{code}": { chemin: { code: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "PUT /evaluations/passages/{code}/brouillon": { chemin: { code: string }; requete: Vide; corps: Schemas["backend__evaluation__passages__Brouillon"]; reponse: Record<string, unknown> }
  "POST /evaluations/passages/{code}/demarrer": { chemin: { code: string }; requete: Vide; corps: Schemas["backend__evaluation__passages__Declaration"]; reponse: Record<string, unknown> }
  "POST /evaluations/passages/{code}/gel": { chemin: { code: string }; requete: Vide; corps: Schemas["backend__evaluation__passages__Gel"]; reponse: Record<string, unknown> }
  "GET /evaluations/passages/{code}/pieces": { chemin: { code: string }; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /evaluations/passages/{code}/pieces/{piece}": { chemin: { code: string; piece: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/passages/{code}/recherche": { chemin: { code: string }; requete: { q: string; exact?: boolean; flou?: boolean; depuis?: number }; corps: undefined; reponse: Record<string, unknown> }
  "GET /evaluations/travaux/{code}": { chemin: { code: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /evaluations/travaux/{code}/arbitrage": { chemin: { code: string }; requete: Vide; corps: Schemas["DecisionArbitrage"]; reponse: Record<string, unknown> }
  "POST /evaluations/travaux/{code}/avis": { chemin: { code: string }; requete: Vide; corps: Schemas["AvisAveugle"]; reponse: Record<string, unknown> }
  "POST /evaluations/travaux/{code}/issues": { chemin: { code: string }; requete: Vide; corps: Schemas["AvisIssue"]; reponse: Record<string, unknown> }
  "GET /extensions": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /fournisseurs": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Schemas["FournisseurVue"]> }
  "PUT /fournisseurs/{nom}": { chemin: { nom: string }; requete: Vide; corps: Schemas["ReglageFournisseur"]; reponse: Array<Schemas["FournisseurVue"]> }
  "POST /fournisseurs/{nom}/verification": { chemin: { nom: string }; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /initialisation": { chemin: Vide; requete: Vide; corps: Schemas["NouveauCompte"]; reponse: Record<string, unknown> }
  "GET /installation": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /methode": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "GET /objets/schemas": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /restaurations": { chemin: Vide; requete: Vide; corps: FormData; reponse: Record<string, unknown> }
  "POST /restaurations/controle": { chemin: Vide; requete: Vide; corps: FormData; reponse: Record<string, unknown> }
  "GET /roles": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Schemas["RoleVue"]> }
  "GET /sante": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /session": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "POST /session": { chemin: Vide; requete: Vide; corps: Schemas["Identifiants"]; reponse: Record<string, unknown> }
  "DELETE /session": { chemin: Vide; requete: Vide; corps: undefined; reponse: Record<string, unknown> }
  "GET /utilisateurs": { chemin: Vide; requete: Vide; corps: undefined; reponse: Array<Record<string, unknown>> }
  "POST /utilisateurs": { chemin: Vide; requete: Vide; corps: Schemas["NouveauCompte"]; reponse: Record<string, unknown> }
  "PATCH /utilisateurs/{uid}": { chemin: { uid: string }; requete: Vide; corps: Schemas["ReglageCompte"]; reponse: Record<string, unknown> }
}

export type Vide = Record<never, never>
