import { useQueries } from '@tanstack/react-query'
import { useEffect, useMemo, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { appeler } from '../api/client'
import type { Fiche, VueModule } from '../api/modeles'
import { useLire } from '../api/requetes'
import { Chargement, Etat, EtiquetteIA, Texte, VueErreur } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { useMemoire } from '../lib/memoire'
import { Blocs } from '../vues/Bloc'

/** Titre de page. Celui de la fenêtre ne nomme que l'écran : ni dossier, ni personne, ni extrait. */
export function PageTitre({ titre, surtitre, children, actions, fenetre }: { titre: string; surtitre?: ReactNode; children?: ReactNode; actions?: ReactNode; fenetre?: string }) {
  useEffect(() => { document.title = `${fenetre ?? (/^M\d\d/.exec(titre)?.[0] ?? titre)} · Cold Case` }, [titre, fenetre])
  return (
    <header className="titre-page">
      <div>{surtitre && <p className="surtitre">{surtitre}</p>}<h1 tabIndex={-1}>{titre}</h1>{children && <div className="chapo">{children}</div>}</div>
      {actions && <div className="actions-page">{actions}</div>}
    </header>
  )
}

/** Modules d'un écran thématique : leurs fiches réelles à gauche, les vues de la fiche choisie à droite. */
export function FichesModules({ modules, cle, vide }: { modules: string[]; cle: string; vide: string }) {
  const { case_, lien, peut } = useDossier()
  const methode = useLire('GET /methode', {}, { staleTime: Infinity })
  const rs = useQueries({ queries: modules.map((module) => ({ queryKey: ['api', case_, 'GET /cases/{case}/modules/{module}', { case: case_, module }, undefined], queryFn: () => appeler('GET /cases/{case}/modules/{module}', { chemin: { case: case_, module } }) })) })
  const [choix, choisir] = useMemoire(`theme:${case_}:${cle}`, '')
  const vues = rs.map((r) => r.data).filter((x): x is VueModule => x !== undefined)
  const fiches = useMemo(() => vues.flatMap((v) => v.fiches), [vues]) // eslint-disable-line
  const f: Fiche | undefined = fiches.find((x) => x.code === choix) ?? [...fiches].sort((a, b) => b.modifie_le.localeCompare(a.modifie_le))[0]
  const erreur = rs.find((r) => r.error && !r.data)?.error
  if (erreur) return <VueErreur erreur={erreur} reessayer={() => rs.forEach((r) => void r.refetch())} />
  if (vues.length < modules.length || !methode.data) return <Chargement quoi="Lecture des fiches" />
  return (
    <section className="theme">
      <nav className="theme-modules" aria-label="Fiches par module">{vues.map((v) => {
        const m = methode.data.find((x) => x.id === v.module.id)!, dispo = m.operations.some((o) => o.disponible)
        return (
          <div key={m.id}>
            <h3><Link to={lien(`/methode/${m.id}`)}><span className="num">{m.id}</span>{m.titre}</Link></h3>
            {!dispo ? <p className="absent">{m.id} n'est pas encore disponible dans cette installation.</p> : (
              <ul>{v.fiches.map((x) => <li key={x.code}><button type="button" aria-pressed={x.code === f?.code} onClick={() => choisir(x.code)}><strong>{x.code}</strong><span>{x.titre}</span><EtiquetteIA ia={x.ia} />{x.a_reexaminer && <Icone nom="revoir" taille={12} />}</button></li>)}
                {peut('ecrire') && <li><Link className="ajout-fiche" to={lien(`/methode/${m.id}?fiche=nouvelle`)}><Icone nom="plus" taille={12} />{v.fiches.length ? 'Nouvelle fiche' : 'Commencer'}</Link></li>}</ul>)}
          </div>)
      })}</nav>
      <div className="theme-fiche">{f ? (
        <>
          <header><h2>{f.code} · {f.titre} <EtiquetteIA ia={f.ia} /></h2><Link className="bouton" to={lien(`/methode/${f.module}?fiche=${f.code}`)}>Ouvrir et modifier</Link></header>
          {f.a_reexaminer && <p className="bandeau ton-revoir"><Icone nom="revoir" /><span>À réexaminer. {f.motif_reexamen && <Texte t={f.motif_reexamen} />}</span></p>}
          <Alertes f={f} />
          <Blocs blocs={f.vues} />
        </>) : <div className="vide"><strong>Aucune fiche pour l'instant</strong><p>{vide}</p></div>}</div>
    </section>
  )
}

/** Alertes et résultats partiels de la fiche, à lire avant ses vues. */
function Alertes({ f }: { f: Fiche }) {
  const l = Object.entries(f.sections).flatMap(([k, s]) => [...(s.motif ? [{ k, t: s.motif, e: s.etat }] : []), ...s.alertes.map((t) => ({ k, t, e: 'a_revoir' }))])
  return l.length ? <ul className="alertes">{l.map((x, i) => <li key={i}><Etat etat={x.e} texte={`${f.module}.${x.k}`} /><span><Texte t={x.t} /></span></li>)}</ul> : null
}
