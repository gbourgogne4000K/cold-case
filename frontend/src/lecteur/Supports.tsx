import { Fragment, useEffect, useMemo, useRef, useState } from 'react'
import { adresse } from '../api/client'
import type { PassageCite, Unite } from '../api/modeles'
import { Champ } from '../composants/base'
import { Icone } from '../composants/Icone'
import { libelle, mentionIA } from '../lib/libelles'
import { afficherDuree, versFlottant } from '../lib/nombres'
import { fragmenter, type Marque } from '../lib/texte'
import type { Selection } from './selection'
import { Zones, type Zone } from './Zones'

export interface PropsSupport { dossier: string; code: string; unites: Unite[]; selection: Selection | null; passages: PassageCite[]; choisirUnite: (i: number, etendre?: boolean) => void; ouvrir: (ref: string) => void; surZone: (u: Unite, z: Record<string, unknown>) => void; zone: boolean }

const marques = (u: Unite, sel: Selection | null, ps: PassageCite[]): Marque[] => [
  ...ps.filter((p) => p.debut !== null).map((p): Marque => ({ debut: p.debut!, fin: p.fin!, classe: 'cite', titre: `Cité par ${p.usages.map((x) => x.code).join(', ')}`, ref: p.ref })),
  ...(sel?.debut != null && sel.reperes[0] === u.repere ? [{ debut: sel.debut, fin: sel.fin!, classe: 'pris' }] : []),
  ...(u.geometrie.revue_visuelle ?? []).map((r): Marque => ({ debut: r.debut, fin: r.fin, classe: 'douteux', titre: `${r.nature} lue avec une faible confiance : à contrôler sur l'image` })),
]
export function TexteUnite({ u, selection, passages }: { u: Unite; selection: Selection | null; passages: PassageCite[] }) {
  return <span data-texte="" className="lecture">{u.texte ? fragmenter(u.texte, marques(u, selection, passages)).map((f, i) => (f.marques.length ? <mark key={i} className={f.marques.map((m) => m.classe).join(' ')} title={f.marques.map((m) => m.titre).filter(Boolean).join('. ') || undefined}>{f.texte}</mark> : <Fragment key={i}>{f.texte}</Fragment>)) : null}</span>
}
const Usages = ({ ps, ouvrir }: { ps: PassageCite[]; ouvrir: (r: string) => void }) => { const c = [...new Map(ps.flatMap((p) => p.usages.filter((u) => u.categorie !== 'MOD').map((u) => [u.code, u]))).values()]; return c.length ? <span className="usages">{c.slice(0, 4).map((u) => <button type="button" key={u.code} className="ref" title={u.ia ? `${u.titre} (${mentionIA(u.ia)})` : u.titre} onClick={() => ouvrir(u.code)}>{u.code}</button>)}{c.length > 4 && <span className="secondaire">+{c.length - 4}</span>}</span> : null }

export function Lignes({ unites, selection, passages, choisirUnite, ouvrir }: PropsSupport) {
  const GENRES: Record<string, string> = { paragraphe: 'Texte', cellule: 'Tableaux', note: 'Notes', commentaire: 'Commentaires' }
  const melange = new Set(unites.map((u) => u.type)).size > 1
  return (
    <ol className="unites">{unites.map((u, i) => {
      const ps = passages.filter((p) => p.repere === u.repere)
      return (
        <Fragment key={`${u.type}${u.numero}`}>{melange && u.type !== unites[i - 1]?.type && <li className="genre-unites">{GENRES[u.type] ?? libelle(u.type)}</li>}<li data-u={i} data-repere={u.repere} className={`unite t-${u.type} ${selection?.reperes.includes(u.repere) ? 'choisie' : ''} ${ps.some((p) => p.debut === null) ? 'citee' : ''}`}>
          <button type="button" className="repere" aria-pressed={selection?.reperes.includes(u.repere) ?? false} title={`Sélectionner ${u.repere}. Majuscule et clic étend la sélection.`} onClick={(e) => choisirUnite(i, e.shiftKey)}>{u.repere}</button>
          {u.texte ? <TexteUnite u={u} selection={selection} passages={ps} /> : <span className="absent">{u.illisible ? 'illisible' : 'sans texte'}</span>}
          <Usages ps={ps} ouvrir={ouvrir} />
        </li></Fragment>)
    })}</ol>
  )
}

