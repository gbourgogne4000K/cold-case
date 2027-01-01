import { useState } from 'react'
import type { BlocBandes, BlocCoupe, BlocPlan, Cellule, Point2 } from '../api/modeles'
import { libelle, libelleMin, ton } from '../lib/libelles'
import { afficherDuree, afficherNombre, graduations, versFlottant } from '../lib/nombres'
import { Figure, surTouche, useLargeur, type Legende } from './Figure'

const n = (v: Parameters<typeof versFlottant>[0]) => versFlottant(v) ?? 0
const paire = (p: Point2) => `${afficherNombre(p[0])} ; ${afficherNombre(p[1])}`

export function lignesPlan(b: BlocPlan): { colonnes: string[]; lignes: Cellule[][] } {
  return {
    colonnes: ['Genre', 'Libellé', 'Niveau', `Position (${b.unite})`, 'Statut'],
    lignes: [
      ...b.zones.map((z): Cellule[] => ['zone', z.libelle, z.niveau ?? null, z.points.map(paire).join(', '), z.etat ? { etat: z.etat, texte: libelle(z.etat) } : 'mesuré']),
      ...b.segments.map((s): Cellule[] => [libelleMin(s.type), s.libelle ?? null, s.niveau ?? null, `de ${paire(s.de)} à ${paire(s.a)}${s.hauteur != null ? `, hauteur ${afficherNombre(s.hauteur)}` : ''}`, s.suppose ? 'supposé' : 'mesuré']),
      ...b.points.map((p): Cellule[] => ['point', p.libelle, p.niveau ?? null, `${paire([p.x, p.y])}${p.z != null ? ` ; z ${afficherNombre(p.z)}` : ''}`, p.suppose ? 'supposé' : 'mesuré']),
    ],
  }
}

