// v54: arrastrar y soltar las tarjetas del Kanban entre columnas para cambiarlas de estado.
//
// Soltar una tarjeta hace exactamente lo mismo que su botón: envía el formulario del cambio (el servidor revisa que
// ese cambio esté permitido, el permiso y la delegación, y deja el historial y la auditoría) o, si el estado pide
// datos (por ejemplo, el motivo de un rechazo), abre el formulario de edición en el modal con ese estado ya elegido.
// Mientras se arrastra se iluminan solo las columnas a las que la tarjeta puede pasar. Los botones siguen en la
// tarjeta para usar el teclado y las pantallas táctiles, donde no se arrastra.
//
// Los eventos se escuchan en el documento: así sigue funcionando cuando la actualización en vivo redibuja el tablero.

let dragged = null;

const boardOf = (element) => element.closest("[data-canvas-board]");
const targetsOf = (card) => (card.dataset.targets || "").split(" ").filter(Boolean);
const columnsOf = (board) => board.querySelectorAll("[data-canvas-column]");

function clear(board) {
  if (!board) return;
  board.classList.remove("is-dragging");
  columnsOf(board).forEach((column) => column.classList.remove("is-drop-target", "is-drop-over", "is-drop-blocked"));
}

function finish() {
  if (!dragged) return;
  dragged.classList.remove("is-dragging");
  clear(boardOf(dragged));
  dragged = null;
}

function allowedColumn(event) {
  const column = event.target instanceof Element ? event.target.closest("[data-canvas-column]") : null;
  if (!column || !dragged || boardOf(column) !== boardOf(dragged)) return null;
  return column.classList.contains("is-drop-target") ? column : null;
}

document.addEventListener("dragstart", (event) => {
  const card = event.target instanceof Element ? event.target.closest("[data-canvas-card]") : null;
  const board = card && boardOf(card);
  if (!board) return;
  dragged = card;
  const allowed = targetsOf(card);
  card.classList.add("is-dragging");
  board.classList.add("is-dragging");
  columnsOf(board).forEach((column) => {
    column.classList.add(allowed.includes(column.dataset.canvasColumn) ? "is-drop-target" : "is-drop-blocked");
  });
  event.dataTransfer.effectAllowed = "move";
  event.dataTransfer.setData("text/plain", card.querySelector(".canvas-code")?.textContent.trim() || "");
});

document.addEventListener("dragover", (event) => {
  const column = allowedColumn(event);
  if (!column) return;
  event.preventDefault();
  event.dataTransfer.dropEffect = "move";
  column.classList.add("is-drop-over");
});

document.addEventListener("dragleave", (event) => {
  const column = event.target instanceof Element ? event.target.closest("[data-canvas-column]") : null;
  if (column && !column.contains(event.relatedTarget)) column.classList.remove("is-drop-over");
});

document.addEventListener("drop", (event) => {
  const column = allowedColumn(event);
  if (!column) return;
  event.preventDefault();
  const card = dragged;
  const value = column.dataset.canvasColumn;
  finish();
  const action = card.querySelector(`[data-move-to="${CSS.escape(value)}"]`);
  if (!action) return;
  if (action.tagName === "A") {
    action.click(); // abre el formulario de edición en el modal (crud-modal.js)
  } else {
    action.form.requestSubmit(action);
  }
});

document.addEventListener("dragend", finish);
