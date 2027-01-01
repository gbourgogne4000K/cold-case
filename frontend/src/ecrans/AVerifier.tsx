import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Piste } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Etat, EtiquetteIA, Lecture, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Modale } from '../composants/Modale'
import { useMemoire } from '../lib/memoire'
import { afficherDate } from '../lib/nombres'
import { pluriel } from '../lib/texte'
import { PageTitre } from './commun'

const ETATS: Record<string, string> = { a_verifier: 'À vérifier', a_revoir: 'À revoir', retenue: 'Retenue', en_attente: 'En attente', rejetee: 'Rejetée', close: 'Close' }
const NOUVEAUTE: Record<string, string> = { nouveau_depuis_la_decision: 'Nouveau depuis la décision', partiellement_traite: 'Partiellement traité', deja_traite: 'Déjà traité', traitement_anterieur_inconnu: 'Traitement antérieur inconnu' }
const ACCES: Record<string, string> = { dans_le_dossier: 'Pièces présentes', a_demander: 'À demander' }
const GESTES: Record<string, string> = { retenir: 'Retenir', mettre_en_attente: 'Mettre en attente', rejeter: 'Rejeter', clore: 'Clore', rouvrir: 'Rouvrir' }
const permis = (etat: string) => (etat === 'rejetee' || etat === 'close' ? ['rouvrir'] : etat === 'en_attente' ? ['rouvrir', 'rejeter', 'clore'] : etat === 'a_revoir' ? ['clore', 'retenir', 'rouvrir', 'rejeter'] : etat === 'retenue' ? ['clore', 'mettre_en_attente', 'rejeter'] : ['retenir', 'mettre_en_attente', 'rejeter'])

