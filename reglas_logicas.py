# -*- coding: utf-8 -*-
"""
Módulo: reglas_logicas.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: PROGRAMACIÓN LÓGICA en Python puro (sin librerías externas).
Es un mini motor al estilo Prolog con:
    - HECHOS      : edad_minima(primaria, 1, 6).  vacantes(primaria, 1, 'A', 30).
    - REGLAS      : puede_matricular(E,N,G,S) :- edad_suficiente(E,N,G), seccion_disponible(N,G,S).
    - CONSULTAS   : puede_matricular(7, N, G, S)   -> devuelve TODAS las respuestas
    - UNIFICACIÓN : unificar() enlaza variables (?X) con valores
    - RESOLUCIÓN  : resolver() prueba hechos y reglas con retroceso (backtracking)

Convención: los términos son tuplas ("predicado", arg1, arg2, ...).
Una cadena que empieza con "?" es una variable (ej. "?N"); "?_" es anónima.
"""

from configuracion import (
    EDAD_MINIMA_PRIMER_GRADO, GRADOS, NIVELES, SECCIONES, VACANTES_POR_SECCION, edad_maxima,
    edad_minima,
)


# ----------------------------------------------------------------------
# Términos y variables
# ----------------------------------------------------------------------
class Var:
    """Variable lógica (como X o Y en Prolog)."""

    def __init__(self, nombre):
        self.nombre = nombre

    def __repr__(self):
        return f"?{self.nombre}"


def instanciar(termino, mapa):
    """Convierte los '?X' de un término en objetos Var.
    La misma variable dentro de un mismo término/regla es el mismo objeto Var."""
    if isinstance(termino, str) and termino.startswith("?"):
        if termino == "?_":
            return Var("_")                    # variable anónima: siempre nueva
        if termino not in mapa:
            mapa[termino] = Var(termino[1:])
        return mapa[termino]
    if isinstance(termino, tuple):
        return tuple(instanciar(t, mapa) for t in termino)
    return termino


def buscar(termino, sustitucion):
    """Sigue la cadena de enlaces de una variable hasta su valor actual."""
    while isinstance(termino, Var) and termino in sustitucion:
        termino = sustitucion[termino]
    return termino


def resolver_termino(termino, sustitucion):
    """Reemplaza todas las variables ya enlazadas por sus valores."""
    termino = buscar(termino, sustitucion)
    if isinstance(termino, tuple):
        return tuple(resolver_termino(t, sustitucion) for t in termino)
    return termino


# ----------------------------------------------------------------------
# UNIFICACIÓN
# ----------------------------------------------------------------------
def unificar(a, b, sustitucion):
    """Intenta hacer iguales a y b enlazando variables.
    Devuelve la sustitución ampliada, o None si no se pueden unificar."""
    a, b = buscar(a, sustitucion), buscar(b, sustitucion)
    if a is b or (not isinstance(a, Var) and not isinstance(b, Var) and a == b):
        return sustitucion
    if isinstance(a, Var):
        return {**sustitucion, a: b}
    if isinstance(b, Var):
        return {**sustitucion, b: a}
    if isinstance(a, tuple) and isinstance(b, tuple) and len(a) == len(b):
        for x, y in zip(a, b):
            sustitucion = unificar(x, y, sustitucion)
            if sustitucion is None:
                return None
        return sustitucion
    return None


# ----------------------------------------------------------------------
# Predicados internos (CONTROL de la ejecución: condiciones que cortan la búsqueda)
# ----------------------------------------------------------------------
PREDICADOS_INTERNOS = {
    "mayor_o_igual": lambda a, b: a >= b,
    "mayor_que": lambda a, b: a > b,
    "menor_o_igual": lambda a, b: a <= b,
    "distinto": lambda a, b: a != b,
}


# ----------------------------------------------------------------------
# Base de conocimiento (hechos + reglas)
# ----------------------------------------------------------------------
class BaseConocimiento:
    def __init__(self):
        self.hechos = {}    # nombre del predicado -> lista de hechos
        self.reglas = {}    # nombre del predicado -> lista de (cabeza, cuerpo)

    def agregar_hecho(self, *termino):
        self.hechos.setdefault(termino[0], []).append(tuple(termino))

    def agregar_regla(self, cabeza, *cuerpo):
        self.reglas.setdefault(cabeza[0], []).append((cabeza, list(cuerpo)))


# ----------------------------------------------------------------------
# RESOLUCIÓN con retroceso (generador: produce una respuesta por vez)
# ----------------------------------------------------------------------
def resolver(objetivos, sustitucion, base):
    """Demuestra la lista de objetivos. Cada 'yield' es una solución;
    al pedir la siguiente, el motor retrocede y prueba otras alternativas
    (por eso una consulta puede tener VARIAS respuestas: indeterminismo)."""
    if not objetivos:
        yield sustitucion
        return
    objetivo, resto = objetivos[0], objetivos[1:]
    nombre = objetivo[0]

    if nombre in PREDICADOS_INTERNOS:
        argumentos = [resolver_termino(a, sustitucion) for a in objetivo[1:]]
        if not any(isinstance(a, Var) for a in argumentos) and PREDICADOS_INTERNOS[nombre](*argumentos):
            yield from resolver(resto, sustitucion, base)
        return

    for hecho in base.hechos.get(nombre, []):
        nueva = unificar(objetivo, hecho, sustitucion)
        if nueva is not None:
            yield from resolver(resto, nueva, base)

    for cabeza, cuerpo in base.reglas.get(nombre, []):
        mapa = {}                                        # variables nuevas en cada uso de la regla
        cabeza_i = instanciar(cabeza, mapa)
        cuerpo_i = [instanciar(o, mapa) for o in cuerpo]
        nueva = unificar(objetivo, cabeza_i, sustitucion)
        if nueva is not None:
            yield from resolver(cuerpo_i + resto, nueva, base)


