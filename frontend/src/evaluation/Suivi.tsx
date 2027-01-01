import { useState } from 'react'
import { Link } from 'react-router-dom'
import { appeler } from '../api/client'
import { useEcrire } from '../api/requetes'
import { Bouton, Champ, Chargement, Confirmation, Etat, Lecture, VueErreur } from '../composants/base'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { afficherDate } from '../lib/nombres'
import { pluriel } from '../lib/texte'
import { TableauEquilibre } from './Preparation'
import { NOM_CONDITION, NOM_PASSAGE, useVoir, type Campagne, type LigneSuivi, type LigneTravail, type Suivi } from './modele'

const FINIS = ['gele', 'non_rendu', 'abandonne']
type Geste = { genre: 'arreter' | 'exposer'; p: LigneSuivi } | { genre: 'reveler'; cas: string } | { genre: 'clore' }

export function SuiviCampagne({ c }: { c: Campagne }) {
  const chemin = { campagne: c.id }
  const q = useVoir<Suivi>('GET /evaluations/campagnes/{campagne}/affectation', chemin, undefined, { refetchInterval: 15_000 })
  const t = useVoir<LigneTravail[]>('GET /evaluations/campagnes/{campagne}/travaux', chemin, undefined, { refetchInterval: 15_000 })
  const [geste, faire] = useState<Geste | null>(null)
  const e = useEcrire(null, async (motif: string): Promise<unknown> => {
    if (geste?.genre === 'arreter') return appeler('POST /evaluations/campagnes/{campagne}/passages/{code}/abandon', { chemin: { ...chemin, code: geste.p.code }, corps: { motif } })
    if (geste?.genre === 'exposer') return appeler('POST /evaluations/campagnes/{campagne}/cas/{code}/expositions', { chemin: { ...chemin, code: geste.p.cas }, corps: { login: geste.p.lecteur, detail: motif } })
    if (geste?.genre === 'reveler') return appeler('POST /evaluations/campagnes/{campagne}/cas/{code}/reveler', { chemin: { ...chemin, code: geste.cas } })
    return appeler('POST /evaluations/campagnes/{campagne}/clore', { chemin, corps: { motif } })
  }, () => faire(null))
  const fermer = () => { e.reset(); faire(null) }
  const nomDe = (login: string) => c.participants?.find((p) => p.login === login)?.nom ?? login
  return (
    <>
      <Lecture q={q} quoi="Lecture de l'avancement">{(s) => {
        if (!s.definitive) return <Chargement quoi="Lecture de l'avancement" />   // l'essai de répartition, lu juste avant de figer
        const finis = s.passages.filter((p) => FINIS.includes(p.etat)).length, lecteurs = [...new Set(s.passages.map((p) => p.lecteur))]
        return (
          <>
            <section className="etape"><header><h2>Lecture des dossiers</h2><span>{pluriel(finis, 'lecture terminée', 'lectures terminées')} sur {s.passages.length}</span></header>
              {lecteurs.map((l) => (
                <div key={l}><h3>{nomDe(l)}</h3><ul className="suivi">{s.passages.filter((p) => p.lecteur === l).map((p) => (
                  <li key={p.code}><span><strong>{p.cas}</strong><span className="secondaire">{NOM_CONDITION[p.condition]}</span></span><Etat etat={p.etat} texte={NOM_PASSAGE[p.etat][0]} ton={NOM_PASSAGE[p.etat][1]} /><span className="secondaire">{p.debut_le ? `commencé le ${afficherDate(p.debut_le)}` : 'pas commencé'}</span>
                    <span className="gestes">{!FINIS.includes(p.etat) && <button type="button" className="discret" onClick={() => faire({ genre: 'arreter', p })}>Arrêter</button>}<button type="button" className="discret" onClick={() => faire({ genre: 'exposer', p })}>Connaissait déjà</button></span>
                    {(p.ecarts.length > 0 || p.expositions.length > 0) && <p className="secondaire">Comptée à part : {[...p.ecarts, ...p.expositions.map((x) => x.detail)].join(' ; ')}.</p>}</li>))}</ul></div>))}
              <details><summary>Voir la répartition</summary><TableauEquilibre e={s.controle} /><p className="secondaire">Numéro du tirage au sort : {c.graine}.</p></details>
            </section>
            <section className="etape"><header><h2>Jugement des dossiers</h2></header>
              <Lecture q={t} quoi="Lecture des avis">{(ts) => <ul className="cas-suivis">{(c.cas ?? []).map((x) => <CasSuivi key={x.code} c={c} code={x.code} revele={x.revele_le !== null} passages={s.passages.filter((p) => p.cas === x.code)} travaux={ts.filter((y) => y.cas === x.code)} ouvrir={() => faire({ genre: 'reveler', cas: x.code })} />)}</ul>}</Lecture>
            </section>
          </>)
      }}</Lecture>
      <section className="etape"><header><h2>Clôture</h2><Bouton onClick={() => faire({ genre: 'clore' })}>Clore l’évaluation</Bouton></header><p>Les résultats se lisent après la clôture, et pas avant : personne ne peut ainsi s'arrêter au moment qui l'arrange.</p></section>
      {geste?.genre === 'reveler' && <Confirmation titre={`Ouvrir la solution de ${geste.cas}`} action="Ouvrir la solution" fermer={fermer} confirmer={() => e.mutate('')} enCours={e.isPending} erreur={e.error}><p>Les évaluateurs liront la solution et diront ce que valait chaque piste. Leurs premiers avis ne changeront plus.</p></Confirmation>}
      {geste && geste.genre !== 'reveler' && <AvecMotif geste={geste} nom={'p' in geste ? nomDe(geste.p.lecteur) : ''} manquants={c.manquants ?? []} fermer={fermer} confirmer={(m) => e.mutate(m)} enCours={e.isPending} erreur={e.error} />}
    </>
  )
}

