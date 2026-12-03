# -*- coding: utf-8 -*-
"""
Módulo: funcional.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: programación FUNCIONAL aplicada a listas de estudiantes y matrículas.
    - Funciones puras: no modifican las listas originales, devuelven listas nuevas.
    - Funciones de orden superior: reciben funciones (criterios) o las devuelven.
    - Funciones anónimas (lambda), map(), filter() y reduce().
"""

from functools import reduce


# ----------------------------------------------------------------------
# Funciones genéricas (sirven para estudiantes, matrículas o cualquier lista)
# ----------------------------------------------------------------------
def filtrar(lista, criterio):
    """FUNCIÓN GENÉRICA y de ORDEN SUPERIOR: devuelve una lista NUEVA con los
    elementos que cumplen 'criterio' (una función que devuelve True/False)."""
    return list(filter(criterio, lista))


def transformar(lista, funcion):
    """Aplica 'funcion' a cada elemento y devuelve una lista nueva (map)."""
    return list(map(funcion, lista))


def ordenar_por(lista, clave, descendente=False):
    """Devuelve una copia ordenada según la función 'clave'."""
    return sorted(lista, key=clave, reverse=descendente)


def contar_por(lista, clave):
    """Cuenta cuántos elementos hay por cada valor de clave(elemento).
    Usa reduce() y no modifica el acumulador: cada paso crea un diccionario nuevo."""
    return reduce(
        lambda acumulado, x: {**acumulado, clave(x): acumulado.get(clave(x), 0) + 1},
        lista,
        {},
    )


def filtrar_matriculas(lista, criterio):
    """La condición llega como parámetro (una función). Ej.: filtrar_matriculas(m, por_estado('Activa'))."""
    return filtrar(lista, criterio)


# ----------------------------------------------------------------------
# Funciones que DEVUELVEN funciones (criterios reutilizables)
# ----------------------------------------------------------------------
def por_estado(estado):
    return lambda matricula: matricula["estado"] == estado


def por_seccion(seccion):
    return lambda matricula: matricula["seccion"] == seccion


def por_anio(anio):
    return lambda matricula: matricula["anio_academico"] == anio


def por_nivel_grado(nivel, grado):
    return lambda matricula: matricula["nivel"] == nivel and matricula["grado"] == grado


def por_apellido(texto):
    """Criterio para estudiantes: el apellido contiene el texto (sin distinguir mayúsculas)."""
    return lambda estudiante: texto.lower() in estudiante["apellidos"].lower()


def todos(*criterios):
    """Combina criterios: se cumplen TODOS (función de orden superior)."""
    return lambda elemento: all(criterio(elemento) for criterio in criterios)


def alguno(*criterios):
    """Combina criterios: se cumple AL MENOS UNO."""
    return lambda elemento: any(criterio(elemento) for criterio in criterios)


# ----------------------------------------------------------------------
# Funciones declarativas: describen QUÉ se obtiene, sin tocar los datos originales
# ----------------------------------------------------------------------
def contar_por_grado(matriculas, nivel, grado):
    """Cantidad de matrículas ACTIVAS de un nivel y grado."""
    return len(filtrar(matriculas, todos(por_nivel_grado(nivel, grado), por_estado("Activa"))))


def estudiantes_de_grado(matriculas, estudiantes, nivel, grado, seccion, anio):
    """Lista de estudiantes con matrícula activa en un grado, sección y año."""
    del_grado = filtrar(matriculas, todos(por_anio(anio), por_estado("Activa"),
                                          por_nivel_grado(nivel, grado), por_seccion(seccion)))
    dnis = set(transformar(del_grado, lambda m: m["dni_estudiante"]))
    return ordenar_por(filtrar(estudiantes, lambda e: e["dni"] in dnis),
                       lambda e: e["apellidos"])
