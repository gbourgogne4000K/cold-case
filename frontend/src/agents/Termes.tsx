import { useState } from 'react'
import { appeler } from '../api/client'
import type { TermeATraiter } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Lecture, Ref, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { pluriel, reduire } from '../lib/texte'

const GENRES: Record<TermeATraiter['genre'], string> = { nom: 'Nom probable', telephone: 'Téléphone', courriel: 'Courriel', adresse: 'Adresse', compte: 'Compte en ligne', identifiant: 'Identifiant' }
const PAS = 40
export const AVERTISSEMENT = 'Ce repérage laisse passer des noms. Relisez aussi le texte vous-même.'
type Geste = { genre: 'coder'; groupes: { termes: string[]; code: string | null }[] } | { genre: 'declarer' | 'remettre'; termes: string[] }

function useGeste(apres?: () => void) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer(), chemin = { case: case_ }
  return useEcrire<Geste, unknown>(case_, (g) => (g.genre === 'coder' ? appeler('POST /cases/{case}/termes/codes', { chemin, corps: { groupes: g.groupes } })
    : appeler(g.genre === 'declarer' ? 'POST /cases/{case}/termes/declarations' : 'POST /cases/{case}/termes/retour', { chemin, corps: { termes: g.termes } })),
  (_, g) => { annoncer(g.genre === 'coder' ? 'Remplacé par un code.' : g.genre === 'declarer' ? "Noté : ce n'est pas une donnée personnelle." : 'Remis dans la liste à traiter.'); apres?.() })
}