/** Où en est le jugement d'un dossier, et ce qu'il attend. */
function CasSuivi({ c, code, revele, passages, travaux, ouvrir }: { c: Campagne; code: string; revele: boolean; passages: LigneSuivi[]; travaux: LigneTravail[]; ouvrir: () => void }) {
  const reste = passages.filter((p) => !FINIS.includes(p.etat)).length, phase = revele ? 'issue' as const : 'aveugle' as const
  const aJuger = travaux.filter((t) => !revele || t.pistes > 0), rendus = aJuger.reduce((n, t) => n + Math.min(2, t[phase].avis_rendus), 0), conflits = travaux.filter((t) => t[phase].desaccord)
  return (
    <li><div><strong>{code}</strong>
      <span>{reste > 0 ? `${pluriel(reste, 'lecture')} à terminer` : aJuger.length === 0 ? (revele ? 'solution ouverte, aucune piste à juger' : 'aucun travail rendu') : `${revele ? 'solution ouverte, issues' : 'avis'} : ${rendus} sur ${2 * aJuger.length}`}</span></div>
      {conflits.map((t) => <p key={t.code} className="bandeau ton-revoir"><Icone nom="revoir" /><span>Un désaccord à arbitrer. Un troisième évaluateur peut le faire sans connaître la solution ; sinon, vous.</span><Link className="bouton" to={`/evaluations/${c.id}/travail/${t.code}`}>Arbitrer moi-même</Link></p>)}
      {!revele && reste === 0 && rendus === 2 * aJuger.length && conflits.length === 0 && <Bouton onClick={ouvrir}>Ouvrir la solution de {code}</Bouton>}
    </li>
  )
}

const TEXTES = {
  arreter: { titre: 'Arrêter cette lecture', texte: 'À faire si le lecteur est empêché. Elle sera publiée comme non rendue, jamais effacée. Ce geste ne s’annule pas.', question: 'Que s’est-il passé ?', action: 'Arrêter', min: 5 },
  exposer: { titre: 'Ce lecteur connaissait déjà le dossier', texte: 'Cette lecture restera comptée, mais à part de la mesure. Ce geste ne s’annule pas.', question: 'Comment le savez-vous ?', action: 'Enregistrer', min: 5 },
  clore: { titre: 'Clore l’évaluation', texte: 'Plus aucun avis ne pourra être donné. Ce geste ne s’annule pas.', question: 'Pourquoi clore maintenant ?', action: 'Clore', min: 10 },
}
function AvecMotif({ geste, nom, manquants, fermer, confirmer, enCours, erreur }: { geste: Exclude<Geste, { genre: 'reveler' }>; nom: string; manquants: string[]; fermer: () => void; confirmer: (m: string) => void; enCours: boolean; erreur: unknown }) {
  const [motif, dire] = useState(''), t = TEXTES[geste.genre], exige = geste.genre !== 'clore' || manquants.length > 0, court = exige && motif.trim().length < t.min
  return (
    <Modale titre={t.titre} fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); if (!court) confirmer(motif.trim()) }}>
        {geste.genre !== 'clore' && <p><strong>{nom}, {geste.p.cas}</strong></p>}<p>{t.texte}</p>
        {geste.genre === 'clore' && (manquants.length ? <div className="bandeau ton-revoir"><Icone nom="revoir" /><div><p><strong>Il manque encore des réponses.</strong> Elles seront publiées comme inconnues :</p><ul>{manquants.map((m, i) => <li key={i}>{m}</li>)}</ul></div></div> : <p>Tout est complet.</p>)}
        {exige && <Champ titre={t.question} requis aide={`${t.min} caractères au moins. Cette réponse est conservée${geste.genre === 'exposer' ? '' : ' et publiée'}.`}>{(a) => <textarea {...a} rows={2} maxLength={geste.genre === 'clore' ? 1000 : 300} value={motif} onChange={(x) => dire(x.target.value)} />}</Champ>}
        {erreur ? <VueErreur erreur={erreur} /> : null}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal danger" disabled={court} enCours={enCours}>{t.action}</Bouton></footer>
      </form>
    </Modale>
  )
}
