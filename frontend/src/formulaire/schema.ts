// Lecture du JSON Schema d'une opération : références résolues, « X ou null » ramené à un champ facultatif, titres en français.
import { libelle, traduireValidation } from '../lib/libelles'
import { afficherDuree, afficherInstant, afficherNombre } from '../lib/nombres'

export interface SchemaJson {
  type?: string; title?: string; description?: string; default?: unknown; enum?: (string | number)[]; const?: unknown; anyOf?: SchemaJson[]; oneOf?: SchemaJson[]
  properties?: Record<string, SchemaJson>; required?: string[]; items?: SchemaJson; prefixItems?: SchemaJson[]; additionalProperties?: boolean | SchemaJson; propertyNames?: SchemaJson
  minLength?: number; maxLength?: number; minItems?: number; maxItems?: number; minimum?: number; maximum?: number; pattern?: string; format?: string; examples?: unknown[]
  widget?: string; $ref?: string; $defs?: Record<string, SchemaJson>; discriminator?: { propertyName: string }
}

export type Genre = 'texte' | 'entier' | 'booleen' | 'enumeration' | 'constante' | 'objet' | 'liste' | 'choix_multiple' | 'nuplet' | 'dictionnaire' | 'variante'

export interface Champ {
  nom: string; titre: string; aide?: string; genre: Genre; facultatif: boolean; nullable: boolean; defaut?: unknown; widget?: string
  exemples: string[]; min?: number; max?: number; longueurMin?: number; longueurMax?: number; motif?: string; format?: string
  valeurs?: (string | number)[]; constante?: unknown
  enfants?: Champ[]           // objet, nuplet
  element?: Champ             // liste, dictionnaire
  cles?: string[]             // dictionnaire à clés fermées
  variantes?: { valeur: string; champ: Champ }[]
  discriminant?: string
}

const AXES = ['x', 'y', 'z']
// « obstacles », « Boite », « DureeTrajet » : titres fabriqués par Pydantic depuis un nom, sans intérêt pour le lecteur.
const fabrique = (t: string | undefined, nom: string) => !t || t.replace(/ /g, '_').toLowerCase() === nom.toLowerCase() || /^[A-Z][a-z0-9]*(?:[A-Z][a-z0-9]*)+$/.test(t)

export function lireChamp(s: SchemaJson, nom: string, defs: Record<string, SchemaJson>, requis = true): Champ {
  let x = s, nullable = false
  const poser = (y: SchemaJson) => {
    // Le titre du champ passe avant celui du modèle référencé.
    const { anyOf: _a, $ref: _r, ...ici } = x
    x = { ...y, ...ici, title: ici.title ?? (y.type === 'object' ? undefined : y.title), description: ici.description ?? y.description }
  }
  for (let i = 0; i < 8; i++) {
    if (x.$ref) { const y = defs[x.$ref.split('/').pop()!]; poser(y ?? {}) }
    else if (x.anyOf) {
      const reels = x.anyOf.filter((y) => y.type !== 'null')
      nullable ||= reels.length < x.anyOf.length
      if (reels.length !== 1) break
      poser(reels[0])
    } else break
  }
  const c: Champ = {
    nom, titre: fabrique(x.title, nom) ? libelle(nom) : x.title!, aide: x.description, genre: 'texte', facultatif: !requis, nullable, defaut: x.default, widget: x.widget,
    exemples: (x.examples ?? []).map(String), longueurMin: x.minLength, longueurMax: x.maxLength, motif: x.pattern, format: x.format, min: x.minimum, max: x.maximum,
  }
  const unions = x.oneOf ?? x.anyOf
  if (unions) {
    const d = x.discriminator?.propertyName
    return { ...c, genre: 'variante', discriminant: d, variantes: unions.map((u, i) => {
      const champ = lireChamp(u, nom, defs)
      const cst = d ? champ.enfants?.find((e) => e.nom === d)?.constante : undefined
      return { valeur: String(cst ?? i), champ }
    }) }
  }
  if (x.const !== undefined) return { ...c, genre: 'constante', constante: x.const }
  if (x.enum) return x.enum.length === 1 ? { ...c, genre: 'constante', constante: x.enum[0] } : { ...c, genre: 'enumeration', valeurs: x.enum }
  switch (x.type) {
    case 'boolean': return { ...c, genre: 'booleen' }
    case 'integer': case 'number': return { ...c, genre: 'entier' }
    case 'array': {
      c.min = x.minItems; c.max = x.maxItems
      if (x.prefixItems) return { ...c, genre: 'nuplet', enfants: x.prefixItems.map((y, i) => ({ ...lireChamp(y, String(i), defs), titre: AXES[i] ?? String(i + 1) })) }
      const element = lireChamp(x.items ?? {}, nom, defs)
      element.widget ??= x.widget
      if (element.genre === 'enumeration') return { ...c, genre: 'choix_multiple', valeurs: element.valeurs }
      return { ...c, genre: 'liste', element }
    }
    case 'object': {
      if (x.properties) {
        const req = new Set(x.required ?? [])
        return { ...c, genre: 'objet', enfants: Object.entries(x.properties).map(([n, y]) => lireChamp(y, n, defs, req.has(n))) }
      }
      const v = typeof x.additionalProperties === 'object' ? x.additionalProperties : { type: 'string' }
      return { ...c, genre: 'dictionnaire', element: lireChamp(v, nom, defs), cles: x.propertyNames?.enum?.map(String) }
    }
  }
  return c
}

