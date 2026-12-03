# -*- coding: utf-8 -*-
"""
Módulo: estudiantes.py
Autor: Vacas Neyra Elton Esmit
Curso: Lenguajes de Programación - UTP

Función: CRUD de estudiantes y validaciones de sus datos (DNI, fecha de
nacimiento, teléfono, campos obligatorios). Incluye también las funciones de
entrada de datos que usa el módulo matriculas.py.
"""

import json
import os
from datetime import datetime

from funcional import filtrar, ordenar_por, por_apellido
from modelos import Estudiante

# Las rutas se calculan a partir de la ubicación de ESTE archivo, así el
# programa funciona igual en PyCharm, en VS Code o desde la terminal,
# sin importar desde qué carpeta se ejecute.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CARPETA_DATOS = os.path.join(BASE_DIR, "datos")
ARCHIVO_ESTUDIANTES = os.path.join(CARPETA_DATOS, "estudiantes.json")


# ----------------------------------------------------------------------
# Entrada de datos (funciones de ayuda)
# ----------------------------------------------------------------------
def leer_texto(mensaje, obligatorio=True):
    """Pide un texto por consola. Si es obligatorio, repite hasta que no esté vacío."""
    while True:
        valor = input(mensaje).strip()
        if valor or not obligatorio:
            return valor
        print("  [!] Este campo es obligatorio.")


def confirmar(mensaje):
    """Pregunta sí/no y devuelve True o False."""
    while True:
        respuesta = input(f"{mensaje} (s/n): ").strip().lower()
        if respuesta in ("s", "si", "sí"):
            return True
        if respuesta in ("n", "no"):
            return False
        print("  [!] Responda 's' o 'n'.")


def leer_opcion(mensaje, opciones):
    """Pide una opción que debe estar en 'opciones' (sin distinguir mayúsculas)."""
    while True:
        valor = input(mensaje).strip().upper()
        for opcion in opciones:
            if valor == opcion.upper():
                return opcion
        print(f"  [!] Opción no válida. Elija entre: {', '.join(opciones)}")


# ----------------------------------------------------------------------
# Validaciones
# ----------------------------------------------------------------------
def validar_dni(dni):
    """El DNI peruano tiene exactamente 8 dígitos."""
    return dni.isascii() and dni.isdigit() and len(dni) == 8


def validar_telefono(telefono):
    """Celular peruano: 9 dígitos."""
    return telefono.isascii() and telefono.isdigit() and len(telefono) == 9


def validar_fecha(texto):
    """
    Valida una fecha en formato dd/mm/aaaa que no sea futura.
    Devuelve la fecha normalizada (dd/mm/aaaa) o None si no es válida.
    """
    try:
        fecha = datetime.strptime(texto.strip(), "%d/%m/%Y")
    except ValueError:
        return None
    if fecha > datetime.now():
        return None
    return fecha.strftime("%d/%m/%Y")


# ----------------------------------------------------------------------
# Archivos (persistencia en JSON)
# ----------------------------------------------------------------------
def cargar_estudiantes():
    """Lee la lista de estudiantes desde el archivo. Si no existe, devuelve lista vacía."""
    if not os.path.exists(ARCHIVO_ESTUDIANTES):
        return []
    try:
        with open(ARCHIVO_ESTUDIANTES, "r", encoding="utf-8") as archivo:
            return json.load(archivo)
    except json.JSONDecodeError:
        # Archivo dañado: se guarda una copia y se empieza de cero
        copia = ARCHIVO_ESTUDIANTES + ".bak"
        os.replace(ARCHIVO_ESTUDIANTES, copia)
        print(f"  [!] El archivo de estudiantes estaba dañado. Copia guardada en: {copia}")
        return []


