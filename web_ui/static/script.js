/**
 * ===============================================================================
 * VerticalX Web Studio - Interactive Frontend Controller (script.js)
 * ===============================================================================
 * Welcome to the VerticalX Web Studio Frontend module! 🎬
 * 
 * This script handles all client-side logic for the browser timeline editor:
 * 1. File Upload Handler: Sends video files via FormData to /api/upload.
 * 2. Dynamic Timeline State: Manages cut card DOM structures, ordering, and timing.
 * 3. Smart Layout Propagation: Automatically syncs default layout choices across cuts.
 * 4. Video Syncing & Previews: Seeks the source HTML5 video player to cut start/end timestamps.
 * 5. Real-Time Advisor: Calls /api/check-spread to display layout subject spread warnings.
 * 6. Auto Scene Detector: Queries /api/detect-scenes to populate auto-detected camera cuts.
 * 7. Job Dispatch & Polling: Posts jobs to /api/process and polls /api/status/<job_id>.
 * ===============================================================================
 */

// ===============================================================================
// Global State Variables
// ===============================================================================
let cuts = [];             // Array of active Cut Card integer IDs currently on the timeline
let cutCounter = 0;        // Incrementing counter ensuring unique DOM element IDs for cut cards
let uploadedVideoPath = null; // Server relative path to uploaded source video (e.g. 'uploads/video.mp4')
let currentProjectName = "verticalx-shorts"; // Active project identifier name collected from homepage
let activeReframingMode = "single"; // Active reframing mode: 'single' (Full Video) or 'cuts' (Multi-Cut Timeline)

// ===============================================================================
// Page Initialization & Event Binding
// ===============================================================================
document.addEventListener("DOMContentLoaded", () => {
    // Inject initial default Cut Card onto the timeline
    addCut("00:00:00", "00:00:10", "smart_focus");

    // File Upload Input Change Listener
    const fileInput = document.getElementById("videoUpload");
    if (fileInput) {
        fileInput.addEventListener("change", async (e) => {
            if (e.target.files.length > 0) {
                const file = e.target.files[0];
                document.getElementById("uploadStatus").innerText = "Uploading: " + file.name + "...";

                const formData = new FormData();
                formData.append("video", file);

                try {
                    const res = await fetch("/api/upload", {
                        method: "POST",
                        body: formData
                    });
                    const data = await res.json();
                    if (data.video_path) {
                        uploadedVideoPath = data.video_path;
                        document.getElementById("uploadStatus").innerText = "Successfully uploaded: " + file.name;

                        // Load and bind the uploaded video to the HTML5 video preview player
                        const videoPlayer = document.getElementById("sourceVideo");
                        videoPlayer.src = "/media/" + uploadedVideoPath;
                        videoPlayer.load();
                    } else {
                        document.getElementById("uploadStatus").innerText = "Error uploading file.";
                    }
                } catch (err) {
                    document.getElementById("uploadStatus").innerText = "Upload failed.";
                }
            }
        });
    }

    // Initialize single layout conditional fields visibility (shows Focus Target, hides Zoom %)
    toggleSingleLayoutFields();

    // Auto-populate single video end timecode when video metadata loads
    const videoPlayer = document.getElementById("sourceVideo");
    if (videoPlayer) {
        videoPlayer.addEventListener("loadedmetadata", () => {
            if (videoPlayer.duration && !isNaN(videoPlayer.duration)) {
                const singleEndInput = document.getElementById("singleEndTime");
                if (singleEndInput) {
                    singleEndInput.value = formatTimecode(videoPlayer.duration);
                }
            }
        });
    }
});

/**
 * Converts total seconds to standard timecode string (HH:MM:SS.mmm).
 */
function formatTimecode(seconds) {
    if (isNaN(seconds) || seconds <= 0) return "00:00:00.000";
    const hrs = Math.floor(seconds / 3600);
    const mins = Math.floor((seconds % 3600) / 60);
    const secs = Math.floor(seconds % 60);
    const ms = Math.floor((seconds % 1) * 1000);
    const pad = (n, width = 2) => String(n).padStart(width, '0');
    return `${pad(hrs)}:${pad(mins)}:${pad(secs)}.${pad(ms, 3)}`;
}

