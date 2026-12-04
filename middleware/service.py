"""Orquestra a ingestão: validação -> persistência idempotente -> regras -> alertas."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from . import rules
from .config import LIMITES
from .notifier import notificar
from .store import Store

SEV_NOTIFICA = {"ALERTA", "EMERGENCIA", "OFFLINE", "FALHA", "MANUTENCAO"}


def _conciliar(store: Store, device_id: str, tipo: str, severidade: str | None, regra: str | None,
               mensagem: str, quando: datetime) -> None:
    """Mantém no máximo 1 alerta aberto por (dispositivo, tipo); abre/troca/fecha conforme a severidade."""
    aberto = store.alerta_aberto(device_id, tipo)
    if aberto and aberto["severidade"] == severidade:
        return
    if aberto:
        store.fechar_alerta(aberto["id"], quando)
    if severidade:
        novo = store.abrir_alerta({"device_id": device_id, "tipo": tipo, "regra": regra,
                                   "severidade": severidade, "mensagem": mensagem, "aberto_em": quando})
        if severidade in SEV_NOTIFICA and notificar(novo):
            store.marcar_notificado(novo["id"])


def ingerir(store: Store, p: dict) -> dict:
    """p: dict com device_id, seq, ts (datetime aware) e medições opcionais. Retorna resumo do processamento."""
    L = LIMITES
    motivo = rules.validar_leitura(p.get("nivel_agua_cm"), p.get("chuva_mm"), p.get("bateria_v"),
                                   p.get("sensor_ok", True))
    reg = {**p, "valida": motivo is None, "motivo_invalida": motivo}
    if not store.add_leitura(reg):
        return {"status": "duplicada"}  # retransmissão: idempotente

    dev, ts = p["device_id"], p["ts"]
    hist = store.leituras(dev, ts - timedelta(seconds=max(L.janela_taxa_s, L.janela_chuva_s) + 60))
    hist = [h for h in hist if h["ts"] <= ts]

    # RN07 — falha de sensor (leituras inválidas consecutivas)
    ultimas = [bool(h["valida"]) for h in hist][-L.falhas_consecutivas:]
    if rules.sensor_com_falha(ultimas):
        _conciliar(store, dev, "FALHA", "FALHA", "RN07",
                   f"{L.falhas_consecutivas} leituras inválidas consecutivas ({motivo})", ts)
    elif motivo is None:
        _conciliar(store, dev, "FALHA", None, None, "", ts)

    # RN05 — voltou a transmitir: encerra alerta de offline
    _conciliar(store, dev, "OFFLINE", None, None, "", ts)

    if motivo is not None:
        return {"status": "em_quarentena", "motivo": motivo}

    # RN06 — manutenção
    manut = rules.precisa_manutencao(p.get("bateria_v"), p.get("rssi_dbm"))
    _conciliar(store, dev, "MANUTENCAO", "MANUTENCAO" if manut else None, "RN06", manut or "", ts)

    # RN01–RN04 e RN08 — nível
    validas = [h for h in hist if h["valida"] and h.get("nivel_agua_cm") is not None]
    jan_nivel = [(h["ts"], h["nivel_agua_cm"]) for h in validas if h["ts"] >= ts - timedelta(seconds=L.janela_taxa_s)]
    jan_chuva = [(h["ts"], h["chuva_mm"]) for h in validas
                 if h["ts"] >= ts - timedelta(seconds=L.janela_chuva_s) and h.get("chuva_mm") is not None]
    taxa = rules.taxa_subida_cm_10min(jan_nivel)
    chuva_h = rules.chuva_mm_h(jan_chuva)
    aberto = store.alerta_aberto(dev, "NIVEL")
    anterior = aberto["severidade"] if aberto else "NORMAL"
    estado, regra = rules.classificar_nivel(p["nivel_agua_cm"], taxa, chuva_h, anterior)
    msg = (f"Nível {p['nivel_agua_cm']:.1f} cm; subida {taxa:+.1f} cm/10 min; chuva {chuva_h:.1f} mm/h"
           f" ({regra})") if regra else ""
    _conciliar(store, dev, "NIVEL", None if estado == "NORMAL" else estado, regra, msg, ts)
    return {"status": "aceita", "estado": estado, "taxa_subida_cm_10min": round(taxa, 2),
            "chuva_mm_h": round(chuva_h, 1)}


def watchdog(store: Store, agora: datetime | None = None) -> list[str]:
    """RN05 — detecta sensores sem telemetria. Retorna os dispositivos marcados como offline."""
    agora = agora or datetime.now(timezone.utc)
    offline = []
    for d in store.dispositivos():
        ult = store.ultima_leitura(d["id"])
        if rules.sensor_offline(ult["ts"] if ult else None, agora, d["intervalo_s"]):
            offline.append(d["id"])
            _conciliar(store, d["id"], "OFFLINE", "OFFLINE", "RN05",
                       f"Sem telemetria por mais de {LIMITES.offline_fator} × {d['intervalo_s']} s", agora)
    return offline


def estado_dispositivos(store: Store, agora: datetime | None = None) -> list[dict]:
    """Visão consolidada por dispositivo para dashboard/API."""
    agora = agora or datetime.now(timezone.utc)
    watchdog(store, agora)
    abertos = {}
    for a in store.alertas_abertos():
        abertos.setdefault(a["device_id"], {})[a["tipo"]] = a
    out = []
    for d in store.dispositivos():
        ult = store.ultima_leitura(d["id"])
        al = abertos.get(d["id"], {})
        nivel = al.get("NIVEL")
        estado = nivel["severidade"] if nivel else "NORMAL"
        if "OFFLINE" in al:
            situacao = "OFFLINE"
        elif "FALHA" in al:
            situacao = "FALHA"
        else:
            situacao = estado
        out.append({**d, "ultima": ult, "estado_nivel": estado, "situacao": situacao,
                    "alertas_abertos": sorted(al)})
    return out
