"""Dados simulados (mock) para o modo demo sem banco: histórico recente em 3 sensores."""
from datetime import timedelta

from sensor_gateway.signals import agora_utc, gerar

from .service import ingerir
from .store import Store

# (sensor, cenário, minutos de histórico, minutos atrás em que termina, posição do pico de chuva)
CENARIOS_DEMO = (
    ("FLD-001", "moderada", 150, 0, 0.80),     # chuva moderada em curso -> atenção/alerta
    ("FLD-002", "chuva_forte", 150, 0, 0.88),  # chuva forte em curso -> emergência
    ("FLD-003", "normal", 150, 25, 0.50),      # sem transmitir há 25 min -> offline
)


def semear(store: Store) -> None:
    fim = agora_utc()
    for dev, cen, dur, atras, pico in CENARIOS_DEMO:
        inicio = fim - timedelta(minutes=dur + atras)
        for p in gerar(cen, dev, inicio, dur, pico_frac=pico):
            ingerir(store, p)
