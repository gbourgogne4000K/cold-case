import { keepPreviousData, useInfiniteQuery } from '@tanstack/react-query'
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { adresse, appeler, type ErreurApi } from '../api/client'
import type { Piece, Unite, Unites } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Chargement, Champ, Etat, Lecture, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { PreparerImage } from '../images/PreparerImage'
import { PanneauAssertion } from '../lecteur/PanneauAssertion'
import { Classeur, Image_, Lignes, Media } from '../lecteur/Supports'
import { composer, lireSelection, type Selection } from '../lecteur/selection'
import { libelle, libelleMin } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherNombre } from '../lib/nombres'
import { useGeste } from '../lib/raccourcis'
import { pluriel, reduire, versPointsDeCode } from '../lib/texte'
import { useLargeur } from '../vues/Figure'
import { PageTitre } from './commun'
import { DroitsPiece, GestePiece } from './GestesPiece'

const Pdf = lazy(() => import('../lecteur/Pdf').then((m) => ({ default: m.Pdf })))
const PAS = 200

export function Lecteur() {
  const { code = '' } = useParams()
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/sources/{source}', { chemin: { case: case_, source: code } })
  if (q.error && !q.data) return <div className="page"><VueErreur erreur={q.error} reessayer={() => void q.refetch()} /><Link to={lien('/pieces')}>Retour à la bibliothèque</Link></div>
  return <Lecture q={q} quoi={`Ouverture de ${code}`}>{(s) => <Ouverte key={code} s={s} />}</Lecture>
}