/**
 * Toggles Reframing Mode between 'single' (Full Video) and 'cuts' (Multi-Cut Timeline).
 */
function setReframingMode(mode) {
    activeReframingMode = mode;
    const tabSingle = document.getElementById("modeTabSingle");
    const tabCuts = document.getElementById("modeTabCuts");
    const panelSingle = document.getElementById("singleModePanel");
    const panelCuts = document.getElementById("cutsModePanel");

    if (mode === "single") {
        tabSingle.classList.add("active");
        tabCuts.classList.remove("active");
        panelSingle.classList.remove("hidden");
        panelSingle.classList.add("active");
        panelCuts.classList.remove("active");
        panelCuts.classList.add("hidden");
    } else {
        tabCuts.classList.add("active");
        tabSingle.classList.remove("active");
        panelCuts.classList.remove("hidden");
        panelCuts.classList.add("active");
        panelSingle.classList.remove("active");
        panelSingle.classList.add("hidden");
    }
}

/**
 * Toggles layout conditional fields for Single Mode (Focus Target vs Zoom %).
 */
function toggleSingleLayoutFields() {
    const layoutVal = document.getElementById("singleLayout").value;
    const focusField = document.getElementById("singleFocusField");
    const zoomField = document.getElementById("singleZoomField");

    if (layoutVal === "smart_focus") {
        focusField.classList.remove("hidden");
        zoomField.classList.add("hidden");
    } else if (layoutVal === "fit_zoom") {
        focusField.classList.add("hidden");
        zoomField.classList.remove("hidden");
    } else {
        focusField.classList.add("hidden");
        zoomField.classList.add("hidden");
    }
}

// ===============================================================================
// Screen Navigation Methods
// ===============================================================================

/**
 * Transitions view from Home upload screen to the interactive Timeline Editor workspace.
 */
function continueToEditor() {
    if (!uploadedVideoPath) {
        alert("Please upload a video file before continuing to the editor.");
        return;
    }

    // Read and sanitize project name collected from homepage input
    const projInput = document.getElementById("projectNameInput");
    const rawName = projInput ? projInput.value : "verticalx-shorts";
    currentProjectName = rawName.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '') || "verticalx-shorts";

    // Update active project tag badges in timeline editor headers
    const badgeSingle = document.getElementById("activeProjectBadgeSingle");
    const badgeCuts = document.getElementById("activeProjectBadgeCuts");
    if (badgeSingle) badgeSingle.innerText = `// PROJECT: ${currentProjectName}`;
    if (badgeCuts) badgeCuts.innerText = `// PROJECT: ${currentProjectName}`;

    // Sync single video mode Title input to active project name
    const singleTitleInput = document.getElementById("singleTitle");
    if (singleTitleInput) {
        singleTitleInput.value = currentProjectName;
    }

    document.getElementById("homeScreen").classList.remove("active");
    document.getElementById("homeScreen").classList.add("hidden");

    document.getElementById("editorScreen").classList.remove("hidden");
    document.getElementById("editorScreen").classList.add("active");

    document.getElementById("navHomeBtn").style.display = "inline-flex";
    document.getElementById("navProcessBtn").style.display = "inline-flex";
}

/**
 * Fully resets all studio state, timeline cuts, input fields, media players, 
 * and navigation buttons back to pristine initial state for a fresh upload.
 */
