"""Aplicação ASGI: API de telemetria (middleware) + páginas web, em um único serviço FastAPI."""
from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from middleware import config, service
from middleware.api import router as api_router
from middleware.store import MemoryStore, get_store

from .charts import grafico_svg, sparkline_svg

TZ = ZoneInfo("America/Sao_Paulo")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["hora"] = lambda d: d.astimezone(TZ).strftime("%d/%m %H:%M") if d else "—"
templates.env.filters["hms"] = lambda d: d.astimezone(TZ).strftime("%H:%M:%S") if d else "—"
ROTULOS = {"NORMAL": "Normal", "ATENCAO": "Atenção", "ALERTA": "Alerta", "EMERGENCIA": "Emergência",
           "OFFLINE": "Sensor offline", "FALHA": "Sensor com falha", "MANUTENCAO": "Manutenção", "NIVEL": "Nível"}
templates.env.filters["rotulo"] = lambda s: ROTULOS.get(s, s)


@asynccontextmanager
async def lifespan(_: FastAPI):
    store = get_store()
    if isinstance(store, MemoryStore) and config.demo_seed():
        from middleware.demo import semear

        semear(store)
    yield


app = FastAPI(title="IoT Street Flood Monitor", version="1.0.0", lifespan=lifespan,
              description="Monitoramento e alertas de enchentes em vias urbanas — protótipo.")
app.include_router(api_router)


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def dashboard(request: Request):
    store = get_store()
    devs = service.estado_dispositivos(store)
    desde = datetime.now(timezone.utc) - timedelta(minutes=120)
    for d in devs:
        pts = [(r["ts"], r["nivel_agua_cm"]) for r in store.leituras(d["id"], desde)
               if r["valida"] and r["nivel_agua_cm"] is not None]
        d["spark"] = sparkline_svg(pts)
    contagem = {k: sum(1 for d in devs if d["situacao"] == k) for k in ROTULOS if k not in ("MANUTENCAO", "NIVEL")}
    return templates.TemplateResponse(request, "dashboard.html", {
        "devs": devs, "contagem": contagem, "abertos": store.alertas_abertos(), "agora": datetime.now(timezone.utc)})


@app.get("/sensor/{device_id}", response_class=HTMLResponse, include_in_schema=False)
def sensor(request: Request, device_id: str, minutos: int = 180):
    store = get_store()
    d = next((x for x in service.estado_dispositivos(store) if x["id"] == device_id), None)
    if not d:
        raise HTTPException(404, "dispositivo não encontrado")
    rows = store.leituras(device_id, datetime.now(timezone.utc) - timedelta(minutes=minutos))
    pts = [(r["ts"], r["nivel_agua_cm"]) for r in rows if r["valida"] and r["nivel_agua_cm"] is not None]
    alertas = [a for a in store.alertas(200) if a["device_id"] == device_id][:15]
    return templates.TemplateResponse(request, "sensor.html", {
        "d": d, "grafico": grafico_svg(pts), "leituras": rows[-12:][::-1], "alertas": alertas, "minutos": minutos})


@app.get("/alertas", response_class=HTMLResponse, include_in_schema=False)
def alertas(request: Request):
    store = get_store()
    nomes = {d["id"]: d["nome"] for d in store.dispositivos()}
    return templates.TemplateResponse(request, "alertas.html", {"alertas": store.alertas(100), "nomes": nomes})
