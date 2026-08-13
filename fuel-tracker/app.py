"""
Control de Carga de Combustible
---------------------------------------------------------
App Flask con base de datos SQLite para capturar cargas de combustible
por operador. La unidad se identifica por su No. Económico (tal como
va pintado en la unidad); el resto de los datos del catálogo se traen
automático y el rendimiento (km/l) se calcula contra la carga anterior
de la misma unidad.

Cómo correrlo localmente:
  1. python -m venv venv
  2. venv\\Scripts\\activate      (Windows)   |   source venv/bin/activate (Mac/Linux)
  3. pip install -r requirements.txt
  4. python app.py
  5. Abrir http://127.0.0.1:5000

La base de datos (fuel.db) se crea sola la primera vez, cargando el
catálogo de unidades desde catalogo_unidades.csv.
"""

import csv
import os
import secrets
import sqlite3
from datetime import datetime

from flask import Flask, g, jsonify, render_template, request, session, Response, redirect, url_for

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "fuel.db")
CATALOGO_CSV = os.path.join(BASE_DIR, "catalogo_unidades.csv")

# Usuarios con acceso a la pestaña de Monitoreo (ver tabla + descargar CSV).
# Para agregar uno nuevo, solo añade una línea con "usuario": "código".
USUARIOS_MONITOREO = {
    "monitoreo": "8796",
    "dataanalyst": "2377",
    # "nuevo_usuario": "1234",
}

app = Flask(__name__)
app.secret_key = os.environ.get("FUEL_SECRET_KEY", secrets.token_hex(16))


