import { useMemo, useRef, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { useLire } from '../api/requetes'
import type { Objet } from '../api/modeles'
import { Etat, EtiquetteIA, Lecture, Onglets, Ref, Texte, Vide } from '../composants/base'
import { useDossier, usePreuve } from '../composants/contextes'
import { Citation } from '../vues/Bloc'
import { libelle } from '../lib/libelles'
import { useMemoire } from '../lib/memoire'
import { useGeste } from '../lib/raccourcis'
import { pluriel, reduire } from '../lib/texte'
import { FichesModules, PageTitre } from './commun'

type Vue = 'ecarts' | 'cote' | 'fiches'
export function Recits() {
  const { case_ } = useDossier()
  const [params, changer] = useSearchParams()
  const vue = (params.get('vue') as Vue) ?? 'ecarts'
  const d = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: ['D'], limite: 500 } })
  return (
    <div className="page">
      <PageTitre titre="Auditions et écarts">Ce que chacun a dit, dans quel contexte, et ce qui pourrait expliquer une différence avant de parler de contradiction.</PageTitre>
      <Onglets nom="Auditions et écarts" actif={vue} choisir={(v) => changer(v === 'ecarts' ? {} : { vue: v }, { replace: true })} onglets={[{ cle: 'ecarts', titre: 'Écarts', compte: d.data?.total }, { cle: 'cote', titre: 'Deux récits côte à côte' }, { cle: 'fiches', titre: 'Fiches M13 à M16' }]} />
      {vue === 'ecarts' && <Lecture q={d} quoi="Lecture des écarts">{(x) => <Ecarts ds={x.elements} />}</Lecture>}
      {vue === 'cote' && <CoteACote />}
      {vue === 'fiches' && <FichesModules cle="recits" modules={['M13', 'M14', 'M15', 'M16']} vide="Décrivez un entretien avec M13 : support, questions, réponses, nuances et ce que la personne savait déjà." />}
    </div>
  )
}

function Ecarts({ ds }: { ds: Objet[] }) {
  const { case_ } = useDossier()
  const [params, changer] = useSearchParams()
  const statut = params.get('statut') ?? ''
  const [cat, filtrer] = useMemoire(`ecarts-c:${case_}`, '')
  const vus = ds.filter((d) => (!statut || d.donnees.statut === statut) && (!cat || d.donnees.categorie === cat))
  const [choix, choisir] = useMemoire(`ecart:${case_}`, '')
  const d = vus.find((x) => x.code === choix) ?? vus[0]
  const aller = (pas: number) => () => { const i = vus.findIndex((x) => x.code === d?.code) + pas; if (vus[i]) choisir(vus[i].code) }
  useGeste('passage-suivant', vus.length ? aller(1) : undefined); useGeste('passage-precedent', vus.length ? aller(-1) : undefined)
  if (!ds.length) return <Vide titre="Aucun écart enregistré">M16 compare deux assertions, vérifie qu'elles parlent du même objet, du même lieu et du même instant, puis qualifie l'écart.</Vide>
  return (
    <>
      <div className="barre-filtres">
        <label>Statut <select value={statut} onChange={(e) => changer(e.target.value ? { statut: e.target.value } : {}, { replace: true })}><option value="">Tous</option>{['ouvert', 'resolu', 'indetermine'].map((s) => <option key={s} value={s}>{libelle(s)}</option>)}</select></label>
        <label>Catégorie <select value={cat} onChange={(e) => filtrer(e.target.value)}><option value="">Toutes</option>{[...new Set(ds.map((x) => String(x.donnees.categorie)))].map((c) => <option key={c} value={c}>{libelle(c)}</option>)}</select></label>
        <span className="secondaire" role="status">{pluriel(vus.length, 'écart')}</span>
      </div>
      {!d ? <p className="absent">Aucun écart ne correspond à ces filtres.</p> : (
        <div className="liste-detail">
          <ul className="liste-choix" aria-label="Écarts">{vus.map((x) => <li key={x.code}><button type="button" aria-pressed={x.code === d.code} onClick={() => choisir(x.code)}><strong>{x.code}</strong><span>{libelle(String(x.donnees.categorie))}</span><Etat etat={String(x.donnees.statut)} ton={x.donnees.statut === 'ouvert' ? 'ecart' : undefined} /><EtiquetteIA ia={x.ia} /></button></li>)}</ul>
          <DetailEcart key={d.code} d={d} />
        </div>)}
    </>
  )
}

