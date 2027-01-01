import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { adresse, appeler } from '../api/client'
import type { LotRegistre } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Valeur } from '../composants/Donnees'
import { Icone } from '../composants/Icone'
import { BoutonCsv, Tableau } from '../composants/Tableau'
import { categorie, libelle, mentionIA } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { afficherDate, afficherTaille } from '../lib/nombres'
import { pluriel, reduire } from '../lib/texte'
import { FichesModules, PageTitre } from './commun'

export function Journal() {
  const [params, changer] = useSearchParams()
  const vue = params.get('vue') ?? 'decisions'
  return (
    <div className="page">
      <PageTitre titre="Journal et révisions">Qui a décidé quoi, quand et pourquoi. Les versions anciennes restent lisibles, sauf effacement décidé et consigné ici.</PageTitre>
      <Onglets nom="Journal" actif={vue} choisir={(v) => changer(v === 'decisions' ? {} : { vue: v }, { replace: true })} onglets={[{ cle: 'decisions', titre: 'Décisions' }, { cle: 'reexamen', titre: 'À réexaminer' }, { cle: 'ia', titre: 'Écrit par une IA' }, { cle: 'conclusions', titre: 'Conclusions et reprise' }, { cle: 'registre', titre: 'Registre et exports' }]} />
      {vue === 'decisions' && <Decisions />}
      {vue === 'reexamen' && <Reexamen />}
      {vue === 'ia' && <ARelire />}
      {vue === 'conclusions' && <FichesModules cle="bilan" modules={['M49', 'M50', 'M51', 'M52']} vide="M51 écrit trois conclusions séparées : ce qui est établi, ce qui reste possible, ce que l'on ne sait pas. M52 prépare la reprise." />}
      {vue === 'registre' && <><Exports /><Registre /></>}
    </div>
  )
}

function Decisions() {
  const { case_ } = useDossier()
  const [n, paginer] = useState(0)
  const [q, chercher] = useMemoire(`journal-q:${case_}`, '')
  const js = useLire('GET /cases/{case}/revisions', { chemin: { case: case_ }, requete: { depuis: n, limite: 100 } }, { placeholderData: (a) => a })
  return (
    <Lecture q={js} quoi="Lecture du journal">{(r) => {
      const m = reduire(q), vus = r.decisions.filter((j) => !m || reduire([j.code, j.objet, j.motif, j.auteur, j.consequences].join(' ')).includes(m))
      const court = (v: unknown) => (v === null || v === undefined ? null : typeof v === 'string' ? libelle(v) : <Valeur v={v} />)
      return (
        <>
          <div className="barre-filtres"><input type="search" value={q} onChange={(e) => chercher(e.target.value)} placeholder="Objet, motif, auteur" aria-label="Filtrer le journal" /><span className="secondaire" role="status">{pluriel(r.total, 'décision')}, dossier en révision {r.revision}</span><BoutonCsv nom="journal" colonnes={['Code', 'Date', 'Révision', 'Objet', 'Avant', 'Après', 'Motif', 'Conséquences', 'Auteur', 'Origine']} lignes={vus.map((j) => [j.code, j.le, j.case_revision, j.objet, JSON.stringify(j.avant), JSON.stringify(j.apres), j.motif, j.consequences, j.auteur, mentionIA(j.ia)])} /></div>
          <div className="defile" tabIndex={0} role="region" aria-label="Décisions"><table className="journal"><thead><tr><th scope="col">Décision</th><th scope="col">Objet</th><th scope="col">Changement</th><th scope="col">Motif</th><th scope="col">Par</th></tr></thead>
            <tbody>{vus.map((j) => <tr key={j.code}><td><Ref r={j.code} /><span className="secondaire">rév. {j.case_revision}</span></td><td><Ref r={j.objet} /></td><td className="changement">{j.avant !== null && JSON.stringify(j.avant) === JSON.stringify(j.apres) ? <>Mis à jour<span className="secondaire">état inchangé : {court(j.apres)}</span></> : <>{court(j.avant) !== null && <>{court(j.avant)} <span aria-label="devient">→</span> </>}{court(j.apres)}</>}</td><td><Texte t={j.motif} />{j.consequences && <span className="secondaire"><Texte t={j.consequences} /></span>}</td><td>{j.auteur} <EtiquetteIA ia={j.ia} /><span className="secondaire">{afficherDate(j.le)}</span></td></tr>)}</tbody></table></div>
          {r.total > 100 && <p className="suite"><button type="button" disabled={n === 0} onClick={() => paginer(Math.max(0, n - 100))}>Plus récentes</button><span className="secondaire">{n + 1} à {Math.min(r.total, n + 100)}</span><button type="button" disabled={n + 100 >= r.total} onClick={() => paginer(n + 100)}>Plus anciennes</button></p>}
        </>)
    }}</Lecture>
  )
}

