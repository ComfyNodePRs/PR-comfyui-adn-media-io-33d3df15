"""
================================================================================
Module Name   : Video Loader and Saver (ADN)
Author        : ADN
Version       : 1.2.0
Date          : December 2026
Environment   : ComfyUI (Custom Nodes)
Dependencies  : os, random, struct, fractions, av (PyAV), torch, numpy,
                folder_paths, comfy.cli_args, comfy_api, video_md, folder_io

Description :
    Set of Input/Output (I/O) nodes for ComfyUI allowing video loading and
    saving (MP4, MKV, WebM, MOV) using PyAV (av), matching ComfyUI's native
    LoadVideo / SaveVideo backend without external ffmpeg/ffprobe binaries.

Included Nodes :
    - Video Loader (ADN) : Single video loader with subfolder selection,
      audio extraction, inline video preview, and container metadata extraction.
    - Video Saver (ADN) : Video saver supporting MP4, MKV, WebM, and MOV,
      configurable codec & quality, inline UI preview, dry-run toggle,
      workflow embedding, and metadata injection.
================================================================================
"""

import os                               # File path operations
import random                           # Random ID generation for temporary preview files
import struct                           # Binary MP4/QuickTime atom packing and unpacking
from fractions import Fraction          # Exact rational frame rate representation for ComfyUI VideoInput

import av                               # PyAV (bundled FFmpeg libraries used by ComfyUI native video nodes)
import torch                            # PyTorch tensor creation for ComfyUI VIDEO and AUDIO outputs
import numpy as np                      # Video frame and PCM audio buffer conversions

import folder_paths                     # ComfyUI directory resolution (temp)
from aiohttp import web                 # Lightweight HTTP JSON responses for custom API routes
from server import PromptServer         # Registering custom ComfyUI API routes
from comfy.cli_args import args         # Accessing ComfyUI startup flags (e.g., --disable-metadata)

try:
    from comfy_api.latest._input_impl.video_types import VideoFromComponents, VideoComponents
except ImportError:
    from comfy_api.input_impl import VideoFromComponents, VideoComponents

try:
    from .video_md import (
        extract_video_metadata_from_tags,
        build_container_metadata_dict,
        encode_cover_bytes_to_data_uri,
    )
except ImportError:
    from video_md import (
        extract_video_metadata_from_tags,
        build_container_metadata_dict,
        encode_cover_bytes_to_data_uri,
    )

try:
    from .folder_io import (
        SUPPORTED_VIDEO_EXT,
        DEFAULT_INPUT_SUBFOLDER,
        DEFAULT_OUTPUT_SUBFOLDER,
        list_all_target_folders,
        list_all_files_in_folders,
        resolve_target_dir,
        resolve_media_path,
    )
except ImportError:
    from folder_io import (
        SUPPORTED_VIDEO_EXT,
        DEFAULT_INPUT_SUBFOLDER,
        DEFAULT_OUTPUT_SUBFOLDER,
        list_all_target_folders,
        list_all_files_in_folders,
        resolve_target_dir,
        resolve_media_path,
    )


# ==============================================================================
# MODULE CONSTANTS
# ==============================================================================
CODEC_MAP = {
    "mp4": {"auto": "libx264", "h264": "libx264", "hevc": "libx265", "vp9": "libvpx-vp9", "av1": "libsvtav1"},
    "mkv": {"auto": "libx264", "h264": "libx264", "hevc": "libx265", "vp9": "libvpx-vp9", "av1": "libsvtav1", "prores": "prores_ks"},
    "webm": {"auto": "libvpx-vp9", "vp9": "libvpx-vp9", "av1": "libsvtav1"},
    "mov": {"auto": "libx264", "h264": "libx264", "hevc": "libx265", "prores": "prores_ks"},
}


