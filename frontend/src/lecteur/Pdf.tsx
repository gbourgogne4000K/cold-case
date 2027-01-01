import { useEffect, useMemo, useRef, useState } from 'react'
import type { PDFDocumentProxy, PDFPageProxy } from 'pdfjs-dist'
// Version compatible : la principale suppose des fonctions que les navigateurs d'avant 2025 n'ont pas.
import { GlobalWorkerOptions, getDocument } from 'pdfjs-dist/legacy/build/pdf.min.mjs'
import travailleur from 'pdfjs-dist/legacy/build/pdf.worker.min.mjs?url'
import type { PassageCite, Unite } from '../api/modeles'
import { adresse } from '../api/client'
import { Chargement } from '../composants/base'
import type { Selection } from './selection'
import { Zones, type Zone } from './Zones'

GlobalWorkerOptions.workerSrc = travailleur

/** Le fichier original est dessiné par PDF.js ; la couche de texte vient du serveur, pour que chaque position sélectionnée soit celle des citations. */
export function Pdf({ dossier, code, unites, selection, passages, largeur, zone, surZone, choisirMot }: {
  dossier: string; code: string; unites: Unite[]; selection: Selection | null; passages: PassageCite[]; largeur: number; zone: boolean; surZone: (u: Unite, z: Zone) => void; choisirMot: (ref: string) => void
}) {
  const [doc, poser] = useState<PDFDocumentProxy | null>(null)
  const [echec, echouer] = useState(false)
  useEffect(() => {
    const t = getDocument({ url: adresse('/cases/{case}/sources/{source}/original', { case: dossier, source: code }), cMapUrl: '/pdfjs/cmaps/', standardFontDataUrl: '/pdfjs/standard_fonts/', wasmUrl: '/pdfjs/wasm/', iccUrl: '/pdfjs/iccs/', enableXfa: false, disableAutoFetch: true })
    t.promise.then(poser, () => echouer(true))
    return () => { void t.destroy() }
  }, [dossier, code])
  return (
    <div className="pages">
      {echec && <p className="bandeau ton-revoir">Le lecteur PDF n'a pas pu ouvrir l'original. Les pages affichées sont des images produites par le serveur ; le texte reste sélectionnable.</p>}
      {unites.map((u, i) => <Page key={u.numero} {...{ dossier, code, doc, echec, u, i, largeur, zone, surZone, choisirMot }} passages={passages.filter((p) => p.repere === u.repere)} selection={selection?.reperes.includes(u.repere) ? selection : null} />)}
    </div>
  )
}

function Page({ dossier, code, doc, echec, u, i, largeur, passages, selection, zone, surZone, choisirMot }: {
  dossier: string; code: string; doc: PDFDocumentProxy | null; echec: boolean; u: Unite; i: number; largeur: number; passages: PassageCite[]; selection: Selection | null; zone: boolean; surZone: (u: Unite, z: Zone) => void; choisirMot: (ref: string) => void
}) {
  const cadre = useRef<HTMLDivElement>(null), toile = useRef<HTMLCanvasElement>(null)
  const [visible, voir] = useState(false)
  const [dessinee, finir] = useState(false)
  const g = u.geometrie, L = Number(g.largeur ?? 595), H = Number(g.hauteur ?? 842), hauteur = (largeur * H) / L
  useEffect(() => {
    const o = new IntersectionObserver(([e]) => { if (e.isIntersecting) { voir(true); o.disconnect() } }, { root: cadre.current!.closest('.contenu'), rootMargin: '600px' })
    o.observe(cadre.current!)
    return () => o.disconnect()
  }, [])
  useEffect(() => {
    if (!doc || !visible) return
    let tache: ReturnType<PDFPageProxy['render']> | null = null, fini = false
    void doc.getPage(u.numero).then((p) => {
      if (fini) return
      const r = Math.min(2, devicePixelRatio || 1), v = p.getViewport({ scale: 1 }), vue = p.getViewport({ scale: (largeur / v.width) * r }), c = toile.current!
      c.width = Math.floor(vue.width); c.height = Math.floor(vue.height)
      tache = p.render({ canvas: c, viewport: vue })
      return tache.promise.then(() => finir(true))
    }).catch(() => {})
    return () => { fini = true; tache?.cancel() }
  }, [doc, visible, largeur, u.numero])
  const cs = useMemo(() => Array.from(u.texte), [u.texte])
  const cites = passages.filter((p) => p.debut !== null)
  const entieres = passages.filter((p) => p.debut === null && !p.zone)
  return (
    <section className="page-pdf" ref={cadre} data-u={i} data-repere={u.repere} aria-label={`Page ${u.numero}`} style={{ width: largeur }}>
      <header><span>Page {u.numero}{g.imprimee && g.imprimee !== String(u.numero) ? `, imprimée ${g.imprimee}` : ''}</span><span className="secondaire">{u.moteur === 'tesseract' ? 'texte lu automatiquement, à contrôler' : u.moteur === 'correction' ? 'texte corrigé à la main' : u.texte ? 'texte du fichier' : g.blanche ? 'page blanche' : 'aucun texte'}</span>{entieres.length > 0 && <span className="secondaire">page citée par {entieres.flatMap((p) => p.usages.map((x) => x.code)).join(', ')}</span>}</header>
      <div className={`feuille ${selection && selection.debut === null ? 'choisie' : ''}`} style={{ height: hauteur }}>
        {echec ? visible && <img src={adresse('/cases/{case}/sources/{source}/pages/{page}/image', { case: dossier, source: code, page: u.numero }, { ppp: 130 })} alt={`Page ${u.numero}`} /> : <canvas ref={toile} aria-hidden="true" />}
        {!dessinee && !echec && <Chargement quoi={`Page ${u.numero}`} />}
        {visible && <div className="couche-texte" lang="fr">
          {(g.mots ?? []).map(([d, f, x0, y0, x1, y1], k) => {
            const pris = selection && selection.debut !== null && d < selection.fin! && f > selection.debut!, cite = cites.find((p) => d < p.fin! && f > p.debut!)
            const h = ((y1 - y0) / H) * hauteur
            return <span key={k} data-mot={`${d}:${f}`} className={`${pris ? 'pris' : ''} ${cite ? 'cite' : ''}`} title={cite ? `Cité par ${cite.usages.map((x) => x.code).join(', ')}` : undefined} onClick={cite && (() => { if (window.getSelection()?.isCollapsed) choisirMot(cite.ref) })}
              style={{ left: `${(x0 / L) * 100}%`, top: `${(y0 / H) * 100}%`, width: `${((x1 - x0) / L) * 100}%`, height: h, fontSize: Math.max(4, h * 0.92) }}>{cs.slice(d, f).join('')} </span>
          })}
        </div>}
        {visible && <Zones largeur={L} hauteur={H} unite="pt" actif={zone} zones={passages.filter((p) => p.zone)} surZone={(z) => surZone(u, z)} ouvrir={choisirMot} />}
      </div>
    </section>
  )
}
