<p align="center">
  <img src="assets/valls.png" width="72" alt="Valls Solutions">
</p>

<h1 align="center">Valls Simplify Video AI</h1>

<p align="center">Convierte un vídeo en un ZIP con imágenes, texto y una petición lista para ChatGPT, Codex u otra IA.</p>

<p align="center">
  <strong><a href="https://github.com/ovallsn/VideoStoryboardStudio/releases/download/v0.30.0/VallsSimplifyVideoAI-0.30.0-Setup-x64.exe">Descargar para Windows</a></strong>
  · <a href="https://github.com/ovallsn/VideoStoryboardStudio/releases/latest">Última versión</a>
  · <a href="docs/GUIA.md">Guía de uso</a>
</p>

![Revisión del cuarto paso de un taller de cerámica. El visor muestra el cuenco, el texto visible y las ocho capturas de la línea de tiempo.](docs/images/revision.png)

## ¿Para qué sirve?

Si quieres que una IA explique un tutorial o reconstruya el funcionamiento de una interfaz, puedes compartir los momentos que muestran cada cambio. La aplicación conserva las marcas de tiempo, extrae el texto visible y transcribe la voz. Tú decides qué imágenes incluir y qué quieres que haga la IA con ellas.

En el ejemplo de arriba, el vídeo dura 16 segundos. Una captura cada dos segundos recoge los ocho pasos del taller. La imagen de los seis segundos muestra cómo se levantan las paredes del cuenco. El panel derecho deja comprobar el texto reconocido antes de enviarlo.

## Instalar y empezar

1. Descarga el [instalador 0.30.0](https://github.com/ovallsn/VideoStoryboardStudio/releases/download/v0.30.0/VallsSimplifyVideoAI-0.30.0-Setup-x64.exe) para Windows 10 u 11 de 64 bits. Ocupa 510 MB y se instala por usuario. El ejecutable está sin firma digital, por lo que Windows puede mostrar una advertencia.
2. Abre **Valls Simplify Video AI** desde el menú Inicio. Arrastra un archivo o pega un enlace público de TikTok, YouTube, Instagram o Facebook. La importación por URL necesita Internet.
3. Elige el objetivo, por ejemplo **Explicar cómo funciona**, y pulsa **Analizar vídeo**. Para revisar las capturas antes de guardar, desactiva **Guardar al final**.
4. En **Revisión**, mueve el cursor sobre la línea de tiempo, selecciona las imágenes que necesites y guarda la carpeta. Adjunta `PAQUETE_PARA_IA.zip` a tu conversación. Si tu asistente no admite ZIP, adjunta `00_BRIEF.md` y los JPG.

<details>
<summary>Ver la pantalla de preparación y los ajustes</summary>

### Preparar

Elige el vídeo, la petición para la IA y la carpeta de salida. Puedes editar el mensaje antes de analizar.

![Preparación de un vídeo local con el objetivo Explicar cómo funciona y la carpeta de salida.](docs/images/preparar.png)

### Ajustes

Elige entre muestreo por escenas, diseño web, intervalo fijo o todos los fotogramas. Puedes ajustar el número de imágenes, el idioma del OCR y la transcripción.

![Ajustes de muestreo cada dos segundos, con OCR en español y un máximo de veinte imágenes para el ZIP.](docs/images/ajustes.png)

</details>

## Qué contiene el paquete

| Archivo | Utilidad |
| --- | --- |
| `00_BRIEF.md` | Objetivo, instrucciones para la IA y referencias a las imágenes por tiempo. |
| `01_captura_…jpg` y siguientes | Imágenes en orden cronológico para comprobar lo que ocurre. |
| `transcript.txt` y `transcript.srt` | Voz transcrita y subtítulos, cuando hay audio y se activa la transcripción. |
| `summary.md` | Interpretación por tramos si se activa el modelo visual. |

La exportación detallada añade el storyboard, el índice CSV y el informe JSON. Consulta la [guía de uso](docs/GUIA.md) para ver los modos y las opciones de exportación.

## Privacidad y modelo visual

El análisis se realiza en el ordenador. El instalador incluye el OCR y la transcripción. No necesitas una cuenta ni instalar Python o FFmpeg. La aplicación solo usa Internet para importar enlaces o descargar el modelo visual a petición del usuario.

Para obtener un resumen visual, pulsa **Ajustes → Descargar modelo visual**. La descarga opcional de Qwen3-VL-4B ocupa 3,33 GB. Después funciona sin conexión. Comprueba los detalles del resumen con las imágenes, especialmente cifras y textos pequeños.

## Tecnología

| Componente | Tecnología |
| --- | --- |
| Aplicación de escritorio | Python 3.14, PySide6 y Qt |
| Vídeo, audio y marcas de tiempo | FFmpeg y ffprobe |
| Importación desde enlaces | yt-dlp y Deno |
| OCR | Tesseract y RapidOCR con DirectML para inglés en equipos compatibles |
| Transcripción | whisper.cpp y Whisper Base |
| Resumen visual opcional | llama.cpp, Qwen3-VL-4B y Vulkan o CPU |
| Instalador | PyInstaller y NSIS |

La interfaz está disponible en 18 idiomas, el OCR admite 22 modelos de texto y la transcripción ofrece 99 idiomas. Los motores y sus versiones se detallan en los [avisos de terceros](packaging/THIRD-PARTY.md).

## Desarrollo

El código de la aplicación está en [studio](studio/), el empaquetado en [packaging](packaging/) y las pruebas en [tests](tests/). Consulta las [instrucciones de compilación](docs/GUIA.md#verificar-y-compilar-en-windows) y las [notas de la versión](RELEASE.md).

```powershell
uv venv --python 3.14
uv pip install -r requirements.txt -r requirements-gpu.txt
.\.venv\Scripts\python.exe .\packaging\build.py --prepare-only
.\.venv\Scripts\python.exe .\run.py
```
