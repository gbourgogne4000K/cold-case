// Filtres et brouillons gardés le temps de l'onglet, jamais dans l'adresse. Effacés à la déconnexion.
import { useCallback, useEffect, useState } from 'react'

const P = 'cc:'
export function lireMemoire<T>(cle: string, defaut: T): T {
  try { const t = sessionStorage.getItem(P + cle); return t === null ? defaut : (JSON.parse(t) as T) } catch { return defaut }
}
export function ecrireMemoire(cle: string, v: unknown) {
  try { if (v === undefined) sessionStorage.removeItem(P + cle); else sessionStorage.setItem(P + cle, JSON.stringify(v)) } catch { /* stockage plein ou refusé : rien d'essentiel n'y est */ }
}
export function viderMemoire() {
  try { Object.keys(sessionStorage).filter((k) => k.startsWith(P)).forEach((k) => sessionStorage.removeItem(k)) } catch { /* rien à vider */ }
}
/** useState qui survit au rechargement de la page. Changer de clé relit la valeur de la nouvelle clé. */
export function useMemoire<T>(cle: string, defaut: T): [T, (v: T | ((a: T) => T)) => void] {
  const [e, poser] = useState(() => ({ cle, v: lireMemoire(cle, defaut) }))
  const v = e.cle === cle ? e.v : lireMemoire(cle, defaut)
  useEffect(() => { if (e.cle !== cle) poser({ cle, v }) })
  const ecrire = useCallback((n: T | ((a: T) => T)) => poser((a) => {
    const avant = a.cle === cle ? a.v : lireMemoire(cle, defaut)
    const apres = typeof n === 'function' ? (n as (x: T) => T)(avant) : n
    ecrireMemoire(cle, apres)
    return { cle, v: apres }
  }), [cle]) // eslint-disable-line
  return [v, ecrire]
}
