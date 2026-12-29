# Publicación en GitHub

Los cambios verificados se suben a `main` al completar cada tarea. Los binarios se distribuyen en Releases. Se usa una etiqueta nueva para cada versión de la aplicación.

1. Revisa los cambios con `git status --short` y `git diff`. Ejecuta las pruebas y sube el commit con `git push origin main`.
2. Para publicar un instalador, actualiza la versión y los enlaces de descarga del README. Prepara las notas en `RELEASE.md`. Revisa los avisos y fuentes correspondientes de las dependencias.
3. Compila con `.\.venv\Scripts\python.exe packaging/build.py --nsis .vendor/nsis-3.12/makensis.exe`. Comprueba los hashes de `.release/SHA256SUMS.txt` y prueba el instalador en una carpeta aislada. El modo `/S /TEST /D=ruta_absoluta` omite los accesos directos y el registro.
4. Crea un borrador de GitHub Release sobre el commit de la versión. Adjunta el instalador, las sumas SHA-256 y `FFmpeg-fuentes.zip`. Comprueba que coincidan los hashes y publica el borrador.
5. Comprueba el enlace público desde una sesión sin credenciales. Mantén los vídeos y datos de prueba en carpetas excluidas por Git.
