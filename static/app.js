"use strict";
/* Sistema de matrícula - frontend.
   Seguridad: todo el texto que viene del servidor se inserta con textContent (nunca innerHTML),
   y toda operación que modifica datos envía el token CSRF. El servidor vuelve a validar todo. */

const estado = { csrf: "", rol: "", usuario: "", config: null };
const $ = (selector, raiz = document) => raiz.querySelector(selector);
const $$ = (selector, raiz = document) => Array.from(raiz.querySelectorAll(selector));

// ---------------------------------------------------------------- utilidades
function el(etiqueta, propiedades = {}, ...hijos) {
  const nodo = document.createElement(etiqueta);
  for (const [clave, valor] of Object.entries(propiedades)) {
    if (valor === null || valor === undefined || valor === false) continue;
    if (clave === "class") nodo.className = valor;
    else if (clave === "text") nodo.textContent = valor;
    else if (clave.startsWith("on")) nodo.addEventListener(clave.slice(2), valor);
    else nodo.setAttribute(clave, valor === true ? "" : valor);
  }
  for (const hijo of hijos.flat()) {
    if (hijo === null || hijo === undefined || hijo === false) continue;
    nodo.append(hijo instanceof Node ? hijo : document.createTextNode(String(hijo)));
  }
  return nodo;
}

function aviso(texto, tipo = "ok") {
  const nodo = el("div", { class: tipo === "error" ? "aviso error" : "aviso", text: texto });
  $("#avisos").append(nodo);
  setTimeout(() => nodo.remove(), 4500);
}

async function api(ruta, { metodo = "GET", cuerpo } = {}) {
  const opciones = { method: metodo, credentials: "same-origin", headers: { Accept: "application/json" } };
  if (metodo !== "GET") {
    opciones.headers["Content-Type"] = "application/json";
    opciones.headers["X-CSRF-Token"] = estado.csrf;
  }
  if (cuerpo !== undefined) opciones.body = JSON.stringify(cuerpo);
  const respuesta = await fetch(ruta, opciones);
  const datos = await respuesta.json().catch(() => null);
  if (respuesta.status === 401) {
    window.location.href = "/login";
    throw new Error("Su sesión terminó. Inicie sesión de nuevo.");
  }
  if (!respuesta.ok) {
    const error = new Error((datos && datos.error) || "Ocurrió un error inesperado.");
    error.datos = datos;
    throw error;
  }
  return datos;
}

async function seguro(accion) {        // ejecuta una acción y muestra cualquier error como aviso
  try { await accion(); } catch (error) { aviso(error.message, "error"); }
}

const aIso = (ddmmaaaa) => { const [d, m, a] = (ddmmaaaa || "").split("/"); return a ? `${a}-${m}-${d}` : ""; };
const aDdmmaaaa = (iso) => { const [a, m, d] = (iso || "").split("-"); return a ? `${d}/${m}/${a}` : ""; };
const etiquetaGrado = (grado) => `${grado}°`;

function llenarSelect(select, opciones, textoVacio = null) {
  select.replaceChildren();
  if (textoVacio !== null) select.append(el("option", { value: "", text: textoVacio }));
  for (const opcion of opciones) select.append(el("option", { value: opcion, text: opcion }));
}

function mostrarErrorForm(formulario, mensaje) {
  const caja = $(".mensaje-error", formulario);
  caja.textContent = mensaje;
  caja.hidden = !mensaje;
}

function confirmar(texto, botonTexto = "Eliminar") {
  return new Promise((resolver) => {
    const dialogo = $("#dlg-confirmar");
    $("#confirmar-texto").textContent = texto;
    $("button[value=si]", dialogo).textContent = botonTexto;
    dialogo.returnValue = "";
    dialogo.addEventListener("close", () => resolver(dialogo.returnValue === "si"), { once: true });
    dialogo.showModal();
  });
}

function pintarPaginacion(contenedor, datos, alCambiar) {
  contenedor.replaceChildren(
    el("span", { text: `${datos.total} registro(s) - página ${datos.pagina} de ${datos.paginas}` }),
    el("button", { type: "button", class: "btn secundario chico", text: "Anterior", disabled: datos.pagina <= 1,
      onclick: () => alCambiar(datos.pagina - 1) }),
    el("button", { type: "button", class: "btn secundario chico", text: "Siguiente", disabled: datos.pagina >= datos.paginas,
      onclick: () => alCambiar(datos.pagina + 1) }),
  );
}

