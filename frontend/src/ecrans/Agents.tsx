import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { adresse, appeler, type ErreurApi } from '../api/client'
import type { DetailExecution, Evenement, PlanAgents, TacheVue } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Propositions } from '../agents/Propositions'
import { ElementsEnvoyes } from '../agents/ElementsEnvoyes'
import { Etapes, NonTransmis, rangEtape, resteUneEtape } from '../agents/Etapes'
import { EtatTache, nomEtat, nomGenre } from '../agents/EtatTache'
import { Tache } from '../agents/Tache'
import { BlocageEnvoi, NomsAProteger } from '../agents/Termes'
import { ChoixImages } from '../images/ChoixImages'
import { ImagesEnvoyees } from '../images/ImagesEnvoyees'
import { Bouton, Champ, Confirmation, Etat, Lecture, Onglets, Ref, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { Tableau } from '../composants/Tableau'
import { libelle } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherDate, afficherNombre } from '../lib/nombres'
import { pluriel } from '../lib/texte'
import { Graphe } from '../vues/Graphe'
import { PageTitre } from './commun'

const TYPES = ['execution', 'tache', 'proposition', 'operation', 'decision', 'impacts', 'gel', 'revelation', 'acquisition', 'reserve']
type Liaison = 'ouverture' | 'ouverte' | 'reprise' | 'retiree'

/** Flux du serveur. Le navigateur reprend seul avec le dernier identifiant reçu ; un accès retiré ferme définitivement. */
function useFlux(): { liaison: Liaison; recents: Evenement[] } {
  const { case_ } = useDossier()
  const client = useQueryClient()
  const [liaison, poser] = useState<Liaison>('ouverture')
  const [recents, ajouter] = useState<Evenement[]>([])
  const q = useLire('GET /cases/{case}/vues/activite', { chemin: { case: case_ } })
  const depart = useRef<number | null>(null)
  if (depart.current === null && q.data) depart.current = q.data.dernier
  const pret = depart.current !== null
  useEffect(() => {
    if (!pret) return
    const s = new EventSource(adresse('/cases/{case}/flux', { case: case_ }, { apres: depart.current }))
    let attente: ReturnType<typeof setTimeout> | undefined
    const recu = (m: MessageEvent<string>) => {
      const e = JSON.parse(m.data) as Evenement
      depart.current = e.id
      ajouter((l) => [e, ...l].slice(0, 60))
      // Une rafale d'événements ne déclenche qu'une relecture.
      attente ??= setTimeout(() => { attente = undefined; void client.invalidateQueries({ queryKey: ['api', case_] }) }, 250)
    }
    s.onopen = () => poser('ouverte')
    s.onerror = () => poser((l) => (l === 'retiree' ? l : 'reprise'))
    TYPES.forEach((t) => s.addEventListener(t, recu as EventListener))
    s.addEventListener('acces_retire', () => { poser('retiree'); s.close() })
    return () => { clearTimeout(attente); s.close() }
  }, [pret, case_, client])
  return { liaison, recents }
}

