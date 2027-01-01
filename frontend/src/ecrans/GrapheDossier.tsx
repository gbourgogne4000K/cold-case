import { useMemo } from 'react'
import type { BlocGraphe } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Lecture, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { categorie, CATEGORIES, libelle, mentionIA } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { pluriel } from '../lib/texte'
import { Graphe } from '../vues/Graphe'
import { PageTitre } from './commun'

const DEPART = ['S', 'A', 'G', 'E', 'D', 'H', 'T', 'HOR', 'ENT', 'ENTR']
export function GrapheDossier() {
  const { case_ } = useDossier()
  const { ouvrir, courant, visible } = usePreuve()
  const [f, regler] = useMemoire(`graphe:${case_}`, { types: DEPART, centre: '', question: '', profondeur: 2, perimetre: false })
  const objets = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { limite: 500 } })
  const pieces = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const hs = (objets.data?.elements ?? []).filter((o) => o.categorie === 'H')
  const questions = useMemo(() => [...new Set(hs.map((h) => String(h.donnees.question)))], [hs])
  const qi = questions.indexOf(f.question)
  const centres = qi >= 0 ? hs.filter((h) => h.donnees.question === f.question).map((h) => h.code) : f.centre ? [f.centre] : []
  const q = useLire('GET /cases/{case}/graph', { chemin: { case: case_ }, requete: { centre: centres, type: f.types, profondeur: f.profondeur, perimetre: f.perimetre } }, { placeholderData: (a) => a })
  const presents = ['S', ...Object.keys(objets.data?.categories ?? {})].sort((a, b) => Object.keys(CATEGORIES).indexOf(a) - Object.keys(CATEGORIES).indexOf(b))
  const existe = (c: string) => pieces.data?.sources.some((s) => s.code === c) || objets.data?.elements.some((o) => o.code === c)
  return (
    <div className="page">
      <PageTitre titre="Graphe">D'où vient chaque élément. Une flèche va de ce qui s'appuie vers ce qui appuie. Un nœud très relié n'est pas plus important pour autant.</PageTitre>
      <div className="barre-filtres">
        <label>Autour de <select value={qi >= 0 ? `q:${qi}` : existe(f.centre) ? f.centre : ''} onChange={(e) => { const v = e.target.value; regler((x) => ({ ...x, question: v.startsWith('q:') ? questions[Number(v.slice(2))] : '', centre: v.startsWith('q:') ? '' : v })) }}>
          <option value="">Tout le dossier</option>
          {questions.length > 0 && <optgroup label="Une question">{questions.map((t, i) => <option key={i} value={`q:${i}`}>{t.slice(0, 80)}</option>)}</optgroup>}
          <optgroup label="Une pièce">{(pieces.data?.sources ?? []).map((s) => <option key={s.code} value={s.code}>{s.code} · {s.titre.slice(0, 60)}</option>)}</optgroup>
          <optgroup label="Un élément">{(objets.data?.elements ?? []).filter((o) => o.categorie !== 'CALC').map((o) => <option key={o.code} value={o.code}>{o.code} · {o.titre.slice(0, 60)}</option>)}</optgroup></select></label>
        {centres.length > 0 && <label>Profondeur <select value={f.profondeur} onChange={(e) => regler((x) => ({ ...x, profondeur: Number(e.target.value) }))}>{[1, 2, 3, 4].map((n) => <option key={n} value={n}>{pluriel(n, 'lien')}</option>)}</select></label>}
        <label className="coche"><input type="checkbox" checked={f.perimetre} onChange={(e) => regler((x) => ({ ...x, perimetre: e.target.checked }))} />Montrer les périmètres de recherche</label>
      </div>
      <fieldset className="types-graphe"><legend>Éléments montrés</legend>{presents.map((t) => <label key={t} className="coche"><input type="checkbox" checked={f.types.includes(t)} onChange={(e) => regler((x) => ({ ...x, types: e.target.checked ? [...x.types, t] : x.types.filter((y) => y !== t) }))} />{categorie(t, 2)}</label>)}</fieldset>
      {f.types.length === 0 ? <p className="absent">Cochez au moins un type d'élément.</p> : (
        <Lecture q={q} quoi="Construction du graphe">{(g) => g.noeuds.length === 0 ? <Vide titre="Aucun lien à montrer">Les liens naissent avec les assertions, les événements et les fiches. {g.isoles > 0 && `${pluriel(g.isoles, 'élément')} de ce filtre n'ont aucun lien.`}</Vide> : (
          <>
            {g.tronque && <p className="bandeau ton-revoir">Le graphe montre {g.noeuds.length} éléments sur {g.total}. Choisissez un centre ou retirez un type pour tout voir.</p>}
            <Graphe versAmont b={{ type: 'graphe', titre: centres.length ? `Autour de ${qi >= 0 ? 'la question choisie' : f.centre}` : 'Provenance dans le dossier', noeuds: g.noeuds.map((n) => (n.ia ? { ...n, libelle: `${mentionIA(n.ia)} : ${n.libelle}` } : n)), aretes: g.aretes.map((a) => ({ ...a, libelle: a.type === 'derivation' ? '' : libelle(a.type) })) } as BlocGraphe}
              choisir={ouvrir} choisi={visible ? (courant ?? undefined) : undefined} note={g.isoles ? `${pluriel(g.isoles, 'élément')} sans lien ${g.isoles > 1 ? 'ne sont' : "n'est"} pas dans ce dessin.` : undefined} />
          </>)}</Lecture>)}
    </div>
  )
}
