"""
===============================================================================
 VerticalX Web Studio - Flask Application Server
===============================================================================
 Welcome to the VerticalX Web Studio Backend! 🌐

 This Flask web server powers the graphical browser editor interface:
 1. File Uploads: Accepts landscape video files (MP4/MOV) and stores them in uploads/.
 2. Asynchronous Job Runner: Spawns background worker threads executing reframe.py CLI jobs.
 3. Status Polling API: Allows frontend JS to query job progress, logs, and rendered cut URLs.
 4. Scene Detection API: Uses PySceneDetect to automatically segment uploaded videos into cuts.
 5. Layout Advisor API: Performs real-time multi-subject spread analysis to warn users if subjects
    are spread too far apart for standard portrait crops.

 Open-source developers can easily extend these REST API routes or add custom endpoints!
===============================================================================
"""

from flask import Flask, request, jsonify, render_template, send_from_directory
from werkzeug.utils import secure_filename
import os
import sys
import json
import subprocess
import threading
import uuid
import shutil

import time

app = Flask(__name__)

# Global in-memory dictionary tracking background job statuses and logs
jobs = {}

# System paths setup
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(BASE_DIR)
OUTPUT_DIR = os.path.join(BASE_DIR, "output")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

def purge_previous_uploads(exclude_filename=None):
    """
    Strict Upload Housekeeping: Purges all previous video files in uploads/ directory 
    whenever a new video is uploaded or server starts, keeping disk space minimal.
    Preserves .gitkeep and dotfiles.
    """
    try:
        if not os.path.exists(UPLOAD_DIR):
            return
        
        for item in os.listdir(UPLOAD_DIR):
            if item.startswith(".") or item == ".gitkeep":
                continue  # Never delete .gitkeep or hidden files
            
            if exclude_filename and item == exclude_filename:
                continue
            
            filepath = os.path.join(UPLOAD_DIR, item)
            if os.path.isfile(filepath):
                try:
                    os.remove(filepath)
                except Exception as e:
                    print(f"[Upload Purge] Could not remove {filepath}: {e}")
    except Exception as e:
        print(f"[Upload Purge] Error: {e}")

# Run initial upload purge on server startup to clean up leftover session files
purge_previous_uploads()

# =============================================================================
# Frontend Web Dashboard & File Serving Routes
# =============================================================================

@app.route("/")
def index():
    """Renders the main single-page web studio workspace (index.html)."""
    return render_template("index.html")

@app.route("/media/<path:filename>")
def serve_media(filename):
    """
    Serves static media files (uploaded source videos, processed vertical MP4 cuts, 
    and JPEG thumbnails) directly from the project directory.
    """
    return send_from_directory(BASE_DIR, filename)

@app.route("/api/upload", methods=["POST"])
def upload_video():
    """
    HTTP POST Endpoint: Upload Source Video File
    
    Accepts multipart/form-data video upload. Purges all previous uploaded files 
    from uploads/ first to prevent storage growth, saves new file, and returns path.
    """
    if "video" not in request.files:
        return jsonify({"error": "No video file provided"}), 400
    file = request.files["video"]
    if file.filename == "":
        return jsonify({"error": "No selected file"}), 400
    
    # Purge all previous uploaded videos from uploads/ folder
    purge_previous_uploads()
    
    filename = secure_filename(file.filename)
    # Prefix filename with unique short UUID to prevent file overwrite collisions
    filename = f"{uuid.uuid4().hex[:8]}_{filename}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    file.save(filepath)
    
    # Return relative path for frontend timeline and backend engine consumption
    return jsonify({"video_path": os.path.join("uploads", filename)})

# =============================================================================
# Background Job Execution Worker
# =============================================================================

