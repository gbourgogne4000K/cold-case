// Un agent pense reconnaître l'affaire : le bandeau reste visible sur tous les écrans du dossier, sans jamais nommer de quoi il s'agit.
import { useLire } from '../api/requetes'
import { Ref } from './base'
import { useDossier } from './contextes'
import { Icone } from './Icone'

export function SignalReconnaissance() {
  const { case_ } = useDossier()
  const q = useLire('GET /cases/{case}/reconnaissance', { chemin: { case: case_ } })
  if (!q.data?.signal) return null
  return (
    <details className="bandeau ton-revoir"><summary><Icone nom="revoir" />Un agent pense reconnaître cette affaire. Sa lecture n'est pas neuve.</summary>
      <p>{q.data.phrase}</p>
      {q.data.passages.length > 0 && <p>Passages en cause : <span className="suite-refs">{q.data.passages.map((r) => <Ref key={r} r={r} />)}</span></p>}
      <p>{q.data.elements.length ? <>Ce qui en découle : <span className="suite-refs">{q.data.elements.map((r) => <Ref key={r} r={r} />)}</span></> : 'Rien de validé n\'en découle pour l\'instant.'}</p>
    </details>
  )
}