# ==============================================================================
# LIGHTWEIGHT API ROUTE FOR VIDEO DURATION & FRAMERATE
# ==============================================================================
if getattr(PromptServer, "instance", None) is not None:
    @PromptServer.instance.routes.get("/adn/video_info")
    async def adn_video_info(request):
        """Return the duration (seconds) and frame rate (fps) of a video file from its container header."""
        folder_spec = request.rel_url.query.get("folder", "input")
        filename = request.rel_url.query.get("filename", "")
        if not filename or filename == "no_video.mp4":
            return web.json_response({"duration": 0, "fps": 0})

        try:
            video_path = resolve_media_path(folder_spec, filename)
            if not os.path.isfile(video_path):
                return web.json_response({"duration": 0, "fps": 0}, status=404)

            with av.open(video_path, mode="r") as container:
                vstream = next(
                    (
                        vs for vs in container.streams.video
                        if not (int(getattr(vs, "disposition", 0) or 0) & 0x0400)
                    ),
                    None,
                )
                if vstream is None:
                    return web.json_response({"duration": 0, "fps": 0})

                rate = vstream.average_rate or vstream.base_rate or Fraction(24, 1)
                fps = float(rate) if rate else 0.0

                duration = 0.0
                if container.duration:
                    duration = float(container.duration / av.time_base)
                elif vstream.duration and vstream.time_base:
                    duration = float(vstream.duration * vstream.time_base)
                elif vstream.frames and fps > 0:
                    duration = float(vstream.frames / fps)

                return web.json_response({
                    "duration": duration,
                    "fps": fps,
                })
        except Exception as e:
            return web.json_response({"duration": 0, "fps": 0, "error": str(e)}, status=400)


# ==============================================================================
# PYAV HELPER FUNCTIONS FOR VIDEO, AUDIO & METADATA DECODING
# ==============================================================================
def _extract_mp4_mdta_tags(video_path):
    """Parse QuickTime/MP4 'moov/meta' ('mdta' keys/ilst) atoms directly to recover all custom metadata tags."""
    def _iter_boxes(buf, start=0, end=None):
        if end is None:
            end = len(buf)
        pos = start
        while pos + 8 <= end:
            size, btype = struct.unpack(">I4s", buf[pos:pos + 8])
            hdr_len = 8
            if size == 1 and pos + 16 <= end:
                size = struct.unpack(">Q", buf[pos + 8:pos + 16])[0]
                hdr_len = 16
            elif size == 0:
                size = end - pos
            if size < hdr_len or pos + size > end:
                break
            yield pos, pos + hdr_len, pos + size, btype
            pos += size

    tags = {}
    try:
        with open(video_path, "rb") as f:
            data = f.read()

        for _, m_hdr, m_end, btype in _iter_boxes(data):
            if btype != b"moov":
                continue
            for _, sub_hdr, sub_end, sub_type in _iter_boxes(data, m_hdr, m_end):
                meta_candidates = []
                if sub_type == b"meta":
                    meta_candidates.append((sub_hdr + 4, sub_end))
                elif sub_type == b"udta":
                    for _, u_hdr, u_end, u_type in _iter_boxes(data, sub_hdr, sub_end):
                        if u_type == b"meta":
                            meta_candidates.append((u_hdr + 4, u_end))

                for meta_start, meta_end in meta_candidates:
                    keys_map = {}
                    ilst_span = None
                    for _, c_hdr, c_end, c_type in _iter_boxes(data, meta_start, meta_end):
                        if c_type == b"keys" and c_hdr + 8 <= c_end:
                            count = struct.unpack(">I", data[c_hdr + 4:c_hdr + 8])[0]
                            k_pos = c_hdr + 8
                            for idx in range(1, count + 1):
                                if k_pos + 8 > c_end:
                                    break
                                k_size, _ = struct.unpack(">I4s", data[k_pos:k_pos + 8])
                                if k_size < 8 or k_pos + k_size > c_end:
                                    break
                                key_name = data[k_pos + 8:k_pos + k_size].decode("utf-8", errors="ignore")
                                keys_map[idx] = key_name
                                k_pos += k_size
                        elif c_type == b"ilst":
                            ilst_span = (c_hdr, c_end)

                    if keys_map and ilst_span:
                        for _, i_hdr, i_end, i_type in _iter_boxes(data, ilst_span[0], ilst_span[1]):
                            key_idx = struct.unpack(">I", i_type)[0]
                            if key_idx not in keys_map:
                                continue
                            for _, d_hdr, d_end, d_type in _iter_boxes(data, i_hdr, i_end):
                                if d_type == b"data" and d_hdr + 8 <= d_end:
                                    val_bytes = data[d_hdr + 8:d_end]
                                    val_str = val_bytes.decode("utf-8", errors="ignore").strip("\x00")
                                    if val_str:
                                        tags[keys_map[key_idx]] = val_str
    except Exception:
        pass
    return tags

