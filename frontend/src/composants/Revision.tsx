import { useMemo, useState } from 'react'
import { appeler } from '../api/client'
import type { Objet } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Formulaire } from '../formulaire/Formulaire'
import { charger, lireSchema, nettoyer, placerErreurs, verifier, type Champ, type Erreurs, type Saisie } from '../formulaire/schema'
import { libelle } from '../lib/libelles'
import { Bouton, Champ as Ligne, EtiquetteIA, Lecture, VueErreur } from './base'
import { useAnnoncer, useDossier } from './contextes'
import { Modale } from './Modale'
import { Conflit } from './Volet'

const ETATS: Record<string, string[]> = { A: ['a_examiner', 'remplacee'], H: ['ouverte', 'en_examen', 'fragilisee', 'a_reexaminer', 'indeterminee'], T: ['brouillon', 'en_attente'], D: ['ouvert', 'resolu', 'indetermine'] }
// Réservés au responsable, comme sur le serveur.
const DECISIONS: Record<string, string[]> = { A: ['approuvee', 'rejetee'], H: ['ecartee_sous_condition'] }
// Le texte cité est calculé par le serveur : il ne se retouche pas à la main.
const FIGES: Record<string, string[]> = { A: ['citation', 'extrait'], G: ['origine'] }

export function ReviserObjet({ o, fermer }: { o: Objet; fermer: () => void }) {
  const q = useLire('GET /objets/schemas', {}, { staleTime: Infinity })
  return <Modale titre={`Réviser ${o.code}`} fermer={fermer} large><Lecture q={q}>{(s) => <Edition o={o} schema={s[o.categorie] ? lireSchema(s[o.categorie]) : null} fermer={fermer} />}</Lecture></Modale>
}

function Edition({ o, schema, fermer }: { o: Objet; schema: Champ | null; fermer: () => void }) {
  const { case_, peut } = useDossier()
  const annoncer = useAnnoncer()
  const depart = useMemo(() => (schema ? charger(schema, o.donnees) : null), [schema, o.donnees])
  const [v, poser] = useState<Saisie>(depart)
  const [etat, poserEtat] = useState(o.etat)
  const [motif, poserMotif] = useState('')
  const [locales, signaler] = useState<Erreurs>({})
  const ecrire = useEcrire(case_, (x: { donnees: Record<string, unknown>; rev: number; etat: string; motif: string }) =>
    appeler('POST /cases/{case}/objects/{code}/revisions', { chemin: { case: case_, code: o.code }, corps: { donnees: x.donnees, rev_base: x.rev, etat: x.etat, motif: x.motif } }),
  (r) => { annoncer(`${r.code} enregistré en révision ${r.rev}.`); fermer() })
  const donnees = () => (schema ? (nettoyer(schema, v) as Record<string, unknown>) : o.donnees)
  const envoyer = (rev: number) => {
    const e = schema ? verifier(schema, v) : {}
    signaler(e)
    if (!Object.keys(e).length) ecrire.mutate({ donnees: donnees(), rev, etat, motif: motif.trim() })
  }
  if (ecrire.error?.code === 'conflit' && ecrire.error.details.courant !== undefined) return <Conflit erreur={ecrire.error} garder={fermer} ecraser={envoyer} enCours={ecrire.isPending} />
  const serveur = schema ? placerErreurs((ecrire.error?.details.champs as never) ?? [], schema, v) : {}
  const etats = ETATS[o.categorie] && [...ETATS[o.categorie], ...(peut('decider') ? (DECISIONS[o.categorie] ?? []) : [])]
  return (
    <form onSubmit={(e) => { e.preventDefault(); envoyer(o.rev_courante) }}>
      <p className="secondaire">La version actuelle reste lisible. Ce qui dépend de {o.code} sera marqué à réexaminer.</p>
      {o.ia === 'non_relu' && <p className="bandeau ton-revoir"><EtiquetteIA ia={o.ia} /><span>Relisez tout le contenu : enregistrer vaut relecture de ce que l'IA a écrit.</span></p>}
      {schema ? <Formulaire racine={schema} valeur={v} changer={(f) => poser(f)} erreurs={{ ...serveur, ...locales }} verrouilles={FIGES[o.categorie]} /> : <p className="bandeau ton-info">Le contenu de cet élément se corrige depuis la fiche de module qui l'a produit. Seul son état se révise ici.</p>}
      {etats && o.etat !== 'gele' && <Ligne titre="État">{(p) => <select {...p} value={etat} onChange={(e) => poserEtat(e.target.value)}>{[...new Set([o.etat, ...etats])].map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select>}</Ligne>}
      <Ligne titre="Motif de la révision" requis>{(p) => <textarea {...p} rows={2} value={motif} onChange={(e) => poserMotif(e.target.value)} />}</Ligne>
      {ecrire.error && <VueErreur erreur={ecrire.error} champs={Object.keys(serveur).length === 0} />}
      <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={motif.trim().length < 3} enCours={ecrire.isPending}>Enregistrer la révision</Bouton></footer>
    </form>
  )
}
