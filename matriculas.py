"""
Módulo: matriculas.py
Autor: Pariachi Herrera Dalia Sahomi
Curso: Lenguajes de Programación - UTP

Función: CRUD de matrículas, control de vacantes por grado y sección, aplicación
de las reglas de matrícula (módulo reglas_logicas) y lectura/escritura de los
datos de matrículas en archivo JSON.
"""

import json
import os
from datetime import datetime

import reglas_logicas
from configuracion import (
    ESTADOS, GRADOS, NIVELES, SECCIONES, VACANTES_POR_SECCION, edad_maxima, edad_minima, fecha_corte,
)
from estudiantes import (
    CARPETA_DATOS, buscar_estudiante, cargar_estudiantes, confirmar, guardar_json_atomico,
    leer_opcion, leer_texto,
)
from funcional import filtrar, filtrar_matriculas, ordenar_por, por_estado, por_nivel_grado, por_seccion
from modelos import Estudiante, Matricula, etiqueta_grado

ARCHIVO_MATRICULAS = os.path.join(CARPETA_DATOS, "matriculas.json")


# ----------------------------------------------------------------------
# Archivos (persistencia en JSON)
# ----------------------------------------------------------------------
def cargar_matriculas():
    """Lee la lista de matrículas desde el archivo. Si no existe, devuelve lista vacía."""
    if not os.path.exists(ARCHIVO_MATRICULAS):
        return []
    try:
        with open(ARCHIVO_MATRICULAS, "r", encoding="utf-8") as archivo:
            return json.load(archivo)
    except json.JSONDecodeError:
        copia = ARCHIVO_MATRICULAS + ".bak"
        os.replace(ARCHIVO_MATRICULAS, copia)
        print(f"  [!] El archivo de matrículas estaba dañado. Copia guardada en: {copia}")
        return []


def guardar_matriculas(lista):
    """Guarda la lista de matrículas en el archivo."""
    guardar_json_atomico(ARCHIVO_MATRICULAS, lista)


# ----------------------------------------------------------------------
# Funciones de ayuda
# ----------------------------------------------------------------------
def pedir_nivel():
    """Muestra los niveles y devuelve el elegido."""
    for i, nombre in enumerate(NIVELES, start=1):
        print(f"    {i}. {nombre}")
    eleccion = leer_opcion("  Nivel (número): ", [str(i) for i in range(1, len(NIVELES) + 1)])
    return NIVELES[int(eleccion) - 1]


def pedir_grado(nivel):
    """Pide un grado válido para el nivel dado."""
    grados = GRADOS[nivel]
    return leer_opcion(f"  Grado ({'/'.join(grados)}): ", list(grados))


def pedir_seccion():
    """Pide una sección válida (A, B, C, D o E)."""
    return leer_opcion(f"  Sección ({'/'.join(SECCIONES)}): ", list(SECCIONES))


def pedir_anio():
    """Pide el año académico. ENTER usa el año actual."""
    actual = datetime.now().year
    while True:
        texto = leer_texto(f"  Año académico [{actual}]: ", obligatorio=False)
        if not texto:
            return actual
        if texto.isascii() and texto.isdigit() and actual - 1 <= int(texto) <= actual + 1:
            return int(texto)
        print(f"  [!] Año no válido. Debe estar entre {actual - 1} y {actual + 1}.")


def buscar_matricula(lista, codigo):
    """Devuelve la matrícula con ese código (sin distinguir mayúsculas), o None."""
    for mat in lista:
        if mat["codigo_matricula"].upper() == codigo.strip().upper():
            return mat
    return None


def contar_matriculas_de(dni):
    """Cantidad total de matrículas de un estudiante (la usa main.py al eliminar estudiantes)."""
    return sum(1 for mat in cargar_matriculas() if mat["dni_estudiante"] == dni)


