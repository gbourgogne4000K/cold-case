import { useId, useState } from 'react'
import type { BlocFrise, Bornes, Cellule, ElementFrise } from '../api/modeles'
import { usePreuve } from '../composants/contextes'
import { afficherDuree, afficherInstant, graduations, lireOrigine, versFlottant } from '../lib/nombres'
import { libelle, libelleMin, ton } from '../lib/libelles'
import { BoutonsZoom, Figure, surTouche, useFenetre, useLargeur } from './Figure'

type Mode = 'corrige' | 'brut' | 'deux'
interface Barre { e: ElementFrise; a: number | null; b: number | null; brut: boolean }
type Cote = 'droite' | 'gauche' | 'dedans'

/** Première ligne libre pour chaque boîte [debut, fin], libellé compris : rien ne se superpose. */
export function ranger(boites: [number, number][]): number[] {
  const lignes: [number, number][][] = []
  return boites.map(([d, f]) => {
    let r = lignes.findIndex((l) => l.every(([x, y]) => f <= x || d >= y))
    if (r < 0) r = lignes.push([]) - 1
    lignes[r].push([d, f])
    return r
  })
}

const instant = (v: Bornes['min'], b: BlocFrise) => (v === null ? 'inconnu' : b.origine ? afficherInstant(v, b.origine) : afficherDuree(v))
export function lignesFrise(b: BlocFrise): { colonnes: string[]; lignes: Cellule[][] } {
  const brut = b.pistes.some((p) => p.elements.some((e) => e.brut))
  return {
    colonnes: ['Piste', 'Élément', 'Au plus tôt', 'Au plus tard', ...(brut ? ['Brut, au plus tôt', 'Brut, au plus tard'] : []), 'Statut', 'Référence'],
    lignes: b.pistes.flatMap((p) => p.elements.map((e) => [p.nom, e.libelle, instant(e.min, b), instant(e.max, b), ...(brut ? [e.brut ? instant(e.brut.min, b) : null, e.brut ? instant(e.brut.max, b) : null] : []),
      e.suppose ? 'supposé' : e.etat ? libelleMin(e.etat) : 'sourcé', e.ref ? { ref: e.ref } : null])),
  }
}