export function Agents() {
  const { case_, peut } = useDossier()
  const [params, changer] = useSearchParams()
  const vue = params.get('vue') ?? 'executions', run = params.get('run')
  const flux = useFlux()
  const runs = useLire('GET /cases/{case}/runs', { chemin: { case: case_ } })
  const aRevoir = useLire('GET /cases/{case}/proposals', { chemin: { case: case_ }, requete: { etat: 'a_examiner', limite: 1 } })
  const commande = params.get('commande'), relire = params.get('relire') === '1'
  return (
    <div className="page agents">
      <PageTitre titre="Centre des agents" actions={<span className={`liaison l-${flux.liaison}`} role="status"><Icone nom={flux.liaison === 'ouverte' ? 'controle' : 'revoir'} taille={12} />{{ ouverture: 'Connexion au suivi', ouverte: 'Suivi en direct', reprise: 'Suivi interrompu, reprise en cours', retiree: 'Accès retiré' }[flux.liaison]}</span>}>Un agent lit un lot autorisé et propose. Rien n'entre au dossier sans une décision humaine.</PageTitre>
      <Onglets nom="Centre des agents" actif={vue} choisir={(v) => changer(v === 'executions' ? {} : { vue: v }, { replace: true })} onglets={[{ cle: 'executions', titre: 'Exécutions', compte: runs.data?.length }, { cle: 'propositions', titre: 'Propositions à arbitrer', compte: aRevoir.data?.total }, ...(peut('decider') ? [{ cle: 'termes', titre: 'Noms à protéger' }] : []), { cle: 'roles', titre: 'Les seize rôles' }]} />
      {vue === 'executions' && (
        <>
          {peut('lancer') ? <Lancement key={`${commande ?? ''}${relire}`} commande={commande} relire={relire} lance={(d) => changer({ run: d.code }, { replace: true })} /> : <p className="absent">Votre rôle permet de suivre les tâches, pas d'en lancer.</p>}
          <Lecture q={runs} quoi="Lecture des exécutions">{(rs) => rs.length === 0 ? <Vide titre="Aucune exécution">Choisissez une commande, lisez l'aperçu du plan, puis lancez-le. Sans fournisseur configuré, les calculs du serveur partent et les lectures attendent votre travail.</Vide> : (
            <div className="liste-detail">
              <ul className="liste-choix" aria-label="Exécutions">{rs.map((r) => <li key={r.code}><button type="button" aria-pressed={r.code === (run ?? rs[0].code)} onClick={() => changer({ run: r.code }, { replace: true })}><strong>{r.code}</strong><span>{r.commande}</span><EtatTache e={r.etat} /><span className="secondaire">{afficherDate(r.cree_le)}</span></button></li>)}</ul>
              <Execution key={run ?? rs[0].code} code={rs.some((r) => r.code === run) ? run! : rs[0].code} />
            </div>)}</Lecture>
          {flux.recents.length > 0 && <details className="fil" open><summary>Derniers événements reçus</summary><ol>{flux.recents.slice(0, 15).map((e) => <li key={e.id}><span className="secondaire">{new Date(e.le).toLocaleTimeString('fr-FR')}</span> {phrase(e)}</li>)}</ol></details>}
        </>)}
      {vue === 'propositions' && <Propositions />}
      {vue === 'termes' && peut('decider') && <NomsAProteger />}
      {vue === 'roles' && <Roles />}
    </div>
  )
}

function phrase(e: Evenement) {
  const d = e.donnees as Record<string, string | string[]>
  const t = (k: string) => String(d[k] ?? '')
  if (e.type === 'tache') return <>{t('run')}, {t('tache')}{d.role ? ` (${t('role')})` : ''} : {nomEtat(t('etat')).toLowerCase()}</>
  if (e.type === 'execution') return <>{t('run')} : {nomEtat(t('etat')).toLowerCase()}</>
  if (e.type === 'proposition') return <>Proposition {t('proposition')} pour <Ref r={t('operation') || 'M01.1'} /> : {nomEtat(t('etat')).toLowerCase()}</>
  if (e.type === 'operation') return <><Ref r={t('operation')} /> : {nomEtat(t('etat')).toLowerCase()}</>
  if (e.type === 'decision') return <>Décision <Ref r={t('code')} /> sur {t('objet')}</>
  if (e.type === 'impacts') return <>{pluriel((d.codes as string[] | undefined)?.length ?? 0, 'élément')} à réexaminer</>
  return <>{libelle(e.type)}</>
}

// --- Plan et lancement ------------------------------------------------------------------------------
const VIERGE = { sources: [] as string[], images: [] as string[], fournisseur: '', question: '', question_lecture: '', branche: 'base', concurrence: 2, budget_appels: '', budget_jetons: '', refaire: false, nouvelle_lecture: false, enchainer: null as boolean | null }
// Ces deux commandes vont de la lecture à la synthèse : les étapes s'y enchaînent, sauf avis contraire.
const ENCHAINEES = ['/AUDIT_COMPLET', '/EXPLORER']
const enchaine = (commande: string, r: Reglages) => r.enchainer ?? ENCHAINEES.includes(commande)
type Reglages = typeof VIERGE
const corps = (commande: string, r: Reglages, jamais_citees: boolean) => ({ commande, jamais_citees, sources: r.sources, images: r.images ?? [], fournisseur: (r.fournisseur || null) as null, question: r.question.trim() || null, question_lecture: r.question_lecture.trim() || null, branche: r.branche, concurrence: r.concurrence,
  budget_appels: r.budget_appels === '' ? null : Number(r.budget_appels), budget_jetons: r.budget_jetons === '' ? null : Number(r.budget_jetons), refaire: r.refaire, nouvelle_lecture: r.nouvelle_lecture, enchainer: enchaine(commande, r) })

