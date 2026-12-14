# Silpo — інтеграція для Home Assistant

Неофіційна інтеграція, що стежить за вашим активним онлайн-замовленням у
[Сільпо](https://silpo.ua) і генерує події та сутності в Home Assistant:
статус доставки, відстань кур'єра, його позиція на карті. Головна мета —
озвучувати на колонці ключові моменти: **«кур'єр виїхав»**, **«кур'єр близько»**,
**«замовлення доставлено»**.

> ⚠️ Неофіційна інтеграція. Не пов'язана з ТОВ «Сільпо» / Fozzy Group. Використовує
> ті самі публічні API, що й сайт silpo.ua. Працездатність залежить від змін на боці Сільпо.

---

## Можливості

- 🚚 **Статус замовлення** — сенсор із поточним станом доставки.
- 📍 **Відстань кур'єра по дорогах** — реальна відстань маршрутом (через Waze), не по прямій.
- ⏱️ **Час прибуття (ETA)** — скільки хвилин їхати кур'єру (через Waze, безкоштовно, без ключа).
- 🗺️ **Кур'єр на карті** — рухома позначка-вантажівка на стандартній карті HA.
- 🔢 **Черга кур'єра** — скільки замовлень він ще доставить, перш ніж їхати до вас (як картка в застосунку).
- 🔔 **Події** для автоматизацій: зміна статусу та перетин порогів наближення.
- 🔐 **Авторизація OTP** (через SMS), автоматичне оновлення токена без повторного входу.

---

## Вимоги

- Home Assistant **2024.1** або новіший.
- Акаунт Сільпо з номером телефону, на який приходить SMS з кодом.
- Активне онлайн-замовлення — сутності наповнюються даними, поки замовлення в процесі.

---

## Встановлення

### Варіант A — HACS (рекомендовано)

1. HACS → Integrations → ⋮ → **Custom repositories**.
2. Додайте URL цього репозиторію, категорія **Integration**.
3. Знайдіть **Silpo** у списку → **Download**.
4. Перезапустіть Home Assistant.

### Варіант B — вручну

1. Скопіюйте теку `custom_components/silpo/` у `‹config›/custom_components/silpo/`.
2. Перезапустіть Home Assistant.

---

## Налаштування

Після встановлення інтеграція налаштовується повністю через UI (config flow) —
редагувати `configuration.yaml` не потрібно.

1. **Налаштування → Пристрої та служби → Додати інтеграцію**.
2. Знайдіть **Silpo**.
3. **Екран 1 — Телефон:** введіть номер у форматі `+380XXXXXXXXX`. Натисніть **Далі** —
   на номер прийде SMS з кодом.
4. **Екран 2 — OTP-код:** введіть 6-значний код із SMS.
5. Готово — інтеграцію додано, з'являться сутності.

Токен доступу оновлюється автоматично у фоні. Якщо колись знадобиться повторний вхід,
HA покаже сповіщення «Потрібна повторна авторизація» — пройдете ті самі два кроки.

---

## Сутності

Інтеграція створює такі сутності (`silpo` у прикладах — типова частина `entity_id`):

| Сутність | Тип | Опис |
|---|---|---|
| `sensor.silpo_order_status` | sensor | Поточний статус активного замовлення |
| `sensor.silpo_courier_distance` | sensor (distance, м) | Відстань по дорогах до адреси (Waze; fallback — по прямій) |
| `sensor.silpo_courier_eta` | sensor (min) | Орієнтовний час прибуття кур'єра по дорогах (Waze) |
| `sensor.silpo_orders_ahead` | sensor | Скільки замовлень кур'єр ще доставить перед вашим |
| `sensor.silpo_precise_eta` | sensor (timestamp) | Час прибуття за даними самого Сільпо |
| `device_tracker.silpo_courier` | device_tracker | Позиція кур'єра на карті (лише під час доставки) |

> **Відстань і час — по дорогах.** `sensor.silpo_courier_distance` і `sensor.silpo_courier_eta`
> рахуються через **Waze** (реальний маршрут вулицями, безкоштовно, без API-ключа) — не по
> прямій. Якщо Waze тимчасово недоступний, відстань падає на розрахунок по прямій (гаверсинус),
> а ETA стає порожнім.

### `sensor.silpo_order_status`

Стан = код статусу (див. таблицю нижче). Атрибути:

| Атрибут | Опис |
|---|---|
| `order_number` | Номер замовлення (напр. `36999352`) |
| `order_id` | Внутрішній UUID замовлення |
| `aggregated_status` | Дубль-статус відвантаження (`compiling`/`delivery`/`done`) |
| `amount` | Сума замовлення, грн |
| `time_slot_from`, `time_slot_to` | Вікно доставки (ISO-час) |
| `courier_id` | UUID кур'єра (коли призначений) |

### `sensor.silpo_courier_distance`

Стан = відстань у метрах **по дорогах** (Waze; device_class `distance`). Поза доставкою — `unknown`.
Атрибути: `distance_km` (км по дорогах), `courier_updated_at`.

### `sensor.silpo_courier_eta`

Стан = **хвилини до прибуття** кур'єра по дорогах (Waze). Поза доставкою або коли Waze
недоступний — `unknown`. Атрибут `distance_km`.

### `sensor.silpo_orders_ahead`

Стан = **скільки замовлень кур'єр ще має доставити перед вашим** (те саме число, що в картці
застосунку «…має доставити ще N замовлення»). `0` — кур'єр уже їде до вас (у застосунку
в цей момент з'являється «прямує до вас»). Поза доставкою або
коли Сільпо не віддає віджет — `unknown`. Джерело — віджет замовлення з
`cityryder-public-api` (`totalPositions − currentPosition`). Атрибути: `total_positions`,
`current_position`, `trigger_show_position` (сирі поля віджета).