function enlazarNivelGrado(selectNivel, selectGrado, textoVacio = null) {
  const actualizar = () => {
    const nivel = selectNivel.value;
    llenarSelect(selectGrado, nivel ? estado.config.grados[nivel] : [], textoVacio);
    selectGrado.disabled = !nivel;
  };
  selectNivel.addEventListener("change", actualizar);
  actualizar();
}

// ---------------------------------------------------------------- inicio (panel)
function barraOcupacion(valor, maximo) {
  return el("progress", { value: valor, max: maximo, "aria-label": `${valor} de ${maximo}` });
}

function tarjetaNivel(n, numero) {
  const filas = n.por_grado.map((g) => el("tr", {},
    el("td", { text: etiquetaGrado(g.grado) }),
    el("td", { text: `${g.matriculados} de ${g.capacidad}` }),
    el("td", {}, barraOcupacion(g.matriculados, g.capacidad)),
    el("td", { class: "celda-centro", text: g.secciones_llenas })));
  const encabezado = el("tr", {}, el("th", { text: "Grado" }), el("th", { text: "Matriculados" }),
    el("th", { text: "Ocupación" }), el("th", { text: "Secciones llenas" }));
  const tabla = el("table", {}, el("thead", {}, encabezado), el("tbody", {}, filas));
  return el("div", { class: "tarjeta" },
    el("h3", { text: n.nivel }),
    el("p", { class: "ayuda", text: `${numero(n.matriculados)} de ${numero(n.capacidad)} vacantes ocupadas - ${numero(n.libres)} libres` }),
    barraOcupacion(n.matriculados, n.capacidad),
    el("div", { class: "tabla-contenedor" }, tabla));
}

async function cargarPanel() {
  const d = await api("/api/panel");
  const numero = (n) => n.toLocaleString("es-PE");
  $("#panel-subtitulo").textContent = `Resumen de la matrícula del año académico ${d.anio}.`;

  const indicadores = [
    ["Matrículas activas", d.matriculas_activas, ""], ["Estudiantes registrados", d.estudiantes_total, ""],
    ["Vacantes libres", d.vacantes_libres, ""], ["Sin matrícula activa", d.sin_matricula, "alerta"],
  ];
  $("#panel-indicadores").replaceChildren(...indicadores.map(([etiqueta, valor, clase]) =>
    el("div", { class: `indicador ${clase}`.trim() }, el("strong", { text: numero(valor) }), el("span", { text: etiqueta }))));

  $("#panel-niveles").replaceChildren(...d.niveles.map((n) => tarjetaNivel(n, numero)));

  const cuerpo = $("#panel-ultimas");
  cuerpo.replaceChildren();
  if (!d.ultimas.length) cuerpo.append(el("tr", {}, el("td", { colspan: 6, class: "vacio", text: "Todavía no hay matrículas este año." })));
  for (const m of d.ultimas) {
    cuerpo.append(el("tr", {},
      el("td", { text: m.codigo_matricula }), el("td", { text: m.estudiante }),
      el("td", {}, el("span", { class: `etiqueta-nivel nivel-${m.nivel.toLowerCase()}`, text: m.nivel })),
      el("td", { text: etiquetaGrado(m.grado) }), el("td", { text: m.seccion }), el("td", { text: m.fecha_matricula })));
  }
}

// ---------------------------------------------------------------- estudiantes
const est = { pagina: 1, q: "", dniEditando: null, nivel: "" };

