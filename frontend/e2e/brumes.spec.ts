import { expect, test, type Page } from '@playwright/test'
import { mkdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const LOT = join(import.meta.dirname, '..', '..', 'fixtures', 'brumes')
const MDP = 'essai-fictif-12'
const captures = process.env.CC_CAPTURES
if (captures) mkdirSync(captures, { recursive: true })
const photo = async (p: Page, nom: string) => { if (captures) { await p.waitForTimeout(350); await p.screenshot({ path: join(captures, `${nom}.png`) }) } }

test.describe.configure({ mode: 'serial' })
let page: Page
let dossier = ''
const erreurs: string[] = []
test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  page.on('pageerror', (e) => erreurs.push(String(e)))
  page.on('console', (m) => { if (m.type() === 'error' && !/status of (401|404|409|422)/.test(m.text())) erreurs.push(m.text()) })
  // Aucune requête ne doit quitter l'origine de l'application.
  page.on('request', (r) => { if (!/^(blob:|data:)/.test(r.url()) && new URL(r.url()).origin !== new URL(process.env.CC_URL!).origin) erreurs.push(`requête externe : ${r.url()}`) })
  page.on('dialog', (d) => { erreurs.push(`fenêtre native : ${d.type()}`); void d.dismiss() })
})
test.afterAll(async () => { await page.close(); expect(erreurs).toEqual([]) })

const op = (k: string) => page.locator(`#op-${k}`)
const enregistrer = async (id: string) => { await page.getByRole('button', { name: new RegExp(`(Enregistrer|Exécuter|Enregistrer la correction) ${id.replace('.', '\\.')}$`) }).click(); await expect(page.locator('.annonces')).toContainText(`${id} enregistrée`) }

test('premier compte, puis connexion', async () => {
  await page.goto('/')
  await expect(page.getByText("Aucun compte n'existe encore")).toBeVisible()
  await photo(page, '01-premier-compte')
  await page.getByLabel('Nom affiché').fill('Analyste fictif')
  await page.getByLabel('Identifiant').fill('analyste')
  await page.getByLabel('Mot de passe (requis)').fill(MDP)
  await page.getByLabel('Mot de passe, une seconde fois').fill(MDP)
  await page.getByRole('button', { name: 'Créer le compte' }).click()
  await expect(page.getByRole('heading', { name: 'Dossiers' })).toBeVisible()
  await page.getByRole('button', { name: 'Se déconnecter' }).click()
  await page.getByLabel('Identifiant').fill('analyste')
  await page.getByLabel('Mot de passe').fill('mauvais-mot-de-passe')
  await page.getByRole('button', { name: 'Se connecter' }).click()
  await expect(page.getByRole('alert')).toContainText("Identifiant de l'incident")
  await page.getByLabel('Mot de passe').fill(MDP)
  await page.getByRole('button', { name: 'Se connecter' }).click()
  await expect(page.getByRole('heading', { name: 'Dossiers' })).toBeVisible()
})

test('dossier, puis import des cinq pièces, du doublon et de la pièce réservée', async () => {
  await page.getByRole('button', { name: 'Nouveau dossier' }).click()
  await page.getByLabel('Pseudonyme du dossier').fill('Passerelle, exercice')
  await page.getByLabel('Question', { exact: true }).fill('La silhouette filmée à la passerelle peut-elle être R après son passage au hall ?')
  await page.getByLabel('Dossier fictif').check()
  await page.getByRole('button', { name: 'Créer le dossier' }).click()
  await expect(page.getByRole('heading', { name: 'Tableau de bord' })).toBeVisible()
  dossier = new URL(page.url()).pathname
  await page.getByRole('link', { name: 'Bibliothèque' }).click()
  await page.getByText('Réglages appliqués à ces fichiers').click()
  await page.getByLabel("Droit d'usage").selectOption('autorise')
  const fichiers = [1, 2, 3, 4, 5].map((i) => join(LOT, 'lot-01', `S00${i}.txt`))
  await page.getByLabel('Fichiers à importer').setInputFiles([...fichiers, fichiers[0]])
  await expect(page.getByText('Import terminé')).toBeVisible()
  await expect(page.getByText('Doublon : mêmes octets')).toBeVisible()
  await expect(page.locator('table.pieces tbody tr')).toHaveCount(5)
  await page.getByLabel('Réserver ces pièces').check()
  await page.getByLabel('Fichiers à importer').setInputFiles({ name: 'registre-revelateur.txt', mimeType: 'text/plain', buffer: readFileSync(join(LOT, 'lot-02', 'S006.txt')) })
  await expect(page.getByText('Réservée sous R01')).toBeVisible()
  await expect(page.locator('table.pieces tbody tr')).toHaveCount(5)
  await photo(page, '02-bibliotheque')
  await page.reload()
  await expect(page.getByText('registre-revelateur')).toHaveCount(0)
})

