import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { appeler, executerOperation } from '../api/client'
import type { Fiche, Module, Operation, Reponses, ResultatOperation } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Confirmation, Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Comparatif, Donnees } from '../composants/Donnees'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { Conflit, Relire, Revisions } from '../composants/Volet'
import { Formulaire } from '../formulaire/Formulaire'
import { charger, lireSchema, nettoyer, placerErreurs, verifier, vierge, type Erreurs, type Saisie } from '../formulaire/schema'
import { ecrireMemoire, lireMemoire } from '../lib/memoire'
import { afficherDate } from '../lib/nombres'
import { Blocs } from '../vues/Bloc'
import { PageTitre } from './commun'

export function EcranModule() {
  const { module = '' } = useParams()
  const { case_, lien } = useDossier()
  const methode = useLire(module.startsWith('X') ? 'GET /extensions' : 'GET /methode', {}, { staleTime: Infinity })
  const q = useLire('GET /cases/{case}/modules/{module}', { chemin: { case: case_, module } })
  return (
    <Lecture q={methode}>{(ms) => {
      const m = ms.find((x) => x.id === module)
      if (!m) return <Vide titre={`Module ${module} inconnu`} action={<Link to={lien('/methode')}>Voir les 52 modules</Link>} />
      return <Lecture q={q} quoi={`Ouverture de ${module}`}>{(v) => <FicheModule key={module} m={m} ops={v.operations} fiches={v.fiches} />}</Lecture>
    }}</Lecture>
  )
}

