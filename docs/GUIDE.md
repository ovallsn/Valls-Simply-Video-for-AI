# User guide

## Prepare a video

Drag a video into **Prepare** or select **Choose file**. A preview appears as soon as the app reads a frame from the video. The app displays the duration, resolution, frame rate and audio availability. Select a destination with **Change**. Each export creates a new folder. The source video stays intact.

For a public link from TikTok, YouTube, Instagram or Facebook, paste the HTTPS address. Pasting starts the download. The app saves the MP4 in a platform folder under your chosen destination. Private videos, account-only posts and live streams may be unavailable.

Choose **Folder for ChatGPT and Codex** for a compact ZIP or **Detailed export** for a storyboard and machine-readable reports. In compact mode, select an AI task and edit the prompt if needed. If **Auto-analyze** is enabled, choose your task before pasting a link.

## Choose a sampling method

| Mode | When to use it |
| --- | --- |
| Quick | Capture the beginning and midpoint of each scene. You can include the end and sample long shots at regular intervals. |
| Web design | Follow interface changes and skip near-identical frames. You can crop the top edge to remove browser controls. |
| Fixed interval | Sample every 0.5 to 5 seconds or specify a target count. The app uses real frames and retains their timestamps. |
| All frames | Export every decoded frame. Check the estimated count and storage requirement first. |

Quick, Web design and Fixed interval can add frames immediately before and after a small change within a shot. An exact target count disables this extra sampling. A shorter interval captures more changes but produces more images. The preview scale shows a ten-second sample. In **Settings**, use the information icons to see examples.

## Text and audio

Enable **Recognize text (OCR)** to read on-screen text. Automatic language detection uses a sample of the video. If the language is unclear, select a specific OCR model. The app checks small digits and uncertain text in enlarged crops. It compares nearby frames when the same region stays visually similar. A [?] marks a reading or a potential conflict with a literal claim in a local model description.

Enable **Transcribe audio** to generate timestamped text and subtitles. Whisper uses the first audio track. You can detect the language automatically or select it manually. The app disables transcription when the video has no audio.

The top language selector controls the interface and generated report headings. The original speech, OCR and notes retain their language.

## Review and export

Move the pointer over the timeline to preview a frame. Click to select it. Use **Add to ZIP** to include the visible frame or **Add by time** to choose a timestamp. Select a frame to inspect its text, highlight recognized regions or add a description.

When **Review uncertainties** appears, open it to see the affected frames. Click the preview to enlarge it. Edit the text or description and choose **Confirm and continue**. Confirmed edits refresh the saved compact ZIP with the same images. Closing the dialog leaves unconfirmed items for later.

In **AI ZIP**, use **Remove from ZIP** or Delete to exclude a frame. Keep at least one. Use the capture picker to restore images or select several with Ctrl or Shift. Editing the selection updates the existing compact ZIP while the analysis remains open.

Click **Save ZIP** to export the selection. The compact folder contains only `00_BRIEF.md` and `01_IMAGES/`. The app saves a ZIP with the same contents next to the folder. The brief includes available speech and visual descriptions. Choose **Copy message** to put the saved goal and instructions on the clipboard. Paste the message into your AI assistant and attach the ZIP. If it cannot read ZIP files, attach that file and the JPGs. The brief includes the available transcript with timestamps. A dash in the image column means the speech falls between exported frames. Web design briefs omit audio and filter detected browser controls from the text index. The original images retain the full view.

To change the goal later, choose **Open analysis** on the initial screen. Select the compact folder containing the brief and images, choose a task and click **Save ZIP**. The app creates a new folder and ZIP using the same images. The original video can be offline. If the previous brief omitted audio, the new brief cannot recover it.

Detailed export supports a storyboard, individual frames, full-resolution copies, a CSV index, structured JSON, a human-readable report and a prompt. Choose what to include in the ZIP. Large exports may take more time and disk space.

## Automatic visual summaries

In **Settings**, select **Download visual model** and confirm the 3.33 GB download. The app verifies the files and saves them under `%LOCALAPPDATA%/VallsSimplifyVideoAI/visual`. Enable **Automatic summary** before analyzing. The app groups up to three consecutive images per section and uses the available OCR and transcript to produce an overview.

The visual model can misinterpret a change or misread a label. Treat its output as an interpretation and check the referenced images. It runs locally on compatible Vulkan hardware or on the CPU.

## Updates and privacy

The packaged app checks the latest stable release on GitHub at startup and every four hours. When a new version is available, select **Update now** or **Later**. Choosing Later leaves the update button in the toolbar. Offline analysis works even when the check fails. Use **Settings → Check for updates** to check manually. Save your work before confirming an update. A compatible package replaces only the executable and its manifest. If the runtime changes, the installed edition can download a full installer in the background.

The app sends no video, audio or extracted text to GitHub. An external link is requested only when you import it. The optional model download uses Hugging Face.

## Build and test on Windows

Use 64-bit Windows, Python 3.14 and [uv](https://docs.astral.sh/uv/getting-started/installation/). Run these commands from the repository root.

```powershell
uv venv --python 3.14
uv pip install -r requirements.txt -r requirements-gpu.txt
uv pip install pyinstaller==6.22.3
./.venv/Scripts/python.exe ./packaging/build.py --prepare-only
./.venv/Scripts/python.exe -m unittest discover -s tests -q
./.venv/Scripts/python.exe ./run.py
```

Preparation downloads the engines and models listed in [runtime-lock.json](../packaging/runtime-lock.json) and checks their hashes. The GPU requirements are optional. For a portable build, close the app and run `./.venv/Scripts/python.exe ./packaging/build.py`. The output is in `dist/current/VallsSimplifyVideoAI`. The script validates the new build before replacing the previous one.

For an installer, pass `--nsis` and the path to NSIS 3.12's `makensis.exe`. See the [publishing instructions](PUBLISHING.md) and [third-party notices](../packaging/THIRD-PARTY.md).