def contar_ocupadas(lista, nivel, grado, seccion, anio):
    """Cuenta las matrículas ACTIVAS de un grado/sección/año (ocupan vacante)."""
    return len(filtrar(lista, lambda m: (m["nivel"] == nivel and m["grado"] == grado
                                         and m["seccion"] == seccion
                                         and m["anio_academico"] == anio
                                         and m["estado"] == "Activa")))


def generar_codigo(lista, anio):
    """Genera un código correlativo único: M2026-0001, M2026-0002, ..."""
    prefijo = f"M{anio}-"
    numeros = [int(m["codigo_matricula"][len(prefijo):])
               for m in lista if m["codigo_matricula"].startswith(prefijo)]
    siguiente = max(numeros, default=0) + 1
    return f"{prefijo}{siguiente:04d}"


def nombre_estudiante(dni, estudiantes):
    """Devuelve 'Apellidos, Nombres' del estudiante, o '(no encontrado)'."""
    est = buscar_estudiante(estudiantes, dni)
    return f"{est['apellidos']}, {est['nombres']}" if est else "(no encontrado)"


def mostrar_matricula(mat, estudiantes):
    """Imprime la ficha de una matrícula (convierte el diccionario en objeto Matricula)."""
    Matricula.desde_diccionario(mat).mostrar(nombre_estudiante(mat["dni_estudiante"], estudiantes))


def edad_al_corte(est, anio):
    """Edad del estudiante al 31 de marzo del año académico."""
    return Estudiante.desde_diccionario(est).calcular_edad(fecha_corte(anio))


def mostrar_motivo(motivo, edad, nivel, grado, seccion, lista, anio):
    """Explica por qué las reglas de matrícula rechazaron la operación."""
    if motivo == "edad":
        if edad < edad_minima(nivel, grado):
            print(f"  [!] No cumple la edad mínima: tiene {edad} años al 31/03/{anio} y "
                  f"{nivel} {etiqueta_grado(grado)} exige {edad_minima(nivel, grado)} años como mínimo.")
        else:
            print(f"  [!] Supera la edad máxima permitida: tiene {edad} años al 31/03/{anio} y "
                  f"{nivel} {etiqueta_grado(grado)} admite hasta {edad_maxima(nivel, grado)} años.")
        print("      (Reportes > Consulta lógica muestra dónde puede matricularse.)")
    elif motivo == "vacantes":
        print(f"  [!] La sección {seccion} está llena "
              f"({VACANTES_POR_SECCION}/{VACANTES_POR_SECCION}).")
        con_cupo = reglas_logicas.secciones_con_cupo(lista, anio, nivel, grado)
        if con_cupo:
            texto = ", ".join(f"{s} ({v} vacantes)" for s, v in con_cupo)
            print(f"      Secciones con cupo en ese grado: {texto}")
        else:
            print("      Ese grado no tiene vacantes en ninguna sección.")


# ----------------------------------------------------------------------
# CRUD
# ----------------------------------------------------------------------
def registrar_matricula():
    """CREATE: matricula a un estudiante aplicando las reglas (edad, vacantes, matrícula vigente)."""
    print("\n=== REGISTRAR MATRÍCULA ===")
    estudiantes = cargar_estudiantes()
    lista = cargar_matriculas()

    dni = leer_texto("DNI del estudiante: ")
    est = buscar_estudiante(estudiantes, dni)
    if not est:
        print("  [!] El estudiante no está registrado. Regístrelo primero (opción 1 del menú).")
        return

    print(f"  Estudiante: {nombre_estudiante(dni, estudiantes)}")
    print("  Datos de la matrícula:")
    nivel = pedir_nivel()
    grado = pedir_grado(nivel)
    seccion = pedir_seccion()
    anio = pedir_anio()

    # Regla: un estudiante no puede tener dos matrículas activas en el mismo año
    if reglas_logicas.tiene_matricula_vigente(lista, anio, dni):
        print(f"  [!] El estudiante ya tiene una matrícula ACTIVA en {anio}.")
        return

    # Reglas: edad mínima y vacantes (programación lógica)
    edad = edad_al_corte(est, anio)
    motivo = reglas_logicas.evaluar_matricula(lista, anio, edad, nivel, grado, seccion)
    if motivo != "ok":
        mostrar_motivo(motivo, edad, nivel, grado, seccion, lista, anio)
        return

    libres = VACANTES_POR_SECCION - contar_ocupadas(lista, nivel, grado, seccion, anio) - 1
    matricula = Matricula(generar_codigo(lista, anio), dni, nivel, grado, seccion, anio)
    lista.append(matricula.a_diccionario())
    guardar_matriculas(lista)
    print(f"  [OK] Matrícula registrada con código {matricula.codigo}. Vacantes restantes: {libres}.")


