import { useState } from 'react'
import { Link } from 'react-router-dom'
import { appeler } from '../api/client'
import { useEcrire, useLire } from '../api/requetes'
import { Champ, Confirmation, Lecture, Ref, VueErreur } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { EtatTache, nomEtat } from './EtatTache'
import { Icone } from '../composants/Icone'
import { Donnees } from '../composants/Donnees'
import { Modale } from '../composants/Modale'
import { Tableau } from '../composants/Tableau'
import { libelle } from '../lib/libelles'
import { afficherDate, afficherNombre } from '../lib/nombres'
import { pluriel } from '../lib/texte'

/** Les précisions ne prennent une colonne que si le serveur en donne. */
function Acces({ titre, fragments }: { titre: string; fragments: Record<string, unknown>[] }) {
  const l = fragments.map(({ ref, ...reste }) => [{ ref: String(ref ?? reste.source ?? reste.objet ?? '') }, Object.entries(reste).filter(([, v]) => v !== null && typeof v !== 'object').map(([k, v]) => `${libelle(k)} ${String(v)}`).join(', ') || null])
  return l.some((x) => x[1]) ? <Tableau titre={titre} colonnes={['Référence', 'Précision']} lignes={l} /> : <p className="suite-refs">{l.map((x, i) => <Ref key={i} r={(x[0] as { ref: string }).ref} />)}</p>
}