/** Plan à l'échelle : même unité en x et en y, axe y vers le haut. `choisi` relie le plan et le volume. */
export function Plan({ b, choisi, choisir, hauteur = 420 }: { b: BlocPlan; choisi?: string | null; choisir?: (l: string) => void; hauteur?: number }) {
  const [ref, largeur] = useLargeur<HTMLDivElement>()
  const [niveau, poser] = useState<string | null>(b.niveaux[0] ?? null)
  const actif = b.niveaux.includes(niveau ?? '') ? niveau : (b.niveaux[0] ?? null)
  const ici = (x: { niveau?: string | null }) => !b.niveaux.length || !x.niveau || x.niveau === actif
  const zones = b.zones.filter(ici), segments = b.segments.filter(ici), points = b.points.filter(ici)
  // Le cadrage tient compte de tous les niveaux : on compare des plans au même endroit.
  const xs = [...b.zones.flatMap((z) => z.points.map((p) => n(p[0]))), ...b.segments.flatMap((s) => [n(s.de[0]), n(s.a[0])]), ...b.points.map((p) => n(p.x))]
  const ys = [...b.zones.flatMap((z) => z.points.map((p) => n(p[1]))), ...b.segments.flatMap((s) => [n(s.de[1]), n(s.a[1])]), ...b.points.map((p) => n(p.y))]
  const { colonnes, lignes } = lignesPlan(b)
  if (!xs.length) return <Figure titre={b.titre} colonnes={colonnes} lignes={lignes} svg={false}><p className="absent">Ce plan ne contient encore aucun point.</p></Figure>
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys)
  const M = 46, e = Math.min((largeur - 2 * M) / (x1 - x0 || 1), (hauteur - 2 * M) / (y1 - y0 || 1), 400)
  const dx = (largeur - (x1 - x0) * e) / 2, Ht = Math.min(hauteur, Math.max(170, (y1 - y0) * e + 2 * M)), dy = (Ht - (y1 - y0) * e) / 2
  const X = (v: Parameters<typeof n>[0]) => dx + (n(v) - x0) * e, Y = (v: Parameters<typeof n>[0]) => Ht - dy - (n(v) - y0) * e
  const p10 = 10 ** Math.floor(Math.log10(110 / e)), barre = [5, 2, 1].map((k) => k * p10).find((v) => v * e <= 110)!
  const clic = (l: string) => (choisir ? { tabIndex: 0, role: 'button', onClick: () => choisir(l), onKeyDown: surTouche(() => choisir(l)) } : {})
  const legende: Legende[] = [...new Map(segments.map((s) => [`${s.type}${s.suppose}`, { classe: `segment-legende ${s.type} ${s.suppose ? 'suppose' : ''}`, texte: libelle(s.type) + (s.suppose ? ', supposé' : '') }])).values(),
    ...(points.some((p) => p.suppose) ? [{ classe: 'zone suppose', texte: 'Point supposé, contour pointillé' }] : []), ...[...new Set(zones.map((z) => z.etat).filter((x) => x))].map((z) => ({ classe: `zone zone-${ton(z)}`, texte: `Zone : ${libelleMin(z!)}` }))]
  return (
    <Figure titre={b.titre} colonnes={colonnes} lignes={lignes} legende={legende} note={`Unité : ${b.unite}. Traits pleins mesurés, pointillés supposés.`}
      commandes={b.niveaux.length > 1 && <div className="bascule" role="group" aria-label="Niveau">{b.niveaux.map((v) => <button type="button" key={v} aria-pressed={v === actif} onClick={() => poser(v)}>{v}</button>)}</div>}>
      <div ref={ref} className="cadre-svg">
        <svg className="viz" width={largeur} height={Ht} viewBox={`0 0 ${largeur} ${Ht}`} role="group" aria-label={`${b.titre}${actif ? `, ${actif}` : ''}`}>
          {zones.map((z, i) => {
            const ps = z.points.map((p) => [X(p[0]), Y(p[1])]), cx = ps.reduce((s, p) => s + p[0], 0) / ps.length, cy = ps.reduce((s, p) => s + p[1], 0) / ps.length
            return <g key={i} className={choisi === z.libelle ? 'choisi' : ''} {...clic(z.libelle)} aria-label={z.libelle}><title>{z.libelle}</title><polygon points={ps.map((p) => p.join(',')).join(' ')} className={`zone zone-${ton(z.etat)} ${z.etat ? `z-${z.etat}` : ''}`} /><text x={cx} y={cy} textAnchor="middle" className="nom-zone">{z.libelle}</text></g>
          })}
          {segments.map((s, i) => (
            <g key={i}><title>{`${libelle(s.type)} ${s.libelle ?? ''}${s.suppose ? ', supposé' : ''}`}</title>
              <line x1={X(s.de[0])} y1={Y(s.de[1])} x2={X(s.a[0])} y2={Y(s.a[1])} className={`segment ${s.type} ${s.suppose ? 'suppose' : ''} ${choisi && choisi === s.libelle ? 'choisi' : ''}`} />
              {s.libelle && <text x={(X(s.de[0]) + X(s.a[0])) / 2 + 6} y={(Y(s.de[1]) + Y(s.a[1])) / 2 - 6} className="libelle-arete">{s.libelle}</text>}</g>
          ))}
          {points.map((p, i) => {
            // Deux points au même endroit : leurs noms s'écrivent l'un sous l'autre.
            const memes = points.slice(0, i).filter((q) => Math.hypot(X(q.x) - X(p.x), Y(q.y) - Y(p.y)) < 14).length
            const agauche = X(p.x) > largeur - 110
            return <g key={p.id} className={choisi === p.libelle ? 'choisi' : ''} {...clic(p.libelle)} aria-label={`${p.libelle}${p.suppose ? ', supposé' : ''}`}><title>{`${p.libelle} (${paire([p.x, p.y])})${p.suppose ? ', supposé' : ''}`}</title>
              <circle cx={X(p.x)} cy={Y(p.y)} r="5" className={`point ${p.suppose ? 'suppose' : ''}`} /><text x={X(p.x) + (agauche ? -9 : 9)} y={Y(p.y) - 8 + memes * 13} textAnchor={agauche ? 'end' : undefined} className="nom-point">{p.libelle}</text></g>
          })}
          <g transform={`translate(12 ${Ht - 12})`} className="echelle"><path d={`M0 -5V0H${barre * e}V-5`} /><text x={barre * e + 6} y="1">{afficherNombre(barre)} {b.unite.length < 6 ? b.unite : 'u'}</text></g>
        </svg>
      </div>
    </Figure>
  )
}

