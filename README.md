# Compreser

![Compreser](portada.png)

**Compreser** es una app de escritorio multiplataforma (Linux · Windows · macOS)
que reduce el peso de tus imágenes **sin cambiar su tamaño ni su formato** —
el "tinypng" local, sin subir nada a internet.

> Las releases oficiales publican binarios para **linux-x64** y
> **windows-x64**; en macOS la app funciona y se compila a mano (el build
> automatizado quedó fuera de la CI por cuota de minutos — ver
> [packaging/README.md](packaging/README.md)).

Entras con tus imágenes (arrastrándolas o con un clic), eliges calidad y destino,
y obtienes un informe archivo por archivo con el ahorro conseguido.

## Características

- **Formatos**: PNG, JPEG y WebP (los WebP animados se copian intactos).
- **Conversión opcional de formato**: el lote completo a PNG, JPEG o WebP
  ("No convertir" por defecto). Acepta también como *entrada* BMP, GIF, TIFF,
  TGA y PPM/PGM/PBM al convertir (ver más abajo).
- **Sin sorpresas**: mismas dimensiones. Entra PNG, sale PNG (salvo que elijas
  convertir).
- **Nunca pierde un original**: reemplazo atómico (temporal + `os.replace`);
  si un archivo no se puede optimizar más, queda intacto y se marca "=".
- **Dos modos de salida**: sobrescribir los originales, o escribir en un
  directorio de salida preservando la estructura de carpetas.
- **Perfiles de calidad**:
  | Perfil | Rango | Uso |
  |---|---|---|
  | Agresivo | 40–70 | Máximo ahorro (banners, thumbs) |
  | Balanceado *(defecto)* | 65–85 | Uso general |
  | Lossless | sin pérdida | Solo re-optimización sin pérdida |
- **Metadatos**: EXIF/ICC se eliminan por defecto; casilla para conservarlos.
- **Lotes en paralelo**: procesa con todos los núcleos disponibles.
- **Herramientas nativas**: usa pngquant + oxipng (PNG), jpegoptim (JPEG) si
  están disponibles; si no, degrada elegantemente a Pillow sin perder garantías.

## Cómo funciona por dentro (motor)

| Formato | Lossy | Lossless | Fallback |
|---|---|---|---|
| PNG | pngquant (`--quality min-max`) | oxipng (`--opt 4`) | Pillow `compress_level=9` |
| JPEG | Re-encode con sonda descendente (max → min quality) | jpegoptim | Pillow (`quality='keep'` + optimize) |
| WebP | Pillow (`method=6`) | Pillow `lossless=True` | — |

La regla en todos los casos: solo se acepta un resultado **estrictamente menor**
que el original; de lo contrario se conserva el archivo tal cual.

## Requisitos

- Python 3.11+
- Opcional (mejor compresión): `pngquant`, `oxipng`, `jpegoptim`

```bash
# Arch / CachyOS
sudo pacman -S pngquant oxipng mozjpeg jpegoptim
```

## Puesta en marcha (desarrollo)

```bash
git clone <este-repo> && cd Compreser
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt

# Lanzar la app
.venv/bin/python app/main.py

# Tests
.venv/bin/pytest -v
```

## Compilar el ejecutable

### Linux

```bash
./packaging/build-linux.sh
```

El script construye `dist/Compreser/` (onedir, PyInstaller) y suelta los
binarios nativos disponibles junto al ejecutable. Detalles y pasos para
Windows/macOS: [packaging/README.md](packaging/README.md).

## Uso

1. **Añadir imágenes**: arrastra archivos o carpetas a la zona superior, o haz
   clic en ella para abrir el explorador.
2. **Ajustes**:
   - *Calidad*: elige el perfil (balanceado por defecto).
   - *Convertir a*: `No convertir` (defecto), `PNG`, `JPEG` o `WebP`. El lote
     completo se convierte a ese formato (el nombre cambia de extensión) y
     luego se optimiza con el perfil elegido. Al convertir, además de
     PNG/JPEG/WebP puedes arrastrar BMP, GIF, TIFF, TGA o PPM como entrada.
     Reglas de la conversión:
       - *Sobrescribir originales*: el archivo convertido reemplaza al
         original — si `foto.png` se convierte a JPEG, el PNG se elimina
         (solo tras una conversión exitosa; si algo falla, el original queda
         intacto). Si el formato destino es el mismo que el de origen, solo
         se optimiza.
       - *Directorio de salida*: los originales nunca se tocan; los
         convertidos van al directorio con la estructura del lote.
       - *JPEG destino*: la transparencia se aplana sobre fondo blanco.
       - *GIF animado*: a WebP conserva todos los fotogramas; a PNG/JPEG
         solo el primero (queda indicado en la columna Nota).
       - Con `No convertir`, los formatos que no sean PNG/JPEG/WebP se
         ignoran (no se optimizan).
   - *Salida*: "Sobrescribir originales" o "Directorio de salida" (crea la
     estructura de carpetas del lote dentro del directorio elegido).
   - *Conservar metadatos (EXIF)*: actívalo solo si necesitas los datos de
     cámara/fotos (desactivado ahorra más).
3. **Procesar**: verás el avance por archivo y una tabla con
   `Nombre | Original | Final | Ahorro % | Nota`, más el total del lote.

También acepta rutas por línea de comandos al arrancar:

```bash
.venv/bin/python app/main.py ~/Fotos/mesa.png ~/Escritorio/lote/
```

## Estructura del proyecto

```
Compreser/
├── app/
│   ├── main.py           # Entrada
│   ├── engine/           # Motor (sin dependencias de GUI)
│   │   ├── tools.py      #   Detección de binarios nativos
│   │   ├── models.py     #   Perfiles de calidad y resultados
│   │   ├── png.py jpeg.py webp.py   # Un optimizador por formato
│   │   └── engine.py     #   Lote, atomicidad, estructura de salida
│   └── ui/               # Ventana PySide6 (drag & drop, tabla, ajustes)
├── packaging/            # Spec PyInstaller + script de build + README
├── tests/                # Suite pytest (31 tests)
└── portada.png
```

## Notas

- Los GIF, TIFF y AVIF quedan fuera de la v1 (el motor está preparado para
  añadirlos más adelante).
- Licencias de los binarios redistribuidos en el empaquetado: ver
  [packaging/README.md](packaging/README.md) (jpegoptim es GPL-2+).

## Licencia

Compreser — © 2026 Bleutecmedia. Se distribuye bajo la [Licencia MIT](LICENSE).

---

Créditos: [Bleutecmedia](https://bleutecmedia.com/) — Software, Tecnología
y Redes Sociales.
