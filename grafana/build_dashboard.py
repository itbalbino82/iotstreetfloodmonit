"""Gera grafana/dashboards/flood-monitor.json (rode: python grafana/build_dashboard.py)."""
import json
from pathlib import Path

DS = {"type": "grafana-postgresql-datasource", "uid": "flood-pg"}
DEV = "device_id IN (${device:singlequote})"
LEVEL_THRESH = {"mode": "absolute", "steps": [
    {"color": "green", "value": None}, {"color": "#d97706", "value": 10},
    {"color": "#ea580c", "value": 25}, {"color": "red", "value": 40}]}


def q(sql, fmt="time_series"):
    return [{"refId": "A", "datasource": DS, "format": fmt, "rawQuery": True, "editorMode": "code", "rawSql": sql}]


def panel(i, title, typ, x, y, w, h, sql, fmt="time_series", unit=None, thresholds=None, options=None,
          custom=None, overrides=None, desc=None):
    d = {"defaults": {**({"unit": unit} if unit else {}), **({"thresholds": thresholds} if thresholds else {}),
                      **({"custom": custom} if custom else {})}, "overrides": overrides or []}
    if title.startswith("Bateria"):
        d["defaults"].update({"min": 3.0, "max": 4.3, "decimals": 2})
    if typ == "bargauge":
        d["defaults"].update({"min": 0, "max": 50})
    return {"id": i, "title": title, "type": typ, "datasource": DS, "gridPos": {"x": x, "y": y, "w": w, "h": h},
            "targets": q(sql, fmt), "fieldConfig": d, "options": options or {}, **({"description": desc} if desc else {})}


