# Valls Simply Video for AI

The official remote is `origin` at https://github.com/ovallsn/Valls-Simply-Video-for-AI. Publish to `main`.

When a requested change is complete, verify it, review the diff, stage only the intended files, commit and push to GitHub. Verify the remote SHA. Preserve unrelated work and keep it out of the commit. Integrate remote changes without overwriting them. Never force-push.

Run `./.venv/Scripts/python.exe -m unittest discover -s tests -q` for code changes. Keep videos, private screenshots, generated results, models, binaries, credentials and local environments out of Git. Use English for public documentation, screenshots and release notes.

For an application release, update the version in `studio/updates.py`, `packaging/build.py`, README and RELEASE. Build and verify the installer and update package. Publish the release tag and assets to GitHub Releases. Push documentation-only changes to main without rebuilding the installer. See [publishing](docs/PUBLISHING.md).
