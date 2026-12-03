"""
Módulo: seguridad.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: seguridad de la versión web (backend).
    - Usuarios y roles (secretaria, direccion) con contraseñas CIFRADAS (nunca en texto plano)
    - Protección contra adivinar contraseñas (bloqueo temporal tras varios intentos)
    - Protección CSRF (token que debe acompañar a toda operación que modifica datos)
    - Cabeceras de seguridad HTTP
    - Registro de auditoría (quién hizo qué y cuándo)
    - Clave secreta de las sesiones (aleatoria, no escrita en el código)
"""

import hmac
import os
import re
import secrets
import threading
import time
import unicodedata
from datetime import datetime
from functools import wraps

from flask import jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

import estudiantes

ROLES = ("secretaria", "direccion")
PATRON_USUARIO = re.compile(r"[a-z0-9._-]{3,30}")

# Bloqueo por intentos fallidos: dentro de la ventana, 5 fallos por usuario o 15 por IP
VENTANA_SEGUNDOS = 300
MAX_FALLOS_USUARIO = 5
MAX_FALLOS_IP = 15
_fallos = {}
_candado = threading.Lock()
_candado_log = threading.Lock()

# Hash falso: se compara aunque el usuario no exista, para que el tiempo de respuesta
# no revele si un usuario existe o no.
_HASH_FALSO = generate_password_hash(secrets.token_urlsafe(16))


# ----------------------------------------------------------------------
# Archivos de seguridad
# ----------------------------------------------------------------------
def _ruta(nombre):
    return os.path.join(estudiantes.CARPETA_DATOS, nombre)