function Lancement({ commande, relire, lance }: { commande: string | null; relire: boolean; lance: (d: DetailExecution) => void }) {
  const { case_, dossier } = useDossier()
  const annoncer = useAnnoncer()
  const cs = useLire('GET /commandes', {}, { staleTime: Infinity })
  const fs = useLire('GET /fournisseurs', {})
  const ss = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const [c, choisir] = useState(commande ? `/${commande}` : '')
  const [r, regler] = useMemoire<Reglages>(`plan:${case_}`, { ...VIERGE, question: dossier.question })
  const [seulement, limiter] = useState(relire)
  const [plan, montrer] = useState<PlanAgents | null>(null)
  const [change, signaler] = useState(false)
  const prevoir = useEcrire(case_, (_: null) => appeler('POST /cases/{case}/plans', { chemin: { case: case_ }, corps: corps(c, r, seulement) }), (p) => { signaler(false); montrer(p) })
  const lancer = useEcrire(case_, (p: PlanAgents, cle) => appeler('POST /cases/{case}/runs', { chemin: { case: case_ }, corps: { ...corps(c, r, seulement), empreinte: p.empreinte, demarrer: p.mode !== 'distant' }, cle }), (d) => { montrer(null); annoncer(d.accord_requis ? `${d.code} est prête. Lisez ce qui partirait avant de donner votre accord.` : `${d.code} lancée.`, 'info'); lance(d) })
  // Le dossier a bougé entre l'aperçu et le lancement : le serveur renvoie le nouveau plan, on le relit.
  useEffect(() => { const p = lancer.error?.details.plan as PlanAgents | undefined; if (p) { montrer(p); signaler(true); lancer.reset() } }, [lancer.error]) // eslint-disable-line
  const fixer = (x: Partial<Reglages>) => regler((a) => ({ ...a, ...x }))
  const nombre = (k: 'budget_appels' | 'budget_jetons', t: string) => <Champ titre={t} aide="Vide : calculé d'après le plan.">{(p) => <input {...p} inputMode="numeric" value={r[k]} onChange={(e) => fixer({ [k]: e.target.value.replace(/\D/g, '') })} />}</Champ>
  const lignes = <label className="coche"><input type="checkbox" checked={seulement} onChange={(e) => limiter(e.target.checked)} /><span>Relire seulement les lignes jamais citées<span className="aide"> Celles dont aucun relevé ne parle encore.</span></span></label>
  const enchainer = <label className="coche"><input type="checkbox" checked={enchaine(c, r)} onChange={(e) => fixer({ enchainer: e.target.checked })} /><span>Enchaîner les étapes, de la lecture à la synthèse<span className="aide"> Chaque étape part de ce que la précédente a trouvé, encore non relu et signalé comme tel.</span></span></label>
  return (
    <section className="lancement">
      <form onSubmit={(e) => { e.preventDefault(); prevoir.mutate(null) }}>
        <div className="grille-champs">
          <Champ titre="Commande" requis>{(p) => <select {...p} value={c} onChange={(e) => { choisir(e.target.value); fixer({ enchainer: null }) }}><option value="">Choisir…</option>{(cs.data?.plans ?? []).map((x) => <option key={x.commande} value={x.commande}>{x.commande} · {x.libelle}</option>)}</select>}</Champ>
          <Champ titre="Qui fait les lectures" aide={fs.data?.find((f) => f.nom === r.fournisseur)?.motif || undefined}>{(p) => <select {...p} value={r.fournisseur} onChange={(e) => fixer({ fournisseur: e.target.value })}><option value="">Vous-même, le serveur calcule</option>{(fs.data ?? []).map((f) => <option key={f.nom} value={f.nom} disabled={!f.disponible || (f.simulation && !dossier.fictif)}>{{ simule: 'Simulation, dossiers fictifs seulement', local: 'Modèle local', anthropic: 'Anthropic, envoi distant', claude_code: 'Claude, avec votre abonnement' }[f.nom] ?? f.nom}{!f.disponible ? ' (non configuré)' : ''}</option>)}</select>}</Champ>
        </div>
        {ENCHAINEES.includes(c) && enchainer}{relire && lignes}
        <details><summary>Périmètre : {r.sources.length ? r.sources.join(', ') : 'toutes les pièces accessibles'}</summary>
          <div className="coches">{(ss.data?.sources ?? []).map((s) => <label key={s.code} className="coche"><input type="checkbox" checked={r.sources.includes(s.code)} onChange={(e) => fixer({ sources: e.target.checked ? [...r.sources, s.code] : r.sources.filter((x) => x !== s.code) })} />{s.code} · {s.titre}</label>)}</div><p className="aide">Rien de coché : le lot comprend toutes les pièces que vous pouvez lire au moment du plan.</p></details>
        <ChoixImages sources={ss.data?.sources ?? []} choisies={r.images ?? []} changer={(images) => fixer({ images })} lit={['claude_code', 'anthropic'].includes(r.fournisseur)} />
        <details><summary>Questions, budget et concurrence</summary>
          <Champ titre="Question d'analyse" aide="Jamais transmise aux deux lecteurs cloisonnés.">{(p) => <textarea {...p} rows={2} value={r.question} onChange={(e) => fixer({ question: e.target.value })} />}</Champ>
          <Champ titre="Question neutre pour les lectures" aide="Transmise telle quelle aux deux lecteurs : sans hypothèse favorite.">{(p) => <textarea {...p} rows={2} value={r.question_lecture} onChange={(e) => fixer({ question_lecture: e.target.value })} />}</Champ>
          <div className="grille-champs">
            <Champ titre="Tâches en même temps">{(p) => <input {...p} type="number" min={1} max={16} value={r.concurrence} onChange={(e) => fixer({ concurrence: Math.max(1, Math.min(16, Number(e.target.value) || 1)) })} />}</Champ>{nombre('budget_appels', 'Plafond d’appels')}{nombre('budget_jetons', 'Plafond de jetons')}
            <Champ titre="Branche de travail">{(p) => <input {...p} value={r.branche} pattern="[a-zA-Z0-9_\-]{1,60}" onChange={(e) => fixer({ branche: e.target.value })} />}</Champ></div>
          <label className="coche"><input type="checkbox" checked={r.refaire} onChange={(e) => fixer({ refaire: e.target.checked })} />Reprendre aussi les opérations déjà réalisées</label>
          <label className="coche"><input type="checkbox" checked={r.nouvelle_lecture} onChange={(e) => fixer({ nouvelle_lecture: e.target.checked })} />Refaire une lecture même si une identique existe</label>
          {c !== '' && !ENCHAINEES.includes(c) && enchainer}{!relire && lignes}
        </details>
        {prevoir.error && <VueErreur erreur={prevoir.error} />}
        <Bouton type="submit" className="principal" disabled={!c} enCours={prevoir.isPending}>Voir le plan</Bouton><span className="aide"> Rien n'est lancé à cette étape.</span>
      </form>
      {plan && <Modale titre={`Plan ${plan.commande}`} fermer={() => montrer(null)} large><Apercu p={plan} change={change} erreur={lancer.error} enCours={lancer.isPending} lancer={() => lancer.mutate(plan)} fermer={() => montrer(null)} /></Modale>}
    </section>
  )
}

