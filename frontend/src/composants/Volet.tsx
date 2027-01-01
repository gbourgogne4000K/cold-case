import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { appeler, type ErreurApi } from '../api/client'
import { useEcrire, useLire } from '../api/requetes'
import type { MentionIA, Objet } from '../api/modeles'
import { categorie, libelle, libelleMin } from '../lib/libelles'
import { afficherDate, afficherTaille } from '../lib/nombres'
import { OrigineProvisoire } from '../agents/OrigineProvisoire'
import { estProvisoire, genreRef, pluriel } from '../lib/texte'
import { ZoneSurImage } from '../images/ZoneSurImage'
import { Citation } from '../vues/Bloc'
import { Bouton, Confirmation, Etat, EtiquetteIA, Garde, Lecture, Ref, Texte, VueErreur } from './base'
import { useAnnoncer, useDossier, usePreuve } from './contextes'
import { Comparatif, Donnees } from './Donnees'
import { Icone } from './Icone'
import { ReviserObjet } from './Revision'

/** Volet de preuve : tout ce que l'on sait d'une référence, sans quitter l'analyse. */
export function Volet() {
  const p = usePreuve()
  if (!p.visible || !p.courant) return null
  const g = genreRef(p.courant)
  return (
    <aside className="volet" aria-label={`Preuve ${p.courant}`}>
      <header className="tete-volet">
        <button type="button" className="icone-seule" disabled={p.pile.length < 2} onClick={() => p.revenir()} aria-label="Référence précédente"><Icone nom="retour" /></button>
        <h2>{g === 'passage' ? 'Passage' : g === 'piece' ? 'Pièce' : categorie(/^[MX]\d/.test(p.courant) ? 'MOD' : (/^[A-Z]+/.exec(p.courant)?.[0] ?? ''))}</h2>
        <button type="button" className="icone-seule" onClick={p.fermer} aria-label="Fermer le volet de preuve"><Icone nom="fermer" /></button>
      </header>
      <div className="corps-volet" key={p.courant}>
        <Garde cle={p.courant}>{g === 'passage' ? <Passage r={p.courant} /> : g === 'piece' ? <FichePiece code={p.courant} /> : estProvisoire(p.courant) ? <OrigineProvisoire code={p.courant} /> : <FicheObjet code={p.courant} />}</Garde>
      </div>
    </aside>
  )
}

export const adressePassage = (ref: string) => { const m = /^(S\d+)(?:@(\d+))?:([^[#]+)/.exec(ref); return m ? `/pieces/${m[1]}?rep=${encodeURIComponent(m[3].split(/-(?=[A-Za-z])/)[0])}${m[2] ? `&rev=${m[2]}` : ''}` : '/pieces' }

function Passage({ r }: { r: string }) {
  const { case_, lien, peut } = useDossier()
  const { retenir, passage } = usePreuve()
  const aller = useNavigate()
  const q = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref: r } })
  return (
    <Lecture q={q} quoi="Ouverture du passage">{(c) => (
      <>
        <p className="ref-volet"><code>{c.ref}</code><span>{c.titre}</span></p>
        {c.zone?.type === 'rectangle' && <section><h3>Zone sélectionnée</h3><ZoneSurImage source={c.source} repere={c.contexte.find((u) => u.cite)?.repere ?? ''} zone={c.zone} /></section>}
        {(c.texte || c.zone?.type !== 'rectangle') && <Citation ref_={c.ref} texte={c.texte} />}
        {c.rev !== c.transcription_courante && <p className="bandeau ton-revoir"><Icone nom="revoir" />Cité dans la transcription {c.rev}. La version courante est la {c.transcription_courante} : vérifiez que le passage y est identique.</p>}
        <div className="actions-volet">
          <Link className="bouton" to={lien(adressePassage(c.ref))}><Icone nom="ouvrir" taille={13} />Ouvrir dans la pièce</Link>
          <button type="button" aria-pressed={passage?.ref === c.ref} onClick={() => retenir(passage?.ref === c.ref ? null : { ref: c.ref, texte: c.texte })}><Icone nom="epingle" taille={13} />{passage?.ref === c.ref ? 'Passage retenu' : 'Retenir ce passage'}</button>
          {peut('ecrire') && <button type="button" onClick={() => { retenir({ ref: c.ref, texte: c.texte }); aller(lien(`${adressePassage(c.ref)}&creer=1`)) }}><Icone nom="plus" taille={13} />Créer une assertion</button>}
        </div>
        <section><h3>Contexte immédiat</h3><ol className="contexte">{c.contexte.map((u) => <li key={u.repere} className={u.cite ? 'cite' : ''}><span className="repere">{u.repere}</span><span className="lecture">{u.texte || <em>sans texte</em>}</span></li>)}</ol></section>
        <section><h3>Éléments qui s'en servent</h3>{c.usages.length ? <p className="suite-refs">{c.usages.map((u) => <Ref key={u} r={u} />)}</p> : <p className="absent">Ce passage n'est encore cité par aucun élément.</p>}</section>
        {c.zone && c.zone.type !== 'rectangle' && <section><h3>Zone sélectionnée</h3><Donnees d={c.zone} /></section>}
      </>)}</Lecture>
  )
}

