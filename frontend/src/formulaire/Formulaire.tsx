// Formulaire bâti sur le JSON Schema d'une opération ou d'un objet. Aucun champ n'est écrit à la main : un nouveau module est utilisable aussitôt.
import { createContext, useContext, useEffect, useId, useState, type ReactNode } from 'react'
import { useLire } from '../api/requetes'
import { useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { categorie, CATEGORIES, libelle, libelleCle } from '../lib/libelles'
import { genreRef } from '../lib/texte'
import { ChoixPassage } from './ChoixPassage'
import { nouvelElement, remplir, varianteDe, vierge, type Champ, type Erreurs, type Paires, type Saisie } from './schema'

const Ctx = createContext<{ erreurs: Erreurs; prefixe: string; verrouilles: string[] }>({ erreurs: {}, prefixe: '', verrouilles: [] })
type Poser = (f: (v: Saisie) => Saisie) => void
interface P { c: Champ; v: Saisie; poser: Poser; chemin: string; titre?: string }

const LONG = /(texte|enonce|motif|justif|descri|proposition|question|objection|argument|limite|reserve$|conclusion|raison|explication|consequence|critere|observation|commentaire|note$|precision|phrase|^si_|contraire|fait|attendu|condition|portee|retour|lecture|resume|changement|pourquoi|autre_|alternative|methode|formulation)/
const estLong = (c: Champ) => c.genre === 'texte' && !c.exemples.length && !c.motif && !c.format && (c.widget === 'texte_long' || (!c.widget && LONG.test(c.nom)))
const large = (c: Champ) => estLong(c) || c.widget === 'citation' || !['texte', 'entier', 'booleen', 'enumeration'].includes(c.genre)

export function Formulaire({ racine, valeur, changer, erreurs = {}, verrouilles = [] }: { racine: Champ; valeur: Saisie; changer: (f: (v: Saisie) => Saisie) => void; erreurs?: Erreurs; verrouilles?: string[] }) {
  const prefixe = useId()
  const visibles = racine.genre === 'objet' ? racine.enfants! : [racine]
  if (!visibles.length) return <p className="secondaire">Cette opération n'attend aucune saisie : elle travaille sur ce qui est déjà enregistré dans la fiche.</p>
  return <Ctx.Provider value={{ erreurs, prefixe, verrouilles }}>{erreurs[''] && <p className="erreur-champ" role="alert">{erreurs['']}</p>}<Enfants c={racine} v={valeur} poser={changer} chemin="" /></Ctx.Provider>
}

function Enfants({ c, v, poser, chemin }: P) {
  const o = (v ?? {}) as Record<string, Saisie>
  return (
    <div className="grille-champs">
      {c.enfants!.filter((e) => e.genre !== 'constante').map((e) => (
        <Controle key={e.nom} c={e} v={o[e.nom]} chemin={chemin ? `${chemin}.${e.nom}` : e.nom} poser={(f) => poser((x) => ({ ...(x as object), [e.nom]: f((x as Record<string, Saisie>)?.[e.nom]) }))} />
      ))}
    </div>
  )
}

const requis = (c: Champ) => !c.facultatif && !c.nullable

function Cadre({ c, chemin, titre, children }: { c: Champ; chemin: string; titre?: string; children: (p: { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean; 'aria-required'?: boolean; disabled?: boolean }) => ReactNode }) {
  const { erreurs, prefixe, verrouilles } = useContext(Ctx)
  const erreur = erreurs[chemin], id = `${prefixe}${chemin}`
  return (
    <div className={`champ ${large(c) ? 'plein' : ''} ${erreur ? 'en-erreur' : ''}`} data-chemin={chemin}>
      <label htmlFor={id}>{titre ?? c.titre}{requis(c) ? <span className="requis"> (requis)</span> : null}</label>
      {children({ id, 'aria-describedby': erreur || c.aide ? `${id}-a` : undefined, 'aria-invalid': erreur ? true : undefined, 'aria-required': requis(c) || undefined, disabled: verrouilles.includes(chemin) || undefined })}
      {(erreur || c.aide) && <p id={`${id}-a`} className={erreur ? 'erreur-champ' : 'aide'}>{erreur ? `${erreur}${c.aide ? ` ${c.aide}` : ''}` : c.aide}</p>}
    </div>
  )
}

function Groupe({ c, chemin, titre, children, outils }: { c: Champ; chemin: string; titre?: string; children?: ReactNode; outils?: ReactNode }) {
  const { erreurs, prefixe } = useContext(Ctx)
  return (
    <fieldset className={`champ plein groupe ${erreurs[chemin] ? 'en-erreur' : ''}`} data-chemin={chemin} aria-describedby={c.aide || erreurs[chemin] ? `${prefixe}${chemin}-a` : undefined}>
      <legend>{titre ?? c.titre}{requis(c) && (c.genre !== 'liste' || (c.min ?? 0) > 0) ? <span className="requis"> (requis)</span> : null}</legend>
      {outils}
      {(erreurs[chemin] || c.aide) && <p id={`${prefixe}${chemin}-a`} className={erreurs[chemin] ? 'erreur-champ' : 'aide'}>{erreurs[chemin] ?? c.aide}</p>}
      {children}
    </fieldset>
  )
}

export function Controle({ c, v, poser, chemin, titre }: P) {
  const fixer = (x: Saisie) => poser(() => x)
  const t = v === null || v === undefined ? '' : String(v)
  switch (c.genre) {
    case 'constante': return null
    case 'texte':
      if (c.widget === 'citation') return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <SaisieCitation p={p} t={t} fixer={fixer} />}</Cadre>
      if (c.widget === 'source') return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <ChoixPiece p={p} t={t} fixer={fixer} />}</Cadre>
      if (c.widget?.startsWith('ref:')) return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <ChoixObjet p={p} t={t} fixer={fixer} cat={c.widget!.slice(4)} />}</Cadre>
      if (estLong(c)) return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <textarea {...p} rows={c.widget === 'texte_long' ? 4 : 2} value={t} onChange={(e) => fixer(e.target.value)} />}</Cadre>
      return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <input {...p} type={c.format === 'date' ? 'date' : 'text'} autoComplete="off" spellCheck={false} placeholder={c.exemples[0] ? `ex. ${c.exemples[0]}` : undefined} value={t} onChange={(e) => fixer(e.target.value)} />}</Cadre>
    case 'entier': return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <input {...p} type="text" inputMode="numeric" className="court" value={t} onChange={(e) => fixer(e.target.value)} />}</Cadre>
    case 'enumeration': return (
      <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <select {...p} value={t} onChange={(e) => fixer(e.target.value)}><option value="">{requis(c) ? 'Choisir…' : 'Non précisé'}</option>{c.valeurs!.map((x) => <option key={x} value={x}>{libelle(x)}</option>)}</select>}</Cadre>
    )
    case 'booleen':
      if (!requis(c) && !c.nullable) return (
        <div className="champ case-seule" data-chemin={chemin}><label className="coche"><input type="checkbox" checked={v === true} onChange={(e) => fixer(e.target.checked)} /><span>{titre ?? c.titre}{c.aide && <span className="aide">{c.aide}</span>}</span></label></div>
      )
      return <Cadre c={c} chemin={chemin} titre={titre}>{(p) => <select {...p} value={v === true ? 'oui' : v === false ? 'non' : ''} onChange={(e) => fixer(e.target.value === '' ? null : e.target.value === 'oui')}><option value="">{requis(c) ? 'Choisir…' : 'Non précisé'}</option><option value="oui">Oui</option><option value="non">Non</option></select>}</Cadre>
    case 'choix_multiple': {
      const pris = (v as unknown[] | null) ?? []
      return (
        <Groupe c={c} chemin={chemin} titre={titre}><div className="coches">{c.valeurs!.map((x) => (
          <label key={x} className="coche"><input type="checkbox" checked={pris.includes(x)} onChange={(e) => poser((w) => { const l = (w as unknown[] | null) ?? []; return e.target.checked ? [...l, x] : l.filter((y) => y !== x) })} />{libelle(x)}</label>))}</div></Groupe>
      )
    }
    case 'objet':
      if (v === null || v === undefined) return <Facultatif c={c} titre={titre} chemin={chemin} fixer={fixer} />
      return <Groupe c={c} chemin={chemin} titre={titre} outils={!requis(c) && <Retirer titre={titre ?? c.titre} f={() => fixer(null)} />}><Enfants c={c} v={v} poser={poser} chemin={chemin} /></Groupe>
    case 'nuplet':
      if (v === null || v === undefined) return <Facultatif c={c} titre={titre} chemin={chemin} fixer={fixer} />
      return (
        <Groupe c={c} chemin={chemin} titre={titre} outils={!requis(c) && <Retirer titre={titre ?? c.titre} f={() => fixer(null)} />}>
          <div className="nuplet">{c.enfants!.map((e, i) => <Controle key={i} c={e} v={(v as unknown[])[i]} chemin={`${chemin}.${i}`} poser={(f) => poser((x) => (x as unknown[]).map((y, k) => (k === i ? f(y) : y)))} />)}</div>
        </Groupe>
      )
    case 'variante': {
      if (v === null || v === undefined) return <Facultatif c={c} titre={titre} chemin={chemin} fixer={fixer} />
      const x = varianteDe(c, v)
      return (
        <div className="champ plein variante">
          <label>Nature <select value={x.valeur} onChange={(e) => fixer(remplir(c.variantes!.find((y) => y.valeur === e.target.value)!.champ))}>{c.variantes!.map((y) => <option key={y.valeur} value={y.valeur}>{libelle(y.valeur)}</option>)}</select></label>
          {x.champ.genre === 'objet' ? <Enfants c={x.champ} v={v} poser={poser} chemin={chemin} /> : <Controle c={x.champ} v={v} poser={poser} chemin={chemin} />}
        </div>
      )
    }
    case 'liste': return <ListeChamps c={c} v={v} poser={poser} chemin={chemin} titre={titre} />
    case 'dictionnaire': return <Dictionnaire c={c} v={v} poser={poser} chemin={chemin} titre={titre} />
  }
}

