"use strict";
// Inicio de sesión: envía usuario y contraseña al servidor (el token CSRF viene de la página).
const formulario = document.getElementById("form-login");
const mensaje = document.getElementById("mensaje");
const csrf = document.querySelector('meta[name="csrf-token"]').content;

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  mensaje.hidden = true;
  const boton = document.getElementById("btn-entrar");
  boton.disabled = true;
  try {
    const respuesta = await fetch("/api/login", {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({ usuario: formulario.usuario.value, clave: formulario.clave.value }),
    });
    const datos = await respuesta.json().catch(() => ({}));
    if (respuesta.ok) {
      window.location.href = "/";
      return;
    }
    mensaje.textContent = datos.error || "No se pudo iniciar sesión.";
    mensaje.hidden = false;
    formulario.clave.value = "";
    formulario.clave.focus();
  } catch (error) {
    mensaje.textContent = "No hay conexión con el servidor.";
    mensaje.hidden = false;
  } finally {
    boton.disabled = false;
  }
});
