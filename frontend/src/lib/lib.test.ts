import { describe, expect, it } from 'vitest'
import { neutraliser, versCsv } from './csv'
import { libelle, libelleCle, ton, traduireValidation } from './libelles'
import { afficherDuree, afficherInstant, afficherNombre, graduations, versFlottant } from './nombres'
import { fragmenter, genreRef, reperer, versPointsDeCode, versUtf16 } from './texte'

const n = (t: string) => t.replace(/[\u00a0\u202f]/g, ' ')
describe('nombres et heures', () => {
  it('écrit les rationnels en français sans inventer de décimales', () => {
    expect(afficherNombre('91/2')).toBe('45,5'); expect(afficherNombre('1/3')).toBe('1/3'); expect(afficherNombre(null)).toBe('inconnu'); expect(afficherNombre('libre')).toBe('libre')
    expect(n(afficherNombre(-12345))).toBe('-12 345'); expect(versFlottant('1,80')).toBe(1.8); expect(versFlottant('x')).toBeNull()
  })
  it("garde l'heure civile de la pièce, quel que soit le fuseau du poste", () => {
    expect(n(afficherInstant(0, '2026-06-02T12:00:00+02:00'))).toBe('12 h 00')
    expect(n(afficherInstant('151/2', '2026-06-02T20:59:00-10:00'))).toBe('21 h 00 min 15,5 s')
    expect(n(afficherInstant(4 * 3600, '2026-06-02T22:00:00+02:00'))).toBe('2 h 00 (+1 j)')
    expect(n(afficherDuree(165))).toBe('2 min 45 s'); expect(n(afficherDuree(0))).toBe('0 s')
  })
  it('gradue un axe de temps par pas usuels', () => { expect(graduations(0, 600, 5, true)).toEqual([0, 120, 240, 360, 480, 600]) })
})
describe('texte', () => {
  it('convertit les positions au-delà du plan de base', () => { const t = 'a😀b'; expect(versPointsDeCode(t, 3)).toBe(2); expect(versUtf16(t, 2)).toBe(3) })
  it('découpe des marques qui se chevauchent sans perdre un caractère', () => {
    const f = fragmenter('abcdef', [{ debut: 1, fin: 4, classe: 'x' }, { debut: 3, fin: 5, classe: 'y' }])
    expect(f.map((x) => x.texte).join('')).toBe('abcdef'); expect(f.find((x) => x.texte === 'd')!.marques).toHaveLength(2)
  })
  it('reconnaît les références et laisse le reste', () => {
    expect(genreRef('S001@1:L02[3:9]')).toBe('passage'); expect(genreRef('M20-01')).toBe('fiche'); expect(genreRef('R01')).toBeNull()
    expect(reperer("Il faut d'abord M20.1, voir A001 et S001@1:L02.").filter((m) => m.ref).map((m) => m.ref)).toEqual(['M20.1', 'A001', 'S001@1:L02'])
  })
})
describe('CSV', () => {
  it('neutralise les formules, même précédées d’un blanc', () => {
    for (const t of ['=1+1', '+33', '-2+3', '@SUM(A1)', ' =A1', '\t=A1', '＝A1']) expect(neutraliser(t === '+33' ? '+33 x' : t)).toMatch(/^'/)
    expect(neutraliser('-12,5')).toBe('-12,5'); expect(neutraliser('texte')).toBe('texte')
    expect(versCsv([['a"b', { ref: 'A001' }, { etat: 'x', texte: '=1' }, null]])).toBe('\ufeff"a""b";"A001";"\'=1";""\r\n')
  })
})
describe('libellés', () => {
  it('accentue les codes et respecte les phrases', () => {
    expect(libelle('reponse_etayee')).toBe('Réponse étayée'); expect(libelle('defaut_d_acces')).toBe("Défaut d'accès"); expect(libelle('a_demander')).toBe('À demander'); expect(libelle('Porte A')).toBe('Porte A'); expect(libelle('mesure')).toBe('Mesure')
    expect(libelleCle('reserve')).toBe('Réserve'); expect(ton('incompatible')).toBe('ecart'); expect(ton('tension_sous_hypotheses')).toBe('revoir'); expect(libelle('tension_sous_hypotheses')).toBe('Tension sous ces hypothèses'); expect(ton('inconnu_du_lot')).toBe('neutre')
  })
  it('traduit les refus du validateur', () => { expect(traduireValidation('Field required')).toBe('Champ requis.'); expect(traduireValidation('Value error, Heure illisible')).toBe('Heure illisible') })
})