async function cargarEstudiantes() {
  const parametros = new URLSearchParams({ q: est.q, pagina: est.pagina });
  if (est.nivel) parametros.set("nivel", est.nivel);
  for (const [clave, id] of [["anio", "#est-anio"], ["grado", "#est-grado"], ["seccion", "#est-seccion"]]) {
    if ($(id).value) parametros.set(clave, $(id).value);
  }
  const datos = await api(`/api/estudiantes?${parametros}`);
  est.pagina = datos.pagina;
  const cuerpo = $("#est-cuerpo");
  cuerpo.replaceChildren();
  if (!datos.items.length) cuerpo.append(el("tr", {}, el("td", { colspan: 10, class: "vacio", text: "No hay estudiantes para mostrar." })));
  for (const e of datos.items) {
    cuerpo.append(el("tr", {},
      el("td", { text: e.dni }),
      el("td", {}, el("button", { type: "button", class: "enlace", title: "Ver la ficha", text: e.apellidos, onclick: () => seguro(() => abrirFicha(e.dni)) })),
      el("td", { text: e.nombres }),
      el("td", { text: `${e.edad} años` }),
      e.nivel
        ? [el("td", {}, el("span", { class: `etiqueta-nivel nivel-${e.nivel.toLowerCase()}`, text: e.nivel })),
           el("td", { text: etiquetaGrado(e.grado) }), el("td", { text: e.seccion })]
        : el("td", { colspan: 3 }, el("span", { class: "insignia sin-matricula", text: "Sin matrícula activa" })),
      el("td", { text: e.apoderado }), el("td", { text: e.telefono }),
      el("td", { class: "solo-secretaria" }, el("div", { class: "acciones" },
        el("button", { type: "button", class: "btn secundario chico", text: "Editar", onclick: () => abrirFormEstudiante(e) }),
        el("button", { type: "button", class: "btn peligro chico", text: "Eliminar", onclick: () => eliminarEstudiante(e) }),
      ))));
  }
  pintarPaginacion($("#est-paginacion"), datos, (p) => { est.pagina = p; seguro(cargarEstudiantes); });
}

function actualizarEnlaceNomina() {
  const enlace = $("#est-nomina");
  const completo = est.nivel && $("#est-grado").value && $("#est-seccion").value;
  enlace.classList.toggle("desactivado", !completo);
  enlace.setAttribute("aria-disabled", completo ? "false" : "true");
  if (!completo) { enlace.setAttribute("href", "#"); return; }
  const parametros = new URLSearchParams({ nivel: est.nivel, grado: $("#est-grado").value,
    seccion: $("#est-seccion").value, anio: $("#est-anio").value });
  enlace.setAttribute("href", `/descargar/nomina?${parametros}`);
}

async function abrirFicha(dni) {
  const d = await api(`/api/estudiantes/${encodeURIComponent(dni)}/ficha`);
  const e = d.estudiante;
  const dato = (etiqueta, valor) => el("div", {}, el("dt", { text: etiqueta }), el("dd", { text: valor }));
  const datos = el("dl", { class: "ficha-datos" },
    dato("DNI", e.dni), dato("Fecha de nacimiento", `${e.fecha_nacimiento} (${e.edad} años)`),
    dato("Apellidos", e.apellidos), dato("Nombres", e.nombres), dato("Dirección", e.direccion),
    dato("Apoderado", e.apoderado), dato("Teléfono del apoderado", e.telefono));

  let historial;
  if (!d.matriculas.length) {
    historial = el("p", { class: "ayuda", text: "Este estudiante todavía no tiene matrículas." });
  } else {
    const filas = d.matriculas.map((m) => el("tr", {},
      el("td", { text: m.anio_academico }), el("td", { text: m.codigo_matricula }),
      el("td", {}, el("span", { class: `etiqueta-nivel nivel-${m.nivel.toLowerCase()}`, text: m.nivel })),
      el("td", { text: etiquetaGrado(m.grado) }), el("td", { text: m.seccion }),
      el("td", {}, el("span", { class: `insignia estado-${m.estado.toLowerCase()}`, text: m.estado })),
      el("td", {}, m.estado === "Activa" ? el("a", { class: "btn secundario chico", href: `/constancia/${encodeURIComponent(m.codigo_matricula)}`,
        target: "_blank", rel: "noopener", text: "Constancia" }) : null)));
    const encabezado = el("tr", {}, ...["Año", "Código", "Nivel", "Grado", "Sección", "Estado", ""].map((t) => el("th", { text: t })));
    historial = el("div", { class: "tabla-contenedor" }, el("table", {}, el("thead", {}, encabezado), el("tbody", {}, filas)));
  }
  $("#ficha-contenido").replaceChildren(datos, el("h3", { text: "Historial de matrículas" }), historial);
  $("#dlg-ficha").showModal();
}

