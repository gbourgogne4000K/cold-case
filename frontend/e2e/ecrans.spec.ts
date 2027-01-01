import { expect, test, type Page } from '@playwright/test'
import { execFileSync } from 'node:child_process'
import { existsSync, mkdirSync } from 'node:fs'
import { join } from 'node:path'

const racine = join(import.meta.dirname, '..', '..'), MDP = 'essai-fictif-12'
const captures = process.env.CC_CAPTURES
if (captures) mkdirSync(captures, { recursive: true })
const photo = async (p: Page, nom: string) => { if (captures) { await p.locator('.chargement').first().waitFor({ state: 'detached' }).catch(() => {}); await p.waitForTimeout(400); await p.screenshot({ path: join(captures, `${nom}.png`) }) } }
const ECRANS = ['', '/methode', '/pieces', '/recherche', '/assertions', '/recits', '/chronologie', '/graphe', '/reconstitution', '/medias', '/matiere', '/hypotheses', '/pistes', '/agents', '/journal', '/administration']

test.describe.configure({ mode: 'serial' })
let page: Page, base = ''
const erreurs: string[] = []
let attendues = /status of (401|404|409|422)/
test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  page.on('pageerror', (e) => erreurs.push(`${page.url()} ${e}`))
  page.on('console', (m) => { if (m.type() === 'error' && !attendues.test(m.text())) erreurs.push(`${page.url()} ${m.text()}`) })
  page.on('request', (r) => { if (!/^(blob:|data:)/.test(r.url()) && new URL(r.url()).origin !== new URL(process.env.CC_URL!).origin) erreurs.push(`requête externe : ${r.url()}`) })
  await page.goto('/')
  await page.getByRole('heading').first().waitFor()
  if (await page.getByRole('button', { name: 'Créer le compte' }).isVisible()) { await page.getByLabel('Identifiant').fill('analyste'); await page.getByLabel('Mot de passe (requis)').fill(MDP); await page.getByLabel('Mot de passe, une seconde fois').fill(MDP); await page.getByRole('button', { name: 'Créer le compte' }).click() }
  else { await page.getByLabel('Identifiant').fill('analyste'); await page.getByLabel('Mot de passe').fill(MDP); await page.getByRole('button', { name: 'Se connecter' }).click() }
  await page.getByRole('heading', { name: 'Dossiers' }).waitFor()
})
test.afterAll(async () => { await page.close(); expect(erreurs).toEqual([]) })