def _load_video_and_audio_pyav(video_path):
    """Decode full video frames, stereo audio, stream stats, cover art, and container tags via PyAV."""
    target_sr = 44100
    ext = os.path.splitext(video_path)[1].lower()
    cover_bytes = None

    with av.open(video_path, mode="r") as container:
        main_vstream = None
        for vs in container.streams.video:
            is_attached_pic = bool(int(getattr(vs, "disposition", 0) or 0) & 0x0400)
            if is_attached_pic:
                if cover_bytes is None:
                    try:
                        for pkt in container.demux(vs):
                            if pkt.size > 0:
                                cover_bytes = bytes(pkt)
                                break
                    except Exception:
                        pass
            elif main_vstream is None:
                main_vstream = vs

        if main_vstream is None:
            raise ValueError(f"No video stream found in: {video_path}")

        container.seek(0)
        main_vstream.thread_type = "AUTO"

        rate = main_vstream.average_rate or main_vstream.base_rate or Fraction(24, 1)
        fps_frac = Fraction(rate.numerator, rate.denominator) if rate.denominator else Fraction(24, 1)
        fps = float(fps_frac)

        # Merge stream metadata first, then container metadata (giving container priority)
        raw_tags = {}
        for k, v in (main_vstream.metadata or {}).items():
            if str(k).lower() == "language" and str(v).lower() == "und":
                continue
            raw_tags[k] = v
        raw_tags.update(dict(container.metadata or {}))

        # Extract MKV cover attachment if present
        if cover_bytes is None and hasattr(container.streams, "attachments"):
            for att in container.streams.attachments:
                att_meta = {str(k).lower(): str(v).lower() for k, v in (att.metadata or {}).items()}
                fname = att_meta.get("filename", "")
                mtype = att_meta.get("mimetype", "")
                if "cover" in fname or mtype.startswith("image/"):
                    if getattr(att, "extradata", None):
                        cover_bytes = bytes(att.extradata)
                        break

        frames_list = []
        for frame in container.decode(main_vstream):
            rgb_arr = frame.to_ndarray(format="rgb24").astype(np.float32) / 255.0
            frames_list.append(rgb_arr)

        if not frames_list:
            w = max(1, int(main_vstream.width or 64))
            h = max(1, int(main_vstream.height or 64))
            images_tensor = torch.zeros((1, h, w, 3), dtype=torch.float32)
        else:
            images_tensor = torch.from_numpy(np.stack(frames_list, axis=0))

        loaded_count = images_tensor.shape[0]
        actual_duration = round(loaded_count / fps, 6) if fps > 0 else 0.0
        has_audio = len(container.streams.audio) > 0

    if ext in (".mp4", ".mov"):
        mdta_tags = _extract_mp4_mdta_tags(video_path)
        for k, v in mdta_tags.items():
            if k not in raw_tags:
                raw_tags[k] = v

    waveform = torch.zeros((1, 2, 1), dtype=torch.float32)
    if has_audio:
        with av.open(video_path, mode="r") as a_container:
            resampler = av.AudioResampler(format="fltp", layout="stereo", rate=target_sr)
            audio_chunks = []

            for aframe in a_container.decode(audio=0):
                for rframe in resampler.resample(aframe):
                    arr = rframe.to_ndarray()
                    if arr.ndim == 1:
                        arr = np.stack([arr, arr], axis=0)
                    elif arr.shape[0] > 2:
                        arr = arr[:2]
                    audio_chunks.append(arr)

            for rframe in resampler.resample(None):
                arr = rframe.to_ndarray()
                if arr.ndim == 1:
                    arr = np.stack([arr, arr], axis=0)
                elif arr.shape[0] > 2:
                    arr = arr[:2]
                audio_chunks.append(arr)

            if audio_chunks:
                full_audio = np.concatenate(audio_chunks, axis=1)
                if full_audio.shape[1] > 0:
                    waveform = torch.from_numpy(full_audio.copy()).float().unsqueeze(0)

    audio_dict = {"waveform": waveform, "sample_rate": target_sr}

    return {
        "images": images_tensor,
        "audio": audio_dict,
        "has_audio": has_audio,
        "fps_frac": fps_frac,
        "fps": fps,
        "duration": actual_duration,
        "raw_tags": raw_tags,
        "cover_bytes": cover_bytes,
    }


