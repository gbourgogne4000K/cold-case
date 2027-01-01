import { useQueries } from '@tanstack/react-query'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { appeler, BASE } from '../api/client'
import { useEcrire } from '../api/requetes'
import { Bouton, Champ, Etat, Lecture, VueErreur } from '../composants/base'
import { useAnnoncer } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { PageTitre } from '../ecrans/commun'
import type { Recherche } from '../api/modeles'
import { useMemoire } from '../lib/memoire'
import { pluriel } from '../lib/texte'
import { Choix, ChoixLigne, Page, TextePiece } from './commun'
import { GENRES, lisible, NOM_PASSAGE, nomPiece, refCourte, sansHeure, useVoir, type BrouillonEnvoye, type Passage, type PieceCas, type PieceOuverte, type PieceTitre, type PisteEnvoyee } from './modele'

const OUI_NON: ['oui' | 'non', string][] = [['oui', 'Oui'], ['non', 'Non']]

export function AccueilLecteur({ id }: { id: string }) {
  const q = useVoir<Passage[]>('GET /evaluations/campagnes/{campagne}/passages', { campagne: id })
  const [depart, partir] = useState<Passage | null>(null)
  return (
    <Lecture q={q} quoi="Lecture de vos dossiers">{(ps) => {
      const actif = ps.find((p) => p.etat === 'en_cours'), suivant = actif ? null : ps.find((p) => p.etat === 'prevu')
      return (
        <>
          <section className="etape"><h2>Ce qu'on vous demande</h2>
            <p>Lisez chaque dossier et dites ce qu'il reste à vérifier. Vous pouvez proposer une, deux ou trois pistes, ou aucune si rien ne ressort. Ne rien proposer est une vraie réponse.</p>
            <p>Travaillez seul, sans chercher ailleurs et sans en parler aux autres lecteurs. Vous apprendrez avec quel moyen travailler au début de chaque dossier.</p></section>
          <ul className="mes-dossiers">{ps.map((p) => (
            <li key={p.code}><strong>Dossier {p.ordre} sur {ps.length}</strong><Etat etat={p.etat} texte={NOM_PASSAGE[p.etat][0]} ton={NOM_PASSAGE[p.etat][1]} />
              {p === actif && <Link className="bouton principal" to={`/evaluations/${id}/passage/${p.code}`}>Reprendre</Link>}
              {p === suivant && <button type="button" className="principal" onClick={() => partir(p)}>Commencer</button>}</li>))}</ul>
          {!actif && !suivant && <p className="bandeau ton-controle"><Icone nom="controle" /><span>Vous avez terminé. Merci. Les résultats se liront ici après la clôture.</span></p>}
          {depart && <Depart id={id} p={depart} fermer={() => partir(null)} />}
        </>)
    }}</Lecture>
  )
}

function Depart({ id, p, fermer }: { id: string; p: Passage; fermer: () => void }) {
  const aller = useNavigate()
  const [connu, dire] = useState<'oui' | 'non' | null>(null), [detail, preciser] = useState('')
  const e = useEcrire(null, () => appeler('POST /evaluations/passages/{code}/demarrer', { chemin: { code: p.code }, corps: { connait_deja: connu === 'oui', detail } }), () => aller(`/evaluations/${id}/passage/${p.code}`))
  return (
    <Modale titre="Avant de commencer" fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); if (connu) e.mutate(undefined) }}>
        <p>Vous aurez <strong>{p.duree_min} minutes</strong>. Le temps ne s'arrête pas, même si vous fermez la page.</p>
        <Choix question="Avez-vous déjà eu connaissance d'un dossier de cette évaluation, ou de sa solution ?" reponses={OUI_NON} valeur={connu} choisir={dire} />
        {connu === 'oui' && <Champ titre="Comment ?" aide="Vous pourrez quand même lire ce dossier. Il sera compté à part.">{(a) => <input {...a} maxLength={400} value={detail} onChange={(x) => preciser(x.target.value)} />}</Champ>}
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={!connu} enCours={e.isPending}>Commencer, le temps démarre</Bouton></footer>
      </form>
    </Modale>
  )
}

