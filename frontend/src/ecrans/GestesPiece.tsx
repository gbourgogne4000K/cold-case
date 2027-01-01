import { useState } from 'react'
import { appeler } from '../api/client'
import type { Piece } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Confirmation, Lecture, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier } from '../composants/contextes'
import { Donnees } from '../composants/Donnees'
import { Modale } from '../composants/Modale'
import { libelle } from '../lib/libelles'
import { pluriel } from '../lib/texte'
import { DROITS } from './Bibliotheque'

const GESTES = {
  retrait: { nom: 'Retirer la pièce', titre: (c: string) => `Retirer ${c}`, texte: "La pièce disparaît des lectures, des recherches et des calculs. Ce qui s'appuie sur elle devient invisible ou à réexaminer. L'original est conservé et le geste est réversible.", danger: true },
  retablissement: { nom: 'Rétablir', titre: (c: string) => `Rétablir ${c}`, texte: "La pièce redevient visible selon ses droits. Les éléments qui s'appuyaient sur elle restent à réexaminer.", danger: false },
} as const

export function GestePiece({ code, geste, apres }: { code: string; geste: 'retrait' | 'retablissement' | 'relecture'; apres?: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const [ouvert, ouvrir] = useState(false)
  const chemin = { case: case_, source: code }
  const e = useEcrire(case_, async (motif: string, cle) => {
    if (geste === 'relecture') return appeler('POST /cases/{case}/sources/{source}/relecture', { chemin }) as Promise<unknown>
    return appeler(geste === 'retrait' ? 'POST /cases/{case}/sources/{source}/retrait' : 'POST /cases/{case}/sources/{source}/retablissement', { chemin, corps: { motif }, cle }) as Promise<unknown>
  }, (r) => { ouvrir(false); const n = ((r as { impacts?: string[] }).impacts ?? []).length; annoncer(`${code} : ${geste === 'relecture' ? 'relecture faite' : geste === 'retrait' ? 'retirée' : 'rétablie'}${n ? `, ${pluriel(n, 'élément')} à réexaminer` : ''}.`); apres?.() })
  if (geste === 'relecture') return <>{<Bouton enCours={e.isPending} onClick={() => e.mutate('')}>Relire le fichier</Bouton>}{e.error && <VueErreur erreur={e.error} />}</>
  const g = GESTES[geste]
  return <><button type="button" onClick={() => ouvrir(true)}>{g.nom}</button>{ouvert && <Confirmation titre={g.titre(code)} action={g.nom} danger={g.danger} motif="Motif" fermer={() => ouvrir(false)} confirmer={(m) => e.mutate(m)} enCours={e.isPending} erreur={e.error}><p>{g.texte}</p></Confirmation>}</>
}

export function DroitsPiece({ s, fermer }: { s: Piece; fermer: () => void }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const membres = useLire('GET /cases/{case}/members', { chemin: { case: case_ } })
  const [droit, poserDroit] = useState(s.droit)
  const [trans, poserTrans] = useState(s.transmissible)
  const [acces, poserAcces] = useState<'inchange' | 'tous' | 'liste'>('inchange')
  const [logins, poserLogins] = useState<string[]>([])
  const [motif, poserMotif] = useState('')
  const e = useEcrire(case_, (_: null, cle) => appeler('POST /cases/{case}/sources/{source}/droits', { chemin: { case: case_, source: s.code }, cle, corps: {
    ...(droit !== s.droit ? { droit: droit as 'public' } : {}), ...(trans !== s.transmissible ? { transmissible: trans } : {}), ...(acces === 'inchange' ? {} : { restreinte_a: acces === 'tous' ? null : logins }), motif } }), () => { annoncer(`Droits de ${s.code} modifiés.`); fermer() })
  return (
    <Modale titre={`Droits de ${s.code}`} fermer={fermer}>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate(null) }}>
        <Champ titre="Droit d'usage">{(p) => <select {...p} value={droit} onChange={(x) => poserDroit(x.target.value)}>{DROITS.map((d) => <option key={d} value={d}>{libelle(d)}</option>)}</select>}</Champ>
        <label className="coche"><input type="checkbox" checked={trans} onChange={(x) => poserTrans(x.target.checked)} /><span>Transmissible<span className="aide">Peut figurer dans un export ou un traitement distant, si le droit le permet.</span></span></label>
        <Champ titre="Accès">{(p) => <select {...p} value={acces} onChange={(x) => poserAcces(x.target.value as 'tous')}><option value="inchange">Inchangé ({s.restreinte ? 'nominatif' : 'tous les membres'})</option><option value="tous">Tous les membres du dossier</option><option value="liste">Membres nommés seulement</option></select>}</Champ>
        {acces === 'liste' && <div className="coches">{(membres.data ?? []).map((m) => <label key={m.login} className="coche"><input type="checkbox" checked={logins.includes(m.login)} onChange={(x) => poserLogins((l) => (x.target.checked ? [...l, m.login] : l.filter((y) => y !== m.login)))} />{m.nom} ({libelle(m.role).toLowerCase()})</label>)}</div>}
        <Champ titre="Motif" requis>{(p) => <textarea {...p} rows={2} value={motif} onChange={(x) => poserMotif(x.target.value)} />}</Champ>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={fermer}>Annuler</button><Bouton type="submit" className="principal" disabled={motif.trim().length < 3} enCours={e.isPending}>Changer les droits</Bouton></footer>
      </form>
    </Modale>
  )
}

/** Effacement définitif d'une pièce déjà retirée : bilan chiffré, code recopié, motif. */
export function Effacement({ code }: { code: string }) {
  const { case_ } = useDossier()
  const annoncer = useAnnoncer()
  const [ouvert, ouvrir] = useState(false)
  const [saisi, saisir] = useState('')
  const [motif, poserMotif] = useState('')
  const chemin = { case: case_, source: code }
  const q = useLire('GET /cases/{case}/sources/{source}/effacement', { chemin }, { enabled: ouvert, staleTime: 0 })
  const e = useEcrire(case_, (_: null) => appeler('POST /cases/{case}/sources/{source}/effacement', { chemin, corps: { confirmation: saisi.trim(), motif: motif.trim() } }), () => { ouvrir(false); annoncer(`${code} effacée définitivement.`, 'ecart') })
  return (
    <><button type="button" className="danger" onClick={() => ouvrir(true)}>Effacer définitivement</button>
      {ouvert && <Modale titre={`Effacer définitivement ${code}`} fermer={() => ouvrir(false)}><form onSubmit={(x) => { x.preventDefault(); e.mutate(null) }}>
        <p>Ce geste ne se défait pas. Les sauvegardes et les exports déjà faits ne sont pas touchés : traitez-les à part.</p>
        <Lecture q={q} quoi="Décompte de ce qui serait supprimé">{(b) => <Donnees d={b} />}</Lecture>
        <Champ titre={`Recopiez ${code} pour confirmer`} requis>{(p) => <input {...p} autoComplete="off" value={saisi} onChange={(x) => saisir(x.target.value)} />}</Champ>
        <Champ titre="Motif" requis aide="Cinq caractères au moins.">{(p) => <textarea {...p} rows={2} value={motif} onChange={(x) => poserMotif(x.target.value)} />}</Champ>
        {e.error && <VueErreur erreur={e.error} />}
        <footer className="actions"><button type="button" onClick={() => ouvrir(false)}>Ne rien effacer</button><Bouton type="submit" className="principal danger" disabled={saisi.trim() !== code || motif.trim().length < 5 || !q.data} enCours={e.isPending}>Effacer définitivement</Bouton></footer>
      </form></Modale>}</>
  )
}
