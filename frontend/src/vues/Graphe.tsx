import { useMemo, useState, type ReactNode } from 'react'
import type { BlocGraphe, Cellule } from '../api/modeles'
import { usePreuve } from '../composants/contextes'
import { CATEGORIES, libelle, libelleMin } from '../lib/libelles'
import { BoutonsZoom, Figure, surTouche, useLargeur } from './Figure'

const L = 176, H = 46, EX = 78, EY = 16, PAR_COLONNE = 14

/** Disposition en couches : chaque nœud à droite de ce dont il vient, ordre des couches affiné par barycentre. Les cycles sont admis. */
export function disposer(noeuds: { id: string }[], aretes: { de: string; vers: string }[]) {
  const ids = noeuds.map((n) => n.id), connus = new Set(ids)
  const sortants = new Map<string, string[]>(ids.map((i) => [i, []])), entrants = new Map<string, string[]>(ids.map((i) => [i, []]))
  const etat = new Map<string, 1 | 2>()
  const utiles = aretes.filter((a) => a.de !== a.vers && connus.has(a.de) && connus.has(a.vers))
  const suivants = new Map<string, string[]>(ids.map((i) => [i, []]))
  for (const a of utiles) suivants.get(a.de)!.push(a.vers)
  // Parcours en profondeur : une arête vers un ancêtre ferme un cycle, elle ne compte pas pour les couches.
  for (const racine of ids) {
    if (etat.has(racine)) continue
    const pile: [string, number][] = [[racine, 0]]
    etat.set(racine, 1)
    while (pile.length) {
      const haut = pile[pile.length - 1], s = suivants.get(haut[0])![haut[1]++]
      if (s === undefined) { etat.set(haut[0], 2); pile.pop(); continue }
      if (etat.get(s) === 1) continue
      sortants.get(haut[0])!.push(s); entrants.get(s)!.push(haut[0])
      if (!etat.has(s)) { etat.set(s, 1); pile.push([s, 0]) }
    }
  }
  const couche = new Map<string, number>(), reste = new Map(ids.map((i) => [i, entrants.get(i)!.length]))
  const file = ids.filter((i) => !reste.get(i))
  file.forEach((i) => couche.set(i, 0))
  for (let k = 0; k < file.length; k++) for (const s of sortants.get(file[k])!) {
    couche.set(s, Math.max(couche.get(s) ?? 0, couche.get(file[k])! + 1))
    reste.set(s, reste.get(s)! - 1)
    if (!reste.get(s)) file.push(s)
  }
  const colonnes: string[][] = []
  for (const i of ids) (colonnes[couche.get(i) ?? 0] ??= []).push(i)
  const rang = new Map<string, number>()
  const noter = () => colonnes.forEach((c) => c?.forEach((i, k) => rang.set(i, k)))
  noter()
  for (let t = 0; t < 4; t++) {
    colonnes.forEach((c) => {
      const m = new Map(c.map((i) => { const v = (t % 2 ? sortants : entrants).get(i)!; return [i, v.length ? v.reduce((s, x) => s + rang.get(x)!, 0) / v.length : rang.get(i)!] }))
      c.sort((a, b) => m.get(a)! - m.get(b)!)
    })
    noter()
  }
  const pos = new Map<string, { x: number; y: number }>()
  let x = 0, hauteur = 0
  const sous = colonnes.flatMap((c) => Array.from({ length: Math.ceil(c.length / PAR_COLONNE) }, (_, k) => ({ c: c.slice(k * PAR_COLONNE, (k + 1) * PAR_COLONNE), suite: k > 0 })))
  const maxi = Math.max(1, ...sous.map((s) => s.c.length))
  for (const s of sous) {
    if (s.suite) x -= EX - 18
    const h0 = ((maxi - s.c.length) * (H + EY)) / 2
    s.c.forEach((i, k) => { pos.set(i, { x, y: h0 + k * (H + EY) }); hauteur = Math.max(hauteur, h0 + k * (H + EY) + H) })
    x += L + EX
  }
  return { pos, largeur: Math.max(L, x - EX), hauteur: Math.max(H, hauteur) }
}

const nomType = (t: string) => CATEGORIES[t]?.un ?? libelle(t)
/** Deux lignes au plus, coupées entre les mots. */
export function couper(t: string, n = 25): string[] {
  const l = ['']
  for (const m of t.split(/\s+/)) { if (!l[l.length - 1]) l[l.length - 1] = m; else if ((l[l.length - 1] + ' ' + m).length <= n) l[l.length - 1] += ` ${m}`; else l.push(m) }
  const r = l.slice(0, 2)
  if (l.length > 2) r[1] = `${r[1].slice(0, n - 1)}…`
  return r.map((x) => (x.length > n ? `${x.slice(0, n - 1)}…` : x))
}

