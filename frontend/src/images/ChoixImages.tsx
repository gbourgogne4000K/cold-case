import type { Piece } from '../api/modeles'
import { adresse } from '../api/client'
import { useDossier } from '../composants/contextes'

const MAX = 6
export const estPreparee = (s: Piece) => s.meta.preparation !== undefined

/** Images à joindre à un plan, choisies une par une. Rien n'est coché d'avance. */
export function ChoixImages({ sources, choisies, changer, lit }: { sources: Piece[]; choisies: string[]; changer: (l: string[]) => void; lit: boolean }) {
  const { case_ } = useDossier()
  const l = sources.filter(estPreparee), prises = choisies.filter((c) => l.some((s) => s.code === c))
  return (
    <details><summary>Images jointes : {prises.length ? prises.join(', ') : 'aucune'}</summary>
      {!l.length ? <p className="aide">Aucune image préparée. Ouvrez une photo, un croquis ou une page de PDF, puis choisissez « Préparer pour les agents ».</p> : <>
        <div className="choix-images">{l.map((s) => <label key={s.code} className={`coche ${s.transmissible ? '' : 'inactive'}`}>
          <img src={adresse('/cases/{case}/sources/{source}/original', { case: case_, source: s.code })} alt="" loading="lazy" />
          <span><input type="checkbox" checked={prises.includes(s.code)} disabled={!prises.includes(s.code) && (prises.length >= MAX || !s.transmissible)} onChange={(e) => changer(e.target.checked ? [...prises, s.code] : prises.filter((x) => x !== s.code))} />{s.code} · {s.titre}{!s.transmissible && <span className="aide">Envoi non autorisé</span>}</span></label>)}</div>
        <p className="aide">{lit || !prises.length ? `${MAX} images au plus. Vous les reverrez avant de donner votre accord.` : 'Seul Claude sait lire une image. Choisissez-le, ou décochez les images.'}</p></>}
    </details>
  )
}
