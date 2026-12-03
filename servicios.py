# -*- coding: utf-8 -*-
"""
Módulo: servicios.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: lógica de negocio del BACKEND web. Es lo mismo que hacen los módulos de
consola (estudiantes.py y matriculas.py) pero sin input() ni print(): recibe datos,
los valida con rigor (el servidor nunca confía en lo que envía el navegador),
aplica las reglas y devuelve diccionarios listos para convertir en JSON.
Reutiliza los mismos archivos de datos, validaciones y reglas lógicas.
"""

import re
import threading
import unicodedata
from datetime import date

import exportar
import reglas_logicas
from configuracion import (
    ESTADOS, GRADOS, NIVELES, NOMBRE_COLEGIO, NOMBRE_OFICIAL, SECCIONES, UBICACION_COLEGIO,
    VACANTES_POR_SECCION, edad_maxima, edad_minima, fecha_corte,
)
from estudiantes import (
    buscar_estudiante, cargar_estudiantes, guardar_estudiantes, validar_dni, validar_fecha,
    validar_telefono,
)
from funcional import (
    contar_por, filtrar, filtrar_matriculas, ordenar_por, por_anio, por_estado,
    por_nivel_grado, por_seccion, todos,
)
from matriculas import (
    cargar_matriculas, contar_ocupadas, edad_al_corte, generar_codigo, guardar_matriculas,
)
from modelos import Estudiante, Matricula, etiqueta_grado

# Un solo candado: evita que dos peticiones simultáneas lean y escriban el mismo archivo a la vez
BLOQUEO = threading.RLock()
POR_PAGINA = 25


class ErrorNegocio(Exception):
    """Error esperado (dato inválido, regla incumplida...). Lleva el código HTTP que corresponde."""

    def __init__(self, mensaje, codigo=400, **extra):
        super().__init__(mensaje)
        self.mensaje, self.codigo, self.extra = mensaje, codigo, extra


# ----------------------------------------------------------------------
# Validación de datos de entrada (lista blanca: solo se aceptan caracteres esperados)
# ----------------------------------------------------------------------
def _texto(valor, campo, maximo, obligatorio=True):
    if not isinstance(valor, str):
        raise ErrorNegocio(f"{campo}: debe ser texto.", 422)
    valor = " ".join(valor.split())                        # quita saltos de línea y espacios repetidos
    if not valor:
        if obligatorio:
            raise ErrorNegocio(f"{campo} es obligatorio.", 422)
        return ""
    if len(valor) > maximo:
        raise ErrorNegocio(f"{campo}: máximo {maximo} caracteres.", 422)
    if any(unicodedata.category(c).startswith("C") for c in valor):
        raise ErrorNegocio(f"{campo}: contiene caracteres no permitidos.", 422)
    return valor


def _nombre(valor, campo):
    valor = _texto(valor, campo, 60)
    if not all(c.isalpha() or c in " '.-" for c in valor):
        raise ErrorNegocio(f"{campo}: solo se permiten letras, espacios, apóstrofe, punto y guion.", 422)
    return valor.title()


def _direccion(valor, campo="Dirección"):
    valor = _texto(valor, campo, 120)
    if not all(c.isalnum() or c in " .,#°º-/'()" for c in valor):
        raise ErrorNegocio(f"{campo}: contiene caracteres no permitidos.", 422)
    return valor


def _validar_dni(valor):
    if not isinstance(valor, str) or not validar_dni(valor):
        raise ErrorNegocio("DNI inválido: debe tener exactamente 8 dígitos numéricos.", 422)
    return valor


def _validar_anio(valor):
    actual = date.today().year
    if isinstance(valor, bool) or not (isinstance(valor, int) or (isinstance(valor, str) and valor.isascii() and valor.isdigit())):
        raise ErrorNegocio("Año académico inválido.", 422)
    anio = int(valor)
    if not actual - 1 <= anio <= actual + 1:
        raise ErrorNegocio(f"Año académico inválido: debe estar entre {actual - 1} y {actual + 1}.", 422)
    return anio


def _validar_ubicacion(nivel, grado, seccion):
    if nivel not in NIVELES:
        raise ErrorNegocio("Nivel inválido.", 422)
    grado = str(grado)
    if grado not in GRADOS[nivel]:
        raise ErrorNegocio(f"Grado inválido para {nivel}.", 422)
    if seccion not in SECCIONES:
        raise ErrorNegocio("Sección inválida.", 422)
    return nivel, grado, seccion