function resetStudioState() {
    // 1. Reset state variables
    uploadedVideoPath = null;
    cuts = [];
    cutCounter = 0;
    currentProjectName = "verticalx-shorts";
    activeReframingMode = "single";

    // 2. Clear DOM elements & file inputs
    const fileInput = document.getElementById("videoUpload");
    if (fileInput) fileInput.value = "";

    const uploadStatus = document.getElementById("uploadStatus");
    if (uploadStatus) uploadStatus.innerText = "Select a video file to start reframing";

    const videoPlayer = document.getElementById("sourceVideo");
    if (videoPlayer) {
        videoPlayer.pause();
        videoPlayer.removeAttribute("src");
        videoPlayer.load();
    }

    const projInput = document.getElementById("projectNameInput");
    if (projInput) projInput.value = "verticalx-shorts";

    // 3. Reset Single Mode Inputs
    const sTitle = document.getElementById("singleTitle");
    if (sTitle) sTitle.value = "verticalx-shorts";

    const sStart = document.getElementById("singleStartTime");
    if (sStart) sStart.value = "00:00:00.000";

    const sEnd = document.getElementById("singleEndTime");
    if (sEnd) sEnd.value = "00:00:00.000";

    const sLayout = document.getElementById("singleLayout");
    if (sLayout) sLayout.value = "smart_focus";

    const sFocus = document.getElementById("singleFocus");
    if (sFocus) sFocus.value = "human";

    // Re-initialize single layout fields visibility
    toggleSingleLayoutFields();

    // 4. Clear Timeline Cut Cards container and inject default initial cut
    const cutsContainer = document.getElementById("cuts-container");
    if (cutsContainer) cutsContainer.innerHTML = "";
    addCut("00:00:00", "00:00:10", "smart_focus");

    // 5. Reset header badges
    const badgeSingle = document.getElementById("activeProjectBadgeSingle");
    const badgeCuts = document.getElementById("activeProjectBadgeCuts");
    if (badgeSingle) badgeSingle.innerText = "// PROJECT: verticalx-shorts";
    if (badgeCuts) badgeCuts.innerText = "// PROJECT: verticalx-shorts";

    // 6. Reset Reframing Mode Tabs to Full Video ('single')
    setReframingMode("single");

    // 7. Hide all overlays
    const procOverlay = document.getElementById("processingOverlay");
    if (procOverlay) procOverlay.classList.add("hidden");

    const resModal = document.getElementById("resultsModal");
    if (resModal) resModal.classList.add("hidden");
}

/**
 * Returns user back to Home upload screen from Timeline Editor workspace after resetting all states.
 */
function goHome() {
    resetStudioState();

    document.getElementById("editorScreen").classList.remove("active");
    document.getElementById("editorScreen").classList.add("hidden");

    document.getElementById("homeScreen").classList.remove("hidden");
    document.getElementById("homeScreen").classList.add("active");

    document.getElementById("navHomeBtn").style.display = "none";
    document.getElementById("navProcessBtn").style.display = "none";
}

// ===============================================================================
// Timeline Utility Functions
// ===============================================================================

/**
 * Returns end time string of the last cut card on the timeline for seamless continuity.
 */
function getLastEndTime() {
    if (cuts.length === 0) return "00:00:00";
    const lastId = cuts[cuts.length - 1];
    return document.getElementById(`end-${lastId}`)?.value || "00:00:00";
}

/**
 * Dynamically creates and appends a new Cut Card card component to the timeline container.
 * 
 * Parameters:
 *   start (string): Start timecode (HH:MM:SS or MM:SS)
 *   end (string): End timecode (HH:MM:SS or MM:SS)
 *   layout (string): Selected layout mode (smart_focus, crop, blur_frame, fit, fit_zoom, split)
 *   title (string): Custom title for cut segment
 *   description (string): Brief summary of cut segment
 *   spreadWarning (boolean): Pre-flag subject spread warning
 */