function Reexamen() {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/impacts', { chemin: { case: case_ } })
  return <Lecture q={q} quoi="Recherche des éléments touchés">{({ elements: e }) => e.length === 0 ? <Vide titre="Rien à réexaminer">Quand une pièce ou un élément change, tout ce qui en dépend est marqué ici avec le motif. L'ancienne version reste lisible.</Vide>
    : <Tableau titre="À réexaminer" colonnes={['Élément', 'Type', 'Titre', 'État actuel', 'Motif']} lignes={e.map((x) => [{ ref: x.code }, categorie(x.categorie), [x.titre, mentionIA(x.ia)].filter(Boolean).join(', ') || null, { etat: x.etat, texte: libelle(x.etat) }, x.motif])} />}</Lecture>
}

/** Ce qu'une IA a écrit et que personne n'a encore relu. Le clic ouvre l'élément, où la relecture se déclare. */
function ARelire() {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { ia: 'non_relu', limite: 500 } })
  return <Lecture q={q} quoi="Recherche de ce qui reste à relire">{(d) => d.total === 0 ? <Vide titre="Rien à relire">Ce qu'écrit un compte utilisé par une IA apparaît ici jusqu'à ce qu'une personne l'ait relu.</Vide>
    : <><p className="secondaire">{pluriel(d.total, 'élément')} à relire. Ouvrez-en un, lisez-le, puis choisissez « J'ai relu ».{d.total > 500 && ' Les 500 premiers sont affichés.'}</p><Tableau titre="Écrit par une IA, non relu" colonnes={['Élément', 'Type', 'Titre', 'État', 'Origine', 'Modifié']} lignes={d.elements.map((x) => [{ ref: x.code }, categorie(x.categorie), x.titre || null, { etat: x.etat, texte: libelle(x.etat) }, mentionIA(x.ia), afficherDate(x.modifie_le)])} /></>}</Lecture>
}

const GENRES = [['rapport', 'pdf', 'Rapport interne, PDF'], ['rapport', 'md', 'Rapport interne, texte Markdown'], ['registre', 'pdf', 'Registre Excel à dix onglets'], ['tables', 'pdf', 'Tables ouvertes, CSV'], ['json', 'pdf', 'Contenu exhaustif, JSON']] as const
function Exports() {
  const { case_, peut } = useDossier()
  const annoncer = useAnnoncer()
  const q = useLire('GET /cases/{case}/exports', { chemin: { case: case_ } }, { enabled: peut('exporter') })
  const e = useEcrire(case_, (v: { genre: (typeof GENRES)[number][0]; format: 'pdf' | 'md' }, cle) => appeler('POST /cases/{case}/exports', { chemin: { case: case_ }, corps: v, cle }), (r) => annoncer(`${r.code} prêt à télécharger.`))
  if (!peut('exporter')) return <section><h2>Exports</h2><p className="absent">Seul un responsable du dossier peut exporter.</p></section>
  return (
    <section><h2>Exports</h2>
      <p className="secondaire">Ces fichiers sont internes et contiennent des extraits de pièces. La synthèse expurgée, à relire avant diffusion, passe par M52.3.</p>
      <div className="actions gauche">{GENRES.map(([genre, format, t]) => <Bouton key={t} enCours={e.isPending && e.variables.genre === genre && e.variables.format === format} onClick={() => e.mutate({ genre, format })}><Icone nom="export" taille={13} />{t}</Bouton>)}</div>
      {e.error && <VueErreur erreur={e.error} />}
      <Lecture q={q}>{(l) => l.length === 0 ? <p className="absent">Aucun export conservé.</p> : (
        <table><thead><tr><th scope="col">Code</th><th scope="col">Contenu</th><th scope="col">État</th><th scope="col">Révision du dossier</th><th scope="col">Taille</th><th scope="col">Date</th><th scope="col"><span className="hors-ecran">Télécharger</span></th></tr></thead>
          <tbody>{[...l].reverse().map((x) => <tr key={x.code}><td><code>{x.code}</code></td><td>{libelle(String(x.donnees.genre))}{(x.donnees.non_representes as string[] | undefined)?.length ? <span className="secondaire">Non représentés dans ce format : {(x.donnees.non_representes as string[]).join(', ')}</span> : null}</td><td><Etat etat={x.etat} />{x.a_reexaminer && <Etat etat="contestee" texte="Périmé" />}</td><td>{String(x.donnees.revision_dossier)}</td><td>{afficherTaille(x.donnees.taille as number)}</td><td>{afficherDate(x.modifie_le)}</td>
            <td>{x.a_reexaminer ? <span className="absent">le dossier a changé</span> : <a className="bouton" href={adresse('/cases/{case}/exports/{code}/fichier', { case: case_, code: x.code })} download>Télécharger</a>}</td></tr>)}</tbody></table>)}</Lecture>
    </section>
  )
}

