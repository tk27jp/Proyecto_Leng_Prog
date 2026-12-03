"""
Módulo: mejorar_nombres.py
Curso: Lenguajes de Programación - UTP

Función: cambia los nombres, apellidos y apoderados de los estudiantes de EJEMPLO por otros más
variados (antes casi todos se parecían). NO toca a los estudiantes que se registraron a mano
(por ejemplo, los del equipo), ni las matrículas, ni los usuarios.

Uso:  1) cierre el sistema web (Ctrl + C en la terminal donde corre app.py)
      2) python mejorar_nombres.py
Guarda una copia de seguridad en datos/estudiantes.json.antes
"""

import os
import shutil
from datetime import date

import cargar_datos_ejemplo as ejemplo
import estudiantes
import matriculas


def es_de_ejemplo(est):
    """True si el estudiante aún tiene los nombres de la lista corta original (no fue editado a mano)."""
    primeros = est["nombres"].split()
    apellidos = est["apellidos"].split()
    return (len(primeros) == 1 and primeros[0] in ejemplo._NOMBRES_BASE
            and len(apellidos) == 2 and all(a in ejemplo._APELLIDOS_BASE for a in apellidos))


def main():
    lista_matriculas = matriculas.cargar_matriculas()
    anio = lista_matriculas[0]["anio_academico"] if lista_matriculas else date.today().year
    nuevos, _ = ejemplo.generar(anio)
    por_dni = {e["dni"]: e for e in nuevos}

    lista = estudiantes.cargar_estudiantes()
    cambiados = 0
    for est in lista:
        nuevo = por_dni.get(est["dni"])
        if nuevo is None or not es_de_ejemplo(est):
            continue
        if any(est[campo] != nuevo[campo] for campo in ("fecha_nacimiento", "direccion", "telefono")):
            continue
        est["nombres"], est["apellidos"], est["apoderado"] = nuevo["nombres"], nuevo["apellidos"], nuevo["apoderado"]
        cambiados += 1

    if not cambiados:
        print("No se encontró ningún estudiante de ejemplo para actualizar. No se hicieron cambios.")
        return
    shutil.copy(estudiantes.ARCHIVO_ESTUDIANTES, estudiantes.ARCHIVO_ESTUDIANTES.replace(".json", ".json.antes"))
    estudiantes.guardar_estudiantes(lista)
    print(f"[OK] Se actualizaron {cambiados} estudiantes de ejemplo. Los otros {len(lista) - cambiados} quedaron igual.")
    print(f"     Copia de seguridad: {os.path.basename(estudiantes.ARCHIVO_ESTUDIANTES)}.antes (en la carpeta datos/)")


if __name__ == "__main__":
    main()