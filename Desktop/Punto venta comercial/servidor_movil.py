# -*- coding: utf-8 -*-
"""Servidor pequeño para usar el inventario desde el celular (mismo Wi-Fi de la tienda).

No necesita instalar nada extra: usa solo la biblioteca estándar de Python.
El programa principal le pasa las funciones que ya tiene (consultas, guardar producto, registrar entrada...),
así el celular usa exactamente las mismas reglas y la misma base de datos que la computadora.
"""
import json
import socket
import sqlite3
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

PUERTO = 8765
HORAS_SESION = 12
MAX_CUERPO = 256 * 1024          # un celular nunca manda más que esto
INTENTOS_MAX, BLOQUEO_SEG = 5, 120


class Servidor:
    def __init__(self, api):
        """api: dict con query, check_pw, user_perms, save_product, registrar_entrada, etiquetas, norm,
        logger y app_name (los entrega el programa principal)."""
        self.api = api
        self.httpd = None
        self.hilo = None
        self.puerto = PUERTO
        self.cambios = 0              # sube cada vez que el celular modifica algo; la ventana lo revisa para refrescarse
        self._sesiones = {}           # token -> {"u": usuario(dict), "exp": tiempo}
        self._fallos = {}             # ip -> [intentos, hasta_cuando_bloqueada, primer_intento]
        self._lock = threading.Lock()

    # ------------------------------------------------------------ encender / apagar
    @property
    def activo(self):
        return self.httpd is not None

    def iniciar(self, puerto=PUERTO):
        if self.httpd:
            return
        srv = self

        class Manejador(_Manejador):
            servidor = srv
        ThreadingHTTPServer.daemon_threads = True
        self.httpd = ThreadingHTTPServer(("0.0.0.0", puerto), Manejador)
        self.puerto = puerto
        self.hilo = threading.Thread(target=self.httpd.serve_forever, name="servidor-movil", daemon=True)
        self.hilo.start()
        self.api["logger"].info("Servidor móvil encendido en el puerto %s", puerto)

    def detener(self):
        if not self.httpd:
            return
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        finally:
            self.httpd = None
            with self._lock:
                self._sesiones.clear()
            self.api["logger"].info("Servidor móvil apagado")

    def logo(self):
        """(bytes, tipo) del logo, leído una sola vez; None si no hay."""
        if not hasattr(self, "_logo"):
            try:
                self._logo = self.api["logo"]() if self.api.get("logo") else None
            except Exception:
                self.api["logger"].exception("No se pudo leer el logo")
                self._logo = None
        return self._logo

    def direcciones(self):
        """Direcciones que se escriben en el celular, p. ej. http://192.168.1.50:8765"""
        ips = []
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("10.255.255.255", 1))     # no manda nada; solo averigua qué tarjeta de red se usa
            ips.append(s.getsockname()[0])
            s.close()
        except OSError:
            pass
        try:
            for ip in socket.gethostbyname_ex(socket.gethostname())[2]:
                if ip not in ips:
                    ips.append(ip)
        except OSError:
            pass
        return [f"http://{ip}:{self.puerto}" for ip in ips if not ip.startswith("127.")]

    # ------------------------------------------------------------ sesiones
    def crear_sesion(self, usuario):
        token = secrets.token_hex(24)
        with self._lock:
            ahora = time.time()
            self._sesiones = {t: v for t, v in self._sesiones.items() if v["exp"] > ahora}
            self._sesiones[token] = {"u": usuario, "exp": ahora + HORAS_SESION * 3600}
        return token

    def usuario_de(self, token):
        with self._lock:
            s = self._sesiones.get(token)
            if s and s["exp"] > time.time():
                return s["u"]
            self._sesiones.pop(token, None)
        return None

    def cerrar_sesion(self, token):
        with self._lock:
            self._sesiones.pop(token, None)

    def bloqueada(self, ip):
        with self._lock:
            f = self._fallos.get(ip)
            return bool(f and f[1] > time.time())

    def fallo(self, ip):
        with self._lock:
            ahora = time.time()
            f = self._fallos.get(ip)
            if not f or ahora - f[2] > 600:
                f = self._fallos[ip] = [0, 0, ahora]
            f[0] += 1
            if f[0] >= INTENTOS_MAX:
                f[0], f[1], f[2] = 0, ahora + BLOQUEO_SEG, ahora

    def acierto(self, ip):
        with self._lock:
            self._fallos.pop(ip, None)