function llenarGradosEstudiante() {
  llenarSelect($("#est-grado"), est.nivel ? estado.config.grados[est.nivel] : [], "Todos");
  $("#est-grado").disabled = !est.nivel;
}

function configurarFiltrosEstudiante() {
  $("#est-anio").value = estado.config.anio;
  for (const nivel of ["", ...estado.config.niveles]) {
    $("#est-niveles").append(el("button", {
      type: "button", class: nivel === "" ? "nivel-boton activa" : "nivel-boton", "data-nivel": nivel, text: nivel || "Todos",
      onclick: () => {
        est.nivel = nivel; est.pagina = 1;
        $$("#est-niveles .nivel-boton").forEach((b) => b.classList.toggle("activa", b.dataset.nivel === nivel));
        llenarGradosEstudiante();
        actualizarEnlaceNomina();
        seguro(cargarEstudiantes);
      },
    }));
  }
  llenarGradosEstudiante();
  llenarSelect($("#est-seccion"), estado.config.secciones, "Todas");
  for (const id of ["#est-anio", "#est-grado", "#est-seccion"]) {
    $(id).addEventListener("change", () => { est.pagina = 1; actualizarEnlaceNomina(); seguro(cargarEstudiantes); });
  }
  $("#est-nomina").addEventListener("click", (evento) => { if ($("#est-nomina").classList.contains("desactivado")) evento.preventDefault(); });
}

function abrirFormEstudiante(e = null) {
  const formulario = $("#form-estudiante");
  formulario.reset();
  mostrarErrorForm(formulario, "");
  est.dniEditando = e ? e.dni : null;
  $("#dlg-est-titulo").textContent = e ? "Modificar estudiante" : "Nuevo estudiante";
  formulario.dni.readOnly = Boolean(e);
  if (e) {
    formulario.dni.value = e.dni; formulario.nombres.value = e.nombres; formulario.apellidos.value = e.apellidos;
    formulario.fecha_nacimiento.value = aIso(e.fecha_nacimiento); formulario.direccion.value = e.direccion;
    formulario.apoderado.value = e.apoderado; formulario.telefono.value = e.telefono;
  }
  $("#dlg-estudiante").showModal();
}

async function guardarEstudiante(evento) {
  evento.preventDefault();
  const formulario = evento.target;
  const datos = Object.fromEntries(new FormData(formulario));
  datos.fecha_nacimiento = aDdmmaaaa(datos.fecha_nacimiento);
  try {
    if (est.dniEditando) await api(`/api/estudiantes/${encodeURIComponent(est.dniEditando)}`, { metodo: "PUT", cuerpo: datos });
    else await api("/api/estudiantes", { metodo: "POST", cuerpo: datos });
    $("#dlg-estudiante").close();
    aviso(est.dniEditando ? "Estudiante actualizado." : "Estudiante registrado.");
    await cargarEstudiantes();
  } catch (error) {
    mostrarErrorForm(formulario, error.message);
  }
}

async function eliminarEstudiante(e) {
  if (!(await confirmar(`¿Eliminar a ${e.apellidos}, ${e.nombres} (DNI ${e.dni})?`))) return;
  await seguro(async () => {
    await api(`/api/estudiantes/${encodeURIComponent(e.dni)}`, { metodo: "DELETE" });
    aviso("Estudiante eliminado.");
    await cargarEstudiantes();
  });
}

// ---------------------------------------------------------------- matrículas
const mat = { pagina: 1, editando: null };

