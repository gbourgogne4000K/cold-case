import { useEffect, useId, useRef, type ReactNode } from 'react'
import { Icone } from './Icone'

/** Fenêtre modale bâtie sur <dialog> : focus retenu, Échap, retour du focus à l'élément d'origine. */
export function Modale({ titre, children, fermer, large, verrouillee }: { titre: string; children: ReactNode; fermer: () => void; large?: boolean; verrouillee?: boolean }) {
  const ref = useRef<HTMLDialogElement>(null)
  const id = useId()
  useEffect(() => {
    const d = ref.current!
    const avant = document.activeElement as HTMLElement | null
    if (!d.open) d.showModal()
    return () => { d.close(); if (avant?.isConnected) avant.focus() }
  }, [])
  return (
    <dialog ref={ref} className={large ? 'modale large' : 'modale'} aria-labelledby={id} onKeyDown={(e) => e.stopPropagation()}
      onCancel={(e) => { e.preventDefault(); if (!verrouillee) fermer() }} onMouseDown={(e) => { if (e.target === e.currentTarget && !verrouillee) fermer() }}>
      <div className="modale-corps">
        <header>
          <h2 id={id}>{titre}</h2>
          {!verrouillee && <button type="button" className="icone-seule" onClick={fermer} aria-label="Fermer la fenêtre"><Icone nom="fermer" /></button>}
        </header>
        {children}
      </div>
    </dialog>
  )
}
