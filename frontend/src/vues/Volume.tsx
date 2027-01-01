// Volume Three.js, chargé à la demande. Simple illustration : aucun calcul ne part d'ici.
import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import type { BlocScene, Nombre, Point2, VolumeScene } from '../api/modeles'
import { telecharger } from '../lib/csv'
import { versFlottant } from '../lib/nombres'

const n = (v: Nombre) => versFlottant(v) ?? 0
// z du dossier (hauteur) devient y de Three.js.
const v3 = (x: number, y: number, z: number) => new THREE.Vector3(x, z, -y)
const C = { encre: 0x16243d, mesure: 0x8fa3bd, suppose: 0xd9b56a, libre: 0x0b6b6b, bloque: 0xa23b16, choisi: 0x2f9a92 }

function geometrie(v: VolumeScene): THREE.BufferGeometry {
  const f = v.forme as { type?: string; contour?: Point2[]; de?: Point2; a?: Point2; bas?: Nombre; haut?: Nombre; ouvertures?: { debut: Nombre; fin: Nombre; bas: Nombre; haut: Nombre }[] } | undefined
  const bas = n(f?.bas ?? v.min[2]), haut = n(f?.haut ?? v.max[2])
  if (f?.type === 'prisme' && f.contour) {
    const g = new THREE.ExtrudeGeometry(new THREE.Shape(f.contour.map((p) => new THREE.Vector2(n(p[0]), n(p[1])))), { depth: Math.max(haut - bas, 0.01), bevelEnabled: false })
    return g.rotateX(-Math.PI / 2).translate(0, bas, 0)
  }
  if (f?.type === 'mur' && f.de && f.a) {
    const dx = n(f.a[0]) - n(f.de[0]), dy = n(f.a[1]) - n(f.de[1]), l = Math.hypot(dx, dy) || 0.01
    const s = new THREE.Shape([new THREE.Vector2(0, bas), new THREE.Vector2(l, bas), new THREE.Vector2(l, haut), new THREE.Vector2(0, haut)])
    for (const o of f.ouvertures ?? []) {
      const a = n(o.debut) * l, b = n(o.fin) * l, h0 = Math.max(n(o.bas), bas), h1 = Math.min(n(o.haut), haut)
      s.holes.push(new THREE.Path([new THREE.Vector2(a, h0), new THREE.Vector2(a, h1), new THREE.Vector2(b, h1), new THREE.Vector2(b, h0)]))
    }
    return new THREE.ExtrudeGeometry(s, { depth: 0.04, bevelEnabled: false }).rotateY(Math.atan2(dy, dx)).translate(n(f.de[0]), 0, -n(f.de[1]))
  }
  const t = [0, 1, 2].map((i) => Math.max(n(v.max[i]) - n(v.min[i]), 0.03))
  return new THREE.BoxGeometry(t[0], t[2], t[1]).translate((n(v.min[0]) + n(v.max[0])) / 2, (n(v.min[2]) + n(v.max[2])) / 2, -(n(v.min[1]) + n(v.max[1])) / 2)
}

function etiquette(t: string, taille: number) {
  const c = document.createElement('canvas'), x = c.getContext('2d')!
  const police = '600 34px system-ui, sans-serif'
  x.font = police
  c.width = Math.ceil(x.measureText(t).width) + 28; c.height = 52
  x.font = police; x.fillStyle = 'rgba(255,255,255,.9)'; x.fillRect(0, 0, c.width, c.height); x.fillStyle = '#16243d'; x.fillText(t, 14, 38)
  const m = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(c), depthTest: false }))
  m.scale.set((taille * c.width) / c.height, taille, 1)
  return m
}

