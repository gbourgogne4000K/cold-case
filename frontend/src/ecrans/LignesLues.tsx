// Ce que les agents ont fait de chaque ligne. Une ligne remise et jamais citée n'est pas vide : elle est à relire.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useLire } from '../api/requetes'
import { Etat, Lecture, Vide } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { pluriel } from '../lib/texte'

const NOMS = { jamais_remise: 'jamais envoyée', remise: 'envoyée, jamais citée', citee: 'citée', controlee: 'contrôlée par une personne' } as const
const TONS = { jamais_remise: 'neutre', remise: 'revoir', citee: 'info', controlee: 'controle' } as const

export function LignesLues() {
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/lignes-couvertes', { chemin: { case: case_ } })
  const [ouverte, ouvrir] = useState<string | null>(null)
  return (
    <section><h2>Ce que les agents ont lu</h2>
      <p className="secondaire">Une ligne peut avoir été envoyée à un agent sans qu'il en dise rien. Ces lignes sont à relire.</p>
      <Lecture q={q} quoi="Relevé des lignes lues">{(ps) => !ps.length ? <Vide titre="Aucune ligne">Ce relevé apparaît avec la première pièce qui contient du texte.</Vide> : (
        <>
          <div className="defile"><table><thead><tr><th scope="col">Pièce</th><th scope="col">Lignes</th><th scope="col">Citées</th><th scope="col">Contrôlées</th><th scope="col">À relire</th></tr></thead>
            <tbody>{ps.map((p) => <tr key={p.source}><td><Link to={lien(`/pieces/${p.source}`)}>{p.source}</Link> <span className="secondaire">{p.titre}</span></td><td>{p.lignes}</td><td>{p.citees}</td><td>{p.controlees}</td>
              <td>{p.jamais_citees.length ? <button type="button" className="lien" aria-expanded={ouverte === p.source} onClick={() => ouvrir(ouverte === p.source ? null : p.source)}>{pluriel(p.jamais_citees.length, 'ligne')}</button> : 'aucune'}</td></tr>)}</tbody></table></div>
          {ouverte && <Detail source={ouverte} />}
          {ps.some((p) => p.jamais_citees.length) && <div className="actions gauche"><Link className="bouton" to={lien('/agents?commande=LOT&relire=1')}>Faire relire seulement ces lignes</Link></div>}
        </>)}</Lecture>
    </section>
  )
}

function Detail({ source }: { source: string }) {
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/lignes-couvertes', { chemin: { case: case_ }, requete: { source } })
  return <Lecture q={q} quoi={`Lignes de ${source}`}>{([p]) => p ? <ul className="motifs">{(p.detail ?? []).filter((d) => d.etat === 'remise' || d.etat === 'jamais_remise').slice(0, 200).map((d) => (
    <li key={d.repere}><Link to={lien(`/pieces/${source}?rep=${encodeURIComponent(d.repere)}`)}>{d.repere}</Link><span>{d.texte} <Etat etat={d.etat} texte={NOMS[d.etat]} ton={TONS[d.etat]} /></span></li>))}</ul> : null}</Lecture>
}
