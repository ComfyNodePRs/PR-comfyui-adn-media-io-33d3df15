"""
================================================================================
Module Name   : Video Metadata Helper (ADN)
Author        : ADN
Version       : 1.2.0
Date          : December 2026
Environment   : ComfyUI (Custom Nodes)
Dependencies  : io, json, base64, numpy, PIL (Pillow)

Description :
    Container metadata normalization and serialization utilities for PyAV
    (MP4, MKV, WebM, and MOV). Extracts container tags and embedded cover art
    into a standardized lowercase JSON string (including Data URI 'thumbnail')
    and extracts JPEG cover bytes from 'thumbnail' Data URIs on save.
================================================================================
"""

import io                               # In-memory byte buffer for decoding/encoding cover images
import json                             # Parsing and serializing metadata dictionaries and ComfyUI workflows
import base64                           # Decoding and encoding Data URI JPEG thumbnails

import numpy as np                      # Converting decoded cover frames to RGB arrays
from PIL import Image                   # Decoding/resizing thumbnail images to JPEG

# ==============================================================================
# MODULE CONSTANTS
# ==============================================================================
INTERNAL_CONTAINER_TAGS = {
    "major_brand",
    "minor_version",
    "compatible_brands",
    "encoder",
    "handler_name",
    "vendor_id",
    "timecode",
    "prompt",
    "workflow",
    "comfyui_workflow",
}

CANONICAL_KEY_ALIASES = {
    "creation_time": "date",
    "date": "date",
    "title": "title",
    "description": "description",
    "synopsis": "description",
    "artist": "author",
    "author": "author",
    "creator": "author",
    "genre": "genre",
}