### `sensor.silpo_precise_eta`

Стан = **час прибуття кур'єра за розрахунком Сільпо** (`preciseEta` з віджета замовлення,
device_class `timestamp`). Доповнює `sensor.silpo_courier_eta` (Waze). Поза доставкою —
`unknown`. Атрибути: `min_minutes_remaining`, `max_minutes_remaining` (хвилини до кінця
вікна доставки), `window_from`, `window_to`.

### `device_tracker.silpo_courier`

`source_type: gps`, координати кур'єра і значок на карті за типом транспорту (авто,
велосипед, пішки, мопед, скутер, мотоцикл; невідомий тип — вантажівка). Поза доставкою
координат немає — позначка з карти зникає. Атрибути:

| Атрибут | Опис |
|---|---|
| `courier_updated_at` | Час останньої GPS-позиції кур'єра |
| `transport_type` | Тип транспорту з віджета Сільпо (напр. `car`) |
| `route` | Маршрут кур'єра до вашої адреси, список `[lat, lon]`. З'являється, коли кур'єр уже їде до вас. В історію HA не пишеться |

---

## Статуси замовлення

| Код (`sensor.silpo_order_status`) | Значення |
|---|---|
| `new` | Нове замовлення |
| `collecting` | Збирається на складі |
| `collected` | Зібрано, очікує кур'єра |
| `delivery_in_progress` | **Кур'єр виїхав, у дорозі** |
| `received` | **Доставлено / отримано** |
| `returned` | Повернено |
| `canceled` | Скасовано |

---

## Події

Інтеграція публікує події на шину HA — використовуйте їх як тригер `platform: event`.

### `silpo_order_status_changed`

Спрацьовує при будь-якій зміні статусу. Дані:

```yaml
order_id: "1f1a…"
order_number: "36999352"
old_status: "collected"
new_status: "delivery_in_progress"
aggregated_old: "compiling"
aggregated_new: "delivery"
```

- «Кур'єр виїхав» → `new_status: delivery_in_progress`
- «Доставлено» → `new_status: received`

### `silpo_courier_proximity`

Спрацьовує, коли кур'єр перетинає поріг наближення (спадання). Пороги: **1000 / 500 / 200 м**.

```yaml
order_number: "36999352"
distance_m: 480
threshold_m: 500
```

### `silpo_courier_heading_to_you`

Спрацьовує один раз на замовлення, коли черга кур'єра (`sensor.silpo_orders_ahead`)
падає до `0`: він завіз попередні замовлення і їде до вас. Точніший тригер, ніж статус
`delivery_in_progress`, який ставиться ще на виїзді з магазину з кількома замовленнями.
Якщо кур'єр везе лише ваше замовлення, подія приходить одразу після виїзду. Після
рестарту HA посеред доставки, коли кур'єр уже їхав до вас, подія не повторюється.

