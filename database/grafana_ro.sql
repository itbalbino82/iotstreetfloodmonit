-- Papel somente leitura para o Grafana. Troque __SENHA__ antes de executar (SQL Editor do Supabase).
create role grafana_ro login password '__SENHA__';
grant usage on schema public to grafana_ro;
grant select on dispositivos, leituras, alertas to grafana_ro;
-- RLS está habilitado nas tabelas: o Grafana precisa de política explícita de leitura
create policy grafana_ro_select on dispositivos for select to grafana_ro using (true);
create policy grafana_ro_select on leituras     for select to grafana_ro using (true);
create policy grafana_ro_select on alertas      for select to grafana_ro using (true);