export function Frise({ b, hauteurLigne = 30 }: { b: BlocFrise; hauteurLigne?: number }) {
  const preuve = usePreuve()
  const uid = useId().replace(/\W/g, '')
  const [ref, largeur] = useLargeur<HTMLDivElement>()
  const avecBrut = b.pistes.some((p) => p.elements.some((e) => e.brut))
  const [mode, choisir] = useState<Mode>(avecBrut ? 'deux' : 'corrige')
  const valeurs = b.pistes.flatMap((p) => p.elements.flatMap((e) => [e.min, e.max, e.brut?.min, e.brut?.max])).map((v) => versFlottant(v)).filter((v) => v !== null)
  const bas = valeurs.length ? Math.min(...valeurs) : 0, haut = valeurs.length ? Math.max(...valeurs) : 1
  const marge = Math.max((haut - bas) * 0.06, haut === bas ? 30 : 0)
  const f = useFenetre(bas - marge, haut + marge)
  const g = largeur < 620 ? 96 : 168, w = Math.max(120, largeur - g - 12)
  const X = (v: number) => g + ((v - f.a) / (f.b - f.a)) * w
  const duree = b.unite === 's'

  let y = 30
  const pistes = b.pistes.map((p) => {
    const barres = p.elements.flatMap((e) => {
      const r: Barre[] = []
      if (mode !== 'brut' || !e.brut) r.push({ e, a: versFlottant(e.min), b: versFlottant(e.max), brut: false })
      if (e.brut && mode !== 'corrige' && (mode === 'brut' || e.brut.min !== e.min || e.brut.max !== e.max)) r.push({ e, a: versFlottant(e.brut.min), b: versFlottant(e.brut.max), brut: true })
      return r
    })
    const places = barres.map((x) => {
      const xa = x.a === null ? g : X(x.a), xb = x.b === null ? g + w + 12 : X(x.b), texte = `${x.e.libelle.length > 38 ? `${x.e.libelle.slice(0, 37)}…` : x.e.libelle}${x.brut ? ' (brut)' : ''}`
      const l = texte.length * 6.4 + 16, fin = Math.max(xb, xa + 4) + (x.a !== null && x.a === x.b ? 7 : 0)
      const cote: Cote = fin + l <= g + w + 12 ? 'droite' : fin - xa >= l ? 'dedans' : xa - l >= g ? 'gauche' : 'dedans'
      const boite: [number, number] = [cote === 'gauche' ? xa - l : xa - 4, cote === 'droite' ? fin + l : fin + 4]
      return { ...x, xa, xb, texte: cote === 'dedans' && fin - xa < l ? (fin - xa > 60 ? `${texte.slice(0, Math.floor((fin - xa - 16) / 6.4) - 1)}…` : '') : texte, cote, boite }
    })
    const rangs = ranger(places.map((x) => x.boite)), rangees = places.map((x, k) => ({ ...x, rang: rangs[k] }))
    const h = Math.max(1, ...rangees.map((r) => r.rang + 1)) * hauteurLigne + 10
    const haut_ = y
    y += h
    return { nom: p.nom, barres: rangees, y: haut_, h }
  })
  const H = y + 8
  const reperes = graduations(f.a, f.b, Math.max(2, Math.floor(w / 130)), duree)
  const { colonnes, lignes } = lignesFrise(b)
  const o = lireOrigine(b.origine)
  const tous = pistes.flatMap((p) => p.barres)
  return (
    <Figure titre={b.titre} colonnes={colonnes} lignes={lignes}
      commandes={<>
        {avecBrut && <div className="bascule" role="group" aria-label="Heures affichées">{(['deux', 'corrige', 'brut'] as Mode[]).map((m) => <button type="button" key={m} aria-pressed={mode === m} onClick={() => choisir(m)}>{{ deux: 'Brut et corrigé', corrige: 'Corrigé', brut: 'Brut' }[m]}</button>)}</div>}
        <BoutonsZoom plus={() => f.zoomer(1.6)} moins={() => f.zoomer(1 / 1.6)} tout={f.tout} zoome={f.zoome} gauche={() => f.glisser(-(f.b - f.a) / 4)} droite={() => f.glisser((f.b - f.a) / 4)} />
      </>}
      legende={[{ classe: 'barre', texte: 'Bornes sourcées' }, ...(tous.some((x) => x.brut) ? [{ classe: 'barre brut', texte: 'Heure brute affichée' }] : []),
        ...(tous.some((x) => x.e.suppose) ? [{ classe: 'barre suppose', texte: 'Supposé' }] : []), ...(tous.some((x) => x.e.etat === 'calcule') ? [{ classe: 'barre calcule', texte: 'Calculé' }] : []),
        ...(tous.some((x) => x.a === null || x.b === null) ? [{ classe: 'barre ouverte', texte: 'Borne inconnue, bord ouvert' }] : [])]}
      note={o ? `Heures civiles de l'origine du ${o.date}. Une barre couvre l'intervalle possible, pas une durée.` : 'Une barre couvre l’intervalle possible, pas une durée.'}>
      <div ref={ref} className="cadre-svg" onWheel={(e) => { if (e.ctrlKey) f.zoomer(e.deltaY < 0 ? 1.25 : 0.8, Math.max(0, Math.min(1, (e.nativeEvent.offsetX - g) / w))) }}>
        <svg className="viz" width={largeur} height={H} viewBox={`0 0 ${largeur} ${H}`} role="group" aria-label={`${b.titre}, ${lignes.length} éléments. L'affichage en tableau donne les mêmes valeurs.`}>
          <defs>
            <linearGradient id={`${uid}g`}><stop offset="0" stopColor="white" stopOpacity="0.95" /><stop offset="1" stopColor="white" stopOpacity="0" /></linearGradient>
            <linearGradient id={`${uid}d`}><stop offset="0" stopColor="white" stopOpacity="0" /><stop offset="1" stopColor="white" stopOpacity="0.95" /></linearGradient>
            <clipPath id={`${uid}c`}><rect x={g} y="0" width={w + 12} height={H} /></clipPath>
          </defs>
          {reperes.map((r) => <g key={r}><line x1={X(r)} x2={X(r)} y1="22" y2={H - 4} className="grille" /><text x={X(r)} y="15" className="axe" textAnchor="middle">{b.origine ? afficherInstant(r, b.origine) : afficherDuree(r)}</text></g>)}
          {pistes.map((p, i) => (
            <g key={`${p.nom}${i}`}>
              <line x1="0" x2={largeur} y1={p.y} y2={p.y} className="separe" />
              <foreignObject x="0" y={p.y + 4} width={g - 10} height={p.h - 6}><div className="nom-piste" title={p.nom}>{p.nom}</div></foreignObject>
              <g clipPath={`url(#${uid}c)`}>
                {p.barres.map((x, k) => {
                  const { xa, xb } = x
                  const yy = p.y + 7 + x.rang * hauteurLigne, ponctuel = x.a !== null && x.a === x.b, ww = Math.max(xb - xa, 3)
                  const ouvrir = x.e.ref ? () => preuve.ouvrir(x.e.ref!) : undefined
                  const dit = `${x.e.libelle}${x.brut ? ', heure brute' : ''}${x.e.suppose ? ', supposé' : ''} : ${ponctuel ? instant(x.brut ? x.e.brut!.min : x.e.min, b) : `de ${instant(x.brut ? x.e.brut!.min : x.e.min, b)} à ${instant(x.brut ? x.e.brut!.max : x.e.max, b)}`}${x.e.etat ? `, ${libelle(x.e.etat)}` : ''}`
                  if (xb < g - 2 || xa > g + w + 12) return null
                  const classe = `barre ${x.brut ? 'brut' : ''} ${x.e.suppose ? 'suppose' : ''} ${x.e.etat ? `etat-${x.e.etat} barre-${ton(x.e.etat)}` : ''} ${x.e.etat === 'calcule' ? 'calcule' : ''}`
                  return (
                    <g key={k} className={ouvrir ? 'element actif' : 'element'} {...(ouvrir ? { tabIndex: 0, role: 'button', onClick: ouvrir, onKeyDown: surTouche(ouvrir) } : {})} aria-label={dit}>
                      <title>{dit}</title>
                      {ponctuel ? <path d={`M${xa} ${yy} l7 9 l-7 9 l-7 -9z`} className={classe} /> : <rect x={xa} y={yy + (x.brut ? 4 : 1)} width={ww} height={x.brut ? 9 : 16} rx="2" className={classe} />}
                      {x.a === null && <><rect x={g} y={yy} width={Math.min(28, ww)} height="18" fill={`url(#${uid}g)`} /><text x={g + 3} y={yy + 13} className="borne">‹ ?</text></>}
                      {x.b === null && <><rect x={xb - 28} y={yy} width="28" height="18" fill={`url(#${uid}d)`} /><text x={xb - 4} y={yy + 13} className="borne" textAnchor="end">? ›</text></>}
                      {x.texte && <text x={x.cote === 'dedans' ? Math.max(xa, g) + 7 : x.cote === 'gauche' ? xa - (ponctuel ? 12 : 7) : xb + (ponctuel ? 12 : 7)} y={yy + 13} textAnchor={x.cote === 'gauche' ? 'end' : undefined} className={x.cote === 'dedans' ? 'texte-barre dedans' : 'texte-barre'}>{x.texte}</text>}
                    </g>
                  )
                })}
              </g>
            </g>
          ))}
        </svg>
      </div>
    </Figure>
  )
}
