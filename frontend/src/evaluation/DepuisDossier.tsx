import { useQueries } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Dossier, Piece, Unites } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Chargement, Lecture, Vide, VueErreur } from '../composants/base'
import { useAnnoncer } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { PageTitre } from '../ecrans/commun'
import { Choix, ChoixLigne, Page } from './commun'
import { lignesDe } from './fichier'
import { DIFFICULTE, numero, useVoir, type Campagne, type PieceCas } from './modele'

/** Copies faites pour les lecteurs d'une évaluation : elles ne resservent pas. */
const COPIE = /^Dossier [0-9a-f]{10}$/

export function EcranDepuisDossier() {
  const { campagne: id = '' } = useParams()
  const c = useVoir<Campagne>('GET /evaluations/campagnes/{campagne}', { campagne: id }), ds = useLire('GET /cases', {})
  const [choisi, choisir] = useState('')
  return (
    <Page>
      <PageTitre titre="Prendre un dossier de Cold Case" fenetre="Évaluation" surtitre={<Link to={`/evaluations/${id}`}>Retour à l'évaluation</Link>}>Seul le texte des pièces est copié, sans leurs titres ni leurs noms de fichier. Le dossier d'origine ne change pas.</PageTitre>
      <Lecture q={c} quoi="Ouverture de l'évaluation">{(camp) => (
        <Lecture q={ds} quoi="Lecture de vos dossiers">{(tous) => {
          const miens = tous.filter((d) => d.role === 'responsable' && !COPIE.test(d.pseudonyme)), d = miens.find((x) => x.id === choisi)
          return miens.length === 0 ? <Vide titre="Aucun dossier à reprendre">Il faut être responsable du dossier pour s'en servir ici.</Vide> : (
            <><Champ titre="Dossier à reprendre" aide="Les personnes qui y ont déjà accès ne devraient pas être lecteurs.">{(a) => <select {...a} value={choisi} onChange={(x) => choisir(x.target.value)}><option value="">Choisir…</option>{miens.map((x) => <option key={x.id} value={x.id}>{x.pseudonyme}</option>)}</select>}</Champ>
              {d && <Formulaire key={d.id} c={camp} d={d} />}</>)
        }}</Lecture>)}</Lecture>
    </Page>
  )
}

type Usage = '' | 'visible' | 'reservee'
interface Verif { point: string; document: string; preuve: string }
interface Faite { document: string; point: string; ref: string }
/** Texte complet d'une pièce, unité par unité, dans l'ordre où le serveur la copiera. */
async function texteDe(dossier: string, source: string): Promise<string> {
  const r: string[] = []
  for (let depuis: number | null = 0; depuis !== null;) { const p: Unites = await appeler('GET /cases/{case}/sources/{source}/units', { chemin: { case: dossier, source }, requete: { depuis, limite: 500 } }); r.push(...p.unites.map((u) => u.texte)); depuis = p.suite }
  return r.join('\n')
}

