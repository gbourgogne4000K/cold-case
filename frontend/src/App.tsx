import { useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useCallback, useEffect, useMemo, useState } from 'react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { appeler, ecouterExpiration, ErreurApi, poserCsrf } from './api/client'
import type { Profil } from './api/modeles'
import { Chargement, VueErreur } from './composants/base'
import { CtxSession } from './composants/contextes'
import { viderMemoire } from './lib/memoire'
import { Cadre } from './ecrans/Cadre'
import { Connexion, PremierCompte, Reconnexion } from './ecrans/Connexion'
import { Dossiers } from './ecrans/Dossiers'

const ecran = <M, N extends keyof M>(f: () => Promise<M>, nom: N) => lazy(async () => ({ default: (await f())[nom] as React.ComponentType }))
const TableauDeBord = ecran(() => import('./ecrans/TableauDeBord'), 'TableauDeBord')
const Methode = ecran(() => import('./ecrans/Methode'), 'Methode')
const EcranModule = ecran(() => import('./ecrans/FicheModule'), 'EcranModule')
const Bibliotheque = ecran(() => import('./ecrans/Bibliotheque'), 'Bibliotheque')
const Lecteur = ecran(() => import('./ecrans/Lecteur'), 'Lecteur')
const Recherche = ecran(() => import('./ecrans/Recherche'), 'Recherche')
const Assertions = ecran(() => import('./ecrans/Assertions'), 'Assertions')
const Recits = ecran(() => import('./ecrans/Recits'), 'Recits')
const Chronologie = ecran(() => import('./ecrans/Chronologie'), 'Chronologie')
const GrapheDossier = ecran(() => import('./ecrans/GrapheDossier'), 'GrapheDossier')
const AVerifier = ecran(() => import('./ecrans/AVerifier'), 'AVerifier')
const Reconstitution = ecran(() => import('./ecrans/Themes'), 'Reconstitution')
const Medias = ecran(() => import('./ecrans/Themes'), 'Medias')
const Matiere = ecran(() => import('./ecrans/Themes'), 'Matiere')
const Hypotheses = ecran(() => import('./ecrans/Hypotheses'), 'Hypotheses')
const Pistes = ecran(() => import('./ecrans/Pistes'), 'Pistes')
const Agents = ecran(() => import('./ecrans/Agents'), 'Agents')
const Journal = ecran(() => import('./ecrans/Journal'), 'Journal')
const Administration = ecran(() => import('./ecrans/Administration'), 'Administration')
const Comptes = ecran(() => import('./ecrans/Administration'), 'Comptes')
const Evaluations = ecran(() => import('./evaluation/Evaluations'), 'Evaluations')
const UneEvaluation = ecran(() => import('./evaluation/Evaluations'), 'UneEvaluation')
const EcranDepuisDossier = ecran(() => import('./evaluation/DepuisDossier'), 'EcranDepuisDossier')
const EcranPassage = ecran(() => import('./evaluation/Passage'), 'EcranPassage')
const EcranTravail = ecran(() => import('./evaluation/Jugement'), 'EcranTravail')

type Etat = { phase: 'lecture' } | { phase: 'panne'; erreur: unknown } | { phase: 'premier' } | { phase: 'dehors' } | { phase: 'dedans'; profil: Profil }

export function App() {
  const client = useQueryClient()
  const aller = useNavigate()
  const [e, poser] = useState<Etat>({ phase: 'lecture' })
  const [expiree, expirer] = useState(false)
  const entrer = useCallback((p: Profil) => { poserCsrf(p.csrf); poser({ phase: 'dedans', profil: p }) }, [])
  const ouvrir = useCallback(async () => {
    try {
      const s = await appeler('GET /sante', {})
      if (!s.initialise) return poser({ phase: 'premier' })
      entrer(await appeler('GET /session', {}))
    } catch (x) { poser(x instanceof ErreurApi && x.statut === 401 ? { phase: 'dehors' } : { phase: 'panne', erreur: x }) }
  }, [entrer])
  useEffect(() => { void ouvrir() }, [ouvrir])
  useEffect(() => ecouterExpiration(() => expirer(true)), [])
  const sortir = useCallback(() => { viderMemoire(); client.clear(); poserCsrf(''); expirer(false); poser({ phase: 'dehors' }); aller('/') }, [client, aller])
  const quitter = useCallback(() => { void appeler('DELETE /session', {}).catch(() => {}).finally(sortir) }, [sortir])
  const profil = e.phase === 'dedans' ? e.profil : null
  const session = useMemo(() => profil && { profil, quitter, recharger: () => void ouvrir() }, [profil, quitter, ouvrir])

  if (e.phase === 'lecture') return <main className="seul"><Chargement quoi="Ouverture de Cold Case" /></main>
  if (e.phase === 'panne') return <main className="seul"><h1>Cold Case</h1><VueErreur erreur={e.erreur} reessayer={() => { poser({ phase: 'lecture' }); void ouvrir() }} /></main>
  if (e.phase === 'premier') return <PremierCompte apres={entrer} />
  if (!session) return <Connexion apres={entrer} />
  return (
    <CtxSession.Provider value={session}>
      <Suspense fallback={<Chargement quoi="Ouverture de l'écran" />}>
        <Routes>
          <Route path="/" element={<Dossiers />} />
          <Route path="/comptes" element={<Comptes />} />
          <Route path="/evaluations" element={<Evaluations />} />
          <Route path="/evaluations/:campagne" element={<UneEvaluation />} />
          <Route path="/evaluations/:campagne/depuis-dossier" element={<EcranDepuisDossier />} />
          <Route path="/evaluations/:campagne/passage/:code" element={<EcranPassage />} />
          <Route path="/evaluations/:campagne/travail/:code" element={<EcranTravail />} />
          <Route path="/d/:case" element={<Cadre />}>
            <Route index element={<TableauDeBord />} />
            <Route path="methode" element={<Methode />} />
            <Route path="methode/:module" element={<EcranModule />} />
            <Route path="pieces" element={<Bibliotheque />} />
            <Route path="pieces/:code" element={<Lecteur />} />
            <Route path="recherche" element={<Recherche />} />
            <Route path="assertions" element={<Assertions />} />
            <Route path="recits" element={<Recits />} />
            <Route path="chronologie" element={<Chronologie />} />
            <Route path="graphe" element={<GrapheDossier />} />
            <Route path="reconstitution" element={<Reconstitution />} />
            <Route path="medias" element={<Medias />} />
            <Route path="matiere" element={<Matiere />} />
            <Route path="hypotheses" element={<Hypotheses />} />
            <Route path="verifier" element={<AVerifier />} />
            <Route path="pistes" element={<Pistes />} />
            <Route path="agents" element={<Agents />} />
            <Route path="journal" element={<Journal />} />
            <Route path="administration" element={<Administration />} />
            <Route path="*" element={<Navigate to=".." replace />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Suspense>
      {expiree && <Reconnexion login={session.profil.login} apres={(p) => {
        if (p.id !== session.profil.id) { viderMemoire(); client.clear(); aller('/') }
        entrer(p); expirer(false); void client.invalidateQueries()
      }} quitter={sortir} />}
    </CtxSession.Provider>
  )
}
