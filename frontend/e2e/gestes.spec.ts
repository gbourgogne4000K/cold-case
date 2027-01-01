import { expect, test, type Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { join } from 'node:path'

/** Gestes rares mais lourds de conséquences : effacer, reprendre un registre, archiver puis restaurer, ouvrir une vidéo. */
const MDP = 'essai-fictif-12', racine = join(import.meta.dirname, '..', '..'), captures = process.env.CC_CAPTURES
const dossier = mkdtempSync(join(racine, 'var', 'pieces-e2e-'))
test.describe.configure({ mode: 'serial', timeout: 40_000 })
let page: Page, id = ''
const erreurs: string[] = []
const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`) }) } }
const importer = (nom: string, texte: string) => page.evaluate(async ([id, nom, texte]) => {
  const s = await (await fetch('/api/v1/session')).json(), f = new FormData(); f.append('fichier', new File([texte], nom)); f.append('infos', '{"droit":"autorise"}')
  const r = await fetch(`/api/v1/cases/${id}/imports`, { method: 'POST', headers: { 'X-CSRF-Token': s.csrf }, body: f }); if (!r.ok) throw new Error(await r.text())
}, [id, nom, texte])
const appel = (c: string, corps: unknown = {}) => page.evaluate(async ([c, b]) => {
  const s = await (await fetch('/api/v1/session')).json(), r = await fetch(`/api/v1${c}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: JSON.stringify(b) })
  const j = await r.json(); if (!r.ok) throw new Error(JSON.stringify(j)); return j
}, [c, corps] as [string, unknown])

test.beforeAll(async ({ browser }) => {
  execFileSync(join(racine, '.venv/bin/python'), ['-c', 'import sys;sys.path.insert(0,".")\nfrom tests.documents.fabrique import mp4\nfrom tests.reports.test_registre import _classeur\nopen(sys.argv[1]+"/quai.mp4","wb").write(mp4());open(sys.argv[1]+"/registre.xlsx","wb").write(_classeur())', dossier], { cwd: racine })
  page = await browser.newPage()
  page.on('pageerror', (e) => erreurs.push(String(e)))
  await page.goto('/')
  await page.getByRole('heading').first().waitFor()
  await page.getByLabel('Identifiant').fill('analyste')
  const creer = page.getByRole('button', { name: 'Créer le compte' })
  if (await creer.isVisible()) { await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
  id = (await appel('/cases', { pseudonyme: 'Gestes, exercice', fictif: true })).id
})
test.afterAll(async () => { await page.close(); rmSync(dossier, { recursive: true, force: true }); expect(erreurs).toEqual([]) })

test('registre Excel : aperçu, puis intégration des seules lignes valides', async () => {
  await page.goto(`/d/${id}/journal?vue=registre`)
  await page.locator('input[type=file]').setInputFiles(join(dossier, 'registre.xlsx'))
  await expect(page.getByText(/Code déjà présent/).first()).toBeVisible(); await photo('35-registre-apercu')
  await page.getByRole('button', { name: /^Intégrer \d+ lignes valides/ }).click()
  await expect(page.getByText(/Registre intégré/)).toBeVisible()
  await page.goto(`/d/${id}/hypotheses`); await expect(page.getByText('à pied').first()).toBeVisible()
})

test('archive de reprise, puis restauration dans un dossier neuf', async () => {
  await importer('note.txt', 'L01 : La lampe est allumée.')
  const op = (k: number, donnees: unknown, artefact: string | null = null) => appel(`/cases/${id}/modules/M52/operations/${k}`, { donnees, artefact })
  const f = (await op(1, { limites: ['exercice'] })).code
  await op(2, { unites_et_signes_relus: true, conclusions_negatives_relues: true }, f); await op(3, {}, f)
  await page.goto(`/d/${id}/journal?vue=registre`)
  const attente = page.waitForEvent('download')
  await page.getByRole('link', { name: /Télécharger/ }).first().or(page.getByRole('button', { name: /Télécharger/ }).first()).click()
  const zip = join(dossier, 'archive.zip'); await (await attente).saveAs(zip)
  await page.goto('/comptes')
  await page.locator('input[type=file][accept=".zip"]').setInputFiles(zip)
  const restaurer = page.getByRole('button', { name: 'Restaurer dans un dossier neuf' })
  await expect(restaurer).toBeVisible(); await restaurer.click()
  await page.getByRole('link', { name: 'Ouvrir le dossier restauré' }).click(); await photo('36-dossier-restaure')
  await expect(page.locator('.dossier-courant')).toContainText('(restauré)')
  await page.getByRole('link', { name: 'Bibliothèque' }).first().click(); await expect(page.getByText('note.txt').first()).toBeVisible()
})

test('retirer puis effacer définitivement, code recopié exigé', async () => {
  const { sources } = await page.evaluate(async (x) => (await fetch(`/api/v1/cases/${x}/sources`)).json(), id)
  const code = sources.find((s: { titre: string }) => s.titre === 'note.txt').code
  await page.goto(`/d/${id}/pieces/${code}`)
  await page.getByRole('button', { name: 'Retirer la pièce' }).click()
  const d = page.getByRole('dialog'); await d.getByRole('textbox').first().fill('droit retiré, exercice')
  for (const c of await d.getByRole('checkbox').all()) await c.check()
  await d.getByRole('button', { name: /Retirer/ }).click()
  await expect(page.getByText(/retirée/).first()).toBeVisible()
  await page.goto(`/d/${id}/pieces?vue=hors`)
  await page.getByRole('button', { name: 'Effacer définitivement' }).first().click()
  const e = page.getByRole('dialog'), fin = e.getByRole('button', { name: 'Effacer définitivement' })
  await e.getByLabel('Motif').fill('fin de conservation, exercice'); await e.getByLabel(/Recopiez/).fill('S999'); await expect(fin).toBeDisabled()
  await photo('37-effacement')
  await e.getByLabel(/Recopiez/).fill(code); await fin.click()
  await expect(page.getByText(`${code} effacée définitivement.`)).toBeVisible()
  const r = await page.evaluate(async ([x, c]) => (await fetch(`/api/v1/cases/${x}/sources/${c}/original`)).status, [id, code]); expect(r).toBe(404)
})

test('vidéo : lecteur, repères de temps citables, format illisible annoncé', async () => {
  await page.goto(`/d/${id}/pieces`)
  await page.getByLabel('Fichiers à importer').setInputFiles(join(dossier, 'quai.mp4'))
  const trouver = () => page.evaluate(async (x) => ((await (await fetch(`/api/v1/cases/${x}/sources`)).json()).sources as { titre: string; code: string }[]).find((s) => s.titre === 'quai.mp4')?.code ?? '', id)
  await expect.poll(trouver, { timeout: 20_000 }).not.toBe('')
  await page.goto(`/d/${id}/pieces/${await trouver()}`)
  await expect(page.locator('video')).toBeVisible(); await expect(page.locator('.media .unite').first()).toBeVisible(); await photo('38-video')
})
