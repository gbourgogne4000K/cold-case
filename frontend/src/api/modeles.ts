// Formes des réponses. OpenAPI décrit les requêtes ; les réponses sont des objets libres côté serveur, leur forme est donc tenue ici.
import type { SchemaJson } from '../formulaire/schema'

export type Role = 'responsable' | 'analyste' | 'relecteur' | 'consultation' | 'service'
export interface Profil { id: string; login: string; nom: string; admin_technique: boolean; csrf: string | null }
export interface Compte { id: string; login: string; nom: string; actif: boolean; admin_technique: boolean }
export interface Membre { id: string; login: string; nom: string; role: Role }
export interface Dossier {
  id: string; code: string; pseudonyme: string; question: string; fictif: boolean; langue: string; juridiction: string | null; fuseau: string | null
  date_arret: string | null; mode_traitement: 'local' | 'distant'; politiques: Record<string, unknown>; revision: number; role: Role; cree_le: string
}
export interface Piece {
  code: string; titre: string; support: string; etat: string; cote: string | null; producteur: string | null; date_document: string | null; langue: string | null
  droit: string; transmissible: boolean; nature_version: string; parent: string | null; precedente: string | null; transcription_rev: number
  meta: Record<string, unknown> & { avertissements?: string[] }; restreinte: boolean; sha256: string | null; taille: number | null; mime: string | null; acquisitions: number
  remises?: { nom: string; detenteur: string | null; provenance: string | null; le: string }[]
}
export interface Reserve { code: string; etat: string; test: string | null; source: string | null }
export interface Bibliotheque { sources: Piece[]; reserves: Reserve[] }
export interface Unite {
  type: string; numero: number; repere: string; texte: string; moteur: string; confiance: number | null; illisible: boolean
  geometrie: Record<string, unknown> & {
    mots?: number[][]; largeur?: number; hauteur?: number; unite?: string; ocr?: string; imprimee?: string; debut_s?: string; fin_s?: string
    transcription?: string; revue_visuelle?: { debut: number; fin: number; texte: string; nature: string }[]; cellules?: unknown
  }
}
export interface Unites { source: string; rev: number; suite: number | null; unites: Unite[] }
export interface Citation {
  ref: string; source: string; titre: string; rev: number; transcription_courante: number; texte: string; debut: number | null; fin: number | null
  zone: Record<string, unknown> | null; usages: string[]; contexte: { repere: string; numero: number; texte: string; cite: boolean }[]
}
export interface Objet {
  code: string; categorie: string; module: string | null; titre: string; etat: string; rev: number; rev_courante: number; a_reexaminer: boolean
  motif_reexamen: string | null; origine: string; donnees: Record<string, unknown>; modifie_le: string
  dependances?: { ref: string; nature: string; source?: string; texte?: string | null; rev?: number; perime?: boolean }[]
}
export interface RevisionObjet { rev: number; etat: string; motif: string; origine: string; auteur: string | null; le: string; donnees: Record<string, unknown> }
export interface Operation { operation: string; module: string; etat: string; motif: string; sorties: string[]; disponible: boolean }
export interface DefOperation { id: string; consigne: string; disponible: boolean; schema: SchemaJson | null }
export interface Module {
  id: string; phase: number; nom_phase: string; question_phase: string; titre: string; entrees: string; fonction: string; sortie: string; recette: string
  livrable: string; controle_humain: string; role_principal: string; operations: DefOperation[]
}
export interface Section { entree: Record<string, unknown>; sortie: Record<string, unknown>; etat: string; motif: string; alertes: string[]; calculs: string[]; crees: string[]; deps: [string, string][] }
export interface Fiche {
  code: string; module: string; titre: string; etat: string; rev: number; rev_courante: number; a_reexaminer: boolean; motif_reexamen: string | null
  modifie_le: string; sections: Record<string, Section>; vues: Bloc[]
}
export interface ResultatOperation extends Fiche { operation: string; etat_operation: string; alertes: string[]; crees: string[]; calculs: string[] }
export interface VueModule { module: Module; operations: Operation[]; fiches: Fiche[] }
export interface Decision {
  code: string; le: string; case_revision: number; objet: string; avant: unknown; apres: unknown; motif: string; consequences: string; decision: string; auteur: string
}
export interface ResultatRecherche {
  ref: string; source: string; titre: string; support: string; droit: string; type: string; numero: number; repere: string; moteur: string; confiance: number | null
  a_revoir: boolean; statut: string; texte: string; coupe_avant: boolean; coupe_apres: boolean; concordances: [number, number][]
  voisins?: { repere: string; numero: number; debut: string }[]; termes_proches?: string[]
}
export interface Recherche {
  q: string; mode: string; total: number; depuis: number; suite: number | null; par_source: Record<string, number>; resultats: ResultatRecherche[]
  suggestions: ResultatRecherche[]; perimetre: { pieces: number; unites_indexees: number; unites_non_lues: number; filtre: boolean; phrase: string }
}
export type Plage = [number, number]
export interface Bilan {
  unite: string; total_fichier: number; attendu: number | null; plages: Record<string, Plage[]>; comptes: Record<string, number>; illisibles: Plage[]
  manquants: Plage[]; restants: Plage[]; compte_restants: number; a_revoir_a_l_oeil: Plage[]; pourcentage_examine: string | null
  reprise: { debut: number; fin: number; repere: string | null } | null; incoherences: unknown[]
  controles: { etat: string; debut: number; fin: number; operateur: string; note: string; le: string }[]
}
export interface CouverturePiece { source: string; titre: string; support: string; etat: string; transcription_rev: number; bilans: Bilan[] }
export interface Capacites {
  modules: { disponibles: number; total: number; absents: string[] }; operations: { disponibles: number; total: number }
  lecture_automatique: { disponible: boolean; langues: string[] }; demonstration: boolean
}
export interface Prochaine { texte: string; raison: string; ecran: string; filtre: Record<string, string> }
export interface TableauDeBord {
  revision: number; pieces: number; reservees: number
  supports: { support: string; unite: string; pieces: number; attendu: number | null; recu: number; indexe: number; examine: number; verifie: number; restants: number }[]
  operations: Record<string, number>; attente: { operation: string; motif: string }[]; taches: Record<string, number>
  a_reexaminer: { code: string; categorie: string; titre: string; motif: string | null }[]
  assertions: { total: number; a_examiner: number }; ecarts: { total: number; ouverts: number }
  hypotheses: { total: number; fragiles: { code: string; titre: string; etat: string; a_reexaminer: boolean; motif: string | null }[] }
  tests: Record<string, number>; lecture_en_attente: string[]; reprise_lecture: { source: string; repere: string | null; unite: string } | null; prochaine: Prochaine
}
export interface Evenement { id: number; type: string; donnees: Record<string, unknown>; le: string }
export interface Activite { revision: number; dernier: number; taches: Record<string, number>; evenements: Evenement[] }
export interface ListeObjets { total: number; categories: Record<string, number>; elements: Objet[] }
export interface PassageCite { ref: string; rev: number; repere: string; debut: number | null; fin: number | null; zone: Record<string, unknown> | null; usages: { code: string; categorie: string; titre: string; etat: string }[] }
export type Nombre = number | string
export interface Bornes { min: Nombre | null; max: Nombre | null }
export interface EvenementDate {
  code: string; libelle: string; lieu: string | null; acteurs: string[]; horloge: string | null; assertions: string[]; reserves: string | null; etat: string
  a_reexaminer: boolean; origine: string; corrige: Bornes | null; brut: Bornes | null; statut: string; motif: string | null; citations: string[]
}
export interface Chronologie { origine: string | null; evenements: EvenementDate[] }

