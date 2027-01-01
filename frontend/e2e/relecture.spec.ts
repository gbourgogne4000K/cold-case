import { expect, test, type Page } from '@playwright/test'
import { existsSync, readdirSync, rmSync, writeFileSync } from 'node:fs'
import { join } from 'node:path'

/** Relire des centaines de propositions, suivre une étude par étapes, reprendre après une pause ou un filtre. Données inventées ; la commande `claude` est un double. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES, faux = process.env.CC_FAUX_CLAUDE!
test.describe.configure({ mode: 'serial', timeout: 120_000 })
let page: Page, base = '', id = ''
const erreurs: string[] = []
const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`), fullPage: true }) } }
const appel = (c: string, corps?: unknown, methode = corps === undefined ? 'GET' : 'POST') => page.evaluate(async ([c, b, m]) => {
  const s = await (await fetch('/api/v1/session')).json(), r = await fetch(`/api/v1${c}`, { method: m, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: b === undefined ? undefined : JSON.stringify(b) })
  const j = await r.json(); if (!r.ok) throw new Error(JSON.stringify(j)); return j
}, [c, corps, methode] as [string, unknown, string])
const importer = (nom: string, texte: string) => page.evaluate(async ([id, nom, t]) => {
  const s = await (await fetch('/api/v1/session')).json(), f = new FormData(); f.append('fichier', new File([t], nom)); f.append('infos', '{"droit":"autorise","transmissible":true}')
  const r = await fetch(`/api/v1/cases/${id}/imports`, { method: 'POST', headers: { 'X-CSRF-Token': s.csrf }, body: f }); if (!r.ok) throw new Error(await r.text())
}, [id, nom, texte])
const scenario = (...s: unknown[]) => { for (const f of readdirSync(faux)) if (f.startsWith('recu-')) rmSync(join(faux, f)); writeFileSync(join(faux, 'scenario.json'), JSON.stringify(s)) }
const sortie = (proposals: unknown[]) => ({ structured_output: { outils: [], sortie: { schema_version: '1.0', task_id: 'AUTO', outcome: 'partial', unresolved: ['reste'], completed_operations: [], pending_operations: [], proposals } } })
const prop = (operation_id: string, entree: unknown, suite_de: number | null, statement: string) => ({ kind: 'double', status: 'observation', assumptions: [], result_refs: [], counterpoint: null, next_test: null, artefact: null, remplace: null, operation_id, suite_de, statement, source_spans: ['S001@1:l1'], entree: JSON.stringify(entree) })
const M37 = [
  prop('M37.1', { question: 'Quand la barque part-elle ?', proposition: "La barque part à l'heure", contraire: 'La barque part plus tard', objet: 'barque', lieu: 'quai', periode: 'soir' }, null, "La barque part-elle à l'heure ?"),
  prop('M37.2', { dimensions: [{ nom: 'heure', valeurs: ['juste', 'retard'], change_prediction: 'registre' }] }, 1, "Tout tient à l'heure du départ."),
  prop('M37.3', { branches: [{ nom: 'marche', proposition: "La barque part à l'heure", conditions: { heure: ['juste'] } }, { nom: 'retard', proposition: 'La barque part plus tard', conditions: { heure: ['retard'] } }] }, 2, 'Deux explications restent possibles.'),
  prop('M37.5', { fiches: ['marche', 'retard'].map((branche) => ({ branche, argument: 'compatible avec le passage', objection: 'horloge inconnue', refutation: 'registre contraire' })) }, 3, 'Chaque explication a son objection.'),
]
const lancer = async (modules: string[], accorder = false) => {
  const r = await appel(`/cases/${id}/runs`, { commande: '/HYPOTHESES', modules, fournisseur: 'claude_code', enchainer: true })
  if (accorder) { const a = await appel(`/cases/${id}/runs/${r.code}/envoi`); await appel(`/cases/${id}/runs/${r.code}/accord`, { empreinte: a.empreinte }) }
  await page.goto(`${base}/agents?run=${r.code}`)
  return r.code as string
}
/** Aucun mot coupé, aucune colonne écrasée : chaque cellule est au moins aussi large que son mot le plus long. */
const sansMotCoupe = async () => expect(await page.evaluate(() => [...document.querySelectorAll<HTMLElement>('td, th, .enonces li, .fiche-a-lire strong, .etapes li')].filter((c) => {
  if (!c.offsetWidth) return false
  const r = document.createRange(), w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT)
  for (let n = w.nextNode(); n; n = w.nextNode()) for (const m of (n.textContent ?? '').matchAll(/[\p{L}\d]{2,}/gu)) { r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); if (r.getClientRects().length > 1) return true }
  return false
}).map((c) => c.textContent?.slice(0, 60)))).toEqual([])

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  page.on('pageerror', (e) => erreurs.push(String(e))); page.on('dialog', (d) => { erreurs.push(`fenêtre native : ${d.message()}`); void d.dismiss() })
  await page.goto('/'); await page.getByRole('heading').first().waitFor()
  await page.getByLabel('Identifiant').fill('analyste')
  const creer = page.getByRole('button', { name: 'Créer le compte' })
  if (await creer.isVisible()) { await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
  const d = await appel('/cases', { pseudonyme: 'La barque, exercice', fictif: true })
  id = d.id; base = `/d/${id}`
  await importer('quai.txt', `La barque part à 21 h 07.\n${Array.from({ length: 30 }, (_, i) => `Le gardien note le passage numéro ${i + 1} devant le hangar.`).join('\n')}\n`)
  await importer('carnet.txt', 'Le carnet indique un départ à 21 h 30.\nLa lanterne reste allumée toute la nuit.\n')
  await appel(`/cases/${id}`, { mode_traitement: 'distant', revision_base: (await appel(`/cases/${id}`)).revision }, 'PATCH')
  await appel('/fournisseurs/claude_code', { actif: true }, 'PUT')
  expect(existsSync(faux)).toBe(true)
})
test.afterAll(async () => { await page.close(); expect(erreurs).toEqual([]) })