def _validar_estudiante(datos):
    """Valida y normaliza los datos de un estudiante (sin el DNI)."""
    fecha = validar_fecha(datos.get("fecha_nacimiento", "")) if isinstance(datos.get("fecha_nacimiento"), str) else None
    if not fecha:
        raise ErrorNegocio("Fecha de nacimiento inválida: use dd/mm/aaaa y una fecha que no sea futura.", 422)
    estudiante = Estudiante("0" * 8, "x", "x", fecha, "x", "x", "x")
    if not 3 <= estudiante.calcular_edad() <= 30:
        raise ErrorNegocio("Fecha de nacimiento fuera de rango (el estudiante debe tener entre 3 y 30 años).", 422)
    telefono = datos.get("telefono", "")
    if not isinstance(telefono, str) or not validar_telefono(telefono):
        raise ErrorNegocio("Teléfono inválido: debe tener 9 dígitos numéricos.", 422)
    return {
        "nombres": _nombre(datos.get("nombres"), "Nombres"),
        "apellidos": _nombre(datos.get("apellidos"), "Apellidos"),
        "fecha_nacimiento": fecha,
        "direccion": _direccion(datos.get("direccion")),
        "apoderado": _nombre(datos.get("apoderado"), "Apoderado"),
        "telefono": telefono,
    }


