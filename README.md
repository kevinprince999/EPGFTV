# EPG automática para XUI (GitHub)

Genera una guía de programación (XMLTV) **solo con tus canales** y la publica en una URL fija que se actualiza sola dos veces al día. Es gratis y no necesitas servidor.

## Qué hay en esta carpeta

| Archivo | Para qué sirve |
|---|---|
| `canales.txt` | Tus canales (968, ya limpios: sin duplicados HD/LQ, sin canales 24/7, sin eventos ni adultos). |
| `fuentes.txt` | Guías públicas de donde se saca la programación (México, USA, España, Latinoamérica, deportes). |
| `alias.txt` | Correcciones manuales para canales que no se emparejan solos. |
| `generar_epg.py` | El programa que arma la guía. |
| `.github/workflows/actualizar-epg.yml` | La tarea automática de GitHub. |
| `ids_para_xui.csv` | Tabla con cada canal de tu XUI y el **EPG Channel ID** que le toca. |

> ⚠️ **No subas tu archivo .m3u a GitHub.** El repositorio es público y los enlaces de tu lista dan acceso a tus canales. Aquí solo van los nombres.

## Instalación (una sola vez, unos 10 minutos)

1. **Crea una cuenta** en https://github.com (gratis).
2. **Crea un repositorio nuevo**: botón **New**, ponle nombre (por ejemplo `epg`), márcalo como **Public** y dale a **Create repository**.
3. **Sube los archivos**: en el repositorio, entra a **Add file → Upload files** y arrastra **todo el contenido** de esta carpeta, incluida la carpeta `.github`.
   - Si tu sistema oculta la carpeta `.github` (empieza con punto), créala a mano: **Add file → Create new file**, escribe como nombre `.github/workflows/actualizar-epg.yml` y pega el contenido de ese archivo.
4. **Activa GitHub Pages**: **Settings → Pages**, y en *Source* elige **GitHub Actions**.
5. **Corre la primera actualización**: pestaña **Actions → Actualizar EPG → Run workflow**. Tarda unos minutos. Si sale una palomita verde, quedó listo.
6. **Tu URL** será:
   ```
   https://TU-USUARIO.github.io/epg/guide.xml.gz
   ```
   (Si tu XUI no acepta `.gz`, usa `guide.xml`). Si abres `https://TU-USUARIO.github.io/epg/` verás la página con los enlaces y la fecha de la última actualización.

## Agregarla a XUI

1. En el panel, ve a la sección **EPG** y agrega una fuente nueva con la URL de arriba. Pon la actualización automática (XUI la vuelve a leer sola).
2. Ve a tus canales en vivo (**Streams**) y en cada uno elige esa fuente EPG y el **EPG Channel ID** que le corresponde según `ids_para_xui.csv`.
   - Por ejemplo, `AZTECA UNO HD` y `AZTECA UNO LQ` usan los dos `AZTECA.UNO.epg`.
   - Si tu XUI tiene edición masiva o auto-asignación por nombre, úsala: los nombres de la guía son los mismos de tus canales.

## Ver qué canales tienen guía

Después de cada actualización se guarda **`reporte.txt`** en el repositorio con:
- **CON GUÍA**: tu canal, su ID para XUI y de qué canal de la fuente salió (y cómo se emparejó).
- **SIN GUÍA**: los que no se encontraron.

Revisa sobre todo los marcados como **[parecido a ...]**: son coincidencias aproximadas y conviene confirmar que sean el canal correcto.

### Corregir o agregar un canal

Edita `alias.txt` en GitHub (ícono del lápiz) y agrega una línea:
```
CANAL 5 = Canal.5.mx
```
A la izquierda va el nombre como está en `canales.txt`; a la derecha, el ID (o nombre) del canal en la fuente. Al guardar, la guía se vuelve a generar sola.

### Agregar o quitar canales

Edita `canales.txt`: un canal por línea. Al guardar se regenera la guía. Si agregas canales nuevos, su ID para XUI es el mismo nombre con puntos en vez de espacios y `.epg` al final (ejemplo: `TUDN MX` → `TUDN.MX.epg`).

## Ajustes

- **Días de programación**: en `.github/workflows/actualizar-epg.yml`, cambia `EPG_DIAS: "3"`. Las fuentes suelen traer entre 2 y 7 días.
- **Horario de actualización**: la línea `cron: "17 5,17 * * *"` está en hora UTC (5:17 y 17:17 UTC = 23:17 y 11:17 en CDMX).

## Normal que pase

- Canales locales chicos (España, Centroamérica, Brasil), canales temáticos 24/7 y eventos no tienen guía pública. Esos quedan en **SIN GUÍA**.
- Canales con nombres genéricos repetidos (`CANAL 6`, `CANAL 13`, `TVN`) se emparejan con el primero que aparezca. Si no es el tuyo, corrígelo en `alias.txt`.
- GitHub pausa las tareas programadas si un repositorio pasa 60 días sin actividad. El reporte que se guarda en cada actualización cuenta como actividad, así que no debería pasar. Si alguna vez se detiene, entra a **Actions** y vuelve a activarla.
