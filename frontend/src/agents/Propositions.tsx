import { useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { appeler } from '../api/client'
import type { GroupePropositions, Proposition, Rubrique } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Etat, Lecture, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Donnees } from '../composants/Donnees'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { Formulaire } from '../formulaire/Formulaire'
import { charger, lireSchema, nettoyer, placerErreurs, verifier, type Erreurs, type Saisie } from '../formulaire/schema'
import { libelle, libelleCle, libelleMin } from '../lib/libelles'
import { afficherDate } from '../lib/nombres'
import { useGeste } from '../lib/raccourcis'
import { pluriel } from '../lib/texte'
import { Passages } from './Passages'
import { ZoneDeRef } from '../images/ZoneSurImage'

const ETATS = ['a_examiner', 'invalide', 'approuvee', 'rejetee', 'remplacee', 'perimee']
const PAGE = 20
const RUBRIQUES: [Rubrique, string][] = [['conclusions', 'Conclusions et hypothèses'], ['ecarts', 'Écarts et contradictions'], ['analyses', 'Autres analyses'], ['releves', 'Relevés']]

/** File de relecture : ce qui porte une conclusion d'abord, une fiche à la fois, le texte de la pièce à côté de ce qu'on en a tiré. */
export function Propositions() {
  const { case_, peut } = useDossier()
  const [params, changer] = useSearchParams()
  const etat = params.get('etat') ?? 'a_examiner', run = params.get('run') ?? '', role = params.get('role') ?? '', choix = params.get('p')
  const rubrique = params.get('rubrique') as Rubrique | null, depuis = Number(params.get('depuis')) || 0
  const poser = (x: Record<string, string | null>) => { const p = new URLSearchParams(params); for (const [k, v] of Object.entries(x)) if (v === null) p.delete(k); else p.set(k, v); changer(p, { replace: true }) }
  const filtrer = (k: string, v: string | null) => poser({ [k]: v, p: null, rubrique: null, depuis: null })
  // Une adresse qui nomme une proposition sans dire sa page : le serveur la retrouve.
  const q = useLire('GET /cases/{case}/proposals/groupes', { chemin: { case: case_ }, requete: { etat: etat || 'tous', run: run || null, role: role || null, rubrique, depuis, limite: PAGE, autour: choix && !rubrique ? choix : null } }, { placeholderData: (x) => x })
  const runs = useLire('GET /cases/{case}/runs', { chemin: { case: case_ } })
  const d = q.data, gs = d?.groupes ?? [], trouve = gs.findIndex((g) => g.propositions.some((p) => p.code === choix)), i = trouve >= 0 || d?.rubrique === 'releves' ? trouve : 0   // les relevés se parcourent repliés
  const haut = useRef<HTMLDivElement>(null)
  const ouvrir = (code: string) => d && poser({ p: code, rubrique: d.rubrique, depuis: String(d.depuis) })
  const tourner = (n: number) => { if (!d) return; poser({ p: null, rubrique: d.rubrique, depuis: String(n) }); haut.current?.scrollIntoView() }
  useGeste('passage-suivant', gs[i + 1] ? () => ouvrir(gs[i + 1].propositions[0].code) : undefined); useGeste('passage-precedent', gs[i - 1] ? () => ouvrir(gs[i - 1].propositions[0].code) : undefined)
  /** Une proposition décidée quitte la liste : on passe à la suivante de la fiche, puis à la fiche suivante. */
  const decidees = (codes: string[]) => {
    if (etat !== 'a_examiner') return
    const k = gs.findIndex((g) => g.propositions.some((p) => codes.includes(p.code))), reste = [...(gs[k]?.propositions ?? []), ...(gs[k + 1] ?? gs[k - 1])?.propositions ?? []].find((p) => !codes.includes(p.code))
    if (reste) ouvrir(reste.code)
  }
  const [choisis, choisir] = useState<ReadonlySet<string>>(new Set())
  const possibles = peut('revoir') ? gs.filter((g) => g.acceptables.length) : [], pris = possibles.filter((g) => g.acceptables.every((c) => choisis.has(c)))
  const cocher = (l: GroupePropositions[], oui: boolean) => choisir((a) => { const n = new Set(a); for (const g of l) for (const c of g.acceptables) if (oui) n.add(c); else n.delete(c); return n })
  const [lot, demander] = useState<string[] | null>(null)
  const filtres = [etat ? libelle(etat).toLowerCase() : 'tous les états', run || 'toutes les études', role && `rôle ${role}`].filter(Boolean).join(', ')
  return (
    <div className="relecture" ref={haut}>
      <details className="filtres"><summary>Afficher : {filtres}</summary><div className="barre-filtres">
        <label>État <select value={etat} onChange={(e) => filtrer('etat', e.target.value)}><option value="">Tous</option>{ETATS.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select></label>
        <label>Étude <select value={run} onChange={(e) => filtrer('run', e.target.value || null)}><option value="">Toutes</option>{(runs.data ?? []).map((r) => <option key={r.code}>{r.code}</option>)}</select></label>
        <label>Rôle <select value={role} onChange={(e) => filtrer('role', e.target.value || null)}><option value="">Tous</option>{Array.from({ length: 16 }, (_, k) => `R${String(k + 1).padStart(2, '0')}`).map((r) => <option key={r}>{r}</option>)}</select></label></div></details>
      <Lecture q={q} quoi="Lecture des propositions">{(d) => Object.values(d.rubriques).every((n) => !n) ? <Vide titre="Aucune proposition ici">{etat === 'a_examiner' ? 'Rien n’attend votre décision. Les dépôts des agents apparaissent ici dès qu’ils sont contrôlés.' : 'Aucune proposition ne correspond à ces filtres.'}</Vide> : (
        <>
          <div className="rubriques" role="group" aria-label="Ce qu'il y a à lire, dans l'ordre conseillé">{RUBRIQUES.map(([k, nom]) => <button type="button" key={k} aria-pressed={d.rubrique === k} disabled={!d.rubriques[k]} onClick={() => poser({ rubrique: k, depuis: null, p: null })}>{nom}<span className="compte">{d.rubriques[k]}</span></button>)}</div>
          {possibles.length > 0 && <div className="barre-releves">
            <p>Comparez chaque relevé à son passage. Ceux qui sont justes s'acceptent ensemble.</p>
            <label className="coche"><input type="checkbox" checked={pris.length === possibles.length} onChange={(e) => cocher(possibles, e.target.checked)} />Tout cocher sur cette page</label>
            <button type="button" className="principal" disabled={!pris.length} onClick={() => demander(pris.flatMap((g) => g.acceptables))}>Accepter les fiches cochées ({pris.length})</button></div>}
          <ul className="fiches-a-lire">{gs.map((g, k) => {
            const cle = g.propositions[0].code, avant = gs[k - 1]?.piece?.code, l = g.propositions, reste = !g.acceptables.length && (k === 0 || gs[k - 1].acceptables.length > 0)
            return <li key={cle}>
              {d.rubrique === 'releves' && reste && <p className="tete-reste">À décider une par une</p>}
              {d.rubrique === 'releves' && (k === 0 || reste || avant !== g.piece?.code) && <h2 className="tete-piece">{g.piece ? <><Ref r={g.piece.code} /> {g.piece.titre}</> : 'Sans passage cité'}</h2>}
              <Fiche g={g} ouverte={k === i} ouvrir={() => ouvrir(cle)} decidees={decidees} voir={(c) => poser({ p: c, rubrique: null, depuis: null })}
                coche={possibles.includes(g) ? { oui: pris.includes(g), changer: (x) => cocher([g], x) } : null} accepter={possibles.includes(g) && l.length > 1 ? () => demander(g.acceptables) : undefined} />
            </li>
          })}</ul>
          {d.total > PAGE && <nav className="pages" aria-label="Pages"><button type="button" disabled={!d.depuis} onClick={() => tourner(Math.max(0, d.depuis - PAGE))}>Page précédente</button><span role="status">Fiches {d.depuis + 1} à {d.depuis + gs.length} sur {d.total}</span><button type="button" disabled={d.depuis + PAGE >= d.total} onClick={() => tourner(d.depuis + PAGE)}>Page suivante</button></nav>}
        </>)}</Lecture>
      {lot && <AccepterLot codes={lot} fermer={() => demander(null)} fait={() => poser({ p: null })} />}
    </div>
  )
}

/** « P012 à P016 » quand les numéros se suivent. */
const etendue = (l: Proposition[]) => (l.length === 1 ? l[0].code : Number(l.at(-1)!.code.slice(1)) - Number(l[0].code.slice(1)) === l.length - 1 ? `${l[0].code} à ${l.at(-1)!.code}` : l.map((p) => p.code).join(', '))

/** Ce qui serait enregistré, en une ligne : « Nature : observation ; Certitude : ferme ». */
function Enregistre({ v, sauf }: { v: Record<string, unknown>; sauf: string[] }) {
  const lire = (x: unknown, k: string): string[] => (x === null || x === '' || k === 'rang' ? [] : Array.isArray(x) ? x.flatMap((y) => lire(y, k)) : typeof x === 'object' ? Object.entries(x).flatMap(([c, y]) => lire(y, c)) : sauf.includes(String(x)) ? [] : [`${libelleCle(k)} : ${typeof x === 'string' && /^[a-z]+(_[a-z]+)*$/.test(x) ? libelleMin(x) : String(x)}`])
  const l = lire(v, '')
  return l.length ? <span className="secondaire enregistre">{l.join(' ; ')}</span> : null
}

function Fiche({ g, ouverte, ouvrir, decidees, voir, coche, accepter }: { g: GroupePropositions; ouverte: boolean; ouvrir: () => void; decidees: (c: string[]) => void; voir: (c: string) => void; coche: { oui: boolean; changer: (x: boolean) => void } | null; accepter?: () => void }) {
  const l = g.propositions
  return (
    <section className={ouverte ? 'fiche-a-lire ouverte' : 'fiche-a-lire'} aria-label={etendue(l)}>
      <header>
        {coche && <input type="checkbox" checked={coche.oui} onChange={(e) => coche.changer(e.target.checked)} aria-label={`Cocher ${etendue(g.propositions.filter((p) => g.acceptables.includes(p.code)))}`} />}
        <strong>{g.titre}</strong><span className="secondaire">{etendue(l)}</span>{l.some((p) => p.perime) && <Etat etat="a_reexaminer" texte="Entrées changées" />}{l.some((p) => p.reconnaissance) && <Etat etat="reconnaissance" texte="Affaire peut-être reconnue" ton="revoir" />}
        {!ouverte && <button type="button" onClick={ouvrir}>Examiner</button>}
      </header>
      <div className="face-a-face">
        <Passages l={g.passages} />
        {!ouverte ? <ol className="enonces">{l.map((p) => <li key={p.code}><Texte t={p.enonce} />{p.entree && <Enregistre v={p.entree} sauf={[p.enonce, ...g.passages.map((x) => x.ref)]} />}{p.etat !== 'a_examiner' && <> <Etat etat={p.etat} /></>}</li>)}</ol> : (
          <div className="propositions">
            {accepter && <div className="actions gauche"><button type="button" className="principal" onClick={accepter}>Accepter {g.acceptables.length > 1 ? `ces ${g.acceptables.length} relevés` : 'ce relevé'}</button></div>}
            {l.map((p) => <Detail key={p.code} code={p.code} decidee={() => decidees([p.code])} voir={voir} />)}
          </div>)}
      </div>
    </section>
  )
}

function AccepterLot({ codes, fermer, fait }: { codes: string[]; fermer: () => void; fait: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const e = useEcrire(case_, (_: null, cle) => appeler('POST /cases/{case}/proposals/acceptation', { chemin: { case: case_ }, corps: { codes }, cle }), (r) => {
    annoncer(`${pluriel(r.acceptees.length, 'relevé accepté', 'relevés acceptés')}.`)
    fait()
    if (!r.non_acceptees.length && !r.acceptees.some((x) => x.alertes.length)) fermer()
  })
  const r = e.data, alertes = (r?.acceptees ?? []).flatMap((x) => x.alertes.map((a) => ({ ...x, a })))
  if (r) return (
    <Modale titre={`${pluriel(r.acceptees.length, 'relevé accepté', 'relevés acceptés')}`} fermer={fermer}>
      {r.non_acceptees.length > 0 && <section><h3>Ce qui n'a pas été accepté</h3><p className="secondaire">Ces relevés restent dans la liste.</p><ul className="resultat-lot">{r.non_acceptees.map((x) => <li key={x.proposition}><strong>{x.proposition}</strong> : <Texte t={x.motif} /></li>)}</ul></section>}
      {alertes.length > 0 && <section><h3>Accepté, mais à vérifier</h3><ul className="resultat-lot">{alertes.map((x, i) => <li key={i}><strong>{x.proposition}</strong> (<Ref r={x.fiche} />) : <Texte t={x.a} /></li>)}</ul></section>}
      <footer className="actions"><button type="button" className="principal" onClick={fermer}>Fermer</button></footer>
    </Modale>)
  return (
    <Confirmation titre={`Accepter ${pluriel(codes.length, 'relevé')}`} action="Accepter" coche="J'ai comparé ces relevés à leurs passages." fermer={fermer} confirmer={() => e.mutate(null)} enCours={e.isPending} erreur={e.error}>
      <p>Ils entreront au dossier à votre nom, chacun avec sa propre trace.</p><p className="secondaire">Les hypothèses, les écarts, les conclusions et les rattachements se décident toujours un par un.</p>
    </Confirmation>)
}

function Detail({ code, decidee, voir }: { code: string; decidee: () => void; voir: (c: string) => void }) {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/proposals/{proposal}', { chemin: { case: case_, proposal: code } })
  return <Lecture q={q} quoi={`Ouverture de ${code}`}>{(p) => <Arbitrage p={p} decidee={decidee} voir={voir} />}</Lecture>
}

function Arbitrage({ p, decidee, voir }: { p: Proposition; decidee: () => void; voir: (c: string) => void }) {
  const { case_, peut } = useDossier()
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
    decidee()
  })
  const ouverte = p.etat === 'a_examiner', attend = p.attend ?? [], voisines = useLire('GET /cases/{case}/proposals', { chemin: { case: case_ }, requete: { operation: p.operation, limite: 500 } }, { enabled: mode === 'garder_desaccord' })
  const corriger = () => { if (!racine || v === null) return; const x = verifier(racine, v); signaler(x); if (!Object.keys(x).length) e.mutate({ decision: 'corriger', entree: nettoyer(racine, v) as Record<string, unknown> }) }
  const serveur = racine && v ? placerErreurs((e.error?.details.champs as never) ?? [], racine, v) : {}
  return (
    <article className="proposition">
      <header><h3>{p.code}</h3><Ref r={p.operation} /><Etat etat={p.etat} />{p.simulation && <Etat etat="simulation" texte="Simulation" ton="revoir" />}{p.exploratoire && <Etat etat="exploratoire" texte="Exploratoire" ton="revoir" />}<span className="secondaire">{[p.role, p.run, p.tache].filter(Boolean).join(', ')}, {afficherDate(p.cree_le)}</span></header>
      <p className="enonce">{p.enonce}</p><p className="secondaire">{libelle(p.nature)}</p>
      {p.perime && <p className="bandeau ton-revoir"><Icone nom="revoir" />Les entrées ont changé depuis cette lecture : {(p.changements ?? []).map(String).join(' ') || 'une pièce du lot a été révisée.'} Une approbation sera refusée.</p>}
      {p.reconnaissance && <div className="bandeau ton-revoir"><Icone nom="revoir" /><span>{p.reconnaissance.directe ? "L'agent pense reconnaître l'affaire." : "S'appuie sur une lecture où l'agent pensait reconnaître l'affaire."} Il a pu compléter avec ce qu'il sait d'ailleurs : comparez mot à mot.{p.reconnaissance.passages.length > 0 && <> <span className="suite-refs">{p.reconnaissance.passages.map((r) => <Ref key={r} r={r} />)}</span></>}</span></div>}
      {ouverte && attend.length > 0 && <p className="bandeau ton-info"><Icone nom="info" /><span>Elle s'appuie sur {attend.map((c, i) => <span key={c}>{i > 0 && ', '}<button type="button" className="lien" onClick={() => voir(c)}>{c}</button></span>)}, à décider d'abord.</span></p>}
      {(p.erreurs ?? []).length > 0 && p.etat === 'invalide' && <div className="bandeau ton-ecart"><Icone nom="ecart" /><ul>{p.erreurs!.map((x, i) => <li key={i}>{typeof x === 'string' ? x : JSON.stringify(x)}</li>)}</ul></div>}
      <section><h4>Passages cités</h4>{p.citations.length ? <p className="suite-refs">{p.citations.map((c) => <Ref key={c} r={c} />)}</p> : <p className="absent">Aucun passage cité.</p>}{p.citations.filter((c) => c.includes('#')).map((c) => <ZoneDeRef key={c} r={c} />)}</section>
      {p.contrepoint && <section><h4>Contrepoint</h4><p><Texte t={p.contrepoint} /></p></section>}
      {(p.hypotheses ?? []).length > 0 && <section><h4>Ce qu'elle suppose</h4><ul>{p.hypotheses!.map((h) => <li key={h}><Texte t={h} /></li>)}</ul></section>}
      {p.prochaine_verification && <section><h4>Prochaine vérification</h4><p><Texte t={p.prochaine_verification} /></p></section>}
      {p.details_calculs && Object.keys(p.details_calculs).length > 0 && <section><h4>Calculs joints</h4><Donnees d={p.details_calculs} /></section>}
      {p.entree && mode !== 'corriger' && <section><h4>Ce qui serait enregistré</h4>{Object.keys(p.entree).length ? <Donnees d={p.entree} /> : <p className="absent">Aucune saisie : le serveur calcule à partir des pièces du lot.</p>}</section>}
      {p.resultat && <p>Fiche produite : <Ref r={p.resultat.fiche} /></p>}
      {p.revue && <p className="secondaire">Décidée le {afficherDate(String(p.revue.le))}. {String(p.revue.motif ?? '')}</p>}
      {mode === 'corriger' && racine && v !== null && <section className="corps-operation"><h4>Corriger avant d'enregistrer</h4><Formulaire racine={racine} valeur={v} changer={(f) => { signaler({}); poser(f) }} erreurs={{ ...serveur, ...locales }} /></section>}
      {mode === 'garder_desaccord' && <Champ titre="En désaccord avec" requis>{(x) => <select {...x} value={avec} onChange={(y) => poserAvec(y.target.value)}><option value="">Choisir une autre proposition</option>{(voisines.data?.elements ?? []).filter((y) => y.code !== p.code).map((y) => <option key={y.code} value={y.code}>{y.code} · {y.enonce.slice(0, 80)}</option>)}</select>}</Champ>}
      {mode && <Champ titre="Motif de la décision" requis>{(x) => <textarea {...x} rows={2} autoFocus={mode !== 'corriger'} value={motif} onChange={(y) => poserMotif(y.target.value)} />}</Champ>}
      {e.error && <VueErreur erreur={e.error} champs={Object.keys(serveur).length === 0} />}
      {ouverte && (peut('revoir') ? (
        <div className="actions gauche">{mode === null ? (
          <>{!attend.length && <Bouton className="principal" enCours={e.isPending} onClick={() => e.mutate({ decision: 'approuver' })}>Approuver</Bouton>}
            {!attend.length && peut('ecrire') && racine && p.entree && <button type="button" onClick={() => { poser(charger(racine, p.entree)); passer('corriger') }}>Corriger</button>}
            <button type="button" onClick={() => passer('rejeter')}>Rejeter</button>{!attend.length && <button type="button" onClick={() => passer('garder_desaccord')}>Garder le désaccord</button>}</>
        ) : (
          <><Bouton className={mode === 'rejeter' ? 'principal danger' : 'principal'} enCours={e.isPending} disabled={motif.trim().length < 3 || (mode === 'garder_desaccord' && !avec)} onClick={() => (mode === 'corriger' ? corriger() : e.mutate({ decision: mode }))}>{{ rejeter: 'Rejeter', corriger: 'Enregistrer la version corrigée', garder_desaccord: 'Conserver les deux' }[mode]}</Bouton>
            <button type="button" onClick={() => { passer(null); e.reset() }}>Revenir</button></>)}</div>
      ) : <p className="absent">Votre rôle ne permet pas d'arbitrer les propositions.</p>)}
    </article>
  )
}