function Ouverte({ s }: { s: Piece }) {
  const { case_, lien, peut } = useDossier()
  const { passage, retenir, ouvrir, fermer: fermerVolet } = usePreuve()
  const annoncer = useAnnoncer()
  const [params, changer] = useSearchParams()
  const rev = Number(params.get('rev')) || s.transcription_rev, rep = params.get('rep')
  // Le passage demandé peut être loin : son numéro donne le début de la lecture.
  const cible = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref: `${s.code}@${rev}:${rep}` } }, { enabled: rep !== null, retry: false, staleTime: Infinity })
  const numero = cible.data?.contexte.find((c) => c.cite)?.numero ?? null
  const attend = rep !== null && cible.isPending
  const [debut, commencer] = useState<number | null>(null)
  const depart = debut ?? (numero !== null && numero > PAS - 20 ? numero - 30 : 0)
  const us = useInfiniteQuery<Unites, ErreurApi>({
    queryKey: ['api', case_, 'unites', s.code, rev, depart], enabled: !attend, initialPageParam: depart, placeholderData: keepPreviousData,
    queryFn: ({ pageParam, signal }) => appeler('GET /cases/{case}/sources/{source}/units', { chemin: { case: case_, source: s.code }, requete: { rev, depuis: pageParam as number, limite: PAS }, signal }),
    getNextPageParam: (p) => p.suite ?? undefined,
  })
  // Un document Word numérote ses paragraphes, cellules et notes à part : on les lit genre par genre, le texte d'abord.
  const unites = useMemo(() => {
    const l = us.data?.pages.flatMap((p) => p.unites) ?? []
    const ordre = ['paragraphe', 'cellule', 'note', 'commentaire'], rang = (u: Unite) => { const i = ordre.indexOf(u.type); return i < 0 ? 9 : i }
    return s.support === 'document' ? [...l].sort((a, b) => rang(a) - rang(b) || a.numero - b.numero) : l
  }, [us.data, s.support])
  const cites = useLire('GET /cases/{case}/vues/pieces/{source}/usages', { chemin: { case: case_, source: s.code } })
  const passages = useMemo(() => (cites.data?.passages ?? []).filter((p) => p.rev === rev), [cites.data, rev])

  const [sel, choisir] = useState<Selection | null>(null)
  const [creer, ouvrirPanneau] = useState(params.get('creer') === '1')
  const [zone, zoner] = useState(false)
  const [q, chercher] = useMemoire(`lecteur-q:${case_}`, '')
  const [modale, montrer] = useState<'corriger' | 'examen' | 'droits' | 'preparer' | null>(null)
  const corps = useRef<HTMLDivElement>(null)
  const ancre = useRef<number | null>(null)
  const [mesure, largeur] = useLargeur<HTMLDivElement>(800)

  const montrerRepere = useCallback((r: string) => corps.current?.querySelector(`[data-repere="${CSS.escape(r)}"]`)?.scrollIntoView({ block: 'center' }), [])
  const choisirUnite = useCallback((i: number, etendre = false) => {
    if (!unites[i]) return
    const a = etendre && ancre.current !== null && unites[ancre.current]?.type === unites[i].type && !/-/.test(unites[i].repere) ? ancre.current : i
    ancre.current = a
    choisir(composer(s.code, rev, unites.slice(Math.min(a, i), Math.max(a, i) + 1).filter((u) => u.type === unites[i].type), null, null))
  }, [unites, s.code, rev])

  // Arrivée sur un passage : la sélection retenue revient telle quelle, sinon l'unité entière.
  const arrive = useRef('')
  const lieu = `${rep}|${rev}|${params.get('creer')}`
  useEffect(() => {
    if (!rep || !unites.length || arrive.current === lieu) return
    const i = unites.findIndex((u) => u.repere === rep)
    if (i < 0) return
    arrive.current = lieu
    const m = passage?.ref.startsWith(`${s.code}@${rev}:${rep}[`) ? /\[(\d+):(\d+)\]/.exec(passage.ref) : null
    choisir(m ? composer(s.code, rev, [unites[i]], Number(m[1]), Number(m[2])) : composer(s.code, rev, [unites[i]], null, null))
    ancre.current = i
    if (params.get('creer') === '1') { ouvrirPanneau(true); fermerVolet() }
    requestAnimationFrame(() => montrerRepere(rep))
  }, [rep, unites, lieu, montrerRepere]) // eslint-disable-line

  useEffect(() => {
    const f = () => { if (zone || !corps.current) return; const x = lireSelection(corps.current, s.code, rev, unites); if (x) choisir(x) }
    const g = (e: KeyboardEvent) => { if (e.shiftKey || e.key === 'Shift') f() }
    document.addEventListener('mouseup', f); document.addEventListener('keyup', g)
    return () => { document.removeEventListener('mouseup', f); document.removeEventListener('keyup', g) }
  }, [s.code, rev, unites, zone])

  // Concordances du mot cherché dans la pièce, ou simples unités s'il n'y a pas de recherche.
  const trouves = useMemo(() => { const m = reduire(q.trim()); return m ? unites.map((u, i) => ({ i, d: reduire(u.texte).indexOf(m) })).filter((x) => x.d >= 0) : [] }, [q, unites])
  const courant = sel ? unites.findIndex((u) => u.repere === sel.reperes[0]) : -1
  const avancer = (pas: 1 | -1) => () => {
    const liste = trouves.length ? trouves.map((t) => t.i) : unites.map((_, i) => i)
    const i = pas === 1 ? liste.find((x) => x > courant) : liste.findLast((x) => x < courant)
    if (i === undefined) { if (pas === 1 && us.hasNextPage) void us.fetchNextPage(); return }
    const t = trouves.find((x) => x.i === i), u = unites[i]
    ancre.current = i
    const d = t && reduire(u.texte).length === u.texte.length ? versPointsDeCode(u.texte, t.d) : null
    choisir(d !== null ? composer(s.code, rev, [u], d, d + Array.from(q.trim()).length) : composer(s.code, rev, [u], null, null))
    montrerRepere(u.repere)
  }
  useGeste('passage-suivant', avancer(1)); useGeste('passage-precedent', avancer(-1))
  const lancer = () => { if (sel) retenir({ ref: sel.ref, texte: sel.texte }); ouvrirPanneau(true); fermerVolet() }
  useGeste('creer-assertion', peut('ecrire') ? lancer : undefined)

  const extrait = useEcrire(case_, (v: { u: Unite; z: Record<string, unknown> }) => appeler('POST /cases/{case}/sources/{source}/spans', { chemin: { case: case_, source: s.code }, corps: { ref: `${s.code}@${rev}:${v.u.repere}`, zone: v.z } }), (r) => { zoner(false); annoncer('Zone enregistrée, avec sa référence.'); ouvrir(r.ref) })
  const ocr = useOcr(s)
  const enAttente = unites.filter((u) => u.geometrie.ocr === 'en_attente').length
  const p = { dossier: case_, code: s.code, unites, selection: sel, passages, choisirUnite, ouvrir, zone, surZone: (u: Unite, z: Record<string, unknown>) => extrait.mutate({ u, z }) }
  const zonable = s.support === 'pdf' || s.support === 'image'
  const u0 = sel ? unites.find((u) => u.repere === sel.reperes[0]) : undefined

  return (
    <div className={`lecteur ${creer ? 'avec-panneau' : ''}`}>
      <PageTitre fenetre={s.code} titre={`${s.code} · ${s.titre}`} surtitre={<><Link to={lien('/pieces')}>Bibliothèque</Link> › {libelle(s.support)}</>}
        actions={<><a className="bouton" href={adresse('/cases/{case}/sources/{source}/original', { case: case_, source: s.code })} download><Icone nom="export" taille={13} />Original</a><button type="button" onClick={() => ouvrir(s.code)}><Icone nom="info" taille={13} />Fiche et dépendances</button></>} />
      <div className="etats-piece"><Etat etat={s.etat} /><span className="secondaire">{libelle(s.nature_version)}, droit {libelleMin(s.droit)}</span>
        <label>Transcription <select value={rev} onChange={(e) => { choisir(null); arrive.current = ''; changer(Number(e.target.value) === s.transcription_rev ? {} : { rev: e.target.value }, { replace: true }) }}>{Array.from({ length: s.transcription_rev }, (_, i) => s.transcription_rev - i).map((r) => <option key={r} value={r}>révision {r}{r === s.transcription_rev ? ' (courante)' : ''}</option>)}</select></label>
        {s.precedente && <Link to={lien(`/pieces/${s.precedente}`)}>Version précédente : {s.precedente}</Link>}
        {peut('ecrire') && <Link to={lien(`/pieces?remplace=${s.code}`)}>Importer une nouvelle version</Link>}
        {peut('decider') && <><button type="button" className="lien" onClick={() => montrer('droits')}>Droits</button><GestePiece code={s.code} geste="retrait" /></>}
      </div>
      {rev !== s.transcription_rev && <p className="bandeau ton-revoir"><Icone nom="revoir" />Vous lisez une ancienne transcription. Les nouvelles citations se prennent dans la révision {s.transcription_rev}.</p>}
      {(s.meta.avertissements ?? []).length > 0 && <details className="avertissements"><summary><Icone nom="revoir" taille={13} />{pluriel(s.meta.avertissements!.length, 'remarque')} de lecture</summary><ul>{s.meta.avertissements!.map((a) => <li key={a}>{a}</li>)}</ul></details>}
      {enAttente > 0 && peut('ecrire') && rev === s.transcription_rev && <div className="bandeau ton-revoir"><Icone nom="revoir" /><span>{pluriel(enAttente, 'unité')} sans texte. La lecture automatique se fait sur ce poste, par petits lots.{ocr.restantes !== null && <> Restent {ocr.restantes}.</>}</span>{ocr.actif ? <button type="button" onClick={ocr.arreter}>Arrêter après ce lot</button> : <button type="button" onClick={ocr.lancer}>Lire automatiquement</button>}</div>}
      {ocr.erreur && <VueErreur erreur={ocr.erreur} />}
      {cible.error && <VueErreur erreur={cible.error} />}
      <div className="barre-lecture" role="toolbar" aria-label="Sélection et lecture">
        <div className="selection-courante">{sel ? <><code>{sel.ref}</code><span className="lecture">{sel.texte.length > 90 ? `${sel.texte.slice(0, 90)}…` : sel.texte}</span></> : <span className="secondaire">Surlignez un passage ou cliquez sur un repère.</span>}</div>
        {peut('ecrire') && <button type="button" className="principal" disabled={!sel} onClick={lancer}>Créer une assertion</button>}
        <button type="button" disabled={!sel} aria-pressed={sel !== null && passage?.ref === sel.ref} onClick={() => { retenir({ ref: sel!.ref, texte: sel!.texte }); annoncer('Passage retenu : il est proposé dans les formulaires.', 'info') }}><Icone nom="epingle" taille={13} />Retenir</button>
        <button type="button" disabled={!sel} onClick={() => ouvrir(sel!.ref)}>Contexte et usages</button>
        {zonable && peut('ecrire') && <button type="button" aria-pressed={zone} onClick={() => zoner(!zone)}>Zone</button>}
        {zonable && peut('ecrire') && <button type="button" onClick={() => montrer('preparer')}>Préparer pour les agents</button>}
        {peut('ecrire') && rev === s.transcription_rev && <button type="button" disabled={!u0} onClick={() => montrer('corriger')}>{u0 && !u0.texte ? 'Transcrire' : 'Corriger le texte'}</button>}
        {peut('ecrire') && <button type="button" disabled={!unites.length} onClick={() => montrer('examen')}>Déclarer lu…</button>}
        <span className="recherche-piece"><input type="search" value={q} onChange={(e) => chercher(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); avancer(e.shiftKey ? -1 : 1)() } }} placeholder="Chercher dans la pièce" aria-label="Chercher dans la pièce" />{q.trim() && <span className="secondaire" role="status">{trouves.length ? pluriel(trouves.length, 'unité') : 'rien'}{us.hasNextPage ? ' dans la partie chargée' : ''}</span>}
          <button type="button" className="icone-seule" onClick={avancer(-1)} aria-label="Passage précédent (p)"><Icone nom="haut" taille={13} /></button><button type="button" className="icone-seule" onClick={avancer(1)} aria-label="Passage suivant (n)"><Icone nom="bas" taille={13} /></button></span>
      </div>
      {extrait.error && <VueErreur erreur={extrait.error} />}
      <div className="table-lecture">
        <div className={`corps-lecture ${zone ? 'mode-zone' : ''}`} ref={(e) => { corps.current = e; mesure(e) }}>
          {depart > 0 && <button type="button" onClick={() => commencer(0)}>Lire depuis le début</button>}
          {us.error && !us.data ? <VueErreur erreur={us.error} reessayer={() => void us.refetch()} /> : us.isPending || attend ? <Chargement quoi="Lecture de la pièce" />
            : !unites.length ? <Vide titre="Aucune unité lisible">{libelle(s.etat)}. {(s.meta.avertissements ?? []).join(' ')} L'original reste téléchargeable.</Vide>
              : s.support === 'pdf' ? <Suspense fallback={<Chargement quoi="Ouverture du lecteur PDF" />}><Pdf {...p} largeur={Math.min(largeur - 4, 1000)} choisirMot={ouvrir} /></Suspense>
                : s.support === 'image' ? <Image_ {...p} /> : s.support === 'classeur' ? <Classeur {...p} /> : s.support === 'audio' || s.support === 'video' ? <Media {...p} video={s.support === 'video'} /> : <Lignes {...p} />}
          {us.hasNextPage && <Bouton enCours={us.isFetchingNextPage} onClick={() => void us.fetchNextPage()}>Charger la suite</Bouton>}
        </div>
        {creer && <PanneauAssertion selection={sel} fermer={() => { ouvrirPanneau(false); if (params.get('creer')) { params.delete('creer'); changer(params, { replace: true }) } }} />}
      </div>
      {modale === 'preparer' && <PreparerImage s={s} page={s.support === 'pdf' ? (u0?.numero ?? 1) : null} pages={Number((s.meta.pages_fichier as number | undefined) ?? 1)} fermer={() => montrer(null)} pret={() => montrer(null)} />}
      {modale === 'droits' && <DroitsPiece s={s} fermer={() => montrer(null)} />}
      {modale === 'corriger' && u0 && <Correction s={s} u={u0} fermer={() => montrer(null)} apres={() => { arrive.current = ''; choisir(null) }} />}
      {modale === 'examen' && <Examen s={s} unites={unites} de={sel?.reperes[0]} a={sel?.reperes.at(-1)} fermer={() => montrer(null)} />}
    </div>
  )
}

