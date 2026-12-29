# Video Saver (ADN)

**ID du nœud :** `ADN_Video_Saver_Node`  
**Catégorie :** `ADN/Video io`

## Présentation

**Video Saver (ADN)** (`ADN_Video_Saver_Node`) enregistre des flux natifs ComfyUI `VIDEO` (images et audio) dans les sous-dossiers `output/`, `input/` ou `temp/` aux formats MP4, MKV, WebM ou MOV. Il intègre le workflow ComfyUI ainsi que des balises de métadonnées arbitraires via `video_md.py`, évite l'écrasement des fichiers existants par numérotation incrémentale et propose un mode aperçu sans sauvegarde avec lecteur vidéo intégré.

---

## Entrées et Sorties

| Direction              | Nom du port           | Type      | Description                                                                                                                              |
|:---------------------- |:--------------------- |:--------- |:---------------------------------------------------------------------------------------------------------------------------------------- |
| **Entrée requise**     | `video`               | `VIDEO`   | Flux natif ComfyUI `VideoInput` contenant les images, la cadence (FPS) et l'audio optionnel.                                             |
| **Entrée requise**     | `file_name`           | `STRING`  | Nom de base du fichier de sortie (défaut : `"video"`). Les extensions existantes sont retirées automatiquement.                          |
| **Entrée requise**     | `output_subfolder`    | `COMBO`   | Répertoire de destination parmi `output/`, `input/` ou `temp/` (défaut : `output/`).                                                     |
| **Entrée requise**     | `file_prefix`         | `STRING`  | Préfixe optionnel ajouté devant le nom du fichier de sortie (défaut : `""`).                                                             |
| **Entrée requise**     | `file_type`           | `COMBO`   | Format de conteneur de sortie : `mp4`, `mkv`, `webm` ou `mov` (défaut : `mp4`).                                                          |
| **Entrée requise**     | `codec`               | `COMBO`   | Encodeur vidéo : `auto`, `h264`, `hevc`, `vp9`, `av1` ou `prores` (défaut : `auto`).                                                     |
| **Entrée requise**     | `compression_quality` | `INT`     | Facteur de qualité constante CRF (défaut : `20`, plage : `0` à `51` ; plus la valeur est basse, meilleure est la qualité).               |
| **Entrée requise**     | `enable_save`         | `BOOLEAN` | Active l'écriture sur disque (`True`) ou exécute un mode aperçu uniquement (`False`).                                                    |
| **Entrée requise**     | `save_workflow`       | `BOOLEAN` | Intègre le workflow et le prompt ComfyUI dans les métadonnées du conteneur (défaut : `True`).                                            |
| **Entrée optionnelle** | `metadata_json`       | `STRING`  | Chaîne JSON de métadonnées supportant les clés standards (`title`, `date`, `description`, `author`, `genre`) et toute clé personnalisée. |
| **Sortie**             | `file_path`           | `STRING`  | Chemin complet du fichier enregistré (préfixé par `[NOT SAVED]` lorsque `enable_save` vaut `False`).                                     |

---

## Paramètres

* **`file_name` et `file_prefix`** (Chaînes de caractères) :
  * Se combinent pour former `<file_prefix><file_name>.<ext>`. Si un fichier existe déjà à destination, un suffixe incrémental (`_[1]`, `_[2]`, ...) est ajouté automatiquement pour éviter tout écrasement.
* **`output_subfolder`** (Liste déroulante, défaut `output/`) :
  * Sélectionne le sous-dossier cible dans `ComfyUI/output`, `input` ou `temp`.
* **`file_type`** (`mp4` / `mkv` / `webm` / `mov`, défaut `mp4`) :
  * **`mp4`** : Large compatibilité avec `+faststart+use_metadata_tags` et audio AAC (`192k`).
  * **`mkv`** : Conteneur Matroska polyvalent supportant tous les codecs et les balises personnalisées.
  * **`webm`** : Conteneur optimisé pour le web utilisant par défaut la vidéo VP9 (`libvpx-vp9`) et l'audio Opus (`libopus`).
  * **`mov`** : Conteneur QuickTime compatible avec H.264, HEVC et Apple ProRes (`prores_ks`).
* **`codec`** (`auto` / `h264` / `hevc` / `vp9` / `av1` / `prores`, défaut `auto`) :
  * Sélectionne l'encodeur vidéo FFmpeg. Sur `auto`, choisit le codec natif par défaut adapté au conteneur (`libx264` pour MP4/MKV/MOV, `libvpx-vp9` pour WebM).
* **`compression_quality`** (Entier, `0`–`51`, défaut `20`) :
  * Contrôle la qualité CRF pour `h264`, `hevc`, `vp9` et `av1` (ignoré lorsque `prores` est sélectionné, qui utilise le profil ProRes 422 HQ `3`).
* **`enable_save`** (Interrupteur booléen, défaut `True`) :
  * **`True` (`ACTIVE (Save to disk)`)** : Encode et écrit le fichier vidéo final avec toutes ses métadonnées dans `output_subfolder`.
  * **`False` (`INACTIVE (Preview only)`)** : Génère un aperçu MP4 temporaire dans `ComfyUI/temp` pour lecture dans l'interface sans écrire dans `output_subfolder`.
* **`save_workflow`** (Booléen, défaut `True`) :
  * Sérialise et intègre les données `prompt` et `workflow` de ComfyUI dans les balises de métadonnées du conteneur (sauf si `--disable-metadata` est actif).