test('assertion depuis une sélection, puis retour exact au passage', async () => {
  await page.getByRole('link', { name: 'S001.txt' }).click()
  const ligne = page.locator('[data-repere="L02"] [data-texte]')
  await expect(ligne).toContainText('21 h 00 min 15 s')
  // Sélection réelle au clavier et à la souris : du début de « entre » à la fin de « 15 s ».
  await ligne.evaluate((e) => { const t = e.firstChild as Text, d = t.data.indexOf('entre'), f = t.data.indexOf('15 s') + 4, r = document.createRange(); r.setStart(t, d); r.setEnd(t, f); const s = getSelection()!; s.removeAllRanges(); s.addRange(r); document.dispatchEvent(new MouseEvent('mouseup', { bubbles: true })) })
  await expect(page.locator('.selection-courante code')).toHaveText(/^S001@1:L02\[\d+:\d+\]$/)
  const ref = (await page.locator('.selection-courante code').textContent())!
  await page.keyboard.press('a')
  const panneau = page.getByLabel('Nouvelle assertion')
  await expect(panneau.locator('blockquote')).toHaveText(/^entre 20 h 59 min 45 s et 21 h 00 min 15 s$/)
  await panneau.getByLabel('Qui parle ou écrit').fill('constat')
  await panneau.getByLabel('Ce que le passage dit').fill('Le franchissement du repère A est situé entre deux heures du port')
  await panneau.getByLabel('Nature').selectOption('mesure')
  await panneau.getByLabel('Polarité').selectOption('affirmative')
  await panneau.getByLabel('Certitude').selectOption('ferme')
  await photo(page, '03-lecteur-assertion')
  await panneau.getByRole('button', { name: "Enregistrer l'assertion" }).click()
  await expect(panneau.getByText('Enregistrée :')).toBeVisible()
  await expect(page.locator('[data-repere="L02"] .usages')).toContainText('A001')
  await panneau.getByRole('button', { name: 'Fermer le panneau' }).click()

  await page.getByRole('link', { name: 'Assertions' }).click()
  await page.getByRole('button', { name: 'A001', exact: true }).click()
  const volet = page.getByRole('complementary', { name: 'Preuve A001' })
  await expect(volet).toContainText('À examiner')
  await volet.getByRole('button', { name: 'Approuver' }).click()
  await page.getByLabel('Motif de la décision').fill('Relue sur la pièce')
  await page.getByRole('dialog').getByRole('button', { name: 'Approuver' }).click()
  await expect(volet).toContainText('Approuvée')
  await volet.locator('.source-citation .ref').click()
  await page.getByRole('link', { name: 'Ouvrir dans la pièce' }).click()
  await expect(page).toHaveURL(/pieces\/S001\?rep=L02/)
  await expect(page.locator('[data-repere="L02"]')).toHaveClass(/choisie/)
  await expect(page.locator('[data-repere="L02"] mark.cite')).toContainText('20 h 59 min 45 s')
  expect(ref).toContain('S001@1:L02')
  // Ni extrait ni nom dans l'adresse ou le titre de fenêtre.
  expect(decodeURIComponent(page.url())).not.toMatch(/franchit|manteau|constat/i)
  expect(await page.title()).toBe('S001 · Cold Case')
})