def listar_matriculas():
    """READ: lista matrículas con filtros por nivel/grado, sección o estado."""
    print("\n=== LISTA DE MATRÍCULAS ===")
    lista = cargar_matriculas()
    if not lista:
        print("  No hay matrículas registradas.")
        return

    print("  1. Todas")
    print("  2. Filtrar por nivel y grado")
    print("  3. Filtrar por sección")
    print("  4. Filtrar por estado")
    filtro = leer_opcion("Opción: ", ["1", "2", "3", "4"])

    # El criterio es una FUNCIÓN que se pasa como parámetro a filtrar_matriculas
    if filtro == "2":
        nivel = pedir_nivel()
        criterio = por_nivel_grado(nivel, pedir_grado(nivel))
    elif filtro == "3":
        criterio = por_seccion(pedir_seccion())
    elif filtro == "4":
        criterio = por_estado(leer_opcion(f"  Estado ({'/'.join(ESTADOS)}): ", list(ESTADOS)))
    else:
        criterio = lambda matricula: True

    lista = filtrar_matriculas(lista, criterio)
    if not lista:
        print("  No se encontraron matrículas con ese filtro.")
        return

    estudiantes = cargar_estudiantes()
    print(f"\n  {'CÓDIGO':<13}{'ESTUDIANTE':<28}{'NIVEL':<12}{'GRADO':<8}{'SEC':<5}{'AÑO':<6}{'ESTADO':<9}")
    print("  " + "-" * 81)
    for mat in ordenar_por(lista, lambda m: m["codigo_matricula"]):
        nombre = nombre_estudiante(mat["dni_estudiante"], estudiantes)[:26]
        print(f"  {mat['codigo_matricula']:<13}{nombre:<28}{mat['nivel']:<12}"
              f"{etiqueta_grado(mat['grado']):<8}{mat['seccion']:<5}{mat['anio_academico']:<6}{mat['estado']:<9}")
    print(f"\n  Total: {len(lista)} matrícula(s).")


def consultar_matricula():
    """READ: busca una matrícula por código, o todas las de un estudiante por DNI."""
    print("\n=== CONSULTAR MATRÍCULA ===")
    lista = cargar_matriculas()
    if not lista:
        print("  No hay matrículas registradas.")
        return
    estudiantes = cargar_estudiantes()

    print("  1. Buscar por código de matrícula")
    print("  2. Buscar por DNI del estudiante")
    criterio = leer_opcion("Opción: ", ["1", "2"])

    if criterio == "1":
        mat = buscar_matricula(lista, leer_texto("Código (ej. M2026-0001): "))
        if mat:
            mostrar_matricula(mat, estudiantes)
        else:
            print("  [!] No se encontró una matrícula con ese código.")
    else:
        dni = leer_texto("DNI: ")
        encontradas = filtrar(lista, lambda m: m["dni_estudiante"] == dni)
        if not encontradas:
            print("  [!] Ese DNI no tiene matrículas registradas.")
        for mat in encontradas:
            mostrar_matricula(mat, estudiantes)


