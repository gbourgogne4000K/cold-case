import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Dossier } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Etat, Lecture, Vide, VueErreur } from '../composants/base'
import { useSession } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { libelle } from '../lib/libelles'
import { afficherDate } from '../lib/nombres'
import { pluriel, reperer } from '../lib/texte'
import { PageTitre } from './commun'

export const FUSEAUX = (Intl as unknown as { supportedValuesOf?: (k: string) => string[] }).supportedValuesOf?.('timeZone') ?? ['Europe/Paris', 'UTC']

export function Dossiers() {
  const { profil, quitter } = useSession()
  const aller = useNavigate()
  const q = useLire('GET /cases', {})
  const cap = useLire('GET /installation', {}, { staleTime: 600_000 })
  const [creation, ouvrir] = useState(false)
  const demo = useEcrire(null, () => appeler('POST /demonstration', {}), (r) => aller(`/d/${r.id}`))
  return (
    <>
      <header className="bandeau-haut"><span className="marque"><img src="/icone.svg" alt="" width="22" height="22" />Cold Case</span><span className="espace" /><Link to="/evaluations">Évaluations</Link><span>{profil.nom}</span>{profil.admin_technique && <Link to="/comptes">Comptes</Link>}<button type="button" onClick={quitter}>Se déconnecter</button></header>
      <main className="page accueil">
        <PageTitre titre="Dossiers" actions={<button type="button" className="principal" onClick={() => ouvrir(true)}><Icone nom="plus" taille={13} />Nouveau dossier</button>} />
        <Lecture q={q} quoi="Lecture des dossiers">{(ds) => {
          const reels = ds.filter((d) => !d.fictif), fictifs = ds.filter((d) => d.fictif)
          return (
            <>
              {ds.length === 0 && <Vide titre="Aucun dossier pour l'instant" action={<button type="button" className="principal" onClick={() => ouvrir(true)}>Créer un dossier</button>}>Un dossier part d'une question précise. Nommez-le par un pseudonyme : ce nom reste visible à l'écran.</Vide>}
              {reels.length > 0 && <ul className="dossiers">{reels.map((d) => <LigneDossier key={d.id} d={d} />)}</ul>}
              <section className="demonstration">
                <h2>Exercices et démonstration</h2>
                <p className="secondaire">Dossiers fictifs, séparés des autres. Rien de ce qu'ils contiennent n'est partagé avec un dossier réel.</p>
                {fictifs.length > 0 && <ul className="dossiers">{fictifs.map((d) => <LigneDossier key={d.id} d={d} />)}</ul>}
                {cap.data?.demonstration && <Bouton enCours={demo.isPending} onClick={() => demo.mutate(undefined)}>Ouvrir le dossier de démonstration</Bouton>}
                {demo.error && <VueErreur erreur={demo.error} />}
              </section>
            </>)
        }}</Lecture>
        <section className="capacite">
          <h2>Cette installation</h2>
          <Lecture q={cap} quoi="Contrôle de l'installation">{(c) => (
            <dl className="fiche-dl">
              <div><dt>Méthode</dt><dd>{c.modules.disponibles} modules complets sur {c.modules.total}, {c.operations.disponibles} opérations sur {c.operations.total}{c.modules.absents.length > 0 && <span className="secondaire"> Incomplets : {c.modules.absents.join(', ')}.</span>}</dd></div>
              <div><dt>Lecture automatique des images</dt><dd>{c.lecture_automatique.disponible ? `Disponible en ${c.lecture_automatique.langues.map(libelle).join(' et ')}` : "Absente : Tesseract n'est pas installé. Les pages scannées se transcrivent à la main."}</dd></div>
              <div><dt>Traitement</dt><dd>Local. Aucune ressource distante n'est chargée par l'interface.</dd></div>
            </dl>)}</Lecture>
        </section>
      </main>
      {creation && <NouveauDossier fermer={() => ouvrir(false)} />}
    </>
  )
}

