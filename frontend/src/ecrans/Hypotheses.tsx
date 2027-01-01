import { Link, useSearchParams } from 'react-router-dom'
import { useLire } from '../api/requetes'
import type { Objet } from '../api/modeles'
import { Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { libelle, libelleMin } from '../lib/libelles'
import { FichesModules, PageTitre } from './commun'

type Vue = 'arbre' | 'matrice' | 'scenarios' | 'epreuve'
export function Hypotheses() {
  const { case_ } = useDossier()
  const [params, changer] = useSearchParams()
  const vue = (params.get('vue') as Vue) ?? 'arbre', fragiles = params.get('filtre') === 'fragiles'
  const q = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: ['H'], limite: 500 } })
  const t = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: ['T'], limite: 500 } })
  return (
    <div className="page">
      <PageTitre titre="Hypothèses">Des explications concurrentes, chacune avec sa meilleure objection et le constat qui obligerait à la revoir. Elles ne sont ni classées ni notées.</PageTitre>
      <Onglets nom="Hypothèses" actif={vue} choisir={(v) => changer(v === 'arbre' ? {} : { vue: v }, { replace: true })} onglets={[{ cle: 'arbre', titre: 'Par question', compte: q.data?.total }, { cle: 'matrice', titre: 'Matrice et prédictions' }, { cle: 'scenarios', titre: 'Branches et scénarios' }, { cle: 'epreuve', titre: 'Rivale, retraits et biais' }]} />
      {vue === 'matrice' && <FichesModules cle="matrice" modules={['M40', 'M39']} vide="M40 confronte chaque observation à une hypothèse et à sa rivale. Il faut au moins deux hypothèses et une assertion." />}
      {vue === 'scenarios' && <FichesModules cle="scenarios" modules={['M37', 'M38']} vide="M37 construit des branches qui s'excluent ou se recouvrent, à partir d'une question commune." />}
      {vue === 'epreuve' && <FichesModules cle="epreuve" modules={['M41', 'M42', 'M43', 'M44']} vide="M41 défend la meilleure rivale, M42 retire une famille d'appuis et mesure ce qui tient encore." />}
      {vue === 'arbre' && <Lecture q={q} quoi="Lecture des hypothèses">{(d) => {
        const hs = d.elements.filter((h) => !fragiles || h.a_reexaminer || ['fragilisee', 'a_reexaminer'].includes(h.etat))
        const questions = [...new Set(hs.map((h) => String(h.donnees.question)))]
        return (
          <>
            {fragiles && <p className="bandeau ton-info"><Icone nom="info" />Filtre : branches fragilisées ou à réexaminer. <button type="button" className="lien" onClick={() => changer({}, { replace: true })}>Voir toutes les hypothèses</button></p>}
            {!hs.length ? (fragiles ? <p className="absent">Aucune branche fragile pour l'instant.</p> : <Branche0 />) : questions.map((x) => <Question key={x} texte={x} hs={hs.filter((h) => h.donnees.question === x)} ts={t.data?.elements ?? []} />)}
          </>)
      }}</Lecture>}
    </div>
  )
}
function Branche0() {
  const { lien } = useDossier()
  return <Vide titre="Aucune hypothèse" action={<Link className="bouton" to={lien('/methode/M37?fiche=nouvelle')}>Écrire deux branches avec M37</Link>}>Une question, une proposition et son contraire suffisent pour commencer. L'explication ordinaire a sa place parmi les branches.</Vide>
}

function Question({ texte, hs, ts }: { texte: string; hs: Objet[]; ts: Objet[] }) {
  return (
    <section className="question-h">
      <h2>{texte}</h2>
      <ul>{hs.map((h) => {
        const d = h.donnees as { proposition: string; objection: string | null; refutation: string | null; observation_attendue: string | null; prerequis: string[]; explication_ordinaire: boolean; relations: { avec: string; relation: string }[] }
        const tests = ts.filter((t) => (t.donnees.hypotheses as string[]).includes(h.code))
        return (
          <li key={h.code}>
            <header><Ref r={h.code} /><strong>{d.proposition}</strong><Etat etat={h.etat} /><EtiquetteIA ia={h.ia} />{h.a_reexaminer && <Etat etat="a_reexaminer" />}{d.explication_ordinaire && <Etat etat="ordinaire" texte="Explication ordinaire" ton="neutre" />}</header>
            <dl className="fiche-dl">
              <div><dt>Objection principale</dt><dd>{d.objection ? <Texte t={d.objection} /> : <span className="absent">à écrire</span>}</dd></div>
              <div><dt>Ferait réviser</dt><dd>{d.refutation ? <Texte t={d.refutation} /> : <span className="absent">à écrire</span>}</dd></div>
              {d.observation_attendue && <div><dt>Observation attendue</dt><dd><Texte t={d.observation_attendue} /></dd></div>}
              {d.prerequis.length > 0 && <div><dt>Suppose</dt><dd>{d.prerequis.join(' ; ')}</dd></div>}
              {d.relations.length > 0 && <div><dt>Relations</dt><dd>{d.relations.map((r) => <span key={r.avec} className="relation">{libelle(r.relation)} <Ref r={r.avec} /></span>)}</dd></div>}
              <div><dt>Tests</dt><dd>{tests.length ? tests.map((t) => <span key={t.code} className="relation"><Ref r={t.code} /> {libelleMin(t.etat)} <EtiquetteIA ia={t.ia} /></span>) : <span className="absent">aucun</span>}</dd></div>
            </dl>
          </li>)
      })}</ul>
    </section>
  )
}
