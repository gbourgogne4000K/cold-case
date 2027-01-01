// Évaluation à l'aveugle (X06) : formes des réponses, libellés et lectures. Rien ici ne décide d'un droit : le serveur ne rend à chacun que ce qu'il peut voir.
import { useQuery, type UseQueryOptions } from '@tanstack/react-query'
import { appeler, type Cle, type ErreurApi } from '../api/client'
import type { Schemas } from '../api/schema'
import { pluriel } from '../lib/texte'

export type RoleCampagne = 'responsable' | 'lecteur' | 'evaluateur'
export type Condition = 'recherche_seule' | 'application_initiale' | 'application_augmentee'
export type Reponse3 = 'oui' | 'non' | 'incertain'
export type Critere = 'nouveaute' | 'fondement' | 'faisabilite' | 'distinction'
export type Phase = 'aveugle' | 'issue'
export type CasSaisi = Schemas['CasSaisi']
export type Protocole = Required<Schemas['Protocole']>
export type BrouillonEnvoye = Schemas['backend__evaluation__passages__Brouillon']
export type PisteEnvoyee = Schemas['PisteProposee']

export interface ResumeCampagne { id: string; titre: string; lot: 'pilote' | 'reserve'; etat: 'preparation' | 'figee' | 'close'; role: RoleCampagne; cree_le: string; figee_le: string | null; close_le: string | null }
export interface CasDeCampagne { code: string; coupure: string; question: string; difficulte: number; fictif: boolean; pieces: number; revele_le: string | null }
export interface Equilibre { passages: number; par_condition: Record<string, number>; par_condition_et_difficulte: Record<string, Record<string, number>> }
/** Les champs facultatifs n'existent que dans la réponse faite au responsable. */
export interface Campagne extends ResumeCampagne {
  protocole: Protocole; graine?: number; affectation?: Equilibre; participants?: { login: string; nom: string; role: RoleCampagne; nature: 'humain' | 'simule' }[]; cas?: CasDeCampagne[]; manquants?: string[]
}
export type EtatPassage = 'prevu' | 'en_cours' | 'gele' | 'non_rendu' | 'abandonne'
export interface LigneSuivi { code: string; lecteur: string; cas: string; condition: Condition; ordre: number; etat: EtatPassage; debut_le: string | null; fin_le: string | null; ecarts: string[]; expositions: { statut: string; detail: string }[] }
export interface Suivi { definitive: boolean; controle: Equilibre; passages: LigneSuivi[] }

export interface SourceCitee { ref: string; texte: string }
export interface PisteRendue extends Omit<PisteEnvoyee, 'sources'> { sources: SourceCitee[] }
/** Avant le départ, seuls les quatre premiers champs arrivent. */
export interface Passage {
  code: string; ordre: number; etat: EtatPassage; duree_min: number
  condition?: Condition; question?: string; date_de_coupure?: string; limite_le?: string | null; dossier?: string | null; brouillon?: { pistes: PisteRendue[]; abstention: string | null } | null
}
export interface PieceTitre { code: string; titre: string; lignes: number }
export interface PieceOuverte { code: string; titre: string; lignes: { ref: string; texte: string }[] }

export interface PieceCas { code: string; lignes: string[]; nom?: string | null }
export interface AvancePhase { avis_rendus: number; le_mien: boolean; desaccord: boolean }
export interface LigneTravail { code: string; cas: string; pistes: number; abstention: boolean; revele: boolean; aveugle: AvancePhase; issue: AvancePhase }
export interface Travail {
  code: string; cas: string; question: string; date_de_coupure: string; criteres: Record<Critere, string>; issues: Record<string, string>; pieces: PieceCas[]; pistes: (PisteRendue & { rang: number })[]
  abstention: string | null; mes_avis: Partial<Record<Phase, unknown>>; revele: boolean; desaccords: Partial<Record<Phase, Record<string, [string, string]>>>; scelle?: { corrige: Schemas['Corrige']; pieces: PieceCas[] }
}

