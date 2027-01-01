import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { ErreurApi, importer, nouvelleCle } from '../api/client'
import type { Bibliotheque as TBiblio, Piece } from '../api/modeles'
import { useLire, useRafraichir } from '../api/requetes'
import { Champ, Etat, Lecture, Onglets, Ref, Texte, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { BoutonCsv } from '../composants/Tableau'
import { libelle, libelleMin } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherNombre, afficherTaille } from '../lib/nombres'
import { pluriel, reduire } from '../lib/texte'
import { Bandes } from '../vues/Espace'
import { LignesLues } from './LignesLues'
import { PageTitre } from './commun'
import { Effacement, GestePiece } from './GestesPiece'

export const DROITS = ['indetermine', 'public', 'autorise', 'restreint', 'extrait', 'mention'] as const
export const NATURES = ['original_recu', 'original', 'reproduction', 'scan', 'transcription', 'traduction', 'extrait', 'resume', 'edition'] as const
type Vue = 'pieces' | 'couverture' | 'reserves' | 'hors'

export function Bibliotheque() {
  const { case_, peut } = useDossier()
  const [params, changer] = useSearchParams()
  const q = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const vue = (params.get('vue') as Vue) ?? 'pieces'
  const precedente = params.get('remplace')
  const onglets: { cle: Vue; titre: string; compte?: number }[] = [{ cle: 'pieces', titre: 'Pièces', compte: q.data?.sources.length }, { cle: 'couverture', titre: 'Couverture' }, { cle: 'reserves', titre: 'Réservées', compte: q.data?.reserves.length }]
  if (peut('decider')) onglets.push({ cle: 'hors', titre: 'Hors circuit' })
  return (
    <div className="page">
      <PageTitre titre="Bibliothèque">Chaque pièce garde son original, son empreinte et toutes ses transcriptions.</PageTitre>
      {peut('ecrire') && <Import precedente={precedente} finPrecedente={() => changer({}, { replace: true })} />}
      <Onglets nom="Bibliothèque" onglets={onglets} actif={vue} choisir={(v) => changer(v === 'pieces' ? {} : { vue: v }, { replace: true })} />
      <Lecture q={q} quoi="Lecture de la bibliothèque">{(b) => vue === 'pieces' ? <Pieces b={b} /> : vue === 'couverture' ? <><LignesLues /><h2>Ce que les personnes ont lu</h2><Couverture /></> : vue === 'reserves' ? <Reserves b={b} /> : <HorsCircuit />}</Lecture>
    </div>
  )
}

// --- Import -----------------------------------------------------------------------------------------
type Etape = 'attente' | 'envoi' | 'lecture' | 'fait' | 'echec' | 'annule'
interface Envoi { id: number; fichier: File; cle: string; etape: Etape; part: number; resultat?: { source: string; nouveau: boolean; etat: string; reserve?: string; avertissements?: string[]; impacts?: string[] }; erreur?: ErreurApi; infos: Record<string, unknown> }
let numero = 1

