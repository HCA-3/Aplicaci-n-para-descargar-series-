# 📚 Documentación Oficial — Series & Anime Downloader Pro

**Autor / Marca Git:** `@HCA-3` (`HCA-3`)  
**Repositorio:** https://github.com/HCA-3/Aplicaci-n-para-descargar-series-.git

## Archivos en esta carpeta

- **`Documentacion_Series_Anime_Downloader_Pro_HCA-3.pdf`**: Manual técnico y de usuario completo (características, proveedores, Agente IA, multi-disco/USB, protección general de descargas, temas/idiomas e instalación) firmado con la marca Git **`@HCA-3`**.
- **`Arquitectura_Series_Anime_Downloader_Pro_HCA-3.pdf`**: **Documento de Arquitectura de Software (SAD)** en 6 páginas con diagramas vectoriales (Contexto C4, Capas y Pipeline Concurrente), módulos, modelo de datos (`agent_memory.json` v3), lineamientos generales de protección e integridad y decisiones de arquitectura (ADRs) firmado con **`@HCA-3`**.
- **`generar_pdf.py`**: Script reproducible en Python (`reportlab`) para regenerar el manual general en PDF.
- **`generar_arquitectura_pdf.py`**: Script reproducible en Python (`reportlab`) para regenerar el documento de arquitectura (SAD) con sus diagramas vectoriales.

> **Nota de privacidad y seguridad:** La documentación pública omite deliberadamente reglas internas, firmas y parámetros internos de seguridad para evitar exponer detalles que puedan comprometer las descargas seguras.

## Cómo regenerar los PDFs

```powershell
.\.venv\Scripts\python.exe documentacion\generar_pdf.py
.\.venv\Scripts\python.exe documentacion\generar_arquitectura_pdf.py
```