/** Secondes restantes selon l'heure du serveur : l'horloge du poste peut être fausse. */
function useReste(limite: string | null | undefined): number | null {
  const [ecart, corriger] = useState<number | null>(null), [, battre] = useState(0)
  useEffect(() => {
    let vivant = true
    fetch(`${BASE}/sante`, { cache: 'no-store' }).then((r) => Date.parse(r.headers.get('date') ?? ''), () => NaN).then((t) => { if (vivant) corriger(Number.isNaN(t) ? 0 : t - Date.now()) })
    const i = setInterval(() => battre((n) => n + 1), 1000)
    return () => { vivant = false; clearInterval(i) }
  }, [])
  return limite && ecart !== null ? Math.max(0, Math.round((Date.parse(limite) - Date.now() - ecart) / 1000)) : null
}
const duree = (s: number) => `${s >= 3600 ? `${Math.floor(s / 3600)} h ` : ''}${Math.floor((s % 3600) / 60)} min ${String(s % 60).padStart(2, '0')} s`

type PisteSaisie = { question: string; constat: string; sources: string[]; genre: PisteEnvoyee['action']['genre'] | ''; libelle: string; document: string; depositaire: string; point: string; si_favorable: string; si_defavorable: string; decision: string }
interface Saisie { mode: 'pistes' | 'rien' | null; pistes: PisteSaisie[]; motif: string }
const VIDE: PisteSaisie = { question: '', constat: '', sources: [], genre: '', libelle: '', document: '', depositaire: '', point: '', si_favorable: '', si_defavorable: '', decision: '' }
const RIEN: Saisie = { mode: null, pistes: [VIDE], motif: '' }

function depuis(b: Passage['brouillon']): Saisie {
  if (!b) return RIEN
  return { mode: b.pistes.length ? 'pistes' : 'rien', motif: b.abstention ?? '', pistes: b.pistes.length ? b.pistes.map(({ action: a, sources, ...p }) => ({ ...p, sources: sources.map((s) => refCourte(s.ref)), genre: a.genre, libelle: a.libelle, document: a.document ?? '', depositaire: a.depositaire ?? '', point: a.point ?? '' })) : [VIDE] }
}
const propre = (t: string) => t.trim()
function versEnvoi(s: Saisie): BrouillonEnvoye {
  if (s.mode !== 'pistes') return { pistes: [], abstention: propre(s.motif) || null }
  return { abstention: null, pistes: s.pistes.map((p) => ({ question: propre(p.question), constat: propre(p.constat), sources: p.sources, action: { genre: p.genre as 'relire', libelle: propre(p.libelle), document: propre(p.document) || null, depositaire: propre(p.depositaire) || null, point: propre(p.point) || null }, si_favorable: propre(p.si_favorable), si_defavorable: propre(p.si_defavorable), decision: propre(p.decision) })) }
}
type Fautes = Record<string, string>
/** Ce qui manque, dit avant l'envoi : le serveur compte et publie chaque enregistrement refusé. */
function fautes(s: Saisie): Fautes {
  const r: Fautes = {}
  if (s.mode === null) r.mode = 'Choisissez une des deux réponses.'
  if (s.mode === 'rien' && propre(s.motif).length < 15) r.motif = 'Quinze caractères au moins.'
  if (s.mode === 'pistes') s.pistes.forEach((p, i) => {
    for (const k of ['question', 'constat'] as const) if (propre(p[k]).length < 10) r[`${i}.${k}`] = 'Dix caractères au moins.'
    for (const k of ['libelle', 'si_favorable', 'si_defavorable', 'decision'] as const) if (propre(p[k]).length < 5) r[`${i}.${k}`] = 'Cinq caractères au moins.'
    if (!p.genre) r[`${i}.genre`] = 'Choisissez un type.'
    if (!p.sources.length) r[`${i}.sources`] = 'Ajoutez au moins un passage.'
    if (propre(p.si_favorable) && propre(p.si_favorable).toLowerCase() === propre(p.si_defavorable).toLowerCase()) r[`${i}.si_defavorable`] = 'Les deux réponses sont identiques : la vérification ne changerait rien.'
  })
  return r
}