def paginar(lista, pagina):
    try:
        pagina = max(1, int(pagina))
    except (TypeError, ValueError):
        pagina = 1
    total = len(lista)
    paginas = max(1, -(-total // POR_PAGINA))
    pagina = min(pagina, paginas)
    inicio = (pagina - 1) * POR_PAGINA
    return {"items": lista[inicio:inicio + POR_PAGINA], "total": total, "pagina": pagina, "paginas": paginas}


# ----------------------------------------------------------------------
# Configuración para el frontend
# ----------------------------------------------------------------------
def datos_config():
    return {
        "colegio": NOMBRE_COLEGIO, "ubicacion": UBICACION_COLEGIO,
        "niveles": list(NIVELES), "grados": {n: list(g) for n, g in GRADOS.items()},
        "secciones": list(SECCIONES), "estados": list(ESTADOS),
        "vacantes_por_seccion": VACANTES_POR_SECCION, "anio": date.today().year,
    }


# ----------------------------------------------------------------------
# Estudiantes
# ----------------------------------------------------------------------
def _ficha_estudiante(est, matricula=None, con_matricula=False):
    ficha = dict(est)
    ficha["edad"] = Estudiante.desde_diccionario(est).calcular_edad()
    if con_matricula:       # nivel, grado y sección de su matrícula activa (None si no tiene)
        for campo in ("nivel", "grado", "seccion"):
            ficha[campo] = matricula[campo] if matricula else None
    return ficha


def listar_estudiantes(q="", pagina=1, nivel="", grado="", seccion="", anio=None):
    """Lista estudiantes con su nivel, grado y sección (matrícula activa del año).

    Si se indica nivel, grado o sección, solo salen los estudiantes matriculados ahí.
    """
    q = " ".join(str(q or "").lower().split())[:60]
    nivel, grado, seccion = (str(valor or "") for valor in (nivel, grado, seccion))
    if nivel and nivel not in NIVELES:
        raise ErrorNegocio("Nivel inválido.", 422)
    if grado and (not nivel or grado not in GRADOS[nivel]):
        raise ErrorNegocio("Grado inválido.", 422)
    if seccion and seccion not in SECCIONES:
        raise ErrorNegocio("Sección inválida.", 422)
    anio = _validar_anio(anio) if anio not in (None, "") else date.today().year

    with BLOQUEO:
        lista, todas = cargar_estudiantes(), cargar_matriculas()
    activas = filtrar_matriculas(todas, todos(por_anio(anio), por_estado("Activa")))
    vigente = {m["dni_estudiante"]: m for m in activas}

    if q:
        lista = filtrar(lista, lambda e: q in e["dni"] or q in e["apellidos"].lower()
                        or q in e["nombres"].lower() or q in f"{e['nombres']} {e['apellidos']}".lower())
    if nivel or grado or seccion:
        def esta_en_el_aula(e):
            m = vigente.get(e["dni"])
            return bool(m) and (not nivel or m["nivel"] == nivel) \
                and (not grado or m["grado"] == grado) and (not seccion or m["seccion"] == seccion)
        lista = filtrar(lista, esta_en_el_aula)
    def orden_por_aula(e):      # Primaria antes que Secundaria, luego grado, sección y apellidos
        m = vigente.get(e["dni"])
        if m:
            return (NIVELES.index(m["nivel"]), int(m["grado"]), m["seccion"], e["apellidos"], e["nombres"])
        return (len(NIVELES), 0, "", e["apellidos"], e["nombres"])      # sin matrícula activa: al final
    lista = ordenar_por(lista, orden_por_aula)
    resultado = paginar(lista, pagina)
    resultado["items"] = [_ficha_estudiante(e, vigente.get(e["dni"]), con_matricula=True) for e in resultado["items"]]
    return resultado


def obtener_estudiante(dni):
    with BLOQUEO:
        est = buscar_estudiante(cargar_estudiantes(), _validar_dni(dni))
    if not est:
        raise ErrorNegocio("No se encontró un estudiante con ese DNI.", 404)
    return _ficha_estudiante(est)


def crear_estudiante(datos):
    dni = _validar_dni(datos.get("dni"))
    limpio = _validar_estudiante(datos)
    with BLOQUEO:
        lista = cargar_estudiantes()
        if buscar_estudiante(lista, dni):
            raise ErrorNegocio("Ya existe un estudiante registrado con ese DNI.", 409)
        est = Estudiante(dni=dni, **limpio).a_diccionario()
        lista.append(est)
        guardar_estudiantes(lista)
    return _ficha_estudiante(est)


def actualizar_estudiante(dni, datos):
    limpio = _validar_estudiante(datos)
    with BLOQUEO:
        lista = cargar_estudiantes()
        est = buscar_estudiante(lista, _validar_dni(dni))
        if not est:
            raise ErrorNegocio("No se encontró un estudiante con ese DNI.", 404)
        objeto = Estudiante.desde_diccionario(est)
        objeto.actualizar_datos(**limpio)                  # el DNI no se puede cambiar
        est.update(objeto.a_diccionario())
        guardar_estudiantes(lista)
    return _ficha_estudiante(est)


def eliminar_estudiante(dni):
    with BLOQUEO:
        lista = cargar_estudiantes()
        est = buscar_estudiante(lista, _validar_dni(dni))
        if not est:
            raise ErrorNegocio("No se encontró un estudiante con ese DNI.", 404)
        if any(m["dni_estudiante"] == est["dni"] for m in cargar_matriculas()):
            raise ErrorNegocio("No se puede eliminar: el estudiante tiene matrículas registradas.", 409)
        lista.remove(est)
        guardar_estudiantes(lista)


# ----------------------------------------------------------------------
# Matrículas
# ----------------------------------------------------------------------
def _ficha_matricula(mat, por_dni):
    ficha = dict(mat)
    est = por_dni.get(mat["dni_estudiante"])
    ficha["estudiante"] = f"{est['apellidos']}, {est['nombres']}" if est else "(no encontrado)"
    ficha["apoderado"] = est["apoderado"] if est else ""
    return ficha


def _por_dni():
    return {e["dni"]: e for e in cargar_estudiantes()}


def _rechazar_si_no_cumple(motivo, edad, nivel, grado, seccion, matriculas, anio):
    if motivo == "edad":
        if edad < edad_minima(nivel, grado):
            raise ErrorNegocio(f"No cumple la edad mínima: tiene {edad} años al 31/03/{anio} y "
                               f"{nivel} {grado}° exige {edad_minima(nivel, grado)} años como mínimo.", 422)
        raise ErrorNegocio(f"Supera la edad máxima permitida: tiene {edad} años al 31/03/{anio} y "
                           f"{nivel} {grado}° admite hasta {edad_maxima(nivel, grado)} años.", 422)
    if motivo == "vacantes":
        con_cupo = [{"seccion": s, "vacantes": v}
                    for s, v in reglas_logicas.secciones_con_cupo(matriculas, anio, nivel, grado)]
        raise ErrorNegocio(f"La sección {seccion} está llena ({VACANTES_POR_SECCION}/{VACANTES_POR_SECCION}).",
                           409, secciones_con_cupo=con_cupo)


def listar_matriculas(filtros, pagina=1):
    """filtros: dict con anio, nivel, grado, seccion, estado (todos opcionales)."""
    criterios = []
    if filtros.get("anio"):
        criterios.append(por_anio(_validar_anio(filtros["anio"])))
    if filtros.get("nivel"):
        nivel = filtros["nivel"]
        if nivel not in NIVELES:
            raise ErrorNegocio("Nivel inválido.", 422)
        if filtros.get("grado"):
            if str(filtros["grado"]) not in GRADOS[nivel]:
                raise ErrorNegocio("Grado inválido.", 422)
            criterios.append(por_nivel_grado(nivel, str(filtros["grado"])))
        else:
            criterios.append(lambda m: m["nivel"] == nivel)
    if filtros.get("seccion"):
        if filtros["seccion"] not in SECCIONES:
            raise ErrorNegocio("Sección inválida.", 422)
        criterios.append(por_seccion(filtros["seccion"]))
    if filtros.get("estado"):
        if filtros["estado"] not in ESTADOS:
            raise ErrorNegocio("Estado inválido.", 422)
        criterios.append(por_estado(filtros["estado"]))
    with BLOQUEO:
        lista, por_dni = cargar_matriculas(), _por_dni()
    lista = ordenar_por(filtrar_matriculas(lista, todos(*criterios)), lambda m: m["codigo_matricula"])
    resultado = paginar(lista, pagina)
    resultado["items"] = [_ficha_matricula(m, por_dni) for m in resultado["items"]]
    return resultado


def obtener_matricula(codigo):
    with BLOQUEO:
        lista, por_dni = cargar_matriculas(), _por_dni()
    mat = next((m for m in lista if m["codigo_matricula"] == codigo), None)
    if not mat:
        raise ErrorNegocio("No se encontró una matrícula con ese código.", 404)
    return _ficha_matricula(mat, por_dni)


def crear_matricula(datos):
    dni = _validar_dni(datos.get("dni"))
    nivel, grado, seccion = _validar_ubicacion(datos.get("nivel"), datos.get("grado"), datos.get("seccion"))
    anio = _validar_anio(datos.get("anio", date.today().year))
    with BLOQUEO:
        por_dni = _por_dni()
        est = por_dni.get(dni)
        if not est:
            raise ErrorNegocio("El estudiante no está registrado. Regístrelo primero.", 404)
        lista = cargar_matriculas()
        if reglas_logicas.tiene_matricula_vigente(lista, anio, dni):
            raise ErrorNegocio(f"El estudiante ya tiene una matrícula ACTIVA en {anio}.", 409)
        edad = edad_al_corte(est, anio)
        motivo = reglas_logicas.evaluar_matricula(lista, anio, edad, nivel, grado, seccion)
        _rechazar_si_no_cumple(motivo, edad, nivel, grado, seccion, lista, anio)
        libres = VACANTES_POR_SECCION - contar_ocupadas(lista, nivel, grado, seccion, anio) - 1
        mat = Matricula(generar_codigo(lista, anio), dni, nivel, grado, seccion, anio).a_diccionario()
        lista.append(mat)
        guardar_matriculas(lista)
    ficha = _ficha_matricula(mat, por_dni)
    ficha["vacantes_restantes"] = libres
    return ficha


def modificar_matricula(codigo, datos):
    """datos['accion'] = 'ubicacion' (nivel, grado, seccion) o 'estado' (estado)."""
    accion = datos.get("accion")
    if accion not in ("ubicacion", "estado"):
        raise ErrorNegocio("Acción inválida.", 422)
    with BLOQUEO:
        lista, por_dni = cargar_matriculas(), _por_dni()
        mat = next((m for m in lista if m["codigo_matricula"] == codigo), None)
        if not mat:
            raise ErrorNegocio("No se encontró una matrícula con ese código.", 404)
        otras = filtrar(lista, lambda m: m is not mat)       # sin contar la propia (libera su vacante)
        anio = mat["anio_academico"]
        est = por_dni.get(mat["dni_estudiante"])
        edad = edad_al_corte(est, anio) if est else 0
        objeto = Matricula.desde_diccionario(mat)

        if accion == "ubicacion":
            if mat["estado"] != "Activa":
                raise ErrorNegocio("Solo se puede cambiar el grado/sección de matrículas ACTIVAS.", 409)
            nivel, grado, seccion = _validar_ubicacion(datos.get("nivel"), datos.get("grado"), datos.get("seccion"))
            motivo = reglas_logicas.evaluar_matricula(otras, anio, edad, nivel, grado, seccion)
            _rechazar_si_no_cumple(motivo, edad, nivel, grado, seccion, otras, anio)
            objeto.nivel, objeto.grado, objeto.seccion = nivel, grado, seccion
        else:
            nuevo = datos.get("estado")
            if nuevo not in ESTADOS:
                raise ErrorNegocio("Estado inválido.", 422)
            if nuevo == "Anulada":
                objeto.anular()
            elif nuevo == "Retirada":
                objeto.retirar()
            else:
                if mat["estado"] != "Activa":
                    if reglas_logicas.tiene_matricula_vigente(otras, anio, mat["dni_estudiante"]):
                        raise ErrorNegocio("No se puede reactivar: el estudiante ya tiene otra matrícula activa ese año.", 409)
                    motivo = reglas_logicas.evaluar_matricula(otras, anio, edad, mat["nivel"], mat["grado"], mat["seccion"])
                    _rechazar_si_no_cumple(motivo, edad, mat["nivel"], mat["grado"], mat["seccion"], otras, anio)
                objeto.activar()

        mat.update(objeto.a_diccionario())
        guardar_matriculas(lista)
    return _ficha_matricula(mat, por_dni)


def eliminar_matricula(codigo):
    with BLOQUEO:
        lista = cargar_matriculas()
        mat = next((m for m in lista if m["codigo_matricula"] == codigo), None)
        if not mat:
            raise ErrorNegocio("No se encontró una matrícula con ese código.", 404)
        lista.remove(mat)
        guardar_matriculas(lista)


def datos_ficha(dni):
    """Datos completos de un estudiante y su historial de matrículas (de todos los años)."""
    est = obtener_estudiante(dni)
    with BLOQUEO:
        todas, por_dni = cargar_matriculas(), _por_dni()
    propias = filtrar_matriculas(todas, lambda m: m["dni_estudiante"] == est["dni"])
    propias = ordenar_por(propias, lambda m: (-m["anio_academico"], m["codigo_matricula"]))
    return {"estudiante": est, "matriculas": [_ficha_matricula(m, por_dni) for m in propias]}


# ----------------------------------------------------------------------
# Nómina de aula en Excel
# ----------------------------------------------------------------------
def nomina_xlsx(nivel, grado, seccion, anio=None):
    """Arma el Excel con los estudiantes de un aula (nivel + grado + sección). Devuelve (nombre, bytes)."""
    nivel, grado, seccion = (str(valor or "") for valor in (nivel, grado, seccion))
    if nivel not in NIVELES or grado not in GRADOS[nivel] or seccion not in SECCIONES:
        raise ErrorNegocio("Elija nivel, grado y sección para descargar la nómina.", 422)
    anio = _validar_anio(anio) if anio not in (None, "") else date.today().year
    with BLOQUEO:
        todas, por_dni = cargar_matriculas(), _por_dni()
    del_aula = filtrar_matriculas(todas, todos(
        por_anio(anio), por_estado("Activa"),
        lambda m: (m["nivel"], m["grado"], m["seccion"]) == (nivel, grado, seccion)))
    alumnos = [(por_dni[m["dni_estudiante"]], m["codigo_matricula"]) for m in del_aula if m["dni_estudiante"] in por_dni]
    alumnos = ordenar_por(alumnos, lambda par: (par[0]["apellidos"], par[0]["nombres"]))
    filas = [[n, e["dni"], e["apellidos"], e["nombres"], _ficha_estudiante(e)["edad"], e["apoderado"], e["telefono"], codigo]
             for n, (e, codigo) in enumerate(alumnos, 1)]
    titulos = [NOMBRE_OFICIAL, f"Nómina de matrícula {anio} - {nivel} {etiqueta_grado(grado)} sección {seccion}",
               f"Total de estudiantes: {len(filas)}   |   Emitida el {fecha_en_letras(date.today())}"]
    encabezados = ["N.°", "DNI", "Apellidos", "Nombres", "Edad", "Apoderado", "Teléfono", "Código de matrícula"]
    contenido = exportar.crear_xlsx("Nómina", titulos, encabezados, filas, [6, 12, 26, 24, 8, 28, 13, 20])
    return f"nomina_{nivel}_{grado}{seccion}_{anio}.xlsx", contenido


# ----------------------------------------------------------------------
# Panel de inicio
# ----------------------------------------------------------------------
def datos_panel(anio=None):
    """Totales de la matrícula del año: indicadores, ocupación por nivel y grado, y últimas matrículas."""
    anio = _validar_anio(anio) if anio not in (None, "") else date.today().year
    with BLOQUEO:
        lista_estudiantes, todas = cargar_estudiantes(), cargar_matriculas()
    del_anio = filtrar_matriculas(todas, por_anio(anio))
    activas = filtrar(del_anio, por_estado("Activa"))
    por_aula = contar_por(activas, lambda m: (m["nivel"], m["grado"], m["seccion"]))
    capacidad_grado = len(SECCIONES) * VACANTES_POR_SECCION

    niveles = []
    for nivel in NIVELES:
        por_grado = []
        for grado in GRADOS[nivel]:
            matriculados = sum(por_aula.get((nivel, grado, s), 0) for s in SECCIONES)
            llenas = sum(1 for s in SECCIONES if por_aula.get((nivel, grado, s), 0) >= VACANTES_POR_SECCION)
            por_grado.append({"grado": grado, "matriculados": matriculados, "capacidad": capacidad_grado,
                              "secciones_llenas": llenas})
        matriculados = sum(g["matriculados"] for g in por_grado)
        capacidad = capacidad_grado * len(GRADOS[nivel])
        niveles.append({"nivel": nivel, "matriculados": matriculados, "capacidad": capacidad,
                        "libres": capacidad - matriculados, "por_grado": por_grado})

    por_dni = {e["dni"]: e for e in lista_estudiantes}
    recientes = ordenar_por(del_anio, lambda m: m["codigo_matricula"])[-5:][::-1]
    con_matricula = {m["dni_estudiante"] for m in activas}
    return {
        "anio": anio,
        "estudiantes_total": len(lista_estudiantes),
        "matriculas_activas": len(activas),
        "vacantes_libres": sum(n["libres"] for n in niveles),
        "sin_matricula": sum(1 for e in lista_estudiantes if e["dni"] not in con_matricula),
        "niveles": niveles,
        "ultimas": [_ficha_matricula(m, por_dni) for m in recientes],
    }


# ----------------------------------------------------------------------
# Constancia de matrícula (documento para imprimir o guardar como PDF)
# ----------------------------------------------------------------------
MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre")


def fecha_en_letras(fecha):
    return f"{fecha.day} de {MESES[fecha.month - 1]} de {fecha.year}"


def datos_constancia(codigo):
    codigo = str(codigo or "").strip().upper()
    if not re.fullmatch(r"M\d{4}-\d{4}", codigo):
        raise ErrorNegocio("Código de matrícula inválido.", 422)
    with BLOQUEO:
        lista, por_dni = cargar_matriculas(), _por_dni()
    mat = next((m for m in lista if m["codigo_matricula"] == codigo), None)
    if not mat:
        raise ErrorNegocio("No se encontró una matrícula con ese código.", 404)
    if mat["estado"] != "Activa":
        raise ErrorNegocio(f"La matrícula {codigo} está {mat['estado'].lower()}: "
                           "solo se emite constancia de matrículas activas.", 409)
    est = por_dni.get(mat["dni_estudiante"])
    if not est:
        raise ErrorNegocio("No se encontró al estudiante de esa matrícula.", 404)
    return {
        "codigo": codigo, "dni": est["dni"], "nombres": est["nombres"], "apellidos": est["apellidos"].upper(),
        "apoderado": est["apoderado"], "nivel": mat["nivel"], "grado": mat["grado"], "seccion": mat["seccion"],
        "anio": mat["anio_academico"], "fecha_matricula": mat["fecha_matricula"],
        "colegio": NOMBRE_OFICIAL, "ubicacion": UBICACION_COLEGIO,
        "ciudad": UBICACION_COLEGIO.split(" - ")[0], "fecha_emision": fecha_en_letras(date.today()),
    }


# ----------------------------------------------------------------------
# Reportes
# ----------------------------------------------------------------------
def reporte_vacantes(nivel, anio):
    if nivel not in NIVELES:
        raise ErrorNegocio("Nivel inválido.", 422)
    anio = _validar_anio(anio)
    with BLOQUEO:
        lista = cargar_matriculas()
    grados = []
    for grado in GRADOS[nivel]:
        secciones = []
        for seccion in SECCIONES:
            ocupadas = contar_ocupadas(lista, nivel, grado, seccion, anio)
            secciones.append({"seccion": seccion, "ocupadas": ocupadas, "libres": VACANTES_POR_SECCION - ocupadas})
        grados.append({"grado": grado, "secciones": secciones})
    return {"nivel": nivel, "anio": anio, "capacidad": VACANTES_POR_SECCION, "grados": grados}


def reporte_resumen(anio):
    """Resumen con programación funcional (contar_por, filtrar, lambda)."""
    anio = _validar_anio(anio)
    with BLOQUEO:
        lista = cargar_matriculas()
    del_anio = filtrar_matriculas(lista, por_anio(anio))
    activas = filtrar_matriculas(del_anio, por_estado("Activa"))
    return {
        "anio": anio, "total": len(del_anio), "activas": len(activas),
        "por_estado": contar_por(del_anio, lambda m: m["estado"]),
        "por_grado": [{"nivel": n, "grado": g, "cantidad": c}
                      for (n, g), c in sorted(contar_por(activas, lambda m: (m["nivel"], m["grado"])).items())],
        "por_seccion": dict(sorted(contar_por(activas, lambda m: m["seccion"]).items())),
    }


def reporte_estadisticas(anio):
    """Estadísticas con arreglos de NumPy: matriculados, vacantes libres y ocupación por grado y sección."""
    anio = _validar_anio(anio)
    try:
        import numpy as np
    except ImportError:
        raise ErrorNegocio("Falta instalar NumPy (pip install numpy).", 501)
    with BLOQUEO:
        lista = cargar_matriculas()
    activas = filtrar_matriculas(lista, todos(por_anio(anio), por_estado("Activa")))
    niveles = []
    for nivel in NIVELES:
        grados = GRADOS[nivel]
        matriculados = np.zeros((len(grados), len(SECCIONES)), dtype=int)
        for m in activas:
            if m["nivel"] == nivel:
                matriculados[grados.index(m["grado"]), SECCIONES.index(m["seccion"])] += 1
        totales = np.full(matriculados.shape, VACANTES_POR_SECCION)
        mayor = np.unravel_index(np.argmax(matriculados), matriculados.shape)
        menor = np.unravel_index(np.argmin(matriculados), matriculados.shape)
        niveles.append({
            "nivel": nivel,
            "filas": [{"grado": g, "matriculados": [int(v) for v in matriculados[i]],
                       "total": int(matriculados[i].sum()),
                       "libres": int((totales[i] - matriculados[i]).sum()),
                       "ocupacion": round(float(matriculados[i].sum() / totales[i].sum() * 100), 1)}
                      for i, g in enumerate(grados)],
            "total_matriculados": int(np.sum(matriculados)),
            "vacantes_libres": int(np.sum(totales - matriculados)),
            "ocupacion_general": round(float(np.sum(matriculados) / np.sum(totales) * 100), 1),
            "promedio_por_seccion": round(float(np.mean(matriculados)), 1),
            "seccion_mayor": {"grado": grados[mayor[0]], "seccion": SECCIONES[mayor[1]], "cantidad": int(np.max(matriculados))},
            "seccion_menor": {"grado": grados[menor[0]], "seccion": SECCIONES[menor[1]], "cantidad": int(np.min(matriculados))},
            "secciones_llenas": int(np.sum(matriculados >= totales)),
        })
    return {"anio": anio, "niveles": niveles}


def consulta_logica(edad, dni, anio):
    """¿En qué grados y secciones puede matricularse un estudiante? (reglas lógicas)."""
    anio = _validar_anio(anio)
    with BLOQUEO:
        lista = cargar_matriculas()
        est = None
        if dni:
            est = buscar_estudiante(cargar_estudiantes(), _validar_dni(dni))
            if not est:
                raise ErrorNegocio("No se encontró un estudiante con ese DNI.", 404)
            edad = edad_al_corte(est, anio)
    if edad is None or isinstance(edad, bool) or not str(edad).lstrip("-").isdigit() or not 3 <= int(edad) <= 30:
        raise ErrorNegocio("Edad inválida: ingrese un número entre 3 y 30.", 422)
    edad = int(edad)
    respuestas = reglas_logicas.opciones_para_edad(lista, anio, edad)
    return {
        "anio": anio, "edad": edad,
        "estudiante": f"{est['apellidos']}, {est['nombres']}" if est else None,
        "regla": "puede_matricular(E,N,G,S) :- edad_suficiente(E,N,G), seccion_disponible(N,G,S).",
        "respuestas": [{"nivel": n, "grado": str(g), "seccion": s, "vacantes": v} for n, g, s, v in respuestas],
    }