import { useMutation, useQuery, useQueryClient, type UseQueryOptions } from '@tanstack/react-query'
import { useCallback, useRef } from 'react'
import { appeler, nouvelleCle, type Cle, type ErreurApi, type Options } from './client'
import type { Reponse } from './modeles'

type Reglages<K extends Cle> = Omit<UseQueryOptions<Reponse<K>, ErreurApi>, 'queryKey' | 'queryFn'>
/** Lecture d'une route. La clé commence par le dossier : toute écriture dans le dossier rafraîchit ses lectures. */
export function useLire<K extends Cle>(route: K, o: Options<K>, reglages: Reglages<K> = {}) {
  const { chemin, requete } = o as { chemin?: Record<string, unknown>; requete?: Record<string, unknown> }
  return useQuery<Reponse<K>, ErreurApi>({ queryKey: ['api', chemin?.case ?? null, route, chemin, requete], queryFn: ({ signal }) => appeler(route, { ...o, signal }), ...reglages })
}

/** Écriture. Une même intention garde la même clé d'idempotence tant qu'elle n'a pas abouti, même après une coupure. */
export function useEcrire<V, R>(dossier: string | null, action: (v: V, cle: string) => Promise<R>, apres?: (r: R, v: V) => void) {
  const client = useQueryClient()
  const garde = useRef<{ empreinte: string; cle: string } | null>(null)
  return useMutation<R, ErreurApi, V>({
    mutationFn: (v) => {
      const empreinte = JSON.stringify(v, (_, x) => (x instanceof File ? `${x.name}:${x.size}:${x.lastModified}` : x)) ?? ''
      if (garde.current?.empreinte !== empreinte) garde.current = { empreinte, cle: nouvelleCle() }
      return action(v, garde.current.cle)
    },
    onSuccess: (r, v) => { garde.current = null; void client.invalidateQueries({ queryKey: ['api', dossier] }); apres?.(r, v) },
    // Une opération mise en attente change l'état affiché de la méthode.
    onError: (e) => { if (e.code === 'en_attente') void client.invalidateQueries({ queryKey: ['api', dossier] }) },
  })
}

export function useRafraichir(dossier: string) {
  const client = useQueryClient()
  return useCallback(() => void client.invalidateQueries({ queryKey: ['api', dossier] }), [client, dossier])
}
