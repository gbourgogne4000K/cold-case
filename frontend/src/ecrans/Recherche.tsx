import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import type { ResultatRecherche } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Etat, Lecture, Ref, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { adressePassage } from '../composants/Volet'
import { libelle } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherNombre } from '../lib/nombres'
import { useGeste } from '../lib/raccourcis'
import { fragmenter, pluriel } from '../lib/texte'
import { PageTitre } from './commun'

const NEUF = { q: '', exact: false, accents: false, flou: false, variantes: '', support: '', droit: '', source: '', producteur: '', date: '', depuis: 0 }
export function Recherche() {
  const { case_, lien } = useDossier()
  const { ouvrir, retenir, passage } = usePreuve()
  // La requête reste dans l'onglet : elle peut contenir un nom, elle ne va donc pas dans l'adresse.
  const [r, lancer] = useMemoire(`recherche:${case_}`, NEUF)
  const [s, saisir] = useState(r)
  const [i, viser] = useState(-1)
  const liste = useRef<HTMLOListElement>(null)
  const pieces = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const q = useLire('GET /cases/{case}/search', { chemin: { case: case_ }, requete: { q: r.q, exact: r.exact, accents: r.accents, flou: r.flou, variante: r.variantes.split(',').map((x) => x.trim()).filter(Boolean), support: r.support ? [r.support] : [], droit: r.droit ? [r.droit] : [], source: r.source ? [r.source] : [], producteur: r.producteur, date: r.date, depuis: r.depuis, limite: 50 } }, { enabled: r.q.trim() !== '' })
  const n = q.data?.resultats.length ?? 0
  const aller = (pas: 1 | -1) => () => viser((x) => Math.max(0, Math.min(n - 1, x + pas)))
  useGeste('passage-suivant', n ? aller(1) : undefined); useGeste('passage-precedent', n ? aller(-1) : undefined)
  useEffect(() => { const e = liste.current?.children[i] as HTMLElement | undefined; e?.scrollIntoView({ block: 'nearest' }); e?.querySelector<HTMLElement>('a')?.focus({ preventScroll: true }) }, [i])
  const valider = (x = s) => { viser(-1); lancer({ ...x, depuis: 0 }) }
  const coche = (k: 'exact' | 'accents' | 'flou', t: string) => <label className="coche"><input type="checkbox" checked={s[k]} onChange={(e) => { const x = { ...s, [k]: e.target.checked }; saisir(x); if (r.q) valider(x) }} />{t}</label>
  const choix = (k: 'support' | 'droit' | 'source', t: string, vs: [string, string][]) => <label>{t} <select value={s[k]} onChange={(e) => { const x = { ...s, [k]: e.target.value }; saisir(x); if (r.q) valider(x) }}><option value="">Tous</option>{vs.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
  const ps = pieces.data?.sources ?? []
  const rendu = (x: ResultatRecherche, k: number, suggestion = false) => (
    <li key={x.ref} className={`resultat ${!suggestion && k === i ? 'vise' : ''}`}>
      <p className="tete-resultat"><Link to={lien(adressePassage(x.ref))}>{x.source}, {x.repere}</Link><span className="secondaire">{x.titre}</span>{x.a_revoir && <Etat etat="a_revoir" texte="Lecture à contrôler" />}{suggestion && <Etat etat="suggestion" texte={`Proche : ${x.termes_proches?.join(', ') || 'terme voisin'}`} ton="revoir" />}</p>
      <p className="lecture">{x.coupe_avant && '… '}{fragmenter(x.texte, x.concordances.map(([debut, fin]) => ({ debut, fin, classe: 'trouve' }))).map((f, j) => (f.marques.length ? <mark key={j} className="trouve">{f.texte}</mark> : f.texte))}{x.coupe_apres && ' …'}</p>
      <p className="suite"><Ref r={x.ref} texte="Contexte" /><button type="button" className="discret" aria-pressed={passage?.ref === x.ref} onClick={() => { retenir({ ref: x.ref, texte: x.texte }); ouvrir(x.ref) }}><Icone nom="epingle" taille={12} />Retenir</button></p>
    </li>)
  return (
    <div className="page">
      <PageTitre titre="Recherche">Dans le texte des pièces qui vous sont accessibles.</PageTitre>
      <form className="recherche" role="search" onSubmit={(e) => { e.preventDefault(); valider() }}>
        <div className="avec-boutons"><input type="search" autoFocus aria-label="Mots cherchés" placeholder="Mots à trouver" maxLength={300} value={s.q} onChange={(e) => saisir({ ...s, q: e.target.value })} /><button type="submit" className="principal" disabled={!s.q.trim()}>Chercher</button></div>
        <div className="barre-filtres">{coche('exact', 'Expression exacte')}{coche('accents', 'Accents exigés')}{coche('flou', 'Proposer des mots voisins')}</div>
        <details open={Boolean(r.variantes || r.support || r.droit || r.source || r.producteur || r.date)}><summary>Variantes et filtres</summary><div className="barre-filtres">
          <label>Autres graphies <input value={s.variantes} placeholder="séparées par des virgules" onChange={(e) => saisir({ ...s, variantes: e.target.value })} /></label>
          {choix('source', 'Pièce', ps.map((p) => [p.code, `${p.code} · ${p.titre}`.slice(0, 60)]))}{choix('support', 'Support', [...new Set(ps.map((p) => p.support))].map((x) => [x, libelle(x)]))}{choix('droit', 'Droit', [...new Set(ps.map((p) => p.droit))].map((x) => [x, libelle(x)]))}
          <label>Producteur <input value={s.producteur} onChange={(e) => saisir({ ...s, producteur: e.target.value })} /></label><label>Date <input value={s.date} placeholder="2005 ou 2005-03" onChange={(e) => saisir({ ...s, date: e.target.value })} /></label>
          <button type="button" className="lien" onClick={() => { const x = { ...NEUF, q: s.q }; saisir(x); lancer(x) }}>Effacer les filtres</button></div></details>
      </form>
      {!r.q.trim() ? <Vide titre="Cherchez un mot, une heure, un lieu">Le résultat dira toujours dans combien de pièces et d'unités la recherche a porté.</Vide> : (
        <Lecture q={q} quoi="Recherche">{(d) => (
          <>
            <p role="status"><strong>{d.total ? pluriel(d.total, 'passage trouvé', 'passages trouvés') : 'Aucune concordance'}</strong> <span className="secondaire">{d.perimetre.phrase}</span></p>
            {Object.keys(d.par_source).length > 1 && <p className="suite">{Object.entries(d.par_source).sort().map(([c, k]) => <button type="button" key={c} className="discret" onClick={() => { const x = { ...s, source: c }; saisir(x); valider(x) }}>{c} <span className="compte">{k}</span></button>)}</p>}
            <ol className="resultats-recherche" ref={liste}>{d.resultats.map((x, k) => rendu(x, k))}</ol>
            {(d.depuis > 0 || d.suite !== null) && <p className="suite"><button type="button" disabled={d.depuis === 0} onClick={() => lancer({ ...r, depuis: Math.max(0, d.depuis - 50) })}>Page précédente</button><span className="secondaire">{afficherNombre(d.depuis + 1)} à {afficherNombre(d.depuis + d.resultats.length)}</span><button type="button" disabled={d.suite === null} onClick={() => lancer({ ...r, depuis: d.suite! })}>Page suivante</button></p>}
            {d.suggestions.length > 0 && <section><h2>Mots voisins</h2><p className="secondaire">Rapprochements d'orthographe, à juger vous-même. Ce ne sont pas des résultats.</p><ol className="resultats-recherche">{d.suggestions.map((x, k) => rendu(x, k, true))}</ol></section>}
          </>)}</Lecture>)}
    </div>
  )
}
