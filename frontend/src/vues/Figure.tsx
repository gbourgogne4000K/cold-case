import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import type { Cellule } from '../api/modeles'
import { Icone } from '../composants/Icone'
import { BoutonCsv, Tableau } from '../composants/Tableau'
import { telecharger } from '../lib/csv'
import { reduire } from '../lib/texte'

/** Largeur réelle du conteneur, pour dessiner en pixels sans déformer le texte. */
export function useLargeur<T extends HTMLElement>(defaut = 900): [(e: T | null) => void, number] {
  const [l, poser] = useState(defaut)
  const obs = useRef<ResizeObserver | null>(null)
  const ref = useCallback((e: T | null) => {
    obs.current?.disconnect()
    if (!e) return
    obs.current = new ResizeObserver((x) => poser(Math.max(260, Math.floor(x[0].contentRect.width))))
    obs.current.observe(e)
  }, [])
  useEffect(() => () => obs.current?.disconnect(), [])
  return [ref, l]
}

/** SVG autonome : les styles des vues et les couleurs sont copiés dans le fichier, avec titre et mention. */
function exporterSvg(svg: SVGSVGElement, titre: string, note?: string) {
  const c = svg.cloneNode(true) as SVGSVGElement
  const regles = [...document.styleSheets].flatMap((f) => { try { return [...f.cssRules] } catch { return [] } }).map((r) => r.cssText).filter((t) => t.startsWith(':root') || t.startsWith('.viz'))
  const ns = 'http://www.w3.org/2000/svg'
  const vb = (svg.getAttribute('viewBox') ?? `0 0 ${svg.clientWidth} ${svg.clientHeight}`).split(/\s+/).map(Number)
  const st = document.createElementNS(ns, 'style'); st.textContent = regles.join('\n')
  const taille = vb[2] / 60
  const ligne = (y: number, t: string, gras: boolean) => {
    const e = document.createElementNS(ns, 'text')
    e.setAttribute('x', String(vb[0] + taille)); e.setAttribute('y', String(y)); e.setAttribute('font-size', String(Math.min(16, taille))); e.setAttribute('font-family', 'sans-serif'); if (gras) e.setAttribute('font-weight', 'bold')
    e.textContent = t
    return e
  }
  const marge = Math.min(48, taille * 3.4)
  c.setAttribute('viewBox', `${vb[0]} ${vb[1] - marge} ${vb[2]} ${vb[3] + marge}`)
  c.setAttribute('xmlns', ns); c.removeAttribute('style'); c.classList.add('viz')
  c.prepend(st, ligne(vb[1] - marge * 0.55, titre, true), ligne(vb[1] - marge * 0.12, `${note ? `${note}. ` : ''}Exporté le ${new Date().toLocaleDateString('fr-FR')}`, false))
  telecharger(`${reduire(titre).replace(/[^a-z0-9]+/g, '-').slice(0, 60)}.svg`, new XMLSerializer().serializeToString(c), 'image/svg+xml')
}

export interface Legende { classe: string; texte: string }
/** Cadre commun des graphiques : titre, équivalent en tableau, exports, légende. */
export function Figure({ titre, colonnes, lignes, children, commandes, legende, note, svg = true }: {
  titre: string; colonnes: string[]; lignes: Cellule[][]; children: ReactNode; commandes?: ReactNode; legende?: Legende[]; note?: ReactNode; svg?: boolean
}) {
  const [table, basculer] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  return (
    <figure className="figure">
      <figcaption>
        <h3>{titre}</h3>
        <div className="outils">
          {!table && commandes}
          <div className="bascule" role="group" aria-label={`Affichage : ${titre}`}>
            <button type="button" aria-pressed={!table} onClick={() => basculer(false)}>Graphique</button>
            <button type="button" aria-pressed={table} onClick={() => basculer(true)}>Tableau</button>
          </div>
          {svg && !table && <button type="button" className="discret" onClick={() => { const s = ref.current?.querySelector<SVGSVGElement>('svg.viz'); if (s) exporterSvg(s, titre, typeof note === 'string' ? note : undefined) }}><Icone nom="export" />SVG</button>}
          <BoutonCsv nom={titre} colonnes={colonnes} lignes={lignes} />
        </div>
      </figcaption>
      {table ? <Tableau titre={titre} colonnes={colonnes} lignes={lignes} export_={false} /> : <div ref={ref}>{children}</div>}
      {!table && legende && legende.length > 0 && <ul className="legende">{legende.map((l) => <li key={l.texte}><svg width="22" height="12" className="viz" aria-hidden="true"><rect x="1" y="2" width="20" height="8" rx="2" className={l.classe} /></svg>{l.texte}</li>)}</ul>}
      {note && <p className="note-figure">{note}</p>}
    </figure>
  )
}

/** Zoom et déplacement sur un domaine [min, max]. */
export function useFenetre(min: number, max: number) {
  const [f, poser] = useState<[number, number] | null>(null)
  const [a, b] = f ?? [min, max]
  const borner = (x: number, y: number): [number, number] | null => {
    const l = Math.min(y - x, max - min), d = Math.max(min, Math.min(x, max - l))
    return l >= max - min ? null : [d, d + l]
  }
  return {
    a, b, zoome: f !== null, tout: () => poser(null),
    zoomer: (k: number, centre = 0.5) => poser(() => { const c = a + (b - a) * centre, l = Math.max((b - a) / k, 1e-6); return borner(c - l * centre, c + l * (1 - centre)) }),
    glisser: (d: number) => poser(() => borner(a + d, b + d)),
  }
}
export function BoutonsZoom({ plus, moins, tout, zoome, gauche, droite }: { plus: () => void; moins: () => void; tout: () => void; zoome: boolean; gauche?: () => void; droite?: () => void }) {
  return (
    <div className="bascule" role="group" aria-label="Zoom">
      {gauche && <button type="button" onClick={gauche} disabled={!zoome} aria-label="Vers la gauche"><Icone nom="retour" taille={12} /></button>}
      <button type="button" onClick={moins} disabled={!zoome} aria-label="Dézoomer"><Icone nom="moins" taille={12} /></button>
      <button type="button" onClick={plus} aria-label="Zoomer"><Icone nom="plus" taille={12} /></button>
      {droite && <button type="button" onClick={droite} disabled={!zoome} aria-label="Vers la droite"><Icone nom="chevron" taille={12} /></button>}
      <button type="button" onClick={tout} disabled={!zoome}>Tout</button>
    </div>
  )
}
export const surTouche = (f: () => void) => (e: React.KeyboardEvent) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); f() } }
