import { useState } from 'react'
import { adresse } from '../api/client'
import { useLire } from '../api/requetes'
import { useDossier } from '../composants/contextes'

interface Rect { type?: string; x: number; y: number; largeur: number; hauteur: number; unite?: string }
const PPP = 110

/** Un passage d'image ou de page PDF, avec sa zone dessinée dessus. `zone` est dans l'unité du support : pixels, ou points pour un PDF. */
export function ZoneSurImage({ source, repere, zone }: { source: string; repere: string; zone: Record<string, unknown> }) {
  const { case_ } = useDossier()
  const [t, mesurer] = useState<[number, number] | null>(null)
  const z = zone as unknown as Rect, page = /^p(\d+)$/.exec(repere)?.[1]
  if (z.type !== 'rectangle') return null
  const src = page ? adresse('/cases/{case}/sources/{source}/pages/{page}/image', { case: case_, source, page }, { ppp: PPP }) : adresse('/cases/{case}/sources/{source}/original', { case: case_, source })
  const k = z.unite === 'pt' ? PPP / 72 : 1, pc = (v: number, total: number) => `${(v * k * 100) / total}%`
  return (
    <figure className="zone-sur-image"><div className="image-fond">
      <img src={src} alt={`${source}, ${repere}, avec la zone citée`} onLoad={(e) => mesurer([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
      {t && <div className="zone-montree" style={{ left: pc(z.x, t[0]), top: pc(z.y, t[1]), width: pc(z.largeur, t[0]), height: pc(z.hauteur, t[1]) }} />}
    </div><figcaption className="secondaire">Zone citée sur {source}{page ? `, page ${page}` : ''}. C'est une lecture d'image : comparez avec ce que vous voyez.</figcaption></figure>
  )
}

/** À partir d'une référence seule, par exemple « S004@1:img1#zone=10/20/30/15 ». */
export function ZoneDeRef({ r }: { r: string }) {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref: r } }, { staleTime: Infinity })
  return q.data?.zone ? <ZoneSurImage source={q.data.source} repere={q.data.contexte.find((c) => c.cite)?.repere ?? 'img1'} zone={q.data.zone} /> : null
}
