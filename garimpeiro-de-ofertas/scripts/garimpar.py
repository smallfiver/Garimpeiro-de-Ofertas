"""Garimpeiro de Ofertas: lê a Meta Ad Library num navegador de verdade e agrupa os anúncios por oferta (domínio).

Comandos:
  nichos   Radar de nichos: roda as palavras de cada nicho (nichos.json) e compara quantas ofertas fortes há em cada um.
           python -X utf8 garimpar.py nichos --pais BR [--nichos memoria,fe] [--rolagens 8]
  buscar   Ofertas de uma palavra-chave, agrupadas por domínio, com nota.
           python -X utf8 garimpar.py buscar --q "memória" --pais BR [--rolagens 30]
  dominio  Raio-x de uma oferta: conta os anúncios do domínio, lê a página (VTurb, checkout, quiz) e baixa os criativos.
           python -X utf8 garimpar.py dominio --dominio exemplo.com --pais BR [--trafego 45000] [--baixar 10]

Saída: pasta ./garimpo (ou --saida). Planilha: garimpo/ofertas.csv. Histórico (radar de escala): garimpo/historico.csv.
Regras da nota: scripts/nota.py. Não grava nada fora da pasta de saída.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import statistics
import subprocess
import sys
import urllib.request
from collections import defaultdict
from urllib.parse import parse_qs, quote, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nota import Sinais, avaliar  # noqa: E402

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
DATE_FMT = "%b %d, %Y"
PASTA_SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NICHOS_JSON = os.path.join(PASTA_SKILL, "references", "nichos.json")
IDIOMA = {"BR": "pt", "PT": "pt", "US": "en", "GB": "en", "CA": "en", "AU": "en", "FR": "fr", "IT": "it",
          "ES": "es", "MX": "es", "AR": "es", "CO": "es", "CL": "es", "PE": "es", "DE": "de"}
# Destinos que não são oferta (loja grande, app, rede social). Lista curta de propósito: amplie se aparecer lixo.
IGNORAR = re.compile(
    r"(^|\.)(facebook|fb|instagram|whatsapp|wa|messenger|amazon|mercadolivre|shopee|magazineluiza|aliexpress|"
    r"google|youtube|apple|apps\.apple|tiktok|linktr|linkedin|twitter|x|t)\.(com|me|co|ee)(\.[a-z]{2})?$"
    r"|(^|\.)share\.google$|(^|\.)myshopify\.com$|(^|\.)transparency\.meta\.com$|^bit\.ly$|^promo-storytel\.com$"
)
CHECKOUTS = {
    "kirvano": r"kirvano\.com", "hotmart": r"hotmart\.com|pay\.hotmart", "perfectpay": r"perfectpay\.com",
    "kiwify": r"kiwify\.com", "eduzz": r"eduzz\.com|sun\.eduzz", "monetizze": r"monetizze\.com",
    "clickbank": r"clickbank\.net|hop\.clickbank", "digistore": r"digistore24\.com", "buygoods": r"buygoods\.com",
    "cartpanda": r"cartpanda\.com", "ticto": r"ticto\.", "braip": r"braip\.com", "stripe": r"checkout\.stripe",
}

JS_CARDS = r"""
() => {
  const out = [], seen = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const m = n.textContent.match(/Library ID:\s*(\d+)/);
    if (!m || seen.has(m[1])) continue;
    let el = n.parentElement, card = null;
    while (el && el !== document.body) {
      if ((el.innerText.match(/Library ID:/g) || []).length > 1) break;
      card = el; el = el.parentElement;
    }
    if (!card) continue;
    seen.add(m[1]);
    const v = card.querySelector('video');
    const imgs = [...card.querySelectorAll('img')].filter(i => i.naturalWidth >= 300);
    out.push({
      id: m[1], text: card.innerText,
      links: [...card.querySelectorAll('a[href]')].map(a => a.href),
      video: v ? (v.currentSrc || v.src) : null,
      image: imgs.length ? imgs.sort((a,b)=>b.naturalWidth-a.naturalWidth)[0].src : null,
    });
  }
  return out;
}
"""


# ---------- coleta ----------

def url_busca(q: str, pais: str) -> str:
    return ("https://www.facebook.com/ads/library/?active_status=active&ad_type=all"
            f"&country={pais}&q={quote(q)}&search_type=keyword_unordered&media_type=all")


def coletar(url: str, rolagens: int) -> tuple[list[dict], str]:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        pg = b.new_page(locale="en-US", user_agent=UA, viewport={"width": 1400, "height": 1000})
        pg.goto(url, wait_until="domcontentloaded", timeout=90000)
        pg.wait_for_timeout(8000)
        total = pg.evaluate("() => (document.body.innerText.match(/~?[\\d,.]+ results?/) || [''])[0]")
        cards, parado = {}, 0
        for _ in range(rolagens):
            antes = len(cards)
            pg.mouse.wheel(0, 8000)
            pg.wait_for_timeout(2000)
            for c in pg.evaluate(JS_CARDS):
                cards.setdefault(c["id"], c)
            parado = parado + 1 if len(cards) == antes else 0
            print(f"\r  anúncios lidos: {len(cards)}", end="", flush=True)
            if parado >= 4:
                break
        print()
        b.close()
    return list(cards.values()), total


def destino(links: list[str]) -> str | None:
    """Domínio da página de destino do anúncio (link l.facebook.com/l.php?u=...)."""
    for href in links:
        u = urlparse(href)
        if u.netloc.endswith("l.facebook.com") and "u" in parse_qs(u.query):
            alvo = urlparse(parse_qs(u.query)["u"][0]).netloc.lower()
        elif "facebook.com" not in u.netloc:
            alvo = u.netloc.lower()
        else:
            continue
        alvo = alvo.removeprefix("www.").split(":")[0]
        if alvo and not IGNORAR.search(alvo):
            return alvo
    return None


def ler_card(c: dict, hoje: dt.date) -> dict:
    t = c["text"]
    ini = None
    m = re.search(r"Started running on ([A-Z][a-z]{2} \d{1,2}, \d{4})", t)
    if m:
        ini = dt.datetime.strptime(m.group(1), DATE_FMT).date()
    else:
        m = re.search(r"([A-Z][a-z]{2} \d{1,2}, \d{4}) - ", t)
        if m:
            ini = dt.datetime.strptime(m.group(1), DATE_FMT).date()
    dias = (hoje - ini).days + 1 if ini else 0
    m = re.search(r"(\d+) ads use this creative", t)
    linhas = [x.strip() for x in t.split("\n") if x.strip() and x.strip() != "​"]
    anunciante = linhas[linhas.index("Sponsored") - 1] if "Sponsored" in linhas else ""
    return {
        "id": c["id"], "dominio": destino(c.get("links", [])), "anunciante": anunciante,
        "inicio": ini, "dias": dias, "ads_criativo": int(m.group(1)) if m else 1,
        "versoes": "multiple versions" in t, "midia": c.get("video") or c.get("image"),
        "tipo": "mp4" if c.get("video") else "jpg",
    }


def agrupar(anuncios: list[dict]) -> dict[str, dict]:
    grupos: dict[str, list[dict]] = defaultdict(list)
    for a in anuncios:
        if a["dominio"]:
            grupos[a["dominio"]].append(a)
    ofertas = {}
    for dom, lista in grupos.items():
        dias = [a["dias"] for a in lista]
        ofertas[dom] = {
            "dominio": dom,
            "anunciante": max({a["anunciante"] for a in lista}, key=lambda x: sum(a["anunciante"] == x for a in lista)),
            "ads": sum(a["ads_criativo"] for a in lista),
            "dias": max(dias),
            "novos_7d": sum(d <= 7 for d in dias),
            "anuncios": sorted(lista, key=lambda a: (a["dias"], a["ads_criativo"]), reverse=True),
        }
    return ofertas


# ---------- página da oferta ----------

# Sinais de e-commerce: loja física pega nota alta (1 anúncio, muitos dias) sem ser oferta de VSL.
LOJA = re.compile(r"nuvemshop|cdn\.shopify|myshopify|woocommerce|vtex|tray\.com\.br|lojaintegrada|yampi"
                  r"|adicionar ao carrinho|add to cart|/cart|carrinho de compras|frete gr[aá]tis|calcular frete")


def ler_pagina(dominio: str) -> dict:
    """Lê o HTML da página (sem executar nada). Cloaker pode mostrar página branca: aí vem 'não conferido'."""
    try:
        req = urllib.request.Request(f"https://{dominio}", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=25) as r:
            html = r.read(3_000_000).decode("utf-8", "ignore")
    except Exception as e:  # página fora do ar ou bloqueada não derruba o garimpo
        return {"erro": str(e)[:120]}
    baixo = html.lower()
    vturb = bool(re.search(r"converteai\.net|vturb", baixo))
    # Só player de VSL conta. <video> solto ou YouTube é comum em loja: fica "não conferido".
    vsl = vturb or bool(re.search(r"pandavideo|smartplayer|vidalytics|scaleup", baixo))
    video = True if vsl else None
    m = re.search(r'<html[^>]*lang="([a-zA-Z-]+)"', html)
    loja = bool(LOJA.search(baixo)) or dominio.startswith("loja")
    return {
        "vturb": vturb, "video": video, "loja": loja,
        "checkout": ",".join(k for k, rx in CHECKOUTS.items() if re.search(rx, baixo)),
        "quiz": "quiz" in baixo,
        "idioma": m.group(1) if m else "",
        "titulo": (re.search(r"<title>(.*?)</title>", html, re.S | re.I) or [None, ""])[1].strip()[:100],
    }


# ---------- planilhas ----------

def historico(saida: str) -> dict[str, int]:
    path = os.path.join(saida, "historico.csv")
    ultimo: dict[str, int] = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8-sig") as f:
            for row in csv.DictReader(f, delimiter=";"):
                ultimo[row["dominio"]] = int(row["ads"])
    return ultimo


def anexar(path: str, campos: list[str], linhas: list[dict]) -> None:
    novo = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=campos, delimiter=";", extrasaction="ignore")
        if novo:
            w.writeheader()
        w.writerows(linhas)


CAMPOS_OFERTA = ["data", "busca", "pais", "dominio", "anunciante", "ads", "dias", "novos_7d", "vturb", "video", "loja",
                 "checkout", "quiz", "idioma", "titulo", "trafego", "nota", "veredito", "motivos", "ad_library"]


def registrar(saida: str, busca: str, pais: str, ofertas: list[dict], antes: dict[str, int]) -> list[dict]:
    hoje = dt.date.today().isoformat()
    linhas = []
    for o in ofertas:
        pag = o.get("pagina", {})
        tem_vsl = pag.get("video")  # True = player de VSL achado; None = não conferido
        r = avaliar(Sinais(ads=o["ads"], dias=o["dias"], tem_vsl=tem_vsl, trafego=o.get("trafego"),
                           ads_antes=antes.get(o["dominio"]),
                           loja=bool(pag.get("loja")) or o["dominio"].startswith("loja")))
        linhas.append({
            "data": hoje, "busca": busca, "pais": pais, **{k: o.get(k, "") for k in
                                                          ("dominio", "anunciante", "ads", "dias", "novos_7d", "trafego")},
            **{k: pag.get(k, "") for k in ("vturb", "video", "loja", "checkout", "quiz", "idioma", "titulo")},
            "nota": r.nota, "veredito": r.veredito, "motivos": " | ".join(r.motivos),
            "ad_library": url_busca(o["dominio"], pais),
        })
    anexar(os.path.join(saida, "ofertas.csv"), CAMPOS_OFERTA, linhas)
    anexar(os.path.join(saida, "historico.csv"), ["data", "dominio", "ads", "dias"],
           [{"data": hoje, "dominio": o["dominio"], "ads": o["ads"], "dias": o["dias"]} for o in ofertas])
    return linhas


def mostrar(linhas: list[dict]) -> None:
    """Regra do dono: só oferta com VSL. As outras ficam só na planilha."""
    ordem = {"A+": 0, "A": 1, "B": 2, "C": 3}
    com_vsl = [x for x in linhas if x.get("video") is True]
    print(f"  {len(com_vsl)} com VSL confirmada; {len(linhas) - len(com_vsl)} sem VSL ficaram só na planilha.")
    for x in sorted(com_vsl, key=lambda x: (ordem[x["nota"]], -int(x["dias"]))):
        print(f"  [{x['nota']:>2}] {x['dominio']:<35} {x['ads']:>4} ads  {x['dias']:>4}d  {x['veredito']:<14} {x['motivos']}")


# ---------- comandos ----------

def cmd_buscar(a) -> None:
    hoje = dt.date.today()
    cards, total = coletar(url_busca(a.q, a.pais), a.rolagens)
    ofertas = agrupar([ler_card(c, hoje) for c in cards])
    if not ofertas:
        sys.exit("Nenhuma oferta encontrada (a Meta pode ter pedido login, ou a palavra não tem anúncios).")
    print(f"Busca '{a.q}' ({a.pais}): {total or '?'} no total, {len(cards)} lidos, {len(ofertas)} domínios.")
    top = sorted(ofertas.values(), key=lambda o: (o["dias"], o["ads"]), reverse=True)[: a.max]
    if not a.sem_pagina:
        for o in top:
            o["pagina"] = ler_pagina(o["dominio"])
    mostrar(registrar(a.saida, a.q, a.pais, top, historico(a.saida)))
    print(f"\nPlanilha: {os.path.join(a.saida, 'ofertas.csv')}")


def cmd_nichos(a) -> None:
    with open(NICHOS_JSON, encoding="utf-8") as f:
        nichos = json.load(f)
    escolha = set(a.nichos.split(",")) if a.nichos else {k for k in nichos if not k.startswith("_")}
    idioma = IDIOMA.get(a.pais, "en")
    hoje, resumo = dt.date.today(), []
    for nome, cfg in nichos.items():
        if nome.startswith("_"):
            continue
        palavras = cfg.get("palavras", {}).get(idioma, [])
        if nome not in escolha or not palavras:
            continue
        print(f"\n== {nome} ({len(palavras[: a.palavras])} palavras)")
        anuncios = []
        for q in palavras[: a.palavras]:
            cards, _ = coletar(url_busca(q, a.pais), a.rolagens)
            anuncios += [ler_card(c, hoje) for c in cards]
        ofertas = agrupar({x["id"]: x for x in anuncios}.values())
        notas = {d: avaliar(Sinais(ads=o["ads"], dias=o["dias"])) for d, o in ofertas.items()}
        # candidata = passa na regra de tempo/anúncios (a VSL ainda não foi conferida)
        candidatas = sorted((d for d, r in notas.items() if r.pontos >= 4), key=lambda d: ofertas[d]["dias"], reverse=True)
        com_vsl = [d for d in candidatas[: a.conferir] if ler_pagina(d).get("video")]
        dias = [o["dias"] for o in ofertas.values()]
        resumo.append({
            "data": hoje.isoformat(), "pais": a.pais, "nicho": nome, "dominios": len(ofertas),
            "candidatas": len(candidatas), "com_vsl": len(com_vsl),
            "testando": sum(any("teste" in m for m in r.motivos) for r in notas.values()),
            "mediana_dias": statistics.median(dias) if dias else 0,
            "top_vsl": ", ".join(com_vsl[:5]),
        })
    if not resumo:
        sys.exit(f"Nenhum nicho com palavras em '{idioma}' (país {a.pais}) em {NICHOS_JSON}.")
    resumo.sort(key=lambda r: (r["com_vsl"], r["candidatas"]), reverse=True)
    print(f"\nRADAR DE NICHOS (mais ofertas com VSL primeiro; página conferida nas {a.conferir} melhores de cada nicho)")
    for r in resumo:
        print(f"  {r['nicho']:<20} {r['com_vsl']:>2} com VSL  {r['candidatas']:>3} candidatas  {r['dominios']:>4} domínios  "
              f"{r['testando']:>3} testando  mediana {r['mediana_dias']:g}d  VSL: {r['top_vsl'] or '-'}")
    anexar(os.path.join(a.saida, "radar-nichos.csv"), list(resumo[0]), resumo)
    print(f"\nRadar salvo: {os.path.join(a.saida, 'radar-nichos.csv')}")


def cmd_dominio(a) -> None:
    dom = a.dominio.lower().removeprefix("https://").removeprefix("http://").removeprefix("www.").split("/")[0]
    hoje = dt.date.today()
    cards, total = coletar(url_busca(dom, a.pais), a.rolagens)
    anuncios = [x for x in (ler_card(c, hoje) for c in cards) if x["dominio"] == dom]
    if not anuncios:
        sys.exit(f"Nenhum anúncio ativo levando para {dom} em {a.pais}.")
    o = agrupar(anuncios)[dom]
    o["pagina"], o["trafego"] = ler_pagina(dom), a.trafego
    print(f"{dom}: {o['ads']} anúncios ativos, mais antigo com {o['dias']} dias, {o['novos_7d']} novos em 7 dias.")
    print(f"  página: {o['pagina']}")
    mostrar(registrar(a.saida, f"dominio:{dom}", a.pais, [o], historico(a.saida)))
    if a.baixar:
        baixar_criativos(o["anuncios"][: a.baixar], os.path.join(a.saida, "criativos", dom))


# ---------- criativos ----------

def baixar_criativos(anuncios: list[dict], pasta: str) -> None:
    os.makedirs(pasta, exist_ok=True)
    tem_ffmpeg = _existe("ffmpeg")
    for i, x in enumerate(anuncios, 1):
        if not x["midia"]:
            continue
        final = os.path.join(pasta, f"M{i:02d}_{x['dias']}d_{x['ads_criativo']}ads_ID{x['id']}.{x['tipo']}")
        if os.path.exists(final):
            continue
        try:
            req = urllib.request.Request(x["midia"], headers={"User-Agent": UA, "Referer": "https://www.facebook.com/"})
            with urllib.request.urlopen(req, timeout=120) as r, open(final + ".tmp", "wb") as f:
                while chunk := r.read(1 << 20):
                    f.write(chunk)
            if x["tipo"] == "mp4" and tem_ffmpeg:  # tira metadados do vídeo
                subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", final + ".tmp", "-map", "0", "-map_metadata", "-1",
                                "-c", "copy", "-f", "mp4", final], check=True, capture_output=True)
                os.remove(final + ".tmp")
            else:
                os.replace(final + ".tmp", final)
            print(f"  ok   {os.path.basename(final)}")
        except Exception as e:  # um criativo com erro não derruba o lote
            print(f"  ERRO {os.path.basename(final)}: {e}")
    print(f"Criativos em: {pasta}")


def _existe(prog: str) -> bool:
    from shutil import which
    return which(prog) is not None


def main() -> None:
    ap = argparse.ArgumentParser(description="Garimpeiro de Ofertas (Meta Ad Library)")
    ap.add_argument("--saida", default="garimpo")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("buscar")
    b.add_argument("--q", required=True)
    b.add_argument("--pais", default="BR")
    b.add_argument("--rolagens", type=int, default=30)
    b.add_argument("--max", type=int, default=25, help="quantos domínios avaliar")
    b.add_argument("--sem-pagina", action="store_true", help="não abrir a página de cada oferta")

    n = sub.add_parser("nichos")
    n.add_argument("--pais", default="BR")
    n.add_argument("--nichos", default="")
    n.add_argument("--palavras", type=int, default=3, help="quantas palavras por nicho")
    n.add_argument("--rolagens", type=int, default=8)
    n.add_argument("--conferir", type=int, default=10, help="quantas candidatas por nicho abrir a página")

    d = sub.add_parser("dominio")
    d.add_argument("--dominio", required=True)
    d.add_argument("--pais", default="BR")
    d.add_argument("--rolagens", type=int, default=40)
    d.add_argument("--trafego", type=int, default=None, help="visitas/mês do Ninja (SimilarWeb/SemRush)")
    d.add_argument("--baixar", type=int, default=0, help="quantos criativos baixar (os mais antigos)")

    a = ap.parse_args()
    os.makedirs(a.saida, exist_ok=True)
    {"buscar": cmd_buscar, "nichos": cmd_nichos, "dominio": cmd_dominio}[a.cmd](a)


if __name__ == "__main__":
    main()
