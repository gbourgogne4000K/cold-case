import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { appeler } from '../api/client'
import { useEcrire } from '../api/requetes'
import { Bouton, Champ, Etat, Lecture, Vide, VueErreur } from '../composants/base'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { PageTitre } from '../ecrans/commun'
import { afficherDate } from '../lib/nombres'
import { Choix, Page } from './commun'
import { AccueilEvaluateur } from './Jugement'
import { NOM_ETAT, NOM_ROLE, useVoir, type Campagne, type ResumeCampagne } from './modele'
import { AccueilLecteur } from './Passage'
import { Preparation } from './Preparation'
import { VueResultats } from './Resultats'
import { SuiviCampagne } from './Suivi'

export function Evaluations() {
  const q = useVoir<ResumeCampagne[]>('GET /evaluations/campagnes')
  const [creation, ouvrir] = useState(false)
  const nouvelle = <button type="button" className="principal" onClick={() => ouvrir(true)}><Icone nom="plus" taille={13} />Nouvelle évaluation</button>
  return (
    <Page>
      <PageTitre titre="Évaluations" actions={nouvelle}>Cold Case aide-t-il vraiment à trouver une vérification utile ? Des personnes lisent les mêmes dossiers avec et sans lui. D'autres jugent leur travail sans savoir qui l'a fait, ni comment.</PageTitre>
      <Lecture q={q} quoi="Lecture des évaluations">{(cs) => cs.length === 0 ? <Vide titre="Aucune évaluation pour l'instant">Créez-en une, ou attendez que son responsable vous y ajoute.</Vide> : (
        <ul className="dossiers">{cs.map((c) => <li key={c.id}><Link to={`/evaluations/${c.id}`} className="dossier"><span className="tete"><strong>{c.titre}</strong><Etat etat={c.etat} texte={NOM_ETAT[c.etat][0]} ton={NOM_ETAT[c.etat][1]} /></span><span className="secondaire">Votre rôle : {NOM_ROLE[c.role].toLowerCase()}. Créée le {afficherDate(c.cree_le, false)}.</span></Link></li>)}</ul>)}</Lecture>
      {creation && <NouvelleEvaluation fermer={() => ouvrir(false)} />}
    </Page>
  )
}

function NouvelleEvaluation({ fermer }: { fermer: () => void }) {
  const aller = useNavigate()
  const [titre, nommer] = useState('')
  const [lot, choisir] = useState<'reserve' | 'pilote'>('reserve')
  const e = useEcrire(null, (v: { titre: string; lot: 'reserve' | 'pilote' }) => appeler('POST /evaluations/campagnes', { corps: v }), (c) => aller(`/evaluations/${(c as unknown as ResumeCampagne).id}`))
  return (
    <Modale titre="Nouvelle évaluation" fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate({ titre, lot }) }}>
        <Champ titre="Titre" requis>{(p) => <input {...p} autoFocus maxLength={200} value={titre} onChange={(x) => nommer(x.target.value)} />}</Champ>
        <Choix question="Quels dossiers les lecteurs liront-ils ?" valeur={lot} choisir={choisir} reponses={[
          ['reserve', 'Mes propres dossiers (conseillé)', 'Des dossiers neufs, que personne n’a encore lus. C’est la seule façon de mesurer quelque chose.'],
          ['pilote', 'Dossiers d’exercice, pour découvrir', 'Ils sont fournis, mais leurs solutions sont publiées avec le logiciel. Ils servent à s’entraîner, pas à mesurer.']]} />
        <p className="secondaire">Vous en serez le responsable. Vous connaîtrez les solutions : vous ne pourrez ni lire, ni juger.</p>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={titre.trim().length < 3} enCours={e.isPending}>Créer</Bouton></footer>
      </form>
    </Modale>
  )
}

const ETAPES = ['Préparer', 'Lire', 'Juger', 'Résultats']
/** Une campagne, vue selon le rôle de la personne et l'état de la campagne. */
export function UneEvaluation() {
  const { campagne: id = '' } = useParams()
  const q = useVoir<Campagne>('GET /evaluations/campagnes/{campagne}', { campagne: id }, undefined, { refetchInterval: 20_000 })
  return (
    <Page>
      <Lecture q={q} quoi="Ouverture de l'évaluation">{(c) => (
        <>
          <PageTitre titre={c.titre} fenetre="Évaluation" surtitre={<Link to="/evaluations">Évaluations</Link>} actions={<Etat etat={c.etat} texte={NOM_ETAT[c.etat][0]} ton={NOM_ETAT[c.etat][1]} />}>Votre rôle : {NOM_ROLE[c.role].toLowerCase()}.</PageTitre>
          {c.role === 'responsable' && <ol className="parcours" aria-label="Étapes">{ETAPES.map((t, i) => { const fait = c.etat === 'close' ? 4 : c.etat === 'figee' ? 1 : 0, ici = i === fait || (c.etat === 'figee' && i === 2); return <li key={t} className={i < fait ? 'fait' : ici ? 'ici' : undefined}><span>{i + 1}</span>{t}</li> })}</ol>}
          {c.etat === 'close' ? <VueResultats id={id} /> : c.role === 'responsable' ? (c.etat === 'preparation' ? <Preparation c={c} /> : <SuiviCampagne c={c} />)
            : c.etat === 'preparation' ? <Vide titre="L'évaluation se prépare">Son responsable n'a pas encore donné le départ. Revenez plus tard : il n'y a rien à faire ici pour l'instant.</Vide>
              : c.role === 'lecteur' ? <AccueilLecteur id={id} /> : <AccueilEvaluateur id={id} />}
        </>)}</Lecture>
    </Page>
  )
}