class _Error(Exception):
    def __init__(self, codigo, mensaje):
        super().__init__(mensaje)
        self.codigo, self.mensaje = codigo, mensaje


def _num(v, nombre, entero=False, minimo=0, maximo=10_000_000):
    try:
        n = int(str(v).strip()) if entero else float(str(v).strip().replace(",", "."))
    except (TypeError, ValueError):
        raise _Error(400, f"{nombre}: escribe un número válido")
    if n < minimo or n > maximo:
        raise _Error(400, f"{nombre}: valor fuera de rango")
    return n


def _prod(r):
    return {k: r[k] for k in ("id", "codigo", "nombre", "descripcion", "precio_compra", "precio_venta",
                              "stock", "stock_minimo", "etiqueta", "activo")}


class _Manejador(BaseHTTPRequestHandler):
    servidor = None
    protocol_version = "HTTP/1.1"
    server_version = "PapeleriaAnny"
    sys_version = ""

    def log_message(self, *a):           # silencia la consola
        pass

    # ---------------------------------------------------------- utilidades
    def _cabeceras(self, codigo, tipo, largo, cache="no-store"):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(largo))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Access-Control-Allow-Origin", "*")      # para la APK (el acceso lo protege el token)
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def _json(self, codigo, obj):
        datos = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self._cabeceras(codigo, "application/json; charset=utf-8", len(datos))
        self.wfile.write(datos)

    def _cuerpo(self):
        largo = int(self.headers.get("Content-Length") or 0)
        if largo > MAX_CUERPO:
            raise _Error(413, "Solicitud demasiado grande")
        if largo == 0:
            return {}
        try:
            d = json.loads(self.rfile.read(largo).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise _Error(400, "Datos inválidos")
        if not isinstance(d, dict):
            raise _Error(400, "Datos inválidos")
        return d

    def _token(self):
        h = self.headers.get("Authorization", "")
        return h[7:].strip() if h.startswith("Bearer ") else ""

    def _usuario(self, permiso=None):
        u = self.servidor.usuario_de(self._token())
        if not u:
            raise _Error(401, "Tu sesión terminó. Vuelve a entrar.")
        if permiso:
            validos = (permiso,) if isinstance(permiso, str) else tuple(permiso)
            if not set(validos) & set(self.servidor.api["user_perms"](u)):
                raise _Error(403, "Tu usuario no tiene permiso para esto.")
        return u

    # ---------------------------------------------------------- rutas
    def do_OPTIONS(self):
        self._cabeceras(204, "text/plain", 0)

    def do_GET(self):
        try:
            url = urlparse(self.path)
            q = {k: v[0] for k, v in parse_qs(url.query).items()}
            if url.path in ("/", "/index.html"):
                datos = PAGINA.replace("__APP__", self.servidor.api["app_name"]).encode("utf-8")
                return self._cabeceras(200, "text/html; charset=utf-8", len(datos)) or self.wfile.write(datos)
            if url.path == "/logo.png":
                logo = self.servidor.logo()
                if not logo:
                    raise _Error(404, "Sin logo")
                return self._cabeceras(200, logo[1], len(logo[0]), "max-age=3600") or self.wfile.write(logo[0])
            if url.path == "/api/ping":
                return self._json(200, {"ok": True, "app": self.servidor.api["app_name"]})
            if url.path == "/api/etiquetas":
                self._usuario(("inventario", "entradas"))
                return self._json(200, {"etiquetas": self.servidor.api["etiquetas"]()})
            if url.path == "/api/entradas":
                self._usuario("entradas")
                filas = self.servidor.api["query"](
                    "SELECT id, fecha, producto, cantidad, costo_unitario, proveedor, tipo FROM entradas "
                    "ORDER BY id DESC LIMIT 20")
                return self._json(200, {"entradas": [dict(r) for r in filas]})
            if url.path == "/api/productos":
                self._usuario(("inventario", "entradas"))
                return self._json(200, {"productos": self._buscar(q.get("q", ""))})
            if url.path == "/api/producto":
                self._usuario(("inventario", "entradas"))
                cod = q.get("codigo", "").strip()
                if not cod:
                    raise _Error(400, "Falta el código")
                r = self.servidor.api["query"]("SELECT * FROM productos WHERE codigo=?", (cod,))
                if not r:
                    return self._json(404, {"error": "no_encontrado"})
                return self._json(200, {"producto": _prod(r[0])})
            raise _Error(404, "No existe")
        except _Error as e:
            self._json(e.codigo, {"error": e.mensaje})
        except Exception:
            self.servidor.api["logger"].exception("Servidor móvil: error en GET %s", self.path)
            self._json(500, {"error": "Error en el programa de la computadora"})

    def do_POST(self):
        try:
            ruta = urlparse(self.path).path
            d = self._cuerpo()
            if ruta == "/api/login":
                return self._login(d)
            if ruta == "/api/logout":
                self.servidor.cerrar_sesion(self._token())
                return self._json(200, {"ok": True})
            if ruta == "/api/producto":
                return self._guardar_producto(self._usuario("inventario"), d)
            if ruta == "/api/entrada":
                return self._entrada(self._usuario("entradas"), d)
            raise _Error(404, "No existe")
        except _Error as e:
            self._json(e.codigo, {"error": e.mensaje})
        except sqlite3.IntegrityError:
            self._json(409, {"error": "Ese código de barras ya lo tiene otro producto"})
        except Exception:
            self.servidor.api["logger"].exception("Servidor móvil: error en POST %s", self.path)
            self._json(500, {"error": "Error en el programa de la computadora"})

    # ---------------------------------------------------------- acciones
    def _buscar(self, texto):
        api = self.servidor.api
        q = api["norm"](texto)
        filas = api["query"]("SELECT * FROM productos WHERE activo=1 ORDER BY nombre")
        if q:
            filas = [r for r in filas if q in api["norm"](f"{r['nombre']} {r['codigo'] or ''} {r['descripcion'] or ''}")]
        return [_prod(r) for r in filas[:60]]

    def _login(self, d):
        s, api, ip = self.servidor, self.servidor.api, self.client_address[0]
        if s.bloqueada(ip):
            raise _Error(429, "Demasiados intentos. Espera unos minutos.")
        usuario = str(d.get("usuario", "")).strip().lower()
        clave = str(d.get("password", ""))
        filas = api["query"]("SELECT * FROM usuarios WHERE lower(usuario)=?", (usuario,))
        if not filas or not api["check_pw"](clave, filas[0]["pass_hash"], filas[0]["salt"]):
            s.fallo(ip)
            api["logger"].warning("Servidor móvil: intento de acceso fallido desde %s", ip)
            raise _Error(401, "Usuario o contraseña incorrectos")
        u = dict(filas[0])
        if not u["activo"]:
            raise _Error(403, "Este usuario está desactivado")
        s.acierto(ip)
        permisos = sorted(api["user_perms"](u))
        api["logger"].info("Servidor móvil: %s entró desde %s", u["nombre"], ip)
        self._json(200, {"token": s.crear_sesion(u), "nombre": u["nombre"], "rol": u["rol"], "permisos": permisos})

    def _guardar_producto(self, u, d):
        api = self.servidor.api
        nombre = str(d.get("nombre", "")).strip()
        if not nombre or len(nombre) > 120:
            raise _Error(400, "Escribe el nombre del producto (máximo 120 letras)")
        codigo = str(d.get("codigo", "") or "").strip()[:64] or None
        desc = str(d.get("descripcion", "") or "").strip()[:300]
        pc = round(_num(d.get("precio_compra", 0) or 0, "Precio de compra"), 2)
        pv = round(_num(d.get("precio_venta", 0) or 0, "Precio de venta"), 2)
        minimo = _num(d.get("stock_minimo", 5) if d.get("stock_minimo") not in (None, "") else 5,
                      "Stock mínimo", entero=True)
        etiqueta = str(d.get("etiqueta", "") or "").strip()[:60]
        pid = d.get("id")
        if pid:
            pid = int(pid)
            actual = api["query"]("SELECT stock FROM productos WHERE id=?", (pid,))
            if not actual:
                raise _Error(404, "Ese producto ya no existe")
            stock = actual[0]["stock"]       # el stock solo cambia con "entradas": evita pisar ventas recientes
        else:
            stock = _num(d.get("stock", 0) or 0, "Stock inicial", entero=True)
        nuevo_id = api["save_product"](pid or None, (codigo, nombre, desc, pc, pv, stock, minimo, etiqueta), u["id"])
        self.servidor.cambios += 1
        api["logger"].warning("Servidor móvil: %s %s el producto «%s» (id %s)", u["nombre"],
                              "editó" if pid else "creó", nombre, nuevo_id)
        r = api["query"]("SELECT * FROM productos WHERE id=?", (nuevo_id,))
        self._json(200, {"producto": _prod(r[0])})

    def _entrada(self, u, d):
        api = self.servidor.api
        try:
            pid = int(d.get("producto_id"))
        except (TypeError, ValueError):
            raise _Error(400, "Falta el producto")
        n = _num(d.get("cantidad"), "Cantidad", entero=True, minimo=1, maximo=1_000_000)
        costo = round(_num(d.get("costo", 0) or 0, "Costo"), 2)
        prov = str(d.get("proveedor", "") or "").strip()[:80]
        ref = str(d.get("referencia", "") or "").strip()[:80]
        try:
            stock = api["registrar_entrada"](pid, n, costo, prov, ref, bool(d.get("actualizar_costo", True)), u["id"])
        except ValueError as e:
            raise _Error(409, str(e))
        self.servidor.cambios += 1
        api["logger"].warning("Servidor móvil: %s registró entrada de %s pza (producto id %s)", u["nombre"], n, pid)
        self._json(200, {"stock": stock})


PAGINA = r"""<!doctype html>
<html lang="es"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#4c0519">
<title>__APP__</title>
<style>
:root{--g:#4c0519;--p:#e11d48;--ok:#16a34a;--bg:#fff1f2;--tx:#1f2937;--mu:#6b7280;--bd:#fecdd3}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;background:var(--bg);color:var(--tx);
 padding-bottom:env(safe-area-inset-bottom)}
header{background:var(--g);color:#fff;position:sticky;top:0;z-index:5;padding-top:env(safe-area-inset-top)}
.top{display:flex;align-items:center;gap:10px;padding:8px 14px}
.top .logo{height:40px;max-width:170px;object-fit:contain}
.top h1{font-size:18px;margin:0}
.top .esp{flex:1}
.top button{background:transparent;border:1px solid #fff5;color:#fff;border-radius:8px;padding:6px 10px;font-size:13px}
nav{display:flex}
nav button{flex:1;background:transparent;border:0;border-bottom:3px solid transparent;color:#fecdd3;
 font-size:16px;font-weight:700;padding:11px 4px}
nav button.on{color:#fff;border-bottom-color:#fff}
main{max-width:560px;margin:0 auto;padding:14px}
.card{background:#fff;border-radius:14px;padding:14px;margin-bottom:12px;box-shadow:0 1px 3px #0001}
label{display:block;font-size:12px;font-weight:700;color:var(--mu);margin:10px 0 3px}
input,select{width:100%;font-size:17px;padding:11px 12px;border:2px solid var(--bd);border-radius:10px;background:#fff;color:var(--tx)}
input:focus{outline:none;border-color:var(--p)}
input[type=checkbox]{width:20px;height:20px;padding:0;margin:0}
.chk{display:flex;align-items:center;gap:10px;margin-top:14px;font-size:14px}
.fila{display:flex;gap:8px}.fila>*{flex:1}
button.b{width:100%;font-size:17px;font-weight:700;border:0;border-radius:12px;padding:14px;color:#fff;background:var(--p);margin-top:12px}
button.b.v{background:var(--ok)}button.b.g{background:#fff;color:var(--p);border:2px solid var(--p)}
button:disabled{opacity:.5}
.item{display:flex;justify-content:space-between;gap:10px;padding:12px;border-bottom:1px solid #f3f4f6}
.item:last-child{border:0}.item b{display:block}.item small{color:var(--mu)}
.stock{font-weight:800;white-space:nowrap}.bajo{color:#dc2626}.mas{color:var(--ok)}
.busca{display:flex;gap:8px}.busca button{width:56px;font-size:22px;border:0;border-radius:10px;background:var(--g);color:#fff}
h3.sec{margin:6px 2px 8px;font-size:14px;color:var(--mu);text-transform:uppercase;letter-spacing:.04em}
#toast{position:fixed;left:12px;right:12px;bottom:calc(16px + env(safe-area-inset-bottom));padding:13px;border-radius:12px;
 color:#fff;font-weight:700;text-align:center;display:none;z-index:20}
#visor{position:fixed;inset:0;background:#000;z-index:30;display:none}
#visor video{width:100%;height:100%;object-fit:cover}
#visor button{position:absolute;bottom:30px;left:50%;transform:translateX(-50%);padding:14px 28px;border-radius:12px;border:0;font-size:17px}
.mu{color:var(--mu);font-size:13px}.oculto{display:none}
</style></head>
<body>
<header>
 <div class="top">
  <img id="logo" class="logo" src="/logo.png" alt="" onerror="this.style.display='none';document.getElementById('tit').style.display='block'">
  <h1 id="tit" style="display:none">__APP__</h1>
  <span class="esp"></span><span id="quien" class="mu" style="color:#fecdd3"></span>
  <button id="salir" class="oculto">Salir</button>
 </div>
 <nav id="tabs" class="oculto"><button id="tInv">Inventario</button><button id="tEnt">Entradas</button></nav>
</header>
<main>

<section id="vLogin" class="card oculto">
 <h2 style="margin:0 0 4px">Entrar</h2>
 <div class="mu">Con tu usuario del programa de la computadora.</div>
 <label>Usuario</label><input id="lUser" autocapitalize="none" autocomplete="username">
 <label>Contraseña</label><input id="lPass" type="password" autocomplete="current-password">
 <button id="lGo" class="b">Entrar</button>
</section>

<!-- INVENTARIO -->
<section id="vInv" class="oculto">
 <div class="card">
  <div class="busca"><input id="q" placeholder="Escanea el código o escribe para buscar…" enterkeyhint="search" inputmode="search" autocomplete="off">
  <button id="cam" title="Escanear con la cámara">📷</button></div>
  <button id="nuevo" class="b g oculto"></button>
 </div>
 <div id="lista" class="card" style="padding:0"></div>
 <button id="nuevoVacio" class="b g">➕ Nuevo producto</button>
</section>

<section id="vProd" class="oculto">
 <div class="card">
  <h2 id="pTit" style="margin:0 0 4px"></h2><div id="pSub" class="mu"></div>
  <label>Código de barras</label><input id="fCod" inputmode="numeric" autocomplete="off">
  <label>Nombre *</label><input id="fNom" autocomplete="off">
  <label>Descripción</label><input id="fDes" autocomplete="off">
  <div class="fila"><div><label>Precio compra</label><input id="fPc" inputmode="decimal"></div>
   <div><label>Precio venta</label><input id="fPv" inputmode="decimal"></div></div>
  <div class="fila"><div id="bStock"><label>Stock inicial</label><input id="fSt" inputmode="numeric"></div>
   <div><label>Stock mínimo</label><input id="fMin" inputmode="numeric"></div></div>
  <label>Etiqueta</label><input id="fEti" list="etis" autocomplete="off"><datalist id="etis"></datalist>
  <button id="gProd" class="b">💾 Guardar</button>
 </div>
 <button id="irEntrada" class="b v oculto">📥 Dar entrada a este producto</button>
 <button id="volver" class="b g">← Volver</button>
</section>

<!-- ENTRADAS -->
<section id="vEnt" class="oculto">
 <div class="card">
  <div class="busca"><input id="eq" placeholder="Escanea el código del producto que llegó…" enterkeyhint="search" inputmode="search" autocomplete="off">
  <button id="ecam" title="Escanear con la cámara">📷</button></div>
  <button id="eNuevo" class="b g oculto"></button>
 </div>
 <h3 id="eTit" class="sec">Últimas entradas</h3>
 <div id="eLista" class="card" style="padding:0"></div>
</section>

<section id="vEntForm" class="oculto">
 <div class="card">
  <h2 id="enTit" style="margin:0 0 4px"></h2><div id="enSub" class="mu"></div>
  <div class="fila"><div><label>Cantidad que entra *</label><input id="eCan" inputmode="numeric"></div>
   <div><label>Costo unitario</label><input id="eCos" inputmode="decimal"></div></div>
  <label>Proveedor (opcional)</label><input id="eProv" autocomplete="off">
  <label>Referencia / factura (opcional)</label><input id="eRef" autocomplete="off">
  <label class="chk"><input id="eUpd" type="checkbox" checked> Actualizar el precio de compra del producto</label>
  <button id="gEnt" class="b v">📥 Registrar entrada</button>
 </div>
 <button id="eVolver" class="b g">← Cancelar</button>
</section>
</main>
<div id="toast"></div>
<div id="visor"><video id="video" playsinline muted></video><button id="cerrarVisor">Cancelar</button></div>

<script>
"use strict";
const BASE = (localStorage.getItem("base") || "");   // la APK guardará aquí la dirección de la PC
const $ = id => document.getElementById(id);
let token = sessionStorage.getItem("token") || "", permisos = [], actual = null, tab = "inv", tBusca = null, tBuscaE = null;

function toast(msg, ok){const t=$("toast");t.textContent=msg;t.style.background=ok?"#16a34a":"#dc2626";t.style.display="block";
  clearTimeout(toast.t);toast.t=setTimeout(()=>t.style.display="none",ok?2400:4200);}
async function api(ruta, datos){
  const op={headers:{"Content-Type":"application/json"}};
  if(token) op.headers.Authorization="Bearer "+token;
  if(datos!==undefined){op.method="POST";op.body=JSON.stringify(datos);}
  let r;
  try{ r=await fetch(BASE+ruta,op); }catch(e){ throw new Error("No se pudo conectar con la computadora. ¿Está encendida y en el mismo Wi-Fi?"); }
  let j={}; try{ j=await r.json(); }catch(e){}
  if(r.status===401 && ruta!=="/api/login"){ salirSesion(true); }
  if(!r.ok){ const e=new Error(j.error||"Error "+r.status); e.status=r.status; e.codigo=j.error; throw e; }
  return j;
}
const VISTAS=["vLogin","vInv","vProd","vEnt","vEntForm"];
function ver(n){VISTAS.forEach(v=>$(v).classList.toggle("oculto",v!==n));
  $("tabs").classList.toggle("oculto",!token);
  $("tInv").classList.toggle("oculto",!permisos.includes("inventario"));
  $("tEnt").classList.toggle("oculto",!permisos.includes("entradas"));
  $("tInv").classList.toggle("on",tab==="inv");$("tEnt").classList.toggle("on",tab==="ent");window.scrollTo(0,0);}
function num(v){const n=parseFloat(String(v).replace(",","."));return isFinite(n)?n:0;}
function esc(s){return String(s==null?"":s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function parece(t){return t.length>=4&&!/\s/.test(t)&&/\d/.test(t);}
function fechaCorta(f){const m=/^\d{4}-(\d\d)-(\d\d) (\d\d:\d\d)/.exec(f||"");return m?`${m[2]}/${m[1]} ${m[3]}`:(f||"");}
function filaProd(p){return `<div class="item" data-id="${p.id}"><div><b>${esc(p.nombre)}</b><small>${esc(p.codigo||"sin código")} · $${p.precio_venta.toFixed(2)}</small></div>
  <div class="stock ${p.stock<=p.stock_minimo?"bajo":""}">${p.stock} pza</div></div>`;}

/* ---------- sesión ---------- */
function salirSesion(aviso){token="";permisos=[];sessionStorage.removeItem("token");sessionStorage.removeItem("permisos");
  $("quien").textContent="";$("salir").classList.add("oculto");ver("vLogin");if(aviso)toast("Tu sesión terminó. Vuelve a entrar.");}
$("lGo").onclick=async()=>{
  $("lGo").disabled=true;
  try{const j=await api("/api/login",{usuario:$("lUser").value,password:$("lPass").value});
    token=j.token;permisos=j.permisos;sessionStorage.setItem("token",token);sessionStorage.setItem("permisos",JSON.stringify(permisos));
    sessionStorage.setItem("nombre",j.nombre);$("lPass").value="";iniciar();
  }catch(e){toast(e.message);}
  $("lGo").disabled=false;};
$("lPass").addEventListener("keydown",e=>{if(e.key==="Enter")$("lGo").click();});
$("salir").onclick=async()=>{try{await api("/api/logout",{});}catch(e){}salirSesion();};
$("tInv").onclick=()=>irTab("inv");$("tEnt").onclick=()=>irTab("ent");

function irTab(t){
  tab=t;
  if(t==="inv"){ver("vInv");buscar(false);$("q").focus();}
  else{ver("vEnt");buscarEnt(false);$("eq").focus();}
}

/* ---------- INVENTARIO: buscar ---------- */
async function buscar(esScan){
  const t=$("q").value.trim();
  $("nuevo").classList.add("oculto");
  if(esScan && t){                                  // Enter / lector: abre directo si el código existe
    try{const j=await api("/api/producto?codigo="+encodeURIComponent(t));
      if(j.producto.activo){ $("q").value=""; return abrir(j.producto); }
      toast("Ese producto está desactivado. Reactívalo desde la computadora.");
    }catch(e){ if(e.codigo!=="no_encontrado"){ return toast(e.message); } }
  }
  try{
    const j=await api("/api/productos?q="+encodeURIComponent(t));
    $("lista").innerHTML=j.productos.length?j.productos.map(filaProd).join(""):`<div class="item mu">Sin resultados</div>`;
    $("lista")._datos=j.productos;
    if(!j.productos.length && parece(t)){const b=$("nuevo");b.textContent="➕ Crear producto con el código "+t;b.classList.remove("oculto");b.onclick=()=>abrir(null,t);}
  }catch(e){toast(e.message);}
}
$("q").addEventListener("input",()=>{clearTimeout(tBusca);tBusca=setTimeout(()=>buscar(false),250);});
$("q").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();clearTimeout(tBusca);buscar(true);}});
$("lista").onclick=e=>{const it=e.target.closest(".item");if(!it||!it.dataset.id)return;
  const p=($("lista")._datos||[]).find(x=>String(x.id)===it.dataset.id);if(p)abrir(p);};
$("nuevoVacio").onclick=()=>abrir(null,"");
$("volver").onclick=()=>irTab("inv");

/* ---------- INVENTARIO: producto ---------- */
function abrir(p,codigo){
  actual=p;tab="inv";ver("vProd");
  $("pTit").textContent=p?"Editar producto":"Nuevo producto";
  $("pSub").textContent=p?`Stock actual: ${p.stock} pza`:"Se creará con el stock inicial que pongas.";
  $("fCod").value=p?(p.codigo||""):(codigo||"");$("fNom").value=p?p.nombre:"";$("fDes").value=p?(p.descripcion||""):"";
  $("fPc").value=p?p.precio_compra:"";$("fPv").value=p?p.precio_venta:"";$("fSt").value="";
  $("fMin").value=p?p.stock_minimo:5;$("fEti").value=p?(p.etiqueta||""):"General";
  $("bStock").classList.toggle("oculto",!!p);
  $("irEntrada").classList.toggle("oculto",!(p&&permisos.includes("entradas")));
  setTimeout(()=>{if(!p)$("fNom").focus();},150);
}
$("gProd").onclick=async()=>{
  $("gProd").disabled=true;
  try{const j=await api("/api/producto",{id:actual&&actual.id,codigo:$("fCod").value,nombre:$("fNom").value,descripcion:$("fDes").value,
      precio_compra:num($("fPc").value),precio_venta:num($("fPv").value),stock:num($("fSt").value),stock_minimo:$("fMin").value,etiqueta:$("fEti").value});
    toast(actual?"Producto actualizado":"Producto creado",true);
    abrir(j.producto);
  }catch(e){toast(e.message);}
  $("gProd").disabled=false;};
$("irEntrada").onclick=()=>abrirEntrada(actual);

/* ---------- ENTRADAS: buscar y recientes ---------- */
async function buscarEnt(esScan){
  const t=$("eq").value.trim();
  $("eNuevo").classList.add("oculto");
  if(esScan && t){
    try{const j=await api("/api/producto?codigo="+encodeURIComponent(t));
      if(j.producto.activo){ $("eq").value=""; return abrirEntrada(j.producto); }
      toast("Ese producto está desactivado. Reactívalo desde la computadora.");
    }catch(e){ if(e.codigo!=="no_encontrado"){ return toast(e.message); } }
  }
  try{
    if(!t){
      $("eTit").textContent="Últimas entradas";
      const j=await api("/api/entradas");
      $("eLista").innerHTML=j.entradas.length?j.entradas.map(x=>`<div class="item"><div><b>${esc(x.producto)}</b>
        <small>${esc(x.tipo)} · ${fechaCorta(x.fecha)}${x.proveedor?" · "+esc(x.proveedor):""}</small></div><div class="stock mas">+${x.cantidad}</div></div>`).join("")
        :`<div class="item mu">Todavía no hay entradas</div>`;
      $("eLista")._datos=[];return;
    }
    $("eTit").textContent="Elige el producto";
    const j=await api("/api/productos?q="+encodeURIComponent(t));
    $("eLista").innerHTML=j.productos.length?j.productos.map(filaProd).join(""):`<div class="item mu">Sin resultados</div>`;
    $("eLista")._datos=j.productos;
    if(!j.productos.length && parece(t) && permisos.includes("inventario")){
      const b=$("eNuevo");b.textContent="➕ Crear producto con el código "+t;b.classList.remove("oculto");b.onclick=()=>abrir(null,t);}
  }catch(e){toast(e.message);}
}
$("eq").addEventListener("input",()=>{clearTimeout(tBuscaE);tBuscaE=setTimeout(()=>buscarEnt(false),250);});
$("eq").addEventListener("keydown",e=>{if(e.key==="Enter"){e.preventDefault();clearTimeout(tBuscaE);buscarEnt(true);}});
$("eLista").onclick=e=>{const it=e.target.closest(".item");if(!it||!it.dataset.id)return;
  const p=($("eLista")._datos||[]).find(x=>String(x.id)===it.dataset.id);if(p)abrirEntrada(p);};

/* ---------- ENTRADAS: registrar ---------- */
function abrirEntrada(p){
  actual=p;tab="ent";ver("vEntForm");
  $("enTit").textContent=p.nombre;$("enSub").textContent=`Stock actual: ${p.stock} pza`;
  $("eCan").value="";$("eCos").value=p.precio_compra||"";$("eProv").value="";$("eRef").value="";$("eUpd").checked=true;
  setTimeout(()=>$("eCan").focus(),150);
}
$("gEnt").onclick=async()=>{
  const n=parseInt($("eCan").value,10);if(!(n>=1))return toast("Escribe la cantidad que entra");
  $("gEnt").disabled=true;
  try{const j=await api("/api/entrada",{producto_id:actual.id,cantidad:n,costo:num($("eCos").value),proveedor:$("eProv").value,
      referencia:$("eRef").value,actualizar_costo:$("eUpd").checked});
    toast(`Entrada registrada: +${n} ${actual.nombre}. Stock ahora: ${j.stock}`,true);
    irTab("ent");
  }catch(e){toast(e.message);}
  $("gEnt").disabled=false;};
$("eVolver").onclick=()=>irTab("ent");

/* ---------- cámara (en la APK se cambia por el lector nativo) ---------- */
let flujo=null,vigila=false;
function cerrarVisor(){vigila=false;if(flujo){flujo.getTracks().forEach(t=>t.stop());flujo=null;}$("visor").style.display="none";}
$("cerrarVisor").onclick=cerrarVisor;
async function escanear(alLeer){
  if(!("BarcodeDetector" in window)||!navigator.mediaDevices||!window.isSecureContext){
    return toast("La cámara no está disponible en esta versión. Escribe el código, usa un lector Bluetooth, o instala la APK.");}
  try{
    const det=new BarcodeDetector({formats:["ean_13","ean_8","upc_a","upc_e","code_128","code_39","qr_code"]});
    flujo=await navigator.mediaDevices.getUserMedia({video:{facingMode:"environment"}});
    const v=$("video");v.srcObject=flujo;await v.play();$("visor").style.display="block";vigila=true;
    const paso=async()=>{if(!vigila)return;
      try{const r=await det.detect(v);if(r.length){const cod=r[0].rawValue;cerrarVisor();return alLeer(cod);}}catch(e){}
      setTimeout(paso,200);};
    paso();
  }catch(e){cerrarVisor();toast("No se pudo abrir la cámara");}
}
$("cam").onclick=()=>escanear(c=>{$("q").value=c;buscar(true);});
$("ecam").onclick=()=>escanear(c=>{$("eq").value=c;buscarEnt(true);});

/* ---------- inicio ---------- */
async function iniciar(){
  $("quien").textContent=sessionStorage.getItem("nombre")||"";$("salir").classList.remove("oculto");
  try{const j=await api("/api/etiquetas");$("etis").innerHTML=j.etiquetas.map(x=>`<option value="${esc(x)}">`).join("");}catch(e){}
  if(permisos.includes("inventario")) irTab("inv");
  else if(permisos.includes("entradas")) irTab("ent");
  else{ver("vLogin");toast("Tu usuario no tiene acceso al inventario ni a las entradas.");}
}
if(token){permisos=JSON.parse(sessionStorage.getItem("permisos")||"[]");iniciar();}
else ver("vLogin");
</script></body></html>
"""
