// Lecture d'un fichier de dossiers écrit à la main, sur le modèle téléchargeable. Chaque erreur donne sa ligne et se corrige dans un éditeur de texte.
import type { CasSaisi } from './modele'
import { numero } from './modele'

export interface Souci { ligne: number; message: string }
export interface Lu { cas: CasSaisi[]; soucis: Souci[] }

const A_REMPLIR = '[à remplir]'
const bloc = (n: number) => `=== DOSSIER ===
Code : CAS-${numero(n)}
Date de coupure : ${A_REMPLIR}
Question : ${A_REMPLIR}
Difficulté : ${A_REMPLIR}
Affaire réelle : non
Affaire médiatisée : non

=== PIÈCE VISIBLE ===
Disponible le : ${A_REMPLIR}
Texte :
${A_REMPLIR}

=== PIÈCE RÉSERVÉE ===
Nom : ${A_REMPLIR}
Disponible le : ${A_REMPLIR}
Texte :
${A_REMPLIR}

=== SOLUTION ===
Résumé : ${A_REMPLIR}
Aucune vérification utile : non
Vérification utile : ${A_REMPLIR} | ${A_REMPLIR} | pièce réservée 1, ligne 1
Mots à cacher : ${A_REMPLIR}
`
export const MODELE = `# MODÈLE POUR VOS DOSSIERS
# Remplacez chaque ${A_REMPLIR}, puis enregistrez. Les lignes du début qui commencent par # sont des explications.
#
# Il faut 3, 6 ou 9 dossiers : copiez un bloc entier pour en ajouter. Plusieurs fichiers sont possibles.
#
# Date de coupure : le lecteur se place à cette date. Écrivez les dates ainsi : 30/06/2020.
# Question : neutre, sans laisser deviner la solution.
# Difficulté : 1 facile, 2 moyen, 3 difficile.
# Affaire réelle : si oui, ajoutez quatre lignes : Autorisation, Autorisation donnée par, Ce qu'elle permet, Date de l'autorisation.
#
# PIÈCE VISIBLE : ce que le lecteur verra. Autant de blocs que de pièces. Elle existait avant la date de coupure.
# PIÈCE RÉSERVÉE : ce qui donne la solution. Le lecteur ne la verra jamais.
#
# Vérification utile : ce qu'il fallait vérifier | le document | l'endroit de la pièce réservée qui le montre.
#   Les lignes vides ne comptent pas. Une ligne « Vérification utile » par vérification.
#   S'il n'y avait rien à vérifier : mettez « oui » à la ligne au-dessus et supprimez celle-ci.
# Déjà fait : (facultatif) le document | le point | pièce visible 2, ligne 1
#   Une vérification que les pièces disent déjà faite.
# Mots à cacher : noms ou mots qui trahiraient la solution, séparés par des points-virgules. Le logiciel vérifie qu'ils ne sont pas dans les pièces visibles.

${[1, 2, 3].map(bloc).join('\n\n')}`

