import sys

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--ocr-worker":
        try:
            from studio.accelerated_ocr import main
            main()
        except Exception as error:
            raise SystemExit(1) from error
        raise SystemExit(0)
    if sys.argv[1:2] == ["--apply-update"] and len(sys.argv) == 4:
        from studio.updates import apply
        apply(*sys.argv[2:])
        raise SystemExit(0)
    if sys.argv[1:2] == ["--check-install"]:
        from studio.updates import VERSION
        if len(sys.argv) == 3 and sys.argv[2] != VERSION:
            raise SystemExit(1)
        from studio.runtime import runtime_dir, whisper_files
        from studio.ui import QApplication
        from studio.analysis import tesserocr

        app = QApplication(["VallsSimplifyVideoAI", "-platform", "offscreen"])
        required = (*whisper_files(), runtime_dir() / "ffmpeg" / "bin" / "ffmpeg.exe")
        raise SystemExit(0 if tesserocr and all(path.is_file() for path in required) else 1)
    from studio.ui import main
    raise SystemExit(main())
