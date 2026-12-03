"""
Módulo: pruebas_web.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: pruebas automáticas del BACKEND web y de su SEGURIDAD. Trabaja en una carpeta
temporal con usuarios de prueba: NO toca sus datos reales ni sus usuarios.

Uso:  python pruebas_web.py
"""

import json
import os
import re
import tempfile
from datetime import date

import estudiantes
import matriculas
import seguridad

ANIO = date.today().year
resultados = []


def verificar(grupo, descripcion, condicion):
    resultados.append((grupo, descripcion, bool(condicion)))


def preparar():
    carpeta = tempfile.mkdtemp(prefix="pruebas_web_")
    estudiantes.CARPETA_DATOS = carpeta
    estudiantes.ARCHIVO_ESTUDIANTES = os.path.join(carpeta, "estudiantes.json")
    matriculas.CARPETA_DATOS = carpeta
    matriculas.ARCHIVO_MATRICULAS = os.path.join(carpeta, "matriculas.json")
    seguridad.reiniciar_bloqueos()
    return carpeta


def token_de_login(cliente):
    pagina = cliente.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', pagina).group(1)


def iniciar_sesion(cliente, usuario, clave):
    """Devuelve (respuesta, token_csrf_nuevo)."""
    respuesta = cliente.post("/api/login", json={"usuario": usuario, "clave": clave},
                             headers={"X-CSRF-Token": token_de_login(cliente)})
    return respuesta, (respuesta.get_json() or {}).get("csrf")


def enviar(cliente, metodo, ruta, token, cuerpo=None):
    return cliente.open(ruta, method=metodo, json=cuerpo, headers={"X-CSRF-Token": token})


def datos_estudiante(dni, edad=8, **cambios):
    datos = {"dni": dni, "nombres": "Juan Carlos", "apellidos": "Perez Rojas",
             "fecha_nacimiento": f"15/03/{ANIO - edad}", "direccion": "Av. Pacífico 123, Nuevo Chimbote",
             "apoderado": "María Rojas", "telefono": "987654321"}
    datos.update(cambios)
    return datos


