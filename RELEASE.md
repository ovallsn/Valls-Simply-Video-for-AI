# Valls Simply Video for AI 0.31.2

This release fixes an update failure that could leave the application executable missing. If you have 0.31.0 or 0.31.1, use **VallsSimplifyVideoAI-0.31.2-Setup-x64.exe** once to repair the updater. The installer is unsigned and supports 64-bit Windows 10 and 11.

- When a new version is available, the app offers **Update now** and **Later** at startup. The dialog shows the download size and explains that the app will restart.
- The updater waits for the running process to exit and checks the new executable before replacing the current one. It keeps a separate recovery copy until the update succeeds.
- The video preview, timeline and simplified prompts introduced in 0.31.1 are included.

The update ZIP is for the in-app updater. SHA256SUMS.txt lists checksums. FFmpeg-fuentes.zip contains the FFmpeg sources and build recipe.
