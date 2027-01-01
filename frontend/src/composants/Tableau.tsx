import { useMemo, useState } from 'react'
import type { Cellule } from '../api/modeles'
import { telecharger, texteCellule, versCsv } from '../lib/csv'
import { versFlottant } from '../lib/nombres'
import { pluriel, reduire } from '../lib/texte'
import { ValeurCellule } from './base'
import { Icone } from './Icone'

const PAS = 200
const nomFichier = (t: string) => `${reduire(t).replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '').slice(0, 60) || 'tableau'}.csv`

export function BoutonCsv({ nom, colonnes, lignes }: { nom: string; colonnes: string[]; lignes: Cellule[][] }) {
  return <button type="button" className="discret" onClick={() => telecharger(nomFichier(nom), versCsv([colonnes, ...lignes]))} title="Les cellules qui ressemblent à une formule sont neutralisées"><Icone nom="export" />CSV</button>
}

/** Tableau filtrable et triable. L'export contient les lignes affichées par le filtre. */
export function Tableau({ titre, colonnes, lignes, export_ = true, filtre = true, surLigne }: { titre: string; colonnes: string[]; lignes: Cellule[][]; export_?: boolean; filtre?: boolean; surLigne?: (i: number) => void }) {
  const [q, poserQ] = useState('')
  const [tri, poserTri] = useState<{ c: number; sens: 1 | -1 } | null>(null)
  const [visibles, poserVisibles] = useState(PAS)
  const rangs = useMemo(() => {
    const mots = reduire(q).split(/\s+/).filter(Boolean)
    let r = lignes.map((_, i) => i)
    if (mots.length) r = r.filter((i) => { const t = reduire(lignes[i].map(texteCellule).join(' ')); return mots.every((m) => t.includes(m)) })
    if (tri) {
      const v = (i: number) => texteCellule(lignes[i][tri.c])
      const nombres = r.every((i) => v(i) === '' || versFlottant(v(i)) !== null)
      r = [...r].sort((a, b) => tri.sens * (nombres ? (versFlottant(v(a)) ?? Infinity) - (versFlottant(v(b)) ?? Infinity) : v(a).localeCompare(v(b), 'fr', { numeric: true })) || a - b)
    }
    return r
  }, [lignes, q, tri])
  if (!lignes.length) return <p className="absent">Aucune ligne.</p>
  const outils = filtre && lignes.length > 8
  return (
    <div className="tableau">
      {(outils || export_) && (
        <div className="outils-tableau">
          {outils && <input type="search" value={q} onChange={(e) => { poserQ(e.target.value); poserVisibles(PAS) }} placeholder="Filtrer ces lignes" aria-label={`Filtrer : ${titre}`} />}
          {outils && <span className="secondaire" role="status">{rangs.length === lignes.length ? pluriel(lignes.length, 'ligne') : `${rangs.length} sur ${pluriel(lignes.length, 'ligne')}`}</span>}
          {export_ && <BoutonCsv nom={titre} colonnes={colonnes} lignes={rangs.map((i) => lignes[i])} />}
        </div>
      )}
      <div className="defile" tabIndex={0} role="region" aria-label={titre}>
        <table>
          <thead>
            <tr>{colonnes.map((c, k) => (
              <th key={k} scope="col" aria-sort={tri?.c === k ? (tri.sens === 1 ? 'ascending' : 'descending') : undefined}>
                {lignes.length > 1 ? <button type="button" onClick={() => poserTri(tri?.c === k ? (tri.sens === 1 ? { c: k, sens: -1 } : null) : { c: k, sens: 1 })}>{c}{tri?.c === k && <Icone nom={tri.sens === 1 ? 'haut' : 'bas'} taille={11} />}</button> : c}
              </th>))}</tr>
          </thead>
          <tbody>
            {rangs.slice(0, visibles).map((i) => (
              <tr key={i} className={surLigne && 'cliquable'} onClick={surLigne && (() => surLigne(i))}>{lignes[i].map((c, k) => <td key={k}><ValeurCellule c={c} /></td>)}</tr>
            ))}
          </tbody>
        </table>
      </div>
      {!rangs.length && <p className="absent">Aucune ligne ne correspond à ce filtre. <button type="button" className="lien" onClick={() => poserQ('')}>Effacer le filtre</button></p>}
      {rangs.length > visibles && <button type="button" onClick={() => poserVisibles((n) => n + PAS)}>Afficher {Math.min(PAS, rangs.length - visibles)} lignes de plus</button>}
    </div>
  )
}
