import { Link, useNavigate } from 'react-router-dom'
import type { TableauDeBord as T } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Etat, EtiquetteIA, Lecture, Ref, Texte, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { allerA } from '../composants/Palette'
import { categorie, libelle } from '../lib/libelles'
import { afficherDate, afficherNombre } from '../lib/nombres'
import { pluriel } from '../lib/texte'
import { PageTitre } from './commun'

/** Nombre cliquable : il ouvre l'écran avec le filtre qui montre exactement ces éléments. */
function Indicateur({ n, nom, vers, ton }: { n: number; nom: string; vers: string; ton?: string }) {
  const { lien } = useDossier()
  return <li><Link to={lien(vers)} className={`indicateur ${n && ton ? `ton-${ton}` : ''}`}><strong>{afficherNombre(n)}</strong><span>{nom}</span></Link></li>
}

const PARTS = [['verifie', 'vérifié'], ['examine', 'examiné'], ['indexe', 'indexé'], ['recu', 'reçu']] as const
function Couverture({ t }: { t: T }) {
  const { lien } = useDossier()
  if (!t.supports.length) return <Vide titre="Aucune pièce lisible" action={<Link className="bouton" to={lien('/pieces')}>Importer des pièces</Link>}>La couverture se mesure par unité lue : ligne, page, cellule, image ou segment.</Vide>
  return (
    <table className="couverture">
      <thead><tr><th scope="col">Support</th><th scope="col">Lecture</th><th scope="col" className="nb">Reçu</th><th scope="col" className="nb">Examiné</th><th scope="col" className="nb">Vérifié</th><th scope="col" className="nb">Reste à lire</th></tr></thead>
      <tbody>{t.supports.map((s) => {
        const total = Math.max(s.attendu ?? 0, s.recu) || 1
        return (
          <tr key={`${s.support}${s.unite}`}>
            <th scope="row"><Link to={lien(`/pieces?support=${s.support}`)}>{libelle(s.support)}</Link><span className="secondaire">{pluriel(s.pieces, 'pièce')}, par {libelle(s.unite).toLowerCase()}</span></th>
            <td><div className="jauge" role="img" aria-label={PARTS.map(([k, n]) => `${n} ${s[k]}`).join(', ')}>{[...PARTS].reverse().map(([k]) => <span key={k} className={`j-${k}`} style={{ width: `${(s[k] / total) * 100}%` }} />)}</div>{s.attendu === null && <span className="secondaire">total attendu non déclaré</span>}</td>
            <td className="nb">{afficherNombre(s.recu)}</td><td className="nb">{afficherNombre(s.examine)}</td><td className="nb">{afficherNombre(s.verifie)}</td><td className="nb">{afficherNombre(s.restants)}</td>
          </tr>)
      })}</tbody>
    </table>
  )
}

