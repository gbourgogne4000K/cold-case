import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState, type ChangeEvent } from 'react'
import { Link } from 'react-router-dom'
import { appeler, type ErreurApi } from '../api/client'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Lecture, VueErreur } from '../composants/base'
import { useAnnoncer, useSession } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { telecharger } from '../lib/csv'
import { pluriel } from '../lib/texte'
import { decoder, lireFichier, MODELE, type Lu } from './fichier'
import { CONDITIONS, CRITERES, DIFFICULTE, dossiers, NOM_CONDITION, NOM_ROLE, sansHeure, useVoir, type Campagne, type CasSaisi, type Equilibre, type Protocole, type Suivi } from './modele'

export function Preparation({ c }: { c: Campagne }) {
  return <><Regles c={c} /><Personnes c={c} /><Dossiers c={c} /><Depart c={c} /></>
}

function Regles({ c }: { c: Campagne }) {
  const [ouvert, ouvrir] = useState(false), p = c.protocole
  return (
    <section className="etape"><header><h2>1. Les règles</h2><button type="button" onClick={() => ouvrir(true)}>Changer les règles</button></header>
      <p>{p.duree_min} minutes par dossier, les mêmes pour tous. L'IA peut être appelée {p.budget_appels} fois au plus par dossier.</p>
      {ouvert && <FormulaireRegles c={c} fermer={() => ouvrir(false)} />}
    </section>
  )
}

function FormulaireRegles({ c, fermer }: { c: Campagne; fermer: () => void }) {
  const [v, poser] = useState<Protocole>(c.protocole)
  const fixer = <K extends keyof Protocole>(k: K, x: Protocole[K]) => poser((a) => ({ ...a, [k]: x }))
  const e = useEcrire(null, (x: Protocole) => appeler('PUT /evaluations/campagnes/{campagne}/protocole', { chemin: { campagne: c.id }, corps: x }), fermer)
  const nombre = (k: 'duree_min' | 'budget_appels' | 'budget_jetons', titre: string, aide: string, min: number, max: number) => <Champ titre={titre} aide={aide}>{(a) => <input {...a} className="court" type="number" required min={min} max={max} value={v[k]} onChange={(x) => fixer(k, x.target.valueAsNumber)} />}</Champ>
  return (
    <Modale titre="Les règles" fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate(v) }}>
        {nombre('duree_min', 'Temps pour chaque dossier, en minutes', 'Entre 5 et 480. Le même avec et sans Cold Case.', 5, 480)}
        {nombre('budget_appels', "Appels à l'IA permis par dossier", 'Au-delà, la lecture est comptée à part.', 0, 1000)}
        <details><summary>Réglages plus fins : ce que les évaluateurs devront juger</summary>
          {nombre('budget_jetons', "Volume échangé avec l'IA par dossier, en jetons", 'Un jeton vaut à peu près trois quarts de mot.', 0, 10_000_000)}
          <Champ titre="Question posée par l'évaluation">{(a) => <textarea {...a} rows={2} required minLength={10} maxLength={500} value={v.question} onChange={(x) => fixer('question', x.target.value)} />}</Champ>
          {CRITERES.map(([k, t]) => <Champ key={k} titre={t}>{(a) => <textarea {...a} rows={2} required minLength={10} value={v[k]} onChange={(x) => fixer(k, x.target.value)} />}</Champ>)}
        </details>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" enCours={e.isPending}>Enregistrer</Bouton></footer>
      </form>
    </Modale>
  )
}