/** Liste à traiter : chaque terme avec le passage où il paraît, et deux gestes. */
export function ATraiter({ termes }: { termes: TermeATraiter[] }) {
  const [choisis, choisir] = useState<string[]>([])
  const [ensemble, grouper] = useState(false)
  const [visibles, montrer] = useState(PAS)
  const [q, chercher] = useState('')
  const e = useGeste(() => { choisir([]); grouper(false) })
  const pris = termes.filter((t) => choisis.includes(t.terme)), filtres = termes.filter((t) => reduire(t.terme).includes(reduire(q)))
  const coder = (ts: TermeATraiter[], un = false) => {
    if (un) return e.mutate({ genre: 'coder', groupes: [{ termes: ts.map((t) => t.terme), code: null }] })
    const par = new Map<string, string[]>()   // « Martelin » et « Jean Martelin » portent le même code proposé
    ts.forEach((t) => par.set(t.code_propose, [...(par.get(t.code_propose) ?? []), t.terme]))
    e.mutate({ genre: 'coder', groupes: [...par].map(([code, l]) => ({ termes: l, code })) })
  }
  return (
    <div className="termes">
      <div className="barre-termes">
        <label className="coche"><input type="checkbox" checked={filtres.length > 0 && filtres.every((t) => choisis.includes(t.terme))} onChange={(x) => choisir(x.target.checked ? filtres.map((t) => t.terme) : [])} />Tout sélectionner</label>
        {termes.length > 8 && <input type="search" value={q} onChange={(x) => chercher(x.target.value)} placeholder="Chercher un nom" aria-label="Chercher dans les noms à traiter" />}
        {pris.length > 0 && <>
          <Bouton className="principal" enCours={e.isPending} onClick={() => coder(pris, ensemble)}>Remplacer la sélection ({pris.length})</Bouton>
          <Bouton disabled={e.isPending} onClick={() => e.mutate({ genre: 'declarer', termes: pris.map((t) => t.terme) })}>Pas des données personnelles ({pris.length})</Bouton>
          {pris.length > 1 && <label className="coche"><input type="checkbox" checked={ensemble} onChange={(x) => grouper(x.target.checked)} />C'est la même personne</label>}</>}
      </div>
      {e.error && <VueErreur erreur={e.error} />}
      <ul>{filtres.slice(0, visibles).map((t) => (
        <li key={t.terme}>
          <label className="coche"><input type="checkbox" checked={choisis.includes(t.terme)} onChange={(x) => choisir((l) => (x.target.checked ? [...l, t.terme] : l.filter((y) => y !== t.terme)))} /><strong>{t.terme}</strong></label>
          <span className="secondaire">{GENRES[t.genre]}, {pluriel(t.nombre, 'passage')}</span>
          {t.passages.slice(0, 2).map((p, i) => <p key={i} className="passage-terme">{/\d/.test(p.ref) ? <Ref r={p.ref} /> : <span className="code">{p.ref}</span>} {p.extrait}</p>)}
          <div className="gestes">
            <Bouton disabled={e.isPending} onClick={() => coder([t])} title={`Les agents liront ${t.code_propose}`}>Remplacer par un code</Bouton>
            <Bouton disabled={e.isPending} onClick={() => e.mutate({ genre: 'declarer', termes: [t.terme] })}>Ce n'est pas une donnée personnelle</Bouton>
          </div>
        </li>))}</ul>
      {filtres.length > visibles && <button type="button" onClick={() => montrer((n) => n + PAS)}>Afficher la suite ({filtres.length - visibles})</button>}
    </div>
  )
}

/** Dans l'aperçu d'envoi : ce qui bloque, à traiter sur place. Un membre qui n'est pas responsable ne voit qu'un nombre. */
export function BlocageEnvoi({ a }: { a: { nombre: number; termes: TermeATraiter[] } }) {
  const { peut } = useDossier()
  if (!a.nombre) return <p className="secondaire">{AVERTISSEMENT}</p>
  const caches = a.nombre - a.termes.length
  return (
    <section className="blocage-envoi">
      <h3>{pluriel(a.nombre, 'nom ou identifiant', 'noms ou identifiants')} à traiter avant l'envoi</h3>
      {peut('decider') ? <><p>Rien ne part tant qu'il en reste. {AVERTISSEMENT}</p>
        {a.termes.length > 0 && <ATraiter termes={a.termes} />}
        {caches > 0 && <p className="absent">{pluriel(caches, 'autre terme vient', 'autres termes viennent')} de pièces que vous ne pouvez pas lire.</p>}</> : <p className="absent">Seul un responsable du dossier peut les voir et les traiter.</p>}
    </section>
  )
}

/** Onglet « Noms à protéger » : tout le dossier, et le moyen de revenir en arrière. */
export function NomsAProteger() {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/termes', { chemin: { case: case_ } }, { staleTime: 30_000 })
  const e = useGeste()
  const fait = (titre: string, lignes: { terme: string; suite: string }[]) => lignes.length > 0 && (
    <details><summary>{titre} ({lignes.length})</summary><ul className="termes-faits">{lignes.map((l) => <li key={l.terme}><strong>{l.terme}</strong><span className="secondaire">{l.suite}</span><Bouton className="discret" disabled={e.isPending} onClick={() => e.mutate({ genre: 'remettre', termes: [l.terme] })}>Annuler</Bouton></li>)}</ul></details>)
  return (
    <Lecture q={q} quoi="Recherche des noms dans le dossier">{(d) => (
      <section className="noms-a-proteger">
        <p>Avant d'envoyer un vrai dossier à un modèle distant, chaque nom est remplacé par un code. Les codes et cette liste restent sur ce poste.</p>
        <p className="bandeau ton-revoir"><Icone nom="revoir" />{d.avertissement}</p>
        {d.fictif && <p className="secondaire">Ce dossier est déclaré fictif : rien n'est bloqué.</p>}
        {e.error && <VueErreur erreur={e.error} />}
        {d.a_traiter.length ? <><h2>{pluriel(d.a_traiter.length, 'terme')} à traiter</h2><ATraiter termes={d.a_traiter} /></> : <Vide titre="Rien à traiter">Aucun nom ni identifiant probable ne reste en clair dans ce que les agents pourraient lire.</Vide>}
        {fait('Remplacés par un code', d.codes.map((c) => ({ terme: c.terme, suite: c.code })))}
        {fait('Déclarés sans donnée personnelle', d.pas_personnels.map((t) => ({ terme: t.terme, suite: t.par ?? '' })))}
      </section>)}</Lecture>
  )
}