def run_reframe_job(job_id, config_path, input_video):
    """
    Background Thread Worker: Executes the reframe.py CLI engine process asynchronously.
    
    Tasks performed:
      1. Probes host hardware capabilities (Apple Silicon VideoToolbox / NVIDIA NVENC).
      2. Spawns reframe.py CLI job via subprocess.
      3. Captures stdout/stderr logs and updates in-memory jobs[job_id] status.
      4. Cleans up temporary web configuration files upon completion.
    """
    jobs[job_id]["status"] = "processing"
    
    # Auto-detect hardware encoder acceleration if supported on host machine
    encoder_flag = "libx264"
    try:
        import subprocess
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True, text=True, check=True
        )
        if "h264_videotoolbox" in result.stdout:
            encoder_flag = "h264_videotoolbox"
        elif "h264_nvenc" in result.stdout:
            encoder_flag = "h264_nvenc"
    except Exception:
        pass
    
    cmd = [
        sys.executable, "reframe.py", "run",  # Uses sys.executable to ensure exact Python environment
        "-i", input_video,
        "-c", config_path,
        "-o", "./output",
        "-e", encoder_flag,   # Hardware acceleration flag
        "-j", "4"             # Parallel concurrency job worker allocation
    ]
    
    try:
        # Run process inside BASE_DIR root
        process = subprocess.Popen(cmd, cwd=BASE_DIR, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        stdout, stderr = process.communicate()
        
        if process.returncode == 0:
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["log"] = stdout
        else:
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["log"] = stderr
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["log"] = str(e)
    finally:
        # Clean up temporary task configuration JSON file
        if os.path.exists(config_path):
            try:
                os.remove(config_path)
            except Exception:
                pass

# =============================================================================
# REST API Endpoints: Processing & Job Status
# =============================================================================

@app.route("/api/process", methods=["POST"])
def process_video():
    """
    HTTP POST Endpoint: Trigger Video Reframing Task
    
    Receives JSON cuts timeline configuration from frontend, writes a job-isolated 
    JSON file (web_cuts_[UUID].json) to prevent race conditions, and launches 
    the background worker thread.
    """
    data = request.json
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "queued", "log": ""}
    
    # Read project name and reframing mode provided by frontend config
    raw_proj = data.get("config", {}).get("project_name") or data.get("config", {}).get("series_id", "verticalx-shorts")
    project_name = "".join([c if c.isalnum() or c in ("-", "_") else "-" for c in str(raw_proj).strip()]).strip("-") or "verticalx-shorts"
    reframing_mode = data.get("config", {}).get("reframing_mode", "cuts")
    
    data["config"]["project_name"] = project_name
    data["config"]["series_id"] = project_name
    data["config"]["reframing_mode"] = reframing_mode
    
    jobs[job_id]["project_name"] = project_name
    jobs[job_id]["series_id"] = project_name
    jobs[job_id]["reframing_mode"] = reframing_mode

    # Write web config payload to temporary job-specific JSON file
    config_filename = f"web_cuts_{job_id}.json"
    config_path = os.path.join(BASE_DIR, config_filename)
    with open(config_path, "w") as f:
        json.dump(data["config"], f, indent=2)
    
    # Read dynamic input video path provided by frontend
    input_video = data.get("input_video")
    if not input_video:
        return jsonify({"error": "No input video provided"}), 400
    
    # Clear old output directory for this project_name to prevent stale output caching
    mode_folder = "full-video" if reframing_mode == "single" else "cuts"
    series_dir = os.path.join(OUTPUT_DIR, mode_folder, project_name)
    try:
        if os.path.exists(series_dir):
            shutil.rmtree(series_dir, ignore_errors=True)
    except Exception:
        pass
    
    # Spawn non-blocking background thread worker
    thread = threading.Thread(target=run_reframe_job, args=(job_id, config_path, input_video))
    thread.start()
    
    return jsonify({"job_id": job_id, "project_name": project_name, "reframing_mode": reframing_mode, "status": "queued"})

@app.route("/api/status/<job_id>")
def get_status(job_id):
    """
    HTTP GET Endpoint: Poll Job Execution Status
    
    Returns current status ('queued', 'processing', 'completed', 'failed'), terminal logs, 
    and rendered cut video & thumbnail URLs upon completion.
    """
    if job_id not in jobs:
        return jsonify({"error": "Job not found"}), 404
    
    # Scan output directory for completed cut videos & thumbnails when status is 'completed'
    results = []
    if jobs[job_id]["status"] == "completed":
        project_name = jobs[job_id].get("project_name", "verticalx-shorts")
        reframing_mode = jobs[job_id].get("reframing_mode", "cuts")
        
        if reframing_mode == "single":
            series_dir = os.path.join(OUTPUT_DIR, "full-video", project_name)
            if os.path.exists(series_dir):
                target_video = os.path.join(series_dir, f"{project_name}.mp4")
                if not os.path.exists(target_video):
                    target_video = os.path.join(series_dir, "video.mp4")
                
                if os.path.exists(target_video):
                    video_filename = os.path.basename(target_video)
                    export_filename = f"{project_name}.mp4"
                    results.append({
                        "cut": "full-video",
                        "project_name": project_name,
                        "export_filename": export_filename,
                        "video_url": f"/media/output/full-video/{project_name}/{video_filename}",
                        "thumbnail_url": ""
                    })
        else:
            series_dir = os.path.join(OUTPUT_DIR, "cuts", project_name)
            if os.path.exists(series_dir):
                for cut_folder in sorted(os.listdir(series_dir)):
                    cut_path = os.path.join(series_dir, cut_folder)
                    if os.path.isdir(cut_path):
                        target_video = os.path.join(cut_path, f"{project_name}_{cut_folder}.mp4")
                        if not os.path.exists(target_video):
                            target_video = os.path.join(cut_path, "video.mp4")
                        
                        if os.path.exists(target_video):
                            video_filename = os.path.basename(target_video)
                            export_filename = f"{project_name}_{cut_folder}.mp4"
                            results.append({
                                "cut": cut_folder,
                                "project_name": project_name,
                                "export_filename": export_filename,
                                "video_url": f"/media/output/cuts/{project_name}/{cut_folder}/{video_filename}",
                                "thumbnail_url": ""
                            })
                        
    return jsonify({
        "status": jobs[job_id]["status"],
        "project_name": jobs[job_id].get("project_name", "verticalx-shorts"),
        "reframing_mode": jobs[job_id].get("reframing_mode", "cuts"),
        "log": jobs[job_id]["log"],
        "results": results
    })

