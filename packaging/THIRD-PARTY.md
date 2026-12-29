# Avisos de componentes de terceros

Valls Simplify Video AI compila una aplicación Windows con los siguientes componentes. Las ediciones de prueba locales conservan sus licencias y configuraciones en `third-party/`.

| Componente | Procedencia y licencia |
| --- | --- |
| FFmpeg y ffprobe | [FFmpeg-Builds, compilación Win64 compartida de 9.1](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/tag/autobuild-2026-12-14-12-45), LGPL v3 según el archivo LICENSE de la compilación. [Código exacto de FFmpeg](https://github.com/FFmpeg/FFmpeg/tree/0cad0744d7b8346c4100412f72cf338f814862d9), [receta exacta de la compilación](https://github.com/FFmpeg-Builds/FFmpeg-Builds/tree/572b5a81cf03f3b5cee8763e21d8bac1201edf0b). |
| Descarga de vídeo | [yt-dlp 2026.12.12](https://github.com/yt-dlp/yt-dlp/releases/tag/2026.12.12), ejecutable Win64 independiente. El proyecto declara GPLv3+ para sus ejecutables PyInstaller. Se incluyen avisos, licencia y el tarball publicado de la versión; la distribución pública requiere verificar asimismo las fuentes correspondientes de sus dependencias. |
| JavaScript para YouTube | [Deno 2.9.10](https://github.com/denoland/deno/releases/tag/v2.9.10), MIT. Se ejecuta como proceso independiente mediante yt-dlp. |
| OCR | [tesserocr 2.11.0 para Windows](https://github.com/simonflueckiger/tesserocr-windows_build/releases/tag/tesserocr-v2.11.0-tesseract-5.5.3), MIT. Incluye [Tesseract 5.5.3](https://github.com/tesseract-ocr/tesseract/tree/5.5.3), Apache 2.0, [Leptonica 1.87.0](https://github.com/DanBloomberg/leptonica/tree/1.87.0), BSD 2-Clause, y [cysignals 1.12.6](https://github.com/sagemath/cysignals/tree/1.12.6), LGPL v3 o posterior, con bibliotecas de códecs de imagen de la compilación. |
| Identificación de idioma | [langdetect 1.0.9](https://github.com/Mimino666/langdetect), Apache 2.0, y [six 1.17.0](https://pypi.org/project/six/1.17.0/), MIT. Se incluyen perfiles y avisos. |
| Datos OCR | [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/65727574dfcd264acbb0c3e07860e4e9e9b22185), Apache 2.0. 22 modelos originales, enumerados con sus SHA-256 en runtime-lock.json. |
| Motor de transcripción | [whisper.cpp CPU Win64, compilación b5907](https://github.com/ggml-org/whisper.cpp/releases/tag/b5907), MIT. |
| Modelo de transcripción | [Whisper Base multilingüe en formato GGML](https://huggingface.co/ggerganov/whisper.cpp/tree/5359861c739e955e79d9a303bcbc70fb988958b1). [OpenAI publica los pesos originales con licencia MIT](https://github.com/openai/whisper/tree/v20250625#license). |
| Interfaz y biblioteca de imágenes | [Qt/PySide6 y Shiboken](https://doc.qt.io/qtforpython-6/licenses.html), utilizados con LGPL v3, y [Pillow](https://pillow.readthedocs.io/en/stable/about.html#license), con licencia HPND. |
| Entorno y herramientas de empaquetado | [CPython](https://docs.python.org/3/license.html), licencia de PSF. [PyInstaller](https://pyinstaller.org/en/stable/license.html), GPL con excepción para la distribución de aplicaciones. [NSIS](https://nsis.sourceforge.io/License), con licencia zlib/libpng para el generador y el módulo de compresión usado. |

La aplicación usa los binarios de FFmpeg como procesos locales. Las bibliotecas Qt y FFmpeg se conservan en archivos separados. El archivo `FFmpeg-fuentes.zip` contiene el código de FFmpeg, la receta de compilación y la configuración reportada por los binarios seleccionados. Para una publicación pública de binarios hay que conservar también los avisos y las fuentes correspondientes aplicables a las bibliotecas de esas compilaciones, además de Qt y sus enlaces de fuente. El ZIP de fuentes de FFmpeg no constituye por sí solo una auditoría de todas las bibliotecas enlazadas.

OCR opcional en GPU con [RapidOCR 3.4.2 y modelos PP-OCRv4](https://github.com/RapidAI/RapidOCR) y [ONNX Runtime DirectML](https://github.com/microsoft/onnxruntime). Consulta los avisos de las distribuciones en third-party. El motor CUDA de Whisper se instala aparte.

El motor visual incluido es [llama.cpp b13793](https://github.com/ggml-org/llama.cpp/releases/tag/b13793), MIT, en variantes CPU y Vulkan. El modelo [Qwen3-VL-4B-Instruct-GGUF](https://huggingface.co/unsloth/Qwen3-VL-4B-Instruct-GGUF) se descarga por separado al solicitarlo, Apache 2.0.

Fuentes de la versión de Qt utilizada en el instalador: [Qt 6.12.1](https://download.qt.io/official_releases/qt/6.12/6.12.1/submodules/) y [Qt for Python 6.12.1](https://code.qt.io/cgit/pyside/pyside-setup.git/tag/?h=v6.12.1). Las bibliotecas se distribuyen como DLL independientes. Para las fuentes y avisos adicionales, consulta las [indicaciones de Qt](https://doc.qt.io/qt-6/lgpl.html) y [FFmpeg](https://ffmpeg.org/legal.html).
