# -*- coding: utf-8 -*-
"""
Papelería Anny - Sistema de Punto de Venta
Python + CustomTkinter + SQLite
Datos guardados en C:/PapeleriaAnny
"""
import os
import re
import csv
import sys
import time
import html
import shutil
import hashlib
import logging
import secrets
import sqlite3
import unicodedata
import webbrowser
from contextlib import closing
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog

import pyodbc


def get_db_connection():
  conn_str = (
      "DRIVER={ODBC Driver 11 for SQL Server};"
      "SERVER=DESKTOP-F31RF3J\SQLEXPRESS;"  # cámbialo al nombre de tu servidor/instancia
      "DATABASE=pos_db;"
      "Trusted_Connection=yes;"  # o usa UID=usuario;PWD=contraseña; si es autenticación SQL
  )
  return pyodbc.connect(conn_str)

import customtkinter as ctk

from tkinter import messagebox
try:
    import servidor_movil          # acceso al inventario desde el celular (archivo servidor_movil.py junto a main.py)
    ERROR_MOVIL = ""
except Exception as _ex:
    servidor_movil, ERROR_MOVIL = None, str(_ex)

# ------------------------------------------------------------------ CONFIG
APP_NAME = "Punto de Venta"
SUBTITLE = ""
# Datos que se imprimen en el encabezado de los tickets
NEGOCIO_NOMBRE = "Mi Negocio"
NEGOCIO_DIRECCION = ""
NEGOCIO_TEL = ""
MONEDA = "MXN"
APP_VERSION = "1.2.0"
LOGIN_FOOTER = "RamSoftware 2026 ©"
ABOUT_LINES = ("Sistema Punto de Venta", f"Versión {APP_VERSION}", "Copyright © 2026 RamSoftware ·",
               "Reservados todos los derechos.")

def _choose_data_dir():
    """Carpeta de datos: C:\\SistemaPOS. Con  --datos RUTA  se usa otra carpeta (útil para pruebas)."""
    if "--datos" in sys.argv:
        try:
            p = Path(sys.argv[sys.argv.index("--datos") + 1]).expanduser()
            p.mkdir(parents=True, exist_ok=True)
            return p
        except (IndexError, OSError):
            pass
    base = Path(os.environ.get("SystemDrive", "C:") + "\\") if os.name == "nt" else Path.home()
    new = base / "SistemaPOS"
    try:
        new.mkdir(parents=True, exist_ok=True)
        probe = new / ".escritura"
        probe.write_text("ok")
        probe.unlink()
        return new
    except OSError:
        alt = Path.home() / "SistemaPOS"
        alt.mkdir(parents=True, exist_ok=True)
        return alt


DATA_DIR = _choose_data_dir()
DB_PATH = DATA_DIR / ("papeleria_anny.db" if (DATA_DIR / "papeleria_anny.db").exists() else "pos.db")
TICKETS_DIR = DATA_DIR / "Tickets"
BACKUP_DIR = DATA_DIR / "Respaldos"
REPORTS_DIR = DATA_DIR / "Reportes"
for _d in (DATA_DIR, TICKETS_DIR, BACKUP_DIR, REPORTS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ------------------------------------------------------------------ REGISTRO DE ERRORES (LOG)
LOG_PATH = DATA_DIR / "errores.log"
logger = logging.getLogger("papeleria_anny")
logger.setLevel(logging.WARNING)
logger.propagate = False
if not logger.handlers:
    try:
        _h = RotatingFileHandler(LOG_PATH, maxBytes=400_000, backupCount=2, encoding="utf-8")
        _h.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s", "%Y-%m-%d %H:%M:%S"))
        logger.addHandler(_h)
    except OSError:
        logger.addHandler(logging.NullHandler())


def _excepthook(tipo, valor, tb):
    logger.error("Error no controlado", exc_info=(tipo, valor, tb))
    if sys.stderr:  # en el .exe sin consola no hay stderr
        sys.__excepthook__(tipo, valor, tb)


sys.excepthook = _excepthook

# ------------------------------------------------------------------ TEMAS (claro / oscuro)
# Leer la variante activa desde la base de datos ANTES de definir las constantes
# ------------------------------------------------------------------ TEMAS (claro / oscuro)
def _get_variante(modo):
    try:
        import sqlite3
        c = sqlite3.connect(DB_PATH, timeout=1)
        r = c.execute("SELECT valor FROM config WHERE clave=?", (f"variante_{modo}",)).fetchone()
        c.close()
        return r[0] if r else "clasico"
    except Exception:
        return "clasico"

VAR_LIGHT = _get_variante("light")
VAR_DARK = _get_variante("dark")

PALETAS = {
    "light": {
        "clasico": {
            "nombre": "Clásico (Índice)",
            "fondo": "#F3F4F6", "superficie": "#FFFFFF", "texto": "#111827",
            "texto_suave": "#6B7280", "acento": "#4F46E5", "borde": "#E5E7EB", 
            "sidebar": "#111827", "sidebar_hover": "#1F2937"
        },
        "rosa": {
            "nombre": "Blanco con Rosa",
            "fondo": "#FFF1F2", "superficie": "#FFFFFF", "texto": "#881337",
            "texto_suave": "#9F1239", "acento": "#E11D48", "borde": "#FECDD3", 
            "sidebar": "#4C0519", "sidebar_hover": "#881337"
        },
        "verde": {
            "nombre": "Blanco con Verde",
            "fondo": "#F0FDF4", "superficie": "#FFFFFF", "texto": "#14532D",
            "texto_suave": "#166534", "acento": "#16A34A", "borde": "#BBF7D0", 
            "sidebar": "#052E16", "sidebar_hover": "#14532D"
        }
    },
    "dark": {
        "clasico": {
            "nombre": "Oscuro Clásico",
            "fondo": "#0B1120", "superficie": "#162032", "texto": "#F1F5F9",
            "texto_suave": "#94A3B8", "acento": "#6366F1", "borde": "#2B3A52", 
            "sidebar": "#111827", "sidebar_hover": "#1F2937"
        },
        "azul_gris": {
            "nombre": "Azul con Gris",
            "fondo": "#0F172A", "superficie": "#1E293B", "texto": "#F8FAFC",
            "texto_suave": "#94A3B8", "acento": "#38BDF8", "borde": "#334155", 
            "sidebar": "#090D16", "sidebar_hover": "#1E293B"
        },
        "purpura": {
            "nombre": "Púrpura Profundo",
            "fondo": "#181824", "superficie": "#22223B", "texto": "#F3E8FF",
            "texto_suave": "#C4B5FD", "acento": "#9333EA", "borde": "#3F3F46", 
            "sidebar": "#111019", "sidebar_hover": "#22223B"
        }
    }
}

def _par(clave):
    l = PALETAS["light"].get(VAR_LIGHT, PALETAS["light"]["clasico"])
    d = PALETAS["dark"].get(VAR_DARK, PALETAS["dark"]["clasico"])
    return l.get(clave, "#000000"), d.get(clave, "#FFFFFF")

BG = _par("fondo")
SURFACE = _par("superficie")
DARK = _par("texto")
GRAY = _par("texto_suave")
PRIMARY = _par("acento")
BORDER = _par("borde")
SIDEBAR = _par("sidebar")
SIDEBAR_HOVER = _par("sidebar_hover")

PRIMARY_DARK = ("#4338CA", "#4F46E5")
SURFACE_ALT = ("#F9FAFB", "#1D2A40")
BORDER_HOVER = ("#D1D5DB", "#3B4D69")
TINT = ("#EEF2FF", "#22304D")
TINT_TEXT = ("#312E81", "#C7D2FE")
TINT_HOVER = ("#E0E7FF", "#2C3C5E")
LOGIN_BG = ("#EEF2FF", "#0B1120")
CHART_FILL = ("#E0E7FF", "#27325C")

GREEN = "#16A34A"
GREEN_DARK = "#15803D"
RED = "#DC2626"
AMBER = "#D97706"
POS_COLOR = "#16A34A"
POS_HOVER = "#15803D"
POS_BORDER = "#BBF7D0"


def modo_oscuro():
    return ctk.get_appearance_mode() == "Dark"


def real_color(c):
    """Color concreto para lo que no entiende pares (Canvas, ttk): elige el del modo activo."""
    return c[1 if modo_oscuro() else 0] if isinstance(c, (tuple, list)) else c


# ------------------------------------------------------------------ ADAPTACIÓN A CUALQUIER PANTALLA
# Tamaño "cómodo" (en unidades lógicas) en el que todo el programa se ve completo. Si el monitor es más chico
# (o Windows tiene el escalado en 125 %, 150 %...), el programa se encoge solo hasta que todo quepa.
REF_ANCHO, REF_ALTO = 1280, 760
ESCALA_UI = 1.0   # escala total actual (escalado de Windows x ajuste automático); la mantiene App


def px(n):
    """Tamaño de diseño -> píxeles reales actuales (para lo que CustomTkinter no escala solo: tablas, columnas...)."""
    return max(1, round(n * ESCALA_UI))


def info_monitor(win):
    """(ancho_útil, alto_útil, escala_de_Windows) del monitor donde está la ventana, en píxeles reales."""
    ancho, alto, dpi = win.winfo_screenwidth(), win.winfo_screenheight() - 48, 1.0
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            u32 = ctypes.WinDLL("user32")
            u32.GetParent.restype = ctypes.c_void_p
            u32.GetParent.argtypes = [ctypes.c_void_p]
            u32.MonitorFromWindow.restype = ctypes.c_void_p
            u32.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
            u32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

            class _MINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
            hwnd = u32.GetParent(win.winfo_id()) or win.winfo_id()
            mon = u32.MonitorFromWindow(hwnd, 2)  # 2 = el monitor más cercano
            mi = _MINFO()
            mi.cbSize = ctypes.sizeof(_MINFO)
            if u32.GetMonitorInfoW(mon, ctypes.byref(mi)):  # área de trabajo: sin la barra de tareas
                ancho = mi.rcWork.right - mi.rcWork.left
                alto = mi.rcWork.bottom - mi.rcWork.top
            sh = ctypes.WinDLL("shcore")
            sh.GetDpiForMonitor.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                            ctypes.POINTER(ctypes.c_uint), ctypes.POINTER(ctypes.c_uint)]
            dx, dy = ctypes.c_uint(), ctypes.c_uint()
            if sh.GetDpiForMonitor(mon, 0, ctypes.byref(dx), ctypes.byref(dy)) == 0 and dx.value:
                dpi = (dx.value + dy.value) / 192
        except Exception:
            logger.exception("No se pudo leer el tamaño del monitor")
    return ancho, alto, dpi


def rect_trabajo(win):
    """(x, y, ancho, alto) en píxeles reales del área libre del monitor donde está la ventana: sin la barra de tareas."""
    x, y, w, h = 0, 0, win.winfo_screenwidth(), win.winfo_screenheight() - 48
    if sys.platform == "win32":
        try:
            import ctypes
            from ctypes import wintypes
            u32 = ctypes.WinDLL("user32")
            u32.GetParent.restype = ctypes.c_void_p
            u32.GetParent.argtypes = [ctypes.c_void_p]
            u32.MonitorFromWindow.restype = ctypes.c_void_p
            u32.MonitorFromWindow.argtypes = [ctypes.c_void_p, wintypes.DWORD]
            u32.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]

            class _MINFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
            hwnd = u32.GetParent(win.winfo_id()) or win.winfo_id()
            mi = _MINFO()
            mi.cbSize = ctypes.sizeof(_MINFO)
            if u32.GetMonitorInfoW(u32.MonitorFromWindow(hwnd, 2), ctypes.byref(mi)):
                r = mi.rcWork
                x, y, w, h = r.left, r.top, r.right - r.left, r.bottom - r.top
        except Exception:
            logger.exception("No se pudo leer el área de trabajo del monitor")
    return x, y, w, h


def factor_pantalla(ancho, alto, dpi):
    """Cuánto hay que encoger (o agrandar un poco, en pantallas enormes) la interfaz para este monitor."""
    f = min(ancho / dpi / REF_ANCHO, alto / dpi / REF_ALTO)
    f = min(f, 1.0) if f <= 1.5 else min(1.0 + (f - 1.5) * 0.6, 1.4)
    return max(f, 0.5)


ETIQUETAS = ["General", "Regreso a clases", "Navidad", "Halloween", "Día de Muertos",
             "San Valentín", "Día de las Madres", "Clases", "Manualidades"]
ROLES = {"admin": "Administrador", "cajero": "Usuario (Cajero)"}
# Secciones que se pueden asignar a cada usuario (Seguridad y usuarios es solo de administradores)
SECCIONES = [("dashboard", "Panel de control"), ("venta", "Punto de venta"), ("inventario", "Inventario"),
             ("entradas", "Entradas de inventario"), ("ventas", "Ventas"), ("vales", "Cambio de vales"),
             ("apertura", "Apertura de caja"), ("corte", "Corte de caja"),
             ("reportes", "Reportes (ganancias y más vendidos)"),
             ("informes", "Informes (artículos, tarjetas y transferencias)")]
CAJERO_DEFAULT = ("venta", "ventas", "vales", "apertura", "corte")


def user_perms(u):
    """Secciones a las que puede entrar un usuario (dict con 'rol' y 'permisos')."""
    validas = {k for k, _ in SECCIONES}
    if u["rol"] == "admin":
        return validas | {"seguridad"}
    p = u.get("permisos")
    claves = CAJERO_DEFAULT if p is None else p.split(",")
    return {k for k in claves if k in validas}
PAGOS = ["Efectivo", "Tarjeta", "Transferencia"]
PAGOS_UI = PAGOS + ["Mixto"]      # "Mixto" solo en el punto de venta

# ------------------------------------------------------------------ BASE DE DATOS
def conn():
    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.isolation_level = None  # control manual de transacciones
    c.execute("PRAGMA foreign_keys = ON")
    return c


def query(sql, params=()):
    with closing(conn()) as c:
        return c.execute(sql, params).fetchall()


def execute(sql, params=()):
    with closing(conn()) as c:
        return c.execute(sql, params).lastrowid


def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), 200_000).hex()
    return h, salt


def check_pw(pw, h, salt):
    return secrets.compare_digest(hash_pw(pw, salt)[0], h)


def init_db():
    with closing(conn()) as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS usuarios(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario TEXT UNIQUE NOT NULL,
            nombre TEXT NOT NULL,
            rol TEXT NOT NULL CHECK(rol IN ('admin','cajero')),
            pass_hash TEXT NOT NULL,
            salt TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1,
            permisos TEXT
        );
        CREATE TABLE IF NOT EXISTS productos(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE,
            nombre TEXT NOT NULL,
            descripcion TEXT DEFAULT '',
            precio_compra REAL NOT NULL DEFAULT 0,
            precio_venta REAL NOT NULL DEFAULT 0,
            stock INTEGER NOT NULL DEFAULT 0,
            stock_minimo INTEGER NOT NULL DEFAULT 5,
            etiqueta TEXT DEFAULT 'General',
            activo INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS cajas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            usuario_id INTEGER,
            apertura TEXT NOT NULL,
            fondo REAL NOT NULL DEFAULT 0,
            cierre TEXT,
            esperado REAL,
            contado REAL,
            diferencia REAL,
            cerrada_por INTEGER,
            estado TEXT NOT NULL DEFAULT 'abierta'
        );
        CREATE TABLE IF NOT EXISTS ventas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            usuario_id INTEGER,
            caja_id INTEGER,
            metodo_pago TEXT NOT NULL,
            total REAL NOT NULL,
            costo_total REAL NOT NULL DEFAULT 0,
            recibido REAL,
            cambio REAL
        );
        CREATE TABLE IF NOT EXISTS venta_items(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            venta_id INTEGER NOT NULL REFERENCES ventas(id),
            producto_id INTEGER,
            nombre TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            precio REAL NOT NULL,
            costo REAL NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS config(clave TEXT PRIMARY KEY, valor TEXT);
        CREATE TABLE IF NOT EXISTS vales(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            usuario_id INTEGER,
            caja_id INTEGER,
            referencia TEXT DEFAULT '',
            monto REAL NOT NULL,
            comision_cliente REAL NOT NULL,
            comision_terminal REAL NOT NULL,
            efectivo_entregado REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS entradas(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fecha TEXT NOT NULL,
            producto_id INTEGER,
            producto TEXT NOT NULL,
            cantidad INTEGER NOT NULL,
            costo_unitario REAL NOT NULL DEFAULT 0,
            proveedor TEXT DEFAULT '',
            referencia TEXT DEFAULT '',
            tipo TEXT NOT NULL DEFAULT 'Compra',
            usuario_id INTEGER
        );
        CREATE INDEX IF NOT EXISTS idx_ventas_fecha ON ventas(fecha);
        CREATE INDEX IF NOT EXISTS idx_entradas_fecha ON entradas(fecha);
        """)
        if "permisos" not in [r[1] for r in c.execute("PRAGMA table_info(usuarios)")]:
            c.execute("ALTER TABLE usuarios ADD COLUMN permisos TEXT")  # BD creada con versión anterior
        cols_v = [r[1] for r in c.execute("PRAGMA table_info(ventas)")]
        for col, ddl in (("tipo", "TEXT NOT NULL DEFAULT 'venta'"), ("ref_id", "INTEGER"), ("motivo", "TEXT")):
            if col not in cols_v:
                c.execute(f"ALTER TABLE ventas ADD COLUMN {col} {ddl}")
        if "ref_item_id" not in [r[1] for r in c.execute("PRAGMA table_info(venta_items)")]:
            c.execute("ALTER TABLE venta_items ADD COLUMN ref_item_id INTEGER")
        c.execute("CREATE TABLE IF NOT EXISTS venta_pagos(id INTEGER PRIMARY KEY AUTOINCREMENT,"
                  " venta_id INTEGER NOT NULL REFERENCES ventas(id), metodo TEXT NOT NULL, monto REAL NOT NULL)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_venta_pagos ON venta_pagos(venta_id)")
        c.execute("INSERT INTO venta_pagos(venta_id,metodo,monto) SELECT id, metodo_pago, total FROM ventas"
                  " WHERE id NOT IN (SELECT venta_id FROM venta_pagos)")   # ventas anteriores: un solo medio de pago
        n = c.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0]
        if n == 0:
            h, s = hash_pw("admin123")
            c.execute("INSERT INTO usuarios(usuario,nombre,rol,pass_hash,salt) VALUES(?,?,?,?,?)",
                      ("admin", "Administrador", "admin", h, s))


# ------------------------------------------------------------------ UTILIDADES
def money(v):
    return f"${(v or 0):,.2f}"


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def today():
    return datetime.now().strftime("%Y-%m-%d")


def parse_float(s, default=None):
    try:
        return float(str(s).replace("$", "").replace(",", "").strip())
    except ValueError:
        return default


def norm(s):
    s = unicodedata.normalize("NFD", str(s or "").lower())
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn")


def caja_abierta():
    r = query("SELECT * FROM cajas WHERE estado='abierta' ORDER BY id DESC LIMIT 1")
    return r[0] if r else None


def resource_path(name):
    if name in ("logo.png", "logo_panel.png", "icono.png"):      # logo elegido por el cliente
        if (DATA_DIR / "sin_logo.flag").exists():
            return str(DATA_DIR / ("_sin_" + name))
        if (DATA_DIR / name).exists():
            return str(DATA_DIR / name)
    base = getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)
    return str(Path(base) / name)


def load_logo(names, max_w, max_h):
    """Carga el primer logo que exista (de la lista names) ajustado a max_w x max_h. None si no hay."""
    for name in names:
        p = resource_path(name)
        if os.path.exists(p):
            try:
                from PIL import Image
                im = Image.open(p)
                w, h = im.size
                k = min(max_w / w, max_h / h, 2)
                return ctk.CTkImage(im, size=(max(int(w * k), 1), max(int(h * k), 1)))
            except Exception:
                continue
    return None


def get_cfg(key, default):
    r = query("SELECT valor FROM config WHERE clave=?", (key,))
    try:
        return float(r[0]["valor"]) if r else default
    except ValueError:
        return default


def set_cfg(key, val):
    execute("INSERT INTO config(clave,valor) VALUES(?,?) "
            "ON CONFLICT(clave) DO UPDATE SET valor=excluded.valor", (key, str(val)))


def open_file(path):
    try:
        os.startfile(str(path))  # Windows
    except AttributeError:
        webbrowser.open(Path(path).as_uri())


# ------------------------------------------------------------------ ENTRADAS, REPORTES Y EXCEL
def get_cfg_text(key, default=""):
    r = query("SELECT valor FROM config WHERE clave=?", (key,))
    return r[0]["valor"] if r and r[0]["valor"] is not None else default


def rollback(c):
    try:
        c.execute("ROLLBACK")
    except Exception:
        pass


def log_entrada(c, producto_id, nombre, cantidad, costo, tipo, usuario_id=None, proveedor="", referencia=""):
    """Deja un renglón en el historial de entradas (usa la conexión/transacción de quien lo llama)."""
    c.execute("""INSERT INTO entradas(fecha,producto_id,producto,cantidad,costo_unitario,proveedor,
                 referencia,tipo,usuario_id) VALUES(?,?,?,?,?,?,?,?,?)""",
              (now(), producto_id, nombre, int(cantidad), float(costo or 0), proveedor or "",
               referencia or "", tipo, usuario_id))


def _limpia(t):
    return " ".join(str(t or "").split())


def _es_mixta(t):
    return t != t.upper() and t != t.lower()


def formatear_etiqueta(texto):
    """Etiqueta nueva: si viene toda en mayúsculas o toda en minúsculas queda como 'Navidad'."""
    t = _limpia(texto)
    if not t:
        return "General"
    return t if _es_mixta(t) else t.capitalize()


def _mapa_etiquetas():
    """{clave sin mayúsculas ni acentos: grafía oficial}. Primero las predefinidas, luego las de la base."""
    mapa = {norm(e): e for e in ETIQUETAS}
    filas = query("""SELECT etiqueta, COUNT(*) n FROM productos
                     WHERE etiqueta IS NOT NULL AND TRIM(etiqueta)<>'' GROUP BY etiqueta ORDER BY n DESC""")
    for mixtas in (True, False):  # primero las que ya vienen bien escritas
        for r in filas:
            t = _limpia(r["etiqueta"])
            if _es_mixta(t) == mixtas:
                mapa.setdefault(norm(t), t if mixtas else formatear_etiqueta(t))
    return mapa


def etiqueta_canonica(texto, mapa=None):
    """GENERAL / general / ' General ' -> General (la grafía que ya existe). Vacío -> General."""
    t = _limpia(texto)
    if not t:
        return "General"
    if mapa is None:
        mapa = _mapa_etiquetas()
    return mapa.setdefault(norm(t), formatear_etiqueta(t))


def unificar_etiquetas():
    """Une una sola vez las variantes ya guardadas (GENERAL, general -> General). Si ya está limpio, no hace nada."""
    try:
        mapa = _mapa_etiquetas()
        cambios = 0
        c = conn()
        try:
            c.execute("BEGIN IMMEDIATE")
            for r in c.execute("SELECT DISTINCT etiqueta FROM productos").fetchall():
                actual = r["etiqueta"]
                nueva = etiqueta_canonica(actual, mapa)
                if nueva != actual:
                    cambios += c.execute("UPDATE productos SET etiqueta=? WHERE etiqueta IS ?",
                                         (nueva, actual)).rowcount
            c.execute("COMMIT")
        except Exception:
            rollback(c)
            raise
        finally:
            c.close()
        if cambios:
            logger.warning("Etiquetas unificadas: %s producto(s) corregidos", cambios)
    except Exception:
        logger.exception("No se pudieron unificar las etiquetas")


def save_product(prod_id, data, usuario_id=None):
    """Guarda un producto nuevo (prod_id=None) o edita uno existente. Si el stock sube, queda registrado
    como entrada. data = (codigo, nombre, descripcion, precio_compra, precio_venta, stock, stock_minimo, etiqueta)."""
    data = tuple(data[:7]) + (etiqueta_canonica(data[7]),)
    nombre, pc, stock = data[1], data[3], data[5]
    c = conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        if prod_id:
            antes = c.execute("SELECT stock FROM productos WHERE id=?", (prod_id,)).fetchone()
            c.execute("""UPDATE productos SET codigo=?,nombre=?,descripcion=?,precio_compra=?,
                         precio_venta=?,stock=?,stock_minimo=?,etiqueta=? WHERE id=?""", tuple(data) + (prod_id,))
            pid = prod_id
            dif = stock - antes["stock"] if antes else 0
            if dif > 0:
                log_entrada(c, pid, nombre, dif, pc, "Ajuste", usuario_id)
        else:
            pid = c.execute("""INSERT INTO productos(codigo,nombre,descripcion,precio_compra,precio_venta,
                               stock,stock_minimo,etiqueta) VALUES(?,?,?,?,?,?,?,?)""", tuple(data)).lastrowid
            if stock > 0:
                log_entrada(c, pid, nombre, stock, pc, "Stock inicial", usuario_id)
        c.execute("COMMIT")
        return pid
    except Exception:
        rollback(c)
        raise
    finally:
        c.close()


def registrar_entrada(producto_id, cantidad, costo, proveedor="", referencia="", actualizar_costo=True,
                      usuario_id=None):
    """Suma `cantidad` al stock del producto y deja el renglón en el historial. -> stock nuevo."""
    c = conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        p = c.execute("SELECT nombre, stock FROM productos WHERE id=? AND activo=1", (producto_id,)).fetchone()
        if not p:
            raise ValueError("El producto ya no está activo en el inventario.")
        c.execute("UPDATE productos SET stock=stock+? WHERE id=?", (cantidad, producto_id))
        if actualizar_costo:
            c.execute("UPDATE productos SET precio_compra=? WHERE id=?", (costo, producto_id))
        log_entrada(c, producto_id, p["nombre"], cantidad, costo, "Compra", usuario_id, proveedor, referencia)
        c.execute("COMMIT")
        return p["stock"] + cantidad
    except Exception:
        rollback(c)
        raise
    finally:
        c.close()


DIAS = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre",
         "Octubre", "Noviembre", "Diciembre"]
PERIODOS = ["Hoy", "Semana", "Mes", "Mes anterior", "Personalizado"]


def parse_date(s):
    try:
        return datetime.strptime(str(s).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def fmt_date(s):
    d = parse_date(s)
    return d.strftime("%d/%m/%Y") if d else ""


def period_range(nombre):
    """Fechas (inicio, fin) de un periodo predefinido. None si es «Personalizado»."""
    t = datetime.now().date()
    if nombre == "Hoy":
        return t, t
    if nombre == "Semana":  # lunes a domingo
        ini = t - timedelta(days=t.weekday())
        return ini, ini + timedelta(days=6)
    if nombre == "Mes":
        ini = t.replace(day=1)
        return ini, (ini + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    if nombre == "Mes anterior":
        fin = t.replace(day=1) - timedelta(days=1)
        return fin.replace(day=1), fin
    return None


def period_key(day, group):
    """(clave para ordenar, etiqueta) del periodo al que pertenece un día AAAA-MM-DD."""
    d = datetime.strptime(day, "%Y-%m-%d").date()
    if group == "Semana":
        ini = d - timedelta(days=d.weekday())
        fin = ini + timedelta(days=6)
        return ini.isoformat(), f"Semana {ini:%d/%m} – {fin:%d/%m/%Y}"
    if group == "Mes":
        return f"{d:%Y-%m}", f"{MESES[d.month - 1]} {d.year}"
    return day, f"{DIAS[d.weekday()]} {d:%d/%m/%Y}"


def _profit_row(g):
    ventas, costo = round(g["ventas"], 2), round(g["costo"], 2)
    gan_ventas, gan_vales = round(ventas - costo, 2), round(g["gan_vales"], 2)
    return {"periodo": g["periodo"], "tickets": g["tickets"], "ventas": ventas, "costo": costo,
            "gan_ventas": gan_ventas, "vales": g["vales"], "gan_vales": gan_vales,
            "gan_total": round(gan_ventas + gan_vales, 2),
            "margen": (gan_ventas / ventas) if ventas else 0.0}


def profit_report(d1, d2, group="Día"):
    """Ganancias entre d1 y d2 (AAAA-MM-DD), agrupadas por Día / Semana / Mes.
    Ganancia = ventas - costo de la mercancía + comisión de vales (igual que el Panel de control).
    -> (resumen: dict, filas: list[dict]); las filas van de la más reciente a la más antigua."""
    dias = {}

    def dia(d):
        return dias.setdefault(d, {"n": 0, "t": 0.0, "c": 0.0, "vn": 0, "vg": 0.0})
    for r in query("""SELECT date(fecha) d, COALESCE(SUM(CASE WHEN total > 0 THEN 1 ELSE 0 END),0) n, COALESCE(SUM(total),0) t, COALESCE(SUM(costo_total),0) c
                      FROM ventas WHERE date(fecha) BETWEEN ? AND ? GROUP BY date(fecha)""", (d1, d2)):
        x = dia(r["d"])
        x["n"], x["t"], x["c"] = r["n"], r["t"], r["c"]
    for r in query("""SELECT date(fecha) d, COUNT(*) n,
                             COALESCE(SUM(comision_cliente - comision_terminal),0) g
                      FROM vales WHERE date(fecha) BETWEEN ? AND ? GROUP BY date(fecha)""", (d1, d2)):
        x = dia(r["d"])
        x["vn"], x["vg"] = r["n"], r["g"]
    grupos = {}
    for d, x in dias.items():
        k, label = period_key(d, group)
        g = grupos.setdefault(k, {"periodo": label, "tickets": 0, "ventas": 0.0, "costo": 0.0,
                                  "vales": 0, "gan_vales": 0.0})
        g["tickets"] += x["n"]
        g["ventas"] += x["t"]
        g["costo"] += x["c"]
        g["vales"] += x["vn"]
        g["gan_vales"] += x["vg"]
    filas = [_profit_row(grupos[k]) for k in sorted(grupos, reverse=True)]
    tot = {"periodo": "TOTAL", "tickets": 0, "ventas": 0.0, "costo": 0.0, "vales": 0, "gan_vales": 0.0}
    for g in grupos.values():
        for k in ("tickets", "ventas", "costo", "vales", "gan_vales"):
            tot[k] += g[k]
    resumen = _profit_row(tot)
    resumen["ticket_prom"] = round(resumen["ventas"] / resumen["tickets"], 2) if resumen["tickets"] else 0.0
    return resumen, filas


def sales_ranking(d1, d2, incluir_servicios=False, incluir_sin_ventas=True):
    """Piezas, ingresos y ganancia de cada producto entre d1 y d2 -> lista de dicts sin ordenar.
    Los servicios (copias, impresiones…) no tienen producto: solo cuentan si se piden.
    Con incluir_sin_ventas se agregan los productos activos que no se vendieron (0 piezas)."""
    filtro = "" if incluir_servicios else "AND vi.producto_id IS NOT NULL"
    filas, vendidos = [], set()
    for r in query(f"""SELECT vi.producto_id pid, COALESCE(MAX(p.nombre), MAX(vi.nombre)) nombre,
                              SUM(vi.cantidad) piezas, SUM(vi.cantidad * vi.precio) ingresos,
                              SUM(vi.cantidad * (vi.precio - vi.costo)) ganancia, MAX(p.stock) stock
                       FROM venta_items vi JOIN ventas v ON v.id = vi.venta_id
                       LEFT JOIN productos p ON p.id = vi.producto_id
                       WHERE date(v.fecha) BETWEEN ? AND ? {filtro}
                       GROUP BY COALESCE(vi.producto_id, 'srv:' || vi.nombre)""", (d1, d2)):
        if r["pid"] is not None:
            vendidos.add(r["pid"])
        filas.append({"nombre": r["nombre"], "piezas": r["piezas"], "ingresos": round(r["ingresos"], 2),
                      "ganancia": round(r["ganancia"], 2), "stock": r["stock"]})
    if incluir_sin_ventas:
        for p in query("SELECT id, nombre, stock FROM productos WHERE activo=1"):
            if p["id"] not in vendidos:
                filas.append({"nombre": p["nombre"], "piezas": 0, "ingresos": 0.0, "ganancia": 0.0,
                              "stock": p["stock"]})
    return filas


MONEY_FMT = '"$"#,##0.00'


def write_xlsx(path, sheets):
    """Escribe un libro de Excel. Cada hoja es un dict: name, title, info[], headers[], rows[[...]],
    fmts[] (formato de número por columna), widths[] y total[] (renglón de totales, opcional)."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    for sh in sheets:
        ws = wb.create_sheet(sh["name"][:31])
        ws.sheet_view.showGridLines = False
        ws.cell(1, 1, sh["title"]).font = Font(bold=True, size=15, color="312E81")
        r = 2
        for line in sh.get("info", []):
            ws.cell(r, 1, line).font = Font(size=10, color="6B7280")
            r += 1
        r += 1
        head, ncol = r, len(sh["headers"])
        for j, h in enumerate(sh["headers"], 1):
            cell = ws.cell(head, j, h)
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="4F46E5")
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.row_dimensions[head].height = 24
        fmts = sh.get("fmts") or [None] * ncol
        for row in sh["rows"]:
            r += 1
            for j, v in enumerate(row, 1):
                cell = ws.cell(r, j, v)
                if fmts[j - 1]:
                    cell.number_format = fmts[j - 1]
        last = r
        if sh.get("total"):
            r += 1
            for j, v in enumerate(sh["total"], 1):
                cell = ws.cell(r, j, v)
                cell.font = Font(bold=True)
                cell.border = Border(top=Side(style="medium", color="4F46E5"))
                if fmts[j - 1] and v not in (None, ""):
                    cell.number_format = fmts[j - 1]
        ws.freeze_panes = ws.cell(head + 1, 1)
        if sh["rows"]:
            ws.auto_filter.ref = f"A{head}:{get_column_letter(ncol)}{last}"
        for j, w in enumerate(sh.get("widths") or [], 1):
            ws.column_dimensions[get_column_letter(j)].width = w
    wb.save(path)


def read_log(max_bytes=200_000):
    """Final del archivo de errores (lo más reciente al final). '' si no hay nada."""
    try:
        with open(LOG_PATH, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(size - max_bytes, 0))
            data = f.read()
    except OSError:
        return ""
    txt = data.decode("utf-8", errors="replace")
    if size > max_bytes:
        txt = txt.split("\n", 1)[-1]  # descarta la línea cortada al inicio
    return txt.strip()


def clear_log():
    """Vacía el registro de errores (incluidas las copias rotadas)."""
    for h in logger.handlers:
        if isinstance(h, RotatingFileHandler) and h.stream:
            h.acquire()
            try:
                h.stream.seek(0)
                h.stream.truncate()
            except OSError:
                pass
            finally:
                h.release()
    for i in (1, 2):
        LOG_PATH.with_name(f"{LOG_PATH.name}.{i}").unlink(missing_ok=True)


# ------------------------------------------------------------------ COMPROBANTES (HTML imprimible)
TICKET_CSS = """
body{font-family:'Courier New',monospace;width:300px;margin:10px auto;color:#000;font-size:13px}
h1{font-size:18px;text-align:center;margin:0}.c{text-align:center}.s{font-size:11px;color:#444}
table{width:100%;border-collapse:collapse}td{padding:2px 0;vertical-align:top}.r{text-align:right}
hr{border:none;border-top:1px dashed #000;margin:8px 0}.t{font-size:17px;font-weight:bold}
.logo{display:block;margin:0 auto 4px;width:120px;height:auto}
@media print{@page{margin:4mm}}
"""

_LOGO_B64 = None


def _ruta_logo_ticket():
    """Para el ticket usa logo_ticket.png (versión clara, no sale negra en la impresora térmica).
    Solo se respeta otro logo si el cliente lo eligió en la configuración del negocio (marca logo_propio.flag)
    o si quitó el logo; un logo.png viejo guardado en la carpeta de datos NO cuenta como elección."""
    propio = (DATA_DIR / "logo_propio.flag").exists() or (DATA_DIR / "sin_logo.flag").exists()
    if not propio:
        p = resource_path("logo_ticket.png")
        if os.path.exists(p):
            return p
        logger.warning("No se encontró logo_ticket.png: el ticket usará logo.png (puede salir oscuro)")
    return resource_path("logo.png")


def ticket_logo():
    """<img> con el logo del ticket incrustado (base64): el ticket no depende de archivos externos."""
    global _LOGO_B64
    if _LOGO_B64 is None:
        _LOGO_B64 = ""
        p = _ruta_logo_ticket()
        if os.path.exists(p):
            try:
                import base64
                import io
                from PIL import Image
                im = Image.open(p).convert("RGBA")
                im.thumbnail((240, 240))
                fondo = Image.new("RGBA", im.size, (255, 255, 255, 255))   # transparencia -> blanco (no negro)
                im = Image.alpha_composite(fondo, im).convert("RGB")
                buf = io.BytesIO()
                im.save(buf, "PNG", optimize=True)
                _LOGO_B64 = base64.b64encode(buf.getvalue()).decode()
            except Exception:
                _LOGO_B64 = ""
    return f'<img class="logo" src="data:image/png;base64,{_LOGO_B64}">' if _LOGO_B64 else ""


def ticket_encabezado():
    """Nombre, dirección y teléfono del negocio para la parte de arriba de los tickets."""
    partes = []
    if NEGOCIO_DIRECCION:
        partes.append("Dirección: " + html.escape(NEGOCIO_DIRECCION))
    if NEGOCIO_TEL:
        partes.append("Tel: " + html.escape(NEGOCIO_TEL))
    return (ticket_logo() + f"<h1>{html.escape(NEGOCIO_NOMBRE)}</h1>"
            + ('<p class="c">' + "<br>".join(partes) + "</p>" if partes else ""))


def _banner_reimpresion(reimpresion):
    """Leyenda que se imprime arriba de cualquier comprobante reimpreso."""
    if not reimpresion:
        return ""
    return f'<p class="c"><b>*** REIMPRESIÓN ***</b><br><span class="s">Reimpreso: {now()}</span></p><hr>'


def build_ticket(venta_id, reimpresion=False):
    """Ticket de venta. En devoluciones y cancelaciones salen DOS copias: la del cliente y la del negocio,
    esta última con líneas de firma para conservarla firmada. Si es reimpresión lo dice arriba."""
    v = query("""SELECT v.*, COALESCE(u.nombre,'-') cajero FROM ventas v
                 LEFT JOIN usuarios u ON u.id=v.usuario_id WHERE v.id=?""", (venta_id,))[0]
    items = query("SELECT * FROM venta_items WHERE venta_id=?", (venta_id,))
    rows = "".join(
        f"<tr><td>{it['cantidad']} x {html.escape(it['nombre'])}</td>"
        f"<td class='r'>{money(it['cantidad'] * it['precio'])}</td></tr>" for it in items)
    pagos_t = query("SELECT metodo, monto FROM venta_pagos WHERE venta_id=? ORDER BY id", (venta_id,))
    es_dev = v["tipo"] != "venta"
    extra = ""
    if v["metodo_pago"] == "Mixto":
        extra = "".join(f"<tr><td>&nbsp;&nbsp;{p['metodo']}</td><td class='r'>{money(p['monto'])}</td></tr>"
                        for p in pagos_t)
    if not es_dev and any(p["metodo"] == "Efectivo" for p in pagos_t):
        extra += (f"<tr><td>Efectivo recibido</td><td class='r'>{money(v['recibido'])}</td></tr>"
                  f"<tr><td>Cambio</td><td class='r'>{money(v['cambio'])}</td></tr>")
    pago_lbl = "Reembolso en" if es_dev else "Pago"
    banner = _banner_reimpresion(reimpresion)
    tipo_html = ""
    if es_dev:
        motivo = (v["motivo"] or "").strip() if "motivo" in v.keys() else ""
        tipo_html = (f'<p class="c"><b>{"CANCELACIÓN" if v["tipo"] == "cancelacion" else "DEVOLUCIÓN"}</b>'
                     f'<br>Ref. venta {v["ref_id"]:06d}'
                     + (f"<br>Motivo: {html.escape(motivo)}" if motivo else "") + "</p><hr>")

    def hoja(marca="", pie='<p class="c">¡Gracias por su compra!</p>'):
        return f"""{ticket_encabezado()}<hr>{banner}{marca}{tipo_html}
<p class="s">Folio: {venta_id:06d}<br>Fecha: {v['fecha']}<br>Atendió: {html.escape(v['cajero'])}</p><hr>
<table>{rows}</table><hr>
<table><tr class="t"><td>TOTAL ({MONEDA})</td><td class="r">{money(v['total'])}</td></tr>
<tr><td>{pago_lbl}</td><td class="r">{v['metodo_pago']}</td></tr>{extra}</table><hr>
{pie}"""

    if es_dev:
        firmas = ('<p class="c s"><br><br>_____________________________<br>Firma del cliente<br>(recibí conforme)</p>'
                  f'<p class="c s"><br><br>_____________________________<br>Firma del cajero<br>{html.escape(v["cajero"])}</p>'
                  '<p class="c s">Conservar firmada</p>')
        cuerpo = ('<div style="page-break-after:always">'
                  + hoja('<p class="c"><b>-- COPIA CLIENTE --</b></p>', '<p class="c">¡Gracias por su preferencia!</p>')
                  + "</div>"
                  + hoja('<p class="c"><b>-- COPIA NEGOCIO --</b></p>', firmas))
    else:
        cuerpo = hoja()
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Ticket {venta_id:06d}</title>
<style>{TICKET_CSS}</style></head><body>
{cuerpo}
<script>window.onload=function(){{window.print()}}</script></body></html>"""
    path = TICKETS_DIR / f"ticket_{venta_id:06d}.html"
    path.write_text(doc, encoding="utf-8")
    return path


def build_corte(caja_id, reimpresion=False):
    c = query("""SELECT c.*, COALESCE(u.nombre,'-') cajero FROM cajas c
                 LEFT JOIN usuarios u ON u.id=c.usuario_id WHERE c.id=?""", (caja_id,))[0]
    pagos = {r["m"]: (r["n"], r["t"]) for r in query(
        "SELECT p.metodo m, COUNT(DISTINCT CASE WHEN p.monto > 0 THEN p.venta_id END) n, SUM(p.monto) t"
        " FROM venta_pagos p JOIN ventas v ON v.id = p.venta_id WHERE v.caja_id=? GROUP BY p.metodo",
        (caja_id,))}
    filas = "".join(
        f"<tr><td>{m} ({pagos.get(m, (0, 0))[0]})</td><td class='r'>{money(pagos.get(m, (0, 0))[1])}</td></tr>"
        for m in PAGOS)
    total = sum(p[1] or 0 for p in pagos.values())
    vl = query("SELECT COALESCE(SUM(efectivo_entregado),0) e FROM vales WHERE caja_id=?", (caja_id,))[0]["e"]
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Corte {caja_id:05d}</title>
<style>{TICKET_CSS}</style></head><body>
{ticket_encabezado()}{_banner_reimpresion(reimpresion)}<p class="c">CORTE DE CAJA #{caja_id:05d}</p><hr>
<p class="s">Cajero: {html.escape(c['cajero'])}<br>Apertura: {c['apertura']}<br>Cierre: {c['cierre']}</p><hr>
<table><tr><td>Fondo inicial</td><td class="r">{money(c['fondo'])}</td></tr>{filas}
<tr class="t"><td>Total ventas</td><td class="r">{money(total)}</td></tr>
<tr><td>Vales (efectivo entregado)</td><td class="r">-{money(vl)}</td></tr></table><hr>
<table><tr><td>Efectivo esperado</td><td class="r">{money(c['esperado'])}</td></tr>
<tr><td>Efectivo contado</td><td class="r">{money(c['contado'])}</td></tr>
<tr class="t"><td>Diferencia</td><td class="r">{money(c['diferencia'])}</td></tr></table>
<script>window.onload=function(){{window.print()}}</script></body></html>"""
    path = TICKETS_DIR / f"corte_{caja_id:05d}.html"
    path.write_text(doc, encoding="utf-8")
    return path


def build_apertura(caja_id):
    """Comprobante de apertura de caja (fondo inicial del turno), en formato ticket."""
    c = query("""SELECT c.*, COALESCE(u.nombre,'-') cajero FROM cajas c
                 LEFT JOIN usuarios u ON u.id=c.usuario_id WHERE c.id=?""", (caja_id,))[0]
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Apertura {caja_id:05d}</title>
<style>{TICKET_CSS}</style></head><body>
{ticket_encabezado()}{_banner_reimpresion(True)}<p class="c">APERTURA DE CAJA #{caja_id:05d}</p><hr>
<p class="s">Cajero: {html.escape(c['cajero'])}<br>Apertura: {c['apertura']}</p><hr>
<table><tr class="t"><td>Fondo inicial</td><td class="r">{money(c['fondo'])}</td></tr></table><hr>
<p class="c s"><br>_____________________________<br>Firma del cajero</p>
<script>window.onload=function(){{window.print()}}</script></body></html>"""
    TICKETS_DIR.mkdir(parents=True, exist_ok=True)
    path = TICKETS_DIR / f"apertura_{caja_id:05d}.html"
    path.write_text(doc, encoding="utf-8")
    return path


# ------------------------------------------------------------------ IMPORTAR PRODUCTOS (Excel / CSV)
FIELD_ALIASES = {
    "codigo": {"codigo", "codigodebarras", "codbarras", "barcode", "sku", "clave", "ean", "upc"},
    "nombre": {"nombre", "producto", "articulo", "nombredelproducto", "item"},
    "descripcion": {"descripcion", "detalle", "descripciondelproducto"},
    "precio_compra": {"preciocompra", "preciodecompra", "costo", "preciocosto", "costoproveedor", "compra"},
    "precio_venta": {"precioventa", "preciodeventa", "precio", "preciopublico", "venta", "pvp"},
    "stock": {"stock", "existencia", "existencias", "cantidad", "inventario", "piezas"},
    "stock_minimo": {"stockminimo", "minimo", "stockmin", "min"},
    "etiqueta": {"etiqueta", "temporada", "categoria", "etiquetatemporada"},
}
FIELD_LABELS = {"codigo": "Código", "nombre": "Nombre", "descripcion": "Descripción",
                "precio_compra": "Precio compra", "precio_venta": "Precio venta", "stock": "Stock",
                "stock_minimo": "Stock mínimo", "etiqueta": "Etiqueta"}
IMPORT_MODES = ["Actualizar existentes", "Sumar al stock", "Omitir existentes"]


def cell_text(v):
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v).strip()


def cell_num(v):
    """-> (valor, ok). Celda vacía = (None, True)."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return None, True
    if isinstance(v, bool):
        return None, False
    if isinstance(v, (int, float)):
        return float(v), True
    x = parse_float(v)
    return x, x is not None


def read_table(path):
    ext = Path(path).suffix.lower()
    if ext in (".xlsx", ".xlsm"):
        from openpyxl import load_workbook
        wb = load_workbook(path, read_only=True, data_only=True)
        try:
            hoja = wb["Productos"] if "Productos" in wb.sheetnames else wb.active
            return [list(r) for r in hoja.iter_rows(values_only=True)]
        finally:
            wb.close()
    if ext == ".csv":
        for enc in ("utf-8-sig", "latin-1"):
            try:
                with open(path, newline="", encoding=enc) as f:
                    sample = f.read(4096)
                    f.seek(0)
                    try:
                        dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
                    except csv.Error:
                        dialect = csv.excel
                    return [r for r in csv.reader(f, dialect)]
            except UnicodeDecodeError:
                continue
    raise ValueError("Formato no compatible. Abre tu archivo en Excel y guárdalo como .xlsx o .csv")


def parse_products(table):
    """-> (filas_validas, errores[(fila, motivo)], columnas_reconocidas)"""
    if not table:
        raise ValueError("El archivo está vacío")
    # Busca la fila de encabezados en las primeras 15 filas (así también sirve el archivo de "Exportar Excel",
    # que trae un título arriba).
    col, ini = {}, 0
    for k, fila in enumerate(table[:15]):
        c = {}
        for i, h in enumerate(fila):
            key = re.sub(r"[^a-z0-9]", "", norm(cell_text(h)))
            for field, names in FIELD_ALIASES.items():
                if key in names and field not in c:
                    c[field] = i
        if "nombre" in c:
            col, ini = c, k
            break
    if "nombre" not in col:
        raise ValueError("No encontré la columna «Nombre». Revisa que los encabezados estén en las primeras filas.")
    rows, errors, seen_codes, seen_names = [], [], set(), set()
    for n, r in enumerate(table[ini + 1:], start=ini + 2):
        if all(cell_text(c) == "" for c in r):
            continue

        def get(f):
            return r[col[f]] if f in col and col[f] < len(r) else None
        nombre = cell_text(get("nombre"))
        if not nombre:
            if cell_text(get("codigo")).upper() == "TOTAL":  # renglón de totales del archivo exportado
                continue
            errors.append((n, "Falta el nombre"))
            continue
        item = {"_fila": n, "nombre": nombre, "codigo": cell_text(get("codigo")) or None}
        if item["codigo"]:
            if item["codigo"] in seen_codes:
                errors.append((n, f"Código repetido en el archivo ({item['codigo']})"))
                continue
            seen_codes.add(item["codigo"])
        else:
            if norm(nombre) in seen_names:
                errors.append((n, f"Nombre repetido sin código ({nombre})"))
                continue
            seen_names.add(norm(nombre))
        bad = None
        for f in ("precio_compra", "precio_venta"):
            if f in col:
                v, ok = cell_num(get(f))
                if not ok or (v is not None and v < 0):
                    bad = f"{FIELD_LABELS[f]} inválido"
                    break
                if v is not None:
                    item[f] = v
        if not bad:
            for f in ("stock", "stock_minimo"):
                if f in col:
                    v, ok = cell_num(get(f))
                    if not ok or (v is not None and (v < 0 or not float(v).is_integer())):
                        bad = f"{FIELD_LABELS[f]} debe ser un entero mayor o igual a 0"
                        break
                    if v is not None:
                        item[f] = int(v)
        if bad:
            errors.append((n, bad))
            continue
        for f in ("descripcion", "etiqueta"):
            if f in col and cell_text(get(f)):
                item[f] = cell_text(get(f))
        rows.append(item)
    return rows, errors, [FIELD_LABELS[f] for f in FIELD_LABELS if f in col]


def build_plan(rows):
    """Empareja cada fila con un producto existente (por código; sin código, por nombre)."""
    by_code, by_name = {}, {}
    for p in query("SELECT * FROM productos ORDER BY activo DESC"):
        if p["codigo"]:
            by_code[p["codigo"]] = p
        by_name.setdefault(norm(p["nombre"]), p)
    plan, errors = [], []
    for it in rows:
        m = by_code.get(it["codigo"]) if it["codigo"] else by_name.get(norm(it["nombre"]))
        if m is None and it.get("precio_venta") is None:
            errors.append((it["_fila"], "Producto nuevo sin precio de venta"))
            continue
        plan.append((it, m))
    return plan, errors


def apply_import(plan, mode, usuario_id=None):
    nuevos = actualizados = omitidos = 0
    mapa = _mapa_etiquetas()
    c = conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        for it, m in plan:
            if m is None:
                cur = c.execute("""INSERT INTO productos(codigo,nombre,descripcion,precio_compra,precio_venta,
                             stock,stock_minimo,etiqueta) VALUES(?,?,?,?,?,?,?,?)""",
                                (it["codigo"], it["nombre"], it.get("descripcion", ""), it.get("precio_compra", 0),
                                 it["precio_venta"], it.get("stock", 0), it.get("stock_minimo", 5),
                                 etiqueta_canonica(it.get("etiqueta"), mapa)))
                nuevos += 1
                if it.get("stock", 0) > 0:
                    log_entrada(c, cur.lastrowid, it["nombre"], it["stock"], it.get("precio_compra", 0),
                                "Importación", usuario_id)
            elif mode == "Omitir existentes":
                omitidos += 1
            else:
                actual = c.execute("SELECT stock, precio_compra FROM productos WHERE id=?", (m["id"],)).fetchone()
                sets, vals = ["activo=1"], []
                for f in ("nombre", "descripcion", "precio_compra", "precio_venta", "stock_minimo", "etiqueta"):
                    if f in it:
                        sets.append(f"{f}=?")
                        vals.append(etiqueta_canonica(it[f], mapa) if f == "etiqueta" else it[f])
                if "stock" in it:
                    sets.append("stock=stock+?" if mode == "Sumar al stock" else "stock=?")
                    vals.append(it["stock"])
                c.execute(f"UPDATE productos SET {', '.join(sets)} WHERE id=?", vals + [m["id"]])
                if "stock" in it and actual:
                    dif = it["stock"] if mode == "Sumar al stock" else it["stock"] - actual["stock"]
                    if dif > 0:
                        log_entrada(c, m["id"], it["nombre"], dif, it.get("precio_compra", actual["precio_compra"]),
                                    "Importación", usuario_id)
                actualizados += 1
        c.execute("COMMIT")
    except Exception:
        try:
            c.execute("ROLLBACK")
        except Exception:
            pass
        raise
    finally:
        c.close()
    return nuevos, actualizados, omitidos


def create_template():
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment
    wb = Workbook()
    ws = wb.active
    ws.title = "Productos"
    heads = ["Código de barras", "Nombre", "Descripción", "Precio compra", "Precio venta",
             "Stock", "Stock mínimo", "Etiqueta"]
    ws.append(heads)
    ws.append(["7501234567890", "Cuaderno profesional 100 hojas", "Raya, pasta dura", 32, 55, 20, 5,
               "Regreso a clases"])
    ws.append(["", "Lápiz HB", "", 3, 7, 100, 20, "General"])
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="4F46E5")
        cell.alignment = Alignment(horizontal="center")
    for letter, w in zip("ABCDEFGH", (20, 38, 28, 15, 14, 10, 14, 20)):
        ws.column_dimensions[letter].width = w
    for r in range(2, 1002):
        ws.cell(r, 1).number_format = "@"  # texto, para no perder ceros de los códigos
    # Hoja "Etiquetas": la lista que alimenta el desplegable. Para agregar una nueva, se escribe al final.
    from openpyxl.worksheet.datavalidation import DataValidation
    le = wb.create_sheet("Etiquetas")
    le["A1"] = "Etiquetas"
    le["A1"].font = Font(bold=True, color="FFFFFF")
    le["A1"].fill = PatternFill("solid", fgColor="4F46E5")
    le["A1"].alignment = Alignment(horizontal="center")
    for i, e in enumerate(sorted(set(_mapa_etiquetas().values()), key=norm), start=2):
        le.cell(i, 1, e)
    le["C1"] = "Para agregar una etiqueta nueva, escríbela debajo de la última de la columna A."
    le["C1"].font = Font(italic=True, color="6B7280")
    le.column_dimensions["A"].width = 26
    dv = DataValidation(type="list", allow_blank=True, showErrorMessage=False,
                        formula1="OFFSET(Etiquetas!$A$2,0,0,MAX(1,COUNTA(Etiquetas!$A$2:$A$300)),1)")
    ws.add_data_validation(dv)
    dv.add("H2:H1001")
    path = DATA_DIR / "plantilla_productos.xlsx"
    wb.save(path)
    return path


# ------------------------------------------------------------------ RESPALDOS Y RESTAURACIÓN
REQUIRED_TABLES = {"usuarios", "productos", "ventas", "venta_items", "cajas"}


def _ro_uri(path):
    return Path(path).resolve().as_uri() + "?mode=ro"


def backup_to(dest):
    with closing(conn()) as src, closing(sqlite3.connect(str(dest))) as dst:
        src.backup(dst)


def validate_backup(path):
    """-> (ok, mensaje). Revisa que el archivo sea una base de datos válida de este sistema."""
    try:
        with closing(sqlite3.connect(_ro_uri(path), uri=True)) as c:
            if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                return False, "El archivo está dañado."
            tablas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not REQUIRED_TABLES <= tablas:
                return False, "Este archivo no es un respaldo de Papelería Anny."
            if c.execute("SELECT COUNT(*) FROM usuarios WHERE rol='admin' AND activo=1").fetchone()[0] < 1:
                return False, "El respaldo no tiene ningún administrador activo."
    except sqlite3.Error:
        return False, "No se pudo leer el archivo como base de datos."
    return True, "OK"


def restore_from(path):
    """Reemplaza la base actual por el respaldo. Antes guarda una copia de lo que hay ahora."""
    ok, msg = validate_backup(path)
    if not ok:
        raise ValueError(msg)
    if DB_PATH.exists():
        if Path(path).resolve() == DB_PATH.resolve():
            raise ValueError("Elige un archivo de respaldo, no la base de datos actual.")
        try:
            backup_to(BACKUP_DIR / f"antes_de_restaurar_{datetime.now():%Y%m%d_%H%M%S}.db")
        except sqlite3.DatabaseError:
            pass  # la base actual está dañada: no hay nada que conservar
    with closing(sqlite3.connect(_ro_uri(path), uri=True)) as src, closing(conn()) as dst:
        src.backup(dst)
    init_db()  # por si el respaldo viene de una versión anterior del sistema


def auto_backup(keep=15):
    """Una copia automática por día al abrir el programa; conserva las últimas `keep`."""
    dest = BACKUP_DIR / f"auto_{datetime.now():%Y%m%d}.db"
    try:
        if not dest.exists():
            backup_to(dest)
        for old in sorted(BACKUP_DIR.glob("auto_*.db"))[:-keep]:
            old.unlink(missing_ok=True)
    except Exception:
        logger.exception("No se pudo crear el respaldo automático")
        dest.unlink(missing_ok=True) if dest.exists() and not validate_backup(dest)[0] else None


def recover_if_corrupt():
    """Si la base está dañada al abrir el programa, ofrece restaurar el respaldo más reciente."""
    if not DB_PATH.exists():
        return
    try:
        with closing(conn()) as c:
            if c.execute("PRAGMA quick_check").fetchone()[0] == "ok":
                return
    except sqlite3.DatabaseError:
        pass
    from tkinter import messagebox
    root = tk.Tk()
    root.withdraw()
    try:
        cands = [p for p in sorted(BACKUP_DIR.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
                 if validate_backup(p)[0]]
        if not cands:
            messagebox.showerror(APP_NAME, "La base de datos está dañada y no hay respaldos válidos en:\n"
                                 f"{BACKUP_DIR}\n\nSi tienes una copia en una USB, pégala en esa carpeta "
                                 "y vuelve a abrir el programa.")
            sys.exit(1)
        best = cands[0]
        fecha = datetime.fromtimestamp(best.stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        if not messagebox.askyesno(APP_NAME, "La base de datos está dañada.\n\n¿Restaurar el respaldo más reciente?"
                                   f"\n\n{best.name}\n(guardado el {fecha})\n\n"
                                   "Se perderán las ventas hechas después de esa fecha."):
            sys.exit(0)
        DB_PATH.replace(DB_PATH.with_name(f"papeleria_anny_danada_{datetime.now():%Y%m%d_%H%M%S}.db"))
        restore_from(best)
        messagebox.showinfo(APP_NAME, "Base de datos restaurada correctamente.")
    finally:
        root.destroy()


# ------------------------------------------------------------------ COMPONENTES UI
def style_tree():
    s = ttk.Style()
    s.theme_use("clam")
    surf, txt, muted, line = (real_color(c) for c in (SURFACE, DARK, GRAY, BORDER))
    # tamaños en píxeles (negativos en Tk) para que sigan la escala de la pantalla
    s.configure("Treeview", rowheight=px(30), font=("Segoe UI", -px(14)), background=surf,
                fieldbackground=surf, foreground=txt, borderwidth=0)
    s.configure("Treeview.Heading", font=("Segoe UI", -px(14), "bold"), background=real_color(TINT),
                foreground=real_color(TINT_TEXT), relief="flat", padding=px(5))
    s.map("Treeview", background=[("selected", real_color(PRIMARY))], foreground=[("selected", "white")])
    s.map("Treeview.Heading", background=[("active", real_color(TINT_HOVER))])
    s.configure("Vertical.TScrollbar", background=line, troughcolor=surf, bordercolor=surf,
                arrowcolor=muted, lightcolor=surf, darkcolor=surf)
    s.map("Vertical.TScrollbar", background=[("active", real_color(BORDER_HOVER))])


def make_tree(parent, cols, height=10):
    """cols: [(key, encabezado, ancho, anchor)] -> (frame, tree)"""
    box = ctk.CTkFrame(parent, fg_color=SURFACE, corner_radius=12)
    box.grid_rowconfigure(0, weight=1)
    box.grid_columnconfigure(0, weight=1)
    tree = ttk.Treeview(box, columns=[c[0] for c in cols], show="headings",
                        height=height, selectmode="browse")
    for key, head, width, anchor in cols:
        tree.heading(key, text=head)
        tree.column(key, width=px(width), minwidth=px(50), anchor=anchor)
    base = {c[0]: c[2] for c in cols}

    def _repartir(e=None):
        total = tree.winfo_width() - 4
        if total > 100:
            suma = sum(base.values())
            for k, w in base.items():
                tree.column(k, width=max(40, int(total * w / suma)), stretch=False)
    tree.bind("<Configure>", _repartir, add="+")
    sb = ttk.Scrollbar(box, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=sb.set)
    tree.grid(row=0, column=0, sticky="nsew", padx=(8, 0), pady=8)
    sb.grid(row=0, column=1, sticky="ns", pady=8, padx=(0, 4))
    tree.tag_configure("red", foreground=RED)
    tree.tag_configure("amber", foreground=AMBER)
    tree.tag_configure("off", foreground="#9CA3AF")
    return box, tree


def btn(parent, text, command, color=PRIMARY, hover=PRIMARY_DARK, **kw):
    kw.setdefault("height", 38)
    kw.setdefault("corner_radius", 10)
    kw.setdefault("font", ("Segoe UI", 13, "bold"))
    return ctk.CTkButton(parent, text=text, command=command, fg_color=color,
                         hover_color=hover, **kw)


def btn_light(parent, text, command, **kw):
    return btn(parent, text, command, color=BORDER, hover=BORDER_HOVER, text_color=DARK, **kw)


def toast(widget, text, kind="ok"):
    color = {"ok": GREEN, "error": RED, "warn": AMBER}[kind]
    top = widget.winfo_toplevel()
    lbl = ctk.CTkLabel(top, text=f"   {text}   ", fg_color=color, text_color="white",
                       corner_radius=10, height=46, font=("Segoe UI", 15, "bold"))
    lbl.place(relx=0.985, y=18, anchor="ne")
    lbl.lift()
    top.after(3200, lbl.destroy)


class Modal(ctk.CTkToplevel):
    def __init__(self, parent, title, w=460, h=400):
        super().__init__(parent)
        top = parent.winfo_toplevel()
        self.title(title)
        self.configure(fg_color=SURFACE)
        self.resizable(False, False)
        top.update_idletasks()
        try:
            esc = float(self._get_window_scaling())
        except Exception:
            esc = 1.0
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w = int(min(w, (sw - 40) / esc))          # nunca más grande que la pantalla
        h = int(min(h, (sh - 100) / esc))
        x = max(0, int((sw - w * esc) // 2))
        y = max(0, int((sh - h * esc) // 2) - 20)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.transient(top)
        self.after(200, self._grab)
        self.after(300, self._icon)

    def _icon(self):
        p = resource_path("icono.ico")
        if os.path.exists(p):
            try:
                self.iconbitmap(p)
            except tk.TclError:
                pass

    def _grab(self):
        try:
            self.grab_set()
            self.focus_force()
        except tk.TclError:
            pass

    def title_label(self, text):
        ctk.CTkLabel(self, text=text, font=("Segoe UI", 20, "bold"), text_color=DARK
                     ).pack(anchor="w", padx=28, pady=(22, 8))

    def field(self, label, value="", show=None, parent=None, width=None):
        p = parent or self
        f = ctk.CTkFrame(p, fg_color="transparent")
        ctk.CTkLabel(f, text=label, font=("Segoe UI", 12, "bold"), text_color=GRAY
                     ).pack(anchor="w")
        e = ctk.CTkEntry(f, height=38, show=show, font=("Segoe UI", 13), width=width or 200)
        e.pack(fill="x", pady=(2, 0))
        if value not in (None, ""):
            e.insert(0, str(value))
        return f, e


def alert(parent, title, msg, kind="error"):
    icon, color = {"error": ("⛔", RED), "warn": ("⚠️", AMBER), "ok": ("✅", GREEN)}[kind]
    m = Modal(parent, title, 440, 250)
    ctk.CTkLabel(m, text=icon, font=("Segoe UI", 40)).pack(pady=(18, 0))
    ctk.CTkLabel(m, text=msg, font=("Segoe UI", 16, "bold"), text_color=color,
                 wraplength=390, justify="center").pack(pady=8, padx=20)
    b = btn(m, "Entendido", m.destroy, width=160)
    b.pack(pady=8)
    m.bind("<Return>", lambda e: m.destroy())
    m.after(250, b.focus_set)


def confirm(parent, title, msg, on_yes, yes_text="Confirmar", color=RED, h=230):
    m = Modal(parent, title, 440, h)
    ctk.CTkLabel(m, text=title, font=("Segoe UI", 19, "bold"), text_color=DARK).pack(pady=(24, 6))
    ctk.CTkLabel(m, text=msg, font=("Segoe UI", 13), text_color=GRAY, wraplength=390).pack(padx=20)
    row = ctk.CTkFrame(m, fg_color="transparent")
    row.pack(pady=24)
    btn_light(row, "Cancelar", m.destroy, width=130).pack(side="left", padx=6)
    btn(row, yes_text, lambda: (m.destroy(), on_yes()), color=color, hover=color,
        width=150).pack(side="left", padx=6)


def auto_scan(entry, callback, min_len=6, gap_ms=40, idle_ms=150):
    """Si el texto entra tan rápido como lo hace un lector de códigos, llama a `callback` solo, sin esperar
    el Enter. Si el lector ya manda Enter, ese Enter se atiende primero y esto no hace nada."""
    st = {"t": [], "job": None}

    def reset():
        st["t"] = []
        if st["job"]:
            entry.after_cancel(st["job"])
            st["job"] = None

    def check():
        st["job"] = None
        t, st["t"] = st["t"], []
        if len(t) >= min_len and (t[-1] - t[0]) / (len(t) - 1) < gap_ms and entry.get().strip():
            callback()

    def press(e):
        if e.keysym in ("Return", "KP_Enter"):
            return reset()
        if len(e.char) != 1 or not e.char.isprintable():
            return
        now = time.perf_counter() * 1000
        if st["t"] and now - st["t"][-1] > 300:
            st["t"] = []
        st["t"].append(now)
        if st["job"]:
            entry.after_cancel(st["job"])
        st["job"] = entry.after(idle_ms, check)
    entry.bind("<Key>", press, add="+")


def parece_codigo(txt):
    """Un código de barras: sin espacios, con algún número y de 4 caracteres o más."""
    return len(txt) >= 4 and " " not in txt and any(ch.isdigit() for ch in txt)


def ofrecer_reactivar(page, prod, despues):
    """El código escaneado es de un producto desactivado: ofrece reactivarlo y seguir."""
    def do():
        execute("UPDATE productos SET activo=1 WHERE id=?", (prod["id"],))
        despues(dict(query("SELECT * FROM productos WHERE id=?", (prod["id"],))[0]))
    confirm(page, "Producto desactivado",
            f"«{prod['nombre']}» está desactivado.\n¿Quieres reactivarlo para continuar?",
            do, "Reactivar", color=GREEN, h=240)


class Segmented(ctk.CTkFrame):
    """Selector segmentado con segmentos del MISMO ancho (el de customtkinter los deja apretados).
    Misma interfaz que CTkSegmentedButton para lo que usa el programa: set(), get() y command(valor)."""

    def __init__(self, parent, values, command=None, seg_width=120, height=44, font=("Segoe UI", 13, "bold")):
        super().__init__(parent, fg_color=BORDER, corner_radius=12)
        self.command, self.value, self.btns = command, None, {}
        for i, v in enumerate(values):
            b = ctk.CTkButton(self, text=v, width=seg_width, height=height - 10, corner_radius=9, font=font,
                              fg_color="transparent", hover_color=BORDER_HOVER, text_color=DARK,
                              command=lambda v=v: self._click(v))
            b.grid(row=0, column=i, padx=(5, 5 if i == len(values) - 1 else 0), pady=5)
            self.btns[v] = b

    def _click(self, v):
        self.set(v)
        if self.command:
            self.command(v)

    def set(self, v):
        self.value = v
        for k, b in self.btns.items():
            on = k == v
            b.configure(fg_color=PRIMARY if on else "transparent", text_color="white" if on else DARK,
                        hover_color=PRIMARY_DARK if on else BORDER_HOVER)

    def get(self):
        return self.value


class ToolTip:
    """Globito de ayuda al pasar el mouse sobre un botón sin texto."""
    def __init__(self, widget, text):
        self.w, self.text, self.tip = widget, text, None
        widget.bind("<Enter>", self.show, add="+")
        widget.bind("<Leave>", self.hide, add="+")

    def show(self, _e=None):
        if self.tip is not None:
            return
        self.tip = tk.Toplevel(self.w)
        self.tip.wm_overrideredirect(True)
        tk.Label(self.tip, text=self.text, bg="#111827", fg="white", font=("Segoe UI", 10), padx=8, pady=4,
                 borderwidth=1, relief="solid").pack()
        self.tip.update_idletasks()
        x = self.w.winfo_rootx() + self.w.winfo_width() - self.tip.winfo_reqwidth()
        self.tip.wm_geometry(f"+{max(x, 0)}+{self.w.winfo_rooty() - 32}")

    def hide(self, _e=None):
        if self.tip is not None:
            self.tip.destroy()
            self.tip = None


class Page(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app.content, fg_color=BG)
        self.app = app
        self.grid_columnconfigure(0, weight=1)

    def on_show(self):
        pass

    def theme_changed(self):
        pass

    def header(self, title, subtitle=None, span=1):
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.grid(row=0, column=0, columnspan=span, sticky="ew", pady=(0, 10))
        clave = next((k for k, c in PAGES.items() if isinstance(self, c)), None)
        ico = icono_modulo(clave, 36) if clave else None
        if ico:
            ctk.CTkLabel(f, text="", image=ico).pack(side="left", padx=(0, 10))
        ctk.CTkLabel(f, text=title, font=("Segoe UI", 26, "bold"), text_color=DARK).pack(side="left")
        if subtitle:
            ctk.CTkLabel(f, text=subtitle, font=("Segoe UI", 13), text_color=GRAY
                         ).pack(side="left", padx=14, pady=(8, 0))
        return f


# ------------------------------------------------------------------ LOGIN
class LoginFrame(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app.body, fg_color=LOGIN_BG, corner_radius=0)
        self.app = app
        self._compact, self._full_h = False, None
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        # Zona del formulario (arriba) y pie (abajo, en su propia fila): el texto inferior nunca se encima.
        self.area = ctk.CTkFrame(self, fg_color="transparent", corner_radius=0)
        self.area.grid(row=0, column=0, sticky="nsew")
        self.card = ctk.CTkFrame(self.area, fg_color=SURFACE, corner_radius=22, border_width=1,
                                 border_color=BORDER)
        self.card.place(relx=0.5, rely=0.5, anchor="center")
        self.box = ctk.CTkFrame(self.card, fg_color="transparent")
        self.box.pack(padx=56, pady=44)
        box = self.box

        self.logo_big = self.logo_small = None
        lp = resource_path("logo.png")
        if os.path.exists(lp):
            try:
                from PIL import Image
                im = Image.open(lp)
                w, h = im.size

                def mk(mw, mh):
                    k = min(mw / w, mh / h, 2)
                    return ctk.CTkImage(im, size=(max(int(w * k), 1), max(int(h * k), 1)))
                self.logo_big, self.logo_small = mk(340, 150), mk(250, 80)
            except Exception:
                self.logo_big = self.logo_small = None
        if self.logo_big:
            self.logo_lbl = ctk.CTkLabel(box, text="", image=self.logo_big)
        else:
            self.logo_lbl = ctk.CTkLabel(box, text="📒  " + APP_NAME, font=("Segoe UI", 30, "bold"),
                                         text_color=DARK)
        self.logo_lbl.pack(pady=(0, 14))
        self.title_lbl = ctk.CTkLabel(box, text="Bienvenido", font=("Segoe UI", 24, "bold"), text_color=DARK)
        self.title_lbl.pack()
        self.sub_lbl = ctk.CTkLabel(box, text="Inicia sesión para continuar", font=("Segoe UI", 13),
                                    text_color=GRAY)
        self.sub_lbl.pack(pady=(0, 20))

        ctk.CTkLabel(box, text="Usuario", font=("Segoe UI", 12, "bold"), text_color=GRAY).pack(anchor="w")
        self.user = ctk.CTkEntry(box, height=48, width=360, font=("Segoe UI", 14), corner_radius=10,
                                 border_color=BORDER_HOVER, placeholder_text="Tu usuario")
        self.user.pack(pady=(2, 12))
        ctk.CTkLabel(box, text="Contraseña", font=("Segoe UI", 12, "bold"), text_color=GRAY).pack(anchor="w")
        self.pw = ctk.CTkEntry(box, height=48, width=360, font=("Segoe UI", 14), corner_radius=10,
                               border_color=BORDER_HOVER, show="•", placeholder_text="Tu contraseña")
        self.pw.pack(pady=(2, 6))
        self.err = ctk.CTkLabel(box, text="", text_color=RED, font=("Segoe UI", 12, "bold"), wraplength=360)
        self.err.pack(pady=(2, 4))
        self.login_btn = btn(box, "Iniciar sesión", self.login, height=50, width=360, corner_radius=10,
                             font=("Segoe UI", 15, "bold"))
        self.login_btn.pack(pady=(4, 12))
        adm = query("SELECT * FROM usuarios WHERE usuario='admin'")
        if adm and check_pw("admin123", adm[0]["pass_hash"], adm[0]["salt"]):
            ctk.CTkLabel(box, text="Primer acceso:  admin / admin123\n(cámbiala en Seguridad y usuarios)",
                         font=("Segoe UI", 11), text_color=GRAY).pack(pady=4)

        self.footer = ctk.CTkLabel(self, text=LOGIN_FOOTER, font=("Segoe UI", 12), text_color=GRAY)
        self.footer.grid(row=1, column=0, pady=(2, 12))
        self.theme_btn = ctk.CTkButton(self, text="", width=46, height=46, corner_radius=23, fg_color=SURFACE,
                                       hover_color=BORDER, text_color=DARK, border_width=1, border_color=BORDER,
                                       font=("Segoe UI", 18), command=self._toggle_theme)
        self.theme_btn.place(relx=1.0, x=-18, y=18, anchor="ne")
        self._sync_theme_btn()

        self.user.bind("<Return>", lambda e: self.pw.focus_set())
        self.pw.bind("<Return>", lambda e: self.login())
        self.area.bind("<Configure>", self._on_resize)
        self.after(200, self.user.focus_set)

    # --- tema
    def _toggle_theme(self):
        self.app.set_theme("light" if modo_oscuro() else "dark")

    def _sync_theme_btn(self):
        self.theme_btn.configure(text="☀️" if modo_oscuro() else "🌙")

    # --- laptops: si la tarjeta no cabe sobre el pie, se compacta (logo, espacios y campos más chicos)
    def _on_resize(self, _e=None):
        h = self.area.winfo_height()
        if h < 50:
            return
        if self._full_h is None:
            self._full_h = self.card.winfo_reqheight()  # alto de la tarjeta en modo normal
        compact = h < self._full_h + 30
        if compact != self._compact:
            self._set_compact(compact)

    def _set_compact(self, compact):
        self._compact = compact

        def s(normal, chico):
            return chico if compact else normal
        if self.logo_big:
            self.logo_lbl.configure(image=s(self.logo_big, self.logo_small))
        else:
            self.logo_lbl.configure(font=("Segoe UI", s(30, 22), "bold"))
        self.logo_lbl.pack(pady=(0, s(14, 6)))
        self.box.pack(padx=s(56, 40), pady=s(44, 18))
        self.title_lbl.configure(font=("Segoe UI", s(24, 20), "bold"))
        self.sub_lbl.pack(pady=(0, s(20, 8)))
        for e in (self.user, self.pw):
            e.configure(height=s(48, 40))
        self.user.pack(pady=(2, s(12, 6)))
        self.login_btn.configure(height=s(50, 44))
        self.login_btn.pack(pady=(4, s(12, 6)))

    def login(self):
        u = self.user.get().strip().lower()
        rows = query("SELECT * FROM usuarios WHERE lower(usuario)=?", (u,))
        if not rows:
            msg = "Ese usuario no existe (escribe el usuario, no el nombre)"
        elif not check_pw(self.pw.get(), rows[0]["pass_hash"], rows[0]["salt"]):
            msg = "Contraseña incorrecta (revisa Bloq Mayús)"
        elif not rows[0]["activo"]:
            msg = "Este usuario está desactivado"
        else:
            return self.app.show_main(dict(rows[0]))
        self.err.configure(text=msg)
        self.pw.delete(0, "end")


# ------------------------------------------------------------------ PANEL DE CONTROL
class DashboardPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.series = []
        self.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="c")
        self.grid_rowconfigure(2, weight=3)
        self.grid_rowconfigure(3, weight=2)
        self.header("Panel de control", "Resumen de tu negocio", span=4)
        self.cards = {}
        defs = [("hoy", "VENTAS DE HOY", PRIMARY), ("ingresos", "INGRESOS TOTALES", DARK),
                ("costo", "COSTO PROVEEDOR", AMBER), ("ganancia", "GANANCIA NETA", GREEN)]
        for i, (k, t, col) in enumerate(defs):
            card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
            card.grid(row=1, column=i, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(card, text=t, font=("Segoe UI", 11, "bold"), text_color=GRAY
                         ).pack(anchor="w", padx=18, pady=(14, 0))
            v = ctk.CTkLabel(card, text="$0.00", font=("Segoe UI", 27, "bold"), text_color=col)
            v.pack(anchor="w", padx=18)
            s = ctk.CTkLabel(card, text="", font=("Segoe UI", 11), text_color=GRAY)
            s.pack(anchor="w", padx=18, pady=(0, 14))
            self.cards[k] = (v, s)

        chart_box = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        chart_box.grid(row=2, column=0, columnspan=2, sticky="nsew", padx=6, pady=6)
        ctk.CTkLabel(chart_box, text="Tendencia de ventas · últimos 7 días",
                     font=("Segoe UI", 15, "bold"), text_color=DARK).pack(anchor="w", padx=18, pady=(14, 0))
        self.chart = tk.Canvas(chart_box, bg=real_color(SURFACE), highlightthickness=0)
        self.chart.pack(fill="both", expand=True, padx=10, pady=10)
        self.chart.bind("<Configure>", lambda e: self.draw_chart())

        self.top_box = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        self.top_box.grid(row=2, column=2, columnspan=2, sticky="nsew", padx=6, pady=6)

        al = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        al.grid(row=3, column=0, columnspan=4, sticky="nsew", padx=6, pady=6)
        al.grid_columnconfigure(0, weight=1)
        al.grid_rowconfigure(1, weight=1)
        self.al_title = ctk.CTkLabel(al, text="⚠️  Alertas de stock", font=("Segoe UI", 15, "bold"),
                                     text_color=DARK)
        self.al_title.grid(row=0, column=0, sticky="w", padx=18, pady=(12, 0))
        box, self.al_tree = make_tree(al, [("p", "Producto", 380, "center"), ("e", "Etiqueta", 140, "center"),
                                           ("s", "Stock", 90, "center"), ("m", "Mínimo", 90, "center")], 4)
        box.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 8))

    def theme_changed(self):
        self.chart.configure(bg=real_color(SURFACE))
        self.draw_chart()

    def draw_chart(self):
        c = self.chart
        c.delete("all")
        w, h = c.winfo_width(), c.winfo_height()
        if w < 120 or h < 80 or not self.series:
            return
        txt, muted, line = real_color(DARK), real_color(GRAY), real_color(PRIMARY)
        
        # Margen izquierdo aumentado a 88 para dar suficiente espacio al eje y a los textos
        l, r, t, b = 88, 24, 35, 48
        
        vals = [v for _, v in self.series]
        mx = max(max(vals), 1)
        for i in range(5):
            y = t + (h - t - b) * i / 4
            c.create_line(l, y, w - r, y, fill=real_color(BORDER))
            c.create_text(l - 12, y, text=f"${mx * (4 - i) / 4:,.0f}", anchor="e",
                          fill=muted, font=("Segoe UI", 9))
        n = len(vals)
        step = (w - l - r) / (n - 1)
        
        usable_h = h - t - b - 15
        pts = [(l + i * step, t + 10 + usable_h * (1 - v / mx)) for i, v in enumerate(vals)]
        poly = [l, h - b] + [x for p in pts for x in p] + [w - r, h - b]
        c.create_polygon(poly, fill=real_color(CHART_FILL), outline="")
        c.create_line([x for p in pts for x in p], fill=line, width=3)
        
        for i, ((x, y), (lab, v)) in enumerate(zip(pts, self.series)):
            c.create_oval(x - 5, y - 5, x + 5, y + 5, fill=real_color(SURFACE), outline=line, width=3)
            
            # Desplazamiento inteligente para el primer elemento para que no choque con la izquierda
            anchor_val = "w" if i == 0 else ("e" if i == n - 1 else "center")
            offset_x = 8 if i == 0 else (-8 if i == n - 1 else 0)
            
            c.create_text(x + offset_x, y - 15, text=f"${v:,.0f}", fill=txt, font=("Segoe UI", 9, "bold"), anchor=anchor_val)
            c.create_text(x, h - b + 16, text=lab, fill=muted, font=("Segoe UI", 9), justify="center")

    def on_show(self):
        hoy = query("SELECT COALESCE(SUM(total),0) t, COALESCE(SUM(CASE WHEN total > 0 THEN 1 ELSE 0 END),0) n FROM ventas WHERE date(fecha)=?",
                    (today(),))[0]
        tot = query("SELECT COALESCE(SUM(total),0) t, COALESCE(SUM(costo_total),0) c FROM ventas")[0]
        vm = query("SELECT COALESCE(SUM(comision_cliente-comision_terminal),0) m FROM vales")[0]["m"]
        gan = tot["t"] - tot["c"] + vm
        margen = (gan / tot["t"] * 100) if tot["t"] else 0
        self.cards["hoy"][0].configure(text=money(hoy["t"]))
        self.cards["hoy"][1].configure(text=f"{hoy['n']} venta(s) hoy")
        self.cards["ingresos"][0].configure(text=money(tot["t"]))
        self.cards["ingresos"][1].configure(text="Total vendido")
        self.cards["costo"][0].configure(text=money(tot["c"]))
        self.cards["costo"][1].configure(text="Lo que costó la mercancía vendida")
        self.cards["ganancia"][0].configure(text=money(gan))
        self.cards["ganancia"][1].configure(text=f"Margen {margen:.1f}%  ·  vales {money(vm)}")

        dias = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
        self.series = []
        for i in range(6, -1, -1):
            d = datetime.now() - timedelta(days=i)
            r = query("SELECT COALESCE(SUM(total),0) t FROM ventas WHERE date(fecha)=?",
                      (d.strftime("%Y-%m-%d"),))[0]
            self.series.append((f"{dias[d.weekday()]}\n{d.strftime('%d/%m')}", r["t"]))
        self.draw_chart()

        for w in self.top_box.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.top_box, text="🏆  Top 5 más vendidos", font=("Segoe UI", 15, "bold"),
                     text_color=DARK).pack(anchor="w", padx=18, pady=(14, 8))
        top = query("""SELECT MAX(nombre) n, SUM(cantidad) q FROM venta_items
                       GROUP BY COALESCE(producto_id, nombre) ORDER BY q DESC LIMIT 5""")
        if not top:
            ctk.CTkLabel(self.top_box, text="Aún no hay ventas registradas", text_color=GRAY
                         ).pack(pady=20)
        else:
            mxq = top[0]["q"]
            for i, r in enumerate(top, 1):
                row = ctk.CTkFrame(self.top_box, fg_color="transparent")
                row.pack(fill="x", padx=18, pady=4)
                ctk.CTkLabel(row, text=f"{i}. {r['n']}", font=("Segoe UI", 12, "bold"),
                             text_color=DARK, anchor="w").pack(side="left")
                ctk.CTkLabel(row, text=f"{r['q']} pzas", font=("Segoe UI", 12),
                             text_color=GRAY).pack(side="right")
                bar = ctk.CTkProgressBar(self.top_box, height=10, progress_color=PRIMARY,
                                         fg_color=BORDER)
                bar.set(r["q"] / mxq)
                bar.pack(fill="x", padx=18)

        self.al_tree.delete(*self.al_tree.get_children())
        low = query("""SELECT nombre, etiqueta, stock, stock_minimo FROM productos
                       WHERE activo=1 AND stock<=stock_minimo ORDER BY stock, nombre""")
        for r in low:
            self.al_tree.insert("", "end", values=(r["nombre"], r["etiqueta"], r["stock"], r["stock_minimo"]),
                                tags=("red" if r["stock"] == 0 else "amber",))
        self.al_title.configure(text=f"⚠️  Alertas de stock  ({len(low)})")


# ------------------------------------------------------------------ PUNTO DE VENTA
SERVICIOS = ["Copias a color", "Copias B/N", "Impresión a color", "Impresión B/N", "Escaneo", "Engargolado", "Otro servicio"]


class ServiceModal(Modal):
    """Artículo sin inventario y con precio variable (copias a color, impresiones, etc.)."""
    def __init__(self, page, item=None):
        super().__init__(page, "Servicio", 430, 480)
        self.page, self.item = page, item
        self.title_label("Servicio / precio variable")
        ctk.CTkLabel(self, text="Concepto (puedes escribir otro)", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=28)
        self.concepto = ctk.CTkComboBox(self, values=SERVICIOS, height=38, font=("Segoe UI", 13),
                                        command=self._concepto_elegido)
        self.concepto.set(item["nombre"] if item else SERVICIOS[0])
        self.concepto.pack(fill="x", padx=28, pady=(2, 6))
        f, self.cant = self.field("Cantidad (copias / piezas)", item["cant"] if item else 1)
        f.pack(fill="x", padx=28, pady=3)
        f, self.precio = self.field("Precio por pieza ($)", f"{item['precio']:g}" if item else "")
        f.pack(fill="x", padx=28, pady=3)
        self.total_lbl = ctk.CTkLabel(self, text="Total: $0.00", font=("Segoe UI", 26, "bold"), text_color=GREEN)
        self.total_lbl.pack(pady=(10, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=14)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "➕  Agregar" if not item else "💾  Guardar", self.ok, width=160).pack(side="left", padx=6)
        for e in (self.cant, self.precio):
            e.bind("<KeyRelease>", lambda ev: self.calc())
            e.bind("<Return>", self.ok)
        if not item:
            self._concepto_elegido(self.concepto.get())  # sugiere el último precio usado
        self.calc()
        self.after(250, self.precio.focus_set)

    def _concepto_elegido(self, valor):
        ultimo = get_cfg("srv_precio_" + valor.strip().lower(), 0.0)
        if ultimo > 0:
            self.precio.delete(0, "end")
            self.precio.insert(0, f"{ultimo:g}")
        self.calc()

    def calc(self):
        try:
            n = int(self.cant.get())
        except ValueError:
            n = 0
        pr = parse_float(self.precio.get(), 0) or 0
        self.total_lbl.configure(text=f"Total: {money(max(n, 0) * pr)}")

    def ok(self, _=None):
        nombre = self.concepto.get().strip()[:40]
        try:
            n = int(self.cant.get())
        except ValueError:
            return toast(self, "Cantidad inválida", "error")
        pr = parse_float(self.precio.get())
        if not nombre:
            return toast(self, "Escribe el concepto", "error")
        if n < 1:
            return toast(self, "La cantidad mínima es 1", "error")
        if pr is None or pr <= 0:
            return toast(self, "Captura el precio por pieza", "error")
        pr = round(pr, 2)
        set_cfg("srv_precio_" + nombre.lower(), pr)
        self.page.add_service(nombre, n, pr, self.item)
        self.destroy()


class POSPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.cart = []
        # uniform: las dos columnas mantienen siempre la proporción 3:2, sin importar lo ancho que pida el contenido
        self.grid_columnconfigure(0, weight=3, uniform="pos")
        self.grid_columnconfigure(1, weight=2, uniform="pos", minsize=px(260))
        self.grid_rowconfigure(1, weight=1)
        h = self.header("Punto de venta", span=2)
        self.seller_pill = ctk.CTkFrame(h, fg_color=TINT, corner_radius=14)
        self.seller_pill.pack(side="left", padx=16, pady=(6, 0))
        ctk.CTkLabel(self.seller_pill, text="👤", font=("Segoe UI", 13)).pack(side="left", padx=(10, 2), pady=3)
        self.seller_lbl = ctk.CTkLabel(self.seller_pill, text="", font=("Segoe UI", 13, "bold"),
                                       text_color=TINT_TEXT)
        self.seller_lbl.pack(side="left", padx=(0, 12), pady=3)
        self.set_seller()
        self.caja_btn = btn(h, "Abrir caja", lambda: app.navigate("apertura"), color=AMBER,
                            hover=AMBER, width=130)
        self.caja_lbl = ctk.CTkLabel(h, text="", font=("Segoe UI", 13, "bold"))
        self.caja_btn.pack(side="right")
        self.caja_lbl.pack(side="right", padx=12)

        left = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 8))
        left.grid_columnconfigure(0, weight=1)
        left.grid_rowconfigure(1, weight=1)
        sbar = ctk.CTkFrame(left, fg_color="transparent")
        sbar.grid(row=0, column=0, sticky="ew", padx=14, pady=14)
        sbar.grid_columnconfigure(0, weight=1)
        self.scan = ctk.CTkEntry(sbar, height=52, font=("Segoe UI", 16), border_color=PRIMARY,
                                 placeholder_text="Escanea o escribe el nombre y Enter")
        self.scan.grid(row=0, column=0, sticky="ew")
        btn(sbar, "🏷  Temporadas", self.open_catalog, color=AMBER, hover="#B45309", width=135,
            height=52, font=("Segoe UI", 14, "bold")).grid(row=0, column=1, padx=(10, 0))
        btn(sbar, "🖨  Copias / Servicio", self.open_service, color="#0891B2", hover="#0E7490", width=165,
            height=52, font=("Segoe UI", 14, "bold")).grid(row=0, column=2, padx=(10, 0))
        self.scan.bind("<Return>", lambda e: self.scan_enter())

        box, self.tree = make_tree(left, [("n", "Producto", 340, "center"), ("p", "Precio", 90, "center"),
                                          ("c", "Cant.", 70, "center"), ("s", "Subtotal", 110, "center")], 12)
        box.grid(row=1, column=0, sticky="nsew", padx=10)
        self.tree.bind("<Double-1>", lambda e: self.edit_qty())
        self.tree.bind("<Delete>", lambda e: self.remove())
        self.tree.bind("<plus>", lambda e: self.change(1))
        self.tree.bind("<minus>", lambda e: self.change(-1))

        bar = ctk.CTkFrame(left, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", padx=14, pady=12)
        btn_light(bar, "➖", lambda: self.change(-1), width=50).pack(side="left", padx=3)
        btn_light(bar, "➕", lambda: self.change(1), width=50).pack(side="left", padx=3)
        btn_light(bar, "🔢 Cantidad", self.edit_qty, width=120).pack(side="left", padx=3)
        btn(bar, "🗑 Quitar", self.remove, color=RED, hover="#B91C1C", width=100).pack(side="left", padx=3)
        btn_light(bar, "Vaciar", self.clear, width=80).pack(side="right", padx=3)

        right = ctk.CTkFrame(self, fg_color="transparent")
        right.grid(row=1, column=1, sticky="nsew")
        right.grid_columnconfigure(0, weight=1)
        tot = ctk.CTkFrame(right, fg_color="#1E1B4B", corner_radius=14)
        tot.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(tot, text="TOTAL A COBRAR", font=("Segoe UI", 13, "bold"),
                     text_color="#C7D2FE").pack(pady=(16, 0))
        self.total_lbl = ctk.CTkLabel(tot, text="$0.00", font=("Segoe UI", 54, "bold"),
                                      text_color="#FDE047")
        self.total_lbl.pack(padx=10)
        self.count_lbl = ctk.CTkLabel(tot, text="0 artículos", font=("Segoe UI", 12), text_color="#A5B4FC")
        self.count_lbl.pack(pady=(0, 16))

        pay = ctk.CTkFrame(right, fg_color=SURFACE, corner_radius=14)
        pay.grid(row=1, column=0, sticky="ew", pady=10)
        ctk.CTkLabel(pay, text="Medio de pago", font=("Segoe UI", 13, "bold"), text_color=GRAY
                     ).pack(anchor="w", padx=16, pady=(14, 4))
        self.pay = ctk.CTkSegmentedButton(pay, values=PAGOS_UI, command=self.pay_changed, height=40,
                                          font=("Segoe UI", 13, "bold"), selected_color=PRIMARY)
        self.pay.set("Efectivo")
        self.pay.pack(fill="x", padx=16)
        self.cash = ctk.CTkFrame(pay, fg_color="transparent")
        self.cash.pack(fill="x", padx=16, pady=(12, 0))
        ctk.CTkLabel(self.cash, text="Efectivo recibido", font=("Segoe UI", 12), text_color=GRAY
                     ).pack(anchor="w")
        row = ctk.CTkFrame(self.cash, fg_color="transparent")
        row.pack(fill="x")
        self.recv = ctk.CTkEntry(row, height=44, font=("Segoe UI", 16), placeholder_text="$0.00")
        self.recv.pack(side="left", fill="x", expand=True)
        self.recv.bind("<KeyRelease>", lambda e: self.update_change())
        btn_light(row, "Exacto", self.exact, width=80, height=44).pack(side="left", padx=(8, 0))
        self.change_lbl = ctk.CTkLabel(self.cash, text="Cambio: $0.00", font=("Segoe UI", 22, "bold"),
                                       text_color=GREEN)
        self.change_lbl.pack(anchor="w", pady=(8, 0))
        self.mixto = ctk.CTkFrame(pay, fg_color="transparent")
        ctk.CTkLabel(self.mixto, text="Pago combinado: captura lo que paga con tarjeta y transferencia; el resto se cobra en efectivo.",
                     font=("Segoe UI", 12), text_color=GRAY, wraplength=330, justify="left").pack(anchor="w")
        fm = ctk.CTkFrame(self.mixto, fg_color="transparent")
        fm.pack(fill="x", pady=(6, 0))
        fm.grid_columnconfigure((0, 1), weight=1, uniform="m")
        ctk.CTkLabel(fm, text="Tarjeta", font=("Segoe UI", 12), text_color=GRAY).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(fm, text="Transferencia", font=("Segoe UI", 12), text_color=GRAY).grid(row=0, column=1, sticky="w", padx=(8, 0))
        self.mx_tarjeta = ctk.CTkEntry(fm, height=40, font=("Segoe UI", 15), placeholder_text="$0.00")
        self.mx_tarjeta.grid(row=1, column=0, sticky="ew")
        self.mx_transf = ctk.CTkEntry(fm, height=40, font=("Segoe UI", 15), placeholder_text="$0.00")
        self.mx_transf.grid(row=1, column=1, sticky="ew", padx=(8, 0))
        self.mx_tarjeta.bind("<KeyRelease>", lambda e: self.update_change())
        self.mx_transf.bind("<KeyRelease>", lambda e: self.update_change())
        self.mx_info = ctk.CTkLabel(self.mixto, text="", font=("Segoe UI", 13, "bold"), text_color=GRAY)
        self.mx_info.pack(anchor="w", pady=(6, 0))
        self.print_var = ctk.CTkCheckBox(pay, text="Imprimir comprobante", font=("Segoe UI", 13))
        self.print_var.select()
        self.print_var.pack(anchor="w", padx=16, pady=14)

        btn(right, "✔  REGISTRAR VENTA", self.registrar, color=GREEN, hover=GREEN_DARK, height=76,
            corner_radius=14, font=("Segoe UI", 22, "bold")).grid(row=2, column=0, sticky="ew")

    # --- estado
    def on_show(self):
        self.set_seller()
        c = caja_abierta()
        if c:
            self.caja_lbl.configure(text=f"🟢 Caja abierta desde {c['apertura'][11:16]}", text_color=GREEN)
            self.caja_btn.pack_forget()
        else:
            self.caja_lbl.configure(text="🔴 Caja cerrada", text_color=RED)
            self.caja_btn.pack(side="right", before=self.caja_lbl)
        self.scan.focus_set()

    def set_seller(self):
        nombre = (self.app.user or {}).get("nombre", "-")
        if len(nombre) > 32:
            nombre = nombre[:31] + "…"
        self.seller_lbl.configure(text=f"Vendedor: {nombre}")

    def total(self):
        return round(sum(i["precio"] * i["cant"] for i in self.cart), 2)

    def refresh_cart(self, select=None):
        self.tree.delete(*self.tree.get_children())
        for idx, i in enumerate(self.cart):
            self.tree.insert("", "end", iid=str(idx),
                             values=(i["nombre"], money(i["precio"]), i["cant"], money(i["precio"] * i["cant"])))
        if select is not None and select < len(self.cart):
            self.tree.selection_set(str(select))
        self.total_lbl.configure(text=money(self.total()))
        n = sum(i["cant"] for i in self.cart)
        self.count_lbl.configure(text=f"{n} artículo{'s' if n != 1 else ''}")
        self.update_change()

    def cash_due(self):
        """Efectivo que debe cubrir el cliente: todo el total, o lo que falta tras tarjeta y transferencia."""
        total = self.total()
        if self.pay.get() != "Mixto":
            return total
        otros = (parse_float(self.mx_tarjeta.get()) or 0) + (parse_float(self.mx_transf.get()) or 0)
        return round(max(total - otros, 0.0), 2)

    def pay_changed(self, v):
        if v in ("Efectivo", "Mixto"):
            self.cash.pack(fill="x", padx=16, pady=(12, 0), before=self.print_var)
        else:
            self.cash.pack_forget()
        if v == "Mixto":
            self.mixto.pack(fill="x", padx=16, pady=(12, 0), before=self.cash)
        else:
            self.mixto.pack_forget()
        self.update_change()

    def update_change(self):
        due = self.cash_due()
        if self.pay.get() == "Mixto":
            otros = (parse_float(self.mx_tarjeta.get()) or 0) + (parse_float(self.mx_transf.get()) or 0)
            if otros - self.total() > 0.004:
                self.mx_info.configure(text=f"⚠ Tarjeta + transferencia superan el total por {money(otros - self.total())}",
                                       text_color=RED)
            else:
                self.mx_info.configure(text=f"Efectivo por cobrar: {money(due)}", text_color=DARK)
        r = parse_float(self.recv.get())
        if r is None:
            self.change_lbl.configure(text="Cambio: $0.00", text_color=GREEN)
        else:
            d = r - due
            self.change_lbl.configure(text=f"Cambio: {money(d)}" if d >= 0 else f"Falta: {money(-d)}",
                                      text_color=GREEN if d >= 0 else RED)

    def exact(self):
        self.recv.delete(0, "end")
        self.recv.insert(0, f"{self.cash_due():.2f}")
        self.update_change()

    # --- carrito
    def scan_enter(self):
        txt = self.scan.get().strip()
        if not txt:
            return
        self.scan.delete(0, "end")
        r = query("SELECT * FROM productos WHERE activo=1 AND codigo=?", (txt,))
        if r:
            return self.add_product(r[0])
        q = norm(txt)
        found = [p for p in query("SELECT * FROM productos WHERE activo=1 ORDER BY nombre")
                 if q in norm(p["nombre"]) or q in norm(p["descripcion"])]
        if not found:
            toast(self, "Producto no encontrado", "error")
        elif len(found) == 1:
            self.add_product(found[0])
        else:
            self.pick(found)

    def pick(self, found):
        m = Modal(self, "Seleccionar producto", 600, 460)
        m.title_label("Varios productos coinciden")
        m.grid_propagate(True)
        box, tree = make_tree(m, [("n", "Producto", 320, "center"), ("p", "Precio", 90, "center"),
                                  ("s", "Stock", 70, "center")], 8)
        box.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        for p in found:
            tree.insert("", "end", iid=str(p["id"]), values=(p["nombre"], money(p["precio_venta"]), p["stock"]))
        tree.selection_set(tree.get_children()[0])
        tree.focus_set()

        def choose(_=None):
            sel = tree.selection()
            if sel:
                p = next(x for x in found if str(x["id"]) == sel[0])
                m.destroy()
                self.add_product(p)
        tree.bind("<Double-1>", choose)
        tree.bind("<Return>", choose)
        btn(m, "Agregar", choose, width=150).pack(pady=(0, 16))

    def open_catalog(self):
        m = Modal(self, "Catálogo por temporada", 780, 640)
        m.title_label("🏷  Productos por temporada")
        prods = query("SELECT * FROM productos WHERE activo=1 ORDER BY nombre")
        if not prods:
            ctk.CTkLabel(m, text="Aún no hay productos registrados.\nCuando los captures en Inventario con su "
                                 "etiqueta de temporada,\naparecerán aquí automáticamente.",
                         font=("Segoe UI", 14), text_color=GRAY, justify="center").pack(pady=60)
            return btn(m, "Cerrar", m.destroy, width=140).pack()
        counts = {}
        for p in prods:
            t = p["etiqueta"] or "General"
            counts[t] = counts.get(t, 0) + 1
        state = {"tag": "Todas"}
        chips = ctk.CTkScrollableFrame(m, orientation="horizontal", height=54, fg_color="transparent")
        chips.pack(fill="x", padx=20)
        search = ctk.CTkEntry(m, height=40, font=("Segoe UI", 13),
                              placeholder_text="Buscar por nombre o código en esta temporada…")
        search.pack(fill="x", padx=28, pady=(8, 6))
        box, tree = make_tree(m, [("n", "Producto", 340, "center"), ("t", "Temporada", 130, "center"),
                                  ("p", "Precio", 90, "center"), ("s", "Stock", 80, "center")], 10)
        box.pack(fill="both", expand=True, padx=20)
        info = ctk.CTkLabel(m, text="Doble clic o Enter para agregar al carrito", font=("Segoe UI", 12),
                            text_color=GRAY)
        info.pack(pady=6)
        chip_btns = {}

        def render():
            q = norm(search.get())
            tree.delete(*tree.get_children())
            for p in prods:
                tg = p["etiqueta"] or "General"
                if state["tag"] != "Todas" and tg != state["tag"]:
                    continue
                if q and q not in norm(p["nombre"] + " " + (p["codigo"] or "")):
                    continue
                tag = "red" if p["stock"] <= 0 else ("amber" if p["stock"] <= p["stock_minimo"] else "")
                tree.insert("", "end", iid=str(p["id"]), tags=(tag,), values=(
                    p["nombre"], tg, money(p["precio_venta"]), p["stock"] if p["stock"] > 0 else "Agotado"))
            for t, b in chip_btns.items():
                on = t == state["tag"]
                b.configure(fg_color=PRIMARY if on else BORDER, text_color="white" if on else DARK)

        def pick_tag(t):
            state["tag"] = t
            render()

        for t in ["Todas"] + sorted(counts):
            label = f"Todas ({len(prods)})" if t == "Todas" else f"{t} ({counts[t]})"
            b = ctk.CTkButton(chips, text=label, height=34, corner_radius=17, hover_color=BORDER_HOVER,
                              font=("Segoe UI", 12, "bold"), command=lambda t=t: pick_tag(t))
            b.pack(side="left", padx=4)
            chip_btns[t] = b

        def add(_=None):
            sel = tree.selection()
            if not sel:
                return
            row = query("SELECT * FROM productos WHERE id=?", (int(sel[0]),))[0]
            before = sum(i["cant"] for i in self.cart)
            self.add_product(row)
            if sum(i["cant"] for i in self.cart) > before:
                # Mostrar notificación grande y clara
                toast(m, f"✅ Agregado: {row['nombre']}", "ok")

        tree.bind("<Double-1>", add)
        tree.bind("<Return>", add)
        search.bind("<KeyRelease>", lambda e: render())
        row = ctk.CTkFrame(m, fg_color="transparent")
        row.pack(pady=(0, 16))
        btn_light(row, "Listo", m.destroy, width=120).pack(side="left", padx=6)
        btn(row, "Agregar al carrito", add, color=GREEN, hover=GREEN_DARK, width=190).pack(side="left", padx=6)
        render()
        search.focus_set()

    def no_stock(self, nombre):
        alert(self, "Stock insuficiente", f"Stock Insuficiente {nombre}")

    def add_product(self, p):
        for i, it in enumerate(self.cart):
            if it["id"] == p["id"]:
                if it["cant"] + 1 > p["stock"]:
                    return self.no_stock(p["nombre"])
                it["cant"] += 1
                return self.refresh_cart(i)
        if p["stock"] < 1:
            return self.no_stock(p["nombre"])
        self.cart.append({"id": p["id"], "nombre": p["nombre"], "precio": p["precio_venta"],
                          "costo": p["precio_compra"], "cant": 1})
        self.refresh_cart(len(self.cart) - 1)

    def open_service(self):
        ServiceModal(self)

    def add_service(self, nombre, n, precio, item=None):
        """Agrega (o edita) un artículo sin inventario con precio capturado a mano."""
        if item is not None:
            item.update(nombre=nombre, cant=n, precio=precio)
            self.refresh_cart(self.cart.index(item))
        else:
            for i, it in enumerate(self.cart):
                if it.get("servicio") and it["nombre"] == nombre and it["precio"] == precio:
                    it["cant"] += n
                    return self.refresh_cart(i)
            self.cart.append({"id": None, "nombre": nombre, "precio": precio, "costo": 0.0,
                              "cant": n, "servicio": True})
            self.refresh_cart(len(self.cart) - 1)
        self.scan.focus_set()

    def selected(self):
        s = self.tree.selection()
        return int(s[0]) if s else None

    def change(self, d):
        i = self.selected()
        if i is None:
            return toast(self, "Selecciona un artículo del carrito", "warn")
        it = self.cart[i]
        new = it["cant"] + d
        if new < 1:
            return self.remove()
        if not it.get("servicio"):
            stock = query("SELECT stock FROM productos WHERE id=?", (it["id"],))[0]["stock"]
            if new > stock:
                return self.no_stock(it["nombre"])
        it["cant"] = new
        self.refresh_cart(i)

    def edit_qty(self):
        i = self.selected()
        if i is None:
            return toast(self, "Selecciona un artículo del carrito", "warn")
        it = self.cart[i]
        if it.get("servicio"):  # los servicios se editan completos (concepto, cantidad y precio)
            return ServiceModal(self, it)
        m = Modal(self, "Modificar cantidad", 380, 250)
        m.title_label(it["nombre"][:34])
        f, e = m.field("Cantidad", it["cant"])
        f.pack(fill="x", padx=28)
        e.focus_set()
        e.select_range(0, "end")

        def ok(_=None):
            try:
                n = int(e.get())
            except ValueError:
                return toast(m, "Cantidad inválida", "error")
            if n < 1:
                return toast(m, "La cantidad mínima es 1", "error")
            stock = query("SELECT stock FROM productos WHERE id=?", (it["id"],))[0]["stock"]
            if n > stock:
                m.destroy()
                return self.no_stock(it["nombre"])
            it["cant"] = n
            m.destroy()
            self.refresh_cart(i)
        e.bind("<Return>", ok)
        btn(m, "Guardar", ok, width=160).pack(pady=18)

    def remove(self):
        i = self.selected()
        if i is None:
            return toast(self, "Selecciona un artículo del carrito", "warn")
        del self.cart[i]
        self.refresh_cart()

    def clear(self):
        self.cart.clear()
        self.recv.delete(0, "end")
        self.mx_tarjeta.delete(0, "end")
        self.mx_transf.delete(0, "end")
        self.refresh_cart()
        self.scan.focus_set()

    # --- registrar
    def registrar(self):
        if not self.cart:
            return toast(self, "El carrito está vacío", "warn")
        caja = caja_abierta()
        if not caja:
            return alert(self, "Caja cerrada",
                         "Debes abrir la caja antes de vender.\nVe a Operaciones ▸ Apertura de caja.", "warn")
        metodo = self.pay.get()
        total = self.total()
        try:
            pagos, metodo, recibido, cambio = calcular_pagos(
                total, metodo, parse_float(self.mx_tarjeta.get()), parse_float(self.mx_transf.get()), self.recv.get())
        except ValueError as ex:
            _t, _m = ex.args[0]
            return alert(self, _t, _m, "warn")

        c = conn()
        try:
            c.execute("BEGIN IMMEDIATE")
            for it in self.cart:
                if it.get("servicio"):
                    continue
                row = c.execute("SELECT stock FROM productos WHERE id=?", (it["id"],)).fetchone()
                if not row or row["stock"] < it["cant"]:
                    c.execute("ROLLBACK")
                    self.no_stock(it["nombre"])
                    return
            costo = round(sum(i["costo"] * i["cant"] for i in self.cart), 2)
            vid = c.execute(
                "INSERT INTO ventas(fecha,usuario_id,caja_id,metodo_pago,total,costo_total,recibido,cambio)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (now(), self.app.user["id"], caja["id"], metodo, total, costo, recibido, cambio)).lastrowid
            for _m, _x in pagos:
                c.execute("INSERT INTO venta_pagos(venta_id,metodo,monto) VALUES(?,?,?)", (vid, _m, _x))
            for it in self.cart:
                c.execute("INSERT INTO venta_items(venta_id,producto_id,nombre,cantidad,precio,costo)"
                          " VALUES(?,?,?,?,?,?)", (vid, it["id"], it["nombre"], it["cant"], it["precio"], it["costo"]))
                if not it.get("servicio"):
                    c.execute("UPDATE productos SET stock=stock-? WHERE id=?", (it["cant"], it["id"]))
            c.execute("COMMIT")
        except Exception as ex:
            try:
                c.execute("ROLLBACK")
            except Exception:
                pass
            logger.exception("No se pudo registrar la venta")
            return alert(self, "Error", f"No se pudo registrar la venta:\n{ex}")
        finally:
            c.close()

        ticket = build_ticket(vid)
        if self.print_var.get():
            open_file(ticket)
        self.clear()
        self.app.refresh_pages(("dashboard", "inventario", "ventas"))
        toast(self, f"✅  ¡Venta registrada con éxito!  Folio {vid:06d}", "ok")


# ------------------------------------------------------------------ INVENTARIO
class ProductModal(Modal):
    def __init__(self, page, prod=None, codigo=None):
        super().__init__(page, "Producto", 540, 580)
        self.page, self.prod = page, prod
        self.title_label("Editar producto" if prod else "Nuevo producto")
        p = prod or {}
        g = lambda k, d="": p[k] if prod and p[k] is not None else d
        f, self.codigo = self.field("Código de barras (opcional)", g("codigo", codigo or ""))
        f.pack(fill="x", padx=28, pady=3)
        f, self.nombre = self.field("Nombre *", g("nombre"))
        f.pack(fill="x", padx=28, pady=3)
        f, self.desc = self.field("Descripción", g("descripcion"))
        f.pack(fill="x", padx=28, pady=3)
        r1 = ctk.CTkFrame(self, fg_color="transparent")
        r1.pack(fill="x", padx=28, pady=3)
        r1.grid_columnconfigure((0, 1), weight=1, uniform="a")
        f, self.pc = self.field("Precio compra *", g("precio_compra", ""), parent=r1)
        f.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        f, self.pv = self.field("Precio venta *", g("precio_venta", ""), parent=r1)
        f.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        r2 = ctk.CTkFrame(self, fg_color="transparent")
        r2.pack(fill="x", padx=28, pady=3)
        r2.grid_columnconfigure((0, 1), weight=1, uniform="a")
        f, self.stock = self.field("Stock *", g("stock", 0), parent=r2)
        f.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        f, self.smin = self.field("Alerta de stock mínimo", g("stock_minimo", 5), parent=r2)
        f.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        ctk.CTkLabel(self, text="Etiqueta de temporada", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=28, pady=(6, 0))
        vals = sorted(set(_mapa_etiquetas().values()))
        self.tag = ctk.CTkComboBox(self, values=vals, height=38, font=("Segoe UI", 13))
        self.tag.set(g("etiqueta", "General"))
        self.tag.pack(fill="x", padx=28, pady=(2, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=22)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "💾  Guardar", self.save, width=160).pack(side="left", padx=6)
        if codigo and not prod:
            self.after(350, self.nombre.focus_set)  # el código ya viene escaneado: a escribir el nombre

    def save(self):
        nombre = self.nombre.get().strip()
        pc, pv = parse_float(self.pc.get()), parse_float(self.pv.get())
        try:
            stock, smin = int(self.stock.get() or 0), int(self.smin.get() or 0)
        except ValueError:
            return toast(self, "Stock debe ser un número entero", "error")
        if not nombre:
            return toast(self, "El nombre es obligatorio", "error")
        if pc is None or pv is None or pc < 0 or pv < 0:
            return toast(self, "Revisa los precios", "error")
        if stock < 0 or smin < 0:
            return toast(self, "El stock no puede ser negativo", "error")
        data = (self.codigo.get().strip() or None, nombre, self.desc.get().strip(), pc, pv,
                stock, smin, self.tag.get().strip() or "General")
        try:
            save_product(self.prod["id"] if self.prod else None, data, self.page.app.user["id"])
        except sqlite3.IntegrityError:
            return toast(self, "Ya existe un producto con ese código", "error")
        except Exception as ex:
            logger.exception("No se pudo guardar el producto")
            return alert(self, "Error", f"No se pudo guardar el producto:\n{ex}")
        self.destroy()
        self.page.load()
        toast(self.page, "Producto guardado", "ok")


class ImportModal(Modal):
    def __init__(self, page):
        super().__init__(page, "Importar productos", 880, 580)
        self.page = page
        self.plan, self.errors, self.cols = [], [], []
        self.title_label("📥  Importar productos desde Excel")
        ctk.CTkLabel(self, wraplength=820, justify="left", text_color=GRAY, font=("Segoe UI", 12),
                     text=("Sube tu lista en .xlsx o .csv. La primera fila debe tener los encabezados. "
                           "Obligatorios: Nombre y Precio venta. Opcionales: Código de barras, Descripción, "
                           "Precio compra, Stock, Stock mínimo y Etiqueta.")
                     ).pack(anchor="w", padx=28)
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(anchor="w", padx=28, pady=10)
        btn_light(bar, "📄 Descargar plantilla", self.template, width=190).pack(side="left", padx=(0, 8))
        btn(bar, "📂 Elegir archivo…", self.choose, width=190).pack(side="left")
        foot = ctk.CTkFrame(self, fg_color="transparent")
        foot.pack(side="bottom", pady=14)
        btn_light(foot, "Cancelar", self.destroy, width=120).pack(side="left", padx=6)
        self.go = btn(foot, "Importar", self.run, color=GREEN, hover=GREEN_DARK, width=200, state="disabled")
        self.go.pack(side="left", padx=6)
        self.mode = IMPORT_MODES[0]
        self.body = ctk.CTkFrame(self, fg_color="transparent")
        self.body.pack(fill="both", expand=True, padx=20)

    def template(self):
        try:
            path = create_template()
        except ImportError:
            return alert(self, "Falta un componente", "Instala openpyxl:  pip install openpyxl")
        except PermissionError:
            return alert(self, "Archivo en uso", "Cierra la plantilla si la tienes abierta en Excel e intenta de nuevo.", "warn")
        open_file(path)
        toast(self, f"Plantilla creada en {DATA_DIR}", "ok")

    def choose(self):
        path = filedialog.askopenfilename(
            parent=self, title="Elegir archivo de productos",
            filetypes=[("Excel o CSV", "*.xlsx *.xlsm *.csv"), ("Todos los archivos", "*.*")])
        if not path:
            return
        try:
            rows, errs, self.cols = parse_products(read_table(path))
            self.plan, more = build_plan(rows)
        except ImportError:
            return alert(self, "Falta un componente", "Instala openpyxl:  pip install openpyxl")
        except Exception as ex:
            return alert(self, "No se pudo leer el archivo", str(ex), "warn")
        self.errors = sorted(errs + more)
        self.render()

    def render(self):
        for w in self.body.winfo_children():
            w.destroy()
        nuevos = sum(1 for _, m in self.plan if m is None)
        exist = len(self.plan) - nuevos
        row = ctk.CTkFrame(self.body, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure((0, 1, 2), weight=1, uniform="i")
        verbo = "se omitirán" if self.mode == "Omitir existentes" else "se actualizarán"
        for i, (t, v, col) in enumerate([("NUEVOS", nuevos, GREEN), (f"EXISTENTES ({verbo})", exist, AMBER),
                                         ("CON ERROR (no se importan)", len(self.errors), RED)]):
            f = ctk.CTkFrame(row, fg_color=SURFACE_ALT, corner_radius=10)
            f.grid(row=0, column=i, sticky="nsew", padx=4)
            ctk.CTkLabel(f, text=t, font=("Segoe UI", 10, "bold"), text_color=GRAY).pack(pady=(8, 0))
            ctk.CTkLabel(f, text=str(v), font=("Segoe UI", 24, "bold"), text_color=col).pack(pady=(0, 8))
        ctk.CTkLabel(self.body, text="Columnas reconocidas: " + ", ".join(self.cols), font=("Segoe UI", 11),
                     text_color=GRAY, wraplength=820, justify="left").pack(anchor="w", pady=(8, 2))
        if exist:
            mrow = ctk.CTkFrame(self.body, fg_color="transparent")
            mrow.pack(fill="x", pady=4)
            ctk.CTkLabel(mrow, text="Si el producto ya existe:", font=("Segoe UI", 12, "bold"),
                         text_color=GRAY).pack(side="left", padx=(0, 8))
            seg = ctk.CTkSegmentedButton(mrow, values=IMPORT_MODES, command=self.set_mode, selected_color=PRIMARY)
            seg.set(self.mode)
            seg.pack(side="left")
        box, tree = make_tree(self.body, [("f", "Fila", 50, "center"), ("c", "Código", 130, "w"),
                                          ("n", "Producto", 270, "w"), ("pc", "P. compra", 90, "e"),
                                          ("pv", "P. venta", 90, "e"), ("s", "Stock", 70, "center"),
                                          ("a", "Acción", 110, "center")], 6)
        box.pack(fill="both", expand=True, pady=6)
        for it, m in self.plan[:300]:
            if m is None:
                acc = "Nuevo"
            elif self.mode == "Omitir existentes":
                acc = "Omitir"
            else:
                acc = "Sumar stock" if self.mode == "Sumar al stock" else "Actualizar"
            tree.insert("", "end", tags=("off",) if acc == "Omitir" else (), values=(
                it["_fila"], it["codigo"] or "—", it["nombre"],
                money(it["precio_compra"]) if "precio_compra" in it else "—",
                money(it["precio_venta"]) if "precio_venta" in it else "—",
                it.get("stock", "—"), acc))
        if len(self.plan) > 300:
            ctk.CTkLabel(self.body, text=f"Mostrando 300 de {len(self.plan)} filas (se importarán todas).",
                         font=("Segoe UI", 11), text_color=GRAY).pack(anchor="w")
        if self.errors:
            tb = ctk.CTkTextbox(self.body, height=70, font=("Segoe UI", 12), text_color=RED)
            tb.pack(fill="x", pady=(4, 0))
            tb.insert("end", "\n".join(f"Fila {n}: {msg}" for n, msg in self.errors[:50]))
            tb.configure(state="disabled")
        self.go.configure(state="normal" if self.plan else "disabled",
                          text=f"Importar {len(self.plan)} producto(s)")

    def set_mode(self, v):
        self.mode = v
        self.render()

    def run(self):
        try:
            n, a, o = apply_import(self.plan, self.mode, self.page.app.user["id"])
        except Exception as ex:
            logger.exception("No se pudo importar productos")
            return alert(self, "No se pudo importar", f"No se guardó nada.\n{ex}")
        self.destroy()
        self.page.load()
        partes = [f"{n} nuevo(s)"]
        if a:
            partes.append(f"{a} actualizado(s)")
        if o:
            partes.append(f"{o} omitido(s)")
        toast(self.page, "✅  Importación lista: " + ", ".join(partes), "ok")


class InventoryPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.visibles = []
        self.grid_rowconfigure(2, weight=1)
        h = self.header("Inventario", "Catálogo de productos")
        btn(h, "➕  Nuevo producto", lambda: ProductModal(self), width=170).pack(side="right")
        btn_light(h, "📱  Celular", self.abrir_movil, width=130).pack(side="right", padx=(0, 10))
        
        #---btn(h, "📥  Importar Excel", lambda: ImportModal(self), color=GREEN, hover=GREEN_DARK,
       #----     width=170).pack(side="right", padx=(0, 10))
       #--- btn_light(h, "📤  Exportar Excel", self.export, width=170).pack(side="right", padx=(0, 10))
        
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.search = ctk.CTkEntry(bar, height=44, width=340, font=("Segoe UI", 14),
                                   placeholder_text="Escanea el código o escribe para buscar…")
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.load())
        self.search.bind("<Return>", self.scan_enter)
        auto_scan(self.search, self.scan_enter)
        self.tag = ctk.CTkComboBox(bar, values=["Todas las etiquetas"], height=42, width=200,
                                   state="readonly", command=lambda v: self.load())
        self.tag.set("Todas las etiquetas")
        self.tag.pack(side="left", padx=10)
        btn_light(bar, "✏️ Editar", self.edit, width=100, height=42).pack(side="left", padx=4)
        btn_light(bar, "🚫 Desactivar", self.delete, width=115, height=42).pack(side="left", padx=4)
        btn(bar, "🗑 Eliminar", self.remove, color=RED, hover="#B91C1C", width=110, height=42
            ).pack(side="left", padx=4)
        box, self.tree = make_tree(self, [
            ("cod", "Código", 130, "center"), ("n", "Producto", 300, "center"), ("t", "Etiqueta", 130, "center"),
            ("pc", "P. compra", 100, "center"), ("pv", "P. venta", 100, "center"), ("s", "Stock", 70, "center"),
            ("e", "Estado", 100, "center")], 14)
        box.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.empty = ctk.CTkFrame(box, fg_color=SURFACE, corner_radius=14)
        ctk.CTkLabel(self.empty, text="📦", font=("Segoe UI", 44)).pack(pady=(24, 0), padx=70)
        ctk.CTkLabel(self.empty, text="Tu inventario está vacío", font=("Segoe UI", 20, "bold"),
                     text_color=DARK).pack()
        ctk.CTkLabel(self.empty, text="Si ya tienes tus productos en Excel, súbelos de una sola vez.",
                     font=("Segoe UI", 13), text_color=GRAY).pack(pady=(4, 14))
        btn(self.empty, "📥  Importar desde Excel", lambda: ImportModal(self), color=GREEN, hover=GREEN_DARK,
            width=270, height=52, font=("Segoe UI", 15, "bold")).pack()
        btn_light(self.empty, "➕  Agregar uno manualmente", lambda: ProductModal(self), width=270
                  ).pack(pady=(8, 24))
        pie = ctk.CTkFrame(self, fg_color="transparent")
        #BOTONES IMPORTAR Y EXPORTAR 
        pie.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self.footer = ctk.CTkLabel(pie, text="", text_color=GRAY, font=("Segoe UI", 12))
        self.footer.pack(side="left")
        btn(pie, "📥  Importar Excel", lambda: ImportModal(self), color=GREEN, hover=GREEN_DARK,
            width=170, height=40).pack(side="right")
        btn_light(pie, "📤  Exportar Excel", self.export, width=170, height=40).pack(side="right", padx=(0, 10))

    def on_show(self):
        self.load()

    def abrir_movil(self):
        if servidor_movil is None:
            return alert(self, "Falta un archivo",
                         "No se pudo cargar servidor_movil.py.\nCópialo a la misma carpeta que main.py (o vuelve a "
                         "compilar el .exe con ese archivo) y abre el programa otra vez.\n\n" + ERROR_MOVIL, "warn")
        MovilModal(self)

    def focus_scan(self):
        self.after(250, self._focus)

    def _focus(self):
        try:
            self.search.focus_set()
        except tk.TclError:
            pass

    def _tras_escaneo(self, modal):
        """Limpia el cuadro y, al cerrar la ventana, vuelve a dejarlo listo para el siguiente código."""
        self.search.delete(0, "end")
        self.load()
        modal.bind("<Destroy>", lambda e: self.after(150, self._focus) if e.widget is modal else None)

    def scan_enter(self, _=None):
        """Enter (o lectura rápida de un lector): producto existente -> editar; código nuevo -> nuevo producto."""
        txt = self.search.get().strip()
        if not txt:
            return
        self.load()
        rows = query("SELECT * FROM productos WHERE codigo=?", (txt,))
        if rows:
            if rows[0]["activo"]:
                self._tras_escaneo(ProductModal(self, dict(rows[0])))
            else:
                ofrecer_reactivar(self, rows[0], lambda np: self._tras_escaneo(ProductModal(self, np)))
        elif not self.visibles and parece_codigo(txt):
            self._tras_escaneo(ProductModal(self, codigo=txt))
        elif not self.visibles:
            toast(self, "No se encontró ningún producto", "warn")

    def load(self):
        tags = ["Todas las etiquetas"] + sorted({r["etiqueta"] for r in query(
            "SELECT DISTINCT etiqueta FROM productos WHERE activo=1 AND etiqueta<>''")})
        self.tag.configure(values=tags)
        q, tg = norm(self.search.get()), self.tag.get()
        self.tree.delete(*self.tree.get_children())
        n = 0
        self.visibles = []
        for p in query("SELECT * FROM productos WHERE activo=1 ORDER BY nombre"):
            if q and q not in norm(p["nombre"] + " " + (p["codigo"] or "") + " " + (p["descripcion"] or "")):
                continue
            if tg != "Todas las etiquetas" and p["etiqueta"] != tg:
                continue
            self.visibles.append(p)
            if p["stock"] <= 0:
                est, tag = "Agotado", "red"
            elif p["stock"] <= p["stock_minimo"]:
                est, tag = "⚠ Bajo", "amber"
            else:
                est, tag = "OK", ""
            self.tree.insert("", "end", iid=str(p["id"]), tags=(tag,), values=(
                p["codigo"] or "—", p["nombre"], p["etiqueta"], money(p["precio_compra"]),
                money(p["precio_venta"]), p["stock"], est))
            n += 1
        self.footer.configure(text=f"{n} producto(s)")
        if query("SELECT COUNT(*) n FROM productos WHERE activo=1")[0]["n"] == 0:
            self.empty.place(relx=0.5, rely=0.5, anchor="center")
        else:
            self.empty.place_forget()

    def export(self):
        """Exporta a Excel lo que se ve en la tabla (respeta la búsqueda y la etiqueta elegidas)."""
        if not self.visibles:
            return toast(self, "No hay productos para exportar", "warn")
        rows = []
        for p in self.visibles:
            est = "Agotado" if p["stock"] <= 0 else ("Bajo" if p["stock"] <= p["stock_minimo"] else "OK")
            rows.append([p["codigo"] or None, p["nombre"], p["descripcion"] or None, p["precio_compra"],
                         p["precio_venta"], p["stock"], p["stock_minimo"], p["etiqueta"], est])
        info = [NEGOCIO_NOMBRE, f"Generado: {now()}  ·  Usuario: {self.app.user['nombre']}"]
        tg, q = self.tag.get(), self.search.get().strip()
        if tg != "Todas las etiquetas":
            info.append(f"Etiqueta: {tg}")
        if q:
            info.append(f"Búsqueda: {q}")
        sheet = {
            "name": "Inventario", "title": "Inventario de productos", "info": info,
            "headers": ["Código de barras", "Nombre", "Descripción", "Precio compra", "Precio venta",
                        "Stock", "Stock mínimo", "Etiqueta", "Estado"],
            "rows": rows,
            "total": ["TOTAL", None, None, None, None, sum(p["stock"] for p in self.visibles), None, None, None],
            "fmts": ["@", None, None, MONEY_FMT, MONEY_FMT, "#,##0", "#,##0", None, None],
            "widths": [20, 38, 28, 15, 14, 10, 14, 20, 12]}
        exportar_excel(self, f"inventario_{today()}", [sheet])

    def sel(self):
        s = self.tree.selection()
        if not s:
            toast(self, "Selecciona un producto de la tabla", "warn")
            return None
        return query("SELECT * FROM productos WHERE id=?", (int(s[0]),))[0]

    def edit(self):
        p = self.sel()
        if p:
            ProductModal(self, dict(p))

    def remove(self):
        """Borra el producto de forma definitiva. Las ventas y entradas ya registradas se conservan."""
        p = self.sel()
        if not p:
            return

        def do():
            try:
                execute("DELETE FROM productos WHERE id=?", (p["id"],))
            except Exception as ex:
                logger.exception("No se pudo eliminar el producto")
                return alert(self, "Error", f"No se pudo eliminar el producto:\n{ex}")
            logger.warning("Producto eliminado: %s (id %s) por %s", p["nombre"], p["id"], self.app.user["nombre"])
            self.load()
            self.app.refresh_pages(["dashboard"])
            toast(self, "Producto eliminado", "ok")
        confirm(self, "Eliminar producto",
                f"«{p['nombre']}» se borrará definitivamente del inventario y se pierde su stock actual "
                f"({p['stock']} pza).\nLas ventas y entradas ya registradas se conservan.\n\n"
                "Si solo quieres ocultarlo, usa Desactivar.",
                do, "Eliminar", h=290)

    def delete(self):
        p = self.sel()
        if p:
            confirm(self, "Desactivar producto",
                    f"«{p['nombre']}» dejará de aparecer en inventario y ventas.\n"
                    "El historial de ventas se conserva.",
                    lambda: (execute("UPDATE productos SET activo=0 WHERE id=?", (p["id"],)), self.load()),
                    "Desactivar")


# ------------------------------------------------------------------ OPERACIONES: VENTAS
class SalesPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(2, weight=1)
        self.header("Ventas", "Consulta y reimpresión de tickets")
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ctk.CTkLabel(bar, text="Desde", text_color=GRAY).pack(side="left")
        self.d1 = ctk.CTkEntry(bar, width=120, height=40)
        self.d1.pack(side="left", padx=(4, 10))
        ctk.CTkLabel(bar, text="Hasta", text_color=GRAY).pack(side="left")
        self.d2 = ctk.CTkEntry(bar, width=120, height=40)
        self.d2.pack(side="left", padx=(4, 10))
        self.folio = ctk.CTkEntry(bar, width=110, height=40, placeholder_text="Folio")
        self.folio.pack(side="left", padx=4)
        btn(bar, "Filtrar", self.load, width=90, height=40).pack(side="left", padx=4)
        btn_light(bar, "Hoy", self.reset, width=70, height=40).pack(side="left", padx=4)
        btn(bar, "🖨  Reimprimir ticket", self.reprint, color=GREEN, hover=GREEN_DARK, width=170,
            height=40).pack(side="right", padx=4)
        btn_light(bar, "👁 Ver detalle", self.detail, width=120, height=40).pack(side="right", padx=4)
        box, self.tree = make_tree(self, [("f", "Folio", 90, "center"), ("d", "Fecha y hora", 170, "center"),
                                          ("u", "Atendió", 180, "center"), ("p", "Pago", 110, "center"),
                                          ("e", "Estado", 190, "center"),
                                          ("t", "Total", 110, "center")], 14)
        box.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.detail())
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=3, column=0, sticky="e", pady=(6, 0))
        self.reset(load=False)

    def reset(self, load=True):
        for e, v in ((self.d1, today()), (self.d2, today())):
            e.delete(0, "end")
            e.insert(0, v)
        self.folio.delete(0, "end")
        if load:
            self.load()

    def on_show(self):
        self.load()

    def load(self):
        try:
            datetime.strptime(self.d1.get(), "%Y-%m-%d")
            datetime.strptime(self.d2.get(), "%Y-%m-%d")
        except ValueError:
            return toast(self, "Fechas con formato AAAA-MM-DD", "error")
        sql = """SELECT v.id, v.fecha, v.metodo_pago, v.total, v.tipo, v.ref_id, COALESCE(u.nombre,'-') cajero,
                        COALESCE((SELECT SUM(-r.total) FROM ventas r WHERE r.ref_id=v.id), 0) devuelto
                 FROM ventas v LEFT JOIN usuarios u ON u.id=v.usuario_id
                 WHERE date(v.fecha) BETWEEN ? AND ?"""
        params = [self.d1.get(), self.d2.get()]
        if self.folio.get().strip().isdigit():
            sql += " AND v.id=?"
            params.append(int(self.folio.get()))
        rows = query(sql + " ORDER BY v.id DESC LIMIT 1000", params)
        self.tree.delete(*self.tree.get_children())
        for r in rows:
            if r["tipo"] == "cancelacion":
                estado = f"↩ Cancelación de {r['ref_id']:06d}"
            elif r["tipo"] == "devolucion":
                estado = f"↩ Devolución de {r['ref_id']:06d}"
            elif r["devuelto"] >= r["total"] - 0.005 and r["devuelto"] > 0:
                estado = "❌ Cancelada"
            elif r["devuelto"] > 0:
                estado = "Devolución parcial"
            else:
                estado = "✔"
            self.tree.insert("", "end", iid=str(r["id"]),
                             values=(f"{r['id']:06d}", r["fecha"], r["cajero"], r["metodo_pago"], estado,
                                     money(r["total"])))
        nv = sum(1 for r in rows if r["tipo"] == "venta")
        self.footer.configure(text=f"{nv} venta(s)  ·  {len(rows) - nv} devolución(es)  ·  "
                                   f"Neto: {money(sum(r['total'] for r in rows))}")

    def sel(self):
        s = self.tree.selection()
        if not s:
            toast(self, "Selecciona una venta", "warn")
            return None
        return int(s[0])

    def reprint(self):
        vid = self.sel()
        if vid:
            open_file(build_ticket(vid, reimpresion=True))

    def detail(self):
        vid = self.sel()
        if not vid:
            return
        v = query("SELECT * FROM ventas WHERE id=?", (vid,))[0]
        m = Modal(self, "Detalle de venta", 600, 500)
        m.title_label(f"Venta {vid:06d}  ·  {v['fecha']}")
        box, tree = make_tree(m, [("n", "Producto", 300, "w"), ("c", "Cant.", 60, "center"),
                                  ("p", "Precio", 90, "e"), ("s", "Subtotal", 100, "e")], 8)
        box.pack(fill="both", expand=True, padx=20)
        for it in query("SELECT * FROM venta_items WHERE venta_id=?", (vid,)):
            tree.insert("", "end", values=(it["nombre"], it["cantidad"], money(it["precio"]),
                                           money(it["cantidad"] * it["precio"])))
        pago_txt = v["metodo_pago"]
        if pago_txt == "Mixto":
            pago_txt = "Mixto (" + ", ".join(f"{p['metodo']} {money(p['monto'])}" for p in query(
                "SELECT metodo, monto FROM venta_pagos WHERE venta_id=? ORDER BY id", (vid,))) + ")"
        ctk.CTkLabel(m, text=f"Total {money(v['total'])}  ·  {pago_txt}", wraplength=540,
                     font=("Segoe UI", 18, "bold"), text_color=PRIMARY).pack(pady=10)
        row = ctk.CTkFrame(m, fg_color="transparent")
        row.pack(pady=(0, 16))
        btn_light(row, "Cerrar", m.destroy, width=110).pack(side="left", padx=6)
        btn(row, "🖨  Reimprimir", lambda: open_file(build_ticket(vid, reimpresion=True)), color=GREEN, hover=GREEN_DARK,
            width=150).pack(side="left", padx=6)
        if v["tipo"] == "venta" and self.app.user["rol"] == "admin":
            btn(row, "↩  Devolver / cancelar", lambda: (m.destroy(), DevolucionModal(self, vid)),
                color=RED, hover="#B91C1C", width=190).pack(side="left", padx=6)


# ------------------------------------------------------------------ OPERACIONES: APERTURA DE CAJA
class OpeningPage(Page):
    MONTOS = (0, 200, 500, 1000)

    def __init__(self, app):
        super().__init__(app)
        self.header("Apertura de caja", "Inicia tu turno con el fondo de caja")
        self.card = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=18)
        self.card.grid(row=1, column=0, sticky="n", pady=10)

    def _side_panel(self, color, icon, title, subtitle, rows):
        """Panel de color a la izquierda con los datos del turno."""
        p = ctk.CTkFrame(self.card, fg_color=color, corner_radius=14)
        p.grid(row=0, column=0, sticky="nsew", padx=(14, 0), pady=14)
        inner = ctk.CTkFrame(p, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=24, pady=24)
        ctk.CTkFrame(inner, fg_color="transparent", width=240, height=1).pack()  # ancho mínimo
        ctk.CTkLabel(inner, text=icon, font=("Segoe UI", 44), text_color="white").pack(anchor="w")
        ctk.CTkLabel(inner, text=title, font=("Segoe UI", 22, "bold"), text_color="white").pack(anchor="w")
        ctk.CTkLabel(inner, text=subtitle, font=("Segoe UI", 12), text_color="#E0E7FF", wraplength=240,
                     justify="left").pack(anchor="w", pady=(2, 14))
        for lbl, val in rows:
            ctk.CTkLabel(inner, text=lbl, font=("Segoe UI", 10, "bold"), text_color="#C7D2FE"
                         ).pack(anchor="w", pady=(8, 0))
            ctk.CTkLabel(inner, text=val, font=("Segoe UI", 15, "bold"), text_color="white", wraplength=240,
                         justify="left").pack(anchor="w")

    def on_show(self):
        for w in self.card.winfo_children():
            w.destroy()
        c = caja_abierta()
        if c:
            self._build_status(c)
        else:
            self._build_open()

    # --- caja cerrada: formulario de apertura
    def _build_open(self):
        ahora = datetime.now()
        ult = query("SELECT cierre, contado FROM cajas WHERE estado='cerrada' ORDER BY id DESC LIMIT 1")
        ult_contado = (ult[0]["contado"] or 0) if ult else 0
        ult_txt = (f"{fmt_date((ult[0]['cierre'] or '')[:10])}\nContado {money(ult_contado)}"
                   if ult else "Sin cortes previos")
        self._side_panel(PRIMARY, "🔓", "Apertura de caja", "Registra el efectivo con el que empiezas el turno.",
                         [("CAJERO", self.app.user["nombre"]), ("FECHA", ahora.strftime("%d/%m/%Y")),
                          ("HORA", ahora.strftime("%H:%M")), ("ÚLTIMO CORTE", ult_txt)])
        right = ctk.CTkFrame(self.card, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(14, 30), pady=26)
        ctk.CTkLabel(right, text="Fondo inicial en efectivo", font=("Segoe UI", 20, "bold"), text_color=DARK
                     ).pack(anchor="w")
        ctk.CTkLabel(right, text="Cuenta los billetes y monedas que hay en el cajón y captura el total (MXN).",
                     font=("Segoe UI", 12), text_color=GRAY, wraplength=380, justify="left"
                     ).pack(anchor="w", pady=(2, 14))
        
        # Único campo de entrada con borde morado uniforme
        self.fondo = ctk.CTkEntry(right, height=60, font=("Segoe UI", 30, "bold"),
                                  border_width=2, border_color=PRIMARY,
                                  corner_radius=12, placeholder_text="$ 0.00")
        self.fondo.pack(fill="x")
        self.fondo.bind("<KeyRelease>", lambda e: self._preview())
        self.fondo.bind("<Return>", lambda e: self.abrir())
        
        self.prev_lbl = ctk.CTkLabel(right, text="", font=("Segoe UI", 12, "bold"), text_color=GRAY)
        self.prev_lbl.pack(anchor="w", pady=(6, 0))
        ctk.CTkLabel(right, text="MONTOS RÁPIDOS", font=("Segoe UI", 11, "bold"), text_color=GRAY
                     ).pack(anchor="w", pady=(8, 4))
        chips = ctk.CTkFrame(right, fg_color="transparent")
        chips.pack(anchor="w")
        for m in self.MONTOS:
            self._chip(chips, f"${m:,}", m).pack(side="left", padx=(0, 8))
        if ult_contado > 0:
            self._chip(right, f"Usar último corte  {money(ult_contado)}", ult_contado).pack(anchor="w", pady=(8, 0))
        self.err_lbl = ctk.CTkLabel(right, text="", font=("Segoe UI", 12, "bold"), text_color=RED)
        self.err_lbl.pack(anchor="w", pady=(8, 0))
        btn(right, "🔓  Abrir caja y empezar a vender", self.abrir, color=GREEN, hover=GREEN_DARK, height=56,
            font=("Segoe UI", 16, "bold")).pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(right, text="ℹ️  Este monto se suma al efectivo esperado en el corte de caja.",
                     font=("Segoe UI", 11), text_color=GRAY).pack(anchor="w", pady=(10, 0))
        self.after(200, self.fondo.focus_set)

    def _chip(self, parent, texto, valor):
        return ctk.CTkButton(parent, text=texto, height=34, corner_radius=17, fg_color=BORDER,
                             hover_color=BORDER_HOVER, text_color=DARK, font=("Segoe UI", 12, "bold"),
                             command=lambda: self._set_monto(valor))

    def _set_monto(self, v):
        self.fondo.delete(0, "end")
        self.fondo.insert(0, f"{v:.2f}")
        self._preview()
        self.fondo.focus_set()

    def _preview(self):
        txt = self.fondo.get().strip()
        if not txt:
            return self.prev_lbl.configure(text="", text_color=GRAY)
        x = parse_float(txt)
        if x is None or x < 0:
            return self.prev_lbl.configure(text="⚠  Monto inválido", text_color=RED)
        self.err_lbl.configure(text="")
        self.prev_lbl.configure(text=f"Fondo a registrar: {money(x)}", text_color=GREEN)

    # --- caja abierta: resumen del turno
    def _build_status(self, c):
        u = query("SELECT nombre FROM usuarios WHERE id=?", (c["usuario_id"],))
        abierta = datetime.strptime(c["apertura"], "%Y-%m-%d %H:%M:%S")
        horas, resto = divmod(int((datetime.now() - abierta).total_seconds()), 3600)
        vt = query("SELECT COALESCE(SUM(CASE WHEN total > 0 THEN 1 ELSE 0 END),0) n, COALESCE(SUM(total),0) t"
                   " FROM ventas WHERE caja_id=?", (c["id"],))[0]
        ef = query("SELECT COALESCE(SUM(p.monto),0) e FROM venta_pagos p JOIN ventas v ON v.id = p.venta_id"
                   " WHERE v.caja_id=? AND p.metodo='Efectivo'", (c["id"],))[0]["e"]
        vl = query("SELECT COALESCE(SUM(efectivo_entregado),0) e FROM vales WHERE caja_id=?", (c["id"],))[0]["e"]
        esperado = round(c["fondo"] + ef - vl, 2)
        self._side_panel(GREEN, "🟢", "Caja abierta", "Turno en curso",
                         [("ABIERTA POR", u[0]["nombre"] if u else "-"),
                          ("DESDE", abierta.strftime("%d/%m/%Y %H:%M")),
                          ("TIEMPO ABIERTA", f"{horas} h {resto // 60:02d} min")])
        right = ctk.CTkFrame(self.card, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(14, 30), pady=26)
        ctk.CTkLabel(right, text="Resumen del turno", font=("Segoe UI", 20, "bold"), text_color=DARK
                     ).pack(anchor="w", pady=(0, 10))
        grid = ctk.CTkFrame(right, fg_color="transparent")
        grid.pack(fill="x")
        grid.grid_columnconfigure((0, 1), weight=1, uniform="s")
        items = [("FONDO INICIAL", money(c["fondo"])), ("VENTAS DEL TURNO", f"{vt['n']} · {money(vt['t'])}"),
                 ("EFECTIVO EN VENTAS", money(ef)), ("VALES ENTREGADOS", money(vl))]
        for i, (t, v) in enumerate(items):
            f = ctk.CTkFrame(grid, fg_color=SURFACE_ALT, corner_radius=10)
            f.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
            ctk.CTkLabel(f, text=t, font=("Segoe UI", 10, "bold"), text_color=GRAY).pack(anchor="w", padx=14, pady=(10, 0))
            ctk.CTkLabel(f, text=v, font=("Segoe UI", 18, "bold"), text_color=DARK).pack(anchor="w", padx=14, pady=(0, 10))
        ctk.CTkLabel(right, text="EFECTIVO ESPERADO EN CAJA", font=("Segoe UI", 11, "bold"), text_color=GRAY
                     ).pack(anchor="w", pady=(12, 0))
        ctk.CTkLabel(right, text=money(esperado), font=("Segoe UI", 34, "bold"), text_color=PRIMARY).pack(anchor="w")
        row = ctk.CTkFrame(right, fg_color="transparent")
        row.pack(fill="x", pady=(14, 0))
        if "venta" in self.app.nav_btns:
            btn(row, "🛒  Ir al punto de venta", lambda: self.app.navigate("venta"), color=GREEN,
                hover=GREEN_DARK, width=210, height=46).pack(side="left", padx=(0, 8))
        if "corte" in self.app.nav_btns:
            btn_light(row, "💰  Hacer corte de caja", lambda: self.app.navigate("corte"), width=210,
                      height=46).pack(side="left")
        row2 = ctk.CTkFrame(right, fg_color="transparent")
        row2.pack(fill="x", pady=(8, 0))
        btn_light(row2, "🖨  Reimprimir apertura", lambda: self.reimprimir(c["id"]), width=210,
                  height=46).pack(side="left")

    def reimprimir(self, caja_id):
        try:
            open_file(build_apertura(caja_id))
        except Exception:
            logger.exception("No se pudo reimprimir la apertura de caja")
            toast(self, "No se pudo abrir el ticket para imprimir (revisa el registro de errores)", "error")

    def abrir(self):
        if caja_abierta():
            toast(self, "Ya hay una caja abierta", "warn")
            return self.on_show()
        f = parse_float(self.fondo.get() or "0")
        if f is None or f < 0:
            self.err_lbl.configure(text="Escribe un monto válido, por ejemplo 500 o 500.00")
            return toast(self, "Monto inválido", "error")
        execute("INSERT INTO cajas(usuario_id,apertura,fondo) VALUES(?,?,?)", (self.app.user["id"], now(), round(f, 2)))
        toast(self, "Caja abierta correctamente", "ok")
        if "venta" in self.app.nav_btns:
            self.app.navigate("venta")
        else:
            self.on_show()


# ------------------------------------------------------------------ OPERACIONES: CORTE DE CAJA
class CutPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(2, weight=1)
        self.header("Corte de caja", "Cierre del turno")
        self.box = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        self.box.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        ctk.CTkLabel(self, text="")  # espaciador
        hist, self.tree = make_tree(self, [
            ("id", "Corte", 70, "center"), ("a", "Apertura", 150, "center"), ("c", "Cierre", 150, "center"),
            ("f", "Fondo", 90, "center"), ("e", "Esperado", 100, "center"), ("k", "Contado", 100, "center"),
            ("d", "Diferencia", 100, "center")], 6)
        hist.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", self.reprint)

    def reprint(self, _=None):
        s = self.tree.selection()
        if s:
            open_file(build_corte(int(s[0]), reimpresion=True))

    def on_show(self):
        for w in self.box.winfo_children():
            w.destroy()
        self.caja = caja_abierta()
        if not self.caja:
            ctk.CTkLabel(self.box, text="🔒  No hay una caja abierta", font=("Segoe UI", 18, "bold"),
                         text_color=DARK).pack(pady=(24, 4))
            ctk.CTkLabel(self.box, text="Abre la caja en Operaciones ▸ Apertura de caja para empezar a vender.",
                         text_color=GRAY).pack(pady=(0, 24))
        else:
            d = {r["m"]: r["t"] for r in query(
                "SELECT p.metodo m, SUM(p.monto) t FROM venta_pagos p JOIN ventas v ON v.id = p.venta_id"
                " WHERE v.caja_id=? GROUP BY p.metodo",
                (self.caja["id"],))}
            vl = query("SELECT COALESCE(SUM(efectivo_entregado),0) e FROM vales WHERE caja_id=?",
                       (self.caja["id"],))[0]["e"]
            self.esperado = round(self.caja["fondo"] + d.get("Efectivo", 0) - vl, 2)
            grid = ctk.CTkFrame(self.box, fg_color="transparent")
            grid.pack(fill="x", padx=16, pady=14)
            grid.grid_columnconfigure(tuple(range(6)), weight=1, uniform="k")
            items = [("Fondo inicial", self.caja["fondo"]), ("Efectivo", d.get("Efectivo", 0)),
                     ("Tarjeta", d.get("Tarjeta", 0)), ("Transferencia", d.get("Transferencia", 0)),
                     ("Vales pagados", vl), ("Total ventas", sum(d.values()))]
            for i, (t, v) in enumerate(items):
                f = ctk.CTkFrame(grid, fg_color=SURFACE_ALT, corner_radius=10)
                f.grid(row=0, column=i, sticky="nsew", padx=4)
                ctk.CTkLabel(f, text=t.upper(), font=("Segoe UI", 10, "bold"), text_color=GRAY).pack(pady=(10, 0))
                ctk.CTkLabel(f, text=money(v), font=("Segoe UI", 18, "bold"), text_color=DARK).pack(pady=(0, 10))
            row = ctk.CTkFrame(self.box, fg_color="transparent")
            row.pack(fill="x", padx=20, pady=(0, 18))
            ctk.CTkLabel(row, text="Efectivo esperado en caja", font=("Segoe UI", 12), text_color=GRAY
                         ).grid(row=0, column=0, sticky="w", padx=(0, 70))
            ctk.CTkLabel(row, text=money(self.esperado), font=("Segoe UI", 28, "bold"), text_color=PRIMARY
                         ).grid(row=1, column=0, sticky="w", padx=(0, 70))
            ctk.CTkLabel(row, text="Efectivo contado", font=("Segoe UI", 12), text_color=GRAY
                         ).grid(row=0, column=1, sticky="w")
            self.contado = ctk.CTkEntry(row, width=170, height=46, font=("Segoe UI", 18), placeholder_text="$0.00")
            self.contado.grid(row=1, column=1, padx=(0, 20))
            self.contado.bind("<KeyRelease>", lambda e: self.diff())
            self.diff_lbl = ctk.CTkLabel(row, text="Diferencia: —", font=("Segoe UI", 18, "bold"), text_color=GRAY)
            self.diff_lbl.grid(row=1, column=2, padx=(0, 20))
            btn(row, "Hacer corte y cerrar caja", self.cerrar, color=RED, hover="#B91C1C", width=240,
                height=46).grid(row=1, column=3)
        self.tree.delete(*self.tree.get_children())
        for r in query("SELECT * FROM cajas WHERE estado='cerrada' ORDER BY id DESC LIMIT 40"):
            self.tree.insert("", "end", iid=str(r["id"]), values=(
                f"{r['id']:05d}", r["apertura"], r["cierre"], money(r["fondo"]), money(r["esperado"]),
                money(r["contado"]), money(r["diferencia"])), tags=("red" if abs(r["diferencia"] or 0) > 0.009 else "",))

    def diff(self):
        c = parse_float(self.contado.get())
        if c is None:
            return self.diff_lbl.configure(text="Diferencia: —", text_color=GRAY)
        d = round(c - self.esperado, 2)
        self.diff_lbl.configure(text=f"Diferencia: {money(d)}",
                                text_color=GREEN if abs(d) < 0.01 else (AMBER if d > 0 else RED))

    def cerrar(self):
        c = parse_float(self.contado.get())
        if c is None or c < 0:
            return toast(self, "Captura el efectivo contado", "warn")
        diff = round(c - self.esperado, 2)

        def do():
            execute("""UPDATE cajas SET cierre=?, esperado=?, contado=?, diferencia=?, cerrada_por=?,
                       estado='cerrada' WHERE id=?""",
                    (now(), self.esperado, c, diff, self.app.user["id"], self.caja["id"]))
            open_file(build_corte(self.caja["id"]))
            toast(self, "Corte realizado. Caja cerrada", "ok")
            self.on_show()
        confirm(self, "Cerrar caja", f"Se cerrará el turno con una diferencia de {money(diff)}.\n"
                                     "Después no se podrán registrar ventas hasta abrir caja de nuevo.",
                do, "Hacer corte", PRIMARY)


# ------------------------------------------------------------------ SEGURIDAD Y USUARIOS
class UserModal(Modal):
    def __init__(self, page, user=None):
        super().__init__(page, "Usuario", 460, 704)
        self.page, self.user = page, user
        self.title_label("Editar usuario" if user else "Nuevo usuario")
        f, self.usuario = self.field("Usuario (para iniciar sesión)", user["usuario"] if user else "")
        f.pack(fill="x", padx=28, pady=3)
        f, self.nombre = self.field("Nombre completo", user["nombre"] if user else "")
        f.pack(fill="x", padx=28, pady=3)
        ctk.CTkLabel(self, text="Rol", font=("Segoe UI", 12, "bold"), text_color=GRAY
                     ).pack(anchor="w", padx=28, pady=(6, 0))
        self.rol = ctk.CTkComboBox(self, values=list(ROLES.values()), state="readonly", height=38,
                                   command=self._toggle_perms)
        self.rol.set(ROLES[user["rol"]] if user else ROLES["cajero"])
        self.rol.pack(fill="x", padx=28, pady=(2, 3))
        f, self.pw = self.field("Contraseña" + (" (vacía = no cambiar)" if user else ""), show="•")
        f.pack(fill="x", padx=28, pady=3)

        # --- menú de accesos
        box = ctk.CTkFrame(self, fg_color=SURFACE_ALT, corner_radius=10)
        box.pack(fill="x", padx=28, pady=(8, 2))
        ctk.CTkLabel(box, text="¿A qué secciones puede entrar?", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=14, pady=(10, 4))
        grid = ctk.CTkFrame(box, fg_color="transparent")
        grid.pack(fill="x", padx=14)
        grid.grid_columnconfigure((0, 1), weight=1, uniform="p")
        actuales = user_perms(user) if user else set(CAJERO_DEFAULT)
        self.checks = {}
        for i, (k, lbl) in enumerate(SECCIONES):
            cb = ctk.CTkCheckBox(grid, text=lbl, font=("Segoe UI", 13), checkbox_width=22, checkbox_height=22)
            cb.grid(row=i // 2, column=i % 2, sticky="w", pady=2)
            if k in actuales:
                cb.select()
            self.checks[k] = cb
        self.perm_hint = ctk.CTkLabel(box, text="", font=("Segoe UI", 11), text_color=GRAY)
        self.perm_hint.pack(anchor="w", padx=14, pady=(2, 10))
        self._admin_view = None
        self._toggle_perms()

        self.activo = ctk.CTkSwitch(self, text="Usuario activo", font=("Segoe UI", 13))
        if not user or user["activo"]:
            self.activo.select()
        self.activo.pack(anchor="w", padx=28, pady=10)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=6)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "💾  Guardar", self.save, width=160).pack(side="left", padx=6)

    def _toggle_perms(self, _v=None):
        es_admin = self.rol.get() == ROLES["admin"]
        antes, self._admin_view = self._admin_view, es_admin
        for k, cb in self.checks.items():
            if es_admin:
                cb.select()
                cb.configure(state="disabled")
            else:
                cb.configure(state="normal")
                if antes:  # venía de administrador: arranca con los accesos básicos de cajero
                    cb.select() if k in CAJERO_DEFAULT else cb.deselect()
        self.perm_hint.configure(text="Los administradores tienen acceso a todo, incluida la seguridad."
                                 if es_admin else "Marca solo lo que esta persona debe poder usar.")

    def save(self):
        u, n = self.usuario.get().strip().lower(), self.nombre.get().strip()
        rol = "admin" if self.rol.get() == ROLES["admin"] else "cajero"
        pw, act = self.pw.get(), int(self.activo.get())
        if not u or not n:
            return toast(self, "Usuario y nombre son obligatorios", "error")
        if (not self.user or pw) and len(pw) < 4:
            return toast(self, "La contraseña debe tener al menos 4 caracteres", "error")
        permisos = None
        if rol == "cajero":
            sel = [k for k, _ in SECCIONES if self.checks[k].get()]
            if not sel:
                return toast(self, "Marca al menos una sección para este usuario", "error")
            permisos = ",".join(sel)
        if self.user and (rol != "admin" or not act) and self.user["rol"] == "admin":
            otros = query("SELECT COUNT(*) n FROM usuarios WHERE rol='admin' AND activo=1 AND id<>?",
                          (self.user["id"],))[0]["n"]
            if otros == 0:
                return toast(self, "Debe existir al menos un administrador activo", "error")
        try:
            if self.user:
                execute("UPDATE usuarios SET usuario=?,nombre=?,rol=?,activo=?,permisos=? WHERE id=?",
                        (u, n, rol, act, permisos, self.user["id"]))
                if pw:
                    h, s = hash_pw(pw)
                    execute("UPDATE usuarios SET pass_hash=?,salt=? WHERE id=?", (h, s, self.user["id"]))
            else:
                h, s = hash_pw(pw)
                execute("INSERT INTO usuarios(usuario,nombre,rol,pass_hash,salt,activo,permisos) VALUES(?,?,?,?,?,?,?)",
                        (u, n, rol, h, s, act, permisos))
        except sqlite3.IntegrityError:
            return toast(self, "Ese nombre de usuario ya existe", "error")
        self.destroy()
        self.page.load()
        toast(self.page, "Usuario guardado (los cambios aplican la próxima vez que inicie sesión)", "ok")


class PasswordModal(Modal):
    def __init__(self, parent, user):
        super().__init__(parent, "Cambiar contraseña", 420, 420)
        self.user, self.parent_w = user, parent
        self.title_label("Cambiar contraseña")
        f, self.old = self.field("Contraseña actual", show="•")
        f.pack(fill="x", padx=28, pady=3)
        f, self.new = self.field("Nueva contraseña", show="•")
        f.pack(fill="x", padx=28, pady=3)
        f, self.new2 = self.field("Confirmar nueva contraseña", show="•")
        f.pack(fill="x", padx=28, pady=3)
        btn(self, "Guardar", self.save, width=180).pack(pady=20)

    def save(self):
        r = query("SELECT * FROM usuarios WHERE id=?", (self.user["id"],))[0]
        if not check_pw(self.old.get(), r["pass_hash"], r["salt"]):
            return toast(self, "La contraseña actual es incorrecta", "error")
        if len(self.new.get()) < 4:
            return toast(self, "Mínimo 4 caracteres", "error")
        if self.new.get() != self.new2.get():
            return toast(self, "Las contraseñas no coinciden", "error")
        h, s = hash_pw(self.new.get())
        execute("UPDATE usuarios SET pass_hash=?,salt=? WHERE id=?", (h, s, self.user["id"]))
        self.destroy()
        toast(self.parent_w, "Contraseña actualizada", "ok")


class SecurityPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(2, weight=1)
        h = self.header("Seguridad y usuarios", "Roles, accesos y respaldos")
        btn(h, "➕  Nuevo usuario", lambda: UserModal(self), width=160).pack(side="right")
        box, self.tree = make_tree(self, [("u", "Usuario", 120, "center"), ("n", "Nombre", 190, "center"),
                                          ("r", "Rol", 140, "center"), ("a", "Estado", 80, "center"),
                                          ("x", "Acceso", 380, "center")], 7)
        box.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=3, column=0, sticky="w", pady=8)
        btn_light(bar, "✏️ Editar / cambiar contraseña", self.edit, width=240).pack(side="left")
        btn(bar, "🗑  Eliminar usuario", self.delete, color=RED, hover="#B91C1C", width=190
            ).pack(side="left", padx=8)

        bk = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=14)
        bk.grid(row=4, column=0, sticky="ew", pady=(4, 0))
        ctk.CTkLabel(bk, text="💾  Respaldo de la base de datos", font=("Segoe UI", 15, "bold"),
                     text_color=DARK).pack(anchor="w", padx=18, pady=(14, 0))
        ctk.CTkLabel(bk, text=f"Los datos viven en: {DATA_DIR}", font=("Segoe UI", 12),
                     text_color=GRAY).pack(anchor="w", padx=18)
        row = ctk.CTkFrame(bk, fg_color="transparent")
        row.pack(anchor="w", padx=18, pady=14)
        btn(row, "Crear respaldo ahora", self.backup, color=GREEN, hover=GREEN_DARK, width=190).pack(side="left")
        btn_light(row, "Guardar copia en otra ubicación…", self.backup_as, width=250).pack(side="left", padx=8)
        btn_light(row, "📂 Abrir carpeta de datos", lambda: open_file(DATA_DIR), width=210).pack(side="left")
        row2 = ctk.CTkFrame(bk, fg_color="transparent")
        row2.pack(anchor="w", padx=18, pady=(0, 14))
        btn(row2, "♻️  Restaurar respaldo…", self.restore, color=AMBER, hover="#B45309", width=210
            ).pack(side="left")
        ctk.CTkLabel(row2, text=f"Cada día se crea un respaldo automático (últimos 15) en {BACKUP_DIR}",
                     font=("Segoe UI", 11), text_color=GRAY).pack(side="left", padx=12)

    def on_show(self):
        self.load()

    def load(self):
        self.tree.delete(*self.tree.get_children())
        for r in query("SELECT * FROM usuarios ORDER BY rol, usuario"):
            perms = user_perms(dict(r))
            acceso = "Todo" if r["rol"] == "admin" else (
                ", ".join(lbl for k, lbl in SECCIONES if k in perms) or "Sin acceso")
            self.tree.insert("", "end", iid=str(r["id"]), tags=("" if r["activo"] else "off",),
                             values=(r["usuario"], r["nombre"], ROLES[r["rol"]],
                                     "Activo" if r["activo"] else "Inactivo", acceso))

    def edit(self):
        s = self.tree.selection()
        if not s:
            return toast(self, "Selecciona un usuario", "warn")
        UserModal(self, dict(query("SELECT * FROM usuarios WHERE id=?", (int(s[0]),))[0]))

    def delete(self):
        """Elimina un usuario para siempre (distinto de marcarlo como inactivo)."""
        s = self.tree.selection()
        if not s:
            return toast(self, "Selecciona un usuario", "warn")
        uid = int(s[0])
        u = dict(query("SELECT * FROM usuarios WHERE id=?", (uid,))[0])
        if uid == self.app.user["id"]:
            return alert(self, "No se puede eliminar",
                         "No puedes eliminar tu propio usuario mientras tienes la sesión abierta.", "warn")
        if u["rol"] == "admin" and u["activo"] and query(
                "SELECT COUNT(*) n FROM usuarios WHERE rol='admin' AND activo=1 AND id<>?", (uid,))[0]["n"] == 0:
            return alert(self, "No se puede eliminar",
                         "Es el único administrador activo. Crea o activa otro administrador primero.", "warn")
        ventas = query("SELECT COUNT(*) n FROM ventas WHERE usuario_id=?", (uid,))[0]["n"]
        cajas = query("SELECT COUNT(*) n FROM cajas WHERE usuario_id=?", (uid,))[0]["n"]
        vales = query("SELECT COUNT(*) n FROM vales WHERE usuario_id=?", (uid,))[0]["n"]
        msg = (f"Se eliminará para siempre a «{u['nombre']}» ({u['usuario']}). "
               "Esta acción no se puede deshacer.")
        h = 240
        if ventas or cajas or vales:
            msg += (f"\n\nTiene {ventas} venta(s), {cajas} caja(s) y {vales} vale(s) registrados. "
                    "Seguirán en los reportes, pero en «Atendió» aparecerá «-». "
                    "Si solo quieres quitarle el acceso, mejor márcalo como inactivo en Editar.")
            h = 380

        def do():
            execute("DELETE FROM usuarios WHERE id=?", (uid,))
            self.load()
            toast(self, f"Usuario «{u['usuario']}» eliminado", "ok")
        confirm(self, "Eliminar usuario", msg, do, "Sí, eliminar", RED, h)

    @staticmethod
    def _copy_db(dest):
        with closing(conn()) as src, closing(sqlite3.connect(dest)) as dst:
            src.backup(dst)

    def backup(self):
        dest = BACKUP_DIR / f"respaldo_{datetime.now():%Y%m%d_%H%M%S}.db"
        self._copy_db(dest)
        toast(self, f"Respaldo creado: {dest.name}", "ok")

    def restore(self):
        path = filedialog.askopenfilename(
            parent=self, title="Elegir respaldo a restaurar", initialdir=str(BACKUP_DIR),
            filetypes=[("Respaldo (base de datos)", "*.db"), ("Todos los archivos", "*.*")])
        if not path:
            return
        ok, msg = validate_backup(path)
        if not ok:
            return alert(self, "Respaldo no válido", msg, "warn")
        if Path(path).resolve() == DB_PATH.resolve():
            return alert(self, "Respaldo no válido", "Elige un archivo de respaldo, no la base de datos actual.", "warn")
        fecha = datetime.fromtimestamp(Path(path).stat().st_mtime).strftime("%d/%m/%Y %H:%M")
        app = self.app

        def do():
            try:
                restore_from(path)
            except Exception as ex:
                logger.exception("No se pudo restaurar el respaldo")
                return alert(app, "No se pudo restaurar", str(ex))
            app.show_login()
            toast(app, "✅  Respaldo restaurado. Inicia sesión de nuevo", "ok")
        confirm(self, "Restaurar respaldo",
                f"Se reemplazarán TODOS los datos actuales por los de:\n{Path(path).name}\n(guardado el {fecha}).\n\n"
                "Antes se guarda una copia de lo actual, por si te arrepientes.",
                do, "Sí, restaurar", AMBER)

    def backup_as(self):
        dest = filedialog.asksaveasfilename(defaultextension=".db", filetypes=[("Base de datos", "*.db")],
                                            initialfile=f"respaldo_{datetime.now():%Y%m%d_%H%M%S}.db")
        if dest:
            self._copy_db(dest)
            toast(self, "Respaldo guardado", "ok")


def build_vale_ticket(vid, reimpresion=False):
    v = query("""SELECT v.*, COALESCE(u.nombre,'-') cajero FROM vales v
                 LEFT JOIN usuarios u ON u.id=v.usuario_id WHERE v.id=?""", (vid,))[0]
    doc = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Vale {vid:06d}</title>
<style>{TICKET_CSS}</style></head><body>
{ticket_encabezado()}{_banner_reimpresion(reimpresion)}<p class="c">CAMBIO DE VALE DE DESPENSA</p><hr>
<p class="s">Folio: V-{vid:06d}<br>Fecha: {v['fecha']}<br>Atendió: {html.escape(v['cajero'])}
<br>Ref: {html.escape(v['referencia'] or '-')}</p><hr>
<table><tr><td>Monto del vale</td><td class="r">{money(v['monto'])}</td></tr>
<tr><td>Comisión</td><td class="r">-{money(v['comision_cliente'])}</td></tr>
<tr class="t"><td>Efectivo entregado</td><td class="r">{money(v['efectivo_entregado'])}</td></tr></table><hr>
<p class="c">¡Gracias!</p><script>window.onload=function(){{window.print()}}</script></body></html>"""
    path = TICKETS_DIR / f"vale_{vid:06d}.html"
    path.write_text(doc, encoding="utf-8")
    return path


class VouchersPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(2, weight=1)
        self.header("Cambio de vales de despensa", "Se cobra en la terminal y se entrega efectivo")
        top = ctk.CTkFrame(self, fg_color="transparent")
        top.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        top.grid_columnconfigure((0, 1), weight=1, uniform="v")

        form = ctk.CTkFrame(top, fg_color=SURFACE, corner_radius=14)
        form.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        ctk.CTkLabel(form, text="Monto del vale cobrado en terminal", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=20, pady=(16, 2))
        self.monto = ctk.CTkEntry(form, height=52, font=("Segoe UI", 22, "bold"), placeholder_text="$0.00")
        self.monto.pack(fill="x", padx=20)
        self.monto.bind("<KeyRelease>", lambda e: self.calc())
        self.monto.bind("<Return>", lambda e: self.registrar())
        self.ref = ctk.CTkEntry(form, height=38, placeholder_text="Referencia / autorización (opcional)")
        self.ref.pack(fill="x", padx=20, pady=(8, 0))
        self.com_lbl = ctk.CTkLabel(form, text="Comisión: $0.00", font=("Segoe UI", 14), text_color=AMBER)
        self.com_lbl.pack(anchor="w", padx=20, pady=(10, 0))
        ctk.CTkLabel(form, text="ENTREGAR EN EFECTIVO", font=("Segoe UI", 11, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=20, pady=(6, 0))
        self.cash_lbl = ctk.CTkLabel(form, text="$0.00", font=("Segoe UI", 40, "bold"), text_color=GREEN)
        self.cash_lbl.pack(anchor="w", padx=20)
        btn(form, "✔  REGISTRAR CAMBIO DE VALE", self.registrar, color=GREEN, hover=GREEN_DARK,
            height=56, font=("Segoe UI", 16, "bold")).pack(fill="x", padx=20, pady=16)

        cfg = ctk.CTkFrame(top, fg_color=SURFACE, corner_radius=14)
        cfg.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        ctk.CTkLabel(cfg, text="Comisiones", font=("Segoe UI", 15, "bold"), text_color=DARK
                     ).pack(anchor="w", padx=20, pady=(16, 0))
        ctk.CTkLabel(cfg, text="3% = $3 por cada $100.  4% = $4 por cada $100.", font=("Segoe UI", 12),
                     text_color=GRAY).pack(anchor="w", padx=20, pady=(0, 8))
        ctk.CTkLabel(cfg, text="Lo que cobra la terminal al negocio (%)", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=20)
        self.p_term = ctk.CTkEntry(cfg, height=38)
        self.p_term.pack(fill="x", padx=20, pady=(2, 8))
        ctk.CTkLabel(cfg, text="Lo que se descuenta al cliente (%)", font=("Segoe UI", 12, "bold"),
                     text_color=GRAY).pack(anchor="w", padx=20)
        self.p_cli = ctk.CTkEntry(cfg, height=38)
        self.p_cli.pack(fill="x", padx=20, pady=(2, 8))
        self.save_btn = btn(cfg, "Guardar comisiones", self.save_cfg, width=200)
        self.save_btn.pack(anchor="w", padx=20, pady=(4, 16))

        box, self.tree = make_tree(self, [
            ("f", "Folio", 90, "center"), ("h", "Hora", 80, "center"), ("r", "Referencia", 170, "center"),
            ("m", "Monto vale", 110, "center"), ("c", "Comisión", 100, "center"), ("e", "Efectivo entregado", 150, "center"),
            ("g", "Ganancia", 100, "center")], 6)
        box.grid(row=2, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", self.reprint)
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=3, column=0, sticky="e", pady=(6, 0))

    def rates(self):
        return get_cfg("vales_terminal", 3.0), get_cfg("vales_cliente", 3.0)

    def on_show(self):
        t, c = self.rates()
        for e, v in ((self.p_term, t), (self.p_cli, c)):
            e.configure(state="normal")
            e.delete(0, "end")
            e.insert(0, f"{v:g}")
        if self.app.user["rol"] != "admin":
            self.p_term.configure(state="disabled")
            self.p_cli.configure(state="disabled")
            self.save_btn.pack_forget()
        self.calc()
        self.load()
        self.monto.focus_set()

    def save_cfg(self):
        t, c = parse_float(self.p_term.get()), parse_float(self.p_cli.get())
        if t is None or c is None or not (0 <= t < 100) or not (0 <= c < 100):
            return toast(self, "Porcentajes inválidos", "error")
        set_cfg("vales_terminal", t)
        set_cfg("vales_cliente", c)
        self.calc()
        toast(self, "Comisiones guardadas", "ok")

    def calc(self):
        m = parse_float(self.monto.get(), 0) or 0
        _, pc = self.rates()
        com = round(m * pc / 100, 2)
        self.com_lbl.configure(text=f"Comisión al cliente ({pc:g}%): {money(com)}")
        self.cash_lbl.configure(text=money(max(m - com, 0)))

    def registrar(self):
        m = parse_float(self.monto.get())
        if m is None or m <= 0:
            return toast(self, "Captura el monto del vale", "warn")
        caja = caja_abierta()
        if not caja:
            return alert(self, "Caja cerrada",
                         "Abre la caja antes de entregar efectivo.\nVe a Operaciones ▸ Apertura de caja.", "warn")
        pt, pc = self.rates()
        cc, ct = round(m * pc / 100, 2), round(m * pt / 100, 2)
        vid = execute("""INSERT INTO vales(fecha,usuario_id,caja_id,referencia,monto,comision_cliente,
                         comision_terminal,efectivo_entregado) VALUES(?,?,?,?,?,?,?,?)""",
                      (now(), self.app.user["id"], caja["id"], self.ref.get().strip(), m, cc, ct,
                       round(m - cc, 2)))
        open_file(build_vale_ticket(vid))
        self.monto.delete(0, "end")
        self.ref.delete(0, "end")
        self.calc()
        self.load()
        self.app.refresh_pages(("dashboard", "corte"))
        toast(self, f"✅  Vale registrado · entrega {money(m - cc)}", "ok")

    def load(self):
        self.tree.delete(*self.tree.get_children())
        rows = query("SELECT * FROM vales WHERE date(fecha)=? ORDER BY id DESC", (today(),))
        for r in rows:
            self.tree.insert("", "end", iid=str(r["id"]), values=(
                f"V-{r['id']:05d}", r["fecha"][11:16], r["referencia"] or "—", money(r["monto"]),
                money(r["comision_cliente"]), money(r["efectivo_entregado"]),
                money(r["comision_cliente"] - r["comision_terminal"])))
        self.footer.configure(text=f"Hoy: {len(rows)} vale(s)  ·  Efectivo entregado: "
                                   f"{money(sum(r['efectivo_entregado'] for r in rows))}  ·  Ganancia: "
                                   f"{money(sum(r['comision_cliente'] - r['comision_terminal'] for r in rows))}")

    def reprint(self, _=None):
        s = self.tree.selection()
        if s:
            open_file(build_vale_ticket(int(s[0]), reimpresion=True))


# ------------------------------------------------------------------ REPORTES, ENTRADAS Y VENTANAS EXTRA
def exportar_excel(widget, base, sheets):
    """Pide dónde guardar, genera el .xlsx con los datos que se ven en pantalla y lo abre."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = filedialog.asksaveasfilename(
        parent=widget, title="Guardar reporte en Excel", initialdir=str(REPORTS_DIR),
        initialfile=f"{base}.xlsx", defaultextension=".xlsx", filetypes=[("Libro de Excel", "*.xlsx")])
    if not path:
        return
    try:
        write_xlsx(path, sheets)
    except ImportError:
        return alert(widget, "Falta un componente", "Instala openpyxl:  pip install openpyxl")
    except PermissionError:
        return alert(widget, "Archivo en uso",
                     "Cierra ese archivo si lo tienes abierto en Excel, o elige otro nombre.", "warn")
    except Exception as ex:
        logger.exception("No se pudo exportar a Excel")
        return alert(widget, "No se pudo exportar", str(ex))
    toast(widget, f"✅  Excel guardado: {Path(path).name}", "ok")
    open_file(path)


class PeriodBar(ctk.CTkFrame):
    """Selector de periodo: Hoy / Semana / Mes / Mes anterior / Personalizado (fechas AAAA-MM-DD)."""

    def __init__(self, parent, on_change, default="Mes"):
        super().__init__(parent, fg_color=SURFACE, corner_radius=14)
        self.on_change = on_change
        
        # Envoltorio centrado
        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(anchor="center", padx=20, pady=14)
        
        # Segmentados principales centrados
        self.seg = Segmented(inner, PERIODOS, command=self._pick, seg_width=112, height=40)
        self.seg.pack(anchor="center", pady=(0, 10))
        
        # Fila de fechas centrada
        fechas = ctk.CTkFrame(inner, fg_color="transparent")
        fechas.pack(anchor="center")
        
        ctk.CTkLabel(fechas, text="Desde:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        self.d1 = ctk.CTkEntry(fechas, width=110, height=36, justify="center", font=("Segoe UI", 12))
        self.d1.pack(side="left", padx=(0, 4))
        btn_light(fechas, "📅", lambda: CalendarModal(self, lambda dt: (self.d1.delete(0, "end"), self.d1.insert(0, dt), self._apply())), width=36, height=36).pack(side="left", padx=(0, 16))

        ctk.CTkLabel(fechas, text="Hasta:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        self.d2 = ctk.CTkEntry(fechas, width=110, height=36, justify="center", font=("Segoe UI", 12))
        self.d2.pack(side="left", padx=(0, 4))
        btn_light(fechas, "📅", lambda: CalendarModal(self, lambda dt: (self.d2.delete(0, "end"), self.d2.insert(0, dt), self._apply())), width=36, height=36).pack(side="left", padx=(0, 12))

        self.apply_btn = btn(fechas, "Aplicar", self._apply, width=90, height=36, font=("Segoe UI", 12, "bold"))
        
        for e in (self.d1, self.d2):
            e.bind("<Return>", lambda ev: self._apply())
        self.seg.set(default)
        self._pick(default, notify=False)

    def _pick(self, nombre, notify=True):
        rango = period_range(nombre)
        custom = rango is None
        for e, v in ((self.d1, rango[0] if rango else None), (self.d2, rango[1] if rango else None)):
            e.configure(state="normal")
            if v is not None:
                e.delete(0, "end")
                e.insert(0, v.isoformat())
            e.configure(state="normal" if custom else "disabled")
        if custom:
            self.apply_btn.pack(side="left", padx=5)
        else:
            self.apply_btn.pack_forget()
        if notify and not custom:
            self.on_change()

    def _apply(self):
        self.on_change()

    def refresh(self):
        nombre = self.seg.get()
        if nombre != "Personalizado":
            self._pick(nombre, notify=False)

    def get_range(self, quiet=False):
        a, b = parse_date(self.d1.get()), parse_date(self.d2.get())
        if a is None or b is None:
            if not quiet:
                toast(self, "Escribe las fechas con formato AAAA-MM-DD", "error")
            return None
        if a > b:
            if not quiet:
                toast(self, "La fecha inicial no puede ser posterior a la final", "error")
            return None
        return a.isoformat(), b.isoformat()
    
    """Selector de periodo: Hoy / Semana / Mes / Mes anterior / Personalizado (fechas AAAA-MM-DD)."""

    def __init__(self, parent, on_change, default="Mes"):
        super().__init__(parent, fg_color=SURFACE, corner_radius=14)
        self.on_change = on_change
        
        inner = ctk.CTkFrame(self, fg_color="transparent")
        inner.pack(fill="x", padx=20, pady=14)
        
        # Segmentados principales centrados o distribuidos
        self.seg = Segmented(inner, PERIODOS, command=self._pick, seg_width=112, height=40)
        self.seg.pack(anchor="center", pady=(0, 10))
        
        # Fila de fechas centrada
        fechas = ctk.CTkFrame(inner, fg_color="transparent")
        fechas.pack(anchor="center")
        
        ctk.CTkLabel(fechas, text="Desde:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        self.d1 = ctk.CTkEntry(fechas, width=110, height=36, justify="center", font=("Segoe UI", 12))
        self.d1.pack(side="left", padx=(0, 4))
        btn_light(fechas, "📅", lambda: CalendarModal(self, lambda dt: (self.d1.delete(0, "end"), self.d1.insert(0, dt), self._apply())), width=36, height=36).pack(side="left", padx=(0, 16))

        ctk.CTkLabel(fechas, text="Hasta:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 4))
        self.d2 = ctk.CTkEntry(fechas, width=110, height=36, justify="center", font=("Segoe UI", 12))
        self.d2.pack(side="left", padx=(0, 4))
        btn_light(fechas, "📅", lambda: CalendarModal(self, lambda dt: (self.d2.delete(0, "end"), self.d2.insert(0, dt), self._apply())), width=36, height=36).pack(side="left", padx=(0, 12))

        self.apply_btn = btn(fechas, "Aplicar", self._apply, width=90, height=36, font=("Segoe UI", 12, "bold"))
        
        for e in (self.d1, self.d2):
            e.bind("<Return>", lambda ev: self._apply())
        self.seg.set(default)
        self._pick(default, notify=False)

    def _pick(self, nombre, notify=True):
        rango = period_range(nombre)
        custom = rango is None
        for e, v in ((self.d1, rango[0] if rango else None), (self.d2, rango[1] if rango else None)):
            e.configure(state="normal")
            if v is not None:
                e.delete(0, "end")
                e.insert(0, v.isoformat())
            e.configure(state="normal" if custom else "disabled")
        if custom:
            self.apply_btn.pack(side="left", padx=5)
        else:
            self.apply_btn.pack_forget()
        if notify and not custom:
            self.on_change()

    def _apply(self):
        self.on_change()

    def refresh(self):
        nombre = self.seg.get()
        if nombre != "Personalizado":
            self._pick(nombre, notify=False)

    def get_range(self, quiet=False):
        a, b = parse_date(self.d1.get()), parse_date(self.d2.get())
        if a is None or b is None:
            if not quiet:
                toast(self, "Escribe las fechas con formato AAAA-MM-DD", "error")
            return None
        if a > b:
            if not quiet:
                toast(self, "La fecha inicial no puede ser posterior a la final", "error")
            return None
        return a.isoformat(), b.isoformat()


class ProfitView(ctk.CTkFrame):
    """Reporte de ganancias por periodo (con exportación a Excel)."""
    COLS = [("p", "Periodo", 210, "center"), ("t", "Tickets", 70, "center"), ("v", "Ventas", 105, "center"),
            ("c", "Costo", 105, "center"), ("gv", "Gan. ventas", 105, "center"), ("vl", "Vales", 60, "center"),
            ("gl", "Gan. vales", 100, "center"), ("g", "Gan. total", 110, "center"), ("m", "Margen", 75, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.resumen, self.filas = None, None, []
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=20, pady=10)
        
        # Contenedor izquierdo para agrupar
        group_frame = ctk.CTkFrame(opts_inner, fg_color="transparent")
        group_frame.pack(side="left")
        
        ctk.CTkLabel(group_frame, text="Agrupar por:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 10))
        self.group = Segmented(group_frame, ["Día", "Semana", "Mes"], command=lambda v: self.load(),
                               seg_width=95, height=36, font=("Segoe UI", 12, "bold"))
        self.group.set("Día")
        self.group.pack(side="left")
        
        # Botón de Excel a la derecha pero dentro de la misma barra simétrica
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=2, column=0, sticky="ew", pady=(2, 6))
        cards.grid_columnconfigure(tuple(range(5)), weight=1, uniform="k")
        self.kpi = {}
        defs = [("ventas", "VENTAS", DARK), ("costo", "COSTO MERCANCÍA", AMBER),
                ("gan_ventas", "GANANCIA EN VENTAS", PRIMARY), ("gan_vales", "GANANCIA POR VALES", PRIMARY),
                ("gan_total", "GANANCIA TOTAL", GREEN)]
        for i, (k, t, col) in enumerate(defs):
            card = ctk.CTkFrame(cards, fg_color=SURFACE, corner_radius=14)
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            ctk.CTkLabel(card, text=t, font=("Segoe UI", 10, "bold"), text_color=GRAY
                         ).pack(anchor="w", padx=14, pady=(10, 0))
            v = ctk.CTkLabel(card, text="$0.00", font=("Segoe UI", 20, "bold"), text_color=col)
            v.pack(anchor="w", padx=14)
            s = ctk.CTkLabel(card, text="", font=("Segoe UI", 10), text_color=GRAY)
            s.pack(anchor="w", padx=14, pady=(0, 10))
            self.kpi[k] = (v, s)

        box, self.tree = make_tree(self, self.COLS, 8)
        box.grid(row=3, column=0, sticky="nsew")
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            resumen, filas = profit_report(rng[0], rng[1], self.group.get())
        except Exception:
            logger.exception("No se pudo generar el reporte de ganancias")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        self.rng, self.resumen, self.filas = rng, resumen, filas
        s = resumen
        self.kpi["ventas"][0].configure(text=money(s["ventas"]))
        self.kpi["ventas"][1].configure(text=f"{s['tickets']} ticket(s) · prom. {money(s['ticket_prom'])}")
        self.kpi["costo"][0].configure(text=money(s["costo"]))
        self.kpi["costo"][1].configure(text="Mercancía vendida")
        self.kpi["gan_ventas"][0].configure(text=money(s["gan_ventas"]))
        self.kpi["gan_ventas"][1].configure(text=f"Margen {s['margen'] * 100:.1f}%")
        self.kpi["gan_vales"][0].configure(text=money(s.get("gan_val_net", s["gan_vales"])))
        self.kpi["gan_vales"][1].configure(text=f"{s['vales']} vale(s)")
        self.kpi["gan_total"][0].configure(text=money(s["gan_total"]))
        self.kpi["gan_total"][1].configure(text="Ventas + vales")
        self.tree.delete(*self.tree.get_children())
        for f in filas:
            self.tree.insert("", "end", tags=("red",) if f["gan_total"] < 0 else (), values=(
                f["periodo"], f["tickets"], money(f["ventas"]), money(f["costo"]), money(f["gan_ventas"]),
                f["vales"], money(f["gan_vales"]), money(f["gan_total"]), f"{f['margen'] * 100:.1f}%"))
        self.footer.configure(
            text=f"{len(filas)} periodo(s)  ·  {fmt_date(rng[0])} al {fmt_date(rng[1])}  ·  "
                 f"Ganancia total: {money(s['gan_total'])}")

    def export(self):
        if not self.filas:
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        s, grupo = self.resumen, self.group.get()
        a, b = self.rng
        rows = [[f["periodo"], f["tickets"], f["ventas"], f["costo"], f["gan_ventas"], f["vales"],
                 f["gan_vales"], f["gan_total"], f["margen"]] for f in self.filas]
        total = ["TOTAL", s["tickets"], s["ventas"], s["costo"], s["gan_ventas"], s["vales"], s["gan_vales"],
                 s["gan_total"], s["margen"]]
        sheet = {
            "name": "Ganancias", "title": "Reporte de ganancias por periodo",
            "info": [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Agrupado por: {grupo}",
                     f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}",
                     "Ganancia = ventas - costo de la mercancía + comisión de vales"],
            "headers": ["Periodo", "Tickets", "Ventas", "Costo mercancía", "Ganancia en ventas", "Vales",
                        "Ganancia por vales", "Ganancia total", "Margen (ventas)"],
            "rows": rows, "total": total,
            "fmts": [None, "#,##0", MONEY_FMT, MONEY_FMT, MONEY_FMT, "#,##0", MONEY_FMT, MONEY_FMT, "0.0%"],
            "widths": [30, 10, 16, 18, 20, 9, 20, 18, 16]}
        exportar_excel(self, f"ganancias_{a}_a_{b}", [sheet])

class RankingView(ctk.CTkFrame):
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        
        # 1. Columna única para la barra superior (mismo comportamiento que Ganancias)
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        # Barra del selector de periodo (Hoy, Semana, Mes...) centrado en las 2 columnas
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # Tarjeta de opciones y filtros alineada
        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=16, pady=10)
        
        left_opts = ctk.CTkFrame(opts_inner, fg_color="transparent")
        left_opts.pack(side="left")
        
        ctk.CTkLabel(left_opts, text="Mostrar:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 6))
        self.topn = ctk.CTkComboBox(left_opts, values=["5", "10", "15", "20", "30"], width=80, height=36,
                                    state="readonly", command=lambda v: self.load(), font=("Segoe UI", 12))
        self.topn.set("10")
        self.topn.pack(side="left", padx=(0, 16))
        
        self.sin = ctk.CTkCheckBox(left_opts, text="Incluir sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(0, 12))
        
        self.srv = ctk.CTkCheckBox(left_opts, text="Incluir servicios",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left")
        
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        # Tablas de más y menos vendidos en 2 columnas
        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"]),
                "—" if f["stock"] is None else f["stock"]))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])
        
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        # PeriodBar ocupando ambas columnas y alineado horizontalmente al centro
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # Tarjeta de opciones
        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=16, pady=10)
        
        left_opts = ctk.CTkFrame(opts_inner, fg_color="transparent")
        left_opts.pack(side="left")
        
        ctk.CTkLabel(left_opts, text="Mostrar:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 6))
        self.topn = ctk.CTkComboBox(left_opts, values=["5", "10", "15", "20", "30"], width=80, height=36,
                                    state="readonly", command=lambda v: self.load(), font=("Segoe UI", 12))
        self.topn.set("10")
        self.topn.pack(side="left", padx=(0, 16))
        
        self.sin = ctk.CTkCheckBox(left_opts, text="Incluir sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(0, 12))
        
        self.srv = ctk.CTkCheckBox(left_opts, text="Incluir servicios",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left")
        
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"]),
                "—" if f["stock"] is None else f["stock"]))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])
        
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        # Selector de periodo centrado
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # Barra de opciones y filtros centrada/equilibrada en tarjeta
        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=16, pady=10)
        
        left_opts = ctk.CTkFrame(opts_inner, fg_color="transparent")
        left_opts.pack(side="left")
        
        ctk.CTkLabel(left_opts, text="Mostrar:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 6))
        self.topn = ctk.CTkComboBox(left_opts, values=["5", "10", "15", "20", "30"], width=80, height=36,
                                    state="readonly", command=lambda v: self.load(), font=("Segoe UI", 12))
        self.topn.set("10")
        self.topn.pack(side="left", padx=(0, 16))
        
        self.sin = ctk.CTkCheckBox(left_opts, text="Incluir sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(0, 12))
        
        self.srv = ctk.CTkCheckBox(left_opts, text="Incluir servicios",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left")
        
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"],
                "—" if f["stock"] is None else f["stock"])))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        # Selector de periodo centrado
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # Barra de opciones y filtros centrada/equilibrada en tarjeta
        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=16, pady=10)
        
        left_opts = ctk.CTkFrame(opts_inner, fg_color="transparent")
        left_opts.pack(side="left")
        
        ctk.CTkLabel(left_opts, text="Mostrar:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 6))
        self.topn = ctk.CTkComboBox(left_opts, values=["5", "10", "15", "20", "30"], width=80, height=36,
                                    state="readonly", command=lambda v: self.load(), font=("Segoe UI", 12))
        self.topn.set("10")
        self.topn.pack(side="left", padx=(0, 16))
        
        self.sin = ctk.CTkCheckBox(left_opts, text="Incluir sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(0, 12))
        
        self.srv = ctk.CTkCheckBox(left_opts, text="Incluir servicios",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left")
        
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"],
                "—" if f["stock"] is None else f["stock"])))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        self.grid_columnconfigure(0, weight=1)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(3, weight=1)
        
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        # Barra de opciones en tarjeta simétrica
        opts = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, 8))
        
        opts_inner = ctk.CTkFrame(opts, fg_color="transparent")
        opts_inner.pack(fill="x", padx=16, pady=10)
        
        left_opts = ctk.CTkFrame(opts_inner, fg_color="transparent")
        left_opts.pack(side="left")
        
        ctk.CTkLabel(left_opts, text="Mostrar:", text_color=GRAY, font=("Segoe UI", 12, "bold")).pack(side="left", padx=(0, 6))
        self.topn = ctk.CTkComboBox(left_opts, values=["5", "10", "15", "20", "30"], width=80, height=36,
                                    state="readonly", command=lambda v: self.load(), font=("Segoe UI", 12))
        self.topn.set("10")
        self.topn.pack(side="left", padx=(0, 16))
        
        self.sin = ctk.CTkCheckBox(left_opts, text="Incluir sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(0, 12))
        
        self.srv = ctk.CTkCheckBox(left_opts, text="Incluir servicios",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left")
        
        btn(opts_inner, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170,
            height=36, font=("Segoe UI", 13, "bold")).pack(side="right")

        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"]),
                "—" if f["stock"] is None else f["stock"]))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])
    """Productos más y menos vendidos del periodo (con exportación a Excel)."""
    COLS = [("n", "#", 30, "center"), ("p", "Producto", 170, "center"), ("q", "Piezas", 58, "center"),
            ("i", "Ingresos", 88, "center"), ("g", "Ganancia", 88, "center"), ("s", "Stock", 52, "center")]

    def __init__(self, page):
        super().__init__(page, fg_color="transparent")
        self.page = page
        self.rng, self.mas, self.menos = None, [], []
        self.grid_columnconfigure((0, 1), weight=1, uniform="r")
        self.grid_rowconfigure(3, weight=1)
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 8))

        opts = ctk.CTkFrame(self, fg_color="transparent")
        opts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 6))
        ctk.CTkLabel(opts, text="Mostrar", text_color=GRAY, font=("Segoe UI", 13)).pack(side="left", padx=(0, 8))
        self.topn = ctk.CTkComboBox(opts, values=["5", "10", "15", "20", "30"], width=90, height=40,
                                    state="readonly", command=lambda v: self.load())
        self.topn.set("10")
        self.topn.pack(side="left")
        self.sin = ctk.CTkCheckBox(opts, text="Incluir productos sin ventas", font=("Segoe UI", 12),
                                   command=self.load)
        self.sin.select()
        self.sin.pack(side="left", padx=(18, 0))
        self.srv = ctk.CTkCheckBox(opts, text="Incluir servicios (copias, impresiones…)",
                                   font=("Segoe UI", 12), command=self.load)
        self.srv.pack(side="left", padx=(18, 0))
        btn(opts, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=190,
            height=38).pack(side="right")

        for col, titulo in ((0, "🏆  Más vendidos"), (1, "📉  Menos vendidos")):
            ctk.CTkLabel(self, text=titulo, font=("Segoe UI", 16, "bold"), text_color=DARK
                         ).grid(row=2, column=col, sticky="w", padx=(4, 0), pady=(4, 4))
        box, self.t_mas = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=0, sticky="nsew", padx=(0, 6))
        box, self.t_menos = make_tree(self, self.COLS, 10)
        box.grid(row=3, column=1, sticky="nsew", padx=(6, 0))
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, columnspan=2, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    @staticmethod
    def _fill(tree, filas):
        tree.delete(*tree.get_children())
        for i, f in enumerate(filas, 1):
            tree.insert("", "end", tags=("amber",) if f["piezas"] == 0 else (), values=(
                i, f["nombre"], f["piezas"], money(f["ingresos"]), money(f["ganancia"]),
                "—" if f["stock"] is None else f["stock"]))

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            filas = sales_ranking(rng[0], rng[1], bool(self.srv.get()), bool(self.sin.get()))
        except Exception:
            logger.exception("No se pudo generar el reporte de productos más y menos vendidos")
            return toast(self, "No se pudo generar el reporte (revisa el registro de errores)", "error")
        n = int(self.topn.get())
        vendidos = [f for f in filas if f["piezas"] > 0]
        self.mas = sorted(vendidos, key=lambda f: (-f["piezas"], -f["ingresos"], norm(f["nombre"])))[:n]
        # entre los que menos salen, primero los que tienen más mercancía parada en stock
        self.menos = sorted(filas, key=lambda f: (f["piezas"], -(f["stock"] or 0), norm(f["nombre"])))[:n]
        self.rng = rng
        self._fill(self.t_mas, self.mas)
        self._fill(self.t_menos, self.menos)
        self.footer.configure(
            text=f"{len(vendidos)} producto(s) vendido(s)  ·  {len(filas) - len(vendidos)} sin ventas  ·  "
                 f"{fmt_date(rng[0])} al {fmt_date(rng[1])}")

    def export(self):
        if not (self.mas or self.menos):
            return toast(self, "No hay datos en este periodo para exportar", "warn")
        a, b = self.rng
        info = [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}  ·  Mostrando {self.topn.get()} productos",
                f"Generado: {now()}  ·  Usuario: {self.page.app.user['nombre']}"]

        def hoja(nombre, titulo, filas):
            return {"name": nombre, "title": titulo, "info": info,
                    "headers": ["#", "Producto", "Piezas vendidas", "Ingresos", "Ganancia", "Stock actual"],
                    "rows": [[i, f["nombre"], f["piezas"], f["ingresos"], f["ganancia"], f["stock"]]
                             for i, f in enumerate(filas, 1)],
                    "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT, "#,##0"],
                    "widths": [6, 42, 16, 16, 16, 14]}
        exportar_excel(self, f"productos_mas_y_menos_vendidos_{a}_a_{b}", [
            hoja("Más vendidos", "Productos más vendidos", self.mas),
            hoja("Menos vendidos", "Productos menos vendidos", self.menos)])


class ReportsPage(Page):
    TABS = ("💰  Ganancias por periodo", "🏆  Más y menos vendidos")

    def __init__(self, app):
        super().__init__(app)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)
        self.header("Reportes", "Ganancias y rotación de productos")
        
        # Contenedor para centrar las pestañas principales
        tabs_container = ctk.CTkFrame(self, fg_color="transparent")
        tabs_container.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        
        self.tabs = Segmented(tabs_container, list(self.TABS), command=self.show_tab, seg_width=270, height=46,
                              font=("Segoe UI", 13, "bold"))
        self.tabs.pack(anchor="center")
        
        self.views = {self.TABS[0]: ProfitView(self), self.TABS[1]: RankingView(self)}
        for v in self.views.values():
            v.grid(row=2, column=0, sticky="nsew")
        self.tabs.set(self.TABS[0])
        self.views[self.TABS[0]].tkraise()

    def show_tab(self, name):
        self.views[name].tkraise()
        self.views[name].on_show()

    def on_show(self):
        self.views[self.tabs.get()].on_show()

        #  CALENDARIO PARA DATOS

class CalendarModal(Modal):
    """Ventana flotante con un calendario interactivo que incluye selectores rápidos de mes y año."""
    def __init__(self, parent, callback):
        super().__init__(parent, "Seleccionar Fecha", 340, 400)
        self.callback = callback
        self.current_date = datetime.now().date()
        self.selected_date = self.current_date
        
        self.meses_es = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", 
                           "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]
        
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=16, pady=(15, 10))
        
        btn_light(header, "◀", self.prev_month, width=36, height=36).pack(side="left")
        
        self.month_menu = ctk.CTkComboBox(header, values=self.meses_es, width=115, height=34,
                                          font=("Segoe UI", 12, "bold"), command=self.on_month_selected, state="readonly")
        self.month_menu.pack(side="left", padx=4)
        
        anos = [str(y) for y in range(2020, datetime.now().year + 6)]
        self.year_menu = ctk.CTkComboBox(header, values=anos, width=80, height=34,
                                         font=("Segoe UI", 12, "bold"), command=self.on_year_selected, state="readonly")
        self.year_menu.pack(side="left", padx=4)
        
        btn_light(header, "▶", self.next_month, width=36, height=36).pack(side="right")
        
        days_frame = ctk.CTkFrame(self, fg_color="transparent")
        days_frame.pack(fill="x", padx=20, pady=(5, 0))
        for i, d in enumerate(["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]):
            ctk.CTkLabel(days_frame, text=d, font=("Segoe UI", 11, "bold"), text_color=GRAY, width=40).grid(row=0, column=i, padx=2)
            
        self.grid_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.grid_frame.pack(fill="both", expand=True, padx=20, pady=5)
        
        btn(self, "Seleccionar esta fecha", self.confirm, color=GREEN, hover=GREEN_DARK, height=40).pack(fill="x", padx=20, pady=(5, 15))
        
        self.update_selectors()
        self.render_calendar()

    def update_selectors(self):
        self.month_menu.set(self.meses_es[self.current_date.month - 1])
        self.year_menu.set(str(self.current_date.year))

    def on_month_selected(self, choice):
        try:
            m_idx = self.meses_es.index(choice) + 1
            self.current_date = self.current_date.replace(month=m_idx, day=1)
            self.render_calendar()
        except ValueError:
            pass

    def on_year_selected(self, choice):
        try:
            y = int(choice)
            self.current_date = self.current_date.replace(year=y, day=1)
            self.render_calendar()
        except ValueError:
            pass

    def render_calendar(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()
            
        y, m = self.current_date.year, self.current_date.month
        self.update_selectors()
        
        first_day = datetime(y, m, 1).date()
        if m == 12:
            last_day = datetime(y + 1, 1, 1).date() - timedelta(days=1)
        else:
            last_day = datetime(y, m + 1, 1).date() - timedelta(days=1)
            
        start_col = first_day.weekday()
        current_row = 0
        current_col = start_col
        
        d = first_day
        while d <= last_day:
            is_selected = (d == self.selected_date)
            bg = PRIMARY if is_selected else "transparent"
            fg = "white" if is_selected else DARK
            
            b = ctk.CTkButton(self.grid_frame, text=str(d.day), width=38, height=34, corner_radius=8,
                              fg_color=bg, text_color=fg, hover_color=BORDER_HOVER,
                              command=lambda dt=d: self.select_date(dt))
            b.grid(row=current_row, column=current_col, padx=2, pady=2)
            
            current_col += 1
            if current_col > 6:
                current_col = 0
                current_row += 1
            d += timedelta(days=1)

    def prev_month(self):
        y, m = self.current_date.year, self.current_date.month
        if m == 1:
            self.current_date = self.current_date.replace(year=y-1, month=12, day=1)
        else:
            self.current_date = self.current_date.replace(month=m-1, day=1)
        self.render_calendar()

    def next_month(self):
        y, m = self.current_date.year, self.current_date.month
        if m == 12:
            self.current_date = self.current_date.replace(year=y+1, month=1, day=1)
        else:
            self.current_date = self.current_date.replace(month=m+1, day=1)
        self.render_calendar()

    def select_date(self, dt):
        self.selected_date = dt
        self.render_calendar()

    def confirm(self):
        self.callback(self.selected_date.strftime("%Y-%m-%d"))
        self.destroy()

# ------------------------------------------------------------------ ENTRADAS DE INVENTARIO
class EntriesPage(Page):
    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(3, weight=1)
        h = self.header("Entradas de inventario", "Registro y consulta de mercancía recibida")
        btn(h, "➕  Registrar entrada", lambda: EntryModal(self), color=GREEN, hover=GREEN_DARK,
            width=190).pack(side="right")
        btn(h, "🗑  Eliminar entrada", self.remove, color=RED, hover="#B91C1C",
            width=170).pack(side="right", padx=(0, 10))
        btn_light(h, "✏️  Editar entrada", self.edit, width=160).pack(side="right", padx=(0, 10))
        self.period = PeriodBar(self, self.load)
        self.period.grid(row=1, column=0, sticky="ew", pady=(0, 6))
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=2, column=0, sticky="ew", pady=(0, 8))
        self.search = ctk.CTkEntry(bar, height=40, width=540, font=("Segoe UI", 14),
                                   placeholder_text="Escanea el código para dar entrada, o escribe para buscar…")
        self.search.pack(side="left")
        self.search.bind("<KeyRelease>", lambda e: self.load(quiet=True))
        self.search.bind("<Return>", self.scan_enter)
        auto_scan(self.search, self.scan_enter)

        box, self.tree = make_tree(self, [
            ("f", "Fecha y hora", 135, "w"), ("p", "Producto", 240, "center"), ("c", "Cant.", 60, "center"),
            ("u", "Costo unit.", 90, "e"), ("t", "Total", 100, "e"), ("v", "Proveedor", 130, "center"),
            ("r", "Referencia", 110, "center"), ("k", "Tipo", 95, "center"), ("a", "Registró", 110, "center")], 14)
        box.grid(row=3, column=0, sticky="nsew")
        self.tree.bind("<Double-1>", lambda e: self.edit())
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=4, column=0, sticky="e", pady=(6, 0))

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)

    def focus_scan(self):
        self.after(250, self._focus)

    def _focus(self):
        try:
            self.search.focus_set()
        except tk.TclError:
            pass

    def _tras_escaneo(self, modal):
        self.search.delete(0, "end")
        self.load(quiet=True)
        modal.bind("<Destroy>", lambda e: self.after(150, self._focus) if e.widget is modal else None)

    def scan_enter(self, _=None):
        """Producto existente -> abre 'Registrar entrada' con el producto ya elegido; código nuevo -> ofrece crearlo."""
        txt = self.search.get().strip()
        if not txt:
            return
        rows = query("SELECT * FROM productos WHERE codigo=?", (txt,))
        if rows:
            if rows[0]["activo"]:
                self._tras_escaneo(EntryModal(self, dict(rows[0])))
            else:
                ofrecer_reactivar(self, rows[0], lambda np: self._tras_escaneo(EntryModal(self, np)))
        elif parece_codigo(txt) and not self.tree.get_children():
            confirm(self, "Código no registrado",
                    f"El código {txt} no está en el inventario.\n¿Quieres crear el producto nuevo?",
                    lambda: self._tras_escaneo(ProductModal(self, codigo=txt)), "Crear producto", color=GREEN, h=240)

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        q = norm(self.search.get())
        rows = query("""SELECT e.*, COALESCE(u.nombre,'-') usuario FROM entradas e
                        LEFT JOIN usuarios u ON u.id=e.usuario_id
                        WHERE date(e.fecha) BETWEEN ? AND ? ORDER BY e.id DESC LIMIT 3000""", rng)
        self.tree.delete(*self.tree.get_children())
        n = piezas = 0
        valor = 0.0
        for r in rows:
            if q and q not in norm(f"{r['producto']} {r['proveedor']} {r['referencia']} {r['tipo']}"):
                continue
            total = r["cantidad"] * r["costo_unitario"]
            self.tree.insert("", "end", iid=str(r["id"]), values=(
                f"{fmt_date(r['fecha'][:10])} {r['fecha'][11:16]}", r["producto"], r["cantidad"],
                money(r["costo_unitario"]), money(total), r["proveedor"] or "—", r["referencia"] or "—",
                r["tipo"], r["usuario"]))
            n += 1
            piezas += r["cantidad"]
            valor += total
        self.footer.configure(text=f"{n} entrada(s)  ·  {piezas} pieza(s)  ·  Valor: {money(valor)}")

    def edit(self):
        """Corrige una entrada ya registrada (cantidad, costo, proveedor, referencia)."""
        sel = self.tree.selection()
        if not sel:
            return toast(self, "Selecciona una entrada de la tabla", "warn")
        if self.app.user["rol"] != "admin":
            return alert(self, "Sin permiso", "Solo el administrador puede editar entradas.", "warn")
        rows = query("SELECT * FROM entradas WHERE id=?", (int(sel[0]),))
        if not rows:
            return self.load(quiet=True)
        EditEntryModal(self, dict(rows[0]))

    def remove(self):
        """Elimina una entrada del historial y descuenta del stock las piezas que había sumado."""
        sel = self.tree.selection()
        if not sel:
            return toast(self, "Selecciona una entrada de la tabla", "warn")
        if self.app.user["rol"] != "admin":
            return alert(self, "Sin permiso", "Solo el administrador puede eliminar entradas.", "warn")
        eid = int(sel[0])
        rows = query("SELECT * FROM entradas WHERE id=?", (eid,))
        if not rows:
            return self.load(quiet=True)
        e = rows[0]

        def do():
            err = None
            c = conn()
            try:
                c.execute("BEGIN IMMEDIATE")
                p = (c.execute("SELECT nombre, stock FROM productos WHERE id=?", (e["producto_id"],)).fetchone()
                     if e["producto_id"] else None)
                if p is not None:
                    if p["stock"] < e["cantidad"]:
                        raise ValueError(f"«{p['nombre']}» tiene {p['stock']} pza en stock y esta entrada sumó "
                                         f"{e['cantidad']}: ya se vendieron piezas y el stock quedaría negativo.\n"
                                         "Corrige el stock desde Inventario ▸ Editar.")
                    c.execute("UPDATE productos SET stock=stock-? WHERE id=?", (e["cantidad"], e["producto_id"]))
                c.execute("DELETE FROM entradas WHERE id=?", (eid,))
                c.execute("COMMIT")
            except Exception as ex:
                rollback(c)
                err = ex
            finally:
                c.close()
            if err:
                if not isinstance(err, ValueError):
                    logger.error("No se pudo eliminar la entrada %s", eid, exc_info=err)
                return alert(self, "No se pudo eliminar", str(err), "warn")
            logger.warning("Entrada eliminada: id %s, %s x%s (%s) por %s", eid, e["producto"], e["cantidad"],
                           e["tipo"], self.app.user["nombre"])
            self.load(quiet=True)
            self.app.refresh_pages(["inventario", "dashboard"])
            toast(self, "Entrada eliminada y stock corregido", "ok")
        confirm(self, "Eliminar entrada",
                f"Se borrará la entrada de {e['cantidad']} pza de «{e['producto']}» ({e['tipo']}) y se "
                "descontarán esas piezas del stock del producto.\nEl precio de compra del producto no cambia.",
                do, "Eliminar", h=260)


class EntryModal(Modal):
    """Registrar mercancía que llega: suma al stock y queda en el historial."""
    def __init__(self, page, prod=None):
        super().__init__(page, "Registrar entrada", 940, 560)
        self.page = page
        self.prod = None
        self.catalogo = query("SELECT * FROM productos WHERE activo=1 ORDER BY nombre")
        self.title_label("📥  Registrar entrada de mercancía")
        body = ctk.CTkFrame(self, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=24)
        body.grid_columnconfigure(0, weight=3)
        body.grid_columnconfigure(1, weight=2, minsize=px(340))
        body.grid_rowconfigure(0, weight=1)

        left = ctk.CTkFrame(body, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        ctk.CTkLabel(left, text="1. Elige el producto", font=("Segoe UI", 13, "bold"), text_color=GRAY
                     ).pack(anchor="w")
        self.search = ctk.CTkEntry(left, height=42, font=("Segoe UI", 14),
                                   placeholder_text="Escanea el código o escribe el nombre…")
        self.search.pack(fill="x", pady=(4, 8))
        box, self.tree = make_tree(left, [("n", "Producto", 330, "center"), ("s", "Stock", 60, "center"),
                                          ("c", "Costo", 85, "center")], 8)
        box.pack(fill="both", expand=True)
        self.sel_lbl = ctk.CTkLabel(left, text="Ningún producto seleccionado", font=("Segoe UI", 13, "bold"),
                                    text_color=GRAY, anchor="w", justify="left", wraplength=480)
        self.sel_lbl.pack(fill="x", pady=(8, 0))

        right = ctk.CTkFrame(body, fg_color=SURFACE_ALT, corner_radius=14)
        right.grid(row=0, column=1, sticky="nsew")
        ctk.CTkLabel(right, text="2. Datos de la entrada", font=("Segoe UI", 13, "bold"), text_color=GRAY
                     ).pack(anchor="w", padx=18, pady=(14, 2))
        f, self.cant = self.field("Cantidad que entra *", parent=right)
        f.pack(fill="x", padx=18, pady=3)
        f, self.costo = self.field("Costo unitario ($) *", parent=right)
        f.pack(fill="x", padx=18, pady=3)
        pf = ctk.CTkFrame(right, fg_color="transparent")
        pf.pack(fill="x", padx=18, pady=3)
        ctk.CTkLabel(pf, text="Proveedor (opcional)", font=("Segoe UI", 12, "bold"), text_color=GRAY
                     ).pack(anchor="w")
        provs = [r["proveedor"] for r in query(
            "SELECT DISTINCT proveedor FROM entradas WHERE proveedor<>'' ORDER BY proveedor")]
        self.prov = ctk.CTkComboBox(pf, values=provs or [""], height=38, font=("Segoe UI", 13))
        self.prov.set("")
        self.prov.pack(fill="x", pady=(2, 0))
        f, self.ref = self.field("Referencia / factura (opcional)", parent=right)
        f.pack(fill="x", padx=18, pady=3)
        self.upd = ctk.CTkCheckBox(right, text="Actualizar el precio de compra\ndel producto con este costo",
                                   font=("Segoe UI", 12))
        self.upd.select()
        self.upd.pack(anchor="w", padx=18, pady=(8, 0))
        self.sum_lbl = ctk.CTkLabel(right, text="", font=("Segoe UI", 13, "bold"), text_color=PRIMARY,
                                    justify="left", wraplength=300)
        self.sum_lbl.pack(anchor="w", padx=18, pady=(8, 12))

        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=14)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "📥  Registrar entrada", self.save, color=GREEN, hover=GREEN_DARK, width=210).pack(side="left", padx=6)

        self.search.bind("<KeyRelease>", lambda e: self.filter())
        self.search.bind("<Return>", self.search_enter)
        self.tree.bind("<<TreeviewSelect>>", self.choose)
        for e in (self.cant, self.costo):
            e.bind("<KeyRelease>", lambda ev: self.calc())
        self.filter()
        if prod:  # llegó por escaneo: producto ya elegido y cursor en la cantidad
            self.search.insert(0, prod["codigo"] or prod["nombre"])
            self.filter()
            if str(prod["id"]) in self.tree.get_children():
                self.tree.selection_set(str(prod["id"]))
            self.after(350, self.cant.focus_set)
        else:
            self.after(250, self.search.focus_set)

    def filter(self):
        q = norm(self.search.get())
        self.tree.delete(*self.tree.get_children())
        n = 0
        for p in self.catalogo:
            if q and q not in norm(p["nombre"] + " " + (p["codigo"] or "") + " " + (p["descripcion"] or "")):
                continue
            self.tree.insert("", "end", iid=str(p["id"]),
                             values=(p["nombre"], p["stock"], money(p["precio_compra"])))
            n += 1
            if n >= 60:
                break

    def search_enter(self, _=None):
        txt = self.search.get().strip()
        exacto = next((p for p in self.catalogo if p["codigo"] and p["codigo"] == txt), None)
        hijos = self.tree.get_children()
        iid = str(exacto["id"]) if exacto and str(exacto["id"]) in hijos else (hijos[0] if hijos else None)
        if iid is not None:
            self.tree.selection_set(iid)

    def choose(self, _=None):
        s = self.tree.selection()
        if not s:
            return
        p = next((x for x in self.catalogo if str(x["id"]) == s[0]), None)
        if p is None:
            return
        self.prod = p
        self.sel_lbl.configure(text=f"✅  {p['nombre']}   ·   Stock actual: {p['stock']}", text_color=GREEN)
        self.costo.delete(0, "end")
        self.costo.insert(0, f"{p['precio_compra']:g}")
        self.calc()
        self.cant.focus_set()

    def calc(self):
        try:
            n = max(int(self.cant.get()), 0)
        except ValueError:
            n = 0
        c = parse_float(self.costo.get(), 0) or 0
        if self.prod:
            self.sum_lbl.configure(text=f"Stock: {self.prod['stock']}  →  {self.prod['stock'] + n}\n"
                                        f"Total de la entrada: {money(n * c)}")
        else:
            self.sum_lbl.configure(text=f"Total de la entrada: {money(n * c)}")

    def save(self):
        if not self.prod:
            return toast(self, "Primero elige el producto", "warn")
        try:
            n = int(self.cant.get())
        except ValueError:
            return toast(self, "La cantidad debe ser un número entero", "error")
        if n < 1:
            return toast(self, "La cantidad mínima es 1", "error")
        costo = parse_float(self.costo.get())
        if costo is None or costo < 0:
            return toast(self, "Revisa el costo unitario", "error")
        try:
            registrar_entrada(self.prod["id"], n, round(costo, 2), self.prov.get().strip(), self.ref.get().strip(),
                              bool(self.upd.get()), self.page.app.user["id"])
        except Exception as ex:
            logger.exception("No se pudo registrar la entrada de inventario")
            return alert(self, "No se pudo registrar", str(ex))
        nombre = self.prod["nombre"]
        self.destroy()
        self.page.app.refresh_pages(("entradas", "inventario", "dashboard"))
        toast(self.page, f"✅  Entrada registrada: +{n} {nombre}", "ok")


class EditEntryModal(Modal):
    """Corrige una entrada ya registrada: el stock del producto se ajusta solo con la diferencia."""
    def __init__(self, page, e):
        super().__init__(page, "Editar entrada", 520, 620)
        self.page, self.e = page, e
        self.prod = (query("SELECT nombre, stock FROM productos WHERE id=?", (e["producto_id"],))
                     if e["producto_id"] else [])
        self.prod = self.prod[0] if self.prod else None
        self.title_label("✏️  Editar entrada")
        ctk.CTkLabel(self, text=f"{e['producto']}   ·   {e['tipo']}", font=("Segoe UI", 15, "bold"),
                     text_color=DARK, wraplength=460, justify="left").pack(anchor="w", padx=28)
        ctk.CTkLabel(self, text="Para cambiar de producto, elimina la entrada y regístrala de nuevo.",
                     font=("Segoe UI", 12), text_color=GRAY, wraplength=460, justify="left"
                     ).pack(anchor="w", padx=28, pady=(2, 8))
        f, self.cant = self.field("Cantidad *", e["cantidad"])
        f.pack(fill="x", padx=28, pady=3)
        f, self.costo = self.field("Costo unitario ($) *", f"{e['costo_unitario']:g}")
        f.pack(fill="x", padx=28, pady=3)
        f, self.prov = self.field("Proveedor (opcional)", e["proveedor"] or "")
        f.pack(fill="x", padx=28, pady=3)
        f, self.ref = self.field("Referencia / factura (opcional)", e["referencia"] or "")
        f.pack(fill="x", padx=28, pady=3)
        self.upd = ctk.CTkCheckBox(self, text="Actualizar también el precio de compra del producto",
                                   font=("Segoe UI", 12))
        if self.prod is not None:
            self.upd.pack(anchor="w", padx=28, pady=(8, 0))
        self.sum_lbl = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=PRIMARY,
                                    justify="left", wraplength=460)
        self.sum_lbl.pack(anchor="w", padx=28, pady=(8, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=16)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "💾  Guardar cambios", self.save, width=190).pack(side="left", padx=6)
        for w in (self.cant, self.costo):
            w.bind("<KeyRelease>", lambda ev: self.calc())
        self.calc()
        self.after(300, self.cant.focus_set)

    def calc(self):
        try:
            n = max(int(self.cant.get()), 0)
        except ValueError:
            n = 0
        c = parse_float(self.costo.get(), 0) or 0
        txt = f"Total de la entrada: {money(n * c)}"
        if self.prod is not None:
            txt = (f"Stock del producto: {self.prod['stock']}  →  "
                   f"{self.prod['stock'] + n - self.e['cantidad']}\n") + txt
        self.sum_lbl.configure(text=txt)

    def save(self):
        try:
            n = int(self.cant.get())
        except ValueError:
            return toast(self, "La cantidad debe ser un número entero", "error")
        if n < 1:
            return toast(self, "La cantidad mínima es 1", "error")
        costo = parse_float(self.costo.get())
        if costo is None or costo < 0:
            return toast(self, "Revisa el costo unitario", "error")
        costo = round(costo, 2)
        e, err = self.e, None
        c = conn()
        try:
            c.execute("BEGIN IMMEDIATE")
            fila = c.execute("SELECT cantidad FROM entradas WHERE id=?", (e["id"],)).fetchone()
            if not fila:
                raise ValueError("Esta entrada ya no existe.")
            delta = n - fila["cantidad"]
            if e["producto_id"]:
                p = c.execute("SELECT nombre, stock FROM productos WHERE id=?", (e["producto_id"],)).fetchone()
                if p is not None:
                    if p["stock"] + delta < 0:
                        raise ValueError(f"«{p['nombre']}» tiene {p['stock']} pza en stock y con esa cantidad "
                                         "quedaría en negativo: ya se vendieron piezas.")
                    if delta:
                        c.execute("UPDATE productos SET stock=stock+? WHERE id=?", (delta, e["producto_id"]))
                    if self.upd.get():
                        c.execute("UPDATE productos SET precio_compra=? WHERE id=?", (costo, e["producto_id"]))
            c.execute("UPDATE entradas SET cantidad=?, costo_unitario=?, proveedor=?, referencia=? WHERE id=?",
                      (n, costo, self.prov.get().strip(), self.ref.get().strip(), e["id"]))
            c.execute("COMMIT")
        except Exception as ex:
            rollback(c)
            err = ex
        finally:
            c.close()
        if err:
            if not isinstance(err, ValueError):
                logger.error("No se pudo editar la entrada %s", e["id"], exc_info=err)
            return alert(self, "No se pudo guardar", str(err), "warn")
        logger.warning("Entrada editada: id %s, %s: cantidad %s -> %s, costo %s -> %s por %s", e["id"],
                       e["producto"], e["cantidad"], n, e["costo_unitario"], costo, self.page.app.user["nombre"])
        page = self.page
        self.destroy()
        page.app.refresh_pages(("entradas", "inventario", "dashboard"))
        toast(page, "Entrada actualizada", "ok")


# ------------------------------------------------------------------ INVENTARIO DESDE EL CELULAR
SERVIDOR_MOVIL = None


def logo_para_movil():
    """(bytes, tipo) del logo reducido para la página del celular; None si no hay logo."""
    for name in ("logo_panel.png", "logo.png"):
        ruta = resource_path(name)
        if not os.path.exists(ruta):
            continue
        try:
            import io
            from PIL import Image
            im = Image.open(ruta).convert("RGBA")
            im.thumbnail((360, 360))
            buf = io.BytesIO()
            im.save(buf, "PNG")
            return buf.getvalue(), "image/png"
        except Exception:
            try:
                return Path(ruta).read_bytes(), "image/png"
            except OSError:
                continue
    return None


def crear_servidor_movil():
    """Prepara el servidor del celular con las mismas funciones que usa la computadora (no lo enciende)."""
    if servidor_movil is None:
        return None
    return servidor_movil.Servidor({
        "query": query, "check_pw": check_pw, "user_perms": user_perms, "save_product": save_product,
        "registrar_entrada": registrar_entrada, "etiquetas": lambda: sorted(set(_mapa_etiquetas().values())),
        "norm": norm, "logger": logger, "app_name": APP_NAME, "logo": logo_para_movil})


class MovilModal(Modal):
    """Enciende o apaga el acceso al inventario desde el celular y muestra la dirección que se escribe en él."""
    def __init__(self, page):
        super().__init__(page, "Inventario en el celular", 560, 560)
        self.title_label("📱  Inventario en el celular")
        ctk.CTkLabel(self, text="El celular se conecta por el Wi-Fi de la tienda y usa esta misma base de datos. "
                                "El programa debe estar abierto y la computadora encendida.",
                     font=("Segoe UI", 13), text_color=GRAY, justify="left", wraplength=500
                     ).pack(anchor="w", padx=30)
        self.sw = ctk.CTkSwitch(self, text="Permitir acceso desde el celular", font=("Segoe UI", 14, "bold"),
                                command=self.alternar)
        self.sw.pack(anchor="w", padx=30, pady=(16, 6))
        self.estado = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), anchor="w")
        self.estado.pack(anchor="w", padx=30)
        self.url = ctk.CTkLabel(self, text="", font=("Consolas", 19, "bold"), text_color=PRIMARY,
                                justify="left", wraplength=500)
        self.url.pack(anchor="w", padx=30, pady=(6, 8))
        ctk.CTkLabel(self, text="1. Conecta el celular al mismo Wi-Fi que esta computadora.\n"
                                "2. Abre Chrome en el celular y escribe la dirección de arriba.\n"
                                "3. Entra con tu usuario y contraseña de siempre.\n\n"
                                "Usa solo la red de la tienda (no una red de invitados o pública): los datos viajan "
                                "dentro de esa red sin cifrar. La primera vez, Windows puede preguntar si permites el "
                                "acceso: elige «Redes privadas».",
                     font=("Segoe UI", 12), text_color=GRAY, justify="left", wraplength=500
                     ).pack(anchor="w", padx=30)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=18)
        btn_light(row, "Copiar dirección", self.copiar, width=170).pack(side="left", padx=6)
        btn(row, "Cerrar", self.destroy, width=130).pack(side="left", padx=6)
        self.refrescar()

    def refrescar(self):
        s = SERVIDOR_MOVIL
        if s and s.activo:
            self.sw.select()
            self.estado.configure(text="🟢  Encendido", text_color=GREEN)
            self.url.configure(text="\n".join(s.direcciones()) or "No se encontró una red.\nConecta la computadora al Wi-Fi.")
        else:
            self.sw.deselect()
            self.estado.configure(text="⚪  Apagado", text_color=GRAY)
            self.url.configure(text="")

    def alternar(self):
        s = SERVIDOR_MOVIL
        try:
            if self.sw.get():
                s.iniciar()
                set_cfg("movil_activo", "1")
            else:
                s.detener()
                set_cfg("movil_activo", "0")
        except OSError as ex:
            logger.exception("No se pudo encender el servidor del celular")
            self.sw.deselect()
            alert(self, "No se pudo encender",
                  f"El puerto {servidor_movil.PUERTO} está ocupado o bloqueado.\n{ex}")
        self.refrescar()

    def copiar(self):
        urls = SERVIDOR_MOVIL.direcciones() if SERVIDOR_MOVIL and SERVIDOR_MOVIL.activo else []
        if urls:
            self.clipboard_clear()
            self.clipboard_append(urls[0])
            toast(self, "Dirección copiada", "ok")


# ------------------------------------------------------------------ PERSONALIZAR, MÁS OPCIONES, LOG Y ACERCA DE
class ThemeModal(Modal):
    """Ventana para elegir el modo (claro/oscuro) y la combinación de colores favorita."""
    def __init__(self, app):
        super().__init__(app, "Personalizar colores y apariencia", 800, 600)
        self.app = app
        self.title_label("🎨  Personalizar apariencia y colores")
        ctk.CTkLabel(self, text="Elige la combinación de colores que prefieras para el modo claro y oscuro.",
                     font=("Segoe UI", 13), text_color=GRAY, wraplength=740, justify="left"
                     ).pack(anchor="w", padx=28)
        
        self.scroll = ctk.CTkScrollableFrame(self, fg_color="transparent", height=420)
        self.scroll.pack(fill="both", expand=True, padx=20, pady=10)
        self.render()
        btn_light(self, "Cerrar", self.destroy, width=130).pack(pady=(0, 14))

    def render(self):
        for w in self.scroll.winfo_children():
            w.destroy()
            
        modo_actual = "dark" if modo_oscuro() else "light"
        variante_activa = get_cfg_text(f"variante_{modo_actual}", "clasico")
        
        for modo_key, titulo in [("light", "☀️ Opciones para Modo Claro"), ("dark", "🌙 Opciones para Modo Oscuro")]:
            ctk.CTkLabel(self.scroll, text=titulo, font=("Segoe UI", 15, "bold"), text_color=DARK
                         ).pack(anchor="w", padx=10, pady=(10, 6))
            
            row = ctk.CTkFrame(self.scroll, fg_color="transparent")
            row.pack(fill="x", padx=5, pady=4)
            row.grid_columnconfigure((0, 1, 2), weight=1, uniform="c")
            
            if modo_key not in PALETAS:
                continue

            for i, (var_key, pal) in enumerate(PALETAS[modo_key].items()):
                if not isinstance(pal, dict):
                    continue
                    
                es_activa = (modo_key == modo_actual and variante_activa == var_key)
                
                fondo = pal.get("fondo", "#FFFFFF")
                acento = pal.get("acento", "#4F46E5")
                borde = pal.get("borde", "#E5E7EB")
                texto = pal.get("texto", "#111827")
                sidebar = pal.get("sidebar", "#111827")
                superficie = pal.get("superficie", "#FFFFFF")
                nombre = pal.get("nombre", "Estilo")

                card = ctk.CTkFrame(row, fg_color=fondo, corner_radius=12,
                                    border_width=3 if es_activa else 1,
                                    border_color=acento if es_activa else borde)
                card.grid(row=0, column=i, sticky="nsew", padx=6)
                
                ctk.CTkLabel(card, text=nombre, font=("Segoe UI", 13, "bold"),
                             text_color=texto).pack(anchor="w", padx=12, pady=(10, 4))
                
                swatch = ctk.CTkFrame(card, fg_color="transparent")
                swatch.pack(anchor="w", padx=12, pady=4)
                for color_val in [sidebar, superficie, acento]:
                    ctk.CTkFrame(swatch, fg_color=color_val, width=22, height=22, corner_radius=6,
                                 border_width=1, border_color=borde).pack(side="left", padx=(0, 4))
                
                btn(card, "✓ Activo" if es_activa else "Aplicar",
                    lambda mk=modo_key, vk=var_key: self.cambiar_estilo(mk, vk),
                    color=acento, hover=acento, height=34, font=("Segoe UI", 12, "bold")
                    ).pack(fill="x", padx=12, pady=(10, 12))

    def cambiar_estilo(self, modo_key, var_key):
        target_mode = "Dark" if modo_key == "dark" else "Light"
        if ctk.get_appearance_mode() != target_mode:
            ctk.set_appearance_mode(target_mode)
            set_cfg("tema", modo_key)
            
        set_cfg(f"variante_{modo_key}", var_key)
        self.destroy()
        RestartModal(self.app, modo_key)


class RestartModal(Modal):
    """Avisa que el modo se aplicará al abrir el programa de nuevo y lo cierra solo."""
    SECONDS = 4

    def __init__(self, app, modo):
        super().__init__(app, "Cambio de modo", 470, 310)
        self.app, self.left = app, self.SECONDS
        self.protocol("WM_DELETE_WINDOW", app.quit_app)
        ctk.CTkLabel(self, text="🎨", font=("Segoe UI", 40)).pack(pady=(20, 0))
        ctk.CTkLabel(self, text=f"Modo {'oscuro' if modo == 'dark' else 'claro'} guardado",
                     font=("Segoe UI", 19, "bold"), text_color=DARK).pack(pady=(2, 4))
        ctk.CTkLabel(self, text="Para aplicarlo hay que abrir el programa de nuevo.\nSe cerrará automáticamente.",
                     font=("Segoe UI", 14), text_color=GRAY, justify="center").pack(pady=(0, 6))
        self.count = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=PRIMARY)
        self.count.pack()
        btn(self, "Cerrar ahora", app.quit_app, width=170, height=42).pack(pady=14)
        self._tick()

    def _tick(self):
        if not self.winfo_exists():
            return
        if self.left <= 0:
            return self.app.quit_app()
        self.count.configure(text=f"Cerrando en {self.left} s…")
        self.left -= 1
        self.after(1000, self._tick)


class MoreModal(Modal):
    """Configuración: registro de errores (solo administrador) y Acerca de, uno junto al otro."""
    def __init__(self, app):
        admin = bool(app.user and app.user["rol"] == "admin")
        super().__init__(app, "Configuración", 740 if admin else 300, 190)
        self.title_label("🛠️ Configuración")

        def go(cls):
            self.destroy()
            cls(app)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=28, pady=(6, 0))
        if admin:
            btn_light(row, "🏪  Datos del negocio", lambda: go(NegocioModal), height=52
                      ).pack(side="left", expand=True, fill="x", padx=(0, 6))
            btn_light(row, "📋  Registro de errores", lambda: go(LogModal), height=52
                      ).pack(side="left", expand=True, fill="x", padx=(0, 6))
        btn_light(row, "ℹ️  Acerca de", lambda: go(AboutModal), height=52
                  ).pack(side="left", expand=True, fill="x", padx=(6 if admin else 0, 0))
        self.bind("<Escape>", lambda e: self.destroy())


class LogModal(Modal):
    """Visor del registro de errores del sistema."""
    def __init__(self, app):
        super().__init__(app, "Registro de errores", 920, 600)
        self.title_label("📋  Registro de errores del sistema")
        self.info = ctk.CTkLabel(self, text="", font=("Segoe UI", 12), text_color=GRAY, anchor="w")
        self.info.pack(fill="x", padx=28)
        self.txt = ctk.CTkTextbox(self, font=("Consolas", 12), fg_color=SURFACE_ALT, text_color=DARK,
                                  wrap="word", border_width=1, border_color=BORDER)
        self.txt.pack(fill="both", expand=True, padx=24, pady=10)
        self.txt.tag_config("err", foreground=RED)
        self.txt.tag_config("warn", foreground=AMBER)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=(0, 16))
        btn_light(row, "🔄  Actualizar", self.load, width=140).pack(side="left", padx=5)
        btn_light(row, "📂  Abrir archivo", self.open_log, width=160).pack(side="left", padx=5)
        btn(row, "🗑  Limpiar registro", self.clear, color=RED, hover="#B91C1C", width=170).pack(side="left", padx=5)
        btn_light(row, "Cerrar", self.destroy, width=110).pack(side="left", padx=5)
        self.load()

    def open_log(self):
        if not LOG_PATH.exists():
            return toast(self, "Todavía no hay archivo de registro", "warn")
        open_file(LOG_PATH)

    def load(self):
        txt = read_log()
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        if not txt:
            self.txt.insert("end", "✅  No hay errores registrados.\n\nSi el sistema detecta un problema, aparecerá "
                                   "aquí con su fecha y los detalles técnicos.")
            self.info.configure(text=f"Sin errores  ·  Archivo: {LOG_PATH}")
        else:
            patron = re.compile(r"^\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\s+(ERROR|WARNING)")
            n = 0
            for line in txt.splitlines():
                m = patron.match(line)
                if m and m.group(1) == "ERROR":
                    n += 1
                tag = None if not m else ("err" if m.group(1) == "ERROR" else "warn")
                if tag:
                    self.txt.insert("end", line + "\n", tag)
                else:
                    self.txt.insert("end", line + "\n")
            self.txt.see("end")
            self.info.configure(text=f"{n} error(es) en el registro  ·  Lo más reciente está al final  ·  {LOG_PATH}")
        self.txt.configure(state="disabled")

    def clear(self):
        def do():
            clear_log()
            self.load()
            toast(self, "Registro vaciado", "ok")
        confirm(self, "Limpiar registro", "Se borrarán todos los errores guardados. Esta acción no se puede deshacer.",
                do, "Sí, limpiar", RED)


class AboutModal(Modal):
    def __init__(self, app):
        super().__init__(app, "Acerca de", 440, 540)
        logo = load_logo(("logo.png",), 220, 100)
        if logo:
            ctk.CTkLabel(self, text="", image=logo).pack(pady=(26, 4))
        else:
            ctk.CTkLabel(self, text="📒", font=("Segoe UI", 54)).pack(pady=(26, 4))
        ctk.CTkLabel(self, text=ABOUT_LINES[0], font=("Segoe UI", 24, "bold"), text_color=DARK).pack(pady=(8, 4))
        for line in ABOUT_LINES[1:]:
            ctk.CTkLabel(self, text=line, font=("Segoe UI", 13), text_color=GRAY).pack()
        ctk.CTkFrame(self, height=1, fg_color=BORDER).pack(fill="x", padx=60, pady=(14, 8))
        ctk.CTkLabel(self, text="✅  Licencia activada", font=("Segoe UI", 15, "bold"), text_color=GREEN).pack()
        if LICENCIA_CLIENTE:
            ctk.CTkLabel(self, text=f"Licenciado a: {LICENCIA_CLIENTE}", font=("Segoe UI", 13), text_color=GRAY).pack()
        ctk.CTkLabel(self, text=f"Código de equipo: {codigo_equipo()}", font=("Consolas", 11), text_color=GRAY).pack(pady=(2, 0))
        btn(self, "Cerrar", self.destroy, width=150).pack(pady=24)


# ------------------------------------------------------------------ APLICACIÓN
# ------------------------------------------------------------------ INFORMES (artículos vendidos, tarjetas, transferencias)
INFORMES = [("articulos", "🛒  Artículos vendidos"), ("tarjeta", "💳  Tarjetas"),
            ("transferencia", "🏦  Transferencias")]
_TIPO_LBL = {"venta": "Venta", "devolucion": "Devolución", "cancelacion": "Cancelación"}


def _dinero(v):
    """Como money(), pero el signo menos va antes del peso."""
    return ("-" if (v or 0) < 0 else "") + money(abs(v or 0))


def _fecha_hora(s):
    try:
        return datetime.strptime(str(s)[:19], "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")
    except ValueError:
        return str(s)


def armar_informe(tipo, d1, d2):
    """Datos de un informe entre d1 y d2 (AAAA-MM-DD). tipo: articulos | tarjeta | transferencia.
    -> dict con titulo, headers, rows (valores reales), disp (texto de pantalla), tags, total, total_disp,
       fmts, widths, aligns, kpis y pie. Las devoluciones ya van restadas."""
    if tipo == "articulos":
        raw = query("""SELECT COALESCE(MAX(p.nombre), MAX(vi.nombre)) nombre, SUM(vi.cantidad) piezas,
                              SUM(vi.cantidad * vi.precio) importe
                       FROM venta_items vi JOIN ventas v ON v.id = vi.venta_id
                       LEFT JOIN productos p ON p.id = vi.producto_id
                       WHERE date(v.fecha) BETWEEN ? AND ?
                       GROUP BY COALESCE(vi.producto_id, 'srv:' || vi.nombre)""", (d1, d2))
        filas = sorted((r for r in raw if r["piezas"]), key=lambda r: (-r["piezas"], r["nombre"].lower()))
        rows, disp, tags = [], [], []
        for i, r in enumerate(filas, 1):
            pr = round(r["importe"] / r["piezas"], 2)
            imp = round(r["importe"], 2)
            rows.append([i, r["nombre"], r["piezas"], pr, imp])
            disp.append((i, r["nombre"], r["piezas"], _dinero(pr), _dinero(imp)))
            tags.append(("red",) if r["piezas"] < 0 else ())
        piezas, importe = sum(r[2] for r in rows), round(sum(r[4] for r in rows), 2)
        return {
            "tipo": tipo, "titulo": "Informe de artículos vendidos",
            "headers": ["#", "Artículo", "Piezas", "Precio promedio", "Importe"],
            "rows": rows, "disp": disp, "tags": tags,
            "total": ["TOTAL", "", piezas, "", importe], "total_disp": ["TOTAL", "", piezas, "", _dinero(importe)],
            "fmts": [None, None, "#,##0", MONEY_FMT, MONEY_FMT], "widths": [6, 48, 11, 18, 18],
            "aligns": ["c", "l", "c", "r", "r"],
            "kpis": [("ARTÍCULOS DISTINTOS", str(len(rows)), "Con movimiento en el periodo"),
                     ("PIEZAS VENDIDAS", f"{piezas:,}", "Neto de devoluciones"),
                     ("IMPORTE VENDIDO", _dinero(importe), "Neto de devoluciones")],
            "pie": f"{len(rows)} artículo(s)  ·  {piezas:,} pieza(s)  ·  Importe: {_dinero(importe)}"}
    metodo = "Tarjeta" if tipo == "tarjeta" else "Transferencia"
    cobros = query("""SELECT v.id, v.fecha, v.tipo, v.metodo_pago, v.total, p.monto,
                             COALESCE(u.nombre,'-') cajero
                      FROM venta_pagos p JOIN ventas v ON v.id = p.venta_id
                      LEFT JOIN usuarios u ON u.id = v.usuario_id
                      WHERE p.metodo = ? AND p.monto != 0 AND date(v.fecha) BETWEEN ? AND ?
                      ORDER BY v.fecha, v.id""", (metodo, d1, d2))
    rows, disp, tags = [], [], []
    for r in cobros:
        tl = _TIPO_LBL.get(r["tipo"], "Venta")
        forma = "Mixto" if r["metodo_pago"] == "Mixto" else "Completo"
        monto, tk = round(r["monto"], 2), round(r["total"], 2)
        rows.append([f"{r['id']:06d}", _fecha_hora(r["fecha"]), r["cajero"], tl, forma, monto, tk])
        disp.append((f"{r['id']:06d}", _fecha_hora(r["fecha"]), r["cajero"], tl, forma, _dinero(monto), _dinero(tk)))
        tags.append(("red",) if monto < 0 else ())
    neto = round(sum(r[5] for r in rows), 2)
    n_ok = sum(1 for r in rows if r[5] > 0)
    devs = [r[5] for r in rows if r[5] < 0]
    plural = "tarjeta" if tipo == "tarjeta" else "transferencia"
    return {
        "tipo": tipo, "titulo": f"Informe de pagos con {plural}",
        "headers": ["Folio", "Fecha y hora", "Cajero", "Tipo", "Pago", f"Monto {plural}", "Total del ticket"],
        "rows": rows, "disp": disp, "tags": tags,
        "total": ["TOTAL NETO", "", "", "", "", neto, ""], "total_disp": ["TOTAL NETO", "", "", "", "", _dinero(neto), ""],
        "fmts": [None, None, None, None, None, MONEY_FMT, MONEY_FMT], "widths": [10, 18, 18, 14, 11, 20, 20],
        "aligns": ["c", "c", "l", "c", "c", "r", "r"],
        "kpis": [("OPERACIONES", str(n_ok), f"Cobros con {plural}"),
                 ("DEVOLUCIONES", _dinero(-sum(devs)), f"{len(devs)} movimiento(s)"),
                 ("TOTAL NETO", _dinero(neto), f"Cobrado con {plural}")],
        "pie": f"{n_ok} cobro(s)  ·  Total neto con {plural}: {_dinero(neto)}"}


def build_informe_html(datos, d1, d2, usuario):
    """Informe en formato ticket (mismo ancho y letra que los tickets de venta); abre el navegador y manda a imprimir."""
    tipo, rows, kp = datos["tipo"], datos["rows"], datos["kpis"]
    e = html.escape
    if tipo == "articulos":
        cuerpo = "".join(
            f"<tr><td>{r[2]} x {e(str(r[1]))}</td><td class='r'>{_dinero(r[4])}</td></tr>" for r in rows)
        resumen = (f"<tr><td>Artículos distintos</td><td class='r'>{e(kp[0][1])}</td></tr>"
                   f"<tr><td>Piezas vendidas</td><td class='r'>{e(kp[1][1])}</td></tr>")
        total = f"<tr class='t'><td>TOTAL</td><td class='r'>{_dinero(datos['total'][4])}</td></tr>"
    else:
        cuerpo = ""
        for r in rows:
            corta = r[1][:5] + r[1][10:]                      # 04/12 10:20
            extra = r[3] + (f" · Mixto (ticket {_dinero(r[6])})" if r[4] == "Mixto" else "")
            cuerpo += (f"<tr><td>{r[0]}  {corta}</td><td class='r'>{_dinero(r[5])}</td></tr>"
                       f"<tr><td colspan='2' class='s'>{e(extra)} · {e(str(r[2]))}</td></tr>")
        resumen = (f"<tr><td>Cobros</td><td class='r'>{e(kp[0][1])}</td></tr>"
                   f"<tr><td>Devoluciones</td><td class='r'>-{e(kp[1][1])}</td></tr>")
        total = f"<tr class='t'><td>TOTAL NETO</td><td class='r'>{_dinero(datos['total'][5])}</td></tr>"
    titulo = datos["titulo"].upper()
    doc = (f'<!doctype html><html><head><meta charset="utf-8"><title>{e(datos["titulo"])}</title>'
           f"<style>{TICKET_CSS}</style></head><body>{ticket_encabezado()}<hr>"
           f'<p class="c"><b>{e(titulo)}</b></p>'
           f'<p class="c s">Del {fmt_date(d1)} al {fmt_date(d2)}<br>Generado: {now()}<br>Usuario: {e(usuario)}</p><hr>'
           f"<table>{cuerpo}</table><hr><table>{resumen}</table><hr><table>{total}</table><hr>"
           '<p class="c s">Fin del informe</p>'
           '<script>window.onload=function(){window.print()}</script></body></html>')
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    path = REPORTS_DIR / f"informe_{tipo}_{d1}_a_{d2}.html"
    path.write_text(doc, encoding="utf-8")
    return path


class InformesPage(Page):
    """Informes: se elige el tipo (artículos vendidos / tarjetas / transferencias) y el periodo; se ve en pantalla,
    se imprime o se exporta a Excel."""
    COLS_ART = [("n", "#", 40, "center"), ("a", "Artículo", 330, "w"), ("q", "Piezas", 80, "center"),
                ("p", "Precio promedio", 120, "center"), ("i", "Importe", 120, "center")]
    COLS_PAGO = [("f", "Folio", 80, "center"), ("d", "Fecha y hora", 140, "center"), ("c", "Cajero", 130, "center"),
                 ("t", "Tipo", 100, "center"), ("o", "Pago", 90, "center"), ("m", "Monto", 110, "center"),
                 ("tk", "Total del ticket", 120, "center")]

    def __init__(self, app):
        super().__init__(app)
        self.grid_rowconfigure(5, weight=1)
        self.header("Informes", "Artículos vendidos, tarjetas y transferencias")
        self.tipo, self.datos, self.rng = "articulos", None, None

        sel = ctk.CTkFrame(self, fg_color="transparent")
        sel.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        self.seg = Segmented(sel, [t for _, t in INFORMES], command=self._pick_tipo, seg_width=230, height=46,
                             font=("Segoe UI", 13, "bold"))
        self.seg.pack(anchor="center")
        self.seg.set(INFORMES[0][1])

        self.period = PeriodBar(self, self.load, default="Hoy")
        self.period.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        acc = ctk.CTkFrame(self, fg_color=SURFACE, corner_radius=12)
        acc.grid(row=3, column=0, sticky="ew", pady=(0, 8))
        acc_in = ctk.CTkFrame(acc, fg_color="transparent")
        acc_in.pack(fill="x", padx=16, pady=10)
        self.lbl_tipo = ctk.CTkLabel(acc_in, text="", text_color=DARK, font=("Segoe UI", 14, "bold"))
        self.lbl_tipo.pack(side="left")
        btn(acc_in, "📊  Exportar a Excel", self.export, color=GREEN, hover=GREEN_DARK, width=170, height=36
            ).pack(side="right")
        btn(acc_in, "🖨️  Imprimir informe", self.imprimir, width=170, height=36).pack(side="right", padx=(0, 8))

        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=4, column=0, sticky="ew", pady=(0, 6))
        cards.grid_columnconfigure((0, 1, 2), weight=1, uniform="k")
        self.kpi = []
        for i, col in enumerate((DARK, AMBER, GREEN)):
            card = ctk.CTkFrame(cards, fg_color=SURFACE, corner_radius=14)
            card.grid(row=0, column=i, sticky="nsew", padx=4)
            t = ctk.CTkLabel(card, text="", font=("Segoe UI", 10, "bold"), text_color=GRAY)
            t.pack(anchor="w", padx=14, pady=(10, 0))
            v = ctk.CTkLabel(card, text="-", font=("Segoe UI", 20, "bold"), text_color=col)
            v.pack(anchor="w", padx=14)
            s = ctk.CTkLabel(card, text="", font=("Segoe UI", 10), text_color=GRAY)
            s.pack(anchor="w", padx=14, pady=(0, 10))
            self.kpi.append((t, v, s))

        self.trees = {}
        for key, cols in (("articulos", self.COLS_ART), ("pagos", self.COLS_PAGO)):
            box, tree = make_tree(self, cols, 8)
            box.grid(row=5, column=0, sticky="nsew")
            self.trees[key] = (box, tree)
        self.footer = ctk.CTkLabel(self, text="", font=("Segoe UI", 13, "bold"), text_color=DARK)
        self.footer.grid(row=6, column=0, sticky="e", pady=(6, 0))
        self.load(quiet=True)

    def _pick_tipo(self, etiqueta):
        self.tipo = next(k for k, t in INFORMES if t == etiqueta)
        self.load(quiet=True)

    def load(self, quiet=False):
        rng = self.period.get_range(quiet)
        if not rng:
            return
        try:
            datos = armar_informe(self.tipo, rng[0], rng[1])
        except Exception:
            logger.exception("No se pudo generar el informe")
            return toast(self, "No se pudo generar el informe (revisa el registro de errores)", "error")
        self.rng, self.datos = rng, datos
        self.lbl_tipo.configure(text=datos["titulo"])
        for (t, v, s), (tt, vv, ss) in zip(self.kpi, datos["kpis"]):
            t.configure(text=tt)
            v.configure(text=vv)
            s.configure(text=ss)
        box, tree = self.trees["articulos" if self.tipo == "articulos" else "pagos"]
        box.tkraise()
        tree.delete(*tree.get_children())
        for fila, tg in zip(datos["disp"], datos["tags"]):
            tree.insert("", "end", values=fila, tags=tg)
        self.footer.configure(text=f"{fmt_date(rng[0])} al {fmt_date(rng[1])}  ·  {datos['pie']}")

    def _listo(self):
        if not self.datos or not self.datos["rows"]:
            toast(self, "No hay datos en este periodo", "warn")
            return False
        return True

    def imprimir(self):
        self.load(quiet=True)           # asegura que lo impreso sea lo que se ve
        if not self._listo():
            return
        try:
            open_file(build_informe_html(self.datos, self.rng[0], self.rng[1], self.app.user["nombre"]))
        except Exception:
            logger.exception("No se pudo imprimir el informe")
            toast(self, "No se pudo abrir el informe para imprimir (revisa el registro de errores)", "error")

    def export(self):
        self.load(quiet=True)
        if not self._listo():
            return
        d, (a, b) = self.datos, self.rng
        sheet = {"name": d["titulo"].replace("Informe de ", "").capitalize()[:31], "title": d["titulo"],
                 "info": [NEGOCIO_NOMBRE, f"Periodo: {fmt_date(a)} al {fmt_date(b)}",
                          f"Generado: {now()}  ·  Usuario: {self.app.user['nombre']}"],
                 "headers": d["headers"], "rows": d["rows"], "total": d["total"],
                 "fmts": d["fmts"], "widths": d["widths"]}
        exportar_excel(self, f"informe_{d['tipo']}_{a}_a_{b}", [sheet])

    def on_show(self):
        self.period.refresh()
        self.load(quiet=True)


NAV = [
    ("PRINCIPAL", None, None),
    ("dashboard", "📊   Panel de control", {"admin"}),
    ("inventario", "📦   Inventario", {"admin"}),
    ("entradas", "📥   Entradas", {"admin"}),
    ("reportes", "📈   Reportes", {"admin"}),
    ("OPERACIONES", None, None),
    ("ventas", "🧾   Ventas", {"admin", "cajero"}),
    ("informes", "📑   Informes", {"admin", "cajero"}),
    ("vales", "🎫  Cambio de vales", {"admin", "cajero"}),
    ("apertura", "🔓   Apertura de caja", {"admin", "cajero"}),
    ("corte", "💰   Corte de caja", {"admin", "cajero"}),
    ("ADMINISTRACIÓN", None, None),
    ("seguridad", "🔐   Seguridad y usuarios", {"admin"}),
]
# El Punto de venta ("venta") no va en esta lista: tiene su propio botón grande arriba del menú.
PAGES = {"dashboard": DashboardPage, "venta": POSPage, "inventario": InventoryPage, "entradas": EntriesPage,
         "reportes": ReportsPage, "informes": InformesPage, "ventas": SalesPage, "apertura": OpeningPage, "vales": VouchersPage,
         "corte": CutPage, "seguridad": SecurityPage}

# ------------------------------------------------------------------ ICONOS A COLOR DE LOS MÓDULOS
# PNG de 64 px incrustados (menú lateral, botón de Punto de venta y encabezado de cada pantalla).
# Para cambiar uno, reemplaza el texto base64 de esa clave; si falta, se usa el emoji del menú.
ICONOS_B64 = {
    "venta": (
        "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"
        "veMN/v8D3LqZ9UWhRTMAAAAASUVORK5CYII="
    ),
    "dashboard": (
        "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"
    ),
    "inventario": (
        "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"
    ),
    "entradas": (
        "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"
        "wAAAAABJRU5ErkJggg=="
    ),
    "reportes": (
        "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"
        "abt1ISz+H4nGFHO/gX1JAAAAAElFTkSuQmCC"
    ),
    "informes": (
        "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"
    ),
    "ventas": (
        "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"
        "YmEXke7/A+Tvp348TQzEAAAAAElFTkSuQmCC"
    ),
    "vales": (
        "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"
    ),
    "apertura": (
        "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"
    ),
    "corte": (
        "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"
    ),
    "seguridad": (
        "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"
    ),
    "usuario_admin": (
        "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"
        "TkSuQmCC"
    ),
    "usuario_cajero": (
        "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"
    ),
}
_ICONOS_CACHE = {}


def icono_modulo(key, size=24):
    """Icono a color del módulo como CTkImage; None si no hay icono (entonces se queda el emoji)."""
    k = (key, size)
    if k not in _ICONOS_CACHE:
        img = None
        data = ICONOS_B64.get(key)
        if data:
            try:
                import base64
                import io
                from PIL import Image
                im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")
                img = ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))
            except Exception:
                logger.exception("No se pudo cargar el icono del módulo %s", key)
        _ICONOS_CACHE[k] = img
    return _ICONOS_CACHE[k]


def texto_sin_emoji(label):
    """'📊   Panel de control' -> 'Panel de control' (el icono a color ocupa el lugar del emoji)."""
    partes = label.split(None, 1)
    return partes[1] if len(partes) == 2 else label




# ------------------------------------------------------------------ ICONOS A COLOR EN BOTONES, TÍTULOS Y AVISOS
# Windows dibuja los emojis en blanco y negro dentro de Tkinter. Aquí, cualquier botón o etiqueta cuyo texto
# empiece con uno de estos emojis lo cambia automáticamente por su imagen a color.
EMOJI_B64 = {
    "\U000026d4": (  # ⛔
        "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"
    ),
    "\U000026a0": (  # ⚠
        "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"
        "Oor5f+yrbiEIW6ZwAAAAAElFTkSuQmCC"
    ),
    "\U00002705": (  # ✅
        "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"
        "YII="
    ),
    "\U0001f4d2": (  # 📒
        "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"
        "gg=="
    ),
    "\U00002600": (  # ☀
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAVP0lEQVR42t1beXRV1bn/fXufc4fMM2QgIRANGBUqowMC1pGiVd9K"
        "auuz9VURtQpqqyKV3lyHigNFrcMTtc9qfdqkS4qi1pEgiiACBQkgIBASMs/JHc/Z+3t/3JsYomDCoKy317ora2Wde875ft/0+4YL"
        "HCeHAfJ4IAC4ti4a9njFgqyLAYAj//v/f7gYEgDW3599D68s5KYleZ8AIGbQsXyuOEJtHZVTVgxJ5VAvzUmdMCrXcSfalbIszikY"
        "ijQiMOPYgnD4WuOjA0L0PkbNk7mreFkB8ysjVNeL+aHPF+accqzdYLA3JgC4cUbM0GsmOwuIoAHgSKyByyCJoFd5sn+dneU4C36t"
        "wOC4ROkwifIBAEXHzgLE4DTlIQCYc27Kg4/ckv35qtLMuQDg9UL3+PBgjgcQqAT/fGpc2inDTC80M6I+zxqobbdPPtZWPEjNbSUA"
        "yIg3HEnJRuJZJ8c8uveJ3KUPFacPpXIoXgEDg/DX0rJiIi/03TOT7kvMMIYiqDUo8k5EwKih5onHFQAVpeUEANvrQ6t1p2LYbOUN"
        "c1x6zYzYdW/Oy5pJ02ED4IG4RFkxJJWUq1dvzpg8PNO8NiI8HfC9ocmiAABQDD4uAJiGiM9vqLJXwWIAMLVP2ymJRs70U13Ldi7O"
        "fQCA6fVCr/DAOFQsKS6DBiDOGuV6KCZeSthgUMR6NEDQQIdf5+QkIIUI+lhlgsG5QGlEEwmJYmdjh6qBSRAEgaDWbgEqGOmYt/fJ"
        "3Hc9l8eNmu6FfbAswWUQROCPSzN/nj3EnAKfshlfxxABEGyG20FDn541JCsaMH54AIjAzB7xy0UNPqXxGZwCmjnitxqAT9t52Y5p"
        "t12W9tHae7Ku7skS38gkxRHtZyYbtyFOAlIYJKA1s601Kw0wbLYTkk3HmHwz51hmgkGnr/WzvRIA/BZ/hjBDCOoRiwAY8GmV4Jbp"
        "E0e7/2fvE7lP81sFziibo695VORvc4d6Ldxm7+voVp0AhEg0DJEgpYgRAgYZcBLtaFCnHqZsxAxiDwR7YBzMJY3B3vWNTCgAWL7e"
        "9+HcNIOFASMqFEUhlTqklTBI541yX791U/cbRTPw1goPjGmlUOUlEBWloM+fAY2fXXv/JWfg8ZSY2OG3nJt0QnKSMXx/o12QlSSL"
        "slNkbqiTE5TmjkEIjPISiOIbpxKmrVRE4Oi76UMSm8HSYAL4rZsLnOOKrG0Z6UY+QtybvrSGEk6SEIRdVcG/bWy0byseXt+O66AO"
        "4hLfen41Fa6d9e6U1V8G6g8iAHk8oGmAmDZtKmj6Srv/BS/fkJjcqsz8s/MdM5LjzUDuTVWPAhEFHjYAUUIkiLx6z+PD/jZ8hOtK"
        "3WnbAEkBaMQJ2dpqN23eE5o/3Vv3XN/v/WtRQsqeBozLTpV540c7szIzZELYr3njDmv/7hpuDljii0AXvrrpqabuvjR5gMDJt+en"
        "ZTS08oTzTomb4Fd6bGqMmBDnlhlmsqTW2nBD6rVVeQBCR+QCALB+yXIJQAfDvFYH9S8EoGGSAQNyT1X4jWVrfLff+nLLlwDw06lI"
        "uufqtGJ3nLwoM4GmnTNeJJsSgEsAJuBwSUwaIzB+NMNmqJY2e9/Mc9Lf3bjLXnrZvLZ3iaB7KsKoSfeeu/8juejck92TRg01x/rC"
        "emJumjFGCnJRjAAEAUENMKtgh81rd4ZvABBiDwR5vwb0sADY/f56DQDla7tWL8hxEBIMR0eL3barNrRg/F21T0Yvi/3s2fQ5+cOM"
        "G9OSZQ4cAPwMrRhaQ7Nfa9aR3C8iAVQ4BGRWppkPJ83OzDBn1yx3VlTtsxcRNS/vqRtQDH3RCXA88Zucf+RkO853anIgXgAWAyEN"
        "aDD8WmnNJARpxAhz2xf+xTMerFv6bdZEh9m9IBC4zAPH+JTcN4UBXra6+5a5L7duBYClnuQzJo5zPJaVbY5HyIYKKaUhQCQFCEQH"
        "jy+MSDWgBSBFrCAd0Ni5Ty0tf69j7oIXgtXMUw2ilbTn8dz3h490no1OZWlmAkgIgLjn/hoKsULW1ITXDbtp3zQuQwgl0IQDreho"
        "5FYDQG8Aemthyq8mj3M9m5xMpuoM2+xKk8J0E1tdQLgTIDmYMlkJARJxQrS0qKq33w9ffdWDLRXMoMeuTTrl2rOTV8fGkkuHIaJW"
        "1IMkw0E6GNSBjyr9p1/wQMOWsmLIkvIDA+Bhu0C/YzNDEkGtW5J226mjnYscpNnqhpIZpxkiYQRABNI2uHEduLsWEAYwAHpPBKkZ"
        "UJ3aTk2SeZec71z+kkq5nKj1XaB984Rh7nvPGBu7UIS1Qh8mCYKGILlhV2jeBQ80bOEySCr5pvCH3RH6lnpeLfOmFI8+0bHIQcy2"
        "TWwMnSQpeVT0Ig0YblB87qBtjgAIgmF1a5UQS7EXX+R67ZUFSVMA4MzSusU11eGPESuk1lEBo6a/c2/w72eW1j7JK2AcTPjvAoA8"
        "Hggug+z/OSBFlUC9eHfSmGlnOJ+PdQlthcIsU4sE4nMBFeyDlDoijxMC0gqwSkyg2BlnuV72/CY1C0B46YbATV1tdkA4iLRmhRgh"
        "mxusqgeXt81lD0RpxaFTKPW2nPpy7WLwQHIvM4gItLd8yMq8AvMsqy2sZEyqpOzpAPOB4U06wS1fgFu+AIRjQC5wkGfaRqIwvqy0"
        "Xhn1nw2/AIBP78m8c/IpsQthqVDAJuPDjb7zZj7csOJQpn8AX+6fX6Mn2fOztPTZZ8dl7mgJj9SWLigY6ijyBfTu639Xc3sFQxNB"
        "v/lg2swLznK+QQqKVVhS2qmg5CJAh/tpnMH7V4CD7QOOAQcBgIWEthjyndXB8y8JtH5AXsjqP+d+kFPknrJpTdcfxs6vvXeFB8Z0"
        "L+zvjOBE4BeuSx95WmFMYXVTcMxJWY6irGSZ1+rjLFMgPTVZxmcOi4kQSAfB12iFUeBeRBSo8Xggxpwo50knseXTECRBjqQDmStr"
        "QLqAzq/AwdYj0n40MJJSgDNB4NQR5p1UgvcA6He2ha86ud06Y/KCulc5kqbVgFLYuvuy78zPdcxLjZNJp4wwe5U2NA6AYsBiDUuz"
        "BrFQRKZBre44GQKAoZ0p49MT5Zns1xAcKeNhxPUxfx3Rtu2Dbq08Is33C1wC3ZrTk8X0Z+9ImTjrodZ11z5VXwWgqqedNuB7uR30"
        "49RsRxJC2tIBZcGvFfxa6YDWOswM9DAYCAjIoMVtb2/sbgaAC043L3EkCrY1FIgI0IDyAcKMmL9wRIygcS1g+Y5G0uktvW2Gik2T"
        "YtqPzCsAMH8Os2+AHjAAbT51bVWl/y8BxaaIkWaP3gQdSC40M0MS9jTYX0RjhlQ2TwExRTq5kYpYt1YCgSZAW0CwBVz3CdjXEAWF"
        "j+5MwmKYEj8eNw4mjYeFkoFXm70ATPHW7Rs+p/qaDzf5z6mpt1bDLaRwEEFDgb9+YyGgYRBinGILAOx4fmhKZrocCz+DeoAiAQTb"
        "oGs+iHz2V4B9tUdd+Gj6IoQYGalU+OupyUMBoPTrttmAnUB4PBDMEDMfblgx7PqqqZ9tC8xt7lD1iBMSEqS5BwgStk+DhNoOAO9t"
        "8g83JOKZ+z2OZAQIOxB9wtEXvscNNIMNIZxaqZMAoKiod5bIUXf4TiCE1xtJZ2WRL9iT5u9//PYX6idu3Rlc4gsxRKyQALSWQKBb"
        "+R9+p307AJhuyhFExIx+EESF7e1wH5uOdvSB2jQJhcMduQBQWdmb0nvYH5d9x8CmNyqVRAkDl0G+sCpYXfS7mtkVlYGpDfXWhzBJ"
        "ihRDMlC35G3f9qhLMB0PI0sBxLnIGZ1Q2ZWP5Czc8Uzemk/vz54FACXlUFwGebC2+jeKISqBYoDAIKL6jwD8eP2DWT+LTzMv27sz"
        "9CYACwAEEeM4OSqa8ceNQOKIDHOWK91IOSHNXFL/TN4VW2rCpVRSt6q3bunHDMVBzIuJoHumsuPurP37iddUXXH+wvqXynpSDbPE"
        "cbNcwQIAZo5LKQyFOEZ3ao2QVkOGmOecVej+aOfiYX/5/cWJ+T3C93WLQybmaOuIuAyS2SP6jql9Pu5S+gfdKAEAYYUYO/fpWgC4"
        "+uyYEQnJ0iU0MxMk/Fo5DaBgpPO/brk0ac3aP2bPAWD0uEXfSHXIZ1EJFJFXkxe6sjLy7Dg37SRiRQTqmy6/TwyIQJpZS613AEDA"
        "QiG5BSLyAyBIaDC6lZ2WaGRMHO1+rHpJ3so3bk+b0hMkB03NSqPjMbg66pvbdRWZdGDh931JrwFyEFo6uCol1r0LAPwhLoTNQN+1"
        "GgKByNBhZgS0yskwzzhnTHzFtkdyFl85MSXBGCT7IpRDcGQ4ENz9KtbARfkcYH1AR+b7OAQNBwl/UH90ibfRDwD5acZJUECElkeC"
        "g45ouVfT2q+sGINo1Gmxt/xBkmkMqhCL5FjVM/Ssbdbv5Qf4F5K+3x0eBmAKkO7W9GW1WgoA545LTox3iwxoVoKgwWAYJIUBQs/4"
        "jgFBkAgxmqrD+w2BygEB4PFECNPCq5Jzxw1zXUrD65YwI3TZucE3CvNkQ1q6zLCDrIm+n5U2Zmi4iBpq7V3zF7W8DwA/yhYnKI1M"
        "0yUAI5KhOlpsO2jpuhi3qA8GUVO5P7jNBm2dmO/4at6zjfv+sjpQOxAAqLQ0EnF/nhb/Uu5J7rM3xovRRPtvALpaPL+MeT4th+Zz"
        "gPX3RYxEpPwSO2rUw5sb4GOGKL3U3rW/1X4p1GjpPc1qw+QC5/ZPtvvrZ73Y2NDYiIZvBdLTaxsHPz2dlXX3Z909/uSYexHioCa4"
        "Pvh3sOT8+/eXz7kidsiCK+M3pmXITCvAWhxjK9AMZcaRrKu212dd1nA6e6DI2zsEPWTsOiCYV4K9XuhDAlBWBllSAlV+U9qUn0yO"
        "/8DtFEKFmaSTqL1TNb2yzn/6jU837n7vT6lXTp/k+hsx28qCFOLYxARmaMNB6PSp8Osr7DOv+mPzhj7THuKyfuBXguEF0yGKEjrU"
        "FBgMGpmC+NUL8z4ZkmEWab/WQkBoDSUShKzeG/ow9+bqCwDY65akPTx+vPN3yse2to8+CFqDpQkNIvnxhtCsqTc3PzeQpufhL0is"
        "iOzvvfn7nIeHZDqKtF8rISLXCwGpO5UaNsx5zqaF2QsAYMJ1zXds3xZeLF1kmCZB85G9WD/htWmChYT8Ynv4rqk3Nz/X05I/0umW"
        "OOiwYzrsf80b8rORuc5Z8CtF4sA8L4gELK1GDXP8/tVbU6cD4NFXNt228rPQLe1+bZlxQgKwtT58lsgMZoZtxpLwhyHWbrbuHHtN"
        "08Ke5igAx5HW2+LbUh6VQJXNycydXOj+synB0Af0GRmA1swaFitHgiEn58c+VlAAJ3OxnPab5sdWfBqc1lBvfybjyDDdRJHroZi/"
        "mzQywFpDA7ANB5GRKIyWdr2nYk344smzmx4CgDfvyDhv33/nfrz38WEVc3+amHQkc07jGykPgBeQEwrM5xJTjXTdpRUIQjDbkTEI"
        "JEwi4ZRAUMtgQNlEXBNZ6CvXkTlh26cAztzycvr1mWny1pQEOUK6qHc8zgzNiJKVaC1BAkQMKQUIsYJAEG3Ndvu+nXrJwqd8f3p1"
        "ra/h0gnxqfddkXhvQaZ5gzPOAEIao9PEZAD/Ki6GKC8fvNtR/0YjEfTn92f9dtwo9yOwOAyGAyZFFhqCGuEQ6/YuVdVp6U/CYb2u"
        "bEP3x96XO/7ddxjQdxLrKUbcueekX56ZIX+SHovzXS6R5DAJiKGI/fX0k8IM5WeELLbqW/W6kK2XP780/Oqi8o49kelP9owTh5mP"
        "pKQaoxHQWttsi1hp7K8Ne3Ju3Hcfr5hqfNuazGABICJw4MX8va4sMw8tCooZrR2qNqB4ZUuHWvv+9vDKXS1NO5Ysh38gS0t9p07v"
        "/Tk+9audYmxBgRw9udA53Olk6Q/ASIin0N561fbhZ9ZObakNsxZ3ftXj21OnIu7JS3LuG5XtmCsdAghoBYLUzEokGnLHzsCywltr"
        "LmVmosNo0hzoAqWRhuKmauuWSTF03qrtgS8rm+yV9dXhKu+yjvb+e0Io9YpSQHu/SUQIAJ85CvHPz8qYtKk+3FjX2b77vJu7WgB8"
        "EP0cOhZ8DvOvz6ZkTDsl7pW8PMcU+LTWQQ0RDcaCiBDUSI8zJrzuyYwhIn/PAtdhW8B3LUZVlHpFBaBLI+SCDzkyL4H62Jv1x7GF"
        "7rs4oLpMia6GDrWntkNtGZFhVK7cHtz+/LruLe+s8tdFl6xR3gSurASXAoK8sN+elznnwvMTHkOjFdQKzn7cIhI/NPD4O+2nz/1r"
        "65qemuVIgmAvAyxuGycqatfzNECjFEzk1T1+7h3ozSXiYmMIIBkPifjceCMrdzjOBICLTIEZY2Maai9X/9i52fnbE+bsCpdE3aWU"
        "wewFlW4N/6Mwx39hfo7zIhFiaJt1DxeJKk+xg+SUUe5JANZk1UEeaidwwDygpASKZq+3pnthU6Rtfli51gpjPQDWim1YrHVAa92p"
        "FLqUHRcjdGyiMSQnRV4nA9oVWcP9ehuMAHhfb6kdcVP1zE3bA/N9FgdEjBBg2F+PHpnJJZCRICYCwHXPeNT38puhgZ6RWY49VogR"
        "LZAi4zZBEkSGsiJi7GqwHx45b3cHlxXLfkAzRwIpj523/4HXPuk6t7YxvAkJ0iABDYYGSMBiaMbYxy4scBJ5B71VfmwAiPYNn3q3"
        "pa6j1fLBJKH79A01Q8sYIVsarH33vta5iBmEknJ9kO40eAWMXz7dtPqGP+2bsvXLwOIQQ8AlhAY0QhqZSUZhbJZ/eL/x2A8HQLQ8"
        "xX2vdTUqUAMk9VZj3FPPK2Dt7uAd5Ws6W1EOcYigyjQddlkx5OtfoqvotzW3VWwOXNbWYVeLOGEAsA1TUHqyngwApUXHgwUAHG2b"
        "dSbHUB0inIcBgDQrxAq5e3/o9Z8sbPh7n6LmkKekHIoZxAx54QN1/3zuLd/E3VXhFzXBQKoUF4xxnw4AaBsnjo8YUB7hAnXteveB"
        "+3uCfG1295sbA3dGucegfq9AFOnp31HeVD/y5n2/+nCz/+qORmvL3mb1CQAgef0POK3oxwUA4J27ht7N/yxg/t8RNr8ywuLXC3jD"
        "A9nzI9cUH3YnOTrVph/kl6ODOU4H7Y46hYJbGPurrc9Pu2v/oojplx+2tqJTbS4rg4y6Bh1fAJRH/hRlGjtCfs0wSfi7lVqxzXcb"
        "gFDU9I94pFJSAhV1DT6uACg9KfJCj77b1dTVbXci0TCqaq0nrnqieRWXQZIXx4evHsvZTdQszR2P5i6rejJ387gRSGQ+Or57tM7/"
        "AcXvHDPQ7GqOAAAAAElFTkSuQmCC"
    ),
    "\U0001f319": (  # 🌙
        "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"
    ),
    "\U0001f3c6": (  # 🏆
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAYDElEQVR42u2beZxdVZXvv2vvc+5YlZqTygQhYZCZ7iASaB9EQJ+0"
        "2q99Vp4oykdx7MZGabEftG2lEBS71XZCBO1WaHmtVU6NorRoB1RIRKZAQkIIJKmkMtSUulV3Pmfv9f44tzIRAsggvs/bn099quoO"
        "e1h7rd/6reEIL8BQEBQjgtv39cve0NTZNktPWHJysOD0Y9Pzhwt+TqVExkG7iLaqihdRQakbK9szAbX53cH2ux6qbv7VA9HgWEXX"
        "fXWgvHO/tRQzMIAsW7b/Wr/vkOc7QX8/dp/NyG3Xtp975OFypjEsnT/LHhfFzMhlSZkZBmxjRQf4xt/a+G33/u8nPKWSRumMTO7Y"
        "5R/fXdd7Jsfdr950ycRdBZhoCEKWL0f6+vAvigAUZKAH09MDA0BPD14EPdjhT2yh7frPtL3riLn2oo4We1K6S5JD1hQiIZ4UjSq4"
        "Wk3F1yGOjLi67rd6mFaVAMIUmsoYm2n2Qk4hI5AVGHNMFti5eae7beuwu/kNl0/8CkB7MXJwIUhvL9LXhzbE/OwEoL0YliMHqnND"
        "6hZQEbwmKu9/9tm2CxafGHyqa6ZdQABMqlbGjSuOYcojVqpTEJVMcvC64l2yqshT5gbAWDAB2IxqmFWa2tFch/fNXZiwSw05KI16"
        "HR3TW3/ym6lLL/lcdUt/D3bZAK63F7P8+ORMso+JqGIYQJavRQ/UmH23IaqISPKBpiY6b/xYy/yzTwlnrHw4mrrk2sLgjiKjAGv6"
        "SZ2wjPqqr7VfufiU1DVBDvw48cSgNRODIqVRI/VK40AmJp2PCZosYUYIcxCkhFTmqbcRVaFeUeoliCqG+pQQ1RQUwqyQn+m1fYH3"
        "bYeroU1k12Y3dPfd/k3/81OjD9x3A+Gp7yfaZ7r06SdnO1etrhSBwh5h9GNlGX5aK2QfQSjALf/QsviMxeGH8zn5s8Axt63NhuMT"
        "zjlhW6XKyjvvrVx30TXF36z4fPu5S5aEd6QtfnxdwMgGY0pjoBgyTTH5jirNsyDT2UqqtY0g3o1QBbXgZX+lFCB0YHyCBXhcBHFF"
        "qE4Ik0OG4ghUCgICM7q9zn1lHGe7g3D4gfST//SDqTM/+9ORnb3vzs45+/TMn58wJ/hLSXFYVKXdWi1bka1rtsU/Xb+m8t33f6k6"
        "yEFuXQG7+qb2axcuCC5tarEhkUIMOPUYMYRAKJQmPVsG4893Vdpe3XVi/MqxtZHbfK9YY6F5FrQdVmDG/DbCmYdD62mQPxpMK/z2"
        "m+jw4xCkEwQ7iDGqAkYhcNBVRDIusRUFVzJMDMHYRkNhyNCxQFl4YibGpoO7HyxeHc6b3HL0EamrWtvMbHxDug4w0yArTAzHo49t"
        "ctec/r7xLzTOjahilp+Needfd9yy8BWpZRS9Oq8eURGEaagSRVFRY7FkgR05KOR0fKwqw7sqzDoGWg+rI93nwdwrQCOIBlExiK/C"
        "vV+HsU0QpPYa/NMisKDdBQhjVKVhSkAIvgwTQ4KNU7Sk83hFa5myz86qWFIGX1aHUVQQQRtORhQPJmUsAaxbV//2cReOv1MVCUTw"
        "j9zc/o8Lj0stY8JHDg2oBWKraVBjEECcc6m6MVlnvEcpqydXNaaQlvYF0H6qB1dCZ5yNLvo/CcCVVoEvISbz3D2uaKIJInu+pQpa"
        "Awmh/Whl5AGlrp5UTiTbHlkU9RVVCdQSWSinvImMQ8AFsZVcbFzkvHXijz0pfeGqG9s3ioz3BTdd3nHqwjnBpRS9d14D2Z3H+Jyh"
        "5qnUtIoi2aZ02lZy+HLZS3vFgFhEIVRKo0qm2WK0DqkjEAPE01BvXgiqsVcujal8EXY85pHDIzpbLV4coiJiVKSYht05L0FgSBsD"
        "YKseCrFqS9W4porYivfHHxH8729+tOs/giWLuSDXLoEveyfjeTFRTkYm62vWba9c+52VEw9ETs1fn9uxdG5n5u+6mvPz/JiodJUS"
        "NLJQ2KnQCfkWj5r8/jt9oYeCWKjXBO+gXgYCbWgMUEzDaJMnJ2ZoR3V9S87+IBXghwvudfNmpl4pk3lMLOLby76p02ROPSn+QKCw"
        "FECrATbOsnuqPvjpH4z993++bXxoet1v/Gdp7Wcv6vjFu89qX9HWmu321aonUCOAqqB1k2ziwN2+SMPXBXUknGJ6OINMZD1NxgwO"
        "VW878++eeOe2ScYb7y6/4xPzLzzz2NxXstVszlciIR1pc07PNdmUdOAUKqESGnlsqP7Ff75tfGjDF0n3guntxWz44pHpj940tv7R"
        "bbXL6zFQTSdU1pvGWT2YNJJZsNfeJfV73zKBTzBAD44PvtZwpaKgAkbRmvXYQHYNV9cvvfKJt2+bZFzvWxzqirMCVfS8q7betH5T"
        "9QukrJFySrWGzJsZLEyWUZA4MLWy823N5teqyFGzifvA9/Xhj750Y117MX/2icEfVgrxk0ZTRmuBxwvGKpLSRCC6D8kymRfDAkCE"
        "qO7xXvfDF1MNPKGR4XH/9Sd3U9AVZwVy6v2RLL0rZgDRfiwi36tORd7UQ4MKxiAmiqggYATUKXmjdRF04MC1lwNQ2jheu0NdgIzn"
        "FfV49ZhAQGM02rXPVv2Lo/8CcT2RtUjDP3u8j9KmOB7V7t06tQKQga/etVd/1qKyDDcjG7vYq0MEVVQMmDjmUdLgbBxnmgOzqeBP"
        "Aug5cOGBHgEkbc19YsQbxOOVWuSSjagDX93nC8HByf6zOaHxB8eQxqW7uiTTiUJkscOtYtIpU3Pu8fd8efQRVVg2sE8sc3xC+IZL"
        "clxTaxiCcyZEhsfciClW9Je+DLYpQZYj2oKLAehC9o3XBgYGALRYrz/iy86QMmGt7jWqTO/Vgi/tc4imvbu2AaTzDROR5+cGHcTV"
        "fRyNN5QmpTo2Ut/18Nba1ST8db8Yh66E7c5uDi/GgcvWlSy6u6APmGu+O/a98qQfo8kH3lTdnO7MWb+5av5HZCkx2mOmhbBsAKeK"
        "LLly6P6f3zf5tzXnC8XxiPIkqpFJQrhouHHTAhI0JKMJHzDBs/cMcojXYyGumMaU6kkZ7t5YvuGcv9+6+DXLt363ISi/BzLvWxzI"
        "UuJf9R524ZzZ6XO9i7zN1w01pBTpbeaHdzD85I74K2SM0FJxxsbu1GOaPnvn8rmXigw4AdX+JEQRQVV79PX/uP3zk1PxrdmUEe/U"
        "x7XGLVe2QVxsHCBMPIHqc0c62/ACBxGA94n/FwtBSlQVirV4/eptlSFdsdfuensxqr0ip94f3fnxuW8+7djcjSkRaC57mtWMDfvB"
        "K24Yv8WoYj74qd2f27w+ut+0k4qbp3zaenPW8TO+8OiXF/zb+cflumUZTrURVgwMoIpZvbW2LpU3qINa0YNNobUtEBcSAZgsmBxo"
        "DDYFqXyy++dDggRcDapFxSQCEBFlZnN6sBcMI4mKaT+2rw8v0udXfurwy047vunf08ZkfbakprUuGos8tDH6+5+vYtwAes9jTN2z"
        "Jlo2Oug3BjM1dO2FCBO7Yw9vuvCmy+f95r5PH/6XDbXStWBF8G0pe3+QCbChSGW3AWcRX4TKo43bSoGk9yJXmH9mhjj9tvH7BOj7"
        "DAO1gkETK9dUCqkUXdSW0y194FmbBHeyDPeZC5qP2nTdwh+ffmz+c1lrUi5fdKajahBj166NPn3uhye+rYoxiVpj3t5XePJHv66+"
        "ftum+CHbRei7JtX7kutsCRYtPjL3g3VfXHTDyS20nrCMuirmzg31dbumot3tncZM7kQ1skm0UljVOIgFyTeSfB6yLc8eB0QPzgEM"
        "lMbBxWAD0fyMtOyeiAbfdP3gkPZjpY9YBP9fy+dd/N7zu1cumJt9A3XnfctkbGfX7FRFZOW99Q+d+K6xK7U/uUgzDRr9/dj3Xju5"
        "8bLrR1/75Pr4dtMmgZlVNi47FYP3r1iQfd/tnz9yxS+umP9qEfxvS9u3pwKzvqszpDalrjQmiBW0uJo9eS/bmgCgemhqAWsOjQl7"
        "EqT6FDAUASIojRhUIdssSga1Rh594gmmZBnu82+buXDbVxcNLD2h+Rtt2VQHrhr7WZPedMfBxKhu+/XdtfPPuGT8K42skGvINBnL"
        "luG0FzNwOyOLekbPX/1QvbdYV2e764HvKniv5bi7PX3KmSfk73zonxZcMzCA2zUZ/TDXHqCKTG5TCPPo5O+guiWZ2TQ3kCuG3DwI"
        "mxK+8AzGrtbvryiNIKhaEMpjglilqdkK1sjj22s/EsHf8Yn5F73zvNZVc+dl34Lz3mWnHLOL1nRo8MTj7o6rby78tz//+O6fqe49"
        "/H4CAJA+vCqiCqe8Y/yq/7wr+oudQ36DaSMw3cXApSejTApz8lH5K4e+fuQd96yr7qqqlma0W7t7K8TlEOPHYfLuBhA2g2QSIExl"
        "oGlWYg6HwoLp9NiB6m+hMGiJaooJ0fbu0EzsinZ8Z9XUQ5u+uuiG15zU/K2O5qDLRZXYdU16O7dmS5G6hx+MrjryLaPnf+7btU0N"
        "tXcHwMpTyIZKkp6yb/nE7p/23jRy2oZ18bWlqlTsvCj0XYUYX43nzMyc+79eNeNGMWLbZloqBWFis4UQdPRnjQApD7YjyQ7ZNOTb"
        "E214Okc/HQjZRpAzvScDrmiYGDQoSnOrJZUL8U5d71tm/seC+dn3GR+ra5p0dnbR2A4Ndm7zG279RfX8k9851gvEvb0JOPJUXH2a"
        "pJTg+vuxNw5QOOato1f82/eis7cOujtNswbMLgbOTMX5nE2nA5Np7QrJNMOuR5W43IQUfw3ljUkeK5id2L1YaDk8yXs/HRCqoGHc"
        "oMJ7GbSEMP6kpTwBQVronpcWIqW9JZjX1R7Ow5VjP2vS2ZmRrStm7SPx9R//0siSt31y8g5VrPL0BRRzKGtclvh/0RUEH/zK+L2H"
        "vWHknEfWxL1VR2znVALXMuU0VoKUZd6iFLWisuvhDPgxdPi7iarbDjBpcHVonQth5tB8IB3vVRBNHEd9tzCyARBP20xDbkYATiFW"
        "dbkpz8yiMS0EI8O65Zerqm8+4cLRv/qXnzPe31B5OYTrMc+Cf6ssJdZejCqcdNHoVT//Vf2No8Oyy3ZH1rcVVZ3S2plmzqKQnY85"
        "Jp5sQSZuRstDELaA7UwCpXwnZNoSIDwYDhhFU/Fe9ZdkAztXB1SLkG0WZs/PQCMU9q0lkbYaWGOeWOduufq60qvO/9vCD1Wxqs+u"
        "fmiedSDSl5TGdAXBX1y5+/ZvDRTPHdnhN9uZdfEzSkoMMw9L0z7HsPl3acqbtyPjNyQGbGcmmBDmoGNh4sgPxAEVSMVIyoE2wt0Q"
        "xjdYxgcFk1JmL0gRpCw4QbN1aK2pemPuW1O/7MgLRi780o9Lu6aB7sAy3tMN+1wZad9NSVnszP8R7frTI1IPLJpv35bKqqWYQpyl"
        "uSOgUo5l14Y0LfnfEXSfBrlTobY+sf9AYMdDT5W9CjqjBpkIdYLJQHHIsHmlBTzzj0rT1pVWXCPh3Vr2ptmb+x90vae9d+wzqoQA"
        "Sy95bomI5xqbCqBndHQ0v+acysKr+8urBwc6n5i/KFjoB7PeVDKGNPjY+20ba6ZaKrHw9Z0Ef/IDkDpUVkPQBL+9HoafSPBgOosk"
        "is6aBOuRFBSHhCfvCjCBMG9RSGtXyoMYvOJBzfyCjE7Eha7zR2YBtZekPN4oiOqWga5vt3Twlu073TcXzQ0uClKkKDXLzsfk3rr3"
        "2QULsydRil1xEptpmsLO7UAWvRuaFiW2P3Qf3H8z2ExCe53AjCraVkIslHZattxjyc0wzD08S5iWiBlBuHlD+fu1WEaPOSr1Plp3"
        "a9n5+P618Qdamjgucoyf+u7xTx+iWvy8BTAdnoTF/+p6PN9uD6OK+EjViNaptac3r4k++cFbtt/4jffM+c3c2ZnDKccxGgT4CjQ5"
        "OPrN0L0kCYzu/gqMbEgqRfjk9kOHVNLEw1k0FsJMkq2kyYbbBmv3zP/AxvNu/qu5J77jrOZVdE/GhLGp1cWkZxomt8XbWl47cgxQ"
        "5uCh1PMDQfbmBaKx3f7nZJKyjckjpLLp4cfjLd/7belfbr+3su2WuyZet31H9UGagwCJPZJ2FHPKA9+HlV9Dtz2Ath2GqkO9oMbD"
        "VBrZ2QojeQJjfJgSh7FCIOGGxys/WvKxjW8Eyu+4bujehzfVb0HzAWlj0mk8HmLHFCRu+7lodfCcDCYpK/Ovt479zcVhV8kGvA4V"
        "4mG5+8Zbi1df89OdW1b0EiztG3vskUfGXn3lexd97ojO8P2ZJgNVD1HeMb7FysQ3kxRZOjNN/6AUgvceQUmJJTBMFKLxx7bUPnn6"
        "x7d8EdCenmkq++S7H/3sou3tC835Nl1boAW7c3C7fgyosRzzXDKyz7eEM534K063rYigvb2Yaeb1nQ/NWrrkhKaPtmTtuS1tYYqy"
        "p1R0VEp14ijJ6eeylkzekmoOQGF0Ih4am4r//cG1pesuuGHX5n3yIQeqde6GK5oOu+arxV2DBXa/ZD1CDTXb0xSlil2+fP/ui+Qz"
        "vSLS5wG+/5G5J8/pNme3l/hMtaBp51FpMB5VXFurtZMBK6K0fPmqHw//9tZ7KtsP1tCwpymrf39uP92x8lI3Sckz1cH6e7A9PT3I"
        "sgEH8NDfzB1JpYPOKEYTlgqIRm0ZG27fXf/gq67f+bXk4D12+doBfYYmKNFehOXosyU+L3iX2LNuo+tFmDM7s3pNMGjieoeXuhLm"
        "RBXUEbVnbFiI3UdOOnPoyz/7V4Lzb//9ffuLB4LPR1X68JefMcN+4I3jpvXYUwhbjkI3/hJfi3DpmHToKW2SQJbh7rsBw+0vzb7M"
        "S7HI8t5E09xhO4+cfWqtqX3Jn9J8ymuY0ZmhtTNFxzwrTUtiakeUjwJY/L4XpgnyZSOAs89OUupvPceeksmnQupdXiuToj6pR/q6"
        "GKZgVqs5o5ffD8xe7gJQQDtb5QxptvhshxdfR1yMGME4I9RVu9rscbM+0nyaKtLf/9wDtZclBjRcpr/irTNnteSiN1NvB5u3RONJ"
        "mVcCcEacw4Wtxr72tNQHRVil+v+OBhgR9ILXc1n7bG0ndawzqVZJAn7TYO2COGMoe5092779pn9oWzKdkvujFsB0SurbvS2nHDFf"
        "LqFmvW8+2SCStIW6eqPeZZAoEOdVczOMPWex/TJHku7pSVKCf1Qm0HvWWQHAjmOKAgs9PJh+9SlTNzY113OxP9qb5mPFx5Wkwukb"
        "5XIPWrOQFeOmcHMXhIsf+vuOT4uMXbam97hU751de0Hx7Lv88+0Qf0mJ0NBPmq+fc2TmAxRix8LLLS1/kmR9H/0+PPoLSGWTHF8m"
        "gu5J8CgWj8feu3ryXa96T/StF5WfvIDz6LwZM9rfcMYpH8oGNldzPupocd3nnV6/OHbOYzJGOpbuKfPoyMP4iWGdrheKgGmqSqPn"
        "Sm0GmSpI7c7f5b9Wq/kSBqwxuQjTf91Pfrmyt7fX9PX1+ZeVCWgQ5Lpbmj/e2pQPokaz5C/vSTqAkyLpA3tlbgIws/cP8Lzs6THz"
        "CkEg6dntXKoKznta8lnGCsVtwModO35iX4hGpOAFhnsvIrvrcdQex14RJJPe01yBSGqvAFQb3SwHqQyr4BVU0VrUOKQS1aI4VCO1"
        "lzsPsCCN4paINgL5WmTwTp6xLOi8YIySTuqD0w/ToEn21Iqq/FERIQGi2LCgq8ArXjF2SNgRgVosbNvWwhNbWzFG/yiYoEyfSg9y"
        "O2KUWsVy/CtGWXzmIJTDg/f/TBdH0jE7NrWzaagFPYi4GmuYwcGCeS7JzxdTAHseSmoyxj+tFqjBV0KiSvi0N6sqBLGhHltElINp"
        "exAEEeBvv31j7eXCBNON3GB6/eho5lnpyqF+ABF9Wpc9USzPnNPWNv+ow2YuBDJ/MBPo7+mxywYG3HvPW3Lx3I7OD3vv6gppa22L"
        "cx6R/eEuwGPSEWknhzaBVJxET35/wBSRoFKrkw6Dy991zunvD6wJho4Z7/vGHSuvm97LSyqAtcPDApBOh13tTbmjalGMiBDF8f7d"
        "LSqk0zH3relmpJBDVZ4WBhWw1rNrpAnvDdbub1FelVw6lRfIp1IBY6Wpzn338gfBAK9EtSjyUewcYBExB7YIB0YZmcizc6zp0NSz"
        "8eCUtUpgD85xYu9VVGOJsF73e0zuD+cGVVCS/mU9WBeUAoGNCYNnhmyZfj6IQxIGVXlhnsgInj+KSjqXStmaxFbkJUkyo6o2HQaY"
        "pBPzDySAu+7yAGPF4oNbhsdujp3GiJqXRgLiAyvBWLH44L57+f/j9xj/F0rXykNzt43nAAAAAElFTkSuQmCC"
    ),
    "\U00002795": (  # ➕
        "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"
    ),
    "\U0001f4be": (  # 💾
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAF20lEQVR42u2bPWwURxTH/29mbvfOe14L+YJtOoQShZMgBAclBcKK"
        "QATJUmSMAaUzaVLhMk0KRJUKKWlcpIkSR0mBLeRIUOHiGoSQ84HSRZGChZsQW4G72Lu3NzMvBd6Lbe7L5w8O+540OulutDPvN++9"
        "e29mhwAQAAaQHBkZ+VhK+XYURQkiwuLiIsIwhBAC64WIUCwWcejQIYyNjSEMQxARmhFjDKy1dfsppV4Yw3VdPH78GDdu3MD+/fvh"
        "eR4bY/6cn5+ffvDgwcN4uis6vvhMAHzmzJnXe3p6fujo6OhfrazWGo7jVFRMCIGlpSVkMhkcP34cy8vLFUE1IslkEkopMHNNiGEY"
        "olQqlfswM1KpFDo7O5FOp5HJZJBOpxFFEXzf//TAgQPfzczMfFYoFBaZmYiIKwHo6O7unvJ9/0gYhpqZKV7hUqm0ZsD1ALTWiKII"
        "T58+RRAETQEgIty/fx9PnjyBlLJqP2ststksenp6oLUGEYGZUSwWUSgUynMNwxDMDCml19fX98np06ffmJ2dHQQQAhAA1piaunDh"
        "whXf948EQaCJSK1WlojKrdLE4+9r9aunvNYa4+PjmJ+fh+u6YOaK/YIgwNWrVzE0NIRCoVB17BiMtZaDINC9vb3vnzhxYpyIrgwM"
        "DMhcLser3UFJKd8RQjBVmH2lyWy1MDOUUti3bx8SiUTFMYUQcBxnoxZGRKSKxaLOZDKjg4ODv96+ffvLgYEBlcvldPnZWmtaCRIV"
        "ye+EMDOMMXVbE0LMLK21uq+v74uhoaHhXC6nL168WPY1gV0uRETGGAGAPc/76tixY9mbN2+aWHdRbUWICEKIHXGDHYAgjDHW87zu"
        "bDY72dvb+9pKMCRRzfRXAsmOucEOiIyiSPu+f/jkyZMTAOS1a9do17vAuoWNg+IH58+f//z69etW1Pub2oUiS6USp9Ppsf7+/jdF"
        "rcjcSHr6KhqCMYZd13UPHjz4YdUgKKUsp6e70BVYKQUA2apB0BhTTjl3o8QWLmr5/25Vfk2WiT0uNYPgbvT/hgDs9iBYF8BeCIJ1"
        "XSCuBfZ0ENwLMUC1AoDY2qpVn/FvOwaAmSGEgJSy7kblViivtcbS0lLNHaHl5eVtSc3VZsvh1X2bycaklBgdHcXc3Bwcx6n4nHiM"
        "o0ePIgiC8nhbUa+ozVSD8eoppdDZ2dm0pZw9e7YhawvDEFprJJPJNdvim4Gg6u3TocY2teu6ePToESYmJnD48OGqW+j1JF7NuhFb"
        "iDXPj131zp07TSduVQFIKeF5HorFYl0LmZqaeqmls1IKvu/Ddd0Nz0PVWhXf98vmtpGV2Wmx1kIp1dQepqrXwXXdV6a83VIX2CvJ"
        "0J4vhxWaSFxa3RW2DUBcJbbiecH67HXLATAzoihCV1dXOfloFQix8kEQ4NmzZ3AcZ2sBxBnf5cuXcerUKUgpW9IVtNaYnp7G3bt3"
        "q9YVTQEwxsDzPJw7dw6JRKKlY8ClS5dw7969qq/2bCoGRFHU0KssL8sNiGjDrrnhILj6TQy03oFHOw9oA2gDaANoA2gDaANoA2gD"
        "aANoA2gDaANoA2gDaAPAlm6I8KrWasLrPrcFgKLnV0ta8WggnpOibQLAAP6JGB0KYMtVLtm81E1BkCAsR7whK2gIgCQg0IyBHxcQ"
        "OQEEa3CLESAwLCk40RLe0wxFjbnDBg5GgD/yGjZRAtigBU0AIIYoabzLG3q3QDUc11KKECqCYGpBAIAlQpIbnhcrpViVSqWfrbWj"
        "/Pxuae0B+HlDi56Y25U5NnCGwNZaMsbMilu3bn2Tz+d/S6VSCoBmZgOgQmMDfkUaKuuwoptOpVIqn8//NjU19bUCkF9YWBhRSn2/"
        "/vL0/7cPLUgmQR1dgOMBrFs0BihQlIDjJJEwDK5wJ8xai3w+/9Pi4uJHAJYVAJqZmfkdwMDw8PCVRCLxVnx9fnUENNKBmXsIyCQA"
        "3YJJpAWgYEyIhb//gjTRmoSFmeE4TskY88vk5OS3AP4FQP8B9JB3IxpwAooAAAAASUVORK5CYII="
    ),
    "\U0001f50d": (  # 🔍
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAWEUlEQVR42u16e3BU15nn951zX/1St1qtVuuBhCRAPM3LwNjGCDZ+"
        "MX6N7Yg4O95U7WzCeqqSeLa8Tu2Ws2kx3uxWst6tmvL8wXqzScr7x2wkbMIYhO1aA/IAARzAxkgYDOIlIVC3pFZ333vPuffcc/YP"
        "CYfxGAfbwhtS+5VUJXV13cfv/L7v+30PhM9hXV1dtKOjQyKimvpIe+yxxxasXbt2+Zw5c2YPDw9XSynrASCilHI0jQxVVdcOnTx5"
        "4uyhAwcOdnd3nwAABQCglCIbNmzA7u7uAP4fGt7Il7LZLOns7ARElAAAzz333O1z5szZUFlZ+UAkEmkxTTNSWVkJiAhCCFBKASKC"
        "pmkgpYTx8XEIgqBULBbPjI+Pbzt27Ni2l1566ehVIKYAVX+QAHR1ddENGzYEAAA//vFP2ltmNT+biFc8UJNO60EQgOu6UCgU5MTE"
        "hHQcBxzHQSklEEIgFA6raCSi4vEEicfjNBSygFIKV65c4aOjo9vPnDnzX7LZ7MFrgJB/UADs3r1bW7dunfjGN74x41/+xV/8uHFG"
        "478AUJDP5WAklxPnzp0ng0OD4Ng2cM7R9z2kSACnriqVAsMwwDRMqIhXQE0mo5qbW0QqVa2HwiHIjYz4+Xz+F7/61a+e3759e/7q"
        "/f4QAMCpEwlefPHFh9rb1/73hQvn1xUKE2r//v3yyJEjZHh4GBjnSqeUUEqAIAGp6UwitRUSV1LDVZT6yvcM8L2QDHwLhR+LWrox"
        "o6EB2ubOhdq6BmWFLBwaHDx18PD7T//nF7K7lVIUEb+yuKB92svv3r2bIqL4xS9+8Vdr1qx5MZPJ0FOnPhI9PT20/8QJqqRUhq5j"
        "NBzCgOi2b0QueaHEWc+MjQrNdARq7j+5kQwsTbgR5kxUjl8YaT19Yah24ZxZ0UWLFqnauro5a8ORnekXX3waEX/5VTIBr0f7zZs3"
        "P/fggw/+NBwOqwMHD6rtr79OJiYmlGWZqBEKPjUmimble6Naxaky6EUlJeiotJCuaVHTMBABpQJ19QYKUUnEAIkmkRBFPCeKufMt"
        "zTFtyd2rlldkauvA8zw4cuTIv3322Wf/61cFAr32H6UUbW5uDl566aXvPfroo//NsqzgzTffhB07dhDGuApbJgIhygmnjgwYmTeq"
        "GlsK61csaP7m3UuWPnn3soUrZjfWUUS8ODpe9KWUGqVEAaqrQQGVokQGFAOhSUIEJjLDl33t9OCF80E6YmaqkklIpVL3zp0798y3"
        "vvWt97PZrNbb2yu/EgCy2SxZt26dfP755+954oknXkkmk/DGG2/gm2++SRSAMnWKQrMKV2JNr7PkjJPPPNq+8un77/jamkWz2xqq"
        "K9PxSDieikcTC5tqG5rrUvGB4dFc0WWeRgn5Hd/w418EQAh8XTNNMU6iFy6O5PK1EaOhJpU0qqrT6xuamvb+x7/+67MdHR20v79f"
        "3VQAlFK4du1a2L9/f/rb3/72tjlz5lTt379fvf7661QppUxdQ9+IXLkYbfl1c2uL+k9PPfDYqrbm2ZRSUnI4L7mMFcqOPeE6tsM5"
        "j4WsSF0yXtF3/spwEEiJlOCnZnlEpZRCA5VeVEb+wrh9riluzUhXJmKWYdxvIW77393do9lslvT29t4UEAgAQHd3N0FE9Z3vfOc/"
        "3H777c1nz54V27dvp77vK0PT0Ncjlwfjs37dWF+jv/DP7398Zk0qVXQYGy87btlhvOww5vjcc5knyo7HRwrlCcswzCXNdbXcEwFV"
        "6jPTrQSUEZ1Yl5kY+z+nR3oniiXR0tJSu/yuu34JAFZnZ+cNi7bPDcCU0JE//OEPl9522+JvO7YdvPnWWzQ/OgqWaSCnRmGkatZO"
        "09Thhxvu+9Oqilg0X7SdssM922Ve2XO9Eme8aDNecjkvuZzbLudFx3VjEcvSdELV76TzdU1IJROGHvrgcvFi35XCBx5z1eIlS+76"
        "V//6L3+AiLKjq4vcFAA6OjoUAKg1a9p/0Nw80zr2wQfwwbFjYJmmChQEbnXL7jFXTHzv4TV3NqST1ZfHi0WXca/EGStxxooOc0uu"
        "x8suZ2XXYyWX8aLDeZlxXmLMw0lFdEMPEyilooam7zmTey9ftMtRy5LLFy/6dwsXLrytq6NDZrPZaQeBIKJ8/PHHm+rqah8pl0qw"
        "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"
        "TkSuQmCC"
    ),
    "\U0001f3f7": (  # 🏷
        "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"
        "Zs579iuJ6AAAAABJRU5ErkJggg=="
    ),
    "\U0001f5a8": (  # 🖨
        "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"
        "uj4AAAAASUVORK5CYII="
    ),
    "\U00002796": (  # ➖
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAADMUlEQVR42u2YO4hcVRjHf/9zZ3bWDdHdWJhi4wMCEZSIoqCCEBFU"
        "xAeCnYWgRGzEWNmmlohYJjYSRAtBRMTCJikkBtOIAQlkC0kwgi/YBLPr3HvP32LPkGGyEzcrmhn9fnDhch+H872/70AQBEEQBEEQ"
        "BEEQBEEQBEHw/0Eb/dB2NfK9J1gWA1nS39+j7cq2ptG6xWib9wDblaS23N8HPAjMAw1wAqjLGr7Gljewu+ytBo4DX0rq29amPGGg"
        "PduP2T7mqaM9ZfvVIkMa58W6kuVt7wUODcVVO/LvJIVGHrpP5QJ4V9LLxaCX5QWtI3ySlG2/ALwHuYVEe+5o1S69T77wA7puG2nh"
        "jqKTa62DtT3497Pk5e9R7waqW5+is/P5XAzWBQ5KemUg21gF2E5lxZuB74BZgPrrN1L/mwOQ85pePaE1QJf21rntSWb2HEa9hboo"
        "4VlJnwznNYDOyDJJUmP7JWAOaJpTBzv9E2+iLdeDBC6Sa8IKg4cqc6polj5DvdeY2XM4kbNJvG7701HTjXqAgKpk+Luol/PKR7sr"
        "r/wEVRecp6cGpg70l+k9/ZWrm+4H8iqk2yWdGQ6FNCx8SRBbye0tgJpfvk2+eHb6hB/I1EL+8WgJjDQL7Bw1fBoTTWvPc/+Sy09r"
        "o5v7l8s1Ui5KSMslBFZAPwOk+V3WzPxaIWD6mkHJ6Ma7B5qogXOjbXxaJwmukNIRgLRlMVe7XsSrF9fCQGko3U7oJUHVw6vLpO0P"
        "kHY8mskZMqeB0yXU87gkOGiA7i2JsKG+UP3xxTNqzhxB3Q6kavJK4Eg5cN0nbd1B74nPSQt3DsrgPknv2O5Iaq7UCA2U8DawD+jT"
        "1t365Ftqlj7Aq7+ilCYyNxijao5q8RG69+xHc9sHwh8HHgb6gIe7wfUUoBIKre1DwN7yqiE3yv3zJRQ8ieMfqZqF7pxLOVfx5Mcl"
        "/bbhwci2SleI7f22z0/hMNTY/tD2tqEud+Pj8GB6KtVhEXgOeIic56/2MOXfaXyKS2YaUjoGfCzp5PB8848dKkzwgUj6q8McbXQh"
        "JncMGjcW5U1bPQiCIAiCIAiCIAiCIAiCIPiP8idVneI3jw5xuQAAAABJRU5ErkJggg=="
    ),
    "\U0000270f": (  # ✏
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAARkklEQVR42t2be3Bb1Z3Hv79zrq5eliw5fshJHMevEIckJgS2W1iK"
        "w8YmoQssYeSUZ1v6YCgpw5IJBRoiXFrKsO3QXUq3dId2lmV5SDyK3UAWug0hQBkKZduAt8EQ52Enjl+xbOtxde85Z/+4ki07NtCQ"
        "NE7vjMczGkuj8/H39zvf3/eeS5jhiobDvCUWEwCw6ZxzTrvxs58Npwyj1tu9/8ie+PA7jdtfeRSAjACsFZA4RS+a7kUVDnOKxcQS"
        "v7/oiWuvvb0yGPy63+v1Q9OA93ZhbGQYhzOZHU/sP3jV5j/8oScf1ql28akvbI9EtKqf/EQ8c8UVf3N7U1Osdt68dU4iJyxLiHRa"
        "xQ91KyWkmuv1Vi3wOJsDHvbchv95ZSQaDvNYR4c6pQFsj0S0Va2t1tYrr/yH82pqflkaDFbKVMoiIQiag5kDfcwcGmTEOUuaphVy"
        "uUPVHl8TudC+8Tc741kIp2YJ5Bb/2nXX/WNDRUXU63I5ZCYjGGMcxCDSKYzt7oASAiD7bUopK6Dr2r5Ecte//un9tfd3dvYAQEQp"
        "1kokTxkAuZp/8ZprLjq3qupZj9utS9OUjIgBABjDWOdumMNHQJoGqAml5yDsTyX/+KNtWy/7kYEBACNKKSIb1KwuC6YiEUaxmHjs"
        "8ss/c1Zl5eOTF68ATUPqwP5pFw8ARKQNmqZcQLR83Z3f3/Fv7+17szX2wl1EpKJKsZka7Wy5tOxvfVVNzUPBQMAvk0nBiDiUAjQH"
        "0r0HkT58CMT5UYvPEoAuBet1eaR5yeXzly6ci/3egsitTz7PW4jujCrFW+xymJVKYNTaKt/6xje2hEpKGsYXDwCahvThQ0jt3wdi"
        "bMYPUERg6TQOrLmEpcpDaqyvX4wlEqL2zLM33xp7/u4WIpFVwuxUwKbPfa5u8Zw5N8M0FZRi4Pb6U/v3IXX4ENhHLZ4xONJJ9NYv"
        "R9/fXwiPadBhU/GUYcEhU+L0sz6z+fanXlQtRFuyPWHWqYDdePbZ670FBV4IIZnDQSKVwljnbqR7D3704onALQsJjx97vnAtdKcD"
        "hikQNywwRih2cV6mK6tuxco7b4tubSUiRGahElgqnV4ExpSwLKR7D2Fsd8dEw5tx7yAQAGWa+KDlalhVVWBGGgMpC4Yl4XFwFHl0"
        "mKbJTSMly2rqt9z63M4ldwEqEpldEJh2YN8YOt7F6J/eU6n9e6GEmLbbHyX9xBi6LroUR85rhMtI4oihcCRtwsEJJV4dREDKlGRY"
        "gJdGDex61EtEqrHxrtkFoHts+PXEyDDBNIk0zTY5H7N4fXQUXY3N6F63Hh7TwGhGoj9pAAoo9ujwODgsqRA3MjCVgxaYr+tfWbr9"
        "4R/eUTdv1apWKxoN81kDYNVvXn12TzL9esDl4lJK66NqXhHBOTaKrsYm7L32K/BICyOGiZ5RA6ZQKPHqKHJrIAIGExkkLQaPGqY5"
        "/c/JRXUFS6+5vPCFO66fP6+lJSZmCwQOwNRAL9YX+ptCLld5SgiLcg4w77/OhQDLZND5+cvQc8UX4ZQWBhIZ9CZMKAUUeRwIFTih"
        "APQlTBxJGRDch7qBh9VCeoN5Ay7LV8zLl9U4m0Qm07Zx89vxaDTMY7GTO0DxCMDuGxqKpyXalhX6m0JuV3k6C0ERAcSgp5NIewvw"
        "v+u/hOGLL4VKpdE7msaRtAAB0DWGeX4nDKFweDSD4ZQBqXkxx/g9lgz/VJWVOcnlUkwkpeUr1ctX1Bc0DQ9k2m+/++RD4DsAFQ2H"
        "+W07d8aZQlt9ob+pzO0qTyglHZZFjoyBA0vOwPYvfBUD9cuBRAK9YwbSAuA0Pk0gkREYTJrIWAKkOeEwRrH4dxE1v/wIBUM6CVOB"
        "GDGRlsJXoof+tqGgyUjy9k1b3oirKHhr7OQ4RQ4AsY4OFQ2H+cadO+MeN9oWefwXlElRPjSnWL71+RZ6a806pAv8UIkkEkICROA0"
        "4W0VgIxQIFIgYlDE0bDvDszrep38rJgcZQqkAZCYgFCqh86sdzWzFG9v3jIaj0bBYycBwngjinV0qGg0ym/68UPxYY93p+/S8BVv"
        "h7/sPlC1CJppEhcCYAyU9QBHe2oFQMFifizpuQe18YdRXKsDA16YfQ44QgrQaAJCSgp/mR5qqHc1M/D2m28/ORAmNbuYPd6Sd/O9"
        "8q0LLi5KuwvgTCZUbheY0RcpCQWCxf2oP3QfavseRLDIC49/DJ66PVDJNJJvMcBUNnIFMEZcxC2rtMK59Javlm6LfHPe/JYWCBUF"
        "P2mJUEcsBtx1F5393jtDPUMjrGje/POVUkJKyWgGAKQEhOYEiGNJ9z2o63sAJSVOeAssKIuBOUzogRFkev2w+qcogbJKKNXLllS6"
        "LvS6eduqTX9ZJUwfimYHl28/8+J3Fi5fcWcmmRJSCp4PgZQ94Zq6H57RISzu3oJqI4rCoBcFBSaUzPtwJiEzTiTfrwY8LnjOkoCD"
        "AGF/AyWV4AGN9+833v3PJ/vXbLy/uycaBW9pgfiLlkBeyKGiSvHvrWve8uE7b39Xd7s5Y1woKSWUVKQEBHfC0gsR6n0JVe1fB73y"
        "Ovy+QhQUZqDEFLKSgekGvIv2ANlyUKYCZcuBsuVQssC59NorSl54YFPF3JYW/EXM0kelNRRVirUQidti2+6uWbFyszRNWIrDUA7p"
        "T3ay2vfvx4LuZ1CgC/QP1YGIUHvuPji8FpRFmFw1BJCANHUk3q8BZZVADoLKKkFKJbSAg/d3p3f9Ijaw5lv/fOBgNBrmLS0nLnL/"
        "uLgqD8LWu4sr6m50JfdrZ4y1+4K7HxNFqp/7Axwet4S0GDo/qIZgGur+LgeBYVIEoAjgAirjRGKGcpBKWVqhpvV1G7v+/eH+tZsf"
        "6u45kRA+SV5HSikQkTpvw91VTT3f8V99hvl4VSXqJbjFmNCUIBBTkJLhgw9rYOUgeEwoi08LQZo6ErtrQB4nPGepyT1BKYv7Na2v"
        "x9x174+71t7/yNAJg/CJA8v8ROeOa4vm3XLukRfmBNUyJGCBoCmVD6EaFtNRd+7e6cshD0Jyd830SpBKaIUa7+sxdn33X/oueuC/"
        "erpPRGP8xLM5ESlEIiwSOV+755Ghnp/+Wq0dHMQf4YUmJQSRgpIExiRqa7qgyQw6X10IM6GBNAklJ2kKEBzMkYF30cw+wYpbonS+"
        "c9nmm0LP33qV7ROix9kn/HkftmOH2rFjn4xGwW9oRbzCh7bqEjR7AwghA4sITMGGEAjGER/0Y+BAEQJzR8FdApA0oTmydwdymNAD"
        "ozB7fTD7tWkdo6/UEWpY7GqWFvvVLd8eHT6ePuGYaMZiUNEo+HURjIQ8aFtchiZ3AOU5CPa9FDUBobsIgfJRcOfMEByB0QmzVD4F"
        "QloKX5keOqPO1ex187YNx9EsHbOcYjGoaBj8azHEgzra60No9gQQkgbEOAR+DBAO+2D1TQPBnh3K6he4LvR6bAjHY4r8VPUU64BS"
        "YfDznka8yIn200K4sCCIsnEIamYlKJnXGMlujKRZ0IMz2OYchJBetqTS1ex18/bjYZs/dUNp7bCVcP3TiHucaFsyFcLUcjgwx+4J"
        "UyFgAoJjvCfYSqA8CCotrYJSPbS0ytVUWKC13bBx5FOFKselo8Y67J6w4W7EnRbal1WgqSCYVw5HKWEOAqFRcJecBgIDaSa03AA1"
        "4ICjbEIJIGLSkFZBqV5eX+lsKg44nrv+n347cqwQjtuWkusJN7VjmCTaV1SgyZvrCSwPQtGU3cEpoSSbDEEyWwlFI8gcmnmK9JU4"
        "Q4sWOJsKGW+/4bY3jkkJx3VPjWXL4eY2xNNjaD+7ejIENRVCd1FWCWIyBMopwcobpbWjGqM0hFVQ7ChfXOts0pnWdtMxQDju01YO"
        "wqbnEbdSaFu50IYw7hNUnk8YKrTLoXwk2xOmQJAM5LDgmJQnyElKkIa0fCV6+fI61+ojA8av/tyg9YSMmzkIG7ciXgi0LZmPJk+e"
        "T8hBCAaHMTxUaJfDuBJoBgh2Y7T69RnKwVF+LEHrCZu3cxBu+CXiC3x4rroEzZ4AyqUBwVgOQrYxDk0pBzEdBNsnGL2+6bfIbNC6"
        "comriSUz7c1bUp9oizyhgUNud7gugpEFPjxX81G2eSjPJ7g+zjH67J4wnW0u0UPL6ws+cdB6whOX3O5wXRQjZR60LSq1HSOm8wm5"
        "cvgYx2jPDn7bJ0yjBH+ZHmqotc3Shk2jcaUirLV1hzopAPLL4WuxCcfonWqWuEIgkIOQ9QluAYgpEMZ9Qk4J0ztGX5keqq90X1hc"
        "ZLSd17wtrhSotfVT5AHH41JhcIpBRC7D/BtXY1tJCU7P5Qm5byMkxwcfVkNQLlkys8nS1EFeQmYmx2tHhSoBrh3c49j1s6crLrjr"
        "h48PZo82qGPKA45L+hKz5/nWZ9H9YDvW9Pfj3VyeYBsggDOB2po90KSJztcqYSYcdp4wVcCSgel5ecLbU4JWIk0OW+bcWueyNY3+"
        "64mgXn75fH7MgcjxunKhRus2dP+gHWv7+/EuKwCXEvad1iyEmtouaMJE52sLYSYdIE1NAyEvVEmkkcqlzZo9VyjiDNaYrKmafzEQ"
        "5o2NjfKkA8hBUGHw+7ah+wdRrB0YwK4ZIcgMOndWwkxqWQiTBgdbCQ4D3kUf2pH72wzSkAAzATHKYITIFaxb8ejPKpcRtUqlIuyk"
        "AxgvhzD4fTvQ/Z0ncVEOAhQs+2bJlHJ4tTIbr4nJEEjZSsiVw1gK6V1OEC8H86wm6VkvfeXz9DOXVl1tv+F0mhUAAKAlC+GBHei+"
        "f6utBHihQcEiwkTGWNsFLqb2BDoqYyRnBp6q3XDMKQcFbwT5LwZ4IcFIoawkuO6cc07zAWGZ3/xP+oGlHIR7tqLnoTwIk4NWgbra"
        "PeDjjXGGoFVq4K4M9PIUwJyASoAgGFIZ4S0JVN37rS+eT0RKqSibNQDGIUTBN29FzxOvYE1+ORyVNos8CA455QBuNjNghQA0O2Ah"
        "gpQKTq8bobnFV9l/F1azCsB4Y4yCf/MJHHxkO9YOTioHeweYvDtUwkzqgJ71c8QBkQY0F1TgXEAaQO6ok1JMpQyESoMX/uDbX6og"
        "IhmJ2M1wVp3Zoxa7HDbG0PMf27F2MM8n5A7ec57bHUx07qxAqt8EZBLKSgLcBcy/EeReDChjvNQZIyIjY/nmFgcvuujsiwGgsdFe"
        "+6w8yh4Ng7fEIO69DPOvyzpGOQbBWNa6M0BYHF3d9Qg0NKC4NglLK4PmWwG4qgCZPnppCgJ+N3/n9T/99sxVG87J3enSZiOAXGNs"
        "iaE7BazZsBovFJdgqUyQxRhpAAdXJmqXJYDGLwOCQSOyZT/d4gEIJRkXQu0/mFhZvqDmTCL6fTgc5rP2GHtLnm3+8a9zjlFpyEgL"
        "KVNIASUXXAJICVhx+0dlZhQ1EREsIfYeHNMX1dWsB4BwODy7n+YAgNwN0VuaUXHz5cWxitqqz8DpA/wrIeeuEpAWEWHGIzwAIKUC"
        "c2rYv3dQfu/BnWx0ZLTr8ScePx1Ais92ALEYlIqArfk54vfPTTy2um5kj2vhmlLpr57vmuNm5OBElpSQSkoFoikkpFQgTiAi9fMn"
        "3qKuA0PK43YWFRUVvdrV1fXhrFfAxO15UP4ou/PpzQ2ustL1lcVFl5aUBpbA5wHSGcAwLSiQUJIxIiJdA5RSjz31Dj3/8vtw6txy"
        "Ol1af3//o0899dQ1pwyAHATEogzhsMx7+sT1xn/f97k5ZXOuLCkOrCks8pVB44AlACHMvXsG+C+3vYff/fEgczo5oKAYY5ROp4fe"
        "fPPN5acUgMmnViIEnE5ELeMHJr60vrni+i+vXqM5PV/o6U2es7d7xPV/nYcxmkgrl1OTSo37HsUYY4ODgxtPVQCTYUSjDGEgH0Zh"
        "ce2KlWcsuixUGrjK5XJVO51OmKYJIYRUSplut9s5NDT0i78GAJOO8QAxBkwukdWrV18QDAYvc7lcl+i6XqrrOhKJhDh8+PC6vyoA"
        "+VckEmEdHR0Uy3uqvbq6urShoeEqj8dT19fX98JLL73U/v9Zkr7GXfkj8gAAAABJRU5ErkJggg=="
    ),
    "\U0001f5d1": (  # 🗑
        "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"
        "W09e/POf/a+ssfZ8/Prur8ZNmzlTrtGqMS3Gro7WF2vPVcwPhYI+WixBCNNC2aH9j75UvHLKS8Urp5Qd2v8owrRAiyUoFAr6as+c"
        "WdzX3vo2I5VilT7KmDX56rwje3d++cp6a8/ZI0cCv911sDRt4tQnMKZFg92dr9ec+XzucH+fW2s06pLyJv7tpvs2FvS3t6ZgjABT"
        "dBsADFocDurHqkI/WhHaYrFgp9NJ0icXZkXFJc7GiIrTm+JWRcUnGfraWuvPnzx+40evvXS+r7r5SFxeboFKZ0iVKZVF2VfN5M8c"
        "f//sg68d+rMpLeM2jCiqva7mlV3rb32g8tSnjclZ4yukavVSbYwpKilv0kKtwXg8a8r0qGuX33FMG2OM87oHfO2Xqpa99cdHjn91"
        "9G9Hcwpn5hriEsZJleqi3MJrVV8ff/90yc4DLydkj1vLczx0N9X+eUfJqrurvyxv0sXGnlZq9EsM5jidTK5aJFOqUqVKlaG1+tIn"
        "33569OiYTFekAWNNF2W6xEc4EMtkJkNcgtHV0dr0zbHDC4+/vqdubWkp09BwxvPWzi1Le9qaPpPIlaA3xT61cf8HX0bFJVqJQKCj"
        "rvrV3RtuuY8QgteWVjAHnn7kHy0Xzt081NcX1ETHmLOvnvlp9tUzP9VEx5iH+vqCLRfO3Xzg6Qf+YXM4RAAQ3lGyckV7TeUHYqkM"
        "9LHxDz26//0vY1PS1wJC0N1Y9/aOktW3E0KEtaWlzIe7X/ji3Kl/3DTQ3TloiE8wqfSGLD4SAT4S+vbnZPxRAKqqRgzhcG9n87Db"
        "FZLI5EJ/V3v1545353z6Tmm9xeGg9hYXR2w2G+69eNF/7M1dS7oaa49IZHLQGKLHESB82+XKHbs23HqfgxAKAZC9xQURW1kZ/eYz"
        "j/696VLFAndPV79KpzerdHqzu6erv+lSxYI3n3n077ayMtputbI2mw0DALujZNXKtsuX3mUkEqI2RI/HFC101V/+0871q28nZGRB"
        "9xYXR2bayuhjr770xfmT/5g31NfbgSiKZ4NBoooxXh7xbr8CgDFj8f7uZzsiwUAnxYgowvEoGHCjH/QDQgiuLi/3RcLhQYQREXiO"
        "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"
    ),
    "\U00002714": (  # ✔
        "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"
        "YII="
    ),
    "\U00002713": (  # ✓
        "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"
        "YII="
    ),
    "\U0001f7e2": (  # 🟢
        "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"
        "ZC4Yn6L/B9SW7D6ReNcgAAAAAElFTkSuQmCC"
    ),
    "\U0001f534": (  # 🔴
        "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"
    ),
    "\U0001f4e5": (  # 📥
        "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"
    ),
    "\U0001f4c4": (  # 📄
        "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"
        "QtkRAAAAAElFTkSuQmCC"
    ),
    "\U0001f4c2": (  # 📂
        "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"
    ),
    "\U0001f4f1": (  # 📱
        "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"
    ),
    "\U0001f4e4": (  # 📤
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAMpklEQVR42u1bW3BUx5n+/u4+Z66ai0YSQiCQZAOWgQWMLTDBAUOI"
        "bbyBUM4oYTfZbCpev3jzsA+7Vety1UBlk63aVMovmzxkycX2urwlXuJUkkrieDFsHEABjLG5OMLmfhGSQJfR3E53//swM1gBjEZC"
        "AtnFqfrr1Byd0/3/X//3bgG3+WKAAGBjNBp7++FFz2+MRmMjn3/aL9qxapUCgAPLF/6En1zJB5Yv/AkAlJ5/ukHgkvBvLG19nh9b"
        "zpm1bTl+bDm/sbT1+ZF//3QKn0xKAPjVknlPpde22ezaNj245iGbXdum02vb7K+WzHtq5Hu3TSVvxyQdgGwHzCsL71n6uURsZ9xR"
        "obyxlogEM1ufFOKKp4d/39e/6m/f/WB/+f3bwZuY7AlSgGgHzIZEouGRWKSj1nVD2ZLwAEBEImusrXXd0COxSMeGRKKhHTCp28Db"
        "pAPAAG1JpQDA/X5r408bQ4GWtNZGloQvX5JIpLU2jaFAy/dbG38KwN2SSt2WyECTbfe0fbvpXLZg20PxyDfTnqcJpD4eMNZhx1F/"
        "ujL447a97z1d/v4TCQCvWqVo5079xoOt//zZ6uh/5LU1TBB0kzkZYGJYnxJy1+WBf1m77+j3yuN8okxgR4npVxbMWb80Gv6utWws"
        "bi58aTXIAsJaNkuj4e++smDOetq5U++YxPBIk2D3ggD773OaFj09s2ZHTKlY1lgWVDnYlmEDUlC/1v3bzvY++q9dJ98pjzulNYAB"
        "IsA+M316zeb66ldrHCeeMWZMwgOAIIiMMVzjOPHN9dWvPjN9eg0BdjKcophQbUqlCID4VlPtS7ND/tahG3j8Si9JJIa0NrND/tZv"
        "NdW+BECUxqcpaQJlj/3HZQv+8+F45Nlhz9O4iccfw8g65Dhq95XBH6zY+94/TnRkkBPl9Jp//Wvz+wfue/bheGRLwRptQYomxKxI"
        "GLZ6pt+3fFUs3HvPG7v27li1Sr146pSdEhrAKQjaCvuDefc8unlG9W+CgkTBMhFAXJyCBI19HstggJlK4dEVxBnL9tVzlx9/9v0P"
        "dpTnvaMAlJnoWDSnbV119PWY3xcx2kDSR8MaZuTs2Pn0C3HdOFJJ9Ofyg69fHljX/k5X50SAcEs2uv1IEUCj7bx+bS5cHEh/QCXH"
        "WorpJqhErM51mzVzRWgzAEWEc/n8iYy2/QKQXHwMBqxfiqDRdh6AzvL8UyUPENeMJwHolxfO+cznE5FdEaWgmXm0TFAR0aDW+F3f"
        "4Ge/9m7XW6VFMtdgZKdiGLQlRg0AwyloADakpOax5xMIKakB2NI4ZgRNaDI0qglwR1ICyVEHerP2MK1ePf+qrIe3b5fMSfPzZalx"
        "mRk5pJg7ZHmcq/O8eZhW98yvANPtoPbRw+Wkl5svBGsXf6Vt1tuxMZhAv9b4n87TS/4p03PwjpXDzKD29vudr39m8dd8PmcODGtL"
        "XDFgxCDrOjp0rHvm/Qe6vx5QUphRHCEXM0BktbFHHpj24vB9086KgqeYULEVCSaGJJXPe10vvnXw5Y6OIx7d5PsbqmdHR1ISbTcv"
        "/lvrE09+bv42OApwxNj0xTAQdICmWqQPXoKtIAoQAMsMV5BY+fiCb2BBPZDxAEljcyCeBTyNvnS+l+jIax0dSdn+MeZwQwCSySSA"
        "7Xh0UeOX4FM23zPkvX+8TxUMV4wBMcO4EuGLgzRbkOAxeEIhCEcPnbPpS0MsCwZMVLHsriTMuzehfbVVzqOLGr8E4LWyPBUBkEql"
        "BFG7+e0Pv1oXCvkfZ2bxymtH3Jd+fphCQQfWcsXhJcPAYkfiOzH/mMPAj149JA56BsEx1MBCEIYzHv7ui/PFN77ZRqGQ//Hf/vCr"
        "dUTtl1KplNi6dasdNQxumX+EmEGOkuuqG6I1ue4h84d9ZygUdOA6Ej5XVUjFdx1nfJHWccRfjFMJuY5EKOjgD/vOUK57yFQ3RGsc"
        "Jdcxg7bMP0KV5QHJDiYCN02LfRkBhw8e68GF3gwcJWEtg7lSwtX7uNLsEd9XOqe1DEdJXOjN4OCxHiDgcNO02JeJwEh28KgAcAqC"
        "iGzHt5PNiUR4JbIednWeFgXPQtyWJvUEZHYCKHgWuzpPC2Q9JBLhlR3fTjYTkeXU9Qv+lw/mdxAAzGyIJCPTo/Gh8/3mcFcvBfwK"
        "1t5Spwh2DMS3AIC1QMCvcLirl4bO95vI9Gh8ZkMkOVK+jwcgeZgByJaG2AaWAnveuUAXe4bhKAHm8bPlJyA4BvLfQnrGzHCUwMWe"
        "Yex55wKxFGhpiG0AIEvy3TgKcColiLbabalNC3xh/wOUzvGe/WcFE40rXbQAfASctBbfGfbgq3BlCUAexe984+yCEgAmwp79Z8W6"
        "dXPZF/Y/sC21qZVo63ucSgkaEQ3UCPdP2AosmVu3MTYzHug9el4fPt6n/D5Vcei7ESM5Bt4qGHCZsdEYL91dGn+lZi3D71M4fLyP"
        "ek9f1jWtDYElc+s2AnivLOcNTCBpAchZdZEkg7HzwHnRO+RByWIeSTQ+UgSEBBAWH90/jka+p2j8czIAJQm9Qx52HjgvGIxZdZFk"
        "sURP2utMoJj6kv3FC5vbQmH//TSU490HLwoxQvc9w1f70jwFvX+ZL0GAKjEuCNh98KJ4akOOQ2H//b94YXMbEe0ZmRqrEakv1yVC"
        "TwYaos6H+854x09dcYrev6iUs+MOQqrYnJ+yIZCAYQ2cG9CwlhHwKxw/dQUfdvXqlgcbnbpE6EkAu0emxqq4Q91uWlri0dm10SS0"
        "xZ7OkzI9XEBV2IU2jIAClje4cMTUXP2RWuBZ4JdpjawumsFQuoA9nSdly+IZmF0bTba0xL9H1D5QVhqxY8cqCQAvP7dpZaI+Otfr"
        "S9vOIz1COQIEwFjG9IiCFEDeMrwpTHnLkAKYHlEwtli4KUeg80iP8PrSNlEfnfvyc5tWAkBZbrF69ZsWACJh30YnEeJjxy7ZrjMD"
        "8LtF9XekwKyoKnboS7BNZQIYs6IKjhTFaOAqdJ0ZwLFjl6yTCHEk7NsIAGW5BRHZeDwenVEb+QIKmnbtOyvynoWgYkkf9hFqAwRj"
        "p/4RrqLGArUBQthHMKUd1bxnsWvfWYG8phm1kS9UV1dHiMhe7eT+d+qJR8LVofrspbQ99Ode8rkSRATNjJmRIpq4GgqnJgxEhDJr"
        "jhSYGVHQzCAi+FyJQ3/upWxP2oarQ/U/fu6xNWWFEQB4TmPib5y6KnS+fd6+f+IKCSJk8xrEjBo/YLSGMRZGWxhtwAyQmBpAkCAw"
        "A0abIn/GwmiNGn+xKZPNawgivH+in/a+fY6daVW4r6l6UzmaqzXLmqfVxUPrMJSD30eisT4M11XQllHlCsye5ocgwF8qUYmAQibP"
        "maxHriuBO6kRzMhnNYIBh92qIJX5A4DZYaAlpzBUsFCCEKvSCAWUwFAO0xNVT6xZ1jztf/ee6KY//uyZp9sWzvgvycwQhGymQHpE"
        "68u5QT8um87YU8d7xKE/fQirzR3RBrYMoST+6qEWzL631gbCwesyZ8/wR7tNkhAIugzLMETU+e65f1jx9z/aphIBsUKGXGAoZ2Eh"
        "A0F31Ml90aCIzapDpDaC//vlgTum+ivXL0bzwkbAWAHv+mNEvut3XAnMRoZ9MhEQKwBsU+mjpwjSYDirIQg37eAQAEuAiFbBnRZH"
        "8/wZ6D3RbQ7uPykDQR+stZj8hodANpPH4qVNpnn+DKnTOXjdV2AHhiB4lGKrdMwkFFBIHz1LH1WDA8Pwhr2Kuj7EgO4bBLmKha+a"
        "WpfdK06c6EF6MAvXdWDZTk66SIAggULBQ7Q6hNZl9wo2DN0/xIUPz5GQoqKjpdYCKDjXVINSgJQAydEJSkI4Et7pS2QzeYRrIrR6"
        "/WL4/A5y2QLYjKVvOAYyjFy2AJ/fwer1ixGuiRBnC+yd6SGhJCBlRfyTEoAU1zREeCwlXtHVcjYH79wlyOYG1DXV4q+/sgL7d3eh"
        "+3w/YM3EagEBEBKNDTEsfXgOovVRoKBRONNNPJwFORIVd1+vkVWN+ziYo1C4cBlEAm5TPaINcaz54oNIXxkGJsMXCIFwPAQIAVvw"
        "2DvVTYWLl0GOAm6hXaduJQaTFChc6IPO5OA01EBFggjXVE2aA7S5AvRgBvmzl4ChbNEkmXHHToiUi3AzkIYdSKMQDkK4atKcoC1o"
        "cDpT/DVBffoJOYJaXAmA0xloO0lnvMvp9wRvUKiJYu5qNJE0uQfwJ1i71ETzN7V7RnfgP0buAnAXgLsA3AXgLgBTGQBrP2mBa2Ki"
        "dblcEQG/NFOlwXk7u0k+t5ixiVODhdcvDxfyriRi/nQrAzPYlUSX04X82cH8bwDg/wGPNH29f8lYMwAAAABJRU5ErkJggg=="
    ),
    "\U0001f6ab": (  # 🚫
        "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"
    ),
    "\U0001f4e6": (  # 📦
        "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"
    ),
    "\U0001f441": (  # 👁
        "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"
    ),
    "\U0000274c": (  # ❌
        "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"
        "QmCC"
    ),
    "\U0001f513": (  # 🔓
        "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"
    ),
    "\U00002139": (  # ℹ
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAEuklEQVR42u2bXYhUZRjHf897ZnbdbXdddVMiWiQkSivSWG/6UlDC"
        "qC6KvCmKCrupiyDoOi9CurIgbwJvAiEUSoQCJbEwXO0iQi0LKjVJhXR1v2Z39pz3/Xcx5+hhsd26mNmd2fPczMyZw3nn+Z3n633m"
        "OVDIwhaby8Ul3VjfzLQgAEhygAN8XmlJESAzCy1rbqmS+c9LJPXmj08/p2UsQFJkZl7S3cDLIbBFYlXN/LkMHHOO3WZ2PHONuXKL"
        "ut15Sa9Juq6ZZWcWH/IxohWU35ZTMh6teH/8TDUcPV0NF68mXlIsyafff5ICcE3tAjmz3wwcCgHvHPbp4Qn38YEKl64FJFjcabzw"
        "2CLeeb5T3R0uBtqA7Wb2XnaNZgXg0jWOAw8DYcfe8eiDveMs6zbK5dryPsCV4cDmtW3sebdX5RIBmAJWmdlFSVaveODqqXya0h4C"
        "1gH6/tc42nWgwh1LHeWSEQKEAM7gzj7H4R+n2H1wwgABHd77renl6pYZ6ulj2bWfSN+HvUcniYMwg6A8LEg8dHU49n03wVRCmgWi"
        "jdkpzQgAgBBCb/b+8lCgFBnSrSwGSg6uj4nKZMiOLW56AGkMUJrvZz/Tbp5nVv86pe4AnHPnM9XuvavEVCzcLVZ1BtVY9PdFLL7N"
        "CZBzXKh3sK4ngKymPwJMAvbixkXq63FUqlCOanfaDKL0V1Rj8caWjpwt8FXTAjCzkObw34GDgFu5IvI7Xu0mBDE0JhJfC35jE+LK"
        "SOCtZzrZMtAe0t91CTiQVoNNXQcIWAWcAJYAycmzSemj/eOcOpfgA/Qvj3j9yQ6eXt8eEh9UilwEbDWzffUuhBq1/UXSgKShtNRN"
        "JMXD4z4ZGvVJWgbHuVJ521zsDOu+H6hWtU7S4AwboXOStjZS+bnYDpeAR4ENIYTVOCcCfznHIHDIzIYbafalBhpCSINjIulEmiJH"
        "01D8BzBoZsP1LnzmOg70SPrQe/093fYTr0TS55LuaTX/t/R1qaQTeZ1zwS/JHb8qaSAPrpn7AVlB0wV8DQwA8dhEKO05MmmDZ2Ji"
        "D/f1R7y0sUMrV0Q+dctrwAbgVM1r6tcobVRDZCfwNhCfPp+U39w1wk/nE9rLtWK/moi+Hsf7r3Tz3CPtSQrhB2B9vTvFVs+7b2aS"
        "tBw4A/SOVII9u/26/XLB09dj+FCLdpGDShVCEF9uX8L9K0s+7QFsMrPD9cwKjegHPA4sBfTZt1U7fS6hr8eYSmqdoBAgTqCzDaYS"
        "2Ll/PMsCCoHnmnkzZGk/4IFMoWM/T9Fert356ZIE6GgzTp5NGKmELHasmbaxasp+QJTBiP3sCV4i3zDxzdwPUFrs/JZZxJr+Et5r"
        "9sZIAyvVRljADQC9Xbduh82lNAJAW97P55s0AoDmxX/xcwhgXksBoABQACgAFAAKAAWAAkABoABQACgAFABowYn0+QAguTk0sTAB"
        "LEtflfiFBSBri6/NAJw8G1MqzdwXtH/pJrXEmFw1ntkNsgHKHKBSS43Jre7/D2Nyt0f0dhVjcsWYHMWYXDEm13pjcpLW+mJMTgZs"
        "Ap4KITyIc3LwJ/AN8IWZjTa92c/mDv/n2cJWfHLU0ihvuVSZpT3fMs8KFtIk8g//daOka6cU3wAAAABJRU5ErkJggg=="
    ),
    "\U0001f6d2": (  # 🛒
        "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"
    ),
    "\U0001f4b0": (  # 💰
        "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"
        "AAAASUVORK5CYII="
    ),
    "\U0001f512": (  # 🔒
        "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"
        "YII="
    ),
    "\U0000267b": (  # ♻
        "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"
    ),
    "\U0001f4c5": (  # 📅
        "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"
        "3qDCF0XoVk0AAAAASUVORK5CYII="
    ),
    "\U0001f4ca": (  # 📊
        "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"
    ),
    "\U0001f4c9": (  # 📉
        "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"
    ),
    "\U000025c0": (  # ◀
        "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"
    ),
    "\U000025b6": (  # ▶
        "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"
    ),
    "\U000026aa": (  # ⚪
        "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"
    ),
    "\U0001f3a8": (  # 🎨
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAZ40lEQVR42u17aXRcV5Xut8+5U00qqUqzbNmyndiR43iME0hCBtIk"
        "QCaalCEdYMFjWozdgbCgge6y0tBMnQBNw2PoAN0JD1pq3JCRDJA480Swk9iOZSe2Y80uSTVX3br3nP1+VEm2EtmRtBLWW+tx1ir9"
        "KNU99+zv7OHb++wD/GX8/z1ovg8kk0mxdStA1KOnvnvXpuWLL3lDxxvOPaVp3VC6uNIyZFfQlvGmiNNim9IWgjCZK09kit54zvVH"
        "QrbR3xCy+v/jgX07Hn8u/cRvdx5KT83FnBR9fbtpy5Y+9f8UAMkkxNbVCaLawi7f1L74M5esuawhbL29PRbYzEzxxnoHYIZSDKUZ"
        "FV+DmcEATEkwhICUBCEFtK8xlikrKejIwHjhYcV853fu3HnXL7YPDlSBYELfFkGvMxBzAqC3NyGnduRHnzhzzVnLmj7dFA38dVOd"
        "EyNJcF0fvmIoZh8MApgYIEFER3cWNSjAYGIiwJQkpSRYtgHtaUzk3PHhTPnug6nsjZd97f7fTwHRt2WL2NL3+gBxQgAYIHCSiHr0"
        "169es+jtG7r+oa3euTpeHwi5ro+Kp5WuTiJAIJrnmxnEYIDBWhLYlMKwLQOZvIuJgvvQMwfGb7jiXx74nyoQCbl1ax/39ED/WQBI"
        "JiGmXva7L1344bVLG65rjQVbS2UPFY8VEQsiovm/kgEWYAVAuzWYDYAkIJkZ0JJIhAMmuZ7C/tHsvY/uH/vqh7//+P0AwL0JSVv6"
        "dPXB1wmA3kRC1lTO+uM3LvnB6iX1HxQAimVfEZEgAs14/bxgEIBUMBd5ELFOkAFwPgM/VYAak2ANwGCGhhYEhIOmTOddPjxZuvFn"
        "9+7Z+u3b9w0yM4GoqkSvNQCchKAe6OS717e/56wlv1rRHj0nX/SU0poEkQADEASY8uhDng9oxomNgEHCgJdLw94gEdx8LYCza8//"
        "GijeDP9IEO5zCmpSgkwGGNAMJQVEOGTTSKowtGsw/aULe+75+ct900KHmCl8UlAP9BffsbHtPWd13rGiPXpONl/xtWYpiAQ0A5YE"
        "tAIOjkLtHwXvHwJcDThGFc7j7QkR2Gd43A97+RlV4bUClx8A8ncAyoLRwgieTTCaNdivOReC1AzKZMsqHrHbz17Z8rNnrr+s9+pz"
        "Otu2bOlT3JuQrwkAzKC+1bupCQi/55z2X61or1+bybs+EQyqCUaOAYxkgSdLMJouR2jth2AsuhLivjzo8RTgMWCJWUEgkvDdIthw"
        "IW2z9tJBUPHbAHJVH1BhkAkENgMiJAHFAFVxFYJkqeLriq/VmmWxxDffu/nB/77mTefTURBoIQBMo7d1dUKeuqVP3X3dRddvOLk5"
        "kStUPCIyp9GxDbgHMhAP5xC49muwL74M8uTVkIuWQt2yDdg1Ah4uA3UW0GACauaSiARYlVA6MojQSQQRXgIu7wKpZwEKANDV32uA"
        "HAZIwh8hkNDTE9WcriiXlYqF7XhLQ+C9F61pyyz/1G2PMjMBPWL79vn5BTHl9GhLn+q79vy3rFka+2ShUFHMMI7+iqDLGqnePZAr"
        "18Ncsx7wPFS23YTyey8Fj40CdQ7EeBninmHgSAUwZroo1hrSDkG7GhN/2AUUvg3yfg2wg2pIqA1dFR52GqyLx+7R0eUIyHzZ00Hb"
        "oPNObfvOY19963eJSPT0QCeTM816LgBQordXn7loUWBdZ/RfIo4JX2uqOlmAmSEtidzBHFTOh8UVAIAaOIDKDd8Elz3AsgClq+pf"
        "9sDPTFYd5YzN0CBhIti8DLnnDyN1636wNoCAWQWLqn4CAQPwBTJPHYL2fRwv0goi4fkapYpSZ6xs/vSTX3/bLxLnNoWrICTnDIK8"
        "L3mu0XX+B/QPPnb65euWxT7lVrQCQdIxYVvaEtkXMpjcm0e8NA7yXFQeuAc4eAhwHEDrY1SdkMu5QFcYRsAApjWYANYwnCgYHvIv"
        "7kf50CSkZYKkBEkCfIY3kkfqnmdRPpRFqHk5wHQ8NgEiIs0gz1eqqy162mntjZsOHslu+8kvb6skk5iTORAzExFhz/Vve3hVZ+OZ"
        "2aKniY7qHTND2gby+9LY9x/70Bi10G5omLYJbdkA84xFGZLw4kgeDVctR7SrDsr1Z4ZHqppGcXIPimMvgn2GUReEjNiAAipHsmAo"
        "1HVugBNeDNbeDGfCAAgEkwQAgoKGzxpg9qNhy9h7OH3XDfc++dc/unWohCo9PSEIgoj46+9YcUY8Gjyj6PqvCI1EBF1RCHVFUL8i"
        "gtEjJeyvSKSUgATPkM0UhHTZR7rgQQqAZ3s3MwBGKH4q6pe+EYGmTrAv4B0pwJsswKprREPX2XBCswtvkQCxwog/iWF/HHkvh6Am"
        "mCSMTL7ir+yMXfTRc9bfXDWdJL1adDAAoHtpw6XxqCMKJeUTHeP8ZuobOq5YCr+0H7mDeZRLBtw6G81hC7IG80TZw4HhAoKLQgi0"
        "BqEr+rjkiLUH04nDDMTByoPyCyAhIY1IDafZhR+rlHB/jNG+/CIEzQjykwdRGnoa68o2WpVt5PKuv3554zsevO6t3yfq+XiNOqsT"
        "hUHxd3+19IaO1qaWcsXHrPy+Fp6MoIHoKfVASaE4WEC25CHt+shXFFKFCsbSLoiAznd2wW4KQHsax08XapOyBkhCGgGQsGoRQb9C"
        "eIMEMr6LH6oU3nrxN7F56aVY3LgO9U3d+M3obXhSTMAggcWeQa5ivawlvHnzSfHsyr+9/RHuTcievt2zmoI4I4aV4YC1wvfViVk9"
        "AdrTkAET7e/swpJ3L0ekPQSvrJCeKCM/6UIKQueVXQivqIMqa5CgOTDxarRg9mvCv1JrGYBDEtvzY5BtS7EqtgbMPrbvvxk3PvgJ"
        "cDkLISTuDGTwuF0gU0G4vlZnr2r+Ru+n3/RXtKVP9fZiVsZoXNjtrLMsM+Dr4/nbl9FZxYACGk5rRN2KeuQPZFE8XACYEVlZj9Cy"
        "CHRZzUH4+WTmDAJjghmZ4gh8LmEkfRC3Pvs9mNKGISwQGA4J3C2z6NAmdfoOhWzTPOOUpp/+/btP3ZRIPDuWTJJ4eTptrGyxV8dD"
        "JjHgT/mEuazTL/kgg1DX3YDomnh1mZ6GLmuACK/1UNA42Y7idwMH8P17PwZhERwzCAEDDF0zE0JGaNxXmsSH6tpFruyrzpbIondt"
        "XPo9ItrCvQnRg76ZJpAqquUMBvP8uDSJajjTroJf8OAXPGhPL5CRvxpbI5S0xhmBOrzBaMDtTz+KHXufAfsEEjwdXIgIylUY9yqo"
        "gCEFyVzeVas6oonffv6C91RNYWbyJJipuRrKeWFLJwKJ6uf1EH5m/Ac+Vr8Y74suQW5SYd/BSZSLHqQgmIaAV1EYSxVhCQFZWwwz"
        "kxTEG7savnXN29d2JHZ187F0WRjEkYrnY67FHa6S2ukPv45SM/P0B8xQYAgAV0da8KXmLkSUxO4DkzhwKIOXDmew68UJeEWF84Ox"
        "6cyciES+7OuO5kjrVWd3fJl6evTW1Qk6Ns2pK5ZKmIvhahAEGGHpIyorqJMeAkKBa2C81sJLKWFaFizLgmmaEERgZmSUj24zhH9s"
        "7MJZgShQUNAZH0vg4OOxDpxqh1BmPb3NgkgUixW9vLXuA//5ybPW0pY+1ZuomoJRdP3hSrm0UgjiE7liDUJI+MhpA4+lYxjXERis"
        "0GVOYE04BwKjwBbEa1GqY4aUBmczGTWeGhMAOBAMIRaPS8dx4Ps+ilqhWVq4pr4Tk9qHBlBHBiwiuDxzO4hAns86FrHt9cti1wG4"
        "ItHdzQAg39wl37OksW5ZvLWNmfWshqxBCAsP9+c68NGRS3Gw9S3o2nAh1JKzca9/GvoGo2gzClhipOHPLxudVXhhGBgZGqA9f3pK"
        "DAyNUDqVEpkjI+LQ4UEGwA2xBiIi+FpD1ThCgAQ0GN7xjJIglNI6aBsnr2qtv2vd9TcNrO5NSHnFKdY58aCxMdbarqUUYjbhg1Lh"
        "6XQEb3/mApyxvhs3X3US1rZHcFpbCK4W+OZOA79zT4VkhTOdl1CBsXCDIGLWih577Cl1aCz/7/vT1r9WWGz3NDQr7+TskRHKZAu6"
        "paWZpJS1NR7ljifinUpB14ctKQ0Kt97V/9+9vQkyIrbVP5nJwS0VYNVFobWa4RCZAVMwbj7cjpxn4/LuemgYmMy7+Oo9B3DLnkk0"
        "mRqKBb6WPh82+fhw3RPIsAO5AHMQUrBbLNFAjj75qbvKPwTKU//6bs+FkbevjJn/lho+vHQHgTdu2kg8j/hNxKLsKm6OBC7/QmL9"
        "CqKe/bI+aDitQX11LBoxGhqbWCs1Ix2gWi7/7wfb0V+MYu1JTTh3eQN+8shhfPvBQUQdc9o5mqTxWGUpznIOocPIwpsORnM/MZAE"
        "4frs54PNH/zIef2VN66E3BiGuP/9wHk/q/QHpL5zady5wsun60wnyPHGOCml5hTFiIiUZtUQDdj1Jo385Pf7HxITBedJEMbGUyko"
        "/5UTaSaYQqM95AHFEv7rycP48h0v4Fc7UmgKW9NVHw2CCYWssnBzfgMsUvMOkQSQ0qyjYcfQpdyl5/fAP7ktyT3b4VMP9FMfgXnT"
        "M5X+HcP+p5kEDb30EiqVCuZ3PsMCSnEsYicACHHL3vFctiIeK2UnkctltZCyGndnFA0Yb4xlwNrD8OgEbnr6CI4UPEgiaJ7pLyxS"
        "2FWOY9QLwiQ9byPQzDAk8bol8WsABM7bulVxrcS16cfwOQnxrYfyt6RK2FkuZEWxVNRyljWfSA8qnqZIwFr9uctO3SAAkMvi1nzJ"
        "xejwEMTL0BTEyHsGLm0Zw7qmHFIDk0B+EpZlTlOHKbKiATgm8Pyoj4GCAVto8DwJpiASuZLHS5rDa3Z+65IfEhFTT4/+0Uc2mgwA"
        "u0GcBHI+npDVyK3nS1w9n1V92LI+eMGKCwUA/vXz/h0ZF5OpkRHpVlx9LAgEwGdCxPRxw5q9CEgfh18cwsTgAHzPAwmCYRowjCpR"
        "SY+lkBsdgW2ImnYswBESiWzRU6ctjb3v2esv+/myhoboR3/8R48Apj4o6oHWbnlpKFIH27aF1npeZqDBsAyJbNk7U3IS4kO/8fJv"
        "XhE8uU64661AUDXEG8WxjkUQUFYSq8J5dIbLuGukCenxMoq5SXjFIsq5Aoq5HLKjIxgfzGFdPI1rVhxCRQsIWmg0hKj4Wi1uDK2/"
        "8uzFV1yxeVFlw6LYoTufGXK/ckHgkvXLm67tXrtWBIPBeQPAYDIE0WTe1ZRIQPb1QX/unOj6DS36kXh91Dz97LNIilcuXTGh3vSw"
        "fTyGzz93Ch5PRapJNOka8ZZYVFfGL07fgTfGMij4ElWCufChmXXEMYXSjPGcOz6SLu6Lmnp9a2PUViSZtaYFzMkBy6ADo7lDcvdu"
        "cDIJ8c//6Q5dsCywJizKp5pOSMcb4+Ll4UUQUFISK0IlXLV4GKvqigjZCrGgj+76It7ZOYrvrn0ep9XlUVAL3/1j8wECyPW1Vpo5"
        "7BihRfHQokAgYHiageMw17kkdKYUNFlwMzMKIPsy+EbMwTsO7t8nW1pb2LIserl3lcTTO/u+xQN4X+cAsp4BSzAc6aPsG7PvPIlZ"
        "q8MniNkwjOrylFJCa41yRXHZU0zVkL7w/JsBKQUy+XJGAsD27eDeBORn73SH3tQVWNRguJsqCrqtrVXMRjJqpX2UlERZSVTPNAhF"
        "ZUyfnh9bzBJgQLmA8gDtAdqvAiLkcYotAp7n6fFUSheLRQghYTtO1SyrYWVhvRnT2JMO2IL2vDD04LQG7Oqratwl6yrXbXHMS/nw"
        "oZbW9jYdj8eFP8sRFdW0AcfwcGMWezfYQxk2jIYlQCBcrQK7JVB+CChnACMACHH0gIUIyvexe8dTYnzsCEgaMCwb4Wi9WtTZKZqb"
        "m6uJkO9Pa8q87F9r2LaD4eFReu65vdunt2A7wKt3Q/7zH/zMujYn3RrSl6czWd3WsUgIKRZUzpTs4wV7NbzVVyG8MQEsvwBYcjZU"
        "x5ng1rWAkKDcEKAq09oghEDFdfHon57/w2iBdxpEXr5UiclKzhgcGKR0OuM7wSCFQiESQkDXjuVeDYgpUzYtS3ulnPj9g08NfWZb"
        "6pMzdLBvN9CbgPzE7e6Oc7qcdREqnVJylWprbxNz5dtTam/CxwvmKRhpuwgr16xHOOjAMQm2IVApl8FOA3THJlBTN8TY80AlC5AE"
        "M7NlWbS3GPubj9y0+/pte9wfdzY4d4IoawjRLSr54MDAAGWyOeU4DoXCVSD4GCFn8ydSSkjD5MzEhH7uT3+UT+1Pffbul/TDrzDC"
        "7t2g7YA2SDywNG68yytM1lvBkI7FYnNMOggCGr4I4FlzExZ3rcCi1iYIIeH5CoV8obprWoF8FxzpANe1QAw8PuUbdThgCENXlv/g"
        "7v6bmRN424f+NPC7fe7dzXXmNkMKaRCvoXLWemlgiHKZrC+EJMe2yTRNGKZZFfaYj2bmfL6gDuzbK198fpd4bjD/vb//g/vVZHIW"
        "L7QdVYf4lQf87NpWe1djkN6bGU/paKyRQqEgvRrpYBAEKxSNKA7KFWhsaka8sRGCCOVyERW3lrwQVR2hKgLRTojCKDC+DzBsUfGV"
        "boo6y85b0zq0/Pxbn7zjUxfbly/Zjy/cXUn9bp97x+IGebstjYgk7tblrDE6NEjDw6PITKZ1NpvR2WxWZyYn9OTEJIYGBzFw8AAN"
        "vtgvXhwYLe4a87/4hXuL/8BJiPN7wLO64b4qNzB6fu7uO32RU2py9FvGxlKqpa2dLMt8FRAIgjQUGRg2lsIXFpoa49Ca4VW84xUB"
        "IMgEBp+oHsYyw5CCYyH7zY1B67733/jQwc//7Ubjx7cNMych3nqzN3xbv7vNDhi/iVhGUTG3kao0ZNKTlBtPifzEmEiNjYrR4VEa"
        "P5Ki0cn8xHBe/58Hh/lj332kuI0ZROdX9+u4DUZTofEjt7gPbeywO+JW5fRUKq3aO9qFNAwcD4RqNVbAYhfj1mIccU3UhQOwHQf+"
        "bNXnWr2BiSEP3lc9/CYiT2muC5rWSR31F9c74v53f2PH4FM/2mh2XDusk4C4Pwm68pfe6J395buPsPtTk6zfjhbpWcOQO8O2sedI"
        "kf6wP83bXsiKb4+5kS/+4z3jv3pmyBvpTUCeuuXo6dCrGjQnQdQD+aPL629pC/oXR5va/A2bNhkgOi4IDILBHkatpfij8yaEbYG1"
        "a9chHInA9z3M8FXMEIYFNzMG44GvwObydB1BsdbRgC1G0qXxh55P/a8tN9x3y9Futh6dBMTWBIj68KqtcpyA3NoH7sHMozGaA2ki"
        "AnhjG4KfOLP+3uaAekNdY7u/ftOGOYGwN7gZ/cZqRCyN5StOQmtLc7VhqobClD/Y+8zT6HrhRgSEB31MCq2YdcgyRL7s6T2D2a+c"
        "9eU7vwagzMmkgZ4eRbVDoa1JEO6HOA9A/0rQyXvB9wPY3Qzu7YM+XlPlnOJaEhA9gL5oVbDtb1Zbd8Qsf120ucNfv3GDAUHQ6kQ+"
        "gdEfOB0HzJUgVmiqr0NTSwuidREQESpuGQeGxoHhndhcvBeK5KwJkSGECDkG+oezj92xY/Az1/z0yUen2vd7enr0694uX8saVaI7"
        "2HrpKdadMVutc+qb/A2nbzRsy4Z/goYmCR9D1nK8aK1BGnUAa5iGhBACrqdgcgWbyg8g7g/DJwOzdbUwg4mgIkHTmMy75ZeOFK9f"
        "97lbvwqgNGUSr/uFid4E5JY+qKs3Btsu6rJuaTD9TWa4wV+3cYNRF43CO059jkEw2YUrQjhiLsak0YwyBcAMOChjcaUf9d7YcYWf"
        "mZKztqQUQcfAodHczvt2jbz/Az94ZEet14kX3Cg5l1ELj+J7v/RyL5XLvatigQ1BlE8aGBz2A4Eg1Tc0kK6Vx+hlVSVFBiR81Ptj"
        "aPIG0OYdRLt3AK2Vg7C5CDUH4aeamrRmdj2lWuLB9tY658rOtsC2My/76EQymRTbt2/n1w2AqfCYBMQvJ1G+da/7X2d02m1xW28a"
        "GhyiSsXT8ViMDNN8BUef+qvIOCY1JmiSYIg5CX9sXY8Iouz6XmNDIBIk0fi/79m37f5PNIvjtcK8ZneGXh4dAODrb4n83bJ6+TVb"
        "+I4daVCrurtFc0szaa2hlFpQ1jbHUzQVDhhiIJV/dsnH/2cDjjbo8oK6xed94aPKE8QX7s5957HD6s3jFWOXX8jKp594jHY+/SdV"
        "yOfZtCxMla3nXrqeW7WoSiIlHTr0kn5N2uUXsg7qge5NQN7waO6R7zycPuNQFv/ka+RTQ4fkow89hOd2PqNyuRwbhgHTNEG1I+6F"
        "AHLsc4YhYVomv/TCC7x/b38KqK5jvmVo+VrsRt9ucCIBed8TcO/od+9rdozbIkGjiVh3V3LjYvDwEGXSGZ+EgGlacByHhBAQtbPY"
        "uQAxldIahgESgnOZnO7ftUvs37dP7Bj2rn34sL8nsRqibzf+PD7gePMlz4Xs2Q4fAJLnR964uF5+Nij54jpLB31NsENh1Nc3+PHm"
        "ZhGpi5DjOLBsm8RUT+vLwaj6DvY8D+VSSWfSaR4bHjYKkymkiy4OZrnn83cVepJJ0EIuVL0u/S3JJMRWAFRb0Ec3B9ee0mi+qyGI"
        "K03WJ9U71bsQLEwEQyFYTgC2YyvLcthx7GrDFhGDFcplV1bKJXLLJXjFPErlMiZLuugquX0gh+/03Je9uxZ1+c9yc3Q+I5GA7O2u"
        "+onaV+Znzwmds6ROnkXAuY0hWu15qp7ATtgiWMbRniOqXR3IuRoVX7uGoNRYSTwesOXvHx70Hrj5qcJzx95x+rNdnV2oRqzeDdry"
        "sqztwmWIRsOBVati5tKT4nJxLEjB8YKOFCpc1x6Vg25F+/sn1OCeFO/3vMDOvt1H8sde7uqbZc6/jL+M+Y3/C3zAqHDtDilIAAAA"
        "AElFTkSuQmCC"
    ),
    "\U0001f6e0": (  # 🛠
        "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"
    ),
    "\U0001f3ea": (  # 🏪
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAM9UlEQVR42u2bfZBddXnHP8/v9zvn3Hv3jWzeE9KQEEAsGigtTIEM"
        "RKqj2EKlBCqNndYOLVinUPsidKbG0IKtzNABLQ6OIn8IrcQKVAVtBwWHJuHFUYK2iRRImJCNLNlk976fl9/TP87dvbvsbrKbJZuF"
        "+pu5c2fOuefl+f6et+/zPFdUERHk6Y+848udoX1f6rUOWKaxBFBVv7AYLC8GNkq9qgiSnxQQA6qgfsx1qqg10Ex9suP12r+874H/"
        "vW7TJpqf3owKKLOwBGBZF/Of2fjuFxd3BD21xGNkjGi5ACJvuFTBa/7dkjXxPj80crmgSQxpDMYiYWHcC3hFOwIj+6tx9o1dB874"
        "yyf6duomjGzGzwYArvUSJvXU66l2NzP1gBkWUoxB0yYaN8aAIMYiUQkdAQHM8K7nP0CTJm7hCszCFWitTPrqrlwT3rADiVe8J14Y"
        "hMIsLzdqR42RXGHb6mvQehk7bzHB6efjlp8CxuIrg6S7tpG8+CNMVJpArwykTWzvUrqu/xKmdzmkMZV7/ormD7+LFDvA+7FqKEjM"
        "7C83uXEYtFkl+vXfpnTp9Zj5y8caQPYxmt/9MtVvfQ4JCm+wbwVVOq7eNCI8LkRKPeP8wPFeZuKjFq0NUlh3JZ1/+Nlc+CyFLAGf"
        "gc8QG1C45FrCte9B62UwdtS1Q0TnXU7wzgvy3xubq75PmWtrPAAiaFzHrVpL6UN/0X5x68AGuTDG5sdUCX/l/WO1Jq5jl6yieNmf"
        "59eKyZVcZMRZznkASJoEJ5/VVlnjIEtIfvIEWjnYtlwR7KKVSEdPriEi4D2lK27EdPW2AJh7Qh8eAPVIsYvGf32dxuP35U5v6HXK"
        "d32Modt/n/q3/3kkiINC0siFtw6tDhKdeynh2otbqj+3hZ/YCWoez8g81a/9PenuHfjX95K88CwYh3T2jgAFjnTPT9FGBSl0YuYv"
        "o3TZDaNyAxkX9ua+BgzvrrFIWKS59UGSl3cgYQG77GSi8y/Pz1uHxnWa2x5CggiNG5R+688wvUvzBMmY3GTi2ihNEDBmTpmFmfxU"
        "Hsqk1I24ALyn8yO3YE5YAlkGYoif+Tbp3v9Bs5To3euJzv+dPFIYQ/Lc96g/di8Sltpa4FO0XsnD4hxxiOaIv1BFG1VKV3wSd8qv"
        "tezd4isHqX/ni/lNehZRuvJvRjQHn9Hc/iC2e1G+2y353clnEZx6DqZ3We4j5qQPGAOPQWtlir/xBxTWb8xfusULal//R7L+VxAR"
        "Sh+8DrPgxFEx39Ox8Wak2DNyH4Bo3VVE664i3v4Q5XtvRKKO454YucMK36gSrDm7nQ+ogrU0tz9M/NQ3kbCIXbCC8NxLc81AIctD"
        "n3TMG+8As6SdE8hcNgERyFKk0EnHhz8FQZTvrnWkLz9H5St/jW9W8Yd+DsYgUamdKFnXzgrfKOTw+WF6PGdNQAzaGKL4gWuxK05v"
        "qzaQvfJTovM+lKfH3pO+8CzlL/wp7qR3IUFxhD5rvYLpmkd04dUjCVHy/OMk//0k6Z7n8+QKnYMASK6q0jmP6Pwr2tlcazejC6/O"
        "hWqtdM/zDN66gfiZR9Dh+oHJAYh+9ZKxALz8HLV//xwybxEShHNCC9xENRJNE9yS1dgFJ7adlI7y2t6jPs1V2ftWKtyBGNsGICwi"
        "xa4WefJ5bSEqIt3zkSDKQ+mcNQHVtl1PwhaFoHWHoMUStZ0eq2mzx2HyBJAm+bE5lB26CYUPItJXf0b13k9Coau1+zI+W7QW/9or"
        "I1ygnfAoEhZIdz9P+fN/MqJZ2b4XkLA4NwFQRMdEgTShsfXBKcSRVq1vjFC5I/T1CvFz32sfDguIDcYB0GIOetwA8IpxhhDwxpCp"
        "gooxlLpH3lHQySu1kyQzYg109IxAgvd41AjSElrVCJkBo6qu1tDZrwkqyLIq5YON9KXFpeDsxGOsgPiU4bqsihEVI5PmLodNavyI"
        "xYhRxGcjxWYVIxniis7gkWe/sav+SqtMP2vaIAoiukkuOe/uFX+0ovODgfGu4XoWDPSc9LfeZ1kYRJb64PZFh178qrc2NGPCwdSW"
        "IgbN0nph/ppy9y9dn2RJEgVhINWBR+cP7X604m32WFx/6J6HP7r/7C9+y/7w1M5jC0D/IuXKLRmTUbI1aHTOR29o+MzHhVIxbJST"
        "O/71q/90w0yfe/nFd63uXP3Si3HcrBdLpWJtyN/wtftuu+N4O8HQfv6C97Cis6tQzywZ1Cu/ubhvby9evQ2DkMGl1bWF+977uyFi"
        "s6PQAFQNIn7Hge+cdtKBeaRZ4sKgwusrKus67nvvzy1iq1ZjzDFWfSNKZIQ9lUr28ScfAxIxd1zwx6zuupugVbkVUFW02Wx3hqzD"
        "BG7Gz1fv0Thu39c5jHOzt906iuLvGPgHvXH7Tc44d64JnGcoiRFxbZYUueEApYl6bfgZ81ZBRYjsmPviZ5cPq6Z0B6EvhiemgEur"
        "h4RmakiyADNpU9RMqXhydGzUzCoAHqFpDXElBnCfWPVhVp52CvVyBRHD232peopdneyJX5Db+THuqoXrOGf5ORw6dChvCh7nOoUc"
        "cwCU7p4TeHb/09wOuLovU/EHqeoggpB5wR+nfoYqZCrHtE6gqjQTGEiqeRjcdTAywUCJylCKIvRGGZHxs56YqwrOKvOiDDmGeqAK"
        "RWuJbP4Mt/lHK8vutRJaC1AxlKzHGZ11wqYIRpSSO8YPVo/tCKm9tCAHIJ1/0n71qPeBR7AHM3vcClUKYydMjk0UQFLUV4sK4Cqv"
        "/sCYngWi9WpL8XRGDkxbuzkdZ6dTcIJvCj8SQRUlLpGVfxICuNrW27/J6R/4OMWORaRZu5EhM8k4p7CTw9UjYeqpgI5C+SiEx3sP"
        "qZOoE23s/1nOBbY+/OPOzsUX1kuLT7vz2ss+23tC96mNet23GvvTzmqawC0DIXsSwQrjJp1aE2WsjgKuWxDxdC3lgYMNzCQcWFpm"
        "cfP8mDWB0tDpN5299xpGBRk48PrQ333p3z4xpFFf77P/+YO+nAypVP5DdgI7f+/ua28qljqoVio63TDoW8zqUCbctq8IsZlw1k0A"
        "9cri7gLrTiwwOKiwbxA9DAAoXHRijXMKnooyunY1VQAolYr07U/0QPrko5sfeWZ/X5sNim76/vfd5rv69UA1dp0SUmmk7G7E1FPF"
        "HKFWJUCmSm/gWFkIGPSgcQKxmdyMvJI0LZV6RLMZQ5wcPvFQKDdThvC8liq7Ko0pW6gCq4sBS0zIoXrKdre0hw0P9G9gC1u2bMkc"
        "wKcvushvXi/e3rZbrRGMQDn1DCUZdgoApKp0OoszglHafYTJPRoiQj6WNrVWmRHBGkFEqXudMgCe/FnOCFaEUDVjy5XZOzdtMoft"
        "DVoBJzIlAJjlZreRN+957nCqM/ozFZr9Vlzu2KU0Oo3z+jYDQByIPYwP0FGPFpBgCuyr+VYBQCEbbM0JTPKTzIPvBoqgMWQHjhgF"
        "8gF2M7sATNXBjaTQIqANOHgr1F5CTTROvVUMpGWE94P5FDSfh/6bUBNMaAqKgI9h6S0ga4Aa0xm5lKMFwLeGPY5kocN5gI56ZZOd"
        "AMkynA3wb6CVRgxJ2o34jvbBdCFOiugEE/IGIfEJaD5PoK2wO50wqEcDQIfL1c0ylTzAEIhB8YgWOWH/zcw76Cg4HccJjEA1FpbY"
        "BKwS1c6m95V7CJ2ZkIKLQCMF965DeGkSYFgYBtNyx6GZnEq5yZKOU0rR1H2z5g/KWrPBaWdIkgVY68cDYCCNhbgjLw770JF0G8Tq"
        "pAAkmQEjqEJohV/ujKZl55n3eNUJ3Yw73M6aafBg32qhIsrQyYNUmoaagJfxhMlnSn93AdKQuKtJ+YwhBGGi1qhp/TElK2RI62b+"
        "KNsB03aCRx2ddZSb0skiobS/VcbMEzKnBiXf5usXAPwCgP/nywE8/vjjRlXZu3ev5t0hOeqiqCCIKgadEF0zMpGkI+O3pj1hOP6v"
        "C7RHiob/zibTLgfK8EeDIJANGzaMpDcOkPXr16cAO3fuDIIgIEmSo+Z/KYbYduAzMy4EjhqYIbYBJhC8C/BmcjKUqoIz4GvESUqi"
        "01dbVSVJEtI0dX19ffG2bduyFgg5mBs3blx75pln3rp48eKLRSRUncGwksAO08Mh4/Lq0CRp9pLQ8I6C49XY80IznVQoD3RoxlnZ"
        "IBY96kgpIqqq2tfXt3Xv3r2fufPOOx8BkDVr1kTXXHPNU6tWrVo7MDCgqioyw8ZgAX/EXcpUaSo4gfAIz1OggaAzrAOpqvb09Eh/"
        "f3/1/vvvP+Opp57a7YrF4vKurq6V5XI5ExFjrZ1xKaSpR+4uibSyQqCmUyuDzdRje++pVquZiNilS5euBHa7YRsREdsC6U1pccs0"
        "8lMzDb4x0xUEgU2SJB0YGBgAMPV6vRzH8UGT/6vjrVzeO6L6G2OkXC5X+/v7n9i3b98egP8DbnkAqXCnfLUAAAAASUVORK5CYII="
    ),
    "\U0001f4cb": (  # 📋
        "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"
        "ckEAAAAASUVORK5CYII="
    ),
    "\U0001f504": (  # 🔄
        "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"
        "JNVNSr52bAAAAABJRU5ErkJggg=="
    ),
    "\U0001f4b3": (  # 💳
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAE7UlEQVR42u2aXWwUVRTHf+fOzG7bLbYJiAiNaAIJLAYUbTESqATa"
        "Agp+ReNDgScTfTBIokZCUxUCsaHBEPyIbzwUJSgQEpD6AS0JMQWCYKMElQQQk5a6DdWy2213514fZuluP6gaKomd+Sc3O9nM7Nzz"
        "3/M/59xzLwQIECBAgAABAgQI4EsIwP6NzkNzZrB16p3qMWWB0YjI2DLUGBCF0S5c/l03f3+e15+uTZ2WvRudOVWPyDeR8TKB65gb"
        "pIxhGAqReKeJfdlilqjZ09geGS8TdDdpHxgPILqbdGS8TJg9je2SPho2luWLf36IJ7guYisFxvjOeABRCmxxtK+zgH25rdDfabCq"
        "YpHxtQf0psXfErD8bT+28bf9KAICfC4BS/lbBHZX3PE3AU+Wtvm7EDKn/K0B270eGhoXxRqr6z9AjxQEBXQC0jfvqrguKOUNY0Br"
        "7/p/0UGyAJUHZG22cxaH4PZBcTlMfCFzk/QTY4xBQg72uDsgkUAn4ijHwcovgJ6Exwwy4MeHg86svW9vzy1jS8du6DoOVgiMHkQA"
        "CrQL922CogXDPU5brI8DDQd4dP4SZs+cQncSWlq+o6xsLkUF3n25tN24lozjSU7hMbgDY3JGbpEyqjRFZsHphWCpfinYQ8lKgUl7"
        "ehELYwwIdHV18carr6CU4njTXhYvXkRTUzPt7VeZV1bKps1bcFMpbCdvYMcVjdEuSnnp9uefzhGJRJhSMhXt9mWNtWxkuLrMpEdH"
        "+2J5tg0OgsM2isXOfFpo7WIpiyNHmrHsPHbu3El9fT073v+Yune38HDpPFavXsPXXx2horKSUydP8MGHH6GU8MSKlSxftpS8vHxa"
        "Wk6wa1cDsViMeDxOTU0NZWVl/W9NJpO0trbS0dGBiJCfn080GmXSpEmj0/wWa1h/sofXS3Yo5en68OFGqqoqAMOlSxeZFZ1JReVS"
        "AF5+6UW2vbeNK1cu07DrU1atqmbK5LvZ89nn7Nn9Ccqy6enpobJiCc89X0tjYyM1NRuoq6ujuLiY/fv2ceLkSfLCYUKhEKIUiXic"
        "aDTKm+vXo0RuMcoOJ7CbEaDCOV6QDVYrn3qW8vJyOq918+O5XyiIREhnMsLyx1dw7Y8eDh46yNvvbGLhgvkAVFYt48zZH4gnEtw/"
        "K0pxkdd9qq5exfV4ks1btuKEHEpKSli37jUeeHAueeHslP7sTqDUKKTkjC2ebYMLoWNhjxaxIJUgNaMBZ+LyjG5yNGkXgJukJ5Hg"
        "rdoNuOkU9dt2IGK8TQcnPxO2NLovDgaUZXnPoYAedG+fR6gI4hQQa/uVvlQfk++ZnkkRSdyUp1PLUmDZ4I5GDNAgFqmOL3DOV4NT"
        "kKkJcgnIuIrBQcJ3DXEXrb3tIrFsIAVuL0jEi6YGtMkWGEqpfs/TWmMAJYIoyX5vNCoUBhF0b7Lf2/rTo/FmM3rpUjC9VxFSA2LB"
        "IAJuvDk94h6TQRBRgHtLicoYA4YsMf954W8Pme9NskBo5IA60uP/Zj5y+3fF/kEW4G+ruaAjFBAQEBAQEBAQEBAQMDYIcF2fJf6B"
        "J0RQF9v1MQoRbUj7xXJtSFOIXGzXx1TrBdbGO01MjcP2iScYNQ473mlirRdYa+1p0ldLp6ujYctMLyqQeyVzZmjMnhPUcOk33fzt"
        "WdY8U5s6Q4AAAQIECBAgQIAAAXyJvwDWbctzkAyGXAAAAABJRU5ErkJggg=="
    ),
    "\U0001f3e6": (  # 🏦
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAWxUlEQVR42t17aXQc13Xmd9+rqm70hpUUQGIlAa7iIkqKaC6yYDmM"
        "svg4OR4xJ/YcZZKZjOc4zjgzo7FlxxMCJ7Fl2Y4syY6XHJ9Yju2xDXoUjyLJsqSI1EZZXESKG4gdxL4DvXdX1Xs3P6q7CYAARVoS"
        "I7vOqdPbq3r17rv3u/d+9zZwHY+2tjaZf/9fP/7pDU+8fOorX/7m9+5c6vdft4Pa2ji/OPP7/3L4ky+dHZjqnmE+cmEk+6MnX7y/"
        "rKwsAgDMLAHQr83K5+/qF77+nZ3PHu18qXNG8ZnhJB/vnXJODca4Y8rlF0/3n37o2z8saAMzi1/tlTPToUNseB/Kwz966oXPHbkw"
        "YndMuXy8d8o91jOlT/TN8PHeaX2ib9q5MOnw0e4J9dPnj32lfP36MAAcOnTI+JXUhvm7fv8j//i+5092n2qftPnkQJSP9Uy5J/pm"
        "+PX+2cJ5om+Gj3ZPqhP9s9w1o/n5kz2n/upvHtqTv8eBA++cNtDbu+lMhwHZTORu3XpD8HNfe/qzlatr7g1Hio1kIu4SkZRSkusq"
        "ZB0HYO8JLMOAaRrQSrHWWgVCYSM2O5u+2Nf1hf137XkAQPbQoUNGc3OzgnfVu08Ad7e1yYP79ysA+Nzff7t55873PljbsHZ7PBYF"
        "mDUDIhqPY2YuCttOAeyCmUFE0CxhWUWoKCtFcTgMImghpPD5izDQ3/Pqoaef/Isv/PW9J5iZWlpaqLW1Vb+bBECHmGUzkQvA98/P"
        "H/3s6rqGT0UiJWYiHnWlNORsNEYDw0OIJhIwBHB20MEvuhxIA1AucMcmE01VJmwXKA6HUF1ZifKSEgaRCobCxuzMdHSov/vAf9i3"
        "+xEAnNMG9+0QgHgbbJ2bidwvffPR25893nnkxu23fNYwDCMRi2opDePi8DCd7biAaDwBkECoyMB0knCy3cbxHgcn220MzgI+0wAJ"
        "gXgigfbuLnRfvEjMbMSic9pfVFS8ZcdvPPTkK2eeuvs//ufG5uZml5kFM7/lDTTegr1LIlIArIM/f/UzNQ0Nf1VSWm5EZ2cUiKQ0"
        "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"
    ),
    "\U0001f4c8": (  # 📈
        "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"
        "zPRVhAAAAABJRU5ErkJggg=="
    ),
    "\U0001f9fe": (  # 🧾
        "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"
    ),
    "\U0001f4d1": (  # 📑
        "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"
        "mQ5MBnkAAAAASUVORK5CYII="
    ),
    "\U0001f3ab": (  # 🎫
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAKh0lEQVR42u2aa4xdVRXHf2vvc899zJ07nTLttFNKaWmhUAuIVbAV"
        "aERIU8tDwSfxQeI7Ej8Q5bPGjyaaqDFEjaYmvomihrcSKAhCkba0otW2tNAppS2d6cx9nrP38sO5t3Pn9k7n0TGZxLs+3XvO2fus"
        "tfZe//Vfax/oSEc60pGOdKQjHelIRzry/yiy7Ts9z6SsXyoQIcic01DbqCR6jnPi0inJDZ709wWXLjXrYz8XLU80EuPxCihYq3hv"
        "UBWEmTvBeejNC0MlVgXFivpZ8On/YOXBBrEePdivx17vt6JKYcEwiy884oxxRr1wDqvmyjWs90SBCGbM33PEdhVs4HTo2EKzc/sA"
        "zvkX0ilb3H9owTqLzS9ZdUCdBiIzXDZVxAiCIMHchCbVwFoOHjyv+Mrh4p3f2vbiAwCfvHr55d29fb+8YGV6tTeRR8Wc65sCVT8H"
        "7cenxNjB4de/961tgw/sfXBT+o8/2W3u+c2BXX3dxbuvrUWPm0BRnfEOQFTAe4IFKy6fg+uPpHKWjZnyGn44aC/e/HC1ce+2O5dd"
        "1rcmh6nFCiIzm19JF1LMr44QZHv752IMGMCvXGu2HHi0cP/jzx7//r7XRt768OYl71+5rPDVrnkZqHrByIw9TE9IpjtEdPct2gK+"
        "yRaRWVtNROrz6QyCIZ+S2lCN2HmXm5+xRB6tOsSMn0+nkVy9qjM9oX1l59BPg1ZLxYBYgVmCBrFArOBmlGrEj0QuDK0NjbWMRs6D"
        "MaautIzXe0rSsKs+RdDsQTFQLnl++8dhXhuMsPbcjHceViwNuXlTgVzeQqzT3lkmIwanzsWKzYgxUXsOVC0rfpJFMwLpzHgFxhzg"
        "QdLCI0+M8OSzRXI5mXTCSZU3sO9Ala6c4eZbetB4WjwIEfTgjqoc3BXZqAqLLw245J0Zbw2m2QleYceuiOERJbBJ2I3bRgKxg0Je"
        "eNe6MIEObXFAQ14bjMikhVzWzIoDnIO3huNphVSyGOiRvbE8/qtTPla2O3Uj+/YG640ju/rajGqENO+mWgTVKrhgAgfEUEu34QHj"
        "0EHhmqty/Os/Vd466U5fmymVFyAIYO3q7LTiX1EVY/nX7lMnnvrPG5/YumP/QwBf3rDmitzz+rPVG3JvE+PGEaEG0LYLsbPdC5rj"
        "g5ryznVdzOuxHDkaY+052Y/zsGhhwMWrMlCbevwbg8caG6fdD7fu2P/QgZ9cn3nl1GHd/JU9O7sHVt/jo75HTcqgXs85W50RAhor"
        "qy7NsGqtgM5CQRcrWpmeol4TUH/buu4rAbv8ricrjXu3f2ThZSZnoepVZqGIDdptF1fyzJBlJmm0rpc2th/g/fgtqI1d1xatxfhi"
        "rIsWd23a//D7frntpeP3vfpGpXj7xv73L7ug+x48eFUxs0BW2hZDNmdmvvo1PRPOg3rZpS3Vfk3PlrKEqtPll/bc0b8gc0fsNC70"
        "ZwIqDmoeI7ND1YJWXQFe/FuRQ4cjbBtEnTDnO1i+NOSqK7MJijdYYCAMD8U8t71EseyxNkHk5UtD3n5FFvSs+Ch+JHK5bGARAj8S"
        "OYOYdp0r1SQdqrbX2U9w/bQDvAeTFZ74ywi/+N0QqZRMMwwU5+FT1fmsvzaPL3nEgHPKz+8fYvuuMtm04BUEJfZwV3Qe17w7h68o"
        "xrQnA8aIxaoiYBCrrr3DwhCyadoumggENnlm0hDY/c8K6VDoyhncNHK3tTAy4tj9zwrr35NHVTEpw9AbEXv3VzlvngVJlLMWRoue"
        "l14ucc2Grva5VhPtfOzdsUMOV0POW2J8Oh9YovHbxghcuTZVd+7ExMpIwk28juHPGQ5YsSxkx54KimfKrYI60FWqyoplYfJfBGKl"
        "MC/g/MUpXvl3lWxG6mCoVKpw0YVh232pmtQQpVOqOx6s2EP7qtRiZdGiFOtuyej8gVA0Gp9ZWiluS2uxqdKbiAeYBJRu3FggZYXX"
        "jiS1wJTCQMA7WDoQcv2GPFQ9xiSMLpUWPn57L088PUq56rEmoaUXnh9y/XvyUGuz/RPg1P0vV+Tpvw49numRrcfLUen1Y3ZLOs+n"
        "r78z1DNKq4mKIddktEwWAgphCm7aVEgquOmm2aCO7NpUcEXK4oEUH/9oL7imOVueHZ9K1WGtfePI6J/vffSFLUCjIXL/9wbWjVzn"
        "CneLxePrZgucOumJouSdzVP2zjMYOzGjDdoFi69oPUamlwt93Ca3C2ikTRWoTvxsSx5ceEnqBaC6/b4tuf2jx/XD9zxXHux+a6v6"
        "gbtFjKgqYqFcUr774+MMvhkRBmPFonPwhU/2sebyNL6qbd8XTFQ2NjdFmsNApE1Y1DFA2jRCmODaWY33GGpeV1yU/9yPvv6OR9d9"
        "/k9PAHxoU37BFz+48psmF+DLsRoRUZ/E/00bCwwerWKtnE572bRh6ZIAX9NE57ZnLHtu1bbAYRhrYkhLQ8G0tljqC2ubGg6muflw"
        "diCasHEXWimW4sqbb5YfHj4VDa9c1nVDfn7mfK248bYI0G0haF6deiVXqzdjAKo+2eGNjtCOkz8N2hkfRwlK57IJP6hWk+vGQDYj"
        "VEqKqztH67gRBEKpqKTTYI1QHFGymeQEp1Id0ydMQyo1hTpDRKg67crYzPJVPbc16grKsRdp6v8IRDXlFz86zpE3I1LB+H5JA3R7"
        "C5aPfXAeuS4D8URMUEECGDzk2bkn4rr1aUol5aVdEcZAd7ew4eqQXXtijp/whCmo1OCSlZZFCw1PPlNj7WUpenqEvzxVY8PVIarK"
        "33fGpFIQRbBmdcCyiyxam0LfUURwqkSxR4AISc40zgytYskzWvRnEDgBYqcJNvgpYoDXhK42aGUc1wlEPMYa4xiMhTjW0y9sHdNQ"
        "Lo7HmhJTZpcNIhSpP7o3lmpJzaKLgjiTN4aoKawUwrTwxc/2TT5nrElYyiQOaOoZjmso0HqtzXNnGz/V8iUhQkK56HnxgbJ9dV+F"
        "yMHifhtcfWuO3iUh49iggtYm96xMNQvMhYNRAvTgzpo8+/zwI6eC8tZjpypDy070fCCV5zM3fCKk3hqVsxk343K4NfVpS5XV/F+b"
        "uEzrmInGT95TUIex5tVDo0997eHnbwai+q0HfzCw7sR7Xe+9IqroLDdERJLUd/6AZUGfIZsR8nnhho1hkhnr2Pv2KwKcG+MEYQqs"
        "FW58b5p0KBgDm29Kk63z8xs2mtPPpkOBeAorZkX6V9ttQHT4D1tyz/w7IUIn5518wPuBe601MhseCNAz83SQgiCdHI4YIAib0paH"
        "TFbGGqZNPKCre+xAJV8Y+93VGN/MGc7+VYih6vSS1YUv/fbbV21bcsufHgG48d39C++6Y9U3bD4FxUhlFpoiASYpZM5EzCbHxK3d"
        "zgkqLtcyZqLxU4gCrXjNZYPeG68d+P3RJxc8NlKKh3t60tf1Lchc4EciEDEz7Vp5Tb4IMUYISiWvub5AZtwE/N+djwpetdAfZgqZ"
        "7M0LlaSYKsfedBtzbievAiFUSzUNnv71qMxbFMw9+xs7QVVRvCTfS8k4FjjDDCOipCXg6RdGc8HL/xh9sO/V7OaJy4U58bWUZfa+"
        "PVAjGKeV0uET8WN0pCMd6UhHOtKRjnSkIx3pyP+j/BcEM7ic3n4vOQAAAABJRU5ErkJggg=="
    ),
    "\U0001f510": (  # 🔐
        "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"
    ),
    "\U00002699": (  # ⚙
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAX8UlEQVR42tV7eZSV1bXnb5/z3e+7c1EzRTEKCFIqmrwoJKaBJ/ri"
        "Sl6G5lGdZ7dDIk2Sx2CDSYzp1lvX9xKjJi9LCRKHmJBnm3jLvI48XUYhCkYTJyLIIEq1ShU1UNR86977Tefs/uPeWxZFFVUgulZ/"
        "a9ViqHO+s/c+e/zt/RE+4mdlKiUb6+vVt+66/8pp513wjPJczYAYuY4ALQOmaHlr399t+e43ni3u+6jpEx+5AAp/Zvr7Z8lAAAzw"
        "aOsYYBkIINPfP2v4vv/vBTB0w4asAfOpFzHn132Mz5kIgM7koGhs0uTCTWMMDThh3cdF12kJIJFICACcYD5twVVMmz4TNA6NRPl1"
        "p/kU6OECfR+NABKJhEgmkxqASBLpwqHjSZ1WrlypAZDWfsVETEBrv2L4vvHen2AWSaI8XcmkPl0hiIkx/7yRTCb1io2JT39v67aX"
        "Vt+xaVWSSDMzYZwDiYgBxBzbLmFmEPOoTBEzMTMc2y4BECvsOxVRgpkpSaRX37Fp1fe2bntpxcbEp/NCeN44awJIpVIymVzmr7zx"
        "1sXzP3nptsqpMxZNP2/hgzf9/LE7iUgjmdQrV66UYxBJADBz8eJSAsWZ9TgKoEGg+MzFi0uH7z8psqxcKZFMaiLSN/38sTunn7fw"
        "wcqpMxbN/+Sl21beeOviZHKZn0ql5EQEcMpFSxIJ48dr16oVN9566bxLFj0ZK60ozw70+SQll1bXfLbusr+9qLlp/45XXnghk0qx"
        "bGxMnnBrSwB5/fXXi3ht3cx49eT1AdMUWmsQnewMChvJc12rNFz6yFeWX9aFnTvpyJEj+sQLYZlM1qsp8+eXr/rB5kenzJ57g+e5"
        "ys4M6kh8UjRWXvblqmmzd93+7XUtSxIJ48iuXfqMPOeSRMLYlUz6X/ynmy694DPL/yNeWlZpZzOahBDMDCLhByMRo6ejdd/hl1/+"
        "b7/bcsebieefN5LLlvmJRELU1TVQfT0pAFjz062La+fM/bPvewrMsmjvRcc39G9ByjACsrXprU9v3rDqL0WGDxxo4GQyqYvvX/Gt"
        "Wy6cu2jRI2WTay+wMxmfWRtEBNZaB8MRMdDbc3zfSzv+ftt9P3mlyMdpCaDo8D7/jQ2XXPTZ5U/GyiornVxGEZEccW2+FQ4bg309"
        "3YffePWbv73rtseHOSWUlpaWXJO456rwpJIbYmUVl/uuw0QkSAoQCYAAVhoFrQCYdcAK0kDP8T8O9HT/YvP/2Pg00Ntf9PRJIv3V"
        "797+D3MvvuTn0Ull5U4264NgnGhGrKxQRKZ7jh/f86cdX3jq/p++OsyBjy+A4uKv3HTrp+ZffOmTk8qqquzsoCYhRvUXmrWygiFp"
        "ZzJofefQdx/6X2vvvmrNxnPnnf+pa0KR6A3RktKaYDQCz/dghkOQZgAUCOQPJgIrhcFjx+HbDiAIrDSC0Sh810M23deeGRj4xdu7"
        "X/u3px/613dW/cvPvlN77vy7gpEIHDunBIlRTTivCVHR19PZeeiNV77wf37yz6+NJQQ62RkziMi66YHUGzWz5s4f7O/1hRDGqZ0X"
        "a2kYAgD6j3e+aJjmgoopU8soICGDlhIBg6RpCmYGmPP2Xvg7BQw4vf1Itx8DGUb+96y1EJJlICDNYAg97a09nmMfLKmsvgwAlO9r"
        "IjqlA9da+9GSUqP9vcOHfrK6/mJmdgqu5wQ/ZYziiwQAN5tJP+a7TkIKCQaPk7+QUL7PRMTlNbWXSTMAoyTiS8uUAEkwQ/l+cS1A"
        "9MGfALRSI96X9zOe47DvuCpSUlomA8Zlnm1rrTWNxzwASCHhuw6ymfRjANzCZetxwyARcYIZWzbc0NDV1vJ4KB43NOuJVGVEgoQZ"
        "j+hQVTkbwaABzQSdP1NICSFlPtnxPPi2Az+XQ66rB3ZvP6jwuxG0EAiG77nsZrOamcVoEWQ0swzF40ZXW8vjWzbc0JDIa/Wotzia"
        "anOSAGamK6+85npx9YrZFTVTL85lBk92gh/YHMxQENHJVRCmKVhrsFKAECAisO/DzWThDmagXBfaV1DFW89HlFPmfAWmJ5TrM7MK"
        "R2Kys+X9N/amnriemYkIPFYZMoYqETcAtH37I5k9z/7+6oGerm7TsgRrzaMxb0UjiNXWgAKBPOMASEqw7yPb1Y3+ljYMtB2DPZCG"
        "57hDXp+IQEKcYRkz6kWwaVlioKere8+zv796+/ZHMg0AAWNnlWPaUpJIJxIJ49nfbD10dP/+r7mOw4ZpaeYP9JS1hhUJI1pTDQgB"
        "aD1063ZvH/qaW5Ht7oXveSBByIe/s8TtyTfPhmlp13H46P79X3v2N1sPJRIJoxiSzygT3LVrl06lWP7P9Z85dM7CT+nK2mmXs/K5"
        "GC2MoIXYlBqIAvMkJdj1MNjRiVxfP5gZJE5kOn/z+UunYXnQh+QegogN05Lv7t9z2y+TGx5KpViuXbtMnZUaOsUs64nUP/3rw1tn"
        "Ljj/2lwmowkkSqZOhhEOg30FMiR828Zg+zF4roeRaQMRQWsNpfRQBCgSL6X4sALQwXBEvP/W/l/ft/Hr1xXpPZsgAhWcSOTmX/1+"
        "T0lZ5RwjEuRIVSWxUiAp4edsDLS1Q/sqb9cjGNdKwwyaKIlHYIWCkGYAQhAyAxl0d/aesR9gZjaDQerrPNZ059e+fBGAzDB6P1wx"
        "dELpuXMn9vZkplVPm7M2FIuGwpXlecEIAfY8pNs6oNTJzCulYRgS02dOwTkzJ6O6ugxlk6IoiQQRjwZRXhpHd18aruOO6h94IqAA"
        "CSituLy87Ldvvf5KXxIg7NrFZw0PSNXVERHxrAV/s6q0enKFEQsrYRhUVOF0R2fe0Z1g64Dv+4jHw7jwwtmYXluBQMCAUgpKazAY"
        "BMD1FHzPH9M5GkKATwGkEBEpz1FlVZMrZi1cvIqIOFVXN2F9kuOoPSUSCbFmzRr+1c6dkz6xaOkvrXA4EiydRIWEDXZPL3ID6RNs"
        "nghQSqNkUhTnzZ8ByzTh+wqGIcEMDGZy3NuX5mPdaW5p6WA7Z0MIQScnNIyMbSMcDEKfQggMJmYQQ88b6G59cNPdd9sAxK5du8Y1"
        "c2JmamhooIMH62jBggPUPmUKLV+9Wq8E9PDsadUPf/aPs+ouetSMR1S4okwyA9p10X+0DTwiPWBmBMwALrxgNkzTACsGCUL78V4c"
        "7+hRWduRBJHP/rQGs4ZW6qRESxBhb/MRWIaB+bVTobU+lR0owwjId/f89eqHbl37m2G0UCMgdjzwgKhpa+ODB+t4wYID3NDQwETE"
        "46mK+fmrvxWZu2R50AqIX5TXTvucVRZX0jINIkKmswu53v4Rdg/4vsa5505DdVUZlFJgZrx9uAVdXf0cicYol+4HCdGaG0wfC0Vj"
        "1axVbWRSGXKDaaZhFYskgqsUtu/bi3MnT8F5tbVwRpjasMcPRmKyu7X5D46nbzi8a4f91KNbMoU6YGy5fWH1+ul2zp4eiZdWl9fU"
        "VtfOmTfdd9yq7GB/NYiqLCtYHYzFKwOmFRRSoGRaLYqOr7+lPV/I0AdOz1cKJfEI6urOKeT2jENvN6O3J62tUEj0Hu944uiB/T97"
        "4cWnXjr68su5qYsWhf7TZZ//zNTzzl9bWj35S77nai6gzswM0wjgaE83/nToLSw//0JUxGPw/NF9BjNDGgZcx7bt9MBxx7GPgbkz"
        "HC05ZlhmZ2vT283d7a3HMgO9x4KhYPOTD9zbTLc9tj1DRGEhJYxAAGYwDBICrFUhfPlQvg/luhwqLaFIVSUAwE2nMdDeiXxJzkMC"
        "8HyFc2ZNwbTaCjCA95uP8ZEj7RwOh0X7u02337v+2sRYt7H+3l8nJ8+afZvveUVEmPKmIPCHN/dAksDyCy44pVMEMwspSQYCENKA"
        "EAIkJFhruHYWvudB57Uye/t/uSIizGAwbAQCICFY+77OpQf8bH+fn00PKDszqN1cjrVSDCISpjmUwHhZe0RLI38DhhSIRkNgADnH"
        "R8exXh2Ll4jjLc2P3rv+2kSKWa7MA5Y0BJ2nUjLFLO9df22i62jLo6FITHABQS2+85yqKrT19qCttxcBKccWAhFppdjN5djODOps"
        "ekBl+/v8XHrA176vSQjOX3QwDABC+z4XgApiQIBggGAQkSQiQXnvTEQEKeUQo57jnORgmRlSCAStAIQQGOhPs+8rke7rzjS99pfb"
        "mZka6+tRaHoWOeDG+nrVWF8PZqam1/5y+0BPZ0YagaH4p5hRHo3BNAy0dHdNpDAnEoKISBCRLPLEgEABfte+z/k8YKLVCRGkkReA"
        "dl1ozweJkwVgWCakIaG1RjqT05ZlESu1b9vD97wNgBobG0dNUQv/T9sevudtrfU+07KIiTSI8lFFSpiGgbbeXgzYOeSBmg/TrMzz"
        "LU5z0xCjY3V5SAiAAaUZ2ZyXNxfHO5wPtztPeV5Dw07BzOTb3uGiilOh6gyaJgKGAdvzCpHgY26OElE+bgsq4HY8Vk0OQ0oYUsB3"
        "HRAJGJZZSkRc17D0lJdW17CUiYiNoFlaVEwunO36fh5HADBo20UU+UMLYMItJK013EwWViAAL2cXCDux5BBCwM7l0NzaCUMK2DmH"
        "TEtA+/755fPmxQ6culChAwCXz5sX075/vtY63y4rVI6+UtAFdNL11dnCUCDA8JlZMbMCcxHw4NE0INvdi/73W5Dp7i3cwGj5M6G5"
        "uQPvvtsGMITr2DpeXjnzK9esW5Ek0olUKjBqvZVKBZJE+ivXrFsRL6+c6do5DSIBZhhCIJ3LwfV8SCFgmYHTtX9mzsPNH/AKHwCM"
        "UCxu5EtWBa0UfM8t2Hh+FwgampnBEgD5Y2diH6hVob7Pu4r8uTWz5/5o5bpbXk3W1x9MMAvs3CmwcyewdCmwdKlOErkr192yoGb2"
        "3B8V74GG+ZyOvj5oZhhECBpGXvtHT4aYQAqCCAxRAFZJEMEImCSkhBAfhFHj2JGmO51cbgYIVQEzVBUrK5smSIS1VgFpBMgwTBmw"
        "LHiOA891JhQ0hpsmEQnPdXU4Fq+ev3jJU1+vmvyNJNGzQxB1MgkA+Po/33Nl7ex594dj8WrXsTURCS5UgwO2jdbeHggihEwTsWAI"
        "mvVJZpCvQSwKWJbhOQ58z4XvuRBCepp1tqejvcVzc51gdFqh0JHRKiXr5tT24Ns7nqnoHxyoLasqn1xRM7OmYuqMahK4LhyN1eSF"
        "IOhMUJuAFRSuY6PvWPsfQ+HI9sxAf3skXlKTy2aumFRdc7lpBeE5dl71C9WgFTDw8uHDONzRAUGEGZWV+PTcc6G0OoF8Zs0B00J2"
        "MN3OGlu7jh451tX+fntPZ3dHSTTeOm/533XdWX+FDcA5ccDg+eeNhqVLNY0DHt64+X831M6Zl7Azg/7pOM+RQiAhhBUKQ0gDTi4D"
        "KxSBVj6cXBach4sLzGtYARMt3V3406FDMISAq3wsmb8A08rL4Z5cD/jBSNRobXo7ec+a/9owjkMQDTt3iuSyZT6NhMeYGQ0NDQQA"
        "B+vqCAcgFyyt1K//dlvdJy///F8DAVOwVnw68O4IVIcZrImJIYigueDrSQynwTIM9GVzeO7gfjieB18p1JSWYsl5C04OwcxMQpLn"
        "uXr3H5/6xN989YsHDu48LlAHteDAAc7nGA08jGQ+LUww31wg/u7D/769snb68mwmrQgkJxxrpYTS+S5wsR026nxAwfEFpETnwAD+"
        "cvgdZB1n6B3L6upQFonC1wrD38LIN0OOtzbvuOvr//mKIr1nLRFa2tAgAaCv/ehmx7ZZCDnh5MlXCs1dXfCVQtA0IYlOcFrFdZII"
        "pmGAAOw/2oLnDx5A1nWHGL10zlxURGPw1YnM5/MPCce2ua/96Obh9J7V0bJCfx7feejxfeVTpi1wctlxO7T5Sk7iSFcXDne0Y0pp"
        "KaaXVwwJwpASnlL5H99HW28v3u/qRHd6EIYQ8JSCISUWzZmLmZWVo9k9mFlbobDobms5ePeqf7ggwYzxmiGnnQmmUilZT6S++p3b"
        "vxgrrZjhuTZPpENLRPC1xqyqKoQtC399713sa2nGpHAEpmEgFDBh+x5cz8egYyPnuoVmSR4Jqi0txcIZM1EWjY7K/Adh1uZYacWM"
        "r37n9i8kibalUilZP8ExWxofEWeRTJK+avWGCy7+7PLn4mXlFU4uyyQmHgqZGQHDgFIaR3u68U5HO7rS6Xx6mx+MghACppQwpERV"
        "vATTyssxpawMASnHRICG9wStUJgGerq73vjTjr99+oGf7ivS/aEEwIWRtosuWlpyxbobX6yaNr0ulx4Yc1pkPCEUHZxmRsZxMJDL"
        "Iec6YM7H/GgwiGjQQiwYghQCru9jeEY4TmNUh2Jx0dnSfGD7pnsu27NnZ/+wMb0zhMWXLpXLZs3S/3jbHY/UnDN7SW4wrWiiHnD0"
        "8rvQEwBMw0A8HEZFLIbyWAwVsRiiweCQgHylhjrIE3w/ea6jSquqq8tnzZx71SUXprB0qbFr61Y+Iw0o9tf++x2bb5tz0aeSbi7n"
        "M/jMEqBTaMVYgjpjnAPkm6GQ0bTntcSDt6y5fbw+oRhrxr+eSH3zrvtXzKhbmPRcR2nWcqKd2tPCGEb8fNj3atbScx01o25h8pt3"
        "3b+inkitPMXQpBhtSqyxvl7V33zHwqrps34piNj3vAmNpuRHPYkBKID12Rp7AKBAxODx30lE5HueEERcNX3WL+tvvmNhY329GmuG"
        "eKwpMfOmB1KvTJ5xzsJMekCJidm9ClhB6do5WKEwWGt4juMDhaHq09HtIUyCdMCyDBICTi4LMxiC59hqIk1drbWKxOKy48i7e3+y"
        "uv5SZnZHmxIbKRXOj5TAz2YGdyilYMgAnwqHL/xSBSNR2dPRtv+9/Xs+d/Sdg3fmBtPtoVjMMMNhQVKelmGTlGSGwyIUixm5wXT7"
        "0XcO3vne/j2f6+lo2x+MRGUeKB6bqHwCFmClFLKZwR0A/IYxkKiTJLkrmUQikcCPb9n4zOyLLymrmDJ1sdZasdbi5CxMsxBSByNR"
        "2dZ06JltWzZ9+bnfPvjmq394YofbP/hvwXj8qFJ+mREwKwt9P5qQzivlDvR07e488t7dLzU+uvbf7/vRE3t2PvN/O5tbH6+ZNfPC"
        "0slT5mrf18yaRpomM0NIqcxg0Hjv4N57f37Tqo2JRIKSy5bxxKMAMyUAShLpb/34oU0z6y5c69o5pbWWw1AabQQCgkBof6/pp5tu"
        "vO5mAN6SRMKoqqvj4R88rd/069W1c8+73z7FpFlxwisYicrWw29949511z4w3Cl3HjhAhZnfwLp7tt5ZM2vOBgbD97yhlJyZIYRQ"
        "ZjAk3z/w5s+2fHvVugSzSAKMMfIBMYYn4WR+XlBs+faqdUcOvbnZDIakEIZfmORUVigsnGzWadq7e/WmG6/bCMBDIiF2JZN+Y329"
        "AjOtu+cei5nJddzXMn29LAqD1mOprRBCZPp62XXc17iwH/lmitqVTPqFbxO8TTdet7Fp7+7VTjbrWKGwYNYKzBDC8M1gSB459Obm"
        "IeaJxmR+vGqQk0TMzOK+DavWHjm07z4zZBkkpB+KxGRuMN3StG/3lQ/fuv7BVLHVNXwWl4g7XnzRJyJ+a/erOdexB4Vh0FjACxFp"
        "YRjkOvbgW7tfzVFh/wnE599PqVRKPnzr+geb9u2+MjeYbglFYpKE9M2QZRw5tO+++zasWstF5scZlRkvpWUaEsINa5oP7t9ihcPG"
        "8daWP7/+9JNLH/3BLS+kmIuFx0kHNS5YwADw+nNP9LBWvXKUadDhcV5KCdaq9/XnnugZvn/kyvr6epVilo/+4JYXXn/6yaXHW1v+"
        "bIXDRvPB/Vvu23DDmsJEKU9kTmiC3pmHhg1XrPv+l/Y+nXq+qalpYLxZ/GE9gMD3tj7x19KqmvPtbGbUMpoLk169ne37f3Tdlz4B"
        "wBtv2Kl4/pw5c+ILr6pf9rtNP3xiJL0fyadmIz6iGi+kCyLSDb/744uhSPwzdjajaJTow4AKhiMylxl4qWHF5ZcV950tOs7Wd4O0"
        "MpWSYKaJHtrY2EgAMNjd0zKRr8YGu3tahu8b70kmkxrMNKLlfvZbY8Nb2Wci6d7O9qOV02aMSSENW3cGpSY3Auoj7Q1+2Me1cx0M"
        "VmBWPLoAFIPh2rkOfIzPxyYA07TaQ+GYJJCkUfAU1loGw1GYptX+cQqAPuoDChA1vv+r/5jievb3nVwuAkEarIdNVQqGZmGFQhkz"
        "EPzhD6//+zY+xUcOZ/P5fxUR0rjN+VH1AAAAAElFTkSuQmCC"
    ),
    "\U0001f6aa": (  # 🚪
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAADyUlEQVR42u2bTW8bVRSGn3Pn+oMkDnESO00aN/2gqFGQ2HWBxJKf"
        "wLK/gJ9ViQV71ixACITEpo26A0qbpmlKSIns2DNzz2FhJyBAQhnPxHY6R7J3Hp37+Nxzz31fW8gYDx98/Hh5vraTpEERcVx2mGnF"
        "R+6oO9h98PDrD7I+JnPiy/O1nTgoE1k8gIiLg7I8X9sZ5zGZk49TNWGyIaM8JgJAhEmvP5c8HDMQUiBqX0h/On/Lp87TVIkiV0jJ"
        "+bz3ZDBj77hPopZLwqrG5kqDqoMQApJzOfj8TyfoxcqwNxlmIzIXBIlBUOW99RW21tu8Onw5O1vAORAD7xyRkyGEC1eScnt1mbud"
        "DQZJWlgv8EU1F1WjVo3oNOuZn9FeXWFYSMZMNcG/RzTG16YFLvzSABS/hDG3K295lABKACWAEkAJoARQAigBlABKACWAAq7EZtOh"
        "nF66JmgAyq1ra6wtLxEyKtfOOVRttkRRA7wT3t/aoLPWIg1KJcoKcqinSYEEfK7atTgcynanzVKjQe/0FBlDExiuW1AN0w/AkpiQ"
        "xjjnSFAO+l0yKaL/UVMicl4NUwnAQkp14w5zOx8Rd084ffI9cvwS85Vc9DybWk1QBJIB/u59bn/6GZ1Ohxf7+/y8eY/eV5/D4VOk"
        "UgfTq3kMioFKROv+J1zf2OC3F885ePoT1UaTpPMhb3oJkVzlOcAU9XWsUieN+zzb26Pb7+NMkXcavIlBVbmyc4C5iErS5fSXxzyq"
        "LxLimEq1hqtUGPz6BE0GII2p3gJ+3InHIs/Jd19Sswi3dhOA/d0fePbjt7QXF3BipMbUToR+7LHHRWjcJ/7mC/7wi5z0Y3rHR7QW"
        "aqwuVAk5mKRSoL/g85h7JYpQg0ZyzJwDaS3gnWQegf8ZqRpOZIq9wbNzOqqAGs9/75OOZnjJOE6ffS6ocq3ZoOGFNKRTbo+bYWb0"
        "4vT89wFZZhgZzRhpSNlqN7m53ub168PZcYedCE4YvbJlHVS51W5yb2uTNITCuoAv6udbqsZc3XMjkz0+bHut1Rac3wNm0B2Wsezx"
        "Yhde2uOlJlgCKAGUAEoAJYASQAmgBFACeLvDF3UJgqE77JzLeKkp1hMsFEDQ4TXoznqb1lJjqAvKxQFEUTRj7rD85Q5v37jOZmuF"
        "JCiRz+qQzZI7fFa2KNubqzTfbdA97eViaFqBvoLPVxI0IudIkz4Hr/ZzLd2pdof/1QOCIlLoHz2m+xgUgSs/B5hNh9o1bh6ZAVS9"
        "k0kTsFEeEwFw1B3sViNXbIv+n6OhGjmOuoPdcR7zJyCSf3PkZXHCAAAAAElFTkSuQmCC"
    ),
    "\U0001f5bc": (  # 🖼
        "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"
    ),
    "\U0001f522": (  # 🔢
        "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"
        "tBqoFIXTbvsnuqek19HGP64AAAAASUVORK5CYII="
    ),
}
_EMOJI_CACHE = {}


def icono_emoji(ch, size):
    """CTkImage a color para el emoji; None si no se pudo cargar (se queda el texto original)."""
    k = (ch, size)
    if k not in _EMOJI_CACHE:
        img = None
        try:
            import base64
            import io
            from PIL import Image
            # el vendedor usa el mismo dibujo que el usuario del menú
            data = ICONOS_B64["usuario_cajero"] if ch == "\U0001f464" else EMOJI_B64[ch]
            im = Image.open(io.BytesIO(base64.b64decode(data))).convert("RGBA")
            img = ctk.CTkImage(light_image=im, dark_image=im, size=(size, size))
        except Exception:
            logger.exception("No se pudo cargar un icono a color")
        _EMOJI_CACHE[k] = img
    return _EMOJI_CACHE[k]


def separar_emoji(texto):
    """'🗑 Quitar' -> ('🗑', 'Quitar'). Si no empieza con un emoji conocido -> (None, texto)."""
    if isinstance(texto, str):
        t = texto.lstrip()
        if t and (t[0] in EMOJI_B64 or t[0] == "\U0001f464"):
            return t[0], t[1:].lstrip("\ufe0f").strip()
    return None, texto


def _tam_icono(widget, solo):
    try:
        fuente = widget.cget("font")
        pts = abs(int(fuente[1] if isinstance(fuente, (tuple, list)) else fuente.cget("size")))
    except Exception:
        pts = 13
    if pts >= 30:                      # iconos grandes de avisos y pantallas vacías
        return int(pts * 1.3)
    return max(18, min(pts + (8 if solo else 6), 32))


def _con_iconos(clase):
    init_original, configure_original = clase.__init__, clase.configure

    def __init__(self, *args, **kw):
        ch, resto = separar_emoji(kw.get("text"))
        auto = False
        if ch and kw.get("image") is None:
            try:
                pts = abs(int(kw["font"][1]))
            except Exception:
                pts = 13
            tam = int(pts * 1.3) if pts >= 30 else max(18, min(pts + (6 if resto else 8), 32))
            img = icono_emoji(ch, tam)
            if img is not None:
                # La imagen se entrega desde el inicio. CTkButton no admite compound="center"
                # (no dibuja la imagen), por eso siempre se usa "left".
                kw.update(image=img, text=("  " + resto) if resto else "", compound="left")
                auto = True
        init_original(self, *args, **kw)
        self._icono_auto = auto

    def configure(self, *args, **kw):
        if "text" in kw and "image" not in kw:
            ch, resto = separar_emoji(kw["text"])
            propia = getattr(self, "_icono_auto", False)
            if ch and (propia or self.cget("image") is None):
                kw.pop("text")
                if args or kw:
                    configure_original(self, *args, **kw)
                return poner(self, ch, resto)
            if propia:                 # el texto nuevo ya no lleva emoji: se quita el icono
                self._icono_auto = False
                kw["image"] = None
        return configure_original(self, *args, **kw)

    def poner(self, ch, resto):
        img = icono_emoji(ch, _tam_icono(self, not resto))
        if img is None:
            return
        self._icono_auto = True
        configure_original(self, image=img, text=("  " + resto) if resto else "",
                           compound="left")

    clase.__init__, clase.configure = __init__, configure


_con_iconos(ctk.CTkButton)
_con_iconos(ctk.CTkLabel)


#-------------------------- NUEVO ------------------

BARRA_PROPIA = True   # pon False para volver a usar la barra de título de Windows
# False = sin la rayita clara del borde de Windows, pero la ventana no se estira desde los bordes
# (se sigue pudiendo maximizar, restaurar y mover). True = se puede estirar, pero Windows puede dibujar esa rayita.
PERMITIR_REDIMENSIONAR = False


class TitleBar(ctk.CTkFrame):
    """Barra de título propia: logo, nombre, 🎨 Personalizar, 🛠️ Configuración y minimizar / maximizar / cerrar."""
    ALTO = 40

    def __init__(self, app):
        super().__init__(app, fg_color=SIDEBAR, corner_radius=0, height=self.ALTO)
        self.app = app
        self.propia = False  # pasa a True cuando ya se quitó la barra de Windows
        self._clic, self._zoom, self._hwnd_cache = 0, None, None
        self.maxi, self._normal = False, None   # maximizado "propio" (sin cubrir la barra de tareas)
        self.pack_propagate(False)

        arrastrables = [self]
        logo = load_logo(("icono.png", "logo_panel.png", "logo.png"), 30, 30)
        if logo:
            self.logo = logo
            lbl = ctk.CTkLabel(self, text="", image=logo)
            lbl.pack(side="left", padx=(12, 0))
            arrastrables.append(lbl)
        self.titulo = ctk.CTkLabel(self, text=f"{APP_NAME}  ·  Punto de venta", text_color="white",
                                   font=("Segoe UI", 13, "bold"))
        self.titulo.pack(side="left", padx=10)
        arrastrables.append(self.titulo)
        for w in arrastrables:
            w.bind("<ButtonPress-1>", self._press)
            w.bind("<B1-Motion>", self._mover)
            w.bind("<ButtonRelease-1>", self._soltar)

        # lado derecho (se empaca de derecha a izquierda): cerrar, maximizar, minimizar | 🛠️ 🎨
        self.controles = []
        for txt, cmd, hover in (("✕", app.quit_app, "#E81123"), ("☐", self.alternar, SIDEBAR_HOVER),
                                ("—", app.iconify, SIDEBAR_HOVER)):
            b = self._boton(txt, cmd, 48, hover)
            b.pack(side="right")
            self.controles.append(b)
        self.btn_max = self.controles[1]
        sep = ctk.CTkFrame(self, width=1, height=20, fg_color=SIDEBAR_HOVER, corner_radius=0)
        sep.pack(side="right", padx=6)
        self.controles.append(sep)
        for txt, tip, cmd in (("🛠️", "Configuración: registro de errores y Acerca de", lambda: MoreModal(app)),
                              ("🎨", "Personalizar (modo claro / oscuro)", lambda: ThemeModal(app))):
            b = self._boton(txt, cmd, 46, SIDEBAR_HOVER, 17)
            b.pack(side="right")
            ToolTip(b, tip)
        app.bind("<Configure>", lambda e: self._icono() if e.widget is app else None, add="+")
        app.bind("<Map>", lambda e: self.after(30, self.activar) if e.widget is app and self.propia else None,
                 add="+")

    def _boton(self, texto, cmd, ancho, hover, size=15):
        return ctk.CTkButton(self, text=texto, width=ancho, height=self.ALTO, corner_radius=0,
                             fg_color="transparent", hover_color=hover, text_color="white",
                             font=("Segoe UI", size), command=cmd)

    # ---- maximizar / restaurar
    def alternar(self):
        if not self.propia:
            return
        try:
            if self.app.state() == "zoomed":      # (por ejemplo, maximizada con Win + ↑)
                self.app.state("normal")
                self.maxi = False
            elif self.maxi:
                self.restaurar()
            else:
                self.maximizar()
        except tk.TclError:
            pass
        self.after(80, self._icono)

    def maximizar(self):
        """Sin barra de Windows, 'zoomed' taparía la barra de tareas: se ajusta la ventana al área libre del monitor."""
        app = self.app
        if not self.maxi:
            m = re.match(r"(\d+)x(\d+)", app.geometry())
            if m and int(m.group(1)) >= 600 and int(m.group(2)) >= 400:
                self._normal = app.geometry()
            else:                                  # la ventana aún no tenía su tamaño real: usa el inicial
                self._normal = app._geom_normal
        app.update_idletasks()
        x, y, w, h = rect_trabajo(app)
        bx, by = app.winfo_rootx() - app.winfo_x(), app.winfo_rooty() - app.winfo_y()  # bordes de la ventana
        esc = max(ESCALA_UI, 0.1)
        app.geometry(f"{int(w / esc)}x{int(h / esc)}+{x - bx}+{y - by}")
        self.maxi = True
        self._icono()

    def restaurar(self):
        self.maxi = False
        self.app.geometry(self._normal or self.app._geom_normal)
        self._icono()

    def _icono(self):
        z = self.maxi or self.app.state() == "zoomed"
        if z != self._zoom:
            self._zoom = z
            self.btn_max.configure(text="❐" if z else "☐")

    # ---- arrastrar la ventana desde la barra
    def _press(self, e):
        if not self.propia:
            return
        if e.time - self._clic < 350:  # doble clic: maximizar / restaurar
            self._clic = 0
            self._arrastre = None
            return self.alternar()
        self._clic = e.time
        # guarda desde dónde se empezó a arrastrar (maximizada no se arrastra)
        self._arrastre = None if self.maxi else (e.x_root, e.y_root, self.app.winfo_x(), self.app.winfo_y())

    def _mover(self, e):
        """Mueve la ventana con SetWindowPos (ligero y sin rastros); si fallara, usa la geometría de Tk."""
        a = getattr(self, "_arrastre", None)
        if not a or not self.propia or self.maxi:
            return
        ahora = time.monotonic()
        if ahora - getattr(self, "_t_mov", 0) < 0.012:   # ~80 movimientos por segundo como máximo
            return
        self._t_mov = ahora
        x, y = a[2] + e.x_root - a[0], a[3] + e.y_root - a[1]
        try:
            import ctypes
            u = ctypes.WinDLL("user32")
            u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            if not self._hwnd_cache:
                raise RuntimeError("sin ventana")
            # 0x0001 sin cambiar tamaño | 0x0004 sin cambiar orden | 0x0010 sin activar
            u.SetWindowPos(self._hwnd_cache, None, int(x), int(y), 0, 0, 0x0001 | 0x0004 | 0x0010)
        except Exception:
            try:
                tk.Tk.geometry(self.app, f"+{int(x)}+{int(y)}")
            except tk.TclError:
                pass

    def _soltar(self, e):
        self._arrastre = None

    # ---- quitar la barra de Windows
    def activar(self):
        """Quita la barra nativa pero deja el borde para redimensionar, Alt+Tab y la barra de tareas.
        Si algo falla (o no es Windows), se conserva la barra de Windows y se ocultan los botones de ventana."""
        if not BARRA_PROPIA or sys.platform != "win32":
            return self._sin_barra()
        try:
            import ctypes
            u = ctypes.WinDLL("user32")
            u.GetParent.restype = ctypes.c_void_p
            u.GetParent.argtypes = [ctypes.c_void_p]
            u.GetWindowLongW.restype = ctypes.c_uint
            u.GetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int]
            u.SetWindowLongW.restype = ctypes.c_uint
            u.SetWindowLongW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_uint]
            u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                       ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            hwnd = u.GetParent(self.app.winfo_id())
            if not hwnd:
                raise RuntimeError("no se encontró la ventana")
            estilo = u.GetWindowLongW(hwnd, -16)  # GWL_STYLE
            marco = 0x00040000 if PERMITIR_REDIMENSIONAR else 0   # WS_THICKFRAME: el borde que Windows dibuja claro
            nuevo = ((estilo & ~0x00C00000 & ~0x00040000) | marco | 0x00080000 | 0x00020000 | 0x00010000)
            # sin título (CAPTION), con borde para redimensionar, menú de sistema, minimizar y maximizar
            if nuevo != estilo:
                u.SetWindowLongW(hwnd, -16, nuevo)
                u.SetWindowPos(hwnd, None, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
            try:  # Windows 11: sin color de borde (DWMWA_BORDER_COLOR = DWMWA_COLOR_NONE)
                dw = ctypes.WinDLL("dwmapi")
                dw.DwmSetWindowAttribute.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
                dw.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(ctypes.c_uint(0xFFFFFFFE)), 4)
            except Exception:
                pass
            self._hwnd_cache, self.propia = hwnd, True
            self._icono()
        except Exception:
            logger.exception("No se pudo quitar la barra de título de Windows")
            self._sin_barra()

    def _sin_barra(self):
        self.propia = False
        for w in self.controles:
            w.pack_forget()

            #------------------------------TERMINA-------------------#


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        self._deactivate_windows_window_header_manipulation = True  # evita que CustomTkinter oculte y muestre la ventana al arrancar
        ctk.set_appearance_mode("dark" if get_cfg_text("tema", "light") == "dark" else "light")
        self.title(f"{APP_NAME} · Punto de venta")
        self.side, self._firma, self._firma_nueva, self._ancho_lat, self._alto_logico = None, None, None, None, 780
        self._geom_normal = "1100x680+60+40"
        self._ajustar_pantalla(inicial=True)   # escala según el monitor y tamaño inicial de la ventana
        self.configure(fg_color=SIDEBAR)       # mismo color de la barra: así no se ve una rayita clara entre ambas
        #-------------
        self.titlebar = TitleBar(self)
        self.titlebar.pack(side="top", fill="x")
        self.body = ctk.CTkFrame(self, fg_color=BG, corner_radius=0)
        self.body.pack(side="top", fill="both", expand=True)
        #--------------
        self.after(200, self._set_icon)
        self.user = None
        self.pages, self.nav_btns = {}, {}
        self.show_login()
        for ms in (120, 500, 1200):   # se repite por si Windows reacomoda la ventana al arrancar
            self.after(ms, self._maximize_inicio)
        self.body.bind("<Configure>", lambda e: self._ajustar_lateral() if e.widget is self.body else None, add="+")
        self.after(1500, self._vigilar_pantalla)
        self._movil_vistos = 0
        self.after(2000, self._vigilar_movil)

    # ---- adaptación a cualquier monitor / resolución
    def _ajustar_pantalla(self, inicial=False):
        """Calcula la escala ideal para el monitor actual y la aplica a toda la interfaz."""
        global ESCALA_UI
        ancho, alto, dpi = info_monitor(self)
        self._firma = (ancho, alto, round(dpi, 2))
        f = factor_pantalla(ancho, alto, dpi)
        ctk.set_widget_scaling(f)
        ctk.set_window_scaling(f)
        ESCALA_UI = dpi * f
        lw, lh = ancho / ESCALA_UI, alto / ESCALA_UI      # espacio disponible en unidades lógicas
        self._alto_logico = lh
        self.minsize(int(min(1100, lw * 0.9)), int(min(680, lh * 0.9)))
        if inicial:
            w, h = int(min(1280, lw - 30)), int(min(780, lh - 30))
            self._geom_normal = (f"{w}x{h}+{max(0, int((ancho - w * ESCALA_UI) // 2))}"
                                 f"+{max(0, int((alto - h * ESCALA_UI) // 2))}")
            self.geometry(self._geom_normal)
        grosor = max(2, round(3 / ESCALA_UI))   # el borde de los cuadros de texto no se adelgaza con la escala
        for w in ("CTkEntry", "CTkComboBox"):
            try:
                ctk.ThemeManager.theme[w]["border_width"] = grosor
            except Exception:
                pass
        style_tree()
        self._ancho_lat = None
        self._ajustar_lateral()

    def _vigilar_movil(self):
        """Si el celular guardó algo, refresca Inventario, Entradas y el Panel de control."""
        s = SERVIDOR_MOVIL
        if s and s.cambios != self._movil_vistos:
            self._movil_vistos = s.cambios
            if self.user:
                self.refresh_pages(("inventario", "entradas", "dashboard"))
        self.after(2000, self._vigilar_movil)

    def _vigilar_pantalla(self):
        """Si la ventana pasa a otro monitor (o cambia la resolución o el escalado de Windows), reajusta todo."""
        try:
            if self.state() != "iconic":
                ancho, alto, dpi = info_monitor(self)
                firma = (ancho, alto, round(dpi, 2))
                if firma != self._firma:
                    if firma == self._firma_nueva:      # el cambio se mantuvo en dos lecturas seguidas
                        maximizada = self.state() == "zoomed" or self.titlebar.maxi
                        self._ajustar_pantalla()
                        if maximizada:
                            self.after(1300, self._maximize)
                    self._firma_nueva = firma
                else:
                    self._firma_nueva = None
        except Exception:
            logger.exception("No se pudo adaptar la ventana al monitor")
        self.after(1000, self._vigilar_pantalla)

    def _ajustar_lateral(self):
        """El panel lateral se ensancha o se angosta según el tamaño de la ventana (entre 210 y 285)."""
        side = self.side
        try:
            if side is None or not side.winfo_exists():
                return
            ancho = int(max(210, min(285, self.body.winfo_width() / max(ESCALA_UI, 0.1) * 0.22)))
            if ancho != self._ancho_lat:
                self._ancho_lat = ancho
                side.configure(width=ancho)
        except tk.TclError:
            pass

    def report_callback_exception(self, exc, val, tb):
        """Errores dentro de botones y eventos: se guardan en el registro en vez de perderse."""
        logger.error("Error en la interfaz", exc_info=(exc, val, tb))
        try:
            admin = self.user and self.user["rol"] == "admin"
            toast(self, "Ocurrió un error. Quedó guardado en Más ▸ Registro de errores" if admin
                  else "Ocurrió un error. Avisa al administrador", "error")
        except Exception:
            pass

    def _set_icon(self):
        p = resource_path("icono.ico")
        if os.path.exists(p):
            try:
                self.iconbitmap(p)
            except tk.TclError:
                pass

    def _maximize_inicio(self):
        """Maximiza al abrir; si la ventana ya ocupa el área libre del monitor, no hace nada."""
        try:
            if self.state() == "iconic":
                return
            x, y, w, h = rect_trabajo(self)
            if self.titlebar.maxi and abs(self.winfo_width() - w) <= 4 and abs(self.winfo_height() - h) <= 4:
                return
        except Exception:
            pass
        self._maximize()

    def _maximize(self):
        self.titlebar.activar()
        try:
            if self.titlebar.propia:
                self.titlebar.maximizar()   # respeta la barra de tareas de Windows
            else:
                self.state("zoomed")
        except tk.TclError:
            pass

    def set_theme(self, modo):
        """Guarda el modo elegido y cierra el programa: se aplica al abrirlo de nuevo.
        (Repintar toda la interfaz en vivo dejaba la pantalla congelada.)"""
        modo = "dark" if modo == "dark" else "light"
        if modo == ("dark" if modo_oscuro() else "light"):
            return

        def aplicar():
            try:
                set_cfg("tema", modo)
            except Exception:
                logger.exception("No se pudo guardar el tema")
                return alert(self, "No se pudo guardar", "No se pudo guardar el modo elegido. Intenta de nuevo.")
            RestartModal(self, modo)
        venta = self.pages.get("venta")
        if venta is not None and venta.cart:
            confirm(self, "Cambiar de modo",
                    "Hay productos en el carrito del punto de venta. Para cambiar de modo el programa se "
                    "cerrará y esa venta se perderá.\n\n¿Quieres continuar?", aplicar, "Sí, cambiar", PRIMARY, h=290)
        else:
            aplicar()

    def quit_app(self):
        for f in (self.quit, self.destroy):
            try:
                f()
            except Exception:
                pass
            
    def clear(self):
        for w in self.body.winfo_children():
            w.destroy()
        self.pages, self.nav_btns = {}, {}
        self.side, self._ancho_lat = None, None

    def show_login(self):
        self.clear()
        self.user = None
        LoginFrame(self).pack(fill="both", expand=True)

    def show_main(self, user):
        self.clear()
        self.user = user
        #
        self.body.configure(fg_color=SIDEBAR)
        self.body.grid_columnconfigure(0, weight=0, minsize=0)   # el ancho lo da el propio panel (flexible)
        self.body.grid_columnconfigure(1, weight=1)
        self.body.grid_rowconfigure(0, weight=1)
        side = ctk.CTkFrame(self.body, fg_color=SIDEBAR, corner_radius=0, width=285)
        self.side, self._ancho_lat = side, 285
        #
        side.grid(row=0, column=0, sticky="nsew")
        side.grid_propagate(False)
        side.pack_propagate(False)
        # logo del panel: usa logo_panel.png si existe; si no, el mismo logo.png; si no, el texto
        # en pantallas bajitas el logo es más chico para dejar espacio al menú
        lw_logo, lh_logo = (210, 100) if self._alto_logico >= 800 else (170, 80) if self._alto_logico >= 700 else (140, 66)
        self.side_logo = load_logo(("logo_panel.png", "logo.png"), lw_logo, lh_logo)
        if self.side_logo:
            ctk.CTkLabel(side, text="", image=self.side_logo).pack(pady=(10, 2))
        else:
            ctk.CTkLabel(side, text="📒  " + APP_NAME, font=("Segoe UI", 20, "bold"), text_color="white"
                         ).pack(anchor="w", padx=20, pady=(14, 0))
            ctk.CTkLabel(side, text=SUBTITLE, font=("Segoe UI", 12), text_color="#9CA3AF"
                         ).pack(anchor="w", padx=22, pady=(0, 4))
        role = user["rol"]
        perms = user_perms(user)

        # Punto de venta: la función principal, con botón grande y color propio arriba del menú
        if "venta" in perms:
            ico_pos = icono_modulo("venta", 34)
            pos = ctk.CTkButton(side, text="  PUNTO DE VENTA" if ico_pos else "🛒  PUNTO DE VENTA", image=ico_pos,
                                compound="left", height=55, corner_radius=14, fg_color=POS_COLOR,
                                hover_color=POS_HOVER, text_color="white", border_color=POS_BORDER,
                                border_width=0, font=("Segoe UI", 16, "bold"),
                                command=lambda: self.navigate("venta"))
            pos.pack(fill="x", padx=12, pady=(4, 4))
            self.nav_btns["venta"] = pos

        # Pie del menú (compacto): usuario + [Cerrar sesión | 🎨 Personalizar | ⚙ Más]
        foot = ctk.CTkFrame(side, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=12, pady=(6, 14))
        ctk.CTkFrame(foot, height=1, fg_color=SIDEBAR_HOVER, corner_radius=0).pack(fill="x", pady=(0, 10))
        ico_u = icono_modulo("usuario_admin" if role == "admin" else "usuario_cajero", 28)
        ctk.CTkLabel(foot, text=f"  {user['nombre']}" if ico_u else f"👤  {user['nombre']}", image=ico_u,
                     compound="left", font=("Segoe UI", 14, "bold"),
                     text_color="white", anchor="w", height=36).pack(fill="x", padx=6)
        if ROLES[role] != user["nombre"]:
            ctk.CTkLabel(foot, text=ROLES[role], font=("Segoe UI", 12), text_color="#D1D5DB",
                         anchor="w", height=26).pack(fill="x", padx=6, pady=(0, 2))
        fila = ctk.CTkFrame(foot, fg_color="transparent")
        fila.pack(fill="x", pady=(8, 0))
        fila.grid_columnconfigure(0, weight=1)
        ctk.CTkButton(fila, text="🚪  Cerrar sesión", height=36, corner_radius=8, fg_color="#7F1D1D",
                      hover_color="#991B1B", text_color="white", font=("Segoe UI", 12, "bold"),
                      command=self.show_login).grid(row=0, column=0, sticky="ew")
        

        # Lista de secciones: con barra de desplazamiento por si la pantalla es chica
        nav = ctk.CTkScrollableFrame(side, fg_color="transparent", corner_radius=0,
                                     scrollbar_fg_color="transparent", scrollbar_button_color=SIDEBAR_HOVER,
                                     scrollbar_button_hover_color=BORDER_HOVER)
        nav.pack(fill="both", expand=True, pady=(2, 0))
        pending = None
        for key, label, roles in NAV:
            if roles is None:
                pending = key
                continue
            if key not in perms:
                continue
            if pending:
                ctk.CTkLabel(nav, text=pending, font=("Segoe UI", 10, "bold"), text_color="#6B7280"
                             ).pack(anchor="w", padx=10, pady=(7, 1))
                pending = None
            ico = icono_modulo(key, 24)
            b = ctk.CTkButton(nav, text=("  " + texto_sin_emoji(label)) if ico else label, image=ico,
                              compound="left", anchor="w", height=38, corner_radius=9,
                              fg_color="transparent", hover_color=SIDEBAR_HOVER, text_color="#E5E7EB",
                              font=("Segoe UI", 14, "bold"), command=lambda k=key: self.navigate(k))
            b.pack(fill="x", padx=4, pady=0)
            self.nav_btns[key] = b

        main = ctk.CTkFrame(self.body, fg_color=BG, corner_radius=0)
        main.grid(row=0, column=1, sticky="nsew")
        main.grid_columnconfigure(0, weight=1)
        main.grid_rowconfigure(0, weight=1)

        self.content = ctk.CTkFrame(main, fg_color=BG, corner_radius=0)
        self.content.grid(row=0, column=0, sticky="nsew", padx=20, pady=18)
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_rowconfigure(0, weight=1)
        inicio = ("dashboard" if role == "admin" else "venta", "venta", "dashboard", "ventas", "vales",
                  "apertura", "corte", "inventario")
        self.navigate(next((k for k in inicio if k in self.nav_btns), "venta"))

        # Accesos directos rápidos con las teclas F del teclado
        self.bind("<F1>", lambda e: self.navigate("venta"))
        self.bind("<F2>", lambda e: self.navigate("dashboard"))
        self.bind("<F3>", lambda e: self.navigate("inventario"))
        self.bind("<F4>", lambda e: self.navigate("entradas"))
        self.bind("<F5>", lambda e: self.navigate("reportes"))
        self.bind("<F6>", lambda e: self.navigate("ventas"))
        self.bind("<F7>", lambda e: self.navigate("vales"))
        self.bind("<F8>", lambda e: self.navigate("corte"))
        self.bind("<F9>", lambda e: self.navigate("seguridad"))

    def navigate(self, key):
        if key not in self.nav_btns:
            return
        if key not in self.pages:
            self.pages[key] = PAGES[key](self)
            self.pages[key].grid(row=0, column=0, sticky="nsew")
        for k, b in self.nav_btns.items():
            on = k == key
            if k == "venta":
                b.configure(fg_color=POS_HOVER if on else POS_COLOR, border_width=3 if on else 0)
            else:
                b.configure(fg_color=PRIMARY if on else "transparent")
        self.pages[key].tkraise()
        self.pages[key].on_show()
        getattr(self.pages[key], "focus_scan", lambda: None)()

    def refresh_pages(self, keys):
        for k in keys:
            if k in self.pages:
                self.pages[k].on_show()

    _INSTANCIA = None


def instancia_unica():
    """True si es la única copia abierta. Si ya hay otra, avisa, trae esa ventana al frente y devuelve False."""
    global _INSTANCIA
    if sys.platform != "win32":
        return True
    import ctypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    _INSTANCIA = k32.CreateMutexW(None, False, "SistemaPOS_PuntoDeVenta_Mutex")  # se libera al cerrar el programa
    if ctypes.get_last_error() != 183:  # 183 = ya existe otra copia
        return True
    r = tk.Tk()
    r.withdraw()
    messagebox.showwarning(APP_NAME, "El punto de venta ya está abierto en esta computadora.\n\n"
                                        "Usa la ventana que ya tienes abierta.", parent=r)
    r.destroy()
    u32 = ctypes.windll.user32
    hwnd = u32.FindWindowW(None, f"{APP_NAME} · Punto de venta")
    if hwnd:
        u32.ShowWindow(hwnd, 9)  # 9 = restaurar si estaba minimizada
        u32.SetForegroundWindow(hwnd)
    return False



# ------------------------------------------------------------------ COBRO MIXTO Y DEVOLUCIONES
def calcular_pagos(total, metodo, tarjeta=0.0, transf=0.0, recibido_txt=""):
    """Reparte el cobro. -> (pagos, metodo_final, recibido, cambio).
    pagos = [(medio, monto), ...]. Lanza ValueError((titulo, mensaje)) si algo no cuadra."""
    pagos = [(metodo, total)]
    if metodo == "Mixto":
        tj, tr = max(tarjeta or 0.0, 0.0), max(transf or 0.0, 0.0)
        ef = round(total - tj - tr, 2)
        if ef < -0.004:
            raise ValueError(("Pago combinado", "Tarjeta y transferencia suman más que el total de la venta."))
        pagos = [(m, round(x, 2)) for m, x in (("Efectivo", max(ef, 0.0)), ("Tarjeta", tj),
                                                ("Transferencia", tr)) if x > 0.004]
        if not pagos:
            pagos = [("Efectivo", total)]
        metodo = "Mixto" if len(pagos) > 1 else pagos[0][0]
    efectivo = next((x for m, x in pagos if m == "Efectivo"), 0.0)
    recibido, cambio = total, 0.0
    if efectivo > 0:
        recibido = efectivo
        txt = (recibido_txt or "").strip()
        if txt:
            recibido = parse_float(txt)
            if recibido is None or recibido + 1e-9 < efectivo:
                raise ValueError(("Efectivo insuficiente",
                                  "El efectivo recibido es menor al efectivo que falta por cobrar."))
        cambio = round(recibido - efectivo, 2)
    return pagos, metodo, recibido, cambio


def devolucion_disponible(venta_id):
    """-> [(artículo, piezas que todavía se pueden devolver)] de una venta."""
    out = []
    for it in query("SELECT * FROM venta_items WHERE venta_id=?", (venta_id,)):
        dev = query("SELECT COALESCE(SUM(-cantidad),0) d FROM venta_items WHERE ref_item_id=?", (it["id"],))[0]["d"]
        out.append((it, max(it["cantidad"] - dev, 0)))
    return out


def registrar_devolucion(venta_id, cantidades, metodo, motivo, reponer, usuario_id):
    """Devuelve piezas (o cancela la venta si se devuelve todo). Se guarda como una venta en negativo,
    en la caja abierta, para que el panel, los reportes y el corte de caja cuadren solos.
    cantidades = {id_del_artículo: piezas}.  -> (True, folio_de_la_devolución) o (False, mensaje)."""
    caja = caja_abierta()
    if not caja:
        return False, "Abre la caja primero: el reembolso sale de la caja del turno."
    c = conn()
    try:
        c.execute("BEGIN IMMEDIATE")
        v = c.execute("SELECT * FROM ventas WHERE id=?", (venta_id,)).fetchone()
        if not v or v["tipo"] != "venta":
            rollback(c)
            return False, "Solo se pueden devolver ventas."
        total = costo = 0.0
        lineas, restante = [], 0
        for it in c.execute("SELECT * FROM venta_items WHERE venta_id=?", (venta_id,)).fetchall():
            dev = c.execute("SELECT COALESCE(SUM(-cantidad),0) FROM venta_items WHERE ref_item_id=?",
                            (it["id"],)).fetchone()[0]
            disp = it["cantidad"] - dev
            n = int(cantidades.get(it["id"], 0))
            if n < 0 or n > disp:
                rollback(c)
                return False, f"Cantidad inválida en «{it['nombre']}» (disponible para devolver: {disp})."
            if n:
                lineas.append((it, n))
                total += it["precio"] * n
                costo += it["costo"] * n
            restante += disp - n
        if not lineas:
            rollback(c)
            return False, "Indica cuántas piezas se devuelven."
        total, costo = round(total, 2), round(costo, 2)
        tipo = "cancelacion" if restante == 0 else "devolucion"
        rid = c.execute(
            "INSERT INTO ventas(fecha,usuario_id,caja_id,metodo_pago,total,costo_total,recibido,cambio,tipo,ref_id,motivo)"
            " VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (now(), usuario_id, caja["id"], metodo, -total, -costo, 0, 0, tipo, venta_id, motivo)).lastrowid
        c.execute("INSERT INTO venta_pagos(venta_id,metodo,monto) VALUES(?,?,?)", (rid, metodo, -total))
        for it, n in lineas:
            c.execute("INSERT INTO venta_items(venta_id,producto_id,nombre,cantidad,precio,costo,ref_item_id)"
                      " VALUES(?,?,?,?,?,?,?)", (rid, it["producto_id"], it["nombre"], -n, it["precio"],
                                                 it["costo"], it["id"]))
            if reponer and it["producto_id"]:
                c.execute("UPDATE productos SET stock=stock+? WHERE id=?", (n, it["producto_id"]))
        c.execute("COMMIT")
        return True, rid
    except Exception as ex:
        rollback(c)
        logger.exception("No se pudo registrar la devolución")
        return False, f"No se pudo registrar la devolución: {ex}"
    finally:
        c.close()


class DevolucionModal(Modal):
    """Ventas > Detalle > Devolver / cancelar."""
    def __init__(self, page, venta_id):
        super().__init__(page, "Devolución o cancelación", 660, 660)
        self.page, self.vid = page, venta_id
        v = query("SELECT * FROM ventas WHERE id=?", (venta_id,))[0]
        self.title_label(f"Venta {venta_id:06d}  ·  {money(v['total'])}")
        ctk.CTkLabel(self, text="Escribe cuántas piezas se devuelven. Para cancelar toda la venta pulsa «Devolver todo».",
                     font=("Segoe UI", 12), text_color=GRAY, wraplength=590, justify="left").pack(anchor="w", padx=28)
        zona = ctk.CTkScrollableFrame(self, fg_color=SURFACE_ALT, height=210, corner_radius=10)
        zona.pack(fill="x", padx=28, pady=(8, 6))
        zona.grid_columnconfigure(0, weight=1)
        self.filas = []
        for i, (it, disp) in enumerate(devolucion_disponible(venta_id)):
            ctk.CTkLabel(zona, text=f"{it['nombre']}  ({money(it['precio'])})", font=("Segoe UI", 13),
                         text_color=DARK, anchor="w").grid(row=i, column=0, sticky="w", padx=8, pady=4)
            ctk.CTkLabel(zona, text=f"disponible: {disp}", font=("Segoe UI", 12), text_color=GRAY
                         ).grid(row=i, column=1, padx=8)
            e = ctk.CTkEntry(zona, width=70, height=34, justify="center", font=("Segoe UI", 14))
            e.insert(0, "0")
            e.grid(row=i, column=2, padx=8)
            if disp <= 0:
                e.configure(state="disabled")
            self.filas.append((it, disp, e))
        btn_light(self, "↩  Devolver todo", self.todo, width=170).pack(anchor="e", padx=28)
        ctk.CTkLabel(self, text="Reembolso en", font=("Segoe UI", 12, "bold"), text_color=GRAY
                     ).pack(anchor="w", padx=28, pady=(8, 2))
        self.pago = ctk.CTkSegmentedButton(self, values=PAGOS, height=36, font=("Segoe UI", 13, "bold"),
                                           selected_color=PRIMARY)
        self.pago.set(v["metodo_pago"] if v["metodo_pago"] in PAGOS else "Efectivo")
        self.pago.pack(fill="x", padx=28)
        f, self.motivo = self.field("Motivo (opcional)", "")
        f.pack(fill="x", padx=28, pady=(8, 0))
        self.repo = ctk.CTkCheckBox(self, text="Regresar las piezas al inventario", font=("Segoe UI", 13))
        self.repo.select()
        self.repo.pack(anchor="w", padx=28, pady=(10, 0))
        ctk.CTkLabel(self, text="🖨  Se imprimen 2 comprobantes: copia del cliente y copia del negocio "
                                "(con firmas, para conservarla).", font=("Segoe UI", 12), text_color=GRAY,
                     wraplength=590, justify="left").pack(anchor="w", padx=28, pady=(8, 0))
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(pady=14)
        btn_light(row, "Cancelar", self.destroy, width=130).pack(side="left", padx=6)
        btn(row, "Confirmar devolución", self.confirmar, color=RED, hover="#B91C1C", width=210).pack(side="left", padx=6)

    def todo(self):
        for it, disp, e in self.filas:
            if disp > 0:
                e.delete(0, "end")
                e.insert(0, str(disp))

    def confirmar(self):
        cant = {}
        for it, disp, e in self.filas:
            try:
                n = int((e.get() or "0").strip())
            except ValueError:
                return toast(self, f"Cantidad inválida en {it['nombre']}", "error")
            if n < 0 or n > disp:
                return toast(self, f"{it['nombre']}: máximo {disp}", "error")
            if n:
                cant[it["id"]] = n
        if not cant:
            return toast(self, "Indica cuántas piezas se devuelven", "warn")
        ok, res = registrar_devolucion(self.vid, cant, self.pago.get(), self.motivo.get().strip(),
                                       bool(self.repo.get()), self.page.app.user["id"])
        if not ok:
            return alert(self, "No se pudo devolver", res, "warn")
        try:
            open_file(build_ticket(res))          # siempre se imprime: lleva firmas de control
        except Exception:
            logger.exception("No se pudo imprimir el comprobante de devolución")
            toast(self, "La devolución quedó registrada, pero no se pudo imprimir. Reimprímela desde Ventas.", "warn")
        self.destroy()
        self.page.app.refresh_pages(("dashboard", "inventario", "ventas"))
        self.page.load()
        toast(self.page, f"✅  Devolución registrada  ·  Folio {res:06d}", "ok")


# ------------------------------------------------------------------ LICENCIA (permanente, atada al equipo)
# La clave pública la genera el programa generador_licencias.py (opción 1) y se pega aquí UNA sola vez.
# Con esta clave el programa solo VERIFICA licencias; no puede crearlas. La clave privada nunca va en el programa.
LICENCIA_CLAVE_PUBLICA = "wd/t2/NIrMs2jbrQAh+8Lu9KYMZbr12UaS8QDJn60p0="
LICENCIA_PATH = DATA_DIR / "licencia.key"
LICENCIA_CLIENTE = ""   # se llena al arrancar con el nombre del cliente licenciado
LICENCIA_CONTACTO = "Contacta a tu proveedor para activar tu licencia."


def codigo_equipo():
    """Código de esta computadora (ej. A1B2-C3D4-E5F6-7890). Se genera a partir del ID de Windows."""
    import uuid
    raw = ""
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
                                winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
                raw = str(winreg.QueryValueEx(k, "MachineGuid")[0])
        except Exception:
            raw = ""
    if not raw:
        raw = str(uuid.getnode())
    h = hashlib.sha256(("PV-LIC|" + raw).encode("utf-8")).hexdigest().upper()[:16]
    return "-".join(h[i:i + 4] for i in range(0, 16, 4))


def _b64u_dec(s):
    import base64
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def licencia_validar(texto):
    """-> (True, nombre_del_cliente) si la licencia es válida para ESTE equipo; si no, (False, motivo)."""
    if LICENCIA_CLAVE_PUBLICA.startswith("PEGA"):
        return False, "Falta configurar la clave pública en el programa (uso interno del proveedor)."
    try:
        import base64
        import json
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        texto = "".join(str(texto).split())
        payload_b64, firma_b64 = texto.split(".")
        payload, firma = _b64u_dec(payload_b64), _b64u_dec(firma_b64)
        Ed25519PublicKey.from_public_bytes(base64.b64decode(LICENCIA_CLAVE_PUBLICA)).verify(firma, payload)
        datos = json.loads(payload.decode("utf-8"))
    except Exception:
        return False, "La licencia no es válida. Revisa que la copiaste completa."
    if datos.get("m") != codigo_equipo():
        return False, "Esta licencia pertenece a otra computadora."
    return True, str(datos.get("c", ""))


def licencia_actual():
    try:
        return licencia_validar(LICENCIA_PATH.read_text(encoding="utf-8"))
    except OSError:
        return False, ""


def pedir_licencia():
    """Ventana de activación. Devuelve True si el usuario activó una licencia válida."""
    resultado = {"ok": False}
    ctk.set_appearance_mode("light")
    win = ctk.CTk()
    win.title(f"{APP_NAME} · Activación")
    win.geometry("640x470")
    win.resizable(False, False)
    ctk.CTkLabel(win, text="Activar licencia", font=("Segoe UI", 24, "bold"), text_color="#111827"
                 ).pack(pady=(24, 2))
    ctk.CTkLabel(win, text="1) Envía este código de equipo a tu proveedor.\n"
                           "2) Pega aquí la licencia que te regrese y pulsa Activar.",
                 font=("Segoe UI", 13), text_color="#4B5563", justify="center").pack(pady=(0, 14))
    fila = ctk.CTkFrame(win, fg_color="transparent")
    fila.pack()
    codigo = ctk.CTkEntry(fila, width=330, height=44, font=("Consolas", 18, "bold"), justify="center")
    codigo.insert(0, codigo_equipo())
    codigo.configure(state="readonly")
    codigo.pack(side="left", padx=(0, 8))
    aviso = ctk.CTkLabel(win, text="", font=("Segoe UI", 12, "bold"), text_color="#16A34A")

    def copiar():
        win.clipboard_clear()
        win.clipboard_append(codigo_equipo())
        aviso.configure(text="✅ Código copiado", text_color="#16A34A")
    ctk.CTkButton(fila, text="Copiar", width=90, height=44, command=copiar).pack(side="left")
    ctk.CTkLabel(win, text="Licencia:", font=("Segoe UI", 12, "bold"), text_color="#4B5563"
                 ).pack(anchor="w", padx=40, pady=(16, 2))
    caja = ctk.CTkTextbox(win, width=560, height=90, font=("Consolas", 11))
    caja.pack()
    aviso.pack(pady=(8, 0))

    def activar():
        txt = caja.get("1.0", "end").strip()
        ok, info = licencia_validar(txt)
        if not ok:
            return aviso.configure(text=info, text_color="#DC2626")
        try:
            LICENCIA_PATH.write_text("".join(txt.split()), encoding="utf-8")
        except OSError:
            return aviso.configure(text="No se pudo guardar la licencia en esta computadora.", text_color="#DC2626")
        resultado["ok"] = True
        win.destroy()
    botones = ctk.CTkFrame(win, fg_color="transparent")
    botones.pack(pady=14)
    ctk.CTkButton(botones, text="Activar", width=180, height=44, font=("Segoe UI", 15, "bold"),
                  command=activar).pack(side="left", padx=6)
    ctk.CTkButton(botones, text="Salir", width=120, height=44, fg_color="#6B7280", hover_color="#4B5563",
                  command=win.destroy).pack(side="left", padx=6)
    ctk.CTkLabel(win, text=LICENCIA_CONTACTO, font=("Segoe UI", 11), text_color="#6B7280").pack()
    win.mainloop()
    return resultado["ok"]


# ------------------------------------------------------------------ DATOS DEL NEGOCIO (los captura el cliente)
def _leer_negocio_db():
    """Lee los datos del negocio directo de la base de datos. {} si todavía no existen."""
    if not DB_PATH.exists():
        return {}
    try:
        con = sqlite3.connect(str(DB_PATH), timeout=5)
        try:
            filas = con.execute("SELECT clave, valor FROM config WHERE clave LIKE 'neg_%'").fetchall()
        finally:
            con.close()
        return {k: v for k, v in filas}
    except sqlite3.Error:
        return {}


def cargar_negocio():
    """Aplica al programa el nombre, giro, dirección y teléfono guardados. False si aún no se han capturado."""
    global APP_NAME, SUBTITLE, NEGOCIO_NOMBRE, NEGOCIO_DIRECCION, NEGOCIO_TEL, LOGIN_FOOTER, _LOGO_B64
    d = _leer_negocio_db()
    if d.get("neg_listo") != "1":
        return False
    nombre = (d.get("neg_nombre") or "").strip() or NEGOCIO_NOMBRE
    APP_NAME = NEGOCIO_NOMBRE = nombre
    SUBTITLE = d.get("neg_subtitulo") or ""
    NEGOCIO_DIRECCION = d.get("neg_direccion") or ""
    NEGOCIO_TEL = d.get("neg_tel") or ""
    LOGIN_FOOTER = f"{nombre} · RamSoftware 2026 ©"
    _LOGO_B64 = None            # que el ticket vuelva a leer el logo
    return True


def guardar_negocio(nombre, subtitulo, direccion, tel, logo_origen=None, quitar_logo=False):
    set_cfg("neg_nombre", nombre.strip())
    set_cfg("neg_subtitulo", subtitulo.strip())
    set_cfg("neg_direccion", direccion.strip())
    set_cfg("neg_tel", tel.strip())
    flag = DATA_DIR / "sin_logo.flag"
    propio = DATA_DIR / "logo_propio.flag"
    if quitar_logo:
        flag.write_text("1")
        propio.unlink(missing_ok=True)
        for n in ("logo.png", "logo_panel.png", "icono.png"):
            (DATA_DIR / n).unlink(missing_ok=True)
    elif logo_origen:
        from PIL import Image
        im = Image.open(logo_origen).convert("RGBA")
        im.thumbnail((600, 600))
        for n in ("logo.png", "logo_panel.png", "icono.png"):
            im.save(DATA_DIR / n, "PNG")
        flag.unlink(missing_ok=True)
        propio.write_text("1")
    set_cfg("neg_listo", "1")
    cargar_negocio()


def construir_form_negocio(parent, valores, al_guardar, al_cancelar=None, texto_cancelar="Cancelar"):
    """Formulario de los datos del negocio. Sirve para la pantalla de primer uso y para Configuración."""
    estado = {"logo": None, "quitar": False}
    campos = {}
    for clave, etiqueta, ejemplo in (("nombre", "Nombre del negocio *", "Ej. Abarrotes Don Pepe"),
                                     ("subtitulo", "Giro o lema (opcional)", "Ej. Abarrotes y novedades"),
                                     ("direccion", "Dirección", "Calle, número y colonia"),
                                     ("tel", "Teléfono", "10 dígitos")):
        ctk.CTkLabel(parent, text=etiqueta, font=("Segoe UI", 12, "bold"), text_color=GRAY
                     ).pack(anchor="w", padx=36, pady=(8, 0))
        e = ctk.CTkEntry(parent, height=38, font=("Segoe UI", 13), placeholder_text=ejemplo)
        e.pack(fill="x", padx=36)
        if valores.get(clave):
            e.insert(0, valores[clave])
        campos[clave] = e
    ctk.CTkLabel(parent, text="Logo (opcional)", font=("Segoe UI", 12, "bold"), text_color=GRAY
                 ).pack(anchor="w", padx=36, pady=(10, 0))
    fila = ctk.CTkFrame(parent, fg_color="transparent")
    fila.pack(fill="x", padx=36)
    info_logo = ctk.CTkLabel(parent, text="", font=("Segoe UI", 12), text_color=GRAY)
    aviso = ctk.CTkLabel(parent, text="", font=("Segoe UI", 12, "bold"), text_color=RED)

    def elegir():
        ruta = filedialog.askopenfilename(parent=parent, title="Elegir logo",
                                          filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.bmp *.gif")])
        if ruta:
            estado["logo"], estado["quitar"] = ruta, False
            info_logo.configure(text="Logo: " + os.path.basename(ruta))

    def quitar():
        estado["logo"], estado["quitar"] = None, True
        info_logo.configure(text="Se quitará el logo al guardar")
    btn_light(fila, "🖼️  Elegir imagen…", elegir, width=170).pack(side="left")
    btn_light(fila, "Quitar logo", quitar, width=120).pack(side="left", padx=8)
    info_logo.pack(anchor="w", padx=36, pady=(4, 0))
    aviso.pack(pady=(6, 0))

    def guardar():
        if not campos["nombre"].get().strip():
            return aviso.configure(text="Escribe el nombre de tu negocio.")
        try:
            guardar_negocio(campos["nombre"].get(), campos["subtitulo"].get(), campos["direccion"].get(),
                            campos["tel"].get(), estado["logo"], estado["quitar"])
        except Exception:
            logger.exception("No se pudieron guardar los datos del negocio")
            return aviso.configure(text="No se pudieron guardar los datos. Revisa la imagen del logo.")
        al_guardar()
    fila2 = ctk.CTkFrame(parent, fg_color="transparent")
    fila2.pack(pady=(8, 16))
    btn(fila2, "Guardar", guardar, width=170, height=42).pack(side="left", padx=6)
    if al_cancelar:
        btn_light(fila2, texto_cancelar, al_cancelar, width=150, height=42).pack(side="left", padx=6)


def pedir_datos_negocio():
    """Pantalla de primer uso: el cliente captura los datos de su negocio. Se puede omitir y se vuelve a pedir."""
    ctk.set_appearance_mode("light")
    win = ctk.CTk()
    win.title(f"{APP_NAME} · Datos de tu negocio")
    win.geometry("600x700")
    win.resizable(False, False)
    ctk.CTkLabel(win, text="Datos de tu negocio", font=("Segoe UI", 24, "bold"), text_color="#111827"
                 ).pack(pady=(22, 2))
    ctk.CTkLabel(win, text="Aparecerán en tus tickets y reportes.\nPodrás cambiarlos después en Configuración.",
                 font=("Segoe UI", 13), text_color="#4B5563", justify="center").pack(pady=(0, 6))
    construir_form_negocio(win, {}, win.destroy, win.destroy, "Omitir por ahora")
    win.mainloop()


class NegocioModal(Modal):
    """Configuración > Datos del negocio."""
    def __init__(self, app):
        super().__init__(app, "Datos del negocio", 520, 690)
        self.title_label("🏪 Datos del negocio")
        d = _leer_negocio_db()
        valores = {"nombre": d.get("neg_nombre") or NEGOCIO_NOMBRE, "subtitulo": d.get("neg_subtitulo", ""),
                   "direccion": d.get("neg_direccion", ""), "tel": d.get("neg_tel", "")}

        def listo():
            toast(app, "Datos guardados. El panel se actualiza al volver a abrir el programa", "ok")
            self.destroy()
        construir_form_negocio(self, valores, listo, self.destroy)
        self.bind("<Escape>", lambda e: self.destroy())


if __name__ == "__main__":
    cargar_negocio()
    if not instancia_unica():
        sys.exit(0)
    ok_lic, cliente_lic = licencia_actual()      # sin licencia válida no abre el sistema
    if not ok_lic:
        if not pedir_licencia():
            sys.exit(0)
        ok_lic, cliente_lic = licencia_actual()
        if not ok_lic:
            sys.exit(0)
    LICENCIA_CLIENTE = cliente_lic
    recover_if_corrupt()
    init_db()
    if not cargar_negocio():          # primer uso: el cliente captura los datos de su negocio
        pedir_datos_negocio()
    auto_backup()
    unificar_etiquetas()
    SERVIDOR_MOVIL = crear_servidor_movil()
    if SERVIDOR_MOVIL and get_cfg_text("movil_activo", "0") == "1":   # solo si lo dejaste encendido
        try:
            SERVIDOR_MOVIL.iniciar()
        except OSError:
            logger.exception("No se pudo encender el servidor del celular")
    App().mainloop()

