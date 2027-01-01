import { Ref } from '../composants/base'
import { Donnees } from '../composants/Donnees'
import { categorie } from '../lib/libelles'

interface Element { code: string; categorie?: string; module?: string; statut?: string; donnees?: Record<string, unknown>; sections?: Record<string, Record<string, unknown>> }
const PHRASES = ['proposition', 'enonce', 'question', 'titre', 'nom', 'libelle', 'description', 'mention']
const phrase = (e: Element) => { const d = e.donnees ?? {}, k = PHRASES.find((x) => typeof d[x] === 'string'); return k ? String(d[k]) : e.module ? `fiche du module ${e.module}` : '' }

function Liste({ titre, aide, l, ouvert }: { titre: string; aide: string; l: Element[]; ouvert?: boolean }) {
  if (!l.length) return null
  return (
    <details className="elements-envoyes" open={ouvert}><summary>{titre} ({l.length})</summary><p className="secondaire">{aide}</p>
      <ul>{l.map((e) => <li key={e.code}><details><summary>{categorie(e.categorie ?? 'MOD')} <Ref r={e.code} /> {phrase(e)}</summary>{e.donnees ? <Donnees d={e.donnees} /> : Object.entries(e.sections ?? {}).map(([k, s]) => <section key={k}><h4>{e.module}.{k}</h4><Donnees d={s} /></section>)}</details></li>)}</ul></details>
  )
}

/** Ce qui part en plus des passages : ce que les agents ont déjà tiré des pièces, et ce que le dossier contient. */
export function ElementsEnvoyes({ requete }: { requete: unknown }) {
  const d = (requete as { donnees?: { objets?: Element[]; fiches?: Element[] } } | null)?.donnees, l = [...(d?.objets ?? []), ...(d?.fiches ?? [])]
  return (
    <>
      <Liste ouvert titre="Trouvé par les étapes précédentes" aide="Personne ne l'a encore relu. L'agent en est averti." l={l.filter((e) => e.statut)} />
      <Liste titre="Éléments du dossier" aide="Ils accompagnent les passages pour que l'agent puisse s'y référer." l={l.filter((e) => !e.statut)} />
    </>
  )
}
