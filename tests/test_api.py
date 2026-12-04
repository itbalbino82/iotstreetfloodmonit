from datetime import datetime, timedelta, timezone

NOW = datetime.now(timezone.utc).replace(microsecond=0)


def msg(seq=0, ts=None, **kw):
    base = {"device_id": "FLD-001", "seq": seq, "ts": (ts or NOW - timedelta(minutes=30) + timedelta(minutes=seq)).isoformat(),
            "nivel_agua_cm": 2.0, "chuva_mm": 0.0, "bateria_v": 3.9, "rssi_dbm": -90, "sensor_ok": True}
    return {**base, **kw}


def test_ingestao_e_idempotencia(client):
    assert client.post("/api/v1/telemetria", json=msg(0)).json()["status"] == "aceita"
    assert client.post("/api/v1/telemetria", json=msg(0)).json()["status"] == "duplicada"  # retransmissão


def test_dados_nulos_e_corrompidos_vao_para_quarentena(client):
    r = client.post("/api/v1/telemetria", json=msg(0, nivel_agua_cm=None))
    assert r.status_code == 202 and r.json()["status"] == "em_quarentena"
    r = client.post("/api/v1/telemetria", json=msg(1, nivel_agua_cm=9999))
    assert r.json()["motivo"] == "nivel_fora_da_faixa_fisica"
    assert client.post("/api/v1/telemetria", json=msg(2, nivel_agua_cm=None)).status_code == 202
    tipos = {a["tipo"] for a in client.get("/api/v1/alertas?abertos=true").json()}
    assert "FALHA" in tipos  # RN07: 3 inválidas consecutivas


def test_payload_malformado_422_e_dispositivo_desconhecido_404(client):
    assert client.post("/api/v1/telemetria", json=msg(0, nivel_agua_cm="abc")).status_code == 422
    assert client.post("/api/v1/telemetria", json={"device_id": "FLD-001"}).status_code == 422
    fut = NOW + timedelta(hours=2)
    assert client.post("/api/v1/telemetria", json=msg(0, ts=fut)).status_code == 422
    assert client.post("/api/v1/telemetria", json=msg(0, device_id="XXX-999")).status_code == 404


def test_api_key(client, monkeypatch):
    monkeypatch.setenv("INGEST_API_KEY", "segredo")
    assert client.post("/api/v1/telemetria", json=msg(0)).status_code == 401
    assert client.post("/api/v1/telemetria", json=msg(0), headers={"X-API-Key": "segredo"}).status_code == 202


def test_ciclo_completo_de_alerta_com_subida_e_recuo(client):
    niveis = [2, 4, 8, 12, 18, 26, 34, 42, 30, 20, 12, 6, 3, 2, 2, 2]
    for i, n in enumerate(niveis):
        client.post("/api/v1/telemetria", json=msg(i, nivel_agua_cm=n))
    hist = client.get("/api/v1/alertas").json()
    sev = [a["severidade"] for a in sorted(hist, key=lambda a: a["aberto_em"]) if a["tipo"] == "NIVEL"]
    assert "EMERGENCIA" in sev and sev[0] == "ATENCAO"
    assert client.get("/api/v1/alertas?abertos=true").json() == []  # tudo encerrado ao normalizar


def test_watchdog_marca_offline_e_leitura_encerra(client):
    client.post("/api/v1/telemetria", json=msg(0, ts=NOW - timedelta(minutes=10)))
    off = client.post("/api/v1/watchdog").json()["offline"]
    assert "FLD-001" in off and "FLD-002" in off  # FLD-002 nunca transmitiu
    assert any(a["tipo"] == "OFFLINE" for a in client.get("/api/v1/alertas?abertos=true").json())
    client.post("/api/v1/telemetria", json=msg(1, ts=NOW))
    abertos = [a for a in client.get("/api/v1/alertas?abertos=true").json() if a["device_id"] == "FLD-001"]
    assert not any(a["tipo"] == "OFFLINE" for a in abertos)


def test_paginas_html(client):
    client.post("/api/v1/telemetria", json=msg(0))
    for u in ("/", "/alertas", "/sensor/FLD-001", "/api/v1/health"):
        assert client.get(u).status_code == 200
    assert client.get("/sensor/NAOEXISTE").status_code == 404
