# -*- coding: utf-8 -*-
"""
Módulo: analisis.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: reportes y estadísticas de matrícula.
    - resumen_funcional()    : resumen con programación funcional (map, filter, reduce, lambda)
    - consulta_logica()      : consultas a las reglas de matrícula (programación lógica)
    - estadisticas_numpy()   : cálculos con arreglos de NumPy
    - analisis_pandas()      : análisis con DataFrames de Pandas
"""

import reglas_logicas
from configuracion import GRADOS, NIVELES, SECCIONES, VACANTES_POR_SECCION, fecha_corte
from estudiantes import buscar_estudiante, cargar_estudiantes, leer_opcion, leer_texto
from funcional import (
    contar_por, estudiantes_de_grado, filtrar_matriculas, ordenar_por, por_anio, por_estado,
    todos, transformar,
)
from matriculas import (
    cargar_matriculas, edad_al_corte, pedir_anio, pedir_grado, pedir_nivel, pedir_seccion,
)
from modelos import etiqueta_grado

MENSAJE_INSTALAR = ("  [!] Falta instalar la librería '{0}'.\n"
                    "      En la terminal escriba:  pip install {0}")


def imprimir_tabla(objeto):
    """Imprime con sangría un DataFrame o Series de Pandas."""
    for linea in objeto.to_string().splitlines():
        print("  " + linea)


# ----------------------------------------------------------------------
# 1. Programación FUNCIONAL
# ----------------------------------------------------------------------
def resumen_funcional():
    """Resumen de matrículas usando contar_por, filter, map y lambda (módulo funcional)."""
    print("\n=== RESUMEN DE MATRÍCULAS (programación funcional) ===")
    matriculas = cargar_matriculas()
    if not matriculas:
        print("  No hay matrículas registradas.")
        return
    anio = pedir_anio()

    del_anio = filtrar_matriculas(matriculas, por_anio(anio))
    activas = filtrar_matriculas(del_anio, por_estado("Activa"))
    if not del_anio:
        print(f"  No hay matrículas en {anio}.")
        return

    print(f"\n  Matrículas {anio}: {len(del_anio)} en total, {len(activas)} activas")

    print("\n  Por estado:")
    for estado, cantidad in sorted(contar_por(del_anio, lambda m: m["estado"]).items()):
        print(f"    {estado:<10}{cantidad}")

    print("\n  Activas por nivel y grado:")
    por_grado = contar_por(activas, lambda m: (m["nivel"], m["grado"]))
    for (nivel, grado), cantidad in sorted(por_grado.items()):
        print(f"    {nivel:<11}{etiqueta_grado(grado):<4}{cantidad}")

    print("\n  Activas por sección:")
    for seccion, cantidad in sorted(contar_por(activas, lambda m: m["seccion"]).items()):
        print(f"    Sección {seccion}: {cantidad}")

    print("\n  Lista de estudiantes de un grado y sección:")
    nivel = pedir_nivel()
    grado = pedir_grado(nivel)
    seccion = pedir_seccion()
    alumnos = estudiantes_de_grado(activas, cargar_estudiantes(), nivel, grado, seccion, anio)
    nombres = transformar(alumnos, lambda e: f"{e['apellidos']}, {e['nombres']}")
    if not nombres:
        print("  No hay estudiantes activos en esa sección.")
    for numero, nombre in enumerate(nombres, start=1):
        print(f"    {numero:>2}. {nombre}")


# ----------------------------------------------------------------------
# 2. Programación LÓGICA
# ----------------------------------------------------------------------
def pedir_edad():
    """Pide una edad entera entre 3 y 30 años."""
    while True:
        texto = leer_texto("  Edad (años): ")
        if texto.isascii() and texto.isdigit() and 3 <= int(texto) <= 30:
            return int(texto)
        print("  [!] Ingrese una edad válida (entre 3 y 30).")