def modificar_matricula():
    """UPDATE: cambia el grado/sección de una matrícula activa, o su estado."""
    print("\n=== MODIFICAR MATRÍCULA ===")
    lista = cargar_matriculas()
    mat = buscar_matricula(lista, leer_texto("Código de matrícula: "))
    if not mat:
        print("  [!] No se encontró una matrícula con ese código.")
        return

    estudiantes = cargar_estudiantes()
    mostrar_matricula(mat, estudiantes)
    print("  1. Cambiar nivel / grado / sección")
    print("  2. Cambiar estado (Activa / Retirada / Anulada)")
    print("  0. Cancelar")
    opcion = leer_opcion("Opción: ", ["1", "2", "0"])
    if opcion == "0":
        print("  Operación cancelada.")
        return

    # Para evaluar las reglas no se cuenta la propia matrícula (libera su vacante actual)
    otras = filtrar(lista, lambda m: m is not mat)
    anio = mat["anio_academico"]
    edad = edad_al_corte(buscar_estudiante(estudiantes, mat["dni_estudiante"]), anio)
    objeto = Matricula.desde_diccionario(mat)

    if opcion == "1":
        if mat["estado"] != "Activa":
            print("  [!] Solo se puede cambiar el grado/sección de matrículas ACTIVAS.")
            return
        nivel = pedir_nivel()
        grado = pedir_grado(nivel)
        seccion = pedir_seccion()
        motivo = reglas_logicas.evaluar_matricula(otras, anio, edad, nivel, grado, seccion)
        if motivo != "ok":
            mostrar_motivo(motivo, edad, nivel, grado, seccion, otras, anio)
            return
        objeto.nivel, objeto.grado, objeto.seccion = nivel, grado, seccion
    else:
        nuevo = leer_opcion(f"  Nuevo estado ({'/'.join(ESTADOS)}): ", list(ESTADOS))
        if nuevo == "Anulada":
            objeto.anular()
        elif nuevo == "Retirada":
            objeto.retirar()
        else:
            if mat["estado"] != "Activa":
                # Al reactivar hay que volver a aplicar las reglas
                if reglas_logicas.tiene_matricula_vigente(otras, anio, mat["dni_estudiante"]):
                    print("  [!] No se puede reactivar: el estudiante ya tiene otra matrícula activa ese año.")
                    return
                motivo = reglas_logicas.evaluar_matricula(otras, anio, edad, mat["nivel"],
                                                          mat["grado"], mat["seccion"])
                if motivo != "ok":
                    mostrar_motivo(motivo, edad, mat["nivel"], mat["grado"], mat["seccion"], otras, anio)
                    return
            objeto.activar()

    mat.update(objeto.a_diccionario())
    guardar_matriculas(lista)
    print("  [OK] Matrícula actualizada correctamente.")


def eliminar_matricula():
    """DELETE: elimina una matrícula previa confirmación."""
    print("\n=== ELIMINAR MATRÍCULA ===")
    lista = cargar_matriculas()
    mat = buscar_matricula(lista, leer_texto("Código de matrícula: "))
    if not mat:
        print("  [!] No se encontró una matrícula con ese código.")
        return

    mostrar_matricula(mat, cargar_estudiantes())
    if confirmar("¿Seguro que desea eliminar esta matrícula?"):
        lista.remove(mat)
        guardar_matriculas(lista)
        print("  [OK] Matrícula eliminada.")
    else:
        print("  Operación cancelada.")


def reporte_vacantes():
    """Muestra las vacantes libres por grado y sección de un nivel."""
    print("\n=== REPORTE DE VACANTES ===")
    lista = cargar_matriculas()
    nivel = pedir_nivel()
    anio = pedir_anio()

    print(f"\n  Vacantes {nivel} - {anio} (capacidad: {VACANTES_POR_SECCION} por sección)")
    print(f"  {'GRADO':<8}" + "".join(f"{'Sec ' + s:<12}" for s in SECCIONES))
    print("  " + "-" * (8 + 12 * len(SECCIONES)))
    for grado in GRADOS[nivel]:
        fila = f"  {etiqueta_grado(grado):<8}"
        for seccion in SECCIONES:
            libres = VACANTES_POR_SECCION - contar_ocupadas(lista, nivel, grado, seccion, anio)
            fila += f"{str(libres) + ' libres':<12}"
        print(fila)