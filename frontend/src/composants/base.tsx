import { Component, useId, useState, type ButtonHTMLAttributes, type ReactNode, useContext } from 'react'
import { useNavigate } from 'react-router-dom'
import { ErreurApi } from '../api/client'
import type { Cellule, MentionIA } from '../api/modeles'
import { libelle, mentionIA, ton as tonDe, traduireValidation, type Ton } from '../lib/libelles'
import { genreRef, reperer } from '../lib/texte'
import { CtxDossier, useDossier, usePreuve } from './contextes'
import { Icone } from './Icone'
import { Modale } from './Modale'

export function Etat({ etat, texte, ton }: { etat: string; texte?: string; ton?: Ton }) {
  const t = ton ?? tonDe(etat)
  return <span className={`etat ton-${t}`}><Icone nom={t} taille={12} />{texte ?? libelle(etat)}</span>
}

/** « IA, non relu » : écrit par une IA, et aucune personne ne l'a relu depuis. Ne montre rien pour le reste. */
export function EtiquetteIA({ ia }: { ia: MentionIA | undefined }) {
  return ia ? <Etat etat={`ia_${ia}`} texte={mentionIA(ia)!} ton={ia === 'non_relu' ? 'revoir' : 'neutre'} /> : null
}

/** Référence citable. Passage, pièce ou objet : ouvre le volet de preuve. Opération : ouvre le module. */
export function Ref({ r, texte }: { r: string; texte?: string }) {
  // Hors d'un dossier (bilan de restauration, installation), la référence se lit mais n'ouvre rien.
  return useContext(CtxDossier) ? <RefOuvrable r={r} texte={texte} /> : <span className="code">{texte ?? r}</span>
}
function RefOuvrable({ r, texte }: { r: string; texte?: string }) {
  const preuve = usePreuve()
  const { lien } = useDossier()
  const aller = useNavigate()
  const op = /^([MX]\d\d)\.([1-5])$/.exec(r)
  if (!op && !genreRef(r)) return <span className="code">{texte ?? r}</span>
  return (
    <button type="button" className={r.length > 16 ? 'ref long' : 'ref'} title={op ? `Ouvrir le module ${op[1]}` : `Ouvrir ${r} dans le volet de preuve`}
      onClick={(e) => { e.stopPropagation(); if (op) aller(lien(`/methode/${op[1]}?op=${op[2]}`)); else preuve.ouvrir(r) }}>{texte ?? r}</button>
  )
}

/** Texte du serveur dont les références deviennent cliquables. */
export const Texte = ({ t }: { t: string }) => <>{reperer(t).map((m, i) => (m.ref ? <Ref key={i} r={m.ref} /> : m.texte))}</>

export function ValeurCellule({ c }: { c: Cellule | undefined }) {
  if (c === null || c === undefined || c === '') return <span className="absent">non renseigné</span>
  if (typeof c === 'object') return 'ref' in c ? <Ref r={c.ref} texte={c.texte} /> : <Etat etat={c.etat} texte={c.texte} />
  if (typeof c === 'boolean') return <>{c ? 'oui' : 'non'}</>
  return typeof c === 'number' ? <>{c}</> : <Texte t={c} />
}

