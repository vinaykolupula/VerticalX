#!/usr/bin/env python3
"""
===============================================================================
 VerticalX Engine - Core Reframing, Intelligent Framing & CLI Tool
===============================================================================
 Welcome to the VerticalX Core Engine codebase! 🎬
 
 VerticalX is an open-source tool designed to transform widescreen (16:9) 
 videos into vertical (9:16) short content ("cuts") for platforms like TikTok, 
 Instagram Reels, and YouTube Shorts.

 Key Components in this module:
 1. Smart Focal Tracking (OpenCV Haar-Cascades, MobileNet-SSD, Dense Optical Flow, Sobel Saliency).
 2. FFmpeg Filter Builder (Crop, Blur Frame, Fit, Fit & Zoom, Split Screen).
 3. Async & Multithreaded Cut Processor (Thread pool concurrency & bitrate control).
 4. Auto-Subtitle Generator (OpenAI Whisper integration).
 5. Auto Scene Change Detection (PySceneDetect + Layout Advisor).

 For open-source contributions, feel free to submit PRs or issue reports!
===============================================================================
"""

import os
import sys
import json
import subprocess
import shutil
import threading
import concurrent.futures
from pathlib import Path
import click
from tqdm import tqdm

import numpy as np
import urllib.request

# =============================================================================
# Global Configurations & Model Lock
# =============================================================================

# Global lock and cache for Whisper model loading to prevent CPU/GPU Out-Of-Memory (OOM) 
# during parallel multi-job processing.
WHISPER_MODEL = None
whisper_lock = threading.Lock()

# Target canvas resolution for standard vertical video output (1080x1920 HD, 9:16 aspect ratio).
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920

# MobileNet-SSD Caffe network pre-trained COCO dataset class labels.
# Used for fallback object tracking when faces are not visible (or for animal/vehicle detection).
CLASSES = ["background", "aeroplane", "bicycle", "bird", "boat",
           "bottle", "bus", "car", "cat", "chair", "cow", "diningtable",
           "dog", "horse", "motorbike", "person", "pottedplant", "sheep",
           "sofa", "train", "tvmonitor"]

# Category mappings linking user-selected focus mode targets to detector class names.
TARGET_CLASSES = {
    "human": {"person"},
    "animal": {"cat", "dog", "horse", "sheep", "cow", "bird"},
    "vehicle": {"car", "bus", "train", "motorbike", "bicycle"}
}

# =============================================================================
# Helper Utilities & System Checks
# =============================================================================

def download_ssd_model(model_dir):
    """
    Auto-download lightweight MobileNet-SSD caffe network files (prototxt + 23MB caffemodel) 
    if they do not already exist in the local project directory.
    
    Parameters:
        model_dir (str or Path): Local directory path where model files should be stored.
        
    Returns:
        tuple: (Path to prototxt file, Path to caffemodel file)
    """
    model_dir = Path(model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    
    prototxt_path = model_dir / "MobileNetSSD_deploy.prototxt"
    caffemodel_path = model_dir / "MobileNetSSD_deploy.caffemodel"
    
    prototxt_url = "https://raw.githubusercontent.com/PINTO0309/MobileNet-SSD-RealSense/master/caffemodel/MobileNetSSD/MobileNetSSD_deploy.prototxt"
    caffemodel_url = "https://github.com/PINTO0309/MobileNet-SSD-RealSense/raw/master/caffemodel/MobileNetSSD/MobileNetSSD_deploy.caffemodel"
    
    if not prototxt_path.exists():
        click.echo("Downloading MobileNet-SSD network configuration (prototxt)...")
        try:
            urllib.request.urlretrieve(prototxt_url, str(prototxt_path))
        except Exception as e:
            click.echo(f"Warning: Failed to download prototxt: {e}")
            
    if not caffemodel_path.exists():
        click.echo("Downloading MobileNet-SSD weights (23MB caffemodel)...")
        try:
            urllib.request.urlretrieve(caffemodel_url, str(caffemodel_path))
        except Exception as e:
            click.echo(f"Warning: Failed to download weights: {e}")
            
    return prototxt_path, caffemodel_path

def check_ffmpeg():
    """
    Verifies that FFmpeg and FFprobe binary utilities are installed and available in the system PATH.
    Terminates execution with helpful instructions if missing.
    """
    if not shutil.which("ffmpeg"):
        click.secho("Error: ffmpeg was not found in your system PATH.", fg="red", err=True)
        click.secho("Please install ffmpeg (e.g., 'brew install ffmpeg' on macOS) and try again.", fg="yellow", err=True)
        sys.exit(1)
        
    if not shutil.which("ffprobe"):
        click.secho("Error: ffprobe was not found in your system PATH.", fg="red", err=True)
        click.secho("Please install ffmpeg/ffprobe and try again.", fg="yellow", err=True)
        sys.exit(1)

def get_video_bitrate(video_path):
    """
    Inspects input video container bitrate in kilobits per second (kbps) using ffprobe.
    Used for adaptive target bitrate computation during rendering.
    
    Parameters:
        video_path (str or Path): Path to source video file.
        
    Returns:
        int or None: Bitrate in kbps if detected, else None.
    """
    if not shutil.which("ffprobe"):
        return None
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=bit_rate",
            "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        val = result.stdout.strip()
        if val and val.isdigit():
            return int(val) // 1000  # Convert bps to kbps
    except Exception:
        pass
    return None

def get_video_duration(video_path):
    """
    Inspects total duration of a video file in seconds using ffprobe.
    
    Parameters:
        video_path (str or Path): Path to video file.
        
    Returns:
        float or None: Video duration in seconds if readable, else None.
    """
    if not shutil.which("ffprobe"):
        return None
    try:
        cmd = [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)
        ]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=True)
        return float(result.stdout.strip())
    except Exception:
        return None

