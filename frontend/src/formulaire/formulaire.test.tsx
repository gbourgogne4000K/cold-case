import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { execFileSync } from 'node:child_process'
import { existsSync } from 'node:fs'
import { join } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeAll, describe, expect, it } from 'vitest'
import type { Dossier, Module } from '../api/modeles'
import { CtxDossier, FournisseurPreuve } from '../composants/contextes'
import { Formulaire } from './Formulaire'
import { charger, lireSchema, nettoyer, placerErreurs, verifier, vierge, type Champ, type SchemaJson } from './schema'

const racine = join(import.meta.dirname, '../../..')
const python = process.env.CC_PYTHON ?? (existsSync(join(racine, '.venv/bin/python')) ? join(racine, '.venv/bin/python') : 'python3')
let modules: Module[] = []
// Les schémas testés sont ceux du serveur, lus dans son registre : un nouveau module entre seul dans ce contrôle.
beforeAll(() => { modules = JSON.parse(execFileSync(python, ['-c', 'import json;from backend.api.routes_modules import methode;print(json.dumps(methode()))'], { cwd: racine, maxBuffer: 1 << 28 }).toString()) }, 60_000)
const schemas = () => modules.flatMap((m) => m.operations.filter((o) => o.schema).map((o) => [o.id, lireSchema(o.schema!)] as const))

function html(c: Champ, v: unknown, erreurs = {}) {
  const d = { id: 'x', role: 'responsable' } as Dossier
  return renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><MemoryRouter><CtxDossier.Provider value={d}><FournisseurPreuve dossier="x"><Formulaire racine={c} valeur={v} changer={() => {}} erreurs={erreurs} /></FournisseurPreuve></CtxDossier.Provider></MemoryRouter></QueryClientProvider>)
}
/** Remplit tous les champs, facultatifs compris, avec une valeur du bon genre. */
function plein(c: Champ): unknown {
  switch (c.genre) {
    case 'texte': return c.exemples[0] ?? (c.format === 'date' || /^\^\\d/.test(c.motif ?? '') ? '2026-03-02' : /A-Z/.test(c.motif ?? '') ? 'P-01' : 'valeur'.padEnd(c.longueurMin ?? 0, 'x').slice(0, c.longueurMax))
    case 'entier': return String(c.min ?? 1); case 'booleen': return true; case 'enumeration': return String(c.valeurs![0]); case 'constante': return c.constante
    case 'objet': return Object.fromEntries(c.enfants!.map((e) => [e.nom, plein(e)])); case 'nuplet': return c.enfants!.map(plein); case 'choix_multiple': return [c.valeurs![0]]
    case 'liste': return Array.from({ length: Math.max(1, c.min ?? 0) }, () => plein(c.element!)); case 'dictionnaire': return [{ cle: c.cles?.[0] ?? 'cle', valeur: plein(c.element!) }]; case 'variante': return plein(c.variantes![0].champ)
  }
}

describe('formulaire généré', () => {
  it('rend les 260 opérations, vides et remplies, avec des titres lisibles', () => {
    const ss = schemas()
    expect(ss).toHaveLength(260)
    for (const [id, c] of ss) {
      for (const v of [vierge(c), plein(c)]) {
        const h = html(c, v)
        expect(h, id).not.toMatch(/undefined|\[object Object\]|NaN/)
        const ids = [...h.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]); expect(new Set(ids).size, `${id} : identifiants uniques`).toBe(ids.length)
        for (const [, pour] of h.matchAll(/<label for="([^"]+)"/g)) expect(ids, id).toContain(pour)
      }
      const titres = (x: Champ): string[] => [x.titre, ...(x.enfants ?? []).flatMap(titres), ...(x.element ? titres(x.element) : [])]
      for (const t of titres(c)) expect(t, id).not.toMatch(/_|^[A-Z][a-z]+[A-Z]/)
    }
  })
  it('recharge une entrée enregistrée sans la changer', () => {
    for (const [id, c] of schemas()) {
      const e = nettoyer(c, plein(c))
      expect(JSON.parse(JSON.stringify(nettoyer(c, charger(c, e)))), id).toEqual(JSON.parse(JSON.stringify(e)))
      expect(verifier(c, plein(c)), id).toEqual({})
    }
  })
  it('envoie nombres et heures en chaînes, rangs en entiers, vides en null', () => {
    const c = lireSchema(modules.find((m) => m.id === 'M20')!.operations[0].schema!)
    const v = vierge(c) as { depart: Record<string, unknown>; duree: Record<string, unknown> }
    v.depart.min = ' 20 h 59 min 45 s '; v.duree.distance = '810'
    const e = nettoyer(c, v) as { depart: Record<string, unknown>; duree: Record<string, unknown>; origine: unknown }
    expect(e.depart.min).toBe('20 h 59 min 45 s'); expect(e.duree.distance).toBe('810'); expect(e.depart.max).toBeNull(); expect(e.origine).toBeNull(); expect(e.depart.min_inclus).toBe(true)
    const r = lireSchema(modules.find((m) => m.id === 'M09')!.operations[2].schema!)
    expect(nettoyer(r, { codages: [{ rang: '2', nature: 'mesure' }] })).toEqual({ codages: [{ rang: 2, nature: 'mesure' }] })
  })
  it("réécrit l'heure exacte du serveur comme une heure", () => {
    const c = lireSchema(modules.find((m) => m.id === 'M20')!.operations[0].schema!)
    const v = charger(c, { depart: { min: '75585', max: null }, duree: { min: '165', vitesse_max: '9/5' }, arrivee: { min: '151/2' } }) as Record<string, Record<string, string>>
    expect(v.depart.min).toBe('20 h 59 min 45 s'); expect(v.duree.min).toBe('2 min 45 s'); expect(v.duree.vitesse_max).toBe('1,8'); expect(v.arrivee.min).toBe('151/2')
  })
  it('place les erreurs du serveur sur le bon champ, étiquette de variante comprise', () => {
    const c = lireSchema(modules.find((m) => m.id === 'M23')!.operations[0].schema!)
    const o = c.enfants!.find((e) => e.nom === 'obstacles')!, v = { ...(vierge(c) as object), obstacles: [vierge(o.element!.variantes!.find((x) => x.valeur === 'mur')!.champ)] }
    expect(placerErreurs([{ champ: 'donnees.obstacles.0.mur.de.1', message: 'Field required' }, { champ: 'donnees.obstacles.0.mur.inconnu', message: 'x' }], c, v)).toEqual({ 'obstacles.0.de.1': 'Champ requis.', 'obstacles.0': 'x' })
    expect(html(c, v, { 'obstacles.0.nom': 'Champ requis.' })).toMatch(/aria-invalid="true"[^>]*/)
  })
  it('garde « inconnu » distinct de « non » et refuse un champ requis vide', () => {
    const s: SchemaJson = { type: 'object', required: ['a', 'n'], properties: { a: { type: 'boolean' }, b: { anyOf: [{ type: 'boolean' }, { type: 'null' }], default: null }, n: { type: 'string', minLength: 3 } } }
    const c = lireSchema(s)
    expect(nettoyer(c, vierge(c))).toEqual({ b: null, n: '' }); expect(Object.keys(verifier(c, vierge(c)))).toEqual(['a', 'n'])
  })
})