```yaml
order_number: "36999352"
order_id: "1f1e…"
```

---

## Приклади автоматизацій

```yaml
automation:
  # Кур'єр виїхав
  - alias: "Silpo: кур'єр виїхав"
    trigger:
      - platform: event
        event_type: silpo_order_status_changed
        event_data:
          new_status: delivery_in_progress
    action:
      - service: tts.speak
        target: { entity_id: media_player.kitchen }
        data:
          cache: false
          media_player_entity_id: media_player.kitchen
          message: "Кур'єр Сільпо виїхав до вас"

  # Кур'єр близько (500 м)
  - alias: "Silpo: кур'єр близько"
    trigger:
      - platform: event
        event_type: silpo_courier_proximity
        event_data:
          threshold_m: 500
    action:
      - service: tts.speak
        target: { entity_id: media_player.kitchen }
        data:
          media_player_entity_id: media_player.kitchen
          message: "Кур'єр Сільпо за 500 метрів"

  # Замовлення доставлено
  - alias: "Silpo: доставлено"
    trigger:
      - platform: event
        event_type: silpo_order_status_changed
        event_data:
          new_status: received
    action:
      - service: tts.speak
        target: { entity_id: media_player.kitchen }
        data:
          media_player_entity_id: media_player.kitchen
          message: "Замовлення Сільпо доставлено"
```

---

## Картка статусу (степер)

Інтеграція постачає власну картку **Silpo Order Card** — горизонтальний степер
доставки (Нове → Збираємо → Зібрано → У дорозі → Доставлено) з іконками, лінією,
що заповнюється, ETA й відстанню. Поки кур'єр у дорозі, картка показує ще й чергу
(«Кур'єр має доставити ще 2 замовлення перед вашим» або «Кур'єр їде до вас») і карту
з кур'єром, домом і його маршрутом.

Вона **реєструється автоматично**: після встановлення інтеграції та перезапуску HA
картка з'являється у списку **Редагувати дашборд → Додати картку → «Silpo Order Card»**.
Додавати ресурс вручну не потрібно.

```yaml
type: custom:silpo-order-card
entity: sensor.silpo_order_status
eta_entity: sensor.silpo_courier_eta
distance_entity: sensor.silpo_courier_distance
ahead_entity: sensor.silpo_orders_ahead
courier_entity: device_tracker.silpo_courier
show_map: true
```

- `ahead_entity` — сенсор черги кур'єра (типово `sensor.silpo_orders_ahead`). Рядок черги
  видно лише в статусі «У дорозі» і лише коли стан — ціле число.
- `courier_entity` — трекер кур'єра для карти (типово `device_tracker.silpo_courier`).
  Маршрут береться з його атрибута `route`.
- `show_map` — показувати карту (типово `true`). Карта з'являється, лише коли в трекера є
  координати, тобто під час доставки; `false` — картка без карти.

> **Дашборд у YAML-режимі?** Якщо ви свідомо ввімкнули `lovelace: mode: yaml`, HA не
> підхоплює ресурси автоматично — додайте картку в ресурси один раз:
> ```yaml
> lovelace:
>   resources:
>     - url: /silpo_static/silpo-order-card.js
>       type: module
> ```
> Після оновлення інтеграції браузер може ще якийсь час показувати стару картку: оновіть
> сторінку з очищенням кешу. У стандартному (storage) режимі ресурс реєструється сам,
> з версією інтеграції в URL, тож нова картка підтягується одразу.

## Інші картки Lovelace

**Кур'єр на карті** (стандартна картка Map):

```yaml
type: map
entities:
  - device_tracker.silpo_courier
  - zone.home
hours_to_show: 0
```

**Статус доставки** (Entities):

```yaml
type: entities
title: Замовлення Сільпо
entities:
  - entity: sensor.silpo_order_status
    name: Статус
  - entity: sensor.silpo_courier_distance
    name: Відстань кур'єра (по дорогах)
  - entity: sensor.silpo_courier_eta
    name: Час прибуття
```