const ARRETABLES = ['planifie', 'pret', 'actif', 'attente_entree', 'nouvelle_tentative', 'pause', 'rapprochement']
/** Tâche : ce qu'elle a réellement reçu, ce qu'elle a consommé, pourquoi elle attend, et les gestes ciblés. */
export function Tache({ run, code, fermer }: { run: string; code: string; fermer: () => void }) {
  const { case_, peut, lien } = useDossier()
  const chemin = { case: case_, run, task: code }
  const q = useLire('GET /cases/{case}/runs/{run}/tasks/{task}', { chemin })
  const [clore, ouvrir] = useState(false)
  const [conso, relever] = useState('')
  const g = useEcrire(case_, (v: { geste: 'cancel' | 'pause' | 'resume' | 'close' | 'relancer' | 'abandonner'; motif?: string }) => {
    if (v.geste === 'close') return appeler('POST /cases/{case}/runs/{run}/tasks/{task}/close', { chemin, corps: { motif: v.motif! } })
    if (v.geste === 'relancer' || v.geste === 'abandonner') return appeler('POST /cases/{case}/runs/{run}/tasks/{task}/reconcile', { chemin, corps: { decision: v.geste, appels: conso === '' ? null : Number(conso) } })
    return appeler(`POST /cases/{case}/runs/{run}/tasks/{task}/${v.geste}`, { chemin, corps: {} })
  }, () => ouvrir(false))
  return (
    <Modale titre={`${run}, tâche ${code}`} fermer={fermer} large><Lecture q={q} quoi="Lecture de la tâche">{(t) => (
      <>
        <p className="suite"><EtatTache e={t.etat} /><strong>{t.libelle}</strong>{t.role && <code>{t.role}</code>}<span className="secondaire">branche {t.branche}, essai {t.tentative} sur {t.tentatives_max}{t.attente_s !== null && `, partie après ${afficherNombre(Math.round(t.attente_s * 10) / 10)} s d'attente`}</span></p>
        {t.motif && <p className="motif">{t.motif}</p>}
        {t.operations.length > 0 && <p>Opérations : <span className="suite-refs">{t.operations.map((o) => <Ref key={o} r={o} />)}</span></p>}
        {peut('lancer') && <div className="actions gauche">
          {ARRETABLES.includes(t.etat) && <button type="button" className="danger" onClick={() => g.mutate({ geste: 'cancel' })}>Annuler cette tâche</button>}
          {['pret', 'planifie', 'nouvelle_tentative'].includes(t.etat) && <button type="button" onClick={() => g.mutate({ geste: 'pause' })}>Mettre en pause</button>}
          {['pause', 'echoue', 'attente_entree', 'annule', 'trop_ancien'].includes(t.etat) && <button type="button" onClick={() => g.mutate({ geste: 'resume' })}>Reprendre</button>}
          {t.etat === 'attente_entree' && peut('ecrire') && <><button type="button" onClick={() => ouvrir(true)}>Travail fait à la main</button>{t.operations[0] && <Link className="bouton" to={lien(`/methode/${t.operations[0].slice(0, 3)}`)}>Ouvrir {t.operations[0].slice(0, 3)}</Link>}</>}</div>}
        {t.etat === 'filtre' && <div className="bandeau ton-ecart"><Icone nom="ecart" /><div><p>Le modèle a refusé de traiter ce lot. Cela arrive avec des récits violents, et ne dit rien de la valeur des pièces. Rien ne repartira sans vous.</p>
          <div className="actions gauche">{peut('lancer') && <button type="button" onClick={() => g.mutate({ geste: 'resume' })}>Relancer cette tâche</button>}{peut('lancer') && peut('ecrire') && <button type="button" onClick={() => ouvrir(true)}>La clore à la main</button>}</div></div></div>}
        {t.etat === 'rapprochement' && peut('lancer') && <div className="bandeau ton-revoir"><div><p>L'appel distant est parti sans réponse certaine. Vérifiez chez le fournisseur avant de relancer : l'appel a pu être facturé.</p><Champ titre="Appels relevés chez le fournisseur" aide="Vide si vous ne savez pas.">{(p) => <input {...p} className="court" inputMode="numeric" value={conso} onChange={(e) => relever(e.target.value.replace(/\D/g, ''))} />}</Champ><div className="actions gauche"><button type="button" onClick={() => g.mutate({ geste: 'relancer' })}>Relancer</button><button type="button" onClick={() => g.mutate({ geste: 'abandonner' })}>Abandonner</button></div></div></div>}
        {g.error && !clore && <VueErreur erreur={g.error} />}
        <section><h3>Accès réellement fournis</h3>
          {t.lot_masque && <p className="bandeau ton-revoir">Une partie du lot ne vous est pas accessible : le détail n'est pas montré.</p>}
          {t.acces.length === 0 ? <p className="absent">{t.tentatives.length ? 'Aucun accès consigné, ou votre rôle ne permet pas de les voir.' : 'Cette tâche n’a encore rien reçu.'} Lot prévu : {t.lot.map((x) => String(x.source ?? x.objet)).join(', ') || 'aucun'}.</p>
            : t.acces.map((a) => <details key={a.tentative} open={a === t.acces.at(-1)}><summary>Essai {a.tentative} : {pluriel(a.fragments.length, 'élément fourni', 'éléments fournis')}, {afficherDate(a.le)}</summary>
              <Acces titre={`Accès de ${code}, essai ${a.tentative}`} fragments={a.fragments} />
              {a.requete && <details><summary>Requête finale</summary><pre>{JSON.stringify(a.requete, null, 2)}</pre></details>}</details>)}</section>
        {t.tentatives.length > 0 && <section><h3>Essais et consommation</h3><Tableau titre={`Essais de ${code}`} colonnes={['Essai', 'Issue', 'Fournisseur', 'Modèle', 'Jetons reçus', 'Jetons produits', 'Début', 'Erreur']} lignes={t.tentatives.map((x) => { const y = x as Record<string, string | number | null>; return [y.numero, { etat: String(y.issue), texte: nomEtat(String(y.issue)) }, y.fournisseur, y.modele, y.jetons_entree === null ? 'inconnus' : afficherNombre(y.jetons_entree), y.jetons_sortie === null ? 'inconnus' : afficherNombre(y.jetons_sortie), afficherDate(y.debut as string), y.erreur] })} /></section>}
        {t.propositions.length > 0 && <p>Propositions déposées : <Link to={lien(`/agents?vue=propositions&run=${run}&etat=`)}>{t.propositions.join(', ')}</Link></p>}
        {t.resultat && <details><summary>Résultat enregistré</summary><Donnees d={t.resultat} /></details>}
        {clore && <Confirmation titre={`Clore ${code}`} action="Clore la tâche" motif="Ce qui a été fait à la main" fermer={() => ouvrir(false)} confirmer={(motif) => g.mutate({ geste: 'close', motif })} enCours={g.isPending} erreur={g.error}><p>Les tâches qui attendaient celle-ci pourront partir.</p></Confirmation>}
      </>)}</Lecture></Modale>
  )
}
