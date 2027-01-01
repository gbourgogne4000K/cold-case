import { expect, test, type Page } from '@playwright/test'
import { join } from 'node:path'

/** Compte utilisé par une IA : réglé par l'administrateur, étiqueté partout, relu par une personne. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES
test.describe.configure({ mode: 'serial', timeout: 60_000 })
let page: Page, id = ''
const erreurs: string[] = []
const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`), fullPage: true }) } }
const appel = (c: string, corps: unknown = {}, methode = 'POST') => page.evaluate(async ([c, b, m]) => {
  const s = await (await fetch('/api/v1/session')).json(), r = await fetch(`/api/v1${c}`, { method: m, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: JSON.stringify(b) })
  const j = await r.json(); if (!r.ok) throw new Error(JSON.stringify(j)); return j
}, [c, corps, methode] as [string, unknown, string])
const connecter = (login: string) => page.evaluate(async ([login, mot_de_passe]) => {
  const r = await fetch('/api/v1/session', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ login, mot_de_passe }) }); if (!r.ok) throw new Error(await r.text())
}, [login, MDP])

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  page.on('pageerror', (e) => erreurs.push(String(e)))
  await page.goto('/')
  await page.getByRole('heading').first().waitFor()
  await page.getByLabel('Identifiant').fill('analyste')
  const creer = page.getByRole('button', { name: 'Créer le compte' })
  if (await creer.isVisible()) { await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
  id = (await appel('/cases', { pseudonyme: 'Étiquettes, exercice', fictif: true })).id
})
test.afterAll(async () => { await page.close(); expect(erreurs).toEqual([]) })

test('créer un compte utilisé par une IA', async () => {
  await page.goto('/comptes')
  await page.getByLabel('Nom affiché').fill('Robot')
  await page.getByLabel('Identifiant (requis)').fill('robot')
  await page.getByLabel('Mot de passe provisoire (requis)').fill(MDP)
  await page.getByRole('checkbox', { name: /Ce compte est utilisé par une IA/ }).check()
  await expect(page.getByRole('checkbox', { name: 'Administrateur technique du poste' })).toBeDisabled()
  await photo('50-compte-ia')
  await page.getByRole('button', { name: 'Créer le compte' }).click()
  await expect(page.getByRole('row', { name: /robot/ })).toContainText('Une IA')
  await page.goto(`/d/${id}/administration`)
  await page.getByLabel('Ajouter un compte').selectOption('robot')
  await expect(page.getByLabel('Rôle', { exact: true }).locator('option', { hasText: 'Responsable' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Ajouter', exact: true }).click()
  await expect(page.getByRole('row', { name: /robot/ })).toContainText('Utilisé par une IA')
})

test('ce qu’elle écrit est étiqueté, puis relu par une personne', async () => {
  await connecter('robot')
  const op = (m: string, k: number, donnees: unknown, artefact: string | null = null) => appel(`/cases/${id}/modules/${m}/operations/${k}`, { donnees, artefact })
  await page.evaluate(async (id) => {
    const s = await (await fetch('/api/v1/session')).json(), f = new FormData(); f.append('fichier', new File(['L01 : La lampe est allumée.'], 'note.txt')); f.append('infos', '{"droit":"autorise"}')
    const r = await fetch(`/api/v1/cases/${id}/imports`, { method: 'POST', headers: { 'X-CSRF-Token': s.csrf }, body: f }); if (!r.ok) throw new Error(await r.text())
  }, id)
  const f = (await op('M09', 1, { citation: 'S001@1:L01' })).code
  await op('M09', 2, { propositions: [{ enonce: 'La lampe est allumée' }] }, f); await op('M09', 3, { codages: [{ rang: 1, nature: 'observation' }] }, f)
  await op('M09', 4, { attributs: [{ rang: 1, polarite: 'affirmative', certitude: 'ferme' }] }, f); await op('M09', 5, { famille: null }, f)
  await connecter('analyste')
  await page.goto(`/d/${id}`); await expect(page.getByText('écrits par une IA, non relus')).toBeVisible(); await photo('51-tableau-ia')
  await page.goto(`/d/${id}/methode/M09?fiche=${f}`); await expect(page.getByText('IA, non relu').first()).toBeVisible(); await photo('52-fiche-ia')
  await page.goto(`/d/${id}/journal`); await expect(page.locator('table.journal').getByText('IA, non relu').first()).toBeVisible(); await photo('53-journal-ia')
  await page.goto(`/d/${id}/journal?vue=ia`); await page.getByRole('button', { name: 'A001', exact: true }).first().click()
  const volet = page.locator('aside.volet')
  await expect(volet.getByText('IA, non relu').first()).toBeVisible(); await photo('54-volet-ia')
  await volet.getByRole('button', { name: "J'ai relu" }).click()
  const m = page.getByRole('dialog')
  await m.getByRole('textbox').fill('comparé à la note'); await m.getByRole('checkbox').check(); await photo('55-relecture-ia')
  await m.getByRole('button', { name: 'Enregistrer la relecture' }).click()
  await expect(volet.getByText('IA, relu', { exact: true }).first()).toBeVisible()
  await expect(volet.getByRole('button', { name: "J'ai relu" })).toHaveCount(0)
  await page.goto(`/d/${id}/assertions`); await expect(page.locator('table.assertions').getByText('IA, relu', { exact: true })).toBeVisible()
})
