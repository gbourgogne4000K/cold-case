import { Lecture } from '../composants/base'
import { Icone } from '../composants/Icone'
import { afficherNombre } from '../lib/nombres'
import { pluriel } from '../lib/texte'
import { CONDITIONS, DIFFICULTE, NOM_CONDITION, sansHeure, useVoir, type BlocResultats, type Condition, type Effectifs, type Resultats } from './modele'

const ISSUES: [string, string][] = [['utile_confirmee', 'Utiles et confirmées'], ['utile_ecarte_branche', 'Utiles pour écarter une branche'], ['deja_traitee', 'Déjà traitées'], ['sans_fondement', 'Sans fondement'], ['sans_effet_discriminant', 'Sans effet sur une décision'], ['impossible_a_verifier', 'Impossibles à vérifier']]
const REFUS: Record<string, string> = { citation_invalide: 'passage inexistant', invalide: 'réponse non conforme' }

export function VueResultats({ id }: { id: string }) {
  const q = useVoir<Resultats>('GET /evaluations/campagnes/{campagne}/resultats', { campagne: id }, undefined, { staleTime: Infinity })
  return <Lecture q={q} quoi="Calcul des résultats">{(r) => <Rapport r={r} />}</Lecture>
}

/** Des nombres bruts. Ni pourcentage, ni classement : le serveur n'en donne pas, l'écran n'en fabrique pas. */
export function Rapport({ r }: { r: Resultats }) {
  const essai = r.essai_du_dispositif
  return (
    <section className="resultats"><h2>Résultats</h2>
      {r.motif_sans_mesure && <p className="bandeau ton-revoir fort"><Icone nom="revoir" /><span>{r.motif_sans_mesure}</span></p>}
      {essai && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>{essai.avertissement}</span></p>}
      {r.lot === 'pilote' && r.mesure_principale && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>Évaluation créée pour s'exercer. Les solutions des dossiers d'exercice fournis sont publiées : un lecteur a pu les connaître.</span></p>}
      {r.cloture_anticipee && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>Close avant la fin, pour ce motif : {r.cloture_anticipee} Ce qui manque est compté comme inconnu.</span></p>}
      <p>Close le {sansHeure(r.close_le)}. Ce qui est compté comme réussi : {r.mesure}</p>
      <div className="etape limites"><h3>Limites</h3><ul className="puces">{r.limites.map((l) => <li key={l}>{l}</li>)}</ul></div>
      {r.mesure_principale && <Partie titre="Mesure principale" intro="Lecteurs humains seulement." b={r.mesure_principale} />}
      {essai && <Partie titre="Essai du dispositif" intro="Réponses d'exercice ou d'IA. Ces nombres ne mesurent rien et ne s'ajoutent pas aux autres." b={essai} />}
      <div className="etape"><h3>Accord entre évaluateurs</h3><p>{pluriel(r.accord.points_juges_deux_fois, 'point jugé', 'points jugés')} deux fois, {pluriel(r.accord.desaccords, 'désaccord')}, {pluriel(r.accord.arbitrages, 'arbitrage')}{r.accord.arbitrages_sans_aveugle ? `, dont ${r.accord.arbitrages_sans_aveugle} par le responsable, qui connaissait la solution` : ''}.</p><p className="secondaire">Numéro du tirage au sort : {r.graine}.</p></div>
    </section>
  )
}

const minutes = (m: { mediane: number | null; connus: number }) => (m.mediane === null ? 'inconnu' : `${afficherNombre(Math.round(m.mediane * 10) / 10)} min`)
const LIGNES: [string, (e: Effectifs) => string | number][] = [
  ['Lectures', (e) => e.passages], ['Réussis', (e) => e.reussis], ['Échecs', (e) => e.echecs], ['Inconnus', (e) => e.inconnus], ['dont non rendus', (e) => e.non_rendus], ['Pistes proposées', (e) => e.pistes],
  ['Dossiers sans piste', (e) => e.abstentions], ['dont à juste titre', (e) => e.abstentions_justifiees], ['Fausses pistes', (e) => e.fausses_alertes.total], ['Temps de lecture (médiane)', (e) => minutes(e.minutes_analyste)], ['Temps de jugement (médiane)', (e) => minutes(e.minutes_verification)],
  ["Appels à l'IA", (e) => e.calcul.appels], ["Volume échangé avec l'IA, en jetons", (e) => afficherNombre(e.calcul.jetons)], ["Coût de l'IA", (e) => (e.calcul.cout === null ? 'inconnu' : e.calcul.cout === 0 ? 'aucun' : afficherNombre(Math.round(e.calcul.cout * 100) / 100))],
]
const refus = (e: Effectifs) => Object.entries(e.depots_refuses).map(([k, n]) => `${n} pour ${REFUS[k] ?? k.replace(/_/g, ' ')}`)

