# IoT Street Flood Monitor

Monitoramento e alertas de enchentes em vias urbanas.


**Fluxo:** Sensor/Gateway → (MQTT local) → HTTPS REST → Middleware FastAPI → PostgreSQL (Supabase) → Web (FastAPI+Jinja2) e Grafana.

| Pasta               | Camada                                                               | Onde executa            |
| ------------------- | -------------------------------------------------------------------- | ----------------------- |
| `sensor_gateway/` | Simulador de sensor + gateway (store-and-forward), gerador de sinais | local / campo           |
| `middleware/`     | API de telemetria, regras RN01–RN08, alertas, persistência         | Vercel                  |
| `webapp/`         | Páginas web (painel, sensor, alertas)                               | Vercel (mesma função) |
| `database/`       | `schema.sql`, `seed.sql`, `grafana_ro.sql`                     | Supabase                |
| `grafana/`        | Datasource e painel provisionados como código                       | Grafana Cloud ou local  |
| `docs/`           | Diagrama (`arquitetura.drawio`), gerador do documento              | —                      |

## Executar localmente

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest                                   # 14 testes (memória)
uvicorn webapp.main:app --reload         # sem DATABASE_URL: modo demo com dados simulados
```

Com banco real: `psql "$DATABASE_URL" -f database/schema.sql -f database/seed.sql`, defina `DATABASE_URL` e rode
`python -m sensor_gateway.simulator --url http://localhost:8000 --device FLD-002 --cenario chuva_forte --pico 0.88 --falhas nulos,duplicadas`.
Testes contra PostgreSQL: `TEST_DATABASE_URL=postgresql://... pytest`.

## Implantação (um único projeto Vercel)

1. Supabase: execute `database/schema.sql`, `database/seed.sql` e `database/grafana_ro.sql` (troque `__SENHA__`).
2. Vercel → Environment Variables: `DATABASE_URL` (pooler, porta 6543), `INGEST_API_KEY`, `WATCHDOG_TOKEN`, opcional `WEBHOOK_URL`.
3. `git push` na `main` (ou `vercel deploy`). `api/index.py` + `vercel.json` expõem a aplicação inteira.
4. Grafana: `grafana/provisioning` e `grafana/dashboards` (variáveis `GRAFANA_PG_HOST/DB/USER/PASSWORD/SSLMODE`).
   Para regenerar o painel: `python grafana/build_dashboard.py`.
5. Offline (RN05): avaliado a cada consulta ao painel; para varredura periódica chame `POST /api/v1/watchdog` com o header `X-Watchdog-Token`.

## Regenerar o documento

`python docs/build_doc.py` (requer `python-docx`, `pymupdf`, LibreOffice) e `python docs/diagram.py`.
