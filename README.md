<div align="center">

<p align="center">
  <img src="assets/VERTICALX-intro.png" alt="VerticalX Hero Intro Banner" width="100%" />
</p>

[![Version](https://img.shields.io/badge/version-v1.0.0-e60026?labelColor=121218)](https://github.com/vinaykolupula/VerticalX)
[![License: MIT](https://img.shields.io/badge/License-MIT-2a2a35?labelColor=121218)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/Python-3.9+-e60026?labelColor=121218)](https://www.python.org/downloads/)
[![FFmpeg](https://img.shields.io/badge/FFmpeg-Accelerated-2a2a35?labelColor=121218)](https://ffmpeg.org/)
[![OpenCV](https://img.shields.io/badge/OpenCV-Computer%20Vision-e60026?labelColor=121218)](https://opencv.org/)


<p align="center">
  <img src="assets/VERTICALX-upload-screen.png" alt="VerticalX Upload Screen Dashboard" width="100%" />
</p>

<p align="center">
  <img src="assets/VERTICALX-panel.png" alt="VerticalX Studio Control Panel" />
</p>

# <a href="https://verticalx.vinaykolupula.workers.dev/" style="color: #e60026;"><font color="#e60026">VERTICALX</font></a>

<h2 align="center">
  Transform landscape widescreen (16:9) videos into viral, mobile-first vertical (9:16) shorts and full-length videos in seconds.
  <br />
  <br />
</h2>



</div>

## 📖 Overview 

### **AI-Powered Open-Source Video Reframing & Cut Generation Engine**

**VerticalX** is an intelligent, open-source video reframing platform designed to eliminate the manual labor of pan-and-scan editing. Whether you are producing **TikToks**, **YouTube Shorts**, or **Instagram Reels**, VerticalX converts horizontal videos — including podcast episodes, webinars, interview shows, gaming streams, and vlogs — into high-engaging vertical content.

Powered by **computer vision focal tracking**, **hardware-accelerated FFmpeg streams**, **PySceneDetect camera split analysis**, and **OpenAI Whisper speech-to-text**, VerticalX delivers studio-quality vertical outputs directly from your browser or terminal.

<br />

<p align="center">
  <img src="assets/VERTICALX-workflow.png" alt="VerticalX System Workflow Pipeline" width="100%" />
</p>

---

## ✨ Key Features

### 🎯 1. Auto Tracking (AI Camera Assistant)
Automatically keeps key subjects centered in the 9:16 frame. Choose tracking algorithms optimized for:
* **Humans:** Haar-Cascade face detection & MobileNet-SSD person tracking (dominant speaker focus).
* **Animals:** MobileNet-SSD detection for pets and wildlife.
* **Vehicles:** Vehicle bounding box tracking.
* **Action Motion:** Dense Optical Flow magnitude tracking (tracks high-motion vectors).
* **Saliency Details:** Sobel edge gradient spatial analysis.

<br />

<p align="center">
  <img src="assets/VERTICALX-tracking.png" alt="VerticalX AI Auto Tracking" width="100%" />
</p>

<br />

### 🎭 2. 5 Cinematic Visual Layout Options
* **Smart Focus:** AI tracks the active speaker or subject dynamically across the frame.
* **Blurred Background:** Fits the full widescreen video centered over a rich, Gaussian-blurred background.
* **Center Crop:** Classic centered 9:16 vertical crop.
* **Fit Frame:** Letterboxed presentation centered on a clean black canvas.
* **Dual Stack (Split Screen):** Vertically stacks top and bottom views for multi-speaker podcasts or dual-camera cuts.

<br />

<p align="center">
  <img src="assets/VERTICALX-crop-patterns.png" alt="VerticalX Crop & Spatial Layout Patterns" width="100%" />
</p>

<br />

### 🎬 3. Full Video Reframing (Full-Length Conversion)
Convert entire horizontal videos into vertical 9:16 portrait videos without cutting them into clips. Perfect for full podcast episodes, webinars, and long-form content.

<br />

<p align="center">
  <img src="assets/VERTICALX-timeline-ui.png" alt="VerticalX Timeline UI" width="65%" />
</p>

<br />

### ✂️ 4. Multi-Cut Timeline (Shorts & Highlights)
Slice long-form videos into multiple vertical short clips designed for social platforms. Set custom timestamps or let AI automatically detect camera scene transitions for you.

<br />

### 🏷️ 5. AI-Generated Captions & Subtitles
Integrates **OpenAI Whisper** speech-to-text engine to automatically generate frame-accurate WebVTT subtitle overlays to maximize viewer retention.

<br />

### ⚡ 6. Auto-Hardware Acceleration & Clean Exports
* **Hardware Acceleration:** Auto-probes Apple Silicon VideoToolbox (`h264_videotoolbox`) and NVIDIA GPU (`h264_nvenc`) for up to **10x faster renders**.
* **Clean Single-File Output:** Saves exclusively the final MP4 video file under namespaced project directories with zero clutter.

<br />

<p align="center">
  <img src="assets/VERTICALX-capabilities.png" alt="VerticalX Capabilities Showcase" width="100%" />
</p>

<br />

---

## 💻 Browser-Based Web Studio Interface

VerticalX includes a sleek, local Web Studio interface running in your browser:

* **Drag-and-Drop Video Upload:** Instant playback and source video preview.
* **Dual Reframing Mode Tabs:** Seamlessly toggle between **FULL VIDEO** and **TIMELINE CUTS** reframing workflows.
* **Interactive Controls:** Select layout styles, focus target categories, and zoom percentages interactively.
* **One-Click MP4 Downloads:** Preview rendered vertical videos in the gallery and download exports instantly.

<br />

<p align="center">
  <img src="assets/VERTICALX-upload-screen.png" alt="VerticalX Upload Screen Dashboard" width="100%" />
</p>

<br />

<p align="center">
  <img src="assets/VERTICALX-panel.png" alt="VerticalX Timeline UI Editor"/>
</p>

---

## 🛠️ Technology Stack

| Layer | Technologies & Libraries |
| :--- | :--- |
| **Frontend UI** | HTML5, Vanilla JavaScript, CSS3 (Dark Obsidian Design System) |
| **Backend Web Server** | Python 3, Flask, Werkzeug WSGI |
| **Computer Vision & Tracking** | OpenCV (`cv2`), Haar Cascades, MobileNet-SSD, Dense Optical Flow |
| **Scene Detection** | `PySceneDetect` (Content Detector) |
| **Speech-to-Text Subtitles** | `openai-whisper`, PyTorch |
| **Video Processing Engine** | Native FFmpeg, Apple `h264_videotoolbox`, NVIDIA `h264_nvenc`, `libx264` |

---

## 🛠️ Prerequisites

VerticalX compiles reframing workflows natively to system binaries for maximum performance. Ensure **FFmpeg** is installed:

### macOS (via Homebrew)
```bash
brew install ffmpeg
```

### Linux (Ubuntu/Debian)
```bash
sudo apt update && sudo apt install ffmpeg
```

### Windows (via Chocolatey or Scoop)
```cmd
choco install ffmpeg
```

---

## 🚀 Quick Start & Installation

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/vinaykolupula/VerticalX.git
   cd VerticalX
   ```

2. **Install Python Dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **(Optional) Enable AI Speech-to-Text Subtitles:**
   ```bash
   pip install openai-whisper torch
   ```

4. **Launch the Web Studio Dashboard:**
   ```bash
   python web_ui/app.py
   ```
   Open **[http://localhost:5001](http://localhost:5001)** in your browser!

---

## ⚙️ Command-Line Interface (CLI)

Batch process vertical cut jobs directly from the terminal using JSON configuration files:

```bash
python reframe.py run -i source_video.mp4 -c cuts_sample.json -o ./output [OPTIONS]
```

### CLI Options Reference

| Option | Flag | Description | Default |
| :--- | :--- | :--- | :--- |
| **Input File** | `-i, --input` | Path to the widescreen source video file. | *Required* |
| **Config JSON** | `-c, --config` | Path to JSON cuts configuration file. | *Required* |
| **Output Directory**| `-o, --outdir` | Directory where rendered vertical videos are saved. | `./output` |
| **Encoder** | `-e, --encoder` | Video encoder (`libx264`, `h264_videotoolbox`, `h264_nvenc`). | `libx264` |
| **Jobs / Threads** | `-j, --jobs` | Maximum parallel rendering worker tasks. | `4` |
| **Auto-Subtitles** | `--transcribe` | Enables OpenAI Whisper speech-to-text subtitle generation. | `False` |

---

## 🎬 Auto-Detect Camera Cuts

Scan visual camera changes to automatically output a boilerplate JSON timeline configuration:

```bash
python reframe.py detect-scenes -i source_video.mp4 -t 30.0 -o cuts_detected.json
```

---

## 🎨 Supported Layout Patterns Matrix

| Layout Mode | Visual Style | Edge Cropping | Ideal Use Case |
| :--- | :--- | :--- | :--- |
| **`smart_focus`** | AI tracks target subjects dynamically. | Dynamic | Speakers, Vlogs, Action Shots |
| **`blur_frame`** | Full 16:9 video centered over blurred backdrop. | **0% (Full Video Visible)** | Widescreen Gameplay, Presentations |
| **`crop`** | Centered vertical 9:16 viewport crop. | 44% (Left/Right Edges) | Centered Solo Speakers |
| **`fit`** | Full 16:9 video centered on black background. | **0% (Full Video Visible)** | Documentaries, Trailers |
| **`fit_zoom`** | Full 16:9 video enlarged by custom zoom %. | Custom Zoom Margin | Cinematic Zoom Framing |
| **`split`** | Crops left & right halves into top & bottom split screen. | Dual Stack Split | Podcasts, 2-Person Interviews |

---

## 📁 Output Directory Matrix

| Reframing Mode | Destination Directory | Export Filename | File Contents |
| :--- | :--- | :--- | :--- |
| **FULL VIDEO** | `./output/full-video/<project_name>/` | `<project_name>.mp4` | Exclusively 1 MP4 video file |
| **TIMELINE CUTS** | `./output/cuts/<project_name>/cut-X/` | `<project_name>_cut-X.mp4` | Exclusively 1 MP4 video file per cut |

---

## 📜 Technical Architecture & Deep Dive

For an in-depth breakdown of stream-processing graph pipelines, computer vision focal tracking math, FFmpeg filter complex equations, and concurrency locks, refer to [architecture.md](architecture.md).

---

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request or open an Issue for bug reports or feature requests.

1. Fork the Project
2. Create your Feature Branch (`git checkout -b feature/AmazingFeature`)
3. Commit your Changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the Branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

---

## ⚖️ License

Distributed under the **MIT License**. See [`LICENSE`](LICENSE) for more details.

---

<div align="center">

**[⭐ Star VerticalX on GitHub](https://github.com/vinaykolupula/VerticalX)** if you find it useful!

</div>