export interface Effectifs {
  passages: number; dossiers: number; lecteurs: number; reussis: number; echecs: number; inconnus: number; non_rendus: number; abstentions: number; abstentions_justifiees: number; pistes: number
  issues: Record<string, number>; fausses_alertes: { total: number; dossiers_juges: number; maximum_par_dossier: number }; depots_refuses: Record<string, number>
  minutes_analyste: { mediane: number | null; total: number; connus: number }; minutes_verification: { mediane: number | null; total: number; connus: number }
  calcul: { appels: number; jetons: number; secondes: number; cout: number | null; appels_sans_tarif: number }
}
export interface BlocResultats {
  conditions: Record<Condition, Effectifs>
  a_dossier_comparable: {
    par_dossier: { cas: string; difficulte: number; conditions: Partial<Record<Condition, { reussis: number; echecs: number; inconnus: number }>> }[]
    paires: { premiere: Condition; seconde: Condition; premiere_meilleure: number; seconde_meilleure: number; identiques: number; non_comparables: number }[]
  }
  comptes_a_part: { passages: number; raisons: Record<string, number> }
}
export interface Resultats {
  campagne: string; lot: 'pilote' | 'reserve'; close_le: string; cloture_anticipee: string | null; graine: number; mesure: string; mesure_principale: BlocResultats | null; motif_sans_mesure: string | null
  essai_du_dispositif: (BlocResultats & { avertissement: string }) | null; accord: { points_juges_deux_fois: number; desaccords: number; arbitrages: number; arbitrages_sans_aveugle: number }; limites: string[]
}

export const CONDITIONS: Condition[] = ['recherche_seule', 'application_initiale', 'application_augmentee']
export const NOM_CONDITION: Record<Condition, string> = { recherche_seule: 'Recherche seule', application_initiale: 'Cold Case simple', application_augmentee: 'Cold Case complet' }
export const DIFFICULTE: Record<number, string> = { 1: 'facile', 2: 'moyen', 3: 'difficile' }
export const NOM_ROLE: Record<RoleCampagne, string> = { responsable: 'Responsable', lecteur: 'Lecteur', evaluateur: 'Évaluateur' }
export const NOM_ETAT: Record<ResumeCampagne['etat'], [string, 'revoir' | 'info' | 'controle']> = { preparation: ['En préparation', 'revoir'], figee: ['En cours', 'info'], close: ['Terminée', 'controle'] }
export const NOM_PASSAGE: Record<EtatPassage, [string, 'neutre' | 'info' | 'controle' | 'revoir']> = { prevu: ['À faire', 'neutre'], en_cours: ['En cours', 'info'], gele: ['Terminé', 'controle'], non_rendu: ['Terminé, rien de rendu', 'revoir'], abandonne: ['Arrêté', 'revoir'] }
export const CRITERES: [Critere, string][] = [['nouveaute', 'Est-ce nouveau ?'], ['fondement', 'Est-ce fondé sur les pièces ?'], ['faisabilite', 'Est-ce faisable ?'], ['distinction', 'La réponse changerait-elle une décision ?']]
export const REPONSES: [Reponse3, string][] = [['oui', 'Oui'], ['non', 'Non'], ['incertain', 'Incertain']]
export const GENRES: [PisteEnvoyee['action']['genre'], string][] = [['relire', 'Relire une pièce'], ['demander', 'Demander un document'], ['clarifier', 'Faire préciser un point'], ['preserver', 'Faire conserver un élément'], ['controler', 'Contrôler un fait']]

const REF = /^([SR])0*(\d+)(?:@\d+)?:L0*(\d+)(?:-L0*(\d+))?/
/** « S002@1:L04 » se lit « Pièce 2, ligne 4 ». */
export function lisible(ref: string): string {
  const m = REF.exec(ref)
  return m ? `${m[1] === 'R' ? 'Pièce réservée' : 'Pièce'} ${m[2]}, ${m[4] ? `lignes ${m[3]} à ${m[4]}` : `ligne ${m[3]}`}` : ref
}
export const refCourte = (ref: string) => ref.replace(/@\d+/, '').replace(/\[\d+:\d+\]$/, '')
export const nomPiece = (code: string) => lisible(`${code}:L1`).replace(/, ligne 1$/, '')
export const numero = (n: number) => String(n).padStart(2, '0')
export const dossiers = (n: number) => pluriel(n, 'dossier')
export const sansHeure = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')

/** Lecture d'une route de l'évaluation. Même clé que `useLire` : une écriture sans dossier rafraîchit toutes ces lectures. */
export function useVoir<T>(route: Cle, chemin?: Record<string, string>, requete?: Record<string, unknown>, reglages: Omit<UseQueryOptions<T, ErreurApi>, 'queryKey' | 'queryFn'> = {}) {
  return useQuery<T, ErreurApi>({ queryKey: ['api', null, route, chemin, requete], queryFn: ({ signal }) => appeler(route, { chemin, requete, signal } as never) as unknown as Promise<T>, ...reglages })
}