/** Appels directs de l'API, pour monter un dossier riche avant d'en regarder les écrans. */
const api = (chemin: string, corps?: unknown, methode = 'POST') => page.evaluate(async ([c, b, m, d]) => {
  const s = await (await fetch('/api/v1/session')).json(), r = await fetch(`/api/v1/cases/${d.split('/')[2]}${c}`, { method: m, headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': s.csrf }, body: m === 'GET' ? undefined : JSON.stringify(b ?? {}) })
  const j = await r.json(); if (!r.ok) throw new Error(JSON.stringify(j)); return j
}, [chemin, corps, methode, base] as [string, unknown, string, string])
const op = (id: string, donnees: unknown, artefact: string | null = null) => api(`/modules/${id.split('.')[0]}/operations/${id.split('.')[1]}`, { donnees, artefact })
const assertion = async (citation: string, enonce: string, locuteur: string) => {
  const f = (await op('M09.1', { citation, locuteur })).code
  await op('M09.2', { propositions: [{ enonce }] }, f); await op('M09.3', { codages: [{ rang: 1, nature: 'declaration' }] }, f); await op('M09.4', { attributs: [{ rang: 1, polarite: 'affirmative', certitude: 'approximative' }] }, f)
  return (await op('M09.5', {}, f)).crees[0] as string
}

test('démonstration ouverte puis garnie, tous les écrans vides puis pleins sans erreur', async () => {
  test.setTimeout(240_000)
  await page.getByRole('button', { name: 'Ouvrir le dossier de démonstration' }).click()
  await expect(page.getByRole('heading', { name: 'Tableau de bord' })).toBeVisible()
  base = new URL(page.url()).pathname
  const voir = async () => { for (const e of ECRANS) { await page.goto(`${base}${e}`); await expect(page.locator('h1')).toBeVisible(); await expect(page.locator('.chargement')).toHaveCount(0); expect(await page.locator('.ton-ecart[role=alert]').count(), e).toBe(0) } }
  await voir()
  const a1 = await assertion('S003@1:L01', 'Quelqu’un en manteau bleu a traversé la passerelle', 'W'), a2 = await assertion('S002@1:L01', 'Une silhouette en manteau gris à l’image franchit le repère B', 'constat')
  await assertion('S004@1:L01', 'Un manteau bleu a été vu sur la passerelle', 'journal')
  const g = (await op('M08.1', { information: 'Un manteau bleu sur la passerelle', maillons: [{ passage: 'S004@1:L01', reprend: ['S003@1:L01'], lien: 'certain', justification: 'S004@1:L02' }, { passage: 'S003@1:L01', premiere_observation: true }] })).code
  await op('M08.2', { familles: [{ racine: 'S003@1:L01', description: 'Déclaration de W' }] }, g)
  const d = (await op('M16.1', { a1, a2, criteres: ['entite', 'objet', 'etat', 'instant', 'unites', 'sens'].map((critere) => ({ critere, verdict: critere === 'instant' ? 'inconnu' : 'oui', motif: 'lu sur les pièces' })) })).code
  await op('M16.2', { categorie: 'divergence', motif: "L'image est monochrome, la couleur grise n'est pas établie", autre_explication: "l'image ne rend pas la couleur du manteau" }, d)
  const O = '2026-03-02T00:00:00+01:00'
  const hor = (await op('M18.1', { nom: 'Caméra de B', date: '2026-03-02', fuseau: 'Europe/Paris', lectures: [{ cle: 'b', affichage: '21 h 04 min 30 s', libelle: 'passage en B', citation: 'S002@1:L02' }] }))
  const ev = await op('M19.1', { origine: O, actions: [{ libelle: 'Passage en A', lieu: 'hall', acteurs: ['R'], debut_min: '20 h 59 min 45 s', debut_max: '21 h 00 min 15 s', citation: 'S001@1:L02' }, { libelle: 'Passage filmé en B', lieu: 'passerelle', acteurs: ['silhouette'], debut_min: '21 h 04 min 30 s', debut_max: '21 h 04 min 30 s', citation: 'S002@1:L02', horloge: hor.crees[0] }, { libelle: 'Passage vu par W', lieu: 'passerelle', acteurs: ['W'], debut_min: '21 h 07', debut_max: '21 h 08', citation: 'S003@1:L02' }] })
  await op('M18.2', { hypothese: true, sens: 'retarde', ecart_min: '2 min 45 s', ecart_max: '3 min 15 s' }, hor.code); await op('M18.5', { evenements: [{ evenement: ev.crees[1] }] }, hor.code)
  const t = (await op('M20.1', { depart: { evenement: ev.crees[0] }, arrivee: { evenement: ev.crees[1] }, duree: { distance: '810', vitesse_max: '1,80', libre: true, citation: 'S005@1:L01', citation_vitesse: 'S005@1:L02' } })).code
  for (const k of [2, 3, 4]) await op(`M20.${k}`, {}, t)
  await op('M20.5', { parametre: 'decalage_arrivee', essais: ['-60', '60'] }, t)
  const v = (await op('M23.1', { oeil: { x: '0', y: '0', z: '1,60', hypothese: true }, cible: { x: '10', y: '0', z: '1,60', hypothese: true }, obstacles: [{ type: 'mur', nom: 'mur', de: ['6', '-5'], a: ['6', '5'], haut: '3', hypothese: true, ouvertures: [{ nom: 'baie', debut: '2/5', fin: '3/5', bas: '1', haut: '2' }] }, { type: 'boite', nom: 'kiosque', x_min: '2', x_max: '3', y_min: '1', y_max: '3', haut: '2,2', hypothese: true }] }).catch((e) => { throw new Error(`M23.1 ${e}`) })).code
  await op('M23.2', {}, v)
  await voir()
  await page.goto(base); await photo(page, '11-tableau-de-bord')
  await page.goto(`${base}/methode`); await photo(page, '12-methode')
  await page.goto(`${base}/chronologie`); await expect(page.locator('svg.viz .barre').first()).toBeVisible(); await photo(page, '13-chronologie')
  await page.goto(`${base}/graphe`); await expect(page.locator('.noeud').first()).toBeVisible(); await photo(page, '14-graphe')
  await page.goto(`${base}/recits`); await photo(page, '15-auditions-ecarts')
  await page.goto(`${base}/recits?vue=cote`); await page.getByLabel('Thème à synchroniser').fill('manteau'); await photo(page, '16-recits-cote-a-cote')
  await page.goto(`${base}/reconstitution?vue=vue`); await page.getByRole('button', { name: 'Ouvrir le volume 3D' }).click(); await expect(page.locator('.toile canvas')).toBeVisible(); await expect(page.getByText('Illustration, pas une observation').first()).toBeVisible()
  await page.getByRole('button', { name: 'kiosque', exact: true }).last().click(); await page.locator('.volume').scrollIntoViewIfNeeded(); await photo(page, '17-reconstitution-3d')
  await page.goto(`${base}/methode/M20?fiche=${t}`); await page.setViewportSize({ width: 1920, height: 1080 }); await photo(page, '18-trajet-1920'); await page.setViewportSize({ width: 1280, height: 800 })
  await page.goto(`${base}/recherche`); await page.getByLabel('Mots cherchés').fill('manteau'); await page.keyboard.press('Enter'); await expect(page.locator('.resultat')).toHaveCount(4); expect(page.url()).not.toContain('manteau'); await page.reload(); await expect(page.locator('.resultat')).toHaveCount(4); await photo(page, '19-recherche')
  await page.goto(`${base}/journal`); await photo(page, '20-journal')
})

test('les 52 modules proposent leurs cinq opérations dans un formulaire', async () => {
  test.setTimeout(300_000)
  for (let m = 1; m <= 52; m++) {
    const id = `M${String(m).padStart(2, '0')}`
    await page.goto(`${base}/methode/${id}?fiche=nouvelle`)
    await expect(page.locator('.operation')).toHaveCount(5)
    for (let k = 1; k <= 5; k++) {
      const o = page.locator(`#op-${k}`)
      if (!(await o.getAttribute('class'))!.includes('ouverte')) await o.locator('.tete-operation').click()
      await expect(o.locator('form'), `${id}.${k}`).toBeVisible()
      await expect(o.getByRole('button', { name: new RegExp(`${id}\\.${k}$`) })).toBeEnabled()
    }
  }
})

test('une extension disponible s\'ouvre avec la même fiche', async () => {
  await page.goto(`${base}/methode`); await page.getByRole('link', { name: /^X01/ }).click()
  await expect(page.locator('.operation')).toHaveCount(4); await expect(page.locator('#op-1 form')).toBeVisible()
})

test('pièces PDF, classeur, image, son et document : lecture, sélection, zone', async () => {
  const dossier = join(racine, 'var', 'e2e', 'pieces'); mkdirSync(dossier, { recursive: true })
  const python = process.env.CC_PYTHON ?? (existsSync(join(racine, '.venv/bin/python')) ? join(racine, '.venv/bin/python') : 'python3')
  execFileSync(python, ['-c', `import sys\nfrom pathlib import Path\nfrom tests.documents import fabrique as f\nd=Path(sys.argv[1])\nfor n,o in {"rapport.pdf":f.pdf(["Le registre indique 21 h 07 au kiosque.\\nAucune autre mention.","Seconde page du rapport."]),"table.xlsx":f.xlsx(),"vue.png":f.image("Entrée du hall"),"son.wav":f.wav(8),"note.docx":f.docx()}.items(): (d/n).write_bytes(o)`, dossier], { cwd: racine })
  await page.goto(`${base}/pieces`)
  await page.getByLabel('Fichiers à importer').setInputFiles(['rapport.pdf', 'table.xlsx', 'vue.png', 'son.wav', 'note.docx'].map((n) => join(dossier, n)))
  await expect(page.getByText('Import terminé')).toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.envois .ton-ecart')).toHaveCount(0)
  await page.getByRole('link', { name: 'rapport.pdf' }).click()
  await expect(page.locator('.page-pdf')).toHaveCount(2)
  await expect(page.locator('.page-pdf').first().locator('.chargement')).toHaveCount(0)
  await expect(page.locator('.feuille canvas')).toHaveCount(2)
  const mots = page.locator('.page-pdf').first().locator('[data-mot]')
  await expect(mots.first()).toBeVisible()
  const [a, b] = [(await mots.nth(3).boundingBox())!, (await mots.nth(5).boundingBox())!]
  await page.mouse.move(a.x + 1, a.y + a.height / 2); await page.mouse.down(); await page.mouse.move(b.x + b.width - 1, b.y + b.height / 2, { steps: 8 }); await page.mouse.up()
  await expect(page.locator('.selection-courante code')).toHaveText(/^S\d+@1:p1\[\d+:\d+\]$/); await expect(page.locator('.selection-courante .lecture')).toHaveText('21 h 07')
  await photo(page, '21-lecteur-pdf')
  await page.getByRole('button', { name: 'Zone', exact: true }).click()
  const f = (await page.locator('.feuille').first().boundingBox())!
  await page.mouse.move(f.x + 60, f.y + 60); await page.mouse.down(); await page.mouse.move(f.x + 300, f.y + 160, { steps: 5 }); await page.mouse.up()
  await expect(page.locator('.volet')).toContainText('Zone sélectionnée')
  await page.keyboard.press('Escape')
  await page.goto(`${base}/pieces`); await page.getByRole('link', { name: 'table.xlsx' }).click(); await page.locator('.classeur td button').first().click(); await expect(page.locator('.selection-courante code')).toContainText('!'); await photo(page, '22-lecteur-classeur')
  await page.goto(`${base}/pieces`); await page.getByRole('link', { name: 'vue.png' }).click(); await expect(page.locator('.image-fond img')).toBeVisible(); await page.getByRole('button', { name: 'Lire automatiquement' }).click(); await expect(page.locator('.unite .lecture').first()).toContainText('hall', { timeout: 60_000 }); await photo(page, '23-lecteur-image')
  await page.goto(`${base}/pieces`); await page.getByRole('link', { name: 'son.wav' }).click(); await expect(page.locator('audio')).toBeVisible(); await page.getByLabel('De (s)').fill('1,5'); await page.getByLabel('À (s)').fill('3'); await page.getByRole('button', { name: 'Enregistrer cet intervalle' }).click(); await expect(page.locator('.volet')).toContainText('1.5')
  await page.goto(`${base}/pieces`); await page.getByRole('link', { name: 'note.docx' }).click(); await expect(page.locator('.unite').first()).toContainText('porte')
})

test('conflit 409 comparé, puis choisi', async () => {
  await page.goto(`${base}/assertions`); await page.getByRole('button', { name: 'A001', exact: true }).click()
  await page.locator('.volet').getByRole('button', { name: 'Réviser' }).click()
  const d = page.getByRole('dialog')
  await d.getByLabel('Énoncé', { exact: false }).fill('Ma version de la proposition')
  // Pendant la saisie, une autre personne révise la même assertion.
  const o = (await api('/objects/A001', undefined, 'GET')) as { donnees: object; rev_courante: number }
  await api('/objects/A001/revisions', { donnees: { ...o.donnees, enonce: 'Version écrite par un collègue' }, rev_base: o.rev_courante, motif: 'autre poste' })
  await d.getByLabel('Motif de la révision').fill('précision'); await d.getByRole('button', { name: 'Enregistrer la révision' }).click()
  await expect(d.locator('.conflit')).toContainText('Version écrite par un collègue'); await expect(d.locator('.conflit')).toContainText('Ma version de la proposition')
  await photo(page, '24-conflit')
  await d.getByRole('button', { name: /Enregistrer la mienne en révision/ }).click()
  await expect(page.locator('.volet')).toContainText('Ma version de la proposition')
})

test('agents : plan lu, lancement simulé, accès montrés, proposition arbitrée', async () => {
  test.setTimeout(180_000)
  await page.goto(`${base}/agents?commande=LOT`)
  await expect(page.getByText('Suivi en direct')).toBeVisible()
  await page.getByLabel('Qui fait les lectures').selectOption('simule')
  await page.getByText('Périmètre : toutes').click(); await page.getByLabel(/^S001 ·/).check(); await page.getByLabel(/^S003 ·/).check()
  await page.getByRole('button', { name: 'Voir le plan' }).click()
  const d = page.getByRole('dialog')
  await expect(d).toContainText('Aucun coût de modèle'); await expect(d.locator('.noeud').first()).toBeVisible(); await photo(page, '25-agents-plan')
  await d.getByRole('button', { name: 'Lancer ce plan' }).click()
  await expect(page.getByRole('heading', { name: /RUN-01/ })).toBeVisible()
  await expect(page.locator('.execution > header .etat').first()).toHaveText(/Terminée|Partielle/, { timeout: 120_000 })
  await photo(page, '26-agents-execution')
  await page.locator('.execution .noeud').first().click(); await expect(page.getByRole('dialog')).toContainText('Accès réellement fournis'); await photo(page, '27-agents-tache'); await page.keyboard.press('Escape')
  await page.getByRole('tab', { name: /Propositions/ }).click()
  await page.getByRole('button', { name: 'Examiner' }).first().click()
  const prop = page.locator('.proposition').first()
  await expect(prop).toBeVisible(); await photo(page, '28-agents-proposition')
  await prop.getByRole('button', { name: 'Rejeter', exact: true }).click(); await page.getByLabel('Motif de la décision').fill('Essai de rejet'); await prop.getByRole('button', { name: 'Rejeter', exact: true }).click()
  await expect(page.locator('.annonces')).toContainText('rejetée')
})

test('session expirée : la saisie reste, la reconnexion la reprend', async () => {
  await page.goto(`${base}/methode/M01?fiche=nouvelle`)
  const c = page.locator('#op-1 textarea, #op-1 input[type=text]').first()
  await c.fill('Une question en cours de saisie')
  await page.context().clearCookies()
  await page.getByRole('button', { name: /Enregistrer M01\.1/ }).click()
  if (!(await page.getByText('Votre session a expiré').isVisible({ timeout: 12_000 }).catch(() => false))) await page.getByText('Votre session a expiré').waitFor({ timeout: 15_000 })
  await page.getByRole('dialog').getByLabel('Mot de passe').fill(MDP); await page.getByRole('dialog').getByRole('button', { name: 'Se connecter' }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0); await expect(c).toHaveValue('Une question en cours de saisie')
  await page.reload(); await expect(c).toHaveValue('Une question en cours de saisie')
})

test('clavier, petits écrans, zoom 200 % et contraste', async () => {
  // Lien profond vers une preuve : le volet s'ouvre et l'adresse reste nue.
  await page.goto(`${base}?ref=S001`); await expect(page.getByRole('complementary', { name: 'Preuve S001' })).toBeVisible(); expect(page.url()).not.toContain('ref=')
  await page.keyboard.press('Control+k'); await page.getByRole('combobox').fill('M23'); await photo(page, '29-palette'); await page.keyboard.press('Enter'); await expect(page.locator('h1')).toContainText('M23')
  await page.keyboard.press('/'); await expect(page.locator('h1')).toHaveText('Recherche')
  await page.locator('h1').click(); await page.keyboard.press('Escape'); await expect(page.locator('.volet')).toHaveCount(0); await page.keyboard.press('r'); await expect(page.locator('h1')).toContainText('M23')
  await page.keyboard.press('?'); await expect(page.getByRole('dialog')).toContainText('Passage suivant'); await page.keyboard.press('Escape')
  await page.keyboard.press('v'); await expect(page.locator('.volet')).toBeVisible(); await page.keyboard.press('v')
  // 640 pixels utiles : équivalent d'un écran de 1 280 à 200 %.
  const debords: string[] = []
  for (const [l, h] of [[640, 400], [390, 800], [1280, 800], [1920, 1080]] as const) {
    await page.setViewportSize({ width: l, height: h })
    for (const e of ECRANS) {
      await page.goto(`${base}${e}`); await expect(page.locator('h1')).toBeVisible(); await expect(page.locator('.chargement')).toHaveCount(0)
      const d = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (d > 0) debords.push(`page ${e} à ${l} : ${d}`)
      const c = await page.evaluate(() => { const m = document.querySelector('.contenu')!; return m.scrollWidth - m.clientWidth }); if (c > 1) debords.push(`contenu ${e} à ${l} : ${c}`)
    }
    if (l === 640) { await page.goto(`${base}/chronologie`); await photo(page, '30-zoom-200'); await page.getByRole('button', { name: 'Navigation' }).click(); await page.getByRole('link', { name: 'Hypothèses' }).click(); await expect(page.locator('h1')).toHaveText('Hypothèses') }
  }
  expect(debords).toEqual([])
  await page.setViewportSize({ width: 1280, height: 800 })
  const defauts: string[] = []
  for (const e of ECRANS) {
    await page.goto(`${base}${e}`); await expect(page.locator('h1')).toBeVisible(); await expect(page.locator('.chargement')).toHaveCount(0)
    const faibles = await page.evaluate(() => {
      const lire = (c: string) => { const m = c.match(/[\d.]+/g)!.map(Number); return { r: m[0], g: m[1], b: m[2], a: m[3] ?? 1 } }
      const lum = (c: { r: number; g: number; b: number }) => { const f = (v: number) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4 }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b) }
      const fond = (e: Element | null): { r: number; g: number; b: number } => { for (; e; e = e.parentElement) { const c = lire(getComputedStyle(e).backgroundColor); if (c.a > 0.99) return c } return { r: 255, g: 255, b: 255 } }
      const res: string[] = []
      for (const e of document.querySelectorAll<HTMLElement>('body *')) {
        if (e.closest('svg') || !e.checkVisibility() || e.matches(':disabled, :disabled *') || ![...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim())) continue
        const s = getComputedStyle(e), a = lum(lire(s.color)), b = lum(fond(e)), k = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05), grand = parseFloat(s.fontSize) >= 24 || (parseFloat(s.fontSize) >= 18.6 && Number(s.fontWeight) >= 700)
        if (k < (grand ? 3 : 4.5)) res.push(`${e.tagName}.${e.className} ${k.toFixed(2)} « ${e.textContent!.trim().slice(0, 30)} »`)
      }
      // Tout champ et tout bouton a un nom accessible.
      for (const e of document.querySelectorAll<HTMLInputElement>('input:not([type=hidden]), select, textarea, button, a[href]')) { if (!e.checkVisibility()) continue; const nom = e.getAttribute('aria-label') || e.title || e.labels?.length || e.textContent!.trim() || e.querySelector('img[alt]'); if (!nom) res.push(`sans nom : ${e.outerHTML.slice(0, 90)}`) }
      return [...new Set(res)]
    })
    defauts.push(...faibles.map((x) => `${e} ${x}`))
  }
  expect(defauts).toEqual([])
})
