# -*- coding: utf-8 -*-
"""
Módulo: cargar_datos_ejemplo.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: genera un conjunto de datos de EJEMPLO (estudiantes y matrículas ficticios)
para probar el sistema y para los reportes de NumPy y Pandas (Anexo E del informe).

Uso:  python cargar_datos_ejemplo.py
Los datos son siempre los mismos (semilla fija), por eso los resultados se pueden repetir.
Atención: reemplaza lo que haya en la carpeta datos/.
"""

import random
from datetime import date, timedelta

import estudiantes
import matriculas
from configuracion import GRADOS, NIVELES, SECCIONES, VACANTES_POR_SECCION, edad_minima
from modelos import Estudiante

SEMILLA = 2026
# Listas ORIGINALES (pocas). Ya no se usan para escribir los nombres, pero se siguen "sorteando"
# para que todo lo demás (DNI, edades, secciones, fechas, estados) salga EXACTAMENTE igual que antes
# y los números de los reportes y del informe no cambien.
_NOMBRES_BASE = ["José", "Luis", "Carlos", "Diego", "Mateo", "Sebastián", "Gabriel", "Jesús",
                 "Renzo", "Anthony", "Brayan", "Fabrizio", "Kevin", "Piero", "Jhon", "Adrián",
                 "María", "Lucía", "Valentina", "Camila", "Sofía", "Daniela", "Fiorella", "Milagros",
                 "Luciana", "Ximena", "Alexandra", "Rosa", "Ana", "Keyla", "Nicole", "Jimena"]
_APELLIDOS_BASE = ["Rojas", "Quispe", "Flores", "García", "Mendoza", "Vásquez", "Ramírez", "Torres",
                   "Castillo", "Cruz", "Huamán", "Chávez", "Salazar", "Rodríguez", "Silva", "Paredes",
                   "Alva", "Aguilar", "Gonzales", "Cabrera", "Sánchez", "Díaz", "León", "Vega",
                   "Ramos", "Morales", "Ortiz", "Reyes", "Campos", "Rivera"]

# Listas amplias para que los estudiantes no se parezcan entre sí.
NOMBRES_M = ["José", "Luis", "Carlos", "Diego", "Mateo", "Sebastián", "Gabriel", "Jesús", "Renzo", "Anthony",
             "Brayan", "Fabrizio", "Kevin", "Piero", "Jhon", "Adrián", "Alexander", "Álvaro", "André", "Ángel",
             "Axel", "Bruno", "Cristian", "César", "Daniel", "David", "Eduardo", "Elías", "Emilio", "Erick",
             "Esteban", "Fernando", "Franco", "Gustavo", "Héctor", "Hugo", "Iván", "Joaquín", "Jorge", "Josué",
             "Juan", "Julio", "Leonardo", "Lucas", "Manuel", "Marco", "Martín", "Miguel", "Nicolás", "Oscar",
             "Pablo", "Rafael", "Ricardo", "Rodrigo", "Samuel", "Santiago", "Thiago", "Víctor", "Walter",
             "Yair", "Alonso", "Dylan", "Joel", "Bryan"]
NOMBRES_F = ["María", "Lucía", "Valentina", "Camila", "Sofía", "Daniela", "Fiorella", "Milagros", "Luciana",
             "Ximena", "Alexandra", "Rosa", "Ana", "Keyla", "Nicole", "Jimena", "Abigail", "Alejandra", "Andrea",
             "Antonella", "Brenda", "Carla", "Carmen", "Claudia", "Diana", "Elena", "Emily", "Estrella",
             "Fernanda", "Flor", "Gabriela", "Gianella", "Isabella", "Jazmín", "Karen", "Karla", "Katherine",
             "Laura", "Leslie", "Luz", "Mariana", "Mayra", "Melany", "Mia", "Natalia", "Noemí", "Paola",
             "Patricia", "Rocío", "Romina", "Sara", "Shirley", "Stephanie", "Thalía", "Valeria", "Vanessa",
             "Yesenia", "Yadira", "Zoe", "Danna", "Dayana", "Brianna"]