const Retirer = ({ titre, f }: { titre: string; f: () => void }) => <button type="button" className="discret retirer" onClick={f} aria-label={`Retirer : ${titre}`}><Icone nom="supprimer" taille={13} />Retirer</button>
function Facultatif({ c, titre, chemin, fixer }: { c: Champ; titre?: string; chemin: string; fixer: (v: Saisie) => void }) {
  const { erreurs } = useContext(Ctx)
  return <div className="champ plein facultatif" data-chemin={chemin}><button type="button" onClick={() => fixer(remplir(c))}><Icone nom="plus" taille={13} />{titre ?? c.titre}</button>{c.aide && <span className="aide">{c.aide}</span>}{erreurs[chemin] && <p className="erreur-champ">{erreurs[chemin]}</p>}</div>
}

function ListeChamps({ c, v, poser, chemin, titre }: P) {
  const l = (v as Saisie[] | null) ?? [], e = c.element!
  const simple = ['texte', 'entier', 'enumeration'].includes(e.genre)
  const modifier = (i: number): Poser => (f) => poser((x) => ((x as Saisie[] | null) ?? []).map((y, k) => (k === i ? f(y) : y)))
  const retirer = (i: number) => poser((x) => (x as Saisie[]).filter((_, k) => k !== i))
  const plein = c.max !== undefined && l.length >= c.max
  const ajouter = () => poser((x) => [...((x as Saisie[] | null) ?? []), nouvelElement(c)])
  return (
    <Groupe c={c} chemin={chemin} titre={titre}>
      {l.length === 0 && <p className="absent">Aucun élément.</p>}
      <ol className={simple ? 'lignes-simples' : 'cartes'}>
        {l.map((x, i) => (
          <li key={i}>
            {simple ? <Controle c={{ ...e, aide: undefined, titre: `${c.titre} ${i + 1}`, facultatif: true }} v={x} poser={modifier(i)} chemin={`${chemin}.${i}`} /> : (
              <>
                <div className="tete-carte"><span className="rang">{i + 1}</span>
                  <span className="outils">
                    <button type="button" className="icone-seule" disabled={i === 0} aria-label={`Monter l'élément ${i + 1}`} onClick={() => poser((y) => { const z = [...(y as Saisie[])]; [z[i - 1], z[i]] = [z[i], z[i - 1]]; return z })}><Icone nom="haut" taille={13} /></button>
                    <button type="button" className="icone-seule" aria-label={`Copier l'élément ${i + 1}`} disabled={plein} onClick={() => poser((y) => { const z = [...(y as Saisie[])]; z.splice(i + 1, 0, structuredClone(z[i])); return z })}><Icone nom="copie" taille={13} /></button>
                  </span></div>
                {e.genre === 'objet' ? <Enfants c={e} v={x} poser={modifier(i)} chemin={`${chemin}.${i}`} /> : <Controle c={{ ...e, titre: `${c.titre} ${i + 1}` }} v={x} poser={modifier(i)} chemin={`${chemin}.${i}`} />}
              </>
            )}
            <button type="button" className="icone-seule" aria-label={`Retirer l'élément ${i + 1} de ${c.titre}`} onClick={() => retirer(i)}><Icone nom="supprimer" taille={14} /></button>
          </li>
        ))}
      </ol>
      <button type="button" className="ajouter" onClick={ajouter} disabled={plein}><Icone nom="plus" taille={13} />Ajouter</button>
    </Groupe>
  )
}

