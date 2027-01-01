import { useMemo, useState } from 'react'
import { appeler, executerOperation, nouvelleCle } from '../api/client'
import type { Module, ResultatOperation } from '../api/modeles'
import { useEcrire, useLire } from '../api/requetes'
import { Bouton, Champ, Lecture, Ref, Texte, Vide, VueErreur } from '../composants/base'
import { useAnnoncer, useDossier, usePreuve } from '../composants/contextes'
import { Icone } from '../composants/Icone'
import { lireSchema } from '../formulaire/schema'
import { libelle } from '../lib/libelles'
import type { Selection } from './selection'

interface Proposition { enonce: string; nature: string; polarite: string; certitude: string; sujet: string; lieu: string; temps: string }
const NEUVE: Proposition = { enonce: '', nature: '', polarite: '', certitude: '', sujet: '', lieu: '', temps: '' }

/** Les valeurs admises viennent du serveur, pas de l'écran. */
const valeurs = (ms: Module[] | undefined, op: string, liste: string, champ: string) => {
  const s = ms?.find((m) => m.id === op.slice(0, 3))?.operations.find((o) => o.id === op)?.schema
  return s ? (lireSchema(s).enfants!.find((e) => e.nom === liste)?.element?.enfants?.find((e) => e.nom === champ)?.valeurs ?? []).map(String) : []
}