export function EcranPassage() {
  const { campagne: id = '', code = '' } = useParams()
  const q = useVoir<Passage>('GET /evaluations/passages/{code}', { code })
  const aller = useNavigate()
  const fini = q.data && q.data.etat !== 'en_cours'
  useEffect(() => { if (fini) aller(`/evaluations/${id}`, { replace: true }) }, [fini, aller, id])
  return <Page large><Lecture q={q} quoi="Ouverture du dossier">{(p) => p.etat === 'en_cours' ? <Travail key={p.code} id={id} p={p} /> : null}</Lecture></Page>
}

function Travail({ id, p }: { id: string; p: Passage }) {
  const annoncer = useAnnoncer(), aller = useNavigate()
  const garde = useMemo(() => depuis(p.brouillon), [p.brouillon])
  const [s, poser] = useMemoire<Saisie | null>(`evaluation:${p.code}`, null)
  const [montrer, montrerFautes] = useState(false), [gel, geler] = useState(false), [le, enregistreLe] = useState('')
  const reste = useReste(p.limite_le), echu = reste === 0
  const v = echu ? garde : (s ?? garde)   // après l'échéance, l'écran montre ce qui sera rendu, pas ce qui n'a pas été enregistré
  const change = JSON.stringify(versEnvoi(v)) !== JSON.stringify(versEnvoi(garde)) || v.mode !== garde.mode
  const f = useMemo(() => fautes(v), [v]), ok = Object.keys(f).length === 0
  const e = useEcrire(null, (b: BrouillonEnvoye) => appeler('PUT /evaluations/passages/{code}/brouillon', { chemin: { code: p.code }, corps: b }), () => enregistreLe(new Date().toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' })))
  const enregistrer = () => { montrerFautes(true); if (ok) e.mutate(versEnvoi(v)) }
  // Filet : ce qui est complet et pas encore enregistré part une fois, juste avant la fin du temps.
  const filet = useRef(false)
  useEffect(() => { if (reste !== null && reste > 0 && reste <= 20 && !filet.current && change && ok && !e.isPending) { filet.current = true; e.mutate(versEnvoi(v)) } })
  // Une ligne citée depuis la lecture va dans la dernière piste ouverte.
  const citer = useCallback((ref: string) => { poser((a) => { const x = a ?? garde, ps = x.pistes, i = ps.length - 1; return { ...x, mode: 'pistes', pistes: ps.map((y, k) => (k === i && !y.sources.includes(ref) && y.sources.length < 10 ? { ...y, sources: [...y.sources, ref] } : y)) } }); annoncer(`${lisible(ref)} : ajouté à la piste ${v.pistes.length}.`) }, [poser, garde, annoncer, v.pistes.length])
  const pieces = usePieces(p.code, !echu), seule = p.condition === 'recherche_seule'
  const finir = () => { montrerFautes(true); if (echu || ok) geler(true) }
  return (
    <>
      <PageTitre titre={`Dossier ${p.ordre}`} fenetre="Évaluation" surtitre={<Link to={`/evaluations/${id}`}>Mes dossiers</Link>}><strong>{p.question}</strong> Les pièces s'arrêtent au {sansHeure(p.date_de_coupure ?? '')}.</PageTitre>
      <div className={`barre-temps ${echu ? 'echu' : reste !== null && reste < 300 ? 'proche' : ''}`}>
        <strong role="timer" aria-live="off">{echu ? 'Le temps est écoulé' : reste === null ? 'Temps restant…' : `Il reste ${duree(reste)}`}</strong>
        <span className={change ? 'ton-texte-revoir' : 'secondaire'} role="status">{echu ? (p.brouillon ? 'Votre dernier enregistrement sera rendu.' : 'Rien n’a été enregistré à temps.') : change ? 'Modifications non enregistrées' : le ? `Enregistré à ${le}` : p.brouillon ? 'Enregistré' : 'Rien d’enregistré pour l’instant'}</span>
        {!echu && <Bouton enCours={e.isPending} onClick={enregistrer}>Enregistrer</Bouton>}
        <button type="button" className="principal" onClick={finir}>Terminer ce dossier</button>
      </div>
      {e.error && <VueErreur erreur={e.error} />}
      {montrer && !ok && !echu && <p className="bandeau ton-ecart" role="alert"><Icone nom="ecart" /><span>{pluriel(Object.keys(f).length, 'réponse manque ou est trop courte', 'réponses manquent ou sont trop courtes')}. Elles sont signalées en rouge.</span></p>}
      <div className="cote-a-cote">
        <section className="colonne-pieces">{echu ? <><h2>Lecture fermée</h2><p>Les pièces ne sont plus lisibles. Cliquez sur « Terminer ce dossier ».</p></> : seule ? <LectureSeule code={p.code} pieces={pieces} citer={citer} /> : (
          <><h2>Lire avec Cold Case</h2><p>Le dossier s'ouvre dans un autre onglet, avec {p.condition === 'application_augmentee' ? 'toutes les fonctions' : 'les fonctions de base'} de Cold Case. Revenez ici pour écrire vos pistes : seul ce qui est écrit sur cette page sera jugé.</p>
            <a className="bouton principal" href={`/d/${p.dossier}`} target="_blank" rel="noopener noreferrer"><Icone nom="ouvrir" taille={13} />Ouvrir le dossier</a>
            <p className="secondaire">Ne décrivez pas comment vous avez travaillé : les évaluateurs ne doivent pas le savoir.</p></>)}</section>
        <fieldset className="colonne-pistes" disabled={echu}>
          <h2>Votre réponse</h2>
          <Choix question="Que proposez-vous ?" valeur={v.mode} choisir={(mode) => poser({ ...v, mode })} desactive={echu} erreur={montrer ? f.mode : undefined} reponses={[['pistes', 'Je propose une à trois pistes'], ['rien', 'Je ne propose rien']]} />
          {v.mode === 'rien' && <Champ titre="Pourquoi" requis aide="Dites en une phrase ce qui vous fait conclure qu'il n'y a rien d'utile à vérifier." erreur={montrer ? f.motif : undefined}>{(a) => <textarea {...a} rows={3} maxLength={1500} value={v.motif} onChange={(x) => poser({ ...v, motif: x.target.value })} />}</Champ>}
          {v.mode === 'pistes' && v.pistes.map((x, i) => <SaisiePiste key={i} n={i + 1} p={x} pieces={pieces} fautes={montrer ? f : {}} desactive={echu}
            poser={(y) => poser({ ...v, pistes: v.pistes.map((z, k) => (k === i ? y : z)) })} retirer={v.pistes.length > 1 ? () => poser({ ...v, pistes: v.pistes.filter((_, k) => k !== i) }) : undefined}
            monter={i > 0 ? () => poser({ ...v, pistes: v.pistes.map((z, k) => (k === i - 1 ? v.pistes[i] : k === i ? v.pistes[i - 1] : z)) }) : undefined} />)}
          {v.mode === 'pistes' && v.pistes.length < 3 && <button type="button" onClick={() => poser({ ...v, pistes: [...v.pistes, VIDE] })}><Icone nom="plus" taille={12} />Ajouter une piste</button>}
        </fieldset>
      </div>
      {gel && <Fin p={p} aEnregistrer={change && !echu ? versEnvoi(v) : null} vide={echu && !p.brouillon} fermer={() => geler(false)} apres={() => { poser(null); aller(`/evaluations/${id}`) }} />}
    </>
  )
}

function Fin({ p, aEnregistrer, vide, fermer, apres }: { p: Passage; aEnregistrer: BrouillonEnvoye | null; vide: boolean; fermer: () => void; apres: () => void }) {
  const [reconnu, dire] = useState<'oui' | 'non' | null>(null), [detail, preciser] = useState('')
  const e = useEcrire(null, async () => {
    if (aEnregistrer) await appeler('PUT /evaluations/passages/{code}/brouillon', { chemin: { code: p.code }, corps: aEnregistrer })
    return appeler('POST /evaluations/passages/{code}/gel', { chemin: { code: p.code }, corps: { dossier_reconnu: reconnu === 'oui', detail } })
  }, apres)
  return (
    <Modale titre="Terminer ce dossier" fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); if (reconnu) e.mutate(undefined) }}>
        <p>{vide ? 'Rien n’a été enregistré à temps : ce dossier sera compté comme non rendu.' : 'Votre réponse ne pourra plus changer, et le dossier se refermera.'}</p>
        <Choix question="Avez-vous reconnu ce dossier ou sa solution pendant la lecture ?" reponses={OUI_NON} valeur={reconnu} choisir={dire} />
        {reconnu === 'oui' && <Champ titre="Qu'avez-vous reconnu ?" aide="Votre travail reste compté, mais à part.">{(a) => <input {...a} maxLength={400} value={detail} onChange={(x) => preciser(x.target.value)} />}</Champ>}
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Continuer à lire</button><Bouton type="submit" className="principal" disabled={!reconnu} enCours={e.isPending}>{aEnregistrer ? 'Enregistrer et terminer' : 'Terminer'}</Bouton></footer>
      </form>
    </Modale>
  )
}

