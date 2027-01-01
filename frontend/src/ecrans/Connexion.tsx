import { useMutation } from '@tanstack/react-query'
import { useEffect, useState } from 'react'
import { appeler, type ErreurApi } from '../api/client'
import type { Profil } from '../api/modeles'
import { Bouton, Champ, VueErreur } from '../composants/base'
import { Modale } from '../composants/Modale'

function Identifiants({ login = '', fige, apres }: { login?: string; fige?: boolean; apres: (p: Profil) => void }) {
  const [l, poserL] = useState(login)
  const [m, poserM] = useState('')
  const e = useMutation<Profil, ErreurApi>({ mutationFn: () => appeler('POST /session', { corps: { login: l, mot_de_passe: m } }), onSuccess: apres })
  return (
    <form onSubmit={(x) => { x.preventDefault(); e.mutate() }}>
      <Champ titre="Identifiant">{(p) => <input {...p} autoComplete="username" autoFocus={!fige} readOnly={fige} value={l} onChange={(x) => poserL(x.target.value)} />}</Champ>
      <Champ titre="Mot de passe">{(p) => <input {...p} type="password" autoComplete="current-password" autoFocus={fige} value={m} onChange={(x) => poserM(x.target.value)} />}</Champ>
      {e.error && <VueErreur erreur={e.error} />}
      <Bouton type="submit" className="principal" enCours={e.isPending} disabled={!l || !m}>Se connecter</Bouton>
    </form>
  )
}

export function Connexion({ apres }: { apres: (p: Profil) => void }) {
  useEffect(() => { document.title = 'Connexion · Cold Case' }, [])
  return <main className="seul"><h1>Cold Case</h1><p className="secondaire">Enquête documentaire, sur ce poste.</p><Identifiants apres={apres} /></main>
}

export function Reconnexion({ login, apres, quitter }: { login: string; apres: (p: Profil) => void; quitter: () => void }) {
  return (
    <Modale titre="Votre session a expiré" fermer={() => {}} verrouillee>
      <p>Ce que vous étiez en train de saisir est conservé dans cette page. Reconnectez-vous pour continuer.</p>
      <Identifiants login={login} fige apres={apres} />
      <p><button type="button" className="lien" onClick={quitter}>Quitter et effacer les saisies en cours</button></p>
    </Modale>
  )
}

export function PremierCompte({ apres }: { apres: (p: Profil) => void }) {
  const [v, poser] = useState({ nom: '', login: '', m1: '', m2: '' })
  const champ = (k: keyof typeof v) => ({ value: v[k], onChange: (x: { target: { value: string } }) => poser((a) => ({ ...a, [k]: x.target.value })) })
  const e = useMutation<Profil, ErreurApi>({ mutationFn: () => appeler('POST /initialisation', { corps: { login: v.login, nom: v.nom, mot_de_passe: v.m1 } }), onSuccess: apres })
  const court = v.m1.length > 0 && v.m1.length < 12, autre = v.m2.length > 0 && v.m1 !== v.m2
  useEffect(() => { document.title = 'Premier compte · Cold Case' }, [])
  return (
    <main className="seul">
      <h1>Cold Case</h1>
      <p>Aucun compte n'existe encore sur ce poste. Ce premier compte administre l'installation. Il ne donne accès à aucun dossier d'une autre personne.</p>
      <form onSubmit={(x) => { x.preventDefault(); e.mutate() }}>
        <Champ titre="Nom affiché" aide="Il signe vos décisions dans le journal.">{(p) => <input {...p} autoFocus autoComplete="name" {...champ('nom')} />}</Champ>
        <Champ titre="Identifiant" requis>{(p) => <input {...p} autoComplete="username" {...champ('login')} />}</Champ>
        <Champ titre="Mot de passe" requis aide="Douze caractères au moins." erreur={court ? 'Douze caractères au moins.' : undefined}>{(p) => <input {...p} type="password" autoComplete="new-password" {...champ('m1')} />}</Champ>
        <Champ titre="Mot de passe, une seconde fois" requis erreur={autre ? 'Les deux saisies diffèrent.' : undefined}>{(p) => <input {...p} type="password" autoComplete="new-password" {...champ('m2')} />}</Champ>
        {e.error && <VueErreur erreur={e.error} />}
        <Bouton type="submit" className="principal" enCours={e.isPending} disabled={!v.login.trim() || v.m1.length < 12 || v.m1 !== v.m2}>Créer le compte</Bouton>
      </form>
      <p className="secondaire">Le mot de passe n'est pas récupérable. Gardez-le dans votre gestionnaire de mots de passe.</p>
    </main>
  )
}
