import { useEffect, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { appeler } from '../api/client'
import { useEcrire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Lecture, Vide, VueErreur } from '../composants/base'
import { useAnnoncer } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { PageTitre } from '../ecrans/commun'
import { useMemoire } from '../lib/memoire'
import { pluriel } from '../lib/texte'
import { Choix, ChoixLigne, Page, TextePiece } from './commun'
import { CRITERES, GENRES, lisible, nomPiece, refCourte, REPONSES, sansHeure, useVoir, type Critere, type LigneTravail, type Phase, type Reponse3, type Travail } from './modele'

type AFaire = 'juger' | 'issue' | 'arbitrer' | null
/** Ce que cette personne peut encore faire sur un travail. Le serveur vérifie de toute façon. */
export function aFaire(t: LigneTravail): AFaire {
  const phase: Phase = t.revele ? 'issue' : 'aveugle', x = t[phase]
  if (x.avis_rendus < 2 && !x.le_mien && (!t.revele || t.pistes > 0)) return t.revele ? 'issue' : 'juger'
  return x.desaccord && !t.aveugle.le_mien && !t.issue.le_mien ? 'arbitrer' : null
}
const GESTE = { juger: 'Juger', issue: 'Donner l’issue', arbitrer: 'Arbitrer' }

export function AccueilEvaluateur({ id }: { id: string }) {
  const q = useVoir<LigneTravail[]>('GET /evaluations/campagnes/{campagne}/travaux', { campagne: id }, undefined, { refetchInterval: 20_000 })
  return (
    <>
      <section className="etape"><h2>Ce qu'on vous demande</h2><p>Vous lisez le travail de plusieurs personnes sur les mêmes dossiers, sans savoir qui, ni comment. Jugez seul, d'après les pièces. Plus tard, les solutions s'ouvriront et vous direz ce que valait chaque piste.</p></section>
      <Lecture q={q} quoi="Lecture des travaux">{(ts) => {
        const faire = ts.filter((t) => aFaire(t)), reste = ts.length - faire.length
        return (
          <section className="etape"><header><h2>À faire</h2><span>{faire.length ? pluriel(faire.length, 'travail', 'travaux') : ''}</span></header>
            {faire.length === 0 ? <Vide titre="Rien à faire pour l'instant">{ts.length ? 'Les résultats se lisent après la clôture.' : 'Les travaux arrivent quand tous les lecteurs d’un dossier ont terminé.'}</Vide> : (
              <ul className="travaux">{faire.map((t) => <li key={t.code}><span><strong>{t.cas}</strong><span className="secondaire">travail {t.code.slice(0, 4)}, {t.pistes ? pluriel(t.pistes, 'piste') : 'aucune piste proposée'}</span></span><Link className="bouton principal" to={`/evaluations/${id}/travail/${t.code}`}>{GESTE[aFaire(t)!]}</Link></li>)}</ul>)}
            {reste > 0 && faire.length > 0 && <p className="secondaire">{pluriel(reste, 'autre travail n’attend', 'autres travaux n’attendent')} rien de vous.</p>}
          </section>)
      }}</Lecture>
    </>
  )
}

export function EcranTravail() {
  const { campagne: id = '', code = '' } = useParams()
  const q = useVoir<Travail>('GET /evaluations/travaux/{code}', { code }, undefined, { refetchOnWindowFocus: false })
  const liste = useVoir<LigneTravail[]>('GET /evaluations/campagnes/{campagne}/travaux', { campagne: id })
  const annoncer = useAnnoncer(), aller = useNavigate()
  const fini = (m: string) => { annoncer(m); aller(`/evaluations/${id}`) }
  return (
    <Page large><Lecture q={q} quoi="Ouverture du travail">{(t) => {
      const ligne = liste.data?.find((x) => x.code === code), geste = ligne ? aFaire(ligne) : null
      const phase: Phase = t.revele ? 'issue' : 'aveugle', ouverts = t.desaccords[phase] ?? {}
      return (
        <>
          <PageTitre titre={t.cas} fenetre="Évaluation" surtitre={<Link to={`/evaluations/${id}`}>Retour à l'évaluation</Link>}><strong>{t.question}</strong> Les pièces s'arrêtent au {sansHeure(t.date_de_coupure)}.</PageTitre>
          <div className="cote-a-cote"><Pieces t={t} />
            <div className="colonne-pistes">
              {t.scelle && <Solution t={t} />}
              {Object.keys(ouverts).length > 0 && (geste !== 'juger' && geste !== 'issue') ? <Arbitrer t={t} phase={phase} ouverts={ouverts} fini={fini} />
                : geste === 'juger' || geste === 'issue' ? <Avis key={phase} t={t} phase={phase} fini={fini} />
                  : <><ListePistes t={t} />{liste.data && <p className="bandeau ton-info"><Icone nom="info" /><span>Ce travail n'attend rien de vous.</span></p>}</>}
            </div></div>
        </>)
    }}</Lecture></Page>
  )
}

function Pieces({ t }: { t: Travail }) {
  const citees = useMemo(() => t.pistes.flatMap((p) => p.sources.map((s) => refCourte(s.ref))), [t])
  return <section className="colonne-pieces"><h2>Pièces du dossier</h2>{t.pieces.map((p) => <div key={p.code}><h3>{nomPiece(p.code)}</h3><TextePiece p={p} marquees={citees} /></div>)}</section>
}
function Solution({ t }: { t: Travail }) {
  const s = t.scelle!
  return <section className="solution"><h2>Solution</h2><p>{s.corrige.resume}</p>{(s.corrige.verifications_utiles ?? []).length > 0 && <><h4>Ce qu'il fallait vérifier</h4><ul className="puces">{s.corrige.verifications_utiles!.map((v, i) => <li key={i}>{v.point}{v.document ? `, dans : ${v.document}` : ''} ({lisible(v.preuve)})</li>)}</ul></>}{s.corrige.aucune_verification_utile && <p>Aucune vérification utile n'existait.</p>}
    {s.pieces.map((p) => <div key={p.code}><h4>{nomPiece(p.code)}{p.nom ? ` : ${p.nom}` : ''}</h4><TextePiece p={p} marquees={(s.corrige.verifications_utiles ?? []).map((v) => refCourte(v.preuve))} /></div>)}</section>
}

const allerA = (ref: string) => document.getElementById(`ligne-${refCourte(ref)}`)?.scrollIntoView({ block: 'center', behavior: 'smooth' })
function Contenu({ p }: { p: Travail['pistes'][number] }) {
  return (
    <div className="contenu-piste"><h3>{p.question}</h3><p>{p.constat}</p>
      <ul className="citations">{p.sources.map((s) => <li key={s.ref}><span><button type="button" className="lien" onClick={() => allerA(s.ref)}>{lisible(s.ref)}</button> {s.texte}</span></li>)}</ul>
      <dl><div><dt>{GENRES.find(([k]) => k === p.action.genre)?.[1]}</dt><dd>{p.action.libelle}</dd></div>
        {([['Document visé', p.action.document], ['Point à vérifier', p.action.point], ['Détenteur', p.action.depositaire], ['Si la réponse va dans ce sens', p.si_favorable], ['Dans l’autre sens', p.si_defavorable], ['Décision qui pourrait changer', p.decision]] as const).map(([k, x]) => x && <div key={k}><dt>{k}</dt><dd>{x}</dd></div>)}</dl></div>
  )
}
const ListePistes = ({ t }: { t: Travail }) => <>{t.pistes.map((p) => <section key={p.rang} className="piste"><h2>Piste {p.rang}</h2><Contenu p={p} /></section>)}{!t.pistes.length && <Abstention t={t} />}</>
const Abstention = ({ t }: { t: Travail }) => <><h2>Aucune piste proposée</h2><p>Cette personne ne propose rien. Elle explique : « {t.abstention} »</p></>

interface SaisieAvis { criteres: Partial<Record<Critere, Reponse3>>; issue: string; preuve: string; motif: string }
const VIDE: SaisieAvis = { criteres: {}, issue: '', preuve: '', motif: '' }

function Avis({ t, phase, fini }: { t: Travail; phase: Phase; fini: (m: string) => void }) {
  const cle = `evaluation-avis:${phase}:${t.code}`
  const [v, poser] = useMemoire<Record<number, SaisieAvis>>(cle, {}), [abst, direAbst] = useMemoire<{ r: Reponse3 | null; motif: string }>(`${cle}:abstention`, { r: null, motif: '' })
  const [montrer, montrerFautes] = useState(false), [sur, confirmer] = useState(false), [debut] = useState(() => Date.now()), [saisi, saisir] = useState<string | null>(null), [passees, compter] = useState(1)
  useEffect(() => { const i = setInterval(() => compter(Math.max(1, Math.round((Date.now() - debut) / 60_000))), 15_000); return () => clearInterval(i) }, [debut])
  const minutes = saisi ?? String(passees), duree = Number(minutes), dureeOk = minutes !== '' && Number.isInteger(duree) && duree >= 0 && duree <= 1440
  const de = (rang: number) => v[rang] ?? VIDE, fixer = (rang: number, x: Partial<SaisieAvis>) => poser((a) => ({ ...a, [rang]: { ...(a[rang] ?? VIDE), ...x } }))
  const utile = (i: string) => i.startsWith('utile'), min = phase === 'issue' ? 10 : 5
  const complet = (rang: number) => { const x = de(rang); return x.motif.trim().length >= min && (phase === 'issue' ? x.issue !== '' && (!utile(x.issue) || x.preuve !== '') : CRITERES.every(([k]) => x.criteres[k])) }
  const ok = dureeOk && (t.pistes.length ? t.pistes.every((p) => complet(p.rang)) : abst.r !== null && abst.motif.trim().length >= 5)
  const e = useEcrire(null, async (): Promise<unknown> => phase === 'issue'
    ? appeler('POST /evaluations/travaux/{code}/issues', { chemin: { code: t.code }, corps: { duree_min: duree, pistes: t.pistes.map((p) => { const x = de(p.rang); return { rang: p.rang, issue: x.issue as 'utile_confirmee', preuve: utile(x.issue) ? x.preuve : null, motif: x.motif.trim() } }) } })
    : appeler('POST /evaluations/travaux/{code}/avis', { chemin: { code: t.code }, corps: { duree_min: duree, ...(t.pistes.length ? { pistes: t.pistes.map((p) => ({ rang: p.rang, ...(de(p.rang).criteres as Record<Critere, Reponse3>), motif: de(p.rang).motif.trim() })) } : { abstention_justifiee: abst.r, motif_abstention: abst.motif.trim() }) } }),
  () => fini('Votre avis est enregistré.'))
  return (<>
    <form className="avis" onSubmit={(x) => { x.preventDefault(); montrerFautes(true); if (ok) { e.reset(); confirmer(true) } }}>
      {t.pistes.map((p) => {
        const x = de(p.rang)
        return (
          <fieldset key={p.rang} className="piste"><legend>Piste {p.rang}</legend><Contenu p={p} />
            {phase === 'aveugle' ? CRITERES.map(([k, titre]) => <Choix key={k} question={titre} aide={t.criteres[k]} reponses={REPONSES} valeur={x.criteres[k] ?? null} choisir={(r) => fixer(p.rang, { criteres: { ...x.criteres, [k]: r } })} erreur={montrer && !x.criteres[k] ? 'Répondez oui, non ou incertain.' : undefined} />) : (
              <><Champ titre="Issue de cette piste" requis erreur={montrer && !x.issue ? 'Choisissez une issue.' : undefined}>{(a) => <select {...a} value={x.issue} onChange={(y) => fixer(p.rang, { issue: y.target.value })}><option value="">Choisir…</option>{Object.entries(t.issues).map(([k, n]) => <option key={k} value={k}>{n}</option>)}</select>}</Champ>
                {utile(x.issue) && <div className="champ"><strong>Passage de la solution qui le montre</strong><ChoixLigne pieces={t.scelle?.pieces ?? []} ref_={x.preuve} choisir={(preuve) => fixer(p.rang, { preuve })} />{montrer && !x.preuve && <span className="erreur-champ">Choisissez la pièce et la ligne.</span>}</div>}</>)}
            <Champ titre="Pourquoi ?" requis erreur={montrer && x.motif.trim().length < min ? `${min === 10 ? 'Dix' : 'Cinq'} caractères au moins.` : undefined}>{(a) => <textarea {...a} rows={2} maxLength={1500} value={x.motif} onChange={(y) => fixer(p.rang, { motif: y.target.value })} />}</Champ>
          </fieldset>)
      })}
      {!t.pistes.length && <><Abstention t={t} /><Choix question="A-t-elle raison de ne rien proposer ?" reponses={REPONSES} valeur={abst.r} choisir={(r) => direAbst({ ...abst, r })} erreur={montrer && !abst.r ? 'Répondez oui, non ou incertain.' : undefined} />
        <Champ titre="Pourquoi ?" requis erreur={montrer && abst.motif.trim().length < 5 ? 'Cinq caractères au moins.' : undefined}>{(a) => <textarea {...a} rows={2} maxLength={1500} value={abst.motif} onChange={(y) => direAbst({ ...abst, motif: y.target.value })} />}</Champ></>}
      <Champ titre="Votre temps sur ce travail, en minutes" aide="Compté depuis l'ouverture de cette page. Corrigez-le si vous avez fait une pause." erreur={dureeOk ? undefined : 'Un nombre entier de minutes.'}>{(a) => <input {...a} className="court" inputMode="numeric" value={minutes} onChange={(y) => saisir(y.target.value.trim())} />}</Champ>
      <Bouton type="submit" className="principal">Rendre mon avis</Bouton>
    </form>
      {sur && <Confirmation titre="Rendre mon avis" action="Rendre mon avis" fermer={() => confirmer(false)} confirmer={() => e.mutate(undefined)} enCours={e.isPending} erreur={e.error}><p>Un avis rendu ne change plus.</p></Confirmation>}
  </>)
}

function Arbitrer({ t, phase, ouverts, fini }: { t: Travail; phase: Phase; ouverts: Record<string, [string, string]>; fini: (m: string) => void }) {
  const [v, poser] = useState<Record<string, string>>({}), [motif, dire] = useState('')
  const e = useEcrire(null, () => appeler('POST /evaluations/travaux/{code}/arbitrage', { chemin: { code: t.code }, corps: { phase, valeurs: v, motif: motif.trim() } }), () => fini('Le désaccord est tranché.'))
  const nom = (x: string) => t.issues[x] ?? REPONSES.find(([k]) => k === x)?.[1] ?? x
  const titre = (k: string) => { const [rang, c] = k.split('.'); return k === 'abstention' ? 'A-t-elle raison de ne rien proposer ?' : `Piste ${rang} : ${c === 'issue' ? 'quelle est son issue ?' : CRITERES.find(([x]) => x === c)?.[1]}` }
  return (
    <><ListePistes t={t} />
      <form className="piste" onSubmit={(x) => { x.preventDefault(); e.mutate(undefined) }}><h2>Désaccord à trancher</h2><p>Deux évaluateurs ne sont pas d'accord. Leurs avis restent enregistrés ; le vôtre fait foi.</p>
        {Object.entries(ouverts).map(([k, [a, b]]) => <div key={k}><Choix question={titre(k)} reponses={phase === 'issue' ? [a, b].map((x) => [x, nom(x)]) : REPONSES} valeur={v[k] ?? null} choisir={(x) => poser({ ...v, [k]: x })} /><dl className="deux-avis"><div><dt>1er avis</dt><dd>{nom(a)}</dd></div><div><dt>2e avis</dt><dd>{nom(b)}</dd></div></dl></div>)}
        <Champ titre="Pourquoi ?" requis aide="Dix caractères au moins.">{(a) => <textarea {...a} rows={2} maxLength={1500} value={motif} onChange={(y) => dire(y.target.value)} />}</Champ>
        {e.error && <VueErreur erreur={e.error} />}<Bouton type="submit" className="principal" disabled={motif.trim().length < 10 || Object.keys(ouverts).some((k) => !v[k])} enCours={e.isPending}>Trancher</Bouton></form></>
  )
}
