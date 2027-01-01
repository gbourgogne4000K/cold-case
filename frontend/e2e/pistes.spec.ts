import { expect, test } from '@playwright/test'
import { join } from 'node:path'

/** Première démonstration du complément V1.1 : cinquième objet sans résultat, retour à la demande, puis annexe qui comble la lacune. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES
test('réponse manquante, piste, décision, annexe, sans réécrire le passé', async ({ page }) => {
  test.setTimeout(120_000)
  const erreurs: string[] = []
  page.on('pageerror', (e) => erreurs.push(String(e)))
  const photo = async (n: string) => { if (captures) { await page.waitForTimeout(400); await page.screenshot({ path: join(captures, `${n}.png`) }) } }
  await page.goto('/')
  await page.getByRole('heading').first().waitFor()
  await page.getByLabel('Identifiant').fill('analyste')
  const creer = page.getByRole('button', { name: 'Créer le compte' })
  if (await creer.isVisible()) { await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
  const appel = (m: string, c: string, corps?: unknown) => page.evaluate(async ([m, c, b]) => {
    const s = await (await fetch('/api/v1/session')).json(), r = await fetch(`/api/v1${c}`, { method: m as string, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: m === 'GET' ? undefined : JSON.stringify(b ?? {}) })
    const j = await r.json(); if (!r.ok) throw new Error(JSON.stringify(j)); return j
  }, [m, c, corps] as [string, string, unknown])
  const importer = (id: string, nom: string, texte: string) => page.evaluate(async ([id, nom, texte]) => {
    const s = await (await fetch('/api/v1/session')).json(), f = new FormData(); f.append('fichier', new File([texte], nom)); f.append('infos', '{"droit":"autorise"}')
    const r = await fetch(`/api/v1/cases/${id}/imports`, { method: 'POST', headers: { 'X-CSRF-Token': s.csrf }, body: f }); if (!r.ok) throw new Error(await r.text())
  }, [id, nom, texte])
  const { id } = await appel('POST', '/cases', { pseudonyme: 'Cinq objets, exercice', question: 'Que disent les fibres ?', fictif: true })
  await importer(id, 'demande.txt', 'L01 : Affaire 24-117. Comparer les fibres des objets A, B, C, D et E.')
  await importer(id, 'rapport.txt', 'L01 : Affaire 24-117, rapport terminé.\nL02 : Objet A : fibres indistinctes.\nL03 : Objet B : fibres indistinctes.\nL04 : Objet C : fibres indistinctes.\nL05 : Objet D : aucune fibre relevée.\nL06 : Objet E : voir annexe 7.')
  const op = (k: number, donnees: unknown, artefact: string | null = null) => appel('POST', `/cases/${id}/modules/X01/operations/${k}`, { donnees, artefact })
  const rep = (i: string, objet: string, citation: string, nature: string, contenu: string, plus = {}) => ({ id: i, objet, citation, nature, contenu, affaire: '24-117', ...plus })
  const reps = [rep('ra', 'A', 'S002@1:L02', 'resultat', 'fibres indistinctes'), rep('rb', 'B', 'S002@1:L03', 'resultat', 'fibres indistinctes'), rep('rc', 'C', 'S002@1:L04', 'resultat', 'fibres indistinctes'), rep('rd', 'D', 'S002@1:L05', 'resultat_negatif', 'aucune fibre relevée'), rep('re', 'E', 'S002@1:L06', 'renvoi', 'voir annexe 7', { renvoi_vers: 'annexe 7' })]
  const f = (await op(1, { question: 'Comparer les fibres des cinq objets', affaire: '24-117', depositaire: 'laboratoire', lignes: [...'ABCDE'].map((o) => ({ id: o.toLowerCase(), objet: o, citation: 'S001@1:L01' })) })).code
  await op(2, { reponses: reps, cloture: 'S002@1:L01' }, f); await op(3, {}, f); await op(4, {}, f)

  await page.goto(`/d/${id}`)
  await expect(page.getByRole('heading', { name: 'Pistes à vérifier' })).toBeVisible(); await photo('31-tableau-pistes')
  await page.goto(`/d/${id}/methode/X01?fiche=${f}`)
  await expect(page.getByText('4 sur 5 présentent un résultat explicite.').first()).toBeVisible(); await photo('32-x01-cinq-objets')
  await page.getByRole('link', { name: 'Pistes à vérifier' }).first().click()
  const piste = page.locator('.piste').first()
  await expect(piste).toContainText('Obtenir ou retrouver « annexe 7 »'); await expect(piste).toContainText('Cela ne dit pas que l\'opération n\'a pas été faite'); await photo('33-pistes-a-verifier')
  // Chaque prémisse rouvre son passage : ici la demande initiale.
  await piste.getByRole('button', { name: 'S001@1:L01' }).first().click()
  await expect(page.locator('.volet')).toContainText('Comparer les fibres des objets'); await page.keyboard.press('Escape')
  // Une piste ne s'écarte pas sans dire ce qui la rouvrirait.
  await piste.getByRole('button', { name: 'Mettre en attente' }).click()
  const dlg = page.getByRole('dialog')
  await dlg.getByLabel('Motif').fill('Annexe demandée au laboratoire'); await expect(dlg.getByRole('button', { name: 'Mettre en attente' })).toBeDisabled()
  await dlg.getByLabel('Ce qui la rouvrirait').fill('Arrivée de l’annexe 7'); await dlg.getByRole('button', { name: 'Mettre en attente' }).click()
  await expect(page.locator('.piste header').filter({ hasText: 'En attente' }).first()).toBeVisible()
  await importer(id, 'annexe7.txt', 'L01 : Affaire 24-117, annexe 7. Objet E : fibres différentes.')
  await op(2, { reponses: [...reps, rep('r7', 'E', 'S003@1:L01', 'resultat', 'fibres différentes')], cloture: 'S002@1:L01' }, f); await op(3, {}, f); await op(4, {}, f)
  await page.reload()
  await expect(page.locator('.piste').first()).toContainText('Réponse arrivée'); await expect(page.locator('.piste').first()).toContainText('À revoir'); await photo('34-piste-comblee')
  await page.goto(`/d/${id}/administration`)
  const x = page.getByRole('checkbox', { name: /X01/ }); await expect(x).toBeChecked(); await x.click(); await expect(x).not.toBeChecked()
  await page.goto(`/d/${id}/methode`); await expect(page.getByText('Désactivée dans ce dossier')).toBeVisible()
  expect(erreurs).toEqual([])
})