async function cargarMatriculas() {
  const parametros = new URLSearchParams({ pagina: mat.pagina });
  for (const [clave, id] of [["anio", "#mat-anio"], ["nivel", "#mat-nivel"], ["grado", "#mat-grado"],
    ["seccion", "#mat-seccion"], ["estado", "#mat-estado"]]) {
    if ($(id).value) parametros.set(clave, $(id).value);
  }
  const datos = await api(`/api/matriculas?${parametros}`);
  mat.pagina = datos.pagina;
  const cuerpo = $("#mat-cuerpo");
  cuerpo.replaceChildren();
  if (!datos.items.length) cuerpo.append(el("tr", {}, el("td", { colspan: 9, class: "vacio", text: "No hay matrículas con esos filtros." })));
  for (const m of datos.items) {
    cuerpo.append(el("tr", {},
      el("td", { text: m.codigo_matricula }), el("td", { text: m.estudiante }), el("td", { text: m.apoderado }),
      el("td", {}, el("span", { class: `etiqueta-nivel nivel-${m.nivel.toLowerCase()}`, text: m.nivel })),
      el("td", { text: etiquetaGrado(m.grado) }), el("td", { text: m.seccion }), el("td", { text: m.anio_academico }),
      el("td", {}, el("span", { class: `insignia estado-${m.estado.toLowerCase()}`, text: m.estado })),
      el("td", { class: "solo-secretaria" }, el("div", { class: "acciones" },
        m.estado === "Activa" ? el("a", { class: "btn secundario chico", href: `/constancia/${encodeURIComponent(m.codigo_matricula)}`,
          target: "_blank", rel: "noopener", text: "Constancia" }) : null,
        el("button", { type: "button", class: "btn secundario chico", text: "Modificar", onclick: () => abrirEditarMatricula(m) }),
        el("button", { type: "button", class: "btn peligro chico", text: "Eliminar", onclick: () => eliminarMatricula(m) }),
      ))));
  }
  pintarPaginacion($("#mat-paginacion"), datos, (p) => { mat.pagina = p; seguro(cargarMatriculas); });
}

function configurarFiltrosMatricula() {
  $("#mat-anio").value = estado.config.anio;
  llenarSelect($("#mat-nivel"), estado.config.niveles, "Todos");
  enlazarNivelGrado($("#mat-nivel"), $("#mat-grado"), "Todos");
  llenarSelect($("#mat-seccion"), estado.config.secciones, "Todas");
  llenarSelect($("#mat-estado"), estado.config.estados, "Todos");
  for (const id of ["#mat-anio", "#mat-nivel", "#mat-grado", "#mat-seccion", "#mat-estado"]) {
    $(id).addEventListener("change", () => { mat.pagina = 1; seguro(cargarMatriculas); });
  }
}

function abrirFormMatricula() {
  const formulario = $("#form-matricula");
  formulario.reset();
  mostrarErrorForm(formulario, "");
  $("#mat-estudiante-info").textContent = "Escriba el DNI de un estudiante ya registrado.";
  llenarSelect(formulario.nivel, estado.config.niveles);
  formulario.nivel.dispatchEvent(new Event("change"));      // carga los grados del nivel elegido
  llenarSelect(formulario.seccion, estado.config.secciones);
  formulario.anio.value = estado.config.anio;
  $("#dlg-matricula").showModal();
}

async function previsualizarEstudiante(evento) {
  const dni = evento.target.value.trim();
  const info = $("#mat-estudiante-info");
  if (dni.length !== 8) { info.textContent = "Escriba el DNI de un estudiante ya registrado."; return; }
  try {
    const e = await api(`/api/estudiantes/${encodeURIComponent(dni)}`);
    info.textContent = `${e.apellidos}, ${e.nombres} (${e.edad} años)`;
  } catch (error) {
    info.textContent = error.message;
  }
}

async function guardarMatricula(evento) {
  evento.preventDefault();
  const formulario = evento.target;
  const datos = Object.fromEntries(new FormData(formulario));
  datos.anio = Number(datos.anio);
  try {
    const nueva = await api("/api/matriculas", { metodo: "POST", cuerpo: datos });
    $("#dlg-matricula").close();
    aviso(`Matrícula ${nueva.codigo_matricula} registrada. Vacantes restantes: ${nueva.vacantes_restantes}.`);
    await cargarMatriculas();
  } catch (error) {
    let texto = error.message;
    const cupo = error.datos && error.datos.secciones_con_cupo;
    if (cupo && cupo.length) texto += " Secciones con cupo: " + cupo.map((c) => `${c.seccion} (${c.vacantes})`).join(", ") + ".";
    mostrarErrorForm(formulario, texto);
  }
}

