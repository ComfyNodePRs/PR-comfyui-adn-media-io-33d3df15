# Video Loader (ADN)

**Node ID:** `ADN_Video_Loader_Node`  
**Category:** `ADN/Video io`

## Overview

**Video Loader (ADN)** (`ADN_Video_Loader_Node`) loads single video files from `input/`, `output/`, or `temp/` subfolders in MP4, MKV, WebM, or MOV formats. It decodes video frames and stereo audio into native ComfyUI `VIDEO` and `AUDIO` types, supports frame-range trimming, extracts container metadata via `video_md.py`, and renders an embedded HTML5 video player directly inside the node UI.

---

## Inputs & Outputs

| Direction          | Port Name       | Type     | Description                                                                                   |
|:------------------ |:--------------- |:-------- |:--------------------------------------------------------------------------------------------- |
| **Required Input** | `sub_folder`    | `COMBO`  | Source directory across `input/`, `output/`, or `temp/` (default: `input/`).                  |
| **Required Input** | `video_file`    | `COMBO`  | Video file selector dynamically filtered by `sub_folder` (supports upload).                   |
| **Required Input** | `first_frame`   | `INT`    | Zero-based index of the first frame to decode (default: `0`, range: `0` to `999999`).         |
| **Required Input** | `nb_frames`     | `INT`    | Maximum number of frames to load; `-1` loads all remaining frames (default: `-1`).            |
| **Output**         | `video`         | `VIDEO`  | Native ComfyUI `VideoInput` object encapsulating decoded frames, audio, and exact frame rate. |
| **Output**         | `audio`         | `AUDIO`  | Extracted stereo PCM audio dictionary (`{'waveform', 'sample_rate'}` at `44100` Hz).          |
| **Output**         | `file_name`     | `STRING` | Base filename with extension of the loaded video.                                             |
| **Output**         | `metadata_json` | `STRING` | Standardized lowercase JSON string of container metadata tags (empty string if none).         |
| **Output**         | `file_path`     | `STRING` | Full resolved filesystem path of the loaded video file.                                       |
| **Output**         | `duration`      | `FLOAT`  | Actual duration in seconds of the loaded video slice.                                         |
| **Output**         | `fps`           | `FLOAT`  | Frame rate (frames per second) probed from the video stream.                                  |

---

## Parameter Settings

* **`sub_folder`** (Dropdown list, default `input/`):
  * Selects the source subfolder across `ComfyUI/input`, `output`, or `temp`. Changing this value automatically refreshes the `video_file` list via `/adn/list_videos`.
* **`video_file`** (Dropdown list + upload):
  * Lists all supported video files (`.mp4`, `.mkv`, `.webm`, `.mov`) inside the selected `sub_folder` and updates the inline HTML5 video player preview.
* **`first_frame`** (Integer, `0`–`999999`, default `0`):
  * Sets the starting frame offset (0-based). Both video decoding and audio extraction seek accurately to the corresponding timestamp.
* **`nb_frames`** (Integer, `-1`–`999999`, default `-1`):
  * Limits the total number of decoded frames starting from `first_frame`. Set to `-1` to load the entire video through the last frame.
