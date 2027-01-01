// Codes techniques vers français lisible. Les modules ajoutent librement des codes : tout code inconnu passe par la même règle d'accents.
import { reduire } from './texte'

const ACCENTUES = `
réussie réussies échouée métrique accélération accès accessibilité activité activités agrandi altérée altérations âge âgé aîné ambiguë ambiguës ambiguïté annoncée annoncées annulée antérieur antérieure antériorité apparaît
appréciation approuvé approuvée arrêt arrêts arrivée arrivées arêtes attesté attestée attestés atténuation atteint audibilité authentifié autorisé autorisée autorisées avérée bloqué boîte
calculé calculée calibré calibrée caractère catégorie catégories célibataire certifié chaîne chaînes chronométré cohérent cohérente cohérence coïncidence collecté commencé comparabilité
comparée comparées complétée complété concernée concerné condamné confirmé confirmée conservé conservée consignée consigné constaté constatée consultée consulté contestée contesté contrôle
contrôlée contrôlés contrôles corrélation corrigé corrigée corrigées coût coûts créé créée crées critère critères crépuscule datée débit décalage décalages décédé décider décision décisions
décisive décisives déclaration déclarations déclaré déclarée déclarées déclencheur déclencheurs décoloration découpage découverte déduction déduit défaillant défaut défavorable déficit
définitif définitive déformation dégagé dégagée degré degrés déjà délai délais demandée démarche démarches démenti départ départage départs dépassée dépendance dépendances dépendante
dépendant déplacement déplacements déposant déposé déposée dépôt dépôts dérivation dérive dernière dernières désaccord désaccords désignée désigné détaché détail détails détecté détecteur
détection détenteur détérioration détruit développement diagnostiquée différence différences différente différent différents différentes disponibilité distingué divergences documenté
documentée documentées donnée données dupliquée durée durées décharge écart écartée écartées écarté écartés écarter écarts échange échanges échantillon échantillons échéance échéances échec
échelle échoué éclairage éclairement école économie écoulé écoute écran écrire écrit écrite écrits édition éditions effectuée effectuées élément éléments éloigné émetteur emballé émis
emportée empêché encadré énoncé énoncés enquête enquêteur enquêteurs enregistré enregistrée entité entités entrée entrées envoyée envoyé épisode épreuve époque équivalence équivalente
équivoque erroné établi établie établies établis étage étape étapes état états étayé étayée étendue étude évaluateur évaluation évaluer événement événements évolution évoqué examiné examinée
examinées examinés exécuté exécutée exécuter exécutées exécution existé expédié expérience expérimental expiré expliqué explorée exposé expurgé expurgée extérieur extérieure extrémité
extrêmes fenêtre fenêtres fermée fidélité figé fixée flûte foncé formulée fragilisé fragilisée fragilité fréquence fumée fusionné fusionnée gelé gelée généalogie général générale génétique
généré géométrie géométrique géométriquement hétérogène hypothèse hypothèses hypothétique identifié identifiée identité identités immédiate immédiat imposé imprimé imprimée imprévu incapacité
incohérence incohérences incohérent incomplète indépendance indépendant indépendante indépendantes indépendants indétermination indéterminé indéterminée indexé indexée inédit inégal
inexpliqué inexpliquée inférence inférieur intérieur intérêt intégré intégrité interprète interprétation interprétations interrogé interrompu intitulé inventorié inventoriée isolé itinéraire
jugée justifié justifiée légende lésion lié liée liés lumière mécanisme médecin mélange mélangée même mêmes mémoire mentionné méprise mesurée mesurés mètre mètres météo méthode minéral modèle
modèles modérée modifié modifiée montée mystère matériau matériaux matériel matérielle négatif négative négation négations néant nécessaire nécessaires nœud nœuds numéro numéros obligé
observé observée observées opérateur opération opérations opposée opposé ouïe paramètre paramètres parenté partagée partagées participé périmé périmée périmètre période périodes perçu
phénomène photographié photographiée pièce pièces planifié plutôt pointé polarité portée posée possédé possibilité possibilités postérieur postérieure précède précédent précédente précédentes
précis précisé précisée précision précisions prédiction prédictions préférence prélèvement prélèvements prélevé première premières prémisses prénom préparé préparation prérequis présence
présent présente présentée préservé présumée preuve prévenu prévision prévu prévue prévues priorité privé privée procédure prolongé proposé proposée prouvé proximité qualité qualités qualifié
qualifiée quantité quantités rangé rappelé rapporté rapportée rapportés rattaché réaction réalisé réalisée réalisable récent récente réception récepteur recherchée réclamé reçu reçue reçus
récit récits récupéré rédaction rédigé réduit réel réelle réexamen réexaminer référence références référent refusé refusée réfutation réfutée réglage réglages règle règles régulier rejetée
rejeté rejoué relâché relevé relevés relié remplacé remplacée remplacés remontée rénové répété répétition répondre répondu réponse réponses reporté représentation représentée requête requêtes
réseau réserve réservée réserves résidu résidus résolu résolue résolution responsabilité ressemblé restitué résultat résultats résumé rétabli rétablir rétractée rétrospectif rétrospective
retrouvé retrouvée révélé révélée révision révisions révisé réunion réunir réussi rôle rôles scellé scellés scène scènes secondaire sécurité séparé séparée séquence séquences série sérieux
signalé signalée signifié similarité simulé simulée simultané simultanée situé soupçonné spéculation spécialité spécifique spontané spontanée stabilité structuré suggéré supposé supposée
supprimé supérieur synchronisé synthèse système systèmes télégramme téléphone témoignage témoin témoins tentée terminé testé testée théorie thème thèmes tolérance tranché transféré transformé
traité traitée traversée trouvé trouvée ultérieur ultérieure unité unités utilisé utilisée validée variété véhicule vérifiable vérification vérifications vérifié vérifiée vérifier vérité
vidéo vidéos visé visée visibilité vraisemblable vulnérabilité vulnérable zéro métadonnées égarée égaré répartition modalité modalités propriété géographique opéré sévère mélangés élevé
élevée présentés présents
`.trim().split(/\s+/)
const MOTS = new Map(ACCENTUES.map((m) => [reduire(m), m]))