function Formulaire({ c, d }: { c: Campagne; d: Dossier }) {
  const annoncer = useAnnoncer(), aller = useNavigate()
  const pieces = useLire('GET /cases/{case}/sources', { chemin: { case: d.id } })
  const codes = (c.cas ?? []).map((x) => x.code), libre = Array.from({ length: 99 }, (_, i) => `CAS-${numero(i + 1)}`).find((x) => !codes.includes(x)) ?? ''
  const [v, poser] = useState({ code: libre, question: d.question, coupure: d.date_arret ?? '', difficulte: 2 as 1 | 2 | 3, resume: '', mots: '', aucune: 'non' as 'oui' | 'non', mediatisee: 'non' as 'oui' | 'non', reference: '', delivree_par: '', perimetre: '', le: '' })
  const fixer = <K extends keyof typeof v>(k: K, x: (typeof v)[K]) => poser((a) => ({ ...a, [k]: x }))
  const [usages, regler] = useState<Record<string, { usage: Usage; le: string }>>({})
  const [verifs, verifier] = useState<Verif[]>([{ point: '', document: '', preuve: '' }]), [faites, faire] = useState<Faite[]>([])
  const de = (p: Piece) => usages[p.code] ?? { usage: '' as Usage, le: /^\d{4}-\d\d-\d\d$/.test(p.date_document ?? '') ? p.date_document! : '' }
  // Changer l'usage d'une pièce renumérote les autres : les passages déjà désignés sont à choisir de nouveau.
  const user = (p: Piece, x: Partial<{ usage: Usage; le: string }>) => { regler((a) => ({ ...a, [p.code]: { ...de(p), ...x } })); if (x.usage !== undefined) { verifier((l) => l.map((y) => ({ ...y, preuve: '' }))); faire((l) => l.map((y) => ({ ...y, ref: '' }))) } }
  const prises = (pieces.data?.sources ?? []).filter((p) => de(p).usage)
  const textes = useQueries({ queries: prises.map((p) => ({ queryKey: ['api', d.id, 'evaluation-texte', p.code, p.transcription_rev], queryFn: () => texteDe(d.id, p.code) })) })
  const numerotees = (usage: Usage): PieceCas[] => prises.flatMap((p, i) => (de(p).usage === usage ? [{ nom: p.titre, lignes: lignesDe(textes[i]?.data ?? '') }] : [])).map((p, i) => ({ ...p, code: usage === 'visible' ? `S${String(i + 1).padStart(3, '0')}` : `R${numero(i + 1)}` }))
  const visibles = numerotees('visible'), reservees = numerotees('reservee'), sans = prises.filter((_, i) => textes[i]?.isSuccess && !lignesDe(textes[i].data ?? '').length)
  const tardives = prises.filter((p) => de(p).usage === 'visible' && de(p).le && v.coupure && de(p).le > v.coupure), nonDatees = prises.filter((p) => de(p).usage === 'visible' && !de(p).le)
  const utiles = v.aucune === 'non' ? verifs : []
  const manque = [
    ...(!visibles.length ? ['Choisissez au moins une pièce visible.'] : []), ...(v.aucune === 'non' && !reservees.length ? ['Choisissez au moins une pièce réservée, qui montre la solution.'] : []),
    ...nonDatees.map((p) => `Donnez la date de « ${p.titre} ».`), ...tardives.map((p) => `« ${p.titre} » arrive après la date de coupure : réservez-la.`), ...sans.map((p) => `« ${p.titre} » n'a pas de texte : elle ne peut pas servir.`),
    ...(!/^[A-Za-z0-9-]{2,20}$/.test(v.code) ? ['Le code prend des lettres sans accent, des chiffres et des tirets.'] : codes.includes(v.code) ? [`Le code ${v.code} est déjà pris.`] : []), ...(v.question.trim().length < 10 ? ['Écrivez la question, en dix caractères au moins.'] : []), ...(!v.coupure ? ['Donnez la date de coupure.'] : []),
    ...(v.resume.trim().length < 10 ? ['Résumez la solution, en dix caractères au moins.'] : []), ...(utiles.some((x) => x.point.trim().length < 3 || !x.preuve) ? ['Dites ce qu’il fallait vérifier, et le passage réservé qui le montre.'] : []), ...(faites.some((x) => x.document.trim().length < 3 || !x.ref) ? ['Complétez ou retirez la vérification déjà faite.'] : []),
    ...(!d.fictif && (v.reference.trim().length < 3 || v.delivree_par.trim().length < 3 || v.perimetre.trim().length < 10 || !v.le) ? ['Une affaire réelle demande une autorisation complète.'] : []), ...(v.mediatisee === 'oui' ? ['Une affaire médiatisée ne convient pas : un lecteur peut en connaître l’issue.'] : []),
  ]
  const e = useEcrire(null, () => appeler('POST /evaluations/campagnes/{campagne}/cas/depuis-dossier', { chemin: { campagne: c.id }, corps: {
    dossier: d.id, dates: Object.fromEntries(prises.map((p) => [p.code, de(p).le || null])), reservees: prises.filter((p) => de(p).usage === 'reservee').map((p) => p.code), code: v.code, coupure: v.coupure, question: v.question.trim(), difficulte: v.difficulte, fictif: d.fictif, mediatisee: false,
    autorisation: d.fictif ? null : { reference: v.reference.trim(), delivree_par: v.delivree_par.trim(), perimetre: v.perimetre.trim(), le: v.le },
    corrige: { resume: v.resume.trim(), aucune_verification_utile: v.aucune === 'oui', verifications_utiles: utiles.map((x) => ({ point: x.point.trim(), document: x.document.trim() || null, preuve: x.preuve })), deja_faites: faites.map((x) => ({ document: x.document.trim(), point: x.point.trim() || null, ref: x.ref })), marqueurs: v.mots.split(';').map((x) => x.trim()).filter(Boolean) },
  } }), () => { annoncer(`${v.code} ajouté.`); aller(`/evaluations/${c.id}`) })
  const saisie = (k: 'code' | 'mots' | 'reference' | 'delivree_par' | 'perimetre', titre: string, aide?: string) => <Champ titre={titre} aide={aide}>{(a) => <input {...a} value={v[k]} onChange={(x) => fixer(k, x.target.value)} />}</Champ>
  return (
    <form onSubmit={(x) => { x.preventDefault(); if (!manque.length) e.mutate(undefined) }}>
      <section className="etape"><h2>Les pièces</h2><p className="secondaire">Visible : le lecteur la lira. Réservée : elle donne la solution, le lecteur ne la verra jamais. La date est celle où la pièce est devenue disponible.</p>
        <Lecture q={pieces} quoi="Lecture des pièces">{(b) => b.sources.length === 0 ? <p>Ce dossier n'a aucune pièce.</p> : <ul className="usages-pieces">{b.sources.map((p) => <li key={p.code}><span>{p.titre}</span><select aria-label={`Usage de la pièce ${p.titre}`} value={de(p).usage} onChange={(x) => user(p, { usage: x.target.value as Usage })}><option value="">Laisser de côté</option><option value="visible">Visible</option><option value="reservee">Réservée</option></select><input type="date" aria-label={`Date de la pièce ${p.titre}`} value={de(p).le} disabled={!de(p).usage} onChange={(x) => user(p, { le: x.target.value })} /></li>)}</ul>}</Lecture>
        {textes.some((t) => t.isPending) && <Chargement quoi="Lecture des textes" />}{textes.find((t) => t.error) && <VueErreur erreur={textes.find((t) => t.error)!.error} />}
      </section>
      <section className="etape"><h2>Le cas</h2>
        <Champ titre="Question posée au lecteur" aide="Neutre, sans laisser deviner la solution.">{(a) => <textarea {...a} rows={2} maxLength={500} value={v.question} onChange={(x) => fixer('question', x.target.value)} />}</Champ>
        <div className="grille-champs">{saisie('code', 'Code', 'Un nom neutre.')}
          <Champ titre="Date de coupure" aide="Le lecteur se place à cette date.">{(a) => <input {...a} type="date" value={v.coupure} onChange={(x) => fixer('coupure', x.target.value)} />}</Champ>
          <Champ titre="Difficulté">{(a) => <select {...a} value={v.difficulte} onChange={(x) => fixer('difficulte', Number(x.target.value) as 1)}>{Object.entries(DIFFICULTE).map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>}</Champ></div>
        {!d.fictif && <><p className="bandeau ton-revoir"><Icone nom="revoir" /><span>Ce dossier est celui d'une affaire réelle. Il faut une autorisation écrite pour le donner à lire.</span></p>
          <Choix question="L'affaire a-t-elle été médiatisée ?" reponses={[['oui', 'Oui'], ['non', 'Non']]} valeur={v.mediatisee} choisir={(x) => fixer('mediatisee', x)} />
          <div className="grille-champs">{saisie('reference', "Référence de l'autorisation")}{saisie('delivree_par', 'Donnée par')}{saisie('perimetre', 'Ce qu’elle permet')}<Champ titre="Date de l'autorisation">{(a) => <input {...a} type="date" value={v.le} onChange={(x) => fixer('le', x.target.value)} />}</Champ></div></>}
      </section>
      <section className="etape"><h2>La solution</h2>
        <Champ titre="Ce qui était à trouver" requis>{(a) => <textarea {...a} rows={2} value={v.resume} onChange={(x) => fixer('resume', x.target.value)} />}</Champ>
        <Choix question="Y avait-il une vérification utile à faire ?" reponses={[['non', 'Oui'], ['oui', 'Non, rien d’utile ne restait à vérifier']]} valeur={v.aucune} choisir={(x) => fixer('aucune', x)} />
        {utiles.map((x, i) => { const pose = (y: Partial<Verif>) => verifier(verifs.map((z, k) => (k === i ? { ...z, ...y } : z))); return (
          <div key={i} className="piste"><Champ titre="Ce qu’il fallait vérifier" requis>{(a) => <input {...a} value={x.point} onChange={(y) => pose({ point: y.target.value })} />}</Champ><Champ titre="Dans quel document">{(a) => <input {...a} value={x.document} onChange={(y) => pose({ document: y.target.value })} />}</Champ>
            <strong>Passage réservé qui le montre</strong><ChoixLigne pieces={reservees} ref_={x.preuve} choisir={(preuve) => pose({ preuve })} />{verifs.length > 1 && <button type="button" className="discret" onClick={() => verifier(verifs.filter((_, k) => k !== i))}>Retirer</button>}</div>) })}
        {v.aucune === 'non' && <button type="button" onClick={() => verifier([...verifs, { point: '', document: '', preuve: '' }])}>Ajouter une autre vérification utile</button>}
        {faites.map((x, i) => { const pose = (y: Partial<Faite>) => faire(faites.map((z, k) => (k === i ? { ...z, ...y } : z))); return (
          <div key={i} className="piste"><Champ titre="Document déjà vérifié" requis>{(a) => <input {...a} value={x.document} onChange={(y) => pose({ document: y.target.value })} />}</Champ><Champ titre="Sur quel point">{(a) => <input {...a} value={x.point} onChange={(y) => pose({ point: y.target.value })} />}</Champ>
            <strong>Passage visible qui le dit</strong><ChoixLigne pieces={visibles} ref_={x.ref} choisir={(ref) => pose({ ref })} /><button type="button" className="discret" onClick={() => faire(faites.filter((_, k) => k !== i))}>Retirer</button></div>) })}
        <button type="button" onClick={() => faire([...faites, { document: '', point: '', ref: '' }])}>Signaler une vérification déjà faite</button>
        {saisie('mots', 'Mots à cacher', 'Noms ou mots qui trahiraient la solution, séparés par des points-virgules. Cold Case vérifie qu’ils ne sont pas dans les pièces visibles.')}
      </section>
      {manque.length > 0 && <div className="bandeau ton-revoir"><Icone nom="revoir" /><div><p><strong>Il reste à faire :</strong></p><ul>{manque.map((m) => <li key={m}>{m}</li>)}</ul></div></div>}
      {e.error && <VueErreur erreur={e.error} />}
      <footer className="actions"><Link className="bouton" to={`/evaluations/${c.id}`}>Annuler</Link><Bouton type="submit" className="principal" disabled={manque.length > 0 || textes.some((t) => !t.isSuccess)} enCours={e.isPending}>Ajouter ce dossier</Bouton></footer>
    </form>
  )
}
