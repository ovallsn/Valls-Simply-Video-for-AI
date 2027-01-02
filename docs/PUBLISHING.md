# Publishing on GitHub

Push verified changes to main after each task. Publish binaries under a new version tag.

1. Review the diff, run the tests and push the commit. Verify that main matches the local commit.
2. Update the version in studio/updates.py, packaging/build.py, README and RELEASE. Check third-party notices and corresponding source files.
3. Build with `./.venv/Scripts/python.exe packaging/build.py --nsis .vendor/nsis-3.12/makensis.exe`. Run `./.venv/Scripts/python.exe packaging/verify_release.py .release/VallsSimplifyVideoAI-0.31.10-Setup-x64.exe` with the previous compatible installer. The script checks the hashes, tests the update and compares it with a fresh installation. Both test directories are removed on success or failure.
4. Create a draft GitHub Release targeting the full commit SHA. Attach the versioned setup executable, the matching update ZIP, SHA256SUMS.txt and FFmpeg-fuentes.zip from .release. The update filename includes a fingerprint of all files other than the executable and build manifest. Keep that filename intact.
5. Compare the uploaded SHA-256 digests with local files. Publish the draft as the latest stable release and check the download link without signing in.
