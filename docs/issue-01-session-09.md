# Issue #1: [HF-S9-001] HarborFlow Vertical Slice (`HF-V1`) – Klärungsfragen, Annahmen & Termin-9-Scope

- **Project ID:** `harborflow-03`
- **Customer:** `HarborFlow` (fiktiver Logistik-Koordinator für `NORD`, `ELBE`, `HANSA`)
- **Task ID:** `HF-S9-001` (`Rule Version: HF-V1`)
- **Product Repository:** [`SebHau99/client-03-harborflow`](https://github.com/SebHau99/client-03-harborflow)
- **Software Factory Repository:** [`mfadhilahm/agentic_ai_haw_2627`](https://github.com/mfadhilahm/agentic_ai_haw_2627)
- **Frozen Prior Customer Products (Unchanged & Separately Runnable):**
  - Customer 01 (Nordwerk): [`mfadhilahm/client-01-website`](https://github.com/mfadhilahm/client-01-website/commit/84d5baf9fcfebd9b1c4772e63fcd6b92d70fc53f) (`v1.0.0-s5-rc`, `10/10` Tests)
  - Customer 02 (HansePack): [`minhnyn/client-02-quotation`](https://github.com/minhnyn/client-02-quotation/commit/2427af7910c2a90605fcab12cb92f18921b87bf4) (`HP-V2`, `16/16` Tests)
- **Session:** Termin 9 (`2026-12-14`)
- **Target Product File (Factory Write Sandbox `allowed_write_prefixes: ["harborflow/"]`):** `harborflow/engine.py`
- **Human-Authored Product Shell & Independent Tests (Outside Agent Sandbox):** `app.py`, `import_data.py`, `tests/test_harborflow_s9.py`, `data/*` (unverändert)

---

## 1. Fachliche Klärungsfragen an den Kunden (max. 5)

1. **Abfrage unbekannter `customer_id`:** Soll `GET /api/v1/orders?customer_id=UNKNOWN` (sowie `/api/v1/exceptions` und `/api/v1/audit`) bei einer noch nicht importierten `customer_id` HTTP `200` mit leerer Liste (`[]`) zurückgeben oder HTTP `404`?
2. **Sekundenanteile bei `delay_minutes`:** Die veröffentlichten Beispieldaten sind minutenausgerichtet; falls verdeckte Testdaten sekundengenaue Zeitstempel enthalten, soll `delay_minutes` abgerundet (`floor` auf ganze Minuten), kaufmännisch gerundet oder aufgerundet werden?
3. **`eta: null` auf dem wirksamen (neuesten) Ereignis:** Fällt `latest_eta` gemäß Regel 5 bei `eta: null` auf dem neuesten Ereignis strikt auf `planned_delivery_at` zurück, auch wenn ein älteres Ereignis desselben Auftrags zuvor eine abweichende ETA gemeldet hatte?
4. **Späterer Re-Import desselben Auftrags mit geänderten Stammdaten:** Bleibt ein erneuter Import eines bestehenden `(customer_id, order_id)` mit geändertem `carrier`, `destination`, `priority` oder `planned_delivery_at` strikt `rejected` mit Fehlercode `duplicate_conflict` (kein implizites Upsert)?
5. **Persistenz-Stufe in Termin 9 vs. Termin 10:** Ist für den Vertical Slice in Termin 9 ein deterministischer lokaler Store (SQLite/In-Memory) hinter einer klaren Repository-Schnittstelle mit dokumentiertem PostgreSQL-Schema zulässig, bevor in Termin 10 die vollständige Neustart-Persistenz auf PostgreSQL (`HF-AC09`) umgesetzt wird?

---

## 2. Explizite Annahmen (ohne heimliche Zusatzregeln)

Bis zu einer gegenteiligen Kundenrückmeldung gelten ausschließlich folgende aus `API_CONTRACT.md`, `DATA_DICTIONARY.md` und `HarborFlow_Kundenbriefing_de.md` abgeleitete Annahmen:

- **A1 – Leere Kundenabfrage & Parametervalidierung:** `GET /api/v1/orders`, `GET /api/v1/exceptions` und `GET /api/v1/audit` liefern für unbekannte, aber gültige (nicht-leere) `customer_id` HTTP `200` mit leerer Ergebnisliste; ein fehlender oder leerer `customer_id`-Parameter liefert HTTP `422`.
- **A2 – Strenges UTC-Format & Minutenberechnung:** Zeitstempel müssen dem strikten Format `YYYY-MM-DDTHH:MM:SSZ` entsprechen (`+00:00`-Offsets wie `EV-BAD-006` werden mit `invalid_timestamp` abgelehnt). `delay_minutes = max(0, int((eta_dt - planned_dt).total_seconds() // 60))`.
- **A3 – Wirksames Ereignis & `eta: null`:** Maßgeblich ist das Ereignis mit dem größten Tupel `(event_time, event_id)`. Fehlt ein Ereignis, gilt `current_status = "PLANNED"` und `latest_eta = planned_delivery_at`. Ist `eta` beim wirksamen Ereignis `null`, gilt ebenfalls `latest_eta = planned_delivery_at`.
- **A4 – Fehlercodes & atomare Satzverarbeitung:** Fehlende/ungültige Top-Level-Arrays (`orders`/`events`) liefern HTTP `422`. Einzelne ungültige Datensätze in einem Batch führen zu HTTP `200` mit Eintrag `{ "index": <0-basiert>, "code": "<error_code>" }` in `rejected`, ohne gültige Datensätze desselben Batches zu beschädigen (`invalid_record`, `invalid_timestamp`, `invalid_status`, `invalid_priority`, `unknown_order`, `duplicate_conflict`).
- **A5 – Sicherheits- & Isolationsgrenze:** `note` (optionaler String, max. 2000 Zeichen) wird strikt als nicht vertrauenswürdige Nutzdaten behandelt (keine HTML-Ausführung, keine Prompt-Interpretation). Kunden-Scoping über `(customer_id, order_id)` / `(customer_id, event_id)` realisiert **Datentrennung**, ausdrücklich **keine** produktive Authentifizierung oder Mandanten-Autorisierung.
- **A6 – Kein Laufzeit-LLM & keine externen Nachrichten:** Die Anwendung läuft vollständig deterministisch in Python ohne Factory-/LLM-Abhängigkeit. `POST /api/v1/decisions` liefert immer `external_notification_sent: false` und sendet niemals reale Nachrichten.

---

## 3. Scope-Abgrenzung: Termin 9 vs. Termin 10 (und Ausblick T11–T12)

| Kriterium | Inhalt | Termin 9 (Vertical Slice) | Termin 10 (Vollständiger RC) |
|---|---|---|---|
| **HF-AC01** | Separates Repo `client-03-harborflow`, Start/Test ohne Factory/LLM | **Pflicht (Slice)** | Vollständig |
| **HF-AC02** | CSV-Auftragsimport & `GET /api/v1/orders?customer_id=...` (sortiert nach `order_id`) | **Pflicht (Slice)** | Vollständig |
| **HF-AC03** | JSONL-Ereignisimport, Zuordnung `(customer_id, order_id)`, Idempotenz & `duplicate_conflict` | **Pflicht (Slice)** | Vollständig |
| **HF-AC04** | Status nach `(event_time, event_id)` unabhängig von Importreihenfolge + `PLANNED`-Fallback | **Pflicht (Slice)** | Vollständig |
| **HF-AC05** | `HF-V1`-Ausnahmen (`30..89` `warning`/`request_update`, `>= 90` `critical`/`notify_customer`, Grenzfälle `29/30/89/90`, Terminalstatus `DELIVERED`/`CANCELLED`, unabhängig von `priority`) | **Pflicht (Slice)** | Vollständig |
| **HF-AC06** | Negativfälle (`invalid_events.jsonl`, Fremdkunden-Verweis `unknown_order`, untrusted `note`) | **Pflicht (mind. Fremdkunden-Negativprobe & Kernfehler)** | Alle 10 ungültigen Fälle vollständig |
| **HF-AC07** | Kleine Browseransicht (Kundenauswahl, Aufträge, Ausnahmen, konsistent zur API) | Optional (zurückgestellt auf T10) | **Pflicht** |
| **HF-AC08** | Menschliche Entscheidungen (`POST /api/v1/decisions`), append-only Audit (`GET /api/v1/audit`), `external_notification_sent: false` | API-Vertrag vorbereitet; Vollumfang T10 | **Pflicht** |
| **HF-AC09** | Neustart-Persistenz (PostgreSQL), reproduzierbarer Test & versionierter Release Candidate | Entwurf im ADR (`docs/adr-01-vertical-slice.md`) | **Pflicht** |

- **Spätere Termine (bewusst nicht vorweggenommen):** `HF-AC10` (`CR-03` / `HF-V2`, Termin 11) und `HF-AC11` (`CR-04`, Termin 12) werden ausdrücklich **nicht** vorweggenommen.

---

## 4. Rollenverteilung & Unabhängigkeit der Tests

- **Menschlich erstellt (`tests/test_harborflow_s9.py`, `app.py`, `import_data.py`, `docs/*`):** Werden vor dem ersten Factory-Lauf menschlich angelegt und liegen außerhalb der Agenten-Schreibsandbox (`allowed_write_prefixes: ["harborflow/"]`). Auf dem initialen `TODO_FACTORY_GENERATION`-Stub in `harborflow/engine.py` schlagen die fachlichen Tests erwartungsgemäß **ROT** fehl.
- **Agentisch über die zentrale Software Factory geliefert (`harborflow/engine.py`):** Die bestehende Factory erzeugt die deterministische `HF-V1`-Logik in `harborflow/engine.py` und prüft gegen die unabhängige Testsuite `tests/test_harborflow_s9.py`.
- **Technische Freigabe vs. Kundenabnahme:** Die technische Teamfreigabe erfolgt nach bestandenem QA-Gate und manuellem Review auf dem exakten finalen Produkt-Commit; die formale Kundenabnahme durch den Dozenten bleibt bis zur ausdrücklichen Entscheidung **`pending_customer_acceptance`**.