function DetailEcart({ d }: { d: Objet }) {
  const x = d.donnees as Record<string, string | null>
  return (
    <article className="detail-ecart">
      <header><h2><Ref r={d.code} /> {libelle(x.categorie)}</h2>{d.a_reexaminer && <Etat etat="a_reexaminer" />}<EtiquetteIA ia={d.ia} /></header>
      <div className="deux-vues"><Enonce code={x.a1!} /><Enonce code={x.a2!} /></div>
      <dl className="fiche-dl"><div><dt>Pourquoi cette catégorie</dt><dd><Texte t={x.motif ?? ''} /></dd></div><div><dt>Autre explication possible</dt><dd><Texte t={x.autre_explication ?? ''} /></dd></div><div><dt>Ce qui départagerait</dt><dd>{x.test ? <Ref r={x.test} /> : <span className="absent">aucun test rattaché</span>}</dd></div></dl>
    </article>
  )
}

/** Une assertion, son passage et les lignes voisines : la question posée juste avant compte autant que la réponse. */
function Enonce({ code }: { code: string }) {
  const { case_ } = useDossier()
  const a = useLire('GET /cases/{case}/objects/{code}', { chemin: { case: case_, code } })
  const ref = String(a.data?.donnees.citation ?? '')
  const c = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref } }, { enabled: ref !== '' })
  return (
    <section className="cote"><Lecture q={a}>{(o) => {
      const d = o.donnees as Record<string, string | null>
      return (
        <>
          <p className="suite"><Ref r={o.code} /><strong>{d.locuteur ?? 'Locuteur non précisé'}</strong><Etat etat={o.etat} /><EtiquetteIA ia={o.ia} /></p>
          <p>{d.enonce}</p><Citation ref_={ref} texte={d.extrait ?? ''} />
          <p className="secondaire">{libelle(d.nature)}, {libelle(d.polarite).toLowerCase()}, certitude {libelle(d.certitude).toLowerCase()}. {d.famille ? <>Origine <Ref r={d.famille} /></> : 'Origine non établie.'}</p>
          <Lecture q={c}>{(x) => <ol className="contexte">{x.contexte.map((u) => <li key={u.repere} className={u.cite ? 'cite' : ''}><span className="repere">{u.repere}</span><span className="lecture">{u.texte}</span></li>)}</ol>}</Lecture>
        </>)
    }}</Lecture></section>
  )
}

function CoteACote() {
  const { case_ } = useDossier()
  const [c, choisir] = useMemoire(`cote:${case_}`, { g: '', d: '', theme: '' })
  const ss = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const es = useLire('GET /cases/{case}/interviews', { chemin: { case: case_ } })
  const entretiens = new Map(((es.data as unknown as { elements?: Objet[] })?.elements ?? []).map((e) => [String(e.donnees.source), e]))
  return (
    <Lecture q={ss}>{({ sources }) => {
      if (sources.length < 2) return <Vide titre="Il faut deux pièces">Importez un second récit pour le lire face au premier.</Vide>
      // Les pièces décrites comme entretiens viennent d'abord.
      const tri = [...sources].sort((a, b) => Number(entretiens.has(b.code)) - Number(entretiens.has(a.code)) || a.code.localeCompare(b.code))
      const g = sources.some((s) => s.code === c.g) ? c.g : tri[0].code, d = sources.some((s) => s.code === c.d) && c.d !== g ? c.d : tri.find((s) => s.code !== g)!.code
      const choix = (k: 'g' | 'd', v: string, nom: string) => <label>{nom} <select value={v} onChange={(e) => choisir((x) => ({ ...x, [k]: e.target.value }))}>{tri.map((s) => <option key={s.code} value={s.code}>{s.code} · {entretiens.get(s.code)?.titre ?? s.titre}</option>)}</select></label>
      return (
        <>
          <div className="barre-filtres">{choix('g', g, 'À gauche')}{choix('d', d, 'À droite')}<input type="search" value={c.theme} onChange={(e) => choisir((x) => ({ ...x, theme: e.target.value }))} placeholder="Thème commun : pendule, manteau…" aria-label="Thème à synchroniser" /></div>
          <p className="secondaire">Un thème montre, de chaque côté, les passages qui le contiennent, dans l'ordre du récit. Cliquer sur un passage amène l'autre côté au même rang.</p>
          <Paire gauche={g} droite={d} theme={c.theme} entretiens={entretiens} />
        </>)
    }}</Lecture>
  )
}

