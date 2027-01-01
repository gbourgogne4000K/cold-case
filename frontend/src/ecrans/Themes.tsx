import { useSearchParams } from 'react-router-dom'
import { useLire } from '../api/requetes'
import { Lecture, Onglets, Vide } from '../composants/base'
import { useDossier } from '../composants/contextes'
import { Tableau } from '../composants/Tableau'
import { categorie, libelle, mentionIA } from '../lib/libelles'
import { afficherDate } from '../lib/nombres'
import { FichesModules, PageTitre } from './commun'

/** Écran thématique : les fiches des modules concernés, puis les objets du dossier qui s'y rattachent. */
function Theme({ titre, chapo, cle, groupes, categories, vide }: { titre: string; chapo: string; cle: string; groupes: { cle: string; titre: string; modules: string[] }[]; categories: string[]; vide: string }) {
  const { case_ } = useDossier()
  const [params, changer] = useSearchParams()
  const vue = params.get('vue') ?? groupes[0].cle
  const g = groupes.find((x) => x.cle === vue)
  const q = useLire('GET /cases/{case}/vues/objets', { chemin: { case: case_ }, requete: { categorie: categories, limite: 500 } })
  return (
    <div className="page">
      <PageTitre titre={titre}>{chapo}</PageTitre>
      <Onglets nom={titre} actif={vue} choisir={(v) => changer(v === groupes[0].cle ? {} : { vue: v }, { replace: true })} onglets={[...groupes.map((x) => ({ cle: x.cle, titre: x.titre })), { cle: 'objets', titre: 'Objets du dossier', compte: q.data?.total }]} />
      {g ? <FichesModules key={g.cle} cle={`${cle}-${g.cle}`} modules={g.modules} vide={vide} /> : (
        <Lecture q={q}>{(d) => d.total === 0 ? <Vide titre={`Aucun objet : ${categories.map((c) => categorie(c, 2).toLowerCase()).join(', ')}`}>Ils se créent depuis les fiches des modules de cet écran.</Vide>
          : <Tableau titre={titre} colonnes={['Code', 'Type', 'Titre', 'État', 'Origine', 'Module', 'Modifié']} lignes={d.elements.map((o) => [{ ref: o.code }, categorie(o.categorie), o.titre || null, { etat: o.a_reexaminer ? 'a_reexaminer' : o.etat, texte: o.a_reexaminer ? 'À réexaminer' : libelle(o.etat) }, mentionIA(o.ia) ?? libelle(o.origine), o.module, afficherDate(o.modifie_le)])} />}</Lecture>)}
    </div>
  )
}

export const Reconstitution = () => <Theme cle="lieux" titre="Reconstitution" chapo="Plans, états successifs, parcours et lignes de vue. Ce qui est mesuré est tracé en plein, ce qui est supposé en pointillé." categories={['SCENE', 'E']}
  groupes={[{ cle: 'scenes', titre: 'Scènes et parcours', modules: ['M21', 'M22'] }, { cle: 'vue', titre: 'Vue, son et conditions', modules: ['M23', 'M24'] }, { cle: 'scenarios', titre: 'Scénarios rejoués', modules: ['M38', 'M20'] }]}
  vide="Commencez par M21 : un plan, ses niveaux et une échelle vérifiée. M22 y rejoue un parcours, M23 y teste une ligne de vue." />

export const Medias = () => <Theme cle="medias" titre="Médias et écrits" chapo="Photographies, enregistrements, traces numériques et textes, avec ce que chaque comparaison ne permet pas de dire." categories={['MEDIA', 'CORPUS', 'VAR']}
  groupes={[{ cle: 'media', titre: 'Images, sons et traces', modules: ['M25', 'M26', 'M27', 'M28'] }, { cle: 'ecrits', titre: 'Écrits', modules: ['M29', 'M30', 'M31', 'M32'] }]}
  vide="Importez l'image, l'enregistrement ou le texte dans la bibliothèque, puis décrivez-le avec le module qui convient." />

export const Matiere = () => <Theme cle="matiere" titre="Matière et expertises" chapo="De l'objet à la fraction, puis au rapport signé : qui a examiné quoi, avec quelle limite." categories={['OBJ', 'G']}
  groupes={[{ cle: 'chaine', titre: 'Scellés et rapports', modules: ['M33', 'M35'] }, { cle: 'corps', titre: 'Biologie et médecine légale', modules: ['M34', 'M36'] }, { cle: 'absences', titre: 'Absences et réexamen', modules: ['M28', 'M47'] }]}
  vide="M33 raccorde un objet, ses prélèvements et leurs fractions aux rapports qui en parlent, cote par cote." />
