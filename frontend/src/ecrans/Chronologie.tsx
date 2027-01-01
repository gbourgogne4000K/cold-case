import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import type { BlocFrise, Cellule, EvenementDate } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Tableau } from '../composants/Tableau'
import { libelle, mentionIA } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherInstant } from '../lib/nombres'
import { pluriel, reduire } from '../lib/texte'
import { Frise } from '../vues/Frise'
import { FichesModules, PageTitre } from './commun'

type Groupe = 'acteur' | 'lieu' | 'appareil'
const INCONNU: Record<Groupe, string> = { acteur: 'Acteur non précisé', lieu: 'Lieu non précisé', appareil: 'Heure de référence' }

/** Un événement à plusieurs acteurs figure sur la piste de chacun : ce n'est pas un doublon. */
export function versFrise(es: EvenementDate[], origine: string | null, g: Groupe): BlocFrise {
  const pistes = new Map<string, BlocFrise['pistes'][number]['elements']>()
  for (const e of es) {
    const t = e.corrige ?? e.brut
    if (!t) continue
    const noms = g === 'acteur' ? e.acteurs : g === 'lieu' ? (e.lieu ? [e.lieu] : []) : e.horloge ? [e.horloge] : []
    for (const n of noms.length ? noms : [INCONNU[g]]) pistes.set(n, [...(pistes.get(n) ?? []), { libelle: e.ia ? `${e.libelle} (${mentionIA(e.ia)})` : e.libelle, min: t.min, max: t.max, ref: e.code, brut: e.corrige ? e.brut : null, suppose: e.etat === 'suppose', etat: e.corrige ? undefined : 'non_calibre' }])
  }
  const tri = [...pistes].sort(([a], [b]) => Number(a === INCONNU[g]) - Number(b === INCONNU[g]) || a.localeCompare(b, 'fr'))
  return { type: 'frise', titre: 'Événements du dossier', origine, unite: 's', pistes: tri.map(([nom, elements]) => ({ nom, elements })) }
}

export function Chronologie() {
  const { case_, lien } = useDossier()
  const [f, filtrer] = useMemoire(`chrono:${case_}`, { groupe: 'acteur' as Groupe, q: '', statut: '', vue: 'frise' as 'frise' | 'table' | 'fiches' })
  const q = useLire('GET /cases/{case}/timeline', { chemin: { case: case_ } })
  const es = useMemo(() => { const m = reduire(f.q); return (q.data?.evenements ?? []).filter((e) => (!f.statut || e.statut === f.statut) && (!m || reduire([e.code, e.libelle, e.lieu, ...e.acteurs, e.horloge].join(' ')).includes(m))) }, [q.data, f])
  const o = q.data?.origine ?? null
  const ecrire = (e: EvenementDate, k: 'corrige' | 'brut'): Cellule => { const t = e[k]; return t ? (t.min === t.max && t.min !== null ? afficherInstant(t.min, o, true) : `${afficherInstant(t.min, o, true)} à ${afficherInstant(t.max, o)}`) : null }
  return (
    <div className="page">
      <PageTitre titre="Chronologie">Une barre montre l'intervalle où l'événement a pu se produire. L'heure brute reste visible sous l'heure corrigée.</PageTitre>
      <Onglets nom="Chronologie" actif={f.vue} choisir={(vue) => filtrer((x) => ({ ...x, vue }))} onglets={[{ cle: 'frise', titre: 'Frise' }, { cle: 'table', titre: 'Événements', compte: q.data?.evenements.length }, { cle: 'fiches', titre: 'Horloges, contraintes et trajets' }]} />
      {f.vue === 'fiches' ? <><p className="secondaire">Pour essayer une autre hypothèse sans toucher à la première, ouvrez une fiche puis « Copier en variante ».</p><FichesModules cle="temps" modules={['M17', 'M18', 'M19', 'M20']} vide="M17 remonte à l'origine d'une heure, M18 recale un appareil, M19 pose les événements, M20 teste un trajet." /></> : (
        <Lecture q={q} quoi="Lecture de la chronologie">{(c) => c.evenements.length === 0 ? <Vide titre="Aucun événement daté" action={<Link className="bouton" to={lien('/methode/M19?fiche=nouvelle')}>Placer un premier événement avec M19</Link>}>Un événement porte deux bornes, même larges. Laissez vide celle que vous ne connaissez pas.</Vide> : (
          <>
            <div className="barre-filtres">
              <input type="search" value={f.q} onChange={(e) => filtrer((x) => ({ ...x, q: e.target.value }))} placeholder="Événement, acteur, lieu" aria-label="Filtrer les événements" />
              {f.vue === 'frise' && <label>Une piste par <select value={f.groupe} onChange={(e) => filtrer((x) => ({ ...x, groupe: e.target.value as Groupe }))}><option value="acteur">acteur</option><option value="lieu">lieu</option><option value="appareil">appareil</option></select></label>}
              <label>Heure <select value={f.statut} onChange={(e) => filtrer((x) => ({ ...x, statut: e.target.value }))}><option value="">Toutes</option>{['reference', 'corrige', 'non_calibre'].map((s) => <option key={s} value={s}>{libelle(s)}</option>)}</select></label>
              <span className="secondaire" role="status">{pluriel(es.length, 'événement')}</span>
            </div>
            {es.length === 0 ? <p className="absent">Aucun événement ne correspond à ces filtres.</p> : f.vue === 'frise' ? <Frise b={versFrise(es, o, f.groupe)} />
              : <Tableau titre="Événements" colonnes={['Code', 'Événement', 'Heure de référence', 'Heure brute', 'Statut', 'Lieu', 'Acteurs', 'Appareil', 'Passages']} lignes={es.map((e) => [{ ref: e.code }, e.ia ? `${e.libelle} (${mentionIA(e.ia)})` : e.libelle, ecrire(e, 'corrige'), ecrire(e, 'brut'), { etat: e.statut, texte: libelle(e.statut) }, e.lieu, e.acteurs.join(', ') || null, e.horloge ? { ref: e.horloge } : null, e.citations.join(' ') || null])} />}
            {es.some((e) => e.motif) && <section><h2>Heures à raccorder</h2><ul className="motifs">{es.filter((e) => e.motif).map((e) => <li key={e.code}><Ref r={e.code} /><span>{e.libelle} <Etat etat={e.statut} /><EtiquetteIA ia={e.ia} /><span className="secondaire"><Texte t={e.motif!} /></span></span></li>)}</ul></section>}
          </>)}</Lecture>)}
    </div>
  )
}
