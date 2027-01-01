import { expect, test, type Browser, type BrowserContext, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'

/** X06 par l'écran seul : une campagne fictive, de la création aux résultats, avec sept comptes. Les lecteurs sont joués par ce programme : rien n'est mesuré. */
const MDP = 'essai-fictif-12', captures = process.env.CC_CAPTURES, CACHE = 'ZIBELINE-4471', CONDITIONS = ['recherche_seule', 'application_initiale', 'application_augmentee']
const LECTEURS = ['lectrice1', 'lecteur2', 'lecteur3'], JUGES = ['juge1', 'juge2', 'juge3']
test.describe.configure({ mode: 'serial', timeout: 240_000 })
let nav: Browser, ici = ''
const sessions = new Map<string, Awaited<ReturnType<BrowserContext['storageState']>>>(), erreurs: string[] = [], recu = new Map<string, string[]>()

const photo = async (p: Page, n: string) => { await sansMotCoupe(p); if (captures) { await p.waitForTimeout(300); await p.screenshot({ path: join(captures, `${n}.png`), fullPage: true }) } }
/** Aucun mot coupé, aucun débordement horizontal. */
const sansMotCoupe = async (p: Page) => expect(await p.evaluate(() => {
  const mauvais = [...document.querySelectorAll<HTMLElement>('td, th, li, p, label, h1, h2, h3, button, dt, dd, legend')].filter((c) => {
    if (!c.offsetWidth) return false
    const r = document.createRange(), w = document.createTreeWalker(c, NodeFilter.SHOW_TEXT)
    for (let n = w.nextNode(); n; n = w.nextNode()) for (const m of (n.textContent ?? '').matchAll(/[\p{L}\d]{2,}/gu)) { r.setStart(n, m.index); r.setEnd(n, m.index + m[0].length); if (new Set([...r.getClientRects()].map((x) => Math.round(x.top))).size > 1) return true }
    return false
  }).map((c) => c.textContent?.slice(0, 60))
  return document.documentElement.scrollWidth > document.documentElement.clientWidth + 1 ? [...mauvais, 'la page déborde en largeur'] : mauvais
})).toEqual([])

/** Ouvre une fenêtre au nom d'un compte, et garde tout ce que le serveur lui répond. */
async function comme(login: string, chemin = ici): Promise<Page> {
  const ctx = await nav.newContext({ storageState: sessions.get(login), viewport: { width: 1280, height: 800 }, locale: 'fr-FR', timezoneId: 'Europe/Paris', baseURL: process.env.CC_URL })
  const p = await ctx.newPage()
  p.on('pageerror', (e) => erreurs.push(`${login} : ${e}`)); p.on('dialog', (d) => { erreurs.push(`fenêtre native : ${d.message()}`); void d.dismiss() })
  p.on('response', async (r) => { if (r.url().includes('/api/')) { const t = await r.text().catch(() => ''); recu.set(login, [...(recu.get(login) ?? []), `${new URL(r.url()).pathname} ${t}`]) } })
  if (!sessions.has(login)) {
    await p.goto('/'); await p.getByLabel('Identifiant').fill(login); await p.getByLabel('Mot de passe').fill(MDP); await p.getByRole('button', { name: 'Se connecter' }).click()
    await p.getByRole('heading', { name: 'Dossiers' }).waitFor(); sessions.set(login, await ctx.storageState())
  }
  await p.goto(chemin || '/evaluations'); await p.getByRole('heading', { level: 1 }).waitFor()
  return p
}
const fermer = (p: Page) => p.context().close()
const lus = (login: string) => (recu.get(login) ?? []).join('\n')

/** Trois dossiers fictifs, écrits dans le format du modèle. */
const dossier = (n: number, sans = false) => `=== DOSSIER ===
Code : CAS-0${n}
Date de coupure : 30/06/2020
Question : Que reste-t-il à vérifier sur la remise numéro ${n} ?
Difficulté : ${n}
Affaire réelle : non
Affaire médiatisée : non

=== PIÈCE VISIBLE ===
Disponible le : 01/02/2020
Texte :
Remise ${n} : le registre du quai note une sortie vers 18 h.

Le coffret est resté fermé.

=== PIÈCE VISIBLE ===
Disponible le : 01/03/2020
Texte :
Remise ${n} : la liste des clés a été relue, rien ne manque.
Le bordereau du transporteur n'est pas joint.

=== PIÈCE RÉSERVÉE ===
Nom : Quittance ${CACHE}
Disponible le : 01/09/2020
Texte :
Le coffret vert contenait la quittance recherchée depuis le début.
${CACHE} remise ${n}

=== SOLUTION ===
Résumé : Le bordereau tranche l'heure de sortie. ${CACHE}
Aucune vérification utile : ${sans ? 'oui' : 'non'}
${sans ? '' : 'Vérification utile : heure de sortie | bordereau | pièce réservée 1, ligne 1\n'}Déjà fait : liste des clés | clés manquantes | pièce visible 2, ligne 1
Mots à cacher : ${CACHE}
`
const fichier = (texte: string) => ({ name: 'mes-dossiers.txt', mimeType: 'text/plain', buffer: Buffer.from(texte) })

test.beforeAll(async ({ browser }) => {
  nav = browser
  const p = await (await browser.newContext({ baseURL: process.env.CC_URL })).newPage()
  await p.goto('/'); await p.getByRole('heading').first().waitFor(); await p.getByLabel('Identifiant').fill('responsable')
  const creer = p.getByRole('button', { name: 'Créer le compte' })
  const login = await creer.isVisible() ? 'responsable' : 'analyste'
  await p.getByLabel('Identifiant').fill(login)
  if (await creer.isVisible()) { await p.getByLabel('Mot de passe (requis)').fill(MDP); await p.getByLabel('Mot de passe, une seconde fois').fill(MDP); await creer.click() }
  else { await p.getByLabel('Mot de passe').fill(MDP); await p.getByRole('button', { name: 'Se connecter' }).click() }
  await p.getByRole('heading', { name: 'Dossiers' }).waitFor(); sessions.set('responsable', await p.context().storageState())
  // Les comptes se créent à l'écran « Comptes ».
  await p.goto('/comptes')
  for (const l of [...LECTEURS, ...JUGES]) {
    await p.getByLabel('Nom affiché').fill(l); await p.getByLabel('Identifiant (requis)').fill(l); await p.getByLabel(/^Mot de passe provisoire/).fill(MDP)
    await p.getByRole('button', { name: 'Créer le compte' }).click(); await expect(p.getByRole('cell', { name: l, exact: true }).first()).toBeVisible()
  }
  await p.context().close()
})
test.afterAll(() => { expect(erreurs).toEqual([]) })

test('préparer : règles, personnes, mes propres dossiers, erreurs lisibles, puis figer', async () => {
  const p = await comme('responsable', '/')
  await p.getByRole('link', { name: 'Évaluations' }).click(); await expect(p.getByText('Aucune évaluation')).toBeVisible(); await photo(p, 'x06-01-vide')
  await p.getByRole('button', { name: 'Nouvelle évaluation' }).first().click()
  const m = p.getByRole('dialog')
  await m.getByLabel(/^Titre/).fill('Essai fictif des remises'); await m.getByRole('radio', { name: /Mes propres dossiers/ }).check(); await photo(p, 'x06-02-creer')
  await m.getByRole('button', { name: 'Créer' }).click()
  await expect(p.getByRole('heading', { level: 1, name: 'Essai fictif des remises' })).toBeVisible(); ici = new URL(p.url()).pathname
  await expect(p.getByText('Il manque des personnes ou des dossiers')).toBeVisible(); await photo(p, 'x06-03-preparation')

  await p.getByRole('button', { name: 'Changer les règles' }).click()
  await m.getByLabel(/^Temps pour chaque dossier/).fill('30'); await m.getByRole('button', { name: 'Enregistrer' }).click(); await expect(p.getByText(/30 minutes par dossier/)).toBeVisible()

  for (const [l, role] of [...LECTEURS.map((l) => [l, 'lecteur']), ...JUGES.map((l) => [l, 'evaluateur'])]) {
    await p.getByLabel('Compte', { exact: true }).selectOption(l); await p.getByLabel('Rôle').selectOption(role)
    if (role === 'lecteur') await p.getByRole('checkbox', { name: /réponses d’exercice/ }).check()
    await p.getByRole('button', { name: 'Ajouter cette personne' }).click(); await expect(p.getByRole('listitem').filter({ hasText: l })).toBeVisible()
  }

  // Le modèle se télécharge, et se refuse tant qu'il n'est pas rempli.
  await expect(p.getByText(/solutions sont publiées/)).toBeVisible()
  const [t] = await Promise.all([p.waitForEvent('download'), p.getByRole('button', { name: 'Télécharger le modèle' }).click()])
  const modele = readFileSync((await t.path())!, 'utf8'); expect(modele).toContain('=== PIÈCE RÉSERVÉE ===')
  const choix = p.getByLabel('Choisir mon fichier')
  await choix.setInputFiles(fichier(modele)); await expect(p.getByText(/reste à remplir/).first()).toBeVisible()
  await choix.setInputFiles(fichier(dossier(1).replace('30/06/2020', '30 juin').replace('ligne 1\nDéjà', 'ligne 9\nDéjà') + dossier(2).replace('01/02/2020', '01/02/2021')))
  await expect(p.getByText(/Ligne 3 .*date/)).toBeVisible(); await expect(p.getByText(/n’a pas de ligne 9/)).toBeVisible(); await expect(p.getByText(/après la date de coupure/)).toBeVisible()
  await expect(p.getByRole('button', { name: /^Ajouter ces/ })).toHaveCount(0); await photo(p, 'x06-04-erreurs')
  // Une fuite de la solution est refusée par le serveur, avec le nom du dossier ; les autres entrent.
  await choix.setInputFiles(fichier(dossier(1) + dossier(2) + dossier(3).replace('Le coffret est resté fermé.', `Le coffret ${CACHE} est resté fermé.`)))
  await p.getByRole('button', { name: 'Ajouter ces 3 dossiers' }).click()
  await expect(p.getByText(/CAS-03 : ce que verrait le lecteur contient déjà un élément réservé/)).toBeVisible(); await photo(p, 'x06-05-refus')
  await expect(p.getByText(/2 dossier\(s\) pour 3 conditions/)).toBeVisible()
  await choix.setInputFiles(fichier(dossier(1) + dossier(2) + dossier(3, true)))
  await expect(p.getByText(/déjà dans l’évaluation/)).toHaveCount(2); await p.getByRole('button', { name: 'Ajouter ce dossier' }).click()
  await expect(p.getByText('La répartition est équilibrée')).toBeVisible(); await photo(p, 'x06-06-pret')
  await p.getByRole('button', { name: 'Figer l’évaluation' }).click(); await photo(p, 'x06-07-figer')
  await m.getByRole('checkbox').check(); await m.getByRole('button', { name: 'Figer', exact: true }).click()
  await expect(p.getByRole('heading', { name: 'Lecture des dossiers' })).toBeVisible(); await photo(p, 'x06-08-suivi')
  await fermer(p)
})

async function remplirPiste(p: Page) {
  const f = p.getByRole('group', { name: 'Piste 1' })
  await f.getByLabel(/^Que faut-il vérifier/).fill("Le bordereau du transporteur confirme-t-il l'heure de sortie ?")
  await f.getByLabel(/^Ce que disent les pièces/).fill('Le registre donne une heure approximative et le bordereau manque.')
  await f.getByLabel('Pièce', { exact: true }).selectOption('S001'); await f.getByLabel('Ligne', { exact: true }).selectOption('S001:L01'); await f.getByRole('button', { name: 'Ajouter ce passage' }).click()
  await f.getByLabel(/^Type d’action/).selectOption('demander'); await f.getByLabel(/^Ce que vous proposez de faire/).fill('Demander le bordereau au transporteur')
  await f.getByLabel(/^Document visé/).fill('bordereau du transporteur'); await f.getByLabel(/^Point à vérifier/).fill('heure de sortie')
  await f.getByLabel(/^Si la réponse va dans ce sens/).fill("L'heure est confirmée et la sortie est datée."); await f.getByLabel(/^Si elle va dans l’autre sens/).fill("L'heure change et la note doit être reprise.")
  await f.getByLabel(/^Quelle décision/).fill('Clôture du point sur la sortie')
}

test('lire : trois dossiers chacun, sans connaître son affectation ni la solution', async () => {
  for (const l of LECTEURS) {
    const p = await comme(l)
    await expect(p.getByText('Dossier 1 sur 3')).toBeVisible()
    if (l === 'lectrice1') await photo(p, 'x06-10-lecteur-accueil')
    for (const c of CONDITIONS) expect(lus(l)).not.toContain(c)
    await expect(p.getByRole('button', { name: 'Commencer' })).toHaveCount(1)
    for (let n = 1; n <= 3; n++) {
      if (n > 1) await p.goto(ici)
      await p.getByRole('button', { name: 'Commencer' }).click()
      const m = p.getByRole('dialog'), partir = m.getByRole('button', { name: 'Commencer, le temps démarre' })
      await expect(partir).toBeDisabled(); await m.getByRole('radio', { name: 'Non' }).check()
      if (l === 'lectrice1' && n === 1) await photo(p, 'x06-11-declaration')
      await partir.click(); await expect(p.getByRole('timer')).toContainText(/(29|30) min/)
      const seule = await p.getByRole('heading', { name: 'Lire les pièces' }).isVisible()
      if (l === 'lectrice1') {
        if (seule) {
          await p.getByLabel('Chercher un mot').fill('bordereau'); await p.getByRole('button', { name: 'Chercher', exact: true }).click(); await expect(p.getByRole('region', { name: 'Résultats' })).toContainText('Pièce 2, ligne 2')
          await expect(p.getByRole('link', { name: 'Ouvrir le dossier' })).toHaveCount(0)
        } else {
          const [copie] = await Promise.all([p.context().waitForEvent('page'), p.getByRole('link', { name: 'Ouvrir le dossier' }).click()])
          await expect(copie.getByRole('navigation', { name: 'Écrans du dossier' })).toBeVisible(); await copie.close()
        }
        await p.getByRole('radio', { name: 'Je propose une à trois pistes' }).check()
        await p.getByRole('button', { name: 'Enregistrer', exact: true }).click(); await expect(p.getByText(/Dix caractères au moins/).first()).toBeVisible()
        await remplirPiste(p)
        await expect(p.getByText('Modifications non enregistrées')).toBeVisible()
        await p.reload(); await expect(p.getByLabel(/^Quelle décision/)).toHaveValue('Clôture du point sur la sortie')
        await p.getByRole('button', { name: 'Enregistrer', exact: true }).click(); await expect(p.getByText(/^Enregistré à/)).toBeVisible()
        await photo(p, seule ? 'x06-12-recherche-seule' : `x06-13-application-${n}`)
      } else {
        await p.getByRole('radio', { name: 'Je ne propose rien' }).check(); await p.getByLabel(/^Pourquoi/).fill('Les pièces lues ne laissent ressortir aucune vérification utile.')
      }
      await p.getByRole('button', { name: 'Terminer ce dossier' }).click()
      const fin = m.getByRole('button', { name: /terminer$/i }); await expect(fin).toBeDisabled(); await expect(m).toContainText('reconnu ce dossier')
      await m.getByRole('radio', { name: 'Non' }).check()
      if (l === 'lectrice1' && n === 1) await photo(p, 'x06-14-gel')
      await fin.click(); await expect(p.getByText(`Dossier ${n} sur 3`)).toBeVisible(); await expect(p.getByRole('listitem').filter({ hasText: `Dossier ${n} sur 3` })).toContainText('Terminé')
    }
    await fermer(p)
    for (const x of [CACHE, 'coffret vert', 'CAS-0']) expect(lus(l)).not.toContain(x)
  }
})

test('fin du temps : plus rien ne se modifie, l’horloge du poste ne trompe pas le décompte', async () => {
  // Réponse du serveur modifiée au passage : l'échéance est dépassée. Aucun vrai passage n'est touché.
  const p = await comme('lectrice1')
  const code = JSON.parse(recu.get('lectrice1')!.findLast((x) => x.startsWith(`/api/v1${ici}/passages `.replace('/evaluations/', '/evaluations/campagnes/')))!.replace(/^\S+ /, ''))[0].code
  let limite = Date.now() + 10 * 60_000
  await p.route(`**/api/v1/evaluations/passages/${code}`, async (r) => { const j = await (await r.fetch()).json(); await r.fulfill({ json: { ...j, etat: 'en_cours', limite_le: new Date(limite).toISOString() } }) })
  await p.addInitScript(() => { const vrai = Date.now; Date.now = () => vrai() + 7_200_000 })
  await p.goto(`${ici}/passage/${code}`); await expect(p.getByRole('timer')).toContainText(/(9|10) min/)
  await p.getByLabel(/^Quelle décision/).fill('Texte jamais enregistré'); await expect(p.getByText('Modifications non enregistrées')).toBeVisible()
  limite = Date.now() - 1000; await p.reload()
  await expect(p.getByText('Le temps est écoulé')).toBeVisible(); await expect(p.getByLabel(/^Quelle décision/)).toBeDisabled(); await expect(p.getByLabel(/^Quelle décision/)).toHaveValue('Clôture du point sur la sortie'); await expect(p.getByRole('button', { name: 'Terminer ce dossier' })).toBeEnabled(); await photo(p, 'x06-15-temps-ecoule')
  await fermer(p)
})

test('juger à l’aveugle, arbitrer, ouvrir les solutions, donner l’issue', async () => {
  let p = await comme('responsable'); await expect(p.getByText('9 lectures terminées sur 9')).toBeVisible(); await expect(p.getByRole('button', { name: /^Ouvrir la solution/ })).toHaveCount(0); await fermer(p)
  for (const j of ['juge1', 'juge2']) {
    p = await comme(j)
    await expect(p.getByRole('link', { name: 'Juger' })).toHaveCount(9); if (j === 'juge1') await photo(p, 'x06-20-juge-accueil')
    for (let n = 9; n > 0; n--) {
      await p.getByRole('link', { name: 'Juger' }).first().click(); await expect(p.getByRole('heading', { name: 'Pièces du dossier' })).toBeVisible()
      const rendre = p.getByRole('button', { name: 'Rendre mon avis' }), piste = p.getByRole('group', { name: 'Piste 1' })
      if (await p.getByRole('heading', { name: 'Aucune piste proposée' }).isVisible()) { await p.getByRole('radio', { name: 'Oui' }).check(); await p.getByLabel(/^Pourquoi/).fill('Pièces relues, rien de plus à demander.') }
      else {
        await rendre.click(); await expect(p.getByText('Répondez oui, non ou incertain.').first()).toBeVisible()
        const question = await piste.getByRole('radiogroup', { name: /nouveau/i }).count(); expect(question).toBe(1)
        for (const g of await piste.getByRole('radiogroup').all()) await g.getByRole('radio', { name: 'Oui' }).check()
        if (j === 'juge2' && (await p.getByText('CAS-01').count())) await piste.getByRole('radiogroup', { name: /nouveau/i }).getByRole('radio', { name: 'Incertain' }).check()
        await piste.getByLabel(/^Pourquoi/).fill('Relu avec les pièces, le document manque bien.')
        if (j === 'juge1') await photo(p, 'x06-21-juger')
      }
      await rendre.click(); const m = p.getByRole('dialog'); await m.getByRole('button', { name: 'Rendre mon avis' }).click()
      await expect(p.getByRole('link', { name: 'Juger' })).toHaveCount(n - 1)
    }
    await fermer(p)
  }
  p = await comme('responsable'); await expect(p.getByText(/désaccord à arbitrer/).first()).toBeVisible(); await photo(p, 'x06-22-desaccord'); await fermer(p)
  p = await comme('juge3'); await p.getByRole('link', { name: 'Arbitrer' }).click()
  await expect(p.getByText('1er avis')).toBeVisible(); await p.getByRole('radio', { name: 'Oui' }).check(); await p.getByLabel(/^Pourquoi/).fill('Aucune pièce ne montre que ce bordereau a été demandé.'); await photo(p, 'x06-23-arbitrer')
  await p.getByRole('button', { name: 'Trancher' }).click(); await expect(p.getByRole('link', { name: 'Arbitrer' })).toHaveCount(0); await fermer(p)

  p = await comme('responsable')
  for (let n = 3; n > 0; n--) { await p.getByRole('button', { name: /^Ouvrir la solution/ }).first().click(); if (n === 3) await photo(p, 'x06-24-reveler'); await p.getByRole('dialog').getByRole('button', { name: 'Ouvrir la solution' }).click(); await expect(p.getByRole('button', { name: /^Ouvrir la solution/ })).toHaveCount(n - 1) }
  await p.getByRole('button', { name: 'Clore l’évaluation' }).click(); await expect(p.getByRole('dialog')).toContainText('avis d\'issue manquant'); await photo(p, 'x06-25-clore-incomplet'); await p.getByRole('dialog').getByRole('button', { name: 'Annuler' }).click()
  await fermer(p)

  for (const j of ['juge1', 'juge2']) {
    p = await comme(j)
    for (let n = 3; n > 0; n--) {
      await p.getByRole('link', { name: 'Donner l’issue' }).first().click()
      const piste = p.getByRole('group', { name: 'Piste 1' }); await expect(p.getByRole('heading', { name: 'Solution' })).toBeVisible()
      await piste.getByLabel(/^Issue/).selectOption('utile_confirmee'); await piste.getByLabel('Pièce', { exact: true }).selectOption('R01'); await piste.getByLabel('Ligne', { exact: true }).selectOption('R01:L01')
      await piste.getByLabel(/^Pourquoi/).fill('La pièce réservée confirme la sortie.'); if (j === 'juge1' && n === 3) await photo(p, 'x06-26-issue')
      await p.getByRole('button', { name: 'Rendre mon avis' }).click(); await p.getByRole('dialog').getByRole('button', { name: 'Rendre mon avis' }).click()
      await expect(p.getByRole('link', { name: 'Donner l’issue' })).toHaveCount(n - 1)
    }
    await expect(p.getByText('Les résultats se lisent après la clôture')).toBeVisible(); await fermer(p)
  }
  // Ni à l'écran, ni dans ce que le serveur envoie : rien ne dit qui a travaillé, avec quoi, quand, ni combien de temps.
  for (const j of JUGES) {
    for (const x of [...CONDITIONS, ...LECTEURS, 'extensions', 'debut_le', 'fin_le', 'limite_le', '"ordre"', 'consommation', 'ecarts', '"graine"', 'expositions', '"etat": "gele"']) expect(lus(j), `${x} reçu par ${j}`).not.toContain(x)
    const cles = (recu.get(j) ?? []).filter((x) => /^\/api\/v1\/evaluations\/travaux\/\w+ \{/.test(x)).map((x) => JSON.parse(x.slice(x.indexOf(' ')))).filter((x) => x.pistes?.length && !x.revele).map((x) => JSON.stringify([Object.keys(x), x.pistes.map((y: { sources: { ref: string }[] }) => [Object.keys(y), y.sources.map((s) => s.ref)])]))
    expect(new Set(cles).size).toBeLessThanOrEqual(1)   // trois moyens de travail, une seule forme
  }
})

test('clore et lire les résultats : effectifs, avertissements, limites', async () => {
  let p = await comme('responsable'); await p.getByRole('button', { name: 'Clore l’évaluation' }).click(); await p.getByRole('dialog').getByRole('button', { name: 'Clore', exact: true }).click()
  await expect(p.getByRole('heading', { name: 'Résultats' })).toBeVisible(); await fermer(p)
  for (const l of ['responsable', 'lectrice1', 'juge1']) {
    p = await comme(l); await expect(p.getByText("Aucun lecteur humain n'a participé")).toBeVisible(); await expect(p.getByText("Il ne mesure l'efficacité de rien")).toBeVisible()
    await expect(p.getByRole('heading', { name: 'Essai du dispositif' })).toBeVisible(); await expect(p.getByRole('heading', { name: 'Mesure principale' })).toHaveCount(0); await expect(p.getByRole('heading', { name: 'Limites' })).toBeVisible()
    await expect(p.getByRole('row', { name: /^Réussis/ })).toBeVisible()
    const t = await p.locator('main').innerText(); expect(t).not.toContain('%'); for (const x of LECTEURS) expect(t).not.toContain(x)
    if (l === 'responsable') { await photo(p, 'x06-30-resultats'); await p.setViewportSize({ width: 420, height: 800 }); await photo(p, 'x06-31-resultats-etroit') }
    await fermer(p)
  }
})

test('un dossier existant devient un cas, sans rien taper de technique', async () => {
  const p = await comme('responsable', '/evaluations')
  await p.evaluate(async () => {
    const s = await (await fetch('/api/v1/session')).json(), h = { 'X-CSRF-Token': s.csrf }
    const d = await (await fetch('/api/v1/cases', { method: 'POST', headers: { ...h, 'Content-Type': 'application/json' }, body: JSON.stringify({ pseudonyme: 'La remise, exercice', question: 'Que reste-t-il à vérifier sur la remise du quai ?', fictif: true }) })).json()
    for (const [n, t] of [['registre', 'Le registre du quai note une sortie vers 18 h.\n\nLe coffret est resté fermé.'], ['quittance', 'La quittance porte une heure de sortie différente, 19 h 12.']]) {
      const f = new FormData(); f.append('fichier', new File([t], `${n}.txt`)); f.append('infos', JSON.stringify({ droit: 'autorise', titre: n }))
      const r = await fetch(`/api/v1/cases/${d.id}/imports`, { method: 'POST', headers: h, body: f }); if (!r.ok) throw new Error(await r.text())
    }
  })
  await p.getByRole('button', { name: 'Nouvelle évaluation' }).first().click(); const m = p.getByRole('dialog')
  await m.getByLabel(/^Titre/).fill('Depuis un dossier'); await m.getByRole('radio', { name: /Dossiers d’exercice/ }).check(); await m.getByRole('button', { name: 'Créer' }).click()
  await p.getByRole('button', { name: /^Charger les 9 dossiers d.exercice/ }).click(); await expect(p.getByText('9 dossiers', { exact: true })).toBeVisible()
  await p.getByRole('link', { name: 'Prendre un dossier de Cold Case' }).click()
  await p.getByLabel(/^Dossier à reprendre/).selectOption({ label: 'La remise, exercice' })
  await p.getByLabel('Usage de la pièce registre').selectOption('visible'); await p.getByLabel('Date de la pièce registre').fill('2020-02-01'); await p.getByLabel('Usage de la pièce quittance').selectOption('reservee')
  await p.getByLabel(/^Date de coupure/).fill('2020-06-30'); await p.getByLabel(/^Ce qui était à trouver/).fill('La quittance donne une autre heure de sortie.')
  await p.getByLabel(/^Ce qu’il fallait vérifier/).fill('heure de sortie'); await p.getByLabel('Ligne', { exact: true }).selectOption('R01:L01'); await photo(p, 'x06-40-depuis-dossier')
  await p.getByRole('button', { name: 'Ajouter ce dossier' }).click(); await expect(p.getByText('10 dossiers', { exact: true })).toBeVisible(); await photo(p, 'x06-41-exercices')
  await fermer(p)
})
