// =====================================================================
// order.js – Logik der Bestellseite (neue_bestellung.html)
//
// Diese Datei wird von der Route order_script() ausgeliefert
// und in neue_bestellung.html eingebunden:  <script src="/order.js"></script>
//
// Aufgaben:
//   1. Produktsuche -> fragt /api/products
//   2. Auswahl merken -> Map im Browser, nichts wird gespeichert
//   3. Mengen und Summen berechnen (brutto, MwSt. herausgerechnet)
//   4. Absenden -> POST an /api/orders, dann erst wird gespeichert
// =====================================================================


// ---------------------------------------------------------------------
// 1. HTML-Elemente einmal suchen und merken
// ---------------------------------------------------------------------
// querySelector("#id") sucht das Element mit id="id".
// Einmal suchen reicht – danach ist es in der Variablen gespeichert.
const orderForm = document.querySelector("#order-form");
const submitButton = orderForm.querySelector('button[type="submit"]');
const searchInput = document.querySelector("#produktsuche");
const searchResults = document.querySelector("#suchergebnisse");
const orderItems = document.querySelector("#bestellpositionen");
const totalElement = document.querySelector("#gesamtbetrag");
const taxElement = document.querySelector("#mwst-betrag");
const saveHint = document.querySelector("#speicherhinweis");


// ---------------------------------------------------------------------
// 2. Zustand: welche Produkte sind ausgewählt?
// ---------------------------------------------------------------------
// Map = Schlüssel-Wert-Speicher. Schlüssel ist die Produkt-ID,
// Wert ist das Produktobjekt plus der aktuellen Menge.
// Beispiel: 5 -> { id: 5, name: "Ente", price_cents: 4000, quantity: 2 }
//
// Wichtig: Das lebt nur im Browser. Erst beim Absenden wird gespeichert.
const selectedProducts = new Map();


// ---------------------------------------------------------------------
// 3. Kleine Hilfsfunktionen
// ---------------------------------------------------------------------

function formatCents(cents) {
  // 4000 -> "40,00"
  // toFixed(2) macht zwei Nachkommastellen, replace tauscht Punkt gegen Komma.
  return (cents / 100).toFixed(2).replace(".", ",");
}

function parseQuantity(raw) {
  // Liest den Inhalt eines Eingabefelds als ganze Zahl.
  // Leer, Text oder negativ -> 0. Wird gebraucht, damit beim Tippen
  // keine Fehler entstehen, wenn das Feld kurz leer ist.
  const n = Number(raw);
  if (!Number.isFinite(n) || n < 0) {
    return 0;
  }
  return Math.floor(n);
}

function calculateTax(product) {
  // MwSt. aus einem BRUTTO-Preis herausrechnen.
  // Formel: Steuer = brutto × satz / (100 + satz)
  //
  // Beispiel: 100,00 € brutto bei 19 %
  //   10000 × 19 / 119 = 1596 Cent = 15,96 € Steuer
  //
  // product.tax_rate kommt aus /api/products. Fehlt das Feld,
  // ergibt die Rechnung NaN – deshalb liefert die API es immer mit.
  const gross = product.price_cents * product.quantity;
  return Math.round((gross * product.tax_rate) / (100 + product.tax_rate));
}

function updateSummary() {
  // Aktualisiert NUR Gesamtbetrag und MwSt.
  //
  // Bewusst wird hier NICHT showOrderItems() aufgerufen: das würde die
  // ganze Liste neu bauen, das Eingabefeld ersetzen und den Cursor
  // verlieren. Deshalb berechnet diese Funktion nur die Zahlen.
  let totalCents = 0;
  let totalTaxCents = 0;

  for (const product of selectedProducts.values()) {
    // quantity kann während des Tippens kurz 0 sein – dann zählt
    // die Position in diesem Moment nichts.
    totalCents += product.price_cents * product.quantity;
    totalTaxCents += calculateTax(product);
  }

  // totalCents ist bereits brutto – die Steuer wird nur angezeigt,
  // nicht noch einmal addiert.
  totalElement.textContent = `Gesamtbetrag: ${formatCents(totalCents)} €`;
  taxElement.textContent = `MwSt.: ${formatCents(totalTaxCents)} €`;
}

