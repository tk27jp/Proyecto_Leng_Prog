# -*- coding: utf-8 -*-
"""
Módulo: exportar.py
Curso: Lenguajes de Programación - UTP

Función: crea archivos de Excel (.xlsx) SIN instalar librerías. Un .xlsx es en realidad
un archivo zip con varios archivos XML adentro; aquí se arman a mano con zipfile.
Se usa para descargar la nómina de un aula.
"""

import io
import re
import zipfile
from xml.sax.saxutils import escape

_NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_CABECERA_XML = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
_CARACTERES_PROHIBIDOS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

# Estilos (posición en cellXfs de styles.xml)
NORMAL, TITULO, ENCABEZADO, DATO = 0, 1, 2, 3

_ESTILOS = _CABECERA_XML + f"""<styleSheet xmlns="{_NS}">
<fonts count="3">
<font><sz val="11"/><name val="Calibri"/></font>
<font><b/><sz val="14"/><color rgb="FF7D0D13"/><name val="Calibri"/></font>
<font><b/><sz val="11"/><color rgb="FFFFFFFF"/><name val="Calibri"/></font>
</fonts>
<fills count="3">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
<fill><patternFill patternType="solid"><fgColor rgb="FF17566B"/><bgColor indexed="64"/></patternFill></fill>
</fills>
<borders count="2">
<border><left/><right/><top/><bottom/><diagonal/></border>
<border><left style="thin"><color rgb="FFC9D1D4"/></left><right style="thin"><color rgb="FFC9D1D4"/></right><top style="thin"><color rgb="FFC9D1D4"/></top><bottom style="thin"><color rgb="FFC9D1D4"/></bottom><diagonal/></border>
</borders>
<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>
<cellXfs count="4">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
<xf numFmtId="0" fontId="2" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment horizontal="left" vertical="center"/></xf>
<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1"/>
</cellXfs>
<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>
</styleSheet>"""


def _letra_columna(posicion):
    """0 -> A, 1 -> B, ... 26 -> AA"""
    letras, n = "", posicion + 1
    while n:
        n, resto = divmod(n - 1, 26)
        letras = chr(65 + resto) + letras
    return letras


def _celda(referencia, valor, estilo):
    if valor is None or valor == "":
        return f'<c r="{referencia}" s="{estilo}"/>'
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return f'<c r="{referencia}" s="{estilo}"><v>{valor}</v></c>'
    texto = escape(_CARACTERES_PROHIBIDOS.sub("", str(valor)))
    return f'<c r="{referencia}" s="{estilo}" t="inlineStr"><is><t xml:space="preserve">{texto}</t></is></c>'


def crear_xlsx(nombre_hoja, titulos, encabezados, filas, anchos):
    """Devuelve el contenido (bytes) de un .xlsx con una hoja.

    titulos     : líneas de texto que van arriba (la primera sale grande y en rojo)
    encabezados : nombres de las columnas
    filas       : lista de listas con los datos
    anchos      : ancho de cada columna
    """
    filas_xml, numero = [], 1
    for i, texto in enumerate(titulos):
        filas_xml.append(f'<row r="{numero}">{_celda(f"A{numero}", texto, TITULO if i == 0 else NORMAL)}</row>')
        numero += 1
    numero += 1                                                   # una fila en blanco
    filas_xml.append(f'<row r="{numero}" ht="22" customHeight="1">' + "".join(
        _celda(f"{_letra_columna(c)}{numero}", t, ENCABEZADO) for c, t in enumerate(encabezados)) + "</row>")
    for fila in filas:
        numero += 1
        filas_xml.append(f'<row r="{numero}">' + "".join(
            _celda(f"{_letra_columna(c)}{numero}", valor, DATO) for c, valor in enumerate(fila)) + "</row>")

    columnas = "".join(f'<col min="{i}" max="{i}" width="{ancho}" customWidth="1"/>' for i, ancho in enumerate(anchos, 1))
    hoja = (_CABECERA_XML + f'<worksheet xmlns="{_NS}"><cols>{columnas}</cols><sheetData>' + "".join(filas_xml)
            + '</sheetData><pageMargins left="0.5" right="0.5" top="0.7" bottom="0.7" header="0.3" footer="0.3"/>'
            '<pageSetup orientation="landscape"/></worksheet>')
    libro = (_CABECERA_XML + f'<workbook xmlns="{_NS}" xmlns:r="{_NS_REL}"><sheets>'
             f'<sheet name="{escape(nombre_hoja)}" sheetId="1" r:id="rId1"/></sheets></workbook>')
    relaciones_libro = (_CABECERA_XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                        f'<Relationship Id="rId1" Type="{_NS_REL}/worksheet" Target="worksheets/sheet1.xml"/>'
                        f'<Relationship Id="rId2" Type="{_NS_REL}/styles" Target="styles.xml"/></Relationships>')
    relaciones = (_CABECERA_XML + '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                  f'<Relationship Id="rId1" Type="{_NS_REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    tipos = (_CABECERA_XML + '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
             '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
             '<Default Extension="xml" ContentType="application/xml"/>'
             '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
             '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
             '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
             '</Types>')

    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as archivo:
        archivo.writestr("[Content_Types].xml", tipos)
        archivo.writestr("_rels/.rels", relaciones)
        archivo.writestr("xl/workbook.xml", libro)
        archivo.writestr("xl/_rels/workbook.xml.rels", relaciones_libro)
        archivo.writestr("xl/worksheets/sheet1.xml", hoja)
        archivo.writestr("xl/styles.xml", _ESTILOS)
    return salida.getvalue()