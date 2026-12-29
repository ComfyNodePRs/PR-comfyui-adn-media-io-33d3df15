# Video Loader (ADN)

**ID du nœud :** `ADN_Video_Loader_Node`  
**Catégorie :** `ADN/Video io`

## Présentation

**Video Loader (ADN)** (`ADN_Video_Loader_Node`) charge un fichier vidéo depuis les sous-dossiers `input/`, `output/` ou `temp/` aux formats MP4, MKV, WebM ou MOV. Il décode les images et la piste audio stéréo vers les types natifs ComfyUI `VIDEO` et `AUDIO`, permet de découper une plage d'images, extrait les métadonnées du conteneur via `video_md.py` et affiche un lecteur vidéo HTML5 directement dans l'interface du nœud.

---

## Entrées et Sorties

| Direction          | Nom du port     | Type     | Description                                                                                     |
|:------------------ |:--------------- |:-------- |:----------------------------------------------------------------------------------------------- |
| **Entrée requise** | `sub_folder`    | `COMBO`  | Répertoire source parmi `input/`, `output/` ou `temp/` (défaut : `input/`).                     |
| **Entrée requise** | `video_file`    | `COMBO`  | Sélecteur de fichier vidéo filtré dynamiquement selon `sub_folder` (supporte l'import).         |
| **Entrée requise** | `first_frame`   | `INT`    | Index (base 0) de la première image à décoder (défaut : `0`, plage : `0` à `999999`).           |
| **Entrée requise** | `nb_frames`     | `INT`    | Nombre maximal d'images à charger ; `-1` charge toutes les images restantes (défaut : `-1`).    |
| **Sortie**         | `video`         | `VIDEO`  | Objet natif ComfyUI `VideoInput` encapsulant les images décodées, l'audio et la cadence exacte. |
| **Sortie**         | `audio`         | `AUDIO`  | Dictionnaire audio PCM stéréo extrait (`{'waveform', 'sample_rate'}` à `44100` Hz).             |
| **Sortie**         | `file_name`     | `STRING` | Nom de base avec extension du fichier vidéo chargé.                                             |
| **Sortie**         | `metadata_json` | `STRING` | Chaîne JSON normalisée en minuscules des balises de métadonnées du conteneur (vide si aucune).  |
| **Sortie**         | `file_path`     | `STRING` | Chemin complet résolu sur le disque du fichier vidéo chargé.                                    |
| **Sortie**         | `duration`      | `FLOAT`  | Durée réelle en secondes de la séquence vidéo chargée.                                          |
| **Sortie**         | `fps`           | `FLOAT`  | Cadence d'images par seconde (FPS) détectée sur le flux vidéo.                                  |

---

## Paramètres

* **`sub_folder`** (Liste déroulante, défaut `input/`) :
  * Sélectionne le sous-dossier source dans `ComfyUI/input`, `output` ou `temp`. Modifier cette valeur actualise automatiquement la liste `video_file` via `/adn/list_videos`.
* **`video_file`** (Liste déroulante + import) :
  * Liste tous les fichiers vidéo pris en charge (`.mp4`, `.mkv`, `.webm`, `.mov`) présents dans le `sub_folder` sélectionné et met à jour l'aperçu du lecteur vidéo intégré.
* **`first_frame`** (Entier, `0`–`999999`, défaut `0`) :
  * Définit le décalage de la première image (indexation à partir de 0). Le décodage vidéo et l'extraction audio se positionnent automatiquement à l'instant correspondant.
* **`nb_frames`** (Entier, `-1`–`999999`, défaut `-1`) :
  * Limite le nombre total d'images décodées à partir de `first_frame`. La valeur `-1` charge l'intégralité de la vidéo jusqu'à la dernière image.