function addBundleParts(bundle) {
  // Bestandteile als eigene Zeilen anlegen. Schlüssel "b<büfett>:<produkt>"
  // (Text), damit ein Produkt gleichzeitig als Bestandteil UND einzeln
  // bestellt werden kann, ohne sich zu überschreiben.
  for (const part of bundle.components) {
    selectedProducts.set(`b${bundle.id}:${part.id}`, {
      id: part.id,
      name: part.name,
      unit: part.unit,
      price_cents: 0,      // im Büfettpreis enthalten
      tax_rate: 0,
      quantity: part.quantity,
      per_person: part.per_person,
      bundle_id: bundle.id,
    });
  }
}

function removeBundleParts(bundleId) {
  for (const key of [...selectedProducts.keys()]) {
    if (typeof key === "string" && key.startsWith(`b${bundleId}:`)) {
      selectedProducts.delete(key);
    }
  }
}

function scaleBundleParts(bundle) {
  // Personenzahl hat sich geändert: jeden Bestandteil um die Differenz
  // verschieben. Manuelle Abweichungen bleiben dadurch erhalten.
  const alt = bundle.committed ?? bundle.bundle_persons ?? bundle.quantity;
  const diff = bundle.quantity - alt;

  for (const [key, part] of selectedProducts) {
    if (typeof key === "string" && key.startsWith(`b${bundle.id}:`)) {
      const neu = part.quantity + diff * (part.per_person || 1);
      // Ungültige Rechnung (NaN): Menge unverändert lassen.
      // Runden, weil per_person z. B. 1,5 sein kann.
      part.quantity = Number.isFinite(neu) ? Math.max(1, Math.round(neu)) : part.quantity;
    }
  }
  bundle.committed = bundle.quantity;
}


// ---------------------------------------------------------------------
// 4. Produktsuche
// ---------------------------------------------------------------------

let productRequestId = 0;
let productSearchTimer = null;

// "input" feuert bei jedem Tastendruck im Suchfeld.
searchInput.addEventListener("input", () => {
  const searchTerm = searchInput.value.trim();
  const requestId = ++productRequestId;
  clearTimeout(productSearchTimer);

  // Leeres Feld: alte Treffer löschen und fertig.
  if (!searchTerm) {
    searchResults.replaceChildren();
    return;
  }

  productSearchTimer = setTimeout(async () => {
    try {
      // encodeURIComponent macht Sonderzeichen URL-sicher (z. B. "&" oder "ü").
      const response = await fetch(
        `/api/products?query=${encodeURIComponent(searchTerm)}`
      );

      if (requestId !== productRequestId) {
        return;
      }

      if (!response.ok) {
        searchResults.textContent = "Suche fehlgeschlagen.";
        return;
      }

      const products = await response.json();
      if (requestId !== productRequestId) {
        return;
      }
      showSearchResults(products);
    } catch {
      if (requestId === productRequestId) {
        searchResults.textContent = "Suche fehlgeschlagen (keine Verbindung).";
      }
    }
  }, 150);
});

function showSearchResults(products) {
  // Baut die Trefferliste mit je einer Checkbox pro Produkt.
  searchResults.replaceChildren();

  if (products.length === 0) {
    searchResults.textContent = "Keine passenden Produkte gefunden.";
    return;
  }

  for (const product of products) {
    const label = document.createElement("label");
    label.className = "produkt-treffer";

    const checkbox = document.createElement("input");
    checkbox.type = "checkbox";
    checkbox.dataset.productId = product.id;

    // War das Produkt schon ausgewählt? Dann Häkchen wieder setzen.
    checkbox.checked = selectedProducts.has(product.id);

    checkbox.addEventListener("change", () => {
      if (checkbox.checked) {
        // Sammelprodukt: Menge = Personenzahl, sonst 1.
        // committed = zuletzt übernommene Personenzahl (für das Mitskalieren).
        selectedProducts.set(product.id, {
          ...product,
          quantity: product.bundle_persons || 1,
          committed: product.bundle_persons || 1,
        });
        if (product.components) {
          addBundleParts(product);
        }
      } else {
        selectedProducts.delete(product.id);
        removeBundleParts(product.id);
      }
      showOrderItems();
    });

    label.append(
      checkbox,
      ` ${product.name} – ${formatCents(product.price_cents)} € pro ${product.unit}`
    );
    searchResults.append(label);
  }
}


// ---------------------------------------------------------------------
// 5. Bestellliste aufbauen
// ---------------------------------------------------------------------

