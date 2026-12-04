"""Notificações. Protótipo: log estruturado + webhook opcional (melhor esforço, sem bloquear a ingestão)."""
import json
import logging
import urllib.request

from .config import webhook_url

log = logging.getLogger("notificacao")


def notificar(alerta: dict) -> bool:
    msg = {k: str(alerta.get(k)) for k in ("device_id", "tipo", "regra", "severidade", "mensagem", "aberto_em")}
    log.warning("NOTIFICACAO %s", json.dumps(msg, ensure_ascii=False))
    url = webhook_url()
    if not url:
        return True  # canal simulado (log) considerado entregue
    try:
        req = urllib.request.Request(url, data=json.dumps(msg).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).close()
        return True
    except Exception as exc:  # falha de notificação nunca derruba a ingestão
        log.error("falha ao notificar via webhook: %s", exc)
        return False
