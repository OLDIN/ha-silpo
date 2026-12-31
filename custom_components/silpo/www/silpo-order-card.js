/**
 * Silpo Order Card — гарний степер статусу доставки замовлення Сільпо.
 * Горизонтальна лінія з іконками-кроками; заповнюється до поточного статусу.
 *
 *   type: custom:silpo-order-card
 *   entity: sensor.silpo_order_status
 *   eta_entity: sensor.silpo_courier_eta            (опційно)
 *   distance_entity: sensor.silpo_courier_distance  (опційно)
 *   ahead_entity: sensor.silpo_orders_ahead         (опційно, це типове значення)
 *   courier_entity: device_tracker.silpo_courier    (опційно, це типове значення)
 *   show_map: true                                  (опційно; false — без карти)
 */

const PINK = "#e6007e";
const ICONS = {
  receipt: "M13,9H18.5L13,3.5V9M6,2H14L20,8V20A2,2 0 0,1 18,22H6A2,2 0 0,1 4,20V4A2,2 0 0,1 6,2M15,18V16H6V18H15M18,14V12H6V14H18Z",
  cart: "M17,18A2,2 0 0,1 19,20A2,2 0 0,1 17,22A2,2 0 0,1 15,20A2,2 0 0,1 17,18M1,2H4.27L5.21,4H20A1,1 0 0,1 21,5C21,5.17 20.95,5.34 20.88,5.5L17.3,11.97C16.96,12.58 16.3,13 15.55,13H8.1L7.2,14.63L7.17,14.75A0.25,0.25 0 0,0 7.42,15H19V17H7C5.89,17 5,16.1 5,15C5,14.65 5.09,14.32 5.24,14.04L6.6,11.59L3,4H1V2M7,18A2,2 0 0,1 9,20A2,2 0 0,1 7,22A2,2 0 0,1 5,20A2,2 0 0,1 7,18Z",
  package: "M12,2L2,7V17L12,22L22,17V7L12,2M12,4.15L18.5,7.5L12,10.85L5.5,7.5L12,4.15M4,8.83L11,12.5V19.17L4,15.5V8.83M13,19.17V12.5L20,8.83V15.5L13,19.17Z",
  truck: "M3,4A2,2 0 0,0 1,6V17H3A3,3 0 0,0 6,20A3,3 0 0,0 9,17H15A3,3 0 0,0 18,20A3,3 0 0,0 21,17H23V12L20,8H17V4M17,9.5H19.5L21.47,12H17M6,15.5A1.5,1.5 0 0,1 7.5,17A1.5,1.5 0 0,1 6,18.5A1.5,1.5 0 0,1 4.5,17A1.5,1.5 0 0,1 6,15.5M18,15.5A1.5,1.5 0 0,1 19.5,17A1.5,1.5 0 0,1 18,18.5A1.5,1.5 0 0,1 16.5,17A1.5,1.5 0 0,1 18,15.5Z",
  check: "M21,7L9,19L3.5,13.5L4.91,12.09L9,16.17L19.59,5.59L21,7Z",
};
const STEPS = [
  { key: "new", label: "Нове", icon: "receipt" },
  { key: "collecting", label: "Збираємо", icon: "cart" },
  { key: "collected", label: "Зібрано", icon: "package" },
  { key: "delivery_in_progress", label: "У дорозі", icon: "truck" },
  { key: "received", label: "Доставлено", icon: "check" },
];
const FINAL_BAD = { returned: "Замовлення повернено", canceled: "Замовлення скасовано" };

const svgIcon = (path, color) =>
  `<svg viewBox="0 0 24 24" style="width:22px;height:22px;fill:${color};"><path d="${path}"/></svg>`;

// Екранування значень з API/сенсорів перед вставкою в innerHTML (захист від XSS).
const esc = (v) =>
  v == null ? "" : String(v).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

// Українська множина: 1, 21 → one; 2–4, 22–24 → few; 0, 5–20, 25… → many (11–14 теж many).
const plural = (n, one, few, many) => {
  const d = n % 10, h = n % 100;
  if (d === 1 && h !== 11) return one;
  if (d >= 2 && d <= 4 && (h < 12 || h > 14)) return few;
  return many;
};

