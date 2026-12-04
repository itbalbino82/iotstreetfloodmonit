"""Regras de negócio automáticas (funções puras, sem I/O) — RN01 a RN08 do documento."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from .config import LIMITES, Limites

ESTADOS = ["NORMAL", "ATENCAO", "ALERTA", "EMERGENCIA"]


def rank(estado: str) -> int:
    return ESTADOS.index(estado)


def validar_leitura(nivel, chuva, bateria, sensor_ok: bool, L: Limites = LIMITES) -> str | None:
    """Verificação de validade física. Retorna o motivo da invalidação ou None se válida."""
    if not sensor_ok:
        return "sensor_reportou_falha"
    if nivel is None or not math.isfinite(nivel):
        return "nivel_nulo_ou_nao_numerico"
    if not (L.nivel_min_fisico_cm <= nivel <= L.nivel_max_fisico_cm):
        return "nivel_fora_da_faixa_fisica"
    if chuva is not None and (not math.isfinite(chuva) or chuva < 0 or chuva > L.chuva_max_fisica_mm):
        return "chuva_fora_da_faixa_fisica"
    if bateria is not None and (not math.isfinite(bateria) or not (2.0 <= bateria <= 5.5)):
        return "bateria_fora_da_faixa_fisica"
    return None


def taxa_subida_cm_10min(janela: list[tuple[datetime, float]], L: Limites = LIMITES) -> float:
    """Taxa de variação do nível normalizada para 10 min. Exige >= 2 min de histórico."""
    if len(janela) < 2:
        return 0.0
    (t0, n0), (t1, n1) = janela[0], janela[-1]
    span = (t1 - t0).total_seconds()
    if span < 120:
        return 0.0
    return (n1 - n0) * (L.janela_taxa_s / span)


def chuva_mm_h(janela: list[tuple[datetime, float]], L: Limites = LIMITES) -> float:
    """Intensidade estimada: acumulado dos últimos 15 min extrapolado para 1 h."""
    return sum(v for _, v in janela) * (3600 / L.janela_chuva_s)


def classificar_nivel(nivel: float, taxa: float, chuva_h: float, anterior: str = "NORMAL",
                      L: Limites = LIMITES) -> tuple[str, str | None]:
    """RN01–RN04 + RN08 (histerese). Retorna (estado, regra que determinou o estado)."""

    # RN08: a escalada por taxa de subida é "travada" — uma vez em EMERGENCIA, só relaxa quando o nível recua
    limiar_taxa = 0.0 if anterior == "EMERGENCIA" else L.subida_rapida_cm_10min

    def bruto(n: float) -> tuple[str, str | None]:
        if n >= L.emergencia_cm or (n >= L.alerta_cm and taxa >= limiar_taxa):
            return "EMERGENCIA", "RN03"
        if n >= L.alerta_cm:
            return "ALERTA", "RN02"
        if n >= L.atencao_cm:
            return "ATENCAO", "RN01"
        if chuva_h >= L.chuva_intensa_mm_h and taxa >= L.pre_alerta_subida_cm_10min:
            return "ATENCAO", "RN04"
        return "NORMAL", None

    estado, regra = bruto(nivel)
    if rank(estado) < rank(anterior):  # RN08: só desce se cair `histerese` abaixo do limiar
        folgado, regra_f = bruto(nivel + L.histerese_cm)
        if rank(folgado) > rank(estado):
            alvo = folgado if rank(folgado) <= rank(anterior) else anterior
            return alvo, regra_f
    return estado, regra


def sensor_offline(ultima_leitura: datetime | None, agora: datetime, intervalo_s: int,
                   L: Limites = LIMITES) -> bool:
    """RN05."""
    if ultima_leitura is None:
        return True
    return agora - ultima_leitura > timedelta(seconds=intervalo_s * L.offline_fator)


def precisa_manutencao(bateria: float | None, rssi: int | None, L: Limites = LIMITES) -> str | None:
    """RN06."""
    motivos = []
    if bateria is not None and bateria < L.bateria_baixa_v:
        motivos.append(f"bateria {bateria:.2f} V < {L.bateria_baixa_v} V")
    if rssi is not None and rssi < L.rssi_fraco_dbm:
        motivos.append(f"sinal {rssi} dBm < {L.rssi_fraco_dbm} dBm")
    return "; ".join(motivos) or None


def sensor_com_falha(ultimas_validas: list[bool], L: Limites = LIMITES) -> bool:
    """RN07: N leituras consecutivas inválidas (da mais antiga para a mais recente)."""
    n = L.falhas_consecutivas
    return len(ultimas_validas) >= n and not any(ultimas_validas[-n:])
