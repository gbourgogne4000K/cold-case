import { useEffect, useRef } from 'react'

export type Geste = 'passage-suivant' | 'passage-precedent' | 'creer-assertion'
const gestes = new Map<Geste, (() => void)[]>()
/** L'écran le plus récemment ouvert répond au geste. */
export function useGeste(g: Geste, f: (() => void) | undefined) {
  const ref = useRef(f)
  ref.current = f
  const actif = f !== undefined
  useEffect(() => {
    if (!actif) return
    const appel = () => ref.current?.()
    gestes.set(g, [...(gestes.get(g) ?? []), appel])
    return () => void gestes.set(g, (gestes.get(g) ?? []).filter((x) => x !== appel))
  }, [g, actif])
}
export function faire(g: Geste): boolean {
  const f = gestes.get(g)?.at(-1)
  f?.()
  return f !== undefined
}
export const enSaisie = (e: KeyboardEvent) => {
  const t = e.target as HTMLElement
  return t.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)
}
export const RACCOURCIS: [string, string][] = [
  ['Ctrl + K', 'Palette de commandes'], ['/', 'Recherche dans les pièces'], ['n', 'Passage suivant'], ['p', 'Passage précédent'], ['a', 'Créer une assertion depuis le passage sélectionné'],
  ['r', 'Revenir à la vue précédente'], ['b', 'Replier ou déplier la navigation'], ['v', 'Fermer ou rouvrir le volet de preuve'], ['Échap', 'Fermer la fenêtre ou le volet'], ['?', 'Cette aide'],
]
