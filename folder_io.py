"""
================================================================================
Module Name   : Folder and File I/O Utilities (ADN)
Author        : ADN
Version       : 1.1.0
Date          : December 2026
Environment   : ComfyUI (Custom Nodes)
Dependencies  : os, aiohttp, folder_paths, server

Description :
    Shared directory scanning, path resolution, file listing utilities, and
    custom ComfyUI HTTP API routes for Image, Video, and Audio I/O nodes.
================================================================================
"""

import os                       # File path operations and directory scanning
from aiohttp import web         # HTTP JSON responses for custom ComfyUI API routes

import folder_paths             # ComfyUI directory resolution (input, output)
from server import PromptServer # Registering custom API routes on ComfyUI server

# ==============================================================================
# MODULE CONSTANTS
# ==============================================================================
SUPPORTED_IMAGE_EXT = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp")
SUPPORTED_VIDEO_EXT = (".mp4", ".mkv", ".webm", ".mov")
SUPPORTED_AUDIO_EXT = (".wav", ".flac", ".ogg", ".mp3")

DEFAULT_INPUT_SUBFOLDER = "input/"
DEFAULT_OUTPUT_SUBFOLDER = "output/"

# ==============================================================================
# DIRECTORY SCANNING & PATH RESOLUTION UTILITIES
# ==============================================================================
def list_subfolders(base_dir, default_folder="."):
    """Recursively list all non-hidden subfolders inside a base directory."""
    folders = ["."]
    if os.path.isdir(base_dir):
        for root, dirs, _ in os.walk(base_dir):
            dirs[:] = [d for d in dirs if not d.startswith(".")]
            for d in dirs:
                rel = os.path.relpath(os.path.join(root, d), base_dir).replace("\\", "/")
                folders.append(rel)

    folders = sorted(set(folders))

    if default_folder in folders:
        folders.remove(default_folder)
        folders.insert(0, default_folder)
    return folders

def list_all_target_folders(default_folder="output/"):
    """List subfolders across ComfyUI output/ and input/ directories."""
    default_folder = default_folder.replace("\\", "/").strip("/")
    roots = {
        "input": folder_paths.get_input_directory(),
        "output": folder_paths.get_output_directory(),
    }
    all_folders = []

    for root_name, root_path in roots.items():
        subs = list_subfolders(root_path, default_folder="")
        for sub in subs:
            if sub == ".":
                all_folders.append(root_name)
            else:
                all_folders.append(f"{root_name}/{sub}")

    if default_folder in all_folders:
        all_folders.remove(default_folder)
        all_folders.insert(0, default_folder)
    elif "output" in all_folders:
        all_folders.remove("output")
        all_folders.insert(0, "output")

    return all_folders

def resolve_target_dir(folder_spec):
    """Resolve a target folder string (e.g., 'input/sub', 'output') into (root_type, ui_subfolder, full_path)."""
    root_dirs = {
        "input": folder_paths.get_input_directory(),
        "output": folder_paths.get_output_directory(),
        "temp": folder_paths.get_temp_directory(),
    }
    clean_target = folder_spec.replace("\\", "/").strip("/")
    parts = clean_target.split("/", 1)
    root_type = parts[0] if parts[0] in root_dirs else "input"
    ui_subfolder = parts[1] if len(parts) > 1 else ""

    base_dir = os.path.normpath(root_dirs[root_type])
    full_dir = os.path.normpath(os.path.join(base_dir, ui_subfolder))

    # Security check to prevent directory traversal outside ComfyUI/{root_type}
    if os.path.commonpath([base_dir, full_dir]) != base_dir:
        raise ValueError(f"The subfolder must remain in ComfyUI/{root_type}.")

    return root_type, ui_subfolder, full_dir

def list_files_in_dir(target_dir, extensions):
    """Return a sorted list of filenames in target_dir matching the given extensions tuple."""
    if not os.path.isdir(target_dir):
        return []
    return sorted([
        f for f in os.listdir(target_dir)
        if os.path.isfile(os.path.join(target_dir, f)) and f.lower().endswith(extensions)
    ])

def list_all_files_in_folders(folder_specs, extensions):
    """Return a sorted deduplicated list of matching filenames across multiple folder specs."""
    files = []
    for folder_spec in folder_specs:
        _, _, target_dir = resolve_target_dir(folder_spec)
        files.extend(list_files_in_dir(target_dir, extensions))
    return sorted(set(files))

def resolve_media_path(sub_folder, filename):
    """Resolve full media file path from sub_folder and filename (supporting annotated ComfyUI uploads)."""
    _, _, target_dir = resolve_target_dir(sub_folder)
    candidate_in_folder = os.path.normpath(os.path.join(target_dir, filename))
    if os.path.commonpath([target_dir, candidate_in_folder]) == target_dir and os.path.isfile(candidate_in_folder):
        return candidate_in_folder

    # Fallback if filename includes a relative path or an upload annotation [input]/[output]
    if folder_paths.exists_annotated_filepath(filename):
        return folder_paths.get_annotated_filepath(filename)

    return candidate_in_folder

# ==============================================================================
# CUSTOM COMFYUI API ROUTES FOR DYNAMIC FOLDER & MEDIA LISTING
# ==============================================================================
def _build_list_response(folder_spec, extensions):
    """Build a standardized JSON response for media directory listing routes."""
    try:
        root_type, ui_subfolder, target_dir = resolve_target_dir(folder_spec)
        files = list_files_in_dir(target_dir, extensions)
        return web.json_response({
            "files": files,
            "root_type": root_type,
            "subfolder": ui_subfolder,
        })
    except Exception as e:
        return web.json_response({"files": [], "error": str(e)}, status=400)

if getattr(PromptServer, "instance", None) is not None:
    @PromptServer.instance.routes.get("/adn/list_folders")
    async def adn_list_folders(request):
        """Return live sorted subfolders across ComfyUI input and output directories."""
        default_folder = request.rel_url.query.get("default", "input")
        try:
            folders = list_all_target_folders(default_folder)
            return web.json_response({"folders": folders})
        except Exception as e:
            return web.json_response({"folders": [], "error": str(e)}, status=400)

    @PromptServer.instance.routes.get("/adn/list_images")
    async def adn_list_images(request):
        """Return sorted image filenames for a requested subfolder (input or output)."""
        folder_spec = request.rel_url.query.get("folder", "input")
        return _build_list_response(folder_spec, SUPPORTED_IMAGE_EXT)

    @PromptServer.instance.routes.get("/adn/list_videos")
    async def adn_list_videos(request):
        """Return sorted video filenames for a requested subfolder (input or output)."""
        folder_spec = request.rel_url.query.get("folder", "input")
        return _build_list_response(folder_spec, SUPPORTED_VIDEO_EXT)

    @PromptServer.instance.routes.get("/adn/list_audio")
    async def adn_list_audio(request):
        """Return sorted audio filenames for a requested subfolder (input or output)."""
        folder_spec = request.rel_url.query.get("folder", "input")
        return _build_list_response(folder_spec, SUPPORTED_AUDIO_EXT)
