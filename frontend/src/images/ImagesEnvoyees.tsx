import type { ImageEnvoyee } from '../api/modeles'
import { adresse } from '../api/client'
import { Ref } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { afficherDate } from '../lib/nombres'
import { pluriel } from '../lib/texte'

/** Aperçu d'envoi : chaque image telle qu'elle part. Ce sont les octets mêmes de la pièce préparée, l'empreinte en fait foi. */
export function ImagesEnvoyees({ images, mention }: { images: ImageEnvoyee[]; mention: string | null }) {
  const { case_ } = useDossier()
  if (!images.length) return null
  return (
    <section className="images-envoyees"><h4>{pluriel(images.length, 'image jointe', 'images jointes')}</h4>
      <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>{mention}</span></p>
      {images.map((i) => <figure key={i.ref}>
        <a href={adresse('/cases/{case}/sources/{source}/original', { case: case_, source: i.source })} target="_blank" rel="noreferrer" title="Voir en grand"><img src={adresse('/cases/{case}/sources/{source}/original', { case: case_, source: i.source })} alt={`${i.source}, telle qu'elle part`} /></a>
        <figcaption><Ref r={i.ref} />{i.montre !== i.ref && <span> montrée comme <code>{i.montre}</code></span>}, {i.largeur} × {i.hauteur} pixels, {i.verification.rectangles ? pluriel(i.verification.rectangles, 'rectangle noir', 'rectangles noirs') : 'aucun rectangle'}.
          <span className="secondaire"> Vérifiée par {i.verification.par}, {afficherDate(i.verification.le)}, d'après {i.verification.original}{i.verification.page ? `, page ${i.verification.page}` : ''}. Empreinte <code>{i.empreinte.slice(0, 16)}</code></span></figcaption></figure>)}
    </section>
  )
}