def obtener_clave_secreta():
    """Clave que firma las sesiones. Sale de la variable de entorno MATRICULA_SECRET_KEY o,
    si no existe, se genera al azar la primera vez y se guarda en datos/.clave_secreta."""
    clave = os.environ.get("MATRICULA_SECRET_KEY")
    if clave:
        return clave
    ruta = _ruta(".clave_secreta")
    if not os.path.exists(ruta):
        os.makedirs(estudiantes.CARPETA_DATOS, exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as archivo:
            archivo.write(secrets.token_hex(32))
        try:
            os.chmod(ruta, 0o600)          # solo el dueño puede leerla (en Linux/Mac)
        except OSError:
            pass
    with open(ruta, "r", encoding="utf-8") as archivo:
        return archivo.read().strip()


def cargar_usuarios():
    ruta = _ruta("usuarios.json")
    if not os.path.exists(ruta):
        return []
    import json
    with open(ruta, "r", encoding="utf-8") as archivo:
        return json.load(archivo)


def validar_clave_nueva(clave):
    """Política de contraseñas: 8 a 128 caracteres, con al menos una letra y un número."""
    if not 8 <= len(clave) <= 128:
        raise ValueError("La contraseña debe tener entre 8 y 128 caracteres.")
    if not any(c.isalpha() for c in clave) or not any(c.isdigit() for c in clave):
        raise ValueError("La contraseña debe incluir al menos una letra y un número.")


def agregar_usuario(usuario, rol, clave):
    """Crea un usuario (o cambia la contraseña/rol de uno existente). Guarda solo el HASH."""
    usuario = usuario.strip().lower()
    if not PATRON_USUARIO.fullmatch(usuario):
        raise ValueError("El usuario debe tener 3 a 30 caracteres: letras minúsculas, números, punto, guion o guion bajo.")
    if rol not in ROLES:
        raise ValueError(f"El rol debe ser uno de: {', '.join(ROLES)}.")
    validar_clave_nueva(clave)

    usuarios = [u for u in cargar_usuarios() if u["usuario"] != usuario]
    usuarios.append({"usuario": usuario, "rol": rol, "clave_hash": generate_password_hash(clave)})
    estudiantes.guardar_json_atomico(_ruta("usuarios.json"), usuarios)
    try:
        os.chmod(_ruta("usuarios.json"), 0o600)
    except OSError:
        pass


def autenticar(usuario, clave):
    """Devuelve el usuario si las credenciales son correctas; si no, None."""
    registro = next((u for u in cargar_usuarios() if u["usuario"] == usuario), None)
    hash_guardado = registro["clave_hash"] if registro else _HASH_FALSO
    correcto = check_password_hash(hash_guardado, clave)
    return registro if (registro and correcto) else None


# ----------------------------------------------------------------------
# Bloqueo por intentos fallidos (anti fuerza bruta)
# ----------------------------------------------------------------------
def _limpiar_vencidos(clave, ahora):
    _fallos[clave] = [t for t in _fallos.get(clave, []) if ahora - t < VENTANA_SEGUNDOS]
    return _fallos[clave]


def segundos_de_bloqueo(usuario, ip):
    """Si hay bloqueo vigente devuelve los segundos que faltan; si no, 0."""
    ahora = time.time()
    with _candado:
        for clave, maximo in ((f"u:{usuario}", MAX_FALLOS_USUARIO), (f"ip:{ip}", MAX_FALLOS_IP)):
            fallos = _limpiar_vencidos(clave, ahora)
            if len(fallos) >= maximo:
                return int(VENTANA_SEGUNDOS - (ahora - fallos[0])) + 1
    return 0


def registrar_fallo(usuario, ip):
    ahora = time.time()
    with _candado:
        for clave in (f"u:{usuario}", f"ip:{ip}"):
            _limpiar_vencidos(clave, ahora).append(ahora)


def limpiar_fallos(usuario):
    with _candado:
        _fallos.pop(f"u:{usuario}", None)


def reiniciar_bloqueos():
    """Solo para las pruebas automáticas."""
    with _candado:
        _fallos.clear()


# ----------------------------------------------------------------------
# CSRF: un sitio malicioso no puede hacer que su navegador modifique datos por usted
# ----------------------------------------------------------------------
def token_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def csrf_valido():
    enviado = request.headers.get("X-CSRF-Token", "")
    esperado = session.get("csrf", "")
    return bool(esperado) and hmac.compare_digest(enviado.encode(), esperado.encode())


# ----------------------------------------------------------------------
# Respuestas de error, decoradores de acceso y cabeceras
# ----------------------------------------------------------------------
def error(mensaje, codigo, **extra):
    return jsonify(error=mensaje, **extra), codigo


def login_requerido(funcion):
    @wraps(funcion)
    def envoltura(*args, **kwargs):
        if "usuario" not in session:
            return error("Debe iniciar sesión.", 401)
        return funcion(*args, **kwargs)
    return envoltura


def rol_requerido(*roles):
    """Solo deja pasar a los usuarios con alguno de los roles indicados."""
    def decorador(funcion):
        @wraps(funcion)
        def envoltura(*args, **kwargs):
            if session.get("rol") not in roles:
                auditar("ACCESO_DENEGADO", f"{request.method} {request.path}")
                return error("No tiene permiso para esta operación.", 403)
            return funcion(*args, **kwargs)
        return envoltura
    return decorador


def aplicar_cabeceras(respuesta):
    respuesta.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    respuesta.headers["X-Content-Type-Options"] = "nosniff"
    respuesta.headers["X-Frame-Options"] = "DENY"
    respuesta.headers["Referrer-Policy"] = "no-referrer"
    respuesta.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if not request.path.startswith("/static/"):
        respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


# ----------------------------------------------------------------------
# Auditoría
# ----------------------------------------------------------------------
def _sanear(texto, maximo=200):
    """Quita saltos de línea y caracteres de control para que nadie pueda falsificar líneas del registro."""
    limpio = "".join(c for c in str(texto) if not unicodedata.category(c).startswith("C"))
    return limpio[:maximo]


def auditar(accion, detalle=""):
    """Anota en datos/auditoria.log: fecha | IP | usuario | acción | detalle. Nunca guarda contraseñas."""
    linea = " | ".join([
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        _sanear(request.remote_addr or "-", 45),
        _sanear(session.get("usuario", "-"), 30),
        _sanear(accion, 40),
        _sanear(detalle),
    ])
    try:
        with _candado_log:
            os.makedirs(estudiantes.CARPETA_DATOS, exist_ok=True)
            with open(_ruta("auditoria.log"), "a", encoding="utf-8") as archivo:
                archivo.write(linea + "\n")
    except OSError:
        pass   # un fallo del registro no debe tumbar el sistema