function Dependants({ r }: { r: string }) {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/impacts', { chemin: { case: case_ }, requete: { ref: r } })
  return (
    <section><h3>Ce qui en dépend</h3><Lecture q={q}>{({ elements: e }) => e.length ? (
      <ul className="liste-refs">{e.slice(0, 80).map((x) => <li key={x.code}><Ref r={x.code} /><span className="titre-ref">{x.titre || categorie(x.categorie)}</span>{x.a_reexaminer && <Etat etat="a_reexaminer" />}</li>)}{e.length > 80 && <li className="secondaire">et {e.length - 80} autres, visibles dans le graphe.</li>}</ul>
    ) : <p className="absent">Aucun résultat n'en dépend pour l'instant.</p>}</Lecture></section>
  )
}

function FichePiece({ code }: { code: string }) {
  const { case_, lien } = useDossier()
  const q = useLire('GET /cases/{case}/sources/{source}', { chemin: { case: case_, source: code } })
  return (
    <Lecture q={q} quoi="Ouverture de la pièce">{(s) => (
      <>
        <p className="ref-volet"><code>{s.code}</code><span>{s.titre}</span></p>
        <p className="suite"><Etat etat={s.etat} /><Etat etat={s.droit} texte={`Droit : ${libelleMin(s.droit)}`} ton={s.droit === 'indetermine' ? 'revoir' : 'neutre'} />{s.restreinte && <Etat etat="restreint" texte="Accès nominatif" ton="revoir" />}{s.depot_ia && <Etat etat="ia" texte="Déposée par une IA" ton="neutre" />}</p>
        <div className="actions-volet"><Link className="bouton" to={lien(`/pieces/${s.code}`)}><Icone nom="ouvrir" taille={13} />Ouvrir la pièce</Link></div>
        {(s.meta.avertissements ?? []).map((a) => <p key={a} className="bandeau ton-revoir"><Icone nom="revoir" />{a}</p>)}
        <dl className="fiche-dl">
          {([['Support', libelle(s.support)], ['Nature', libelle(s.nature_version)], ['Cote', s.cote], ['Producteur', s.producteur], ['Date du document', s.date_document], ['Langue', s.langue], ['Taille', afficherTaille(s.taille)], ['Transcription', `révision ${s.transcription_rev}`], ['Remises', pluriel(s.acquisitions, 'remise')]] as const)
            .filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}
          {s.parent && <div><dt>Extraite de</dt><dd><Ref r={s.parent} /></dd></div>}{s.precedente && <div><dt>Remplace</dt><dd><Ref r={s.precedente} /></dd></div>}
          {s.sha256 && <div><dt>Empreinte SHA-256</dt><dd><code className="empreinte">{s.sha256}</code></dd></div>}
        </dl>
        {s.remises && s.remises.length > 0 && <section><h3>Remises</h3><ul className="liste-refs">{s.remises.map((a, i) => <li key={i}>{a.nom}<span className="secondaire">{[a.detenteur, a.provenance, afficherDate(a.le)].filter(Boolean).join(', ')}</span></li>)}</ul></section>}
        <Dependants r={code} />
      </>)}</Lecture>
  )
}

const DECISIONS_A = [['approuvee', 'Approuver', 'Le passage dit bien cela, avec cette nuance.'], ['rejetee', 'Rejeter', 'La proposition ne correspond pas au passage.']] as const

