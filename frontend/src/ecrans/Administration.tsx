import { useState } from 'react'
import { Link } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Compte, ControleArchive, Dossier, Fournisseur, Plafonds } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Etat, Lecture, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, useSession } from '../composants/contextes'
import { Donnees } from '../composants/Donnees'
import { Tableau } from '../composants/Tableau'
import { libelle } from '../lib/libelles'
import { afficherDate } from '../lib/nombres'
import { FUSEAUX } from './Dossiers'
import { PageTitre } from './commun'

const ROLES: [string, string][] = [['responsable', 'Tout, y compris geler, révéler, exporter et gérer les membres'], ['analyste', 'Lire, écrire, lancer des tâches'], ['relecteur', 'Lire et arbitrer les propositions'], ['consultation', 'Lire seulement'], ['service', 'Compte technique, lecture seule']]
// Refusés par le serveur à un compte utilisé par une IA.
const DE_PERSONNE = ['responsable', 'relecteur']

export function Administration() {
  const { dossier, peut } = useDossier()
  const { profil } = useSession()
  return (
    <div className="page">
      <PageTitre titre="Administration" actions={<Link className="bouton" to="/comptes">Comptes et installation</Link>}>Réglages de ce dossier. Administrer le poste ne donne pas accès aux pièces d'un dossier.</PageTitre>
      {peut('administrer') ? <><Reglages key={dossier.revision} d={dossier} /><Extensions /><Membres /><Conservation /></> : <><Membres lecture /><p className="absent">Seul un responsable du dossier peut en changer les réglages.{profil.admin_technique && ' Votre rôle d’administrateur du poste n’y suffit pas.'}</p></>}
    </div>
  )
}

function Reglages({ d }: { d: Dossier }) {
  const annoncer = useAnnoncer()
  const depart = { question: d.question, juridiction: d.juridiction ?? '', fuseau: d.fuseau ?? '', date_arret: d.date_arret ?? '', mode_traitement: d.mode_traitement }
  const [v, poser] = useState(depart)
  const e = useEcrire(d.id, (_: null) => appeler('PATCH /cases/{case}', { chemin: { case: d.id }, corps: { ...Object.fromEntries(Object.entries(v).filter(([k, x]) => x !== depart[k as keyof typeof depart] && (x !== '' || k === 'question'))), revision_base: d.revision } }), () => annoncer('Réglages enregistrés.'))
  const change = JSON.stringify(v) !== JSON.stringify(depart)
  return (
    <section><h2>Dossier {d.code}</h2><form onSubmit={(x) => { x.preventDefault(); e.mutate(null) }}>
      <Champ titre="Question">{(p) => <textarea {...p} rows={3} value={v.question} onChange={(x) => poser({ ...v, question: x.target.value })} />}</Champ>
      <div className="grille-champs">
        <Champ titre="Fuseau horaire">{(p) => <><input {...p} list="fuseaux-a" value={v.fuseau} onChange={(x) => poser({ ...v, fuseau: x.target.value })} /><datalist id="fuseaux-a">{FUSEAUX.map((f) => <option key={f} value={f} />)}</datalist></>}</Champ>
        <Champ titre="Date d'arrêt documentaire">{(p) => <input {...p} type="date" value={v.date_arret} onChange={(x) => poser({ ...v, date_arret: x.target.value })} />}</Champ>
        <Champ titre="Juridiction ou cadre">{(p) => <input {...p} value={v.juridiction} onChange={(x) => poser({ ...v, juridiction: x.target.value })} />}</Champ>
        <Champ titre="Traitement" aide={v.mode_traitement === 'distant' ? 'Seules les pièces transmissibles pourront partir, après lecture du contenu exact.' : 'Aucune pièce ne quitte ce poste.'}>{(p) => <select {...p} value={v.mode_traitement} onChange={(x) => poser({ ...v, mode_traitement: x.target.value as 'local' })}><option value="local">Local seulement</option><option value="distant">Distant autorisé</option></select>}</Champ>
      </div>
      {e.error && <VueErreur erreur={e.error} />}
      <Bouton type="submit" className="principal" disabled={!change} enCours={e.isPending}>Enregistrer les réglages</Bouton>
    </form></section>
  )
}