function addCut(start = null, end = null, layout = null, title = null, description = null, spreadWarning = false) {
    cutCounter++;
    const cutId = cutCounter;

    // Default start = last cut's end time for seamless timeline continuity
    const inheritedStart = start !== null ? start : getLastEndTime();
    // Default end = inherited start + 10 seconds
    const inheritedEnd = end !== null ? end : addSecondsToTimestamp(inheritedStart, 10);
    // Inherit layout pattern from first cut if not explicitly set
    const defaultLayout = cuts.length > 0 ? document.getElementById(`layout-${cuts[0]}`).value : "smart_focus";
    const inheritedLayout = layout !== null ? layout : defaultLayout;
    // Inherit zoom percentage from first cut if not explicitly set
    const defaultZoom = (cuts.length > 0 && document.getElementById(`zoom-${cuts[0]}`))
        ? document.getElementById(`zoom-${cuts[0]}`).value
        : "20";
    // Inherit focus category from first cut if not explicitly set
    const defaultFocus = (cuts.length > 0 && document.getElementById(`focus-${cuts[0]}`))
        ? document.getElementById(`focus-${cuts[0]}`).value
        : "human";

    const inheritedTitle = title !== null ? title : `Cut ${cutId}`;
    const inheritedDesc = description !== null ? description : "";

    const cutHTML = `
        <div class="cut-item" id="cut-${cutId}">
            <div class="cut-header">
                <h3>Cut ${cutId}</h3>
                <div class="cut-actions">
                    <button class="btn btn-icon" title="Move Up" onclick="moveCut(${cutId}, -1)">↑</button>
                    <button class="btn btn-icon" title="Move Down" onclick="moveCut(${cutId}, 1)">↓</button>
                    <button class="btn btn-icon" title="Duplicate" onclick="duplicateCut(${cutId})">⧉</button>
                    <button class="btn btn-danger" onclick="removeCut(${cutId})">✕</button>
                </div>
            </div>
            <div class="input-field">
                <label>Title</label>
                <input type="text" id="title-${cutId}" value="${inheritedTitle}" placeholder="e.g. Center Crop Test">
            </div>
            <div class="input-field">
                <label>Description</label>
                <input type="text" id="desc-${cutId}" value="${inheritedDesc}" placeholder="Brief description of this segment">
            </div>
            <div class="input-group">
                <div class="input-field">
                    <label>Start</label>
                    <input type="text" id="start-${cutId}" value="${inheritedStart}" placeholder="HH:MM:SS" onchange="syncVideoToTime(this.value); checkLayoutAdvisor(${cutId});">
                </div>
                <div class="input-field">
                    <label>End</label>
                    <input type="text" id="end-${cutId}" value="${inheritedEnd}" placeholder="HH:MM:SS" onchange="syncVideoToTime(this.value); checkLayoutAdvisor(${cutId});">
                </div>
            </div>
            <div class="input-group" style="flex-wrap: wrap;">
                <div class="input-field">
                    <label>Layout Pattern</label>
                    <select id="layout-${cutId}" onchange="toggleLayoutFields(${cutId})">
                        <option value="smart_focus" ${inheritedLayout === 'smart_focus' ? 'selected' : ''}>Smart Focus (Face Tracking)</option>
                        <option value="crop" ${inheritedLayout === 'crop' ? 'selected' : ''}>9:16 Center Crop</option>
                        <option value="blur_frame" ${inheritedLayout === 'blur_frame' ? 'selected' : ''}>Blurred Background</option>
                        <option value="fit" ${inheritedLayout === 'fit' ? 'selected' : ''}>Fit (Black Background)</option>
                        <option value="fit_zoom" ${inheritedLayout === 'fit_zoom' ? 'selected' : ''}>Fit & Zoom In</option>
                        <option value="split" ${inheritedLayout === 'split' ? 'selected' : ''}>Dual Stack (Split Screen)</option>
                    </select>
                </div>
                <div class="input-field" id="zoom-field-${cutId}" style="flex: 0.4; display: ${inheritedLayout === 'fit_zoom' ? 'block' : 'none'};">
                    <label>Zoom %</label>
                    <input type="number" id="zoom-${cutId}" value="${defaultZoom}" min="0" max="100" placeholder="%">
                </div>
                <div class="input-field" id="focus-field-${cutId}" style="flex: 0.5; display: ${inheritedLayout === 'smart_focus' ? 'block' : 'none'};">
                    <label>Focus Target</label>
                    <select id="focus-${cutId}">
                        <option value="human" ${defaultFocus === 'human' ? 'selected' : ''}>Human (Faces/Body)</option>
                        <option value="animal" ${defaultFocus === 'animal' ? 'selected' : ''}>Animal (Pets/Wildlife)</option>
                        <option value="vehicle" ${defaultFocus === 'vehicle' ? 'selected' : ''}>Vehicle (Cars/Buses)</option>
                        <option value="action" ${defaultFocus === 'action' ? 'selected' : ''}>Action (Fast Motion)</option>
                        <option value="saliency" ${defaultFocus === 'saliency' ? 'selected' : ''}>Saliency (Static Detail)</option>
                    </select>
                </div>
                <div class="input-field warning-box" id="warning-field-${cutId}" style="flex: 1 1 100%; display: ${spreadWarning ? 'block' : 'none'}; color: #ff3b30; font-size: 0.85em; margin-top: 5px;">
                    ⚠️ Spread warning: subjects are far apart. We recommend "Dual Stack", "Blurred Background", or "Fit (Black Background)".
                </div>
            </div>
        </div>
    `;

    document.getElementById("cuts-container").insertAdjacentHTML("beforeend", cutHTML);
    cuts.push(cutId);

    // Setup listener to propagate first cut's layout to other cuts automatically
    const selectEl = document.getElementById(`layout-${cutId}`);
    selectEl.addEventListener("change", (e) => {
        if (cuts[0] === cutId) {
            const newVal = e.target.value;
            cuts.slice(1).forEach(otherId => {
                const otherSelect = document.getElementById(`layout-${otherId}`);
                if (otherSelect) {
                    otherSelect.value = newVal;
                    toggleLayoutFields(otherId);
                }
                // If propagating to fit_zoom, also sync zoom percentage input
                if (newVal === "fit_zoom") {
                    const firstZoom = document.getElementById(`zoom-${cutId}`);
                    const otherZoom = document.getElementById(`zoom-${otherId}`);
                    if (firstZoom && otherZoom) {
                        otherZoom.value = firstZoom.value;
                    }
                }
            });
        }
        toggleLayoutFields(cutId);
    });

    // Setup listener to propagate first cut's zoom percentage to other cuts automatically
    const zoomEl = document.getElementById(`zoom-${cutId}`);
    if (zoomEl) {
        zoomEl.addEventListener("input", (e) => {
            if (cuts[0] === cutId) {
                const newVal = e.target.value;
                cuts.slice(1).forEach(otherId => {
                    const otherZoom = document.getElementById(`zoom-${otherId}`);
                    if (otherZoom) {
                        otherZoom.value = newVal;
                    }
                });
            }
        });
    }

    // Setup listener to propagate first cut's focus target category to other cuts automatically
    const focusEl = document.getElementById(`focus-${cutId}`);
    if (focusEl) {
        focusEl.addEventListener("change", (e) => {
            if (cuts[0] === cutId) {
                const newVal = e.target.value;
                cuts.slice(1).forEach(otherId => {
                    const otherFocus = document.getElementById(`focus-${otherId}`);
                    if (otherFocus) {
                        otherFocus.value = newVal;
                    }
                });
            }
        });
    }

    // Run layout advisor check immediately on card initialization
    checkLayoutAdvisor(cutId);
}

