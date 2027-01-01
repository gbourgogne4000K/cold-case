import { expect, test } from '@playwright/test'
import { join } from 'node:path'

/** Un dossier non fictif confié à Claude par Claude Code : activation, import, plan, lecture de ce qui part, accord, propositions. La commande `claude` est un double. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES

test('Claude avec l’abonnement du poste, de l’activation aux propositions', async ({ page }) => {
  const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`), fullPage: true }) } }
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
  await expect(ligne.getByText('Disponible', { exact: true })).toBeVisible(); await photo('40-claude-active')

  await page.goto('/')
  await page.getByRole('button', { name: /Nouveau dossier/ }).first().click()
  const n = page.getByRole('dialog')
  await n.getByLabel(/Pseudonyme/).fill('Dossier essai'); await n.getByLabel('Traitement').selectOption('distant'); await n.getByRole('button', { name: 'Créer le dossier' }).click()
  await page.waitForURL(/\/d\//)
  const base = new URL(page.url()).pathname.split('/').slice(0, 3).join('/')
  await page.goto(`${base}/pieces`)
  await page.getByText(/^Réglages appliqués/).click(); await page.getByLabel(/Les agents peuvent lire/).check()
  await expect(page.getByText(/lisibles par les agents/).first()).toBeVisible(); await photo('41-claude-import')
  await page.locator('input[type=file]').first().setInputFiles({ name: 'a.txt', mimeType: 'text/plain', buffer: Buffer.from('La barque part à 21 h 07.\nLe quai est vide.\nYannig Trevalec dort. On réveille Trevalec.\nLe chien Filou aboie.\n') })
  await expect(page.getByText(/Import terminé/)).toBeVisible()

  await page.goto(`${base}/agents?commande=LOT`)
  await page.getByLabel('Qui fait les lectures').selectOption('claude_code')
  await page.getByRole('button', { name: 'Voir le plan' }).click()
  await page.getByRole('dialog').getByRole('button', { name: /^Préparer/ }).click()
  await page.getByRole('button', { name: /^Lire ce qui par/ }).click()
  const d = page.getByRole('dialog')
  await expect(d).toContainText('La barque part à 21 h 07.')
  // Trois termes en clair : rien ne peut partir avant qu'ils soient traités, sur place.
  await expect(d).toContainText('3 noms ou identifiants à traiter'); await expect(d).toContainText('Ce repérage laisse passer des noms. Relisez aussi le texte vous-même.')
  await expect(d.getByLabel(/J'ai lu ce contenu/)).toBeDisabled(); await photo('42a-claude-noms')
  await d.getByLabel('Yannig Trevalec', { exact: true }).check(); await d.getByLabel('Trevalec', { exact: true }).check()
  await d.getByRole('button', { name: 'Remplacer la sélection (2)' }).click()
  await expect(d).toContainText('1 nom ou identifiant à traiter')
  await d.getByRole('button', { name: "Ce n'est pas une donnée personnelle" }).click()
  await expect(d.getByText(/à traiter avant l'envoi/)).toHaveCount(0)
  await expect(d).toContainText('P-01 dort. On réveille P-01.'); await expect(d).not.toContainText('Trevalec'); await photo('42-claude-accord')
  await d.getByLabel(/J'ai lu ce contenu/).check(); await d.getByRole('button', { name: "Autoriser l'envoi" }).click()
  await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée|Partielle/, { timeout: 60_000 })
  await page.getByRole('tab', { name: /Propositions/ }).click()
  await page.getByRole('button', { name: 'Examiner' }).first().click()
  await expect(page.locator('.proposition').first()).toContainText('Relevé du double de test'); await photo('43-claude-proposition')

  await page.getByRole('tab', { name: 'Noms à protéger' }).click()
  await page.getByText('Remplacés par un code (2)').click(); await page.getByText('Déclarés sans donnée personnelle (1)').click(); await photo('44-noms-a-proteger')
  await page.locator('.termes-faits li').filter({ hasText: 'Filou' }).getByRole('button', { name: 'Annuler' }).click()
  await expect(page.locator('.termes')).toContainText('Filou'); await page.setViewportSize({ width: 420, height: 800 }); await photo('45-noms-etroit')
})