function Apercu({ p, change, erreur, enCours, lancer, fermer }: { p: PlanAgents; change: boolean; erreur: ErreurApi | null; enCours: boolean; lancer: () => void; fermer: () => void }) {
  const cout = p.cout as { appels_max: number; jetons_max: number; montant_max: string | null; devise: string | null; mention: string }
  const attendent = (p.attendent_le_registre ?? []).join(', ')
  const avertissements = p.avertissements.filter((a) => !a.startsWith("Trop d'éléments") && !(attendent && a.startsWith(`${attendent} :`)))   // déjà dit, en clair, par NonTransmis
  return (
    <>
      {change && <p className="bandeau ton-revoir"><Icone nom="revoir" />Le dossier a changé depuis votre aperçu. Voici le plan à jour : relisez-le avant de lancer.</p>}
      <p>{p.libelle}. {p.suivant && <>Premier point ouvert : {String((p.suivant as Record<string, unknown>).libelle ?? (p.suivant as Record<string, unknown>).operation ?? (p.suivant as Record<string, unknown>).code ?? '')}.</>}</p>
      {p.vagues && p.vagues.length > 1 && <><Etapes plan={p} /><p className="secondaire">Le plan montre les tâches de la première étape. Les suivantes seront préparées avec ce qu'elle aura trouvé.{p.mode === 'distant' && ' Rien ne part sans votre accord.'}</p></>}
      <dl className="fiche-dl">
        <div><dt>Tâches</dt><dd>{p.nombre_taches}, {p.concurrence} au plus en même temps</dd></div>
        <div><dt>Pièces lues</dt><dd><span className="suite-refs">{((p.perimetre.sources as string[]) ?? []).map((s) => <code key={s}>{s}</code>)}</span></dd></div>
        <div><dt>Mode</dt><dd>{{ manuel: 'Manuel : vous faites les lectures, le serveur calcule', local: 'Local, rien ne sort du poste', distant: 'Distant : un accord séparé sera demandé sur le contenu exact' }[p.mode]}</dd></div>
        <div><dt>Coût</dt><dd>{cout.montant_max !== null && cout.montant_max !== '0' ? `au plus ${cout.montant_max.replace('.', ',')} ${cout.devise}. ` : ''}{cout.mention} {cout.appels_max > 0 && `${afficherNombre(cout.appels_max)} appels et ${afficherNombre(cout.jetons_max)} jetons au plus.`}</dd></div>
        <div><dt>Budget</dt><dd>{afficherNombre(p.budget.appels)} appels, {afficherNombre(p.budget.jetons)} jetons</dd></div>
        <div><dt>Opérations</dt><dd>{p.operations.length ? <span className="suite-refs">{p.operations.map((o) => <code key={o}>{o}</code>)}</span> : 'aucune'}</dd></div>
        {p.decisions_humaines.length > 0 && <div><dt>Resteront à votre main</dt><dd>{p.decisions_humaines.join(', ')}</dd></div>}
        {p.deja_faites.length > 0 && <div><dt>Déjà faites</dt><dd>{p.deja_faites.map((d) => d.operation).join(', ')}</dd></div>}
        {p.indisponibles.length > 0 && <div><dt>Non disponibles</dt><dd>{p.indisponibles.join(', ')}</dd></div>}
      </dl>
      <NonTransmis plan={p} />
      {avertissements.map((a) => <p key={a} className="bandeau ton-revoir"><Icone nom="revoir" />{a}</p>)}
      {p.refus_envoi.length > 0 && <div className="bandeau ton-ecart"><Icone nom="ecart" /><div><strong>Envoi distant refusé.</strong><ul>{p.refus_envoi.map((x, i) => <li key={i}>{x.source ? `${String(x.source)} : ` : ''}{String(x.motif)}</li>)}</ul></div></div>}
      {p.taches.length > 0 && <Graphe b={{ type: 'graphe', titre: 'Ordre des tâches', noeuds: p.taches.map((t) => ({ id: t.code, libelle: t.libelle, type: t.role ?? nomGenre(t.genre) })), aretes: p.taches.flatMap((t) => t.parents.map((x) => ({ de: x.tache, vers: t.code, libelle: '', type: x.obligatoire ? 'obligatoire' : 'facultatif', incertain: !x.obligatoire }))) }} note="Trait pointillé : la tâche attend la fin de la précédente, sans exiger sa réussite." choisir={() => {}} />}
      {erreur && <VueErreur erreur={erreur} />}
      <footer className="actions"><button type="button" onClick={fermer}>Fermer sans lancer</button><Bouton className="principal" enCours={enCours} disabled={!p.taches.length || p.refus_envoi.length > 0} onClick={lancer}>{p.mode === 'distant' ? 'Préparer, puis lire ce qui partirait' : 'Lancer ce plan'}</Bouton></footer>
    </>
  )
}

// --- Suivi d'une exécution --------------------------------------------------------------------------
const VIVES = ['planifie', 'pret', 'actif', 'attente_entree', 'nouvelle_tentative', 'pause', 'rapprochement']
const ENVOI_REFUSE = /^(Envoi refusé|Une réponse d'outil n'est pas partie|Le contenu à envoyer diffère)/
function Execution({ code }: { code: string }) {
  const { case_, peut } = useDossier()
  const q = useLire('GET /cases/{case}/runs/{run}', { chemin: { case: case_, run: code } })
  const [tache, ouvrir] = useState<string | null>(null)
  const [modale, montrer] = useState<'annuler' | 'budget' | 'envoi' | null>(null)
  const geste = useEcrire(case_, (g: 'pause' | 'resume' | 'cancel' | 'start') => { const chemin = { case: case_, run: code }; return g === 'start' ? appeler('POST /cases/{case}/runs/{run}/start', { chemin }) : appeler(`POST /cases/{case}/runs/{run}/${g}`, { chemin, corps: { branche: null } }) }, () => montrer(null))
  return (
    <Lecture q={q} quoi={`Ouverture de ${code}`}>{(r) => {
      const vives = r.liste.filter((t) => VIVES.includes(t.etat)).length, sansTravailleur = r.liste.some((t) => t.etat === 'pret') && !r.travailleurs_actifs.length
      const refuse = r.mode === 'distant' && !r.accord_requis && r.liste.some((t) => t.etat === 'attente_entree' && ENVOI_REFUSE.test(t.motif))
      const suite = r.etat !== 'planifie', filtrees = r.liste.filter((t) => t.etat === 'filtre')
      return (
        <article className="execution">
          <header><h2>{r.code} · {r.commande}</h2><EtatTache e={r.etat} />{r.simulation && <Etat etat="simulation" ton="revoir" texte="Simulation" />}{r.lance_par_ia && <Etat etat="ia" ton="revoir" texte="Lancée par un compte tenu par une IA" />}<span className="secondaire">{r.lance_par}, {afficherDate(r.cree_le)}, dossier en révision {r.case_revision}</span></header>
          <p className="suite">{Object.entries(r.taches).map(([e, n]) => <EtatTache key={e} e={e} n={n} />)}</p>
          {sansTravailleur && r.etat === 'actif' && <p className="bandeau ton-revoir"><Icone nom="revoir" />Des tâches sont prêtes, aucune ne tourne en ce moment. Si cela dure, le processus de travail de l'application n'est pas démarré.</p>}
          <Etapes plan={r.plan} courante={rangEtape(r.plan)} finie={['termine', 'partiel'].includes(r.etat)} />
          {r.etat === 'pause' && <div className="bandeau ton-revoir"><Icone nom="revoir" /><span><strong>En pause.</strong> {r.motif || 'Aucune nouvelle tâche ne part.'} Ce qui est déjà fait est gardé.</span>{peut('lancer') && <Bouton className="principal" enCours={geste.isPending} onClick={() => geste.mutate('resume')}>Reprendre</Bouton>}</div>}
          {r.accord_requis && <div className="bandeau ton-revoir"><Icone nom="revoir" /><span>{suite ? "L'étape suivante est prête : lisez ce qu'elle ajoute. Rien de nouveau n'est parti." : "Rien n'est parti. Cette exécution attend la lecture du contenu exact, puis un accord."}</span><button type="button" className={suite ? 'principal' : undefined} onClick={() => montrer('envoi')}>{suite ? "Lire ce qu'elle ajoute" : 'Lire ce qui partirait'}</button></div>}
          {filtrees.length > 0 && <div className="bandeau ton-ecart"><Icone nom="ecart" /><span>{pluriel(filtrees.length, 'tâche arrêtée', 'tâches arrêtées')} par un filtre de sécurité du modèle. Rien ne repart sans vous.</span><button type="button" onClick={() => ouvrir(filtrees[0].code)}>Décider de la suite</button></div>}
          {refuse && <div className="bandeau ton-revoir"><Icone nom="revoir" /><span>Un envoi a été refusé parce que le contenu a changé ou porte encore des noms. Relisez-le, puis donnez un nouvel accord.</span><button type="button" onClick={() => montrer('envoi')}>Lire ce qui partirait</button></div>}
          <NonTransmis plan={r.plan} />
          <dl className="mesures"><div><dt>Appels engagés</dt><dd>{afficherNombre(r.budget.appels_engages)}{r.budget.appels !== null && ` sur ${afficherNombre(r.budget.appels)}`}</dd></div><div><dt>Jetons engagés</dt><dd>{afficherNombre(r.budget.jetons_engages)}{r.budget.jetons !== null && ` sur ${afficherNombre(r.budget.jetons)}`}</dd></div><div><dt>Propositions</dt><dd>{Object.entries(r.propositions).map(([e, n]) => `${n} ${libelle(e).toLowerCase()}`).join(', ') || 'aucune'}</dd></div><div><dt>Travailleurs</dt><dd>{r.travailleurs_actifs.length || 'aucun actif'}</dd></div></dl>
          {peut('lancer') && <div className="actions gauche">
            {r.etat === 'planifie' && !r.accord_requis && <button type="button" onClick={() => geste.mutate('start')}>Démarrer</button>}
            {r.etat === 'actif' && <button type="button" onClick={() => geste.mutate('pause')}>Mettre en pause</button>}
            {r.etat !== 'pause' && r.liste.some((t) => t.etat === 'pause') && <button type="button" onClick={() => geste.mutate('resume')}>Reprendre</button>}
            <button type="button" onClick={() => montrer('budget')}>Changer le budget</button>
            {vives > 0 && <button type="button" className="danger" onClick={() => montrer('annuler')}>Annuler ce qui reste</button>}</div>}
          {geste.error && !modale && <VueErreur erreur={geste.error} />}
          <Graphe b={{ type: 'graphe', titre: "Graphe d'exécution", noeuds: r.liste.map((t) => ({ id: t.code, libelle: `${t.libelle} · ${nomEtat(t.etat)}`, type: t.role ?? nomGenre(t.genre), etat: t.etat })), aretes: r.liste.flatMap((t) => t.parents.map((p) => ({ de: p.tache, vers: t.code, libelle: '', type: p.obligatoire ? 'obligatoire' : 'facultatif', incertain: !p.obligatoire }))) }} choisir={ouvrir} choisi={tache ?? undefined} />
          <Tableau titre={`Tâches de ${r.code}`} colonnes={['Tâche', 'Travail', 'État', 'Précision', 'Propositions']} surLigne={(i) => ouvrir(r.liste[i].code)} lignes={r.liste.map((t: TacheVue) => [t.code, t.role ? `${t.libelle} (${t.role})` : t.libelle, { etat: t.etat, texte: nomEtat(t.etat) }, t.motif || (t.lot_masque ? 'Lot en partie inaccessible.' : pluriel(t.lot.length, 'élément au lot', 'éléments au lot')), t.propositions.length ? pluriel(t.propositions.length, 'proposition') : 'aucune'])} />
          <p className="secondaire">Cliquez sur une tâche pour voir ce qu'elle a réellement reçu, ses essais et sa consommation.</p>
          {tache && <Tache run={code} code={tache} fermer={() => ouvrir(null)} />}
          {modale === 'annuler' && <Confirmation titre={`Annuler ${r.code}`} action="Annuler les tâches restantes" danger fermer={() => montrer(null)} confirmer={() => geste.mutate('cancel')} enCours={geste.isPending} erreur={geste.error}><p>{pluriel(vives, 'tâche')} s'arrêteront. Les résultats déjà déposés et les propositions restent consultables. Un résultat qui arriverait ensuite ne sera pas pris.</p></Confirmation>}
          {modale === 'budget' && <Budget r={r} fermer={() => montrer(null)} />}
          {modale === 'envoi' && <Envoi run={code} suite={suite} etude={resteUneEtape(r.plan)} enPause={r.etat === 'pause'} fermer={() => montrer(null)} />}
        </article>)
    }}</Lecture>
  )
}

function Budget({ r, fermer }: { r: DetailExecution; fermer: () => void }) {
  const { case_ } = useDossier()
  const [a, poserA] = useState(String(r.budget.appels ?? '')), [j, poserJ] = useState(String(r.budget.jetons ?? ''))
  const e = useEcrire(case_, (_: null) => appeler('POST /cases/{case}/runs/{run}/budget', { chemin: { case: case_, run: r.code }, corps: { appels: a === '' ? null : Number(a), jetons: j === '' ? null : Number(j) } }), fermer)
  return <Modale titre={`Budget de ${r.code}`} fermer={fermer}><form onSubmit={(x) => { x.preventDefault(); e.mutate(null) }}><p className="secondaire">Les tâches arrêtées faute de budget repartiront.</p><div className="grille-champs"><Champ titre="Plafond d'appels">{(p) => <input {...p} inputMode="numeric" value={a} onChange={(x) => poserA(x.target.value.replace(/\D/g, ''))} />}</Champ><Champ titre="Plafond de jetons">{(p) => <input {...p} inputMode="numeric" value={j} onChange={(x) => poserJ(x.target.value.replace(/\D/g, ''))} />}</Champ></div>{e.error && <VueErreur erreur={e.error} />}<footer className="actions"><button type="button" onClick={fermer}>Fermer</button><Bouton type="submit" className="principal" enCours={e.isPending}>Appliquer</Bouton></footer></form></Modale>
}

function Envoi({ run, suite, etude, enPause, fermer }: { run: string; suite: boolean; etude: boolean; enPause: boolean; fermer: () => void }) {
  const { case_, peut } = useDossier()
  const annoncer = useAnnoncer()
  const [lu, cocher] = useState(false)
  const [tout, etendre] = useState(false)
  const q = useLire('GET /cases/{case}/runs/{run}/envoi', { chemin: { case: case_, run } }, { staleTime: 0 })
  // Le serveur relance lui-même ce que l'accord débloque.
  const e = useEcrire(case_, (empreinte: string) => appeler('POST /cases/{case}/runs/{run}/accord', { chemin: { case: case_, run }, corps: { empreinte, etude: etude && tout } }),
    () => { annoncer(enPause ? 'Accord enregistré. Rien ne part avant « Reprendre ».' : 'Accord enregistré, envoi en cours.', 'info'); fermer() })
  return (
    <Modale titre={suite ? `Ce que l'étape suivante ajoute, ${run}` : `Ce qui partirait pour ${run}`} fermer={fermer} large><Lecture q={q} quoi="Préparation des requêtes exactes">{(a) => (
      <>
        <BlocageEnvoi a={a.a_traiter} />
        {a.envois.map((x) => <section key={x.tache} className="envoi"><h3>{x.tache}, {x.role}, vers {x.destination}{x.modele ? ` (${x.modele})` : ''}</h3>
          {x.refus.map((f, i) => <p key={i} className="bandeau ton-ecart"><Icone nom="ecart" />{f.source ? `${f.source} : ` : ''}{f.motif}</p>)}
          <ImagesEnvoyees images={x.images} mention={a.mention_images} />
          <ElementsEnvoyes requete={x.requete} />
          {x.fragments.length > 0 && <details open={!suite}><summary>{pluriel(x.fragments.length, 'passage')} des pièces, {pluriel(x.substitutions, 'substitution')} d'identité</summary><Tableau titre={`Passages de ${x.tache}`} colonnes={['Passage', 'Montré comme', 'Texte envoyé']} lignes={x.fragments.map((f) => [{ ref: f.ref }, f.montre, f.texte])} /></details>}
          {x.requete !== null && x.requete !== undefined && <details><summary>Requête complète</summary><pre>{JSON.stringify(x.requete, null, 2)}</pre></details>}</section>)}
        {e.error && <VueErreur erreur={e.error} />}
        {etude && peut('exporter') && <fieldset className="portee-accord"><legend>Votre accord vaut</legend>
          <label className="coche"><input type="radio" name="portee" checked={!tout} onChange={() => etendre(false)} /><span><strong>pour cette étape.</strong> La suite vous sera montrée avant de partir.</span></label>
          <label className="coche"><input type="radio" name="portee" checked={tout} onChange={() => etendre(true)} /><span><strong>pour toute l'étude,</strong> sur ces pièces et ce que les agents en tirent. Une pièce changée ou ajoutée demandera un nouvel accord.</span></label></fieldset>}
        <label className="coche"><input type="checkbox" checked={lu} disabled={!a.envoyable} onChange={(x) => cocher(x.target.checked)} />J'ai lu ce contenu et j'autorise son envoi à ce fournisseur.</label>
        {!peut('exporter') && <p className="absent">Seul un responsable peut donner cet accord.</p>}
        <footer className="actions"><button type="button" onClick={fermer}>Ne rien envoyer</button><Bouton className="principal" disabled={!lu || !a.envoyable || !peut('exporter')} enCours={e.isPending} onClick={() => e.mutate(a.empreinte)}>Autoriser l'envoi</Bouton></footer>
      </>)}</Lecture></Modale>
  )
}

function Roles() {
  const q = useLire('GET /roles', {}, { staleTime: Infinity })
  const ouverts = useMemo(() => q.data ?? [], [q.data])
  return <Lecture q={q}>{() => <ul className="roles">{ouverts.map((r) => (
    <li key={r.id}><details><summary><span className="num">{r.id}</span><strong>{r.nom}</strong><span className="secondaire">{r.modules.join(', ')}</span>{r.cloisonne && <Etat etat="cloisonne" texte="Lecture cloisonnée" ton="info" />}{r.lecture_aveugle && <Etat etat="aveugle" texte="Lecture aveugle" ton="info" />}</summary>
      <dl className="fiche-dl"><div><dt>Mission</dt><dd>{r.mission}</dd></div><div><dt>Reçoit</dt><dd>{r.entrees}</dd></div><div><dt>Rend</dt><dd>{r.sortie}</dd></div><div><dt>Limites</dt><dd>{r.limites}</dd></div><div><dt>Outils</dt><dd>{r.outils.join(', ') || 'aucun'}</dd></div><div><dt>Consigne</dt><dd className="consigne-role">{r.consigne}</dd></div></dl></details></li>))}</ul>}</Lecture>
}