export function Coupe({ b }: { b: BlocCoupe }) {
  const [ref, largeur] = useLargeur<HTMLDivElement>()
  const ouverts = b.obstacles.map((o) => ({ ...o, a: n(o.x), z: versFlottant(o.x_fin) ?? n(o.x) }))
  const xs = [n(b.oeil[0]), n(b.cible[0]), ...ouverts.flatMap((o) => [o.a, o.z])], zs = [0, n(b.oeil[1]), n(b.cible[1]), ...ouverts.flatMap((o) => [n(o.bas), n(o.haut)])]
  const x0 = Math.min(...xs), x1 = Math.max(...xs), z0 = Math.min(...zs), z1 = Math.max(...zs)
  const g = 54, Ht = 270, w = largeur - g - 70, h = Ht - 62
  const X = (v: number) => g + ((v - x0) / (x1 - x0 || 1)) * w, Z = (v: number) => 24 + h - ((v - z0) / (z1 - z0 || 1)) * h
  const degage = b.resultat.degage === true, et = String(b.resultat.etat ?? (degage ? 'libre' : 'bloque'))
  const lignes: Cellule[][] = [['Œil', afficherNombre(b.oeil[0]), afficherNombre(b.oeil[1]), null], ['Cible', afficherNombre(b.cible[0]), afficherNombre(b.cible[1]), null],
    ...b.obstacles.map((o): Cellule[] => [o.libelle, o.x_fin !== undefined && o.x_fin !== o.x ? `${afficherNombre(o.x)} à ${afficherNombre(o.x_fin)}` : afficherNombre(o.x), afficherNombre(o.bas), afficherNombre(o.haut)]),
    ['Ligne de vue', null, null, { etat: et, texte: libelle(et) }]]
  return (
    <Figure titre={b.titre} colonnes={['Élément', `Distance (${b.unite})`, `Bas ou hauteur (${b.unite})`, `Haut (${b.unite}) ou résultat`]} lignes={lignes}
      note="Échelles verticale et horizontale différentes. Illustration du calcul : une ligne dégagée n'établit pas qu'une personne a vu." legende={[{ classe: 'obstacle-plein', texte: 'Obstacle' }, { classe: degage ? 'vue-libre' : 'vue-bloquee', texte: `Ligne de vue : ${libelleMin(et)}` }]}>
      <div ref={ref} className="cadre-svg">
        <svg className="viz" width={largeur} height={Ht} viewBox={`0 0 ${largeur} ${Ht}`} role="img" aria-label={`${b.titre}. Ligne de vue : ${libelleMin(et)}.`}>
          {graduations(z0, z1, 4).map((z) => <g key={z}><line x1={g} x2={g + w} y1={Z(z)} y2={Z(z)} className="grille" /><text x={g - 7} y={Z(z) + 4} textAnchor="end" className="axe">{afficherNombre(z)}</text></g>)}
          {graduations(x0, x1, 6).map((x) => <text key={x} x={X(x)} y={Ht - 18} textAnchor="middle" className="axe">{afficherNombre(x)}</text>)}
          <text x={g + w} y={Ht - 4} textAnchor="end" className="axe">distance ({b.unite})</text><text x="4" y="12" className="axe">hauteur ({b.unite})</text>
          {ouverts.map((o, i) => { const l = Math.max(7, X(o.z) - X(o.a)); return <g key={i}><title>{`${o.libelle}, de ${afficherNombre(o.bas)} à ${afficherNombre(o.haut)} ${b.unite}`}</title><rect x={X((o.a + o.z) / 2) - l / 2} y={Z(n(o.haut))} width={l} height={Math.max(1, Z(n(o.bas)) - Z(n(o.haut)))} className="obstacle-plein" /><text x={X((o.a + o.z) / 2) + l / 2 + 5} y={Z(n(o.haut)) + 12} className="nom-point">{o.libelle}</text></g> })}
          <line x1={X(n(b.oeil[0]))} y1={Z(n(b.oeil[1]))} x2={X(n(b.cible[0]))} y2={Z(n(b.cible[1]))} className={degage ? 'vue-libre' : 'vue-bloquee'} />
          <circle cx={X(n(b.oeil[0]))} cy={Z(n(b.oeil[1]))} r="5" className="point" /><text x={X(n(b.oeil[0])) + 8} y={Z(n(b.oeil[1])) - 8} className="nom-point">œil</text>
          <circle cx={X(n(b.cible[0]))} cy={Z(n(b.cible[1]))} r="5" className="point" /><text x={X(n(b.cible[0])) + 9} y={Z(n(b.cible[1])) - 8} className="nom-point">cible</text>
        </svg>
      </div>
    </Figure>
  )
}

