import { Suspense, useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { useLire } from '../api/requetes'
import type { Dossier } from '../api/modeles'
import { Chargement, Garde, VueErreur } from '../composants/base'
import { CtxDossier, FournisseurPreuve, useDossier, usePreuve, useSession } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { Palette } from '../composants/Palette'
import { SignalReconnaissance } from '../composants/SignalReconnaissance'
import { Volet } from '../composants/Volet'
import { useMemoire } from '../lib/memoire'
import { enSaisie, faire, RACCOURCIS } from '../lib/raccourcis'
import { genreRef, pluriel } from '../lib/texte'

export const ECRANS: [string, string, string][][] = [
  [['', 'Tableau de bord', 'tableau'], ['/methode', 'Méthode', 'methode']],
  [['/pieces', 'Bibliothèque', 'pieces'], ['/recherche', 'Recherche', 'recherche'], ['/assertions', 'Assertions', 'controle'], ['/recits', 'Auditions et écarts', 'recits']],
  [['/chronologie', 'Chronologie', 'temps'], ['/graphe', 'Graphe', 'graphe'], ['/reconstitution', 'Reconstitution', 'lieux'], ['/medias', 'Médias et écrits', 'medias'], ['/matiere', 'Matière et expertises', 'matiere']],
  [['/hypotheses', 'Hypothèses', 'hypotheses'], ['/verifier', 'Pistes à vérifier', 'pistes'], ['/pistes', 'Tests et prédictions', 'controle'], ['/agents', 'Centre des agents', 'agents']],
  [['/journal', 'Journal et révisions', 'journal'], ['/administration', 'Administration', 'reglages']],
]

export function Cadre() {
  const { case: id = '' } = useParams()
  const q = useLire('GET /cases/{case}', { chemin: { case: id } }, { placeholderData: (a) => a })
  if (q.data) return <CtxDossier.Provider value={q.data}><FournisseurPreuve key={id} dossier={id}><Coque d={q.data} enPanne={q.error} /></FournisseurPreuve></CtxDossier.Provider>
  return <main className="seul">{q.error ? <><h1>Dossier</h1><VueErreur erreur={q.error} reessayer={() => void q.refetch()} /><Link to="/">Retour aux dossiers</Link></> : <Chargement quoi="Ouverture du dossier" />}</main>
}

/** Suit le fil du dossier : un changement venu d'un autre membre ou d'une tâche rafraîchit ce qui est affiché. */
function useActivite() {
  const { case_ } = useDossier()
  const client = useQueryClient()
  const dernier = useRef(0)
  const q = useLire('GET /cases/{case}/vues/activite', { chemin: { case: case_ } }, { refetchInterval: (x) => (x.state.error ? 4000 : Object.keys(x.state.data?.taches ?? {}).length ? 3000 : 10_000), refetchIntervalInBackground: false })
  const d = q.data?.dernier ?? 0
  useEffect(() => {
    if (dernier.current && d > dernier.current) void client.invalidateQueries({ queryKey: ['api', case_], predicate: (x) => x.queryKey[2] !== 'GET /cases/{case}/vues/activite' })
    dernier.current = d
  }, [d, client, case_])
  return q
}

function Activite() {
  const { lien } = useDossier()
  const q = useActivite()
  if (q.error) return <span className="activite panne" role="status"><Icone nom="ecart" taille={13} />Serveur injoignable, nouvel essai en cours</span>
  const t = q.data?.taches ?? {}, n = Object.values(t).reduce((a, b) => a + b, 0), actives = t.actif ?? 0
  return <Link to={lien('/agents')} className="activite" title="Ouvrir le centre des agents">{actives > 0 && <span className="tourne" aria-hidden="true" />}{n === 0 ? 'Aucune tâche' : actives ? `${pluriel(actives, 'tâche active', 'tâches actives')}${n > actives ? `, ${n - actives} en attente` : ''}` : pluriel(n, 'tâche en attente', 'tâches en attente')}</Link>
}

function Coque({ d, enPanne }: { d: Dossier; enPanne: unknown }) {
  const { profil, quitter } = useSession()
  const preuve = usePreuve()
  const aller = useNavigate()
  const lieu = useLocation()
  const [replie, replier] = useMemoire('nav-repliee', false)
  const [tiroir, ouvrirTiroir] = useState(false)
  const [palette, ouvrirPalette] = useState(false)
  const [aide, ouvrirAide] = useState(false)
  const contenu = useRef<HTMLElement>(null)
  const { lien } = useDossier()

  // Lien profond vers une preuve : ?ref=A001 ouvre le volet puis quitte l'adresse.
  useEffect(() => {
    const p = new URLSearchParams(lieu.search), r = p.get('ref')
    if (r && genreRef(r)) { preuve.ouvrir(r); p.delete('ref'); aller({ pathname: lieu.pathname, search: p.toString() }, { replace: true }) }
  }, [lieu, preuve, aller])
  // Changement d'écran : remonter en haut et donner le focus au titre, pour le clavier et les lecteurs d'écran.
  const premier = useRef(true)
  useEffect(() => {
    ouvrirTiroir(false)
    if (premier.current) { premier.current = false; return }
    contenu.current?.scrollTo(0, 0)
    requestAnimationFrame(() => contenu.current?.querySelector<HTMLElement>('h1')?.focus({ preventScroll: true }))
  }, [lieu.pathname])

  useEffect(() => {
    const f = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); ouvrirPalette((x) => !x); return }
      if (e.ctrlKey || e.metaKey || e.altKey || e.defaultPrevented || document.querySelector('dialog[open]')) return
      if (e.key === 'Escape') { if (!enSaisie(e)) preuve.fermer(); else (e.target as HTMLElement).blur(); return }
      if (enSaisie(e)) return
      const g: Record<string, () => void> = {
        '/': () => aller(lien('/recherche')), n: () => void faire('passage-suivant'), p: () => void faire('passage-precedent'), a: () => void faire('creer-assertion'),
        r: () => { if (!preuve.revenir()) aller(-1) }, b: () => replier((x) => !x), v: preuve.basculer, '?': () => ouvrirAide(true),
      }
      if (g[e.key]) { e.preventDefault(); g[e.key]() }
    }
    window.addEventListener('keydown', f)
    return () => window.removeEventListener('keydown', f)
  }, [aller, lien, preuve, replier])

  return (
    <div className={`coque ${replie ? 'nav-repliee' : ''} ${preuve.visible ? 'avec-volet' : ''} ${tiroir ? 'tiroir' : ''}`}>
      <a className="evitement" href="#contenu" onClick={(e) => { e.preventDefault(); contenu.current?.focus() }}>Aller au contenu</a>
      <header className="bandeau-haut">
        <button type="button" className="icone-seule menu" aria-label="Navigation" aria-expanded={tiroir} onClick={() => ouvrirTiroir(!tiroir)}><Icone nom="menu" /></button>
        <Link to="/" className="marque" title="Tous les dossiers"><img src="/icone.svg" alt="Cold Case, tous les dossiers" width="22" height="22" /></Link>
        <div className="dossier-courant"><strong title={d.pseudonyme}>{d.pseudonyme}</strong><span title={d.question}>{d.question || 'Question à formuler'}</span></div>
        {d.fictif && <span className="pastille">Fictif</span>}
        <span className="revision" title="Chaque décision avance la révision du dossier">Rév. {d.revision}</span>
        <span className={`pastille mode-${d.mode_traitement}`}>{d.mode_traitement === 'local' ? 'Local' : 'Distant autorisé'}</span>
        <Activite />
        <button type="button" className="commande" onClick={() => ouvrirPalette(true)}><Icone nom="recherche" taille={13} /><span>Commandes</span><kbd>Ctrl K</kbd></button>
        <span className="utilisateur"><span>{profil.nom}</span><button type="button" onClick={quitter}>Quitter</button></span>
      </header>
      <nav className="navigation" aria-label="Écrans du dossier">
        {ECRANS.map((g, i) => <ul key={i}>{g.map(([c, t, ic]) => <li key={c}><NavLink to={lien(c)} end={c === ''} title={replie || preuve.visible ? t : undefined}><Icone nom={ic} /><span>{t}</span></NavLink></li>)}</ul>)}
        <button type="button" className="replier" onClick={() => replier(!replie)} aria-pressed={replie} title={replie ? 'Déplier la navigation' : undefined}><Icone nom="panneau" /><span>Replier</span></button>
      </nav>
      <main id="contenu" ref={contenu} tabIndex={-1} className="contenu">
        {enPanne ? <p className="bandeau ton-revoir"><Icone nom="revoir" />Affichage de la dernière lecture réussie. La liaison avec le serveur reprendra seule.</p> : null}
        <SignalReconnaissance />
        <Garde cle={lieu.pathname}><Suspense fallback={<Chargement quoi="Ouverture de l'écran" />}><Outlet /></Suspense></Garde>
      </main>
      <Volet />
      {palette && <Palette fermer={() => ouvrirPalette(false)} aide={() => { ouvrirPalette(false); ouvrirAide(true) }} />}
      {aide && <Modale titre="Raccourcis clavier" fermer={() => ouvrirAide(false)}><dl className="raccourcis">{RACCOURCIS.map(([k, t]) => <div key={k}><dt><kbd>{k}</kbd></dt><dd>{t}</dd></div>)}</dl></Modale>}
    </div>
  )
}
