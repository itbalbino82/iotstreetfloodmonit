"""Camada de persistência: PostgreSQL (Supabase/RDS) ou memória (demo/testes)."""
from __future__ import annotations

import threading
from datetime import datetime
from typing import Protocol

DISPOSITIVOS_DEMO = [
    {"id": "FLD-001", "nome": "Av. Barão do Rio Branco – Centro", "bairro": "Centro",
     "latitude": -21.7607, "longitude": -43.3496, "intervalo_s": 60, "ativo": True},
    {"id": "FLD-002", "nome": "Córrego – Rua Principal", "bairro": "São Pedro",
     "latitude": -21.7790, "longitude": -43.3680, "intervalo_s": 60, "ativo": True},
    {"id": "FLD-003", "nome": "Passagem inferior – Av. Brasil", "bairro": "Mariano Procópio",
     "latitude": -21.7480, "longitude": -43.3720, "intervalo_s": 60, "ativo": True},
]


class Store(Protocol):
    def dispositivos(self) -> list[dict]: ...
    def add_leitura(self, r: dict) -> bool: ...
    def leituras(self, device_id: str, desde: datetime, limite: int = 5000) -> list[dict]: ...
    def ultima_leitura(self, device_id: str) -> dict | None: ...
    def alerta_aberto(self, device_id: str, tipo: str) -> dict | None: ...
    def alertas_abertos(self) -> list[dict]: ...
    def alertas(self, limite: int = 100) -> list[dict]: ...
    def abrir_alerta(self, a: dict) -> dict: ...
    def fechar_alerta(self, alerta_id: int, quando: datetime) -> None: ...
    def marcar_notificado(self, alerta_id: int) -> None: ...


class MemoryStore:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._disp = {d["id"]: dict(d) for d in DISPOSITIVOS_DEMO}
        self._leituras: dict[str, dict[datetime, dict]] = {k: {} for k in self._disp}
        self._alertas: list[dict] = []
        self._next = 1

    def dispositivos(self):
        return list(self._disp.values())

    def add_leitura(self, r):
        with self._lock:
            bucket = self._leituras[r["device_id"]]
            if r["ts"] in bucket:
                return False
            bucket[r["ts"]] = dict(r)
            return True

    def leituras(self, device_id, desde, limite=5000):
        with self._lock:
            rows = [v for t, v in sorted(self._leituras.get(device_id, {}).items()) if t >= desde]
        return rows[-limite:]

    def ultima_leitura(self, device_id):
        with self._lock:
            b = self._leituras.get(device_id, {})
            return dict(b[max(b)]) if b else None

    def alerta_aberto(self, device_id, tipo):
        for a in self._alertas:
            if a["device_id"] == device_id and a["tipo"] == tipo and a["fechado_em"] is None:
                return dict(a)
        return None

    def alertas_abertos(self):
        return [dict(a) for a in self._alertas if a["fechado_em"] is None]

    def alertas(self, limite=100):
        return [dict(a) for a in sorted(self._alertas, key=lambda a: a["aberto_em"], reverse=True)[:limite]]

    def abrir_alerta(self, a):
        with self._lock:
            row = {**a, "id": self._next, "fechado_em": None, "notificado": False}
            self._next += 1
            self._alertas.append(row)
            return dict(row)

    def fechar_alerta(self, alerta_id, quando):
        for a in self._alertas:
            if a["id"] == alerta_id:
                a["fechado_em"] = quando

    def marcar_notificado(self, alerta_id):
        for a in self._alertas:
            if a["id"] == alerta_id:
                a["notificado"] = True


class PgStore:
    """PostgreSQL via psycopg 3. Uma conexão curta por operação (adequado a serverless + pooler)."""

    def __init__(self, dsn: str) -> None:
        self.dsn = dsn

    def _q(self, sql: str, params=(), fetch: str | None = None):
        import psycopg
        from psycopg.rows import dict_row

        # prepare_threshold=None: compatível com o pooler em modo transação (Supavisor/pgbouncer)
        with psycopg.connect(self.dsn, autocommit=True, row_factory=dict_row,
                             prepare_threshold=None, connect_timeout=5) as con:
            cur = con.execute(sql, params)
            if fetch == "all":
                return cur.fetchall()
            if fetch == "one":
                return cur.fetchone()
            return cur.rowcount

    def dispositivos(self):
        return self._q("select * from dispositivos where ativo order by id", fetch="all")

    def add_leitura(self, r):
        n = self._q(
            """insert into leituras(device_id, seq, ts, nivel_agua_cm, chuva_mm, bateria_v, rssi_dbm,
                                    sensor_ok, valida, motivo_invalida)
               values (%(device_id)s, %(seq)s, %(ts)s, %(nivel_agua_cm)s, %(chuva_mm)s, %(bateria_v)s,
                       %(rssi_dbm)s, %(sensor_ok)s, %(valida)s, %(motivo_invalida)s)
               on conflict (device_id, ts) do nothing""", r)
        return n == 1

    def leituras(self, device_id, desde, limite=5000):
        rows = self._q(
            "select * from (select * from leituras where device_id=%s and ts>=%s order by ts desc limit %s) x"
            " order by ts", (device_id, desde, limite), fetch="all")
        return rows

    def ultima_leitura(self, device_id):
        return self._q("select * from leituras where device_id=%s order by ts desc limit 1",
                       (device_id,), fetch="one")

    def alerta_aberto(self, device_id, tipo):
        return self._q("select * from alertas where device_id=%s and tipo=%s and fechado_em is null limit 1",
                       (device_id, tipo), fetch="one")

    def alertas_abertos(self):
        return self._q("select * from alertas where fechado_em is null order by aberto_em desc", fetch="all")

    def alertas(self, limite=100):
        return self._q("select * from alertas order by aberto_em desc limit %s", (limite,), fetch="all")

    def abrir_alerta(self, a):
        return self._q(
            """insert into alertas(device_id, tipo, regra, severidade, mensagem, aberto_em)
               values (%(device_id)s, %(tipo)s, %(regra)s, %(severidade)s, %(mensagem)s, %(aberto_em)s)
               returning *""", a, fetch="one")

    def fechar_alerta(self, alerta_id, quando):
        self._q("update alertas set fechado_em=%s where id=%s", (quando, alerta_id))

    def marcar_notificado(self, alerta_id):
        self._q("update alertas set notificado=true where id=%s", (alerta_id,))


_store: Store | None = None


def get_store() -> Store:
    global _store
    if _store is None:
        from .config import database_url

        url = database_url()
        _store = PgStore(url) if url else MemoryStore()
    return _store


def set_store(s: Store | None) -> None:
    global _store
    _store = s
