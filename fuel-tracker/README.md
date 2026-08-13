# Control de Carga de Combustible — Distribuidora el Toro

App web propia (Flask + SQLite) para que los operadores registren cada
carga de combustible. El operador solo captura lo mínimo (unidad,
kilometraje, litros, importe); el resto (No. Económico, placas, CEDIS)
se trae automático del catálogo, y el rendimiento (km/l) se calcula
solo comparando contra la carga anterior de esa misma unidad.

## 1. Abrir el proyecto en VS Code

1. Descomprime esta carpeta (`fuel-tracker`) donde prefieras.
2. Abre VS Code → `Archivo > Abrir carpeta...` → selecciona `fuel-tracker`.
3. Instala la extensión "Python" de Microsoft si no la tienes (VS Code te la va a sugerir).

## 2. Correrlo en tu computadora (primera vez)

Abre una terminal dentro de VS Code (`Terminal > Nueva terminal`) y ejecuta:

```bash
python -m venv venv

# Windows:
venv\Scripts\activate
# Mac/Linux:
source venv/bin/activate

pip install -r requirements.txt
python app.py
```

Verás algo como `Running on http://127.0.0.1:5000`. Abre esa dirección
en tu navegador — ahí está el formulario. `http://127.0.0.1:5000/registros`
muestra la tabla de todo lo capturado, con botón para descargar el CSV.

La primera vez que corres `app.py` se crea automáticamente el archivo
`fuel.db` (tu base de datos) y se carga el catálogo desde
`catalogo_unidades.csv`. **Si actualizas el catálogo** (nueva unidad,
baja de unidad, corrección de placa), reemplaza `catalogo_unidades.csv`
con la versión nueva y vuelve a correr la app: los datos se
actualizan solos sin perder las cargas ya guardadas.

## 3. Ponerlo en un servidor (para que los operadores lo usen desde su celular)

La forma más simple y gratuita es **Render**:

1. Crea una cuenta en https://render.com (puedes entrar con GitHub).
2. Sube esta carpeta a un repositorio de GitHub (puedes arrastrar los
   archivos desde la web de GitHub si no usas Git todavía).
3. En Render: `New +` → `Web Service` → conecta tu repositorio.
4. Configuración:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
   - **Instance Type:** Free
5. En la pestaña **Disks**, agrega un disco persistente (1 GB basta) y
   móntalo en `/opt/render/project/src` — esto es importante para que
   `fuel.db` no se borre cada vez que Render reinicia el servicio.
6. Da clic en `Create Web Service`. En unos minutos te da una URL
   pública tipo `https://control-combustible.onrender.com` — esa es la
   que compartes con los operadores (se puede guardar como acceso
   directo en la pantalla de inicio del celular).

Alternativas igual de válidas: **Railway** (railway.app, muy parecido
a Render) o **PythonAnywhere** (más sencillo para principiantes, plan
gratuito con almacenamiento persistente incluido, sin configurar disco
aparte).

> El plan gratuito de Render "duerme" el servicio tras un rato sin uso
> y tarda ~30 seg en despertar con la primera entrada del día — normal
> en planes gratuitos, no es un error.

## 4. Conectar el dashboard (Power BI / Excel)

Dos formas, sin tocar el código:

- **CSV en vivo:** en Power BI, `Obtener datos > Web` y pega la URL
  `https://tu-servidor.../api/cargas/export.csv`. Cada que refresques
  el dashboard, jala los registros más recientes.
- **Archivo `fuel.db`:** es una base SQLite estándar, se puede abrir
  directo con el conector de SQLite de Power BI si prefieres trabajar
  con la tabla `cargas` en vez del CSV.

## Estructura del proyecto

```
fuel-tracker/
├── app.py                     # Backend Flask (rutas, cálculos, base de datos)
├── catalogo_unidades.csv      # Catálogo de las 215 unidades (ID, placas, CEDIS...)
├── requirements.txt
├── templates/
│   ├── index.html             # Formulario para el operador
│   └── registros.html         # Tabla de registros + descarga CSV
└── static/
    ├── style.css
    └── script.js
```

## Próximos pasos sugeridos

- Agregar meta de rendimiento (km/l) por tipo de unidad para calcular
  % de cumplimiento automáticamente (columna que ya contemplabas en
  el Forms original).
- Agregar una contraseña simple a `/registros` antes de ponerlo en un
  servidor público, para que solo el equipo de logística vea la tabla.
