import { Etat } from '../composants/base'
import { libelle } from '../lib/libelles'

/** « partiel » dit autre chose d'une tâche que d'une pièce mal lue, et « filtre » ne dit rien à personne. */
const NOMS: Record<string, string> = { partiel: 'Partielle', reussi: 'Réussie', filtre: 'Arrêtée par un filtre de sécurité' }
export const nomEtat = (e: string) => NOMS[e] ?? libelle(e)
/** La tâche du serveur qui prépare l'étape suivante d'une étude. */
export const nomGenre = (g: string) => (g === 'vague' ? 'Étape' : libelle(g))
export const EtatTache = ({ e, n }: { e: string; n?: number }) => <Etat etat={e} texte={n === undefined ? nomEtat(e) : `${n} ${nomEtat(e).toLowerCase()}`} />