/**
 * Removes specified Cut Card from timeline DOM and renumbers remaining cards.
 */
function removeCut(id) {
    document.getElementById(`cut-${id}`).remove();
    cuts = cuts.filter(c => c !== id);
    renumberCuts();
}

/**
 * Renumbers Cut Card header titles sequentially (Cut 1, Cut 2, etc.).
 */
function renumberCuts() {
    cuts.forEach((id, index) => {
        const header = document.querySelector(`#cut-${id} h3`);
        if (header) header.innerText = `Cut ${index + 1}`;
    });
}

/**
 * Moves Cut Card up (-1) or down (+1) in the timeline container DOM.
 */
function moveCut(id, direction) {
    const idx = cuts.indexOf(id);
    const newIdx = idx + direction;
    if (newIdx < 0 || newIdx >= cuts.length) return;

    const container = document.getElementById("cuts-container");
    const el = document.getElementById(`cut-${id}`);
    const sibling = document.getElementById(`cut-${cuts[newIdx]}`);

    if (direction === 1) {
        sibling.after(el);
    } else {
        sibling.before(el);
    }

    // Swap position in cuts state array
    [cuts[idx], cuts[newIdx]] = [cuts[newIdx], cuts[idx]];
    renumberCuts();
}

/**
 * Clones settings from an existing Cut Card into a new cut card right after it.
 */