test('trajet : formulaire généré, refus lisible, calcul, variante et rechargement', async () => {
  await page.goto(`${dossier}/methode/M20?fiche=nouvelle`)
  const f = op('1')
  const depart = f.locator('fieldset', { has: page.locator('> legend', { hasText: 'Départ' }) })
  const arrivee = f.locator('fieldset', { has: page.locator('> legend', { hasText: 'Arrivée observée' }) })
  const duree = f.locator('fieldset', { has: page.locator('> legend', { hasText: /^Durée/ }) })
  await depart.getByLabel('Au plus tôt').fill('20 h 59 min 45 s'); await depart.getByLabel('Au plus tard').fill('21 h 00 min 15 s'); await depart.getByLabel('Passage source').fill('S001@1:L02')
  await duree.getByLabel('Distance (m)').fill('810'); await duree.getByLabel('Vitesse moyenne maximale (m/s)').fill('1,80'); await duree.getByLabel('Sans maximum').check()
  await duree.getByLabel('Passage source').fill('S005@1:L01'); await duree.getByLabel('Passage qui donne la vitesse').fill('S005@1:L02')
  await arrivee.getByLabel('Au plus tôt').fill('21 h 04 min 30 s'); await arrivee.getByLabel('Au plus tard').fill('pas une heure')
  await page.getByRole('button', { name: 'Enregistrer M20.1' }).click()
  await expect(arrivee.locator('.erreur-champ')).toBeVisible()
  await arrivee.getByLabel('Au plus tard').fill('21 h 04 min 30 s'); await arrivee.getByLabel('Passage source').fill('S002@1:L02')
  await expect(arrivee.locator('.apercu-citation')).toContainText('Heure incrustée')
  await photo(page, '04-formulaire-trajet')
  await page.getByRole('button', { name: 'Enregistrer M20.1' }).click()
  // L'heure vient d'une horloge jamais contrôlée : le serveur la prend comme hypothèse déclarée ou l'accepte avec sa réserve.
  await expect(page.locator('.fiches')).toContainText('M20-01')
  for (const k of ['2', '3', '4']) await enregistrer(`M20.${k}`)
  await expect(page.locator('.calcul .phrase')).toContainText('il manque 2 min 45 s')
  await photo(page, '05-trajet-resultat')
  await page.reload()
  await expect(page.locator('.calcul .phrase')).toContainText('il manque 2 min 45 s')
  // Sous un retard supposé de la caméra, la variante devient compatible et l'originale ne change pas.
  await page.getByRole('button', { name: 'Copier en variante' }).click()
  await expect(page.getByText('Variante de M20-01')).toBeVisible()
  await expect(depart.getByLabel('Au plus tôt')).toHaveValue('20 h 59 min 45 s')
  await arrivee.getByLabel('Au plus tôt').fill('21 h 07 min 15 s'); await arrivee.getByLabel('Au plus tard').fill('21 h 07 min 45 s'); await arrivee.getByLabel('Passage source').fill(''); await arrivee.getByLabel('Hypothèse').check()
  await enregistrer('M20.1'); for (const k of ['2', '3', '4']) await enregistrer(`M20.${k}`)
  await expect(page.locator('.calcul .phrase')).toContainText('Réalisable sous ces bornes')
  await page.getByLabel('Comparer avec').selectOption('M20-01')
  await expect(page.locator('.comparatif')).toContainText('Incompatible')
  await photo(page, '06-trajet-variante')
})

