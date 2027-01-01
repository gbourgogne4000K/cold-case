// Affichage générique d'un contenu enregistré : clés en français, références cliquables, listes d'objets en tableau.
import type { ReactNode } from 'react'
import { libelle, libelleCle } from '../lib/libelles'
import { afficherInstant, afficherNombre } from '../lib/nombres'
import { genreRef } from '../lib/texte'
import { Ref, Texte } from './base'

const TECHNIQUES = new Set(['empreinte', 'origine_ms', 'fiche'])
const ENUMEREES = new Set(['nature', 'polarite', 'certitude', 'categorie', 'statut', 'etat', 'qualification', 'type', 'role', 'droit', 'relation', 'verdict', 'issue'])
const simple = (v: unknown) => v === null || typeof v !== 'object'

export function Valeur({ v }: { v: unknown }): ReactNode {
  if (v === null || v === undefined || v === '') return <span className="absent">non renseigné</span>
  if (typeof v === 'boolean') return v ? 'oui' : 'non'
  if (typeof v === 'number') return afficherNombre(v)
  if (typeof v === 'string') return genreRef(v) ? <Ref r={v} /> : /^-?\d+\/\d+$/.test(v) ? afficherNombre(v) : /^[a-z0-9]+(_[a-z0-9]+)+$/.test(v) ? libelle(v) : <Texte t={v} />
  if (Array.isArray(v)) {
    if (!v.length) return <span className="absent">aucun</span>
    if (v.every(simple)) return v.length < 5 && v.every((x) => String(x).length < 28) ? <span className="suite">{v.map((x, i) => <span key={i}><Valeur v={x} /></span>)}</span> : <ul>{v.map((x, i) => <li key={i}><Valeur v={x} /></li>)}</ul>
    const objets = v.every((x) => x && typeof x === 'object' && !Array.isArray(x))
    const cles = objets ? [...new Set(v.flatMap((x) => Object.keys(x as object)))] : []
    if (objets && cles.length <= 6 && v.every((x) => Object.values(x as object).every((y) => simple(y) || (Array.isArray(y) && y.every(simple)))))
      return <div className="defile"><table><thead><tr>{cles.map((c) => <th key={c} scope="col">{libelleCle(c)}</th>)}</tr></thead><tbody>{v.map((x, i) => <tr key={i}>{cles.map((c) => <td key={c}><Valeur v={(x as Record<string, unknown>)[c]} /></td>)}</tr>)}</tbody></table></div>
    return <ol>{v.map((x, i) => <li key={i}><Valeur v={x} /></li>)}</ol>
  }
  return <Donnees d={v as Record<string, unknown>} />
}

export function Donnees({ d, sauf = [] }: { d: Record<string, unknown>; sauf?: string[] }) {
  const origine = typeof d.origine === 'string' && /^\d{4}-\d\d-\d\dT/.test(d.origine) ? d.origine : null
  const cles = Object.keys(d).filter((k) => !sauf.includes(k) && !TECHNIQUES.has(k) && d[k] !== null && d[k] !== '' && !(Array.isArray(d[k]) && !(d[k] as unknown[]).length))
  const vides = Object.keys(d).filter((k) => !sauf.includes(k) && !TECHNIQUES.has(k) && !cles.includes(k))
  return (
    <>
      <dl className="fiche-dl">{cles.map((k) => (
        <div key={k}><dt>{origine && (k === 'min_s' || k === 'max_s') ? (k === 'min_s' ? 'Au plus tôt' : 'Au plus tard') : libelleCle(k)}</dt>
          <dd>{origine && (k === 'min_s' || k === 'max_s') ? afficherInstant(d[k] as string, origine, true) : ENUMEREES.has(k) && typeof d[k] === 'string' ? libelle(d[k]) : <Valeur v={d[k]} />}</dd></div>))}</dl>
      {vides.length > 0 && <p className="secondaire">Non renseigné : {vides.map(libelleCle).join(', ')}.</p>}
    </>
  )
}

/** Différences entre deux contenus, chemin par chemin. */
export function differences(a: unknown, b: unknown, chemin: string[] = []): { chemin: string[]; a: unknown; b: unknown }[] {
  if (JSON.stringify(a) === JSON.stringify(b)) return []
  const objet = (x: unknown): x is Record<string, unknown> => typeof x === 'object' && x !== null
  if (!objet(a) || !objet(b) || Array.isArray(a) !== Array.isArray(b)) return [{ chemin, a, b }]
  return [...new Set([...Object.keys(a), ...Object.keys(b)])].flatMap((k) => (TECHNIQUES.has(k) ? [] : differences(a[k], b[k], [...chemin, k])))
}
const SECTION = /^[1-5]$/
const nomChemin = (c: string[]) => c.filter((x) => x !== 'sections').map((x, i, t) => (i === 0 && SECTION.test(x) && c[0] === 'sections' ? `Opération ${x}` : /^\d+$/.test(x) ? `n° ${Number(x) + 1}` : libelleCle(x)) + (i < t.length - 1 ? ' › ' : '')).join('')

export function Comparatif({ a, b, titreA, titreB }: { a: unknown; b: unknown; titreA: string; titreB: string }) {
  const d = differences(a, b).filter((x) => !['deps', 'calculs'].includes(x.chemin[2]))
  if (!d.length) return <p className="absent">Aucune différence de contenu.</p>
  return (
    <div className="defile"><table className="comparatif"><thead><tr><th scope="col">Champ</th><th scope="col">{titreA}</th><th scope="col">{titreB}</th></tr></thead>
      <tbody>{d.slice(0, 120).map((x, i) => <tr key={i}><th scope="row">{nomChemin(x.chemin) || 'Contenu'}</th><td className="avant"><Valeur v={x.a} /></td><td className="apres"><Valeur v={x.b} /></td></tr>)}</tbody></table>
      {d.length > 120 && <p className="secondaire">{d.length - 120} autres différences non affichées ici.</p>}</div>
  )
}