function duplicateCut(id) {
    const start = document.getElementById(`start-${id}`).value;
    const end = document.getElementById(`end-${id}`).value;
    const layout = document.getElementById(`layout-${id}`).value;
    const zoomVal = document.getElementById(`zoom-${id}`) ? document.getElementById(`zoom-${id}`).value : "20";
    const focusVal = document.getElementById(`focus-${id}`) ? document.getElementById(`focus-${id}`).value : "human";
    addCut(end, addSecondsToTimestamp(end, 10), layout);

    // Copy zoom input and focus target to newly duplicated card
    const newId = cutCounter;
    const newZoomEl = document.getElementById(`zoom-${newId}`);
    if (newZoomEl) {
        newZoomEl.value = zoomVal;
    }
    const newFocusEl = document.getElementById(`focus-${newId}`);
    if (newFocusEl) {
        newFocusEl.value = focusVal;
    }
}

/**
 * Time Math Helper: Adds seconds offset to HH:MM:SS timecode string.
 */
function addSecondsToTimestamp(ts, seconds) {
    const parts = ts.split(":").map(Number);
    let totalSec = 0;
    if (parts.length === 3) totalSec = parts[0] * 3600 + parts[1] * 60 + parts[2];
    else if (parts.length === 2) totalSec = parts[0] * 60 + parts[1];
    else totalSec = parts[0];
    totalSec += seconds;
    const h = Math.floor(totalSec / 3600);
    const m = Math.floor((totalSec % 3600) / 60);
    const s = Math.floor(totalSec % 60);
    return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/**
 * Video Preview Helper: Seeks HTML5 video player to target timestamp on user edit.
 */
function syncVideoToTime(ts) {
    const video = document.getElementById("sourceVideo");
    if (!video || !ts) return;
    try {
        const parts = ts.split(":").map(Number);
        let secs = 0;
        if (parts.length === 3) secs = parts[0] * 3600 + parts[1] * 60 + parts[2];
        else if (parts.length === 2) secs = parts[0] * 60 + parts[1];
        else secs = parts[0];
        video.currentTime = secs;
    } catch (e) { }
}

// ===============================================================================
// API Communication: Submit Job & Poll Progress
// ===============================================================================

/**
 * Main Job Submission: Gathers series metadata & cut card configurations, 
 * builds JSON payload matching cuts.json schema, and sends POST request to /api/process.
 */
async function processVideo() {
    let cutsPayload = [];

    if (activeReframingMode === "single") {
        const sTitle = document.getElementById("singleTitle") ? document.getElementById("singleTitle").value : currentProjectName;
        const sStart = document.getElementById("singleStartTime") ? document.getElementById("singleStartTime").value : "00:00:00.000";
        const sEnd = document.getElementById("singleEndTime") ? document.getElementById("singleEndTime").value : "";
        const sLayout = document.getElementById("singleLayout") ? document.getElementById("singleLayout").value : "smart_focus";
        const sFocus = document.getElementById("singleFocus") ? document.getElementById("singleFocus").value : "human";
        const sZoom = document.getElementById("singleZoom") ? parseInt(document.getElementById("singleZoom").value, 10) : 20;

        cutsPayload = [{
            cut_number: 1,
            title: sTitle || currentProjectName,
            description: "Full Video Vertical Reframing Output",
            start_time: sStart || "00:00:00.000",
            end_time: sEnd || "",
            layout: sLayout,
            zoom_percent: isNaN(sZoom) ? 20 : sZoom,
            focus_category: sFocus
        }];
    } else {
        if (cuts.length === 0) {
            alert("Please add at least one cut.");
            return;
        }

        cutsPayload = cuts.map((id, index) => {
            const layoutVal = document.getElementById(`layout-${id}`).value;
            const zoomVal = document.getElementById(`zoom-${id}`) ? parseInt(document.getElementById(`zoom-${id}`).value, 10) : 20;
            const focusVal = document.getElementById(`focus-${id}`) ? document.getElementById(`focus-${id}`).value : "human";
            return {
                cut_number: index + 1,
                title: document.getElementById(`title-${id}`).value,
                description: document.getElementById(`desc-${id}`).value,
                start_time: document.getElementById(`start-${id}`).value,
                end_time: document.getElementById(`end-${id}`).value,
                layout: layoutVal,
                zoom_percent: isNaN(zoomVal) ? 20 : zoomVal,
                focus_category: focusVal
            };
        });
    }

    const getVal = (id, fallback = "") => {
        const el = document.getElementById(id);
        return el ? (el.value || fallback) : fallback;
    };

    // Ensure current project name is captured from homepage input
    const projInput = document.getElementById("projectNameInput");
    if (projInput && projInput.value.trim()) {
        const rawName = projInput.value;
        currentProjectName = rawName.trim().toLowerCase().replace(/[^a-z0-9_-]/g, '-').replace(/-+/g, '-').replace(/^-|-$/g, '') || "verticalx-shorts";
    }

    const config = {
        project_name: currentProjectName,
        series_id: currentProjectName,
        reframing_mode: activeReframingMode,
        creator: getVal("creator", "VerticalX User"),
        creator_id: getVal("creator_id", "user-001"),
        category: getVal("category", "General"),
        language: getVal("language", "en"),
        release_date: getVal("release_date", "2026-01-01"),
        tags: getVal("tags", "verticalx,shorts").split(",").map(t => t.trim()),
        cuts: cutsPayload
    };

    const payload = {
        input_video: uploadedVideoPath,
        config: config
    };

    // Flush active video media players in results modal to release open browser file locks
    const activeVideos = document.querySelectorAll("#resultsGrid video");
    activeVideos.forEach(v => {
        try {
            v.pause();
            v.removeAttribute("src");
            v.load();
        } catch (e) { }
    });

    // Show visual loading overlay
    document.getElementById("processingOverlay").classList.remove("hidden");
    document.getElementById("statusText").innerText = `Initializing reframing engines for ${currentProjectName}...`;

    try {
        const response = await fetch("/api/process", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
        });

        const data = await response.json();
        pollStatus(data.job_id);
    } catch (e) {
        alert("Failed to submit job.");
        document.getElementById("processingOverlay").classList.add("hidden");
    }
}