def consultar(base, *objetivos):
    """Consulta a la base. Devuelve (como generador) un diccionario por cada respuesta.
    Ej.: consultar(base, ("puede_matricular", 7, "?N", "?G", "?S"))
         -> {'N': 'primaria', 'G': 1, 'S': 'A'}, ..."""
    mapa = {}
    objetivos_i = [instanciar(o, mapa) for o in objetivos]
    for sustitucion in resolver(objetivos_i, {}, base):
        yield {nombre[1:]: resolver_termino(var, sustitucion) for nombre, var in mapa.items()}


def una_solucion(base, *objetivos):
    """Equivale al 'corte' de Prolog: se queda con la primera respuesta (o None)."""
    return next(consultar(base, *objetivos), None)


# ----------------------------------------------------------------------
# REGLAS DE MATRÍCULA del colegio
# ----------------------------------------------------------------------
def construir_base(matriculas, anio):
    """Arma la base de conocimiento a partir de la configuración del colegio y
    de las matrículas guardadas (para un año académico)."""
    base = BaseConocimiento()

    # Hechos: edad mínima y máxima de cada grado
    for nivel in NIVELES:
        for grado in GRADOS[nivel]:
            base.agregar_hecho("edad_minima", nivel.lower(), int(grado), edad_minima(nivel, grado))
            base.agregar_hecho("edad_maxima", nivel.lower(), int(grado), edad_maxima(nivel, grado))

    # Hechos: vacantes libres de cada sección (30 - matrículas activas del año)
    ocupadas = {}
    for m in matriculas:
        if m["estado"] == "Activa" and m["anio_academico"] == anio:
            clave = (m["nivel"], m["grado"], m["seccion"])
            ocupadas[clave] = ocupadas.get(clave, 0) + 1
    for nivel in NIVELES:
        for grado in GRADOS[nivel]:
            for seccion in SECCIONES:
                libres = VACANTES_POR_SECCION - ocupadas.get((nivel, grado, seccion), 0)
                base.agregar_hecho("vacantes", nivel.lower(), int(grado), seccion, libres)

    # Hechos: matrículas existentes (el estado es un átomo: activa, retirada, anulada)
    for m in matriculas:
        base.agregar_hecho("matricula", m["codigo_matricula"], m["dni_estudiante"],
                           m["nivel"].lower(), int(m["grado"]), m["seccion"],
                           m["anio_academico"], m["estado"].lower())

    # Reglas
    base.agregar_regla(("edad_suficiente", "?E", "?N", "?G"),
                       ("edad_minima", "?N", "?G", "?M"),
                       ("edad_maxima", "?N", "?G", "?X"),
                       ("mayor_o_igual", "?E", "?M"),
                       ("menor_o_igual", "?E", "?X"))
    base.agregar_regla(("seccion_disponible", "?N", "?G", "?S"),
                       ("vacantes", "?N", "?G", "?S", "?V"),
                       ("mayor_que", "?V", 0))
    base.agregar_regla(("puede_matricular", "?E", "?N", "?G", "?S"),
                       ("edad_suficiente", "?E", "?N", "?G"),
                       ("seccion_disponible", "?N", "?G", "?S"))
    base.agregar_regla(("matricula_vigente", "?D", "?A"),
                       ("matricula", "?_", "?D", "?_", "?_", "?_", "?A", "activa"))
    return base


# ----------------------------------------------------------------------
# Funciones de ayuda que usa el resto del sistema
# ----------------------------------------------------------------------
def evaluar_matricula(matriculas, anio, edad, nivel, grado, seccion):
    """Devuelve 'ok', 'edad' (fuera del rango de edad del grado) o 'vacantes' (sección llena)."""
    base = construir_base(matriculas, anio)
    n, g = nivel.lower(), int(grado)
    if una_solucion(base, ("edad_suficiente", edad, n, g)) is None:
        return "edad"
    if una_solucion(base, ("seccion_disponible", n, g, seccion)) is None:
        return "vacantes"
    return "ok"


def tiene_matricula_vigente(matriculas, anio, dni):
    """True si el estudiante ya tiene una matrícula activa en ese año."""
    base = construir_base(matriculas, anio)
    return una_solucion(base, ("matricula_vigente", dni, anio)) is not None


def secciones_con_cupo(matriculas, anio, nivel, grado):
    """Lista de (sección, vacantes libres) del grado que aún tienen cupo."""
    base = construir_base(matriculas, anio)
    n, g = nivel.lower(), int(grado)
    respuestas = consultar(base, ("seccion_disponible", n, g, "?S"),
                           ("vacantes", n, g, "?S", "?V"))
    return [(r["S"], r["V"]) for r in respuestas]


def opciones_para_edad(matriculas, anio, edad):
    """¿En qué grados y secciones puede matricularse un estudiante de esa edad?
    Devuelve una lista de (nivel, grado, sección, vacantes)."""
    base = construir_base(matriculas, anio)
    respuestas = consultar(base, ("puede_matricular", edad, "?N", "?G", "?S"),
                           ("vacantes", "?N", "?G", "?S", "?V"))
    return [(r["N"].capitalize(), r["G"], r["S"], r["V"]) for r in respuestas]