# HarborFlow – Exception Management für Transportaufträge (`client-03-harborflow`, `HF-V1`)

> **Course Notice / Sicherheitsgrenze:**  
> Synthetisches Lehrprojekt (HAW Hamburg, Kundenprojekt 03). Alle Kundendaten sind fiktiv; es werden **niemals** reale externe Benachrichtigungen versendet (`external_notification_sent: false`). Kunden-Filter und zusammengesetzte Schlüssel `(customer_id, order_id)` / `(customer_id, event_id)` sorgen für deterministische **Datentrennung**, ausdrücklich **keine** produktive Authentifizierung oder Autorisierung.

Eigenständiges drittes Kundenprodukt-Repository für **HarborFlow** (`HF-V1`), gesteuert über unsere bestehende zentrale Software Factory ([`mfadhilahm/agentic_ai_haw_2627`](https://github.com/mfadhilahm/agentic_ai_haw_2627)). Läuft vollständig deterministisch in Python **ohne** Laufzeitabhängigkeit zur Factory oder einem LLM.

---

## 1. Projektstruktur & Rollenverteilung

- **`data/` (unveränderliche Kundendaten, schreibgeschützt):**
  - `harborflow_orders.csv`, `carrier_events.jsonl`, `invalid_events.jsonl`, `customers.json`, `public_expected_HF_V1.json`, `DATA_DICTIONARY.md`, `SHA256SUMS.json`.
- **`harborflow/engine.py` (Agenten-Schreibbereich `allowed_write_prefixes: ["harborflow/"]`):**
  - Im Anfangscommit als `TODO_FACTORY_GENERATION`-Platzhalter angelegt; wird durch die zentrale Software Factory generiert.
- **`app.py`, `import_data.py`, `docs/`, `tests/test_harborflow_s9.py` (menschlich erstellt, außerhalb Agenten-Sandbox):**
  - `app.py`: Normative FastAPI-Endpunkte gemäß `API_CONTRACT.md` (`GET /health`, `POST /api/v1/import/orders`, `POST /api/v1/import/events`, `GET /api/v1/orders`, `GET /api/v1/exceptions`, `POST /api/v1/decisions`, `GET /api/v1/audit`).
  - `import_data.py`: Eigenständiges CSV-/JSONL-Import-CLI gegen die Batch-API (oder direkt gegen `harborflow.engine`).
  - `tests/test_harborflow_s9.py`: Unabhängige, menschlich vorbereitete Testsuite gegen `data/SHA256SUMS.json` und `data/public_expected_HF_V1.json` (auf dem Anfangs-Stub erwartungsgemäß **ROT**, nach Factory-Lieferung **GRÜN**).
  - [`docs/issue-01-session-09.md`](docs/issue-01-session-09.md): Fachliche Klärungsfragen (max. 5), explizite Annahmen & T9/T10-Scope.
  - [`docs/adr-01-vertical-slice.md`](docs/adr-01-vertical-slice.md): Kurzes ADR zu Datenwegen, `(customer_id, id)`-Eindeutigkeit, `(event_time, event_id)`-Sortierung & Persistenz-Entwurf.

---

## 2. Unabhängiger Start & Import ohne Factory/LLM (`HF-AC01`)

### 2.1 Installation (Python `>= 3.11`, getestet mit Python `3.12`)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2.2 API lokal starten (konfigurierbarer Port, Standard `8000`)

```powershell
python app.py --port 8000
# alternativ:
# $env:HARBORFLOW_PORT=8080; python app.py
```

### 2.3 Kundendaten (CSV + JSONL) über die Batch-API importieren & abfragen

```powershell
# 1. Aufträge (CSV) und Ereignisse (JSONL) importieren
python import_data.py --base-url http://127.0.0.1:8000

# 2. Health, Auftragszustand und HF-V1-Ausnahmen abfragen
curl.exe -s http://127.0.0.1:8000/health
curl.exe -s "http://127.0.0.1:8000/api/v1/orders?customer_id=NORD"
curl.exe -s "http://127.0.0.1:8000/api/v1/exceptions?customer_id=NORD"
```

---

## 3. Unabhängige automatisierte Produkttests (`tests/test_harborflow_s9.py`)

```powershell
python -m pytest tests/test_harborflow_s9.py -v
```

> **Hinweis zum Anfangscommit:** Solange `harborflow/engine.py` noch der `TODO_FACTORY_GENERATION`-Platzhalter ist, schlagen die fachlichen Tests erwartungsgemäß **ROT** fehl (HTTP `501` / `NotImplementedError`). Erst nach Lieferung durch die zentrale Software Factory wechseln alle Tests auf **GRÜN**.