# ==============================================================================
# VIDEO LOADER NODE CLASS
# ==============================================================================
class Video_Loader_Node:
    """Node for loading a single video from ComfyUI/input or output subfolders with preview and metadata."""

    DESCRIPTION = "Loads a video from ComfyUI input or output subfolders via PyAV, extracts audio and container metadata, and provides inline player preview."

    @classmethod
    def INPUT_TYPES(cls):
        in_folders = list_all_target_folders(DEFAULT_INPUT_SUBFOLDER)
        files = list_all_files_in_folders(in_folders, SUPPORTED_VIDEO_EXT)
        if not files:
            files = ["no_video.mp4"]

        return {
            "required": {
                "sub_folder": (in_folders,),
                "video_file": (files,),
            }
        }

    RETURN_TYPES = ("VIDEO", "AUDIO", "STRING", "STRING", "STRING", "FLOAT", "FLOAT")
    RETURN_NAMES = ("video", "audio", "file_name", "metadata_json", "file_path", "duration", "fps")
    FUNCTION = "load_selected_video"
    OUTPUT_NODE = True
    CATEGORY = "ADN/Video io"

    def load_selected_video(self, sub_folder, video_file):
        video_path = resolve_media_path(sub_folder, video_file)
        if not os.path.isfile(video_path):
            raise FileNotFoundError(f"File not found: {video_path}")

        decoded = _load_video_and_audio_pyav(video_path)

        video_obj = VideoFromComponents(
            VideoComponents(
                images=decoded["images"],
                audio=decoded["audio"] if decoded["has_audio"] else None,
                frame_rate=decoded["fps_frac"],
            )
        )

        metadata_json = extract_video_metadata_from_tags(
            decoded["raw_tags"],
            cover_bytes=decoded.get("cover_bytes"),
        )

        root_type, ui_subfolder, _ = resolve_target_dir(sub_folder)
        ui_videos = [{
            "filename": os.path.basename(video_path),
            "subfolder": ui_subfolder,
            "type": root_type,
            "format": f"video/{os.path.splitext(video_path)[1].lstrip('.').lower()}",
        }]

        return {
            "ui": {"adn_videos": ui_videos},
            "result": (
                video_obj,
                decoded["audio"],
                os.path.basename(video_path),
                metadata_json,
                video_path,
                float(decoded["duration"]),
                float(round(decoded["fps"], 6)),
            ),
        }

    @classmethod
    def IS_CHANGED(cls, sub_folder, video_file):
        video_path = resolve_media_path(sub_folder, video_file)
        return os.path.getmtime(video_path) if os.path.isfile(video_path) else float("nan")

    @classmethod
    def VALIDATE_INPUTS(cls, sub_folder, video_file):
        video_path = resolve_media_path(sub_folder, video_file)
        if os.path.isfile(video_path):
            return True
        return f"Invalid video file: {video_file} in {sub_folder}"