test('accepter des relevés ensemble, le passage sous les yeux', async () => {
  await appel(`/cases/${id}/runs`, { commande: '/LOT', modules: ['M09'], fournisseur: 'simule' })
  await page.goto(`${base}/agents?vue=propositions`)
  await expect(page.getByRole('button', { name: /^Relevés/ })).toHaveAttribute('aria-pressed', 'true', { timeout: 60_000 })
  await expect(page.locator('.tete-piece').first()).toContainText('S001')
  await expect(page.locator('.fiche-a-lire')).toHaveCount(20); await expect(page.locator('.pages')).toContainText('Fiches 1 à 20 sur')
  const une = page.locator('.fiche-a-lire').nth(1)
  await expect(une.locator('blockquote')).toContainText('Le gardien note le passage numéro 1'); await expect(une.locator('.enonces li')).toHaveCount(5)
  await sansMotCoupe(); await photo('60-relecture-releves')
  await une.getByRole('button', { name: 'Examiner' }).click(); await expect(une.locator('.proposition')).toHaveCount(5); await photo('60a-relecture-fiche')
  await expect(une.locator('.proposition').first().getByRole('button', { name: 'Approuver' })).toBeVisible(); await expect(une.locator('.proposition').nth(1).getByRole('button', { name: 'Approuver' })).toHaveCount(0)
  await page.getByRole('button', { name: 'Page suivante' }).click(); await expect(page.locator('.pages')).toContainText('Fiches 21 à'); await photo('61-relecture-page-2')
  await page.getByRole('button', { name: 'Page précédente' }).click(); await expect(page.locator('.pages')).toContainText('Fiches 1 à 20')
  // Une fiche, puis la page entière. Le rattachement de chaque fiche (M09.5) reste à décider.
  await page.getByLabel(/^Cocher P00[67] à/).check(); await page.getByRole('button', { name: 'Accepter les fiches cochées (1)' }).click()
  const m = page.getByRole('dialog')
  await expect(m.getByRole('button', { name: 'Accepter', exact: true })).toBeDisabled(); await m.getByRole('checkbox').check(); await photo('62-relecture-confirmer')
  await m.getByRole('button', { name: 'Accepter', exact: true }).click()
  await expect(page.locator('.annonces')).toContainText('4 relevés acceptés'); await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.getByLabel(/^Cocher P00[67] à/)).toHaveCount(0)   // la fiche acceptée passe en fin de liste
  await page.getByLabel('Tout cocher sur cette page').check(); await page.getByRole('button', { name: /^Accepter les fiches cochées \(20\)/ }).click()
  await m.getByRole('checkbox').check(); await m.getByRole('button', { name: 'Accepter', exact: true }).click()
  await expect(page.locator('.annonces')).toContainText('80 relevés acceptés', { timeout: 30_000 })
  const reste = await appel(`/cases/${id}/proposals?etat=approuvee&limite=1`); expect(reste.total).toBe(84)
  expect((await appel(`/cases/${id}/assertions`)).total).toBe(0)
  await photo('63-relecture-resultat')
  if (await page.getByRole('dialog').count()) { await page.getByRole('button', { name: 'Fermer', exact: true }).last().click() }
})

