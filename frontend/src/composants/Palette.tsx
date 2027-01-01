import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLire } from '../api/requetes'
import { ECRANS } from '../ecrans/Cadre'
import { genreRef, reduire } from '../lib/texte'
import { useDossier, usePreuve } from './contextes'
import { Modale } from './Modale'

interface Commande { cle: string; nom: string; detail: string; genre: string; faire: () => void }
/** Commandes métier de la spécification. Celles qui lancent des tâches ouvrent d'abord l'aperçu du plan. */
export const METIER: [string, string, string][] = [
  ['/OUVRIR', 'Cadrer, inventorier et préparer les premiers lots (M01 à M05)', '/agents?commande=OUVRIR'], ['/LOT', 'Traiter un sous-ensemble de pièces (M05 à M12)', '/agents?commande=LOT'],
  ['/EXPLORER', 'Premier cycle, de la question à deux branches', '/agents?commande=EXPLORER'], ['/AUDIT_COMPLET', 'Planifier les 52 modules et leurs 260 statuts', '/agents?commande=AUDIT_COMPLET'],
  ['/CONFRONTER', 'Comparer les récits et qualifier les écarts (M13 à M16)', '/agents?commande=CONFRONTER'], ['/HORLOGES', 'Recaler les horloges et propager (M17 à M20)', '/agents?commande=HORLOGES'],
  ['/RECONSTITUER', 'Parcours, états de scène et perception (M17 à M26, M38)', '/agents?commande=RECONSTITUER'], ['/TRACES', 'Examen technique et matériel (M25 à M28, M33 à M36)', '/agents?commande=TRACES'],
  ['/ECRIT', 'Textes, corpus et disponibilité des sources (M29 à M32)', '/agents?commande=ECRIT'], ['/HYPOTHESES', 'Scénarios, prédictions et matrice (M37 à M40)', '/agents?commande=HYPOTHESES'],
  ['/GELER', 'Figer une prédiction après décision humaine (M39)', '/pistes'], ['/CONTRE', 'Rival, retrait des appuis et biais (M41 à M44)', '/agents?commande=CONTRE'], ['/PISTES', 'Priorités et brouillons non envoyés (M45 à M48)', '/agents?commande=PISTES'],
  ['/NOUVEAU', 'Intégrer une pièce nouvelle et recalculer (M49)', '/methode/M49'], ['/BILAN', 'Constats, réserves et reprise (M50 à M52)', '/agents?commande=BILAN'], ['/REGISTRE', 'Objets, décisions et exports du dossier', '/journal?vue=registre'],
]

export function Palette({ fermer, aide }: { fermer: () => void; aide: () => void }) {
  const { case_, lien } = useDossier()
  const preuve = usePreuve()
  const aller = useNavigate()
  const [q, poser] = useState('')
  const [i, viser] = useState(0)
  const ms = useLire('GET /methode', {}, { staleTime: Infinity })
  const tb = useLire('GET /cases/{case}/vues/tableau', { chemin: { case: case_ } })
  const ss = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const toutes = useMemo<Commande[]>(() => {
    const vers = (c: string) => () => { aller(lien(c)); fermer() }
    const p = tb.data?.prochaine
    return [
      ...(p ? ['/REPRISE', '/SUIVANT'].map((c) => ({ cle: c, nom: c, detail: p.texte, genre: 'Commande', faire: () => { allerA(p, aller, lien, preuve.ouvrir); fermer() } })) : []),
      ...METIER.map(([c, d, l]) => ({ cle: c, nom: c, detail: d, genre: 'Commande', faire: vers(l) })),
      ...ECRANS.flat().map(([c, t]) => ({ cle: `e${c}`, nom: t, detail: '', genre: 'Écran', faire: vers(c) })),
      ...(ms.data ?? []).map((m) => ({ cle: m.id, nom: `${m.id} ${m.titre}`, detail: `/MODULE ${m.id} · ${m.nom_phase}`, genre: 'Module', faire: vers(`/methode/${m.id}`) })),
      ...(ss.data?.sources ?? []).slice(0, 400).map((s) => ({ cle: s.code, nom: `${s.code} ${s.titre}`, detail: '', genre: 'Pièce', faire: vers(`/pieces/${s.code}`) })),
      { cle: 'aide', nom: 'Raccourcis clavier', detail: '', genre: 'Aide', faire: aide },
    ]
  }, [ms.data, tb.data, ss.data, aller, lien, fermer, aide, preuve])
  const mots = reduire(q).split(/\s+/).filter(Boolean)
  const t = q.trim(), numero = t.toUpperCase(), direct: Commande[] = !ms.data && /^[MX]\d\d$/.test(numero)
    ? [{ cle: 'module', nom: `Ouvrir ${numero}`, detail: '', genre: 'Module', faire: () => { aller(lien(`/methode/${numero}`)); fermer() } }]   // la liste des modules n'est pas encore arrivée : Entrée marche déjà
    : genreRef(t) ? [{ cle: 'ref', nom: `Ouvrir ${t}`, detail: 'dans le volet de preuve', genre: 'Référence', faire: () => { preuve.ouvrir(t); fermer() } }] : []
  const liste = [...direct, ...toutes.filter((c) => mots.every((m) => reduire(`${c.nom} ${c.detail}`).includes(m)))].slice(0, 60)
  const actif = Math.min(i, liste.length - 1)
  return (
    <Modale titre="Commandes" fermer={fermer}>
      <input className="saisie-palette" autoFocus role="combobox" aria-expanded="true" aria-controls="liste-palette" aria-activedescendant={liste[actif] ? `cmd-${actif}` : undefined} aria-label="Commande, écran, module, pièce ou référence" placeholder="Commande, écran, module, pièce ou référence"
        value={q} onChange={(e) => { poser(e.target.value); viser(0) }} onKeyDown={(e) => {
          if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); const n = Math.max(0, Math.min(liste.length - 1, actif + (e.key === 'ArrowDown' ? 1 : -1))); viser(n); document.getElementById(`cmd-${n}`)?.scrollIntoView({ block: 'nearest' }) }
          else if (e.key === 'Enter') { e.preventDefault(); liste[actif]?.faire() }
          else if (e.key === 'k' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); fermer() }
        }} />
      <ul className="palette" role="listbox" id="liste-palette" aria-label="Commandes trouvées">
        {liste.map((c, k) => <li key={c.cle} id={`cmd-${k}`} role="option" aria-selected={k === actif} onMouseMove={() => viser(k)} onClick={c.faire}><span><strong>{c.nom}</strong>{c.detail && <span className="secondaire">{c.detail}</span>}</span><span className="genre">{c.genre}</span></li>)}
      </ul>
      {!liste.length && <p className="absent">Aucune commande ne correspond. Essayez un numéro de module (M20) ou une référence (A001).</p>}
    </Modale>
  )
}

export function allerA(p: { ecran: string; filtre: Record<string, string> }, aller: (c: string) => void, lien: (c: string) => string, ouvrir: (r: string) => void) {
  const f = p.filtre
  if (p.ecran === 'ref') ouvrir(f.code)
  else if (p.ecran === 'piece') aller(lien(`/pieces/${f.code}${f.rep ? `?rep=${encodeURIComponent(f.rep)}` : ''}`))
  else if (p.ecran === 'module') aller(lien(`/methode/${f.module}`))
  else if (p.ecran === 'assertions') aller(lien(`/assertions?etat=${f.etat}`))
  else aller(lien('/pieces'))
}
