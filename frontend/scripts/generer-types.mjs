// Écrit src/api/schema.ts depuis OpenAPI. Petit générateur local : openapi-typescript ne fonctionne pas avec TypeScript 7.
// Usage : node scripts/generer-types.mjs [fichier openapi.json]   (sans argument, le schéma est demandé à l'application)
import { execFileSync } from 'node:child_process'
import { existsSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ici = dirname(fileURLToPath(import.meta.url))
const racine = join(ici, '..', '..')

function lireSchema() {
  if (process.argv[2]) return JSON.parse(readFileSync(process.argv[2], 'utf8'))
  const python = existsSync(join(racine, '.venv/bin/python')) ? join(racine, '.venv/bin/python') : 'python3'
  const code = 'import json,sys;from backend.api.app import creer_app;sys.stdout.write(json.dumps(creer_app().openapi()))'
  return JSON.parse(execFileSync(python, ['-c', code], { cwd: racine, maxBuffer: 1 << 28 }).toString())
}

const api = lireSchema()
const cle = (n) => (/^[A-Za-z_$][\w$]*$/.test(n) ? n : JSON.stringify(n))

function type(s) {
  if (!s || Object.keys(s).length === 0) return 'unknown'
  if (s.$ref) return `Schemas[${JSON.stringify(s.$ref.split('/').pop())}]`
  if (s.const !== undefined) return JSON.stringify(s.const)
  if (s.enum) return s.enum.map((v) => JSON.stringify(v)).join(' | ')
  for (const k of ['anyOf', 'oneOf']) if (s[k]) return [...new Set(s[k].map(type))].join(' | ')
  if (s.allOf) return s.allOf.map(type).join(' & ')
  switch (s.type) {
    case 'string': return s.format === 'binary' ? 'Blob' : 'string'
    case 'integer': case 'number': return 'number'
    case 'boolean': return 'boolean'
    case 'null': return 'null'
    case 'array': return s.prefixItems ? `[${s.prefixItems.map(type).join(', ')}]` : `Array<${type(s.items)}>`
    case 'object': {
      if (!s.properties) return s.additionalProperties && typeof s.additionalProperties === 'object' ? `Record<string, ${type(s.additionalProperties)}>` : 'Record<string, unknown>'
      const requis = new Set(s.required ?? [])
      return `{ ${Object.entries(s.properties).map(([n, v]) => `${cle(n)}${requis.has(n) ? '' : '?'}: ${type(v)}`).join('; ')} }`
    }
    default: return 'unknown'
  }
}

const l = ['// Fichier généré par scripts/generer-types.mjs depuis OpenAPI. Ne pas modifier à la main.', '', 'export interface Schemas {']
for (const [n, s] of Object.entries(api.components?.schemas ?? {}).sort(([a], [b]) => (a < b ? -1 : 1))) l.push(`  ${cle(n)}: ${type(s)}`)
l.push('}', '', 'export interface Routes {')
for (const [chemin, methodes] of Object.entries(api.paths).sort(([a], [b]) => (a < b ? -1 : 1))) {
  for (const [m, d] of Object.entries(methodes)) {
    const par = (ou) => (d.parameters ?? []).filter((p) => p.in === ou)
    const objet = (ps) => (ps.length ? `{ ${ps.map((p) => `${cle(p.name)}${p.required ? '' : '?'}: ${type(p.schema)}`).join('; ')} }` : 'Vide')
    const contenu = d.requestBody?.content ?? {}
    const corps = contenu['application/json'] ? type(contenu['application/json'].schema) : Object.keys(contenu).length ? 'FormData' : 'undefined'
    const ok = d.responses?.['200'] ?? d.responses?.['201']
    const reponse = ok?.content?.['application/json'] ? type(ok.content['application/json'].schema) : 'unknown'
    l.push(`  ${JSON.stringify(`${m.toUpperCase()} ${chemin.replace('/api/v1', '')}`)}: { chemin: ${objet(par('path'))}; requete: ${objet(par('query'))}; corps: ${corps}; reponse: ${reponse} }`)
  }
}
l.push('}', '', 'export type Vide = Record<never, never>', '')
const sortie = join(ici, '..', 'src', 'api', 'schema.ts')
writeFileSync(sortie, l.join('\n'))
console.log(`${Object.keys(api.paths).length} chemins, ${Object.keys(api.components?.schemas ?? {}).length} schémas -> ${sortie}`)
