// Fichier généré par scripts/generer-types.mjs depuis OpenAPI. Ne pas modifier à la main.

export interface Schemas {
  ACorriger: { evenement: string; lecture?: string | null }
  Acces: { nom: string; de: string; vers: string; position?: [string, string] | null }
  Accompagner: { situation: "mineur" | "vulnerable" | "ni_l_un_ni_l_autre" | "inconnue"; age?: number | null; fondement?: string | null; mesures?: Array<Schemas["backend__modules__m13_entretiens__Mesure"]>; limites?: string | null }
  Acquis: { niveau: "zone" | "objet" | "identification" | "souvenir"; citation: string }
  Actes: { actes: Array<Schemas["backend__modules__m01_questions__Acte"]> }
  Activation: { actif: boolean }
  Activite: { libelle: string; citation: string }
  Additionner: { parcours: Array<Schemas["Parcours"]> }
  Alternative: { acte: string; pas_eu_lieu: string; mal_date: string; ordinaire: string }
  Alternatives: { alternatives: Array<Schemas["Alternative"]> }
  Ambigues: { mentions?: Array<Schemas["Mention"]> }
  Ancien: { rapport: string; ancienne_question: string; methode?: string | null; resultat: string; limites?: string | null; nouvelle_question: string }
  Annexe: { decharge?: Array<string>; incertitudes: Array<string>; corrections?: Array<string> }
  Annonce: { source: string; pages: number }
  Appel_Accompagner_: { donnees: Schemas["Accompagner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Actes_: { donnees: Schemas["Actes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Additionner_: { donnees: Schemas["Additionner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Alternatives_: { donnees: Schemas["Alternatives"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ambigues_: { donnees: Schemas["Ambigues"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ancien_: { donnees: Schemas["Ancien"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Annexe_: { donnees: Schemas["Annexe"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Attributions_: { donnees: Schemas["Attributions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_AvisListe_: { donnees: Schemas["AvisListe"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Avis_: { donnees: Schemas["backend__modules__m47_reexamen__Avis"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Basculer_: { donnees: Schemas["Basculer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Borne_: { donnees: Schemas["Borne"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Borner_: { donnees: Schemas["Borner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Brancher_: { donnees: Schemas["Brancher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Brouillon_: { donnees: Schemas["Brouillon"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Cadre_: { donnees: Schemas["Cadre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Calibrer_: { donnees: Schemas["Calibrer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Cellules_: { donnees: Schemas["Cellules"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Changements_: { donnees: Schemas["Changements"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Chercher_: { donnees: Schemas["Chercher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Choisir_: { donnees: Schemas["Choisir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Classements_: { donnees: Schemas["Classements"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Classer_: { donnees: Schemas["Classer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Coder_: { donnees: Schemas["Coder"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Combiner_: { donnees: Schemas["Combiner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Comparabilite_: { donnees: Schemas["Comparabilite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Comparaisons_: { donnees: Schemas["Comparaisons"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_ComparerSituations_: { donnees: Schemas["ComparerSituations"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_ComparerVersions_: { donnees: Schemas["ComparerVersions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Conclusions_: { donnees: Schemas["Conclusions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Consigner_: { donnees: Schemas["Consigner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Consulter_: { donnees: Schemas["Consulter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Contacts_: { donnees: Schemas["Contacts"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Contre_: { donnees: Schemas["Contre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Controler_: { donnees: Schemas["Controler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Controles_: { donnees: Schemas["Controles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Corriger_: { donnees: Schemas["Corriger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Coter_: { donnees: Schemas["Coter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Creer_: { donnees: Schemas["Creer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decalage_: { donnees: Schemas["Decalage"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decharges_: { donnees: Schemas["Decharges"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Declarer_: { donnees: Schemas["Declarer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Declencheurs_: { donnees: Schemas["Declencheurs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Decouper_: { donnees: Schemas["Decouper"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Delais_: { donnees: Schemas["Delais"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Depositaire_: { donnees: Schemas["Depositaire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Details_: { donnees: Schemas["Details"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Dimensions_: { donnees: Schemas["Dimensions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Document_: { donnees: Schemas["Document"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Durer_: { donnees: Schemas["Durer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ecartees_: { donnees: Schemas["Ecartees"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Eclairer_: { donnees: Schemas["Eclairer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Entites_: { donnees: Schemas["Entites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Essai_: { donnees: Schemas["backend__modules__m10_identites__Essai"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Etablir_: { donnees: Schemas["Etablir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Examens_: { donnees: Schemas["Examens"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Extraire_: { donnees: Schemas["Extraire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Faisabilites_: { donnees: Schemas["Faisabilites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Fiches_: { donnees: Schemas["Fiches"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Gains_: { donnees: Schemas["Gains"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Geler_: { donnees: Schemas["Geler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Grille_: { donnees: Schemas["Grille"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Grouper_: { donnees: Schemas["Grouper"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Groupes_: { donnees: Schemas["Groupes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Guide_: { donnees: Schemas["Guide"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Habitudes_: { donnees: Schemas["Habitudes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Historiser_: { donnees: Schemas["Historiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Identifier_: { donnees: Schemas["Identifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inscrire_: { donnees: Schemas["Inscrire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Integrer_: { donnees: Schemas["Integrer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inventorier_: { donnees: Schemas["Inventorier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Inverser_: { donnees: Schemas["Inverser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Isoler_: { donnees: Schemas["Isoler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Issues_: { donnees: Schemas["Issues"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lacune_: { donnees: Schemas["Lacune"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lecture_: { donnees: Schemas["backend__modules__m39_predictions__Lecture"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lier_: { donnees: Schemas["Lier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lignes_: { donnees: Schemas["Lignes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Limites_: { donnees: Schemas["Limites"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Lots_: { donnees: Schemas["Lots"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Manques_: { donnees: Schemas["Manques"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Mecanisme_: { donnees: Schemas["Mecanisme"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Minimum_: { donnees: Schemas["Minimum"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Motifs_: { donnees: Schemas["Motifs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Moyens_: { donnees: Schemas["Moyens"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Nettoyer_: { donnees: Schemas["Nettoyer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Nouvelle_: { donnees: Schemas["Nouvelle"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Obliger_: { donnees: Schemas["Obliger"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ordre_: { donnees: Schemas["Ordre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Ordres_: { donnees: Schemas["Ordres"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Partager_: { donnees: Schemas["Partager"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Pistes_: { donnees: Schemas["Pistes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Placer_: { donnees: Schemas["Placer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Plan_: { donnees: Schemas["Plan"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Point_: { donnees: Schemas["backend__modules__m48_questions__Point"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Points_: { donnees: Schemas["Points"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Portee_: { donnees: Schemas["Portee"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Preparer_: { donnees: Schemas["Preparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Privilegiee_: { donnees: Schemas["Privilegiee"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Projets_: { donnees: Schemas["Projets"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Propager_: { donnees: Schemas["Propager"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Propositions_: { donnees: Schemas["Propositions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Question_: { donnees: Schemas["Question"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Questions_: { donnees: Schemas["Questions"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Raccorder_: { donnees: Schemas["Raccorder"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapport_: { donnees: Schemas["Rapport"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapprochement_: { donnees: Schemas["Rapprochement"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Rapprocher_: { donnees: Schemas["Rapprocher"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Recherche_: { donnees: Schemas["Recherche"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reconstituer_: { donnees: Schemas["Reconstituer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Refaire_: { donnees: Schemas["Refaire"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_References_: { donnees: Schemas["References"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Relever_: { donnees: Schemas["Relever"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Relier_: { donnees: Schemas["Relier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reperer_: { donnees: Schemas["Reperer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Reperes_: { donnees: Schemas["Reperes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Residu_: { donnees: Schemas["Residu"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Resoudre_: { donnees: Schemas["Resoudre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Resume_: { donnees: Schemas["Resume"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Retenir_: { donnees: Schemas["Retenir"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Retirer_: { donnees: Schemas["Retirer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Retrait_: { donnees: Schemas["Retrait"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Risques_: { donnees: Schemas["Risques"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Scenarios_: { donnees: Schemas["Scenarios"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_SeparerTypes_: { donnees: Schemas["SeparerTypes"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Sequencer_: { donnees: Schemas["Sequencer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Service_: { donnees: Schemas["Service"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Situer_: { donnees: Schemas["Situer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suite_: { donnees: Schemas["Suite"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suivi_: { donnees: Schemas["backend__modules__m46_demandes__Suivi"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suivre_: { donnees: Schemas["Suivre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Support_: { donnees: Schemas["Support"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Suspendre_: { donnees: Schemas["Suspendre"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Synthese_: { donnees: Schemas["Synthese"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Temoigner_: { donnees: Schemas["Temoigner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Tester_: { donnees: Schemas["Tester"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Tracer_: { donnees: Schemas["Tracer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Traces_: { donnees: Schemas["Traces"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Transferts_: { donnees: Schemas["Transferts"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Urgences_: { donnees: Schemas["Urgences"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Verifs_: { donnees: Schemas["Verifs"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Viser_: { donnees: Schemas["Viser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appel_Vue_: { donnees: Schemas["Vue"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  Appui: { ligne: string; mecanisme: string; limite: string; contre_argument: string; test?: string | null; hypotheses_communes?: Array<string> }
  Attendue: { libelle: string; cote?: string | null; source?: string | null; annoncee_par?: string | null }
  Attribution: { acte: string; personne?: string | null; periode?: string | null; lien?: string | null; confirmation?: string | null; decharge?: Array<string> }
  Attributions: { attributions: Array<Schemas["Attribution"]> }
  Attributs: { rang: number; sujet?: string | null; action?: string | null; objet?: string | null; lieu?: string | null; temps?: string | null; polarite: "affirmative" | "negative" | "indeterminee"; certitude: "ferme" | "approximative" | "incertaine" | "ne_sait_plus" | "non_precisee" }
  AutreOrigine: { citation?: string | null; hypothese?: boolean; libelle: string }
  AvisListe: { avis: Array<Schemas["backend__modules__m36_medico_legal__Avis"]> }
  Basculer: { parametre: "decalage_arrivee" | "decalage_depart" | "duree_min" | "duree_max" | "depart_min" | "depart_max" | "arrivee_min" | "arrivee_max"; essais?: Array<string> }
  Body_importer_api_v1_cases__case__imports_post: { fichier: Blob; infos?: string }
  Boite: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "boite"; x_min: string; x_max: string; y_min: string; y_max: string }
  Borne: { premier_point_a_verifier: string; piece_qui_preciserait: string }
  Borner: { origine?: string | null; depart: Schemas["Instant"]; duree: Schemas["DureeTrajet"]; arrivee: Schemas["Instant"]; dependances?: Array<string> }
  Brancher: { branches: Array<Schemas["backend__modules__m17_heures__Branche"]> }
  Brouillon: { objet_neutre: string; termes_personnels?: Array<string> }
  Cadre: { question: string; proposition: string; contraire: string; objet: string; lieu: string; periode: string }
  Calibrer: { points: Array<Schemas["PointCommun"]> }
  Cellules: { cellules: Array<Schemas["backend__modules__m40_matrice__Cellule"]> }
  Champ: { citation?: string | null; hypothese?: boolean; direction: [string, string, string]; demi_largeur: string }
  Changements: { sorts?: Array<Schemas["Sort"]> }
  Chercher: { elements?: Array<Schemas["Exterieur"]>; recherche?: string | null }
  Choisir: { question: string; attentes: Array<Schemas["backend__modules__m39_predictions__Attente"]>; conditions_communes: string }
  Classement: { piste: string; statut: "verifiee_sans_resultat" | "ecartee_sur_hypothese" | "en_attente" | "non_retrouvee" | "jamais_effectuee"; hypothese_d_exclusion?: string | null; preuve_d_absence?: string | null }
  Classements: { classements: Array<Schemas["Classement"]> }
  Classer: { categorie: "contradiction_stricte" | "divergence" | "omission" | "ambiguite" | "apparence_resolue" | "non_comparable"; motif: string; autre_explication: string }
  Codage: { rang: number; nature: "observation" | "declaration" | "question" | "propos_rapporte" | "mesure" | "expertise" | "calcul" | "deduction" | "interpretation" | "hypothese" | "speculation" | "autre" }
  Coder: { codages: Array<Schemas["Codage"]> }
  Combiner: { branches: Array<Schemas["backend__modules__m37_branches__Branche"]> }
  Comparabilite: { paires: Array<Schemas["Comparable"]> }
  Comparable: { ligne: string; h: string; rivale: string; comparable: boolean; motif: string }
  Comparaison: { trace: string; niveau: "ressemblance_visuelle" | "compatibilite_de_classe" | "comparaison_instrumentale" | "attribution_formulee"; conclusion: string; citation?: string | null; correction?: string | null }
  Comparaisons: { comparaisons: Array<Schemas["Comparaison"]> }
  ComparerSituations: { situations: Array<Schemas["Situation"]>; commentaire?: string | null }
  ComparerVersions: { gauche: string; droite: string }
  Composante: { citation?: string | null; hypothese?: boolean; type: "precision" | "derive" | "latence" | "arrondi"; connue?: boolean; min?: string | null; max?: string | null }
  Conclusions: { reponses: Array<Schemas["Reponse"]>; si_mal_posee: string; si_indetermine: string }
  Condition: { citation?: string | null; hypothese?: boolean; nom: string; instant: string; eclairage: "jour" | "crepuscule" | "nuit_sans_source" | "artificiel" | "inconnu"; fermes?: Array<string>; absents?: Array<string>; contraste?: "fort" | "faible" | "inconnu"; duree_exposition_s?: string | null; eclairement_lux?: string | null }
  Consigner: { infructueuses?: Array<Schemas["Infructueuse"]> }
  Consultation: { requete: string; resultat: "document_accessible" | "notice" | "refus" | "resultat_de_recherche" | "non_executee"; autorisee?: boolean; url?: string | null; date?: string | null; page?: string | null; auteur?: string | null; limite?: string | null; source?: string | null }
  Consulter: { consultations: Array<Schemas["Consultation"]> }
  Contact: { traces: Array<string>; moment: "avant" | "pendant" | "apres" | "collecte" | "emballage" | "transport" | "inconnu"; description: string; citation?: string | null }
  Contacts: { contacts: Array<Schemas["Contact"]> }
  Continu: { passage: string; debut: string; fin: string; etat: string }
  Contrainte: { critere: string; unite: string; privilegiee: string; rivale: string; raison?: string | null }
  Contre: { contre_conclusion: string; test: string; objection_conservee?: string | null }
  Controler: { controles: Array<Schemas["backend__modules__m06_archives__Controle"]> }
  Controles: { controles: Array<Schemas["backend__modules__m45_priorites__Controle"]> }
  Corriger: { corrections?: Array<Schemas["backend__modules__m14_versions__Correction"]>; ecartees?: Array<string> }
  Cote: { nom: string; nature: "mesuree" | "estimee" | "inconnue"; valeur_m?: string | null; citation?: string | null }
  Coter: { oeil: Schemas["Position"]; cible: Schemas["Position"]; obstacles?: Array<Schemas["Boite"] | Schemas["Prisme"] | Schemas["Mur"]>; champ?: Schemas["Champ"] | null }
  Creer: { origine?: string | null; actions: Array<Schemas["backend__modules__m19_chronologie__Action"]>; relations?: Array<Schemas["Relation"]> }
  Decalage: { citation?: string | null; hypothese?: boolean; sens?: "retarde" | "avance" | null; ecart_min?: string | null; ecart_max?: string | null; observation?: Schemas["backend__modules__m18_horloges__Observation"] | null; controle?: Schemas["backend__modules__m18_horloges__Controle"] | null }
  Decharge: { element: string; genre: "fait_disculpant" | "alibi_partiel" | "document_contraire"; portee: string; couvre: string }
  Decharges: { elements?: Array<Schemas["Decharge"]>; recherches?: Array<string> }
  Declaration: { source: string; unite: string; etat: "attendu" | "examine" | "verifie"; debut: number; fin: number; note?: string }
  Declarer: { plages: Array<Schemas["Plage"]> }
  Declencheur: { genre: "piece" | "correction" | "avis"; description: string; motif_titre?: string | null }
  Declencheurs: { declencheurs: Array<Schemas["Declencheur"]> }
  Decouper: { sources?: Array<string> }
  Delai: { avis: string; depuis?: "evenement_suppose"; jusqu_a: "decouverte" | "constat_officiel"; min?: string | null; max?: string | null; methode?: string | null; conditions?: string | null; population?: string | null; incertitude?: string | null; citation: string }
  Delais: { delais?: Array<Schemas["Delai"]>; aucun?: boolean }
  DemandeOcr: { unites?: Array<string> | null; langues?: "fra" | "eng" | "fra+eng" | null; limite?: number }
  Demarche: { id: string; genre: "signalement" | "recherche" | "entretien" | "saisie" | "analyse" | "revision" | "decision"; libelle: string; demandee_le?: string | null; faite_le?: string | null; consignee_le?: string | null; citation?: string | null }
  Depositaire: { organisme: string; cote?: string | null; appui?: string | null; service_confirme: boolean; canal_public?: string | null; procedure?: string | null }
  Detail: { detail: string; acte: string; premiere_diffusion?: string | null; citation_diffusion?: string | null; destinataires?: Array<string>; connaissance_anterieure?: string | null; date_connaissance?: string | null }
  Details: { details: Array<Schemas["Detail"]> }
  Dimension: { nom: string; valeurs: Array<string>; change_prediction: string }
  Dimensions: { dimensions: Array<Schemas["Dimension"]> }
  Distinction: { champ: "contribution" | "nature_du_materiau" | "mode_de_depot" | "periode_de_depot" | "activite"; conclusion: string; citation: string }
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
  Echelle: { citation?: string | null; hypothese?: boolean; a: [string, string]; b: [string, string]; distance_m: string }
  Eclairer: { conditions: Array<Schemas["Condition"]> }
  Entite: { type: "personne" | "lieu" | "objet" | "support"; libelle: string; autres_noms?: Array<string>; valide_de?: string | null; valide_jusqu_a?: string | null; mentions: Array<Schemas["Mention"]> }
  Entites: { entites: Array<Schemas["Entite"]> }
  Etablir: { origine: string; periodes: Array<Schemas["Periode"]>; observations: Array<Schemas["backend__modules__m21_scene__Observation"]> }
  Etape: { etape: "transmission" | "audibilite" | "reconnaissance" | "localisation" | "datation"; statut: "etablie" | "contredite" | "ouverte"; citation?: string | null }
  Etat: { assertion: string; etat: string }
  Examen: { id: string; reference: string; demande_le?: string | null; execute_le?: string | null; signe_le?: string | null; resultat?: string | null; citation?: string | null; consommation?: "totale" | "partielle" | "nulle" | "non_precisee"; corrige?: string | null }
  Examens: { examens: Array<Schemas["Examen"]> }
  Exigence: { conclusion: string; reference: string; suppose?: string | null }
  Explication: { explication: "erreur_de_compte_rendu" | "variation_d_horloge" | "approximation" | "meprise" | "information_ulterieure" | "deformation_intentionnelle"; resultat: "possible" | "ecartee" | "non_testee"; constat: string; passage?: string | null }
  Exposition: { nature: "document_montre" | "echange" | "publication" | "question_suggestive" | "autre"; description: string; ref?: string | null; etablie_par?: string | null; date?: string | null; statut?: "etabli" | "possible" | "inconnu" }
  Exterieur: { passage: string; famille?: string | null; lieu: string; objet: string; debut: string; fin: string; datation: string }
  Extraire: { citation: string; texte?: string | null; locuteur?: string | null; question?: string | null; reserve?: string | null; traduction?: string | null }
  Faisabilite: { id: string; acces: "autorise" | "a_demander" | "refuse" | "inconnu"; delai: string; cout: string; estimation: boolean; risque_personnes: "aucun_identifie" | "faible" | "serieux" | "inconnu"; independant?: boolean | null }
  Faisabilites: { lignes: Array<Schemas["Faisabilite"]> }
  Famille: { racine: string; description: string }
  Fiche: { branche: string; prerequis?: Array<string>; auxiliaires?: Array<string>; argument: string; appuis?: Array<string>; objection: string; observation_attendue?: string | null; refutation: string }
  Fiches: { fiches: Array<Schemas["Fiche"]> }
  Gain: { hypothese: string; si_confirme: string; si_different: string }
  Gains: { gains: Array<Schemas["Gain"]>; controles: Array<string>; risque_equivoque: string; capacite_source?: string | null }
  Gel: { rev_base?: number | null }
  Geler: { resultat_deja_connu: boolean; lecteurs_exposes?: Array<string> }
  Grille: { personne: string; entretiens?: Array<string>; themes: Array<Schemas["Theme"]> }
  Groupe: { traces: Array<string>; transfert_commun: string; autres_sources: Array<string>; temoin: "teste" | "non_teste" | "inconnu" }
  Grouper: { familles?: Array<Schemas["Famille"]> }
  Groupes: { groupes: Array<Schemas["Groupe"]> }
  Guide: { deja_evoque: boolean; invitation: string; relances: Array<Schemas["Relance"]> }
  HTTPValidationError: { detail?: Array<Schemas["ValidationError"]> }
  Habitude: { activite: string; frequence: string; citation: string; utilite: string }
  Habitudes: { habitudes?: Array<Schemas["Habitude"]>; aucune_documentee?: boolean }
  Historiser: { presences?: Array<Schemas["Presence"]> }
  Identifiants: { login: string; mot_de_passe: string }
  Identifier: { nature: "son" | "lumiere" | "odeur" | "vibration" | "fumee" | "autre"; affirmation: string; mots: string; temoin: string; source: Schemas["backend__modules__m24_environnement__Lieu"]; recepteur: Schemas["backend__modules__m24_environnement__Lieu"]; debut: string; fin: string; duree?: string | null; activites?: Array<Schemas["Activite"]> }
  Impact: { hypothese: string; effet: "fragilise" | "sans_effet" | "compatible" | "inconnu"; motif: string }
  Indice: { genre: "nom" | "date" | "lieu" | "role" | "identifiant" | "relation" | "declaration"; citation: string; portee: string }
  Information: { libelle: string; connue_le?: string | null; publique_le?: string | null; corrigee_le?: string | null; citation: string }
  Infructueuse: { requete: string; perimetre?: string | null; date?: string | null; resultat?: "vide" | "refus" | "notice_seule"; constat?: string }
  Inscrire: { nature: "decouverte" | "revision" | "rejeu_identique"; conclusion: string; valide_par_humain: boolean }
  Instant: { citation?: string | null; hypothese?: boolean; evenement?: string | null; min?: string | null; max?: string | null; min_inclus?: boolean; max_inclus?: boolean }
  Integrer: { interventions: Array<Schemas["Intervention"]> }
  Interruption: { nom: string; duree: string }
  Intervention: { nom: string; type: "ordinaire" | "secours" | "deplacement" | "rangement" | "manipulation_du_support"; debut: string; fin: string; objets?: Array<string>; citation: string; etat_initial_deduit?: string | null }
  Inventorier: { sources?: Array<string>; complements?: Array<Schemas["backend__modules__m05_inventaire__Complement"]> }
  Inverser: { mesures?: Array<Schemas["backend__modules__m41_rivale__Mesure"]>; anomalies?: Array<string> }
  Isoler: { essais?: Array<Schemas["backend__modules__m19_chronologie__Essai"]>; limite?: number }
  Issues: { si_favorable: string; si_defavorable: string; si_inexploitable: string; cas_mixte?: string | null }
  Lacune: { question: string; organisme?: string | null; cote?: string | null; epoque_debut?: number | null; epoque_fin?: number | null; langue_origine?: string; titres?: Array<Schemas["Titre"]>; mentionne_par?: string | null }
  Lier: { famille?: string | null }
  Lignes: { hypotheses: Array<string>; observations: Array<string> }
  Limite: { genre: "melange" | "qualite" | "controle" | "comparaison" | "quantite"; citation: string }
  Limites: { support: "rapport_complet" | "extrait" | "resume"; limites?: Array<Schemas["Limite"]> }
  Lot: { debut: number; fin: number }
  Lots: { source: string; unite?: string; lots: Array<Schemas["Lot"]> }
  Maillon: { passage: string; texte?: string | null; reprend?: Array<string>; lien?: "certain" | "possible" | "inconnu"; justification?: string | null; premiere_observation?: boolean }
  Manques: { manques?: Array<Schemas["NonFait"]>; rien_d_autre?: boolean }
  Mecanisme: { propositions: Array<Schemas["backend__modules__m51_conclusions__Proposition"]>; rivale: string; desaccord: string }
  Membre: { login: string; role: "responsable" | "analyste" | "relecteur" | "consultation" | "service" }
  Mention: { citation: string; graphie: string }
  Minimum: { demande_minimale: string; replis: Array<"version_expurgee" | "consultation_sur_place" | "inventaire" | "attestation_absence"> }
  Motif: { motif: string }
  Motifs: { motifs: Array<Schemas["Appui"]> }
  Moyen: { piste: string; alors: string; aujourd_hui: string; pieces_nouvelles?: Array<string>; condition: string }
  Moyens: { comparaisons: Array<Schemas["Moyen"]> }
  Mur: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "mur"; de: [string, string]; a: [string, string]; ouvertures?: Array<Schemas["Ouverture"]> }
  Nettoyer: { questions?: Array<string>; details_sensibles?: Array<string> }
  Noeud: { id: string; niveau: "objet" | "zone" | "prelevement" | "fraction"; parent?: string | null; libelle: string; face?: string | null; conditionnement?: string | null; cotes?: Record<string, string>; citation: string }
  NonFait: { element: string; raison: "defaut_d_acces" | "absence_de_moyen" | "priorite_faible" | "risque_injustifie"; detail: string }
  NouveauCompte: { login: string; mot_de_passe: string; nom?: string; admin_technique?: boolean }
  Nouvelle: { source: string; remplace?: string | null }
  Obliger: { de: string; vers: string }
  Obstacle: { nom: string; de: [string, string]; a: [string, string] }
  Occurrence: { cle: string; citation: string; expression: string; locuteur?: string | null; evenement: string; reprend?: string | null; attribue_a?: string | null }
  Ordinaire: { branche: string; genre: "explication_ordinaire" | "erreur_de_source" | "autre_cause"; motif: string }
  Ordre: { ordre?: Array<string> | null; justification?: string | null }
  Ordres: {  }
  Ouverture: { nom: string; debut: string; fin: string; bas: string; haut: string }
  PaireSupport: { a: string; b: string; relation: "deux_prises" | "recadrage" | "extrait_entretien" | "indetermine"; indice: string }
  Parcours: { nom: string; personne: string; depart: string; passages: Array<string>; taches?: Array<Schemas["Tache"]> }
  Partager: { paires?: Array<Schemas["backend__modules__m18_horloges__Paire"]>; evenements?: Array<Schemas["ACorriger"]> }
  Participant: { code: string; role: "entendu" | "enqueteur" | "interprete" | "avocat" | "accompagnant" | "autre" }
  Passage: { citation?: string | null; hypothese?: boolean; nom: string; de: string; vers: string; sens_unique?: boolean; duree?: string | null; distance?: string | null; vitesse?: string | null; toujours_ouvert?: boolean; acces?: Array<Schemas["PeriodeAcces"]> }
  Periode: { nom: string; type: "avant_alerte" | "premier_constat" | "apres_interventions" | "photographies" | "autre"; debut: string; fin: string; zones_couvertes?: Array<string> }
  PeriodeAcces: { citation?: string | null; hypothese?: boolean; debut: string; fin: string; etat: "ouvert" | "ferme" | "inconnu" }
  Piste: { id: string; libelle: string; ouverture: string; travail?: Array<string>; reponse?: string | null; abandon?: string | null; abandon_le?: string | null; citation_abandon?: string | null; hypothese?: string | null }
  Pistes: { pistes: Array<Schemas["Piste"]> }
  Placer: { evenement: string; lieu: string; objet: string; cible?: [string, string] | null; unite?: string; observateurs: Array<Schemas["backend__modules__m15_observateurs__Observateur"]> }
  Plage: { source: string; unite: string; etat: "attendu" | "examine" | "verifie"; debut: number; fin: number; note?: string }
  Plan: { nom: string; date: string; citation: string; niveaux: Array<string>; zones: Array<Schemas["Zone"]>; acces?: Array<Schemas["Acces"]>; cotes?: Array<Schemas["Cote"]>; nord?: string | null; echelle?: Schemas["Echelle"] | null }
  PointCommun: { affichage: string; reference_min: string; reference_max: string; nom: string; citation: string; famille?: string | null }
  Points: { points: Array<Schemas["backend__modules__m12_dernier_contact__Point"]> }
  Portee: { exclusions?: Array<string>; chiffre?: string | null; propositions_d_origine?: Array<string>; citation_chiffre?: string | null; questions: Array<string> }
  Position: { citation?: string | null; hypothese?: boolean; x: string; y: string; z: string; incertitude_z?: string | null }
  Preparer: { contraire: string; termes_annexes?: Array<string>; termes_prives?: Array<string> }
  Presence: { personne: string; debut: string; fin: string; citation: string }
  Prisme: { citation?: string | null; hypothese?: boolean; nom: string; bas?: string; haut: string; incertitude_haut?: string | null; type?: "prisme"; contour: Array<[string, string]> }
  Privilegiee: { aucune_preference?: boolean; privilegiee: string; rivale: string; limites: string; constat_genant: string; appui_genant?: string | null }
  Projet: { annonce: string; citation: string; observe?: string | null; explication_ordinaire?: string | null }
  Projets: { projets?: Array<Schemas["Projet"]>; fenetre_sans_couverture_min?: number }
  Propager: {  }
  Propositions: { actes: Array<Schemas["backend__modules__m11_acces__Acte"]>; cellules?: Array<Schemas["backend__modules__m11_acces__Cellule"]> }
  Qualification: { source: string; nature: "original" | "reproduction" | "scan" | "transcription" | "traduction" | "extrait" | "resume" | "edition"; parent?: string | null; parent_inconnu?: string | null }
  Qualite: { personne: string; assertion: string; nature: "observation_personnelle" | "information_entendue" | "souvenir_reconstruit" | "conclusion" | "inconnue"; tient_de?: string | null; preuve?: string | null }
  QualiteHeure: { cle: string; qualite: "mesuree" | "lue" | "estimee" | "calculee" | "rapportee" | "conventionnelle" }
  Question: { question: string; evenement: string; periode: string; precision: string; noms?: Array<string>; premisses_assumees?: Array<string> }
  Questions: { questions: Array<string>; donnees_manquantes?: Array<string>; service: string }
  Raccorder: { noeuds: Array<Schemas["Noeud"]> }
  Rang: { transcription: string; enregistrement?: string | null; notes?: string | null; synthese?: string | null }
  Rapport: { conclusion: string; texte: string; echantillon: string; date?: string | null; methode?: string | null; personnes_comparees?: Array<string>; reserves?: Array<string>; complement?: string | null }
  Rapprochement: { a: string; b: string; concordances: Array<Schemas["Indice"]>; separations?: Array<string>; recherche_contre_indices: boolean; trancherait: string }
  Rapprocher: {  }
  Recherche: { action: string; document: string; responsable: string; changerait: string; limite: string; test?: string | null }
  Reconstituer: { elements?: Array<Schemas["backend__modules__m24_environnement__Element"]>; releves?: Array<Schemas["Releve"]> }
  Refaire: { motif?: string }
  Reference: { id: string; rapport: string; cote_citee: string; organisme: string; affectations: Array<string>; appui?: string | null }
  References: { references: Array<Schemas["Reference"]> }
  Rejeu: { motif: string }
  Relance: { question: string; theme: "contexte" | "perception" | "ordre" | "connaissance" | "reperes"; lacune: string }
  Relation: { citation?: string | null; hypothese?: boolean; de: string; type: "avant" | "pendant" | "apres" | "simultane" | "ordre_inconnu"; vers: string }
  Releve: { station: string; grandeur: string; role?: "bruit_de_fond" | "attenuation" | "niveau_source" | "autre"; valeur: string; unite: string; instant: string; x?: string | null; y?: string | null; citation: string }
  Relever: { details: Array<string>; expositions?: Array<Schemas["Exposition"]> }
  Relier: { scene?: string | null; lieux: Array<Schemas["backend__modules__m22_deplacements__Lieu"]>; passages: Array<Schemas["Passage"]> }
  Reperer: { valeurs?: Array<Schemas["Valeur"]> }
  Reperes: { origine: string; reperes: Array<Schemas["backend__modules__m36_medico_legal__Repere"]> }
  Reponse: { libelle: string; piece_minimale: string }
  Requalifier: { passage: string; role?: "question" | "reponse" | "hors_echange" | null; type?: "souvenir_spontane" | "relance_ouverte" | "reponse_a_question_fermee" | "choix_impose" | "reformulation" | "acquiescement_ambigu" | null; motif: string }
  Residu: { incluses?: Array<Schemas["Ordinaire"]>; motif_absence?: string | null; possibilites_restantes: Array<string> }
  Resoudre: { impacts?: Array<Schemas["Impact"]>; meilleure_concurrente?: "erreur_de_compte_rendu" | "variation_d_horloge" | "approximation" | "meprise" | "information_ulterieure" | "deformation_intentionnelle" | null; piece_attendue: string; test?: string | null; nouveau_test?: Schemas["TestNouveau"] | null; resolution?: string | null }
  Resume: { inexpliquees?: Array<string> }
  Retenir: { actions: Array<Schemas["backend__modules__m45_priorites__Action"]>; en_attente?: Array<Schemas["backend__modules__m45_priorites__Attente"]> }
  Retirer: { points: Array<Schemas["backend__modules__m08_familles__Point"]>; retirer?: Array<string> }
  Retrait: { retirer: string; dependances: Array<Schemas["backend__modules__m35_matieres__Dependance"]>; annexe_necessaire: string }
  RevisionObjet: { donnees: Record<string, unknown>; rev_base: number; etat?: string | null; motif: string }
  Risques: { exposition: string; repetition: string; vulnerabilite: string; professionnel: string }
  Role: { entite: string; role: string; avec: string; debut?: string | null; fin?: string | null; citation: string }
  RoleActe: { acte: string; role: "auteur_ecrit" | "deposant" | "temoin" | "auteur_acte" | "detenteur" | "signalant"; titulaire?: string | null; appui?: string | null }
  SansObjet: { motif: string }
  Scenario: { genre: "depot_pertinent" | "contact_ordinaire_anterieur" | "transfert_indirect" | "manipulation_ulterieure"; suppose: string; observation: string; appui?: string | null }
  Scenarios: { scenarios: Array<Schemas["Scenario"]> }
  Selection: { ref: string; texte?: string | null; zone?: Record<string, unknown> | null }
  SeparerTypes: { types: Array<Schemas["TypeHeure"]> }
  Sequencer: { maximum?: number }
  Service: { service: string; relecture_suffisante: "oui" | "non" | "a_evaluer"; destructif: "a_evaluer_par_le_service" | "signale_par_le_service" }
  Situation: { citation?: string | null; hypothese?: boolean; nom: string; etats: Record<string, string>; sens: "favorable" | "defavorable" }
  Situer: { source: string; date?: string | null; date_faits?: string | null; participants: Array<Schemas["Participant"]>; langue?: string | null; langue_support?: string | null; support?: "complet" | "extrait" | "inconnu"; conservation?: string | null }
  Sort: { assertion: string; devenir: "maintenue" | "remplacee" | "retractee"; nouvelle_citation?: string | null; nouvel_enonce?: string | null; motif: string }
  Suite: { demarches: Array<Schemas["Demarche"]> }
  Suivre: { motif?: string; elements?: Array<string> }
  Support: { element: string; quantite_restante?: string | null; appui_quantite?: string | null; examens_passes?: Array<string>; conservation?: string | null; appui_conservation?: string | null }
  Surface: { citation?: string | null; hypothese?: boolean; coin: [string, string, string]; cote_u: [string, string, string]; cote_v: [string, string, string]; colonnes?: number; lignes?: number }
  Suspendre: { conclusions?: Array<Schemas["Exigence"]> }
  Synthese: { resume: string }
  Tache: { citation?: string | null; hypothese?: boolean; nom: string; personne: string; lieu?: string | null; min: string; max?: string | null; parallele?: string | null }
  Temoigner: { complements?: Array<Schemas["backend__modules__m20_trajets__Complement"]> }
  TestNouveau: { question: string; critere_lecture: string; si_favorable: string; si_defavorable: string; si_inexploitable: string }
  Tester: { essais?: Array<Schemas["backend__modules__m14_versions__Essai"]> }
  Theme: { theme: string; question: string; cellules: Array<Schemas["backend__modules__m14_versions__Cellule"]> }
  Titre: { texte: string; langue: string }
  Trace: { id: string; description: string; collecte: string; compare_a?: string | null; citation: string }
  Tracer: { reperes: Array<Schemas["backend__modules__m22_deplacements__Repere"]>; passages_attestes?: Array<Schemas["backend__modules__m22_deplacements__Suivi"]> }
  Traces: { traces: Array<Schemas["Trace"]> }
  Transfert: { element: string; date?: string | null; de?: string | null; a?: string | null; etat?: string | null; lieu?: string | null; citation: string }
  Transferts: { transferts?: Array<Schemas["Transfert"]>; aucun?: boolean }
  TypeHeure: { cle: string; type: "depart" | "arrivee" | "observation" | "enregistrement" | "appel" | "intervention" | "constat" | "redaction" | "publication" }
  Urgence: { id: string; expire_le?: string | null; appui_expiration?: string | null; departage?: Array<string> }
  Urgences: { date_du_jour: string; lignes: Array<Schemas["Urgence"]> }
  Valeur: { theme: string; entretien: string; valeur: string; polarite?: "affirmative" | "negative" | "indeterminee" }
  ValidationError: { loc: Array<string | number>; msg: string; type: string; input?: unknown; ctx?: Record<string, unknown> }
  Variante: { genre: "acces_occasionnel" | "partage_d_information" | "autre_canal"; acte: string; description: string; verification: string }
  Variation: { parametre: string; valeurs: Array<string>; motif: string }
  Verdict: { repere: string; element: string; lecture: string }
  Verif: { evenement: string; identite: "etablie" | "supposee" | "inconnue"; appui_identite?: string | null; independant?: boolean | null; horloge_controlee: boolean; automatisme: "exclu" | "possible" | "sans_objet" }
  Verifs: { verifications: Array<Schemas["Verif"]> }
  Viser: { surface?: Schemas["Surface"] | null }
  Vue: { date: string; informations?: Array<Schemas["Information"]> }
  Zone: { nom: string; niveau: string; contour: Array<[string, string]> }
  backend__api__routes_documents__Controle: { ref: string; texte?: string | null }
  backend__api__routes_documents__Correction: { repere: string; texte: string; motif: string; rev_base?: number | null }
  backend__api__routes_modules__Appel_Aligner___1: { donnees: Schemas["backend__modules__m13_entretiens__Aligner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Aligner___2: { donnees: Schemas["backend__modules__m16_ecarts__Aligner"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___1: { donnees: Schemas["backend__modules__m05_inventaire__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___2: { donnees: Schemas["backend__modules__m15_observateurs__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Comparer___3: { donnees: Schemas["backend__modules__m17_heures__Comparer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___1: { donnees: Schemas["backend__modules__m15_observateurs__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conclure___2: { donnees: Schemas["backend__modules__m23_visibilite__Conclure"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conserver___1: { donnees: Schemas["backend__modules__m05_inventaire__Conserver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Conserver___2: { donnees: Schemas["backend__modules__m09_assertions__Conserver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___1: { donnees: Schemas["backend__modules__m08_familles__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___2: { donnees: Schemas["backend__modules__m11_acces__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Croiser___3: { donnees: Schemas["backend__modules__m20_trajets__Croiser"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Decider___1: { donnees: Schemas["backend__modules__m10_identites__Decider"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Decider___2: { donnees: Schemas["backend__modules__m50_fermeture__Decider"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___1: { donnees: Schemas["backend__modules__m05_inventaire__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___2: { donnees: Schemas["backend__modules__m13_entretiens__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___3: { donnees: Schemas["backend__modules__m24_environnement__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Distinguer___4: { donnees: Schemas["backend__modules__m34_biologie__Distinguer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Eprouver___1: { donnees: Schemas["backend__modules__m16_ecarts__Eprouver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Eprouver___2: { donnees: Schemas["backend__modules__m22_deplacements__Eprouver"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Formuler___1: { donnees: Schemas["backend__modules__m14_versions__Formuler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Formuler___2: { donnees: Schemas["backend__modules__m16_ecarts__Formuler"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Origine___1: { donnees: Schemas["backend__modules__m18_horloges__Origine"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Origine___2: { donnees: Schemas["backend__modules__m48_questions__Origine"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___1: { donnees: Schemas["backend__modules__m05_inventaire__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Qualifier___2: { donnees: Schemas["backend__modules__m17_heures__Qualifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Remonter___1: { donnees: Schemas["backend__modules__m08_familles__Remonter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Remonter___2: { donnees: Schemas["backend__modules__m17_heures__Remonter"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rivale___1: { donnees: Schemas["backend__modules__m39_predictions__Rivale"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Rivale___2: { donnees: Schemas["backend__modules__m41_rivale__Rivale"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Roles___1: { donnees: Schemas["backend__modules__m01_questions__Roles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Roles___2: { donnees: Schemas["backend__modules__m11_acces__Roles"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___1: { donnees: Schemas["backend__modules__m08_familles__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___2: { donnees: Schemas["backend__modules__m09_assertions__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___3: { donnees: Schemas["backend__modules__m15_observateurs__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Separer___4: { donnees: Schemas["backend__modules__m18_horloges__Separer"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Varier___1: { donnees: Schemas["backend__modules__m11_acces__Varier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Varier___2: { donnees: Schemas["backend__modules__m23_visibilite__Varier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___1: { donnees: Schemas["backend__modules__m07_couverture__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___2: { donnees: Schemas["backend__modules__m24_environnement__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__api__routes_modules__Appel_Verifier___3: { donnees: Schemas["backend__modules__m50_fermeture__Verifier"]; artefact?: string | null; rev_base?: number | null; motif?: string }
  backend__modules__m01_questions__Acte: { id: string; libelle: string; parent?: string | null; connus?: Record<string, string> }
  backend__modules__m01_questions__Roles: { roles: Array<Schemas["RoleActe"]> }
  backend__modules__m05_inventaire__Comparer: { bordereau?: Array<Schemas["Attendue"]>; pages_annoncees?: Array<Schemas["Annonce"]> }
  backend__modules__m05_inventaire__Complement: { source: string; origine?: string | null; producteur?: string | null; date?: string | null; cote?: string | null; acces?: string | null }
  backend__modules__m05_inventaire__Conserver: { attendues?: Record<string, string> }
  backend__modules__m05_inventaire__Distinguer: { paires?: Array<Schemas["backend__modules__m05_inventaire__Paire"]> }
  backend__modules__m05_inventaire__Paire: { a: string; b: string; relation: "copie_identique" | "edition" | "derive" | "observation_distincte" | "inconnue"; justification: string }
  backend__modules__m05_inventaire__Qualifier: { qualifications: Array<Schemas["Qualification"]> }
  backend__modules__m06_archives__Controle: { source: string; site: "officiel" | "reprise" | "inconnu"; site_motif: string; version_lue?: string | null; version_recente?: string | null; contenu?: string | null; contenu_texte?: string | null; source_citee?: string | null; source_citee_piece?: string | null }
  backend__modules__m07_couverture__Verifier: { source: string; reperes?: Array<string>; verdicts?: Array<Schemas["Verdict"]> }
  backend__modules__m08_familles__Croiser: { dependances?: Array<Schemas["backend__modules__m08_familles__Dependance"]> }
  backend__modules__m08_familles__Dependance: { g1: string; g2: string; statut: "independante" | "dependante" | "possible" | "inconnue"; nature?: "echange" | "publication" | "question_suggestive" | "resume_commun" | "aucune_trace"; preuve?: string | null; explication?: string | null }
  backend__modules__m08_familles__Point: { point: string; assertions: Array<string> }
  backend__modules__m08_familles__Remonter: { information: string; maillons: Array<Schemas["Maillon"]> }
  backend__modules__m08_familles__Separer: { paires: Array<Schemas["PaireSupport"]> }
  backend__modules__m09_assertions__Conserver: { attributs: Array<Schemas["Attributs"]> }
  backend__modules__m09_assertions__Proposition: { enonce: string; fragment?: string | null }
  backend__modules__m09_assertions__Separer: { propositions: Array<Schemas["backend__modules__m09_assertions__Proposition"]> }
  backend__modules__m10_identites__Decider: { decision: "fusionner" | "annuler_la_fusion" | "scinder" | "garder_ambigu"; justification: string; libelle_scinde?: string | null }
  backend__modules__m10_identites__Essai: { sens: "reunir" | "scinder"; mentions_a_detacher?: Array<string>; entite?: string | null }
  backend__modules__m11_acces__Acte: { id: string; libelle: string; debut: string; fin: string }
  backend__modules__m11_acces__Cellule: { acte: string; entite: string; colonne: "droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action"; valeur: "oui" | "non" | "inconnu" | "conteste"; appui?: string | null; l_appui_montre?: "droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action" | null; date?: string | null; objection?: string | null }
  backend__modules__m11_acces__Critere: { acte: string; necessaires: Array<"droit_acces" | "capacite" | "visite" | "presence" | "connaissance" | "action"> }
  backend__modules__m11_acces__Croiser: { criteres: Array<Schemas["backend__modules__m11_acces__Critere"]> }
  backend__modules__m11_acces__Roles: { roles: Array<Schemas["Role"]> }
  backend__modules__m11_acces__Varier: { variantes: Array<Schemas["Variante"]> }
  backend__modules__m12_dernier_contact__Point: { genre: "contact_direct" | "signe_attribue" | "activite_appareil" | "evenement_inhabituel" | "signalement"; evenement: string; citation: string; appareil?: string | null }
  backend__modules__m13_entretiens__Aligner: { rangs: Array<Schemas["Rang"]> }
  backend__modules__m13_entretiens__Distinguer: { corrections?: Array<Schemas["Requalifier"]> }
  backend__modules__m13_entretiens__Mesure: { mesure: "accompagnement" | "professionnel_forme" | "enregistrement" | "langage_adapte" | "duree_et_pauses"; statut?: "documentee" | "absente" | "non_documentee"; preuve?: string | null }
  backend__modules__m14_versions__Cellule: { entretien: string; reponse?: string | null; texte?: string | null; question?: string | null }
  backend__modules__m14_versions__Correction: { theme: string; entretien: string; passage: string; valeur: string; polarite?: "affirmative" | "negative" | "indeterminee" }
  backend__modules__m14_versions__Essai: { theme: string; test: "referent" | "instant" | "traduction" | "contexte"; resultat: "explique" | "n_explique_pas" | "indetermine"; constat: string; passage?: string | null }
  backend__modules__m14_versions__Formuler: { themes?: Array<string> }
  backend__modules__m15_observateurs__Comparer: { etats: Array<Schemas["Etat"]>; couverture_continue?: Array<Schemas["Continu"]> }
  backend__modules__m15_observateurs__Conclure: { explication?: string | null; reserves?: Array<string> }
  backend__modules__m15_observateurs__Observateur: { personne: string; assertion: string; debut: string; fin?: string | null; duree?: "pendant" | "entre"; position?: [string, string] | null; regarde?: [string, string] | null; demi_ouverture?: string | null; portee?: string | null; obstacles?: Array<Schemas["Obstacle"]>; conditions?: string | null }
  backend__modules__m15_observateurs__Separer: { propos: Array<Schemas["Qualite"]> }
  backend__modules__m16_ecarts__Aligner: { a1: string; a2: string; criteres?: Array<Schemas["backend__modules__m16_ecarts__Critere"]> }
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
  backend__modules__m21_scene__Observation: { objet: string; instant_min: string; instant_max?: string | null; visibilite?: "visible" | "masque" | "hors_champ"; zone?: string | null; etat?: string | null; citation: string }
  backend__modules__m22_deplacements__Eprouver: { citation?: string | null; hypothese?: boolean; depart_min: string; arrivee_max: string; interruptions?: Array<Schemas["Interruption"]> }
  backend__modules__m22_deplacements__Lieu: { nom: string; niveau?: string; zone?: string | null; x?: string | null; y?: string | null }
  backend__modules__m22_deplacements__Repere: { personne: string; lieu: string; au_plus_tot: string; au_plus_tard: string; presence: "entree_dans_le_lieu" | "regard_depuis_le_seuil" | "examen_complet"; seuil?: string | null; citation: string }
  backend__modules__m22_deplacements__Suivi: { personne: string; passage: string; citation: string }
  backend__modules__m23_visibilite__Conclure: { etablis?: Array<Schemas["Acquis"]> }
  backend__modules__m23_visibilite__Varier: { variations: Array<Schemas["Variation"]> }
  backend__modules__m24_environnement__Distinguer: { etapes: Array<Schemas["Etape"]>; autres_origines?: Array<Schemas["AutreOrigine"]>; recherche?: string | null }
  backend__modules__m24_environnement__Element: { nom: string; type: "ouverture" | "cloison" | "bruit_de_fond" | "trafic" | "relief" | "meteo" | "eclairage"; etat_epoque?: string | null; citation?: string | null; etat_actuel?: string | null }
  backend__modules__m24_environnement__Lieu: { citation?: string | null; hypothese?: boolean; libelle: string; x?: string | null; y?: string | null }
  backend__modules__m24_environnement__Observateur: { nom: string; x?: string | null; y?: string | null; present: "oui" | "non" | "inconnu"; en_mesure: "oui" | "non" | "inconnu"; interroge: "oui" | "non" | "inconnu"; reponse: "percu" | "non_percu" | "ne_sait_plus" | "sans_reponse"; citation?: string | null }
  backend__modules__m24_environnement__Verifier: { observateurs: Array<Schemas["backend__modules__m24_environnement__Observateur"]>; usage?: "descriptif" | "exclure_le_phenomene" }
  backend__modules__m34_biologie__Distinguer: { distinctions: Array<Schemas["Distinction"]> }
  backend__modules__m35_matieres__Dependance: { conclusion: string; hypothese?: string | null; appuis: Array<string> }
  backend__modules__m36_medico_legal__Avis: { id: string; version: string; elements: Array<Schemas["backend__modules__m36_medico_legal__Element"]> }
  backend__modules__m36_medico_legal__Element: { nature: "constat" | "description" | "interpretation" | "mecanisme_propose" | "cause_retenue" | "reserve"; citation: string }
  backend__modules__m36_medico_legal__Repere: { genre: "dernier_signe_de_vie" | "evenement_suppose" | "decouverte" | "constat_officiel" | "heure_administrative"; debut?: string | null; fin?: string | null; citation: string; sert_de_borne?: boolean; justification_borne?: string | null }
  backend__modules__m37_branches__Branche: { nom: string; proposition: string; conditions: Record<string, Array<string>> }
  backend__modules__m39_predictions__Attente: { hypothese: string; attendu: string }
  backend__modules__m39_predictions__Lecture: { support: string; zone: string; periode: string; critere: string; facteurs_inutilisables: Array<string>; reserve?: string | null }
  backend__modules__m39_predictions__Rivale: { lecteur: string; prevision_rivale: string; difference: "distincte" | "confondue" }
  backend__modules__m40_matrice__Cellule: { ligne: string; h: string; rivale: string; appreciation: "appui_relatif" | "compatible" | "tension" | "refutation_conditionnelle" | "indetermine"; explication: string; condition?: string | null }
  backend__modules__m41_rivale__Mesure: { critere: string; requis: string; disponible_privilegiee: string; disponible_rivale: string }
  backend__modules__m41_rivale__Rivale: { version: string; contraintes: Array<Schemas["Contrainte"]>; auxiliaires_privilegiee?: Array<string>; auxiliaires_rivale?: Array<string> }
  backend__modules__m45_priorites__Action: { id: string; responsable: string; echeance: string; arret: string }
  backend__modules__m45_priorites__Attente: { id: string; motif: string; reprise: string }
  backend__modules__m45_priorites__Controle: { id: string; question: string; piece: string; evaluateur: string; changerait: string; test?: string | null; bloque_par?: Array<string> }
  backend__modules__m46_demandes__Suivi: { etape: "non_envoyee" | "envoyee_par_le_responsable" | "reponse_recue" | "refus" | "relance"; date?: string | null; interlocuteur?: string | null; reponse?: string | null; portee_refus?: string | null; justification_relance?: string | null }
  backend__modules__m47_reexamen__Avis: { autre_explication: string; donnees_a_reproduire: Array<string>; conditions: string }
  backend__modules__m48_questions__Origine: { comment_su: string; reperes_date: string; vecu_ou_appris: string }
  backend__modules__m48_questions__Point: { point: string; mots_cles: Array<string>; audition_complete_consultee: boolean }
  backend__modules__m50_fermeture__Decider: { decision: "suspendre" | "conclure" | "ecarter_sous_condition" | "maintenir_ouverte" | "rouvrir"; motif: string; indetermination?: string | null }
  backend__modules__m50_fermeture__Verifier: { cible: string; conclusion: "reponse_etayee" | "piste_possible" | "blocage_documentaire" | "refutation_sous_conditions"; issue: "favorable" | "defavorable" | "inexploitable" | "aucune"; resultat: string; appuis?: Array<string> }
  backend__modules__m51_conclusions__Proposition: { texte: string; marque: "Pièce" | "Calcul" | "Déduction" | "Spéculation" | "Non vérifié"; appuis?: Array<string>; conditions?: Array<string>; objection: string }
}

export interface Routes {
  "GET /cases": { chemin: Vide; requete: Vide; corps: undefined }
  "POST /cases": { chemin: Vide; requete: Vide; corps: Schemas["DossierNouveau"] }
  "GET /cases/{case}": { chemin: { case: string }; requete: Vide; corps: undefined }
  "PATCH /cases/{case}": { chemin: { case: string }; requete: Vide; corps: Schemas["DossierModif"] }
  "GET /cases/{case}/assertions": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/calculations": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/citation": { chemin: { case: string }; requete: { ref: string }; corps: undefined }
  "POST /cases/{case}/citation/controle": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Controle"] }
  "GET /cases/{case}/coverage": { chemin: { case: string }; requete: { source?: string | null }; corps: undefined }
  "POST /cases/{case}/coverage": { chemin: { case: string }; requete: Vide; corps: Schemas["Declaration"] }
  "GET /cases/{case}/decisions": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/discrepancies": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/entities": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/events": { chemin: { case: string }; requete: { apres?: number }; corps: undefined }
  "GET /cases/{case}/events-list": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/exhibits": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/families": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/fiches/{code}": { chemin: { code: string; case: string }; requete: { rev?: number | null }; corps: undefined }
  "POST /cases/{case}/fiches/{code}/recalcul": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["Rejeu"] }
  "POST /cases/{case}/holds/{hold}/release": { chemin: { hold: string; case: string }; requete: Vide; corps: undefined }
  "GET /cases/{case}/hors-circuit": { chemin: { case: string }; requete: Vide; corps: undefined }
  "GET /cases/{case}/hypotheses": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/impacts": { chemin: { case: string }; requete: { ref?: string | null }; corps: undefined }
  "POST /cases/{case}/imports": { chemin: { case: string }; requete: Vide; corps: FormData }
  "GET /cases/{case}/interviews": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/members": { chemin: { case: string }; requete: Vide; corps: undefined }
  "PUT /cases/{case}/members": { chemin: { case: string }; requete: Vide; corps: Schemas["Membre"] }
  "DELETE /cases/{case}/members/{login}": { chemin: { login: string; case: string }; requete: Vide; corps: undefined }
  "POST /cases/{case}/modules/M01/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Question_"] }
  "POST /cases/{case}/modules/M01/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Actes_"] }
  "POST /cases/{case}/modules/M01/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Alternatives_"] }
  "POST /cases/{case}/modules/M01/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Roles___1"] }
  "POST /cases/{case}/modules/M01/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Conclusions_"] }
  "POST /cases/{case}/modules/M03/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suite_"] }
  "POST /cases/{case}/modules/M03/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Pistes_"] }
  "POST /cases/{case}/modules/M03/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Classements_"] }
  "POST /cases/{case}/modules/M03/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Vue_"] }
  "POST /cases/{case}/modules/M03/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Moyens_"] }
  "POST /cases/{case}/modules/M05/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inventorier_"] }
  "POST /cases/{case}/modules/M05/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___1"] }
  "POST /cases/{case}/modules/M05/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conserver___1"] }
  "POST /cases/{case}/modules/M05/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___1"] }
  "POST /cases/{case}/modules/M05/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___1"] }
  "POST /cases/{case}/modules/M06/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lacune_"] }
  "POST /cases/{case}/modules/M06/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Preparer_"] }
  "POST /cases/{case}/modules/M06/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Consulter_"] }
  "POST /cases/{case}/modules/M06/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Controler_"] }
  "POST /cases/{case}/modules/M06/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Consigner_"] }
  "POST /cases/{case}/modules/M07/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decouper_"] }
  "POST /cases/{case}/modules/M07/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Declarer_"] }
  "POST /cases/{case}/modules/M07/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___1"] }
  "POST /cases/{case}/modules/M07/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lots_"] }
  "POST /cases/{case}/modules/M07/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapprocher_"] }
  "POST /cases/{case}/modules/M08/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Remonter___1"] }
  "POST /cases/{case}/modules/M08/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Grouper_"] }
  "POST /cases/{case}/modules/M08/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___1"] }
  "POST /cases/{case}/modules/M08/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___1"] }
  "POST /cases/{case}/modules/M08/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Retirer_"] }
  "POST /cases/{case}/modules/M09/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Extraire_"] }
  "POST /cases/{case}/modules/M09/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___2"] }
  "POST /cases/{case}/modules/M09/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Coder_"] }
  "POST /cases/{case}/modules/M09/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conserver___2"] }
  "POST /cases/{case}/modules/M09/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lier_"] }
  "POST /cases/{case}/modules/M10/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Entites_"] }
  "POST /cases/{case}/modules/M10/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ambigues_"] }
  "POST /cases/{case}/modules/M10/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapprochement_"] }
  "POST /cases/{case}/modules/M10/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Essai_"] }
  "POST /cases/{case}/modules/M10/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Decider___1"] }
  "POST /cases/{case}/modules/M11/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Roles___2"] }
  "POST /cases/{case}/modules/M11/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Propositions_"] }
  "POST /cases/{case}/modules/M11/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Details_"] }
  "POST /cases/{case}/modules/M11/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___2"] }
  "POST /cases/{case}/modules/M11/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Varier___1"] }
  "POST /cases/{case}/modules/M12/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Habitudes_"] }
  "POST /cases/{case}/modules/M12/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Points_"] }
  "POST /cases/{case}/modules/M12/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Verifs_"] }
  "POST /cases/{case}/modules/M12/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Projets_"] }
  "POST /cases/{case}/modules/M12/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Borne_"] }
  "POST /cases/{case}/modules/M13/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Situer_"] }
  "POST /cases/{case}/modules/M13/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___2"] }
  "POST /cases/{case}/modules/M13/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Relever_"] }
  "POST /cases/{case}/modules/M13/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Aligner___1"] }
  "POST /cases/{case}/modules/M13/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Accompagner_"] }
  "POST /cases/{case}/modules/M14/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Grille_"] }
  "POST /cases/{case}/modules/M14/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Formuler___1"] }
  "POST /cases/{case}/modules/M14/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reperer_"] }
  "POST /cases/{case}/modules/M14/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Corriger_"] }
  "POST /cases/{case}/modules/M14/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Tester_"] }
  "POST /cases/{case}/modules/M15/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Placer_"] }
  "POST /cases/{case}/modules/M15/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___3"] }
  "POST /cases/{case}/modules/M15/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___2"] }
  "POST /cases/{case}/modules/M15/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Chercher_"] }
  "POST /cases/{case}/modules/M15/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___1"] }
  "POST /cases/{case}/modules/M16/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Aligner___2"] }
  "POST /cases/{case}/modules/M16/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Classer_"] }
  "POST /cases/{case}/modules/M16/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Formuler___2"] }
  "POST /cases/{case}/modules/M16/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Eprouver___1"] }
  "POST /cases/{case}/modules/M16/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Resoudre_"] }
  "POST /cases/{case}/modules/M17/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Remonter___2"] }
  "POST /cases/{case}/modules/M17/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_SeparerTypes_"] }
  "POST /cases/{case}/modules/M17/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Qualifier___2"] }
  "POST /cases/{case}/modules/M17/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Comparer___3"] }
  "POST /cases/{case}/modules/M17/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Brancher_"] }
  "POST /cases/{case}/modules/M18/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Origine___1"] }
  "POST /cases/{case}/modules/M18/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decalage_"] }
  "POST /cases/{case}/modules/M18/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Separer___4"] }
  "POST /cases/{case}/modules/M18/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Calibrer_"] }
  "POST /cases/{case}/modules/M18/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Partager_"] }
  "POST /cases/{case}/modules/M19/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Creer_"] }
  "POST /cases/{case}/modules/M19/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Durer_"] }
  "POST /cases/{case}/modules/M19/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Sequencer_"] }
  "POST /cases/{case}/modules/M19/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Propager_"] }
  "POST /cases/{case}/modules/M19/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Isoler_"] }
  "POST /cases/{case}/modules/M20/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Borner_"] }
  "POST /cases/{case}/modules/M20/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___3"] }
  "POST /cases/{case}/modules/M20/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Croiser___3"] }
  "POST /cases/{case}/modules/M20/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Temoigner_"] }
  "POST /cases/{case}/modules/M20/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Basculer_"] }
  "POST /cases/{case}/modules/M21/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Plan_"] }
  "POST /cases/{case}/modules/M21/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Etablir_"] }
  "POST /cases/{case}/modules/M21/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Historiser_"] }
  "POST /cases/{case}/modules/M21/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Integrer_"] }
  "POST /cases/{case}/modules/M21/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_ComparerVersions_"] }
  "POST /cases/{case}/modules/M22/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Relier_"] }
  "POST /cases/{case}/modules/M22/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Tracer_"] }
  "POST /cases/{case}/modules/M22/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Additionner_"] }
  "POST /cases/{case}/modules/M22/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Eprouver___2"] }
  "POST /cases/{case}/modules/M22/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Obliger_"] }
  "POST /cases/{case}/modules/M23/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Coter_"] }
  "POST /cases/{case}/modules/M23/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Viser_"] }
  "POST /cases/{case}/modules/M23/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Eclairer_"] }
  "POST /cases/{case}/modules/M23/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Varier___2"] }
  "POST /cases/{case}/modules/M23/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Conclure___2"] }
  "POST /cases/{case}/modules/M24/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Identifier_"] }
  "POST /cases/{case}/modules/M24/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reconstituer_"] }
  "POST /cases/{case}/modules/M24/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___3"] }
  "POST /cases/{case}/modules/M24/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_ComparerSituations_"] }
  "POST /cases/{case}/modules/M24/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___2"] }
  "POST /cases/{case}/modules/M33/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Raccorder_"] }
  "POST /cases/{case}/modules/M33/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Transferts_"] }
  "POST /cases/{case}/modules/M33/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_References_"] }
  "POST /cases/{case}/modules/M33/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Examens_"] }
  "POST /cases/{case}/modules/M33/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suspendre_"] }
  "POST /cases/{case}/modules/M34/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Rapport_"] }
  "POST /cases/{case}/modules/M34/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Distinguer___4"] }
  "POST /cases/{case}/modules/M34/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Limites_"] }
  "POST /cases/{case}/modules/M34/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Scenarios_"] }
  "POST /cases/{case}/modules/M34/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Portee_"] }
  "POST /cases/{case}/modules/M35/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Traces_"] }
  "POST /cases/{case}/modules/M35/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Comparaisons_"] }
  "POST /cases/{case}/modules/M35/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Contacts_"] }
  "POST /cases/{case}/modules/M35/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Groupes_"] }
  "POST /cases/{case}/modules/M35/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Retrait_"] }
  "POST /cases/{case}/modules/M36/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_AvisListe_"] }
  "POST /cases/{case}/modules/M36/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Reperes_"] }
  "POST /cases/{case}/modules/M36/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Delais_"] }
  "POST /cases/{case}/modules/M36/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ordres_"] }
  "POST /cases/{case}/modules/M36/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Questions_"] }
  "POST /cases/{case}/modules/M37/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Cadre_"] }
  "POST /cases/{case}/modules/M37/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Dimensions_"] }
  "POST /cases/{case}/modules/M37/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Combiner_"] }
  "POST /cases/{case}/modules/M37/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Residu_"] }
  "POST /cases/{case}/modules/M37/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Fiches_"] }
  "POST /cases/{case}/modules/M39/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Choisir_"] }
  "POST /cases/{case}/modules/M39/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lecture_"] }
  "POST /cases/{case}/modules/M39/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Issues_"] }
  "POST /cases/{case}/modules/M39/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Geler_"] }
  "POST /cases/{case}/modules/M39/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rivale___1"] }
  "POST /cases/{case}/modules/M40/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Lignes_"] }
  "POST /cases/{case}/modules/M40/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Comparabilite_"] }
  "POST /cases/{case}/modules/M40/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Cellules_"] }
  "POST /cases/{case}/modules/M40/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Motifs_"] }
  "POST /cases/{case}/modules/M40/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Resume_"] }
  "POST /cases/{case}/modules/M41/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Privilegiee_"] }
  "POST /cases/{case}/modules/M41/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Rivale___2"] }
  "POST /cases/{case}/modules/M41/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Decharges_"] }
  "POST /cases/{case}/modules/M41/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inverser_"] }
  "POST /cases/{case}/modules/M41/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Contre_"] }
  "POST /cases/{case}/modules/M45/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Controles_"] }
  "POST /cases/{case}/modules/M45/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Urgences_"] }
  "POST /cases/{case}/modules/M45/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Faisabilites_"] }
  "POST /cases/{case}/modules/M45/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ordre_"] }
  "POST /cases/{case}/modules/M45/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Retenir_"] }
  "POST /cases/{case}/modules/M46/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Depositaire_"] }
  "POST /cases/{case}/modules/M46/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Document_"] }
  "POST /cases/{case}/modules/M46/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Minimum_"] }
  "POST /cases/{case}/modules/M46/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Brouillon_"] }
  "POST /cases/{case}/modules/M46/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suivi_"] }
  "POST /cases/{case}/modules/M47/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ancien_"] }
  "POST /cases/{case}/modules/M47/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Support_"] }
  "POST /cases/{case}/modules/M47/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Gains_"] }
  "POST /cases/{case}/modules/M47/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Service_"] }
  "POST /cases/{case}/modules/M47/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Avis_"] }
  "POST /cases/{case}/modules/M48/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Point_"] }
  "POST /cases/{case}/modules/M48/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Guide_"] }
  "POST /cases/{case}/modules/M48/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Origine___2"] }
  "POST /cases/{case}/modules/M48/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Nettoyer_"] }
  "POST /cases/{case}/modules/M48/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Risques_"] }
  "POST /cases/{case}/modules/M49/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Nouvelle_"] }
  "POST /cases/{case}/modules/M49/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Changements_"] }
  "POST /cases/{case}/modules/M49/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Suivre_"] }
  "POST /cases/{case}/modules/M49/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Refaire_"] }
  "POST /cases/{case}/modules/M49/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Inscrire_"] }
  "POST /cases/{case}/modules/M50/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Verifier___3"] }
  "POST /cases/{case}/modules/M50/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Ecartees_"] }
  "POST /cases/{case}/modules/M50/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Manques_"] }
  "POST /cases/{case}/modules/M50/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Declencheurs_"] }
  "POST /cases/{case}/modules/M50/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["backend__api__routes_modules__Appel_Decider___2"] }
  "POST /cases/{case}/modules/M51/operations/1": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Mecanisme_"] }
  "POST /cases/{case}/modules/M51/operations/2": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Recherche_"] }
  "POST /cases/{case}/modules/M51/operations/3": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Attributions_"] }
  "POST /cases/{case}/modules/M51/operations/4": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Annexe_"] }
  "POST /cases/{case}/modules/M51/operations/5": { chemin: { case: string }; requete: Vide; corps: Schemas["Appel_Synthese_"] }
  "GET /cases/{case}/modules/{module}": { chemin: { module: string; case: string }; requete: Vide; corps: undefined }
  "GET /cases/{case}/objects/{code}": { chemin: { code: string; case: string }; requete: { rev?: number | null }; corps: undefined }
  "GET /cases/{case}/objects/{code}/revisions": { chemin: { code: string; case: string }; requete: Vide; corps: undefined }
  "POST /cases/{case}/objects/{code}/revisions": { chemin: { code: string; case: string }; requete: Vide; corps: Schemas["RevisionObjet"] }
  "GET /cases/{case}/operations": { chemin: { case: string }; requete: Vide; corps: undefined }
  "POST /cases/{case}/operations/{op}/sans-objet": { chemin: { op: string; case: string }; requete: Vide; corps: Schemas["SansObjet"] }
  "GET /cases/{case}/revisions": { chemin: { case: string }; requete: { depuis?: number; limite?: number }; corps: undefined }
  "GET /cases/{case}/scenes": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "GET /cases/{case}/search": { chemin: { case: string }; requete: { q: string; exact?: boolean; accents?: boolean; flou?: boolean; variante?: Array<string>; source?: Array<string>; type?: Array<string>; support?: Array<string>; droit?: Array<string>; producteur?: string | null; date?: string | null; depuis?: number; limite?: number; voisins?: number }; corps: undefined }
  "GET /cases/{case}/sources": { chemin: { case: string }; requete: Vide; corps: undefined }
  "GET /cases/{case}/sources/{source}": { chemin: { source: string; case: string }; requete: Vide; corps: undefined }
  "POST /cases/{case}/sources/{source}/corrections": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["backend__api__routes_documents__Correction"] }
  "POST /cases/{case}/sources/{source}/droits": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Droits"] }
  "POST /cases/{case}/sources/{source}/ocr": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["DemandeOcr"] }
  "GET /cases/{case}/sources/{source}/original": { chemin: { source: string; case: string }; requete: Vide; corps: undefined }
  "GET /cases/{case}/sources/{source}/pages/{page}/image": { chemin: { source: string; page: number; case: string }; requete: { ppp?: number }; corps: undefined }
  "POST /cases/{case}/sources/{source}/relecture": { chemin: { source: string; case: string }; requete: Vide; corps: undefined }
  "POST /cases/{case}/sources/{source}/retablissement": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Motif"] }
  "POST /cases/{case}/sources/{source}/retrait": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Motif"] }
  "POST /cases/{case}/sources/{source}/spans": { chemin: { source: string; case: string }; requete: Vide; corps: Schemas["Selection"] }
  "GET /cases/{case}/sources/{source}/units": { chemin: { source: string; case: string }; requete: { rev?: number | null; depuis?: number; limite?: number; type?: string | null }; corps: undefined }
  "GET /cases/{case}/tests": { chemin: { case: string }; requete: { depuis?: number; limite?: number; etat?: string | null }; corps: undefined }
  "POST /cases/{case}/tests/{test}/freeze": { chemin: { test: string; case: string }; requete: Vide; corps: Schemas["Gel"] }
  "POST /initialisation": { chemin: Vide; requete: Vide; corps: Schemas["NouveauCompte"] }
  "GET /methode": { chemin: Vide; requete: Vide; corps: undefined }
  "GET /sante": { chemin: Vide; requete: Vide; corps: undefined }
  "GET /session": { chemin: Vide; requete: Vide; corps: undefined }
  "POST /session": { chemin: Vide; requete: Vide; corps: Schemas["Identifiants"] }
  "DELETE /session": { chemin: Vide; requete: Vide; corps: undefined }
  "GET /utilisateurs": { chemin: Vide; requete: Vide; corps: undefined }
  "POST /utilisateurs": { chemin: Vide; requete: Vide; corps: Schemas["NouveauCompte"] }
  "PATCH /utilisateurs/{uid}": { chemin: { uid: string }; requete: Vide; corps: Schemas["Activation"] }
}

export type Vide = Record<never, never>