export function Bouton({ enCours, children, disabled, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { enCours?: boolean }) {
  return <button type="button" {...p} disabled={disabled || enCours} aria-busy={enCours || undefined}>{enCours && <span className="tourne" aria-hidden="true" />}{children}</button>
}

export const Chargement = ({ quoi = 'Lecture du dossier' }: { quoi?: string }) => <p className="chargement" role="status"><span className="tourne" aria-hidden="true" />{quoi}…</p>

export function Vide({ titre, children, action }: { titre: string; children?: ReactNode; action?: ReactNode }) {
  return <div className="vide"><strong>{titre}</strong>{children && <p>{children}</p>}{action}</div>
}

/** Erreur structurée : message, champs refusés, identifiant à transmettre. Jamais de trace technique. */
export function VueErreur({ erreur, reessayer, champs = true }: { erreur: unknown; reessayer?: () => void; champs?: boolean }) {
  const e = erreur instanceof ErreurApi ? erreur : null
  const detail = (e?.details.champs as { champ: string; message: string }[] | undefined) ?? []
  const attente = e?.code === 'en_attente'
  return (
    <div className={`bandeau ${attente ? 'ton-revoir' : 'ton-ecart'}`} role="alert">
      <Icone nom={attente ? 'revoir' : 'ecart'} />
      <div>
        <p><strong>{attente ? 'En attente. ' : ''}</strong>{e ? <Message t={e.message} /> : "L'affichage a rencontré une erreur. Vos données enregistrées ne sont pas touchées."}</p>
        {champs && detail.length > 0 && <ul>{detail.map((c, i) => <li key={i}>{c.champ.replace(/^donnees\./, '') || 'Formulaire'} : {traduireValidation(c.message)}</li>)}</ul>}
        {e?.correlation && <p className="secondaire">Identifiant de l'incident : <code>{e.correlation}</code></p>}
      </div>
      {reessayer && <button type="button" onClick={reessayer}>Réessayer</button>}
    </div>
  )
}
/** Hors d'un dossier, les références restent du texte simple. */
function Message({ t }: { t: string }) {
  return usePreuve() ? <Texte t={t} /> : <>{t}</>
}

/** Rend une lecture : chargement, erreur avec reprise, puis le contenu. Les données déjà lues restent affichées pendant une reprise. */
export function Lecture<T>({ q, quoi, children }: { q: { data: T | undefined; error: unknown; isPending: boolean; refetch: () => unknown }; quoi?: string; children: (d: T) => ReactNode }) {
  if (q.data !== undefined) return <>{q.error ? <VueErreur erreur={q.error} reessayer={() => void q.refetch()} /> : null}{children(q.data)}</>
  if (q.error) return <VueErreur erreur={q.error} reessayer={() => void q.refetch()} />
  return <Chargement quoi={quoi} />
}

export class Garde extends Component<{ children: ReactNode; cle?: string }, { erreur: unknown }> {
  state = { erreur: null as unknown }
  static getDerivedStateFromError(erreur: unknown) { return { erreur } }
  componentDidUpdate(p: { cle?: string }) { if (p.cle !== this.props.cle && this.state.erreur) this.setState({ erreur: null }) }
  render() { return this.state.erreur ? <VueErreur erreur={this.state.erreur} reessayer={() => this.setState({ erreur: null })} /> : this.props.children }
}

/** Onglets au clavier : flèches, Début, Fin. */
export function Onglets<K extends string>({ onglets, actif, choisir, nom }: { onglets: { cle: K; titre: string; compte?: number }[]; actif: K; choisir: (k: K) => void; nom: string }) {
  return (
    <div className="onglets" role="tablist" aria-label={nom} onKeyDown={(e) => {
      const i = onglets.findIndex((o) => o.cle === actif)
      const j = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? onglets.length - 1 : null
      if (j === null) return
      e.preventDefault()
      const k = (j + onglets.length) % onglets.length
      choisir(onglets[k].cle)
      ;(e.currentTarget.children[k] as HTMLElement).focus()
    }}>
      {onglets.map((o) => (
        <button type="button" key={o.cle} role="tab" aria-selected={o.cle === actif} tabIndex={o.cle === actif ? 0 : -1} onClick={() => choisir(o.cle)}>
          {o.titre}{o.compte !== undefined && <span className="compte">{o.compte}</span>}
        </button>
      ))}
    </div>
  )
}

export function Champ({ titre, aide, erreur, requis, children }: { titre: string; aide?: string; erreur?: string; requis?: boolean; children: (p: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean }) => ReactNode }) {
  const id = useId()
  return (
    <div className={erreur ? 'champ en-erreur' : 'champ'}>
      <label htmlFor={id}>{titre}{requis && <span className="requis"> (requis)</span>}</label>
      {children({ id, 'aria-describedby': erreur || aide ? `${id}-a` : undefined, 'aria-invalid': erreur ? true : undefined })}
      {(erreur || aide) && <p id={`${id}-a`} className={erreur ? 'erreur-champ' : 'aide'}>{erreur ?? aide}</p>}
    </div>
  )
}

/** Confirmation explicite, avec motif si le geste en exige un. */
export function Confirmation({ titre, children, action, danger, motif: avecMotif, confirmer, fermer, enCours, erreur, coche }: {
  titre: string; children?: ReactNode; action: string; danger?: boolean; motif?: string; confirmer: (motif: string) => void; fermer: () => void; enCours?: boolean; erreur?: unknown; coche?: string
}) {
  const [motif, poser] = useState('')
  const [vu, cocher] = useState(false)
  const pret = (!avecMotif || motif.trim().length >= 3) && (!coche || vu)
  return (
    <Modale titre={titre} fermer={fermer}>
      <form onSubmit={(e) => { e.preventDefault(); if (pret) confirmer(motif.trim()) }}>
        {children}
        {avecMotif && <Champ titre={avecMotif} requis aide="Trois caractères au moins. Le motif est conservé au journal.">{(p) => <textarea {...p} rows={2} value={motif} onChange={(e) => poser(e.target.value)} autoFocus />}</Champ>}
        {coche && <label className="coche"><input type="checkbox" checked={vu} onChange={(e) => cocher(e.target.checked)} />{coche}</label>}
        {erreur ? <VueErreur erreur={erreur} /> : null}
        <footer className="actions">
          <button type="button" onClick={fermer}>Annuler</button>
          <Bouton type="submit" className={danger ? 'principal danger' : 'principal'} disabled={!pret} enCours={enCours}>{action}</Bouton>
        </footer>
      </form>
    </Modale>
  )
}
