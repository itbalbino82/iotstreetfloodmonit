"""Simulador de sensor + gateway. Envia telemetria por HTTP (REST) ao middleware.

O Gateway implementa *store-and-forward*: toda leitura entra primeiro num buffer local; a entrega é
tentada com recuo exponencial e o item só sai do buffer após confirmação (2xx). Combinado à
idempotência do servidor (device_id + ts), isso garante entrega "pelo menos uma vez" sem duplicar dados.

Exemplos:
  python -m sensor_gateway.simulator --url http://localhost:8000 --device FLD-001 --cenario chuva_forte --minutos 120
  python -m sensor_gateway.simulator --url https://<projeto>.vercel.app --api-key XXX --falhas nulos,duplicadas,rede
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import timedelta

from .signals import CENARIOS, agora_utc, gerar


class Gateway:
    def __init__(self, url: str, api_key: str | None = None, max_tentativas: int = 4, pausa_s: float = 0.5):
        self.url, self.api_key = url.rstrip("/") + "/api/v1/telemetria", api_key
        self.buffer: deque[dict] = deque()
        self.max_tentativas, self.pausa_s = max_tentativas, pausa_s
        self.enviadas = self.descartadas = 0
        self.rede_ok = True  # permite simular perda de conectividade

    def _post(self, p: dict) -> tuple[int, dict]:
        corpo = json.dumps({**p, "ts": p["ts"].isoformat()}, allow_nan=False).encode()
        h = {"Content-Type": "application/json", **({"X-API-Key": self.api_key} if self.api_key else {})}
        try:
            with urllib.request.urlopen(urllib.request.Request(self.url, corpo, h, "POST"), timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, {}

    def enfileirar(self, p: dict) -> None:
        self.buffer.append(p)

    def drenar(self) -> None:
        """Entrega o buffer em ordem. 5xx/erro de rede: mantém e tenta depois; 4xx: descarta (não adianta reenviar)."""
        espera = self.pausa_s
        while self.buffer and self.rede_ok:
            p = self.buffer[0]
            try:
                status, resp = self._post(p)
            except OSError:
                status, resp = 599, {}
            if 200 <= status < 300:
                self.buffer.popleft(); self.enviadas += 1
                print(f"  ok  {p['device_id']} {p['ts']:%H:%M:%S} nivel={p['nivel_agua_cm']} -> {resp.get('status')} {resp.get('estado', '')}")
                espera = self.pausa_s
            elif 400 <= status < 500:
                self.buffer.popleft(); self.descartadas += 1
                print(f"  DESCARTADA {p['ts']:%H:%M:%S} http={status}")
            else:
                print(f"  falha temporária http={status}; mantendo {len(self.buffer)} no buffer, recuo {espera:.1f}s")
                time.sleep(espera); espera = min(espera * 2, 8)
                if espera >= 8:
                    return


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://localhost:8000")
    ap.add_argument("--api-key")
    ap.add_argument("--device", default="FLD-001")
    ap.add_argument("--cenario", choices=CENARIOS, default="chuva_forte")
    ap.add_argument("--minutos", type=int, default=60, help="duração simulada (minutos de relógio simulado)")
    ap.add_argument("--passo-real", type=float, default=0.0, help="segundos reais entre leituras (0 = o mais rápido possível)")
    ap.add_argument("--atras", type=int, default=0, help="minutos antes de agora em que a série termina (simula sensor offline)")
    ap.add_argument("--pico", type=float, default=0.45, help="posição do pico de chuva na série (0–1)")
    ap.add_argument("--falhas", default="", help="lista: nulos,corrompidos,duplicadas,rede")
    a = ap.parse_args()
    falhas = set(filter(None, a.falhas.split(",")))

    gw = Gateway(a.url, a.api_key)
    inicio = agora_utc() - timedelta(minutes=a.minutos + a.atras)
    for i, p in enumerate(gerar(a.cenario, a.device, inicio, a.minutos, pico_frac=a.pico)):
        if "nulos" in falhas and i % 17 == 5:
            p["nivel_agua_cm"] = None            # leitura nula
        if "corrompidos" in falhas and i % 29 == 11:
            p["nivel_agua_cm"] = 9999.0          # fora da faixa física
        gw.rede_ok = not ("rede" in falhas and 20 <= i < 30)  # 10 leituras acumulam durante a queda do link
        gw.enfileirar(p)
        if "duplicadas" in falhas and i % 13 == 0:
            gw.enfileirar(dict(p))               # retransmissão duplicada
        gw.drenar()
        if a.passo_real:
            time.sleep(a.passo_real)
    gw.rede_ok = True
    gw.drenar()
    print(f"\nconcluído: enviadas={gw.enviadas} descartadas={gw.descartadas} pendentes={len(gw.buffer)}")


if __name__ == "__main__":
    main()
