// États partagés de l'écran : session, dossier, volet de preuve, passage retenu, annonces et confirmations.
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { useMemoire } from '../lib/memoire'
import type { Dossier, Profil, Role } from '../api/modeles'

export interface Session { profil: Profil; quitter: () => void; recharger: () => void }
export const CtxSession = createContext<Session | null>(null)
export const useSession = () => useContext(CtxSession)!

const PERMISSIONS: Record<Role, string> = {
  responsable: 'lire ecrire revoir decider administrer exporter lancer', analyste: 'lire ecrire lancer', relecteur: 'lire revoir', consultation: 'lire', service: 'lire',
}
export type Action = 'ecrire' | 'revoir' | 'decider' | 'administrer' | 'exporter' | 'lancer'
/** Le serveur décide ; l'interface s'en sert pour ne pas proposer un geste qui serait refusé. */
export const rolePeut = (r: Role, a: Action) => PERMISSIONS[r].split(' ').includes(a)

export const CtxDossier = createContext<Dossier | null>(null)
export function useDossier() {
  const d = useContext(CtxDossier)!
  return { dossier: d, case_: d.id, peut: (a: Action) => rolePeut(d.role, a), lien: (c: string) => `/d/${d.id}${c}` }
}

// --- Volet de preuve et passage retenu --------------------------------------------------------------
export interface PassageRetenu { ref: string; texte: string }
interface Preuve {
  pile: string[]; courant: string | null; visible: boolean
  ouvrir: (ref: string) => void; revenir: () => boolean; fermer: () => void; basculer: () => void
  passage: PassageRetenu | null; retenir: (p: PassageRetenu | null) => void
}
const CtxPreuve = createContext<Preuve | null>(null)
export const usePreuve = () => useContext(CtxPreuve)!
export function FournisseurPreuve({ dossier, children }: { dossier: string; children: ReactNode }) {
  const [pile, poserPile] = useMemoire<string[]>(`preuve:${dossier}`, [])
  const [visible, poserVisible] = useMemoire<boolean>(`volet:${dossier}`, pile.length > 0)
  const [passage, retenir] = useMemoire<PassageRetenu | null>(`passage:${dossier}`, null)
  const ouvrir = useCallback((ref: string) => { poserPile((p) => (p.at(-1) === ref ? p : [...p.slice(-19), ref])); poserVisible(true) }, [poserPile, poserVisible])
  const fermer = useCallback(() => poserVisible(false), [poserVisible])
  const basculer = useCallback(() => poserVisible((v) => !v), [poserVisible])
  const revenir = useCallback(() => {
    if (!visible || pile.length < 2) return false
    poserPile((p) => p.slice(0, -1))
    return true
  }, [pile.length, visible, poserPile])
  const v = useMemo(() => ({ pile, courant: pile.at(-1) ?? null, visible: visible && pile.length > 0, ouvrir, revenir, fermer, basculer, passage, retenir }), [pile, visible, ouvrir, revenir, fermer, basculer, passage, retenir])
  return <CtxPreuve.Provider value={v}>{children}</CtxPreuve.Provider>
}

// --- Annonces ---------------------------------------------------------------------------------------
export interface Annonce { id: number; texte: string; ton: 'controle' | 'ecart' | 'revoir' | 'info' }
const CtxAnnonces = createContext<(texte: string, ton?: Annonce['ton']) => void>(() => {})
export const useAnnoncer = () => useContext(CtxAnnonces)
let suivante = 1
export function FournisseurAnnonces({ children }: { children: ReactNode }) {
  const [liste, poser] = useState<Annonce[]>([])
  const annoncer = useCallback((texte: string, ton: Annonce['ton'] = 'controle') => {
    const id = suivante++
    poser((l) => [...l.slice(-1), { id, texte, ton }])
    setTimeout(() => poser((l) => l.filter((a) => a.id !== id)), ton === 'ecart' ? 12000 : 5000)
  }, [])
  return (
    <CtxAnnonces.Provider value={annoncer}>
      {children}
      <div className="annonces" role="status" aria-live="polite">
        {liste.map((a) => (
          <div key={a.id} className={`annonce ton-${a.ton}`}>
            <span>{a.texte}</span>
            <button type="button" className="discret" onClick={() => poser((l) => l.filter((x) => x.id !== a.id))}>Fermer</button>
          </div>
        ))}
      </div>
    </CtxAnnonces.Provider>
  )
}
