// Client HTTP typé depuis OpenAPI. Seule porte vers le serveur : jeton CSRF, clé d'idempotence, erreurs structurées.
import type { Reponse } from './modeles'
import type { Routes } from './schema'

export const BASE = '/api/v1'

export class ErreurApi extends Error {
  constructor(
    readonly statut: number,
    readonly code: string,
    message: string,
    readonly details: Record<string, unknown> = {},
    readonly correlation = '',
  ) {
    super(message)
  }
  get horsLigne() {
    return this.statut === 0
  }
}

let csrf = ''
export const poserCsrf = (jeton: string | null | undefined) => {
  csrf = jeton ?? ''
}

type Ecouteur = () => void
const surExpiration = new Set<Ecouteur>()
/** Prévenu quand une requête revient « non authentifié » : l'écran garde son état et propose de se reconnecter. */
export function ecouterExpiration(f: Ecouteur) {
  surExpiration.add(f)
  return () => void surExpiration.delete(f)
}

export type Cle = keyof Routes
type SiVide<T, N extends string> = Record<never, never> extends T ? { [K in N]?: T } : { [K in N]: T }
export type Options<K extends Cle> = SiVide<Routes[K]['chemin'], 'chemin'> & SiVide<Routes[K]['requete'], 'requete'> &
  (Routes[K]['corps'] extends undefined ? { corps?: undefined } : { corps: Routes[K]['corps'] }) & { cle?: string; signal?: AbortSignal }

export const nouvelleCle = () => crypto.randomUUID()

export function adresse(chemin: string, parametres: Record<string, unknown> = {}, requete: Record<string, unknown> = {}) {
  const url = chemin.replace(/\{(\w+)\}/g, (_, n: string) => encodeURIComponent(String(parametres[n])))
  const q = new URLSearchParams()
  for (const [k, v] of Object.entries(requete)) {
    if (v === undefined || v === null || v === '') continue
    for (const x of Array.isArray(v) ? v : [v]) q.append(k, String(x))
  }
  const t = q.toString()
  return `${BASE}${url}${t ? `?${t}` : ''}`
}

export function lireErreur(statut: number, corps: unknown): ErreurApi {
  const e = (corps as { erreur?: { code: string; message: string; details?: Record<string, unknown>; correlation?: string } } | null)?.erreur
  if (e) return new ErreurApi(statut, e.code, e.message, e.details ?? {}, e.correlation ?? '')
  return new ErreurApi(statut, 'reponse_illisible', `Réponse inattendue du serveur (${statut}).`)
}

async function envoyer<T>(methode: string, url: string, corps: unknown, cle?: string, signal?: AbortSignal): Promise<T> {
  const entetes: Record<string, string> = { Accept: 'application/json' }
  if (methode !== 'GET') entetes['X-CSRF-Token'] = csrf
  if (cle) entetes['Idempotency-Key'] = cle
  if (corps !== undefined && !(corps instanceof FormData)) entetes['Content-Type'] = 'application/json'
  let r: Response
  try {
    r = await fetch(url, {
      method: methode, headers: entetes, credentials: 'same-origin', signal,
      body: corps === undefined ? undefined : corps instanceof FormData ? corps : JSON.stringify(corps),
    })
  } catch (e) {
    if ((e as Error).name === 'AbortError') throw e
    throw new ErreurApi(0, 'hors_ligne', 'Le serveur local ne répond pas. Vos saisies sont conservées dans cette page.')
  }
  const json: unknown = await r.json().catch(() => null)
  if (!r.ok) {
    const e = lireErreur(r.status, json)
    if (r.status === 401 && !url.endsWith('/session')) surExpiration.forEach((f) => f())
    throw e
  }
  return json as T
}

/** Appel d'une route connue d'OpenAPI : chemin, paramètres et corps sont vérifiés à la compilation. */
export function appeler<K extends Cle>(route: K, o: Options<K>): Promise<Reponse<K>> {
  const i = (route as string).indexOf(' ')
  const p = o as { chemin?: Record<string, unknown>; requete?: Record<string, unknown>; corps?: unknown; cle?: string; signal?: AbortSignal }
  return envoyer<Reponse<K>>((route as string).slice(0, i), adresse((route as string).slice(i + 1), p.chemin, p.requete), p.corps, p.cle, p.signal)
}

/** Opération Mnn.k : la route est composée depuis le catalogue, l'entrée est validée par le serveur. */
export function executerOperation<T>(dossier: string, operation: string, corps: { donnees: unknown; artefact: string | null; rev_base?: number | null; motif?: string }, cle: string) {
  const [m, k] = operation.split('.')
  return envoyer<T>('POST', adresse(`/cases/{case}/modules/${m}/operations/${k}`, { case: dossier }), corps, cle)
}

/** Import avec progression réelle de l'envoi (XHR, seule API qui la donne). */
export function importer<T>(dossier: string, fichier: File, infos: Record<string, unknown>, cle: string, avance: (part: number) => void, signal?: AbortSignal): Promise<T> {
  return new Promise((ok, ko) => {
    const x = new XMLHttpRequest()
    x.open('POST', adresse('/cases/{case}/imports', { case: dossier }))
    x.setRequestHeader('X-CSRF-Token', csrf)
    x.setRequestHeader('Idempotency-Key', cle)
    x.responseType = 'json'
    x.upload.onprogress = (e) => e.lengthComputable && avance(e.loaded / e.total)
    x.onload = () => {
      if (x.status >= 200 && x.status < 300) return ok(x.response as T)
      if (x.status === 401) surExpiration.forEach((f) => f())
      ko(lireErreur(x.status, x.response))
    }
    x.onerror = () => ko(new ErreurApi(0, 'hors_ligne', 'Envoi interrompu : le serveur local ne répond pas.'))
    x.onabort = () => ko(new ErreurApi(0, 'annule', 'Envoi annulé.'))
    signal?.addEventListener('abort', () => x.abort())
    const f = new FormData()
    f.append('fichier', fichier)
    f.append('infos', JSON.stringify(infos))
    x.send(f)
  })
}
