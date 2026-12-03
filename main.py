# -*- coding: utf-8 -*-
"""
Módulo: main.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Sistema de matrícula del colegio IE Gastón Vidal Porturas (Nuevo Chimbote).
Aplicación de consola en Python.
Función: menú principal, control del flujo del programa y acceso a reportes.

Para ejecutar:  python main.py
(en PyCharm o VS Code: abrir ESTE archivo y presionar Run / Ejecutar)
"""

import analisis
import estudiantes
import matriculas
from configuracion import NOMBRE_COLEGIO


def hoja(funcion):
    """Envuelve una opción del menú: la ejecuta, controla los errores y espera ENTER.
    (Es una función de orden superior: recibe una función y devuelve otra.)"""
    def ejecutar():
        try:
            funcion()
        except (KeyboardInterrupt, EOFError):
            print("\n  Operación cancelada.")
        except OSError as error:
            print(f"  [!] Error al leer o guardar el archivo: {error}")
        try:
            input("\nPresione ENTER para continuar...")
        except (KeyboardInterrupt, EOFError):
            print()
    return ejecutar


def ejecutar_menu(titulo, opciones, texto_salida):
    """Muestra un menú numerado en bucle hasta que el usuario elige volver/salir.
    'opciones' es una lista de (texto, función)."""
    while True:
        print("\n" + titulo)
        for numero, (texto, _) in enumerate(opciones, start=1):
            print(f"  {numero}. {texto}")
        print(f"  0. {texto_salida}")
        eleccion = input("Seleccione una opción: ").strip()

        if eleccion == "0":
            return
        if eleccion.isdigit() and 1 <= int(eleccion) <= len(opciones):
            opciones[int(eleccion) - 1][1]()
        else:
            print("  [!] Opción no válida. Ingrese un número del menú.")


def menu_consultar():
    ejecutar_menu("--- CONSULTAR ---", [
        ("Consultar estudiante (por DNI o apellido)", hoja(estudiantes.consultar_estudiante)),
        ("Listar estudiantes", hoja(estudiantes.listar_estudiantes)),
        ("Consultar matrícula (por código o DNI)", hoja(matriculas.consultar_matricula)),
        ("Listar matrículas (con filtros)", hoja(matriculas.listar_matriculas)),
    ], "Volver")


def menu_modificar():
    ejecutar_menu("--- MODIFICAR REGISTRO ---", [
        ("Modificar estudiante", hoja(estudiantes.modificar_estudiante)),
        ("Modificar matrícula", hoja(matriculas.modificar_matricula)),
    ], "Volver")


def menu_eliminar():
    # A eliminar_estudiante se le pasa la función que cuenta matrículas,
    # para no permitir borrar estudiantes que ya están matriculados.
    ejecutar_menu("--- ELIMINAR REGISTRO ---", [
        ("Eliminar estudiante",
         hoja(lambda: estudiantes.eliminar_estudiante(matriculas.contar_matriculas_de))),
        ("Eliminar matrícula", hoja(matriculas.eliminar_matricula)),
    ], "Volver")


def menu_reportes():
    ejecutar_menu("--- REPORTES Y ESTADÍSTICAS ---", [
        ("Vacantes disponibles por grado y sección", hoja(matriculas.reporte_vacantes)),
        ("Resumen de matrículas (programación funcional)", hoja(analisis.resumen_funcional)),
        ("Consulta lógica: ¿dónde puede matricularse?", hoja(analisis.consulta_logica)),
        ("Estadísticas con NumPy", hoja(analisis.estadisticas_numpy)),
        ("Análisis con Pandas", hoja(analisis.analisis_pandas)),
    ], "Volver")


def main():
    """Bucle principal: se repite hasta que el usuario elige salir."""
    titulo = f"===== SISTEMA DE MATRÍCULA - {NOMBRE_COLEGIO.upper()} ====="
    ejecutar_menu(titulo, [
        ("Registrar estudiante", hoja(estudiantes.registrar_estudiante)),
        ("Registrar matrícula", hoja(matriculas.registrar_matricula)),
        ("Consultar estudiantes / matrículas", menu_consultar),
        ("Modificar registro", menu_modificar),
        ("Eliminar registro", menu_eliminar),
        ("Reportes y estadísticas", menu_reportes),
    ], "Salir")
    print("\nGracias por usar el sistema. Hasta pronto.")


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\n\nPrograma finalizado.")