function showOrderItems() {
  // Baut die Liste "Bestellte Produkte" komplett neu aus selectedProducts.
  // WICHTIG: Beim Tippen in ein Mengenfeld darf diese Funktion NICHT
  // laufen, sonst springt der Cursor raus. Dafür gibt es updateSummary().
  orderItems.replaceChildren();

  // Nach einer neuen Suche sind die Checkboxen neu – Häkchen nachziehen.
  document.querySelectorAll("[data-product-id]").forEach((checkbox) => {
    checkbox.checked = selectedProducts.has(Number(checkbox.dataset.productId));
  });

  if (selectedProducts.size === 0) {
    orderItems.textContent = "Noch kein Produkt ausgewählt.";
    updateSummary();
    return;
  }

  for (const [key, product] of selectedProducts) {
    const row = document.createElement("div");
    row.className = "bestellposition";

    // Name und Einzelpreis (Bestandteile: nur der Hinweis).
    const name = document.createElement("span");
    name.textContent = product.bundle_id
      ? `↳ ${product.name} (im Büfett enthalten)`
      : `${product.name} (${formatCents(product.price_cents)} €)`;

    // Mengenfeld.
    const quantity = document.createElement("input");
    quantity.type = "number";
    quantity.min = "1";
    quantity.value = product.quantity;

    // Beim Klick ins Feld wird der Inhalt markiert.
    quantity.addEventListener("focus", () => {
      setTimeout(() => quantity.select(), 0);
    });

    // Während des Tippens: nur rechnen, Feld nicht anfassen.
    quantity.addEventListener("input", () => {
      product.quantity = parseQuantity(quantity.value);
      updateSummary();
    });

    // Feld verlassen oder Enter: jetzt auf gültig ≥ 1 bringen.
    quantity.addEventListener("change", () => {
      product.quantity = Math.max(1, parseQuantity(quantity.value));

      if (product.components) {
        // Büfett: Bestandteile anpassen und die Liste neu zeichnen,
        // damit die geänderten Mengenfelder sichtbar werden.
        scaleBundleParts(product);
        showOrderItems();
        return;
      }

      quantity.value = product.quantity;
      updateSummary();
    });

    // Entfernen-Knopf.
    const removeButton = document.createElement("button");
    removeButton.type = "button";  // löst kein Formular-Absenden aus
    removeButton.textContent = "Entfernen";
    removeButton.addEventListener("click", () => {
      selectedProducts.delete(key);
      if (!product.bundle_id) {
        removeBundleParts(product.id);   // Büfett weg -> Bestandteile mit weg
      }
      showOrderItems();
    });

    row.append(name, quantity, removeButton);
    orderItems.append(row);
  }

  updateSummary();
}


// ---------------------------------------------------------------------
// 6. Absenden
// ---------------------------------------------------------------------

let isSubmitting = false;

orderForm.addEventListener("submit", async (event) => {
  // Verhindert das normale Absenden (Seite neu laden).
  event.preventDefault();

  if (isSubmitting) {
    return;
  }

  isSubmitting = true;
  if (submitButton) {
    submitButton.disabled = true;
  }
  saveHint.textContent = "";

  const selectedFulfillment = document.querySelector('input[name="art"]:checked');

  const orderData = {
    customer_name: document.querySelector("#kundenname").value.trim(),
    delivery_address: document.querySelector("#adresse").value.trim(),
    customer_phone: document.querySelector("#telefon").value.trim(),
    order_date: document.querySelector("#datum").value,
    order_time: document.querySelector("#uhrzeit").value,
    order_time_end: document.querySelector("#uhrzeit-bis").value,
    fulfillment_type: selectedFulfillment ? selectedFulfillment.value : "",
    notes: document.querySelector("#notizen").value.trim(),

    // Nur ID, Menge und Büfett-Zuordnung senden. Den Preis liest Python
    // selbst aus der Datenbank.
    // Math.max(1, ...): hat jemand "0" getippt und direkt auf Speichern
    // geklickt, steht in product.quantity noch 0. Python würde das ablehnen.
    items: [...selectedProducts.values()].map((product) => ({
      product_id: product.id,
      quantity: Math.max(1, product.quantity),
      bundle_id: product.bundle_id || null,
    })),
  };

  try {
    const response = await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(orderData),
    });

    let result = {};
    try {
      result = await response.json();
    } catch {
      result = {};
    }

    // Alles außerhalb 200–299 ist ein Fehler.
    if (!response.ok) {
      saveHint.textContent = result.error || "Speichern fehlgeschlagen.";
      return;
    }

    // Erfolg: Hinweis mit Direkt-Links anzeigen und Formular zurücksetzen.
    const savedDate = orderData.order_date;
    const savedId = result.order_id;

    saveHint.replaceChildren(
      document.createTextNode(`Bestellung Nr. ${savedId} wurde gespeichert. `)
    );

    const pdfLink = document.createElement("a");
    pdfLink.href = `/bestellungen/${savedId}/pdf`;
    pdfLink.target = "_blank";
    pdfLink.rel = "noopener";
    pdfLink.textContent = "📄 PDF öffnen";

    const viewLink = document.createElement("a");
    viewLink.href = `/bestellungen?modus=tag&date=${encodeURIComponent(savedDate)}`;
    viewLink.textContent = "Zur Bestellung";

    saveHint.append(
      pdfLink,
      document.createTextNode(" · "),
      viewLink
    );

    orderForm.reset();
    updateAddressRequired();
    selectedProducts.clear();
    searchResults.replaceChildren();
    showOrderItems();   // setzt die Summen wieder auf 0,00 €
  } catch {
    saveHint.textContent = "Verbindung zum Server fehlgeschlagen.";
  } finally {
    isSubmitting = false;
    if (submitButton) {
      submitButton.disabled = false;
    }
  }
});

