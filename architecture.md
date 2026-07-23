# VerticalX Framework: Technical Architecture & System Specs

---

# PART I: Framework Overview & Core Concepts

## 1. Executive Summary

**VerticalX** is an open-source AI video reframing and segmenting framework engineered to transform widescreen (16:9) landscape videos into professional, mobile-optimized portrait (9:16) content for platforms such as TikTok, Instagram Reels, and YouTube Shorts.

The framework eliminates the manual labor of pan-and-scan editing by integrating **computer vision focal tracking**, **dynamic spatial layout patterns**, **automated visual scene segmentation**, and **hardware-accelerated FFmpeg filter graphs**.

```mermaid
flowchart TD
    A["🎬 Widescreen 16:9 Input (MP4 / MOV)"]
    B["🤖 AI Tracker & CV Engine (Human / Motion / Scene)"]
    C["📱 Vertical 9:16 HD Output (1080x1920 MP4)"]
    
    A --> B --> C
```

---

## 2. Core Capabilities & Key Features

- **Dual Reframing Modes:**
  - **Full Video Reframing:** Converts an entire landscape video into a single vertical portrait video without splitting into clips. Exports directly to `./output/full-video/<project_name>/<project_name>.mp4`.
  - **Timeline Cuts Mode:** Slices a long-form video into multiple custom or auto-detected vertical short clips. Exports to `./output/cuts/<project_name>/cut-X/<project_name>_cut-X.mp4`.

- **5 Intelligent Spatial Layout Patterns:**
  - **Smart Focus (AI Tracker):** Tracks subjects dynamically (Faces/Body, Animals, Vehicles, Action Motion, and Static Detail) and centers the viewport.
  - **Center Crop:** Standard centered 9:16 crop.
  - **Blurred Background:** Dual-stream overlay with a 16:9 focused foreground over a Gaussian blurred backdrop.
  - **Fit Frame:** Letterboxed horizontal video on a 1080x1920 canvas.
  - **Dual Stack (Split Screen):** Vertically stacked split-screen cropping left and right frame halves into top/bottom halves.

- **AI Scene Auto-Detection & Subject Spread Advisor:**
  - Powered by `PySceneDetect` to automatically detect visual camera cuts.
  - Analyzes face coordinates across scene boundaries and alerts users if subjects are too far apart for single-person crops.

- **Hardware Acceleration Auto-Probing:**
  - Automatically probes for Apple Silicon `h264_videotoolbox` and NVIDIA `h264_nvenc` GPU encoders.

- **Clean Single-File Storage & Housekeeping:**
  - Clean output directories without metadata or thumbnail clutter.
  - Automatic upload directory purging (`purge_previous_uploads`) and atomic temporary rendering (`.tmp.mp4`) to eliminate browser file locks.

---

## 3. High-Level System Architecture

VerticalX is constructed around a decoupled, modular design consisting of two primary layers:

1. **Interactive Web Studio (`web_ui/`):**
   - Built with Python Flask (`app.py`), HTML5, and vanilla CSS (`style.css`).
   - Provides a dark obsidian studio dashboard (`#09090b` / `#121218` / `#e60026`) for drag-and-drop video uploads, live video previews, project namespacing, and results gallery downloads.

2. **Core Reframing Engine (`reframe.py`):**
   - A standalone CLI utility and processing library.
   - Executes computer vision tracking, FFmpeg filter complex compilation, audio microsecond PTS resampling, and background thread execution.

---

# PART II: Technical Specification & Engineering Deep-Dive

## 4. System Topology & Data Flow

