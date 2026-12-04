"""API REST de telemetria (camada de middleware)."""
from __future__ import annotations

import hmac
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from . import config, service
from .store import Store, get_store

router = APIRouter(prefix="/api/v1", tags=["telemetria"])


class Telemetria(BaseModel):
    device_id: str = Field(pattern=r"^[A-Za-z0-9_-]{3,32}$")
    seq: int = Field(ge=0)
    ts: datetime
    nivel_agua_cm: float | None = None
    chuva_mm: float | None = None
    bateria_v: float | None = None
    rssi_dbm: int | None = None
    sensor_ok: bool = True

    @field_validator("ts")
    @classmethod
    def _ts(cls, v: datetime) -> datetime:
        v = v if v.tzinfo else v.replace(tzinfo=timezone.utc)
        v = v.astimezone(timezone.utc)
        if v > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("timestamp no futuro (relógio do gateway desajustado?)")
        return v


def exigir_chave(x_api_key: str | None = Header(default=None)) -> None:
    esperada = config.ingest_api_key()
    if esperada and not (x_api_key and hmac.compare_digest(x_api_key, esperada)):
        raise HTTPException(401, "X-API-Key ausente ou inválida")


@router.post("/telemetria", status_code=202, dependencies=[Depends(exigir_chave)])
def receber(t: Telemetria, store: Store = Depends(get_store)):
    """Recebe uma leitura. Idempotente por (device_id, ts): retransmissões retornam `duplicada`."""
    if t.device_id not in {d["id"] for d in store.dispositivos()}:
        raise HTTPException(404, "dispositivo não cadastrado")
    return service.ingerir(store, t.model_dump())


@router.get("/dispositivos")
def dispositivos(store: Store = Depends(get_store)):
    return service.estado_dispositivos(store)


@router.get("/dispositivos/{device_id}/leituras")
def leituras(device_id: str, minutos: int = Query(180, ge=1, le=10080), store: Store = Depends(get_store)):
    desde = datetime.now(timezone.utc) - timedelta(minutes=minutos)
    return store.leituras(device_id, desde)


@router.get("/alertas")
def alertas(abertos: bool = False, limite: int = Query(100, ge=1, le=1000), store: Store = Depends(get_store)):
    return store.alertas_abertos() if abertos else store.alertas(limite)


@router.post("/watchdog")
def watchdog(x_watchdog_token: str | None = Header(default=None), store: Store = Depends(get_store)):
    """Disparado por agendador externo (Vercel Cron, GitHub Actions, pg_cron...) para detectar sensores offline."""
    esperado = config.watchdog_token()
    if esperado and not (x_watchdog_token and hmac.compare_digest(x_watchdog_token, esperado)):
        raise HTTPException(401, "token inválido")
    return {"offline": service.watchdog(store)}


@router.get("/health")
def health(store: Store = Depends(get_store)):
    store.dispositivos()
    return {"status": "ok", "armazenamento": type(store).__name__}