APELLIDOS = ["Abanto", "Acosta", "Aguilar", "Aguirre", "Alarcón", "Alva", "Alvarado", "Álvarez", "Arce", "Arias",
             "Asencios", "Ávila", "Baca", "Bazán", "Benites", "Bernal", "Briones", "Bustamante", "Cabanillas",
             "Cabrera", "Cáceres", "Calderón", "Camones", "Campos", "Cano", "Cárdenas", "Carranza", "Castillo",
             "Castro", "Chacón", "Chávez", "Cisneros", "Collazos", "Condori", "Córdova", "Cotrina", "Cruz",
             "Cueva", "Delgado", "Díaz", "Domínguez", "Escalante", "Espinoza", "Estrada", "Farfán", "Fernández",
             "Figueroa", "Flores", "Gálvez", "Gamarra", "García", "Giraldo", "Gonzales", "Guerrero", "Gutiérrez",
             "Heredia", "Herrera", "Huamán", "Huerta", "Ibáñez", "Jara", "Jiménez", "Landa", "Lazo", "León",
             "Linares", "López", "Lozano", "Maldonado", "Mamani", "Marín", "Medina", "Mejía", "Mendoza",
             "Miranda", "Montalvo", "Morales", "Mori", "Narváez", "Neyra", "Nolasco", "Obregón", "Olivera",
             "Ortiz", "Osorio", "Pacheco", "Palacios", "Palomino", "Paredes", "Peña", "Peralta", "Pérez",
             "Pineda", "Poma", "Quiroz", "Quispe", "Ramírez", "Ramos", "Reyes", "Rimac", "Rivera", "Robles",
             "Rodríguez", "Rojas", "Romero", "Rosales", "Saavedra", "Salas", "Salazar", "Salinas", "Sánchez",
             "Sandoval", "Santos", "Silva", "Solís", "Soto", "Tafur", "Tello", "Toledo", "Torres", "Trujillo",
             "Ugarte", "Urbina", "Valdivia", "Valverde", "Vargas", "Vásquez", "Vega", "Velásquez", "Vidal",
             "Villanueva", "Yauri", "Zavaleta", "Zegarra"]
CALLES = ["Av. Pacífico", "Av. Universitaria", "Jr. Los Pinos", "Jr. Las Palmeras",
          "Av. Los Héroes", "Calle Lima", "Jr. San Martín", "Av. Country"]


def fecha_nacimiento_para(edad, anio, azar):
    """Fecha de nacimiento tal que el estudiante tenga exactamente 'edad' años al 31/03/anio."""
    fin = date(anio - edad, 3, 31)
    inicio = date(anio - edad - 1, 4, 1)
    return (inicio + timedelta(days=azar.randint(0, (fin - inicio).days))).strftime("%d/%m/%Y")


def nombre_de_pila(azar_nombres, lista):
    """Un nombre, y en 3 de cada 10 casos un segundo nombre (José Luis, María Fernanda...)."""
    nombre = azar_nombres.choice(lista)
    if azar_nombres.random() < 0.3:
        nombre += " " + azar_nombres.choice([n for n in lista if n != nombre])
    return nombre


def crear_estudiante(azar, azar_nombres, usados, nivel, grado, anio):
    """Crea un estudiante ficticio con edad coherente con el grado.

    'azar' sortea DNI, edad, fecha, dirección y teléfono (igual que siempre).
    'azar_nombres' sortea solo los nombres, para que variarlos no mueva lo demás.
    """
    while True:
        dni = str(azar.randint(70000000, 79999999))
        if dni not in usados:
            usados.add(dni)
            break
    azar.choice(_NOMBRES_BASE)            # (mantiene la secuencia aleatoria original)
    azar.sample(_APELLIDOS_BASE, 2)       # (mantiene la secuencia aleatoria original)
    edad = edad_minima(nivel, grado) + azar.choice([0, 0, 0, 1, 1, 2])
    fecha = fecha_nacimiento_para(edad, anio, azar)
    direccion = f"{azar.choice(CALLES)} Mz. {azar.choice('ABCDEFGH')} Lt. {azar.randint(1, 30)}, Nuevo Chimbote"
    azar.choice(_NOMBRES_BASE)            # (mantiene la secuencia aleatoria original)
    telefono = "9" + str(azar.randint(10000000, 99999999))

    es_mujer = azar_nombres.random() < 0.5
    nombres = nombre_de_pila(azar_nombres, NOMBRES_F if es_mujer else NOMBRES_M)
    ap1, ap2 = azar_nombres.sample(APELLIDOS, 2)
    apoderado = f"{azar_nombres.choice(NOMBRES_M + NOMBRES_F)} {ap1 if azar_nombres.random() < 0.7 else ap2}"
    return Estudiante(dni, nombres, f"{ap1} {ap2}", fecha, direccion, apoderado, telefono)


