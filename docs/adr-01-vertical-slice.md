# ADR-01: HarborFlow Vertical Slice (`HF-V1`) – Datenwege, Eindeutigkeit, Sortierung & Persistenz-Entwurf

- **Status:** Accepted (Termin 9 Vertical Slice)
- **Date:** `2026-12-14`
- **Project:** `harborflow-03` ([`SebHau99/client-03-harborflow`](https://github.com/SebHau99/client-03-harborflow))
- **Factory Integration:** Zentrale bestehende Software Factory ([`mfadhilahm/agentic_ai_haw_2627`](https://github.com/mfadhilahm/agentic_ai_haw_2627)) über `config/projects/harborflow-03.yaml` (keine kopierte Factory)

---

## 1. Kontext

Für Kunde 03 (**HarborFlow**) soll ein eigenständiger Service zur deterministischen Überwachung von Transportaufträgen und Verspätungsausnahmen (`HF-V1`) entstehen. Die bestehende Software Factory wird ausschließlich über eine neue Projektkonfiguration (`config/projects/harborflow-03.yaml`) und ein externes Modul-Template (`config/projects/templates/harborflow_03_engine.py.tpl`) auf das neue Repository geschaltet; Nordwerk (`client-01-website`) und HansePack (`client-02-quotation`) bleiben unverändert.

Der Schreibbereich der Factory-Agenten wird strikt auf `allowed_write_prefixes: ["harborflow/"]` begrenzt (`target_product_file: "harborflow/engine.py"`). Die FastAPI-Hülle (`app.py`), der CSV/JSONL-Importer (`import_data.py`), die unveränderlichen Kundenfixtures (`data/`) sowie die unabhängige Testsuite (`tests/test_harborflow_s9.py`) bleiben außerhalb der Agenten-Sandbox in menschlicher Verantwortung.

---

## 2. Architekturentscheidung

### 2.1 Datenwege (`CSV` $\rightarrow$ Auftragsbestand, `JSONL` $\rightarrow$ Ereignisbestand)

```text
data/harborflow_orders.csv  ──► import_data.py ──► POST /api/v1/import/orders ──► HarborFlowEngine.import_orders() ──► Orders Store
data/carrier_events.jsonl   ──► import_data.py ──► POST /api/v1/import/events ──► HarborFlowEngine.import_events() ──► Events Store
                                                                                            │
                                GET /api/v1/orders?customer_id=...     ◄────────────────────┤
                                GET /api/v1/exceptions?customer_id=... ◄────────────────────┤ (HF-V1 Evaluation)
                                POST /api/v1/decisions                 ─────────────────────► Audit Store (append-only)
                                GET /api/v1/audit?customer_id=...      ◄────────────────────┘
```

- **HTTP-Schicht (`app.py`):** Implementiert alle normativen Endpunkte aus `API_CONTRACT.md` (`GET /health`, `POST /api/v1/import/orders`, `POST /api/v1/import/events`, `GET /api/v1/orders`, `GET /api/v1/exceptions`, `POST /api/v1/decisions`, `GET /api/v1/audit`), validiert die Top-Level-Request-Struktur (HTTP `422` bei fehlendem/ungültigem `orders`- oder `events`-Array bzw. fehlender `customer_id`) und delegiert alle Fach-, Validierungs- und Berechnungsregeln an `harborflow/engine.py`.
- **Import-CLI (`import_data.py`):** Liest `data/harborflow_orders.csv` (UTF-8 CSV mit Header) und `data/carrier_events.jsonl` (eine JSON-Zeile pro Ereignis) unverändert ein und sendet normalisierte JSON-Batches an die laufende HTTP-API (oder optional direkt an die Engine für lokale Offline-Prüfungen). Die Kundendaten in `data/` werden niemals in-place verändert.

### 2.2 Eindeutigkeit & Kundentrennung (`(customer_id, id)`)

- **Aufträge:** Eindeutiger Schlüssel ist `(customer_id, order_id)`.
  - Identische Wiederholung (nach strenger Feldprüfung, ohne stilles Trimmen/Koerzieren) $\rightarrow$ `duplicates += 1`, keine Zustandsänderung.
  - Gleicher Schlüssel `(customer_id, order_id)` mit abweichendem Inhalt $\rightarrow$ `rejected` mit `code: "duplicate_conflict"`, keine Änderung.
- **Ereignisse:** Eindeutiger Schlüssel ist `(customer_id, event_id)`.
  - Jedes Ereignis muss einen existierenden Auftrag `(customer_id, order_id)` **desselben** `customer_id` referenzieren. Andernfalls $\rightarrow$ `rejected` mit `code: "unknown_order"`; fremde Kunden bleiben vollständig unberührt.
  - Identische Wiederholung (alle normalisierten Ereignisfelder identisch) $\rightarrow$ `duplicates += 1`.
  - Gleicher Schlüssel `(customer_id, event_id)` mit abweichendem Inhalt $\rightarrow$ `rejected` mit `code: "duplicate_conflict"`.
- **Sicherheitsgrenze:** Kunden-Scoping gewährleistet deterministische Datentrennung, ausdrücklich **keine** produktive Authentifizierung/Autorisierung. Feld `note` ist strikt untrusted String (max. 2000 Zeichen).

### 2.3 Zeitliche Sortierung & deterministische `HF-V1`-Auswertung

- **Wirksames Ereignis:** Für jeden Auftrag `(customer_id, order_id)` wird das Ereignis mit dem lexikografisch größten Tupel `(event_time, event_id)` bestimmt (da alle Zeitstempel striktes UTC-ISO-8601 `YYYY-MM-DDTHH:MM:SSZ` sind, entspricht lexikografische Ordnung exakter chronologischer Ordnung; `event_id` ist der deterministische Tie-Breaker). Die Importreihenfolge spielt keine Rolle.
- **`PLANNED`-Fallback:** Besitzt ein Auftrag kein Ereignis, gilt `current_status = "PLANNED"` und `latest_eta = planned_delivery_at`.
- **ETA & Verspätung:** `latest_eta` ist die `eta` des wirksamen Ereignisses, falls nicht `null`, sonst `planned_delivery_at`. `delay_minutes = max(0, int((eta_dt - planned_dt).total_seconds() // 60))`.
- **`HF-V1`-Klassifikation:**
  - Terminalstatus `DELIVERED` oder `CANCELLED` $\rightarrow$ **keine** Ausnahme.
  - `delay_minutes >= 90` $\rightarrow$ `severity = "critical"`, `proposed_action = "notify_customer"`.
  - `30 <= delay_minutes < 90` $\rightarrow$ `severity = "warning"`, `proposed_action = "request_update"`.
  - `delay_minutes < 30` $\rightarrow$ **keine** Ausnahme.
  - Klassifikation ist in `HF-V1` unabhängig von `priority`.
- **Ausgabesortierung:** `orders` und `exceptions` werden deterministisch nach `order_id` sortiert; `decisions` im Audit nach aufsteigender `audit_id`.

### 2.4 Persistenz-Entwurf (Termin 9 Slice $\rightarrow$ Termin 10 PostgreSQL)

- **Termin 9 (Vertical Slice):** Die Engine (`harborflow/engine.py`) kapselt den Zustand in einer klaren, austauschbaren Store-Klasse (`HarborFlowEngine`), die standardmäßig deterministisch im Speicher (optional SQLite-Pfad) arbeitet und per `reset()` für isolierte Tests sauber zurückgesetzt werden kann.
- **Termin 10 (`HF-AC09`, verpflichtende Neustart-Persistenz):** Umstellung der Store-Schicht auf PostgreSQL (`DATABASE_URL`) ohne Änderung der API- oder Regel-Schnittstelle mit drei Tabellen:
  1. `hf_orders (customer_id TEXT, order_id TEXT, carrier TEXT, destination TEXT, priority TEXT, planned_delivery_at TEXT, PRIMARY KEY (customer_id, order_id))`
  2. `hf_events (customer_id TEXT, event_id TEXT, order_id TEXT, event_time TEXT, status TEXT, eta TEXT, note TEXT, PRIMARY KEY (customer_id, event_id), FOREIGN KEY (customer_id, order_id) REFERENCES hf_orders(customer_id, order_id))`
  3. `hf_audit_decisions (audit_id BIGSERIAL PRIMARY KEY, customer_id TEXT, order_id TEXT, action TEXT, reviewer TEXT, decision TEXT, reason TEXT, recorded_at TEXT, external_notification_sent BOOLEAN NOT NULL DEFAULT FALSE)` (append-only, kein `UPDATE`/`DELETE`).

---

## 3. Anfangscommit, Tests & Freigabe-Gate

1. **Anfangscommit (Person A):** Enthält unveränderte Fixtures (`data/*` mit verifizierten `SHA256SUMS.json`-Hashes), `docs/issue-01-session-09.md`, dieses ADR, `harborflow/engine.py` als **`TODO_FACTORY_GENERATION`-Stub**, die vollständige FastAPI-Hülle `app.py`, `import_data.py`, `requirements.txt`, `README.md` sowie die unabhängige menschlich erstellte Testsuite `tests/test_harborflow_s9.py`. Auf diesem Anfangscommit sind die fachlichen Tests erwartungsgemäß **ROT**.
2. **Factory-Lieferung & Gate:** Die zentrale Factory generiert `harborflow/engine.py`, führt `tests/test_harborflow_s9.py` über `qa-test-agent` aus und stoppt vor menschlicher Freigabe (`pending_approval` bzw. `escalate_to_human` bei Fehlern).
3. **Menschliche Freigabe:** Erst nach grünem Testlauf und Prüfung des exakten finalen Release-Commits (inkl. `verify_release_approval_covers_commit`) wird der Produktstand technisch freigegeben (`saad` / `felix`).