function Paire({ gauche, droite, theme, entretiens }: { gauche: string; droite: string; theme: string; entretiens: Map<string, Objet> }) {
  const { case_ } = useDossier()
  const { ouvrir } = usePreuve()
  const u = (source: string) => useLire('GET /cases/{case}/sources/{source}/units', { chemin: { case: case_, source }, requete: { limite: 500 } }) // eslint-disable-line
  const qs = [u(gauche), u(droite)]
  const [rang, viser] = useState<number | null>(null)
  const cotes = useRef<(HTMLOListElement | null)[]>([null, null])
  const m = reduire(theme.trim())
  const trouves = useMemo(() => qs.map((q) => (q.data?.unites ?? []).filter((x) => m && reduire(x.texte).includes(m)).map((x) => x.repere)), [qs[0].data, qs[1].data, m]) // eslint-disable-line
  const aller = (r: number) => { viser(r); cotes.current.forEach((e, k) => { const x = trouves[k][Math.min(r, trouves[k].length - 1)]; if (x) e?.querySelector(`[data-r="${CSS.escape(x)}"]`)?.scrollIntoView({ block: 'center', behavior: 'instant' }) }) }
  const max = Math.max(...trouves.map((t) => t.length))
  useGeste('passage-suivant', m && max ? () => aller(Math.min(max - 1, (rang ?? -1) + 1)) : undefined); useGeste('passage-precedent', m && max ? () => aller(Math.max(0, (rang ?? 1) - 1)) : undefined)
  return (
    <>
      {m && <p role="status">{pluriel(trouves[0].length, 'passage')} à gauche, {trouves[1].length} à droite. {max > 0 && <button type="button" onClick={() => aller(((rang ?? -1) + 1) % max)}>Passage suivant</button>}</p>}
      <div className="deux-vues recits-paire">{[gauche, droite].map((code, k) => (
        <section key={k} className="cote"><h3><Ref r={code} /> {entretiens.get(code)?.titre}</h3>
          {entretiens.get(code) && <p className="secondaire">{[entretiens.get(code)!.donnees.date ? `le ${String(entretiens.get(code)!.donnees.date)}` : 'date inconnue', libelle(String(entretiens.get(code)!.donnees.support ?? ''))].join(', ')} · <Ref r={entretiens.get(code)!.code} /></p>}
          <Lecture q={qs[k]}>{(x) => <ol className="contexte haut" ref={(e) => { cotes.current[k] = e }} tabIndex={0} aria-label={`Récit ${code}`}>{x.unites.map((y) => {
            const r = trouves[k].indexOf(y.repere), dedans = r >= 0
            return <li key={`${y.type}${y.numero}`} data-r={y.repere} className={`${dedans ? 'cite' : ''} ${m && !dedans ? 'pale' : ''} ${dedans && r === rang ? 'vise' : ''}`}><button type="button" className="repere" onClick={() => { if (dedans) aller(r); ouvrir(`${code}@${x.rev}:${y.repere}`) }}>{y.repere}</button><span className="lecture">{y.texte}</span></li>
          })}</ol>}</Lecture></section>))}</div>
    </>
  )
}