# =============================================================================
# REST API Endpoints: Scene Change Detection & Subject Spread Advisor
# =============================================================================

@app.route("/api/detect-scenes", methods=["POST"])
def detect_scenes_api():
    """
    HTTP POST Endpoint: Auto-Detect Scene Transitions
    
    Uses PySceneDetect to scan visual content camera cuts in the uploaded video, 
    evaluates layout recommendations per scene cut, and populates the frontend timeline.
    """
    data = request.json
    video_path = data.get("video_path")
    if not video_path:
        return jsonify({"error": "No video path provided"}), 400
        
    full_video_path = os.path.join(BASE_DIR, video_path)
    if not os.path.exists(full_video_path):
        return jsonify({"error": f"Video file not found at {video_path}"}), 404
        
    try:
        from scenedetect import ContentDetector, SceneManager, open_video
        from reframe import analyze_scene_for_spread
        
        video = open_video(full_video_path)
        scene_manager = SceneManager()
        scene_manager.add_detector(ContentDetector(threshold=30.0))
        scene_manager.detect_scenes(video)
        scene_list = scene_manager.get_scene_list()
        
        scenes = []
        if not scene_list:
            # Fallback: create single continuous scene cut covering entire video duration
            video.seek(video.duration.get_frames() - 1)
            end_tc = video.position.get_timecode()
            
            recommended_layout, spread_warning = analyze_scene_for_spread(
                full_video_path, 0, video.duration.get_frames()
            )
            
            scenes.append({
                "cut_number": 1,
                "title": "Whole Video Scene",
                "description": "Continuous single-shot video segment",
                "start_time": "00:00:00.000",
                "end_time": end_tc,
                "layout": recommended_layout,
                "subject_spread_warning": spread_warning
            })
        else:
            for i, scene in enumerate(scene_list):
                start_time_code = scene[0].get_timecode()
                end_time_code = scene[1].get_timecode()
                
                recommended_layout, spread_warning = analyze_scene_for_spread(
                    full_video_path, scene[0].get_frames(), scene[1].get_frames()
                )
                
                scenes.append({
                    "cut_number": i + 1,
                    "title": f"Scene {i + 1}",
                    "description": f"Auto-detected scene from {start_time_code} to {end_time_code}",
                    "start_time": start_time_code,
                    "end_time": end_time_code,
                    "layout": recommended_layout,
                    "subject_spread_warning": spread_warning
                })
            
        return jsonify({"scenes": scenes})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/check-spread", methods=["POST"])
def check_spread_api():
    """
    HTTP POST Endpoint: Subject Spread Advisor Check
    
    Inspects face locations in specified video timestamps and calculates if subjects are 
    too far apart for portrait framing, advising alternative layout options (Dual Stack, Blurred Background).
    """
    data = request.json
    video_path = data.get("video_path")
    start_time = data.get("start_time")
    end_time = data.get("end_time")
    if not video_path:
        return jsonify({"error": "No video path provided"}), 400
        
    full_video_path = os.path.join(BASE_DIR, video_path)
    if not os.path.exists(full_video_path):
        return jsonify({"error": "Video file not found"}), 404
        
    try:
        import cv2
        cap = cv2.VideoCapture(full_video_path)
        if not cap.isOpened():
            return jsonify({"error": "Could not open video"}), 500
            
        fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
        
        def parse_timestamp(ts):
            if not ts: return 0.0
            parts = ts.split(":")
            if len(parts) == 3:
                return float(parts[0])*3600 + float(parts[1])*60 + float(parts[2])
            elif len(parts) == 2:
                return float(parts[0])*60 + float(parts[1])
            else:
                return float(parts[0])
                
        start_sec = parse_timestamp(start_time)
        end_sec = parse_timestamp(end_time)
        
        start_frame = int(start_sec * fps)
        end_frame = int(end_sec * fps)
        
        from reframe import analyze_scene_for_spread
        _, spread_warning = analyze_scene_for_spread(full_video_path, start_frame, end_frame)
        cap.release()
        
        return jsonify({"subject_spread_warning": spread_warning})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Server entry point (runs local web editor server on port 5001)
if __name__ == "__main__":
    app.run(port=5001, debug=True)