/** Liste commune des vérifications proposées par les modules et les extensions. Une piste n'est pas une accusation. */
export function AVerifier() {
  const { case_, lien } = useDossier()
  const [params, changer] = useSearchParams()
  const [libres, retenir] = useMemoire<Record<string, string>>(`pistes:${case_}`, {})   // texte saisi : jamais dans l'adresse
  const libre = (k: string) => k === 'acte' || k === 'periode'
  const f = (k: string) => (libre(k) ? libres[k] : params.get(k)) ?? ''
  const poser = (k: string, v: string) => { if (libre(k)) { retenir((a) => ({ ...a, [k]: v })); return } const p = new URLSearchParams(params); if (v) p.set(k, v); else p.delete(k); changer(p, { replace: true }) }
  const filtres = Object.fromEntries(['etat', 'nouveaute', 'accessibilite', 'source', 'acte', 'periode', 'objection'].filter((k) => f(k)).map((k) => [k, f(k)]))
  const q = useLire('GET /cases/{case}/pistes', { chemin: { case: case_ }, requete: filtres }, { placeholderData: (a) => a })
  return (
    <div className="page">
      <PageTitre titre="Pistes à vérifier">Des vérifications documentaires qui peuvent changer une décision. Une piste ne met personne en cause, et rien ne part d'ici.</PageTitre>
      <Lecture q={q} quoi="Lecture des pistes">{(d) => (
        <>
          <section><h2>À regarder d'abord</h2>
            {d.prioritaires.length ? <ol className="pistes">{d.prioritaires.map((p) => <FichePiste key={p.code} p={p} ouverte />)}</ol>
              : <p className="absent">{d.total ? 'Aucune piste ne remplit aujourd’hui les conditions : élément nouveau ou non traité, et deux issues qui conduisent à des décisions différentes.' : 'Aucune piste.'}</p>}
          </section>
          {d.urgences_de_conservation.length > 0 && <section><h2>À préserver, séparément</h2><ul className="motifs">{d.urgences_de_conservation.map((u) => <li key={u.code}><Ref r={u.code} /><span>{u.urgence}<span className="secondaire">À faire par le responsable habilité, quel que soit l'ordre des vérifications.</span></span></li>)}</ul></section>}
          <section><h2>Toutes les pistes</h2>
            {!d.total ? <Vide titre="Aucune piste ouverte" action={<Link className="bouton" to={lien('/methode/X01?fiche=nouvelle')}>Vérifier la réponse à une demande avec X01</Link>}>Les extensions X01 à X05 ouvrent une piste quand une réponse manque, quand une formulation dépasse sa source ou quand une pièce départage des scénarios.</Vide> : (
              <>
                <div className="barre-filtres">
                  <Choix nom="État" v={f('etat')} poser={(v) => poser('etat', v)} choix={ETATS} />
                  <Choix nom="Nouveauté" v={f('nouveaute')} poser={(v) => poser('nouveaute', v)} choix={NOUVEAUTE} />
                  <Choix nom="Accès" v={f('accessibilite')} poser={(v) => poser('accessibilite', v)} choix={ACCES} />
                  <Choix nom="À décharge" v={f('objection')} poser={(v) => poser('objection', v)} choix={{ true: 'Avec élément', false: 'Sans élément' }} />
                  <label>Pièce <input value={f('source')} onChange={(e) => poser('source', e.target.value.toUpperCase())} placeholder="S001" size={6} /></label>
                  <label>Acte <input type="search" value={f('acte')} onChange={(e) => poser('acte', e.target.value)} /></label>
                  <label>Période <input type="search" value={f('periode')} onChange={(e) => poser('periode', e.target.value)} placeholder="2024-05" size={10} /></label>
                  <span className="secondaire" role="status">{pluriel(d.pistes.length, 'piste')} sur {d.total}</span>
                </div>
                {d.pistes.length ? <ul className="pistes">{d.pistes.map((p) => <FichePiste key={p.code} p={p} />)}</ul> : <p className="absent">Aucune piste avec ces filtres. <button type="button" className="lien" onClick={() => changer({}, { replace: true })}>Tout afficher</button></p>}
              </>)}
          </section>
        </>)}</Lecture>
    </div>
  )
}

function Choix({ nom, v, poser, choix }: { nom: string; v: string; poser: (v: string) => void; choix: Record<string, string> }) {
  return <label>{nom} <select value={v} onChange={(e) => poser(e.target.value)}><option value="">Tous</option>{Object.entries(choix).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select></label>
}

const Liste = ({ titre, l }: { titre: string; l: string[] }) => l.length ? <div><h4>{titre}</h4><ul>{l.map((x, i) => <li key={i}><Texte t={x} /></li>)}</ul></div> : null

function FichePiste({ p, ouverte = false }: { p: Piste; ouverte?: boolean }) {
  const { peut } = useDossier()
  const [geste, choisir] = useState<string | null>(null)
  return (
    <li className="test piste">
      <header><Ref r={p.code} /><strong>{p.question}</strong><Etat etat={p.etat} texte={ETATS[p.etat]} ton={p.etat === 'a_revoir' ? 'revoir' : p.etat === 'rejetee' || p.etat === 'close' ? 'neutre' : 'info'} /><Etat etat={p.nouveaute.etat} texte={NOUVEAUTE[p.nouveaute.etat]} ton={p.nouveaute.etat === 'nouveau_depuis_la_decision' ? 'revoir' : 'neutre'} />{p.a_reexaminer && <Etat etat="a_reexaminer" />}<EtiquetteIA ia={p.ia} /></header>
      {p.pourquoi && <p><strong>Pourquoi maintenant.</strong> <Texte t={`${p.pourquoi.join(', ')}.`} /></p>}
      <p><strong>{p.action.libelle}</strong>{p.action.depositaire && <>, auprès de : {p.action.depositaire}</>}. <span className="secondaire">{ACCES[p.accessibilite]}. Coût : {p.action.cout ?? 'inconnu'}. Délai : {p.action.delai ?? 'inconnu'}.</span></p>
      {p.comblee_par.length > 0 && <p className="bandeau ton-revoir">Réponse arrivée : {p.comblee_par.map((r) => <Ref key={r} r={r} />)} La lacune d'origine reste dans les révisions de la piste.</p>}
      <details open={ouverte}><summary>Prémisses, limites et conséquences</summary>
        <div className="issues">
          <div><h4>Prémisses</h4><ul>{p.premisses.map((x) => <li key={x.ref}><Ref r={x.ref} />{x.texte && <> « {x.texte} »</>}</li>)}</ul></div>
          <Liste titre="Documenté" l={p.documente} /><Liste titre="Déduit" l={p.deduit} /><Liste titre="Inconnu" l={p.inconnu} />
        </div>
        <div className="issues">
          <div><h4>Explication ordinaire</h4><p>{p.explication_ordinaire}</p></div>
          <div><h4>À décharge</h4><p>{p.decharge ?? 'Aucun élément relevé.'}</p></div>
          <div><h4>Affaiblirait la piste</h4><p><Texte t={p.affaiblirait} /></p></div>
        </div>
        <div className="issues">
          <div><h4>Si favorable</h4><p><Texte t={p.consequences.favorable} /></p></div><div><h4>Si défavorable</h4><p><Texte t={p.consequences.defavorable} /></p></div>
          <div><h4>Si inexploitable</h4><p><Texte t={p.consequences.inexploitable} /></p></div><div><h4>Resterait inconnu</h4><p>{p.consequences.reste_indetermine}</p></div>
        </div>
        <p className="secondaire">{p.nouveaute.motif} {p.decision_anterieure && <>Décision à relire : <Ref r={p.decision_anterieure} />. </>}{p.hypotheses.length > 0 && <>Hypothèses : {p.hypotheses.map((h) => <Ref key={h} r={h} />)} </>}{p.familles.length > 0 && <>Familles communes : {p.familles.map((h) => <Ref key={h} r={h} />)} </>}</p>
        <p className="secondaire">Origine : {p.origines.map((o, i) => <span key={i}>{i > 0 && ' ; '}<Ref r={o.fiche} /> <Texte t={`${o.module}, ${o.motif}`} /></span>)}</p>
      </details>
      {p.decision && <p className="secondaire">{GESTES[p.decision.decision]} par {p.decision.responsable ?? 'inconnu'}, {afficherDate(p.decision.le)} : {p.decision.motif}{p.decision.reouverture && <>. Rouvrirait : {p.decision.reouverture}</>}</p>}
      <div className="actions gauche">{permis(p.etat).map((g, i) => <button key={g} type="button" className={i === 0 ? 'principal' : ''} disabled={!peut('decider')} title={peut('decider') ? undefined : 'Seul un responsable du dossier peut décider.'} onClick={() => choisir(g)}>{GESTES[g]}</button>)}</div>
      {geste && <DecisionPiste p={p} geste={geste} fermer={() => choisir(null)} />}
    </li>
  )
}

function DecisionPiste({ p, geste, fermer }: { p: Piste; geste: string; fermer: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const [motif, ecrire] = useState('')
  const [condition, poser] = useState('')
  const avec = ['rejeter', 'clore', 'mettre_en_attente'].includes(geste)
  const e = useEcrire(case_, (v: { motif: string; condition: string }, cle) => appeler('POST /cases/{case}/pistes/{code}/decision', { chemin: { case: case_, code: p.code }, corps: { decision: geste as 'retenir', motif: v.motif, reouverture: v.condition || null, rev_base: p.rev }, cle }), () => { annoncer(`${p.code} : décision enregistrée.`); fermer() })
  return (
    <Modale titre={`${GESTES[geste]} ${p.code}`} fermer={fermer}><form onSubmit={(x) => { x.preventDefault(); e.mutate({ motif: motif.trim(), condition: condition.trim() }) }}>
      <p>{p.question}</p>
      <Champ titre="Motif" requis aide="Cinq caractères au moins. Conservé au journal.">{(c) => <textarea {...c} rows={2} value={motif} onChange={(x) => ecrire(x.target.value)} autoFocus />}</Champ>
      {avec && <Champ titre="Ce qui la rouvrirait" requis aide="Sans cette condition, la piste ne peut pas être écartée.">{(c) => <input {...c} value={condition} onChange={(x) => poser(x.target.value)} />}</Champ>}
      {e.error && <VueErreur erreur={e.error} />}
      <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={motif.trim().length < 5 || (avec && !condition.trim())} enCours={e.isPending}>{GESTES[geste]}</Bouton></footer>
    </form></Modale>
  )
}