export function TableauDeBord() {
  const { dossier, case_, lien } = useDossier()
  const preuve = usePreuve()
  const aller = useNavigate()
  const q = useLire('GET /cases/{case}/vues/tableau', { chemin: { case: case_ } })
  const ps = useLire('GET /cases/{case}/pistes', { chemin: { case: case_ } })
  const js = useLire('GET /cases/{case}/revisions', { chemin: { case: case_ }, requete: { limite: 6 } })
  return (
    <div className="page">
      <PageTitre titre="Tableau de bord">{dossier.question ? <p className="question-dossier">{dossier.question}</p> : <p>La question du dossier n'est pas encore écrite. <Link to={lien('/methode/M01')}>La formuler avec M01</Link></p>}</PageTitre>
      <Lecture q={q} quoi="Calcul des indicateurs">{(t) => (
        <>
          <section className="prochaine"><div><h2>Prochaine action</h2><p><strong>{t.prochaine.texte}</strong></p><p className="secondaire"><Texte t={t.prochaine.raison} /></p></div><button type="button" className="principal" onClick={() => allerA(t.prochaine, aller, lien, preuve.ouvrir)}>Y aller</button></section>
          <ul className="indicateurs">
            <Indicateur n={t.a_reexaminer.length} nom="éléments à réexaminer" vers="/journal?vue=reexamen" ton="revoir" />
            {t.ia_non_relus > 0 && <Indicateur n={t.ia_non_relus} nom="écrits par une IA, non relus" vers="/journal?vue=ia" ton="revoir" />}
            <Indicateur n={t.attente.length} nom="contrôles en attente" vers="/methode?etat=en_attente" ton="revoir" />
            <Indicateur n={t.assertions.a_examiner} nom="assertions à valider" vers="/assertions?etat=a_examiner" ton="revoir" />
            <Indicateur n={t.ecarts.ouverts} nom="écarts ouverts" vers="/recits?statut=ouvert" ton="ecart" />
            <Indicateur n={t.hypotheses.fragiles.length} nom="branches fragiles" vers="/hypotheses?filtre=fragiles" ton="revoir" />
            <Indicateur n={t.tests.gele} nom="prédictions gelées" vers="/pistes?etat=gele" ton="info" />
            <Indicateur n={t.reservees} nom="pièces réservées" vers="/pieces?vue=reserves" />
            <Indicateur n={Object.values(t.taches).reduce((a, b) => a + b, 0)} nom="tâches en cours" vers="/agents" ton="info" />
          </ul>
          {ps.data && ps.data.total > 0 && <section><h2>Pistes à vérifier</h2>{ps.data.prioritaires.length ? <ul className="motifs">{ps.data.prioritaires.map((p) => <li key={p.code}><Ref r={p.code} /><span>{p.question} <EtiquetteIA ia={p.ia} /><span className="secondaire"><Texte t={`${p.action.libelle}. ${p.pourquoi?.join(', ') ?? ''}.`} /></span></span></li>)}</ul> : <p className="absent">Aucune ne peut changer une décision aujourd'hui.</p>}<Link to={lien('/verifier')}>Voir les {ps.data.total} pistes <Icone nom="chevron" taille={11} /></Link></section>}
          <div className="deux-vues inegales">
            <section><h2>Couverture par support</h2><Couverture t={t} />{t.reprise_lecture && <p>Reprendre la lecture : <Link to={lien(`/pieces/${t.reprise_lecture.source}${t.reprise_lecture.repere ? `?rep=${encodeURIComponent(t.reprise_lecture.repere)}` : ''}`)}>{t.reprise_lecture.source}{t.reprise_lecture.repere ? `, ${t.reprise_lecture.repere}` : ''}</Link></p>}</section>
            <section><h2>Méthode</h2>
              <ul className="etats-methode">{(['realisee', 'partielle', 'a_reexaminer', 'en_attente', 'sans_objet', 'a_traiter'] as const).map((e) => <li key={e}><Link to={lien(`/methode?etat=${e}`)}><Etat etat={e} /><span className="nb">{t.operations[e]}</span></Link></li>)}</ul>
              <p className="secondaire">Sur {t.operations.total} opérations, dont {t.operations.disponibles} disponibles dans cette installation.</p></section>
          </div>
          {t.attente.length > 0 && <section><h2>Ce qui attend, et pourquoi</h2><ul className="motifs">{t.attente.slice(0, 8).map((a) => <li key={a.operation}><Ref r={a.operation} /><span><Texte t={a.motif} /></span></li>)}</ul></section>}
          <div className="deux-vues">
            <section><h2>À réexaminer</h2>{t.a_reexaminer.length ? <ul className="motifs">{t.a_reexaminer.slice(0, 8).map((x) => <li key={x.code}><Ref r={x.code} /><span>{x.titre || categorie(x.categorie)} <EtiquetteIA ia={x.ia} /><span className="secondaire">{x.motif && <Texte t={x.motif} />}</span></span></li>)}</ul> : <p className="absent">Rien à réexaminer. Une pièce corrigée, retirée ou remplacée marquera ici tout ce qui en dépend.</p>}{t.a_reexaminer.length > 8 && <Link to={lien('/journal?vue=reexamen')}>Voir les {t.a_reexaminer.length} éléments</Link>}</section>
            <section><h2>Dernières décisions</h2><Lecture q={js}>{(r) => <ul className="motifs">{r.decisions.map((j) => <li key={j.code}><Ref r={j.code} /><span><Texte t={`${j.objet} : ${j.motif}`} /><span className="secondaire">{j.auteur}, {afficherDate(j.le)} <EtiquetteIA ia={j.ia} /></span></span></li>)}</ul>}</Lecture><Link to={lien('/journal')}>Tout le journal <Icone nom="chevron" taille={11} /></Link></section>
          </div>
        </>)}</Lecture>
    </div>
  )
}
