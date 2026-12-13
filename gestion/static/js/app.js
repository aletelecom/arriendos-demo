// Interacciones mínimas, sin dependencias.

// Planes: pago mensual o anual
document.querySelectorAll('input[name="pago"]').forEach((r) => r.addEventListener("change", () => {
  document.querySelectorAll("[data-pago]").forEach((e) => { e.hidden = e.dataset.pago !== r.value; });
}));

// Login: accesos rápidos de la demo
document.querySelectorAll("[data-usuario]").forEach((b) => b.addEventListener("click", () => {
  const f = document.getElementById("form-login");
  f.username.value = b.dataset.usuario;
  f.password.value = "demo1234";
  f.submit();
}));

// Formularios que piden confirmación
document.querySelectorAll("form[data-confirmar]").forEach((f) => f.addEventListener("submit", (e) => {
  if (!confirm(f.dataset.confirmar)) e.preventDefault();
}));

document.querySelectorAll("[data-autoenviar]").forEach((s) => s.addEventListener("change", () => s.form.submit()));

// Editor de plantillas: inserta variables y muestra la vista previa en vivo
const editor = document.getElementById("editor-plantilla");
if (editor) {
  const datos = JSON.parse(document.getElementById("datos-ejemplo").textContent);
  const asunto = document.getElementById("id_asunto");
  const cuerpo = document.getElementById("id_cuerpo");
  let activo = cuerpo;

  const pintar = (texto, destino) => {
    destino.textContent = "";
    texto.split(/(\{\{\s*\w+\s*\}\})/).forEach((parte) => {
      const m = parte.match(/^\{\{\s*(\w+)\s*\}\}$/);
      if (!m) return destino.append(parte);
      const marca = document.createElement("mark");
      const existe = Object.hasOwn(datos, m[1]);
      marca.textContent = existe ? datos[m[1]] : parte;
      if (!existe) marca.className = "desconocida";
      destino.append(marca);
    });
  };
  const actualizar = () => {
    pintar(asunto.value || "Sin asunto", document.getElementById("previa-asunto"));
    pintar(cuerpo.value, document.getElementById("previa-cuerpo"));
  };
  [asunto, cuerpo].forEach((c) => {
    c.setSelectionRange(c.value.length, c.value.length);
    c.addEventListener("focus", () => { activo = c; });
    c.addEventListener("input", actualizar);
  });
  editor.querySelectorAll("[data-variable]").forEach((b) => b.addEventListener("click", () => {
    activo.setRangeText(`{{${b.dataset.variable}}}`, activo.selectionStart, activo.selectionEnd, "end");
    activo.focus();
    actualizar();
  }));
  actualizar();
}
