import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { appeler, executerOperation } from '../api/client'
import type { Objet, Reserve, ResultatOperation, VueModule } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { Modale } from '../composants/Modale'
import { libelle } from '../lib/libelles'
import { pluriel } from '../lib/texte'
import { FichesModules, PageTitre } from './commun'

const ETATS = ['brouillon', 'gele', 'en_attente', 'realise', 'inexploitable']
export function Pistes() {
  const { case_, lien } = useDossier()
  const [params, changer] = useSearchParams()
  const vue = params.get('vue') ?? 'tests', etat = params.get('etat') ?? ''
  const q = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: ['T'], limite: 500 } })
  const b = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const m39 = useLire('GET /cases/{case}/modules/{module}', { chemin: { case: case_, module: 'M39' } })
  return (
    <div className="page">
      <PageTitre titre="Tests et prédictions">Écrire ce que l'on attend avant de regarder. Geler, puis seulement ensuite révéler : ce sont deux décisions séparées.</PageTitre>
      <Onglets nom="Pistes" actif={vue} choisir={(v) => changer(v === 'tests' ? {} : { vue: v }, { replace: true })} onglets={[{ cle: 'tests', titre: 'Tests et prédictions', compte: q.data?.total }, { cle: 'priorites', titre: 'Priorités et demandes' }]} />
      {vue === 'priorites' ? <FichesModules cle="pistes" modules={['M45', 'M46', 'M47', 'M48']} vide="M45 retient trois vérifications au plus. M46 à M48 préparent des brouillons : rien ne part d'ici." /> : (
        <Lecture q={q} quoi="Lecture des tests">{(d) => <Lecture q={b}>{(bib) => {
          const ts = d.elements.filter((t) => !etat || t.etat === etat)
          return (
            <>
              {bib.reserves.length > 0 && <Reserves rs={bib.reserves} ts={d.elements} />}
              <div className="barre-filtres"><label>État <select value={etat} onChange={(e) => changer(e.target.value ? { etat: e.target.value } : {}, { replace: true })}><option value="">Tous</option>{ETATS.map((e) => <option key={e} value={e}>{libelle(e)}</option>)}</select></label><span className="secondaire" role="status">{pluriel(ts.length, 'test')}</span></div>
              {!d.total ? <Vide titre="Aucune prédiction écrite" action={<Link className="bouton" to={lien('/methode/M39?fiche=nouvelle')}>Écrire une prédiction avec M39</Link>}>Une question, le critère de lecture, puis trois issues décidées d'avance : favorable, défavorable, inexploitable.</Vide>
                : !ts.length ? <p className="absent">Aucun test dans cet état.</p> : <ul className="tests">{ts.map((t) => <Test key={t.code} t={t} m39={m39.data} />)}</ul>}
            </>)
        }}</Lecture>}</Lecture>)}
    </div>
  )
}

const DECIDE = 'Seul un responsable du dossier peut prendre cette décision.'
function Test({ t, m39 }: { t: Objet; m39?: VueModule }) {
  const { case_, peut, lien } = useDossier()
  const annoncer = useAnnoncer()
  const [ouvert, ouvrir] = useState(false)
  const [connu, declarer] = useState(false)
  const [resultat, consigner] = useState(false)
  const d = t.donnees as Record<string, string | null> & { hypotheses: string[] }
  const fiche = m39?.fiches.find((f) => f.sections['3']?.sortie.test === t.code)
  // Le gel passe par la fiche M39 quand elle existe : la déclaration de connaissance y est conservée.
  const geler = useEcrire(case_, async (v: { connu: boolean }, cle) => {
    if (fiche && !fiche.sections['4']) { const r = await executerOperation<ResultatOperation>(case_, 'M39.4', { donnees: { resultat_deja_connu: v.connu, lecteurs_exposes: [] }, artefact: fiche.code }, cle); return String(r.sections['4'].sortie.qualification) }
    return (await appeler('POST /cases/{case}/tests/{test}/freeze', { chemin: { case: case_, test: t.code }, corps: { rev_base: t.rev_courante }, cle })).qualification
  }, (q) => { ouvrir(false); annoncer(`${t.code} gelé, prédiction ${libelle(q).toLowerCase()}.`, q === 'retrospective' ? 'revoir' : 'controle') })
  return (
    <li className="test">
      <header><Ref r={t.code} /><strong>{d.question}</strong><Etat etat={t.etat} /><EtiquetteIA ia={t.ia} />{t.a_reexaminer && <Etat etat="a_reexaminer" />}<Etat etat={d.qualification ?? ''} ton={d.qualification === 'retrospective' ? 'revoir' : 'info'} /></header>
      <p className="secondaire">Hypothèses : {d.hypotheses.map((h) => <Ref key={h} r={h} />)} {d.support_vise && <>Support visé : {d.support_vise}. </>}{d.reserve && <>Pièce réservée <code>{d.reserve}</code>.</>}</p>
      <p><strong>Critère de lecture.</strong> <Texte t={d.critere_lecture ?? ''} /></p>
      <div className="issues">{([['si_favorable', 'Si favorable'], ['si_defavorable', 'Si défavorable'], ['si_inexploitable', 'Si inexploitable']] as const).map(([k, n]) => <div key={k}><h4>{n}</h4><p><Texte t={d[k] ?? ''} /></p></div>)}</div>
      {d.retour && <p><strong>Retour.</strong> <Texte t={d.retour} /></p>}
      <div className="actions gauche">
        {t.etat === 'brouillon' && <button type="button" className="principal" disabled={!peut('decider')} title={peut('decider') ? undefined : DECIDE} onClick={() => { geler.reset(); ouvrir(true) }}>Geler la prédiction</button>}
        {t.etat === 'gele' && <button type="button" disabled={!peut('decider')} title={peut('decider') ? undefined : DECIDE} onClick={() => consigner(true)}>Consigner le résultat</button>}
        {fiche && <Link className="bouton" to={lien(`/methode/M39?fiche=${fiche.code}`)}>Ouvrir {fiche.code}</Link>}
      </div>
      {ouvert && (
        <Confirmation titre={`Geler ${t.code}`} action="Geler" coche="J'ai relu les trois issues. Après le gel, toute modification sera marquée rétrospective." fermer={() => ouvrir(false)} confirmer={() => geler.mutate({ connu })} enCours={geler.isPending} erreur={geler.error}>
          <div className="issues">{(['si_favorable', 'si_defavorable', 'si_inexploitable'] as const).map((k) => <div key={k}><h4>{libelle(k)}</h4><p>{d[k]}</p></div>)}</div>
          {fiche && !fiche.sections['4'] && <label className="coche"><input type="checkbox" checked={connu} onChange={(e) => declarer(e.target.checked)} /><span>Je connais déjà le résultat ou la pièce<span className="aide">La prédiction sera alors enregistrée comme rétrospective.</span></span></label>}
          <p className="secondaire">Geler ne révèle aucune pièce. La révélation est un second geste, distinct.</p>
        </Confirmation>)}
      {resultat && <Resultat t={t} fermer={() => consigner(false)} />}
    </li>
  )
}

