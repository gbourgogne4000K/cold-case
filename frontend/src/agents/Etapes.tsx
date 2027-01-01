import type { PlanAgents } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Ref } from '../composants/base'
import { categorie } from '../lib/libelles'

type Plan = Partial<Pick<PlanAgents, 'vagues' | 'laisses_de_cote' | 'attendent_le_registre'>> & Record<string, unknown>
const nomsEtapes = (p: Plan) => ((p.vagues ?? []) as { nom: string }[]).map((v) => v.nom)
export const rangEtape = (p: Plan) => Number(p.etape ?? 0)
/** Reste-t-il une étape après celle-ci ? */
export const resteUneEtape = (p: Plan) => rangEtape(p) < nomsEtapes(p).length - 1

/** Les étapes d'une étude, dans l'ordre. `courante` absente : rien n'est lancé. */
export function Etapes({ plan, courante, finie }: { plan: Plan; courante?: number; finie?: boolean }) {
  const l = nomsEtapes(plan)
  if (l.length < 2) return null
  return <ol className="etapes" aria-label="Étapes de l'étude">{l.map((n, i) => {
    const faite = courante !== undefined && (i < courante || (finie && i === courante)), ici = courante === i && !finie
    return <li key={n} className={ici ? 'ici' : faite ? 'faite' : ''} aria-current={ici ? 'step' : undefined}><span className="num">{i + 1}</span>{n}{ici && <span className="secondaire">en cours</span>}{faite && <span className="secondaire">faite</span>}</li>
  })}</ol>
}

/** Ce que les agents n'ont pas reçu, ou ne peuvent pas encore faire. Rien n'est omis en silence. */
export function NonTransmis({ plan }: { plan: Plan }) {
  const roles = useLire('GET /roles', {}, { staleTime: Infinity }), ms = useLire('GET /methode', {}, { staleTime: Infinity })
  const laisses = (plan.laisses_de_cote ?? []) as { tache: string; role: string; categorie: string; nombre: number; codes: string[] }[], attendent = (plan.attendent_le_registre ?? []) as string[]
  const total = laisses.reduce((n, x) => n + x.nombre, 0), modules = [...new Set(attendent.map((o) => o.slice(0, 3)))]
  if (!total && !modules.length) return null
  return (
    <>
      {total > 0 && <details className="non-transmis"><summary>Trop d'éléments pour tout transmettre : {total} laissés de côté</summary>
        <p className="secondaire">Un agent ne peut pas tout lire d'un coup. Ces éléments restent au dossier, mais l'agent nommé ne les a pas vus.</p>
        <ul>{laisses.map((x, i) => <li key={i}><strong>{roles.data?.find((r) => r.id === x.role)?.nom ?? x.role}</strong> ({x.tache}) : {x.nombre} {x.categorie === 'fiches' ? (x.nombre > 1 ? 'fiches' : 'fiche') : categorie(x.categorie, x.nombre).toLowerCase()}, {x.codes.join(', ')}</li>)}</ul></details>}
      {modules.length > 0 && <details className="non-transmis"><summary>Travaux qui attendent des éléments acceptés : {attendent.length}</summary>
        <p className="secondaire">Ils partent de ce qui est déjà au dossier. Ils se feront quand vous aurez accepté des lectures.</p>
        <ul>{modules.map((m) => <li key={m}><strong>{ms.data?.find((x) => x.id === m)?.titre ?? m}</strong> <span className="suite-refs">{attendent.filter((o) => o.startsWith(m)).map((o) => <Ref key={o} r={o} />)}</span></li>)}</ul></details>}
    </>
  )
}