const plat = (t: string) => t.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().replace(/[’']/g, ' ').replace(/\s+/g, ' ').trim()
const SECTIONS: Record<string, Genre> = { dossier: 'dossier', 'piece visible': 'visible', 'piece reservee': 'reservee', solution: 'solution' }
type Genre = 'dossier' | 'visible' | 'reservee' | 'solution'
const CHAMPS: Record<Genre, string[]> = {
  dossier: ['code', 'date de coupure', 'question', 'difficulte', 'affaire reelle', 'affaire mediatisee', 'autorisation', 'autorisation donnee par', 'ce qu elle permet', 'date de l autorisation'],
  visible: ['disponible le', 'nom', 'texte'], reservee: ['disponible le', 'nom', 'texte'],
  solution: ['resume', 'aucune verification utile', 'verification utile', 'deja fait', 'mots a cacher', 'fausse piste'],
}
interface Valeur { ligne: number; v: string }
interface Section { genre: Genre; ligne: number; champs: Map<string, Valeur[]> }

/** Lignes d'une pièce, comptées comme le serveur les numérotera : sans les vides ni un ancien numéro « L01 - ». */
export const lignesDe = (t: string) => t.split(/\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]/).map((x) => x.trim().replace(/^L\d+\s*[-\u2013\u2014]\s*/, '').trim()).filter(Boolean)

/** jj/mm/aaaa ou aaaa-mm-jj vers ISO ; null si ce n'est pas une vraie date. */
export function lireDate(t: string): string | null {
  const a = /^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$/.exec(t.trim()), b = /^(\d{4})-(\d\d)-(\d\d)$/.exec(t.trim())
  const [j, m, an] = a ? [+a[1], +a[2], +a[3]] : b ? [+b[3], +b[2], +b[1]] : [0, 0, 0], d = new Date(Date.UTC(an, m - 1, j))
  return an >= 1000 && d.getUTCMonth() === m - 1 && d.getUTCDate() === j ? d.toISOString().slice(0, 10) : null
}

/** Texte du fichier choisi. Le Bloc-notes écrit parfois en Windows-1252 ; un document Word n'est pas du texte. */
export function decoder(octets: ArrayBuffer): string {
  const u = new Uint8Array(octets)
  if ((u[0] === 0x50 && u[1] === 0x4b) || (u[0] === 0xd0 && u[1] === 0xcf) || (u[0] === 0x25 && u[1] === 0x50)) throw new Error('Ce fichier est un document Word, un tableur ou un PDF. Dans votre logiciel, choisissez « Enregistrer sous », puis « Texte brut (.txt) ».')
  if (u[0] === 0xff && u[1] === 0xfe) return new TextDecoder('utf-16le').decode(u)
  try { return new TextDecoder('utf-8', { fatal: true }).decode(u) } catch { return new TextDecoder('windows-1252').decode(u) }
}

function decouper(t: string, souci: (ligne: number, m: string) => void): Section[] {
  const r: Section[] = []
  let s: Section | null = null, dernier: Valeur | null = null, texte = false
  t.replace(/^\ufeff/, '').split(/\r\n|\r|\n/).forEach((brut, i) => {
    const n = i + 1, l = brut.trim(), titre = /^={2,}\s*([^=]+?)\s*={2,}$/.exec(l)
    if (titre) {
      const genre = SECTIONS[plat(titre[1])]
      texte = false; dernier = null; s = null
      if (!genre) return souci(n, `le titre « ${titre[1]} » n’est pas reconnu. Titres possibles : DOSSIER, PIÈCE VISIBLE, PIÈCE RÉSERVÉE, SOLUTION.`)
      s = { genre, ligne: n, champs: new Map() }
      return void r.push(s)
    }
    if (texte && dernier) return void (dernier.v += `\n${brut}`)
    if (!l || l.startsWith('#')) return
    if (!s) { if (!r.length) souci(n, 'ce texte est placé avant le premier titre « === DOSSIER === ».'); return }
    const c = /^([^:|]{2,45}?)\s*:\s*(.*)$/.exec(l), nom = c ? plat(c[1]) : ''
    if (c && CHAMPS[s.genre].includes(nom)) {
      dernier = { ligne: n, v: c[2] }; texte = nom === 'texte'
      s.champs.set(nom, [...(s.champs.get(nom) ?? []), dernier])
    } else if (dernier && !(c && /^\p{Lu}/u.test(l))) dernier.v += ` ${l}`
    else souci(n, c ? `« ${c[1]} » n’est pas un champ connu à cet endroit.` : 'cette ligne n’est rattachée à rien.')
  })
  return r
}

export function lireFichier(t: string): Lu {
  const soucis: Souci[] = [], souci = (ligne: number, message: string) => void soucis.push({ ligne, message })
  const sections = decouper(t, souci), groupes: Section[][] = []
  for (const s of sections) {
    if (s.genre === 'dossier') groupes.push([s])
    else if (groupes.length) groupes.at(-1)!.push(s)
    else souci(s.ligne, 'il manque le titre « === DOSSIER === » au-dessus.')
  }
  if (!groupes.length && !soucis.length) souci(1, 'aucun dossier trouvé. Partez du modèle à télécharger.')
  const codes = new Set<string>()
  const cas = groupes.map((g) => lireCas(g, souci, codes)).filter((c) => c !== null)
  return { cas: soucis.length ? [] : cas, soucis: soucis.sort((a, b) => a.ligne - b.ligne) }
}

function lireCas(g: Section[], souci: (ligne: number, m: string) => void, codes: Set<string>): CasSaisi | null {
  const d = g[0], sol = g.filter((s) => s.genre === 'solution'), pieces = g.filter((s) => s.genre === 'visible' || s.genre === 'reservee')
  /** Valeur d'un champ obligatoire. Une erreur est notée si elle manque, reste à remplir ou est trop courte. */
  const lire = (s: Section, nom: string, affiche: string, min = 1, requis = true): Valeur | null => {
    const x = s.champs.get(nom)?.[0], v = x?.v.trim() ?? ''
    if (!v) { if (requis) souci(x?.ligne ?? s.ligne, `« ${affiche} » manque.`); return null }
    if (v.includes(A_REMPLIR)) { souci(x!.ligne, `« ${affiche} » reste à remplir.`); return null }
    if (v.length < min) { souci(x!.ligne, `« ${affiche} » est trop court : ${min} caractères au moins.`); return null }
    return { ligne: x!.ligne, v }
  }
  const date = (s: Section, nom: string, affiche: string, requis = true) => {
    const x = lire(s, nom, affiche, 1, requis), iso = x && lireDate(x.v)
    if (x && !iso) souci(x.ligne, `« ${x.v} » n’est pas une date. Écrivez-la ainsi : 30/06/2020.`)
    return iso ? { ligne: x!.ligne, v: iso } : null
  }
  const ouiNon = (s: Section, nom: string, affiche: string) => {
    const x = lire(s, nom, affiche, 1, false), v = plat(x?.v ?? 'non')
    if (v !== 'oui' && v !== 'non') souci(x!.ligne, `« ${affiche} » : répondez oui ou non.`)
    return v === 'oui'
  }
  const code = lire(d, 'code', 'Code'), coupure = date(d, 'date de coupure', 'Date de coupure'), question = lire(d, 'question', 'Question', 10), dif = lire(d, 'difficulte', 'Difficulté')
  if (code && !/^[A-Za-z0-9-]{2,20}$/.test(code.v)) souci(code.ligne, 'le code ne prend que des lettres sans accent, des chiffres et des tirets, 20 au plus.')
  if (code && codes.has(code.v)) souci(code.ligne, `le code ${code.v} sert déjà à un autre dossier du fichier.`)
  if (code) codes.add(code.v)
  if (question && question.v.length > 500) souci(question.ligne, '« Question » est trop longue : 500 caractères au plus.')
  const difficulte = Number(/^[123]\b/.exec(dif?.v ?? '')?.[0] ?? 0) as 1 | 2 | 3
  if (dif && !difficulte) souci(dif.ligne, '« Difficulté » : écrivez 1, 2 ou 3.')
  if (ouiNon(d, 'affaire mediatisee', 'Affaire médiatisée')) souci(d.champs.get('affaire mediatisee')![0].ligne, 'une affaire médiatisée ne convient pas : un lecteur peut en connaître l’issue.')
  const reelle = ouiNon(d, 'affaire reelle', 'Affaire réelle')
  const aut = reelle ? [lire(d, 'autorisation', 'Autorisation', 3), lire(d, 'autorisation donnee par', 'Autorisation donnée par', 3), lire(d, 'ce qu elle permet', 'Ce qu’elle permet', 10), date(d, 'date de l autorisation', 'Date de l’autorisation')] : []

  const numerotees = { visible: [] as string[][], reservee: [] as string[][] }
  const lues = pieces.map((p) => {
    const reservee = p.genre === 'reservee', texte = lire(p, 'texte', 'Texte'), le = date(p, 'disponible le', 'Disponible le', !reservee)
    if (le && coupure && !reservee && le.v > coupure.v) souci(le.ligne, 'cette pièce est disponible après la date de coupure. Mettez-la en pièce réservée.')
    numerotees[reservee ? 'reservee' : 'visible'].push(lignesDe(texte?.v ?? ''))
    return { texte: texte?.v ?? '', disponible_le: le?.v ?? null, reservee, nom: lire(p, 'nom', 'Nom', 1, false)?.v ?? null }
  })
  if (!numerotees.visible.length) souci(d.ligne, 'ce dossier n’a aucune pièce visible.')
  if (sol.length !== 1) { souci(sol[1]?.ligne ?? d.ligne, sol.length ? 'ce dossier a deux solutions. Il manque peut-être un titre « === DOSSIER === ».' : 'ce dossier n’a pas de partie « === SOLUTION === ».'); return null }

  const s = sol[0], resume = lire(s, 'resume', 'Résumé', 10), aucune = ouiNon(s, 'aucune verification utile', 'Aucune vérification utile')
  /** « pièce réservée 1, ligne 2 » vers R01:L02, après avoir vérifié que la ligne existe. */
  const endroit = (x: Valeur, t: string, genre: 'visible' | 'reservee') => {
    const m = /^piece (visible|reservee) (\d+) ?,? lignes? (\d+)(?: (?:a|et) (\d+))?\.?$/.exec(plat(t)), attendu = genre === 'visible' ? 'pièce visible' : 'pièce réservée'
    if (!m || m[1] !== genre) { souci(x.ligne, `indiquez l’endroit ainsi : ${attendu} 1, ligne 2.`); return '' }
    const p = numerotees[genre][+m[2] - 1], a = +m[3], b = +(m[4] ?? m[3])
    if (!p) { souci(x.ligne, `il n’y a pas de ${attendu} ${m[2]}.`); return '' }
    if (a < 1 || b < a || b > p.length) { souci(x.ligne, `la ${attendu} ${m[2]} n’a pas de ligne ${b > p.length ? b : a} : elle en compte ${p.length}, sans les lignes vides.`); return '' }
    return `${genre === 'visible' ? 'S' : 'R'}${genre === 'visible' ? m[2].padStart(3, '0') : m[2].padStart(2, '0')}:L${numero(a)}${b > a ? `-L${numero(b)}` : ''}`
  }
  const trois = (nom: string, affiche: string, modele: string) => (s.champs.get(nom) ?? []).filter((x) => x.v.trim()).flatMap((x) => {
    if (x.v.includes(A_REMPLIR)) { souci(x.ligne, `« ${affiche} » reste à remplir.`); return [] }
    const m = x.v.split('|').map((y) => y.trim())
    if (m.length !== 3) { souci(x.ligne, `« ${affiche} » s’écrit en trois parties séparées par des barres : ${modele}`); return [] }
    return [{ x, m }]
  })
  const utiles = trois('verification utile', 'Vérification utile', 'heure de sortie | registre | pièce réservée 1, ligne 2').map(({ x, m }) => {
    if (m[0].length < 3) souci(x.ligne, 'dites ce qu’il fallait vérifier avant la première barre.')
    return { point: m[0], document: m[1] || null, preuve: endroit(x, m[2], 'reservee') }
  })
  const faites = trois('deja fait', 'Déjà fait', 'registre | heure de sortie | pièce visible 1, ligne 2').map(({ x, m }) => {
    if (m[0].length < 3) souci(x.ligne, 'nommez le document avant la première barre.')
    return { document: m[0], point: m[1] || null, ref: endroit(x, m[2], 'visible') }
  })
  if (aucune && utiles.length) souci(s.ligne, 'la solution dit qu’il n’y a rien à vérifier, et cite pourtant une vérification utile.')
  if (!aucune && !s.champs.get('verification utile')?.some((x) => x.v.trim())) souci(s.ligne, 'indiquez au moins une « Vérification utile », ou répondez oui à « Aucune vérification utile ».')
  const mots = s.champs.get('mots a cacher')?.[0]
  if (mots?.v.includes(A_REMPLIR)) souci(mots.ligne, '« Mots à cacher » reste à remplir. Supprimez la ligne s’il n’y en a pas.')
  return {
    code: code?.v ?? '', coupure: coupure?.v ?? '', question: question?.v ?? '', difficulte, fictif: !reelle, mediatisee: false,
    autorisation: reelle ? { reference: aut[0]?.v ?? '', delivree_par: aut[1]?.v ?? '', perimetre: aut[2]?.v ?? '', le: aut[3]?.v ?? '' } : null, pieces: lues,
    corrige: { resume: resume?.v ?? '', aucune_verification_utile: aucune, verifications_utiles: utiles, deja_faites: faites, fausses_pistes: (s.champs.get('fausse piste') ?? []).map((x) => x.v.trim()).filter(Boolean), marqueurs: (mots?.v ?? '').split(';').map((x) => x.trim()).filter(Boolean) },
  }
}