def consulta_logica():
    """Consulta a las reglas: ¿en qué grados y secciones puede matricularse un estudiante?"""
    print("\n=== CONSULTA LÓGICA DE MATRÍCULA ===")
    print("  Regla: puede_matricular(E,N,G,S) :- edad_suficiente(E,N,G), seccion_disponible(N,G,S).")
    print("  1. Consultar por edad")
    print("  2. Consultar por DNI de un estudiante registrado")
    criterio = leer_opcion("Opción: ", ["1", "2"])
    anio = pedir_anio()

    if criterio == "1":
        edad = pedir_edad()
        quien = f"un estudiante de {edad} años"
    else:
        est = buscar_estudiante(cargar_estudiantes(), leer_texto("  DNI: "))
        if not est:
            print("  [!] No se encontró un estudiante con ese DNI.")
            return
        edad = edad_al_corte(est, anio)
        quien = f"{est['apellidos']}, {est['nombres']} ({edad} años al 31/03/{anio})"

    respuestas = reglas_logicas.opciones_para_edad(cargar_matriculas(), anio, edad)
    if not respuestas:
        print(f"\n  Ningún grado con vacantes cumple la edad mínima para {quien}.")
        return

    print(f"\n  ¿En qué secciones puede matricularse {quien}?")
    grupos = {}
    for nivel, grado, seccion, vacantes in respuestas:
        grupos.setdefault((nivel, grado), []).append(f"{seccion} ({vacantes} vacantes)")
    for (nivel, grado), secciones in grupos.items():
        print(f"    {nivel} {etiqueta_grado(grado)}: {', '.join(secciones)}")
    print(f"\n  Respuestas encontradas: {len(respuestas)}")


# ----------------------------------------------------------------------
# 3. NumPy
# ----------------------------------------------------------------------
def estadisticas_numpy():
    """Vacantes y ocupación por grado y sección usando arreglos de NumPy."""
    print("\n=== ESTADÍSTICAS CON NUMPY ===")
    try:
        import numpy as np
    except ImportError:
        print(MENSAJE_INSTALAR.format("numpy"))
        return

    matriculas = cargar_matriculas()
    if not matriculas:
        print("  No hay matrículas registradas.")
        return
    anio = pedir_anio()
    activas = filtrar_matriculas(matriculas, todos(por_anio(anio), por_estado("Activa")))

    for nivel in NIVELES:
        grados = GRADOS[nivel]

        # Creación de arreglos: matriculados por grado (filas) y sección (columnas)
        matriculados = np.zeros((len(grados), len(SECCIONES)), dtype=int)
        for m in activas:
            if m["nivel"] == nivel:
                matriculados[grados.index(m["grado"]), SECCIONES.index(m["seccion"])] += 1
        vacantes_totales = np.full(matriculados.shape, VACANTES_POR_SECCION)

        # Operaciones con arreglos
        disponibles = vacantes_totales - matriculados
        ocupacion = matriculados / vacantes_totales * 100          # porcentaje por sección

        print(f"\n  {nivel.upper()} - {anio}  (matriculados por sección, capacidad {VACANTES_POR_SECCION})")
        print(f"  {'GRADO':<7}" + "".join(f"{'Sec ' + s:>7}" for s in SECCIONES)
              + f"{'Total':>8}{'Libres':>8}{'Ocup.%':>8}")
        print("  " + "-" * (7 + 7 * len(SECCIONES) + 24))
        for i, grado in enumerate(grados):
            fila = "".join(f"{int(v):>7}" for v in matriculados[i])
            ocupacion_grado = matriculados[i].sum() / vacantes_totales[i].sum() * 100
            print(f"  {etiqueta_grado(grado):<7}{fila}{int(matriculados[i].sum()):>8}"
                  f"{int(disponibles[i].sum()):>8}{ocupacion_grado:>8.1f}")

        # Estadísticas básicas
        mayor = np.unravel_index(np.argmax(matriculados), matriculados.shape)
        menor = np.unravel_index(np.argmin(matriculados), matriculados.shape)
        print(f"\n    Total matriculados      : {int(np.sum(matriculados))}")
        print(f"    Vacantes disponibles    : {int(np.sum(disponibles))}")
        print(f"    Ocupación general       : {np.sum(matriculados) / np.sum(vacantes_totales) * 100:.1f}%")
        print(f"    Promedio por sección    : {np.mean(matriculados):.1f} estudiantes")
        print(f"    Sección con más alumnos : {int(np.max(matriculados))} "
              f"({etiqueta_grado(grados[mayor[0]])} {SECCIONES[mayor[1]]})")
        print(f"    Sección con menos       : {int(np.min(matriculados))} "
              f"({etiqueta_grado(grados[menor[0]])} {SECCIONES[menor[1]]})")
        print(f"    Secciones llenas        : {int(np.sum(ocupacion >= 100))}")