test('prédiction : gel, puis révélation, deux gestes confirmés', async () => {
  await page.goto(`${dossier}/methode/M37?fiche=nouvelle`)
  const c = page.locator('.operation.ouverte')
  await c.getByLabel('Question').first().fill('La silhouette en B peut-elle être R ?')
  const remplir = async (l: Record<string, string>) => { for (const [k, v] of Object.entries(l)) await c.getByLabel(k, { exact: false }).first().fill(v) }
  await remplir({ Proposition: 'R a marché de A à B', Contraire: 'Une autre personne est passée en B', Objet: 'silhouette', Lieu: 'repère B', Période: 'la soirée' })
  await photo(page, '07-hypotheses-saisie')
  await enregistrer('M37.1')
  // Les branches sont écrites par l'API, comme le ferait un second poste : l'écran ouvert se met à jour seul.
  const r = await page.evaluate(async (d) => {
    const s = await (await fetch('/api/v1/session')).json(), cas = d.split('/')[2]
    const op = async (m: string, k: number, donnees: unknown, artefact: string | null) => { const x = await fetch(`/api/v1/cases/${cas}/modules/${m}/operations/${k}`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: JSON.stringify({ donnees, artefact }) }); if (!x.ok) throw new Error(await x.text()); return x.json() }
    await op('M37', 2, { dimensions: [{ nom: 'personne', valeurs: ['r', 'autre'], change_prediction: 'continuité des images' }] }, 'M37-01')
    await op('M37', 3, { branches: [{ nom: 'marche', proposition: 'R a marché de A à B', conditions: { personne: ['r'] } }, { nom: 'autre', proposition: 'Une autre personne est passée en B', conditions: { personne: ['autre'] } }] }, 'M37-01')
    await op('M37', 5, { fiches: ['marche', 'autre'].map((branche) => ({ branche, argument: "compatible avec l'image", objection: 'visage masqué', refutation: 'séquence continue' })) }, 'M37-01')
    const p = await op('M39', 1, { question: 'Quel était le retard de la caméra de B ?', conditions_communes: 'même heure de référence', attentes: [{ hypothese: 'H01', attendu: "retard d'au moins 165 s" }, { hypothese: 'H02', attendu: 'retard quelconque' }] }, null)
    await op('M39', 2, { support: "registre d'horloge", zone: 'caméra de B', periode: 'la séquence', critere: 'retard en secondes, seuil 165 s', facteurs_inutilisables: ['période non couverte'], reserve: 'R01' }, p.code)
    await op('M39', 3, { si_favorable: 'Au moins une combinaison devient possible', si_defavorable: 'La marche demeure incompatible', si_inexploitable: 'Garder les variantes ouvertes' }, p.code)
    return p.code
  }, dossier)
  expect(r).toBe('M39-01')
  await page.getByRole('link', { name: 'Hypothèses' }).click()
  await expect(page.getByText('Une autre personne est passée en B')).toBeVisible()
  await photo(page, '08-hypotheses')
  await page.getByRole('link', { name: 'Pistes et prédictions' }).click()
  await expect(page.getByRole('button', { name: 'Révéler la pièce' })).toBeDisabled()
  await page.getByRole('button', { name: 'Geler la prédiction' }).click()
  const d = page.getByRole('dialog')
  await expect(d.getByRole('button', { name: 'Geler', exact: true })).toBeDisabled()
  await d.getByLabel("J'ai relu les trois issues").check()
  await photo(page, '09-gel')
  await d.getByRole('button', { name: 'Geler', exact: true }).click()
  await expect(page.locator('.test > header')).toContainText('Gelé')
  await expect(page.locator('.test > header')).toContainText('Prospective')
  await page.reload()
  await expect(page.locator('.test > header')).toContainText('Gelé')
  await page.getByRole('button', { name: 'Révéler la pièce' }).click()
  await page.getByRole('dialog').getByLabel('Je comprends').check()
  await page.getByRole('dialog').getByRole('button', { name: 'Révéler la pièce' }).click()
  await expect(page.getByRole('complementary', { name: 'Preuve S006' })).toBeVisible()
  await photo(page, '10-pistes-revelation')
  await page.getByRole('link', { name: 'Tableau de bord' }).click()
  await page.getByRole('link', { name: /à réexaminer/ }).first().click()
  await expect(page.getByRole('region', { name: 'À réexaminer' })).toContainText('T01')
})
