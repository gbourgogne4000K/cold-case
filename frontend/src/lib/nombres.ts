// Nombres et temps transportés par l'API : entier, « 91/2 », null (inconnu) ou « libre ». Ici on affiche ; aucune décision ne se prend en flottant.
import type { Nombre } from '../api/modeles'

/** Position à l'écran. Le flottant ne sert qu'au dessin. */
export function versFlottant(v: Nombre | null | undefined): number | null {
  if (v === null || v === undefined || v === '' || v === 'libre') return null
  if (typeof v === 'number') return Number.isFinite(v) ? v : null
  const m = /^\s*([+-]?\d+(?:[.,]\d+)?)(?:\/(\d+))?\s*$/.exec(v)
  if (!m) return null
  const n = Number(m[1].replace(',', '.')) / (m[2] ? Number(m[2]) : 1)
  return Number.isFinite(n) ? n : null
}

const fin = (t: string) => t.replace(/(,\d*?)0+$/, '$1').replace(/,$/, '')

/** « 91/2 » devient « 45,5 » ; un rationnel sans écriture décimale courte reste une fraction. */
export function afficherNombre(v: Nombre | null | undefined, unite = ''): string {
  if (v === null || v === undefined) return 'inconnu'
  if (v === 'libre') return 'libre'
  const suite = unite ? `\u00a0${unite}` : ''
  if (typeof v === 'string') {
    const m = /^([+-]?\d+)\/(\d+)$/.exec(v)
    if (!m) return v.replace('.', ',') + suite
    let d = Number(m[2])
    for (const p of [2, 5]) while (d % p === 0) d /= p
    if (d !== 1) return v + suite
  }
  const n = versFlottant(v)
  if (n === null) return String(v)
  const [ent, dec] = Math.abs(n).toFixed(6).split('.')
  return (n < 0 ? '-' : '') + fin(`${ent.replace(/\B(?=(\d{3})+$)/g, '\u202f')},${dec}`) + suite
}

const deux = (n: number) => String(n).padStart(2, '0')

export interface Origine { jours: number; secondes: number; date: string }
/** Lit l'heure civile écrite dans l'ISO, sans la convertir dans le fuseau du navigateur. */
export function lireOrigine(iso: string | null | undefined): Origine | null {
  const m = /^(\d{4})-(\d\d)-(\d\d)(?:[T ](\d\d):(\d\d)(?::(\d\d(?:\.\d+)?))?)?/.exec(iso ?? '')
  if (!m) return null
  return { jours: Date.UTC(+m[1], +m[2] - 1, +m[3]) / 86_400_000, secondes: +(m[4] ?? 0) * 3600 + +(m[5] ?? 0) * 60 + +(m[6] ?? 0), date: `${m[3]}/${m[2]}/${m[1]}` }
}

function decouper(total: number) {
  const ms = Math.round(total * 1000)
  const jour = Math.floor(ms / 86_400_000)
  let r = ms - jour * 86_400_000
  const h = Math.floor(r / 3_600_000); r -= h * 3_600_000
  const m = Math.floor(r / 60_000); r -= m * 60_000
  return { jour, h, m, s: r / 1000 }
}

const secondesEcrites = (s: number) => (Number.isInteger(s) ? deux(s) : fin(s.toFixed(3).replace('.', ',')).padStart(2, '0'))

/** Secondes depuis l'origine vers « 21 h 04 min 30 s », avec la date ou « (+1 j) » si le jour change. */
export function afficherInstant(v: Nombre | null | undefined, origine: string | null, avecDate = false): string {
  const n = versFlottant(v)
  if (n === null) return 'inconnu'
  const o = lireOrigine(origine)
  const { jour, h, m, s } = decouper(n + (o?.secondes ?? 0))
  const heure = `${h}\u00a0h\u00a0${deux(m)}` + (s ? `\u00a0min\u00a0${secondesEcrites(s)}\u00a0s` : '')
  if (avecDate && o) return `${new Date((o.jours + jour) * 86_400_000).toLocaleDateString('fr-FR', { timeZone: 'UTC' })}, ${heure}`
  return heure + (jour ? ` (${jour > 0 ? '+' : '-'}${Math.abs(jour)}\u00a0j)` : '')
}

export function afficherDuree(v: Nombre | null | undefined): string {
  const n = versFlottant(v)
  if (n === null) return v === 'libre' ? 'libre' : 'inconnue'
  const { jour, h, m, s } = decouper(Math.abs(n))
  const t = [jour && `${jour} j`, h && `${h} h`, m && `${m} min`, (s || !(jour || h || m)) && `${secondesEcrites(s).replace(/^0(?=\d)/, '')} s`].filter(Boolean)
  return (n < 0 ? '- ' : '') + t.join(' ').replace(/ /g, '\u00a0')
}

export function afficherDate(iso: string | null | undefined, heure = true): string {
  if (!iso) return ''
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('fr-FR', heure ? { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' } : { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export function afficherTaille(o: number | null): string {
  if (o === null) return 'inconnue'
  for (const [u, n] of [['Go', 2 ** 30], ['Mo', 2 ** 20], ['Ko', 2 ** 10]] as const) if (o >= n) return `${afficherNombre(Math.round((o / n) * 10) / 10)}\u00a0${u}`
  return `${o}\u00a0octets`
}

/** Pas « ronds » pour un axe ; en temps, multiples de 1, 5, 10, 15, 30 et de leurs équivalents en minutes, heures, jours. */
export function graduations(min: number, max: number, voulu: number, temps = false): number[] {
  const brut = (max - min) / Math.max(1, voulu)
  if (!(brut > 0)) return [min]
  let pas: number
  if (temps && brut >= 1) pas = [1, 2, 5, 10, 15, 30, 60, 120, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400].find((p) => p >= brut) ?? Math.ceil(brut / 86400) * 86400
  else {
    const p = 10 ** Math.floor(Math.log10(brut))
    pas = [1, 2, 5, 10].map((k) => k * p).find((k) => k >= brut) ?? 10 * p
  }
  const r = []
  for (let x = Math.ceil(min / pas) * pas; x <= max + pas * 1e-9 && r.length < 200; x += pas) r.push(Number(x.toPrecision(12)))
  return r
}
