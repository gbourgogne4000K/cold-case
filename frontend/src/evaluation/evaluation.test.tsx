import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { decoder, lignesDe, lireDate, lireFichier, MODELE } from './fichier'
import { aFaire } from './Jugement'
import { lisible, type BlocResultats, type Effectifs, type LigneTravail, type Resultats } from './modele'
import { Rapport } from './Resultats'

const BON = `=== DOSSIER ===
Code : ESSAI-1
Date de coupure : 30/06/2020
Question : Que reste-t-il à vérifier
  sur cette remise ?
Difficulté : 2 (moyen)

=== Pièce visible ===
Disponible le : 2020-02-01
Texte :
L01 - Objet : une ligne avec deux points.

=====
# ceci est du texte
=== PIECE RESERVEE ===
Texte :
La quittance donne l'heure.
Deuxième ligne.
=== SOLUTION ===
Résumé : La quittance donne l'heure.
Vérification utile : heure | quittance | pièce réservée 1, lignes 1 à 2
Déjà fait : liste | | pièce visible 1, ligne 2
Mots à cacher : quittance verte ; Zibeline
`
const messages = (t: string) => lireFichier(t).soucis.map((s) => `${s.ligne} ${s.message}`).join('\n')

describe('fichier de dossiers', () => {
  it('lit un dossier complet, avec les numéros de ligne du serveur', () => {
    const { cas, soucis } = lireFichier(BON.replace(/\n/g, '\r\n'))
    expect(soucis).toEqual([]); expect(cas).toHaveLength(1)
    expect(cas[0]).toMatchObject({ code: 'ESSAI-1', coupure: '2020-06-30', question: 'Que reste-t-il à vérifier sur cette remise ?', difficulte: 2, fictif: true, corrige: { verifications_utiles: [{ point: 'heure', document: 'quittance', preuve: 'R01:L01-L02' }], deja_faites: [{ document: 'liste', point: null, ref: 'S001:L02' }], marqueurs: ['quittance verte', 'Zibeline'] } })
    expect(lignesDe(cas[0].pieces[0].texte)).toEqual(['Objet : une ligne avec deux points.', '=====', '# ceci est du texte'])
  })
  it('refuse le modèle non rempli, ligne par ligne', () => { const l = lireFichier(MODELE); expect(l.cas).toEqual([]); expect(l.soucis.every((s) => s.message.includes('reste à remplir'))).toBe(true); expect(l.soucis.length).toBeGreaterThan(20) })
  it('dit ce qui ne va pas', () => {
    expect(messages(BON.replace('=== PIECE RESERVEE ===', '=== PIECE RESERVE ==='))).toContain('n’est pas reconnu')
    expect(messages(BON.replace('Mots à cacher', 'Mot à cachr'))).toContain('n’est pas un champ connu')
    expect(messages(BON.replace('30/06/2020', '31/06/2020'))).toContain('n’est pas une date')
    expect(messages(BON.replace('lignes 1 à 2', 'ligne 3'))).toContain('n’a pas de ligne 3')
    expect(messages(BON.replace('Code : ESSAI-1', ''))).toContain('« Code » manque')
    expect(messages(BON + BON)).toContain('sert déjà'); expect(messages('bonjour')).toContain('avant le premier titre'); expect(messages('')).toContain('aucun dossier')
    expect(messages(BON.replace('Difficulté', 'Affaire réelle : oui\nDifficulté'))).toContain('« Autorisation » manque')
    expect(messages(BON.replace('Difficulté', 'Affaire médiatisée : oui\nDifficulté'))).toContain('médiatisée')
  })
  it('accepte les encodages du Bloc-notes et refuse un document Word', () => {
    expect(decoder(new Uint8Array([0x50, 0xe9]).buffer)).toBe('Pé'); expect(decoder(new TextEncoder().encode('\ufeffé').buffer as ArrayBuffer)).toBe('é')
    expect(() => decoder(new Uint8Array([0x50, 0x4b, 3, 4]).buffer)).toThrow('Word')
  })
  it('dates', () => { expect(lireDate('1/2/2020')).toBe('2020-02-01'); expect(lireDate('29/02/2021')).toBeNull(); expect(lireDate('juin 2020')).toBeNull() })
})

it('nomme un passage en clair', () => { expect(lisible('S002@1:L04')).toBe('Pièce 2, ligne 4'); expect(lisible('R01:L02-L03')).toBe('Pièce réservée 1, lignes 2 à 3') })