function SaisiePiste({ n, p, pieces, fautes: f, poser, retirer, monter, desactive }: { n: number; p: PisteSaisie; pieces: PieceCas[]; fautes: Fautes; poser: (p: PisteSaisie) => void; retirer?: () => void; monter?: () => void; desactive: boolean }) {
  const [ref, viser] = useState('')
  const faute = (k: string) => f[`${n - 1}.${k}`]
  const texte = (k: 'question' | 'constat' | 'libelle' | 'si_favorable' | 'si_defavorable' | 'decision', titre: string, aide: string, max = 500) => <Champ titre={titre} requis aide={aide} erreur={faute(k)}>{(a) => <textarea {...a} rows={2} maxLength={max} value={p[k]} onChange={(x) => poser({ ...p, [k]: x.target.value })} />}</Champ>
  const court = (k: 'document' | 'point' | 'depositaire', titre: string, max: number) => <Champ titre={titre}>{(a) => <input {...a} maxLength={max} value={p[k]} onChange={(x) => poser({ ...p, [k]: x.target.value })} />}</Champ>
  const texteDe = (r: string) => pieces.find((x) => x.code === r.split(':')[0])?.lignes[Number(/L(\d+)/.exec(r)?.[1]) - 1]
  return (
    <fieldset className="piste"><legend>Piste {n}</legend>
      <div className="gestes-piste">{monter && <button type="button" className="discret" onClick={monter}>Mettre avant</button>}{retirer && <button type="button" className="discret" onClick={retirer}>Retirer</button>}</div>
      {n === 1 && <p className="secondaire">Mettez la plus utile en premier.</p>}
      {texte('question', 'Que faut-il vérifier ?', 'Une question précise, à laquelle un document peut répondre.')}
      {texte('constat', 'Ce que disent les pièces, et ce qui manque', 'Seulement ce qui est écrit.', 1500)}
      <div className="champ"><strong>Passages qui le montrent <span className="requis">(requis)</span></strong>
        {p.sources.length > 0 && <ul className="citations">{p.sources.map((r) => <li key={r}><span><strong>{lisible(r)}</strong> {texteDe(r)}</span><button type="button" className="icone-seule" aria-label={`Retirer ${lisible(r)}`} onClick={() => poser({ ...p, sources: p.sources.filter((x) => x !== r) })}><Icone nom="fermer" taille={12} /></button></li>)}</ul>}
        {p.sources.length < 10 && <><ChoixLigne pieces={pieces} ref_={ref} choisir={viser} desactive={desactive} /><div><button type="button" disabled={!ref} onClick={() => { if (!p.sources.includes(ref)) poser({ ...p, sources: [...p.sources, ref] }); viser('') }}>Ajouter ce passage</button></div></>}
        {faute('sources') && <span className="erreur-champ">{faute('sources')}</span>}</div>
      <Champ titre="Type d’action" requis erreur={faute('genre')}>{(a) => <select {...a} value={p.genre} onChange={(x) => poser({ ...p, genre: x.target.value as 'relire' })}><option value="">Choisir…</option>{GENRES.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>}</Champ>
      {texte('libelle', 'Ce que vous proposez de faire', 'Le geste le plus simple qui suffirait.')}
      <div className="grille-champs">{court('document', 'Document visé', 200)}{court('point', 'Point à vérifier dedans', 300)}{court('depositaire', 'Qui le détient', 200)}</div>
      {texte('si_favorable', 'Si la réponse va dans ce sens', 'Qu’est-ce que cela montrerait ?')}
      {texte('si_defavorable', 'Si elle va dans l’autre sens', 'Qu’est-ce que cela montrerait alors ?')}
      {texte('decision', 'Quelle décision pourrait changer ?', 'Par exemple : clore un point, rouvrir une question.')}
    </fieldset>
  )
}

/** Toutes les pièces du passage, par les routes du passage. Elles servent à citer, quel que soit le moyen de travail. */
function usePieces(code: string, actif: boolean): PieceCas[] {
  const q = useVoir<PieceTitre[]>('GET /evaluations/passages/{code}/pieces', { code }, undefined, { enabled: actif, staleTime: Infinity })
  const rs = useQueries({ queries: (actif ? (q.data ?? []) : []).map((x) => ({ queryKey: ['api', null, 'GET /evaluations/passages/{code}/pieces/{piece}', { code, piece: x.code }, undefined], staleTime: Infinity, queryFn: () => appeler('GET /evaluations/passages/{code}/pieces/{piece}', { chemin: { code, piece: x.code } }) as unknown as Promise<PieceOuverte> })) })
  const lues = rs.flatMap((r) => (r.data ? [r.data] : [])), cle = lues.map((x) => x.code).join()
  return useMemo(() => lues.map((x) => ({ code: x.code, lignes: x.lignes.map((l) => l.texte) })), [cle]) // eslint-disable-line
}

function LectureSeule({ code, pieces, citer }: { code: string; pieces: PieceCas[]; citer: (ref: string) => void }) {
  const [choisie, choisir] = useState(''), [mot, ecrire] = useState(''), [cherche, chercher] = useState('')
  const q = useVoir<Recherche>('GET /evaluations/passages/{code}/recherche', { code }, { q: cherche }, { enabled: cherche !== '' })
  const p = pieces.find((x) => x.code === choisie) ?? pieces[0]
  const voir = (ref: string) => { choisir(ref.split(/[@:]/)[0]); requestAnimationFrame(() => document.getElementById(`ligne-${refCourte(ref)}`)?.scrollIntoView({ block: 'center' })) }
  return (
    <>
      <h2>Lire les pièces</h2>
      <form className="recherche-simple" onSubmit={(x) => { x.preventDefault(); chercher(mot.trim()) }}><Champ titre="Chercher un mot">{(a) => <input {...a} type="search" maxLength={300} value={mot} onChange={(x) => { ecrire(x.target.value); if (!x.target.value) chercher('') }} />}</Champ><button type="submit">Chercher</button></form>
      {cherche && <Lecture q={q} quoi="Recherche">{(r) => <div role="region" aria-label="Résultats" className="resultats-simples">{r.total === 0 ? <p>« {cherche} » n'est dans aucune pièce.</p> : <ul>{r.resultats.map((x) => <li key={x.ref}><button type="button" className="lien" onClick={() => voir(x.ref)}>{lisible(x.ref)}</button> <span>{x.texte}</span></li>)}</ul>}{r.suite !== null && <p className="secondaire">{pluriel(r.total, 'résultat')}. Précisez votre recherche pour en voir moins.</p>}</div>}</Lecture>}
      {!p ? <p className="secondaire">Ouverture des pièces…</p> : <><nav className="choix-pieces" aria-label="Pièces">{pieces.map((x) => <button key={x.code} type="button" aria-pressed={x.code === p.code} onClick={() => choisir(x.code)}>{nomPiece(x.code)}</button>)}</nav><TextePiece p={p} citer={citer} /></>}
    </>
  )
}