export default function Volume({ b, choisi }: { b: BlocScene; choisi: string | null }) {
  const hote = useRef<HTMLDivElement>(null)
  const solides = useRef<{ libelle: string; m: THREE.MeshLambertMaterial; base: number }[]>([])
  const api = useRef<{ dessiner: () => void; vue: (v: 'dessus' | 'cote' | 'oeil' | 'biais') => void; image: () => void } | null>(null)
  const [echec, poserEchec] = useState(false)
  useEffect(() => {
    const e = hote.current!
    let r: THREE.WebGLRenderer
    try { r = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }) } catch { poserEchec(true); return }
    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0xf3f6f9)
    scene.add(new THREE.HemisphereLight(0xffffff, 0xb9c4d2, 2.4))
    const soleil = new THREE.DirectionalLight(0xffffff, 1.6); soleil.position.set(4, 10, 6); scene.add(soleil)
    const boite = new THREE.Box3()
    const oeil = v3(n(b.oeil[0]), n(b.oeil[1]), n(b.oeil[2])), cible = v3(n(b.cible[0]), n(b.cible[1]), n(b.cible[2]))
    boite.expandByPoint(oeil).expandByPoint(cible)
    solides.current = []
    for (const v of b.volumes) {
      const g = geometrie(v), base = v.suppose ? C.suppose : C.mesure
      const m = new THREE.MeshLambertMaterial({ color: base, transparent: true, opacity: v.suppose ? 0.45 : 0.82, side: THREE.DoubleSide })
      scene.add(new THREE.Mesh(g, m))
      const traits = new THREE.LineSegments(new THREE.EdgesGeometry(g), v.suppose ? new THREE.LineDashedMaterial({ color: C.encre, dashSize: 0.18, gapSize: 0.12 }) : new THREE.LineBasicMaterial({ color: C.encre }))
      if (v.suppose) traits.computeLineDistances()
      scene.add(traits)
      solides.current.push({ libelle: v.libelle, m, base })
      g.computeBoundingBox(); boite.union(g.boundingBox!)
    }
    const centre = boite.getCenter(new THREE.Vector3()), taille = Math.max(boite.getSize(new THREE.Vector3()).length(), 1)
    const pas = taille > 60 ? 10 : taille > 12 ? 1 : 0.5, cote = Math.ceil((taille * 1.2) / pas) * pas
    const grille = new THREE.GridHelper(cote, Math.round(cote / pas), 0xa9b6c6, 0xd5dde6); grille.position.set(Math.round(centre.x), 0, Math.round(centre.z)); scene.add(grille)
    const t = taille * 0.035
    for (const [p, nom] of [[oeil, 'œil'], [cible, 'cible']] as const) {
      const s = new THREE.Mesh(new THREE.SphereGeometry(taille * 0.011, 16, 12), new THREE.MeshBasicMaterial({ color: C.encre })); s.position.copy(p); scene.add(s)
      const l = etiquette(nom, t); l.position.copy(p).add(new THREE.Vector3(0, t, 0)); scene.add(l)
    }
    for (const v of b.volumes) { const l = etiquette(`${v.libelle}${v.suppose ? ' (supposé)' : ''}`, t); const g = v3((n(v.min[0]) + n(v.max[0])) / 2, (n(v.min[1]) + n(v.max[1])) / 2, n(v.max[2])); l.position.copy(g).add(new THREE.Vector3(0, t, 0)); scene.add(l) }
    for (const l of b.lignes) scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([v3(n(l.de[0]), n(l.de[1]), n(l.de[2])), v3(n(l.a[0]), n(l.a[1]), n(l.a[2]))]), new THREE.LineBasicMaterial({ color: l.degage ? C.libre : C.bloque })))
    const camera = new THREE.PerspectiveCamera(42, 1, taille / 500, taille * 20)
    const c = new OrbitControls(camera, r.domElement)
    const dessiner = () => r.render(scene, camera)
    const vue = (v: string) => {
      if (v === 'oeil') { camera.position.copy(oeil); c.target.copy(cible) }
      else { c.target.copy(centre); camera.position.copy(centre).add(new THREE.Vector3(...(v === 'dessus' ? [0, 1.45, 0.001] : v === 'cote' ? [0, 0.08, 1.45] : [-0.55, 0.62, 1.0])).multiplyScalar(taille)) }
      c.update(); dessiner()
    }
    c.addEventListener('change', dessiner)
    const cadrer = () => { const l = e.clientWidth, h = 340; r.setPixelRatio(Math.min(2, devicePixelRatio)); r.setSize(l, h); camera.aspect = l / h; camera.updateProjectionMatrix(); dessiner() }
    r.domElement.setAttribute('aria-label', 'Volume 3D. Le tableau donne les mêmes coordonnées.'); r.domElement.setAttribute('role', 'img')
    e.append(r.domElement)
    const o = new ResizeObserver(cadrer); o.observe(e)
    cadrer(); vue('biais')
    api.current = { dessiner, vue, image: () => {
      // L'image exportée porte toujours la mention.
      dessiner()
      const k = document.createElement('canvas'), x = k.getContext('2d')!
      k.width = r.domElement.width; k.height = r.domElement.height + 64
      x.fillStyle = '#fff'; x.fillRect(0, 0, k.width, k.height); x.drawImage(r.domElement, 0, 0)
      x.fillStyle = '#16243d'; x.font = '600 22px system-ui, sans-serif'; x.fillText(`${b.mention}. ${b.titre}, unité ${b.unite}, ${new Date().toLocaleDateString('fr-FR')}`, 16, k.height - 24)
      k.toBlob((z) => z && telecharger('volume.png', z))
    } }
    return () => {
      o.disconnect(); c.dispose(); api.current = null
      scene.traverse((x) => { const m = x as THREE.Mesh; m.geometry?.dispose(); for (const k of [m.material].flat()) k?.dispose() })
      r.dispose(); r.forceContextLoss(); r.domElement.remove()
    }
  }, [b])
  useEffect(() => { for (const s of solides.current) s.m.color.setHex(s.libelle === choisi ? C.choisi : s.base); api.current?.dessiner() }, [choisi, b])
  if (echec) return <p className="bandeau ton-revoir">Ce navigateur ne sait pas afficher de volume (WebGL absent). La vue de dessus et le tableau donnent les mêmes éléments.</p>
  return (
    <>
      <div className="bascule" role="group" aria-label="Point de vue">
        {([['biais', 'Biais'], ['dessus', 'Dessus'], ['cote', 'Côté'], ['oeil', "Depuis l'œil"]] as const).map(([k, t]) => <button type="button" key={k} onClick={() => api.current?.vue(k)}>{t}</button>)}
        <button type="button" onClick={() => api.current?.image()}>Image annotée</button>
      </div>
      <div ref={hote} className="toile" />
    </>
  )
}