// Рядок черги зі стану sensor.silpo_orders_ahead; null — нічого не показувати.
// Лише ціле невід'ємне число: null/""/unknown/unavailable/дробові → null.
const queueText = (state) => {
  const s = state == null ? "" : String(state).trim();
  if (!/^\d+$/.test(s)) return null;
  const n = Number(s);
  if (n === 0) return "Кур'єр їде до вас";
  return `Кур'єр має доставити ще ${n} ${plural(n, "замовлення", "замовлення", "замовлень")} перед вашим`;
};

// Атрибут route трекера ([[lat, lon], …]) → точки для ha-map. Лише скінченні числа;
// ha-map малює кружечок на кожній точці, тож проріджуємо до MAX_ROUTE_POINTS (перша й остання лишаються).
const MAX_ROUTE_POINTS = 60;
const routePoints = (route) => {
  if (!Array.isArray(route)) return [];
  const ok = (v) => typeof v === "number" && Number.isFinite(v);
  const pts = route.filter((p) => Array.isArray(p) && ok(p[0]) && ok(p[1])).map((p) => [p[0], p[1]]);
  if (pts.length <= MAX_ROUTE_POINTS) return pts;
  const step = (pts.length - 1) / (MAX_ROUTE_POINTS - 1);
  return Array.from({ length: MAX_ROUTE_POINTS }, (_, i) => pts[Math.round(i * step)]);
};

// ha-map HA вантажить ліниво: службова картка map підтягує його модуль. Один проміс на всі картки;
// якщо щось не так (немає loadCardHelpers тощо) — проміс відхилено, картка просто без карти.
let haMapReady = null;
const loadHaMap = () => {
  if (!haMapReady) haMapReady = (async () => {
    if (customElements.get("ha-map")) return;
    if (typeof window.loadCardHelpers !== "function") throw new Error("loadCardHelpers недоступний");
    const helpers = await window.loadCardHelpers();
    await helpers.createCardElement({ type: "map", entities: ["zone.home"] });
    await customElements.whenDefined("ha-map");
  })();
  return haMapReady;
};

class SilpoOrderCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("Вкажіть entity: sensor.silpo_order_status");
    this.config = config;
    if (this._hass) this._render();
  }
  set hass(hass) { this._hass = hass; this._render(); }
  getCardSize() { return this._mapWrap?.style.display === "block" ? 7 : 3; }

  _s(id) { const s = id && this._hass?.states[id]; return s ? s.state : null; }
  _a(id, a) { const s = id && this._hass?.states[id]; return s?.attributes?.[a] ?? null; }

  _courierId() { return this.config.courier_entity || "device_tracker.silpo_courier"; }

  // Чи є в трекера координати (лише під час доставки).
  _courierHasCoords() {
    const id = this._courierId();
    const ok = (v) => typeof v === "number" && Number.isFinite(v);
    return ok(this._a(id, "latitude")) && ok(this._a(id, "longitude"));
  }

  // Карта живе в окремому контейнері, який innerHTML не чіпає: інакше ha-map
  // перестворювалась би на кожне оновлення hass і скидала масштаб.
  _syncMap(visible) {
    const show = visible && this.config.show_map !== false && this._courierHasCoords();
    if (show && !this._map) this._ensureMap();
    this._mapWrap.style.display = show && this._map ? "block" : "none";
    if (show && this._map) this._applyMapProps(this._map);
  }

  _applyMapProps(m) {
    m.hass = this._hass;
    const id = this._courierId();
    // entities і paths — лише коли змінились: нове значення змушує ha-map перемалювати все.
    if (this._mapEntityId !== id) {
      this._mapEntityId = id;
      // без label_mode: ha-map показує entity_picture трекера (картинка за transport_type)
      m.entities = [{ entity_id: id, color: PINK }, "zone.home"];
    }
    const route = this._a(id, "route");
    if (!this._mapPathsSet || route !== this._mapRoute) {
      this._mapRoute = route;
      this._mapPathsSet = true;
      const pts = routePoints(route);
      // ha-map підписує кожну точку часом; без timestamp там був би «зараз».
      // Маршрут рахується від останньої позиції кур'єра, тож підписуємо її часом.
      const st = this._hass && this._hass.states[id];
      const when = new Date((st && (st.attributes.courier_updated_at || st.last_updated)) || NaN);
      const timestamp = Number.isNaN(when.getTime()) ? undefined : when;
      m.paths = pts.length >= 2
        ? [{ points: pts.map((point) => ({ point, timestamp })), color: PINK,
             name: "Маршрут кур'єра станом на" }]
        : [];
    }
  }

  _ensureMap() {
    if (this._mapLoading || this._mapFailed) return;
    this._mapLoading = true;
    loadHaMap().then(() => {
      const m = document.createElement("ha-map");
      m.autoFit = true;    // підлаштовувати масштаб під кур'єра (ha-map сам паузить після ручного зуму)
      m.fitZones = true;   // без цього zone.home не враховується при підборі масштабу
      m.style.display = "block";
      m.style.height = "220px";
      // hass і entities — до вставки в DOM, щоб ha-map намалював їх одразу після завантаження Leaflet.
      this._applyMapProps(m);
      this._mapWrap.appendChild(m);
      this._map = m;
      this._render();
    }).catch(() => { this._mapFailed = true; })
      .finally(() => { this._mapLoading = false; });
  }

  _render() {
    if (!this._hass) return;
    const st = this._hass.states[this.config.entity];
    const status = st ? st.state : "unknown";
    const number = st?.attributes?.order_number;
    const slotFrom = st?.attributes?.time_slot_from;
    const slotTo = st?.attributes?.time_slot_to;
    const eta = this._s(this.config.eta_entity);
    const distM = this._s(this.config.distance_entity);
    const distKm = this._a(this.config.distance_entity, "distance_km");

    if (!this.card) {
      this.card = document.createElement("ha-card");
      this._content = document.createElement("div");
      this._mapWrap = document.createElement("div");
      this._mapWrap.style.cssText =
        "display:none;margin:0 16px 16px;border-radius:12px;overflow:hidden;position:relative;z-index:0;";
      this.card.append(this._content, this._mapWrap);
      this.appendChild(this.card);
    }

    // Немає активного замовлення (unknown/unavailable/порожньо) — empty state
    const known = STEPS.some((s) => s.key === status) || FINAL_BAD[status];
    if (!known) {
      this._syncMap(false);
      // Файл картки доступний ще до завантаження інтеграції: тоді про замовлення нічого не відомо
      const haState = this._hass.config?.state;
      if (haState && haState !== "RUNNING" && (!st || status === "unavailable")) {
        this._content.innerHTML = `
          <div style="padding:32px 16px;text-align:center;color:var(--secondary-text-color,#888);font-size:15px;">
            Home Assistant запускається…</div>`;
        return;
      }
      this._content.innerHTML = `
        <div style="padding:32px 16px;text-align:center;color:var(--secondary-text-color,#888);">
          <svg viewBox="0 0 24 24" style="width:40px;height:40px;fill:var(--divider-color,#cfcfcf);">
            <path d="${ICONS.cart}"/></svg>
          <div style="margin-top:10px;font-size:15px;font-weight:600;">Немає активних замовлень</div>
          <div style="margin-top:4px;font-size:12px;">Тут з'явиться статус, коли оформите доставку в Сільпо</div>
        </div>`;
      return;
    }

    let activeIdx = STEPS.findIndex((s) => s.key === status);
    const bad = FINAL_BAD[status];
    if (bad) activeIdx = -1;
    const pct = activeIdx <= 0 ? 0 : (activeIdx / (STEPS.length - 1)) * 100;

    const fmt = (iso) => { try { return new Date(iso).toLocaleTimeString("uk-UA",{hour:"2-digit",minute:"2-digit"}); } catch { return null; } };
    const slot = slotFrom && slotTo ? `${fmt(slotFrom)}–${fmt(slotTo)}` : null;

    const dots = STEPS.map((s, i) => {
      const done = i < activeIdx, current = i === activeIdx;
      const filled = done || current;
      const bg = filled ? PINK : "var(--divider-color,#e0e0e0)";
      const icoColor = filled ? "#fff" : "var(--secondary-text-color,#9e9e9e)";
      const size = current ? 46 : 40;
      const ring = current ? `box-shadow:0 0 0 5px rgba(230,0,126,.20);` : "";
      const anim = current ? "animation:silpoPulse 1.6s ease-in-out infinite;" : "";
      const ico = done ? svgIcon(ICONS.check, "#fff") : svgIcon(ICONS[s.icon], icoColor);
      return `
        <div style="display:flex;flex-direction:column;align-items:center;flex:1;min-width:0;z-index:1;">
          <div style="width:${size}px;height:${size}px;border-radius:50%;background:${bg};
               display:flex;align-items:center;justify-content:center;transition:all .35s;${ring}${anim}">
            ${ico}
          </div>
          <div style="margin-top:8px;font-size:11.5px;text-align:center;line-height:1.25;
               color:${current ? PINK : "var(--secondary-text-color,#888)"};
               font-weight:${current ? 700 : 500};">${s.label}</div>
        </div>`;
    }).join("");

    const badges = [];
    if (status === "delivery_in_progress") {
      if (eta && eta !== "unknown") badges.push(`⏱️ ~${esc(eta)} хв`);
      if (distKm) badges.push(`📍 ${esc(distKm)} км`);
      else if (distM && distM !== "unknown") badges.push(`📍 ${esc(Math.round(distM))} м`);
    }
    if (slot) badges.push(`🕐 ${esc(slot)}`);

    // Черга кур'єра: скільки замовлень він ще розвезе перед нашим (лише в дорозі).
    const queue = status === "delivery_in_progress"
      ? queueText(this._s(this.config.ahead_entity || "sensor.silpo_orders_ahead")) : null;

    const header = number ? `Замовлення №${esc(number)}` : "Замовлення Сільпо";
    const sub = status === "delivery_in_progress"
      ? `<span style="font-size:12px;color:${PINK};font-weight:600;">кур'єр у дорозі 🚚</span>`
      : status === "received"
      ? `<span style="font-size:12px;color:#2e7d32;font-weight:600;">доставлено ✅</span>` : "";

    const badBanner = bad
      ? `<div style="margin-top:14px;padding:10px;border-radius:10px;text-align:center;
           background:rgba(244,67,54,.12);color:#f44336;font-weight:600;">${bad}</div>` : "";

    this._content.innerHTML = `
      <style>@keyframes silpoPulse{0%,100%{box-shadow:0 0 0 5px rgba(230,0,126,.20)}50%{box-shadow:0 0 0 9px rgba(230,0,126,.08)}}</style>
      <div style="padding:18px 16px;">
        <div style="display:flex;justify-content:space-between;align-items:baseline;margin-bottom:22px;">
          <span style="font-size:17px;font-weight:700;">${header}</span>${sub}
        </div>
        <div style="position:relative;padding:0 6px;">
          <div style="position:absolute;top:20px;left:10%;right:10%;height:4px;
               background:var(--divider-color,#e0e0e0);border-radius:3px;"></div>
          <div style="position:absolute;top:20px;left:10%;height:4px;border-radius:3px;
               background:linear-gradient(90deg,#ff7ac2,${PINK});transition:width .5s ease;
               width:calc(${pct}% * 0.8);"></div>
          <div style="display:flex;justify-content:space-between;position:relative;">${dots}</div>
        </div>
        ${badges.length ? `<div style="margin-top:20px;display:flex;gap:10px;justify-content:center;flex-wrap:wrap;">
             ${badges.map((b)=>`<span style="background:rgba(230,0,126,.10);color:${PINK};
               padding:6px 12px;border-radius:20px;font-size:13px;font-weight:600;">${b}</span>`).join("")}</div>` : ""}
        ${queue ? `<div style="margin-top:${badges.length ? 12 : 20}px;text-align:center;font-size:13.5px;
             font-weight:600;color:var(--primary-text-color);">${esc(queue)}</div>` : ""}
        ${badBanner}
      </div>`;
    this._syncMap(!bad);
  }
}

if (!customElements.get("silpo-order-card")) {
  customElements.define("silpo-order-card", SilpoOrderCard);
  window.customCards = window.customCards || [];
  window.customCards.push({ type: "silpo-order-card", name: "Silpo Order Card",
    description: "Степер статусу доставки замовлення Сільпо" });
  console.info("%c SILPO-ORDER-CARD %c завантажено", "background:#e6007e;color:#fff;border-radius:3px", "");
}