function Dictionnaire({ c, v, poser, chemin, titre }: P) {
  const l = (v as Paires | null) ?? [], e = c.element!
  const libres = c.cles?.filter((k) => !l.some((p) => p.cle === k))
  const changer = (i: number, f: (p: Paires[number]) => Paires[number]) => poser((x) => (x as Paires).map((p, k) => (k === i ? f(p) : p)))
  return (
    <Groupe c={c} chemin={chemin} titre={titre}>
      {l.length === 0 && <p className="absent">Aucune ligne.</p>}
      <ul className="lignes-dico">{l.map((p, i) => (
        <li key={i}>
          {c.cles ? <select aria-label="Rubrique" value={p.cle} onChange={(x) => changer(i, (q) => ({ ...q, cle: x.target.value }))}>{[p.cle, ...(libres ?? [])].filter((k, j, t) => t.indexOf(k) === j).map((k) => <option key={k} value={k}>{k ? libelle(k) : 'Choisir…'}</option>)}</select>
            : <input aria-label="Nom" placeholder="nom" value={p.cle} onChange={(x) => changer(i, (q) => ({ ...q, cle: x.target.value }))} />}
          <Controle c={{ ...e, titre: p.cle ? libelleCle(p.cle) : 'Valeur', facultatif: e.genre !== 'liste', aide: undefined }} v={p.valeur} chemin={`${chemin}.${p.cle}`} poser={(f) => changer(i, (q) => ({ ...q, valeur: f(q.valeur) }))} />
          <button type="button" className="icone-seule" aria-label={`Retirer la ligne ${i + 1}`} onClick={() => poser((x) => (x as Paires).filter((_, k) => k !== i))}><Icone nom="supprimer" taille={14} /></button>
        </li>))}</ul>
      <button type="button" className="ajouter" disabled={libres?.length === 0} onClick={() => poser((x) => [...((x as Paires | null) ?? []), { cle: libres?.[0] ?? '', valeur: e.genre === 'liste' ? [nouvelElement(e)] : vierge(e) }])}><Icone nom="plus" taille={13} />Ajouter une ligne</button>
    </Groupe>
  )
}