function abrirEditarMatricula(m) {
  mat.editando = m;
  const formulario = $("#form-editar-matricula");
  mostrarErrorForm(formulario, "");
  $("#edit-codigo").textContent = m.codigo_matricula;
  $("#edit-resumen").textContent = `${m.estudiante} - ${m.nivel} ${etiquetaGrado(m.grado)} ${m.seccion} (${m.anio_academico}), estado ${m.estado}`;
  llenarSelect(formulario.nivel, estado.config.niveles);
  formulario.nivel.value = m.nivel;
  formulario.nivel.dispatchEvent(new Event("change"));      // carga los grados de ese nivel
  formulario.grado.value = m.grado;
  llenarSelect(formulario.seccion, estado.config.secciones);
  formulario.seccion.value = m.seccion;
  llenarSelect(formulario.estado, estado.config.estados);
  formulario.estado.value = m.estado;
  $("#dlg-editar-matricula").showModal();
}

async function guardarEdicionMatricula(evento) {
  evento.preventDefault();
  const formulario = evento.target;
  const accion = evento.submitter && evento.submitter.dataset.accion;
  const cuerpo = accion === "estado"
    ? { accion, estado: formulario.estado.value }
    : { accion: "ubicacion", nivel: formulario.nivel.value, grado: formulario.grado.value, seccion: formulario.seccion.value };
  try {
    await api(`/api/matriculas/${encodeURIComponent(mat.editando.codigo_matricula)}`, { metodo: "PUT", cuerpo });
    $("#dlg-editar-matricula").close();
    aviso("Matrícula actualizada.");
    await cargarMatriculas();
  } catch (error) {
    let texto = error.message;
    const cupo = error.datos && error.datos.secciones_con_cupo;
    if (cupo && cupo.length) texto += " Secciones con cupo: " + cupo.map((c) => `${c.seccion} (${c.vacantes})`).join(", ") + ".";
    mostrarErrorForm(formulario, texto);
  }
}

async function eliminarMatricula(m) {
  if (!(await confirmar(`¿Eliminar la matrícula ${m.codigo_matricula} de ${m.estudiante}?`))) return;
  await seguro(async () => {
    await api(`/api/matriculas/${encodeURIComponent(m.codigo_matricula)}`, { metodo: "DELETE" });
    aviso("Matrícula eliminada.");
    await cargarMatriculas();
  });
}

// ---------------------------------------------------------------- reportes
const rep = { actual: "vacantes" };

function tabla(encabezados, filas) {
  return el("table", {},
    el("thead", {}, el("tr", {}, encabezados.map((t) => el("th", { text: t })))),
    el("tbody", {}, filas.map((fila) => el("tr", {}, fila.map((c) => (c instanceof Node ? c : el("td", { text: c })))))));
}

function claseCupo(libres, capacidad) {
  if (libres === 0) return "cupo-lleno";
  if (libres <= capacidad * 0.15) return "cupo-bajo";
  if (libres <= capacidad * 0.5) return "cupo-medio";
  return "cupo-alto";
}

function controlesReporte() {
  const contenedor = $("#rep-controles");
  contenedor.replaceChildren();
  const anio = el("input", { id: "rep-anio", type: "number", min: "2000", max: "2100", value: estado.config.anio });
  contenedor.append(el("label", {}, "Año", anio));
  if (rep.actual === "vacantes") {
    const nivel = el("select", { id: "rep-nivel" });
    llenarSelect(nivel, estado.config.niveles);
    nivel.addEventListener("change", () => seguro(cargarReporte));
    contenedor.append(el("label", {}, "Nivel", nivel));
  }
  if (rep.actual === "logica") {
    const modo = el("select", { id: "rep-modo" });
    modo.append(el("option", { value: "edad", text: "Por edad" }), el("option", { value: "dni", text: "Por DNI de un estudiante" }));
    const valor = el("input", { id: "rep-valor", maxlength: "8", inputmode: "numeric", placeholder: "Edad (años)" });
    modo.addEventListener("change", () => { valor.placeholder = modo.value === "edad" ? "Edad (años)" : "DNI (8 dígitos)"; valor.value = ""; });
    contenedor.append(el("label", {}, "Consultar", modo), el("label", {}, "Valor", valor));
    contenedor.append(el("button", { type: "button", class: "btn", text: "Consultar", onclick: () => seguro(cargarReporte) }));
  } else {
    anio.addEventListener("change", () => seguro(cargarReporte));
  }
}