/** Formes que la règle mot à mot rendrait mal. */
const EXACTS: Record<string, string> = {
  a_traiter: 'À traiter', en_cours: 'En cours', en_attente: 'En attente', partielle: 'Partielle', realisee: 'Réalisée', sans_objet: 'Sans objet', a_reexaminer: 'À réexaminer',
  realise: 'Réalisé', a_examiner: 'À examiner', gele: 'Gelé', texte: 'Texte', pdf: 'PDF', recu: 'Reçu', pret: 'Prêt', partiel: 'Lecture partielle', illisible: 'Illisible',
  non_reconnu: 'Format non reconnu', reserve: 'Réservée', reservee: 'Réservée', revelee: 'Révélée', retire: 'Retirée', quarantaine: 'En quarantaine', extraction: 'Extraction en cours',
  public: 'Public', autorise: 'Autorisé', restreint: 'Restreint', extrait: 'Extrait seulement', mention: 'Mention seulement', indetermine: 'Indéterminé', indeterminee: 'Indéterminée',
  local: 'Traitement local', distant: 'Traitement distant', responsable: 'Responsable du dossier', analyste: 'Analyste', relecteur: 'Relecteur', consultation: 'Consultation', service: 'Compte de service',
  ne_sait_plus: 'Ne sait plus', non_precisee: 'Non précisée', apparence_resolue: 'Écart apparent, résolu', ni_l_un_ni_l_autre: "Ni l'un ni l'autre", jusqu_a: "Jusqu'à", compatible: 'Compatible', incompatible: 'Incompatible', tension_sous_hypotheses: 'Tension sous ces hypothèses',
  ecartee_sous_condition: 'Écartée sous condition', ecarter_sous_condition: 'Écarter sous condition', original_recu: 'Original reçu', non_tranche: 'Non tranché', non_calibre: 'Heure brute, horloge non calibrée', corrige: 'Corrigée', reference: 'Heure de référence',
  oui: 'Oui', non: 'Non', ex_aequo: 'Ex æquo', calcule: 'Calculé', plan: 'Plan', age: 'Âge', attente_entree: 'Attend une entrée', a_revoir: 'À revoir', nouvelle_tentative: 'Nouvelle tentative', rapprochement: 'À rapprocher',
  trop_ancien: 'Trop ancien', annule: 'Annulée', annule_dependance: 'Annulée, dépendance en échec', reussi: 'Réussie', echoue: 'Échouée', actif: 'Active', planifie: 'Planifiée', pause: 'En pause', termine: 'Terminée',
  sha256: 'SHA-256', min_s: 'Au plus tôt (s)', max_s: 'Au plus tard (s)', a1: 'Premier énoncé', a2: 'Second énoncé', h: 'Hypothèse', fra: 'français', eng: 'anglais', 'fra+eng': 'français et anglais',
  a_exploiter: 'À exploiter', perimetre: 'Périmètre de recherche', derivation: 'Dérive de', soutien: 'Soutient', contradiction: 'Contredit', famille: 'Même famille', calcul: 'Calcul', image: 'Image', humain: 'Humain', agent: 'Agent', import: 'Import', ia: 'IA', ia_non_relu: 'IA, non relu', ia_relu: 'IA, relu',
  n_explique_pas: "N'explique pas", ouvert: 'Ouvert', ouverte: 'Ouverte', oeil: 'Œil', boite: 'Volume simple', mur: 'Mur, avec ouvertures', prisme: 'Volume à contour libre', consigne: 'Consigné',
}