# ==============================================================================
# MP4 / MOV COVER ART ATOM INJECTION (PRESERVING EXISTING METADATA)
# ==============================================================================
def _inject_mp4_covr_atom(mp4_path, jpeg_bytes):
    """Inject an iTunes/QuickTime 'covr' JPEG atom without overwriting existing 'mdta' metadata."""
    def _box(box_type, payload):
        return struct.pack(">I4s", 8 + len(payload), box_type) + payload

    def _full_box(box_type, version, flags, payload):
        vf = (version << 24) | (flags & 0x00FFFFFF)
        return struct.pack(">I4sI", 12 + len(payload), box_type, vf) + payload

    def _iter_boxes(buf, start=0, end=None):
        if end is None:
            end = len(buf)
        pos = start
        while pos + 8 <= end:
            size, btype = struct.unpack(">I4s", buf[pos:pos + 8])
            hdr_len = 8
            if size == 1 and pos + 16 <= end:
                size = struct.unpack(">Q", buf[pos + 8:pos + 16])[0]
                hdr_len = 16
            elif size == 0:
                size = end - pos
            if size < hdr_len or pos + size > end:
                break
            yield pos, pos + hdr_len, pos + size, btype
            pos += size

    with open(mp4_path, "rb") as f:
        data = bytearray(f.read())

    moov_span = None
    mdat_offsets = []
    for start, _, end, btype in _iter_boxes(data):
        if btype == b"moov":
            moov_span = (start, end)
        elif btype == b"mdat":
            mdat_offsets.append(start)

    if not moov_span:
        return

    moov_start, moov_end = moov_span
    covr_data = _full_box(b"data", 0, 13, b"\x00\x00\x00\x00" + jpeg_bytes)
    covr_box = _box(b"covr", covr_data)
    ilst_box = _box(b"ilst", covr_box)
    hdlr_box = _full_box(b"hdlr", 0, 0, b"\x00\x00\x00\x00mdirappl\x00\x00\x00\x00\x00\x00\x00\x00\x00")
    cover_meta_box = _full_box(b"meta", 0, 0, hdlr_box + ilst_box)

    moov_body = bytearray(data[moov_start + 8:moov_end])
    moov_body.extend(_box(b"udta", cover_meta_box))

    new_moov = _box(b"moov", bytes(moov_body))
    delta = len(new_moov) - (moov_end - moov_start)

    if delta != 0 and any(m > moov_start for m in mdat_offsets):
        def _shift_chunk_offsets(buf, s, e):
            for bs, bh, be, bt in _iter_boxes(buf, s, e):
                if bt in (b"trak", b"mdia", b"minf", b"stbl"):
                    _shift_chunk_offsets(buf, bh, be)
                elif bt == b"stco" and bh + 8 <= be:
                    count = struct.unpack(">I", buf[bh + 4:bh + 8])[0]
                    for i in range(count):
                        off_pos = bh + 8 + i * 4
                        if off_pos + 4 <= be:
                            old_off = struct.unpack(">I", buf[off_pos:off_pos + 4])[0]
                            if old_off > moov_start:
                                struct.pack_into(">I", buf, off_pos, old_off + delta)
                elif bt == b"co64" and bh + 8 <= be:
                    count = struct.unpack(">I", buf[bh + 4:bh + 8])[0]
                    for i in range(count):
                        off_pos = bh + 8 + i * 8
                        if off_pos + 8 <= be:
                            old_off = struct.unpack(">Q", buf[off_pos:off_pos + 8])[0]
                            if old_off > moov_start:
                                struct.pack_into(">Q", buf, off_pos, old_off + delta)

        patched_moov = bytearray(new_moov)
        _shift_chunk_offsets(patched_moov, 8, len(patched_moov))
        new_moov = bytes(patched_moov)

    final_data = data[:moov_start] + bytearray(new_moov) + data[moov_end:]
    with open(mp4_path, "wb") as f:
        f.write(final_data)


