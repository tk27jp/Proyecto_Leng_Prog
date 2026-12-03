"""
Módulo: pruebas.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: ejecuta automáticamente los casos de prueba de la sección 12 del informe
(y dos pruebas extra de las reglas lógicas) y muestra el resultado de cada una.
Simula lo que escribiría el usuario y trabaja en una carpeta temporal:
NO toca los datos reales de la carpeta datos/.

Uso:  python pruebas.py
"""

import builtins
import contextlib
import io
import os
import tempfile
from datetime import date

import analisis
import estudiantes
import matriculas

ANIO = date.today().year


def simular(funcion, *entradas):
    """Ejecuta 'funcion' respondiendo con 'entradas' a cada input(); devuelve lo que se imprimió."""
    respuestas = iter(entradas)
    original = builtins.input
    builtins.input = lambda mensaje="": next(respuestas)
    salida = io.StringIO()
    try:
        with contextlib.redirect_stdout(salida):
            funcion()
    finally:
        builtins.input = original
    return salida.getvalue()


def nacimiento(edad):
    """Fecha de nacimiento (dd/mm/aaaa) de alguien que tiene 'edad' años al 31/03 del año actual."""
    return f"15/03/{ANIO - edad}"


def preparar_carpeta_temporal():
    carpeta = tempfile.mkdtemp(prefix="pruebas_matricula_")
    estudiantes.CARPETA_DATOS = carpeta
    estudiantes.ARCHIVO_ESTUDIANTES = os.path.join(carpeta, "estudiantes.json")
    matriculas.CARPETA_DATOS = carpeta
    matriculas.ARCHIVO_MATRICULAS = os.path.join(carpeta, "matriculas.json")


