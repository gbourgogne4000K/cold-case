import type { Bloc as TBloc, BlocCalcul, BlocMatrice, Cellule } from '../api/modeles'
import { Garde, Ref, Texte, ValeurCellule } from '../composants/base'
import { Icone } from '../composants/Icone'
import { BoutonCsv, Tableau } from '../composants/Tableau'
import { libelleCle, libelle, ton } from '../lib/libelles'
import { afficherNombre } from '../lib/nombres'
import { Bandes, Coupe, Plan } from './Espace'
import { Frise } from './Frise'
import { Graphe } from './Graphe'
import { Scene3d } from './Scene3d'

export function Matrice({ b }: { b: BlocMatrice }) {
  const lignes: Cellule[][] = b.cellules.map((l, i) => [b.lignes[i], ...l.map((c) => [libelle(c.etat), c.texte, (c.refs ?? []).join(' ')].filter((x, k, t) => x && t.indexOf(x) === k).join(' · '))])
  return (
    <figure className="figure">
      <figcaption><h3>{b.titre}</h3><div className="outils"><BoutonCsv nom={b.titre} colonnes={['', ...b.colonnes]} lignes={lignes} /></div></figcaption>
      <div className="defile" tabIndex={0} role="region" aria-label={b.titre}>
        <table className="matrice">
          <thead><tr><td />{b.colonnes.map((c, i) => <th key={i} scope="col"><Texte t={c} /></th>)}</tr></thead>
          <tbody>{b.cellules.map((l, i) => (
            <tr key={i}><th scope="row"><Texte t={b.lignes[i]} /></th>{l.map((c, k) => {
              const nom = libelle(c.etat)
              return <td key={k} className={`case ton-${ton(c.etat)}`}><span className="etat-case"><Icone nom={ton(c.etat)} taille={11} />{nom}</span>
                {c.texte && libelle(c.texte).toLowerCase() !== nom.toLowerCase() && <span className="texte-case"><Texte t={c.texte} /></span>}{(c.refs ?? []).map((r) => <Ref key={r} r={r} />)}</td>
            })}</tr>))}</tbody>
        </table>
      </div>
    </figure>
  )
}

function Calcul({ b }: { b: BlocCalcul }) {
  const ecrire = (v: unknown) => (v === null || v === undefined ? 'aucun' : typeof v === 'number' || (typeof v === 'string' && /^-?\d+\/\d+$/.test(v)) ? afficherNombre(v) : typeof v === 'object' ? JSON.stringify(v) : libelle(String(v)))
  const liste = (o: Record<string, unknown>, teinte = false) => Object.entries(o).map(([k, v]) => <div key={k}><dt>{libelleCle(k)}</dt><dd className={teinte && typeof v === 'string' && ton(v) !== 'neutre' ? `ton-texte-${ton(v)}` : undefined}>{ecrire(v)}</dd></div>)
  return (
    <section className="bloc calcul">
      <header><h3>{b.titre}</h3><Ref r={b.code} /></header>
      <p className="phrase"><Texte t={b.phrase} /></p>
      <div className="deux-listes"><div><h4>Résultat</h4><dl className="fiche-dl">{liste(b.resultat, true)}</dl></div><div><h4>Entrées</h4><dl className="fiche-dl">{liste(b.entrees)}</dl></div></div>
    </section>
  )
}

export function Citation({ titre, ref_, texte, locuteur }: { titre?: string; ref_: string; texte: string; locuteur?: string | null }) {
  return (
    <section className="bloc citation">
      {titre && <h3>{titre}</h3>}
      <blockquote>{texte}</blockquote>
      <p className="source-citation">{locuteur && <span>{locuteur}, </span>}<Ref r={ref_} /></p>
    </section>
  )
}

function Rendu({ b }: { b: TBloc }) {
  switch (b.type) {
    case 'citation': return <Citation titre={b.titre} ref_={b.ref} texte={b.texte} locuteur={b.locuteur} />
    case 'texte': return <section className="bloc"><h3>{b.titre}</h3>{b.paragraphes.map((p, i) => <p key={i}><Texte t={p} /></p>)}</section>
    case 'liste': return <section className="bloc"><h3>{b.titre}</h3>{b.elements.length ? <ul className="liste-vue">{b.elements.map((e, i) => <li key={i}><ValeurCellule c={e} /></li>)}</ul> : <p className="absent">Liste vide.</p>}</section>
    case 'tableau': return <section className="bloc"><h3>{b.titre}</h3><Tableau titre={b.titre} colonnes={b.colonnes} lignes={b.lignes} /></section>
    case 'frise': return <Frise b={b} />
    case 'graphe': return <Graphe b={b} />
    case 'matrice': return <Matrice b={b} />
    case 'comparaison': return (
      <section className="bloc comparaison"><h3>{b.titre}</h3><div className="deux-vues">{[b.gauche, b.droite].map((c, i) => <div key={i} className="cote"><h4>{c.titre}</h4><Blocs blocs={c.blocs} /></div>)}</div></section>
    )
    case 'plan': return <Plan b={b} />
    case 'coupe': return <Coupe b={b} />
    case 'scene3d': return <Scene3d b={b} />
    case 'bandes': return <Bandes b={b} />
    case 'calcul': return <Calcul b={b} />
    default: {
      const inconnu = b as { type: string; titre?: string }
      return <section className="bloc"><h3>{inconnu.titre ?? 'Vue'}</h3><p className="absent">Cette version de l'interface ne sait pas afficher une vue de type « {inconnu.type} ».</p></section>
    }
  }
}
export const Bloc = ({ b }: { b: TBloc }) => <Garde><Rendu b={b} /></Garde>
export const Blocs = ({ blocs }: { blocs: TBloc[] }) => <div className="blocs">{blocs.map((b, i) => <Bloc key={`${b.type}${i}`} b={b} />)}</div>
