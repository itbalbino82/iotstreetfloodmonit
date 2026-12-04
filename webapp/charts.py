"""Gráficos SVG gerados no servidor (sem JavaScript nem bibliotecas externas)."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from middleware.config import LIMITES as L

TZ = ZoneInfo("America/Sao_Paulo")
COR = {"atencao": "#d97706", "alerta": "#ea580c", "emergencia": "#dc2626", "linha": "#2563eb"}


def sparkline_svg(pts: list[tuple[datetime, float]], w: int = 220, h: int = 48) -> str:
    if len(pts) < 2:
        return f'<svg width="{w}" height="{h}"></svg>'
    ys = [p[1] for p in pts]
    lo, hi = min(0.0, min(ys)), max(L.atencao_cm, max(ys))
    n = len(pts) - 1
    xy = " ".join(f"{i / n * w:.1f},{h - 4 - (y - lo) / (hi - lo) * (h - 8):.1f}" for i, y in enumerate(ys))
    return (f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}"><polyline fill="none" stroke="{COR["linha"]}" '
            f'stroke-width="2" points="{xy}"/></svg>')


def grafico_svg(pts: list[tuple[datetime, float]], w: int = 760, h: int = 280) -> str:
    ml, mr, mt, mb = 48, 16, 12, 28
    if len(pts) < 2:
        return f'<svg width="{w}" height="{h}"><text x="20" y="40" fill="#64748b">Sem leituras válidas no período.</text></svg>'
    t0, t1 = pts[0][0].timestamp(), pts[-1][0].timestamp()
    ymax = max(L.emergencia_cm * 1.15, max(p[1] for p in pts) * 1.1)
    X = lambda t: ml + (t - t0) / (t1 - t0 or 1) * (w - ml - mr)
    Y = lambda v: mt + (1 - v / ymax) * (h - mt - mb)
    out = [f'<svg width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Arial" font-size="11">']
    for v in range(0, int(ymax) + 1, 10):
        out.append(f'<line x1="{ml}" x2="{w - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e2e8f0"/>'
                   f'<text x="{ml - 6}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#64748b">{v}</text>')
    for nome, v, c in (("Atenção", L.atencao_cm, COR["atencao"]), ("Alerta", L.alerta_cm, COR["alerta"]),
                       ("Emergência", L.emergencia_cm, COR["emergencia"])):
        out.append(f'<line x1="{ml}" x2="{w - mr}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{c}" stroke-dasharray="5 4"/>'
                   f'<text x="{w - mr - 4}" y="{Y(v) - 4:.1f}" text-anchor="end" fill="{c}">{nome} ({v:g} cm)</text>')
    poly = " ".join(f"{X(t.timestamp()):.1f},{Y(v):.1f}" for t, v in pts)
    out.append(f'<polyline fill="none" stroke="{COR["linha"]}" stroke-width="2" points="{poly}"/>')
    out.append(f'<text x="{ml}" y="{h - 8}" fill="#64748b">{pts[0][0].astimezone(TZ):%H:%M}</text>'
               f'<text x="{w - mr}" y="{h - 8}" text-anchor="end" fill="#64748b">{pts[-1][0].astimezone(TZ):%H:%M}</text>'
               f'<text x="12" y="{mt + 8}" fill="#64748b" transform="rotate(-90 12 {mt + 70})">nível (cm)</text></svg>')
    return "".join(out)
