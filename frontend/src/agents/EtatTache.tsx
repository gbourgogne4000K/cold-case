import { Etat } from '../composants/base'
import { libelle } from '../lib/libelles'

/** « partiel » dit autre chose d'une tâche que d'une pièce mal lue. */
export const nomEtat = (e: string) => (e === 'partiel' ? 'Partielle' : e === 'reussi' ? 'Réussie' : libelle(e))
export const EtatTache = ({ e, n }: { e: string; n?: number }) => <Etat etat={e} texte={n === undefined ? nomEtat(e) : `${n} ${nomEtat(e).toLowerCase()}`} />