def guardar_json_atomico(ruta, datos):
    """Guarda 'datos' en JSON de forma segura: escribe primero en un archivo temporal
    y luego lo reemplaza, así el archivo nunca queda a medias si algo falla."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=4)
    os.replace(temporal, ruta)


def guardar_estudiantes(lista):
    """Guarda la lista de estudiantes en el archivo."""
    guardar_json_atomico(ARCHIVO_ESTUDIANTES, lista)


def buscar_estudiante(lista, dni):
    """Devuelve el diccionario del estudiante con ese DNI, o None."""
    for estudiante in lista:
        if estudiante["dni"] == dni:
            return estudiante
    return None


# ----------------------------------------------------------------------
# Mostrar datos
# ----------------------------------------------------------------------
def mostrar_estudiante(est):
    """Imprime la ficha de un estudiante (convierte el diccionario en objeto Estudiante)."""
    Estudiante.desde_diccionario(est).mostrar_datos()


# ----------------------------------------------------------------------
# CRUD
# ----------------------------------------------------------------------
def registrar_estudiante():
    """CREATE: registra un nuevo estudiante validando sus datos."""
    print("\n=== REGISTRAR ESTUDIANTE ===")
    lista = cargar_estudiantes()

    dni = leer_texto("DNI (8 dígitos): ")
    if not validar_dni(dni):
        print("  [!] DNI inválido: debe tener exactamente 8 dígitos numéricos.")
        return
    if buscar_estudiante(lista, dni):
        print("  [!] Ya existe un estudiante registrado con ese DNI.")
        return

    nombres = leer_texto("Nombres: ").title()
    apellidos = leer_texto("Apellidos: ").title()

    while True:
        fecha = validar_fecha(leer_texto("Fecha de nacimiento (dd/mm/aaaa): "))
        if fecha:
            break
        print("  [!] Fecha inválida. Use el formato dd/mm/aaaa y una fecha que no sea futura.")

    direccion = leer_texto("Dirección: ")
    apoderado = leer_texto("Apoderado (padre, madre o tutor): ").title()

    while True:
        telefono = leer_texto("Teléfono del apoderado (9 dígitos): ")
        if validar_telefono(telefono):
            break
        print("  [!] Teléfono inválido: debe tener 9 dígitos numéricos.")

    estudiante = Estudiante(dni, nombres, apellidos, fecha, direccion, apoderado, telefono)
    lista.append(estudiante.a_diccionario())
    guardar_estudiantes(lista)
    print("  [OK] Estudiante registrado correctamente.")


def listar_estudiantes():
    """READ: muestra todos los estudiantes ordenados por apellidos."""
    print("\n=== LISTA DE ESTUDIANTES ===")
    lista = cargar_estudiantes()
    if not lista:
        print("  No hay estudiantes registrados.")
        return

    print(f"  {'DNI':<10}{'APELLIDOS':<24}{'NOMBRES':<22}{'TELÉFONO':<10}")
    print("  " + "-" * 66)
    for est in ordenar_por(lista, lambda e: e["apellidos"]):
        print(f"  {est['dni']:<10}{est['apellidos']:<24}{est['nombres']:<22}{est['telefono']:<10}")
    print(f"\n  Total: {len(lista)} estudiante(s).")


def consultar_estudiante():
    """READ: busca estudiantes por DNI o por apellido."""
    print("\n=== CONSULTAR ESTUDIANTE ===")
    lista = cargar_estudiantes()
    if not lista:
        print("  No hay estudiantes registrados.")
        return

    print("  1. Buscar por DNI")
    print("  2. Buscar por apellido")
    criterio = leer_opcion("Opción: ", ["1", "2"])

    if criterio == "1":
        est = buscar_estudiante(lista, leer_texto("DNI: "))
        if est:
            mostrar_estudiante(est)
        else:
            print("  [!] No se encontró un estudiante con ese DNI.")
    else:
        texto = leer_texto("Apellido (o parte): ")
        encontrados = filtrar(lista, por_apellido(texto))      # programación funcional
        if not encontrados:
            print("  [!] No se encontraron coincidencias.")
        for est in encontrados:
            mostrar_estudiante(est)


def modificar_estudiante():
    """UPDATE: modifica los datos de un estudiante (el DNI no se puede cambiar)."""
    print("\n=== MODIFICAR ESTUDIANTE ===")
    lista = cargar_estudiantes()
    est = buscar_estudiante(lista, leer_texto("DNI del estudiante: "))
    if not est:
        print("  [!] No se encontró un estudiante con ese DNI.")
        return

    mostrar_estudiante(est)
    print("  Presione ENTER para mantener el valor actual.\n")
    cambios = {}

    nuevo = leer_texto(f"Nombres [{est['nombres']}]: ", obligatorio=False)
    if nuevo:
        cambios["nombres"] = nuevo.title()

    nuevo = leer_texto(f"Apellidos [{est['apellidos']}]: ", obligatorio=False)
    if nuevo:
        cambios["apellidos"] = nuevo.title()

    while True:
        nuevo = leer_texto(f"Fecha nacimiento [{est['fecha_nacimiento']}]: ", obligatorio=False)
        if not nuevo:
            break
        fecha = validar_fecha(nuevo)
        if fecha:
            cambios["fecha_nacimiento"] = fecha
            break
        print("  [!] Fecha inválida. Use dd/mm/aaaa y una fecha que no sea futura.")

    nuevo = leer_texto(f"Dirección [{est['direccion']}]: ", obligatorio=False)
    if nuevo:
        cambios["direccion"] = nuevo

    nuevo = leer_texto(f"Apoderado [{est['apoderado']}]: ", obligatorio=False)
    if nuevo:
        cambios["apoderado"] = nuevo.title()

    while True:
        nuevo = leer_texto(f"Teléfono [{est['telefono']}]: ", obligatorio=False)
        if not nuevo:
            break
        if validar_telefono(nuevo):
            cambios["telefono"] = nuevo
            break
        print("  [!] Teléfono inválido: debe tener 9 dígitos numéricos.")

    objeto = Estudiante.desde_diccionario(est)
    objeto.actualizar_datos(**cambios)
    est.update(objeto.a_diccionario())
    guardar_estudiantes(lista)
    print("  [OK] Estudiante actualizado correctamente.")


def eliminar_estudiante(contar_matriculas=None):
    """
    DELETE: elimina un estudiante previa confirmación.
    'contar_matriculas' es una función (dni -> cantidad) que le pasa main.py
    para impedir borrar estudiantes que ya tienen matrículas.
    """
    print("\n=== ELIMINAR ESTUDIANTE ===")
    lista = cargar_estudiantes()
    est = buscar_estudiante(lista, leer_texto("DNI del estudiante: "))
    if not est:
        print("  [!] No se encontró un estudiante con ese DNI.")
        return

    mostrar_estudiante(est)
    if contar_matriculas and contar_matriculas(est["dni"]) > 0:
        print("  [!] No se puede eliminar: el estudiante tiene matrículas registradas.")
        print("      Elimine o anule primero sus matrículas.")
        return

    if confirmar("¿Seguro que desea eliminar a este estudiante?"):
        lista.remove(est)
        guardar_estudiantes(lista)
        print("  [OK] Estudiante eliminado.")
    else:
        print("  Operación cancelada.")