def generar(anio):
    azar = random.Random(SEMILLA)
    azar_nombres = random.Random(SEMILLA + 1)
    usados = set()
    lista_estudiantes, lista_matriculas = [], []

    def agregar(nivel, grado, seccion, estado):
        est = crear_estudiante(azar, azar_nombres, usados, nivel, grado, anio)
        lista_estudiantes.append(est.a_diccionario())
        fecha = date(anio, 1, 10) + timedelta(days=azar.randint(0, 64))
        lista_matriculas.append({
            "dni_estudiante": est.dni, "nivel": nivel, "grado": grado, "seccion": seccion,
            "anio_academico": anio, "fecha_matricula": fecha.strftime("%d/%m/%Y"), "estado": estado,
        })

    # 1) Una sección llena: Primaria 1° A (para probar "matrícula sin vacantes")
    for _ in range(VACANTES_POR_SECCION):
        agregar("Primaria", "1", "A", "Activa")

    # 2) Las demás secciones, con entre 8 y 27 estudiantes activos cada una
    for nivel in NIVELES:
        for grado in GRADOS[nivel]:
            for seccion in SECCIONES:
                if (nivel, grado, seccion) == ("Primaria", "1", "A"):
                    continue
                for _ in range(azar.randint(8, VACANTES_POR_SECCION - 3)):
                    agregar(nivel, grado, seccion, "Activa")
                # además, algunas matrículas retiradas o anuladas (no ocupan vacante)
                for _ in range(azar.choice([0, 0, 1, 1, 2])):
                    agregar(nivel, grado, seccion, azar.choice(["Retirada", "Anulada"]))

    # 3) Estudiantes registrados que aún NO están matriculados (para probar el registro)
    for _ in range(6):
        est = crear_estudiante(azar, azar_nombres, usados, "Primaria", "2", anio)
        lista_estudiantes.append(est.a_diccionario())

    # Códigos correlativos según la fecha de matrícula
    lista_matriculas.sort(key=lambda m: date(*reversed([int(x) for x in m["fecha_matricula"].split("/")])))
    for numero, mat in enumerate(lista_matriculas, start=1):
        mat["codigo_matricula"] = f"M{anio}-{numero:04d}"
    campos = ["codigo_matricula", "dni_estudiante", "nivel", "grado", "seccion",
              "anio_academico", "fecha_matricula", "estado"]
    lista_matriculas = [{c: m[c] for c in campos} for m in lista_matriculas]
    return lista_estudiantes, lista_matriculas


def main():
    anio = date.today().year
    if estudiantes.cargar_estudiantes() or matriculas.cargar_matriculas():
        print("Ya existen datos guardados en la carpeta datos/.")
        if not estudiantes.confirmar("¿Reemplazarlos por los datos de ejemplo?"):
            print("No se hicieron cambios.")
            return
    lista_estudiantes, lista_matriculas = generar(anio)
    estudiantes.guardar_estudiantes(lista_estudiantes)
    matriculas.guardar_matriculas(lista_matriculas)
    print(f"[OK] Datos de ejemplo cargados: {len(lista_estudiantes)} estudiantes y "
          f"{len(lista_matriculas)} matrículas del año {anio}.")
    print(f"     Carpeta: {estudiantes.CARPETA_DATOS}")


if __name__ == "__main__":
    main()