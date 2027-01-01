import { useRef, useState } from 'react'
import type { PassageCite } from '../api/modeles'

export interface Zone { [k: string]: unknown; type: 'rectangle'; x: number; y: number; largeur: number; hauteur: number; unite: string }
/** Les grandes d'abord : une zone posée dans une autre reste cliquable. */
const aire = (p: PassageCite) => { const z = p.zone as unknown as Zone; return (z?.largeur ?? 0) * (z?.hauteur ?? 0) }
const arrondi = (v: number) => Math.round(v * 10) / 10

/** Calque de zones : rectangles déjà cités, et tracé d'une zone nouvelle. Coordonnées dans l'unité du support, origine en haut à gauche. */
export function Zones({ largeur, hauteur, unite, actif, zones, surZone, ouvrir }: { largeur: number; hauteur: number; unite: string; actif: boolean; zones: PassageCite[]; surZone: (z: Zone) => void; ouvrir: (ref: string) => void }) {
  const ref = useRef<HTMLDivElement>(null)
  const [t, poser] = useState<{ x: number; y: number; x2: number; y2: number } | null>(null)
  const lire = (e: React.PointerEvent) => { const r = ref.current!.getBoundingClientRect(); return { x: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), y: Math.max(0, Math.min(1, (e.clientY - r.top) / r.height)) } }
  const cadre = (x: number, y: number, x2: number, y2: number) => ({ left: `${Math.min(x, x2) * 100}%`, top: `${Math.min(y, y2) * 100}%`, width: `${Math.abs(x2 - x) * 100}%`, height: `${Math.abs(y2 - y) * 100}%` })
  return (
    <div ref={ref} className={`zones ${actif ? 'actif' : ''}`}
      onPointerDown={(e) => { if (!actif) return; e.preventDefault(); ref.current!.setPointerCapture(e.pointerId); const p = lire(e); poser({ ...p, x2: p.x, y2: p.y }) }}
      onPointerMove={(e) => { if (t) { const p = lire(e); poser({ ...t, x2: p.x, y2: p.y }) } }}
      onPointerUp={() => { if (!t) return; const l = Math.abs(t.x2 - t.x), h = Math.abs(t.y2 - t.y); poser(null); if (l > 0.005 && h > 0.005) surZone({ type: 'rectangle', x: arrondi(Math.min(t.x, t.x2) * largeur), y: arrondi(Math.min(t.y, t.y2) * hauteur), largeur: arrondi(l * largeur), hauteur: arrondi(h * hauteur), unite }) }}>
      {[...zones].sort((a, b) => aire(b) - aire(a)).map((p) => { const z = p.zone as unknown as Zone; return z.type === 'rectangle' ? <button type="button" key={p.ref} className="zone-citee" style={cadre(z.x / largeur, z.y / hauteur, (z.x + z.largeur) / largeur, (z.y + z.hauteur) / hauteur)} onClick={() => ouvrir(p.ref)} aria-label={`Zone citée par ${p.usages.map((u) => u.code).join(', ')}`} /> : null })}
      {t && <div className="zone-tracee" style={cadre(t.x, t.y, t.x2, t.y2)} />}
    </div>
  )
}
