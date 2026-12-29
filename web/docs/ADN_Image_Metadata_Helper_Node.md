# Metadata Helper (ADN)

**Node ID:** `ADN_Image_Metadata_Helper_Node`  
**Category:** `ADN/Image data`

## Overview

A streamlined utility node that builds or enriches a JSON metadata string with automatic ISO timestamping, proportional JPEG Data URI thumbnail generation from an image input, and up to 10 dynamic custom key-value pairs. Connect its output directly to **Image Saver (ADN)**, **Audio Saver (ADN)**, or **Video Saver (ADN)**.

## Inputs

### Required

| Parameter                           | Type      | Description                                                                                                                                                                                                    |
|:----------------------------------- |:--------- |:-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `current_date`                      | `BOOLEAN` | When active (`Current date`), automatically injects the current system timestamp into the `date` key in ISO-8601 format (`YYYY-MM-DDTHH:MM:SS`), overriding any existing `date` entry from the input payload. |
| `extra_key_1` .. `extra_key_10`     | `STRING`  | Custom JSON key names revealed dynamically via the **Add metadata** button (up to 10 pairs).                                                                                                                   |
| `extra_value_1` .. `extra_value_10` | `STRING`  | Text values assigned to their corresponding `extra_key_N`. Pairs with an empty key or value are ignored.                                                                                                       |

### Optional

| Parameter       | Type     | Description                                                                                                                                                                                                                                   |
|:--------------- |:-------- |:--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `metadata_json` | `STRING` | Existing JSON metadata string (e.g., from **Image Loader (ADN)**, **Audio Loader (ADN)**, **Video Loader (ADN)**, or **Metadata Builder (ADN)**) whose entries are preserved unless overridden.                                              |
| `image`         | `IMAGE`  | Optional image input automatically resized proportionally to a maximum of **500x500px**, encoded as a **JPEG** Data URI (`data:image/jpeg;base64,...`), and stored under the `thumbnail` key (see notes `(5)` and `(6)` in the table below). |

## Outputs

| Output          | Type     | Description                                                                                                                   |
|:--------------- |:-------- |:----------------------------------------------------------------------------------------------------------------------------- |
| `metadata_json` | `STRING` | The updated JSON string containing the merged key-value pairs, automatic `date`, and `thumbnail` Data URI (or `""` if empty). |

## UI Controls & Behavior

* **Dynamic Pairs (`Add metadata` / `✕ Remove`):** Click **Add metadata** at the bottom of the node to reveal up to 10 custom key-value pairs. Click **✕ Remove** next to a pair to clear its fields and shift remaining entries up.
* **Override & Pass-through:** All entries from the optional `metadata_json` input are copied to the output. Any active automatic field (`current_date`, `image`) or non-empty custom pair overrides matching keys from the input.
* **Cross-Media Compatibility:** Produces standardized JSON payloads compatible with **Image Saver (ADN)** (EXIF/XMP/PNG), **Audio Saver (ADN)** (WAV, FLAC, OGG, and MP3 ID3v2/Vorbis cover art), and **Video Saver (ADN)** (MP4, MOV, MKV, and WebM).

<br>

## Metadata Keys Matrix

Paying strict attention to **letter casing (uppercase vs. lowercase)** is critical: JSON keys are case-sensitive, and any mismatch in capitalization may prevent metadata from being properly mapped or embedded into the target container.

| Metadata Key | Images | Audio | Video | Description |
|:--- |:---:|:---:|:---:|:--- |
| `title` | ✔ | — | ✔ `(1)` | Main title or headline of the image or video file (`lowercase`). |
| `Title` | — | ✔ | — | Name of the audio track or piece (`Title Case`). |
| `author` | — | — | ✔ `(1)` | Author, director, or creator of the video file (`lowercase`, mirrored to `artist`). |
| `Artist` | — | ✔ | ✔ `(2)` | Performer, band, or creator of the audio track (`Title Case` for Audio). |
| `date` | ✔ `(3)` | — | ✔ `(1)(3)` | Creation or capture date in ISO-8601 format (`YYYY-MM-DD HH:MM:SS` or `YYYY-MM-DDTHH:MM:SS`). |
| `Year` | — | ✔ | — | Release or recording year (`Title Case`). |
| `Album` | — | ✔ | ✔ `(2)` | Name of the album or collection (`Title Case` for Audio). |
| `Track` | — | ✔ | — | Track number within an album or release (`Title Case`). |
| `genre` | — | — | ✔ `(1)` | Category or tags describing the video file (`lowercase`). |
| `Genre` | — | ✔ | — | Musical style or audio category (`Title Case`). |
| `description` | ✔ | — | ✔ `(1)` | Detailed caption, summary, or synopsis (`lowercase`). |
| `Comment` | — | ✔ | — | Additional notes, credits, or free-form remarks (`Title Case`). |
| `thumbnail` | — | ✔ `(4)` | ✔ `(5)(6)` | Embedded cover art JPEG Data URI (`data:image/jpeg;base64,...`) generated from `image`. |

### Notes

* **`(1)` Video Container Support (`MKV` / `WebM` vs. `MP4` / `MOV`):** Standard descriptive tags (`title`, `author`/`artist`, `date`, `genre`, `description`) are natively written and recognized across **MKV** and **WebM** containers (via Matroska/Vorbis tags in VLC, ExifToolGUI, and **Video Loader (ADN)**). On **MP4** and **MOV**, QuickTime/iTunes atom restrictions may prevent standard readers from displaying all text tags unless stored in QuickTime-specific atoms.
* **`(2)` Audio Keys in Video (`MKV` / `WebM`):** Because **Video Saver (ADN)** normalizes incoming JSON keys to lowercase, passing `Artist` or `Album` is also accepted by **MKV** and **WebM** containers alongside `title`, `date`, and `genre`.
* **`(3)` Date Mapping:** In **Images**, `date` is internally mapped to `Exif.Photo.DateTimeOriginal` and `Xmp.xmp.CreateDate`. In **Video**, `date` is mirrored to `creation_time` (displayed as `CreateDate` in ExifToolGUI).
* **`(4)` Audio Cover Art:** Embedded as standard cover art in MP3 (`ID3v2 APIC`), FLAC/OGG (`METADATA_BLOCK_PICTURE`), and supported audio containers.
* **`(5)` Video Cover Art in `MP4` / `MOV` vs. `MKV`:**
  * **MP4 & MOV:** Embedded as an iTunes/QuickTime `covr` atom — displayed as the file thumbnail in Windows 11 Explorer, ExifToolGUI (`CoverArt`), and VLC.
  * **MKV:** Embedded as a Matroska `cover.jpg` binary attachment — recognized by VLC (`Ctrl+I`) and **Video Loader (ADN)**, though Windows 11 Explorer natively displays a video frame unless a third-party shell extension is installed.
* **`(6)` WebM Limitation:** The WebM container specification forbids binary attachments and cover art; when saving to `.webm`, the `thumbnail` field is safely ignored and Windows 11 Explorer displays the first video frame.