function FicheModule({ m, ops, fiches }: { m: Module; ops: Operation[]; fiches: Fiche[] }) {
  const { peut, lien, case_ } = useDossier()
  const client = useQueryClient()
  // La réponse porte déjà la nouvelle révision : sans elle, une saisie enchaînée partirait de l'ancienne et se croirait en conflit.
  const ranger = (r: ResultatOperation) => client.setQueriesData<{ fiches: Fiche[] }>({ queryKey: ['api', case_, 'GET /cases/{case}/modules/{module}', { case: case_, module: m.id }] }, (v) => v && { ...v, fiches: v.fiches.some((f) => f.code === r.code) ? v.fiches.map((f) => (f.code === r.code ? { ...f, ...r } : f)) : [...v.fiches, r] })
  const [params, naviguer] = useSearchParams()
  const voulue = params.get('fiche')
  const fiche = voulue === 'nouvelle' ? undefined : (fiches.find((f) => f.code === voulue) ?? fiches.at(-1))
  const faites = Object.keys(fiche?.sections ?? {})
  const suivante = m.operations.map((_, i) => String(i + 1)).find((k) => !faites.includes(k) && ops[Number(k) - 1].etat !== 'sans_objet')
  const [onglet, choisir] = useState<'vues' | 'revisions' | 'dependances'>('vues')
  const [ouverte, ouvrir] = useState<string | null>(params.get('op') ?? suivante ?? null)
  const op = params.get('op')
  useEffect(() => { if (op) ouvrir(op) }, [op])
  const [rejeu, rejouer] = useState(false)
  const [face, comparer] = useState('')
  // Variante : une nouvelle fiche part des saisies d'une autre, opération par opération. L'originale ne change pas.
  const modele = fiches.find((f) => f.code === params.get('modele') && f.code !== fiche?.code)
  const aller = (code: string, m = params.get('modele')) => naviguer({ fiche: code, ...(m && code !== m ? { modele: m } : {}) }, { replace: true })
  const autre = fiches.find((f) => f.code === face && f.code !== fiche?.code)
  const indisponibles = m.operations.filter((o) => !o.disponible)
  return (
    <article className="module">
      <PageTitre surtitre={<><Link to={lien('/methode')}>Méthode</Link> › {m.phase ? `Phase ${m.phase}, ${m.nom_phase}` : 'Extension transversale'}</>} titre={`${m.id} · ${m.titre}`}
        actions={fiche && <>{peut('ecrire') && <><button type="button" onClick={() => rejouer(true)}><Icone nom="revoir" taille={13} />Recalculer la fiche</button><button type="button" onClick={() => { aller('nouvelle', fiche.code); ouvrir('1') }}><Icone nom="copie" taille={13} />Copier en variante</button></>}</>} />
      {m.entrees && <details className="consigne-module"><summary>À quoi sert ce module</summary><dl className="fiche-dl"><div><dt>Entrées utiles</dt><dd>{m.entrees}</dd></div><div><dt>Ce qu'il fait</dt><dd>{m.fonction}</dd></div><div><dt>Livrable</dt><dd>{m.livrable}</dd></div><div><dt>Question à se poser</dt><dd>{m.controle_humain}</dd></div></dl></details>}
      {indisponibles.length > 0 && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>{indisponibles.length === m.operations.length ? `${m.id} n'est pas encore disponible dans cette installation : aucune de ses opérations n'a de route sur le serveur.` : `Opérations pas encore disponibles dans cette installation : ${indisponibles.map((o) => o.id).join(', ')}.`} La consigne reste consultable.</span></p>}
      {indisponibles.length < m.operations.length && (
        <nav className="fiches" aria-label="Fiches de ce module">
          {fiches.map((f) => <button type="button" key={f.code} aria-pressed={f.code === fiche?.code} onClick={() => aller(f.code, null)}><strong>{f.code}</strong><span>{f.titre}</span><EtiquetteIA ia={f.ia} />{f.a_reexaminer && <Icone nom="revoir" taille={12} />}</button>)}
          {peut('ecrire') && <button type="button" aria-pressed={!fiche} onClick={() => { aller('nouvelle', null); ouvrir('1') }}><Icone nom="plus" taille={12} />Nouvelle fiche</button>}
        </nav>)}
      {fiche && <Relire code={fiche.code} rev={fiche.rev_courante} ia={fiche.ia} categorie="MOD" />}
      {fiche?.a_reexaminer && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>Fiche à réexaminer. {fiche.motif_reexamen && <Texte t={fiche.motif_reexamen} />}</span></p>}
      {modele && <p className="bandeau ton-info"><Icone nom="copie" /><span>Variante de {modele.code} : ses saisies sont proposées dans chaque opération. Changez ce que vous voulez essayer, {modele.code} reste telle quelle.</span><button type="button" className="lien" onClick={() => aller(fiche?.code ?? 'nouvelle', null)}>Partir de zéro</button></p>}
      <div className={fiche ? 'atelier' : 'atelier seul'}>
        <ol className="operations" aria-label="Opérations">
          {m.operations.map((o, i) => <LigneOperation key={`${fiche?.code ?? 'nouvelle'}${o.id}`} m={m} k={String(i + 1)} op={ops[i]} fiche={fiche} modele={modele} ouverte={ouverte === String(i + 1)}
            basculer={() => ouvrir(ouverte === String(i + 1) ? null : String(i + 1))} apres={(r) => { ranger(r); aller(r.code); const n = m.operations.map((_, j) => String(j + 1)).find((x) => !r.sections[x]); ouvrir(r.etat_operation === 'partielle' ? String(i + 1) : (n ?? null)) }} />)}
        </ol>
        {fiche && (
          <section className="resultats" aria-label={`Résultats de ${fiche.code}`}>
            <p className="secondaire tete-resultats"><strong>{fiche.code}</strong>, révision {fiche.rev}, {afficherDate(fiche.modifie_le)} <EtiquetteIA ia={fiche.ia} /></p>
            <Onglets nom="Contenu de la fiche" actif={onglet} choisir={choisir} onglets={[{ cle: 'vues', titre: 'Résultats' }, { cle: 'dependances', titre: 'Appuis et produits' }, { cle: 'revisions', titre: 'Révisions' }]} />
            {onglet === 'vues' && fiches.length > 1 && <p className="barre-filtres"><label>Comparer avec <select value={autre ? face : ''} onChange={(e) => comparer(e.target.value)}><option value="">aucune autre fiche</option>{fiches.filter((f) => f.code !== fiche.code).map((f) => <option key={f.code} value={f.code}>{f.code} · {f.titre}</option>)}</select></label></p>}
            {onglet === 'vues' && autre && <section className="bloc"><h3>{fiche.code} face à {autre.code}</h3><Comparatif a={sorties(autre)} b={sorties(fiche)} titreA={autre.code} titreB={fiche.code} /><details><summary>Vues de {autre.code}</summary><Blocs blocs={autre.vues} /></details></section>}
            {onglet === 'vues' && (fiche.vues.length ? <Blocs blocs={fiche.vues} /> : <Vide titre="Pas encore de vue">Les vues apparaissent avec les premiers résultats de la fiche.</Vide>)}
            {onglet === 'dependances' && <Appuis fiche={fiche} />}
            {onglet === 'revisions' && <Revisions code={fiche.code} />}
          </section>)}
      </div>
      {rejeu && fiche && <Recalcul fiche={fiche} fermer={() => rejouer(false)} />}
    </article>
  )
}

const sorties = (f: Fiche) => ({ sections: Object.fromEntries(Object.entries(f.sections).map(([k, s]) => [k, s.sortie])) })

function Appuis({ fiche }: { fiche: Fiche }) {
  const s = Object.entries(fiche.sections)
  return <dl className="fiche-dl">{s.map(([k, x]) => <div key={k}><dt>{fiche.module}.{k}</dt><dd>
    <p>S'appuie sur : {x.deps.filter(([, n]) => n !== 'perimetre').length ? <span className="suite-refs">{[...new Set(x.deps.filter(([, n]) => n !== 'perimetre').map(([r]) => r))].map((r) => <Ref key={r} r={r} />)}</span> : 'aucune pièce ni objet'}</p>
    {x.deps.some(([, n]) => n === 'perimetre') && <p className="secondaire">Dépend aussi du périmètre de recherche : {new Set(x.deps.filter(([, n]) => n === 'perimetre').map(([r]) => r)).size} élément(s) parcouru(s).</p>}
    {x.crees.length > 0 && <p>A produit : <span className="suite-refs">{x.crees.map((r) => <Ref key={r} r={r} />)}</span></p>}
    {x.calculs.length > 0 && <p>Calculs : <span className="suite-refs">{x.calculs.map((r) => <Ref key={r} r={r} />)}</span></p>}</dd></div>)}</dl>
}

function LigneOperation({ m, k, op, fiche, modele, ouverte, basculer, apres }: { m: Module; k: string; op: Operation; fiche?: Fiche; modele?: Fiche; ouverte: boolean; basculer: () => void; apres: (r: ResultatOperation) => void }) {
  const def = m.operations[Number(k) - 1], section = fiche?.sections[k]
  const { peut, case_ } = useDossier()
  const autorise = peut((def.droit ?? 'ecrire') as 'ecrire')
  const [corrige, corriger] = useState(false)
  const [horsObjet, ecarter] = useState(false)
  const ref = useRef<HTMLLIElement>(null)
  const annoncer = useAnnoncer()
  const so = useEcrire(case_, (motif: string) => appeler('POST /cases/{case}/operations/{op}/sans-objet', { chemin: { case: case_, op: def.id }, corps: { motif } }), () => { ecarter(false); annoncer(`${def.id} déclarée sans objet.`, 'info') })
  // Sans fiche, seul l'état global de l'opération dans le dossier a un sens.
  const perimee = section ? fiche!.perimees?.[k] : undefined
  const etat = section ? (perimee || (fiche!.a_reexaminer && op.etat === 'a_reexaminer') ? 'a_reexaminer' : section.etat) : fiche ? (op.etat === 'en_attente' || op.etat === 'sans_objet' ? op.etat : 'a_traiter') : op.etat
  const motif = perimee ? `${perimee} a changé depuis ce résultat : refaites cette opération.` : section?.motif || (etat === op.etat ? op.motif : '')
  useEffect(() => { if (ouverte && !section) ref.current?.scrollIntoView({ block: 'nearest' }) }, [ouverte, section])
  return (
    <li ref={ref} className={`operation ${ouverte ? 'ouverte' : ''}`} id={`op-${k}`}>
      <button type="button" className="tete-operation" aria-expanded={ouverte} onClick={basculer}>
        <span className="num">{def.id}</span><span className="consigne">{def.consigne}</span>{def.disponible ? <span className="suite"><Etat etat={etat} />{etat === 'sans_objet' && <EtiquetteIA ia={op.ia} />}</span> : <Etat etat="indisponible" texte="Non disponible" />}
      </button>
      {motif && <p className="motif"><Texte t={motif} /></p>}
      {ouverte && (
        <div className="corps-operation">
          <p className="consigne-entiere">{def.consigne}</p>
          {!def.disponible ? <p className="absent">{def.id} n'a pas encore de route sur le serveur. Aucune saisie n'est possible pour l'instant.</p> : (
            <>
              {section && section.alertes.length > 0 && <ul className="alertes">{section.alertes.map((a, i) => <li key={i}><Icone nom="revoir" taille={13} /><span><Texte t={a} /></span></li>)}</ul>}
              {section && !corrige && (
                <>
                  <details className="detail-section" open={!fiche!.vues.length}><summary>Valeurs enregistrées</summary><Donnees d={section.sortie} /></details>
                  {section.crees.length > 0 && <p>A créé : <span className="suite-refs">{section.crees.map((r) => <Ref key={r} r={r} />)}</span></p>}
                  {autorise && <div className="actions gauche"><button type="button" onClick={() => corriger(true)}>Corriger la saisie</button></div>}
                </>)}
              {(!section || corrige) && (autorise
                ? <Saisir def={def} k={k} fiche={fiche} modele={modele} annuler={section ? () => corriger(false) : undefined} apres={(r) => { corriger(false); apres(r) }} sansObjet={!section && etat !== 'sans_objet' && peut('ecrire') ? () => ecarter(true) : undefined} />
                : <p className="absent">{def.droit === 'decider' ? 'Cette décision revient à un responsable du dossier.' : def.droit === 'exporter' ? 'Cet export revient à un responsable du dossier.' : 'Votre rôle permet la consultation, pas la saisie.'}</p>)}
            </>)}
        </div>)}
      {horsObjet && <Confirmation titre={`${def.id} sans objet`} action="Déclarer sans objet" motif="Pourquoi cette opération ne s'applique pas à ce dossier" fermer={() => ecarter(false)} confirmer={(x) => so.mutate(x)} enCours={so.isPending} erreur={so.error}><p>{def.consigne}</p></Confirmation>}
    </li>
  )
}

