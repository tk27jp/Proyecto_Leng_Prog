"""
Módulo: crear_usuario.py
Autor: Navarro Lopez Jhonatan Fabrizio (Líder)
Curso: Lenguajes de Programación - UTP

Función: crea (o actualiza) un usuario del sistema web desde la consola.
No existen usuarios ni contraseñas por defecto: cada usuario se crea aquí.
La contraseña se guarda CIFRADA (hash); nadie, ni el administrador, puede leerla después.

Uso:  python crear_usuario.py
"""

import getpass

import seguridad
from seguridad import ROLES


def main():
    print("=== CREAR USUARIO DEL SISTEMA WEB ===")
    usuario = input("Usuario (3 a 30 caracteres, minúsculas/números): ").strip().lower()
    print("Roles: secretaria (puede registrar, modificar y eliminar) / direccion (solo consulta y reportes)")
    rol = input(f"Rol ({'/'.join(ROLES)}): ").strip().lower()
    clave = getpass.getpass("Contraseña (mínimo 8 caracteres, con letras y números): ")
    repetida = getpass.getpass("Repita la contraseña: ")
    if clave != repetida:
        print("[!] Las contraseñas no coinciden. No se creó el usuario.")
        return
    try:
        seguridad.agregar_usuario(usuario, rol, clave)
    except ValueError as error:
        print(f"[!] {error}")
        return
    print(f"[OK] Usuario '{usuario}' guardado con el rol '{rol}'.")


if __name__ == "__main__":
    main()