**Автоматизація по ETA** (озвучити «кур'єр за 5 хвилин»):

```yaml
automation:
  - alias: "Silpo: кур'єр за 5 хвилин"
    trigger:
      - platform: numeric_state
        entity_id: sensor.silpo_courier_eta
        below: 6
    action:
      - service: tts.speak
        target: { entity_id: media_player.kitchen }
        data:
          media_player_entity_id: media_player.kitchen
          message: "Кур'єр Сільпо прибуде приблизно за 5 хвилин"
```

**Умовна картка** (показувати лише під час доставки):

```yaml
type: conditional
conditions:
  - entity: sensor.silpo_order_status
    state: delivery_in_progress
card:
  type: map
  entities:
    - device_tracker.silpo_courier
    - zone.home
```

---

## Вирішення проблем

**На карті напис «API KEY REQUIRED».** Це не проблема інтеграції — постачальник фонових
мап (CARTO) почав вимагати ключ, що зачепило всіх користувачів HA. Виправлено в свіжих
релізах Home Assistant — **оновіть HA**. Обхід до оновлення: картка `custom:map-card`
(HACS) з тайлами OpenStreetMap.

**«На цей номер немає акаунта Сільпо» при вході.** Сільпо на цей номер пропонує
реєстрацію, а не вхід. Введіть номер, з яким ви входите в застосунок Сільпо.

**Кур'єра не видно на бічній «Мапі» HA.** Нова «Мапа» (HA 2026.10+) на вкладці
**«Люди»** показує лише людей, а трекери, зокрема кур'єра, малює на вкладці
**«Пристрої»**. Вкладка щоразу відкривається на «Людях». Відкрити мапу одразу з
кур'єром: `/map?entity_id=device_tracker.silpo_courier` (зручно як посилання в
сповіщенні). Картка-степер і звичайна картка карти на дашборді показують кур'єра завжди.

**Кур'єр зник з карти після доставки.** Це навмисно: після статусу `received` координати
більше не оновлюються, позначку прибрано.

**Потрібна повторна авторизація (раз на ~2-3 тижні).** Сільпо обмежує термін життя
refresh-токена (~17 днів) — це політика безпеки їхнього сервера, обійти неможливо.
Коли токен остаточно протухне, інтеграція:
- покаже плашку **«Потрібна повторна авторизація»** (Пристрої та служби) і сповіщення
  (дзвіночок HA) — натисніть **«Налаштувати»**, введіть код з SMS, і все відновиться;
- більше не спамить помилками в лозі.

Вимкнути сповіщення про повторний вхід: **Silpo → Налаштувати → Параметри →**
зняти галочку **«Сповіщати про потребу повторного входу»**.

---

## Розробка та тести

```bash
python3 -m venv .venv-ha
.venv-ha/bin/pip install -r requirements-test.txt

scripts/run_tests.sh      # unit + E2E
scripts/run_e2e.sh        # лише E2E (справжнє HA-ядро + mock Сільпо)

# Локальний UI-стенд: справжній HA (без Docker) + mock Сільпо, з UI на :8123.
# Сам проходить onboarding і встановлює інтеграцію.
scripts/dev_ha_ui.sh up                            # http://localhost:8123 (admin/silpo1234)
scripts/dev_ha_ui.sh status delivery_in_progress   # емулювати «кур'єр виїхав»
scripts/dev_ha_ui.sh status received               # емулювати «доставлено»
scripts/dev_ha_ui.sh down                          # зупинити
```

Технічні деталі API Сільпо — `docs/API_FINDINGS.md`. Дизайн — `docs/superpowers/specs/`.

---

## Releases

Releases follow [semantic versioning](https://semver.org/); the version lives in `custom_components/silpo/manifest.json`, and HACS offers an update whenever a new GitHub Release appears.

```bash
# Bump the version, write RELEASE_NOTES_X.Y.Z.md, commit, push a branch and open a PR
python scripts/bump_version.py patch --pr      # or minor / major

# After the merge, .github/workflows/release.yml sees the new version in
# manifest.json, creates tag vX.Y.Z and publishes the GitHub Release.

# Manual fallback if the workflow did not run:
python scripts/bump_version.py release
```

Both commands accept `-d/--dry-run`. Pushing a version bump straight to `main` also triggers the Release workflow.

---

## Плани

- 📦 **Черга** — скільки замовлень попереду вашого. Наразі доступна лише в мобільному
  API Сільпо (потрібен ширший scope); підхід зафіксовано в `docs/API_FINDINGS.md`.

---

## Ліцензія

MIT.