const TRANSMISSIBLES = ['public', 'autorise', 'extrait']
function Import({ precedente, finPrecedente }: { precedente: string | null; finPrecedente: () => void }) {
  const { case_, dossier } = useDossier()
  const distant = dossier.mode_traitement === 'distant'
  const rafraichir = useRafraichir(case_)
  const [file, poser] = useState<Envoi[]>([])
  const [survol, survoler] = useState(false)
  const [options, regler] = useMemoire(`import:${case_}`, { droit: 'indetermine', nature_version: 'original_recu', detenteur: '', provenance: '', reserver: false, non_lue: false, motif_reserve: '', transmissible: false })
  const actif = useRef<AbortController | null>(null)
  const entree = useRef<HTMLInputElement>(null)
  const maj = useCallback((id: number, x: Partial<Envoi>) => poser((l) => l.map((e) => (e.id === id ? { ...e, ...x } : e))), [])
  const courant = file.find((e) => e.etape === 'envoi' || e.etape === 'lecture')
  // Une pièce à la fois : le serveur sérialise les écritures d'un dossier.
  useEffect(() => {
    const e = courant ? undefined : file.find((x) => x.etape === 'attente')
    if (!e) return
    const c = new AbortController()
    actif.current = c
    maj(e.id, { etape: 'envoi', part: 0 })
    importer<NonNullable<Envoi['resultat']>>(case_, e.fichier, e.infos, e.cle, (part) => maj(e.id, { part, etape: part >= 1 ? 'lecture' : 'envoi' }), c.signal)
      .then((resultat) => { maj(e.id, { etape: 'fait', resultat, part: 1 }); rafraichir() })
      .catch((x: ErreurApi) => maj(e.id, { etape: x.code === 'annule' ? 'annule' : 'echec', erreur: x }))
  }, [file, courant, case_, maj, rafraichir])
  const ajouter = (fs: FileList | File[]) => {
    const liste = [...fs]
    if (!liste.length) return
    const infos = Object.fromEntries(Object.entries({ ...options, motif_reserve: options.reserver ? options.motif_reserve : '', non_lue: options.reserver && options.non_lue ? true : '', transmissible: distant && options.transmissible && TRANSMISSIBLES.includes(options.droit) ? true : '', ...(precedente && liste.length === 1 ? { precedente } : {}) }).filter(([, v]) => v !== ''))
    poser((l) => [...l, ...liste.map((fichier): Envoi => ({ id: numero++, fichier, cle: nouvelleCle(), etape: 'attente', part: 0, infos }))])
    if (precedente) finPrecedente()
  }
  const faits = file.filter((e) => e.etape === 'fait').length, restent = file.filter((e) => ['attente', 'envoi', 'lecture'].includes(e.etape)).length
  return (
    <section className="import" aria-label="Importer des pièces">
      {precedente && <p className="bandeau ton-info"><Icone nom="info" />Le prochain fichier choisi remplacera {precedente} comme version courante. L'ancienne reste consultable. <button type="button" className="lien" onClick={finPrecedente}>Annuler ce rattachement</button></p>}
      <div className={`depot ${survol ? 'survol' : ''}`} onDragOver={(e) => { e.preventDefault(); survoler(true) }} onDragLeave={() => survoler(false)} onDrop={(e) => { e.preventDefault(); survoler(false); ajouter(e.dataTransfer.files) }}>
        <div><button type="button" className="principal" onClick={() => entree.current?.click()}>{precedente ? 'Choisir la nouvelle version' : 'Importer des fichiers'}</button><span className="secondaire">ou déposez-les ici. Texte, CSV, PDF, Word, Excel, image, son, vidéo.</span>
          <input ref={entree} type="file" multiple={!precedente} className="hors-ecran" tabIndex={-1} aria-label="Fichiers à importer" onChange={(e) => { ajouter(e.target.files ?? []); e.target.value = '' }} /></div>
        <details><summary>Réglages appliqués à ces fichiers : droit {libelleMin(options.droit)}{distant ? (options.transmissible && TRANSMISSIBLES.includes(options.droit) ? ', lisibles par les agents' : ', non lisibles par les agents') : ''}{options.reserver ? ', pièces réservées' : ''}</summary>
          <div className="grille-champs">
            <Champ titre="Droit d'usage" aide="Indéterminé bloque toute transmission.">{(p) => <select {...p} value={options.droit} onChange={(e) => regler((o) => ({ ...o, droit: e.target.value }))}>{DROITS.map((d) => <option key={d} value={d}>{libelle(d)}</option>)}</select>}</Champ>
            <Champ titre="Nature">{(p) => <select {...p} value={options.nature_version} onChange={(e) => regler((o) => ({ ...o, nature_version: e.target.value }))}>{NATURES.map((d) => <option key={d} value={d}>{libelle(d)}</option>)}</select>}</Champ>
            <Champ titre="Détenteur">{(p) => <input {...p} value={options.detenteur} onChange={(e) => regler((o) => ({ ...o, detenteur: e.target.value }))} />}</Champ>
            <Champ titre="Provenance">{(p) => <input {...p} value={options.provenance} onChange={(e) => regler((o) => ({ ...o, provenance: e.target.value }))} />}</Champ>
          </div>
          {distant && <label className="coche"><input type="checkbox" checked={!!options.transmissible && TRANSMISSIBLES.includes(options.droit)} onChange={(e) => regler((o) => ({ ...o, transmissible: e.target.checked, droit: e.target.checked && !TRANSMISSIBLES.includes(o.droit) ? 'autorise' : o.droit }))} /><span>Les agents peuvent lire ces fichiers<span className="aide">Leur texte pourra partir vers l'IA choisie, après votre accord à chaque lancement. Le droit passe à « autorisé » s'il était indéterminé.</span></span></label>}
          <label className="coche"><input type="checkbox" checked={options.reserver} onChange={(e) => regler((o) => ({ ...o, reserver: e.target.checked }))} /><span>Réserver ces pièces<span className="aide">Ni lecture, ni index, ni titre visible avant le gel d'une prédiction puis une révélation.</span></span></label>
          {options.reserver && <label className="coche"><input type="checkbox" checked={options.non_lue} onChange={(e) => regler((o) => ({ ...o, non_lue: e.target.checked }))} /><span>Je n'ai pas pris connaissance du contenu de ces fichiers<span className="aide">Sans cette déclaration, vous êtes réputé les avoir vus et vos prédictions à leur sujet seront rétrospectives.</span></span></label>}
          {options.reserver && <Champ titre="Motif de la réserve">{(p) => <input {...p} value={options.motif_reserve} onChange={(e) => regler((o) => ({ ...o, motif_reserve: e.target.value }))} />}</Champ>}
        </details>
      </div>
      {file.length > 0 && (
        <div className="envois">
          <p role="status"><strong>{restent ? `Import en cours : ${faits} sur ${file.length}` : `Import terminé : ${pluriel(faits, 'fichier traité', 'fichiers traités')} sur ${file.length}`}</strong>
            {restent > 0 ? <button type="button" className="discret" onClick={() => { poser((l) => l.map((e) => (e.etape === 'attente' ? { ...e, etape: 'annule' } : e))); actif.current?.abort() }}>Tout annuler</button> : <button type="button" className="discret" onClick={() => poser([])}>Effacer la liste</button>}</p>
          <ul>{file.map((e) => (
            <li key={e.id}><span className="nom-fichier">{e.fichier.name}</span><span className="secondaire">{afficherTaille(e.fichier.size)}</span>
              {e.etape === 'attente' && <Etat etat="en_attente" texte="Dans la file" ton="neutre" />}
              {e.etape === 'envoi' && <progress value={e.part} max={1} aria-label={`Envoi de ${e.fichier.name}`} />}
              {e.etape === 'lecture' && <span className="chargement"><span className="tourne" />Lecture du contenu</span>}
              {e.etape === 'annule' && <Etat etat="annule" texte="Annulé" ton="neutre" />}
              {e.etape === 'fait' && e.resultat && <span className="suite">{e.resultat.reserve ? <Etat etat="reservee" texte={`Réservée sous ${e.resultat.reserve}`} /> : <Ref r={e.resultat.source} />}{!e.resultat.nouveau && <Etat etat="doublon" texte="Doublon : mêmes octets, aucune nouvelle pièce" ton="revoir" />}{!e.resultat.reserve && <Etat etat={e.resultat.etat} />}{e.resultat.impacts && e.resultat.impacts.length > 0 && <Etat etat="a_reexaminer" texte={`${pluriel(e.resultat.impacts.length, 'élément')} à réexaminer`} />}</span>}
              {e.etape === 'echec' && <span className="erreur-envoi"><Etat etat="echoue" /><span><Texte t={e.erreur!.message} />{e.erreur!.correlation && <span className="secondaire"> Incident {e.erreur!.correlation}</span>}</span></span>}
              {/* La même clé est réutilisée : un envoi déjà reçu n'est pas compté deux fois. */}
              {(e.etape === 'echec' || e.etape === 'annule') && <button type="button" onClick={() => maj(e.id, { etape: 'attente', erreur: undefined, part: 0 })}>Réessayer</button>}
              {(e.resultat?.avertissements ?? []).map((a) => <span key={a} className="avertissement"><Icone nom="revoir" taille={12} />{a}</span>)}
            </li>))}</ul>
        </div>)}
    </section>
  )
}

// --- Pièces -----------------------------------------------------------------------------------------
const aLire = (s: Piece) => ['partiel', 'illisible', 'non_reconnu'].includes(s.etat)
function Pieces({ b }: { b: TBiblio }) {
  const { case_, lien } = useDossier()
  const aller = useNavigate()
  const { ouvrir } = usePreuve()
  const [params, changer] = useSearchParams()
  const [q, chercher] = useMemoire(`pieces-q:${case_}`, '')
  const [f, filtrer] = useMemoire(`pieces-f:${case_}`, { droit: '', etat: '' })
  const support = params.get('support') ?? ''
  const remplacees = useMemo(() => new Map(b.sources.filter((s) => s.precedente).map((s) => [s.precedente!, s.code])), [b])
  const mots = reduire(q).split(/\s+/).filter(Boolean)
  const vues = b.sources.filter((s) => (!support || s.support === support) && (!f.droit || s.droit === f.droit) && (!f.etat || (f.etat === 'a_lire' ? aLire(s) : f.etat === 'doublon' ? s.acquisitions > 1 : f.etat === 'remplacee' ? remplacees.has(s.code) : s.etat === f.etat))
    && mots.every((m) => reduire([s.code, s.titre, s.cote, s.producteur, s.date_document].join(' ')).includes(m)))
  if (!b.sources.length) return <Vide titre="Aucune pièce dans ce dossier">Commencez par importer un lot. Vous verrez aussitôt les doublons, les pages sans texte et les formats non lus.</Vide>
  const filtre = support || f.droit || f.etat || q
  return (
    <>
      <div className="barre-filtres">
        <input type="search" value={q} onChange={(e) => chercher(e.target.value)} placeholder="Titre, cote, producteur, code" aria-label="Filtrer les pièces" />
        <label>Support <select value={support} onChange={(e) => changer(e.target.value ? { support: e.target.value } : {}, { replace: true })}><option value="">Tous</option>{[...new Set(b.sources.map((s) => s.support))].sort().map((s) => <option key={s} value={s}>{libelle(s)}</option>)}</select></label>
        <label>Droit <select value={f.droit} onChange={(e) => filtrer((x) => ({ ...x, droit: e.target.value }))}><option value="">Tous</option>{DROITS.map((d) => <option key={d} value={d}>{libelle(d)}</option>)}</select></label>
        <label>État <select value={f.etat} onChange={(e) => filtrer((x) => ({ ...x, etat: e.target.value }))}><option value="">Tous</option><option value="a_lire">Lecture à compléter</option><option value="doublon">Reçues plusieurs fois</option><option value="remplacee">Remplacées</option><option value="pret">Prêtes</option></select></label>
        <span className="secondaire" role="status">{vues.length === b.sources.length ? pluriel(vues.length, 'pièce') : `${vues.length} sur ${pluriel(b.sources.length, 'pièce')}`}</span>
        {filtre && <button type="button" className="lien" onClick={() => { chercher(''); filtrer({ droit: '', etat: '' }); changer({}, { replace: true }) }}>Effacer les filtres</button>}
        <BoutonCsv nom="pieces" colonnes={['Code', 'Titre', 'Support', 'État', 'Droit', 'Cote', 'Producteur', 'Date', 'Remises', 'SHA-256']} lignes={vues.map((s) => [s.code, s.titre, libelle(s.support), libelle(s.etat), libelle(s.droit), s.cote, s.producteur, s.date_document, s.acquisitions, s.sha256])} />
      </div>
      <div className="defile" tabIndex={0} role="region" aria-label="Pièces"><table className="pieces">
        <thead><tr><th scope="col">Code</th><th scope="col">Titre</th><th scope="col">Support</th><th scope="col">État</th><th scope="col">Droit</th><th scope="col">Cote, date</th><th scope="col"><span className="hors-ecran">Détails</span></th></tr></thead>
        <tbody>{vues.slice(0, 500).map((s) => (
          <tr key={s.code} className="cliquable" onClick={() => aller(lien(`/pieces/${s.code}`))}>
            <td><code>{s.code}</code></td>
            <td><Link to={lien(`/pieces/${s.code}`)} onClick={(e) => e.stopPropagation()}>{s.titre}</Link>{s.precedente && <span className="secondaire">remplace {s.precedente}</span>}{remplacees.has(s.code) && <span className="secondaire">remplacée par {remplacees.get(s.code)}</span>}{s.parent && <span className="secondaire">extraite de {s.parent}</span>}</td>
            <td>{libelle(s.support)}</td>
            <td><span className="suite"><Etat etat={s.etat} />{s.acquisitions > 1 && <Etat etat="doublon" texte={`Reçue ${s.acquisitions} fois`} ton="neutre" />}</span></td>
            <td>{libelle(s.droit)}{s.restreinte && <span className="secondaire">accès nominatif</span>}</td>
            <td>{[s.cote, s.date_document].filter(Boolean).join(', ') || <span className="absent">non renseignées</span>}</td>
            <td><button type="button" className="icone-seule" aria-label={`Détails de ${s.code}`} onClick={(e) => { e.stopPropagation(); ouvrir(s.code) }}><Icone nom="info" /></button></td>
          </tr>))}</tbody></table></div>
      {!vues.length && <p className="absent">Aucune pièce ne correspond à ces filtres.</p>}
      {vues.length > 500 && <p className="secondaire">500 premières pièces affichées. Précisez le filtre pour atteindre les autres ; l'export contient tout.</p>}
    </>
  )
}

function Couverture() {
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/coverage', { chemin: { case: case_ } })
  const [n, plus] = useState(20)
  return (
    <Lecture q={q} quoi="Mesure de la couverture">{({ pieces }) => pieces.length === 0 ? <Vide titre="Rien à mesurer">La couverture apparaît avec la première pièce importée.</Vide> : (
      <>
        <p className="secondaire">Reçu et indexé sont constatés. Examiné, vérifié et attendu sont déclarés par une personne, dans le lecteur ou avec M07.</p>
        {pieces.slice(0, n).map((p) => <section key={p.source} className="couverture-piece">{p.bilans.map((b) => (
          <div key={b.unite}>
            <Bandes b={{ type: 'bandes', titre: `${p.source} · ${p.titre}`, unite: b.unite, total: b.attendu, pistes: [['attendu', 'attendu'], ['recu', 'reçu'], ['indexe', 'indexé'], ['examine', 'examiné'], ['verifie', 'vérifié']].filter(([k]) => k !== 'attendu' || b.attendu !== null).map(([k, nom]) => ({ nom, plages: b.plages[k] ?? [] })).concat(b.illisibles.length ? [{ nom: 'sans texte', plages: b.illisibles }] : [], b.manquants.length ? [{ nom: 'manquant', plages: b.manquants }] : [], [{ nom: 'reste à lire', plages: b.restants }]) }} />
            <p className="secondaire">{b.pourcentage_examine !== null ? `Examiné : ${afficherNombre(b.pourcentage_examine)} % de l'attendu.` : 'Part examinée non calculable tant que le total attendu n’est pas déclaré.'} {b.reprise && <Link to={lien(`/pieces/${p.source}${b.reprise.repere ? `?rep=${encodeURIComponent(b.reprise.repere)}` : ''}`)}>Reprendre à {b.reprise.repere ?? b.reprise.debut}</Link>}</p>
          </div>))}</section>)}
        {pieces.length > n && <button type="button" onClick={() => plus(n + 20)}>Afficher {Math.min(20, pieces.length - n)} pièces de plus</button>}
      </>)}</Lecture>
  )
}

function Reserves({ b }: { b: TBiblio }) {
  const { lien } = useDossier()
  if (!b.reserves.length) return <Vide titre="Aucune pièce réservée">Cochez « Réserver ces pièces » à l'import pour écrire une prédiction avant de lire.</Vide>
  return (
    <>
      <p className="secondaire">Une pièce réservée ne montre ni son titre, ni son nom de fichier, ni son contenu. Elle se révèle après le gel de la prédiction qui la vise.</p>
      <table><thead><tr><th scope="col">Réserve</th><th scope="col">État</th><th scope="col">Prédiction rattachée</th><th scope="col">Pièce</th></tr></thead>
        <tbody>{b.reserves.map((r) => <tr key={r.code}><td><code>{r.code}</code></td><td><Etat etat={r.etat} /></td><td>{r.test ? <Ref r={r.test} /> : <span className="absent">aucune pour l'instant</span>}</td><td>{r.source ? <Ref r={r.source} /> : <Link to={lien('/pistes')}>Geler puis révéler dans Tests et prédictions</Link>}</td></tr>)}</tbody></table>
    </>
  )
}

function HorsCircuit() {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/hors-circuit', { chemin: { case: case_ } })
  return <Lecture q={q}>{({ pieces }) => pieces.length === 0 ? <Vide titre="Aucune pièce écartée">Les pièces retirées ou mises en quarantaine par le contrôle d'import apparaissent ici, avec leur motif.</Vide> : (
    <table><thead><tr><th scope="col">Code</th><th scope="col">Titre</th><th scope="col">État</th><th scope="col">Motif</th><th scope="col"><span className="hors-ecran">Action</span></th></tr></thead><tbody>{pieces.map((p) => <tr key={p.code}><td><code>{p.code}</code></td><td>{p.titre}</td><td><Etat etat={p.etat} /></td><td>{p.motif}</td><td>{p.etat === 'retire' ? <span className="suite"><GestePiece code={p.code} geste="retablissement" /><Effacement code={p.code} /></span> : <GestePiece code={p.code} geste="relecture" />}</td></tr>)}</tbody></table>)}</Lecture>
}