async function cargarReporte() {
  const anio = $("#rep-anio").value;
  const salida = $("#rep-resultado");
  salida.replaceChildren();

  if (rep.actual === "vacantes") {
    const d = await api(`/api/reportes/vacantes?nivel=${encodeURIComponent($("#rep-nivel").value)}&anio=${encodeURIComponent(anio)}`);
    const secciones = d.grados[0].secciones.map((s) => `Sec ${s.seccion}`);
    const filas = d.grados.map((g) => [el("td", { text: etiquetaGrado(g.grado) }),
      ...g.secciones.map((s) => el("td", { class: `celda-centro ${claseCupo(s.libres, d.capacidad)}`,
        title: `${s.ocupadas} de ${d.capacidad} ocupadas`, text: `${s.libres} libres` }))]);
    salida.append(el("div", { class: "tarjeta" }, el("h3", { text: `Vacantes ${d.nivel} - ${d.anio} (capacidad ${d.capacidad} por sección)` }),
      el("div", { class: "tabla-contenedor" }, tabla(["Grado", ...secciones], filas))));
  }

  if (rep.actual === "resumen") {
    const d = await api(`/api/reportes/resumen?anio=${encodeURIComponent(anio)}`);
    salida.append(el("p", { text: `Matrículas ${d.anio}: ${d.total} en total, ${d.activas} activas.` }),
      el("div", { class: "rejilla" },
        el("div", { class: "tarjeta" }, el("h3", { text: "Por estado" }), tabla(["Estado", "Cantidad"], Object.entries(d.por_estado).sort())),
        el("div", { class: "tarjeta" }, el("h3", { text: "Activas por nivel y grado" }),
          tabla(["Nivel", "Grado", "Cantidad"], d.por_grado.map((x) => [x.nivel, etiquetaGrado(x.grado), x.cantidad]))),
        el("div", { class: "tarjeta" }, el("h3", { text: "Activas por sección" }),
          tabla(["Sección", "Cantidad"], Object.entries(d.por_seccion)))));
  }

  if (rep.actual === "estadisticas") {
    const d = await api(`/api/reportes/estadisticas?anio=${encodeURIComponent(anio)}`);
    for (const n of d.niveles) {
      const cabecera = ["Grado", ...estado.config.secciones.map((s) => `Sec ${s}`), "Total", "Libres", "Ocupación %"];
      const filas = n.filas.map((f) => [f.grado + "°", ...f.matriculados, f.total, f.libres, f.ocupacion]);
      salida.append(el("div", { class: "tarjeta" }, el("h3", { text: `${n.nivel} - ${d.anio} (cálculos con NumPy)` }),
        el("div", { class: "tabla-contenedor" }, tabla(cabecera, filas)),
        el("ul", { class: "datos-lista" },
          el("li", { text: `Total de matriculados: ${n.total_matriculados}. Vacantes libres: ${n.vacantes_libres}.` }),
          el("li", { text: `Ocupación general: ${n.ocupacion_general} %. Promedio por sección: ${n.promedio_por_seccion} estudiantes.` }),
          el("li", { text: `Sección con más alumnos: ${n.seccion_mayor.cantidad} (${n.seccion_mayor.grado}° ${n.seccion_mayor.seccion}). Con menos: ${n.seccion_menor.cantidad} (${n.seccion_menor.grado}° ${n.seccion_menor.seccion}).` }),
          el("li", { text: `Secciones llenas: ${n.secciones_llenas}.` }))));
    }
  }

  if (rep.actual === "logica") {
    const modo = $("#rep-modo").value;
    const valor = $("#rep-valor").value.trim();
    if (!valor) { salida.append(el("p", { class: "ayuda", text: "Escriba una edad o un DNI y pulse Consultar." })); return; }
    const d = await api(`/api/reportes/consulta-logica?${modo}=${encodeURIComponent(valor)}&anio=${encodeURIComponent(anio)}`);
    const quien = d.estudiante ? `${d.estudiante} (${d.edad} años al 31/03/${d.anio})` : `un estudiante de ${d.edad} años`;
    if (!d.respuestas.length) { salida.append(el("p", { text: `Ningún grado con vacantes cumple la edad mínima para ${quien}.` })); return; }
    salida.append(el("p", { text: `¿En qué secciones puede matricularse ${quien}?` }));
    const grupos = new Map();
    for (const r of d.respuestas) {
      const clave = `${r.nivel} ${etiquetaGrado(r.grado)}`;
      if (!grupos.has(clave)) grupos.set(clave, []);
      grupos.get(clave).push(`${r.seccion} (${r.vacantes} vacantes)`);
    }
    for (const [clave, secciones] of grupos) {
      salida.append(el("strong", { text: clave }), el("div", { class: "fichas" }, secciones.map((s) => el("span", { class: "ficha", text: s }))));
    }
    salida.append(el("p", { class: "ayuda", text: `Respuestas encontradas: ${d.respuestas.length}` }));
  }
}

