import { lazy, Suspense, useState } from 'react'
import type { BlocPlan, BlocScene, Cellule, Nombre, Point2, Point3 } from '../api/modeles'
import { Chargement, Garde } from '../composants/base'
import { afficherNombre } from '../lib/nombres'
import { Plan } from './Espace'
import { Figure } from './Figure'

const Volume = lazy(() => import('./Volume'))
const triple = (p: Point3) => p.map((v) => afficherNombre(v)).join(' ; ')

export function lignesScene(b: BlocScene): Cellule[][] {
  return [['Œil', triple(b.oeil), null, 'position'], ['Cible', triple(b.cible), null, 'position'],
    ...b.volumes.map((v): Cellule[] => [v.libelle, triple(v.min), triple(v.max), v.suppose ? 'supposé' : 'mesuré']),
    ...b.lignes.map((l, i): Cellule[] => [`Ligne de vue ${i + 1}`, triple(l.de), triple(l.a), { etat: l.degage ? 'libre' : 'bloque', texte: l.degage ? 'dégagée' : 'bloquée' }])]
}

/** Vue de dessus tirée des mêmes données que le volume : les deux restent forcément d'accord. */
export function dessus(b: BlocScene): BlocPlan {
  const contour = (v: BlocScene['volumes'][number]): Point2[] => {
    const f = v.forme as { type?: string; contour?: Point2[] } | undefined
    return f?.type === 'prisme' && f.contour ? f.contour : [[v.min[0], v.min[1]], [v.max[0], v.min[1]], [v.max[0], v.max[1]], [v.min[0], v.max[1]]]
  }
  const murs = b.volumes.filter((v) => (v.forme as { type?: string } | undefined)?.type === 'mur')
  return {
    type: 'plan', titre: 'Vue de dessus', unite: b.unite, niveaux: [],
    points: [{ id: 'oeil', x: b.oeil[0], y: b.oeil[1], libelle: 'œil' }, { id: 'cible', x: b.cible[0], y: b.cible[1], libelle: 'cible' }],
    segments: [...b.lignes.map((l) => ({ de: [l.de[0], l.de[1]] as Point2, a: [l.a[0], l.a[1]] as Point2, type: l.degage ? 'vue_possible' : 'vue_masquee' })),
      ...murs.map((v) => { const f = v.forme as { de: Point2; a: Point2 }; return { de: f.de, a: f.a, type: 'obstacle', libelle: v.libelle, suppose: v.suppose } })],
    zones: b.volumes.filter((v) => !murs.includes(v)).map((v) => ({ points: contour(v), libelle: v.libelle, etat: v.suppose ? 'suppose' : null })),
  }
}

export function Scene3d({ b }: { b: BlocScene }) {
  const [ouvert, ouvrir] = useState(false)
  const [choisi, choisir] = useState<string | null>(null)
  const elements = [...new Set(b.volumes.map((v) => v.libelle))]
  return (
    <Figure titre={b.titre} svg={false} colonnes={['Élément', `Minimum x ; y ; z (${b.unite})`, `Maximum x ; y ; z (${b.unite})`, 'Statut']} lignes={lignesScene(b)}>
      <p className="mention" role="note">{b.mention}</p>
      <div className="deux-vues">
        <Plan b={dessus(b)} choisi={choisi} choisir={(l) => choisir(l === choisi ? null : l)} hauteur={340} />
        <div className="volume">
          {ouvert
            ? <Garde><Suspense fallback={<Chargement quoi="Préparation du volume" />}><Volume b={b} choisi={choisi} /></Suspense></Garde>
            : <div className="volume-ferme"><p>Le volume se construit sur votre poste, à la demande.</p><button type="button" className="principal" onClick={() => ouvrir(true)}>Ouvrir le volume 3D</button></div>}
        </div>
      </div>
      {elements.length > 0 && <div className="choix-elements" role="group" aria-label="Élément mis en évidence dans les deux vues"><span>Repérer dans les deux vues :</span>{elements.map((l) => <button type="button" key={l} aria-pressed={choisi === l} onClick={() => choisir(l === choisi ? null : l)}>{l}</button>)}</div>}
    </Figure>
  )
}
export type { Nombre }