test('étude par étapes : accord, éléments provisoires, conclusions d’abord', async () => {
  scenario(sortie(M37), sortie([]))
  await page.goto(`${base}/agents?commande=LOT&relire=1`); await expect(page.getByRole('checkbox', { name: /^Relire seulement les lignes jamais citées/ })).toBeChecked()
  await page.goto(`${base}/agents?commande=AUDIT_COMPLET`)
  await expect(page.getByRole('checkbox', { name: /^Enchaîner les étapes/ })).toBeChecked()
  await page.getByLabel('Qui fait les lectures').selectOption('claude_code'); await page.getByRole('button', { name: 'Voir le plan' }).click()
  const d = page.getByRole('dialog')
  await expect(d.locator('.etapes li').first()).toContainText('Lectures'); await expect(d.locator('.etapes li').last()).toContainText('Synthèse'); await photo('64-plan-etapes')
  await page.keyboard.press('Escape')

  await lancer(['M37', 'M38'], true)
  const bandeau = page.getByText("L'étape suivante est prête : lisez ce qu'elle ajoute.")
  await expect(bandeau).toBeVisible({ timeout: 60_000 }); await expect(page.locator('.etapes .ici')).toContainText('Séquences'); await sansMotCoupe(); await photo('65-etape-prete')
  await page.getByRole('button', { name: "Lire ce qu'elle ajoute" }).click()
  await expect(d).toContainText('H5001'); await expect(d.getByText("pour toute l'étude,")).toHaveCount(0)   // c'est la dernière étape
  await expect(d.getByText('Trouvé par les étapes précédentes').first()).toBeVisible(); await photo('66-accord-etape'); await d.getByLabel(/J'ai lu ce contenu/).check(); await d.getByRole('button', { name: "Autoriser l'envoi" }).click()
  await expect(bandeau).toHaveCount(0); await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée|Partielle/, { timeout: 60_000 })

  // Une référence vers un élément provisoire mène à la proposition qui le crée.
  await page.goto(`${base}/agents?vue=propositions`)
  await expect(page.getByRole('button', { name: /^Conclusions/ })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('.barre-releves')).toHaveCount(0); await expect(page.locator('.proposition')).toHaveCount(4)
  await expect(page.locator('.proposition').nth(1).getByRole('button', { name: 'Approuver' })).toHaveCount(0); await sansMotCoupe(); await photo('67-relecture-conclusions')
  await page.evaluate((id) => { sessionStorage.setItem(`cc:preuve:${id}`, '["H5001"]'); sessionStorage.setItem(`cc:volet:${id}`, 'true') }, id)
  await page.goto(base)
  const volet = page.locator('aside.volet')
  await expect(volet).toContainText('Provisoire, non relu'); await expect(volet).toContainText('La barque part à 21 h 07.'); await photo('67a-volet-provisoire')
  await volet.getByRole('link', { name: /^Ouvrir la proposition/ }).click(); await expect(page.locator('.fiche-a-lire.ouverte')).toContainText('Deux explications restent possibles.')
  await volet.getByRole('button', { name: 'Fermer le volet de preuve' }).click()
})

test('le choix « pour toute l’étude » évite de redemander', async () => {
  scenario(sortie(M37), sortie([]))
  await lancer(['M37', 'M38'].concat('M39'))
  await page.getByRole('button', { name: 'Lire ce qui partirait' }).click()
  const d = page.getByRole('dialog')
  await expect(d.getByLabel(/pour cette étape/)).toBeChecked(); await d.getByLabel(/pour toute l'étude/).check(); await d.getByLabel(/J'ai lu ce contenu/).check(); await photo('68-accord-etude')
  await d.getByRole('button', { name: "Autoriser l'envoi" }).click()
  await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée|Partielle/, { timeout: 60_000 })
  await expect(page.getByText("L'étape suivante est prête")).toHaveCount(0)
})

test('pause de l’abonnement, puis filtre de sécurité', async () => {
  scenario({ is_error: true, api_error_status: 429, result: 'x' }, { stop_reason: 'refusal' })
  await lancer(['M37'], true)
  const b = page.locator('.execution .bandeau').filter({ hasText: 'En pause.' })
  await expect(b).toContainText('limite', { timeout: 60_000 }); await photo('69-pause')
  await b.getByRole('button', { name: 'Reprendre' }).click()
  await expect(page.getByText('Arrêtée par un filtre de sécurité').first()).toBeVisible({ timeout: 60_000 }); await sansMotCoupe(); await photo('70-filtre')
  await page.getByRole('button', { name: 'Décider de la suite' }).click()
  const d = page.getByRole('dialog')
  await expect(d.getByRole('button', { name: 'Relancer cette tâche' })).toBeVisible(); await photo('71-filtre-tache')
  await d.getByRole('button', { name: 'La clore à la main' }).click()
  await page.getByLabel(/Ce qui a été fait à la main/).fill('Lu par une personne'); await page.getByRole('button', { name: 'Clore la tâche' }).click()
  await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée/, { timeout: 30_000 })
})

test('fenêtre étroite : le passage passe au-dessus, rien ne s’écrase', async () => {
  await page.setViewportSize({ width: 420, height: 800 })
  await page.goto(`${base}/agents?vue=propositions&rubrique=releves`); await expect(page.locator('.fiche-a-lire').first()).toBeVisible(); await sansMotCoupe(); await photo('72-relecture-etroit')
})