function cambiarReporte(nombre) {
  rep.actual = nombre;
  $$(".subpestana").forEach((b) => b.classList.toggle("activa", b.dataset.reporte === nombre));
  controlesReporte();
  seguro(cargarReporte);
}

// ---------------------------------------------------------------- navegación e inicio
function mostrarVista(nombre) {
  $$(".pestana").forEach((b) => b.classList.toggle("activa", b.dataset.vista === nombre));
  $$(".vista").forEach((s) => { s.hidden = s.id !== `vista-${nombre}`; });
  if (nombre === "inicio") seguro(cargarPanel);
  if (nombre === "estudiantes") seguro(cargarEstudiantes);
  if (nombre === "matriculas") seguro(cargarMatriculas);
  if (nombre === "reportes") cambiarReporte(rep.actual);
}

async function cerrarSesion() {
  await seguro(async () => { await api("/api/logout", { metodo: "POST" }); window.location.href = "/login"; });
}

async function iniciar() {
  const sesion = await api("/api/sesion");
  Object.assign(estado, { csrf: sesion.csrf, rol: sesion.rol, usuario: sesion.usuario });
  document.body.classList.add(`rol-${sesion.rol}`);
  $("#usuario-info").replaceChildren(el("strong", { text: sesion.usuario }),
    el("span", { text: sesion.rol === "secretaria" ? "Secretaría" : "Dirección" }));
  estado.config = await api("/api/config");

  $$(".pestana").forEach((b) => b.addEventListener("click", () => mostrarVista(b.dataset.vista)));
  $$(".subpestana").forEach((b) => b.addEventListener("click", () => cambiarReporte(b.dataset.reporte)));
  $("#btn-salir").addEventListener("click", cerrarSesion);

  let temporizador = null;
  $("#est-buscar").addEventListener("input", (ev) => {
    clearTimeout(temporizador);
    temporizador = setTimeout(() => { est.q = ev.target.value.trim(); est.pagina = 1; seguro(cargarEstudiantes); }, 300);
  });
  $("#est-nuevo").addEventListener("click", () => abrirFormEstudiante());
  configurarFiltrosEstudiante();
  $("#form-estudiante").addEventListener("submit", guardarEstudiante);

  configurarFiltrosMatricula();
  $("#mat-nuevo").addEventListener("click", abrirFormMatricula);
  $("#form-matricula").addEventListener("submit", guardarMatricula);
  $("#form-matricula").dni.addEventListener("input", previsualizarEstudiante);
  // Los selectores de grado de los diálogos se enlazan UNA sola vez con su nivel
  enlazarNivelGrado($("#form-matricula").nivel, $("#form-matricula").grado);
  enlazarNivelGrado($("#form-editar-matricula").nivel, $("#form-editar-matricula").grado);
  $("#form-editar-matricula").addEventListener("submit", guardarEdicionMatricula);

  $$("[data-cerrar]").forEach((b) => b.addEventListener("click", () => b.closest("dialog").close()));
  mostrarVista("inicio");
}

document.addEventListener("DOMContentLoaded", () => seguro(iniciar));