/** L'issue s'ajoute à la prédiction gelée : ce qui avait été écrit avant ne bouge pas. */
function Resultat({ t, fermer }: { t: Objet; fermer: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const [issue, choisir] = useState('')
  const [retour, ecrire] = useState('')
  const e = useEcrire(case_, (v: { issue: string; retour: string }, cle) => appeler('POST /cases/{case}/tests/{test}/resultat', { chemin: { case: case_, test: t.code }, corps: { issue: v.issue as 'favorable', retour: v.retour, rev_base: t.rev_courante }, cle }), () => { annoncer(`Résultat de ${t.code} consigné.`); fermer() })
  return (
    <Modale titre={`Résultat de ${t.code}`} fermer={fermer}><form onSubmit={(x) => { x.preventDefault(); e.mutate({ issue, retour: retour.trim() }) }}>
      <p>{String(t.donnees.question)}</p><p className="secondaire">Critère écrit d'avance : {String(t.donnees.critere_lecture)}</p>
      <Champ titre="Issue" requis>{(p) => <select {...p} value={issue} onChange={(x) => choisir(x.target.value)}><option value="">Choisir…</option><option value="favorable">Favorable</option><option value="defavorable">Défavorable</option><option value="inexploitable">Inexploitable</option></select>}</Champ>
      {issue && <p className="secondaire">Décidé d'avance : {String(t.donnees[`si_${issue}`])}</p>}
      <Champ titre="Ce que montre la pièce, avec son repère" requis>{(p) => <textarea {...p} rows={3} value={retour} onChange={(x) => ecrire(x.target.value)} />}</Champ>
      {e.error && <VueErreur erreur={e.error} />}
      <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={!issue || retour.trim().length < 3} enCours={e.isPending}>Consigner</Bouton></footer>
    </form></Modale>
  )
}

function Reserves({ rs, ts }: { rs: Reserve[]; ts: Objet[] }) {
  const { case_, peut, lien } = useDossier()
  const { ouvrir } = usePreuve()
  const annoncer = useAnnoncer()
  const [cible, viser] = useState<Reserve | null>(null)
  const reveler = useEcrire(case_, (r: string, cle) => appeler('POST /cases/{case}/holds/{hold}/release', { chemin: { case: case_, hold: r }, cle }), (r) => { viser(null); annoncer(`${r.reserve} révélée : ${r.source}. ${pluriel(r.impacts.length, 'élément')} à réexaminer.`, 'revoir'); ouvrir(r.source) })
  return (
    <section className="reserves"><h2>Pièces réservées</h2><ul>{rs.map((r) => {
      const t = ts.find((x) => x.code === r.test)
      const pret = r.etat === 'reservee' && t?.etat === 'gele'
      return (
        <li key={r.code}><code>{r.code}</code><Etat etat={r.etat} />
          <span>{r.source ? <>Pièce <Ref r={r.source} />, prédiction <Ref r={r.test!} />. <Link to={lien('/methode/M49?fiche=nouvelle')}>Intégrer la nouveauté avec M49</Link></> : t ? <>Prédiction <Ref r={t.code} />, {libelle(t.etat).toLowerCase()}.</> : 'Aucune prédiction gelée ne vise encore cette pièce. Son contenu reste fermé.'}</span>
          {r.etat === 'reservee' && <button type="button" disabled={!pret || !peut('decider')} title={!peut('decider') ? DECIDE : pret ? undefined : 'Gelez d’abord une prédiction qui vise cette pièce.'} onClick={() => { reveler.reset(); viser(r) }}>Révéler la pièce</button>}
        </li>)
    })}</ul>
      {cible && <Confirmation titre={`Révéler ${cible.code}`} action="Révéler la pièce" coche="Je comprends que cette ouverture ne peut pas être défaite : la pièce aura été vue." fermer={() => viser(null)} confirmer={() => reveler.mutate(cible.code)} enCours={reveler.isPending} erreur={reveler.error}>
        <p><Icone nom="info" /> La prédiction {cible.test} est gelée. La pièce sera lue, indexée et visible par les membres selon ses droits. Ce qui dépend de la prédiction passera à réexaminer.</p></Confirmation>}
    </section>
  )
}