def main():
    preparar_carpeta_temporal()
    resultados = []   # (n.º, funcionalidad, resultado obtenido, aprobada)

    def registrar(numero, funcionalidad, obtenido, aprobada):
        resultados.append((numero, funcionalidad, obtenido, aprobada))

    # 1. Registro de estudiante con datos válidos
    salida = simular(estudiantes.registrar_estudiante, "72345678", "juan carlos", "perez rojas",
                     nacimiento(8), "Av. Pacífico 123", "maria rojas", "987654321")
    guardado = estudiantes.buscar_estudiante(estudiantes.cargar_estudiantes(), "72345678")
    registrar(1, "Registro de estudiante", "Estudiante almacenado en el archivo",
              "[OK]" in salida and guardado is not None)

    # 2. Registro duplicado
    salida = simular(estudiantes.registrar_estudiante, "72345678")
    registrar(2, "Registro duplicado", "Mensaje de error, sin duplicar",
              "Ya existe" in salida and len(estudiantes.cargar_estudiantes()) == 1)

    # 3. Validación de DNI (letras y longitud incorrecta)
    s1 = simular(estudiantes.registrar_estudiante, "ABC12345")
    s2 = simular(estudiantes.registrar_estudiante, "1234")
    registrar(3, "Validación de DNI", "Mensaje de error en ambos casos",
              "DNI inválido" in s1 and "DNI inválido" in s2 and len(estudiantes.cargar_estudiantes()) == 1)

    # 4. Consulta por DNI
    salida = simular(estudiantes.consultar_estudiante, "1", "72345678")
    registrar(4, "Consulta", "Muestra la ficha del estudiante", "Perez Rojas" in salida)

    # 5. Matrícula con vacantes (Primaria, 3°, sección A)
    salida = simular(matriculas.registrar_matricula, "72345678", "1", "3", "A", "")
    registrar(5, "Matrícula con vacantes", "Matrícula registrada (M%d-0001)" % ANIO,
              "[OK]" in salida and len(matriculas.cargar_matriculas()) == 1)

    # 6. Matrícula sin vacantes: se llena Primaria 3° B con 30 matrículas y se matricula a otro estudiante
    simular(estudiantes.registrar_estudiante, "73456789", "ana lucia", "diaz soto",
            nacimiento(9), "Jr. Lima 45", "rosa soto", "912345678")
    lista = matriculas.cargar_matriculas()
    for i in range(matriculas.VACANTES_POR_SECCION):
        lista.append({"codigo_matricula": f"M{ANIO}-9{i:03d}", "dni_estudiante": f"7000{i:04d}",
                      "nivel": "Primaria", "grado": "3", "seccion": "B", "anio_academico": ANIO,
                      "fecha_matricula": "10/01/%d" % ANIO, "estado": "Activa"})
    matriculas.guardar_matriculas(lista)
    salida = simular(matriculas.registrar_matricula, "73456789", "1", "3", "B", "")
    registrar(6, "Matrícula sin vacantes", "Mensaje: sección llena y sugerencia de otras secciones",
              "llena" in salida and "Secciones con cupo" in salida)

    # 7. Eliminación con confirmación (primero se prueba que cancelar no borra)
    antes = len(matriculas.cargar_matriculas())
    simular(matriculas.eliminar_matricula, f"M{ANIO}-0001", "n")
    cancelada = len(matriculas.cargar_matriculas()) == antes
    salida = simular(matriculas.eliminar_matricula, f"M{ANIO}-0001", "s")
    registrar(7, "Eliminación", "Cancelar no borra; confirmar elimina el registro",
              cancelada and "eliminada" in salida
              and matriculas.buscar_matricula(matriculas.cargar_matriculas(), f"M{ANIO}-0001") is None)

    # 8. Procesamiento: estadísticas con NumPy y análisis con Pandas
    s_np = simular(analisis.estadisticas_numpy, "")
    s_pd = simular(analisis.analisis_pandas, "")
    registrar(8, "Procesamiento", "Estadísticas calculadas con NumPy y Pandas",
              "Promedio por sección" in s_np and "Agrupamiento" in s_pd)

    # 9 (extra). Regla lógica de edad mínima: estudiante de 6 años en 6° de primaria
    simular(estudiantes.registrar_estudiante, "74567890", "pedro", "gomez lara",
            nacimiento(6), "Calle Lima 10", "luis gomez", "955555555")
    salida = simular(matriculas.registrar_matricula, "74567890", "1", "6", "A", "")
    registrar(9, "Regla de edad mínima (extra)", "Rechaza: edad insuficiente para 6° de primaria",
              "edad mínima" in salida)

    # 10 (extra). Consulta lógica: ¿dónde puede matricularse un estudiante de 7 años?
    salida = simular(analisis.consulta_logica, "1", "", "7")
    registrar(10, "Consulta lógica (extra)", "Responde Primaria 1° y 2° (y ningún otro grado)",
              "Primaria 1°" in salida and "Primaria 2°" in salida and "Primaria 3°" not in salida)

    # 11 (extra). Regla de edad máxima: un estudiante de 14 años solo puede ir a Secundaria
    salida = simular(analisis.consulta_logica, "1", "", "14")
    solo_secundaria = "Secundaria 1°" in salida and "Secundaria 3°" in salida and "Primaria" not in salida.split("Regla")[-1].split("matricularse")[-1]
    registrar(11, "Regla de edad máxima (extra)", "A los 14 años solo ofrece Secundaria 1° a 3°", solo_secundaria)

    # Resultado final
    print("\nRESULTADO DE LAS PRUEBAS")
    print("=" * 104)
    print(f"{'N.º':<5}{'FUNCIONALIDAD':<34}{"RESULTADO OBTENIDO":<56}{'ESTADO':<8}")
    print("-" * 104)
    for numero, funcionalidad, obtenido, aprobada in resultados:
        print(f"{numero:<5}{funcionalidad:<34}{obtenido:<56}{'OK' if aprobada else 'FALLÓ':<8}")
    print("-" * 104)
    aprobadas = sum(1 for r in resultados if r[3])
    print(f"Pruebas aprobadas: {aprobadas} de {len(resultados)}")


if __name__ == "__main__":
    main()