interface Duree { jours: number | null; mention: string; depassees: { source: string; etat: string; recue_le: string; echeance: string }[] }
/** Durée de conservation : un signalement, jamais un effacement automatique. */
function Conservation() {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const q = useLire('GET /cases/{case}/conservation', { chemin: { case: case_ } })
  const [jours, poser] = useState<string | null>(null)
  const [motif, ecrire] = useState('')
  const e = useEcrire(case_, (v: { jours: number | null; motif: string }) => appeler('PUT /cases/{case}/conservation', { chemin: { case: case_ }, corps: v }), () => { poser(null); ecrire(''); annoncer('Durée de conservation enregistrée.') })
  return (
    <section><h2>Conservation</h2><Lecture q={q}>{(x) => {
      const d = x as unknown as Duree, v = jours ?? String(d.jours ?? '')
      return (
        <>
          <p className="secondaire">{d.mention}</p>
          {d.depassees.length > 0 && <Tableau titre="Pièces au-delà de la durée" colonnes={['Pièce', 'État', 'Reçue le', 'Échéance']} lignes={d.depassees.map((p) => [{ ref: p.source }, libelle(p.etat), afficherDate(p.recue_le, false), afficherDate(p.echeance, false)])} />}
          <form className="ligne-form" onSubmit={(y) => { y.preventDefault(); e.mutate({ jours: v === '' ? null : Number(v), motif: motif.trim() }) }}>
            <Champ titre="Durée en jours" aide="Vide : aucune durée fixée.">{(p) => <input {...p} inputMode="numeric" value={v} onChange={(y) => poser(y.target.value.replace(/\D/g, ''))} />}</Champ>
            <Champ titre="Motif">{(p) => <input {...p} value={motif} onChange={(y) => ecrire(y.target.value)} />}</Champ>
            <Bouton type="submit" disabled={jours === null || motif.trim().length < 3} enCours={e.isPending}>Enregistrer la durée</Bouton></form>
          {e.error && <VueErreur erreur={e.error} />}
        </>)
    }}</Lecture></section>
  )
}

/** Une extension désactivée garde ses fiches. Elle sert à comparer l'application avec et sans elle. */
function Extensions() {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const xs = useLire('GET /extensions', {}, { staleTime: Infinity }), q = useLire('GET /cases/{case}/extensions', { chemin: { case: case_ } })
  const e = useEcrire(case_, (inactives: string[]) => appeler('PUT /cases/{case}/extensions', { chemin: { case: case_ }, corps: { inactives } }), () => annoncer('Extensions mises à jour.'))
  return (
    <section><h2>Extensions transversales</h2><p className="secondaire">Désactiver une extension bloque ses nouvelles opérations dans ce dossier. Ses fiches et ses pistes restent lisibles.</p>
      <Lecture q={q}>{(d) => <ul className="liste-coches">{(xs.data ?? []).filter((x) => x.operations.length).map((x) => <li key={x.id}><label className="coche"><input type="checkbox" checked={d.actives[x.id]} disabled={e.isPending} onChange={(c) => e.mutate(Object.keys(d.actives).filter((k) => (k === x.id ? !c.target.checked : !d.actives[k])))} /><span><span className="num">{x.id}</span> {x.titre}</span></label></li>)}</ul>}</Lecture>
      {e.error && <VueErreur erreur={e.error} />}
    </section>
  )
}