# ==============================================================================
# VIDEO SAVER NODE CLASS (MULTI-FORMAT, PREVIEW, WORKFLOW & METADATA)
# ==============================================================================
class Video_Saver_Node:
    """Node for saving videos (MP4, MKV, WebM, MOV) via PyAV with inline UI preview, dry-run mode, workflow, and metadata."""

    DESCRIPTION = "Saves video streams in MP4, MKV, WebM, or MOV format via PyAV with inline UI preview, dry-run mode, workflow embedding, and container metadata."

    @classmethod
    def INPUT_TYPES(cls):
        out_folders = list_all_target_folders(DEFAULT_OUTPUT_SUBFOLDER)
        return {
            "required": {
                "video": ("VIDEO",),
                "file_name": ("STRING", {"default": "video", "multiline": False}),
                "output_subfolder": (out_folders,),
                "file_prefix": ("STRING", {"default": "", "multiline": False}),
                "file_type": (["mp4", "mkv", "webm", "mov"], {"default": "mp4"}),
                "codec": (["auto", "h264", "hevc", "vp9", "av1", "prores"], {"default": "auto"}),
                "compression_quality": ("INT", {"default": 20, "min": 0, "max": 51, "step": 1}),
                "enable_save": ("BOOLEAN", {"default": True, "label_on": "ACTIVE (Save to disk)", "label_off": "INACTIVE (Preview only)"}),
                "save_workflow": ("BOOLEAN", {"default": True}),
            },
            "optional": {
                "metadata_json": ("STRING", {"forceInput": True}),
            },
            "hidden": {
                "prompt": "PROMPT",
                "extra_pnginfo": "EXTRA_PNGINFO",
            },
        }

    RETURN_TYPES = ("STRING",)
    RETURN_NAMES = ("file_path",)
    FUNCTION = "save_video"
    OUTPUT_NODE = True
    CATEGORY = "ADN/Video io"

    def _encode_video_to_disk(
        self,
        video_obj,
        out_path,
        file_type,
        codec,
        compression_quality,
        metadata_dict,
        thumbnail_bytes=None,
    ):
        """Encode VideoInput components (images + optional audio + optional cover art) to out_path using PyAV."""
        components = video_obj.get_components()
        images = components.images
        audio = components.audio
        fps_frac = components.frame_rate if isinstance(components.frame_rate, Fraction) else Fraction(float(components.frame_rate or 24.0)).limit_denominator(100000)

        num_frames, height, width, _ = images.shape
        frames_uint8 = np.clip(255.0 * images.cpu().numpy(), 0, 255).astype(np.uint8)

        container_codecs = CODEC_MAP.get(file_type, CODEC_MAP["mp4"])
        vcodec = container_codecs.get(codec, container_codecs["auto"])
        pyav_format = "matroska" if file_type == "mkv" else file_type

        has_audio = (
            audio is not None
            and isinstance(audio, dict)
            and "waveform" in audio
            and audio["waveform"] is not None
            and audio["waveform"].numel() > 2
        )

        container_options = {}
        if file_type in ("mp4", "mov"):
            container_options["movflags"] = "+faststart+use_metadata_tags"

        with av.open(out_path, mode="w", format=pyav_format, options=container_options) as container:
            if metadata_dict:
                for k, v in metadata_dict.items():
                    container.metadata[str(k)] = str(v)

            if thumbnail_bytes and file_type == "webm":
                thumb_uri = encode_cover_bytes_to_data_uri(thumbnail_bytes, max_size=500, quality=85)
                if thumb_uri:
                    container.metadata["thumbnail"] = thumb_uri

            if thumbnail_bytes and file_type == "mkv":
                try:
                    if hasattr(container, "add_attachment"):
                        container.add_attachment(name="cover.jpg", mimetype="image/jpeg", data=thumbnail_bytes)
                    else:
                        att = container.add_stream("mjpeg")
                        att.metadata["filename"] = "cover.jpg"
                        att.metadata["mimetype"] = "image/jpeg"
                        att.extradata = thumbnail_bytes
                except Exception as e:
                    print(f"[Video_Saver_Node] Warning: could not attach MKV cover.jpg: {e}")

            vstream = container.add_stream(vcodec, rate=fps_frac)
            vstream.width = width
            vstream.height = height
            vstream.pix_fmt = "yuv422p10le" if vcodec == "prores_ks" else "yuv420p"

            if vcodec in ("libx264", "libx265"):
                vstream.options = {"crf": str(compression_quality), "preset": "medium"}
            elif vcodec == "libvpx-vp9":
                vstream.options = {"crf": str(compression_quality), "b": "0"}
            elif vcodec == "libsvtav1":
                vstream.options = {"crf": str(compression_quality), "preset": "6"}
            elif vcodec == "prores_ks":
                vstream.options = {"profile": "3"}

            astream = None
            if has_audio:
                sample_rate = int(audio.get("sample_rate", 44100))
                acodec = "libopus" if file_type == "webm" else "aac"
                if acodec == "libopus" and sample_rate not in (8000, 12000, 16000, 24000, 48000):
                    sample_rate = 48000
                astream = container.add_stream(acodec, rate=sample_rate)
                astream.layout = "stereo"
                astream.bit_rate = 192000

            for idx in range(num_frames):
                vframe = av.VideoFrame.from_ndarray(frames_uint8[idx], format="rgb24")
                for packet in vstream.encode(vframe):
                    container.mux(packet)
            for packet in vstream.encode():
                container.mux(packet)

            if astream is not None:
                waveform = audio["waveform"][0].cpu().numpy().astype(np.float32)
                orig_sr = int(audio.get("sample_rate", 44100))
                if waveform.shape[0] == 1:
                    waveform = np.repeat(waveform, 2, axis=0)
                else:
                    waveform = waveform[:2]

                in_frame = av.AudioFrame.from_ndarray(waveform, format="fltp", layout="stereo")
                in_frame.sample_rate = orig_sr

                resampler = av.AudioResampler(
                    format=astream.codec_context.format.name,
                    layout="stereo",
                    rate=astream.sample_rate,
                )
                for rframe in resampler.resample(in_frame):
                    for packet in astream.encode(rframe):
                        container.mux(packet)
                for packet in astream.encode():
                    container.mux(packet)

        if thumbnail_bytes and file_type in ("mp4", "mov"):
            try:
                _inject_mp4_covr_atom(out_path, thumbnail_bytes)
            except Exception as e:
                print(f"[Video_Saver_Node] Warning: could not inject MP4/MOV covr atom: {e}")

    def save_video(
        self,
        video,
        file_name,
        output_subfolder,
        file_prefix,
        file_type,
        codec,
        compression_quality,
        enable_save,
        save_workflow=True,
        metadata_json=None,
        prompt=None,
        extra_pnginfo=None,
    ):
        root_type, ui_subfolder, out_dir = resolve_target_dir(output_subfolder)

        raw_basename = os.path.basename(file_name)
        stem, _ = os.path.splitext(raw_basename)
        if not stem:
            stem = "video"

        base_ext = f".{file_type.lower()}"
        base_root = f"{file_prefix}{stem}"
        current_filename = f"{base_root}{base_ext}"
        final_out_path = os.path.join(out_dir, current_filename)

        counter = 1
        while os.path.exists(final_out_path):
            current_filename = f"{base_root}_[{counter}]{base_ext}"
            final_out_path = os.path.join(out_dir, current_filename)
            counter += 1

        effective_save_workflow = bool(save_workflow and not args.disable_metadata)

        if enable_save:
            os.makedirs(out_dir, exist_ok=True)
            metadata_dict, thumbnail_bytes = build_container_metadata_dict(
                metadata_json=metadata_json,
                save_workflow=effective_save_workflow,
                prompt=prompt,
                extra_pnginfo=extra_pnginfo,
            )
            self._encode_video_to_disk(
                video_obj=video,
                out_path=final_out_path,
                file_type=file_type,
                codec=codec,
                compression_quality=compression_quality,
                metadata_dict=metadata_dict,
                thumbnail_bytes=thumbnail_bytes,
            )
            ui_videos = [{
                "filename": current_filename,
                "subfolder": ui_subfolder,
                "type": root_type,
                "format": f"video/{file_type.lower()}",
            }]
        else:
            temp_dir = folder_paths.get_temp_directory()
            os.makedirs(temp_dir, exist_ok=True)
            temp_filename = f"adn_preview_{random.randint(100000, 999999)}.mp4"
            temp_path = os.path.join(temp_dir, temp_filename)

            temp_meta_dict, _ = build_container_metadata_dict(
                metadata_json=None,
                save_workflow=True,
                prompt=prompt,
                extra_pnginfo=extra_pnginfo,
            )
            self._encode_video_to_disk(
                video_obj=video,
                out_path=temp_path,
                file_type="mp4",
                codec="h264",
                compression_quality=23,
                metadata_dict=temp_meta_dict,
                thumbnail_bytes=None,
            )
            ui_videos = [{
                "filename": temp_filename,
                "subfolder": "",
                "type": "temp",
                "format": "video/mp4",
            }]
            final_out_path = f"[NOT SAVED] {final_out_path}"

        return {
            "ui": {"adn_videos": ui_videos},
            "result": (final_out_path,),
        }


# ==============================================================================
# COMFYUI NODE REGISTRATION MAPPINGS
# ==============================================================================
NODE_CLASS_MAPPINGS = {
    "ADN_Video_Loader_Node": Video_Loader_Node,
    "ADN_Video_Saver_Node": Video_Saver_Node,
}

NODE_DISPLAY_NAME_MAPPINGS = {
    "ADN_Video_Loader_Node": "Video Loader (ADN)",
    "ADN_Video_Saver_Node": "Video Saver (ADN)",
}
