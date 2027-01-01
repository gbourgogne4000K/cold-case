// Export CSV : séparateur point-virgule, UTF-8 avec marque d'ordre, formules neutralisées.
import type { Cellule } from '../api/modeles'

export function texteCellule(c: Cellule | undefined): string {
  if (c === null || c === undefined) return ''
  if (typeof c === 'object') return 'ref' in c ? c.ref : c.texte
  if (typeof c === 'boolean') return c ? 'oui' : 'non'
  return String(c)
}

const NOMBRE = /^[+-]?\d+(?:[.,]\d+)?$/
/** Un texte qui commence par =, +, -, @, tabulation ou retour serait exécuté par un tableur : il reçoit une apostrophe. Un vrai nombre négatif reste intact. */
export function neutraliser(t: string): string {
  return /^[\s\u00a0\u200b\ufeff]*[=+\-@＝＋－＠|%]/.test(t) && !NOMBRE.test(t) ? `'${t}` : /^[\t\r\n]/.test(t) ? `'${t}` : t
}

export const versCsv = (lignes: Cellule[][]) =>
  '\ufeff' + lignes.map((l) => l.map((c) => `"${neutraliser(texteCellule(c)).replace(/"/g, '""')}"`).join(';')).join('\r\n') + '\r\n'

export function telecharger(nom: string, contenu: string | Blob, type = 'text/csv;charset=utf-8') {
  const url = URL.createObjectURL(contenu instanceof Blob ? contenu : new Blob([contenu], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = nom
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}