function Personnes({ c }: { c: Campagne }) {
  const { profil } = useSession()
  const comptes = useLire('GET /utilisateurs', {})
  const [login, choisir] = useState(''), [role, donner] = useState<'lecteur' | 'evaluateur'>('lecteur'), [simule, simuler] = useState(false)
  const ps = c.participants ?? [], pris = new Set(ps.map((p) => p.login)), ia = comptes.data?.find((u) => u.login === login)?.automate ?? false
  const ajouter = useEcrire(null, (v: { login: string; role: 'lecteur' | 'evaluateur'; nature: 'humain' | 'simule' }) => appeler('PUT /evaluations/campagnes/{campagne}/participants', { chemin: { campagne: c.id }, corps: v }), () => choisir(''))
  const retirer = useEcrire(null, (l: string) => appeler('DELETE /evaluations/campagnes/{campagne}/participants/{login}', { chemin: { campagne: c.id, login: l } }))
  const groupe = (r: 'lecteur' | 'evaluateur', titre: string, aide: string) => {
    const gs = ps.filter((p) => p.role === r)
    return <div><h3>{titre} ({gs.length})</h3><p className="secondaire">{aide}</p>{gs.length > 0 && <ul className="personnes">{gs.map((p) => <li key={p.login}><span>{p.nom}{p.nature === 'simule' && <span className="secondaire"> réponses d'exercice</span>}</span><button type="button" className="icone-seule" aria-label={`Retirer ${p.nom}`} onClick={() => retirer.mutate(p.login)}><Icone nom="fermer" taille={12} /></button></li>)}</ul>}</div>
  }
  return (
    <section className="etape"><header><h2>2. Les personnes</h2>{profil.admin_technique && <Link to="/comptes">Créer un compte</Link>}</header>
      <div className="deux">{groupe('lecteur', 'Lecteurs', 'Trois, six ou neuf. Ils cherchent ce qui reste à vérifier.')}{groupe('evaluateur', 'Évaluateurs', 'Deux au moins. Un troisième tranche les désaccords.')}</div>
      <form className="ligne-form" onSubmit={(x) => { x.preventDefault(); if (login) ajouter.mutate({ login, role, nature: role === 'lecteur' && (simule || ia) ? 'simule' : 'humain' }) }}>
        <Champ titre="Compte">{(a) => <select {...a} value={login} onChange={(x) => choisir(x.target.value)}><option value="">Choisir…</option>{(comptes.data ?? []).filter((u) => u.actif && !pris.has(u.login)).map((u) => <option key={u.id} value={u.login}>{u.nom} ({u.login}){u.automate ? ', utilisé par une IA' : ''}</option>)}</select>}</Champ>
        <Champ titre="Rôle">{(a) => <select {...a} value={role} onChange={(x) => donner(x.target.value as 'lecteur')}><option value="lecteur">{NOM_ROLE.lecteur}</option><option value="evaluateur">{NOM_ROLE.evaluateur}</option></select>}</Champ>
        <Bouton type="submit" disabled={!login} enCours={ajouter.isPending}>Ajouter cette personne</Bouton>
        {role === 'lecteur' && <label className="coche plein"><input type="checkbox" checked={simule || ia} disabled={ia} onChange={(x) => simuler(x.target.checked)} /><span>Ce compte donnera des réponses d’exercice ou d’IA<span className="aide">Il ne comptera jamais dans la mesure.</span></span></label>}
      </form>
      {(ajouter.error ?? retirer.error ?? comptes.error) ? <VueErreur erreur={ajouter.error ?? retirer.error ?? comptes.error} /> : null}
    </section>
  )
}

function Dossiers({ c }: { c: Campagne }) {
  const annoncer = useAnnoncer()
  const lots = useVoir<{ lot: 'pilote' | 'reserve'; cas: number }[]>('GET /evaluations/lots'), lot = lots.data?.find((l) => l.lot === c.lot), cas = c.cas ?? []
  const charger = useEcrire(null, (x: 'pilote' | 'reserve') => appeler('POST /evaluations/campagnes/{campagne}/lot', { chemin: { campagne: c.id }, corps: { lot: x } }), (r) => annoncer(`${dossiers((r as unknown as { cas: string[] }).cas.length)} ajoutés.`))
  const propres = <MesDossiers key="propres" c={c} />
  // Un dossier ajouté ne s'enlève plus : on ne propose pas de mêler les exercices à des dossiers neufs.
  const fournis = lot && (c.lot === 'pilote' || cas.length === 0) && (
    <div key="fournis" className="source-cas"><h3>Dossiers d'exercice fournis</h3><p>Leurs solutions sont publiées avec le logiciel : ils servent à s'entraîner, pas à mesurer.</p>
      <Bouton enCours={charger.isPending} onClick={() => charger.mutate(lot.lot)}>Charger les {lot.cas} dossiers d'exercice</Bouton>{charger.error && <VueErreur erreur={charger.error} />}</div>)
  return (
    <section className="etape"><header><h2>3. Les dossiers à lire</h2><span>{cas.length ? dossiers(cas.length) : 'Aucun dossier'}</span></header>
      <p className="secondaire">Trois, six ou neuf. Chacun a des pièces visibles et une solution. Les lecteurs ne voient jamais la solution.</p>
      {cas.length > 0 && <><ul className="cas">{cas.map((x) => <li key={x.code}><strong>{x.code}</strong><span>{x.question}</span><span className="secondaire">{DIFFICULTE[x.difficulte]}, {pluriel(x.pieces, 'pièce')}, arrêté au {sansHeure(x.coupure)}</span></li>)}</ul><p className="secondaire">Un dossier ajouté ne s'enlève plus. En cas d'erreur, créez une autre évaluation.</p></>}
      {c.lot === 'reserve' ? <>{propres}{fournis}</> : <>{fournis}{propres}</>}
    </section>
  )
}

type Sort = { code: string; erreur: ErreurApi | null }
function MesDossiers({ c }: { c: Campagne }) {
  const client = useQueryClient()
  const [lu, lire] = useState<Lu | null>(null), [nom, nommer] = useState(''), [panne, enPanne] = useState('')
  const deja = new Set((c.cas ?? []).map((x) => x.code)), neufs = (lu?.cas ?? []).filter((x) => !deja.has(x.code))
  // Un dossier refusé par le serveur n'empêche pas les autres d'entrer : chacun a sa réponse.
  const envoyer = useMutation<Sort[], ErreurApi, CasSaisi[]>({
    mutationFn: async (cs) => { const r: Sort[] = []; for (const x of cs) r.push({ code: x.code, erreur: await appeler('POST /evaluations/campagnes/{campagne}/cas', { chemin: { campagne: c.id }, corps: x }).then(() => null, (e: ErreurApi) => e) }); return r },
    onSuccess: (r) => { void client.invalidateQueries({ queryKey: ['api', null] }); if (r.every((x) => !x.erreur)) { lire(null); nommer('') } },
  })
  const choisir = async (e: ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    e.target.value = ''
    if (!f) return
    envoyer.reset(); nommer(f.name); enPanne(''); lire(null)
    try { if (f.size > 5_000_000) throw new Error('Ce fichier dépasse 5 Mo. Répartissez vos dossiers en plusieurs fichiers.'); lire(lireFichier(decoder(await f.arrayBuffer()))) } catch (x) { enPanne((x as Error).message) }
  }
  const refus = (envoyer.data ?? []).filter((x) => x.erreur)
  return (
    <div className="source-cas"><h3>Ajouter mes propres dossiers</h3><p>Écrivez-les sur le modèle, avec un éditeur de texte comme le Bloc-notes, puis choisissez votre fichier. Gardez-le hors de tout dossier partagé : il contient les solutions.</p>
      <div className="actions gauche">
        <button type="button" onClick={() => telecharger('modele-dossiers-evaluation.txt', '\ufeff' + MODELE.replace(/\n/g, '\r\n'), 'text/plain;charset=utf-8')}><Icone nom="export" taille={13} />Télécharger le modèle</button>
        <label className="bouton principal">Choisir mon fichier<input type="file" accept=".txt,text/plain" className="hors-ecran" onChange={(e) => void choisir(e)} /></label>
        <Link className="bouton" to={`/evaluations/${c.id}/depuis-dossier`}>Prendre un dossier de Cold Case</Link>
      </div>
      {panne && <p className="bandeau ton-ecart" role="alert"><Icone nom="ecart" /><span>{panne}</span></p>}
      {lu && lu.soucis.length > 0 && <div className="bandeau ton-ecart" role="alert"><Icone nom="ecart" /><div><p><strong>{nom} : {pluriel(lu.soucis.length, 'point')} à corriger.</strong> Rien n'a été ajouté.</p><ul>{lu.soucis.slice(0, 30).map((s, i) => <li key={i}>Ligne {s.ligne} : {s.message}</li>)}</ul>{lu.soucis.length > 30 && <p>Et {lu.soucis.length - 30} autres. Corrigez d'abord ceux-ci.</p>}</div></div>}
      {lu && lu.cas.length > 0 && (
        <div className="apercu-cas"><h4>{nom}</h4>
          <ul>{lu.cas.map((x) => <li key={x.code}><strong>{x.code}</strong> {deja.has(x.code) ? <span className="secondaire">déjà dans l’évaluation, laissé tel quel</span> : <span>{pluriel(x.pieces.filter((p) => !p.reservee).length, 'pièce visible', 'pièces visibles')}, {pluriel(x.pieces.filter((p) => p.reservee).length, 'réservée')}. {x.question}</span>}</li>)}</ul>
          {neufs.length > 0 && !refus.length && <Bouton className="principal" enCours={envoyer.isPending} onClick={() => envoyer.mutate(neufs)}>{neufs.length > 1 ? `Ajouter ces ${neufs.length} dossiers` : 'Ajouter ce dossier'}</Bouton>}
        </div>)}
      {refus.length > 0 && <><p>{pluriel(refus.length, 'dossier refusé', 'dossiers refusés')}. Corrigez votre fichier, puis choisissez-le à nouveau : les autres sont déjà ajoutés. « Marqueur n° 1 » désigne le premier de vos mots à cacher.</p>{refus.map((x) => <VueErreur key={x.code} erreur={x.erreur} />)}</>}
    </div>
  )
}

export function TableauEquilibre({ e }: { e: Equilibre }) {
  const niveaux = [...new Set(Object.values(e.par_condition_et_difficulte).flatMap(Object.keys))].sort()
  return <table><thead><tr><th scope="col">Moyen de travail</th>{niveaux.map((n) => <th key={n} scope="col">{DIFFICULTE[+n]}</th>)}<th scope="col">Total</th></tr></thead><tbody>{CONDITIONS.filter((k) => e.par_condition[k] !== undefined).map((k) => <tr key={k}><th scope="row">{NOM_CONDITION[k]}</th>{niveaux.map((n) => <td key={n}>{e.par_condition_et_difficulte[k][n] ?? 0}</td>)}<td>{e.par_condition[k]}</td></tr>)}</tbody></table>
}

function Depart({ c }: { c: Campagne }) {
  const [ouvert, ouvrir] = useState(false)
  const juges = (c.participants ?? []).filter((p) => p.role === 'evaluateur').length
  const q = useVoir<Suivi>('GET /evaluations/campagnes/{campagne}/affectation', { campagne: c.id })
  const figer = useEcrire(null, () => appeler('POST /evaluations/campagnes/{campagne}/figer', { chemin: { campagne: c.id } }), () => ouvrir(false))
  const metier = q.error && !q.error.horsLigne && q.error.statut === 422
  const manque = [...(metier ? [q.error!.message] : []), ...(juges < 2 ? [`Il faut deux évaluateurs, ${juges === 0 ? 'aucun n’est désigné' : 'un seul est désigné'}.`] : [])]
  return (
    <section className="etape"><header><h2>4. Le départ</h2></header>
      {manque.length > 0 ? <div className="bandeau ton-revoir"><Icone nom="revoir" /><div><p><strong>Il manque des personnes ou des dossiers.</strong></p><ul>{manque.map((m) => <li key={m}>{m}</li>)}</ul></div></div> : (
        <Lecture q={q} quoi="Calcul de la répartition">{(s) => <><p className="bandeau ton-controle"><Icone nom="controle" /><span><strong>La répartition est équilibrée</strong>, pour {s.controle.passages} lectures en tout.</span></p>
          <TableauEquilibre e={s.controle} />
          <p className="secondaire">Chaque lecteur voit chaque dossier une fois. Le tirage au sort décide avec quel moyen de travail. Il est enregistré et pourra se vérifier.</p>
          <Bouton className="principal" onClick={() => ouvrir(true)}>Figer l’évaluation</Bouton></>}</Lecture>)}
      {ouvert && <Confirmation titre="Figer l’évaluation" action="Figer" coche="J’ai relu les règles, les personnes et les dossiers" fermer={() => { figer.reset(); ouvrir(false) }} confirmer={() => figer.mutate(undefined)} enCours={figer.isPending} erreur={figer.error}><p>Les lecteurs pourront commencer. Les règles, les personnes et les dossiers ne changeront plus.</p><p>Ne mettez pas Cold Case à jour avant la fin : les lectures suivantes seraient refusées, faute d'être comparables.</p></Confirmation>}
    </section>
  )
}
