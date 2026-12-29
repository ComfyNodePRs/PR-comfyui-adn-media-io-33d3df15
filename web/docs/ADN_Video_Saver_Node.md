# Video Saver (ADN)

**Node ID:** `ADN_Video_Saver_Node`  
**Category:** `ADN/Video io`

## Overview

**Video Saver (ADN)** (`ADN_Video_Saver_Node`) saves native ComfyUI `VIDEO` streams (frames and audio) to `output/`, `input/`, or `temp/` subfolders in MP4, MKV, WebM, or MOV formats. It embeds ComfyUI workflows along with arbitrary container metadata tags via `video_md.py`, prevents filename overwrites via incremental numbering, and provides a dry-run preview mode with an inline UI video player.

---

## Inputs & Outputs

| Direction          | Port Name             | Type      | Description                                                                                                            |
|:------------------ |:--------------------- |:--------- |:---------------------------------------------------------------------------------------------------------------------- |
| **Required Input** | `video`               | `VIDEO`   | Native ComfyUI `VideoInput` stream containing image frames, frame rate, and optional audio.                            |
| **Required Input** | `file_name`           | `STRING`  | Base output filename (default: `"video"`). Existing extensions are stripped automatically.                             |
| **Required Input** | `output_subfolder`    | `COMBO`   | Destination directory across `output/`, `input/`, or `temp/` (default: `output/`).                                     |
| **Required Input** | `file_prefix`         | `STRING`  | Optional prefix prepended to the output filename (default: `""`).                                                      |
| **Required Input** | `file_type`           | `COMBO`   | Output container format: `mp4`, `mkv`, `webm`, or `mov` (default: `mp4`).                                              |
| **Required Input** | `codec`               | `COMBO`   | Video encoder selection: `auto`, `h264`, `hevc`, `vp9`, `av1`, or `prores` (default: `auto`).                          |
| **Required Input** | `compression_quality` | `INT`     | Constant Rate Factor (CRF) quality setting (default: `20`, range: `0` to `51`; lower is higher quality).               |
| **Required Input** | `enable_save`         | `BOOLEAN` | Enables disk writing (`True`) or runs in preview-only dry-run mode (`False`).                                          |
| **Required Input** | `save_workflow`       | `BOOLEAN` | Embeds the ComfyUI workflow and prompt into container metadata tags (default: `True`).                                 |
| **Optional Input** | `metadata_json`       | `STRING`  | JSON metadata string supporting standard keys (`title`, `date`, `description`, `author`, `genre`) and any custom keys. |
| **Output**         | `file_path`           | `STRING`  | Full path of the saved file (prefixed with `[NOT SAVED]` when `enable_save` is `False`).                               |

---

## Parameter Settings

* **`file_name` & `file_prefix`** (Strings):
  * Combine to form `<file_prefix><file_name>.<ext>`. If a file already exists at the destination, an incremental suffix (`_[1]`, `_[2]`, ...) is appended automatically to prevent overwrites.
* **`output_subfolder`** (Dropdown list, default `output/`):
  * Selects the target subfolder inside `ComfyUI/output`, `input`, or `temp`.
* **`file_type`** (`mp4` / `mkv` / `webm` / `mov`, default `mp4`):
  * **`mp4`**: Broad compatibility with `+faststart+use_metadata_tags` and AAC audio (`192k`).
  * **`mkv`**: Flexible Matroska container supporting all codecs and arbitrary custom tags.
  * **`webm`**: Web-optimized container defaulting to VP9 video (`libvpx-vp9`) and Opus audio (`libopus`).
  * **`mov`**: QuickTime container supporting H.264, HEVC, and Apple ProRes (`prores_ks`).
* **`codec`** (`auto` / `h264` / `hevc` / `vp9` / `av1` / `prores`, default `auto`):
  * Selects the FFmpeg video encoder. When set to `auto`, chooses the native default codec for the selected container (`libx264` for MP4/MKV/MOV, `libvpx-vp9` for WebM).
* **`compression_quality`** (Integer, `0`–`51`, default `20`):
  * Controls CRF quality for `h264`, `hevc`, `vp9`, and `av1` (ignored when `prores` is selected, which uses ProRes 422 HQ profile `3`).
* **`enable_save`** (Boolean toggle, default `True`):
  * **`True` (`ACTIVE (Save to disk)`)**: Encodes and writes the final video with full metadata to `output_subfolder`.
  * **`False` (`INACTIVE (Preview only)`)**: Encodes a temporary MP4 preview in `ComfyUI/temp` for inline UI playback without writing to `output_subfolder`.
* **`save_workflow`** (Boolean, default `True`):
  * Serializes and embeds the ComfyUI `prompt` and `workflow` dictionaries into container metadata tags (unless `--disable-metadata` is active).