/**
 * Periodically polls /api/status/<job_id> every 2 seconds until processing completes.
 */
async function pollStatus(jobId) {
    const statusText = document.getElementById("statusText");

    const interval = setInterval(async () => {
        try {
            const res = await fetch(`/api/status/${jobId}`);
            const data = await res.json();

            if (data.status === "processing") {
                statusText.innerText = "FFmpeg is slicing and rendering segments...";
            } else if (data.status === "completed") {
                clearInterval(interval);
                showResults(data.results, data.reframing_mode || activeReframingMode);
            } else if (data.status === "failed") {
                clearInterval(interval);
                alert("Processing failed. Check terminal logs.");
                console.error(data.log);
                document.getElementById("processingOverlay").classList.add("hidden");
            }
        } catch (e) {
            console.error("Polling error", e);
        }
    }, 2000);
}

/**
 * Displays modal grid gallery of rendered vertical MP4 video cuts & poster thumbnails.
 */
function showResults(results, mode = activeReframingMode) {
    document.getElementById("processingOverlay").classList.add("hidden");
    const modal = document.getElementById("resultsModal");
    const grid = document.getElementById("resultsGrid");

    const subEl = document.getElementById("resultsProjectSubtitle");
    if (subEl) {
        if (mode === "single") {
            subEl.innerText = `Your 9:16 vertical video for project '${currentProjectName}' has been processed and saved to ./output/full-video/${currentProjectName}/`;
        } else {
            subEl.innerText = `Your 9:16 vertical cuts for project '${currentProjectName}' have been processed and saved to ./output/cuts/${currentProjectName}/`;
        }
    }

    grid.innerHTML = "";
    const cacheBuster = Date.now();

    results.forEach(res => {
        const exportName = res.export_filename || `${res.project_name || currentProjectName}_${res.cut}.mp4`;
        const videoSrc = `${res.video_url}?t=${cacheBuster}`;
        const posterAttr = res.thumbnail_url ? `poster="${res.thumbnail_url}?t=${cacheBuster}"` : "";

        grid.innerHTML += `
            <div class="result-item">
                <video src="${videoSrc}" controls ${posterAttr}></video>
                <div class="result-meta">
                    <span class="export-tag">${exportName}</span>
                    <a href="${videoSrc}" download="${exportName}" class="btn btn-outline btn-download">
                        <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
                            <polyline points="7 10 12 15 17 10"></polyline>
                            <line x1="12" y1="15" x2="12" y2="3"></line>
                        </svg>
                        <span>DOWNLOAD MP4</span>
                    </a>
                </div>
            </div>
        `;
    });

    modal.classList.remove("hidden");
}