function LigneDossier({ d }: { d: Dossier }) {
  const q = useLire('GET /cases/{case}/revisions', { chemin: { case: d.id }, requete: { limite: 2 } })
  return (
    <li>
      <Link to={`/d/${d.id}`} className="dossier">
        <span className="tete"><strong>{d.pseudonyme}</strong><code>{d.code}</code></span>
        <span className="question">{d.question || 'Question non encore formulée'}</span>
        <span className="suite"><Etat etat={d.mode_traitement} ton={d.mode_traitement === 'local' ? 'controle' : 'revoir'} /><span className="secondaire">{libelle(d.role)}, révision {d.revision}, ouvert le {afficherDate(d.cree_le, false)}</span></span>
      </Link>
      {q.data && q.data.decisions.length > 0 && <div className="dernieres"><span className="secondaire">{pluriel(q.data.total, 'décision')}, les dernières</span><ul>{q.data.decisions.map((j) => <li key={j.code}><code>{j.code}</code> {j.objet} : {reperer(j.motif).map((m) => m.texte).join('')} <span className="secondaire">{afficherDate(j.le)}</span></li>)}</ul></div>}
    </li>
  )
}

function NouveauDossier({ fermer }: { fermer: () => void }) {
  const aller = useNavigate()
  const [v, poser] = useState({ pseudonyme: '', question: '', fictif: false, juridiction: '', fuseau: Intl.DateTimeFormat().resolvedOptions().timeZone || 'Europe/Paris', date_arret: '', mode_traitement: 'local' as 'local' | 'distant' })
  const fixer = <K extends keyof typeof v>(k: K, x: (typeof v)[K]) => poser((a) => ({ ...a, [k]: x }))
  const e = useEcrire(null, (x: typeof v) => appeler('POST /cases', { corps: { ...x, juridiction: x.juridiction || null, fuseau: x.fuseau || null, date_arret: x.date_arret || null } }), (d) => aller(`/d/${d.id}`))
  return (
    <Modale titre="Nouveau dossier" fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate(v) }}>
        <Champ titre="Pseudonyme du dossier" requis aide="Pas de nom réel : il s'affiche en haut de chaque écran.">{(p) => <input {...p} autoFocus maxLength={200} value={v.pseudonyme} onChange={(x) => fixer('pseudonyme', x.target.value)} />}</Champ>
        <Champ titre="Question" aide="Une phrase neutre, sans supposer un acte ni une intention. Elle se précise ensuite avec M01.">{(p) => <textarea {...p} rows={3} value={v.question} onChange={(x) => fixer('question', x.target.value)} />}</Champ>
        <div className="grille-champs">
          <Champ titre="Fuseau horaire">{(p) => <><input {...p} list="fuseaux" value={v.fuseau} onChange={(x) => fixer('fuseau', x.target.value)} /><datalist id="fuseaux">{FUSEAUX.map((f) => <option key={f} value={f} />)}</datalist></>}</Champ>
          <Champ titre="Date d'arrêt documentaire" aide="Aucune pièce postérieure n'est attendue.">{(p) => <input {...p} type="date" value={v.date_arret} onChange={(x) => fixer('date_arret', x.target.value)} />}</Champ>
          <Champ titre="Juridiction ou cadre">{(p) => <input {...p} value={v.juridiction} onChange={(x) => fixer('juridiction', x.target.value)} />}</Champ>
          <Champ titre="Traitement" aide="Le traitement distant ne s'applique qu'aux pièces déclarées transmissibles.">{(p) => <select {...p} value={v.mode_traitement} onChange={(x) => fixer('mode_traitement', x.target.value as 'local')}><option value="local">Local seulement (recommandé)</option><option value="distant">Distant autorisé, pièce par pièce</option></select>}</Champ>
        </div>
        <label className="coche"><input type="checkbox" checked={v.fictif} onChange={(x) => fixer('fictif', x.target.checked)} />Dossier fictif, pour s'exercer</label>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={!v.pseudonyme.trim()} enCours={e.isPending}>Créer le dossier</Bouton></footer>
      </form>
    </Modale>
  )
}