function Membres({ lecture }: { lecture?: boolean }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const q = useLire('GET /cases/{case}/members', { chemin: { case: case_ } })
  const us = useLire('GET /utilisateurs', {}, { enabled: !lecture })
  const [n, poser] = useState({ login: '', role: 'analyste' })
  const [retrait, retirer] = useState<string | null>(null)
  const estIA = (login: string) => (us.data ?? []).some((u) => u.login === login && u.automate), robot = estIA(n.login)
  const attribuer = useEcrire(case_, (v: { login: string; role: string }) => appeler('PUT /cases/{case}/members', { chemin: { case: case_ }, corps: { login: v.login, role: v.role as 'analyste' } }), (_, v) => { annoncer(`${v.login} : ${libelle(v.role).toLowerCase()}.`); poser({ login: '', role: 'analyste' }) })
  const oter = useEcrire(case_, (login: string) => appeler('DELETE /cases/{case}/members/{login}', { chemin: { case: case_, login } }), () => { retirer(null); annoncer('Accès retiré.') })
  return (
    <section><h2>Membres</h2>
      <Lecture q={q}>{(ms) => (
        <>
          <table><thead><tr><th scope="col">Nom</th><th scope="col">Identifiant</th><th scope="col">Rôle dans ce dossier</th>{!lecture && <th scope="col"><span className="hors-ecran">Retirer</span></th>}</tr></thead><tbody>{ms.map((m) => (
            <tr key={m.id}><td>{m.nom}{m.automate && <span className="secondaire">Utilisé par une IA</span>}</td><td><code>{m.login}</code></td><td>{lecture ? libelle(m.role) : <select aria-label={`Rôle de ${m.nom}`} value={m.role} onChange={(e) => attribuer.mutate({ login: m.login, role: e.target.value })}>{ROLES.filter(([r]) => r === m.role || !m.automate || !DE_PERSONNE.includes(r)).map(([r]) => <option key={r} value={r}>{libelle(r)}</option>)}</select>}</td>{!lecture && <td><button type="button" onClick={() => { oter.reset(); retirer(m.login) }}>Retirer l'accès</button></td>}</tr>))}</tbody></table>
          {!lecture && <form className="ligne-form" onSubmit={(e) => { e.preventDefault(); attribuer.mutate(n) }}>
            <Champ titre="Ajouter un compte">{(p) => <select {...p} value={n.login} onChange={(e) => poser({ role: estIA(e.target.value) && DE_PERSONNE.includes(n.role) ? 'analyste' : n.role, login: e.target.value })}><option value="">Choisir…</option>{(us.data ?? []).filter((u) => u.actif && !ms.some((m) => m.login === u.login)).map((u) => <option key={u.id} value={u.login}>{u.nom} ({u.login}){u.automate ? ', utilisé par une IA' : ''}</option>)}</select>}</Champ>
            <Champ titre="Rôle" aide={ROLES.find(([r]) => r === n.role)?.[1]}>{(p) => <select {...p} value={n.role} onChange={(e) => poser({ ...n, role: e.target.value })}>{ROLES.filter(([r]) => !robot || !DE_PERSONNE.includes(r)).map(([r]) => <option key={r} value={r}>{libelle(r)}</option>)}</select>}</Champ>
            <Bouton type="submit" disabled={!n.login} enCours={attribuer.isPending}>Ajouter</Bouton></form>}
          {attribuer.error && <VueErreur erreur={attribuer.error} />}
        </>)}</Lecture>
      {retrait && <Confirmation titre={`Retirer l'accès de ${retrait}`} action="Retirer l'accès" danger fermer={() => retirer(null)} confirmer={() => oter.mutate(retrait)} enCours={oter.isPending} erreur={oter.error}><p>Cette personne ne verra plus le dossier. Ses décisions passées restent au journal, et ce qu'elle a déjà lu reste connu d'elle.</p></Confirmation>}
    </section>
  )
}

// --- Installation -----------------------------------------------------------------------------------
export function Comptes() {
  const { profil } = useSession()
  return (
    <main className="page accueil">
      <PageTitre titre="Comptes et installation" surtitre={<Link to="/">Dossiers</Link>}>{profil.admin_technique ? 'Réservé à l’administrateur du poste. Aucun contenu de dossier n’apparaît ici.' : 'Votre compte n’administre pas ce poste : lecture seule.'}</PageTitre>
      <ListeComptes /><Fournisseurs /><Capacites /><Restauration />
    </main>
  )
}

const EFFET_IA = 'Ce qu’il écrit est étiqueté « IA, non relu » jusqu’à ce qu’une personne le relise. Il ne peut ni relire, ni décider, ni administrer, ni exporter.'
function ListeComptes() {
  const { profil } = useSession()
  const annoncer = useAnnoncer()
  const q = useLire('GET /utilisateurs', {})
  const vide = { login: '', nom: '', mot_de_passe: '', admin_technique: false, automate: false }
  const [v, poser] = useState(vide)
  const [bascule, basculer] = useState<Compte | null>(null)
  const creer = useEcrire(null, (x: typeof v) => appeler('POST /utilisateurs', { corps: x }), (u) => { annoncer(`Compte ${u.login} créé. Donnez-lui accès à un dossier depuis ce dossier.`); poser(vide) })
  const activer = useEcrire(null, (x: { uid: string; actif: boolean }) => appeler('PATCH /utilisateurs/{uid}', { chemin: { uid: x.uid }, corps: { actif: x.actif } }))
  const regler = useEcrire(null, (x: { uid: string; automate: boolean }) => appeler('PATCH /utilisateurs/{uid}', { chemin: { uid: x.uid }, corps: { automate: x.automate } }), (_, x) => { basculer(null); annoncer(x.automate ? 'Ce compte est déclaré utilisé par une IA.' : 'Ce compte est déclaré utilisé par une personne.') })
  return (
    <section><h2>Comptes</h2><Lecture q={q}>{(us) => <table><thead><tr><th scope="col">Nom</th><th scope="col">Identifiant</th><th scope="col">État</th><th scope="col">Poste</th><th scope="col">Utilisé par</th>{profil.admin_technique && <th scope="col"><span className="hors-ecran">Action</span></th>}</tr></thead><tbody>{us.map((u) => <tr key={u.id}><td>{u.nom}</td><td><code>{u.login}</code></td><td><Etat etat={u.actif ? 'actif' : 'suspendu'} texte={u.actif ? 'Actif' : 'Désactivé'} ton={u.actif ? 'controle' : 'neutre'} /></td><td>{u.admin_technique ? 'Administrateur technique' : 'Utilisateur'}</td><td>{u.automate ? 'Une IA' : 'Une personne'}</td>{profil.admin_technique && <td>{u.id !== profil.id && <button type="button" onClick={() => activer.mutate({ uid: u.id, actif: !u.actif })}>{u.actif ? 'Désactiver' : 'Réactiver'}</button>}{!u.admin_technique && <button type="button" onClick={() => { regler.reset(); basculer(u) }}>{u.automate ? 'Rendre à une personne' : 'Utilisé par une IA'}</button>}</td>}</tr>)}</tbody></table>}</Lecture>
      {activer.error && <VueErreur erreur={activer.error} />}
      {bascule && <Confirmation titre={bascule.automate ? `${bascule.nom} : rendre ce compte à une personne` : `${bascule.nom} : ce compte est utilisé par une IA`} action="Confirmer" fermer={() => basculer(null)} confirmer={() => regler.mutate({ uid: bascule.id, automate: !bascule.automate })} enCours={regler.isPending} erreur={regler.error}><p>{bascule.automate ? 'Ce qu’il écrira sera attribué à une personne. Ce qui est déjà écrit reste étiqueté « IA ». Changez aussi son mot de passe.' : EFFET_IA}</p></Confirmation>}
      {profil.admin_technique && <form onSubmit={(e) => { e.preventDefault(); creer.mutate(v) }}><h3>Nouveau compte</h3><div className="grille-champs">
        <Champ titre="Nom affiché">{(p) => <input {...p} value={v.nom} autoComplete="off" onChange={(e) => poser({ ...v, nom: e.target.value })} />}</Champ><Champ titre="Identifiant" requis>{(p) => <input {...p} value={v.login} autoComplete="off" onChange={(e) => poser({ ...v, login: e.target.value })} />}</Champ>
        <Champ titre="Mot de passe provisoire" requis aide="Douze caractères au moins.">{(p) => <input {...p} type="password" autoComplete="new-password" value={v.mot_de_passe} onChange={(e) => poser({ ...v, mot_de_passe: e.target.value })} />}</Champ></div>
        <label className="coche"><input type="checkbox" checked={v.admin_technique} disabled={v.automate} onChange={(e) => poser({ ...v, admin_technique: e.target.checked })} />Administrateur technique du poste</label>
        <label className="coche"><input type="checkbox" checked={v.automate} onChange={(e) => poser({ ...v, automate: e.target.checked, admin_technique: e.target.checked ? false : v.admin_technique })} /><span>Ce compte est utilisé par une IA<span className="aide">{EFFET_IA}</span></span></label>
        {creer.error && <VueErreur erreur={creer.error} />}<Bouton type="submit" disabled={!v.login.trim() || v.mot_de_passe.length < 12} enCours={creer.isPending}>Créer le compte</Bouton></form>}
    </section>
  )
}

const NOMS: Record<string, string> = { simule: 'Simulation', local: 'Modèle local', anthropic: 'Anthropic', claude_code: 'Claude, avec votre abonnement' }
function Fournisseurs() {
  const q = useLire('GET /fournisseurs', {})
  return <section><h2>Modèles d'IA</h2><p className="secondaire">Aucune clé ne se saisit ici : elle se place dans l'environnement du serveur. Sans modèle, tout le travail manuel et tous les calculs restent disponibles.</p><Lecture q={q}>{(fs) => <div className="fournisseurs">{fs.map((f) => <LigneFournisseur key={f.nom} f={f} />)}</div>}</Lecture></section>
}
function LigneFournisseur({ f }: { f: Fournisseur }) {
  const { profil } = useSession()
  const annoncer = useAnnoncer()
  const r = f.reglages as { adresse?: string; modele?: string; actif?: boolean }
  const [v, poser] = useState({ adresse: r.adresse ?? '', modele: r.modele ?? '', actif: r.actif ?? false })
  const regler = useEcrire(null, (x: typeof v) => appeler('PUT /fournisseurs/{nom}', { chemin: { nom: f.nom }, corps: { actif: x.actif, modele: x.modele || null, ...(f.nom === 'local' ? { adresse: x.adresse || null } : {}) } }), () => annoncer(`${NOMS[f.nom] ?? f.nom} enregistré.`))
  const verifier = useEcrire(null, (_: null) => appeler('POST /fournisseurs/{nom}/verification', { chemin: { nom: f.nom } }))
  return (
    <div className="fournisseur"><header><h3>{NOMS[f.nom] ?? f.nom}</h3><Etat etat={f.disponible ? 'verifie' : 'absent'} texte={f.disponible ? 'Disponible' : 'Non disponible'} ton={f.disponible ? 'controle' : 'neutre'} />{f.distant && <Etat etat="distant" texte="Envoi distant" ton="revoir" />}</header>
      {f.nom === 'claude_code' && <p className="secondaire">L'application lance Claude Code, installé sur ce poste, avec votre abonnement. Un Claude neuf par agent. Ce qu'il lit part chez Anthropic, après votre accord.</p>}{f.motif && <p className="secondaire">{f.motif}</p>}{f.distant && f.nom !== 'claude_code' && !f.tarif_connu && <p className="secondaire">Tarif non saisi : seuls les plafonds d'appels et de jetons protègent.</p>}
      {profil.admin_technique && !f.simulation && <form onSubmit={(e) => { e.preventDefault(); regler.mutate(v) }}><div className="grille-champs">{f.nom === 'local' && <Champ titre="Adresse sur ce poste">{(p) => <input {...p} placeholder="http://127.0.0.1:8080/v1" value={v.adresse} onChange={(e) => poser({ ...v, adresse: e.target.value })} />}</Champ>}{f.nom !== 'claude_code' && <Champ titre="Modèle">{(p) => <input {...p} value={v.modele} onChange={(e) => poser({ ...v, modele: e.target.value })} />}</Champ>}</div><label className="coche"><input type="checkbox" checked={v.actif} onChange={(e) => poser({ ...v, actif: e.target.checked })} />Actif</label>{regler.error && <VueErreur erreur={regler.error} />}<div className="actions gauche"><Bouton type="submit" enCours={regler.isPending}>Enregistrer</Bouton><Bouton enCours={verifier.isPending} onClick={() => verifier.mutate(null)}>Vérifier la liaison</Bouton></div></form>}
      {verifier.data && <p className={verifier.data.joignable ? 'ton-texte-controle' : 'ton-texte-ecart'}>{verifier.data.joignable ? `Joignable${verifier.data.modele_present === false ? ', mais le modèle demandé est absent' : ''}.` : `Injoignable. ${verifier.data.motif ?? ''}`}</p>}{verifier.error && <VueErreur erreur={verifier.error} />}
    </div>
  )
}

function Capacites() {
  const q = useLire('GET /capacites', {})
  return <section><h2>Capacité de calcul</h2><Lecture q={q}>{(c) => <FormCapacites key={JSON.stringify(c)} c={c} />}</Lecture></section>
}
function FormCapacites({ c }: { c: Plafonds }) {
  const { profil } = useSession()
  const annoncer = useAnnoncer()
  const [v, poser] = useState({ serveur: c.serveur, dossier: c.dossier, utilisateur: c.utilisateur, ...Object.fromEntries(Object.entries(c.categorie).map(([k, n]) => [`c:${k}`, n])) } as Record<string, number>)
  const e = useEcrire(null, (x: typeof v) => appeler('PUT /capacites', { corps: { serveur: x.serveur, dossier: x.dossier, utilisateur: x.utilisateur, categorie: Object.fromEntries(Object.entries(x).filter(([k]) => k.startsWith('c:')).map(([k, n]) => [k.slice(2), n])), fournisseur: c.fournisseur } }), () => annoncer('Plafonds enregistrés.'))
  const noms: Record<string, string> = { serveur: 'Tout le poste', dossier: 'Par dossier', utilisateur: 'Par personne', 'c:inference': 'Lectures par un modèle', 'c:cpu': 'Calculs', 'c:extraction': 'Lectures de fichiers' }
  return <form onSubmit={(x) => { x.preventDefault(); e.mutate(v) }}><p className="secondaire">Tâches simultanées au plus. {c.actives ?? 0} en cours maintenant.</p><div className="grille-champs">{Object.keys(v).map((k) => <Champ key={k} titre={noms[k] ?? k}>{(p) => <input {...p} type="number" min={1} max={64} disabled={!profil.admin_technique} value={v[k]} onChange={(x) => poser({ ...v, [k]: Number(x.target.value) })} />}</Champ>)}</div>{e.error && <VueErreur erreur={e.error} />}{profil.admin_technique && <Bouton type="submit" enCours={e.isPending}>Enregistrer les plafonds</Bouton>}</form>
}

/** Une archive se contrôle d'abord sans rien écrire, puis se restaure dans un dossier neuf. */
function Restauration() {
  const annoncer = useAnnoncer()
  const [f, choisir] = useState<File | null>(null)
  const corps = (x: File) => { const d = new FormData(); d.append('archive', x); return d }
  const c = useEcrire<File, ControleArchive>(null, (x) => appeler('POST /restaurations/controle', { corps: corps(x) }))
  const r = useEcrire(null, (x: File) => appeler('POST /restaurations', { corps: corps(x) }), (x) => annoncer(x.complete ? 'Dossier restauré, complet.' : 'Dossier restauré, incomplet : lisez le bilan.', x.complete ? 'controle' : 'ecart'))
  return (
    <section><h2>Restaurer une archive de dossier</h2><p className="secondaire">L'archive vient de M52. Elle se restaure toujours dans un dossier neuf, jamais par-dessus un dossier existant.</p>
      <label className="bouton">Choisir une archive<input type="file" className="hors-ecran" accept=".zip" onChange={(e) => { const x = e.target.files?.[0]; if (x) { choisir(x); r.reset(); c.mutate(x) } e.target.value = '' }} /></label>
      {c.isPending && <p className="chargement"><span className="tourne" />Contrôle de l'archive</p>}{c.error && <VueErreur erreur={c.error} />}
      {c.data && f && <div className="bloc"><p><strong>{c.data.code}</strong>, révision {c.data.revision}, {afficherDate(c.data.cree_le)}</p><Donnees d={Object.fromEntries(Object.entries(c.data).filter(([k]) => !['code', 'revision', 'cree_le'].includes(k)))} /><Bouton className="principal" enCours={r.isPending} onClick={() => r.mutate(f)}>Restaurer dans un dossier neuf</Bouton></div>}
      {r.error && <VueErreur erreur={r.error} />}{r.data && <div className="bloc"><Donnees d={Object.fromEntries(Object.entries(r.data).filter(([k]) => k !== 'dossier'))} /><Link className="bouton" to={`/d/${r.data.dossier}`}>Ouvrir le dossier restauré</Link></div>}
    </section>
  )
}
