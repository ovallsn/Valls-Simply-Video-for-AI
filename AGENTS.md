# Valls Simplify Video AI

El remoto oficial es `origin` en https://github.com/ovallsn/VideoStoryboardStudio y la rama de publicación es `main`.

Cuando completes un cambio solicitado en este proyecto, verifica el resultado, revisa el diff, prepara solo los archivos del cambio, crea un commit y súbelo a GitHub. Comprueba el SHA remoto. Si aparecen cambios ajenos, conserva su contenido y exclúyelos del commit. Si la rama remota ha avanzado, integra los cambios sin sobrescribirlos. Nunca fuerces el push.

Ejecuta `.\.venv\Scripts\python.exe -m unittest discover -s tests -q` para los cambios de código. Mantén fuera de Git los vídeos, capturas privadas, resultados, modelos, binarios, credenciales y entornos locales.

Para una nueva versión de la aplicación, actualiza la versión en `packaging/build.py`, README y RELEASE. Compila el instalador, comprueba los hashes y la instalación. Publica una etiqueta de versión y los archivos de la versión en GitHub Releases. Los cambios de documentación se publican en main sin regenerar el instalador. Consulta [publicación](docs/PUBLICACION.md).