const lettre = (n: number): string => (n > 26 ? lettre(Math.floor((n - 1) / 26)) : '') + String.fromCharCode(65 + ((n - 1) % 26))
export function Classeur(p: PropsSupport) {
  const feuilles = useMemo(() => {
    const m = new Map<string, { cellules: Map<string, number>; l: number[]; c: number[] }>()
    p.unites.forEach((u, i) => {
      const g = u.geometrie as { feuille?: string; ligne?: number; colonne?: number }
      if (u.type !== 'cellule' || !g.feuille || !g.ligne || !g.colonne) return
      const f = m.get(g.feuille) ?? { cellules: new Map<string, number>(), l: [] as number[], c: [] as number[] }
      f.cellules.set(`${g.ligne}:${g.colonne}`, i); f.l.push(g.ligne); f.c.push(g.colonne); m.set(g.feuille, f)
    })
    return m
  }, [p.unites])
  const voulue = p.selection?.reperes[0]?.split('!')[0]
  const [feuille, choisir] = useState<string | null>(null)
  useEffect(() => { if (voulue) choisir(voulue) }, [voulue])
  const nom = feuille && feuilles.has(feuille) ? feuille : [...feuilles.keys()][0], f = feuilles.get(nom)
  if (!f) return <Lignes {...p} />
  const lignes = [...new Set(f.l)].sort((a, b) => a - b), max = Math.max(...f.c), min = Math.min(...f.c), cols = Array.from({ length: max - min + 1 }, (_, k) => min + k)
  const notes = p.unites.filter((u) => u.type !== 'cellule')
  return (
    <>
      <div className="bascule" role="group" aria-label="Feuilles">{[...feuilles.keys()].map((n) => <button type="button" key={n} aria-pressed={n === nom} onClick={() => choisir(n)}>{n}</button>)}</div>
      <div className="defile classeur" tabIndex={0} role="region" aria-label={`Feuille ${nom}`}><table><thead><tr><th scope="col" />{cols.map((c) => <th key={c} scope="col">{lettre(c)}</th>)}</tr></thead>
        <tbody>{lignes.map((l) => <tr key={l}><th scope="row">{l}</th>{cols.map((c) => {
          const i = f.cellules.get(`${l}:${c}`)
          if (i === undefined) return <td key={c} />
          const u = p.unites[i], ps = p.passages.filter((x) => x.repere === u.repere)
          return <td key={c} data-u={i} data-repere={u.repere} className={`${p.selection?.reperes.includes(u.repere) ? 'choisie' : ''} ${ps.length ? 'citee' : ''} ${u.geometrie.formule ? 'formule' : ''}`}><button type="button" aria-label={`${u.repere} : ${u.texte}`} title={u.geometrie.formule ? `Formule jamais calculée. Dernière valeur enregistrée : ${String(u.geometrie.valeur_en_cache ?? 'inconnue')}` : u.repere} onClick={() => p.choisirUnite(i)}>{u.texte}</button></td>
        })}</tr>)}</tbody></table></div>
      {notes.length > 0 && <section><h3>Commentaires de cellule</h3><Lignes {...p} unites={notes} choisirUnite={(i, e) => p.choisirUnite(p.unites.indexOf(notes[i]), e)} /></section>}
    </>
  )
}

export function Image_(p: PropsSupport) {
  const u = p.unites[0], ref = useRef<HTMLImageElement>(null)
  const [t, mesurer] = useState<[number, number]>([Number(u.geometrie.largeur ?? 1), Number(u.geometrie.hauteur ?? 1)])
  const [zoom, zoomer] = useState(1)
  const [echec, echouer] = useState(false)
  return (
    <>
      <div className="bascule" role="group" aria-label="Taille de l'image">{[1, 1.5, 2, 3].map((z) => <button type="button" key={z} aria-pressed={zoom === z} onClick={() => zoomer(z)}>{z === 1 ? 'Ajustée' : `× ${String(z).replace('.', ',')}`}</button>)}</div>
      <div className="defile image-cadre" tabIndex={0} role="region" aria-label="Image, zone défilante">
        {echec ? <p className="bandeau ton-ecart">Cette image ne s'affiche pas dans le navigateur.</p> : <div className="image-fond" style={{ width: `${zoom * 100}%`, maxWidth: zoom === 1 ? t[0] * 2 : undefined }}>
          <img ref={ref} src={adresse('/cases/{case}/sources/{source}/original', { case: p.dossier, source: p.code })} alt={`Pièce ${p.code}`} onError={() => echouer(true)} onLoad={(e) => mesurer([e.currentTarget.naturalWidth, e.currentTarget.naturalHeight])} />
          <Zones largeur={t[0]} hauteur={t[1]} unite="px" actif={p.zone} zones={p.passages.filter((x) => x.zone)} surZone={(z: Zone) => p.surZone(u, z)} ouvrir={p.ouvrir} />
        </div>}
      </div>
      <h3>Texte de l'image</h3>
      <Lignes {...p} />
    </>
  )
}

