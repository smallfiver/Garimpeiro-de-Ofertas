"""Nota da oferta pelas regras do dono (processo 01-garimpagem, 27/10/2026).

Função pura: recebe os sinais de UMA oferta (domínio) e devolve nota, veredito e motivos.
Limites marcados PENDENTE ainda precisam do OK do dono; mude só aqui.
"""
from dataclasses import dataclass, field

POUCOS_ADS = 10      # PENDENTE: "poucos criativos"
MUITOS_ADS = 20      # PENDENTE: "muitos criativos"
DIAS_FORTE = 16      # dono: poucos criativos e mais de 16 dias = dando dinheiro
DIAS_TESTE = 10      # dono: muitos criativos e menos de 10 dias = pode ser só teste
DIAS_VETERANA = 30   # PENDENTE: oferta muito antiga ganha ponto extra
TRAFEGO_BOM = 30_000
TRAFEGO_OTIMO = 100_000
CRESCIMENTO_ESCALA = 0.5  # +50% de anúncios desde a última coleta = escalando


@dataclass(frozen=True)
class Sinais:
    ads: int                          # anúncios ativos do domínio
    dias: float                       # dias no ar do anúncio ativo mais antigo
    tem_vsl: bool | None = None       # VTurb/vídeo na página (None = não conferido)
    tem_expert: bool | None = None    # expert humano real (None = não conferido)
    trafego: int | None = None        # visitas/mês, 3 meses (SimilarWeb/SemRush via Ninja)
    ads_antes: int | None = None      # contagem da coleta anterior (radar de escala)
    loja: bool = False                # página de e-commerce (carrinho, Nuvemshop, Shopify...)


@dataclass(frozen=True)
class Resultado:
    pontos: int
    nota: str
    veredito: str
    motivos: tuple[str, ...] = field(default_factory=tuple)


def _milhar(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def avaliar(s: Sinais) -> Resultado:
    if s.loja:
        return Resultado(0, "C", "descartar", ("loja/e-commerce, não é oferta de VSL",))
    pontos, motivos = 0, []

    if s.ads <= POUCOS_ADS and s.dias > DIAS_FORTE:
        pontos += 3
        motivos.append(f"poucos anúncios ({s.ads}) e {s.dias:g} dias no ar: sinal de lucro")
    elif s.ads >= MUITOS_ADS and s.dias < DIAS_TESTE:
        motivos.append(f"muitos anúncios ({s.ads}) e só {s.dias:g} dias: pode ser teste")
    elif s.dias > DIAS_FORTE:
        pontos += 2
        motivos.append(f"{s.dias:g} dias no ar com {s.ads} anúncios")
    elif s.dias >= DIAS_TESTE:
        pontos += 1
        motivos.append(f"{s.dias:g} dias no ar: ainda cedo")
    else:
        motivos.append(f"só {s.dias:g} dias no ar")

    if s.dias >= DIAS_VETERANA:
        pontos += 1
        motivos.append("oferta veterana (30+ dias)")

    if s.ads_antes and (s.ads - s.ads_antes) / s.ads_antes >= CRESCIMENTO_ESCALA:
        pontos += 1
        motivos.append(f"anúncios subiram de {s.ads_antes} para {s.ads}: escalando")

    if s.tem_vsl is True:
        pontos += 1
        motivos.append("funil com VSL")
    elif s.tem_vsl is False:
        pontos -= 2
        motivos.append("sem VSL na página (fora do modelo da empresa)")

    if s.tem_expert is True:
        pontos -= 1
        motivos.append("tem expert real: mais difícil de modelar")

    if s.trafego is not None:
        if s.trafego >= TRAFEGO_OTIMO:
            pontos += 2
            motivos.append(f"tráfego {_milhar(s.trafego)}: excelente")
        elif s.trafego >= TRAFEGO_BOM:
            pontos += 1
            motivos.append(f"tráfego {_milhar(s.trafego)}: bom")
        else:
            pontos -= 1
            motivos.append(f"tráfego {_milhar(s.trafego)}: baixo")

    nota = "A+" if pontos >= 6 else "A" if pontos >= 4 else "B" if pontos >= 2 else "C"
    if nota in ("A+", "A") and s.tem_vsl is not True:  # modelo da empresa é VSL: sem VSL confirmada, no máximo B
        nota = "B"
        motivos.append("VSL não confirmada: conferir a página antes de modelar")
    veredito = {"A+": "modelar agora", "A": "modelar", "B": "observar"}.get(nota, "descartar")
    return Resultado(pontos, nota, veredito, tuple(motivos))
