"""
Módulo: modelos.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: clases y objetos del sistema (programación orientada a objetos).
    Persona      -> clase base
    Estudiante   -> hereda de Persona
    Matricula    -> clase independiente (se relaciona con Estudiante por el DNI)

Los datos se guardan en archivo como diccionarios; estas clases los convierten
a objetos (desde_diccionario) y de vuelta (a_diccionario).
"""

from datetime import date, datetime


def etiqueta_grado(grado):
    """Texto legible del grado, por ejemplo '3°'."""
    return f"{grado}°"


class Persona:
    """Clase base: datos comunes a cualquier persona del colegio."""

    def __init__(self, dni, nombres, apellidos, fecha_nacimiento):
        self.dni = dni
        self.nombres = nombres
        self.apellidos = apellidos
        self.fecha_nacimiento = fecha_nacimiento   # texto dd/mm/aaaa

    def nombre_completo(self):
        """Devuelve 'Apellidos, Nombres'."""
        return f"{self.apellidos}, {self.nombres}"

    def calcular_edad(self, fecha_referencia=None):
        """Edad cumplida en la fecha de referencia (por defecto, hoy)."""
        if fecha_referencia is None:
            fecha_referencia = date.today()
        nacimiento = datetime.strptime(self.fecha_nacimiento, "%d/%m/%Y").date()
        edad = fecha_referencia.year - nacimiento.year
        if (fecha_referencia.month, fecha_referencia.day) < (nacimiento.month, nacimiento.day):
            edad -= 1
        return edad


class Estudiante(Persona):
    """Estudiante: HEREDA de Persona y agrega dirección, apoderado y teléfono."""

    CAMPOS_EDITABLES = ("nombres", "apellidos", "fecha_nacimiento",
                        "direccion", "apoderado", "telefono")

    def __init__(self, dni, nombres, apellidos, fecha_nacimiento,
                 direccion, apoderado, telefono):
        super().__init__(dni, nombres, apellidos, fecha_nacimiento)
        self.direccion = direccion
        self.apoderado = apoderado
        self.telefono = telefono

    def mostrar_datos(self):
        """Imprime la ficha del estudiante."""
        print("  ------------------------------------------")
        print(f"  DNI              : {self.dni}")
        print(f"  Nombres          : {self.nombres}")
        print(f"  Apellidos        : {self.apellidos}")
        print(f"  Fecha nacimiento : {self.fecha_nacimiento} ({self.calcular_edad()} años)")
        print(f"  Dirección        : {self.direccion}")
        print(f"  Apoderado        : {self.apoderado}")
        print(f"  Teléfono         : {self.telefono}")
        print("  ------------------------------------------")

    def actualizar_datos(self, **cambios):
        """Actualiza solo los campos permitidos que lleguen con valor (el DNI no cambia)."""
        for campo, valor in cambios.items():
            if campo in self.CAMPOS_EDITABLES and valor:
                setattr(self, campo, valor)

    def a_diccionario(self):
        return {
            "dni": self.dni,
            "nombres": self.nombres,
            "apellidos": self.apellidos,
            "fecha_nacimiento": self.fecha_nacimiento,
            "direccion": self.direccion,
            "apoderado": self.apoderado,
            "telefono": self.telefono,
        }

    @classmethod
    def desde_diccionario(cls, datos):
        return cls(datos["dni"], datos["nombres"], datos["apellidos"],
                   datos["fecha_nacimiento"], datos["direccion"],
                   datos["apoderado"], datos["telefono"])


class Matricula:
    """Matrícula de un estudiante en un nivel, grado y sección de un año académico."""

    def __init__(self, codigo, dni_estudiante, nivel, grado, seccion,
                 anio_academico, fecha_matricula=None, estado="Activa"):
        self.codigo = codigo
        self.dni_estudiante = dni_estudiante
        self.nivel = nivel
        self.grado = grado
        self.seccion = seccion
        self.anio_academico = anio_academico
        self.fecha_matricula = fecha_matricula or datetime.now().strftime("%d/%m/%Y")
        self.estado = estado

    def anular(self):
        self.estado = "Anulada"

    def retirar(self):
        self.estado = "Retirada"

    def activar(self):
        self.estado = "Activa"

    def mostrar(self, nombre_estudiante=""):
        """Imprime la ficha de la matrícula."""
        print("  ------------------------------------------")
        print(f"  Código           : {self.codigo}")
        print(f"  Estudiante       : {nombre_estudiante}")
        print(f"  DNI              : {self.dni_estudiante}")
        print(f"  Nivel            : {self.nivel}")
        print(f"  Grado            : {etiqueta_grado(self.grado)}")
        print(f"  Sección          : {self.seccion}")
        print(f"  Año académico    : {self.anio_academico}")
        print(f"  Fecha matrícula  : {self.fecha_matricula}")
        print(f"  Estado           : {self.estado}")
        print("  ------------------------------------------")

    def a_diccionario(self):
        return {
            "codigo_matricula": self.codigo,
            "dni_estudiante": self.dni_estudiante,
            "nivel": self.nivel,
            "grado": self.grado,
            "seccion": self.seccion,
            "anio_academico": self.anio_academico,
            "fecha_matricula": self.fecha_matricula,
            "estado": self.estado,
        }

    @classmethod
    def desde_diccionario(cls, datos):
        return cls(datos["codigo_matricula"], datos["dni_estudiante"], datos["nivel"],
                   datos["grado"], datos["seccion"], datos["anio_academico"],
                   datos["fecha_matricula"], datos["estado"])