const CONTINUES = /^(s|sec|secondes?|min|m|ms)$/i
export function Bandes({ b }: { b: BlocBandes }) {
  const [ref, largeur] = useLargeur<HTMLDivElement>()
  const continu = CONTINUES.test(b.unite)
  const fins = b.pistes.flatMap((p) => p.plages.map((x) => n(x[1])))
  const debut = continu ? Math.min(0, ...b.pistes.flatMap((p) => p.plages.map((x) => n(x[0])))) : 0
  const fin = Math.max(b.total ?? 0, ...fins, continu ? 0 : 1) || 1
  const g = largeur < 620 ? 96 : 150, w = largeur - g - 64, X = (v: number) => g + ((v - debut) / (fin - debut)) * w, Ht = b.pistes.length * 26 + 32
  const ecrire = (v: number | string) => (b.unite === 's' ? afficherDuree(v) : afficherNombre(v))
  const compte = (p: [number | string, number | string][]) => p.reduce((s, [x, y]) => s + n(y) - n(x) + (continu ? 0 : 1), 0)
  const lignes: Cellule[][] = b.pistes.map((p) => [p.nom, p.plages.map(([x, y]) => (x === y ? ecrire(x) : `${ecrire(x)} à ${ecrire(y)}`)).join(', ') || 'aucune', ecrire(compte(p.plages))])
  const classe = (nom: string) => (/illisible|manqu|trou|absent/i.test(nom) ? 'b-ecart' : /reste|attente/i.test(nom) ? 'b-revoir' : /exami|vérifi|union/i.test(nom) ? 'b-controle' : 'b-neutre')
  return (
    <Figure titre={b.titre} colonnes={['Piste', `Plages (${libelleMin(b.unite)})`, 'Total']} lignes={lignes} note={b.total === null ? 'Total attendu inconnu : aucune part ne peut être calculée.' : `Total attendu : ${ecrire(b.total)}${b.unite === 's' ? '' : ` (${libelleMin(b.unite)})`}.`}>
      <div ref={ref} className="cadre-svg">
        <svg className="viz" width={largeur} height={Ht} viewBox={`0 0 ${largeur} ${Ht}`} role="img" aria-label={`${b.titre}. ${lignes.map((l) => `${l[0]} : ${l[1]}`).join('. ')}`}>
          {b.pistes.map((p, i) => (
            <g key={i} transform={`translate(0 ${i * 26 + 4})`}>
              <text x={g - 10} y="13" textAnchor="end" className="nom-bande">{p.nom}</text>
              <rect x={g} y="2" width={w} height="14" className="fond-bande" />
              {p.plages.map(([x, y], k) => <rect key={k} x={X(n(x) - (continu ? 0 : 1))} y="2" width={Math.max(2, X(n(y)) - X(n(x) - (continu ? 0 : 1)))} height="14" className={`bande ${classe(p.nom)}`}><title>{`${p.nom} : ${ecrire(x)} à ${ecrire(y)}`}</title></rect>)}
              <text x={g + w + 8} y="13" className="axe">{ecrire(compte(p.plages))}</text>
            </g>
          ))}
          {graduations(debut, fin, Math.max(2, Math.floor(w / 110)), b.unite === 's').filter((v) => continu || Number.isInteger(v)).map((v) => <text key={v} x={X(v)} y={Ht - 8} textAnchor="middle" className="axe">{ecrire(v)}</text>)}
        </svg>
      </div>
    </Figure>
  )
}