panels = [
    panel(1, "Alertas ativos", "stat", 0, 0, 4, 4,
          "SELECT count(*) AS \"alertas\" FROM alertas WHERE fechado_em IS NULL", "table",
          thresholds={"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "orange", "value": 1}, {"color": "red", "value": 3}]},
          options={"colorMode": "background", "graphMode": "none"}),
    panel(2, "Em emergência", "stat", 4, 0, 4, 4,
          "SELECT count(*) AS \"emergência\" FROM alertas WHERE fechado_em IS NULL AND severidade='EMERGENCIA'", "table",
          thresholds={"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "red", "value": 1}]},
          options={"colorMode": "background", "graphMode": "none"}),
    panel(3, "Sensores offline (RN05)", "stat", 8, 0, 4, 4,
          "SELECT count(*) AS \"offline\" FROM dispositivos d WHERE ativo AND coalesce((SELECT max(ts) FROM leituras l "
          "WHERE l.device_id=d.id), 'epoch') < now() - (d.intervalo_s*3 || ' seconds')::interval", "table",
          thresholds={"mode": "absolute", "steps": [{"color": "green", "value": None}, {"color": "purple", "value": 1}]},
          options={"colorMode": "background", "graphMode": "none"}),
    panel(4, "Qualidade dos dados (1 h)", "stat", 12, 0, 4, 4,
          "SELECT 100.0*avg(valida::int) AS \"leituras válidas\" FROM leituras WHERE ts > now() - interval '1 hour'", "table",
          unit="percent", thresholds={"mode": "absolute", "steps": [{"color": "red", "value": None}, {"color": "orange", "value": 90}, {"color": "green", "value": 98}]},
          options={"colorMode": "value", "graphMode": "none"}),
    panel(5, "Nível atual por sensor", "bargauge", 16, 0, 8, 4,
          f"SELECT DISTINCT ON (device_id) device_id AS metric, nivel_agua_cm AS \"cm\" FROM leituras "
          f"WHERE valida AND {DEV} ORDER BY device_id, ts DESC", "table", unit="suffix: cm", thresholds=LEVEL_THRESH,
          options={"orientation": "horizontal", "displayMode": "gradient", "showUnfilled": True,
                   "reduceOptions": {"values": True, "calcs": [], "fields": "/^cm$/"}},
          custom=None),
    panel(6, "Nível da água (cm) — limiares RN01–RN03", "timeseries", 0, 4, 16, 9,
          f"SELECT ts AS time, device_id AS metric, nivel_agua_cm AS value FROM leituras "
          f"WHERE $__timeFilter(ts) AND valida AND {DEV} ORDER BY 1", unit="suffix: cm", thresholds=LEVEL_THRESH,
          custom={"drawStyle": "line", "lineWidth": 2, "fillOpacity": 8, "showPoints": "never", "spanNulls": 300000,
                  "thresholdsStyle": {"mode": "line+area"}}, options={"legend": {"displayMode": "table", "placement": "bottom", "calcs": ["lastNotNull", "max"]}},
          desc="Linhas tracejadas: atenção 10 cm, alerta 25 cm, emergência 40 cm."),
    panel(7, "Chuva acumulada (mm / 5 min)", "timeseries", 16, 4, 8, 9,
          f"SELECT $__timeGroupAlias(ts,'5m'), device_id AS metric, sum(chuva_mm) AS value FROM leituras "
          f"WHERE $__timeFilter(ts) AND valida AND {DEV} GROUP BY 1,2 ORDER BY 1", unit="lengthmm",
          custom={"drawStyle": "bars", "fillOpacity": 60}),
    panel(8, "Alertas ativos", "table", 0, 13, 16, 7,
          "SELECT severidade AS \"Severidade\", device_id AS \"Sensor\", tipo AS \"Tipo\", regra AS \"Regra\", mensagem AS \"Mensagem\", "
          "aberto_em AS \"Desde\" FROM alertas WHERE fechado_em IS NULL ORDER BY aberto_em DESC", "table",
          overrides=[{"matcher": {"id": "byName", "options": "Severidade"}, "properties": [
              {"id": "custom.cellOptions", "value": {"type": "color-background"}},
              {"id": "mappings", "value": [{"type": "value", "options": {
                  "EMERGENCIA": {"color": "red", "index": 0}, "ALERTA": {"color": "orange", "index": 1},
                  "ATENCAO": {"color": "yellow", "index": 2}, "OFFLINE": {"color": "purple", "index": 3},
                  "FALHA": {"color": "purple", "index": 4}, "MANUTENCAO": {"color": "blue", "index": 5}}}]}]}]),
    panel(9, "Bateria dos sensores (V) — RN06", "timeseries", 16, 13, 8, 7,
          f"SELECT ts AS time, device_id AS metric, bateria_v AS value FROM leituras WHERE $__timeFilter(ts) AND {DEV} ORDER BY 1",
          unit="volt", thresholds={"mode": "absolute", "steps": [{"color": "red", "value": None}, {"color": "green", "value": 3.5}]},
          custom={"thresholdsStyle": {"mode": "line"}, "lineWidth": 2, "showPoints": "never", "spanNulls": 300000}),
    panel(10, "Leituras em quarentena (dados nulos/corrompidos)", "table", 0, 20, 24, 6,
          f"SELECT ts AS \"Hora\", device_id AS \"Sensor\", nivel_agua_cm AS \"Nível\", motivo_invalida AS \"Motivo\" FROM leituras "
          f"WHERE NOT valida AND $__timeFilter(ts) AND {DEV} ORDER BY ts DESC LIMIT 50", "table"),
]

dash = {
    "uid": "flood-monitor", "title": "IoT Street Flood Monitor", "tags": ["iot", "enchentes"], "timezone": "browser",
    "schemaVersion": 39, "version": 1, "refresh": "30s", "time": {"from": "now-3h", "to": "now"},
    "templating": {"list": [{
        "name": "device", "label": "Sensor", "type": "query", "datasource": DS, "multi": True, "includeAll": True,
        "refresh": 1, "query": "SELECT id FROM dispositivos WHERE ativo ORDER BY id", "current": {"selected": True, "text": "All", "value": "$__all"},
    }]},
    "panels": panels,
}
out = Path(__file__).parent / "dashboards" / "flood-monitor.json"
out.write_text(json.dumps(dash, indent=2, ensure_ascii=False))
print("escrito", out)
