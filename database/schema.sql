-- Esquema PostgreSQL (Supabase ou AWS RDS). Execute no SQL Editor do Supabase.
create table if not exists dispositivos (
  id          text primary key,
  nome        text not null,
  bairro      text,
  latitude    double precision,
  longitude   double precision,
  intervalo_s integer not null default 60,
  ativo       boolean not null default true
);

create table if not exists leituras (
  id              bigint generated always as identity primary key,
  device_id       text not null references dispositivos(id),
  seq             bigint not null,
  ts              timestamptz not null,                 -- instante de geração no sensor
  ingerido_em     timestamptz not null default now(),   -- instante de ingestão
  nivel_agua_cm   real,
  chuva_mm        real,
  bateria_v       real,
  rssi_dbm        integer,
  sensor_ok       boolean not null default true,
  valida          boolean not null default true,
  motivo_invalida text,
  unique (device_id, ts)                                -- idempotência de retransmissões
);
create index if not exists leituras_dev_ts on leituras (device_id, ts desc);

create table if not exists alertas (
  id         bigint generated always as identity primary key,
  device_id  text not null references dispositivos(id),
  tipo       text not null check (tipo in ('NIVEL','OFFLINE','FALHA','MANUTENCAO')),
  regra      text,
  severidade text not null,
  mensagem   text,
  aberto_em  timestamptz not null,
  fechado_em timestamptz,
  notificado boolean not null default false
);
create index if not exists alertas_abertos on alertas (device_id, tipo) where fechado_em is null;
create index if not exists alertas_aberto_em on alertas (aberto_em desc);

-- Segurança: no Supabase, tabelas do schema public ficam expostas via API REST (PostgREST) com a chave anon.
-- Habilitar RLS SEM políticas bloqueia esse acesso; a aplicação usa conexão Postgres direta (papel dono, ignora RLS).
alter table dispositivos enable row level security;
alter table leituras     enable row level security;
alter table alertas      enable row level security;
-- O papel somente leitura do Grafana é criado em database/grafana_ro.sql
