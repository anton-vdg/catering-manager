// =====================================================================
// address_autocomplete.js – Adressvorschläge über OpenStreetMap / Photon
//
// Aktiviert sich automatisch für jedes Eingabefeld mit dem Attribut
// data-address-autocomplete. Benötigt keinen API-Key und fällt bei
// fehlender Internetverbindung still auf normale Texteingabe zurück.
// =====================================================================

(() => {
  const PHOTON_URL = "https://photon.komoot.io/api/";
  // Grobe Bounding-Box für Deutschland (lon_min,lat_min,lon_max,lat_max)
  const DE_BBOX = "5.86,47.27,15.04,55.06";

  function parsePhotonFeature(feature) {
    const p = feature && feature.properties ? feature.properties : {};
    const streetLine = [p.street, p.housenumber].filter(Boolean).join(" ").trim();
    const placeName = (p.name || "").trim();
    const cityName = p.city || p.town || p.village || p.locality || "";
    const cityLine = [p.postcode, cityName].filter(Boolean).join(" ").trim();

    let primary = streetLine;
    if (
      placeName &&
      placeName !== streetLine &&
      placeName !== (p.street || "") &&
      placeName !== cityName
    ) {
      primary = streetLine ? `${placeName}, ${streetLine}` : placeName;
    }

    if (!primary && !cityLine) {
      return null;
    }

    const full = [primary, cityLine].filter(Boolean).join(", ");
    return {
      full,
      primary: primary || cityLine,
      secondary: primary ? cityLine : "",
      hasHouseNumber: Boolean(p.housenumber),
    };
  }

  function attachAddressAutocomplete(input) {
    // Eingabefeld in einen relativen Wrapper setzen, damit das Dropdown
    // exakt darunter schwebt und nichts im Formular verschiebt.
    const wrapper = document.createElement("div");
    wrapper.className = "address-autocomplete";
    input.parentNode.insertBefore(wrapper, input);
    wrapper.append(input);

    const list = document.createElement("div");
    list.className = "adressvorschlaege";
    list.setAttribute("role", "listbox");
    wrapper.append(list);

    let requestId = 0;
    let timer = null;
    let controller = null;
    let activeIndex = -1;
    let currentItems = [];

    function closeList() {
      clearTimeout(timer);
      requestId++;
      if (controller) {
        controller.abort();
        controller = null;
      }
      activeIndex = -1;
      currentItems = [];
      list.replaceChildren();
    }

    function updateHighlight() {
      const buttons = list.querySelectorAll(".adress-treffer");
      buttons.forEach((btn, idx) => {
        btn.classList.toggle("is-active", idx === activeIndex);
      });
    }

    function selectItem(item) {
      input.value = item.full;
      closeList();
      input.focus();
    }

    function showSuggestions(items) {
      list.replaceChildren();
      activeIndex = -1;
      currentItems = items;

      for (const item of items) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "adress-treffer";
        button.setAttribute("role", "option");

        const icon = document.createElement("span");
        icon.className = "adress-icon";
        icon.setAttribute("aria-hidden", "true");
        icon.textContent = "📍";

        const textWrap = document.createElement("span");
        textWrap.className = "adress-text";

        const main = document.createElement("strong");
        main.textContent = item.primary;
        textWrap.append(main);

        if (item.secondary) {
          const sub = document.createElement("small");
          sub.textContent = item.secondary;
          textWrap.append(sub);
        }

        button.append(icon, textWrap);
        button.addEventListener("click", () => selectItem(item));
        list.append(button);
      }
    }

    input.addEventListener("input", () => {
      const term = input.value.trim();
      clearTimeout(timer);
      const currentId = ++requestId;

      if (controller) {
        controller.abort();
        controller = null;
      }

      if (term.length < 3) {
        list.replaceChildren();
        currentItems = [];
        activeIndex = -1;
        return;
      }

      timer = setTimeout(async () => {
        controller = new AbortController();
        const url =
          `${PHOTON_URL}?q=${encodeURIComponent(term)}` +
          `&lang=de&limit=6&bbox=${DE_BBOX}&layer=house&layer=street`;

        try {
          const response = await fetch(url, { signal: controller.signal });
          if (!response.ok || currentId !== requestId) {
            return;
          }

          const data = await response.json();
          if (currentId !== requestId) {
            return;
          }

          const unique = [];
          const seen = new Set();
          for (const feature of data.features || []) {
            const parsed = parsePhotonFeature(feature);
            if (parsed && !seen.has(parsed.full)) {
              seen.add(parsed.full);
              unique.push(parsed);
            }
          }

          showSuggestions(unique);
        } catch {
          // Offline oder abgebrochen: still ignorieren, manuelle Eingabe bleibt möglich.
        }
      }, 200);
    });

    input.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        closeList();
        return;
      }

      if (!currentItems.length) {
        return;
      }

      if (event.key === "ArrowDown") {
        event.preventDefault();
        activeIndex = (activeIndex + 1) % currentItems.length;
        updateHighlight();
      } else if (event.key === "ArrowUp") {
        event.preventDefault();
        activeIndex = (activeIndex - 1 + currentItems.length) % currentItems.length;
        updateHighlight();
      } else if (event.key === "Enter" && activeIndex >= 0) {
        event.preventDefault();
        selectItem(currentItems[activeIndex]);
      }
    });

    document.addEventListener("click", (event) => {
      if (!wrapper.contains(event.target)) {
        closeList();
      }
    });
  }

  document
    .querySelectorAll("[data-address-autocomplete]")
    .forEach(attachAddressAutocomplete);
})();