/** Registre historique : aperçu ligne par ligne, puis intégration explicite des seules lignes valides. */
function Registre() {
  const { case_, peut } = useDossier()
  const annoncer = useAnnoncer()
  const [lot, montrer] = useState<LotRegistre | null>(null)
  const lire = useEcrire(case_, (f: File) => { const d = new FormData(); d.append('fichier', f); d.append('correspondance', '{}'); return appeler('POST /cases/{case}/registre/apercu', { chemin: { case: case_ }, corps: d }) }, montrer)
  const integrer = useEcrire(case_, (c: string) => appeler('POST /cases/{case}/registre/{lot}/integrer', { chemin: { case: case_, lot: c } }), (r) => { const n = (r.crees as string[] | undefined)?.length; annoncer(`Registre intégré${n === undefined ? '' : `, ${pluriel(n, 'élément créé', 'éléments créés')}`}.`); montrer(null) })
  if (!peut('ecrire')) return null
  return (
    <section><h2>Reprendre un registre Excel ou CSV</h2>
      <p className="secondaire">Les dix onglets du modèle : Accueil, Sources, Assertions, Chronologie, Écarts, Hypothèses, Confrontation, Tests, Fenêtres, Journal. Rien n'entre au dossier avant votre confirmation.</p>
      <label className="bouton">Choisir un registre<input type="file" className="hors-ecran" accept=".xlsx,.csv,.tsv" onChange={(e) => { const f = e.target.files?.[0]; if (f) lire.mutate(f); e.target.value = '' }} /></label>
      {lire.isPending && <p className="chargement"><span className="tourne" />Lecture du registre</p>}{lire.error && <VueErreur erreur={lire.error} />}
      {lot && (
        <div className="apercu-registre">
          <p className="suite">{Object.entries(lot.nombres).filter(([, n]) => n).map(([k, n]) => <Etat key={k} etat={k} texte={`${n} ${libelle(k).toLowerCase()}`} ton={k === 'valide' ? 'controle' : k === 'deja_present' ? 'neutre' : 'ecart'} />)}</p>
          {Object.entries(lot.colonnes_absentes).map(([o, c]) => <p key={o} className="bandeau ton-revoir"><Icone nom="revoir" />{o} : colonnes non trouvées, {c.join(', ')}.</p>)}
          <Tableau titre="Aperçu du registre" colonnes={['Onglet', 'Ligne', 'Code', 'État', 'Motif', 'Contenu lu']} lignes={lot.lignes.map((l) => [l.onglet, l.ligne, l.code ?? null, { etat: l.etat === 'valide' ? 'verifie' : l.etat, texte: libelle(l.etat) }, l.motifs.join(' ') || null, Object.entries(l.contenu ?? l.brut ?? {}).filter(([k, v]) => k !== 'code' && k !== 'refs' && k !== 'etat' && v !== null && v !== '' && typeof v !== 'object').map(([, v]) => String(v)).join(' · ').slice(0, 180) || null])} />
          {integrer.error && <VueErreur erreur={integrer.error} />}
          <div className="actions gauche"><Bouton className="principal" disabled={!lot.nombres.valide} enCours={integrer.isPending} onClick={() => integrer.mutate(lot.lot)}>Intégrer {pluriel(lot.nombres.valide ?? 0, 'ligne valide', 'lignes valides')}</Bouton><button type="button" onClick={() => montrer(null)}>Ne rien intégrer</button></div>
        </div>)}
    </section>
  )
}