it('ne propose à un évaluateur que ce qui lui reste à faire', () => {
  const x = (a: Partial<LigneTravail['aveugle']>, b: Partial<LigneTravail['issue']> = {}, revele = false, pistes = 1): LigneTravail => ({ code: 'a', cas: 'C', pistes, abstention: !pistes, revele, aveugle: { avis_rendus: 0, le_mien: false, desaccord: false, ...a }, issue: { avis_rendus: 0, le_mien: false, desaccord: false, ...b } })
  expect([aFaire(x({})), aFaire(x({ avis_rendus: 1, le_mien: true })), aFaire(x({ avis_rendus: 2, desaccord: true })), aFaire(x({ avis_rendus: 2, desaccord: true, le_mien: true }))]).toEqual(['juger', null, 'arbitrer', null])
  expect([aFaire(x({ avis_rendus: 2, le_mien: true }, {}, true)), aFaire(x({ avis_rendus: 2 }, {}, true, 0)), aFaire(x({ avis_rendus: 2 }, { avis_rendus: 2, desaccord: true }, true))]).toEqual(['issue', null, 'arbitrer'])
})

describe('résultats', () => {
  const e = (passages: number): Effectifs => ({ passages, dossiers: 3, lecteurs: 3, reussis: 1, echecs: 0, inconnus: passages - 1, non_rendus: 1, abstentions: 0, abstentions_justifiees: 0, pistes: 1, issues: { utile_confirmee: 1 }, fausses_alertes: { total: 0, dossiers_juges: 1, maximum_par_dossier: 0 }, depots_refuses: { citation_invalide: 2 }, minutes_analyste: { mediane: null, total: 0, connus: 0 }, minutes_verification: { mediane: 4.5, total: 9, connus: 2 }, calcul: { appels: 2, jetons: 1200, secondes: 3, cout: null, appels_sans_tarif: 2 } })
  const bloc = (n: number): BlocResultats => ({ conditions: { recherche_seule: e(n), application_initiale: e(n), application_augmentee: e(n) }, a_dossier_comparable: { par_dossier: [{ cas: 'C01', difficulte: 1, conditions: { recherche_seule: { reussis: 1, echecs: 0, inconnus: 0 } } }], paires: [{ premiere: 'recherche_seule', seconde: 'application_initiale', premiere_meilleure: 1, seconde_meilleure: 0, identiques: 0, non_comparables: 2 }] }, comptes_a_part: { passages: 1, raisons: { 'exposition antérieure': 1 } } })
  const r: Resultats = { campagne: 'x', lot: 'reserve', close_le: '2027-01-01T10:00:00Z', cloture_anticipee: 'Un lecteur est parti.', graine: 7, mesure: 'Dossiers réussis.', mesure_principale: bloc(3), motif_sans_mesure: null, essai_du_dispositif: { avertissement: "Il ne mesure l'efficacité de rien.", ...bloc(5) }, accord: { points_juges_deux_fois: 4, desaccords: 1, arbitrages: 1, arbitrages_sans_aveugle: 1 }, limites: ['Petit échantillon.'] }
  const rendre = (x: Resultats) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><MemoryRouter><Rapport r={x} /></MemoryRouter></QueryClientProvider>)
  it('sépare la mesure de l’essai, montre les limites avant les nombres, aucun pourcentage', () => {
    const h = rendre(r), i = (t: string) => { const n = h.indexOf(t); expect(n, t).toBeGreaterThan(-1); return n }
    expect(i('mesure l&#x27;efficacité de rien')).toBeLessThan(i('Petit échantillon.')); expect(i('Petit échantillon.')).toBeLessThan(i('<h3>Mesure principale')); expect(i('<h3>Mesure principale')).toBeLessThan(i('<h3>Essai du dispositif'))
    expect(h).toContain('Un lecteur est parti.'); expect(h).toContain('qui connaissait la solution'); expect(h).toContain('<td>inconnu</td>'); expect(h).not.toContain('%')
  })
  it('sans lecteur humain, le motif vient en tête et il n’y a pas de mesure', () => {
    const h = rendre({ ...r, mesure_principale: null, motif_sans_mesure: 'Rien à mesurer.' })
    expect(h.indexOf('Rien à mesurer.')).toBeLessThan(h.indexOf('<h3>')); expect(h).not.toContain('<h3>Mesure principale')
  })
})
