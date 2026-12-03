# Sistema de matrícula - I.E. 88336 Gastón Vidal Porturas

Sistema web para registrar estudiantes y matrículas de un colegio de **Primaria y Secundaria**
en Nuevo Chimbote. Lo hicimos para el curso **Lenguajes de Programación** (UTP), usando Python y Flask.

![Panel de inicio](docs/captura-inicio.png)

## Qué se puede hacer

- **Inicio:** ver cuántas matrículas hay, cuántas vacantes quedan y cómo va cada grado.
- **Estudiantes:** registrar, buscar, editar y eliminar. La lista muestra el nivel, el grado y la sección de cada alumno, y se puede filtrar por Primaria o Secundaria, por grado y por sección.
- **Ficha del estudiante:** al hacer clic en un apellido se ven todos sus datos y su historial de matrículas.
- **Matrículas:** matricular, cambiar de grado o sección, retirar o anular, con control de vacantes (30 por sección).
- **Constancia de matrícula:** un documento con el escudo del colegio, listo para imprimir o guardar como PDF.
- **Nómina en Excel:** la lista de alumnos de un aula (por ejemplo, Secundaria 3.° B) para descargar.
- **Reportes:** vacantes por grado y sección, resumen, estadísticas (NumPy) y consultas a las reglas de matrícula.
- **Dos tipos de usuario:** *secretaría* (puede registrar, modificar y eliminar) y *dirección* (solo consulta y ve reportes).

![Inicio de sesión](docs/captura-login.png)

![Panel de inicio](docs/captura-inicio.png)

![Estudiantes](docs/captura-estudiantes.png)

![Matrículas](docs/captura-matriculas.png)

![Constancia](docs/captura-constancia.png)

![Reportes](docs/captura-reportes.png)

## Cómo ejecutarlo

Necesitas Python 3.10 o más nuevo.

```bash
# 1. Instalar lo necesario
pip install -r requirements.txt

# 2. Instalar flask numpy
python -m pip install flask numpy

# 2. Instalar pandas
python -m pip install --upgrade pip
python -m pip install pandas

# 4. Crear datos de ejemplo (estudiantes y matrículas ficticios)
python cargar_datos_ejemplo.py

# 5. Crear un usuario para entrar (te pide usuario, rol y contraseña)
python crear_usuario.py

# 6. Iniciar el sistema web
python app.py
```

Luego abre <http://127.0.0.1:5000> en el navegador.

También hay una **versión de consola** con menús: `python main.py`.

> No hay usuarios ni contraseñas por defecto. Cada usuario se crea con `crear_usuario.py`.
> La carpeta `datos/` no se sube a GitHub (tiene las contraseñas cifradas y los datos de los estudiantes),
> por eso los pasos 2 y 3 son necesarios después de descargar el proyecto.

## Reglas de matrícula

- Primaria tiene 6 grados y Secundaria 5, con las secciones A a E.
- Cada sección tiene **30 vacantes**.
- La **edad mínima** de 1.° de Primaria es 6 años y la de 1.° de Secundaria es 12; sube un año por cada grado.
- La edad se cuenta **al 31 de marzo** del año académico, y se admiten hasta 2 años por encima de la edad normal del grado.
- Un estudiante no puede tener dos matrículas activas en el mismo año.

## Cómo está organizado

| Archivo | Para qué sirve |
|---|---|
| `app.py` | La aplicación web (rutas y seguridad de las peticiones) |
| `servicios.py` | La lógica que usa la web: validar datos, listar, matricular, panel, constancia, nómina |
| `modelos.py` | Las clases (`Persona`, `Estudiante`, `Matricula`): programación orientada a objetos |
| `funcional.py` | Funciones para filtrar, ordenar y contar con `filter`, `map`, `reduce` y `lambda`: programación funcional |
| `reglas_logicas.py` | Un mini motor de reglas al estilo Prolog: programación lógica |
| `estudiantes.py`, `matriculas.py` | Guardado de datos en archivos JSON y la versión de consola |
| `analisis.py` | Reportes y estadísticas con NumPy y Pandas |
| `seguridad.py` | Usuarios, contraseñas cifradas, bloqueo por intentos, protección CSRF y auditoría |
| `exportar.py` | Crea el archivo de Excel de la nómina sin librerías extra |
| `configuracion.py` | Constantes del colegio y de las reglas |
| `static/`, `templates/` | La parte visual: HTML, CSS y JavaScript |
| `pruebas.py`, `pruebas_web.py` | Pruebas automáticas |

## Seguridad

- Las contraseñas se guardan **cifradas** (nunca en texto plano).
- Después de 5 intentos fallidos con un usuario, se bloquea el acceso por un tiempo.
- Toda operación que modifica datos lleva un **token CSRF**.
- La sesión vence a los 30 minutos sin actividad y la cookie no puede ser leída por JavaScript.
- Cada acción importante queda en un **registro de auditoría** (quién y cuándo), sin guardar contraseñas.
- Los datos se validan siempre en el servidor, aunque ya se validen en la pantalla.

## Pruebas

```bash
python pruebas.py        # versión de consola
python pruebas_web.py    # versión web: sesión, roles, validaciones, constancia, nómina...
```

Al final debe decir que todas las pruebas fueron aprobadas.

## Integrantes

Curso Lenguajes de Programación - UTP:

- Navarro Lopez, Jhonatan Fabrizio (líder)
- Vacas Neyra, Elton Esmit
- Pariachi Herrera, Dalia Sahomi