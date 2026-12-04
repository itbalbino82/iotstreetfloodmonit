"""Configuração por variáveis de ambiente (12-factor)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Limites:
    """Limiares das regras de negócio. Pontos de partida, a calibrar com dados históricos."""

    atencao_cm: float = 10.0
    alerta_cm: float = 25.0
    emergencia_cm: float = 40.0
    histerese_cm: float = 3.0
    subida_rapida_cm_10min: float = 5.0
    pre_alerta_subida_cm_10min: float = 3.0
    chuva_intensa_mm_h: float = 30.0
    nivel_min_fisico_cm: float = -5.0
    nivel_max_fisico_cm: float = 300.0
    chuva_max_fisica_mm: float = 50.0  # por intervalo de leitura
    bateria_baixa_v: float = 3.5
    rssi_fraco_dbm: int = -110
    offline_fator: int = 3  # offline = sem dados por > fator × intervalo nominal
    falhas_consecutivas: int = 3
    janela_taxa_s: int = 600
    janela_chuva_s: int = 900


LIMITES = Limites()


def database_url() -> str | None:
    return os.getenv("DATABASE_URL") or None


def ingest_api_key() -> str | None:
    return os.getenv("INGEST_API_KEY") or None


def watchdog_token() -> str | None:
    return os.getenv("WATCHDOG_TOKEN") or None


def webhook_url() -> str | None:
    return os.getenv("WEBHOOK_URL") or None


def demo_seed() -> bool:
    default = "0" if database_url() else "1"
    return os.getenv("DEMO_SEED", default) == "1"
