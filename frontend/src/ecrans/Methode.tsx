import { useMemo } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import type { Module, Operation } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Etat, Lecture, Texte } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { libelle, ton } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { reduire } from '../lib/texte'
import { PageTitre } from './commun'

const ETATS = ['realisee', 'partielle', 'en_attente', 'a_reexaminer', 'sans_objet', 'a_traiter']

/** Cinq cases, une par opération, lisibles sans la couleur grâce à l'icône. */
export const Cinq = ({ ops }: { ops: Operation[] }) => <span className="cinq" role="img" aria-label={ops.map((o) => `${o.operation} ${libelle(o.disponible ? o.etat : 'non disponible')}`).join(', ')}>{ops.map((o) => <span key={o.operation} className={o.disponible ? `ton-${ton(o.etat)} e-${o.etat}` : 'indisponible'} title={`${o.operation} : ${o.disponible ? libelle(o.etat) : 'pas encore disponible'}${o.motif ? `. ${o.motif}` : ''}`}>{o.operation.slice(-1)}</span>)}</span>

export function Methode() {
  const { case_, lien } = useDossier()
  const [params, changer] = useSearchParams()
  const etat = params.get('etat') ?? ''
  const [q, chercher] = useMemoire(`methode-q:${case_}`, '')
  const [fermees, fermer] = useMemoire<number[]>(`methode-fermees:${case_}`, [])
  const [ouverts, ouvrir] = useMemoire<string[]>(`methode-ouverts:${case_}`, [])
  const methode = useLire('GET /methode', {}, { staleTime: Infinity })
  const ops = useLire('GET /cases/{case}/operations', { chemin: { case: case_ } })
  const exts = useLire('GET /extensions', {}, { staleTime: Infinity }), suivi = useLire('GET /cases/{case}/extensions', { chemin: { case: case_ } })
  const par = useMemo(() => { const m = new Map<string, Operation[]>(); for (const o of [...(ops.data ?? []), ...(suivi.data?.operations ?? [])]) m.set(o.module, [...(m.get(o.module) ?? []), o]); return m }, [ops.data, suivi.data])
  const mots = reduire(q).split(/\s+/).filter(Boolean)
  const garde = (m: Module) => {
    const t = reduire([m.id, m.titre, m.entrees, m.fonction, m.livrable, ...m.operations.map((o) => `${o.id} ${o.consigne}`)].join(' '))
    return mots.every((x) => t.includes(x)) && (!etat || (par.get(m.id) ?? []).some((o) => o.etat === etat))
  }
  return (
    <div className="page">
      <PageTitre titre="Méthode">Treize phases, 52 modules, cinq opérations chacun. Ouvrez celui qui sert votre question : aucun n'impose de suivre les autres dans l'ordre.</PageTitre>
      <div className="barre-filtres">
        <input type="search" value={q} onChange={(e) => chercher(e.target.value)} placeholder="Chercher : horloge, trajet, scellé, M20…" aria-label="Chercher parmi les 52 modules" />
        <label>État <select value={etat} onChange={(e) => changer(e.target.value ? { etat: e.target.value } : {}, { replace: true })}><option value="">Tous</option>{ETATS.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select></label>
      </div>
      <Lecture q={methode} quoi="Lecture de la méthode">{(ms) => <Lecture q={ops} quoi="Lecture des états">{() => {
        const vus = ms.filter(garde), phases = [...new Set(vus.map((m) => m.phase))]
        if (!vus.length) return <p className="absent">Aucun module ne correspond à cette recherche{etat ? ` avec l'état « ${libelle(etat)} »` : ''}. <button type="button" className="lien" onClick={() => { chercher(''); changer({}, { replace: true }) }}>Tout afficher</button></p>
        return phases.map((p) => {
          const de = vus.filter((m) => m.phase === p), ouverte = mots.length > 0 || etat !== '' || !fermees.includes(p)
          return (
            <section key={p} className="phase">
              <h2><button type="button" className="depliant" aria-expanded={ouverte} onClick={() => fermer((f) => (f.includes(p) ? f.filter((x) => x !== p) : [...f, p]))}><Icone nom={ouverte ? 'bas' : 'chevron'} taille={13} /><span className="num">{p}</span>{de[0].nom_phase}</button><span className="secondaire">{de[0].question_phase}</span></h2>
              {ouverte && <ul className="modules">{de.map((m) => {
                const o = par.get(m.id) ?? [], deplie = ouverts.includes(m.id)
                return (
                  <li key={m.id}>
                    <div className="ligne-module">
                      <button type="button" className="icone-seule" aria-expanded={deplie} aria-label={`Opérations de ${m.id}`} onClick={() => ouvrir((l) => (l.includes(m.id) ? l.filter((x) => x !== m.id) : [...l, m.id]))}><Icone nom={deplie ? 'bas' : 'chevron'} taille={12} /></button>
                      <Link to={lien(`/methode/${m.id}`)}><span className="num">{m.id}</span>{m.titre}</Link>
                      <span className="secondaire livrable">{m.livrable}</span>
                      {o.some((x) => x.disponible) ? <Cinq ops={o} /> : <Etat etat="indisponible" texte="Pas encore disponible" />}
                    </div>
                    {deplie && <div className="detail-module"><p><strong>Entrées utiles.</strong> {m.entrees}</p><ol>{m.operations.map((d, i) => <li key={d.id}><Link to={lien(`/methode/${m.id}?op=${i + 1}`)} className="num">{d.id}</Link><span>{d.consigne}{o[i]?.motif && <span className="motif"><Texte t={o[i].motif} /></span>}</span>{d.disponible ? <Etat etat={o[i]?.etat ?? 'a_traiter'} /> : <Etat etat="indisponible" texte="Non disponible" />}</li>)}</ol><p><strong>Livrable.</strong> {m.sortie}</p></div>}
                  </li>)
              })}</ul>}
            </section>)
        })
      }}</Lecture>}</Lecture>
      {!etat && (exts.data ?? []).some((x) => x.operations.length) && <section className="phase"><h2>Extensions transversales<span className="secondaire">En plus des 52 modules, sans compter parmi eux</span></h2><ul className="modules">{exts.data!.filter((x) => x.operations.length && mots.every((t) => reduire(`${x.id} ${x.titre} ${x.operations.map((o) => o.consigne).join(' ')}`).includes(t))).map((x) => (
        <li key={x.id}><div className="ligne-module"><span /><Link to={lien(`/methode/${x.id}`)}><span className="num">{x.id}</span>{x.titre}</Link><span className="secondaire livrable">{suivi.data?.actives[x.id] === false ? 'Désactivée dans ce dossier' : ''}</span>{x.operations.some((o) => o.disponible) ? <Cinq ops={par.get(x.id) ?? []} /> : <Etat etat="indisponible" texte="Pas encore disponible" />}</div></li>))}</ul></section>}
    </div>
  )
}
