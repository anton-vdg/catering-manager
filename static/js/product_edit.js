// =====================================================================
// product_edit.js – Produktsuche für Büfett-Bestandteile
//
// Eingebunden in product_edit.html:
//   <script src="/product_edit.js"></script>
//
// Aufgabe: Einzelprodukte über /api/products suchen und per "+"-Knopf
// mehrere Bestandteile sammeln, bevor das Formular einmal gespeichert wird.
//
// Jedes neue Mengenfeld bekommt den Namen "neu_teil_<produkt_id>".
// In scripts/routes/products.py liest produkt_bearbeiten() alle diese
// Felder aus und speichert sie in einem Rutsch.
// =====================================================================

const picker = document.querySelector("#bestandteil-picker");
const searchInput = document.querySelector("#bestandteil-suche");
const searchResults = document.querySelector("#bestandteil-suchergebnisse");
const neueBestandteile = document.querySelector("#neue-bestandteile");
const placeholder = document.querySelector("#keine-neuen-bestandteile");

if (picker && searchInput && searchResults && neueBestandteile) {
  const currentProductId = Number(picker.dataset.productId);

  // Bereits gespeicherte Bestandteile dieses Büfetts.
  const existingIds = new Set(
    [...document.querySelectorAll("[data-existing-component-id]")].map((el) =>
      Number(el.dataset.existingComponentId)
    )
  );

  // Neu ausgewählte Bestandteile (noch nicht gespeichert).
  const addedIds = new Set();

  // Falls nach einem Formularfehler bereits gewählte neue Bestandteile
  // erneut gerendert wurden, diese direkt wieder einbinden.
  neueBestandteile.querySelectorAll("[data-component-id]").forEach((row) => {
    const id = Number(row.dataset.componentId);
    if (Number.isFinite(id)) {
      addedIds.add(id);
    }

    const quantity = row.querySelector('input[type="number"]');
    if (quantity) {
      quantity.addEventListener("focus", () => {
        setTimeout(() => quantity.select(), 0);
      });
    }

    const removeButton = row.querySelector("[data-remove-component]");
    if (removeButton) {
      removeButton.addEventListener("click", () => removeComponent(id));
    }
  });

  // -------------------------------------------------------------------
  // Suchen
  // -------------------------------------------------------------------
  let searchRequestId = 0;
  let searchTimer = null;

  searchInput.addEventListener("input", () => {
    const term = searchInput.value.trim();
    const requestId = ++searchRequestId;
    clearTimeout(searchTimer);

    if (!term) {
      searchResults.replaceChildren();
      return;
    }

    searchTimer = setTimeout(async () => {
      try {
        const response = await fetch(
          `/api/products?query=${encodeURIComponent(term)}`
        );

        if (requestId !== searchRequestId) {
          return;
        }

        if (!response.ok) {
          searchResults.textContent = "Suche fehlgeschlagen.";
          return;
        }

        const products = await response.json();
        if (requestId !== searchRequestId) {
          return;
        }

        // Das Büfett selbst und andere Büfetts dürfen keine Bestandteile sein.
        const kandidaten = products.filter(
          (product) =>
            product.id !== currentProductId &&
            product.bundle_persons === null
        );

        showResults(kandidaten);
      } catch {
        if (requestId === searchRequestId) {
          searchResults.textContent = "Suche fehlgeschlagen (keine Verbindung).";
        }
      }
    }, 150);
  });

  // Enter im Suchfeld darf nicht versehentlich das ganze Formular speichern.
  // Escape schließt die Trefferliste.
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
    } else if (event.key === "Escape") {
      clearTimeout(searchTimer);
      searchRequestId++;
      searchResults.replaceChildren();
    }
  });

  function showResults(products) {
    searchResults.replaceChildren();

    if (products.length === 0) {
      searchResults.textContent = "Keine passenden Einzelprodukte gefunden.";
      return;
    }

    for (const product of products) {
      const row = document.createElement("div");
      row.className = "bestandteil-treffer";

      const label = document.createElement("span");
      label.textContent = `${product.name} (${product.unit})`;

      const addButton = document.createElement("button");
      addButton.type = "button";
      addButton.dataset.addComponentId = String(product.id);
      addButton.dataset.productName = product.name;
      addButton.addEventListener("click", () => addComponent(product));

      row.append(label, addButton);
      searchResults.append(row);
    }

    syncAddButtons();
  }

  // -------------------------------------------------------------------
  // Bestandteil hinzufügen / entfernen
  // -------------------------------------------------------------------
  function addComponent(product) {
    if (existingIds.has(product.id) || addedIds.has(product.id)) {
      return;
    }

    const row = document.createElement("div");
    row.className = "bestellposition";
    row.dataset.componentId = String(product.id);

    const name = document.createElement("span");
    name.textContent = `${product.name} (${product.unit})`;

    const quantity = document.createElement("input");
    quantity.type = "number";
    quantity.min = "1";
    quantity.value = "1";
    quantity.name = `neu_teil_${product.id}`;
    quantity.required = true;
    quantity.setAttribute("aria-label", `Menge für ${product.name}`);

    quantity.addEventListener("focus", () => {
      setTimeout(() => quantity.select(), 0);
    });

    const removeButton = document.createElement("button");
    removeButton.type = "button";
    removeButton.textContent = "Entfernen";
    removeButton.addEventListener("click", () => removeComponent(product.id));

    row.append(name, quantity, removeButton);
    neueBestandteile.append(row);

    addedIds.add(product.id);
    syncAddButtons();
    updatePlaceholder();
  }

  function removeComponent(componentId) {
    const row = neueBestandteile.querySelector(
      `[data-component-id="${componentId}"]`
    );
    if (row) {
      row.remove();
    }

    addedIds.delete(componentId);
    syncAddButtons();
    updatePlaceholder();
  }

  function syncAddButtons() {
    searchResults
      .querySelectorAll("[data-add-component-id]")
      .forEach((button) => {
        const id = Number(button.dataset.addComponentId);
        const name = button.dataset.productName || "Bestandteil";

        if (existingIds.has(id)) {
          button.disabled = true;
          button.className = "button button-secondary bestandteil-status-button";
          button.textContent = "Bereits enthalten";
          button.title = `${name} ist bereits im Büfett enthalten`;
          button.setAttribute("aria-label", `${name} ist bereits im Büfett enthalten`);
        } else if (addedIds.has(id)) {
          button.disabled = true;
          button.className = "button button-secondary bestandteil-status-button";
          button.textContent = "✓ Hinzugefügt";
          button.title = `${name} wurde ausgewählt`;
          button.setAttribute("aria-label", `${name} wurde ausgewählt`);
        } else {
          button.disabled = false;
          button.className = "icon-button bestandteil-add-button";
          button.textContent = "+";
          button.title = `${name} als Bestandteil hinzufügen`;
          button.setAttribute("aria-label", `${name} hinzufügen`);
        }
      });
  }

  function updatePlaceholder() {
    if (placeholder) {
      placeholder.hidden = addedIds.size > 0;
    }
  }

  updatePlaceholder();
}