type Attributs = { id: string; 'aria-describedby'?: string; 'aria-invalid'?: boolean; disabled?: boolean }
const COMPLETE = /^S\d{3,}(@\d+)?:\S/

function SaisieCitation({ p, t, fixer }: { p: Attributs; t: string; fixer: (v: string) => void }) {
  const { passage, ouvrir } = usePreuve()
  const { case_ } = useDossier()
  const [choix, montrer] = useState(false)
  const [lu, lire] = useState(t)
  useEffect(() => { const x = setTimeout(() => lire(t.trim()), 400); return () => clearTimeout(x) }, [t])
  const q = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref: lu } }, { enabled: COMPLETE.test(lu), retry: false })
  return (
    <div className="citation-saisie">
      <div className="avec-boutons">
        <input {...p} type="text" spellCheck={false} autoComplete="off" value={t} placeholder="ex. S001@1:L02" onChange={(e) => fixer(e.target.value)} />
        <button type="button" disabled={p.disabled} onClick={() => montrer(true)}>Choisir</button>
        {passage && passage.ref !== t && <button type="button" disabled={p.disabled} onClick={() => fixer(passage.ref)} title={passage.texte.slice(0, 200)}><Icone nom="epingle" taille={13} />{passage.ref.length > 22 ? 'Passage retenu' : passage.ref}</button>}
      </div>
      {t && COMPLETE.test(lu) && (q.data ? <p className="apercu-citation"><span className="lecture">{q.data.texte.length > 260 ? `${q.data.texte.slice(0, 260)}…` : q.data.texte}</span> <button type="button" className="lien" onClick={() => ouvrir(q.data!.ref)}>Voir en contexte</button></p> : q.error ? <p className="erreur-champ">{q.error.message}</p> : null)}
      {choix && <ChoixPassage fermer={() => montrer(false)} choisir={(r) => { fixer(r); montrer(false) }} />}
    </div>
  )
}

