# Valls Simply Video for AI 0.31.10

This maintenance release keeps the same features and runtime as 0.31.9 for testing in-app updates.

The compact export contains two items. Read `00_BRIEF.md` for the goal, timed evidence and available speech. Use `01_IMAGES/` for the numbered frames. Share the matching ZIP next to the folder or attach the brief and images separately.

The brief links model descriptions to the frames they cover. Speech that falls between exported frames keeps its own time range. Web design briefs omit audio and filter detected browser controls from the text index. Detailed export still supports standalone reports and subtitles.

The update dialog now separates the version change from the download size. During the download, the amount received sits next to the status.

The updater can restore a readable executable by copying it when Windows refuses to rename it. This recovery applies to updates started from 0.31.9. If an earlier update left the app unable to start, use the full installer.

Open 0.31.9 and choose **Update now**. The app verifies the download and restarts. For a new installation, use **VallsSimplifyVideoAI-0.31.10-Setup-x64.exe**. The unsigned installer supports 64-bit Windows 10 and 11.

The update ZIP is for the in-app updater. SHA256SUMS.txt lists checksums. FFmpeg-fuentes.zip contains the FFmpeg sources and build recipe.