function Partie({ titre, intro, b }: { titre: string; intro: string; b: BlocResultats }) {
  const cs = CONDITIONS.filter((c) => b.conditions[c])
  const entete = <tr><th scope="col"><span className="hors-ecran">Compte</span></th>{cs.map((c) => <th key={c} scope="col">{NOM_CONDITION[c]}</th>)}</tr>
  const refuses = cs.flatMap((c) => refus(b.conditions[c]).map((t) => `${NOM_CONDITION[c]} : ${t}`))
  return (
    <div className="etape"><h3>{titre}</h3><p>{intro}</p>
      <div className="defile" tabIndex={0} role="region" aria-label={titre}><table><thead>{entete}</thead><tbody>
        {LIGNES.map(([t, f]) => <tr key={t} className={t.startsWith('dont') ? 'sous-ligne' : undefined}><th scope="row">{t}</th>{cs.map((c) => <td key={c}>{f(b.conditions[c])}</td>)}</tr>)}</tbody></table></div>
      <h4>Ce que valaient les pistes</h4>
      <div className="defile" tabIndex={0} role="region" aria-label={`${titre}, pistes`}><table><thead>{entete}</thead><tbody>{ISSUES.map(([k, t]) => <tr key={k}><th scope="row">{t}</th>{cs.map((c) => <td key={c}>{b.conditions[c].issues[k] ?? 0}</td>)}</tr>)}</tbody></table></div>
      <h4>À dossier identique</h4>
      <ul className="puces">{b.a_dossier_comparable.paires.map((p) => <li key={p.premiere + p.seconde}>{NOM_CONDITION[p.premiere]} et {NOM_CONDITION[p.seconde]} : {([[p.premiere_meilleure, `en faveur de « ${NOM_CONDITION[p.premiere]} »`], [p.seconde_meilleure, `en faveur de « ${NOM_CONDITION[p.seconde]} »`], [p.identiques, 'sans différence'], [p.non_comparables, 'non comparables']] as [number, string][]).map(([n, t]) => `${n} ${t}`).join(', ')}.</li>)}</ul>
      <details><summary>Dossier par dossier</summary><div className="defile" tabIndex={0} role="region" aria-label={`${titre}, dossiers`}><table><thead><tr><th scope="col">Dossier</th>{cs.map((c) => <th key={c} scope="col">{NOM_CONDITION[c]}</th>)}</tr></thead><tbody>{b.a_dossier_comparable.par_dossier.map((d) => <tr key={d.cas}><th scope="row">{d.cas}<span className="secondaire">{DIFFICULTE[d.difficulte]}</span></th>{cs.map((c) => <td key={c}>{bilan(d.conditions[c])}</td>)}</tr>)}</tbody></table></div></details>
      {refuses.length > 0 && <><h4>Enregistrements refusés</h4><ul className="puces">{refuses.map((t) => <li key={t}>{t}</li>)}</ul></>}
      <p>{b.comptes_a_part.passages ? `${pluriel(b.comptes_a_part.passages, 'lecture comptée', 'lectures comptées')} à part : ${Object.entries(b.comptes_a_part.raisons).map(([k, n]) => `${k} (${n})`).join(' ; ')}.` : 'Aucune lecture comptée à part.'}</p>
    </div>
  )
}
function bilan(x: BlocResultats['a_dossier_comparable']['par_dossier'][number]['conditions'][Condition]) {
  const t = x ? ([[x.reussis, 'réussi', 'réussis'], [x.echecs, 'échec', 'échecs'], [x.inconnus, 'inconnu', 'inconnus']] as const).filter(([n]) => n > 0).map(([n, a, b]) => pluriel(n, a, b)) : []
  return t.length ? t.join(', ') : 'aucune lecture'
}
