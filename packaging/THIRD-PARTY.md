# Third-party notices

The Windows distribution includes the components below. The installation's `third-party/` folder contains license texts and configuration details.

| Component | Origin and license |
| --- | --- |
| FFmpeg and ffprobe | [FFmpeg-Builds Win64 shared 9.1](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-14-12-45), LGPL v3 according to the build's LICENSE file. [Exact FFmpeg source](https://github.com/FFmpeg/FFmpeg/tree/0cad0744d7b8346c4100412f72cf338f814862d9) and [build recipe](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/572b5a81cf03f3b5cee8763e21d8bac1201edf0b). |
| Video downloads | [yt-dlp 2026.12.12](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12), standalone Win64 executable. The project declares GPLv3+ for its PyInstaller executables. The release tarball, license and notices are included. |
| JavaScript for YouTube | [Deno 2.9.10](https://github.com/denoland/deno/releases/tag/v2.9.10), MIT. Runs as a separate process through yt-dlp. |
| OCR | [tesserocr 2.11.0 for Windows](https://github.com/simonflueckiger/tesserocr-windows_build/releases/tag/tesserocr-v2.11.0-tesseract-5.5.3), MIT. Includes [Tesseract 5.5.3](https://github.com/tesseract-ocr/tesseract/tree/5.5.3), Apache 2.0, [Leptonica 1.87.0](https://github.com/DanBloomberg/leptonica/tree/1.87.0), BSD 2-Clause, and [cysignals 1.12.6](https://github.com/sagemath/cysignals/tree/1.12.6), LGPL v3 or later, with image codec libraries. |
| Language detection | [langdetect 1.0.9](https://github.com/Mimino666/langdetect), Apache 2.0, and [six 1.17.0](https://pypi.org/project/six/1.17.0/), MIT. |
| OCR data | [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/65727574dfcd264acbb0c3e07860e4e9e9b22185), Apache 2.0. The 22 models and hashes are listed in runtime-lock.json. |
| Transcription | [whisper.cpp CPU Win64 b5907](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907), MIT. [Whisper Base multilingual GGML weights](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1), [MIT license for original weights](https://github.com/openai/whisper/tree/v20250625#license). |
| Interface and images | [Qt, PySide6 and Shiboken](https://doc.qt.io/qtforpython-6/licenses.html), LGPL v3, and [Pillow](https://pillow.readthedocs.io/en/stable/about.html#license), HPND. |
| Packaging | [CPython](https://docs.python.org/3/license.html), PSF license. [PyInstaller](https://pyinstaller.org/en/stable/license.html), GPL with distribution exception. [NSIS](https://nsis.sourceforge.io/License), zlib/libpng for the compiler and compression module. |
| GPU OCR | [RapidOCR 3.4.2 and PP-OCRv4 models](https://github.com/RapidAI/RapidOCR) and [ONNX Runtime DirectML](https://github.com/microsoft/onnxruntime). See the included notices. CUDA for Whisper is a separate optional engine. |
| Visual summaries | [llama.cpp b13793](https://github.com/ggml-org/llama.cpp/releases/tag/b13793), MIT, CPU and Vulkan builds. [Qwen3-VL-4B-Instruct-GGUF](https://huggingface.co/unsloth/Qwen3-VL-4B-Instruct-GGUF), Apache 2.0, downloaded on request. |

FFmpeg runs as a separate process. Qt and FFmpeg libraries are separate DLLs. The release asset `FFmpeg-fuentes.zip` contains FFmpeg source, the build recipe and the configuration reported by the selected binaries. Before redistributing, review the corresponding sources and notices for all linked dependencies, including those in yt-dlp.

Sources for the Qt distribution are available from [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/) and [Qt for Python 6.12.1](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1). See the [Qt LGPL guidance](https://doc.qt.io/qt-6/lgpl.html) and [FFmpeg guidance](https://ffmpeg.org/legal.html).
