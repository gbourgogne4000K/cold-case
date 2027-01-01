import { useEffect, useState } from 'react'
import { appeler } from '../api/client'
import type { Piece } from '../api/modeles'
import { useEcrire } from '../api/requetes'
import { Bouton, Champ, Chargement, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { Zones } from '../lecteur/Zones'
import { libelle } from '../lib/libelles'
import { pluriel } from '../lib/texte'

export interface Rectangle { x: number; y: number; largeur: number; hauteur: number }
type Droit = 'public' | 'autorise' | 'restreint' | 'extrait' | 'mention' | 'indetermine'
const DROITS: Droit[] = ['public', 'autorise', 'extrait', 'restreint', 'mention', 'indetermine'], ENVOYABLES: Droit[] = ['public', 'autorise', 'extrait']
const borner = (v: number, max: number) => Math.round(Math.max(0, Math.min(max, v)) * 10) / 10
const deplacer = (r: Rectangle, dx: number, dy: number): Rectangle => ({ ...r, x: borner(r.x + dx, 100 - r.largeur), y: borner(r.y + dy, 100 - r.hauteur) })
const etirer = (r: Rectangle, dl: number, dh: number): Rectangle => ({ ...r, largeur: Math.max(1, borner(r.largeur + dl, 100 - r.x)), hauteur: Math.max(1, borner(r.hauteur + dh, 100 - r.y)) })

/** Cacher, regarder le résultat exact, confirmer. Le serveur refait l'image : ce qui est vérifié ici est, à l'octet près, ce qui partira. L'original ne change pas. */
export function PreparerImage({ s, page: depart, pages, fermer, pret }: { s: Piece; page: number | null; pages: number; fermer: () => void; pret: (code: string) => void }) {
  const { case_, peut } = useDossier()
  const { ouvrir } = usePreuve()
  const annoncer = useAnnoncer()
  const pdf = s.support === 'pdf'
  const [page, tourner] = useState(depart ?? 1)
  const [masques, poser] = useState<Rectangle[]>([])
  const [zoom, zoomer] = useState(1)
  const [vu, cocher] = useState(false)
  const [droit, choisir] = useState<Droit | ''>('')
  const [envoi, autoriser] = useState<boolean | null>(null)
  const chemin = { case: case_, source: s.code }, p = pdf ? page : null
  const nue = useEcrire(case_, (n: number | null) => appeler('POST /cases/{case}/sources/{source}/image-preparee/apercu', { chemin, corps: { page: n, masques: [] } }))
  const finale = useEcrire(case_, (m: Rectangle[]) => appeler('POST /cases/{case}/sources/{source}/image-preparee/apercu', { chemin, corps: { page: p, masques: m } }), () => cocher(false))
  const garder = useEcrire(case_, (v: { droit: Droit; transmissible: boolean }, cle) => appeler('POST /cases/{case}/sources/{source}/image-preparee', { chemin, cle, corps: { page: p, masques, empreinte: finale.data!.empreinte, confirmation: true, ...v } }),
    (r) => { annoncer(`${r.source} est prête.${r.transmissible ? ' Vous pourrez la choisir en lançant une lecture.' : ''}`); pret(r.source); ouvrir(r.source) })
  const { mutate: charger } = nue
  useEffect(() => { poser([]); charger(p) }, [charger, p])
  const transmissible = envoi === true, ok = vu && droit !== '' && envoi !== null
  const verifier = finale.data !== undefined
  return (
    <Modale titre={`Préparer ${s.code} pour les agents`} fermer={fermer} large>
      <ol className="etapes" aria-label="Étapes"><li className={verifier ? '' : 'ici'} aria-current={verifier ? undefined : 'step'}>1. Cacher</li><li className={verifier ? 'ici' : ''} aria-current={verifier ? 'step' : undefined}>2. Vérifier</li></ol>
      {!verifier ? (
        <>
          <p>Tracez un rectangle noir sur <strong>chaque visage, chaque nom et chaque plaque</strong> : appuyez, glissez, relâchez. L'original n'est pas modifié.</p>
          <div className="barre-masquage">
            {pdf && pages > 1 && <Champ titre="Page">{(c) => <input {...c} type="number" className="court" min={1} max={pages} value={page} onChange={(e) => tourner(Math.max(1, Math.min(pages, Number(e.target.value) || 1)))} />}</Champ>}
            <div className="bascule" role="group" aria-label="Taille de l'image">{[1, 2, 3].map((z) => <button type="button" key={z} aria-pressed={zoom === z} onClick={() => zoomer(z)}>{z === 1 ? 'Ajustée' : `× ${z}`}</button>)}</div>
            <button type="button" disabled={!nue.data} onClick={() => poser((l) => [...l, { x: 40, y: 40, largeur: 20, hauteur: 20 }])}>Ajouter un rectangle</button>
            <button type="button" disabled={!masques.length} onClick={() => poser((l) => l.slice(0, -1))}>Enlever le dernier</button>
            <span className="secondaire" role="status">{masques.length ? pluriel(masques.length, 'rectangle') : 'Aucun rectangle'}</span>
          </div>
          {nue.error ? <VueErreur erreur={nue.error} reessayer={() => charger(p)} /> : !nue.data ? <Chargement quoi="Ouverture de l'image" /> : (
            <div className="defile image-cadre masquage" tabIndex={0} role="region" aria-label="Image à masquer, zone défilante"><div className="image-fond" style={{ width: `${zoom * 100}%` }}>
              <img src={`data:image/png;base64,${nue.data.image}`} alt={`Pièce ${s.code}, à masquer`} draggable={false} />
              {masques.map((m, i) => <div key={i} className="masque" role="group" tabIndex={0} aria-label={`Rectangle ${i + 1}. Flèches pour le déplacer, Majuscule et flèches pour l'agrandir, Suppr pour l'enlever.`}
                style={{ left: `${m.x}%`, top: `${m.y}%`, width: `${m.largeur}%`, height: `${m.hauteur}%` }}
                onKeyDown={(e) => {
                  const d = ({ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] } as Record<string, [number, number]>)[e.key]
                  if (e.key === 'Delete') { e.preventDefault(); poser((l) => l.filter((_, j) => j !== i)) } else if (d) { e.preventDefault(); poser((l) => l.map((r, j) => (j === i ? (e.shiftKey ? etirer : deplacer)(r, ...d) : r))) }
                }} />)}
              <Zones largeur={100} hauteur={100} unite="%" actif zones={[]} ouvrir={() => {}} surZone={(z) => poser((l) => [...l, { x: z.x, y: z.y, largeur: borner(z.largeur, 100 - z.x), hauteur: borner(z.hauteur, 100 - z.y) }])} />
              {masques.map((m, i) => <button type="button" key={i} className="oter-masque" style={{ left: `${m.x + m.largeur}%`, top: `${m.y}%` }} aria-label={`Enlever le rectangle ${i + 1}`} onClick={() => poser((l) => l.filter((_, j) => j !== i))}><Icone nom="fermer" taille={11} /></button>)}
            </div></div>)}
          {finale.error && <VueErreur erreur={finale.error} />}
          <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton className="principal" disabled={!nue.data || masques.length > 50} enCours={finale.isPending} onClick={() => finale.mutate(masques)}>Voir l'image qui partirait</Bouton></footer>
        </>
      ) : (
        <form onSubmit={(e) => { e.preventDefault(); if (ok) garder.mutate({ droit, transmissible }) }}>
          <p>Voici l'image exacte. Regardez-la en entier, y compris le fond, les reflets et le texte. Le logiciel ne reconnaît ni les visages ni les noms sur une image : <strong>vous êtes le seul contrôle</strong>.</p>
          <div className="bascule" role="group" aria-label="Taille de l'image">{[1, 2, 3].map((z) => <button type="button" key={z} aria-pressed={zoom === z} onClick={() => zoomer(z)}>{z === 1 ? 'Ajustée' : `× ${z}`}</button>)}</div>
          <div className="defile image-cadre masquage" tabIndex={0} role="region" aria-label="Image préparée, zone défilante"><div className="image-fond" style={{ width: `${zoom * 100}%` }}><img src={`data:image/png;base64,${finale.data.image}`} alt="Image telle qu'elle partirait" /></div></div>
          <label className="coche"><input type="checkbox" checked={vu} onChange={(e) => cocher(e.target.checked)} /><strong>J'ai vérifié qu'aucun visage, nom ni plaque ne reste visible.</strong></label>
          <fieldset className="portee-accord"><legend>Cette image pourra-t-elle être envoyée à Claude ?</legend>
            <label className="coche"><input type="radio" name="envoi" checked={envoi === true} disabled={!peut('decider')} onChange={() => { autoriser(true); if (droit && !ENVOYABLES.includes(droit)) choisir('') }} /><span>Oui, si je la choisis dans un plan et que j'accorde l'envoi.</span></label>
            <label className="coche"><input type="radio" name="envoi" checked={envoi === false} onChange={() => autoriser(false)} /><span>Non, elle reste sur ce poste.</span></label>
            {!peut('decider') && <p className="aide">Seul un responsable peut autoriser l'envoi.</p>}</fieldset>
          <Champ titre="Droit d'usage de cette image" requis>{(c) => <select {...c} value={droit} onChange={(e) => choisir(e.target.value as Droit)}><option value="">Choisir…</option>{DROITS.filter((d) => !transmissible || ENVOYABLES.includes(d)).map((d) => <option key={d} value={d}>{libelle(d)}</option>)}</select>}</Champ>
          {garder.error && <VueErreur erreur={garder.error} />}
          <footer className="actions"><button type="button" onClick={() => { finale.reset(); garder.reset() }}>Revenir aux rectangles</button><Bouton type="submit" className="principal" disabled={!ok} enCours={garder.isPending}>Garder cette image</Bouton></footer>
        </form>
      )}
    </Modale>
  )
}