function FicheObjet({ code }: { code: string }) {
  const { case_, lien, peut } = useDossier()
  const annoncer = useAnnoncer()
  const q = useLire('GET /cases/{case}/objects/{code}', { chemin: { case: case_, code } })
  const [revision, editer] = useState(false)
  const [decision, decider] = useState<(typeof DECISIONS_A)[number] | null>(null)
  const ecrire = useEcrire(case_, (v: { o: Objet; etat: string; motif: string }) => appeler('POST /cases/{case}/objects/{code}/revisions', { chemin: { case: case_, code }, corps: { donnees: v.o.donnees, rev_base: v.o.rev_courante, etat: v.etat, motif: v.motif } }),
    (r) => { decider(null); annoncer(`${r.code} : ${libelleMin(r.etat)}.`) })
  return (
    <Lecture q={q} quoi={`Ouverture de ${code}`}>{(o) => (
      <>
        <p className="ref-volet"><code>{o.code}</code><span>{o.categorie === 'A' ? String(o.donnees.enonce) : o.titre || categorie(o.categorie)}</span></p>
        <p className="suite"><Etat etat={o.etat} />{o.a_reexaminer && <Etat etat="a_reexaminer" />}<EtiquetteIA ia={o.ia} /><span className="secondaire">révision {o.rev}, {libelleMin(o.origine)}, {afficherDate(o.modifie_le)}</span></p>
        {o.a_reexaminer && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>{o.motif_reexamen ? <Texte t={o.motif_reexamen} /> : 'Un élément dont il dépend a changé.'}</span></p>}
        <Relire code={o.code} rev={o.rev_courante} ia={o.ia} categorie={o.categorie} />
        {o.categorie === 'MOD' ? <div className="actions-volet"><Link className="bouton principal" to={lien(`/methode/${o.module}?fiche=${o.code}`)}><Icone nom="ouvrir" taille={13} />Ouvrir la fiche</Link></div>
          : o.categorie === 'A' ? <Citation ref_={String(o.donnees.citation)} texte={String(o.donnees.extrait)} locuteur={o.donnees.locuteur as string | null} /> : null}
        {peut('ecrire') && !['MOD', 'CALC', 'J'].includes(o.categorie) && (
          <div className="actions-volet">
            {o.categorie === 'A' && o.etat !== 'approuvee' && o.etat !== 'rejetee' && peut('decider') && DECISIONS_A.map((d) => <button type="button" key={d[0]} className={d[0] === 'approuvee' ? 'principal' : ''} onClick={() => { ecrire.reset(); decider(d) }}>{d[1]}</button>)}
            <button type="button" onClick={() => editer(true)}>Réviser</button>
          </div>)}
        {o.categorie === 'MOD' ? <section><h3>Opérations faites</h3><p className="suite-refs">{Object.keys((o.donnees.sections ?? {}) as object).sort().map((k) => <Ref key={k} r={`${o.module}.${k}`} />)}</p></section>
          : <section><h3>Contenu</h3><Donnees d={o.donnees} sauf={o.categorie === 'A' ? ['citation', 'extrait'] : []} /></section>}
        <section><h3>Ce dont il dépend</h3>{o.dependances?.length ? <ul className="liste-refs">{o.dependances.map((d, i) => <li key={i}><Ref r={d.ref} /><span className="titre-ref">{libelle(d.nature)}{d.texte ? ` : « ${d.texte.replace(/^[«»"\s]+|[«»"\s]+$/g, '').slice(0, 110)}${d.texte.length > 110 ? '…' : ''} »` : ''}</span>{d.perime && <Etat etat="a_reexaminer" texte="Révisé depuis" />}</li>)}</ul> : <p className="absent">Aucune dépendance enregistrée.</p>}</section>
        {o.categorie !== 'J' && <Dependants r={code} />}
        <Revisions code={code} />
        {revision && <ReviserObjet o={o} fermer={() => editer(false)} />}
        {decision && <Confirmation titre={`${decision[1]} ${o.code}`} action={decision[1]} motif="Motif de la décision" danger={decision[0] === 'rejetee'} fermer={() => decider(null)} enCours={ecrire.isPending} erreur={ecrire.error} confirmer={(motif) => ecrire.mutate({ o, etat: decision[0], motif })}><Citation ref_={String(o.donnees.citation)} texte={String(o.donnees.extrait)} /><p>{String(o.donnees.enonce)}</p><p className="secondaire">{decision[2]} La fidélité au passage ne dit rien de la vérité des faits.</p></Confirmation>}
      </>)}</Lecture>
  )
}

