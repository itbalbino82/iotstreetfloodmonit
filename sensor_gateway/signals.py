"""Gerador de sinais simulados de um sensor de nível de via (ultrassônico) + pluviômetro basculante."""
from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone
from typing import Iterator

CENARIOS = ("normal", "moderada", "chuva_forte")


def gerar(cenario: str, device_id: str, inicio: datetime, minutos: int, intervalo_s: int = 60,
          seq0: int = 0, seed: int = 7, pico_frac: float = 0.45) -> Iterator[dict]:
    """Produz payloads de telemetria em passos de `intervalo_s`, começando em `inicio` (UTC)."""
    if cenario not in CENARIOS:
        raise ValueError(f"cenário inválido: {cenario} (use {CENARIOS})")
    rnd = random.Random(f"{seed}-{device_id}-{cenario}")
    escala = {"normal": 0.0, "moderada": 0.45, "chuva_forte": 1.0}[cenario]
    nivel, bateria = 1.0, 3.95
    pico = minutos * pico_frac
    passos = int(minutos * 60 / intervalo_s)
    for i in range(passos):
        t = i * intervalo_s / 60  # minutos desde o início
        chuva_min = escala * 0.9 * math.exp(-((t - pico) ** 2) / (2 * (minutos * 0.11) ** 2))
        chuva = max(0.0, chuva_min * intervalo_s / 60 + rnd.gauss(0, 0.01)) if escala else 0.0
        chuva = round(chuva / 0.2) * 0.2  # resolução do pluviômetro basculante: 0,2 mm/pulso
        nivel = max(0.0, nivel + 1.5 * chuva - 0.025 * nivel * intervalo_s / 60)
        bateria -= 0.00004
        yield {
            "device_id": device_id,
            "seq": seq0 + i,
            "ts": inicio + timedelta(seconds=i * intervalo_s),
            "nivel_agua_cm": round(nivel + rnd.gauss(0, 0.25), 2),
            "chuva_mm": round(chuva, 1),
            "bateria_v": round(bateria, 3),
            "rssi_dbm": int(-92 + rnd.gauss(0, 3)),
            "sensor_ok": True,
        }


def agora_utc() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)
