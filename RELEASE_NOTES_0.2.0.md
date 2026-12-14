# Release 0.2.0

Released: 2026-12-14

## ✨ Features

- `sensor.silpo_orders_ahead`: how many orders the courier delivers before yours (the app's "has N more orders to deliver" line)
- `sensor.silpo_precise_eta`: Silpo's own arrival time, with the minutes left in the delivery window as attributes
- Event `silpo_courier_heading_to_you`: fired once per order when the courier has delivered the previous orders and is on the way to you
- `device_tracker.silpo_courier`: marker picture per transport type (car, bicycle, on foot, moped, scooter, motorcycle), `transport_type` attribute and the courier's `route` to your address (not stored in history)
- Order card: queue line and a map with the courier, your home and the route
- Clear login error when the phone number has no Silpo account

## 🐛 Bug Fixes

- The order card resource URL now carries the integration version, so browsers pick up a new card right after an update

## 📝 Documentation

- README: new entities and event, card options, why the courier is only on the "Devices" tab of the new HA Map (2026.10+)

## 🔄 Update Instructions

1. Update via HACS or manually pull the latest version
2. Restart Home Assistant
3. Clear browser cache if needed
