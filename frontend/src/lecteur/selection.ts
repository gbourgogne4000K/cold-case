import type { Unite } from '../api/modeles'
import { versPointsDeCode } from '../lib/texte'

export interface Selection { ref: string; texte: string; reperes: string[]; debut: number | null; fin: number | null }

/** Référence canonique d'une plage de points de code dans une unité, ou de plusieurs unités entières. */
export function composer(code: string, rev: number, us: Unite[], debut: number | null, fin: number | null): Selection {
  const a = us[0], b = us[us.length - 1]
  const entier = us.length > 1 || debut === null || fin === null || (debut === 0 && fin >= Array.from(a.texte).length)
  const ref = `${code}@${rev}:${a.repere}${us.length > 1 ? `-${b.repere}` : ''}${entier ? '' : `[${debut}:${fin}]`}`
  return { ref, reperes: us.map((u) => u.repere), debut: entier ? null : debut, fin: entier ? null : fin, texte: entier ? us.map((u) => u.texte).join('\n') : Array.from(a.texte).slice(debut!, fin!).join('') }
}

const unite = (n: Node | null) => ((n instanceof Element ? n : n?.parentElement) ?? null)?.closest<HTMLElement>('[data-u]') ?? null

/** Lit la sélection de texte du navigateur dans les unités affichées. Les mots d'une page PDF portent leurs propres positions. */
export function lireSelection(racine: HTMLElement, code: string, rev: number, unites: Unite[]): Selection | null {
  const s = window.getSelection()
  if (!s || s.isCollapsed || !s.rangeCount) return null
  const r = s.getRangeAt(0)
  if (!racine.contains(r.commonAncestorContainer)) return null
  const mots = [...racine.querySelectorAll<HTMLElement>('[data-mot]')].filter((m) => r.intersectsNode(m) && chevauche(r, m))
  if (mots.length) {
    const u = unite(mots[0]), memes = mots.filter((m) => unite(m) === u)
    return u ? composer(code, rev, [unites[Number(u.dataset.u)]], Number(memes[0].dataset.mot!.split(':')[0]), Number(memes[memes.length - 1].dataset.mot!.split(':')[1])) : null
  }
  const touches = [...racine.querySelectorAll<HTMLElement>('[data-u] [data-texte]')].filter((e) => r.intersectsNode(e) && chevauche(r, e))
  if (!touches.length) return null
  const us = touches.map((e) => unites[Number(unite(e)!.dataset.u)])
  if (us.length > 1) {
    const type = us[0].type, suite = us.filter((u) => u.type === type)
    return composer(code, rev, suite, null, null)
  }
  const e = touches[0], t = us[0].texte
  const avant = (n: Node, o: number, defaut: number) => { if (!e.contains(n)) return defaut; const x = document.createRange(); x.selectNodeContents(e); x.setEnd(n, o); return x.toString().length }
  let d = avant(r.startContainer, r.startOffset, 0), f = avant(r.endContainer, r.endOffset, t.length)
  while (d < f && /\s/.test(t[d])) d++
  while (f > d && /\s/.test(t[f - 1])) f--
  return f > d ? composer(code, rev, us, versPointsDeCode(t, d), versPointsDeCode(t, f)) : null
}
/** Un simple contact au bord n'est pas une sélection. */
function chevauche(r: Range, e: Element) {
  const x = document.createRange()
  x.selectNodeContents(e)
  return r.compareBoundaryPoints(Range.END_TO_START, x) < 0 && r.compareBoundaryPoints(Range.START_TO_END, x) > 0
}