function ChoixPiece({ p, t, fixer }: { p: Attributs; t: string; fixer: (v: string) => void }) {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const ss = q.data?.sources ?? []
  return <select {...p} value={t} onChange={(e) => fixer(e.target.value)}><option value="">{q.isPending ? 'Lecture…' : ss.length ? 'Choisir une pièce' : 'Aucune pièce dans ce dossier'}</option>{t && !ss.some((s) => s.code === t) && <option value={t}>{t}</option>}{ss.map((s) => <option key={s.code} value={s.code}>{s.code} · {s.titre}</option>)}</select>
}

const PRODUITS: Record<string, string> = { A: 'M09.5', G: 'M08.2', E: 'M19.1', D: 'M16.2', H: 'M37.5', T: 'M39.3', HOR: 'M18.1', SCENE: 'M21.1', ENT: 'M10.1', ENTR: 'M13.1' }
function ChoixObjet({ p, t, fixer, cat }: { p: Attributs; t: string; fixer: (v: string) => void; cat: string }) {
  const { case_ } = useDossier()
  const cats = cat.split(/[|,]/)
  const q = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: cats, limite: 500 } })
  const os = q.data?.elements ?? []
  const nom = CATEGORIES[cats[0]] ? categorie(cats[0]).toLowerCase() : 'élément'
  return (
    <>
      <select {...p} value={t} onChange={(e) => fixer(e.target.value)}>
        <option value="">{q.isPending ? 'Lecture…' : os.length ? `Choisir : ${nom}` : `Aucun élément de ce type (${nom})`}</option>
        {t && !os.some((o) => o.code === t) && <option value={t}>{t}{genreRef(t) ? '' : ' (format inattendu)'}</option>}
        {os.map((o) => <option key={o.code} value={o.code}>{o.code} · {(o.titre || libelle(o.etat)).slice(0, 90)}{o.a_reexaminer ? ' (à réexaminer)' : ''}</option>)}
      </select>
      {q.data && !os.length && PRODUITS[cats[0]] && <p className="aide">Il se crée avec l'opération {PRODUITS[cats[0]]}.</p>}
    </>
  )
}