export const lireSchema = (s: SchemaJson): Champ => lireChamp(s, '', s.$defs ?? {})

// --- Valeurs de saisie ------------------------------------------------------------------------------
// La saisie garde des chaînes, y compris vides. `nettoyer` produit l'entrée envoyée ; `charger` refait une saisie depuis une entrée enregistrée.

export type Saisie = unknown
/** Dictionnaire en cours de saisie : des paires, pour pouvoir laisser une clé vide le temps de l'écrire. */
export type Paires = { cle: string; valeur: Saisie }[]

export function vierge(c: Champ): Saisie {
  if (c.defaut !== undefined && c.defaut !== null) return charger(c, c.defaut)
  if (c.nullable || (c.facultatif && c.genre === 'objet')) return c.genre === 'texte' || c.genre === 'enumeration' || c.genre === 'entier' ? '' : null
  switch (c.genre) {
    case 'texte': case 'entier': case 'enumeration': return ''
    case 'booleen': return c.facultatif ? false : null
    case 'constante': return c.constante
    case 'objet': return Object.fromEntries(c.enfants!.map((e) => [e.nom, vierge(e)]))
    case 'nuplet': return c.enfants!.map(vierge)
    case 'choix_multiple': return []
    case 'liste': return Array.from({ length: c.min ?? 0 }, () => nouvelElement(c))
    case 'dictionnaire': return [] as Paires
    case 'variante': return vierge(c.variantes![0].champ)
  }
}
export const nouvelElement = (liste: Champ): Saisie => remplir(liste.element!)
/** Valeur de départ quand l'utilisateur décide de renseigner un champ facultatif. */
export const remplir = (c: Champ): Saisie => vierge({ ...c, nullable: false, facultatif: false })

export function varianteDe(c: Champ, v: Saisie): { valeur: string; champ: Champ } {
  const d = c.discriminant
  return (d && c.variantes!.find((x) => x.valeur === String((v as Record<string, unknown>)?.[d]))) || c.variantes![0]
}

export function charger(c: Champ, v: unknown): Saisie {
  if (v === null || v === undefined) return vierge({ ...c, defaut: undefined, nullable: true })
  switch (c.genre) {
    case 'objet': return Object.fromEntries(c.enfants!.map((e) => [e.nom, e.nom in (v as object) ? charger(e, (v as Record<string, unknown>)[e.nom]) : vierge(e)]))
    case 'nuplet': return c.enfants!.map((e, i) => charger(e, (v as unknown[])[i]))
    case 'liste': return (v as unknown[]).map((x) => charger(c.element!, x))
    case 'choix_multiple': return [...(v as unknown[])]
    case 'dictionnaire': return Object.entries(v as object).map(([cle, x]) => ({ cle, valeur: charger(c.element!, x) }))
    case 'variante': return charger(varianteDe(c, v).champ, v)
    case 'booleen': case 'constante': return v
    default: return relire(c, String(v))
  }
}

