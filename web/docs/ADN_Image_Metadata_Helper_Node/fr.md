# Metadata Helper (ADN)

**ID du nœud :** `ADN_Image_Metadata_Helper_Node`  
**Catégorie :** `ADN/Image data`

## Présentation

Un nœud utilitaire simplifié permettant de construire ou d'enrichir une chaîne de métadonnées JSON avec horodatage ISO automatique, génération proportionnelle d'une vignette JPEG au format Data URI à partir d'une entrée image, et jusqu'à 10 paires clé-valeur personnalisées dynamiques. Reliez directement sa sortie à **Image Saver (ADN)**, **Audio Saver (ADN)** ou **Video Saver (ADN)**.

## Entrées

### Requises

| Paramètre                           | Type      | Description                                                                                                                                                                                                                    |
|:----------------------------------- |:--------- |:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `current_date`                      | `BOOLEAN` | Lorsqu'il est actif (`Current date`), injecte automatiquement l'horodatage système actuel dans la clé `date` au format ISO-8601 (`YYYY-MM-DDTHH:MM:SS`), remplaçant toute entrée `date` existante dans le flux d'entrée. |
| `extra_key_1` .. `extra_key_10`     | `STRING`  | Noms des clés JSON personnalisées affichés dynamiquement via le bouton **Add metadata** (jusqu'à 10 paires).                                                                                                                   |
| `extra_value_1` .. `extra_value_10` | `STRING`  | Valeurs textuelles associées à leur clé `extra_key_N` correspondante. Les paires dont la clé ou la valeur est vide sont ignorées.                                                                                              |

### Optionnelles

| Paramètre       | Type     | Description                                                                                                                                                                                                                                                               |
|:--------------- |:-------- |:------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `metadata_json` | `STRING` | Chaîne de métadonnées JSON existante (provenant par exemple de **Image Loader (ADN)**, **Audio Loader (ADN)**, **Video Loader (ADN)** ou **Metadata Builder (ADN)**) dont les entrées sont conservées sauf si elles sont remplacées.                                   |
| `image`         | `IMAGE`  | Entrée image optionnelle redimensionnée automatiquement de manière proportionnelle à un maximum de **500x500 px**, encodée en Data URI **JPEG** (`data:image/jpeg;base64,...`) et stockée sous la clé `thumbnail` (voir les notes `(5)` et `(6)` dans le tableau ci-dessous). |

## Sorties

| Sortie          | Type     | Description                                                                                                                                      |
|:--------------- |:-------- |:------------------------------------------------------------------------------------------------------------------------------------------------ |
| `metadata_json` | `STRING` | La chaîne JSON mise à jour contenant les paires clé-valeur fusionnées, la `date` automatique et le Data URI `thumbnail` (ou `""` si vide). |

## Contrôles de l'interface et comportement

* **Paires dynamiques (`Add metadata` / `✕ Remove`) :** Cliquez sur **Add metadata** au bas du nœud pour afficher jusqu'à 10 paires clé-valeur personnalisées. Cliquez sur **✕ Remove** à côté d'une paire pour effacer ses champs et décaler les entrées suivantes vers le haut.
* **Remplacement et transmission (*Override & Pass-through*) :** Toutes les entrées de l'entrée optionnelle `metadata_json` sont copiées vers la sortie. Tout champ automatique actif (`current_date`, `image`) ou toute paire personnalisée non vide remplace les clés correspondantes issues de l'entrée.
* **Compatibilité multi-médias :** Produit des charges utiles JSON normalisées compatibles avec **Image Saver (ADN)** (EXIF/XMP/PNG), **Audio Saver (ADN)** (pochettes WAV, FLAC, OGG et MP3 ID3v2/Vorbis) et **Video Saver (ADN)** (MP4, MOV, MKV et WebM).

<br>

## Matrice des clés de métadonnées

Le respect strict de la **casse (majuscules vs minuscules)** est essentiel : les clés JSON sont sensibles à la casse et toute erreur de capitalisation peut empêcher le mappage ou l'intégration correcte des métadonnées dans le conteneur cible.

| Clé de métadonnée | Images | Audio | Vidéo | Description |
|:--- |:---:|:---:|:---:|:--- |
| `title` | ✔ | — | ✔ `(1)` | Titre principal ou intitulé de l'image ou du fichier vidéo (`lowercase`). |
| `Title` | — | ✔ | — | Nom de la piste audio ou du morceau (`Title Case`). |
| `author` | — | — | ✔ `(1)` | Auteur, réalisateur ou créateur du fichier vidéo (`lowercase`, dupliqué vers `artist`). |
| `Artist` | — | ✔ | ✔ `(2)` | Interprète, groupe ou créateur de la piste audio (`Title Case` pour l'audio). |
| `date` | ✔ `(3)` | — | ✔ `(1)(3)` | Date de création ou de prise de vue au format ISO-8601 (`YYYY-MM-DD HH:MM:SS` ou `YYYY-MM-DDTHH:MM:SS`). |
| `Year` | — | ✔ | — | Année de sortie ou d'enregistrement (`Title Case`). |
| `Album` | — | ✔ | ✔ `(2)` | Nom de l'album ou de la collection (`Title Case` pour l'audio). |
| `Track` | — | ✔ | — | Numéro de piste au sein d'un album ou d'une publication (`Title Case`). |
| `genre` | — | — | ✔ `(1)` | Catégorie ou mots-clés décrivant le fichier vidéo (`lowercase`). |
| `Genre` | — | ✔ | — | Style musical ou catégorie audio (`Title Case`). |
| `description` | ✔ | — | ✔ `(1)` | Légende détaillée, résumé ou synopsis (`lowercase`). |
| `Comment` | — | ✔ | — | Notes supplémentaires, crédits ou remarques libres (`Title Case`). |
| `thumbnail` | — | ✔ `(4)` | ✔ `(5)(6)` | Pochette intégrée en Data URI JPEG (`data:image/jpeg;base64,...`) générée depuis `image`. |

### Notes

* **`(1)` Prise en charge selon le conteneur vidéo (`MKV` / `WebM` vs `MP4` / `MOV`) :** Les balises descriptives standards (`title`, `author`/`artist`, `date`, `genre`, `description`) sont écrites et reconnues nativement dans les conteneurs **MKV** et **WebM** (via les tags Matroska/Vorbis dans VLC, ExifToolGUI et **Video Loader (ADN)**). Sur **MP4** et **MOV**, les restrictions propres aux atomes QuickTime/iTunes peuvent empêcher certains lecteurs standards d'afficher l'ensemble des balises textuelles.
* **`(2)` Clés audio utilisées en vidéo (`MKV` / `WebM`) :** Comme **Video Saver (ADN)** normalise les clés JSON entrantes en minuscules, l'utilisation de `Artist` ou `Album` est également reconnue dans les conteneurs **MKV** et **WebM** aux côtés de `title`, `date` et `genre`.
* **`(3)` Mappage de la date :** Pour les **Images**, `date` est mappée en interne vers `Exif.Photo.DateTimeOriginal` et `Xmp.xmp.CreateDate`. Pour la **Vidéo**, `date` est dupliquée vers `creation_time` (affichée sous `CreateDate` dans ExifToolGUI).
* **`(4)` Pochette audio :** Intégrée en tant que pochette standard dans les fichiers MP3 (`ID3v2 APIC`), FLAC/OGG (`METADATA_BLOCK_PICTURE`) et les autres conteneurs audio pris en charge.
* **`(5)` Pochette vidéo dans `MP4` / `MOV` vs `MKV` :**
  * **MP4 et MOV :** Intégrée en tant qu'atome iTunes/QuickTime `covr` — affichée comme miniature du fichier dans l'Explorateur Windows 11, ExifToolGUI (`CoverArt`) et VLC.
  * **MKV :** Intégrée en tant que pièce jointe binaire Matroska `cover.jpg` — reconnue par VLC (`Ctrl+I`) et **Video Loader (ADN)**, bien que l'Explorateur Windows 11 affiche nativement une image de la vidéo sauf si une extension tierce est installée.
* **`(6)` Limitation WebM :** La spécification du conteneur WebM interdit les pièces jointes binaires et les pochettes ; lors de l'enregistrement en `.webm`, le champ `thumbnail` est ignoré proprement et l'Explorateur Windows 11 affiche la première image de la vidéo.