function Saisir({ def, k, fiche, modele, annuler, apres, sansObjet }: { def: Module['operations'][number]; k: string; fiche?: Fiche; modele?: Fiche; annuler?: () => void; apres: (r: ResultatOperation) => void; sansObjet?: () => void }) {
  const { case_ } = useDossier()
  const { passage } = usePreuve()
  const annoncer = useAnnoncer()
  const racine = useMemo(() => lireSchema(def.schema!), [def])
  const section = fiche?.sections[k]
  const cle = `brouillon:${case_}:${def.id}:${fiche?.code ?? 'nouvelle'}:${fiche?.rev ?? 0}:${modele?.code ?? ''}`
  const depart = useMemo<Saisie>(() => {
    if (section) return charger(racine, section.entree)
    if (modele?.sections[k]) return charger(racine, modele.sections[k].entree)
    const v = vierge(racine) as Record<string, Saisie>
    // Le passage retenu dans le lecteur remplit la citation principale d'une nouvelle fiche.
    const c = racine.enfants?.find((e) => e.widget === 'citation' && !e.facultatif && !e.nullable)
    return passage && c && v[c.nom] === '' ? { ...v, [c.nom]: passage.ref } : v
  }, [racine, section, modele?.code]) // eslint-disable-line
  const [v, poser] = useState<Saisie>(() => lireMemoire(cle, depart))
  const [motif, poserMotif] = useState('')
  const [locales, signaler] = useState<Erreurs>({})
  const form = useRef<HTMLFormElement>(null)
  const modifie = JSON.stringify(v) !== JSON.stringify(depart)
  useEffect(() => { const t = setTimeout(() => ecrireMemoire(cle, modifie ? v : undefined), 300); return () => clearTimeout(t) }, [v, modifie, cle])
  const ecrire = useEcrire(case_, (x: { donnees: unknown; rev: number | null; motif: string }, c) => executerOperation<ResultatOperation>(case_, def.id, { donnees: x.donnees, artefact: fiche?.code ?? null, rev_base: x.rev, motif: x.motif }, c), (r) => {
    ecrireMemoire(cle, undefined)
    annoncer(`${def.id} enregistrée dans ${r.code}${r.crees.length ? `, ${r.crees.join(', ')} créé` : ''}${r.etat_operation === 'partielle' ? '. Résultat partiel, voir le motif.' : '.'}`, r.etat_operation === 'partielle' || r.alertes.length ? 'revoir' : 'controle')
    apres(r)
  })
  const serveur = placerErreurs((ecrire.error?.details.champs as never) ?? [], racine, v)
  const montrerPremiere = () => setTimeout(() => form.current?.querySelector<HTMLElement>('.en-erreur input, .en-erreur select, .en-erreur textarea, .en-erreur button')?.focus())
  useEffect(() => { if (ecrire.error && Object.keys(serveur).length) montrerPremiere() }, [ecrire.error]) // eslint-disable-line
  const envoyer = (rev: number | null) => {
    const e = verifier(racine, v)
    signaler(e)
    if (Object.keys(e).length) return montrerPremiere()
    ecrire.mutate({ donnees: nettoyer(racine, v) ?? {}, rev, motif: motif.trim() })
  }
  if (ecrire.error?.code === 'conflit' && ecrire.error.details.courant !== undefined)
    return <Conflit erreur={ecrire.error} enCours={ecrire.isPending} garder={() => { ecrireMemoire(cle, undefined); ecrire.reset(); annuler?.() }} ecraser={envoyer} />
  const vide = racine.genre === 'objet' && !racine.enfants!.length
  return (
    <form ref={form} noValidate onSubmit={(e) => { e.preventDefault(); envoyer(fiche?.rev_courante ?? null) }}>
      <Formulaire racine={racine} valeur={v} changer={(f) => { signaler({}); if (ecrire.error) ecrire.reset(); poser(f) }} erreurs={{ ...serveur, ...locales }} />
      {section && <div className="champ"><label htmlFor={`motif-${def.id}`}>Motif de la correction</label><input id={`motif-${def.id}`} value={motif} onChange={(e) => poserMotif(e.target.value)} placeholder="Facultatif, conservé avec la révision" /></div>}
      {Object.keys(locales).length > 0 && <p className="erreur-champ" role="alert">{Object.keys(locales).length} champ(s) à compléter avant l'envoi.</p>}
      {ecrire.error && (Object.keys(serveur).some((x) => x) ? <p className="bandeau ton-ecart" role="alert"><Icone nom="ecart" /><span>Le serveur a refusé {Object.entries(serveur).length > 1 ? 'plusieurs valeurs' : 'une valeur'}. {Object.values(serveur).join(' ')}</span></p> : <VueErreur erreur={ecrire.error} />)}
      <div className="actions gauche">
        <Bouton type="submit" className="principal" enCours={ecrire.isPending}>{vide ? 'Exécuter' : section ? 'Enregistrer la correction' : 'Enregistrer'} {def.id}</Bouton>
        {annuler && <button type="button" onClick={() => { ecrireMemoire(cle, undefined); annuler() }}>Annuler</button>}
        {modifie && !vide && <button type="button" className="discret" onClick={() => { poser(depart); signaler({}); ecrire.reset() }}>{section ? 'Revenir à la saisie enregistrée' : 'Vider la saisie'}</button>}
        {sansObjet && <button type="button" className="discret" onClick={sansObjet}>Sans objet…</button>}
      </div>
    </form>
  )
}

type Rejoue = Reponses['POST /cases/{case}/fiches/{code}/recalcul']
function Recalcul({ fiche, fermer }: { fiche: Fiche; fermer: () => void }) {
  const { case_ } = useDossier()
  const [r, poser] = useState<Rejoue | null>(null)
  const e = useEcrire(case_, (motif: string, cle) => appeler('POST /cases/{case}/fiches/{code}/recalcul', { chemin: { case: case_, code: fiche.code }, corps: { motif }, cle }), poser)
  if (!r) return <Confirmation titre={`Recalculer ${fiche.code}`} action="Recalculer" motif="Motif du recalcul" fermer={fermer} confirmer={(m) => e.mutate(m)} enCours={e.isPending} erreur={e.error}><p>Les mêmes saisies sont rejouées sur l'état actuel des pièces et des objets. L'ancien résultat reste lisible. Une décision humaine n'est jamais refaite : elle est signalée à revoir.</p></Confirmation>
  return (
    <Modale titre={`Recalcul de ${r.code}`} fermer={fermer} large>
      <p>{r.changees.length ? <>Résultats changés : {r.changees.map((c) => <Ref key={c} r={c} />)}</> : 'Aucun résultat ne change.'} Révision {r.rev_avant} vers {r.rev_apres}.</p>
      {r.a_revoir.length > 0 && <p className="bandeau ton-revoir"><Icone nom="revoir" />Gestes humains à revoir vous-même : {r.a_revoir.join(', ')}.</p>}
      {Object.entries(r.erreurs).map(([k, x]) => <p key={k} className="bandeau ton-ecart"><Icone nom="ecart" /><span>{k} : <Texte t={x} /></span></p>)}
      <Comparatif a={r.avant} b={r.apres} titreA="Avant" titreB="Après" />
      <footer className="actions"><button type="button" className="principal" onClick={fermer}>Fermer</button></footer>
    </Modale>
  )
}