/** Le serveur garde heures et durées en secondes exactes, nombres en fractions. On les réécrit comme une personne les saisit, sans perte. */
function relire(c: Champ, t: string): string {
  const ex = c.exemples[0] ?? ''
  if (!ex || !/^-?\d+(\/\d+)?$/.test(t)) return t
  const entier = /^\d+$/.test(t)
  if (/^\d+ h \d+ min/.test(ex)) return entier ? afficherInstant(t, null).replaceAll('\u00a0', ' ') : t
  if (/^\d+ min \d+ s$/.test(ex)) return entier && Number(t) < 86400 ? afficherDuree(t).replaceAll('\u00a0', ' ') : t
  return t.includes('/') && c.exemples.some((e) => e.includes(',')) ? afficherNombre(t).replaceAll('\u202f', '') : t
}

/** Entrée prête pour l'API. Nombres et heures restent des chaînes ; seul un champ de type entier devient un nombre. */
export function nettoyer(c: Champ, v: Saisie): unknown {
  switch (c.genre) {
    case 'constante': return c.constante
    case 'texte': { const t = typeof v === 'string' ? v.trim() : v; return t === '' || t === null || t === undefined ? (c.nullable ? null : c.facultatif ? undefined : '') : t }
    case 'enumeration': return v === '' || v === null || v === undefined ? (c.nullable ? null : undefined) : c.valeurs!.find((x) => String(x) === String(v)) ?? v
    case 'entier': { const t = String(v ?? '').trim(); return t === '' ? (c.nullable ? null : undefined) : /^[+-]?\d+$/.test(t) ? Number(t) : t }
    case 'booleen': return v ?? (c.nullable ? null : undefined)
    case 'objet':
      if (v === null || v === undefined) return c.nullable ? null : undefined
      return Object.fromEntries(c.enfants!.map((e) => [e.nom, nettoyer(e, (v as Record<string, unknown>)[e.nom])]).filter(([, x]) => x !== undefined))
    case 'nuplet': return v === null || v === undefined ? (c.nullable ? null : undefined) : c.enfants!.map((e, i) => nettoyer(e, (v as unknown[])[i]))
    case 'choix_multiple': return v ?? (c.nullable ? null : [])
    case 'liste': return v === null || v === undefined ? (c.nullable ? null : []) : (v as unknown[]).map((x) => nettoyer(c.element!, x)).filter((x) => x !== undefined && !(c.element!.genre === 'texte' && x === ''))
    case 'dictionnaire': return v === null || v === undefined ? (c.nullable ? null : {}) : Object.fromEntries((v as Paires).filter((p) => p.cle.trim()).map((p) => [p.cle.trim(), nettoyer(c.element!, p.valeur)]))
    case 'variante': return v === null || v === undefined ? (c.nullable ? null : undefined) : nettoyer(varianteDe(c, v).champ, v)
  }
}