// ---------------------------------------------------------------------
// 7. Kundenvorschläge
// ---------------------------------------------------------------------
// Beim Tippen im Feld "Kundenname" werden passende Kunden aus
// /api/customers geholt. Ein Klick auf einen Vorschlag füllt Name,
// Adresse und Telefon aus.

const customerInput = document.querySelector("#kundenname");
const customerResults = document.querySelector("#kundenvorschlaege");

// Zählt die Anfragen hoch. Antworten, die zu spät kommen (weil schon
// weitergetippt wurde), werden verworfen, sonst erscheinen alte Treffer.
let customerRequestId = 0;
let customerSearchTimer = null;

customerInput.addEventListener("input", () => {
  const searchTerm = customerInput.value.trim();
  const requestId = ++customerRequestId;
  clearTimeout(customerSearchTimer);

  if (!searchTerm) {
    customerResults.replaceChildren();
    return;
  }

  customerSearchTimer = setTimeout(async () => {
    try {
      const response = await fetch(
        `/api/customers?query=${encodeURIComponent(searchTerm)}`
      );
      if (!response.ok || requestId !== customerRequestId) {
        return;
      }

      const customers = await response.json();
      if (requestId !== customerRequestId) {
        return;   // inzwischen wurde weitergetippt
      }
      showCustomerSuggestions(customers);
    } catch {
      // Bei Verbindungsfehler Vorschläge einfach nicht anzeigen.
    }
  }, 150);
});

// Escape schließt die Vorschlagsliste.
customerInput.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    clearTimeout(customerSearchTimer);
    customerRequestId++;
    customerResults.replaceChildren();
  }
});

function showCustomerSuggestions(customers) {
  // Baut pro Kunde einen Knopf: "Name · Adresse · Telefon".
  customerResults.replaceChildren();

  for (const customer of customers) {
    const button = document.createElement("button");
    button.type = "button";   // löst kein Formular-Absenden aus
    button.className = "kunden-treffer";
    button.textContent = [customer.name, customer.address, customer.phone]
      .filter(Boolean)
      .join(" · ");
    button.addEventListener("click", () => fillCustomer(customer));
    customerResults.append(button);
  }
}

function fillCustomer(customer) {
  // Die Felder füllen und die Liste schließen. Die Notiz des Kunden
  // wird ins Notizfeld der Bestellung kopiert und kann dort noch
  // angepasst werden.
  document.querySelector("#kundenname").value = customer.name;
  document.querySelector("#adresse").value = customer.address;
  document.querySelector("#telefon").value = customer.phone;
  document.querySelector("#notizen").value = customer.notes || "";

  customerRequestId++;   // noch laufende Anfragen verwerfen
  customerResults.replaceChildren();
}

// ---------------------------------------------------------------------
// 8. Lieferadresse ist nur bei Lieferung Pflicht
// ---------------------------------------------------------------------
const addressInput = document.querySelector("#adresse");

function updateAddressRequired() {
  const selected = document.querySelector('input[name="art"]:checked');
  addressInput.required = selected !== null && selected.value === "lieferung";
}

document.querySelectorAll('input[name="art"]').forEach((radio) => {
  radio.addEventListener("change", updateAddressRequired);
});

updateAddressRequired();