// --- Blocs de vue (docs/contrats.md) ---------------------------------------------------------------
export type Cellule = string | number | boolean | null | { ref: string; texte?: string } | { etat: string; texte: string }
export interface BlocCitation { type: 'citation'; titre: string; ref: string; texte: string; locuteur?: string | null }
export interface BlocTexte { type: 'texte'; titre: string; paragraphes: string[] }
export interface BlocListe { type: 'liste'; titre: string; elements: Cellule[] }
export interface BlocTableau { type: 'tableau'; titre: string; colonnes: string[]; lignes: Cellule[][] }
export interface ElementFrise { libelle: string; min: Nombre | null; max: Nombre | null; ref?: string | null; etat?: string; suppose?: boolean; brut?: Bornes | null }
export interface BlocFrise { type: 'frise'; titre: string; origine: string | null; unite: string; pistes: { nom: string; elements: ElementFrise[] }[] }
export interface BlocGraphe {
  type: 'graphe'; titre: string; noeuds: { id: string; libelle: string; type: string; ref?: string | null; etat?: string }[]
  aretes: { de: string; vers: string; libelle: string; type: string; incertain?: boolean }[]
}
export interface BlocMatrice { type: 'matrice'; titre: string; lignes: string[]; colonnes: string[]; cellules: { etat: string; texte: string; refs?: string[] }[][] }
export interface BlocComparaison { type: 'comparaison'; titre: string; gauche: { titre: string; blocs: Bloc[] }; droite: { titre: string; blocs: Bloc[] } }
export type Point2 = [Nombre, Nombre]
export type Point3 = [Nombre, Nombre, Nombre]
export interface BlocPlan {
  type: 'plan'; titre: string; unite: string; niveaux: string[]
  points: { id: string; x: Nombre; y: Nombre; z?: Nombre | null; niveau?: string | null; libelle: string; suppose?: boolean }[]
  segments: { de: Point2; a: Point2; type: string; libelle?: string | null; suppose?: boolean; hauteur?: Nombre | null; niveau?: string | null }[]
  zones: { points: Point2[]; libelle: string; etat?: string | null; niveau?: string | null }[]
}
export interface BlocCoupe {
  type: 'coupe'; titre: string; unite: string; oeil: Point2; cible: Point2; obstacles: { x: Nombre; x_fin?: Nombre; bas: Nombre; haut: Nombre; libelle: string }[]
  resultat: Record<string, unknown> & { degage?: boolean }
}
export interface VolumeScene { min: Point3; max: Point3; libelle: string; suppose?: boolean; forme?: Record<string, unknown> }
export interface BlocScene { type: 'scene3d'; titre: string; unite: string; oeil: Point3; cible: Point3; volumes: VolumeScene[]; lignes: { de: Point3; a: Point3; degage: boolean }[]; mention: string }
export interface BlocBandes { type: 'bandes'; titre: string; unite: string; total: number | null; pistes: { nom: string; plages: [Nombre, Nombre][] }[] }
export interface BlocCalcul { type: 'calcul'; titre: string; code: string; entrees: Record<string, unknown>; resultat: Record<string, unknown>; phrase: string }
export type Bloc = BlocCitation | BlocTexte | BlocListe | BlocTableau | BlocFrise | BlocGraphe | BlocMatrice | BlocComparaison | BlocPlan | BlocCoupe | BlocScene | BlocBandes | BlocCalcul