/** Lecture automatique par lots de cinq, interruptible, avec ce qui reste réellement. */
function useOcr(s: Piece) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const arret = useRef(false)
  const [actif, activer] = useState(false)
  const [restantes, poser] = useState<number | null>(null)
  const e = useEcrire(case_, (_: number, cle) => appeler('POST /cases/{case}/sources/{source}/ocr', { chemin: { case: case_, source: s.code }, corps: { limite: 5 }, cle }))
  useEffect(() => () => { arret.current = true }, [])
  return {
    actif, restantes, erreur: e.error, arreter: () => { arret.current = true },
    lancer: async () => {
      arret.current = false; activer(true)
      try {
        for (let n = 0; !arret.current && n < 2000; n++) {
          const r = await e.mutateAsync(n)
          poser(r.restantes)
          const echecs = Object.entries(r.echecs)
          if (echecs.length) annoncer(`${echecs.map(([k, m]) => `${k} : ${m}`).join(' ')}`, 'ecart')
          if (!r.restantes || (!r.lues.length && echecs.length)) break
        }
      } catch { /* l'erreur est affichée par la page */ } finally { activer(false); poser(null) }
    },
  }
}

function Correction({ s, u, fermer, apres }: { s: Piece; u: Unite; fermer: () => void; apres: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const [t, poser] = useState(u.texte)
  const [motif, poserMotif] = useState('')
  const e = useEcrire(case_, (v: { t: string; motif: string }, cle) => appeler('POST /cases/{case}/sources/{source}/corrections', { chemin: { case: case_, source: s.code }, corps: { repere: u.repere, texte: v.t, motif: v.motif, rev_base: s.transcription_rev }, cle }), () => { annoncer(`${u.repere} enregistré dans une nouvelle transcription. L'ancienne reste citée telle quelle.`); apres(); fermer() })
  const identique = t.trim() === u.texte
  return (
    <Modale titre={`${u.texte ? 'Corriger' : 'Transcrire'} ${s.code}, ${u.repere}`} fermer={fermer} large>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate({ t, motif }) }}>
        <p className="secondaire">Contrôlez sur l'original. Le fichier reçu n'est pas modifié.</p>
        <Champ titre="Texte de l'unité">{(p) => <textarea {...p} className="lecture" rows={Math.min(16, Math.max(4, Math.ceil(t.length / 90)))} value={t} onChange={(x) => poser(x.target.value)} autoFocus />}</Champ>
        <Champ titre="Motif" requis aide="Ce qui a été contrôlé, et sur quel support.">{(p) => <input {...p} value={motif} onChange={(x) => poserMotif(x.target.value)} />}</Champ>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={motif.trim().length < 3} enCours={e.isPending}>{identique ? 'Confirmer le texte lu' : 'Enregistrer la correction'}</Bouton></footer>
      </form>
    </Modale>
  )
}

