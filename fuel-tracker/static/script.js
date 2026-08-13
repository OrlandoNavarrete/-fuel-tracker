// Estado
let unidades = [];

const $ = (sel) => document.querySelector(sel);

const buscarInput = $("#unidad-buscar");
const idHidden = $("#unidad-id");
const lista = $("#combo-list");
const confirmada = $("#unidad-confirmada");
const fecha = $("#fecha");

// Fecha de hoy por default
fecha.value = new Date().toISOString().slice(0, 10);

// Carga catálogo de unidades vigentes (el backend ya filtra ESTATUS = ACTIVA)
fetch("/api/unidades")
  .then((r) => r.json())
  .then((data) => { unidades = data; });

function renderLista(items) {
  lista.innerHTML = "";
  if (items.length === 0) {
    lista.hidden = true;
    return;
  }
  items.slice(0, 30).forEach((u) => {
    const li = document.createElement("li");
    li.innerHTML = `<span class="placa">${u.no_economico}</span><span class="meta">${u.placas} · ${u.cedis || ""}</span>`;
    li.addEventListener("click", () => seleccionarUnidad(u));
    lista.appendChild(li);
  });
  lista.hidden = false;
}

function seleccionarUnidad(u) {
  idHidden.value = u.no_economico;
  buscarInput.value = u.no_economico;
  confirmada.textContent = `Unidad confirmada: ${u.placas} · ${u.tipo_unidad || ""}`;
  confirmada.classList.remove("is-error");
  lista.hidden = true;
}

buscarInput.addEventListener("input", () => {
  const q = buscarInput.value.trim().toLowerCase();
  idHidden.value = "";
  confirmada.textContent = "";
  if (q.length === 0) {
    lista.hidden = true;
    return;
  }
  const filtradas = unidades.filter((u) =>
    u.no_economico.toLowerCase().startsWith(q)
  );
  // Si no hay coincidencias empezando igual, busca en cualquier parte (placas incluida)
  const resultado = filtradas.length
    ? filtradas
    : unidades.filter(
        (u) =>
          u.no_economico.toLowerCase().includes(q) ||
          u.placas.toLowerCase().includes(q)
      );
  renderLista(resultado);
});

document.addEventListener("click", (e) => {
  if (!$("#combo-unidad").contains(e.target)) lista.hidden = true;
});

// Envío del formulario
const form = $("#form-carga");
const msg = $("#form-msg");
const resultPanel = $("#result-panel");
const gauge = $("#gauge");
const gaugeValue = $("#gauge-value");
const resultText = $("#result-text");

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  msg.textContent = "";
  msg.className = "msg";

  if (!idHidden.value) {
    confirmada.textContent = "Elige un No. Económico vigente de la lista.";
    confirmada.classList.add("is-error");
    buscarInput.focus();
    return;
  }

  const tanqueRadio = form.querySelector('input[name="tanque_lleno"]:checked');
  if (!tanqueRadio) {
    msg.textContent = "Indica si el tanque quedó lleno (Sí/No).";
    msg.classList.add("is-error");
    return;
  }

  const payload = {
    operador: $("#operador").value,
    unidad_id: idHidden.value,
    fecha: fecha.value,
    km_actual: $("#km_actual").value,
    litros: $("#litros").value,
    importe: $("#importe").value,
    tanque_lleno: tanqueRadio.value === "si",
    folio_ticket: $("#folio_ticket").value,
  };

  const btn = form.querySelector(".btn-submit");
  btn.disabled = true;
  btn.textContent = "Guardando...";

  try {
    const res = await fetch("/api/cargas", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await res.json();

    if (!data.ok) {
      msg.textContent = data.error || "No se pudo guardar el registro.";
      msg.classList.add("is-error");
      return;
    }

    mostrarResultado(data);
    form.hidden = true;
  } catch (err) {
    msg.textContent = "Error de conexión. Intenta de nuevo.";
    msg.classList.add("is-error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Registrar carga";
  }
});

function mostrarResultado(data) {
  resultPanel.hidden = false;
  if (data.rendimiento_kml) {
    gaugeValue.textContent = data.rendimiento_kml;
    const pct = Math.min(data.rendimiento_kml / 20, 1) * 360; // referencia visual 0-20 km/l
    gauge.style.setProperty("--pct", `${pct}deg`);
  } else {
    gaugeValue.textContent = "—";
    gauge.style.setProperty("--pct", `0deg`);
  }
  resultText.textContent = data.mensaje + (data.estatus_captura === "PRIMERA CARGA"
    ? " Es la primera carga registrada de esta unidad, el rendimiento se calculará en la próxima."
    : data.estatus_captura === "REVISAR KM"
    ? " El kilometraje capturado es menor o igual al anterior, revísalo."
    : "");
  resultPanel.scrollIntoView({ behavior: "smooth", block: "start" });
}

$("#btn-otra").addEventListener("click", () => {
  form.reset();
  form.hidden = false;
  resultPanel.hidden = true;
  idHidden.value = "";
  confirmada.textContent = "";
  fecha.value = new Date().toISOString().slice(0, 10);
  window.scrollTo({ top: 0, behavior: "smooth" });
});