/** Bandeau et geste de relecture. Relire n'approuve rien : cela retire « non relu » de cette version, et le journal en garde la trace. */
export function Relire({ code, rev, ia, categorie: c }: { code: string; rev: number; ia: MentionIA | undefined; categorie: string }) {
  const { case_, peut } = useDossier()
  const annoncer = useAnnoncer()
  const [ouvert, ouvrir] = useState(false)
  const e = useEcrire(case_, (motif: string) => appeler('POST /cases/{case}/objects/{code}/relecture', { chemin: { case: case_, code }, corps: { rev, motif } }), () => { ouvrir(false); annoncer(`${code} : relecture enregistrée.`) })
  if (ia !== 'non_relu') return null
  return (
    <div className="bandeau ton-revoir"><Icone nom="revoir" /><span>Écrit par une IA. Aucune personne ne l'a encore relu.</span>
      {c !== 'J' && peut('revoir') && <button type="button" onClick={() => { e.reset(); ouvrir(true) }}>J'ai relu</button>}
      {ouvert && <Confirmation titre={`Relecture de ${code}`} action="Enregistrer la relecture" motif="Ce que vous avez contrôlé" coche={`J'ai lu ${code} en entier, à sa révision ${rev}, et ses passages cités.`} fermer={() => ouvrir(false)} confirmer={(motif) => e.mutate(motif)} enCours={e.isPending} erreur={e.error}><p className="secondaire">Cela n'approuve rien. La mention « non relu » revient si l'IA modifie encore cet élément.</p></Confirmation>}
    </div>
  )
}

export function Revisions({ code }: { code: string }) {
  const { case_ } = useDossier()
  const [ouvert, ouvrir] = useState(false)
  const q = useLire('GET /cases/{case}/objects/{code}/revisions', { chemin: { case: case_, code } }, { enabled: ouvert })
  const [choix, choisir] = useState<number | null>(null)
  return (
    <section>
      <h3><button type="button" className="depliant" aria-expanded={ouvert} onClick={() => ouvrir(!ouvert)}><Icone nom={ouvert ? 'bas' : 'chevron'} taille={12} />Révisions</button></h3>
      {ouvert && <Lecture q={q}>{(rs) => {
        const r = choix ?? rs.at(-1)!.rev, i = rs.findIndex((x) => x.rev === r), avant = rs[i - 1]
        return (
          <>
            <ol className="revisions">{[...rs].reverse().map((x) => <li key={x.rev}><button type="button" aria-pressed={x.rev === r} onClick={() => choisir(x.rev)}><strong>Révision {x.rev}</strong> {libelleMin(x.etat)} <EtiquetteIA ia={x.ia} /><span className="secondaire">{x.motif}, {x.auteur ?? libelle(x.origine)}, {afficherDate(x.le)}</span></button></li>)}</ol>
            {avant ? <Comparatif a={avant.donnees} b={rs[i].donnees} titreA={`Révision ${avant.rev}`} titreB={`Révision ${r}`} /> : <p className="absent">Première version enregistrée.</p>}
          </>)
      }}</Lecture>}
    </section>
  )
}

/** Écriture concurrente : ce qui est enregistré face à ce qui allait l'être, puis un choix explicite. */
export function Conflit({ erreur, garder, ecraser, enCours }: { erreur: ErreurApi; garder: () => void; ecraser: (rev: number) => void; enCours?: boolean }) {
  const d = erreur.details as { base?: unknown; courant?: unknown; propose?: unknown; rev_courante?: number; rev_base?: number }
  if (d.courant === undefined) return <VueErreur erreur={erreur} />
  return (
    <div className="conflit" role="alert">
      <p className="bandeau ton-ecart"><Icone nom="ecart" /><span><Texte t={erreur.message} /> Comparez avant de choisir : rien n'a été écrasé.</span></p>
      {d.base !== undefined && d.base !== null && <details><summary>Ce qui a changé depuis votre lecture (révision {d.rev_base} à {d.rev_courante})</summary><Comparatif a={d.base} b={d.courant} titreA="Quand vous l'avez ouvert" titreB="Maintenant" /></details>}
      <h4>Version enregistrée et votre version</h4>
      <Comparatif a={d.courant} b={d.propose} titreA={`Enregistrée (révision ${d.rev_courante})`} titreB="La vôtre" />
      <div className="actions"><button type="button" onClick={garder}>Garder la version enregistrée</button><Bouton className="principal" enCours={enCours} onClick={() => ecraser(d.rev_courante!)}>Enregistrer la mienne en révision {d.rev_courante! + 1}</Bouton></div>
    </div>
  )
}