const ELISION = /(^| )(d|l|n|s|j|c|m|qu|jusqu|aujourd) (?=[aeiouyhàâéèêëîïôöûü])/gi

export function libelle(code: string | number | boolean | null | undefined): string {
  if (code === null || code === undefined || code === '') return 'Non précisé'
  if (code === true) return 'Oui'
  if (code === false) return 'Non'
  const t = String(code)
  if (Object.hasOwn(EXACTS, t)) return EXACTS[t]
  // Une phrase, un nom propre ou un code de dossier ne sont pas des codes techniques.
  if (!/^[a-z0-9]+(?:_[a-z0-9]+)*$/.test(t)) return t
  let r = t.split('_').map((m, i) => (m === 'a' ? (i === 0 || t.length > 2 ? 'à' : m) : MOTS.get(m) ?? m)).join(' ')
  r = r.replace(ELISION, "$1$2'")
  return r.charAt(0).toUpperCase() + r.slice(1)
}
/** Nom d'une donnée enregistrée. Quelques mots n'ont pas le même sens comme clé que comme état. */
const CLES: Record<string, string> = { reserve: 'Réserve', reserves: 'Réserves', reference: 'Référence', temoin: 'Témoin', extrait: 'Extrait', texte: 'Texte', plan: 'Plan', consigne: 'Consigne', a: 'A', b: 'B', de: 'De', ref: 'Repère', etat: 'État', calcul: 'Calcul', famille: 'Famille', image: 'Image' }
export const libelleCle = (c: string) => (Object.hasOwn(CLES, c) ? CLES[c] : libelle(/^[a-z]+( [a-z]+)+$/.test(c) ? c.replaceAll(' ', '_') : c))
/** Même chose au fil d'une phrase. */
export const libelleMin = (code: string | null | undefined) => {
  const t = libelle(code)
  return /^[A-ZÉÈÀÂÎÔŒ][a-zà-ÿœ' ]/.test(t) ? t.charAt(0).toLowerCase() + t.slice(1) : t
}

export type Ton = 'controle' | 'ecart' | 'revoir' | 'info' | 'neutre'
const TONS: [Ton, RegExp][] = [
  ['revoir', /^(renvoi|non_retrouvee|ambigue|hors_perimetre|ajout|a_(re)?examiner|a_revoir|a_controler|a_remplir|a_reexaminer|a_traiter_vite|partiel(le)?|en_attente|attente.*|fragilisee|reserve(e)?|rasant|non_tranche|non_calibre|variation|quarantaine|lu_sans_controle|nouvelle_tentative|rapprochement|trop_ancien|demande_sans_reponse|non_detection_explicite|silence_.*|incertain(e)?|possible_.*|tension_.*|restreint|indetermine_droit)$/],
  ['ecart', /^(incompatible|contest.*|contredi.*|rejetee?|bloque|refusee?|interdite?|manquante?|ecart|dementi|invalide|illisible|non_reconnu|retire(e)?|echoue|conflit|masquee|geometriquement_impossible.*|parametres_impossibles|detection_impossible|ecartee.*|inexploitable|annule.*|altere.*|rompu|rupture|perimee|vue_masquee|filtre)$/],
  ['controle', /^(resultat|resultat_negatif|compatible|realisee?|approuvee?|compatible|verifie.*|etabli.*|atteste|conforme|coherent|documentee|examine|pret|independante|identique|oui|libre|utilisable|accord|reussie?|termine|repondu|teste|decisif|complet|degage|soutien|soutient|corrige|reference|clos)$/],
  ['info', /^(ouverte?|gelee?|en_cours|en_examen|possible|geometriquement_possible|revelee|prevue|calculee?|accessible_non_examine|appui_relatif|reste_possible|premiere_mention|rectifie|actif|planifie|encadre|prospective|autorise|public)$/],
]
export function ton(etat: string | null | undefined): Ton {
  const e = etat ?? ''
  return TONS.find(([, r]) => r.test(e))?.[0] ?? 'neutre'
}

/** Mêmes mots que dans les exports du serveur. */
export const MENTIONS_IA = { non_relu: 'IA, non relu', relu: 'IA, relu' } as const
export const mentionIA = (ia: keyof typeof MENTIONS_IA | null | undefined) => (ia ? MENTIONS_IA[ia] : null)

export const CATEGORIES: Record<string, { un: string; des: string }> = {
  S: { un: 'Pièce', des: 'Pièces' }, A: { un: 'Assertion', des: 'Assertions' }, G: { un: "Famille d'origine", des: "Familles d'origine" }, E: { un: 'Événement', des: 'Événements' },
  D: { un: 'Écart', des: 'Écarts' }, H: { un: 'Hypothèse', des: 'Hypothèses' }, T: { un: 'Test', des: 'Tests' }, J: { un: 'Décision', des: 'Décisions' }, CALC: { un: 'Calcul', des: 'Calculs' },
  MOD: { un: 'Fiche de module', des: 'Fiches de module' }, ENT: { un: 'Entité', des: 'Entités' }, ENTR: { un: 'Entretien', des: 'Entretiens' }, HOR: { un: 'Horloge', des: 'Horloges' }, SCENE: { un: 'Scène', des: 'Scènes' },
  MEDIA: { un: 'Média', des: 'Médias' }, OBJ: { un: 'Scellé ou objet', des: 'Scellés et objets' }, CORPUS: { un: 'Corpus', des: 'Corpus' }, VAR: { un: 'Variante', des: 'Variantes' },
  PISTE: { un: 'Piste à vérifier', des: 'Pistes à vérifier' }, CONF: { un: 'Confrontation', des: 'Confrontations' }, CONCL: { un: 'Conclusion', des: 'Conclusions' },
}
export const categorie = (c: string, n = 1) => { const x = CATEGORIES[c]; return x ? (n > 1 ? x.des : x.un) : c }
export const categorieDe = (ref: string) => /^([A-Z]+)\d/.exec(ref)?.[1] ?? ''

/** Messages de validation de Pydantic, rendus par le serveur en anglais. */
export function traduireValidation(m: string): string {
  const r: [RegExp, string | ((...x: string[]) => string)][] = [
    [/^Field required$/, 'Champ requis.'],
    [/^Extra inputs are not permitted$/, "Ce champ n'existe pas dans cette opération."],
    [/^String should have at least (\d+) characters?$/, (_, n) => (n === '1' ? 'Champ requis.' : `Au moins ${n} caractères.`)],
    [/^String should have at most (\d+) characters?$/, (_, n) => `Au plus ${n} caractères.`],
    [/^List should have at least (\d+) items? after validation, not (\d+)$/, (_, n) => (n === '1' ? 'Au moins un élément est requis.' : `Au moins ${n} éléments sont requis.`)],
    [/^List should have at most (\d+) items? after validation, not .*$/, (_, n) => `Au plus ${n} éléments.`],
    [/^Input should be greater than or equal to (\S+)$/, (_, n) => `La valeur doit être au moins ${n}.`],
    [/^Input should be less than or equal to (\S+)$/, (_, n) => `La valeur doit être au plus ${n}.`],
    [/^Input should be a valid integer.*$/, 'Un nombre entier est attendu.'],
    [/^Input should be a valid string$/, 'Un texte est attendu.'],
    [/^Input should be a valid boolean.*$/, 'Oui ou non est attendu.'],
    [/^Input should be a valid (date|datetime).*$/, 'Une date valide est attendue.'],
    [/^Input should be '.*$/, 'Choisissez une valeur de la liste.'],
    [/^String should match pattern '(.*)'$/, 'Le format ne convient pas.'],
    [/^Value error, (.*)$/, (_, x) => x],
  ]
  for (const [re, f] of r) { const x = re.exec(m); if (x) return typeof f === 'string' ? f : f(...x) }
  return m
}