def main():
    carpeta = preparar()
    import app as modulo_app
    seguridad.agregar_usuario("secretaria1", "secretaria", "Clave2026seg")
    seguridad.agregar_usuario("direccion1", "direccion", "Direccion2026")
    aplicacion = modulo_app.crear_app()
    cliente = aplicacion.test_client()

    # ------------------------------------------------------------ SEGURIDAD
    G = "Seguridad"
    verificar(G, "Sin sesión, la API responde 401", cliente.get("/api/estudiantes").status_code == 401)
    r = cliente.get("/")
    verificar(G, "Sin sesión, la página principal redirige al login", r.status_code == 302 and "/login" in r.headers["Location"])

    r_mala, _ = iniciar_sesion(cliente, "secretaria1", "claveIncorrecta1")
    r_fantasma, _ = iniciar_sesion(cliente, "usuario.inexistente", "claveIncorrecta1")
    verificar(G, "Clave incorrecta: 401 con mensaje genérico", r_mala.status_code == 401)
    verificar(G, "El mensaje es idéntico si el usuario no existe (no revela usuarios)",
              r_mala.get_json()["error"] == r_fantasma.get_json()["error"])

    sin_token = cliente.post("/api/login", json={"usuario": "secretaria1", "clave": "Clave2026seg"})
    verificar(G, "Login sin token CSRF es rechazado (403)", sin_token.status_code == 403)

    seguridad.reiniciar_bloqueos()
    codigos = [iniciar_sesion(cliente, "secretaria1", "mal-" + str(i))[0].status_code for i in range(5)]
    sexto, _ = iniciar_sesion(cliente, "secretaria1", "Clave2026seg")        # ahora con la clave CORRECTA
    verificar(G, "Tras 5 fallos el usuario queda bloqueado (429), aunque la clave sea correcta",
              codigos == [401] * 5 and sexto.status_code == 429 and "Retry-After" in sexto.headers)
    seguridad.reiniciar_bloqueos()

    antes = token_de_login(cliente)
    r_ok, token = iniciar_sesion(cliente, "secretaria1", "Clave2026seg")
    verificar(G, "Login correcto (200)", r_ok.status_code == 200 and r_ok.get_json()["rol"] == "secretaria")
    verificar(G, "Se genera una sesión nueva con otro token CSRF (evita fijación de sesión)", token and token != antes)
    cookie = r_ok.headers.get("Set-Cookie", "")
    verificar(G, "Cookie de sesión HttpOnly y SameSite=Lax", "HttpOnly" in cookie and "SameSite=Lax" in cookie)

    cabeceras = cliente.get("/api/sesion").headers
    verificar(G, "Cabeceras: CSP, X-Frame-Options, nosniff y no-store",
              "default-src 'self'" in cabeceras.get("Content-Security-Policy", "")
              and cabeceras.get("X-Frame-Options") == "DENY"
              and cabeceras.get("X-Content-Type-Options") == "nosniff"
              and cabeceras.get("Cache-Control") == "no-store")

    verificar(G, "Operación que modifica datos SIN token CSRF: 403",
              cliente.post("/api/estudiantes", json=datos_estudiante("72345678")).status_code == 403)
    verificar(G, "Operación con token CSRF falso: 403",
              enviar(cliente, "POST", "/api/estudiantes", "token-falso", datos_estudiante("72345678")).status_code == 403)
    r_origen = cliente.post("/api/estudiantes", json=datos_estudiante("72345678"),
                            headers={"X-CSRF-Token": token, "Origin": "http://sitio-malicioso.com"})
    verificar(G, "Petición desde un origen ajeno: 403", r_origen.status_code == 403)

    grande = cliente.post("/api/estudiantes", data="x" * 40000, headers={"X-CSRF-Token": token, "Content-Type": "application/json"})
    verificar(G, "Envío mayor a 32 KB: 413", grande.status_code == 413)
    verificar(G, "Contenido que no es JSON: 400",
              cliente.post("/api/estudiantes", data="dni=1", headers={"X-CSRF-Token": token}).status_code == 400)

    texto_usuarios = open(os.path.join(carpeta, "usuarios.json"), encoding="utf-8").read()
    verificar(G, "Las contraseñas se guardan cifradas (nunca en texto plano)",
              "Clave2026seg" not in texto_usuarios and re.search(r'"clave_hash": "(scrypt|pbkdf2)', texto_usuarios))
    for clave_debil in ("12345678", "abcdefgh", "ab1"):
        try:
            seguridad.agregar_usuario("prueba", "secretaria", clave_debil)
            debil_aceptada = True
        except ValueError:
            debil_aceptada = False
        if debil_aceptada:
            break
    verificar(G, "Se rechazan contraseñas débiles (sin letra, sin número o muy cortas)", not debil_aceptada)

    # ------------------------------------------------------------ DATOS (secretaría)
    G = "Datos y reglas"
    r = enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("72345678"))
    verificar(G, "Registrar estudiante válido: 201", r.status_code == 201)
    verificar(G, "DNI duplicado: 409",
              enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("72345678")).status_code == 409)
    verificar(G, "DNI inválido (letras): 422",
              enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("ABC12345")).status_code == 422)
    r_xss = enviar(cliente, "POST", "/api/estudiantes", token,
                   datos_estudiante("72345679", nombres="<script>alert(1)</script>"))
    verificar(G, "Texto con código (XSS) en el nombre: 422 y no se guarda",
              r_xss.status_code == 422 and not estudiantes.buscar_estudiante(estudiantes.cargar_estudiantes(), "72345679"))
    verificar(G, "Fecha imposible (31/02): 422",
              enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("72345680", fecha_nacimiento="31/02/2018")).status_code == 422)
    verificar(G, "Teléfono inválido: 422",
              enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("72345681", telefono="123")).status_code == 422)
    verificar(G, "DNI con intento de inyección en la URL: 422",
              cliente.get("/api/estudiantes/1%20OR%201=1").status_code == 422)

    r = enviar(cliente, "POST", "/api/matriculas", token, {"dni": "72345678", "nivel": "Primaria", "grado": "3", "seccion": "A", "anio": ANIO})
    verificar(G, "Matrícula con vacantes: 201 con código", r.status_code == 201 and r.get_json()["codigo_matricula"] == f"M{ANIO}-0001")
    verificar(G, "Segunda matrícula activa del mismo año: 409",
              enviar(cliente, "POST", "/api/matriculas", token, {"dni": "72345678", "nivel": "Primaria", "grado": "4", "seccion": "A", "anio": ANIO}).status_code == 409)

    enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("73456789", edad=9))
    lista = matriculas.cargar_matriculas()
    for i in range(30):
        lista.append({"codigo_matricula": f"M{ANIO}-9{i:03d}", "dni_estudiante": f"7000{i:04d}", "nivel": "Primaria",
                      "grado": "3", "seccion": "B", "anio_academico": ANIO, "fecha_matricula": f"10/01/{ANIO}", "estado": "Activa"})
    matriculas.guardar_matriculas(lista)
    r = enviar(cliente, "POST", "/api/matriculas", token, {"dni": "73456789", "nivel": "Primaria", "grado": "3", "seccion": "B", "anio": ANIO})
    verificar(G, "Sección llena: 409 con sugerencia de otras secciones", r.status_code == 409 and r.get_json().get("secciones_con_cupo"))

    enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("74567890", edad=6))
    r = enviar(cliente, "POST", "/api/matriculas", token, {"dni": "74567890", "nivel": "Primaria", "grado": "6", "seccion": "A", "anio": ANIO})
    verificar(G, "Edad menor a la mínima del grado: 422", r.status_code == 422 and "edad mínima" in r.get_json()["error"])
    verificar(G, "Grado inexistente para el nivel: 422",
              enviar(cliente, "POST", "/api/matriculas", token, {"dni": "74567890", "nivel": "Secundaria", "grado": "6", "seccion": "A", "anio": ANIO}).status_code == 422)

    verificar(G, "No se elimina un estudiante con matrículas: 409",
              enviar(cliente, "DELETE", "/api/estudiantes/72345678", token).status_code == 409)
    r = enviar(cliente, "PUT", f"/api/matriculas/M{ANIO}-0001", token, {"accion": "estado", "estado": "Retirada"})
    verificar(G, "Cambiar el estado de una matrícula", r.status_code == 200 and r.get_json()["estado"] == "Retirada")
    r = enviar(cliente, "PUT", f"/api/matriculas/M{ANIO}-0001", token, {"accion": "ubicacion", "nivel": "Primaria", "grado": "3", "seccion": "C"})
    verificar(G, "Cambiar ubicación de una matrícula retirada: 409", r.status_code == 409)
    verificar(G, "Eliminar matrícula",
              enviar(cliente, "DELETE", f"/api/matriculas/M{ANIO}-0001", token).status_code == 200)
    verificar(G, "Eliminar estudiante sin matrículas",
              enviar(cliente, "DELETE", "/api/estudiantes/72345678", token).status_code == 200)

    # ------------------------------------------------------------ REPORTES
    G = "Reportes"
    v = cliente.get(f"/api/reportes/vacantes?nivel=Primaria&anio={ANIO}")
    verificar(G, "Vacantes por grado y sección", v.status_code == 200 and len(v.get_json()["grados"]) == 6)
    verificar(G, "Resumen funcional", cliente.get(f"/api/reportes/resumen?anio={ANIO}").status_code == 200)
    e = cliente.get(f"/api/reportes/estadisticas?anio={ANIO}")
    verificar(G, "Estadísticas con NumPy", e.status_code == 200 and e.get_json()["niveles"][0]["secciones_llenas"] == 1)
    c = cliente.get(f"/api/reportes/consulta-logica?edad=7&anio={ANIO}").get_json()
    grados = {(r["nivel"], r["grado"]) for r in c["respuestas"]}
    verificar(G, "Consulta lógica para 7 años: Primaria 1° y 2°", grados == {("Primaria", "1"), ("Primaria", "2")})
    c14 = cliente.get(f"/api/reportes/consulta-logica?edad=14&anio={ANIO}").get_json()
    verificar(G, "Consulta lógica para 14 años: solo Secundaria 1° a 3° (regla de edad máxima)",
              {(r["nivel"], r["grado"]) for r in c14["respuestas"]} == {("Secundaria", "1"), ("Secundaria", "2"), ("Secundaria", "3")})
    r_viejo = enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("76789012", edad=14))
    r_mat = enviar(cliente, "POST", "/api/matriculas", token, {"dni": "76789012", "nivel": "Primaria", "grado": "1", "seccion": "C", "anio": ANIO})
    verificar(G, "Un estudiante de 14 años no puede matricularse en 1° de primaria (edad máxima): 422",
              r_viejo.status_code == 201 and r_mat.status_code == 422 and "edad máxima" in r_mat.get_json()["error"])
    verificar(G, "Edad fuera de rango en la consulta: 422",
              cliente.get(f"/api/reportes/consulta-logica?edad=99&anio={ANIO}").status_code == 422)

    # ------------------------------------------------------------ ESTUDIANTES POR AULA, PANEL Y CONSTANCIA
    G = "Aulas, panel y constancia"
    enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("77111222", edad=8))
    r_aula = enviar(cliente, "POST", "/api/matriculas", token, {"dni": "77111222", "nivel": "Primaria", "grado": "2", "seccion": "C", "anio": ANIO})
    codigo_aula = r_aula.get_json()["codigo_matricula"]

    lista_aula = cliente.get(f"/api/estudiantes?nivel=Primaria&grado=2&seccion=C&anio={ANIO}").get_json()
    fila = next((e for e in lista_aula["items"] if e["dni"] == "77111222"), None)
    verificar(G, "La lista de estudiantes trae nivel, grado y sección de su matrícula activa",
              fila and (fila["nivel"], fila["grado"], fila["seccion"]) == ("Primaria", "2", "C"))
    verificar(G, "Filtrar por Secundaria no muestra a un estudiante de Primaria",
              all(e["dni"] != "77111222" for e in cliente.get(f"/api/estudiantes?nivel=Secundaria&anio={ANIO}").get_json()["items"]))
    sin_aula = next(e for e in cliente.get("/api/estudiantes?q=73456789").get_json()["items"] if e["dni"] == "73456789")
    verificar(G, "Un estudiante sin matrícula activa aparece sin nivel, grado ni sección", sin_aula["nivel"] is None)
    verificar(G, "Grado sin nivel o nivel inexistente en el filtro: 422",
              cliente.get("/api/estudiantes?grado=2").status_code == 422 and cliente.get("/api/estudiantes?nivel=Inicial").status_code == 422)

    panel = cliente.get(f"/api/panel?anio={ANIO}").get_json()
    verificar(G, "Panel: totales de estudiantes y matrículas activas",
              panel["estudiantes_total"] == len(estudiantes.cargar_estudiantes()) and panel["matriculas_activas"] == 31)
    verificar(G, "Panel: capacidad por nivel (Primaria 900, Secundaria 750) y vacantes libres",
              [(n["nivel"], n["capacidad"]) for n in panel["niveles"]] == [("Primaria", 900), ("Secundaria", 750)]
              and panel["vacantes_libres"] == 1650 - 31)
    verificar(G, "Panel: la sección llena se cuenta y la última matrícula aparece primero",
              panel["niveles"][0]["por_grado"][2]["secciones_llenas"] == 1 and panel["ultimas"][0]["codigo_matricula"] == codigo_aula)

    r_const = cliente.get(f"/constancia/{codigo_aula}")
    pagina = r_const.get_data(as_text=True)
    verificar(G, "Constancia de una matrícula activa: 200 con los datos del estudiante",
              r_const.status_code == 200 and "Constancia de matrícula" in pagina and "77111222" in pagina and "PEREZ ROJAS" in pagina)
    verificar(G, "Constancia de un código inválido: 422 y de uno inexistente: 404",
              cliente.get("/constancia/ABC").status_code == 422 and cliente.get(f"/constancia/M{ANIO}-0099").status_code == 404)
    verificar(G, "Sin sesión, la constancia redirige al login", aplicacion.test_client().get(f"/constancia/{codigo_aula}").status_code == 302)
    enviar(cliente, "PUT", f"/api/matriculas/{codigo_aula}", token, {"accion": "estado", "estado": "Retirada"})
    verificar(G, "No se emite constancia de una matrícula retirada: 409", cliente.get(f"/constancia/{codigo_aula}").status_code == 409)

    # ------------------------------------------------------------ NÓMINA EN EXCEL Y FICHA
    G = "Nómina en Excel y ficha"
    enviar(cliente, "POST", "/api/estudiantes", token, datos_estudiante("77333444", edad=10))
    enviar(cliente, "POST", "/api/matriculas", token, {"dni": "77333444", "nivel": "Primaria", "grado": "4", "seccion": "D", "anio": ANIO})
    r_nom = cliente.get(f"/descargar/nomina?nivel=Primaria&grado=4&seccion=D&anio={ANIO}")
    verificar(G, "La nómina se descarga como archivo de Excel (.xlsx)",
              r_nom.status_code == 200 and r_nom.data[:2] == b"PK" and "nomina_Primaria_4D" in r_nom.headers.get("Content-Disposition", "")
              and "spreadsheetml" in r_nom.headers.get("Content-Type", ""))
    import io, zipfile
    hoja = zipfile.ZipFile(io.BytesIO(r_nom.data)).read("xl/worksheets/sheet1.xml").decode("utf-8")
    verificar(G, "La nómina trae el título, los encabezados y a los estudiantes del aula",
              "Nómina de matrícula" in hoja and "Apoderado" in hoja and "77333444" in hoja and "Perez Rojas" in hoja)
    verificar(G, "Nómina sin nivel, grado o sección completos: 422",
              cliente.get("/descargar/nomina?nivel=Primaria&grado=3").status_code == 422
              and cliente.get("/descargar/nomina?nivel=Inicial&grado=3&seccion=B").status_code == 422)
    verificar(G, "Sin sesión, la nómina redirige al login",
              aplicacion.test_client().get("/descargar/nomina?nivel=Primaria&grado=3&seccion=B").status_code == 302)

    ficha = cliente.get("/api/estudiantes/77111222/ficha").get_json()
    verificar(G, "Ficha: datos del estudiante y su historial de matrículas",
              ficha["estudiante"]["dni"] == "77111222" and len(ficha["matriculas"]) == 1
              and ficha["matriculas"][0]["codigo_matricula"] == codigo_aula)
    verificar(G, "Ficha de un DNI inexistente: 404 y de un DNI inválido: 422",
              cliente.get("/api/estudiantes/70000001/ficha").status_code == 404 and cliente.get("/api/estudiantes/abc/ficha").status_code == 422)

    # ------------------------------------------------------------ ROLES
    G = "Roles"
    cliente_dir = aplicacion.test_client()
    _, token_dir = iniciar_sesion(cliente_dir, "direccion1", "Direccion2026")
    verificar(G, "Dirección puede consultar y ver reportes",
              cliente_dir.get("/api/estudiantes").status_code == 200 and cliente_dir.get(f"/api/reportes/resumen?anio={ANIO}").status_code == 200)
    verificar(G, "Dirección NO puede registrar estudiantes (403)",
              enviar(cliente_dir, "POST", "/api/estudiantes", token_dir, datos_estudiante("75678901")).status_code == 403)
    verificar(G, "Dirección NO puede eliminar matrículas (403)",
              enviar(cliente_dir, "DELETE", f"/api/matriculas/M{ANIO}-9000", token_dir).status_code == 403)

    # ------------------------------------------------------------ SESIÓN Y AUDITORÍA
    G = "Sesión y auditoría"
    enviar(cliente, "POST", "/api/logout", token)
    verificar(G, "Tras cerrar sesión la API vuelve a responder 401", cliente.get("/api/sesion").status_code == 401)
    registro = open(os.path.join(carpeta, "auditoria.log"), encoding="utf-8").read()
    verificar(G, "La auditoría registra inicios de sesión (fallidos y correctos) y operaciones",
              all(x in registro for x in ("LOGIN_FALLIDO", "LOGIN_OK", "ESTUDIANTE_CREADO", "MATRICULA_CREADA", "ACCESO_DENEGADO", "CONSTANCIA_EMITIDA", "NOMINA_EXPORTADA")))
    verificar(G, "La auditoría no guarda contraseñas", "Clave2026seg" not in registro and "claveIncorrecta1" not in registro)

    # ------------------------------------------------------------ RESULTADO
    print("\nRESULTADO DE LAS PRUEBAS DEL BACKEND Y LA SEGURIDAD")
    print("=" * 100)
    grupo_actual = None
    for grupo, descripcion, ok in resultados:
        if grupo != grupo_actual:
            print(f"\n[{grupo}]")
            grupo_actual = grupo
        print(f"  {'OK    ' if ok else 'FALLÓ '} {descripcion}")
    aprobadas = sum(1 for r in resultados if r[2])
    print("\n" + "-" * 100)
    print(f"Pruebas aprobadas: {aprobadas} de {len(resultados)}")


if __name__ == "__main__":
    main()