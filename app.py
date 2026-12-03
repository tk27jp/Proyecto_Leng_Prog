# -*- coding: utf-8 -*-
"""
Módulo: app.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: BACKEND web (Flask). Expone una API JSON que usa el frontend (carpeta templates/ y static/).
Seguridad: inicio de sesión con roles, sesiones con tiempo límite, token CSRF, bloqueo por intentos
fallidos, validación en el servidor, cabeceras de seguridad y registro de auditoría.

Para ejecutar:  python app.py      y abrir  http://127.0.0.1:5000
"""

import logging
import os
from datetime import timedelta
from urllib.parse import urlparse

from flask import Flask, Response, jsonify, redirect, render_template, request, session
from werkzeug.exceptions import HTTPException

import seguridad
import servicios
from seguridad import auditar, error, login_requerido, rol_requerido
from servicios import ErrorNegocio


def crear_app():
    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=seguridad.obtener_clave_secreta(),
        SESSION_COOKIE_NAME="matricula_sesion",
        SESSION_COOKIE_HTTPONLY=True,                       # JavaScript no puede leer la cookie
        SESSION_COOKIE_SAMESITE="Lax",                      # no se envía desde otros sitios
        SESSION_COOKIE_SECURE=os.environ.get("MATRICULA_HTTPS") == "1",   # activar si se usa HTTPS
        PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),   # la sesión vence tras 30 min sin actividad
        SESSION_REFRESH_EACH_REQUEST=True,
        MAX_CONTENT_LENGTH=32 * 1024,                       # no se aceptan envíos de más de 32 KB
    )
    app.json.ensure_ascii = False
    app.after_request(seguridad.aplicar_cabeceras)

    # ------------------------------------------------------------------
    # Controles que se aplican a TODAS las peticiones de la API
    # ------------------------------------------------------------------
    @app.before_request
    def controles_api():
        if not request.path.startswith("/api/"):
            return None
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            origen = request.headers.get("Origin")
            if origen and urlparse(origen).netloc != request.host:
                auditar("CSRF_ORIGEN", origen)
                return error("Origen no permitido.", 403)
            if not seguridad.csrf_valido():
                auditar("CSRF_TOKEN", request.path)
                return error("Token de seguridad inválido. Recargue la página.", 403)
        return None

    def cuerpo_json():
        datos = request.get_json(silent=True)
        if not isinstance(datos, dict):
            raise ErrorNegocio("Se esperaba un JSON válido.", 400)
        return datos

    @app.errorhandler(ErrorNegocio)
    def manejar_error_negocio(e):
        return error(e.mensaje, e.codigo, **e.extra)

    @app.errorhandler(404)
    def no_encontrado(_):
        return error("Recurso no encontrado.", 404) if request.path.startswith("/api/") else ("No encontrado", 404)

    @app.errorhandler(405)
    def metodo_no_permitido(_):
        return error("Método no permitido.", 405)

    @app.errorhandler(413)
    def demasiado_grande(_):
        return error("El envío es demasiado grande.", 413)

    @app.errorhandler(Exception)
    def error_inesperado(e):
        if isinstance(e, HTTPException):                  # errores HTTP normales (400, 415...)
            return error(e.description, e.code)
        # El detalle técnico va al registro del servidor; al usuario solo un mensaje genérico
        app.logger.exception("Error inesperado")
        return error("Error interno del servidor.", 500)

    # ------------------------------------------------------------------
    # Páginas (frontend)
    # ------------------------------------------------------------------
    @app.get("/login")
    def pagina_login():
        if "usuario" in session:
            return redirect("/")
        return render_template("login.html", csrf=seguridad.token_csrf(), colegio=servicios.NOMBRE_OFICIAL)

    @app.get("/")
    def pagina_principal():
        if "usuario" not in session:
            return redirect("/login")
        return render_template("index.html", colegio=servicios.NOMBRE_COLEGIO)

    @app.get("/descargar/nomina")
    def descargar_nomina():
        """Nómina de un aula (nivel + grado + sección) en Excel."""
        if "usuario" not in session:
            return redirect("/login")
        try:
            nombre, contenido = servicios.nomina_xlsx(
                request.args.get("nivel", ""), request.args.get("grado", ""),
                request.args.get("seccion", ""), request.args.get("anio"))
        except ErrorNegocio as e:
            return Response(e.mensaje, status=e.codigo, mimetype="text/plain")
        auditar("NOMINA_EXPORTADA", nombre)
        return Response(contenido, mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="{nombre}"'})

    @app.get("/constancia/<codigo>")
    def pagina_constancia(codigo):
        """Constancia de matrícula lista para imprimir (o guardar como PDF desde el navegador)."""
        if "usuario" not in session:
            return redirect("/login")
        try:
            datos = servicios.datos_constancia(codigo)
        except ErrorNegocio as e:
            return Response(e.mensaje, status=e.codigo, mimetype="text/plain")
        auditar("CONSTANCIA_EMITIDA", datos["codigo"])
        return render_template("constancia.html", **datos)

    # ------------------------------------------------------------------
    # Sesión
    # ------------------------------------------------------------------
    def datos_sesion():
        return {"usuario": session["usuario"], "rol": session["rol"], "csrf": seguridad.token_csrf(),
                "colegio": servicios.NOMBRE_COLEGIO}

    @app.post("/api/login")
    def api_login():
        datos = cuerpo_json()
        usuario = str(datos.get("usuario", "")).strip().lower()[:30]
        clave = datos.get("clave", "")
        clave = clave if isinstance(clave, str) and len(clave) <= 128 else ""
        ip = request.remote_addr or "-"

        espera = seguridad.segundos_de_bloqueo(usuario, ip)
        if espera:
            auditar("LOGIN_BLOQUEADO", usuario)
            respuesta, codigo = error(f"Demasiados intentos fallidos. Espere {espera} segundos.", 429)
            respuesta.headers["Retry-After"] = str(espera)
            return respuesta, codigo

        registro = seguridad.autenticar(usuario, clave)
        if registro is None:
            seguridad.registrar_fallo(usuario, ip)
            auditar("LOGIN_FALLIDO", usuario)
            return error("Usuario o contraseña incorrectos.", 401)   # mismo mensaje exista o no el usuario

        seguridad.limpiar_fallos(usuario)
        session.clear()                                  # sesión nueva: evita la fijación de sesión
        session.permanent = True
        session["usuario"], session["rol"] = registro["usuario"], registro["rol"]
        seguridad.token_csrf()
        auditar("LOGIN_OK", f"rol={registro['rol']}")
        return jsonify(datos_sesion())

    @app.post("/api/logout")
    def api_logout():
        auditar("LOGOUT")
        session.clear()
        return jsonify(ok=True)

    @app.get("/api/sesion")
    @login_requerido
    def api_sesion():
        return jsonify(datos_sesion())

    @app.get("/api/config")
    @login_requerido
    def api_config():
        return jsonify(servicios.datos_config())

    # ------------------------------------------------------------------
    # Estudiantes (leer: ambos roles; escribir: solo secretaría)
    # ------------------------------------------------------------------
    @app.get("/api/estudiantes")
    @login_requerido
    def api_listar_estudiantes():
        return jsonify(servicios.listar_estudiantes(
            request.args.get("q", ""), request.args.get("pagina", 1), request.args.get("nivel", ""),
            request.args.get("grado", ""), request.args.get("seccion", ""), request.args.get("anio")))

    @app.get("/api/panel")
    @login_requerido
    def api_panel():
        return jsonify(servicios.datos_panel(request.args.get("anio")))

    @app.get("/api/estudiantes/<dni>/ficha")
    @login_requerido
    def api_ficha_estudiante(dni):
        return jsonify(servicios.datos_ficha(dni))

    @app.get("/api/estudiantes/<dni>")
    @login_requerido
    def api_obtener_estudiante(dni):
        return jsonify(servicios.obtener_estudiante(dni))

    @app.post("/api/estudiantes")
    @login_requerido
    @rol_requerido("secretaria")
    def api_crear_estudiante():
        est = servicios.crear_estudiante(cuerpo_json())
        auditar("ESTUDIANTE_CREADO", est["dni"])
        return jsonify(est), 201

    @app.put("/api/estudiantes/<dni>")
    @login_requerido
    @rol_requerido("secretaria")
    def api_actualizar_estudiante(dni):
        est = servicios.actualizar_estudiante(dni, cuerpo_json())
        auditar("ESTUDIANTE_MODIFICADO", dni)
        return jsonify(est)

    @app.delete("/api/estudiantes/<dni>")
    @login_requerido
    @rol_requerido("secretaria")
    def api_eliminar_estudiante(dni):
        servicios.eliminar_estudiante(dni)
        auditar("ESTUDIANTE_ELIMINADO", dni)
        return jsonify(ok=True)

    # ------------------------------------------------------------------
    # Matrículas
    # ------------------------------------------------------------------
    @app.get("/api/matriculas")
    @login_requerido
    def api_listar_matriculas():
        filtros = {c: request.args.get(c, "") for c in ("anio", "nivel", "grado", "seccion", "estado")}
        return jsonify(servicios.listar_matriculas(filtros, request.args.get("pagina", 1)))

    @app.get("/api/matriculas/<codigo>")
    @login_requerido
    def api_obtener_matricula(codigo):
        return jsonify(servicios.obtener_matricula(codigo))

    @app.post("/api/matriculas")
    @login_requerido
    @rol_requerido("secretaria")
    def api_crear_matricula():
        mat = servicios.crear_matricula(cuerpo_json())
        auditar("MATRICULA_CREADA", mat["codigo_matricula"])
        return jsonify(mat), 201

    @app.put("/api/matriculas/<codigo>")
    @login_requerido
    @rol_requerido("secretaria")
    def api_modificar_matricula(codigo):
        mat = servicios.modificar_matricula(codigo, cuerpo_json())
        auditar("MATRICULA_MODIFICADA", codigo)
        return jsonify(mat)

    @app.delete("/api/matriculas/<codigo>")
    @login_requerido
    @rol_requerido("secretaria")
    def api_eliminar_matricula(codigo):
        servicios.eliminar_matricula(codigo)
        auditar("MATRICULA_ELIMINADA", codigo)
        return jsonify(ok=True)

    # ------------------------------------------------------------------
    # Reportes (ambos roles)
    # ------------------------------------------------------------------
    @app.get("/api/reportes/vacantes")
    @login_requerido
    def api_reporte_vacantes():
        return jsonify(servicios.reporte_vacantes(request.args.get("nivel", ""),
                                                  request.args.get("anio", servicios.date.today().year)))

    @app.get("/api/reportes/resumen")
    @login_requerido
    def api_reporte_resumen():
        return jsonify(servicios.reporte_resumen(request.args.get("anio", servicios.date.today().year)))

    @app.get("/api/reportes/estadisticas")
    @login_requerido
    def api_reporte_estadisticas():
        return jsonify(servicios.reporte_estadisticas(request.args.get("anio", servicios.date.today().year)))

    @app.get("/api/reportes/consulta-logica")
    @login_requerido
    def api_consulta_logica():
        return jsonify(servicios.consulta_logica(request.args.get("edad"), request.args.get("dni", ""),
                                                 request.args.get("anio", servicios.date.today().year)))

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    aplicacion = crear_app()
    if not seguridad.cargar_usuarios():
        print("\n[!] Todavía no hay usuarios. Cree uno con:  python crear_usuario.py\n")
    # Solo escucha en el equipo local (127.0.0.1) y con el modo depuración APAGADO
    aplicacion.run(host=os.environ.get("MATRICULA_HOST", "127.0.0.1"),
                   port=int(os.environ.get("MATRICULA_PORT", "5000")), debug=False)