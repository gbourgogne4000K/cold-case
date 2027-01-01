// Parcours en navigateur sur un vrai serveur, une base neuve et un dossier de données neuf. Tout est arrêté et supprimé à la fin, même après un échec.
// node scripts/e2e.mjs [arguments Playwright]      lance les tests
// node scripts/e2e.mjs --serveur                   garde le serveur ouvert jusqu'à Ctrl+C (essais à la main)
import { execFileSync, spawn } from 'node:child_process'
import { copyFileSync, existsSync, mkdirSync, rmSync } from 'node:fs'
import { createServer } from 'node:net'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

const ici = dirname(fileURLToPath(import.meta.url)), web = join(ici, '..'), racine = join(web, '..')
const python = process.env.CC_PYTHON ?? join(racine, '.venv/bin/python')
const base = `cc_e2e_${process.pid}`, donnees = join(racine, 'var', 'e2e', String(process.pid))
const sock = process.env.CC_PG_SOCKET ?? join(racine, 'var', 'pgsock')
const libre = () => new Promise((ok) => { const s = createServer().listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => ok(port)) }) })
const sql = (q) => execFileSync(python, ['-c', 'import sys,psycopg\nwith psycopg.connect(host=sys.argv[1],user="coldcase",dbname="postgres",autocommit=True) as c: c.execute(sys.argv[2])', sock, q], { stdio: 'inherit' })

if (!existsSync(join(web, 'dist', 'index.html'))) { console.error('Interface non construite : npm run build'); process.exit(2) }
const port = Number(process.env.CC_E2E_PORT) || (await libre())
execFileSync(join(racine, 'scripts', 'pg.sh'), ['start'], { stdio: 'inherit' })
sql(`CREATE DATABASE "${base}"`)
mkdirSync(donnees, { recursive: true })
// Jamais le vrai Claude Code ici : un double, copié hors du dépôt parce qu'il note à côté de lui ce qu'il reçoit.
const faux = `${donnees}-claude`
mkdirSync(faux, { recursive: true })
copyFileSync(join(racine, 'tests/agents/faux_claude.py'), join(faux, 'claude'))
const env = { ...process.env, CC_DATABASE_URL: `postgresql+psycopg://coldcase@/${base}?host=${sock}`, CC_DATA_DIR: donnees, CC_PORT: String(port), CC_HOST: '127.0.0.1', CC_FILE_PAUSE_S: '0.2', CC_CLAUDE_BIN: join(faux, 'claude') }
const serveur = spawn(python, ['-m', 'backend.cli', 'serveur'], { cwd: racine, env, stdio: ['ignore', 'ignore', 'inherit'] })
let test = null, fini = false

async function finir(code) {
  if (fini) return
  fini = true
  test?.kill('SIGTERM')
  if (serveur.exitCode === null) {
    const parti = new Promise((ok) => serveur.once('exit', ok))
    serveur.kill('SIGTERM')
    const secours = setTimeout(() => serveur.kill('SIGKILL'), 20_000)
    await parti
    clearTimeout(secours)
  }
  for (let i = 0; i < 10; i++) { try { sql(`DROP DATABASE IF EXISTS "${base}" WITH (FORCE)`); break } catch { await new Promise((ok) => setTimeout(ok, 500)) } }
  rmSync(donnees, { recursive: true, force: true })
  rmSync(faux, { recursive: true, force: true })
  process.exit(code)
}
for (const s of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(s, () => void finir(130))
process.on('uncaughtException', (e) => { console.error(e); void finir(1) })
serveur.once('exit', () => { if (!fini) { console.error('Le serveur s’est arrêté.'); void finir(1) } })

const url = `http://127.0.0.1:${port}`
for (let i = 0; ; i++) {
  if (await fetch(`${url}/api/v1/sante`).then((r) => r.ok, () => false)) break
  if (i > 120) { console.error('Serveur non prêt après 60 s.'); await finir(1) }
  await new Promise((ok) => setTimeout(ok, 500))
}
if (process.argv.includes('--serveur')) console.log(url)
else {
  // Environnement nettoyé : Chromium plante sur certains postes s'il hérite des variables de l'éditeur.
  const propre = Object.fromEntries(['PATH', 'HOME', 'LANG', 'USER', 'TMPDIR', 'PLAYWRIGHT_BROWSERS_PATH', 'CC_CHROMIUM', 'CC_CAPTURES'].filter((k) => process.env[k]).map((k) => [k, process.env[k]]))
  test = spawn(process.execPath, [join(web, 'node_modules/@playwright/test/cli.js'), 'test', '--output', `test-results/${process.pid}`, ...process.argv.slice(2)], { cwd: web, env: { ...propre, CC_URL: url, CC_FAUX_CLAUDE: faux }, stdio: 'inherit' })
  test.once('exit', (c) => void finir(c ?? 1))
}