/** `versAmont` : les arêtes vont du dépendant vers sa source (graphe du dossier) ; la source se place alors à gauche. */
export function Graphe({ b, versAmont = false, choisir, choisi, commandes, note }: { b: BlocGraphe; versAmont?: boolean; choisir?: (id: string) => void; choisi?: string; commandes?: ReactNode; note?: string }) {
  const preuve = usePreuve()
  const [ref, largeur] = useLargeur<HTMLDivElement>()
  const [k, zoomer] = useState<number | null>(null)
  const d = useMemo(() => disposer(b.noeuds, versAmont ? b.aretes.map((a) => ({ de: a.vers, vers: a.de })) : b.aretes), [b, versAmont])
  const W = d.largeur + 24, HH = d.hauteur + 24
  const ajuste = Math.min(1, Math.max(0.35, (largeur - 2) / W)), e = k ?? ajuste
  const nom = useMemo(() => new Map(b.noeuds.map((n) => [n.id, n])), [b])
  const colonnes = ['De', 'Lien', 'Vers', 'Certitude']
  const cel = (id: string): Cellule => { const n = nom.get(id); return n?.ref ? { ref: n.ref, texte: n.ref === n.libelle ? n.ref : `${n.ref} ${n.libelle}`.slice(0, 90) } : n?.libelle ?? id }
  const lignes: Cellule[][] = [...b.aretes.map((a) => [cel(a.de), a.libelle && a.libelle !== a.type ? a.libelle : libelleMin(a.type), cel(a.vers), a.incertain ? 'incertain' : 'établi']),
    ...b.noeuds.filter((n) => !b.aretes.some((a) => a.de === n.id || a.vers === n.id)).map((n) => [cel(n.id), 'sans lien', null, null] as Cellule[])]
  const detail = b.aretes.length <= 45
  if (!b.noeuds.length) return <Figure titre={b.titre} colonnes={colonnes} lignes={[]} svg={false}><p className="absent">Aucun élément à relier.</p></Figure>
  return (
    <Figure titre={b.titre} colonnes={colonnes} lignes={lignes} note={note}
      commandes={<>{commandes}<BoutonsZoom plus={() => zoomer(Math.min(2.5, e * 1.25))} moins={() => zoomer(Math.max(0.3, e / 1.25))} tout={() => zoomer(null)} zoome /></>}>
      <div ref={ref} className="cadre-svg defile graphe-cadre" tabIndex={0} role="region" aria-label={`${b.titre}, zone défilante`}>
        <svg className="viz" width={W * e} height={HH * e} viewBox={`-12 -12 ${W} ${HH}`} role="group" aria-label={`${b.titre} : ${b.noeuds.length} éléments, ${b.aretes.length} liens. L'affichage en tableau donne la même liste.`}>
          <defs>{['', ' conflit'].map((c) => <marker key={c} id={`fleche${c.trim()}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 8 4 0 8z" className={`fleche${c}`} /></marker>)}</defs>
          {b.aretes.map((a, i) => {
            const p = d.pos.get(a.de), q = d.pos.get(a.vers)
            if (!p || !q || a.de === a.vers) return null
            const droite = q.x > p.x, meme = q.x === p.x
            const x1 = p.x + (droite || meme ? L : 0), x2 = q.x + (droite ? 0 : L), y1 = p.y + H / 2, y2 = q.y + H / 2
            const c = meme ? 34 : Math.max(30, Math.abs(x2 - x1) * 0.45)
            const t = `M${x1} ${y1} C${x1 + (droite || meme ? c : -c)} ${y1} ${x2 + (droite ? -c : c)} ${y2} ${x2} ${y2}`
            const conflit = /conflit|incompatible|contradiction/.test(a.type)
            return (
              <g key={i}>
                <path d={t} className={`arete ${a.incertain ? 'incertaine' : ''} ${conflit ? 'conflit' : ''}`} markerEnd={`url(#fleche${conflit ? 'conflit' : ''})`}><title>{`${nom.get(a.de)?.libelle} ${a.libelle || libelleMin(a.type)} ${nom.get(a.vers)?.libelle}${a.incertain ? ' (incertain)' : ''}`}</title></path>
                {detail && a.libelle && <text x={(x1 + x2) / 2 + (meme ? 26 : 0)} y={(y1 + y2) / 2 - 4} className="libelle-arete" textAnchor="middle">{couper(libelleMin(a.libelle), 24)[0]}</text>}
              </g>
            )
          })}
          {b.noeuds.map((n) => {
            const p = d.pos.get(n.id)!, l = couper(n.libelle === n.ref ? nomType(n.type) : n.libelle)
            const f = choisir ? () => choisir(n.id) : n.ref ? () => preuve.ouvrir(n.ref!) : undefined
            const dit = `${nomType(n.type)} ${n.ref ?? ''} ${n.libelle}${n.etat ? `, ${libelle(n.etat)}` : ''}`
            return (
              <g key={n.id} transform={`translate(${p.x} ${p.y})`} className={`noeud type-${n.type} ${f ? 'actif' : ''} ${choisi === n.id ? 'choisi' : ''}`} aria-label={dit} {...(f ? { tabIndex: 0, role: 'button', onClick: f, onKeyDown: surTouche(f) } : {})}>
                <title>{dit}</title>
                <rect width={L} height={H} rx="4" />
                <text x="9" y="13" className="type-noeud">{`${n.ref && !/:/.test(n.ref) ? `${n.ref} · ` : ''}${nomType(n.type)}`.slice(0, 32)}</text>
                {l.map((t, i) => <text key={i} x="9" y={(l.length > 1 ? 26 : 31) + i * 12.5} className="nom-noeud">{t}</text>)}
              </g>
            )
          })}
        </svg>
      </div>
    </Figure>
  )
}
