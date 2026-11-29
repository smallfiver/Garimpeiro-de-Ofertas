from nota import Sinais, avaliar


def test_poucos_ads_e_muitos_dias_e_forte():
    r = avaliar(Sinais(ads=6, dias=40, tem_vsl=True, trafego=120_000))
    assert r.nota == "A+" and r.veredito == "modelar agora"


def test_muitos_ads_e_poucos_dias_e_teste():
    r = avaliar(Sinais(ads=45, dias=5))
    assert r.nota == "C" and any("teste" in m for m in r.motivos)


def test_sem_vsl_derruba():
    assert avaliar(Sinais(ads=8, dias=20, tem_vsl=False)).nota == "C"


def test_escala_soma_ponto():
    sem = avaliar(Sinais(ads=30, dias=12))
    com = avaliar(Sinais(ads=30, dias=12, ads_antes=15))
    assert com.pontos == sem.pontos + 1


def test_sem_vsl_confirmada_no_maximo_b():
    r = avaliar(Sinais(ads=2, dias=600))
    assert r.nota == "B" and r.veredito == "observar"


def test_trafego_baixo_tira_ponto():
    assert avaliar(Sinais(ads=8, dias=20, trafego=5_000)).pontos == 2


def test_loja_sem_vsl_e_descartada():
    r = avaliar(Sinais(ads=1, dias=500, loja=True))
    assert r.nota == "C" and r.veredito == "descartar"


def test_loja_e_sempre_descartada():
    r = avaliar(Sinais(ads=6, dias=40, tem_vsl=True, trafego=120_000, loja=True))
    assert r.veredito == "descartar"
