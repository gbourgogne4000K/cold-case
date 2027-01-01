const CHEMINS: Record<string, string> = {
  controle: 'M3 8.5 6.5 12 13 4.5', ecart: 'M8 2.5 14 13H2zM8 6.5v3M8 11.2v.3', revoir: 'M8 2.5a5.5 5.5 0 1 1-5.2 3.7M2.5 2.8v3.6h3.6', info: 'M8 7.2v4M8 4.6v.3M14 8A6 6 0 1 1 2 8a6 6 0 0 1 12 0z', neutre: 'M4 8h8',
  fermer: 'M4 4l8 8M12 4l-8 8', plus: 'M8 3v10M3 8h10', moins: 'M3 8h10', chevron: 'M6 3.5 10.5 8 6 12.5', bas: 'M3.5 6 8 10.5 12.5 6', haut: 'M3.5 10 8 5.5 12.5 10', retour: 'M9.5 3.5 5 8l4.5 4.5', recherche: 'M11 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0zM10 10l3.5 3.5',
  ouvrir: 'M9 3h4v4M13 3 7.5 8.5M11 9v4H3V5h4', menu: 'M2.5 4h11M2.5 8h11M2.5 12h11', export: 'M8 2.5v7M5 6.8 8 9.7l3-2.9M3 12.8h10', copie: 'M5.5 5.5v-3h8v8h-3M2.5 5.5h8v8h-8z', supprimer: 'M3 4.5h10M6.3 4.5v-2h3.4v2M4.5 4.5l.6 9h5.8l.6-9', epingle: 'M9.5 2.5 13.5 6.5 10.5 7.5 8.5 11.5 4.5 7.5 8.5 5.5zM6.3 9.7 2.5 13.5',
  tableau: 'M2.5 2.5h5v6h-5zM9.5 2.5h4v3h-4zM9.5 7.5h4v6h-4zM2.5 10.5h5v3h-5z', methode: 'M2.5 3h2v2h-2zM2.5 7h2v2h-2zM2.5 11h2v2h-2zM7 4h6.5M7 8h6.5M7 12h6.5', pieces: 'M4 2.5h5.5L12.5 5.5v8H4zM9.2 2.5v3.3h3.3', recits: 'M2.5 3h8v5.5H6L3.8 10.5v-2H2.5zM12 6h1.5v5H12v2l-2.2-2H7',
  temps: 'M14 8A6 6 0 1 1 2 8a6 6 0 0 1 12 0zM8 4.5V8l2.5 1.5', graphe: 'M5 4a1.7 1.7 0 1 1-3.4 0A1.7 1.7 0 0 1 5 4zM14.4 5a1.7 1.7 0 1 1-3.4 0 1.7 1.7 0 0 1 3.4 0zM9.7 12.5a1.7 1.7 0 1 1-3.4 0 1.7 1.7 0 0 1 3.4 0zM5 4.2l6 .6M4.2 5.4 7.2 11M12 6.5 9 11.2', lieux: 'M2.5 5 8 2.5 13.5 5v6L8 13.5 2.5 11zM2.5 5 8 7.5 13.5 5M8 7.5v6',
  medias: 'M2.5 3.5h11v9h-11zM2.5 10.5 6 7.5l2.5 2.5 2-1.5 3 2.5M10.8 6.2v.1', matiere: 'M6 2.5h4M6.8 2.5v4L3.5 12.3a.9.9 0 0 0 .8 1.2h7.4a.9.9 0 0 0 .8-1.2L9.2 6.5v-4M5 10h6', hypotheses: 'M8 2.5v4M8 6.5H3.5V10M8 6.5h4.5V10M2 10h3v3H2zM11 10h3v3h-3z', pistes: 'M3 13.5v-11M3 3h8.5L9.5 5.8l2 2.7H3',
  agents: 'M8 2.2v2M4 4.2h8v6H4zM6.2 7v.4M9.8 7v.4M2.2 6.5v2M13.8 6.5v2M5.5 10.2v3M10.5 10.2v3', journal: 'M3.5 2.5h9v11h-9zM6 5.5h4M6 8h4M6 10.5h2.5', reglages: 'M3 4.5h6M11.5 4.5H13M3 8h2M7.5 8H13M3 11.5h5M10.5 11.5H13M9 3v3M5 6.5v3M8 10v3', dossiers: 'M2 4h4.5l1.3 1.5H14v7H2z', panneau: 'M2.5 3h11v10h-11zM6.5 3v10', clavier: 'M1.8 4.5h12.4v7.5H1.8zM4 7h.3M6.5 7h.3M9 7h.3M11.5 7h.3M5 9.7h6',
}
export function Icone({ nom, taille = 16 }: { nom: string; taille?: number }) {
  return (
    <svg className="icone" width={taille} height={taille} viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={CHEMINS[nom] ?? CHEMINS.neutre} />
    </svg>
  )
}
