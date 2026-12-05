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
                                 placeholder_text="🔍  Escanea o escribe el nombre y Enter")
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
        btn_light(bar, "✏️ Cantidad", self.edit_qty, width=120).pack(side="left", padx=3)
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
                              placeholder_text="🔍  Buscar por nombre o código en esta temporada…")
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
                                   placeholder_text="🔍  Escanea el código o escribe para buscar…")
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
                                   placeholder_text="🔍  Escanea el código para dar entrada, o escribe para buscar…")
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
                                   placeholder_text="🔍  Escanea el código o escribe el nombre…")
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
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAWv0lEQVR42s1baXRd1XX+9jnn3vvek96TZEnWZFuWZzyEyYSEIZik"
        "hCSEZDWNVCdkalnFTZvQNDSdKEgKpSSLDiSloaGZKCHQp0ICTYshC4gNJLZjYxvXE9jCtmzN85vvPefs/nhPsmTLQh6U9K6lpSdb"
        "7927v7P3/r79nSPC2V/UGI+LtqYmAwDFxdWVn7nn3o+TUFc5Sl1WUjl3sXJdz1rDjuPS6MBAV2pk8H+FUpte27Tx2Zfjj70GAMws"
        "Wlpa0NraavEbvOisfpuZGAAR8U0bvrJ08ZpLbouWlnyyqq62dm5VJVxHgq1GNptD54k+ZHM+lOPAcT0YrZFJJhLJ0aGfD3Ydf/B7"
        "d335eQBobGyUbW1t5v89AM3NzaKwWnTrV7/5pdqlS+5uWLa8tLw0gnBIWSmIjbWCGeR5Djq7BvDGG8eglGRmyyQES6GkEwohl05j"
        "qLf7sTd2bfvzZ/7l/s54nGVTE/1GQFBnE3x9fX3pzXfc82+LVq76+ML5lSguDmuApbVWWEsQgiAFQWuLZDIDIgIRESAIDGgdsE4G"
        "VghBtYuW3hIuKlrnOe5nmproxbPIBIo3QlSuBK1bdx0QTdKOHUCicwd/ax94ZRu4FbAXMAOYQIIXrF5dtv5LLU8vXX3RtTVVZdp1"
        "lLSWSQiCkAJGawSBxuhoGoNDCQwNjYLoTB/PgIV2IxGVToxk3ty+9ZbHvv43P76uuVltam3VU74jDolGWCLw2z2xIOCJ/4Dcuxfc"
        "2jo9GDR9yTMBoJtv3hBa/tH3b1x80fJrG+aXa6kchXwvwGgijeHhBEZGRjmbzVmtQcwWUsoJH8NERGKKzzeO68lsKpnb+eLzNzz9"
        "r/e/3BiPy7EGCwDxOOT69TC2EMY1a1DWdFPt5auWurUX16s55SWy6GhnLti9b6h349Zs5+ZXc4f39uHw+PsbIfeuPDMQ0wIw9jB/"
        "/I/f+9bSy9Z+fn5NiY5FixQApNMZnOgcwNDgCPxAGy8Uksp1wdaMLzIAkBAgIuQyactsiUjQqSCEIkVypL/nyNZnf3rl848+1Ect"
        "LYTWVuY4BDXBAKDN3234nfI54ncXz3XXacMVRWECIgS4BPgMJDVGUozhkWzy9YPpI7v3p5/8xf9mnnx2B/bkmy1kWxvMjAEYC/4z"
        "f/P3H1m69oqnq6vn6Ib6GmUto69vCMeOdSHnGyhHmXBRsRwd7B/IplLPH92753/mr1y1r7yqJti1+WcLYqXlV8+pnXdzbE7FaiEE"
        "At+3p2YDszWRaIk8snf3j/75T37vlsZ4XP7n7zYZZuBH99bccM0VsXvmVcorydNAWgNMABwLsIUFQxCBIEAkoAgQQLo/g5e2DCZ3"
        "7M/ED56ge3/0Qq6dmyHolEw4EwDEzLj6ox8tvvojn90yd/78lYvrK21pWYk4crQbHR09EARWjsMkpRjs7vzhoV/9qvmph77WfobP"
        "C3+u+R9uXXDR6vuKSkqL/UzakhBiYhoIpaw1RrbveOW3vnfPnS8A16k9T3Tcs7jB+4twkSakyNrwPBaxxQLZHvDwPiLhjKcaM0AA"
        "WwZAYOGShWF18OAInnt1eOBYD9/xD09mHzkVhClZIB6PCyIyn7n7/o9X1M1b6eeyhknKYx096DjeAyGIlVJsjBFHX9/5pX+784vf"
        "yLPFS2rfqj5e2djIALCvrY0aAaxfvz7zg9Y7Hvzw52/fuvb6m34SjpbWBtmMxVgmEJHWGrFYDKpy3p8DeKX96ROPNiyPNGI0ba2e"
        "x9RwvRDF9YAqBuf6gWQ7YAKABABGod+OFRixz4IAXr6q1AopyjdvHfrBXbe49dTqfzXeCNlUKIcpAWhsbLQAUL1g4WeFFGxzjP37"
        "3wIzQwoBEJikFEf2vNbynTtv/0acWe5taeHW1utP6+BthYy67dvfVg9v2PArR3g3X3L9B37mhcOlge8zEREzw1VKHj5+HLv6kte8"
        "/Pg7X2pYNPpuO5w2mHOZEHUfIKgIYHJA6hhocCfY+GAIsGUGACEmZ/MYIJxjuXR5zPoBw3l9qPXOT7jJpsf9f4zHIZuaYNQUpC+I"
        "yH7wc3+8JlQce5fO+QRmgTyng8EmHC6WPcfaX/3OX9/eGmeWTUT2ZNubmlAe3rAhuO3b252HN6x9LVZdc/fKtVc9SIBlgJSU6BsZ"
        "xMtvnsD6hj2Ray5OvduO+FaUXyIx7yaAJJA8CgzsAEYOgHUK5HiAFJYEBADYjLWi8PpUIDhgseqiEh4YzJlkJv31L/y2t6upKfdi"
        "czPEaW9oXrdOAMCadb91VUlFpWe01jRG6MwshaR0cjQ4enDPXUSEtrY2vE3w49fDGy7XjfG43Pjg138w2t93wIsUCWK22mjs7uhB"
        "XXgIty7bxkgmLYoWCNR9KJ/iva8C7Y8CA68BNgCFIkgmA9t1PCkO7E8EvV25fhEVAnyG58j3BbpkTRmqyh1VP5ceeNc8hFtawKcB"
        "0LJunQWARH/vZcivOE2A0yrPE34mczB+/z2b77ZWTOTsGeguXrm3knp6elL9Xcd/aIxhqRR3DQ2gO6Fxy5I9qCgeIWNcISqvAJwo"
        "0LcF6HwOsAYsQ4ASeOONEX72hR7xxDM9u++4v+Pa1odPrD16xH8GHhGmUIFEAGtGrMyVCxcU6bkxsebG6yOfIJoCACGEBQDHCy+y"
        "xoAmMEVhEMJgT+dmEJlVbW109ur75xYAJXr6NrI1BDby2GASdeERfl/NIWYNkFcKRJeDU0fB3S8BMgQmAVKM3t4cb9k+RF0D+sS2"
        "w+rG/9mBrd96Knt04U2HPjHQFxxAWAgwT63+LGPhvJDwXOI5UfwRADmVOkNzc7MoKa9cYI0Gn0aVhJH+wZ1gPqfho6WlhQFwrHph"
        "RyaRGAEIA6mAV5T209ziYWINiEg1oDzQwC6QyeXLoHC/9iMJIyUwnKHvPPFiqufbt8Hh7Zc7ANL7j+kfFZacp8wCwygr8yha7JIA"
        "r/6da0NXiqkect+qVeQVF5VYOzWQjusE5zuF/fTJH+oglx4dzmWRCwJcWt6dLzY2gFcJqCiQOjIpeDCQzWqWBDSUyz3NzRCdNWC0"
        "77DxOOTRHu6D4TPrGwaEI6iy3DVFYXhXr5RTAwAAbKw584xg6XwBiMVKoKQSvjaw1mJRdBDEnO/4mS6g75dAkMj/PF6fQPXcMAWa"
        "caTfvKO1FfbmWhBWrpRNTTDvWibfDYemb8rMKIm5cB1CTuNSMc2YdN5BTn+NAAC01rDWoiKULiyRCyQOAceeAow/WehoxqKGqKys"
        "8Dji2T+YH0bt2g0IaPU+/+kHam6ornGakGMGQ0zrASiQsUAusLUKv+HLMoPBkGJCuZHCpIlq/JcB1xV0/dUVtqZypKa2IrexN+38"
        "5XXvjK1ZVq/ujIRFCD7zTBdPiBkaImfjKzQ3n37z1tbxSM6YmlntnELcZ7iLYXieEhdfXM4XX4Y1sPhvKAI042yCL1QDnxMAUkIw"
        "N8odO4YEM1gI2LE+NSHYU2Up7N0QQBMxN/PNn9whAEAWxuXOdBTvmCHUzAxoEJkC5+tC2s8w+EzWsiRAEnqmBKB3717CpXOnvj8B"
        "/SMqTdRmgHELSwEoAcCfeH/53NI50mVLlgSLbdtGh3e0ZxMADLViFK2F6QBfTLzjRuZQxIEUEm+OVuADMxOU+ShprC2epbspCAND"
        "PrQBomHaryaPARAt664TWNdi731m8+krCSY/YHxk9d7Gv3qs7prK8pIl9QsiNX7A4ZxvwwBgLMeISYLAzCyI6lJSICsEmeKoTPQN"
        "BMPdXYmOtwa3DO6N3BjLkISSAnuGqmC1MxWFXzgHWABBWvPgkC+TOQ5ea7evqkItUL7Tkm1t3WQBcu758YsKcE4FQKQzFu+53PvY"
        "0sq5gA4D1kABiPDJRjWphgVFJq5OVV0YVQscXKyjOL6XYXIhVMcU7Rmci/3DNVhV3gGrXYgLDAQzQI5Ab2eGE8kAgRZ7Hnku86pq"
        "boYgggUIX/tS1aqPfqDiluJo6NrHe5OV2cCDJEx6FCIgldYWo5o1axDbiWq5AObJtKRTJCOTZQWNpNbQxkpHSlTFinFkwMfTx9Zg"
        "VXnHLFKOxf5DKQZB9CXs9wEEqrUV9vevR/0X/mjZ15YsK/54tNxRIAlvWCDjT11bRJQfj5lOc36nMIJPk9Jjo7UgwBqL6tJyVBQN"
        "4Kcdy/DBur24tOoIbBCCIHvhVt+T6DiSsL19adk3gv3P/SLzKDNI/Pufeku+8ofzNl66rmJ9NKyUTWgTjGqTX0o+tQRAsCDwBeNO"
        "ywbRcBgLyucgGzC+uf86pHNhCOmDmS5M8JKQS+T4V68P21QOfPiE+fKOdoy0NUGIynLZvGJldAWGra81g4ikIJIBewjYKZSxAYFh"
        "WCFnw9B8/vKBQcjZEDQ7MNZgcdVcLJjjYWd/Je7bcyOSJgIQn+vMNSl4a5lf3jpokwmtjvXau771X7mNzddBNbXBCAB1ucG0tYAS"
        "ArBMEOTjqooXUe71w7JAUpdAs4uQTOOd5a9gafE+WOuAYM9h1RmGJcJqFNdU/AwlzjC0VQgwByvq34H5pRL7u110d+bAxADRWYPA"
        "fLLp6UDrV7b00/HurOzo57//28ey98bjkK2boAGAnrsv+vzaZfIGUTbHltRVCBIEaxiCMsjoUnTn6pDWMXgyi3K3B2VeF8AKluV5"
        "pj+DhI+EX4E+vxZpHYYjGI7tRaR3F/RgH5ziYsytLQV5DmA4b6DNkOuhiAf7s7R79wD2HPbT3UP4s/sezzzU3AxREGucFzAEIkEY"
        "PtEPP5FGcVUZQiXFsKIYYS+HBm8/wAUvnh1oE8o/PJ1vbRKMCSGqhhF1+wCy+a4gXWBOLVK9EfQeHcALL/eivCKC5YuKEImoMfv7"
        "zM4XAYmE5gOHErRrX0L3DOj/7BxS9z30X6nXC0boJP9SnRQJAtlEGtlkBk7IQzgWhooWww25EG4xSOa7tnIKUpQZYORtuLdV+hO4"
        "gKgAHkERwHDB1gUzYHwNnc4iyCZg0ml09GgcPhGg/cQwTnSm8aH3VUNImvI+zAApQldXxr6ydUAc7gwObt+vP/XkL/R2IId4Y94F"
        "nnZ3mKQAGAiyOfipDNAzDKUkhKPgRjwoz4EMuVCOgnBkfvdX5b8LdeaSoALdsbVgY/OvtYHWBtY3CNJZ+NkAJufDagNjDBxJ0AHD"
        "dfICPzA4vRcQYMwEX4uAbM6y1haeS4ef/IXezgzR1ARqmmJb7PR9AR7neQhHgZlhjIHRBkEmm38AZggpIKTMr6bKzyBCimlX31oL"
        "WAZbBhfAMMYW+KCgpcb0gaNAxCCy40FPLLmx7p5K5DA6kkVNXck4OkQF+8vCbW6GAMBtbWfOTTXNzvA4GOMPVxi3mDm/imAgwNvn"
        "P0+IgDAe8Mms4clvn67Qxz6KGYM9ifzy09RdtrUVtqVl+jFJnQVxAxON9wmBnEkCTpVdpxXuuapaYxH4Gm7ImZIdhJiZWrtwjtDs"
        "DXHTewPW5p0NJpAkJBM+a83sShwFgA0boDAhT2cPgAIGzJPBGKvJ2bwYgFAEP6Vx6FhWpnOgne32SQCoqYH5tWQAF/SH53K+gRX+"
        "TWuCr2l2QSCCZcbW7YN2ZNQX3YN833f+O/dcQfTYWQeAAUhi+EZg8+4Q9r1VhJyvUFOZxnsuTqGuwiLQs5MJY/x//FjKth9LiYEE"
        "djY/mrmTubCXO9s9gAsah4nxyLNleHlnCRzFsAzsPhTGq7tj+GJjDy6qD5DzZy8TDBMLQUjncBQAowUCMzgtJi7E8rsO8NobCjsP"
        "RhAtMgiHLIpCFsURi2TGwaZdYWT9Aj9f+OwHa0ZdlSfmlDqIhu01ly5HLbXCTjJnZgsAIiDrW3T1A6IQYUHzwFrAUUBnn4uuQYYj"
        "Z4ktmOG4kta9p8ouqw9VNF3tPbX+qnBtgQrFrAEwpm+yOYLnBQh5GtrSBGnAsJZQFPZhrQFmabOJkM+ComIlLlpSrJfUqivXrsZX"
        "mYF4fPqbivO9MQEQUiASMlgyfyTv4hT0Uc6XKC/JYVHdSP5Ws8oEY2wAGMtwFC0GgMbG8TY1O03QWKDIA4pCDhpqhzCa9HD4RAxE"
        "wILqJC5d3oOisEV5zIGx5z5G89spbUUY6MvyvjeTajDF2e4R/RAAalkHAUDPGgBU2N9bWiehNeB5uuDlMaIRH9FIgIXVHmIRnDMV"
        "MgOek9cZp65nfjASGBjw+bmf92B4VPe80YmmbzwVbC7oAD27OoDyzS4WsZhfVYT2jTFIwRCCceBIKd53RQZLav1xFjjXXuO6Cqcc"
        "Mp1UyKmUtkFgZd8ofvmNp7KbOQ5JTTCzzgJjq6Ckxa6DESSSDqTM808uENh5IAI64+ml8x818qfALBbMC4vVy0u4rly87ysfcz9E"
        "TTC/FhpkAFISUllgxwEXQoybRfAci51vRNHR78JV5+fwziQXL7+sFMsawtH6Gvn05z8UukoIcMETmEUAGHCVxdFuBx29YYTck+LL"
        "cRgjSYkdBz04ZwNAoc4dRTPKCgLANm9e1FWF9JwYqRUN8g+YgXWYZQDG+H7TrhgSaReBFvCD/FfOl2BIbNpZgqGkgFJnp4PExJpn"
        "O4EK8s610acIfmZIRxIRsbV2HgCsa4GZVRpUAhhOEjJZi5ULhyHl5HonEALNOHxC4bKlGtrMrBkSAE/lP0kKwtCohjYM5ZAFj7E+"
        "Q5t8Zo0d+RzznSz/GgwRZkBIYCTFaJjXB9dhnHp+igTga0ZgPfiaZrbrS3l9URYlhD2BnG+RTBvsfzOBNWvnCGQsmAuFwhMMEUHw"
        "fcPWsnUlpQAAbRDAmdlAnFeDHqPAIkJFiUDIVYiE5aSvsCcRCytUleUnQZ5Z/LAWCDnAivmysAFL2LJrRL/yyujjRhBIESwXNuPH"
        "tsB8w4eOpMkwia5B+2MAaGt7uwwgOADsOcYPy0CRR7hiuYI2p4+7Y7rFkQxjZ64FqJAFVaXA2uUOjvdZVpLVvzzS8WfhyKJtl1yk"
        "/iniERnASkXWgHnLtgHV2ZOTXUP2gb97PPtYwROYVgsIKegtV0GAC0cMz8WgLOyTKMEQNPlLFb7rc9zpNhYoCbO+coWg6jIMf+qG"
        "iF376fYHnvnZyK2jaT4sJQmwVtu29Dqv7Uvx4S7+wl0/yP4p88z+wIoeuN1deu0K77kVC1TDQIIt2/EjwReEIXDuoDIVMjMSIpnK"
        "Mu85Enzy5jtTT/B2OLQWAQD5ZHOsMZXl9/YO+qmeJP3k/sezmwoq8O2O8J9smnd8LFT/kWvUgwur1YdjEYIxQCbHxhbseQby+7Sz"
        "ZOgUGhpPbBGuAxlyCdYCJ/rNmzvf1F/+7P3pn45ZXcxjJ1smXzPxAScBMPEN9/+h997r17i3ui5dVRkTC0Ne/gGYAW0ZvoZlm3da"
        "Ct4HESY4PWeSnlQ4BnxSvYz3cCJACijXye89jrnIHb0mzYxtb3WZn3z/pdQjT2/C8FRBx+OQjY1gtIGa2oC2Npiz7WPj53rGamZJ"
        "NSq/eXvk0sFRum5Ng3yX51B9LuDqilJRVFYsxrnX2JPuz3Qj6/imUD5YCMrzthSAHwAnBiyMRVfE5e4DHWarYXrhwFF/719+198/"
        "HuiEv/O50DbC+GtuBmEVaIopqui2DzqLPv3+0DwStLBrkOeHXK4pjdD80mJRWh6jsmwA8n0uOvWwIjPIc5B2FelMjnN9I7YvmcVQ"
        "Ms3HYxF6s7ZCHHtpV67nK9/NtqfT6D71vW1tEI0z/IvR8wVgUh21rCr8X+Pkk6DTMcrSeaiJuZATVp4DBdk7it6uLqRn0AuoIFyA"
        "vWCacJBhtq7/AxjtUue+4ckyAAAAAElFTkSuQmCC"
    ),
    "usuario_admin": (
        "iVBORw0KGgoAAAANSUhEUgAAAEAAAABACAYAAACqaXHeAAAYHklEQVR4nMWbeXxd1XXvv2ufc8+dJF1JtiTPNp6NmYwxMUOQMUND"
        "oYUEZDK+5GVoHn2fNLRNXl/SJLLLSz7vNXRIIWRsQpN+0iJBk/ACaZMUbEIcDARDwDbE4BgbPFuypDuec/Ze749zZctYsmTjvq7P"
        "50qydc7ea/32mteW8OZIAAW45ZJln4kdD/xg0+YX6//vRj7X1dVlent77fC/L19w1lUzOlqvCqP4gnSQmp9LpztymaCxUgsPV6N4"
        "v1N9KeV7m3fsObTh59u2/3x4n+5uzLp1x639pgU47Xe7u7vl7rvvzl+3dO63Cg3ZW3bsP/z+H/9qy3e6uroCYFhYhgUvQPPFFyx8"
        "d1M29/6UMRdm0infiKBIwogIge8T+B4p30MVqlFYi2K3daBc/mbP48/cC5QBA2cGhNMGoLu726xbt87devlFd7YVGv70SLHoImuf"
        "vO/xzW8F4jc8nrv2/LPfk017n8ilg4WqinWKc84CYkTEGBHPeBhj1PcMvue5lOeRSnleyvMQEY4Uy8/sOHDgtkee2/4kZwiE0wVA"
        "AL18/pS2pfMX7KiFUa5YqZLPBqYW2Z8p3F2q2D2FbNBerFY7GzLBTYgssM4SxzZWMCIio+1vRDBG8L1EC3zPU9946nnGZYPAHyhX"
        "+p/ftfeqX257eXM3mHVvEgRzOi91dWEAIcgv94xpsM4ZVTWVWqTZVOrq5mz2B60NwZMNufSP2pobPomwoBpFNoqdQ8QXETOa8ABO"
        "ldg6alFMtRZRrUUSxrGx1vmVWhgVctmWxdPavgGk9y5f7p2uDMN0Oi8LW872AK06W0FREQEB51SGKlV3pFiysbUcGSra/mLJVsPI"
        "CXgiE99PVYmspRZH1MKQahgSxXGqHIZxc0N++TtWLrv267/6VQS47u7uMQEdX5hTf17rP2evW770wrPaJz8SRlEwUC6r6rH1VFGR"
        "N+Vkj20qQso3pPwUge+7XCaQai18YV//0Lde7+9/8Ontu3YAnI5JnAqDw8Knbr1ixZ/kUv77jJFFcRx71qmEcYxzOt4ap01GwPf9"
        "JEqkfALPI3aKtW5wsFz+6n2/eOYOoHiqYXKiKind3d0C5N+7auX9M1sL/zuTSi0No8ivhpFUw+g/VHgApxDHMbG1WOsoVmquUqtZ"
        "Y2iaOqn5f3zo6ss2XLF0wZJ163BdXV3eRNedkAZ0dXV5vb299pbLLvzUWR2TvjBYqkblauhFNjKxPWM5yYTI9zyMEdQpnmfwPaO+"
        "59mGTMavRNGeF17dc+0vtr2yhQmGyYlogNx/f68tFArNzbncfwsj66LYek6tsf+fhQeIrSWMYmJnia0jtirWOr9Yrcb5dDBtyfQp"
        "96+YNm1SdzcwAfnGfaCrq8uowg3nLbo4lwlmhXGMqjPOOf5jlf7kpArWWqyzxM7inPpDlWpcaMguXrBg+ufXrcN111E4GY0PwPAP"
        "vi7KpHxAHQh6hqUXAWOOfWQCxqmAtQ7rFOscTvGqYewas5n3Lps3b/66desc48g44bhcjaLG42V+8xFOBLw6B2EEpQoUS1AqQxgm"
        "vx8PCKeJ8LF1WGsljCLNp4P82TMm3QDQ3dn55gDYcuCAANKQye5WVUQkYdwTzESOaayNDVgLg8VEp2Z0wKq3wNuvhd/pVGbPEKo1"
        "wdoJgGAdzjls/eNUcequBli7foM92bv+eIxubW9XQMvF6sFyEFALYxPaGOscehp2YAw4B0MlaGuBG660rDjPsmQueGl3NNuIa8KG"
        "p3zufcCjXIFUKrF7N4rfVRJNcE5RgwmjmKZc9tzOzk5fZMMbC7OJA6Ag9PS68+d1tDfms38jCnGcxGFrT90Jeh6UK5AODDe/LeaG"
        "1REdUzUJViFoOIIxo1x1TUhz3mPtXQGVqiAGchnFSJIXjCTrHMYIVhOfANpy8De/mQbs4iQh8aQmsLa7W0TQc2bM/nxLQ25xNYys"
        "Q41TPSXhTX2XwSGYOwvW3l7jQ+8J6ZikuBK4CgnacrzduyPC8vMdf/z+kFt/z3L58hhRpRrK0TVHknPHTCG2LpPJpdrG4+1k1iWA"
        "LuromLNq2cIXUsbkSrWQMIoljKMJRYFhJssVCFLC266Ied+NMZkmhy0LZgJOThUkC3gKEby43ecb3/PZvlvIpo83CSOC73uaDQJR"
        "ha2v71n1xIs7N3SB1zuiQXMcj2Nt3NXVZQBmT2te7huTj6xDVcWpO6nww+FMBCrV5LNsCdzxxyEfeV9EJqO4suBNMNSJgCuDHRRc"
        "VVi82PLZj9WYNVWphcevoWhShanDqZZLg+E+gF7GVtgxfcCBxPtTyORyxhg0tqqqMprjO6q6QBRDtSb4Hiye67h+taVzhYWU4srH"
        "AJoIDW810jTiIWhuh//6jpi/+HLqhOeTCABGtIZfOnAUm1MFoH3DBgXYPzS0b3JzIyIiLjH9E84tjiGMwVphUgtcfmHEdVc4Fi+x"
        "kAaGBFtOnOBEKBEAJKXHdnOgseB5oGW48DzLuYs8nttmyGWPmYIq6hkjpWp12/O7BvpPG4Deutd87IWXf7F4+pTdnjEzk4h9IgDN"
        "TbBwjuXCc5SLznXkMsrgoMfOHT5B4JjSHuNlFWoyfv6kYNKKC4UDe1NUawYxSkvB0tRswQo2Ai+nXHKB8uzWkS2K45YpjbPTyQEY"
        "pgWz2qeg0ky9kTdSAtVEne+4PWT6bAs1+Jd/beIXTzdQLMvRtHbO9JDrVxc5e1EF4nEQSClbt2V56JEGdr4eoC4RL59VVpxf4veu"
        "HiQbAJGwZK6Sy+obkyWJnaMxm3nrkrnTF2zb8fp2TicMdnd2egDLZs3qDFKmMYqtExHxjBy1R+ugtRlamhRV+NK3J/G9BwuEkTK5"
        "NaZtkiMTxGx7JcMXv97Gb3emIaWjOlHVRPgdO9N88ettbHslQyaImTzJ0docUwuV+3/cxLd7WpEgiQjTO2Ka8gkfw/JLUqjYbBBk"
        "VsyednVdljHlHFcD8oF/dsrzGXJVF8fWWKeoGoxxxDFMbRcyaSCG8xZFzJnRx1vOrzGlzYIKcaw8+1KOHa8GNDe6k1foDpryjus6"
        "h5g7O+SCRWV8X0CUfQc9Nj2XpinvJQFNIQiEKe1woA9SPkjdQ6mqGmMQZBHA0iSbPTUA1q5fb9eJUA6jWQ3Wok4lsopvIhqzylDV"
        "J7Yws8Ni8oobEq7sHIAAqn2G+zfk6RswXHZulYsuLnLRChIfYGXU8CcCWGHy5Ig1t/SBwJYtaX7xfIbWguOGS0rceFMRQqBmEm+c"
        "UjomK7a+ZuwED1BFrHVUIzsDoKunx40Vc8cEwBgzHIQKSbdTqYQeNy7fQ99QivUvthH4lhlTIInAgq0ZygPCn32thY0vZUh58O2f"
        "NXDHe4+w+tIyRKNncCPJRQIGHtmY47P/2EzshMjCI5vT/J+P9iepsNYTpBRMLjhi52NEmdQYcaQU4BuHoqiSP16WUeQckxHnhATN"
        "IQFiB4VsROfig/WCRshmlUVnxRAJCnhpZeOv0zy5PUN7wdHa6HACD2zMojUQw0mTKNX6M7XkHSfQ2uhoLzie3J5h46/TeOnEhyiA"
        "KK3NDiOKU+Hqc/ZTyEXErn4o6oojZTklANauWuUBpFPebmOgFolObS4zpRCTSSWVYGtBmdrmIK6rsMCRosH3k4QhtpDylDhOYvhE"
        "Mz+NhTiuv2sTYX1fOVI0R72dAFhobkpa5tkg5sLZ/XQ0VQljo54xBH6we6QspwTA+vr3KI62hbFFRGRyY4hnoNBosRbmzXQE2XqP"
        "qG7DKxZVCcRSqiZdo4GSx/zpFj/vcI6TgiCSJDR+3jF/umWglAxIS1UhEMuKRdVjPqQ+f24pgHiGKU0VOppiCrkIEZEwjrAu2jZS"
        "llMCYMOGDQ5g8459j9WiKDTGeLbeAmhvqGCdMneWQL0gMZKUs3NnWz73niFmT7akfOXWy4a47aZB1E1sSiKAOuG2mwa59bIhUr4y"
        "e3Ky5tzZFh3uFAE4YVKTJZNSzps5QMqHMBb1jHjVMK5t3rHvsZGyjEYnC4NOVUVEXlo+f8rGwM91HhzKuGINb0qhzKQm5azpgE26"
        "RFA/3Vi4+tIyq5ZVqUWQz9eTx/gNWaAc/QLo0WRueI2mvPKZDwxQKg2RToGfdRAeMyOpa0A+B20tlgvmDDBYhsNDGZdOeSaMqk++"
        "tGfPS6gKImMCcFKfvGbNGgNwZKh2V8qzsrc/y86DWTqaIi5ZMsScGXZUz+5qgu8r+ZyiVtCYNwgv2MjhwhAXhtjoDbYhoDGoFfI5"
        "xfcVVxtFfxz4gfCeqw7R0Rjy24M59hzJ4ntOhqq1uwG66jKMRRPVSnPr5cs2GslevGDqAfuHq1/xvFyWSYvnIGNkNlr/cpzNq4Lv"
        "UdxziKHX+zB+cuwuFhqnt9IwbXLiOUe8pPXkZixGVQyVnTsZPFThq4/Osy/tmewplafue/y5SzmaMo1N4xam3d1J1ts3WP0jT2rx"
        "C7sneff9cppzYYhoxFisCaM5PAGFVCbAxTFR2RKVLS6OSWWC4dh2/BsnrZ8EcRGD/SE9m6a5X+9q9TwTxn2D4ceAuLt7/AM+pdHY"
        "71549gdaG3LfLFYd01ur5vYPqcxboGgtcYIno5HxXzxDVKpQ7S8CkGlpIJXPoiMmTeO3w0HS8Mp24UvfEt19OOMa0kJ/qfLhh5/Z"
        "eu8wz+PJNqHWRG9vr+3s7PQffmbrvYeLpc+1NHjei69l3EM/DxDDOEqW7CKBSz5pBSyphgyNM9tonNlGqiEDWCStR58bl7N60vTQ"
        "zwO27s64lgbj9ZXKn3v4ma33dnZ2+hMRHk5xPN7d2emt27DBfODKlRucupVKzX7pz2teS2vitN54aqogHhSLwkOPtCKecuE5Q0yd"
        "HON7SqruA6JYiK2w95DPM883oipcv7qPhryio8wFVEF86O+Dj38+bdUFnvHME995dFNnd2enW7dhw7i2P0zjVoMj992ZPF+thPaH"
        "bc3ZlTteD3l0k8c7brJoNIbaGuXIUIonnm1CnfDsC02kMzXyWWjIJYdULHuUKlCrpilVDJ7nuPziIzQ0xmBPXFTr6v/oJo9D/TBn"
        "apq+odoPgXAnZDjxktaYdEpXZP5hw4YqkGvIpa7yjEc2I/Lgoyn69goSnNirFwGNhBnTQ9bcsJ9c1lILDdVKhkOHM+zYlWfHrjyH"
        "DmeoVjLUQkM+a+m6/gDTp8ZodGL67BQkgL69woOPpsikRYwxNOTSVwG5Oo8TpgknZ4unTZt00bwZ7/ID732FXPbiwXJFy7WqDBWV"
        "ay93fPwjEbaiR2d9J1BK2f1awCMbm/nNKzlqNUNSY4IRJZVyLJpX5qrLjjBzRgjR6KxZB15W+NI3UvzkcUNjHjJBWgsNeRksV56M"
        "Y/vdp7e/9k8v7tlzeJj3MwEA0xobWy9ZOvf5jpbC1IFiOQzj2HOqYoyYak34xAdjrlgVYgdl1OanKkknR2HPnoDtr2bYfyANwJT2"
        "GvNmVZk+LQQDGo5eOFkLXpPy2PqAO7/lk0krzqkzIhr4vi005IIDRwb2bnxhx7l7hob6hrd+swBAvae2cOqkxfOndnyrIZO+xPMM"
        "qoq11sZOvCCAz/73iKVLLXER/DFAgHq31xvR8VUSW6+X1aMJH1vwG2DLFo87vpwiCsEzaj3P80QkuTZTrf3y5b37P/ibvYdf5CR9"
        "wNMBYPhZBVI3LFtyxZFKOHdyU/7dhXx2VaVWtbUIk8+KfPoPQ5aea7GDMuacX3UYjGMIjDUKHx6Iek3Kluc9vnBPQKmimk7hsumM"
        "N1CqrD80WPpeczbY8aPN2x4DhrOzCUWBUwEAOGEumbtp5fl/35rPvTOyEUOlOM5m1PvY+61ccnEMYZLmJrXCqY5SJakyfYUAnnjS"
        "5+/+wdNKVWxjzvd9P0V/qfzPP3jiuQ+R3B8elvqUrtCeKgBAcvP7wIEDsmFDMnq+ccV5H2vMZz5byKXbipWYMHRct6oW33xdzeQa"
        "raHqEtc9Yb5MUltnDOUhzz3w47T78fq0HwSGfMZnoFw9WCzX7vjhU7++C6Czs9Nvb2/X3t5exykifToAHPe+JgWPLpkzZfb5M2fc"
        "ls+kb80E/pw4TjO9rco1V5R4y0UZJNoFXj4RbrQhP9RnZg5sCU3NYtPTVX76WJ7XD6Tx/JBaHP+2VKn1PLf7ta9s27nvVT1WiZ/2"
        "hZ1TSYRGI12zpsvr6enybn3nO1/dtnPf/wQ+fdG0xpULp7dfsnWo5ZpLb/7k7+xpPcelh/5V8ge+KUGqhJfJcVypWC/5bLlEGGUp"
        "tX9ca41v02LbC2brb+/8tyDa/7PXhsqb9knjpq1bt4bG8+jp7g5E1sW8ycvSp6UB3apmbb0pJSLHob9y9erpf/An3bOvuf6Kgn39"
        "tY+0NjW+fXBg0LqgwzPrr8Qc3IjJZfE8xaQS/F0UY63gyhVc26W4VY9iwv02X2j1+vr7v19tnXHPV/7ur167+88/8SpQGblfj6pX"
        "v8h1Ai9nGgDp6ekxXV1dKiM6LH/0qc+fd/N73rXs8MGDq8+at/ACzzMzwLTOaGsgayv0HxlI2mVeFvv6T+CxW5MJhjeiRVwfM6kK"
        "ZtUDmKmrEVdBHRSaGhkkx2v7D0eFQn7/3r0HXj64b9fjKb9h47tvuOKpYrF4aJgXVfXWrl2r9dthZw6A7m41d9zhOVe33S/e851z"
        "5i2e/44Zsxe+3fPMwhmzW3LOJVNiayGOwDkXF3TIpI0azwj5tBBLAwNbvkr1iU8j4cDRcCKApgvkV36B5nNvg3iIUi2581NTcQPS"
        "qKmU8YyX5BdBCvqPWErFwd2HDvVt3r/7tfvu/MvP/PTZxx8/OAwEE9SIcQFQVU9ELMBd3/u/v79wydkfndTScuWU6S3ZOIYogrAW"
        "x6BJJE96cKiIpHDMa4x5bneZOx/ew9uXt3DzyhlE/dsovvwgeTkIQIU2mhbcSC2/kK/99FWe3VnkL26ZRUeTz+5KQKQG1GmiOgqI"
        "M8aYdMYY309AP3jg0Kt7Xnv9n196+pm//7PbP7gdoKenx1uzZs1Jy+KTASD1a3H66f9110WXXnvNF+bMX3RNJgvVMoRhZBEERcSc"
        "2A4RoGZh6WT4p/W7+Mg922mdlGb10iY+eeMilkzP8ZMXhlCFziWNbHyxj7/90XY2vVyk5oTv376YznPb+U2/EHjHu3lJDgYSB6gA"
        "2Zzv+QH0HTwy+Opvd365564v3Nnb29vXo+qtqR/gqQBwVPh7f/zkpxafs/BThdZCY3HQ2vqt8OE/eTkpxU5pa/L5t1/u4k+/u51J"
        "DSn6ijGtjT4LpmTZvGMQBeZPzfHqwSrVSGnO+VQixz0fWsyyJVPoL8V447WbEkAcoKnA9zJZ2LPr4Cs7nnvq9j941/U/UlUjY3SG"
        "TwyDqqIgIqL/+O/PfuPcFed/uFKGQ4cjKyJeUuMqEwm91inlCA7WPKhfXWnJ+8Sx8qsdQzRkkisuO/ZXyQQegZ+AJgqHah7lSIms"
        "Yifm2w0ihJVISxVcc0fbvLMve+uD33xw0ydE5K/rIJzA+AkA9PRiZI3Ybz709D2Llp3/4f4jcWyt84wx3tFW7wTJOohsfX4vYIxQ"
        "Cy1hrBTyAcVyiCpkAo9yNSYTeCT3DxKhQwfRBLpjx+hoKeUNDIYulcpz3mUX/9XXHn7aiMido5nDcQD09Ki3Zo3Yv3lg439ZuHz5"
        "bf0DkXUOX8SMcclsfABCC2GsWKuUqzG5wHDLFbO59NwpPP/yQWIHS+cU+OlTe/nZs/uoRQ4jUIs1edfC2LPdk5ExYTXW0Bq74Lzl"
        "X/zb3kc2rxH5966eHq93hGM8BoCqdIHr/u7DTR0z566tWbQaqhhjTjvPVAflSGltDGgvBCxb2MZNl83grKlNRLFjxspZJJNnx0d+"
        "v4kV53Tw/UdfYd+RGk0NGSqhErn6xYfTIMFIXHXkmqDQMeeLb/vYly7p6eoKZUS1eNS7DJ9+91f+Zc3Fv/v2+6rl2Epy3+C0afhK"
        "mXOOgVLI5OYcnoFKzR5zJRzLiHNpn2o1or8U0dqUOa27yKNxoeBSgWee+ukPbrjjozc/NCwrjNSAej7ZMnP+1aFDa85xhv7oCxCa"
        "GrOUanG9BSbHu5L6z/2lCGOEpsY01cidZqJ+IqmqmozR1ukLbgIeOvZHECMA2LI+2a51ztnzQ0Vqo7S5T58DqMYJoG+UfSQJyRyx"
        "GuuZ27u+v2eRSbPOngfHZIVRokC1FlsJPEJ7hpn4TyRVxbNQjeITXPmJAFhELJxRDfhPJlUwNpHtjb/7fzU51TlEjLHuAAAAAElF"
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
    ctk.CTkLabel(win, text="Aparecerán en tus tickets y reportes.\nPodrás cambiarlos después en 🛠️ Configuración.",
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