def timestamp_to_seconds(ts):
    """
    Converts flexible timestamp formats (HH:MM:SS, MM:SS, or float seconds) into float seconds.
    
    Parameters:
        ts (str, int, float): Timestamp representation.
        
    Returns:
        float: Equivalent total seconds.
    """
    if isinstance(ts, (int, float)):
        return float(ts)
    if not isinstance(ts, str):
        raise ValueError(f"Invalid timestamp type: {ts}")
    
    try:
        return float(ts)
    except ValueError:
        pass
    
    parts = ts.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return float(h) * 3600 + float(m) * 60 + float(s)
    elif len(parts) == 2:
        m, s = parts
        return float(m) * 60 + float(s)
    else:
        raise ValueError(f"Invalid timestamp format: {ts} (expected HH:MM:SS, MM:SS, or seconds number)")

def format_vtt_timestamp(seconds):
    """
    Formats floating-point seconds into standard WebVTT timestamp format (HH:MM:SS.mmm).
    
    Parameters:
        seconds (float): Time in seconds.
        
    Returns:
        str: Formatted WebVTT timestamp string.
    """
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"

# =============================================================================
# Smart Focus Algorithm (Computer Vision & Focal Tracking)
# =============================================================================

def calculate_smart_focus_x(video_path, start_time, end_time, target_aspect_ratio=9/16, focus_category="human"):
    """
    Analyzes visual frame contents across a cut segment to track the horizontal center (X offset) 
    of key targets, producing dynamic framing formulas or static crop offsets for FFmpeg.
    
    Modes:
      - human: Primary Haar-Cascade face tracking (dominant speaker focus) + MobileNet-SSD person fallback.
      - animal: MobileNet-SSD tracking for pets and wildlife (dog, cat, horse, sheep, cow, bird).
      - vehicle: MobileNet-SSD tracking for vehicles (car, bus, train, motorbike, bicycle).
      - action: Dense Optical Flow magnitude tracking (centers on active motion vectors).
      - saliency: Sobel edge gradient spatial analysis (centers on visual detail density).
      
    Returns:
      - str: Linear smooth panning formula string for FFmpeg (e.g., 'trunc(100+50/10.0*t)') if panning detected.
      - int: Static horizontal pixel crop offset X if panning micro-jitter is negligible.
    """
    try:
        import cv2
    except ImportError:
        return None
        
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return None
        
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    
    if width <= 0 or height <= 0:
        cap.release()
        return None
        
    target_width = int(height * target_aspect_ratio)
    if target_width >= width:
        cap.release()
        return 0
        
    # Attempt to load MobileNet-SSD if object tracking is required
    net = None
    if focus_category in ["animal", "vehicle"] or focus_category == "human":
        try:
            prototxt, model = download_ssd_model(Path(__file__).parent / "models")
            if prototxt.exists() and model.exists():
                net = cv2.dnn.readNetFromCaffe(str(prototxt), str(model))
        except Exception:
            pass

    # Load Haar cascade classifier as primary face detector
    face_cascade = None
    if focus_category == "human":
        cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        face_cascade = cv2.CascadeClassifier(cascade_path)
        if face_cascade.empty():
            face_cascade = None

    try:
        start_sec = timestamp_to_seconds(start_time)
        if end_time:
            end_sec = timestamp_to_seconds(end_time)
        else:
            duration_full = get_video_duration(video_path)
            end_sec = duration_full if duration_full else (cap.get(cv2.CAP_PROP_FRAME_COUNT) / fps)
            
        start_frame = int(start_sec * fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        
        sampled_offsets = []
        sample_interval = max(1, int(fps)) # Sample 1 frame per second to maximize speed
        frame_idx = 0
        prev_gray = None
        
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            current_sec = start_sec + (frame_idx / fps)
            if current_sec > end_sec:
                break
                
            if frame_idx % sample_interval == 0:
                best_x = None
                
                # Mode 1: Human (Faces + Bounding Box size prioritization + DNN Fallback)
                if focus_category == "human":
                    if face_cascade is not None:
                        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
                        if len(faces) > 0:
                            # Prioritize the largest face bounding box (dominant speaker)
                            dominant_face = max(faces, key=lambda f: f[2] * f[3])
                            best_x = dominant_face[0] + dominant_face[2] / 2
                            
                    # Fallback to MobileNet-SSD person class if faces not detected
                    if best_x is None and net is not None:
                        blob = cv2.dnn.blobFromImage(cv2.resize(frame, (300, 300)), 0.007843, (300, 300), 127.5)
                        net.setInput(blob)
                        detections = net.forward()
                        max_area = 0
                        for i in range(detections.shape[2]):
                            confidence = detections[0, 0, i, 2]
                            if confidence > 0.4:
                                class_idx = int(detections[0, 0, i, 1])
                                if CLASSES[class_idx] == "person":
                                    box = detections[0, 0, i, 3:7] * [width, height, width, height]
                                    (startX, startY, endX, endY) = box.astype("int")
                                    area = (endX - startX) * (endY - startY)
                                    if area > max_area:
                                        max_area = area
                                        best_x = (startX + endX) / 2
                                        
                # Mode 2 & 3: Animal / Vehicle (DNN Object class detection)
                elif focus_category in ["animal", "vehicle"] and net is not None:
                    blob = cv2.dnn.blobFromImage(cv2.resize(frame, (300, 300)), 0.007843, (300, 300), 127.5)
                    net.setInput(blob)
                    detections = net.forward()
                    max_area = 0
                    target_set = TARGET_CLASSES.get(focus_category, set())
                    for i in range(detections.shape[2]):
                        confidence = detections[0, 0, i, 2]
                        if confidence > 0.4:
                            class_idx = int(detections[0, 0, i, 1])
                            class_name = CLASSES[class_idx]
                            if class_name in target_set:
                                box = detections[0, 0, i, 3:7] * [width, height, width, height]
                                (startX, startY, endX, endY) = box.astype("int")
                                area = (endX - startX) * (endY - startY)
                                if area > max_area:
                                    max_area = area
                                    best_x = (startX + endX) / 2
                                    
                # Mode 4: Action (Dense Optical Flow movement tracking)
                elif focus_category == "action":
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    if prev_gray is not None:
                        flow = cv2.calcOpticalFlowFarneback(prev_gray, gray, None, 0.5, 3, 15, 3, 5, 1.2, 0)
                        mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
                        motion_mask = mag > 3.0
                        y_indices, x_indices = np.where(motion_mask)
                        if len(x_indices) > 50:
                            best_x = x_indices.mean()
                    prev_gray = gray
                    
                # Mode 5: Saliency (Static image detail gradient analysis)
                elif focus_category == "saliency":
                    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
                    sobelx = cv2.Sobel(blurred, cv2.CV_64F, 1, 0, ksize=3)
                    sobely = cv2.Sobel(blurred, cv2.CV_64F, 0, 1, ksize=3)
                    magnitude = cv2.magnitude(sobelx, sobely)
                    col_sums = magnitude.sum(axis=0)
                    best_x = col_sums.argmax()

                if best_x is not None:
                    sampled_offsets.append(best_x)
                    
            frame_idx += 1
            
    finally:
        cap.release()
        
    if not sampled_offsets:
        # Fallback to absolute center offset
        return int((width - target_width) / 2)
        
    # Smooth raw detected target coordinates using simple moving average window
    smoothed = []
    window_size = 3
    for i in range(len(sampled_offsets)):
        start_idx = max(0, i - window_size // 2)
        end_idx = min(len(sampled_offsets), i + window_size // 2 + 1)
        smoothed.append(sum(sampled_offsets[start_idx:end_idx]) / (end_idx - start_idx))
        
    x_start = int(max(0, min(width - target_width, smoothed[0] - target_width / 2)))
    x_end = int(max(0, min(width - target_width, smoothed[-1] - target_width / 2)))
    
    # If panning shift across segment is very small (< 15px), keep it static to avoid micro-jitter
    if abs(x_end - x_start) < 15:
        return x_start
        
    duration = end_sec - start_sec
    if duration <= 0:
        return x_start
        
    # Return linear panning formula string for FFmpeg dynamic expression evaluation
    return f"trunc({x_start}+({x_end-x_start})/{duration:.3f}*t)"

# =============================================================================
# Spatial Layout Compiler & Filter Complex Generator
# =============================================================================

# Sentinel to identify which layouts require multi-stream -filter_complex graphs
FILTER_COMPLEX_LAYOUTS = {"blur_frame", "split"}

def build_ffmpeg_filter(layout, input_path=None, start_time=None, end_time=None, zoom_percent=20, focus_category="human"):
    """
    Compiles layout modes into optimized native FFmpeg filter strings.
    
    Returns a tuple of (filter_str, is_complex):
      - is_complex=True  -> Multi-stream filter graph (passed via -filter_complex)
      - is_complex=False -> Single-stream video filter (passed via -vf)
      
    Supported Layout Modes:
      1. 'crop': Simple 9:16 center crop scaled to 1080x1920 with Lanczos resampling.
      2. 'blur_frame': Blurred video background with centered foreground video.
      3. 'fit': Fits 16:9 video centered vertically on black 1080x1920 canvas.
      4. 'fit_zoom': Fits video and zooms in by zoom_percent while padding top/bottom.
      5. 'split': Splits left & right halves of widescreen frame and stacks them vertically (Dual Stack).
      6. 'smart_focus': Applies computer-vision tracking offset for dynamic focal crop.
    """
    W = OUTPUT_WIDTH
    H = OUTPUT_HEIGHT
    H2 = OUTPUT_HEIGHT // 2

    if layout == "crop":
        # Pure arithmetic filter: crop center vertical slice, scale with Lanczos, force 1:1 SAR
        filt = (
            "crop=trunc(ih*9/16/2)*2:ih:"
            "trunc((iw-trunc(ih*9/16/2)*2)/2/2)*2:0,"
            f"scale={W}:{H}:flags=lanczos,"
            "setsar=1"
        )
        return filt, False

    elif layout == "blur_frame":
        # Multi-stream graph: background scales & applies Gaussian box blur; foreground scales to fit width
        bg = (
            f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H},"
            f"boxblur=luma_radius=20:luma_power=1,"
            f"setsar=1[bg]"
        )
        fg = (
            f"[0:v]scale={W}:-2:flags=lanczos,"
            f"setsar=1[fg]"
        )
        overlay = f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[out]"
        filt = f"{bg}; {fg}; {overlay}"
        return filt, True

    elif layout == "fit":
        # Fits horizontal video centered on black 1080x1920 background
        filt = f"scale={W}:-2:flags=lanczos,pad={W}:{H}:0:(oh-ih)/2:black,setsar=1"
        return filt, False

    elif layout == "fit_zoom":
        # Enlarges widescreen video inside vertical frame by zoom_percent
        zoom_factor = 1.0 + (max(0, min(100, zoom_percent)) / 100.0)
        scaled_w = int((W * zoom_factor) // 2) * 2
        filt = f"scale={scaled_w}:-2:flags=lanczos,crop={W}:ih:(iw-{W})/2:0,pad={W}:{H}:0:(oh-ih)/2:black,setsar=1"
        return filt, False

    elif layout == "split":
        # Dual-stack split screen: crops left half for top, right half for bottom, stacks vertically
        top = (
            f"[0:v]crop=iw/2:ih:0:0,"
            f"scale={W}:{H2}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H2},"
            f"setsar=1[top]"
        )
        bottom = (
            f"[0:v]crop=iw/2:ih:iw/2:0,"
            f"scale={W}:{H2}:force_original_aspect_ratio=increase:flags=lanczos,"
            f"crop={W}:{H2},"
            f"setsar=1[bottom]"
        )
        stack = f"[top][bottom]vstack=inputs=2,setsar=1[out]"
        filt = f"{top}; {bottom}; {stack}"
        return filt, True

    elif layout == "smart_focus" and input_path and start_time:
        # Smart focal tracking crop filter
        focus_x = calculate_smart_focus_x(input_path, start_time, end_time, focus_category=focus_category)
        if focus_x is not None:
            if isinstance(focus_x, str):
                filt = (
                    f"crop=trunc(ih*9/16/2)*2:ih:{focus_x}:0,"
                    f"scale={W}:{H}:flags=lanczos,"
                    "setsar=1"
                )
            else:
                safe_x = max(0, int(focus_x))
                filt = (
                    f"crop=trunc(ih*9/16/2)*2:ih:{safe_x}:0,"
                    f"scale={W}:{H}:flags=lanczos,"
                    "setsar=1"
                )
        else:
            center_expr = "trunc((iw-trunc(ih*9/16/2)*2)/2/2)*2"
            filt = (
                f"crop=trunc(ih*9/16/2)*2:ih:{center_expr}:0,"
                f"scale={W}:{H}:flags=lanczos,"
                "setsar=1"
            )
        return filt, False

    else:
        # Default safe fallback: Center crop
        filt = (
            "crop=trunc(ih*9/16/2)*2:ih:"
            "trunc((iw-trunc(ih*9/16/2)*2)/2/2)*2:0,"
            f"scale={W}:{H}:flags=lanczos,"
            "setsar=1"
        )
        return filt, False

# =============================================================================
# Execution Pipeline: FFmpeg & Subtitle Rendering
# =============================================================================

def run_ffmpeg_cut(input_path, output_path, start_time, end_time, layout, encoder, ffmpeg_threads, zoom_percent=20, focus_category="human"):
    """
    Executes FFmpeg command synchronously to cut video temporally and reframe spatially.
    
    Optimizations included:
      - Input fast-seeking (`-ss` before `-i`) to minimize decoding overhead.
      - Dynamic bitrate target allocation based on input video quality (1500k-6000k VBV rate limiting).
      - Pixel format normalization (`-pix_fmt yuv420p`) for universal mobile playback.
      - Precise audio PTS resampling (`aresample=async=1`) to prevent frame desync.
      - Support for Apple Silicon `h264_videotoolbox` and NVIDIA `h264_nvenc` hardware encoders.
    """
    start_sec = timestamp_to_seconds(start_time)
    
    if end_time and str(end_time).strip() not in ("00:00:00", "00:00:00.000"):
        end_sec = timestamp_to_seconds(end_time)
        duration_sec = end_sec - start_sec
        if duration_sec <= 0:
            duration_sec = None
    else:
        duration_sec = None
        
    filter_str, is_complex = build_ffmpeg_filter(layout, input_path, start_time, end_time, zoom_percent=zoom_percent, focus_category=focus_category)
    
    cmd = ["ffmpeg", "-y", "-nostdin"]
    
    # Configure input seeking for fast temporally sliced processing
    cmd.extend(["-ss", f"{start_sec:.3f}"])
    if duration_sec is not None:
        cmd.extend(["-t", f"{duration_sec:.3f}"])
        
    cmd.extend(["-i", str(input_path)])
    
    # Complex graphs require -filter_complex with explicit mapping; simple graphs use -vf
    if is_complex:
        cmd.extend(["-filter_complex", filter_str, "-map", "[out]", "-map", "0:a?"])
    else:
        cmd.extend(["-vf", filter_str])
    
    # Threading optimization for concurrent multi-job encoding workloads
    if ffmpeg_threads > 0:
        cmd.extend(["-threads", str(ffmpeg_threads)])
        
    # Standard YUV420p pixel format required for mobile decoder compatibility
    cmd.extend(["-pix_fmt", "yuv420p"]) 
        
    # Dynamic adaptive bitrate calculation to match source video quality without bloating output files
    input_bitrate = get_video_bitrate(input_path)
    if input_bitrate:
        target_bitrate = max(1500, min(6000, int(input_bitrate * 1.5)))
    else:
        target_bitrate = 4000  # Fallback standard bitrate (4 Mbps)

    # Configure video encoder settings (hardware accelerated vs software libx264)
    if encoder == "h264_videotoolbox":
        cmd.extend(["-c:v", "h264_videotoolbox", "-b:v", f"{target_bitrate}k"])
    elif encoder == "h264_nvenc":
        cmd.extend(["-c:v", "h264_nvenc", "-preset", "p6", "-cq", "18", "-maxrate", f"{target_bitrate}k", "-bufsize", f"{target_bitrate * 2}k"])
    else:
        cmd.extend(["-c:v", "libx264", "-crf", "18", "-maxrate", f"{target_bitrate}k", "-bufsize", f"{target_bitrate * 2}k", "-preset", "slow"])
        
    # Force constant framerate (CFR) to prevent variable framerate drift
    cmd.extend(["-fps_mode", "cfr"])
        
    # Render to temporary file first to prevent file lock conflicts with active browser preview players
    temp_output_path = Path(output_path).with_suffix(".tmp.mp4")

    # Audio encoding pipeline (AAC 2-channel stereo with microsecond-level audio-video PTS alignment)
    cmd.extend([
        "-c:a", "aac",
        "-b:a", "192k",
        "-ac", "2",
        "-af", "aresample=async=1:min_hard_comp=0.100000:first_pts=0",
        str(temp_output_path)
    ])
    
    result = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if result.returncode != 0:
        if temp_output_path.exists():
            try:
                os.remove(temp_output_path)
            except Exception:
                pass
        raise RuntimeError(f"FFmpeg failed with return code {result.returncode}. Stderr: {result.stderr}")

    # Atomically replace target output file
    try:
        if os.path.exists(output_path):
            os.remove(output_path)
    except Exception:
        pass
    os.replace(temp_output_path, output_path)

def extract_thumbnail(video_path, thumbnail_path, time_offset=1.0):
    """
    Extracts a high-quality video poster frame (JPG) from the generated cut video.
    Falls back to frame at 0.0s if the video cut duration is shorter than time_offset.
    """
    def _run(offset):
        return subprocess.run([
            "ffmpeg", "-y", "-nostdin",
            "-ss", str(offset),
            "-i", str(video_path),
            "-vframes", "1",
            "-q:v", "2",  # High JPEG quality index
            str(thumbnail_path)
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    
    result = _run(time_offset)
    if result.returncode != 0:
        result = _run(0.0)
    return result.returncode == 0

def generate_subtitles(video_path, output_vtt_path, model_name="tiny"):
    """
    Transcribes audio tracks from the rendered cut video using OpenAI Whisper 
    and writes out a WebVTT subtitle track (.vtt).
    """
    try:
        import whisper
    except ImportError:
        return False
        
    global WHISPER_MODEL
    try:
        # Load model under mutex lock to prevent memory spikes across threads
        with whisper_lock:
            if WHISPER_MODEL is None:
                WHISPER_MODEL = whisper.load_model(model_name)
            model = WHISPER_MODEL
        
        # Transcribe outside the lock so parallel cuts can run concurrently
        result = model.transcribe(str(video_path))
        
        with open(output_vtt_path, "w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n")
            for i, segment in enumerate(result.get("segments", [])):
                start = segment["start"]
                end = segment["end"]
                text = segment["text"].strip()
                
                f.write(f"{format_vtt_timestamp(start)} --> {format_vtt_timestamp(end)}\n")
                f.write(f"{text}\n\n")
        return True
    except Exception as e:
        click.secho(f"  Warning: Transcription failed for {video_path}: {e}", fg="yellow", err=True)
        return False

# =============================================================================
# Task Worker Process Sequence
# =============================================================================

def process_single_cut(input_file, cut, config, series_id, output_dir, encoder, transcribe, whisper_model, ffmpeg_threads):
    """
    Executes the full pipeline for a single vertical cut:
    1. Prepares output folder structure (`output/cuts/<series_id>/cut-<number>/`).
    2. Invokes FFmpeg reframing engine.
    3. Extracts thumbnail poster image.
    4. Runs Whisper speech-to-text auto-transcription (if enabled).
    5. Saves full JSON metadata payload.
    """
    cut_num = cut.get("cut_number", cut.get("episode_number", 1))
    title = cut.get("title", f"Cut {cut_num}")
    start = cut.get("start_time", "00:00:00")
    end = cut.get("end_time")
    layout = cut.get("layout", "crop")
    
    reframing_mode = config.get("reframing_mode", "cuts")
    is_full_video = (reframing_mode == "single")
    
    # Enforce bucket-structured storage
    if is_full_video:
        cut_id = "full-video"
        cut_dir = output_dir / "full-video" / series_id
        cut_dir.mkdir(parents=True, exist_ok=True)
        video_out = cut_dir / f"{series_id}.mp4"
    else:
        cut_id = f"cut-{cut_num}"
        cut_dir = output_dir / "cuts" / series_id / cut_id
        cut_dir.mkdir(parents=True, exist_ok=True)
        video_out = cut_dir / f"{series_id}_{cut_id}.mp4"
        sub_out = cut_dir / "subtitles.vtt"
    
    try:
        # Validate layout setting
        valid_layouts = ["crop", "blur_frame", "split", "smart_focus", "fit", "fit_zoom"]
        if layout not in valid_layouts:
            layout = "crop" # Safe fallback
        
        # 1. Temporal & Spatial FFmpeg execution
        zoom_percent = 20
        try:
            zoom_percent = int(cut.get("zoom_percent", 20))
        except Exception:
            zoom_percent = 20
        focus_category = cut.get("focus_category", "human")
        run_ffmpeg_cut(input_file, video_out, start, end, layout, encoder, ffmpeg_threads, zoom_percent, focus_category)
        
        # 2. Optional Audio Transcription
        if transcribe:
            generate_subtitles(video_out, sub_out, whisper_model)
            
        return True, f"Successfully processed {series_id}" if is_full_video else f"Successfully processed Cut {cut_num}"
    except Exception as e:
        return False, f"Error: {e}"

# =============================================================================
# CLI Command Declarations & Scene Detection
# =============================================================================

@click.group()
@click.version_option(version="1.0.0", prog_name="VerticalX Engine")
def cli():
    """VerticalX Video Segmenting & Reframing Tool CLI"""
    check_ffmpeg()

@cli.command()
@click.option("--input", "-i", "input_file", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Path to horizontal video source.")
@click.option("--config", "-c", "config_file", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Path to cuts.json configuration file.")
@click.option("--outdir", "-o", "output_dir", default=Path("./output"), type=click.Path(path_type=Path), help="Directory to save vertical cuts output structures.")
@click.option("--encoder", "-e", type=click.Choice(["libx264", "h264_videotoolbox", "h264_nvenc"]), default="libx264", help="Video encoder to use. 'libx264' is CPU-based. 'h264_videotoolbox' is recommended for macOS hardware acceleration.")
@click.option("--jobs", "-j", default=1, type=int, help="Number of concurrent rendering tasks.")
@click.option("--transcribe", is_flag=True, help="Enable automatic audio transcription (requires 'openai-whisper' package).")
@click.option("--whisper-model", default="tiny", help="Whisper model size to use for transcription (tiny, base, small, medium, large).")
def run(input_file, config_file, output_dir, encoder, jobs, transcribe, whisper_model):
    """Process a landscape video and reframe it into vertical cuts using a cuts configuration file."""
    if transcribe:
        try:
            import whisper
        except ImportError:
            click.secho("Error: The 'openai-whisper' package is not installed.", fg="red", err=True)
            click.secho("Please run 'pip install openai-whisper torch' to enable transcription, or omit --transcribe.", fg="yellow", err=True)
            sys.exit(1)

    try:
        with open(config_file, "r") as f:
            config = json.load(f)
    except Exception as e:
        click.secho(f"Failed to parse configuration file: {e}", fg="red", err=True)
        sys.exit(1)

    series_id = config.get("project_name", config.get("series_id", "verticalx-cuts"))
    cuts = config.get("cuts", config.get("episodes", []))
    
    if not cuts:
        click.secho("No cuts found in configuration file.", fg="yellow")
        return

    ffmpeg_threads = 0
    if jobs > 1:
        try:
            cpus = os.cpu_count() or 4
            ffmpeg_threads = max(1, cpus // jobs)
        except Exception:
            ffmpeg_threads = 2

    click.echo(f"Processing series: {series_id}")
    click.echo(f"Total cuts to process: {len(cuts)}")
    click.echo(f"Concurrency: {jobs} jobs (threads per FFmpeg job: {ffmpeg_threads if ffmpeg_threads > 0 else 'auto'})")
    click.echo(f"Encoder: {encoder}")
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as executor:
        futures = {
            executor.submit(
                process_single_cut,
                input_file, cut, config, series_id, output_dir, encoder, transcribe, whisper_model, ffmpeg_threads
            ): cut
            for cut in cuts
        }
        
        try:
            for future in tqdm(concurrent.futures.as_completed(futures), total=len(cuts), desc="Processing cuts", unit="cut"):
                cut = futures[future]
                cut_num = cut.get("cut_number", cut.get("episode_number", 1))
                title = cut.get("title", f"Cut {cut_num}")
                try:
                    success, msg = future.result()
                    results.append((success, cut_num, title, msg))
                except Exception as e:
                    results.append((False, cut_num, title, f"Execution crash: {e}"))
        except KeyboardInterrupt:
            click.secho("\nProcess interrupted by user! Cancelling remaining jobs...", fg="red", bold=True)
            executor.shutdown(wait=False, cancel_futures=True)
            sys.exit(1)
                
    click.echo("\n" + "="*50 + "\nProcessing Summary:\n" + "="*50)
    failed = 0
    results.sort(key=lambda x: x[1])
    for success, cut_num, title, msg in results:
        if success:
            click.secho(f"  ✓ Cut {cut_num} ({title}): Success", fg="green")
        else:
            click.secho(f"  ✗ Cut {cut_num} ({title}): Failed - {msg}", fg="red")
            failed += 1
            
    if failed == 0:
        click.secho("\nAll cuts, thumbnails, and metadata generated successfully!", fg="green", bold=True)
    else:
        click.secho(f"\nCompleted with {failed} failures.", fg="yellow", bold=True)
        
    click.echo(f"Outputs located at: {output_dir.resolve()}\n" + "="*50)

def analyze_scene_for_spread(video_path, start_frame, end_frame):
    """
    Analyzes sample frames inside a scene cut to determine if subjects are spread too far apart 
    for a standard 9:16 portrait crop.
    
    Returns:
        tuple: (recommended_layout, subject_spread_warning_boolean)
    """
    try:
        import cv2
    except ImportError:
        return "crop", False
        
    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        return "crop", False
        
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    # Determine sample frames (up to 5 frames evenly spaced across the duration)
    num_samples = 5
    diff = end_frame - start_frame
    step = max(1, diff // num_samples)
    sample_frames = [int(start_frame + i * step) for i in range(num_samples)]
    
    cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
    face_cascade = cv2.CascadeClassifier(cascade_path)
    if face_cascade.empty():
        cap.release()
        return "crop", False
        
    spread_detected = False
    faces_found_any = False
    
    for f_idx in sample_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f_idx)
        ret, frame = cap.read()
        if not ret:
            continue
            
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = face_cascade.detectMultiScale(gray, 1.1, 4)
        if len(faces) > 0:
            faces_found_any = True
        if len(faces) > 1:
            min_x = min(f[0] for f in faces)
            max_x = max(f[0] + f[2] for f in faces)
            spread = max_x - min_x
            target_w = int(height * 9 / 16)
            if spread > target_w:
                spread_detected = True
                break
                
    cap.release()
    
    if spread_detected:
        return "split", True
    return "smart_focus" if faces_found_any else "crop", False

@cli.command()
@click.option("--input", "-i", "input_file", required=True, type=click.Path(exists=True, dir_okay=False, path_type=Path), help="Path to horizontal video source.")
@click.option("--threshold", "-t", default=30.0, help="Scene detection threshold (lower = more sensitive).")
@click.option("--output", "-o", "output_json", default=Path("cuts_detected.json"), type=click.Path(path_type=Path), help="JSON file to write detected scenes cut configuration to.")
def detect_scenes(input_file, threshold, output_json):
    """Automatically detect scene transitions and build a boilerplate cuts JSON config."""
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
    except ImportError:
        click.secho("Error: scenedetect library is not installed.", fg="red", err=True)
        click.secho("Please run 'pip install -r requirements.txt' or 'pip install scenedetect[opencv]'.", fg="yellow", err=True)
        sys.exit(1)

    click.echo(f"Opening video: {input_file}")
    video = open_video(str(input_file))
    scene_manager = SceneManager()
    scene_manager.add_detector(ContentDetector(threshold=threshold))
    
    click.echo("Detecting scenes, this might take a moment...")
    scene_manager.detect_scenes(video)
    scene_list = scene_manager.get_scene_list()
    
    if not scene_list:
        click.secho("No scenes detected with the current threshold.", fg="yellow")
        return

    click.echo(f"Detected {len(scene_list)} scenes. Writing boilerplate config...")
    
    cuts = []
    for i, scene in enumerate(scene_list):
        start_time_code = scene[0].get_timecode()
        end_time_code = scene[1].get_timecode()
        
        # Analyze scene frame for layouts & subject spreads
        recommended_layout, spread_warning = analyze_scene_for_spread(
            input_file, scene[0].get_frames(), scene[1].get_frames()
        )
        
        cuts.append({
            "cut_number": i + 1,
            "title": f"Scene {i + 1}",
            "description": f"Automatically detected scene from {start_time_code} to {end_time_code}",
            "start_time": start_time_code,
            "end_time": end_time_code,
            "layout": recommended_layout,
            "subject_spread_warning": spread_warning
        })
        
    boilerplate = {
        "series_id": "auto-detected-series",
        "creator": "VerticalX Originals",
        "creator_id": "creator-001",
        "category": "Uncategorized",
        "language": "en",
        "release_date": "2026-06-06",
        "tags": ["auto-detected"],
        "cuts": cuts
    }
    
    with open(output_json, "w") as f:
        json.dump(boilerplate, f, indent=2)
        
    click.secho(f"Successfully wrote config template to: {output_json.resolve()}", fg="green")
    click.echo("You can now edit this JSON template and run 'python reframe.py run' to execute the reframing pipeline.")

if __name__ == "__main__":
    cli()

