import { useState } from 'react'
import { Ref } from '../composants/base'

const VUS = 3
/** Le texte même des pièces, à comparer avec ce que l'agent en a tiré. */
export function Passages({ l }: { l: { ref: string; texte: string; coupe: boolean }[] }) {
  const [tout, montrer] = useState(false)
  if (!l.length) return <p className="absent">Aucun passage cité.</p>
  return (
    <div className="passages-cites">
      {(tout ? l : l.slice(0, VUS)).map((p) => <figure key={p.ref}><blockquote>{p.texte || <em>sans texte</em>}{p.coupe && ' […]'}</blockquote><figcaption><Ref r={p.ref} /></figcaption></figure>)}
      {l.length > VUS && !tout && <button type="button" className="lien" onClick={() => montrer(true)}>Voir les {l.length - VUS} autres passages</button>}
    </div>
  )
}
