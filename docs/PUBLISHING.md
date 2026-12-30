# Publishing on GitHub

Push verified changes to main after each task. Publish binaries under a new version tag.

1. Review the diff, run the tests and push the commit. Verify that main matches the local commit.
2. Update the version in studio/updates.py, packaging/build.py, README and RELEASE. Check third-party notices and corresponding source files.
3. Build with `./.venv/Scripts/python.exe packaging/build.py --nsis .vendor/nsis-3.12/makensis.exe`. Verify SHA256SUMS.txt and test the installer in an isolated folder using `/S /TEST /D=absolute_path`. Test the updater against a prior compatible build.
4. Create a draft GitHub Release targeting the full commit SHA. Attach the versioned setup executable, the matching update ZIP, SHA256SUMS.txt and FFmpeg-fuentes.zip from .release. The update filename includes a fingerprint of all files other than the executable and build manifest. Keep that filename intact.
5. Compare the uploaded SHA-256 digests with local files. Publish the draft as the latest stable release and check the download link without signing in.