export type Erreurs = Record<string, string>
/** Contrôles locaux. Le serveur reste seul juge ; ceci évite un aller-retour pour un champ oublié. */
export function verifier(c: Champ, v: Saisie, chemin = '', res: Erreurs = {}): Erreurs {
  const obligatoire = !c.facultatif && !c.nullable
  const t = typeof v === 'string' ? v.trim() : ''
  const sous = (k: string | number) => (chemin ? `${chemin}.${k}` : String(k))
  switch (c.genre) {
    case 'texte':
      if (!t) { if (obligatoire && (c.longueurMin ?? 1) > 0) res[chemin] = 'Champ requis.'; break }
      if (c.longueurMin && Array.from(t).length < c.longueurMin) res[chemin] = `Au moins ${c.longueurMin} caractères.`
      else if (c.longueurMax && Array.from(t).length > c.longueurMax) res[chemin] = `Au plus ${c.longueurMax} caractères.`
      else if (c.motif && !new RegExp(c.motif, 'u').test(t)) res[chemin] = /a-z0-9_/.test(c.motif) ? 'Minuscules sans accent, chiffres et tirets bas seulement, sans espace.' : 'Le format ne convient pas.'
      break
    case 'entier':
      if (!String(v ?? '').trim()) { if (obligatoire) res[chemin] = 'Champ requis.'; break }
      if (!/^[+-]?\d+$/.test(String(v).trim())) res[chemin] = 'Un nombre entier est attendu.'
      else if (c.min !== undefined && Number(v) < c.min) res[chemin] = `La valeur doit être au moins ${c.min}.`
      else if (c.max !== undefined && Number(v) > c.max) res[chemin] = `La valeur doit être au plus ${c.max}.`
      break
    case 'enumeration': if (obligatoire && (v === '' || v === null || v === undefined)) res[chemin] = 'Choisissez une valeur.'; break
    case 'booleen': if (obligatoire && (v === null || v === undefined)) res[chemin] = 'Répondez par oui ou par non.'; break
    case 'objet': if (v) for (const e of c.enfants!) verifier(e, (v as Record<string, unknown>)[e.nom], sous(e.nom), res); break
    case 'nuplet': if (v) c.enfants!.forEach((e, i) => verifier(e, (v as unknown[])[i], sous(i), res)); break
    case 'choix_multiple': if ((c.min ?? 0) > ((v as unknown[] | null)?.length ?? 0) && !c.nullable) res[chemin] = 'Cochez au moins une valeur.'; break
    case 'liste': {
      const l = (v as unknown[] | null) ?? []
      if (c.element!.genre === 'texte') { if (!c.nullable && l.filter((x) => String(x ?? '').trim()).length < (c.min ?? 0)) res[chemin] = (c.min ?? 0) > 1 ? `Au moins ${c.min} éléments sont requis.` : 'Au moins un élément est requis.' }
      else { if (!c.nullable && l.length < (c.min ?? 0)) res[chemin] = `Au moins ${c.min} élément(s).`; l.forEach((x, i) => verifier(c.element!, x, sous(i), res)) }
      break
    }
    case 'dictionnaire': ((v as Paires | null) ?? []).forEach((p) => verifier(c.element!, p.valeur, sous(p.cle), res)); break
    case 'variante': if (v) verifier(varianteDe(c, v).champ, v, chemin, res); break
  }
  return res
}

/** Ramène les chemins d'erreur du serveur sur ceux du formulaire : préfixe « donnees » et étiquette de variante retirés, sinon ancêtre le plus proche. */
export function placerErreurs(champs: { champ: string; message: string }[], racine: Champ, v: Saisie): Erreurs {
  const res: Erreurs = {}
  for (const { champ, message } of champs) {
    let c: Champ | undefined = racine, x: unknown = v
    const pris: string[] = []
    for (const p of champ.replace(/^(body\.)?donnees\.?/, '').split('.').filter(Boolean)) {
      while (c?.genre === 'variante') c = varianteDe(c, x).champ
      let suivant: Champ | undefined
      if (c?.genre === 'objet') suivant = c.enfants!.find((e) => e.nom === p)
      else if (c?.genre === 'liste' && /^\d+$/.test(p)) suivant = c.element
      else if (c?.genre === 'nuplet') suivant = c.enfants![Number(p)]
      else if (c?.genre === 'dictionnaire') suivant = c.element
      if (!suivant) continue // étiquette d'union ajoutée par le validateur
      pris.push(p)
      x = Array.isArray(x) && c?.genre === 'dictionnaire' ? (x as Paires).find((q) => q.cle === p)?.valeur : (x as Record<string, unknown> | null)?.[p]
      c = suivant
    }
    res[pris.join('.')] ??= traduireValidation(message)
  }
  return res
}
