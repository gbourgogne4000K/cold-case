import { useId, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Champ } from '../composants/base'
import { useSession } from '../composants/contextes'
import { lisible, nomPiece, numero, type PieceCas } from './modele'
import './evaluation.css'

/** Cadre des écrans d'évaluation : ils vivent hors d'un dossier, avec leur propre en-tête. */
export function Page({ children, large }: { children: ReactNode; large?: boolean }) {
  const { profil, quitter } = useSession()
  return (
    <>
      <header className="bandeau-haut souple"><Link to="/" className="marque"><img src="/icone.svg" alt="" width="22" height="22" />Cold Case</Link><span className="espace" /><Link to="/">Dossiers</Link><Link to="/evaluations">Évaluations</Link><span>{profil.nom}</span><button type="button" onClick={quitter}>Se déconnecter</button></header>
      <main className={`page evaluation ${large ? '' : 'accueil'}`}>{children}</main>
    </>
  )
}

/** Une question, des réponses à cocher, une seule possible. */
export function Choix<K extends string>({ question, aide, reponses, valeur, choisir, erreur, desactive }: { question: string; aide?: ReactNode; reponses: [K, string, string?][]; valeur: K | null; choisir: (k: K) => void; erreur?: string; desactive?: boolean }) {
  const id = useId()
  return (
    <div className="champ choix" role="radiogroup" aria-labelledby={id} aria-describedby={aide || erreur ? `${id}-a` : undefined}>
      <strong id={id}>{question}</strong>
      {(aide || erreur) && <div id={`${id}-a`}>{aide && <span className="aide">{aide}</span>}{erreur && <span className="erreur-champ">{erreur}</span>}</div>}
      <div className={reponses.some((r) => r[2]) ? 'reponses hautes' : 'reponses'}>{reponses.map(([k, t, suite]) => <label key={k} className="coche"><input type="radio" name={id} checked={valeur === k} disabled={desactive} onChange={() => choisir(k)} /><span>{t}{suite && <span className="aide">{suite}</span>}</span></label>)}</div>
    </div>
  )
}

/** Désigne une ligne d'une pièce : d'abord la pièce, puis la ligne, avec son texte. */
export function ChoixLigne({ pieces, ref_, choisir, desactive }: { pieces: PieceCas[]; ref_: string; choisir: (ref: string) => void; desactive?: boolean }) {
  const [voulue, vouloir] = useState('')
  const code = ref_.split(':')[0] || (pieces.length === 1 ? pieces[0].code : voulue), p = pieces.find((x) => x.code === code)
  return (
    <div className="choix-ligne">
      <Champ titre="Pièce">{(a) => <select {...a} value={code} disabled={desactive} onChange={(e) => { vouloir(e.target.value); choisir('') }}><option value="">Choisir…</option>{pieces.map((x) => <option key={x.code} value={x.code}>{nomPiece(x.code)}{x.nom ? ` : ${x.nom}` : ''}</option>)}</select>}</Champ>
      <Champ titre="Ligne">{(a) => <select {...a} value={ref_} disabled={desactive || !p} onChange={(e) => choisir(e.target.value)}><option value="">Choisir…</option>{p?.lignes.map((t, i) => <option key={i} value={`${p.code}:L${numero(i + 1)}`}>{i + 1}. {t.length > 110 ? `${t.slice(0, 110)}…` : t}</option>)}</select>}</Champ>
    </div>
  )
}

/** Texte d'une pièce, lignes numérotées. Les passages cités sont marqués ; un bouton facultatif cite la ligne. */
export function TextePiece({ p, marquees = [], citer }: { p: PieceCas; marquees?: string[]; citer?: (ref: string) => void }) {
  return <ol className="texte-piece">{p.lignes.map((t, i) => { const ref = `${p.code}:L${numero(i + 1)}`; return <li key={i} id={`ligne-${ref}`} className={marquees.includes(ref) ? 'marquee' : undefined}><span className="rang" aria-hidden="true">{i + 1}</span><span className="lecture">{t}</span>{citer && <button type="button" className="discret" onClick={() => citer(ref)} aria-label={`Citer ${lisible(ref)}`}>Citer</button>}</li> })}</ol>
}