/** Sélection vers assertion : un seul panneau, cinq opérations M09 réelles derrière. Une erreur au milieu garde la fiche et reprend où elle s'est arrêtée. */
export function PanneauAssertion({ selection, fermer }: { selection: Selection | null; fermer: () => void }) {
  const { case_, lien } = useDossier()
  const { ouvrir } = usePreuve()
  const annoncer = useAnnoncer()
  const ms = useLire('GET /methode', {}, { staleTime: Infinity })
  const familles = useLire('GET /cases/{case}/families', { chemin: { case: case_ } })
  const ref = selection?.ref ?? ''
  const controle = useLire('GET /cases/{case}/citation', { chemin: { case: case_ }, requete: { ref } }, { enabled: ref !== '' })
  const [g, poserG] = useState({ locuteur: '', question: '', reserve: '', traduction: '', famille: '' })
  const [ps, poserPs] = useState<Proposition[]>([NEUVE])
  const [fiche, poserFiche] = useState<{ code: string; ref: string } | null>(null)
  const [creees, poserCreees] = useState<string[]>([])
  const listes = useMemo(() => ({ nature: valeurs(ms.data, 'M09.3', 'codages', 'nature'), polarite: valeurs(ms.data, 'M09.4', 'attributs', 'polarite'), certitude: valeurs(ms.data, 'M09.4', 'attributs', 'certitude') }), [ms.data])
  const verifie = useEcrire(case_, (r: string) => appeler('POST /cases/{case}/citation/controle', { chemin: { case: case_ }, corps: { ref: r } }))
  const e = useEcrire(case_, async (v: { ref: string; g: typeof g; ps: Proposition[] }) => {
    let code = fiche?.ref === v.ref ? fiche.code : null
    const op = async (id: string, donnees: unknown) => { const r = await executerOperation<ResultatOperation>(case_, id, { donnees, artefact: code }, nouvelleCle()); code = r.code; poserFiche({ code: r.code, ref: v.ref }); return r }
    const o = (x: string) => x.trim() || null
    await op('M09.1', { citation: v.ref, locuteur: o(v.g.locuteur), question: o(v.g.question), reserve: o(v.g.reserve), traduction: o(v.g.traduction) })
    await op('M09.2', { propositions: v.ps.map((p) => ({ enonce: p.enonce.trim() })) })
    await op('M09.3', { codages: v.ps.map((p, i) => ({ rang: i + 1, nature: p.nature })) })
    const r4 = await op('M09.4', { attributs: v.ps.map((p, i) => ({ rang: i + 1, polarite: p.polarite, certitude: p.certitude, sujet: o(p.sujet), lieu: o(p.lieu), temps: o(p.temps) })) })
    return { ...(await op('M09.5', { famille: o(v.g.famille) })), alertes4: r4.alertes }
  }, (r) => { poserCreees((l) => [...r.crees, ...l]); poserPs([NEUVE]); poserFiche(null); annoncer(`${r.crees.join(', ')} enregistrée, à valider.`); if (r.alertes4.length) annoncer(r.alertes4.join(' '), 'revoir') })
  const pret = ref && ps.every((p) => p.enonce.trim().length >= 3 && p.nature && p.polarite && p.certitude)
  const fixer = (i: number, x: Partial<Proposition>) => poserPs((l) => l.map((p, k) => (k === i ? { ...p, ...x } : p)))
  const choix = (i: number, k: 'nature' | 'polarite' | 'certitude', titre: string) => <Champ titre={titre} requis>{(p) => <select {...p} value={ps[i][k]} onChange={(x) => fixer(i, { [k]: x.target.value })}><option value="">Choisir…</option>{listes[k].map((v) => <option key={v} value={v}>{libelle(v)}</option>)}</select>}</Champ>
  return (
    <aside className="panneau-assertion" aria-label="Nouvelle assertion">
      <header><h2>Nouvelle assertion</h2><button type="button" className="icone-seule" onClick={fermer} aria-label="Fermer le panneau d'assertion"><Icone nom="fermer" /></button></header>
      {creees.length > 0 && <p className="bandeau ton-controle"><Icone nom="controle" /><span>Enregistrée : {creees.map((c) => <Ref key={c} r={c} />)}</span></p>}
      {!ref ? <Vide titre="Sélectionnez un passage">Surlignez quelques mots, ou cliquez sur un repère de ligne. L'assertion gardera ce lien exact.</Vide> : (
        <form onSubmit={(x) => { x.preventDefault(); if (pret) e.mutate({ ref, g, ps }) }}>
          <div className="citation"><Lecture q={controle}>{(c) => <blockquote>{c.texte || <em>Passage sans texte</em>}</blockquote>}</Lecture><p className="source-citation"><button type="button" className="ref" onClick={() => ouvrir(ref)}>{ref}</button></p></div>
          <p><Bouton className="discret" enCours={verifie.isPending} onClick={() => verifie.mutate(ref)}><Icone nom="controle" taille={13} />Contrôler la coupe</Bouton></p>
          {verifie.data && verifie.variables === ref && (verifie.data.alertes.length + verifie.data.fragilites.length ? <ul className="alertes">{verifie.data.alertes.map((a) => <li key={a}><Icone nom="revoir" taille={13} /><span><Texte t={a} /></span></li>)}{verifie.data.fragilites.map((f, i) => <li key={i}><Icone nom="revoir" taille={13} /><span>« {f.texte} » ({f.nature}) lu avec une faible confiance, à contrôler sur l'image.</span></li>)}</ul> : <p className="ton-texte-controle">Aucune négation ni réserve laissée de côté dans la phrase.</p>)}
          <div className="grille-champs">
            <Champ titre="Qui parle ou écrit">{(p) => <input {...p} value={g.locuteur} onChange={(x) => poserG({ ...g, locuteur: x.target.value })} />}</Champ>
            <Champ titre="Famille d'origine" aide="Vide : l'indépendance reste inconnue.">{(p) => <select {...p} value={g.famille} onChange={(x) => poserG({ ...g, famille: x.target.value })}><option value="">Non établie</option>{((familles.data as { elements?: { code: string; titre: string }[] } | undefined)?.elements ?? []).map((f) => <option key={f.code} value={f.code}>{f.code} · {f.titre}</option>)}</select>}</Champ>
          </div>
          {ps.map((p, i) => (
            <fieldset key={i} className="groupe"><legend>Proposition {ps.length > 1 ? i + 1 : ''}</legend>
              {ps.length > 1 && <button type="button" className="discret retirer" onClick={() => poserPs((l) => l.filter((_, k) => k !== i))}>Retirer</button>}
              <Champ titre="Ce que le passage dit, en une seule idée" requis>{(a) => <textarea {...a} rows={2} value={p.enonce} onChange={(x) => fixer(i, { enonce: x.target.value })} />}</Champ>
              <div className="grille-champs trois">{choix(i, 'nature', 'Nature')}{choix(i, 'polarite', 'Polarité')}{choix(i, 'certitude', 'Certitude')}</div>
              <details><summary>Sujet, lieu, temps tels qu'écrits</summary><div className="grille-champs trois">{(['sujet', 'lieu', 'temps'] as const).map((k) => <Champ key={k} titre={libelle(k)}>{(a) => <input {...a} value={p[k]} onChange={(x) => fixer(i, { [k]: x.target.value })} />}</Champ>)}</div></details>
            </fieldset>))}
          <button type="button" className="ajouter" onClick={() => poserPs((l) => [...l, NEUVE])}><Icone nom="plus" taille={13} />Autre proposition du même passage</button>
          <details><summary>Question posée, réserve, traduction</summary>
            <Champ titre="Repère de la question posée juste avant">{(p) => <input {...p} placeholder="ex. S001@1:L01" value={g.question} onChange={(x) => poserG({ ...g, question: x.target.value })} />}</Champ>
            <Champ titre="Réserve utile">{(p) => <input {...p} value={g.reserve} onChange={(x) => poserG({ ...g, reserve: x.target.value })} />}</Champ>
            <Champ titre="Traduction" aide="Conservée à côté de l'original, jamais à sa place.">{(p) => <textarea {...p} rows={2} value={g.traduction} onChange={(x) => poserG({ ...g, traduction: x.target.value })} />}</Champ>
          </details>
          {e.error && <VueErreur erreur={e.error} />}
          {e.error && fiche && <p className="secondaire">Le travail déjà fait est gardé dans <a href={lien(`/methode/M09?fiche=${fiche.code}`)}>{fiche.code}</a>. Corrigez puis enregistrez à nouveau : la même fiche sera complétée.</p>}
          <div className="actions gauche"><Bouton type="submit" className="principal" enCours={e.isPending} disabled={!pret}>Enregistrer l'assertion</Bouton></div>
        </form>)}
    </aside>
  )
}
