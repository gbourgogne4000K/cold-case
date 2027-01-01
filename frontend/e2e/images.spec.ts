import { expect, test, type Locator } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { readdirSync, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Un croquis inventé : masquer, vérifier, confirmer, choisir, accorder, puis retrouver la zone citée au bon endroit. La commande `claude` est un double. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES, racine = join(dirname(fileURLToPath(import.meta.url)), '..', '..')

test('Une image préparée, jointe à une lecture, de la pièce à la zone citée', async ({ page }) => {
  const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`) }) } }
  await page.goto('/')
  await page.getByRole('heading').first().waitFor()
  await page.getByLabel('Identifiant').fill('analyste')
  const creer = page.getByRole('button', { name: 'Créer le compte' })
  if (await creer.isVisible()) { await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
  await page.goto('/comptes')
  const ligne = page.locator('.fournisseur').filter({ hasText: 'Claude, avec votre abonnement' })
  await ligne.getByLabel('Actif').check(); await ligne.getByRole('button', { name: 'Enregistrer' }).click()
  await expect(ligne.getByText('Disponible', { exact: true })).toBeVisible()
  await page.goto('/')
  await page.getByRole('button', { name: /Nouveau dossier/ }).first().click()
  const n = page.getByRole('dialog')
  await n.getByLabel(/Pseudonyme/).fill('Dossier images'); await n.getByLabel('Traitement').selectOption('distant'); await n.getByRole('button', { name: 'Créer le dossier' }).click()
  await page.waitForURL(/\/d\//)
  const base = new URL(page.url()).pathname.split('/').slice(0, 3).join('/')

  // Croquis dessiné sur place : un bonhomme à gauche, une barque bleue à 60-80 % et 50-60 %.
  const dessin = await page.evaluate(() => {
    const c = document.createElement('canvas'); c.width = 800; c.height = 600
    const x = c.getContext('2d')!
    x.fillStyle = '#fbfaf0'; x.fillRect(0, 0, 800, 600); x.fillStyle = '#1b3fc8'; x.fillRect(480, 300, 160, 60); x.fillStyle = '#8a6d3b'; x.fillRect(0, 360, 800, 10)
    x.fillStyle = '#e0a080'; x.beginPath(); x.arc(180, 180, 60, 0, 7); x.fill(); x.fillStyle = '#222'; x.fillRect(155, 165, 12, 12); x.fillRect(193, 165, 12, 12)
    return c.toDataURL('image/png').split(',')[1]
  })
  await page.goto(`${base}/pieces`)
  await page.locator('input[type=file]').first().setInputFiles({ name: 'croquis.png', mimeType: 'image/png', buffer: Buffer.from(dessin, 'base64') })
  await expect(page.getByText(/Import terminé/)).toBeVisible()
  await page.goto(`${base}/pieces/S001`)
  await page.getByRole('button', { name: 'Préparer pour les agents' }).click()
  const d = page.getByRole('dialog')
  const fond = d.locator('.image-fond')
  await d.getByAltText('Pièce S001, à masquer').waitFor()
  await fond.scrollIntoViewIfNeeded()
  const b = (await fond.boundingBox())!, pos = (x: number, y: number) => [b.x + b.width * x, b.y + b.height * y] as const
  await page.mouse.move(...pos(0.1, 0.15)); await page.mouse.down(); await page.mouse.move(...pos(0.2, 0.3), { steps: 4 }); await page.mouse.move(...pos(0.35, 0.45), { steps: 4 }); await page.mouse.up()
  await expect(d.getByRole('status')).toHaveText(/^1\srectangle$/); await photo('50-masquer')
  // Au clavier aussi : ajouter, déplacer, enlever.
  await d.getByRole('button', { name: 'Ajouter un rectangle' }).click(); const r2 = d.getByRole('group', { name: /^Rectangle 2/ })
  const avant = (await r2.boundingBox())!.x; await r2.focus(); await page.keyboard.press('ArrowRight'); expect((await r2.boundingBox())!.x).toBeGreaterThan(avant); await page.keyboard.press('Delete')
  await expect(d.getByRole('status')).toHaveText(/^1\srectangle$/)
  await d.getByRole('button', { name: "Voir l'image qui partirait" }).click()
  await d.getByAltText("Image telle qu'elle partirait").waitFor()
  const garder = d.getByRole('button', { name: 'Garder cette image' })
  await expect(garder).toBeDisabled(); await photo('51-verifier')
  await d.getByLabel(/J'ai vérifié/).check(); await expect(garder).toBeDisabled()
  await d.getByLabel(/^Oui, si je la choisis/).check(); await d.getByLabel(/Droit d'usage/).selectOption('autorise')
  await garder.scrollIntoViewIfNeeded(); await photo('52-confirmer'); await garder.click()
  await expect(page.locator('.volet')).toContainText('S002'); await photo('53-piece-prete')

  await page.goto(`${base}/agents?commande=TRACES`)
  await page.getByLabel('Qui fait les lectures').selectOption('claude_code')
  await page.getByText(/^Images jointes : aucune/).click(); await page.locator('.choix-images').getByLabel(/S002/).check()
  await expect(page.getByText('Images jointes : S002')).toBeVisible(); await photo('54-choisir')
  await page.getByRole('button', { name: 'Voir le plan' }).click()
  await expect(page.getByRole('dialog')).toContainText('S001 par S002')   // l'original, lui, ne part pas
  await page.getByRole('dialog').getByRole('button', { name: /^Préparer/ }).click()
  await page.getByRole('button', { name: /^Lire ce qui par/ }).click()
  const e = page.getByRole('dialog')
  await expect(e).toContainText('ne lit pas les images')
  const vue = e.getByAltText("S002, telle qu'elle part").first(); await vue.scrollIntoViewIfNeeded()
  await expect.poll(() => vue.evaluate((i: HTMLImageElement) => i.naturalWidth)).toBe(800); await photo('55-apercu-envoi')
  const empreinte = await page.evaluate(async (u) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', await (await fetch(u)).arrayBuffer()))].map((x) => x.toString(16).padStart(2, '0')).join(''), await vue.getAttribute('src') as string)
  await e.getByLabel(/J'ai lu ce contenu/).check(); await e.getByRole('button', { name: "Autoriser l'envoi" }).click()
  await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée|Partielle/, { timeout: 60_000 })
  // Ce que le double a reçu est ce qui vient d'être montré.
  const faux = process.env.CC_FAUX_CLAUDE!
  const recues = readdirSync(faux).filter((f) => f.startsWith('recu-')).flatMap((f) => (JSON.parse(readFileSync(join(faux, f), 'utf8')) as { images: { sha256: string }[] }).images)
  expect(recues.length).toBeGreaterThan(0); expect(new Set(recues.map((x) => x.sha256))).toEqual(new Set([empreinte]))

  // La zone citée se voit sur l'image avant même la relecture, puis sur la pièce une fois la proposition approuvée. Toujours au bon endroit.
  const surLaBarque = async (zone: Locator, image: Locator) => {
    const z = (await zone.boundingBox())!, i = (await image.boundingBox())!
    for (const [vu, voulu] of [[(z.x - i.x) / i.width, 0.6], [(z.y - i.y) / i.height, 0.5], [z.width / i.width, 0.2], [z.height / i.height, 0.1]]) expect(Math.abs(vu - voulu)).toBeLessThan(0.02)
  }
  await page.goto(`${base}/agents`)
  await page.getByRole('tab', { name: /Propositions/ }).click()
  await page.getByRole('button', { name: 'S002@1:img1#zone=60/50/20/10' }).first().click()
  const volet = page.locator('.volet')
  await volet.locator('.zone-montree').waitFor(); await surLaBarque(volet.locator('.zone-montree'), volet.getByRole('img')); await photo('56-zone-avant-relecture')
  for (const p of ['P001', 'P002']) {   // la seconde attend la première
    await page.locator('.proposition').filter({ has: page.getByText(p, { exact: true }) }).filter({ hasText: p === 'P001' ? 'une barque bleue' : 'La barque se voit' }).getByRole('button', { name: 'Approuver', exact: true }).click()
    await expect(page.getByText(new RegExp(`${p} : approuvée`))).toBeVisible()
  }
  await page.goto(`${base}/pieces/S002`)
  await surLaBarque(page.locator('.zone-citee').last(), page.getByAltText('Pièce S002'))
  await page.locator('.zone-citee').first().hover({ position: { x: 30, y: 30 } })   // le survol laisse voir l'image
  expect(await page.locator('.zone-citee').first().evaluate((e) => getComputedStyle(e).backgroundColor)).toMatch(/0\.24/); await photo('57-zone-sur-la-piece')

  // Une page de PDF se prépare de la même façon, avec son numéro.
  const pdf = execFileSync(join(racine, '.venv/bin/python'), ['-c', 'import sys;from tests.documents.fabrique import pdf,image;sys.stdout.buffer.write(pdf(["Une page.", image("PLAN DU QUAI")]))'], { cwd: racine, maxBuffer: 1 << 26 })
  await page.goto(`${base}/pieces`)
  await page.locator('input[type=file]').first().setInputFiles({ name: 'plan.pdf', mimeType: 'application/pdf', buffer: pdf })
  await expect(page.getByText(/Import terminé/)).toBeVisible()
  await page.goto(`${base}/pieces/S003`)
  await page.getByRole('button', { name: 'Préparer pour les agents' }).click()
  await d.getByLabel('Page').fill('2'); await d.getByAltText('Pièce S003, à masquer').waitFor()
  await d.getByRole('button', { name: 'Ajouter un rectangle' }).click(); await photo('58-page-de-pdf')
  await d.getByRole('button', { name: "Voir l'image qui partirait" }).click()
  await d.getByLabel(/J'ai vérifié/).check(); await d.getByLabel(/^Non, elle reste/).check(); await d.getByLabel(/Droit d'usage/).selectOption('restreint')
  await garder.click()
  await expect(page.locator('.volet')).toContainText('Image préparée de S003, page 2')
})
