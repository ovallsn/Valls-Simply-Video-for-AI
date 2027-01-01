<p align="center">
  <img src="assets/valls.png" width="72" alt="Valls Solutions">
</p>

<h1 align="center">Valls Simply Video for AI</h1>

<p align="center">Turn a video into a ZIP of timestamped images, a transcript and a prompt for ChatGPT, Codex or another AI assistant.</p>

<p align="center">
  <strong><a href="https://github.com/ovallsn/Valls-Simply-Video-for-AI/releases/download/v0.32.0/VallsSimplifyVideoAI-0.32.0-Setup-x64.exe">Download for Windows</a></strong>
  · <a href="https://github.com/ovallsn/Valls-Simply-Video-for-AI/releases/latest">Latest release</a>
  · <a href="docs/GUIDE.md">User guide</a>
</p>

![The review window shows the fourth step of a pottery workshop, the recognized text and eight frames on the timeline.](docs/images/review.png)

## What it does

A tutorial can show more than its narration explains. Valls Simplify Video AI captures the moments that matter, reads on-screen text and transcribes the audio. You choose the task for your AI assistant and the images it receives.

In the 16-second pottery example above, a frame every two seconds captures all eight steps. At 00:06 the instructor raises the walls of the bowl. You can compare the recognized text with the original frame and adjust the selection before sharing it.

## Get started

1. Download the [Windows installer](https://github.com/ovallsn/Valls-Simply-Video-for-AI/releases/download/v0.32.0/VallsSimplifyVideoAI-0.32.0-Setup-x64.exe) for 64-bit Windows 10 or 11. The installer is unsigned, so Windows may display a warning.
2. Open **Valls Simplify Video AI** from the Start menu. Drag in a local video or paste a public TikTok, YouTube, Instagram or Facebook link.
3. Choose an AI task such as **Explain the steps**. Turn off **Save when done** if you want to review the images first. Click **Analyze video**.
4. In **Review**, use **Review uncertainties** when it appears. Compare the marked text or description with the frame. Confirm a correction to refresh the saved ZIP.
5. Click **Copy message** and paste the request into your assistant. Attach the ZIP next to the output folder. If the assistant cannot open ZIP files, attach `00_BRIEF.md` and the JPGs in `01_IMAGES/`.

To reuse a compact export, choose **Open analysis** on the initial screen and select the folder containing the brief and images. Choose a new goal and click **Save ZIP**. The app creates a separate copy with the same images, even if the video is no longer available. A web design brief omits speech. Only evidence already in the selected brief can be reused.

<details>
<summary>See the preparation and settings screens</summary>

### Prepare

Pick the video, edit the request for your AI assistant and choose where to save the result.

![A local video with the Explain the steps task and an output folder.](docs/images/prepare.png)

### Settings

Choose scene sampling, web design, a fixed interval or every frame. Automatic sampling can include a pair of frames on either side of a small screen change. An exact image count takes precedence. Set the image limit and the languages for text recognition and speech.

![Settings for a two-second interval, English OCR, a twenty-image limit and the Check for updates button.](docs/images/settings.png)

</details>

## Updates

Version 0.32.0 checks GitHub at startup and every four hours. When a new release is available, choose **Update now** or **Later**. You can also use **Settings → Check for updates**. Choose **Update to…** to see the download size and confirm. The dialog shows download progress and an estimated time remaining. The app verifies the SHA-256 digest, closes and restarts. Code-only releases use a smaller package when installed dependencies match. A release with new dependencies may require the full package, downloaded inside the app. If you use 0.31.0 or 0.31.1, update with the full 0.32.0 installer once to replace the old updater.

## What is in the ZIP?

| File | Purpose |
| --- | --- |
| `00_BRIEF.md` | Your goal, instructions and a timeline linking each image to available notes, visible text, speech and local model descriptions. |
| `01_IMAGES/` | Numbered JPGs in chronological order. |

The folder and the matching ZIP contain these same two items. The brief includes the available transcript and visual descriptions. Web design briefs omit audio.

Detailed export also includes a storyboard, a CSV index and a JSON report. See the [user guide](docs/GUIDE.md) for all export options.

## Privacy and offline use

Video analysis, OCR and transcription run locally. The app needs no account or separate Python or FFmpeg installation. Internet access is used for release checks, URL imports and optional model downloads. Release checks request public metadata only. Videos and analysis results stay on your computer.

For automatic visual summaries, select **Settings → Download visual model**. The optional 3.33 GB download is a one-time step. The model then runs offline. Check small text and numbers against the images.

## Technology

| Component | Technology |
| --- | --- |
| Desktop application | Python 3.14, PySide6 and Qt |
| Video, audio and timestamps | FFmpeg and ffprobe |
| URL imports | yt-dlp and Deno |
| OCR | Tesseract and RapidOCR with DirectML for English on compatible hardware |
| Transcription | whisper.cpp and Whisper Base |
| Visual summaries | llama.cpp, Qwen3-VL-4B, Vulkan or CPU |
| Installer | PyInstaller and NSIS |

English is the default interface language. The app supports 18 interface languages, 22 OCR models and 99 transcription languages. See the [third-party notices](packaging/THIRD-PARTY.md).

## Development

The application lives in [studio](studio/), packaging in [packaging](packaging/) and tests in [tests](tests/). See the [build instructions](docs/GUIDE.md#build-and-test-on-windows), [release process](docs/PUBLISHING.md) and [release notes](RELEASE.md).

```powershell
uv venv --python 3.14
uv pip install -r requirements.txt -r requirements-gpu.txt
./.venv/Scripts/python.exe ./packaging/build.py --prepare-only
./.venv/Scripts/python.exe ./run.py
```
