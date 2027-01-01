import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { Bloc as TBloc, BlocFrise, Dossier, EvenementDate } from '../api/modeles'
import { EtiquetteIA } from '../composants/base'
import { CtxDossier, FournisseurPreuve } from '../composants/contextes'
import { Relire } from '../composants/Volet'
import { differences } from '../composants/Donnees'
import { versFrise } from '../ecrans/Chronologie'
import { Bloc } from './Bloc'
import { lignesPlan } from './Espace'
import exemples from './exemples.json'
import { lignesFrise, ranger } from './Frise'
import { disposer } from './Graphe'
import { dessus } from './Scene3d'

const rendre = (e: ReactElement) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><MemoryRouter><CtxDossier.Provider value={{ id: 'x', role: 'responsable' } as Dossier}><FournisseurPreuve dossier="x">{e}</FournisseurPreuve></CtxDossier.Provider></MemoryRouter></QueryClientProvider>)
// Blocs réellement produits par les modules pendant leurs tests, un par module et par type.
const blocs = exemples as unknown as { module: string; bloc: TBloc }[]

describe('blocs de vue', () => {
  it('couvre les treize types du contrat', () => { expect(new Set(blocs.map((b) => b.bloc.type)).size).toBe(13) })
  it.each(blocs.map((b) => [`${b.module} ${b.bloc.type} ${b.bloc.titre}`, b.bloc] as const))('%s', (_, b) => {
    const h = rendre(<Bloc b={b} />)
    expect(h).not.toMatch(/NaN|undefined|\[object Object\]|Infinity|—/)
    expect(h).not.toContain("L'affichage a rencontré une erreur")
    if (!['citation', 'calcul'].includes(b.type)) expect(h).toContain(b.titre.replace(/&/g, '&amp;').replace(/'/g, '&#x27;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;'))
    if (['frise', 'plan', 'coupe', 'bandes'].includes(b.type) || (b.type === 'graphe' && b.noeuds.length)) { expect(h).toContain('>Tableau</button>'); expect(h).toContain('CSV') }
  })
  it('un type inconnu se dit, sans casser la fiche', () => { expect(rendre(<Bloc b={{ type: 'hologramme', titre: 'X' } as unknown as TBloc} />)).toContain('ne sait pas afficher') })
})
describe('mention de ce qu’une IA a écrit', () => {
  const avec = (role: string, ia: 'non_relu' | 'relu' | null) => renderToStaticMarkup(<QueryClientProvider client={new QueryClient()}><CtxDossier.Provider value={{ id: 'x', role } as Dossier}><Relire code="A001" rev={2} ia={ia} categorie="A" /></CtxDossier.Provider></QueryClientProvider>)
  it('dit « IA, non relu », puis « IA, relu », et rien pour une personne', () => {
    expect(rendre(<EtiquetteIA ia="non_relu" />)).toContain('IA, non relu'); expect(rendre(<EtiquetteIA ia="relu" />)).toContain('IA, relu'); expect(rendre(<EtiquetteIA ia={null} />)).toBe('')
  })
  it('ne propose de relire qu’à une personne qui en a le droit', () => {
    expect(avec('relecteur', 'non_relu')).toContain('J&#x27;ai relu'); expect(avec('analyste', 'non_relu')).not.toContain('J&#x27;ai relu'); expect(avec('analyste', 'non_relu')).toContain('Écrit par une IA'); expect(avec('responsable', 'relu')).toBe('')
  })
  it('suit l’événement dans la frise', () => {
    const e = { code: 'E001', libelle: 'Porte', lieu: null, acteurs: [], horloge: null, corrige: { min: 0, max: 1 }, brut: null, etat: 'a_examiner', ia: 'non_relu' } as unknown as EvenementDate
    expect(versFrise([e], null, 'acteur').pistes[0].elements[0].libelle).toBe('Porte (IA, non relu)')
  })
})
describe('frise', () => {
  const b: BlocFrise = { type: 'frise', titre: 'T', origine: '2026-03-02T20:00:00+01:00', unite: 's', pistes: [{ nom: 'P', elements: [{ libelle: 'a', min: null, max: 60, suppose: true }, { libelle: 'b', min: 30, max: 90, brut: { min: 0, max: 60 } }] }] }
  it('montre borne inconnue, supposé et brut sans les confondre', () => {
    const h = rendre(<Bloc b={b} />)
    expect(h).toContain('? '.trim()); expect(h).toMatch(/barre {2}suppose/); expect(h).toMatch(/barre brut/); expect(h).toContain('de inconnu à')
    expect(lignesFrise(b).lignes[0]).toContain('inconnu')
  })
  it('ne superpose pas deux boîtes qui se recouvrent', () => { expect(ranger([[0, 60], [30, 90], [95, 99], [60, 70]])).toEqual([0, 1, 0, 0]) })
  it('place un événement sur la piste de chacun de ses acteurs', () => {
    const e = { code: 'E001', libelle: 'x', lieu: null, acteurs: ['W', 'R'], horloge: null, assertions: [], reserves: null, etat: 'a_examiner', a_reexaminer: false, origine: '', corrige: { min: 0, max: 1 }, brut: null, statut: 'reference', motif: null, citations: [], bornes_incluses: true } as EvenementDate
    expect(versFrise([e], null, 'acteur').pistes.map((p) => p.nom)).toEqual(['R', 'W']); expect(versFrise([e], null, 'lieu').pistes[0].nom).toBe('Lieu non précisé')
  })
})
describe('graphe', () => {
  it('place tout le monde, cycle compris, sans superposition', () => {
    const ids = ['a', 'b', 'c', 'd', ...Array.from({ length: 40 }, (_, i) => `n${i}`)]
    const { pos } = disposer(ids.map((id) => ({ id })), [{ de: 'a', vers: 'b' }, { de: 'b', vers: 'c' }, { de: 'c', vers: 'a' }, { de: 'c', vers: 'd' }, { de: 'd', vers: 'd' }])
    expect(pos.size).toBe(44); expect(new Set([...pos.values()].map((p) => `${p.x}:${p.y}`)).size).toBe(44); expect(pos.get('b')!.x).toBeGreaterThan(pos.get('a')!.x)
  })
})
describe('scène et plan', () => {
  it('tire la vue de dessus des mêmes volumes, mention comprise', () => {
    const s = blocs.find((b) => b.bloc.type === 'scene3d')!.bloc
    if (s.type !== 'scene3d') throw new Error()
    expect(lignesPlan(dessus(s)).lignes.length).toBeGreaterThanOrEqual(s.volumes.length + 2); expect(rendre(<Bloc b={s} />)).toContain('Illustration, pas une observation')
  })
})
it('compare deux contenus chemin par chemin', () => { expect(differences({ a: 1, b: [1, 2] }, { a: 1, b: [1, 3], c: 0 })).toEqual([{ chemin: ['b', '1'], a: 2, b: 3 }, { chemin: ['c'], a: undefined, b: 0 }]) })