```mermaid
flowchart TD
    A["Web Client / User Interface"] -->|1. Set Project Identifier & Mode| B["Flask Web Server (app.py)"]
    A -->|2. Upload Widescreen Video| B
    B -->|3. Purge Previous Uploads| C["uploads/ Directory"]
    B -->|4. Store Active Source Video| C
    
    subgraph Reframing Execution Modes
        D1["Full Video Reframing"] -->|Auto-detect Video Duration| E["JSON Payload Config"]
        D2["Multi-Cut Timeline"] -->|Custom Cuts / Auto-Scenes| E
    end

    B -->|5. Build JSON Payload| E
    B -->|6. Write Temporary Job Config| F["web_cuts_uuid.json"]
    B -->|7. Spawn Async Worker Thread| G["reframe.py Engine"]
    G -->|8. Read Source Video| C
    G -->|9. Run OpenCV / PySceneDetect| H["Computer Vision Algorithms"]
    G -->|10. Probe GPU Acceleration| I["VideoToolbox / NVENC / libx264"]
    G -->|11. Render Atomic Temp MP4| J["output_file.tmp.mp4"]
    J -->|12. Replace Target MP4 File| K["Clean Single MP4 Export"]
    B -->|13. Poll Status & Serve Gallery| A
```

---

## 5. Output Storage & Project Identifier Namespacing

VerticalX enforces strict Project Identifier namespacing and single-file output routing:

### Slug Sanitization Logic
The project name collected from the Web Studio is sanitized into a clean slug by converting text to lowercase, trimming whitespace, and replacing non-alphanumeric characters with `-`.

### Output Folder & File Matrix

| Mode | Destination Directory | Export Filename | File Contents |
| :--- | :--- | :--- | :--- |
| **FULL VIDEO** | `./output/full-video/<project_name>/` | `<project_name>.mp4` | Exclusively 1 MP4 video file |
| **TIMELINE CUTS** | `./output/cuts/<project_name>/cut-X/` | `<project_name>_cut-X.mp4` | Exclusively 1 MP4 video file per cut |

---

## 6. Reframing Mathematics & FFmpeg Graph Compiler

### Target Resolution & Resampling Constraints
- **Target Framing Resolution:** 1080 x 1920 (aspect ratio 9:16).
- **Lanczos Resampling:** All scaling operations utilize high-quality Lanczos filtering (`flags=lanczos`) to preserve edge sharpness.
- **Aspect Ratio Constraints:** Filter chains conclude with Sample Aspect Ratio constraints (`setsar=1`) to force 1:1 square pixels.
- **Audio Microsecond PTS Resampling:** Audio streams use input fast-seeking and microsecond resampling:
  ```bash
  -af aresample=async=1:min_hard_comp=0.100000:first_pts=0
  ```

---

## 7. Spatial Layout Patterns Compiler

The framework compiles layout instructions into native FFmpeg filter complex strings dynamically:

### A. Center Crop (`crop`)
Extracts a vertical 9:16 viewport centered horizontally on the source frame.
- **Crop Width Formula:** `W_crop = floor(H_source * (9 / 16))`
- **Crop Offset X Formula:** `X_offset = (W_source - W_crop) / 2`
- **FFmpeg Filter:**
  ```bash
  crop=trunc(ih*9/16/2)*2:ih:trunc((iw-trunc(ih*9/16/2)*2)/2/2)*2:0,scale=1080:1920:flags=lanczos,setsar=1
  ```

### B. Blurred Background (`blur_frame`)
Multi-stream filter graph (`-filter_complex`) splitting video into background and foreground:
1. **Background:** Scales to fill 1080 x 1920, crops viewport, and applies Gaussian blur (`boxblur=luma_radius=20:luma_power=1`).
2. **Foreground:** Scales landscape video to fit screen width (1080 x H_scaled).
3. **Overlay:** Centers foreground over blurred background.
- **FFmpeg Filter:**
  ```bash
  [0:v]scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920,boxblur=luma_radius=20:luma_power=1,setsar=1[bg];
  [0:v]scale=1080:-2:flags=lanczos,setsar=1[fg];
  [bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[out]
  ```

### C. Fit Frame with Black Canvas (`fit`)
Centers full widescreen video vertically on a black 1080 x 1920 canvas.
- **FFmpeg Filter:**
  ```bash
  scale=1080:-2:flags=lanczos,pad=1080:1920:0:(oh-ih)/2:black,setsar=1
  ```

