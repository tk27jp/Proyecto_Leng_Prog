# -*- coding: utf-8 -*-
"""
Módulo: configuracion.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: constantes del sistema. Son valores INMUTABLES (tuplas y
MappingProxyType), es decir, no se pueden modificar durante la ejecución.
"""

from datetime import date
from types import MappingProxyType

# Datos del colegio
NOMBRE_COLEGIO = "IE Gastón Vidal Porturas"
UBICACION_COLEGIO = "Nuevo Chimbote - Perú"
NOMBRE_OFICIAL = "I.E. 88336 - Gastón Vidal Porturas"      # el que se muestra en pantalla y en las constancias

# Estructura del colegio (tuplas = inmutables)
NIVELES = ("Primaria", "Secundaria")
GRADOS = MappingProxyType({
    "Primaria": ("1", "2", "3", "4", "5", "6"),
    "Secundaria": ("1", "2", "3", "4", "5"),
})
SECCIONES = ("A", "B", "C", "D", "E")
ESTADOS = ("Activa", "Retirada", "Anulada")

# Reglas de matrícula
VACANTES_POR_SECCION = 30
EDAD_MINIMA_PRIMER_GRADO = MappingProxyType({"Primaria": 6, "Secundaria": 12})
FECHA_CORTE_EDAD = (3, 31)   # la edad se cuenta al 31 de marzo del año académico
EXTRAEDAD_MAXIMA = 2         # años que se admiten POR ENCIMA de la edad normal del grado


def edad_minima(nivel, grado):
    """Edad mínima para un grado: la del primer grado del nivel + (grado - 1)."""
    return EDAD_MINIMA_PRIMER_GRADO[nivel] + int(grado) - 1


def edad_maxima(nivel, grado):
    """Edad máxima admitida en un grado: la edad mínima + la tolerancia de extraedad."""
    return edad_minima(nivel, grado) + EXTRAEDAD_MAXIMA


def fecha_corte(anio):
    """Fecha en la que se cuenta la edad del estudiante para el año académico."""
    return date(anio, FECHA_CORTE_EDAD[0], FECHA_CORTE_EDAD[1])