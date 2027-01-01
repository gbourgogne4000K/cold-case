import { useMemo, useState } from 'react'
import { useLire } from '../api/requetes'
import { Lecture, Vide } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Modale } from '../composants/Modale'
import { useMemoire } from '../lib/memoire'
import { reduire } from '../lib/texte'

/** Choix d'un passage dans une pièce : une unité, ou une plage en cliquant la dernière avec Majuscule. */
export function ChoixPassage({ choisir, fermer }: { choisir: (ref: string) => void; fermer: () => void }) {
  const { case_ } = useDossier()
  const [piece, poserPiece] = useMemoire<string>(`choix-piece:${case_}`, '')
  const [q, poserQ] = useState('')
  const [de, poserDe] = useState<number | null>(null)
  const [a, poserA] = useState<number | null>(null)
  const biblio = useLire('GET /cases/{case}/sources', { chemin: { case: case_ } })
  const code = biblio.data?.sources.some((s) => s.code === piece) ? piece : (biblio.data?.sources[0]?.code ?? '')
  const unites = useLire('GET /cases/{case}/sources/{source}/units', { chemin: { case: case_, source: code }, requete: { limite: 500 } }, { enabled: code !== '' })
  const liste = unites.data?.unites
  const visibles = useMemo(() => { const m = reduire(q); return (liste ?? []).map((u, i) => ({ u, i })).filter(({ u }) => !m || reduire(`${u.repere} ${u.texte}`).includes(m)) }, [liste, q])
  const [x, y] = de === null ? [-1, -1] : [Math.min(de, a ?? de), Math.max(de, a ?? de)]
  const ref = de === null || !liste ? '' : `${code}@${unites.data!.rev}:${liste[x].repere}${y > x ? `-${liste[y].repere}` : ''}`
  return (
    <Modale titre="Choisir un passage" fermer={fermer} large>
      <Lecture q={biblio}>{(b) => b.sources.length === 0 ? <Vide titre="Aucune pièce lisible">Importez une pièce dans la bibliothèque, puis revenez ici.</Vide> : (
        <>
          <div className="barre-filtres">
            <label>Pièce <select value={code} onChange={(e) => { poserPiece(e.target.value); poserDe(null); poserA(null) }}>{b.sources.map((s) => <option key={s.code} value={s.code}>{s.code} · {s.titre}</option>)}</select></label>
            <input type="search" placeholder="Filtrer les passages" aria-label="Filtrer les passages" value={q} onChange={(e) => poserQ(e.target.value)} />
          </div>
          <Lecture q={unites} quoi="Lecture de la pièce">{() => visibles.length === 0 ? <p className="absent">Aucun passage ne correspond.</p> : (
            <ul className="choix-unites">{visibles.map(({ u, i }) => (
              <li key={`${u.type}${u.numero}`}><button type="button" aria-pressed={i >= x && i <= y} onClick={(e) => { if (e.shiftKey && de !== null && liste![de].type === u.type) poserA(i); else { poserDe(i); poserA(null) } }}>
                <span className="repere">{u.repere}</span><span className="lecture">{u.texte || <em>sans texte</em>}</span></button></li>))}</ul>)}</Lecture>
          {unites.data?.suite && <p className="secondaire">Cette liste montre les 500 premières unités. Pour la suite, sélectionnez le passage dans le lecteur.</p>}
          <footer className="actions"><span className="secondaire">Majuscule et clic étend la sélection.</span><button type="button" onClick={fermer}>Annuler</button><button type="button" className="principal" disabled={!ref} onClick={() => choisir(ref)}>Utiliser {ref || 'ce passage'}</button></footer>
        </>)}</Lecture>
    </Modale>
  )
}
