import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Proposition } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Etat, Lecture, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Donnees } from '../composants/Donnees'
import { Icone } from '../composants/Icone'
import { Formulaire } from '../formulaire/Formulaire'
import { charger, lireSchema, nettoyer, placerErreurs, verifier, type Erreurs, type Saisie } from '../formulaire/schema'
import { libelle } from '../lib/libelles'
import { afficherDate } from '../lib/nombres'
import { useGeste } from '../lib/raccourcis'
import { pluriel } from '../lib/texte'

const ETATS = ['a_examiner', 'invalide', 'approuvee', 'rejetee', 'remplacee', 'perimee']
export function Propositions() {
  const { case_ } = useDossier()
  const [params, changer] = useSearchParams()
  const etat = params.get('etat') ?? 'a_examiner', run = params.get('run') ?? '', role = params.get('role') ?? '', choix = params.get('p')
  const fixer = (k: string, v: string | null) => { const p = new URLSearchParams(params); if (v === null) p.delete(k); else p.set(k, v); if (k !== 'p') p.delete('p'); changer(p, { replace: true }) }
  const q = useLire('GET /cases/{case}/proposals', { chemin: { case: case_ }, requete: { etat: etat || null, run: run || null, role: role || null, limite: 200 } })
  const runs = useLire('GET /cases/{case}/runs', { chemin: { case: case_ } })
  const l = q.data?.elements ?? [], i = Math.max(0, l.findIndex((p) => p.code === choix)), p = l[i]
  useGeste('passage-suivant', l.length ? () => l[i + 1] && fixer('p', l[i + 1].code) : undefined); useGeste('passage-precedent', l.length ? () => l[i - 1] && fixer('p', l[i - 1].code) : undefined)
  return (
    <>
      <div className="barre-filtres">
        <label>État <select value={etat} onChange={(e) => fixer('etat', e.target.value)}><option value="">Tous</option>{ETATS.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select></label>
        <label>Exécution <select value={run} onChange={(e) => fixer('run', e.target.value || null)}><option value="">Toutes</option>{(runs.data ?? []).map((r) => <option key={r.code}>{r.code}</option>)}</select></label>
        <label>Rôle <select value={role} onChange={(e) => fixer('role', e.target.value || null)}><option value="">Tous</option>{Array.from({ length: 16 }, (_, k) => `R${String(k + 1).padStart(2, '0')}`).map((r) => <option key={r}>{r}</option>)}</select></label>
        <span className="secondaire" role="status">{pluriel(q.data?.total ?? 0, 'proposition')}</span>
      </div>
      <Lecture q={q} quoi="Lecture des propositions">{() => !p ? <Vide titre="Aucune proposition ici">{etat === 'a_examiner' ? 'Rien n’attend votre décision. Les dépôts des agents apparaissent ici dès qu’ils sont contrôlés.' : 'Aucune proposition ne correspond à ces filtres.'}</Vide> : (
        <div className="liste-detail">
          <ul className="liste-choix" aria-label="Propositions">{l.map((x) => <li key={x.code}><button type="button" aria-pressed={x === p} onClick={() => fixer('p', x.code)}><strong>{x.code}</strong><span>{x.operation}{x.role ? `, ${x.role}` : ''}</span>{etat !== 'a_examiner' && <Etat etat={x.etat} />}{x.perime && <Etat etat="a_reexaminer" texte="Entrées changées" />}<span className="apercu-ligne">{x.enonce}</span></button></li>)}</ul>
          <Detail key={p.code} code={p.code} />
        </div>)}</Lecture>
    </>
  )
}

function Detail({ code }: { code: string }) {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/proposals/{proposal}', { chemin: { case: case_, proposal: code } })
  return <Lecture q={q} quoi={`Ouverture de ${code}`}>{(p) => <Arbitrage p={p} />}</Lecture>
}

function Arbitrage({ p }: { p: Proposition }) {
  const { case_, peut } = useDossier()
  const { ouvrir } = usePreuve()
  const annoncer = useAnnoncer()
  const [mode, passer] = useState<'rejeter' | 'corriger' | 'garder_desaccord' | null>(null)
  const [motif, poserMotif] = useState('')
  const [avec, poserAvec] = useState(p.desaccord_avec ?? '')
  const ms = useLire('GET /methode', {}, { staleTime: Infinity })
  const schema = ms.data?.find((m) => m.id === p.module)?.operations.find((o) => o.id === p.operation)?.schema
  const racine = useMemo(() => (schema ? lireSchema(schema) : null), [schema])
  const [v, poser] = useState<Saisie | null>(null)
  const [locales, signaler] = useState<Erreurs>({})
  const e = useEcrire(case_, (x: { decision: 'approuver' | 'rejeter' | 'corriger' | 'garder_desaccord'; entree?: Record<string, unknown> }, cle) => appeler('POST /cases/{case}/proposals/{proposal}/review', { chemin: { case: case_, proposal: p.code }, corps: { decision: x.decision, motif: motif.trim(), entree: x.entree ?? null, avec: avec || null }, cle }), (r, x) => {
    annoncer(`${p.code} : ${{ approuver: 'approuvée', rejeter: 'rejetée', corriger: 'corrigée puis enregistrée', garder_desaccord: 'désaccord conservé' }[x.decision]}.${r.fiche ? ` Fiche ${r.fiche.code}.` : ''}`)
    if (r.fiche) ouvrir(r.fiche.code)
  })
  const ouverte = p.etat === 'a_examiner', voisines = useLire('GET /cases/{case}/proposals', { chemin: { case: case_ }, requete: { operation: p.operation, limite: 200 } }, { enabled: mode === 'garder_desaccord' })
  const corriger = () => { if (!racine || v === null) return; const x = verifier(racine, v); signaler(x); if (!Object.keys(x).length) e.mutate({ decision: 'corriger', entree: nettoyer(racine, v) as Record<string, unknown> }) }
  const serveur = racine && v ? placerErreurs((e.error?.details.champs as never) ?? [], racine, v) : {}
  return (
    <article className="proposition">
      <header><h2>{p.code}</h2><Ref r={p.operation} /><Etat etat={p.etat} />{p.simulation && <Etat etat="simulation" texte="Simulation" ton="revoir" />}{p.exploratoire && <Etat etat="exploratoire" texte="Exploratoire" ton="revoir" />}<span className="secondaire">{[p.role, p.run, p.tache].filter(Boolean).join(', ')}, {afficherDate(p.cree_le)}</span></header>
      <p className="enonce">{p.enonce}</p><p className="secondaire">{libelle(p.nature)}</p>
      {p.perime && <p className="bandeau ton-revoir"><Icone nom="revoir" />Les entrées ont changé depuis cette lecture : {(p.changements ?? []).map(String).join(' ') || 'une pièce du lot a été révisée.'} Une approbation sera refusée.</p>}
      {p.suite_de && <p className="bandeau ton-info"><Icone nom="info" />Cette proposition continue la fiche de {p.suite_de}. Décidez d'abord de {p.suite_de}.</p>}
      {(p.erreurs ?? []).length > 0 && p.etat === 'invalide' && <div className="bandeau ton-ecart"><Icone nom="ecart" /><ul>{p.erreurs!.map((x, i) => <li key={i}>{typeof x === 'string' ? x : JSON.stringify(x)}</li>)}</ul></div>}
      <section><h3>Passages cités</h3>{p.citations.length ? <p className="suite-refs">{p.citations.map((c) => <Ref key={c} r={c} />)}</p> : <p className="absent">Aucun passage cité.</p>}</section>
      {p.contrepoint && <section><h3>Contrepoint</h3><p><Texte t={p.contrepoint} /></p></section>}
      {(p.hypotheses ?? []).length > 0 && <section><h3>Ce qu'elle suppose</h3><ul>{p.hypotheses!.map((h) => <li key={h}><Texte t={h} /></li>)}</ul></section>}
      {p.prochaine_verification && <section><h3>Prochaine vérification</h3><p><Texte t={p.prochaine_verification} /></p></section>}
      {p.details_calculs && Object.keys(p.details_calculs).length > 0 && <section><h3>Calculs joints</h3><Donnees d={p.details_calculs} /></section>}
      {p.entree && mode !== 'corriger' && <section><h3>Ce qui serait enregistré</h3>{Object.keys(p.entree).length ? <Donnees d={p.entree} /> : <p className="absent">Aucune saisie : le serveur calcule à partir des pièces du lot.</p>}</section>}
      {p.resultat && <p>Fiche produite : <Ref r={p.resultat.fiche} /></p>}
      {p.revue && <p className="secondaire">Décidée le {afficherDate(String(p.revue.le))}. {String(p.revue.motif ?? '')}</p>}
      {mode === 'corriger' && racine && v !== null && <section className="corps-operation"><h3>Corriger avant d'enregistrer</h3><Formulaire racine={racine} valeur={v} changer={(f) => { signaler({}); poser(f) }} erreurs={{ ...serveur, ...locales }} /></section>}
      {mode === 'garder_desaccord' && <Champ titre="En désaccord avec" requis>{(x) => <select {...x} value={avec} onChange={(y) => poserAvec(y.target.value)}><option value="">Choisir une autre proposition</option>{(voisines.data?.elements ?? []).filter((y) => y.code !== p.code).map((y) => <option key={y.code} value={y.code}>{y.code} · {y.enonce.slice(0, 80)}</option>)}</select>}</Champ>}
      {mode && <Champ titre="Motif de la décision" requis>{(x) => <textarea {...x} rows={2} autoFocus={mode !== 'corriger'} value={motif} onChange={(y) => poserMotif(y.target.value)} />}</Champ>}
      {e.error && <VueErreur erreur={e.error} champs={Object.keys(serveur).length === 0} />}
      {ouverte && (peut('revoir') ? (
        <div className="actions gauche">{mode === null ? (
          <><Bouton className="principal" enCours={e.isPending} onClick={() => e.mutate({ decision: 'approuver' })}>Approuver</Bouton>
            {peut('ecrire') && racine && p.entree && <button type="button" onClick={() => { poser(charger(racine, p.entree)); passer('corriger') }}>Corriger</button>}
            <button type="button" onClick={() => passer('rejeter')}>Rejeter</button><button type="button" onClick={() => passer('garder_desaccord')}>Garder le désaccord</button></>
        ) : (
          <><Bouton className={mode === 'rejeter' ? 'principal danger' : 'principal'} enCours={e.isPending} disabled={motif.trim().length < 3 || (mode === 'garder_desaccord' && !avec)} onClick={() => (mode === 'corriger' ? corriger() : e.mutate({ decision: mode }))}>{{ rejeter: 'Rejeter', corriger: 'Enregistrer la version corrigée', garder_desaccord: 'Conserver les deux' }[mode]}</Bouton>
            <button type="button" onClick={() => { passer(null); e.reset() }}>Revenir</button></>)}</div>
      ) : <p className="absent">Votre rôle ne permet pas d'arbitrer les propositions.</p>)}
    </article>
  )
}