export function Media(p: PropsSupport & { video: boolean }) {
  const ref = useRef<HTMLVideoElement & HTMLAudioElement>(null)
  const [t, avancer] = useState(0)
  const [de, poserDe] = useState(''), [a, poserA] = useState('')
  const [illisible, signaler] = useState(false)
  const src = adresse('/cases/{case}/sources/{source}/original', { case: p.dossier, source: p.code })
  const bornes = (u: Unite) => [versFlottant(u.geometrie.debut_s ?? null) ?? 0, versFlottant(u.geometrie.fin_s ?? null) ?? 0]
  const courant = p.unites.findIndex((u) => { const [x, y] = bornes(u); return t >= x && t < y })
  const aller = (s: number) => { if (ref.current) { ref.current.currentTime = s; void ref.current.play().catch(() => {}) } }
  const x = versFlottant(de), y = versFlottant(a), u = p.unites.find((v) => { const [b, c] = bornes(v); return x !== null && x >= b && x < c })
  const P = { ref, src, controls: true, preload: 'metadata', onError: () => signaler(true), onTimeUpdate: (e: React.SyntheticEvent<HTMLMediaElement>) => avancer(e.currentTarget.currentTime) } as const
  return (
    <div className="media">
      {p.video ? <video {...P} /> : <audio {...P} />}
      {illisible && <p className="bandeau ton-revoir" role="status">Ce navigateur ne sait pas lire ce format. La pièce est intacte : ouvrez l'original avec un autre lecteur. Ses repères de temps restent citables ci-dessous.</p>}
      <div className="intervalle">
        <strong>{afficherDuree(Math.round(t * 10) / 10)}</strong>
        <button type="button" onClick={() => poserDe(t.toFixed(2))}>Début ici</button><button type="button" onClick={() => poserA(t.toFixed(2))}>Fin ici</button>
        <Champ titre="De (s)">{(q) => <input {...q} className="court" value={de} onChange={(e) => poserDe(e.target.value)} />}</Champ><Champ titre="À (s)">{(q) => <input {...q} className="court" value={a} onChange={(e) => poserA(e.target.value)} />}</Champ>
        <button type="button" disabled={x === null} onClick={() => aller(x!)}>Écouter</button>
        <button type="button" disabled={x === null || y === null || y <= x || !u} onClick={() => p.surZone(u!, { type: 'intervalle', debut_s: de.replace(',', '.'), fin_s: a.replace(',', '.'), unite: 's' })}>Enregistrer cet intervalle</button>
      </div>
      <ol className="unites">{p.unites.map((v, i) => {
        const ps = p.passages.filter((z) => z.repere === v.repere), [b, c] = bornes(v)
        return <li key={v.numero} data-u={i} data-repere={v.repere} className={`unite ${i === courant ? 'en-lecture' : ''} ${p.selection?.reperes.includes(v.repere) ? 'choisie' : ''}`}><button type="button" className="repere" onClick={() => p.choisirUnite(i)} title={`Sélectionner ${v.repere}`}>{afficherDuree(b)}</button><button type="button" className="icone-seule" aria-label={`Lire à partir de ${afficherDuree(b)}`} onClick={() => aller(b)}><Icone nom="chevron" taille={12} /></button>{v.texte ? <TexteUnite u={v} selection={p.selection} passages={ps} /> : <span className="absent">Pas encore transcrit, jusqu'à {afficherDuree(c)}</span>}<Usages ps={ps} ouvrir={p.ouvrir} /></li>
      })}</ol>
    </div>
  )
}