function Examen({ s, unites, de, a, fermer }: { s: Piece; unites: Unite[]; de?: string; a?: string; fermer: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const depart = unites.find((u) => u.repere === de)
  const types = [...new Set(unites.map((u) => u.type))]
  const [type, poserType] = useState(depart?.type ?? types[0])
  const du = unites.filter((u) => u.type === type)
  const [v, poser] = useState({ debut: String(depart?.numero ?? du[0].numero), fin: String(unites.find((u) => u.repere === a)?.numero ?? du[du.length - 1].numero), etat: 'examine' as 'examine' | 'verifie' | 'attendu', note: '' })
  const e = useEcrire(case_, (x: typeof v, cle) => appeler('POST /cases/{case}/coverage', { chemin: { case: case_ }, corps: { source: s.code, unite: type, etat: x.etat, debut: Number(x.debut), fin: Number(x.fin), note: x.note }, cle }), () => { annoncer('Lecture déclarée.'); fermer() })
  const ok = /^\d+$/.test(v.debut) && /^\d+$/.test(v.fin)
  return (
    <Modale titre={`Déclarer une lecture de ${s.code}`} fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate(v) }}>
        <div className="grille-champs">
          <Champ titre="Unité">{(p) => <select {...p} value={type} onChange={(x) => poserType(x.target.value)}>{types.map((t) => <option key={t} value={t}>{libelle(t)}</option>)}</select>}</Champ>
          <Champ titre="De (n°)">{(p) => <input {...p} inputMode="numeric" value={v.debut} onChange={(x) => poser({ ...v, debut: x.target.value })} />}</Champ><Champ titre="À (n°)">{(p) => <input {...p} inputMode="numeric" value={v.fin} onChange={(x) => poser({ ...v, fin: x.target.value })} />}</Champ>
          <Champ titre="Déclaration">{(p) => <select {...p} value={v.etat} onChange={(x) => poser({ ...v, etat: x.target.value as 'examine' })}><option value="examine">Examiné, lu en entier</option><option value="verifie">Vérifié sur l'original</option><option value="attendu">Volume attendu, d'après un bordereau</option></select>}</Champ>
        </div>
        <Champ titre="Note" aide="Obligatoire pour un volume attendu ou une zone illisible.">{(p) => <input {...p} value={v.note} onChange={(x) => poser({ ...v, note: x.target.value })} />}</Champ>
        <p className="secondaire">{pluriel(du.length, 'unité chargée', 'unités chargées')}, du n° {afficherNombre(du[0].numero)} au n° {afficherNombre(du[du.length - 1].numero)}.</p>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={!ok} enCours={e.isPending}>Déclarer</Bouton></footer>
      </form>
    </Modale>
  )
}
