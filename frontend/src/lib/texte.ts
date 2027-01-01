// Positions de texte. Le serveur compte en points de code, JavaScript en unités UTF-16 : toute sélection passe par ici.
export const versPointsDeCode = (t: string, utf16: number) => Array.from(t.slice(0, utf16)).length
export const versUtf16 = (t: string, points: number) => Array.from(t).slice(0, points).join('').length

export interface Marque { debut: number; fin: number; classe: string; titre?: string; ref?: string }
export interface Fragment { texte: string; marques: Marque[] }

/** Découpe un texte selon des marques qui peuvent se chevaucher (positions en points de code). */
export function fragmenter(texte: string, marques: Marque[]): Fragment[] {
  const cs = Array.from(texte)
  const bornes = [...new Set([0, cs.length, ...marques.flatMap((m) => [m.debut, m.fin])])].filter((n) => n >= 0 && n <= cs.length).sort((a, b) => a - b)
  return bornes.slice(0, -1).map((d, i) => ({ texte: cs.slice(d, bornes[i + 1]).join(''), marques: marques.filter((m) => m.debut <= d && m.fin >= bornes[i + 1]) }))
}

export type GenreRef = 'passage' | 'piece' | 'objet' | 'fiche'
export function genreRef(ref: string): GenreRef | null {
  if (/^S\d+(?:@\d+)?:.+$/.test(ref)) return 'passage'
  if (/^S\d+$/.test(ref)) return 'piece'
  if (/^[MX]\d\d-\d+$/.test(ref)) return 'fiche'
  if (/^(?:CALC|ENTR|ENT|HOR|SCENE|MEDIA|OBJ|CORPUS|VAR|CONF|CONCL|PISTE|EX|[AGEDHTJ])\d+$/.test(ref)) return 'objet'
  return null
}

/** Élément qu'une proposition non relue créerait : le serveur lui réserve un numéro au-delà de 5000. Il n'existe pas encore au registre. */
export const estProvisoire = (ref: string) => { const m = /^(?:M\d\d-|CALC|ENTR|ENT|HOR|SCENE|MEDIA|OBJ|CORPUS|VAR|CONF|CONCL|PISTE|LOT|EXP|[AGEDHT])(\d+)$/.exec(ref); return m !== null && Number(m[1]) > 5000 }

const DANS_TEXTE = /(?<![\w@:.])(S\d{3,}(?:@\d+)?(?::[^\s,;()«»"]*[^\s,;()«»".:])?|[MX]\d\d-\d\d+|X0[1-7]\.[1-5]|M(?:0[1-9]|[1-4]\d|5[0-2])\.[1-5]|(?:CALC|ENTR|ENT|HOR|SCENE|MEDIA|OBJ|CORPUS|VAR|CONF|CONCL)\d{2,}|[AE]\d{3,}|[GDHTJ]\d{2,})(?![\w-])/g
/** Sépare un texte libre du serveur en morceaux simples et en références à rendre cliquables. */
export function reperer(t: string): { texte: string; ref?: string }[] {
  const r: { texte: string; ref?: string }[] = []
  let i = 0
  for (const m of t.matchAll(DANS_TEXTE)) {
    if (m.index > i) r.push({ texte: t.slice(i, m.index) })
    r.push({ texte: m[0], ref: m[0] })
    i = m.index + m[0].length
  }
  if (i < t.length) r.push({ texte: t.slice(i) })
  return r
}

export const reduire = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
export const pluriel = (n: number, un: string, plusieurs = `${un}s`) => `${n}\u00a0${n > 1 ? plusieurs : un}`