# ----------------------------------------------------------------------
# 4. Pandas
# ----------------------------------------------------------------------
def analisis_pandas():
    """Filtrado, ordenamiento, agrupamiento y estadísticas con DataFrames de Pandas."""
    print("\n=== ANÁLISIS CON PANDAS ===")
    try:
        import pandas as pd
    except ImportError:
        print(MENSAJE_INSTALAR.format("pandas"))
        return

    estudiantes = pd.DataFrame(cargar_estudiantes())       # DataFrame desde lista de diccionarios
    matriculas = pd.DataFrame(cargar_matriculas())
    if estudiantes.empty or matriculas.empty:
        print("  No hay datos suficientes (se necesitan estudiantes y matrículas).")
        return
    anio = pedir_anio()

    # Transformación: edad al 31 de marzo a partir de la fecha de nacimiento
    corte = pd.Timestamp(fecha_corte(anio))
    nacimiento = pd.to_datetime(estudiantes["fecha_nacimiento"], format="%d/%m/%Y")
    ya_cumplio = ((nacimiento.dt.month < corte.month)
                  | ((nacimiento.dt.month == corte.month) & (nacimiento.dt.day <= corte.day)))
    estudiantes["edad"] = corte.year - nacimiento.dt.year - (~ya_cumplio).astype(int)
    matriculas["fecha"] = pd.to_datetime(matriculas["fecha_matricula"], format="%d/%m/%Y")

    # Selección y filtrado
    del_anio = matriculas[matriculas["anio_academico"] == anio]
    activas = del_anio[del_anio["estado"] == "Activa"]
    print(f"\n  1) Filtrado: {len(activas)} matrículas activas de {len(del_anio)} registradas en {anio}")
    if activas.empty:
        return
    datos = activas.merge(estudiantes[["dni", "apellidos", "nombres", "edad"]],
                          left_on="dni_estudiante", right_on="dni", how="left")

    # Ordenamiento
    print("\n  2) Ordenamiento: primeros 5 estudiantes por apellido")
    imprimir_tabla(estudiantes.sort_values("apellidos")[["dni", "apellidos", "nombres", "edad"]]
                   .head(5).reset_index(drop=True))
    print("\n     Primeras 5 matrículas por fecha")
    imprimir_tabla(del_anio.sort_values("fecha")[["codigo_matricula", "fecha_matricula", "nivel", "grado", "seccion"]]
                   .head(5).reset_index(drop=True))

    # Agrupamiento
    print("\n  3) Agrupamiento (groupby): matriculados por nivel y grado")
    por_grado = datos.groupby(["nivel", "grado"]).agg(matriculados=("codigo_matricula", "count"),
                                                       edad_promedio=("edad", "mean")).round(1)
    imprimir_tabla(por_grado)
    print("\n     Matriculados por nivel, grado y sección")
    imprimir_tabla(datos.groupby(["nivel", "grado", "seccion"]).size().unstack(fill_value=0))

    # Estadísticas
    print("\n  4) Matrículas por estado (value_counts)")
    imprimir_tabla(del_anio["estado"].value_counts())
    print("\n  5) Resumen de la edad de los matriculados (describe)")
    imprimir_tabla(datos["edad"].describe().round(2))