# ==============================================================================
# JSON & THUMBNAIL DATA URI HELPERS
# ==============================================================================
def _clean_json_values(obj):
    """Recursively replace non-standard JSON floats (NaN, Infinity, -Infinity) with None."""
    if isinstance(obj, float):
        return None if (obj != obj or obj == float("inf") or obj == float("-inf")) else obj
    if isinstance(obj, dict):
        return {k: _clean_json_values(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_json_values(v) for v in obj]
    return obj

def _decode_thumbnail_data_uri(data_uri):
    """Decode a 'data:image/...;base64,...' string into normalized RGB JPEG bytes (or None)."""
    if not isinstance(data_uri, str) or not data_uri.startswith("data:image/"):
        return None
    if ";base64," not in data_uri:
        return None
    try:
        _, b64_part = data_uri.split(";base64,", 1)
        raw_bytes = base64.b64decode(b64_part)
        with Image.open(io.BytesIO(raw_bytes)) as img:
            rgb_img = img.convert("RGB") if img.mode != "RGB" else img
            out_buf = io.BytesIO()
            rgb_img.save(out_buf, format="JPEG", quality=85, optimize=True)
            return out_buf.getvalue()
    except Exception as e:
        print(f"[Video_Metadata] Error decoding thumbnail Data URI: {e}")
        return None

def encode_cover_bytes_to_data_uri(raw_bytes, max_size=500, quality=85):
    """Encode raw image bytes (from attached_pic or MKV attachment) into a <=500px JPEG Data URI."""
    if not raw_bytes:
        return ""
    try:
        with Image.open(io.BytesIO(raw_bytes)) as img:
            rgb_img = img.convert("RGB") if img.mode != "RGB" else img.copy()
            if rgb_img.width > max_size or rgb_img.height > max_size:
                rgb_img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
            out_buf = io.BytesIO()
            rgb_img.save(out_buf, format="JPEG", quality=quality, optimize=True)
            b64_str = base64.b64encode(out_buf.getvalue()).decode("ascii")
            return f"data:image/jpeg;base64,{b64_str}"
    except Exception as e:
        print(f"[Video_Metadata] Error encoding embedded cover to Data URI: {e}")
        return ""

# ==============================================================================
# VIDEO METADATA EXTRACTION (FROM PYAV CONTAINER TAGS + OPTIONAL COVER BYTES)
# ==============================================================================
def extract_video_metadata_from_tags(raw_tags, cover_bytes=None):
    """
    Normalize a raw PyAV container/stream metadata dictionary into a standardized
    lowercase JSON string, appending 'thumbnail' Data URI if cover_bytes or embedded URI is present.
    """
    metadata = {}
    embedded_thumb_uri = ""

    if isinstance(raw_tags, dict) and raw_tags:
        for raw_key, raw_val in raw_tags.items():
            if raw_val is None:
                continue
            val_str = str(raw_val).strip()
            if not val_str:
                continue

            norm_key = str(raw_key).strip().lower()
            if norm_key in ("thumbnail", "cover_art") and val_str.startswith("data:image/"):
                embedded_thumb_uri = val_str
                continue

            if norm_key in INTERNAL_CONTAINER_TAGS or norm_key in ("thumbnail", "cover_art"):
                continue

            target_key = CANONICAL_KEY_ALIASES.get(norm_key, norm_key)

            # Normalize ISO creation_time (e.g., 2026-12-08T10:30:00.000000Z -> 2026-12-08 10:30:00)
            if target_key == "date" and "T" in val_str and len(val_str) >= 19:
                val_str = f"{val_str[:10]} {val_str[11:19]}"

            if target_key not in metadata:
                metadata[target_key] = val_str

    if cover_bytes:
        thumb_uri = encode_cover_bytes_to_data_uri(cover_bytes, max_size=500, quality=85)
        if thumb_uri:
            metadata["thumbnail"] = thumb_uri
    elif embedded_thumb_uri:
        metadata["thumbnail"] = embedded_thumb_uri

    if not metadata:
        return ""

    return json.dumps(metadata, ensure_ascii=False)

# ==============================================================================
# PYAV CONTAINER METADATA DICTIONARY & COVER EXTRACTOR
# ==============================================================================
def build_container_metadata_dict(metadata_json=None, save_workflow=False, prompt=None, extra_pnginfo=None):
    """
    Build a tuple (meta_out_dict, thumbnail_jpeg_bytes) from user metadata_json
    and optional ComfyUI workflow/prompt dictionaries.
    """
    meta_out = {}
    thumbnail_bytes = None

    # 1. Process user-provided JSON metadata (supports any arbitrary key + 'thumbnail' Data URI)
    if metadata_json and isinstance(metadata_json, str) and metadata_json.strip():
        try:
            raw_meta = json.loads(metadata_json)
            if isinstance(raw_meta, dict):
                for raw_key, raw_val in raw_meta.items():
                    if raw_val is None:
                        continue

                    key = str(raw_key).strip().lower()
                    if not key or key in ("prompt", "workflow"):
                        continue

                    if key == "thumbnail":
                        thumbnail_bytes = _decode_thumbnail_data_uri(raw_val)
                        continue

                    if isinstance(raw_val, (list, dict)):
                        val_str = json.dumps(raw_val, ensure_ascii=False)
                    else:
                        val_str = str(raw_val).strip()

                    if not val_str:
                        continue

                    meta_out[key] = val_str

                    # Mirror canonical keys to standard container equivalents for broad player compatibility
                    if key == "author" and "artist" not in meta_out:
                        meta_out["artist"] = val_str
                    elif key == "date" and "creation_time" not in meta_out:
                        iso_val = val_str.replace(" ", "T") if len(val_str) == 19 else val_str
                        meta_out["creation_time"] = iso_val

        except Exception as e:
            print(f"[Video_Metadata] Error parsing metadata_json: {e}")

    # 2. Embed ComfyUI Prompt & Workflow into container metadata tags
    if save_workflow:
        if prompt is not None:
            clean_prompt = _clean_json_values(prompt)
            meta_out["prompt"] = json.dumps(clean_prompt, ensure_ascii=True, separators=(",", ":"))

        if extra_pnginfo is not None and isinstance(extra_pnginfo, dict):
            for key, value in extra_pnginfo.items():
                norm_k = str(key).strip().lower()
                if not norm_k or norm_k in meta_out:
                    continue
                clean_val = _clean_json_values(value)
                meta_out[norm_k] = json.dumps(clean_val, ensure_ascii=True, separators=(",", ":"))

    return meta_out, thumbnail_bytes