/**
 * Closes the results modal overlay and flushes video memory buffers to prevent stale caching.
 */
function closeResults() {
    const grid = document.getElementById("resultsGrid");
    if (grid) {
        const videos = grid.querySelectorAll("video");
        videos.forEach(v => {
            try {
                v.pause();
                v.removeAttribute("src");
                v.load();
            } catch (e) { }
        });
        grid.innerHTML = "";
    }
    document.getElementById("resultsModal").classList.add("hidden");
}

// ===============================================================================
// Real-Time Layout Advisor & Auto-Scene Detection
// ===============================================================================

/**
 * Toggles conditional UI inputs (Zoom % for fit_zoom, Focus Target for smart_focus).
 */
function toggleLayoutFields(cutId) {
    const layoutVal = document.getElementById(`layout-${cutId}`).value;
    const zoomField = document.getElementById(`zoom-field-${cutId}`);
    const focusField = document.getElementById(`focus-field-${cutId}`);

    if (zoomField) {
        zoomField.style.display = (layoutVal === "fit_zoom") ? "block" : "none";
    }
    if (focusField) {
        focusField.style.display = (layoutVal === "smart_focus") ? "block" : "none";
    }

    // Check layout advisor dynamically on layout change
    checkLayoutAdvisor(cutId);
}

/**
 * Real-Time Advisor: Calls backend /api/check-spread to display visual warnings
 * if multiple subjects are spread too far apart for standard 9:16 portrait crops.
 */
async function checkLayoutAdvisor(cutId) {
    if (!uploadedVideoPath) return;

    const layoutVal = document.getElementById(`layout-${cutId}`).value;
    const startVal = document.getElementById(`start-${cutId}`).value;
    const endVal = document.getElementById(`end-${cutId}`).value;
    const warningField = document.getElementById(`warning-field-${cutId}`);

    // Only warn if user selects crop modes that truncate lateral edges (smart_focus, crop)
    if (layoutVal !== "smart_focus" && layoutVal !== "crop") {
        if (warningField) warningField.style.display = "none";
        return;
    }

    try {
        const response = await fetch("/api/check-spread", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                video_path: uploadedVideoPath,
                start_time: startVal,
                end_time: endVal
            })
        });
        const data = await response.json();
        if (data.subject_spread_warning) {
            if (warningField) warningField.style.display = "block";
        } else {
            if (warningField) warningField.style.display = "none";
        }
    } catch (e) {
        console.error("Spread check error", e);
    }
}

/**
 * Auto-Scene Detector: Calls /api/detect-scenes to automatically populate timeline 
 * with visual camera shot cuts detected by PySceneDetect.
 */
async function autoDetectScenes() {
    if (!uploadedVideoPath) {
        alert("Please upload a video first.");
        return;
    }

    if (cuts.length > 0 && !confirm("This will clear all current cuts on the timeline and replace them with auto-detected scenes. Continue?")) {
        return;
    }

    const overlay = document.getElementById("processingOverlay");
    const statusText = document.getElementById("statusText");
    overlay.classList.remove("hidden");
    statusText.innerText = "Analyzing video and detecting scene changes...";

    try {
        const response = await fetch("/api/detect-scenes", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ video_path: uploadedVideoPath })
        });

        const data = await response.json();
        if (!response.ok || data.error) {
            throw new Error(data.error || "Failed to analyze scenes");
        }

        // Clear existing timeline cut cards
        document.getElementById("cuts-container").innerHTML = "";
        cuts = [];
        cutCounter = 0;

        // Populate auto-detected camera cut cards
        data.scenes.forEach(scene => {
            addCut(
                scene.start_time,
                scene.end_time,
                scene.layout,
                scene.title,
                scene.description,
                scene.subject_spread_warning
            );
        });

        // Automatically switch active tab to Timeline Cuts mode
        setReframingMode("cuts");
    } catch (e) {
        alert("Scene detection failed: " + e.message);
    } finally {
        overlay.classList.add("hidden");
    }
}
