import { Link } from 'react-router-dom'
import { useLire } from '../api/requetes'
import { Etat, Lecture, Ref } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { nomEtat } from './EtatTache'
import { Passages } from './Passages'

/** Un code provisoire ne mène à rien au registre : on montre la proposition qui le créerait. */
export function OrigineProvisoire({ code }: { code: string }) {
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/provisoires/{code}', { chemin: { case: case_, code } })
  return (
    <Lecture q={q} quoi={`Recherche de ${code}`}>{({ proposition: p, reel, titre, passages }) => (
      <>
        <p className="ref-volet"><code>{code}</code><span>{titre || p.enonce}</span></p>
        <p className="suite"><Etat etat="provisoire" texte={reel ? 'Validé depuis' : 'Provisoire, non relu'} ton={reel ? 'controle' : 'revoir'} /></p>
        {reel ? <p>Une personne l'a accepté. Il porte maintenant le code <Ref r={reel} />.</p>
          : <p>Un agent l'a proposé et d'autres s'y sont appuyés. Il n'est pas au dossier tant que personne ne l'a accepté.</p>}
        <div className="actions-volet"><Link className={reel ? 'bouton' : 'bouton principal'} to={lien(`/agents?vue=propositions&p=${p.code}${p.etat === 'a_examiner' ? '' : '&etat='}`)}><Icone nom="ouvrir" taille={13} />Ouvrir la proposition {p.code}</Link></div>
        <section><h3>Ce qui est proposé</h3><p>{p.enonce}</p><p className="secondaire">{nomEtat(p.etat)}</p></section>
        <Passages l={passages} />
      </>)}</Lecture>
  )
}