### D. Fit & Zoom In (`fit_zoom`)
Enlarges widescreen video inside vertical frame by percentage Z (default 20%).
- **Zoom Factor Formula:** `F_zoom = 1.0 + (Z / 100)`
- **Scaled Width Formula:** `W_scaled = floor((1080 * F_zoom) / 2) * 2`
- **FFmpeg Filter:**
  ```bash
  scale=W_scaled:-2:flags=lanczos,crop=1080:ih:(iw-1080)/2:0,pad=1080:1920:0:(oh-ih)/2:black,setsar=1
  ```

### E. Dual Stack Split-Screen (`split`)
Crops left half and right half of widescreen frame, scales them to 1080 x 960, and stacks vertically (`vstack`).
- **FFmpeg Filter:**
  ```bash
  [0:v]crop=iw/2:ih:0:0,scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,setsar=1[top];
  [0:v]crop=iw/2:ih:iw/2:0,scale=1080:960:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:960,setsar=1[bottom];
  [top][bottom]vstack=inputs=2,setsar=1[out]
  ```

---

## 8. Smart Focus (AI Focal Tracking) Algorithm

The `smart_focus` engine analyzes video frames across segment timecodes to track focal targets.

```mermaid
flowchart TD
    A["Start: Cut Time Segment Window"] --> B["Initialize cv2.VideoCapture"]
    B --> C["Select Target Category: Human / Animal / Vehicle / Action / Saliency"]
    C --> D["Determine Sample Rate: 1 frame per second"]
    D --> E["Seek to Frame = start_sec * FPS"]
    E --> F["Extract Video Frame"]
    F -->|Frame Read Success| G["Compute Detection Bounding Box / Motion Vectors"]
    G --> H["Calculate Target Horizontal Center X"]
    H --> I["Advance Frame Pointer"]
    I --> F
    F -->|EOF or Window Complete| J["Release VideoCapture"]
    J --> K{"Were targets detected?"}
    K -->|No| L["Fallback: Absolute Horizontal Center"]
    K -->|Yes| M["Calculate Spatial Average Center mu_x"]
    M --> N["Crop X = mu_x - Target_Width / 2"]
    N --> O["Clamp Crop X to Video Width Bounds"]
    O --> P["Return Final Integer Pixel Offset"]
```

---

## 9. Concurrency, File Safety & Storage Housekeeping

1. **Job Isolation:** Server writes individual configuration files (`web_cuts_[UUID].json`) per request to eliminate thread race conditions.
2. **Atomic Temporary Output Rendering:** FFmpeg renders to `.tmp.mp4` first before executing `os.replace()`, preventing file lock conflicts with active browser HTTP preview players.
3. **Upload Storage Purge:** `purge_previous_uploads()` automatically deletes old video files in `uploads/` on app startup and during new file uploads, preserving `.gitkeep`.
4. **Whisper Mutex Lock:** OpenAI Whisper model initialization uses a global thread lock (`whisper_lock`) to prevent GPU/CPU Out-Of-Memory (OOM) crashes during concurrent jobs.

---

## 10. Advanced Automation Layers

### Dynamic Hardware Acceleration Probing
The backend probes host FFmpeg encoder support dynamically:
```bash
ffmpeg -hide_banner -encoders
```
- **Apple Silicon:** `-c:v h264_videotoolbox -b:v 8000k`
- **NVIDIA GPU:** `-c:v h264_nvenc -preset p6 -cq 18`
- **CPU Fallback:** `-c:v libx264 -crf 18 -preset slow`

### Multi-Subject Layout Advisor
Scans scene boundaries for multiple face coordinates and calculates subject spread: `Subject Spread = (X_max + W_max) - X_min`.
If `Subject Spread` exceeds `H_source * (9 / 16)`, flags warning suggesting `split`, `blur_frame`, or `fit` layout patterns.
