insert into dispositivos (id, nome, bairro, latitude, longitude, intervalo_s) values
 ('FLD-001','Av. Barão do Rio Branco – Centro','Centro',-21.7607,-43.3496,60),
 ('FLD-002','Córrego – Rua Principal','São Pedro',-21.7790,-43.3680,60),
 ('FLD-003','Passagem inferior – Av. Brasil','Mariano Procópio',-21.7480,-43.3720,60)
on conflict (id) do nothing;
