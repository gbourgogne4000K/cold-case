import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useLire } from '../api/requetes'
import { Etat, EtiquetteIA, Lecture, Ref, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { BoutonCsv } from '../composants/Tableau'
import { libelle, mentionIA } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { useGeste } from '../lib/raccourcis'
import { pluriel, reduire } from '../lib/texte'
import { PageTitre } from './commun'

const ETATS = ['a_examiner', 'approuvee', 'rejetee', 'remplacee', 'brouillon']
export function Assertions() {
  const { case_, lien } = useDossier()
  const { ouvrir, courant, visible } = usePreuve()
  const [params, changer] = useSearchParams()
  const etat = params.get('etat') ?? ''
  const [q, chercher] = useMemoire(`assertions-q:${case_}`, '')
  const [nature, filtrer] = useMemoire(`assertions-n:${case_}`, '')
  const [max, plus] = useState(200)
  const l = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: ['A'], limite: 500 } })
  const mots = reduire(q).split(/\s+/).filter(Boolean)
  const d = (x: Record<string, unknown>, k: string) => (x[k] as string | null) ?? ''
  const vues = (l.data?.elements ?? []).filter((a) => (!etat || a.etat === etat) && (!nature || a.donnees.nature === nature) && mots.every((m) => reduire([a.code, d(a.donnees, 'enonce'), d(a.donnees, 'extrait'), d(a.donnees, 'locuteur'), d(a.donnees, 'citation')].join(' ')).includes(m)))
  const i = vues.findIndex((a) => visible && a.code === courant)
  useGeste('passage-suivant', () => { const a = vues[Math.min(vues.length - 1, i + 1)]; if (a) ouvrir(a.code) })
  useGeste('passage-precedent', () => { const a = vues[Math.max(0, i - 1)]; if (a) ouvrir(a.code) })
  return (
    <div className="page">
      <PageTitre titre="Assertions">Ce que les pièces disent, une idée à la fois, avec le passage qui la porte.</PageTitre>
      <div className="barre-filtres">
        <input type="search" value={q} onChange={(e) => chercher(e.target.value)} placeholder="Énoncé, extrait, locuteur, pièce" aria-label="Filtrer les assertions" />
        <label>État <select value={etat} onChange={(e) => changer(e.target.value ? { etat: e.target.value } : {}, { replace: true })}><option value="">Tous</option>{ETATS.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select></label>
        <label>Nature <select value={nature} onChange={(e) => filtrer(e.target.value)}><option value="">Toutes</option>{[...new Set((l.data?.elements ?? []).map((a) => d(a.donnees, 'nature')))].sort().map((n) => <option key={n} value={n}>{libelle(n)}</option>)}</select></label>
        <span className="secondaire" role="status">{pluriel(vues.length, 'assertion')}</span>
        <BoutonCsv nom="assertions" colonnes={['Code', 'Énoncé', 'Nature', 'Polarité', 'Certitude', 'Locuteur', 'Passage', 'Extrait', 'Famille', 'État', 'Origine']} lignes={vues.map((a) => [a.code, ...['enonce', 'nature', 'polarite', 'certitude', 'locuteur', 'citation', 'extrait', 'famille'].map((k) => d(a.donnees, k)), libelle(a.etat), mentionIA(a.ia)])} />
      </div>
      <Lecture q={l} quoi="Lecture des assertions">{(x) => x.total === 0 ? <Vide titre="Aucune assertion" action={<Link className="bouton" to={lien('/pieces')}>Ouvrir une pièce</Link>}>Ouvrez une pièce, surlignez un passage, puis créez l'assertion à côté.</Vide> : vues.length === 0 ? <p className="absent">Aucune assertion ne correspond à ces filtres.</p> : (
        <div className="defile" tabIndex={0} role="region" aria-label="Assertions"><table className="assertions"><thead><tr><th scope="col">Code</th><th scope="col">Énoncé et extrait</th><th scope="col">Nature</th><th scope="col">Passage</th><th scope="col">Famille</th><th scope="col">État</th></tr></thead>
          <tbody>{vues.slice(0, max).map((a) => (
            <tr key={a.code} className={`cliquable ${visible && courant === a.code ? 'vise' : ''}`} onClick={() => ouvrir(a.code)}>
              <td><Ref r={a.code} /></td><td>{d(a.donnees, 'enonce')}<span className="lecture extrait">{d(a.donnees, 'extrait')}</span>{d(a.donnees, 'locuteur') && <span className="secondaire">{d(a.donnees, 'locuteur')}</span>}</td>
              <td>{libelle(d(a.donnees, 'nature'))}<span className="secondaire">{libelle(d(a.donnees, 'polarite'))}, {libelle(d(a.donnees, 'certitude')).toLowerCase()}</span></td>
              <td><Ref r={d(a.donnees, 'citation')} /></td><td>{d(a.donnees, 'famille') ? <Ref r={d(a.donnees, 'famille')} /> : <span className="absent">non établie</span>}</td>
              <td><span className="suite"><Etat etat={a.etat} />{a.a_reexaminer && <Etat etat="a_reexaminer" />}<EtiquetteIA ia={a.ia} /></span></td></tr>))}</tbody></table>
          {vues.length > max && <button type="button" onClick={() => plus(max + 200)}>Afficher la suite</button>}{x.total > 500 && <p className="secondaire">Les 500 premières assertions sont chargées sur {x.total}.</p>}</div>)}</Lecture>
    </div>
  )
}
