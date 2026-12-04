from datetime import datetime, timedelta, timezone

from middleware import rules

T0 = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


def test_limiares_escalonados():
    assert rules.classificar_nivel(5, 0, 0)[0] == "NORMAL"
    assert rules.classificar_nivel(10, 0, 0) == ("ATENCAO", "RN01")
    assert rules.classificar_nivel(25, 0, 0) == ("ALERTA", "RN02")
    assert rules.classificar_nivel(40, 0, 0) == ("EMERGENCIA", "RN03")


def test_rn03_ou_alerta_com_subida_rapida():
    assert rules.classificar_nivel(26, 6, 0) == ("EMERGENCIA", "RN03")


def test_rn04_pre_alerta_chuva_e_subida():
    assert rules.classificar_nivel(4, 3.5, 35) == ("ATENCAO", "RN04")
    assert rules.classificar_nivel(4, 3.5, 10)[0] == "NORMAL"


def test_rn08_histerese_evita_oscilacao():
    assert rules.classificar_nivel(24, 0, 0, "ALERTA")[0] == "ALERTA"   # dentro da folga de 3 cm
    assert rules.classificar_nivel(21.9, 0, 0, "ALERTA")[0] == "ATENCAO"
    assert rules.classificar_nivel(38, 0, 0, "EMERGENCIA")[0] == "EMERGENCIA"
    assert rules.classificar_nivel(30, 1, 0, "EMERGENCIA")[0] == "EMERGENCIA"  # trava de taxa
    assert rules.classificar_nivel(30, -1, 0, "EMERGENCIA")[0] == "ALERTA"


def test_taxa_exige_historico_minimo():
    assert rules.taxa_subida_cm_10min([(T0, 1.0), (T0 + timedelta(seconds=60), 9.0)]) == 0.0
    jan = [(T0, 10.0), (T0 + timedelta(minutes=5), 14.0)]
    assert rules.taxa_subida_cm_10min(jan) == 8.0


def test_validade_fisica():
    assert rules.validar_leitura(10.0, 0.2, 3.9, True) is None
    assert rules.validar_leitura(None, 0, 3.9, True) == "nivel_nulo_ou_nao_numerico"
    assert rules.validar_leitura(float("nan"), 0, 3.9, True) == "nivel_nulo_ou_nao_numerico"
    assert rules.validar_leitura(999, 0, 3.9, True) == "nivel_fora_da_faixa_fisica"
    assert rules.validar_leitura(10, -1, 3.9, True) == "chuva_fora_da_faixa_fisica"
    assert rules.validar_leitura(10, 0, 3.9, False) == "sensor_reportou_falha"


def test_offline_e_manutencao():
    assert rules.sensor_offline(T0, T0 + timedelta(seconds=181), 60)
    assert not rules.sensor_offline(T0, T0 + timedelta(seconds=120), 60)
    assert "bateria" in rules.precisa_manutencao(3.3, -90)
    assert rules.precisa_manutencao(3.9, -90) is None