# ---------------------------------------------------------------------------
# Base de datos
# ---------------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    fresh = not os.path.exists(DB_PATH)
    db = sqlite3.connect(DB_PATH)
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS unidades (
            id TEXT PRIMARY KEY,
            no_economico TEXT,
            placas TEXT,
            marca TEXT,
            modelo TEXT,
            anio TEXT,
            cedis TEXT,
            estado TEXT,
            combustible TEXT,
            tipo_unidad TEXT,
            estatus TEXT
        )
        """
    )
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS cargas (
            id_movimiento INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            operador TEXT NOT NULL,
            clave_unidad TEXT NOT NULL,
            km_anterior REAL,
            km_actual REAL NOT NULL,
            km_recorridos REAL,
            litros REAL NOT NULL,
            rendimiento_kml REAL,
            importe REAL,
            costo_litro REAL,
            tanque_lleno TEXT,
            folio_ticket TEXT,
            estatus_captura TEXT,
            creado_en TEXT NOT NULL
        )
        """
    )
    db.commit()

    # Carga (o refresca) el catálogo de unidades desde el CSV
    if os.path.exists(CATALOGO_CSV):
        with open(CATALOGO_CSV, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = []
            for row in reader:
                rows.append(
                    (
                        row.get("ID", "").strip(),
                        row.get("No. ECONOMICO", "").strip(),
                        row.get("PLACAS", "").strip(),
                        row.get("MARCA", "").strip(),
                        row.get("MODELO", "").strip(),
                        row.get("AÑO", "").strip(),
                        row.get("CEDIS", "").strip(),
                        row.get("ESTADO", "").strip(),
                        row.get("COMBUSTIBLE", "").strip(),
                        row.get("TIPO DE UNIDAD", "").strip(),
                        row.get("ESTATUS", "").strip(),
                    )
                )
        db.executemany(
            """
            INSERT INTO unidades (id, no_economico, placas, marca, modelo, anio,
                                   cedis, estado, combustible, tipo_unidad, estatus)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(id) DO UPDATE SET
                no_economico=excluded.no_economico,
                placas=excluded.placas,
                marca=excluded.marca,
                modelo=excluded.modelo,
                anio=excluded.anio,
                cedis=excluded.cedis,
                estado=excluded.estado,
                combustible=excluded.combustible,
                tipo_unidad=excluded.tipo_unidad,
                estatus=excluded.estatus
            """,
            rows,
        )
        db.commit()
    db.close()
    return fresh


# ---------------------------------------------------------------------------
# Páginas
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/registros", methods=["GET", "POST"])
def registros():
    if not session.get("monitoreo_usuario"):
        error = None
        if request.method == "POST":
            usuario = (request.form.get("usuario") or "").strip().lower()
            codigo = (request.form.get("codigo") or "").strip()
            if USUARIOS_MONITOREO.get(usuario) == codigo:
                session["monitoreo_usuario"] = usuario
                return redirect(url_for("registros"))
            error = "Usuario o código incorrecto."
        return render_template("monitoreo_login.html", error=error)
    return render_template("registros.html", usuario=session["monitoreo_usuario"])


@app.route("/registros/salir")
def registros_salir():
    session.pop("monitoreo_usuario", None)
    return redirect(url_for("registros"))


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------
@app.route("/api/unidades")
def api_unidades():
    """Solo unidades vigentes (ESTATUS = ACTIVA), para el autocompletar."""
    db = get_db()
    rows = db.execute(
        "SELECT id, no_economico, placas, cedis, tipo_unidad FROM unidades "
        "WHERE UPPER(TRIM(estatus)) = 'ACTIVA' "
        "ORDER BY no_economico"
    ).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/cargas", methods=["POST"])
def api_crear_carga():
    data = request.get_json(force=True)

    no_economico = (data.get("unidad_id") or "").strip()
    operador = (data.get("operador") or "").strip()
    fecha = (data.get("fecha") or datetime.now().strftime("%Y-%m-%d")).strip()
    km_actual = data.get("km_actual")
    litros = data.get("litros")
    importe = data.get("importe")
    tanque_lleno = "SI" if data.get("tanque_lleno") else "NO"
    folio_ticket = (data.get("folio_ticket") or "").strip()

    if not no_economico or not operador or km_actual is None or litros is None:
        return jsonify({"ok": False, "error": "Faltan campos obligatorios."}), 400

    try:
        km_actual = float(km_actual)
        litros = float(litros)
        importe = float(importe) if importe not in (None, "") else None
    except ValueError:
        return jsonify({"ok": False, "error": "Kilometraje, litros o importe inválidos."}), 400

    db = get_db()
    unidad = db.execute(
        "SELECT * FROM unidades WHERE no_economico = ? AND UPPER(TRIM(estatus)) = 'ACTIVA' LIMIT 1",
        (no_economico,),
    ).fetchone()
    if unidad is None:
        return jsonify({"ok": False, "error": "El No. Económico no existe o no está vigente."}), 400

    ultima = db.execute(
        "SELECT km_actual FROM cargas WHERE clave_unidad = ? ORDER BY id_movimiento DESC LIMIT 1",
        (no_economico,),
    ).fetchone()

    km_anterior = ultima["km_actual"] if ultima else None
    km_recorridos = None
    rendimiento = None
    estatus_captura = "OK"

    if km_anterior is None:
        estatus_captura = "PRIMERA CARGA"
    else:
        km_recorridos = round(km_actual - km_anterior, 1)
        if km_recorridos <= 0:
            estatus_captura = "REVISAR KM"
        elif litros > 0:
            rendimiento = round(km_recorridos / litros, 2)

    costo_litro = round(importe / litros, 2) if importe and litros else None

    db.execute(
        """
        INSERT INTO cargas (fecha, operador, clave_unidad, km_anterior, km_actual,
                             km_recorridos, litros, rendimiento_kml, importe, costo_litro,
                             tanque_lleno, folio_ticket, estatus_captura, creado_en)
        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            fecha,
            operador,
            no_economico,
            km_anterior,
            km_actual,
            km_recorridos,
            litros,
            rendimiento,
            importe,
            costo_litro,
            tanque_lleno,
            folio_ticket,
            estatus_captura,
            datetime.utcnow().isoformat(timespec="seconds"),
        ),
    )
    db.commit()

    return jsonify(
        {
            "ok": True,
            "mensaje": f"Carga registrada para el No. Económico {no_economico}.",
            "estatus_captura": estatus_captura,
            "rendimiento_kml": rendimiento,
        }
    )


# Query compartida por el listado y el export: cruza cada carga con el
# catálogo de unidades (por No. Económico) para traer PLACAS, MARCA,
# MODELO, AÑO, CEDIS, ESTADO, COMBUSTIBLE y TIPO DE UNIDAD.
QUERY_CARGAS_CON_CATALOGO = """
    SELECT
        c.id_movimiento,
        c.fecha,
        c.operador,
        c.clave_unidad AS no_economico,
        u.placas,
        u.marca,
        u.modelo,
        u.anio,
        u.cedis,
        u.estado,
        u.combustible,
        u.tipo_unidad,
        c.km_anterior,
        c.km_actual,
        c.km_recorridos,
        c.litros,
        c.rendimiento_kml,
        c.importe,
        c.costo_litro,
        c.tanque_lleno,
        c.folio_ticket,
        c.estatus_captura,
        c.creado_en
    FROM cargas c
    LEFT JOIN unidades u ON u.no_economico = c.clave_unidad
    ORDER BY c.id_movimiento DESC
"""


@app.route("/api/cargas", methods=["GET"])
def api_listar_cargas():
    db = get_db()
    rows = db.execute(QUERY_CARGAS_CON_CATALOGO).fetchall()
    return jsonify([dict(r) for r in rows])


@app.route("/api/cargas/export.csv")
def api_exportar_cargas():
    if not session.get("monitoreo_usuario"):
        return Response("No autorizado.", status=401, mimetype="text/plain")

    db = get_db()
    rows = db.execute(QUERY_CARGAS_CON_CATALOGO).fetchall()
    if not rows:
        return Response("Sin registros aún.", mimetype="text/plain")

    columnas = rows[0].keys()

    def generar():
        yield ",".join(columnas) + "\n"
        for r in rows:
            yield ",".join("" if r[c] is None else str(r[c]) for c in columnas) + "\n"

    return Response(
        generar(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=cargas_combustible.csv"},
    )


if __name__ == "__main__":
    fresh = init_db()
    if fresh:
        print("Base de datos creada y catálogo de unidades cargado.")
    app.run(debug=True)
else:
    # También inicializa si se corre con `flask run` / gunicorn
    init_db()
