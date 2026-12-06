import os
import re
import csv
import json
import asyncio
import unicodedata
from datetime import datetime
from playwright.async_api import async_playwright

MODO_EXECUCAO = os.getenv("MODO_EXECUCAO", "mensal")  # 'mensal', 'historico_completo', 'teste_rapido', 'apenas_tabular'
BLOCO_ID = os.getenv("BLOCO", "todos")
ANO_ATUAL = datetime.now().year

PASTA_DADOS = "dados"
os.makedirs(PASTA_DADOS, exist_ok=True)

ARQUIVO_BRUTO_PREV = os.path.join(PASTA_DADOS, "previdencia_ug_bruto.json")
ARQUIVO_TABULAR_PREV_JSON = os.path.join(PASTA_DADOS, "previdencia_ug_tabular.json")
ARQUIVO_TABULAR_PREV_CSV = os.path.join(PASTA_DADOS, "previdencia_ug_tabular.csv")

UGS_ESTADO = [
    ("500E0800001", "IPAJM"),
    ("500E0900001", "Fundo Financeiro"),
    ("500E0900002", "Fundo Previdenciário"),
]

# Rotas da previdência por UG
# Nota: resultadoAtuarial no Estado costuma existir para 500E0900001 e 500E0900002
ROTAS_PREV_UG = [
    ("receitas", "previdencia/receitas/{ug}"),
    ("despesas", "previdencia/despesas/{ug}"),
    ("resultado_atuarial", "previdencia/resultadoAtuarial/{ug}"),
]

MUNICIPIOS_ES_IBGE = [
    ("3200102", "Afonso Cláudio"), ("3200169", "Água Doce do Norte"), ("3200136", "Águia Branca"),
    ("3200201", "Alegre"), ("3200300", "Alfredo Chaves"), ("3200359", "Alto Rio Novo"),
    ("3200409", "Anchieta"), ("3200508", "Apiacá"), ("3200607", "Aracruz"),
    ("3200706", "Atílio Vivácqua"), ("3200805", "Baixo Guandu"), ("3200904", "Barra de São Francisco"),
    ("3201001", "Boa Esperança"), ("3201100", "Bom Jesus do Norte"), ("3201159", "Brejetuba"),
    ("3201209", "Cachoeiro de Itapemirim"), ("3201308", "Cariacica"), ("3201407", "Castelo"),
    ("3201506", "Colatina"), ("3201605", "Conceição da Barra"), ("3201704", "Conceição do Castelo"),
    ("3201803", "Divino de São Lourenço"), ("3201902", "Domingos Martins"), ("3202009", "Dores do Rio Preto"),
    ("3202108", "Ecoporanga"), ("3202207", "Fundão"), ("3202256", "Governador Lindenberg"),
    ("3202306", "Guaçuí"), ("3202405", "Guarapari"), ("3202454", "Ibatiba"),
    ("3202504", "Ibiraçu"), ("3202553", "Ibitirama"), ("3202603", "Iconha"),
    ("3202652", "Irupi"), ("3202702", "Itaguaçu"), ("3202801", "Itapemirim"),
    ("3202900", "Itarana"), ("3203007", "Iúna"), ("3203056", "Jaguaré"),
    ("3203106", "Jerônimo Monteiro"), ("3203130", "João Neiva"), ("3203163", "Laranja da Terra"),
    ("3203205", "Linhares"), ("3203304", "Mantenópolis"), ("3203320", "Marataízes"),
    ("3203346", "Marechal Floriano"), ("3203353", "Marilândia"), ("3203403", "Mimoso do Sul"),
    ("3203502", "Montanha"), ("3203601", "Mucurici"), ("3203700", "Muniz Freire"),
    ("3203809", "Muqui"), ("3203908", "Nova Venécia"), ("3204005", "Pancas"),
    ("3204054", "Pedro Canário"), ("3204104", "Pinheiros"), ("3204203", "Piúma"),
    ("3204252", "Ponto Belo"), ("3204302", "Presidente Kennedy"), ("3204351", "Rio Bananal"),
    ("3204401", "Rio Novo do Sul"), ("3204500", "Santa Leopoldina"), ("3204559", "Santa Maria de Jetibá"),
    ("3204609", "Santa Teresa"), ("3204658", "São Domingos do Norte"), ("3204708", "São Gabriel da Palha"),
    ("3204807", "São José do Calçado"), ("3204906", "São Mateus"), ("3204955", "São Roque do Canaã"),
    ("3205002", "Serra"), ("3205010", "Sooretama"), ("3205036", "Vargem Alta"),
    ("3205069", "Venda Nova do Imigrante"), ("3205101", "Viana"), ("3205150", "Vila Pavão"),
    ("3205176", "Vila Valério"), ("3205200", "Vila Velha"), ("3205309", "Vitória")
]

MESES_MAP = {
    "jan": 1, "janeiro": 1, "fev": 2, "fevereiro": 2, "mar": 3, "marco": 3, "março": 3,
    "abr": 4, "abril": 4, "mai": 5, "maio": 5, "jun": 6, "junho": 6,
    "jul": 7, "julho": 7, "ago": 8, "agosto": 8, "set": 9, "setembro": 9,
    "out": 10, "outubro": 10, "nov": 11, "novembro": 11, "dez": 12, "dezembro": 12,
}

MESES_NOME = {
    1: "Jan", 2: "Fev", 3: "Mar", 4: "Abr", 5: "Mai", 6: "Jun",
    7: "Jul", 8: "Ago", 9: "Set", 10: "Out", 11: "Nov", 12: "Dez"
}


def gerar_slug(nome):
    sem_acento = "".join(c for c in unicodedata.normalize("NFD", nome) if unicodedata.category(c) != "Mn")
    slug = re.sub(r"[^a-zA-Z0-9\s-]", "", sem_acento).strip().lower()
    return re.sub(r"[\s]+", "-", slug)


MAPA_SLUG_IBGE = {"estado-es": "32"}
for cod, nome in MUNICIPIOS_ES_IBGE:
    MAPA_SLUG_IBGE[gerar_slug(nome)] = cod


def normalizar_mes(label):
    if not label:
        return None
    limpo = str(label).strip().lower().split("/")[0].strip()
    return MESES_MAP.get(limpo)


def to_mi(valor):
    if valor is None:
        return None
    try:
        return round(float(valor) / 1_000_000.0, 4)
    except (ValueError, TypeError):
        return None


def carregar_base():
    if os.path.exists(ARQUIVO_BRUTO_PREV):
        with open(ARQUIVO_BRUTO_PREV, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"ultima_atualizacao": "", "entes": {}}


def salvar_json(caminho, dados):
    dados["ultima_atualizacao"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)


def definir_escopo():
    if MODO_EXECUCAO == "teste_rapido":
        return [("Estado", "Espírito Santo", "estado-es")], [ANO_ATUAL - 1, ANO_ATUAL]
    if MODO_EXECUCAO not in {"mensal", "historico_completo"}:
        raise ValueError(f"MODO_EXECUCAO inválido: {MODO_EXECUCAO}")
    ano = os.getenv("ANO_COLETA", "").strip()
    if ano:
        if not ano.isdigit() or not 2019 <= int(ano) <= ANO_ATUAL:
            raise ValueError(f"ANO_COLETA inválido: {ano}")
        anos = [int(ano)]
    else:
        anos = ([ANO_ATUAL - 1, ANO_ATUAL] if datetime.now().month == 1 else [ANO_ATUAL]) if MODO_EXECUCAO == "mensal" else list(range(2019, ANO_ATUAL + 1))
    estado = [("Estado", "Espírito Santo", "estado-es")]
    municipios = [("Município", nome, gerar_slug(nome)) for _, nome in MUNICIPIOS_ES_IBGE]
    if BLOCO_ID == "estado":
        return estado, anos
    if BLOCO_ID == "todos":
        return estado + municipios, anos
    if BLOCO_ID.startswith("mun_") and BLOCO_ID[4:].isdigit():
        bloco = int(BLOCO_ID[4:])
        if 1 <= bloco <= 8:
            tamanho, resto = divmod(len(municipios), 8)
            inicio = (bloco - 1) * tamanho + min(bloco - 1, resto)
            return municipios[inicio:inicio + tamanho + (bloco <= resto)], anos
    raise ValueError(f"BLOCO inválido: {BLOCO_ID}")

async def aguardar_e_rolar(page):
    try:
        await page.wait_for_function(
            r"""() => {
                const txt = document.body ? document.body.innerText : '';
                const carregando = txt.includes('Obtendo os dados') || txt.includes('Carregando');
                const temNumeros = /(\d+[,.]\d+)|R\$|%/.test(txt);
                return !carregando && temNumeros && txt.length > 150;
            }""",
            timeout=20000
        )
    except Exception:
        await asyncio.sleep(4.0)

    await page.evaluate(r"""async () => {
        await new Promise((resolve) => {
            let totalHeight = 0, distance = 500;
            let timer = setInterval(() => {
                window.scrollBy(0, distance);
                totalHeight += distance;
                if (totalHeight >= document.body.scrollHeight || totalHeight > 12000) {
                    clearInterval(timer);
                    window.scrollTo(0, 0);
                    resolve();
                }
            }, 150);
        });
    }""")
    await asyncio.sleep(1.5)


async def descobrir_ugs_municipio(context, slug_ente, ano):
    url_base = f"https://paineldecontrole.tcees.tc.br/municipio/{ano}/{slug_ente}/previdencia/receitas"
    page = await context.new_page()
    ugs_encontradas = {}
    regex_ug = re.compile(r"\b\d{3}E0[89]0000[12]\b")
    # O portal redireciona para a URL com o código da UG e carrega as UGs pela API.
    page.on("request", lambda req: [ugs_encontradas.setdefault(c, "") for c in regex_ug.findall(req.url)])

    try:
        await page.goto(url_base, wait_until="domcontentloaded", timeout=45000)
        await aguardar_e_rolar(page)

        encontrados = await page.evaluate(r"""() => {
            const out = [];
            const regexUg = /\b\d{3}E0[89]0000[12]\b/g;

            document.querySelectorAll('a[href]').forEach(a => {
                const href = a.getAttribute('href') || '';
                const m = href.match(regexUg);
                if (m) {
                    m.forEach(cod => out.push({ codigo: cod, texto: (a.innerText || '').trim() }));
                }
            });

            const bodyTxt = document.body ? document.body.innerText : '';
            const matchesTxt = bodyTxt.match(regexUg) || [];
            matchesTxt.forEach(cod => out.push({ codigo: cod, texto: '' }));

            return out;
        }""")

        for _ in range(20):  # espera o redirecionamento para a UG (até ~20 s)
            if ugs_encontradas or regex_ug.search(page.url):
                break
            await asyncio.sleep(1)
        await asyncio.sleep(2)
        encontrados += [{"codigo": c, "texto": ""} for c in regex_ug.findall(page.url)]
        encontrados += [{"codigo": c, "texto": ""} for c in list(ugs_encontradas) if not ugs_encontradas[c]]
        for item in encontrados:
            cod = item.get("codigo", "").strip()
            if cod and not ugs_encontradas.get(cod):
                desc = item.get("texto", "").strip()
                if not desc:
                    if cod.endswith("E0800001"):
                        desc = "Taxa de Administração"
                    elif cod.endswith("E0900001"):
                        desc = "Fundo Financeiro"
                    elif cod.endswith("E0900002"):
                        desc = "Fundo Previdenciário"
                ugs_encontradas[cod] = desc
    except Exception:
        pass
    finally:
        await page.close()

    return list(ugs_encontradas.items())


async def coletar_url_ug(context, url):
    page = await context.new_page()
    api_capturada = {}
    quadros_tela = []

    async def on_response(response):
        try:
            req_url = response.url
            if "/api/" in req_url and response.status == 200:
                ct = response.headers.get("content-type", "")
                if "application/json" in ct:
                    body = await response.json()
                    endpoint = req_url.split("/api/")[-1].split("?")[0].replace("/", "_")
                    if "Settings_GetAll" not in endpoint:
                        api_capturada[endpoint] = body
        except Exception:
            pass

    page.on("response", on_response)

    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=50000)
        await aguardar_e_rolar(page)

        quadros_tela = await page.evaluate(r"""() => {
            const out = [];
            const vistos = new Set();
            document.querySelectorAll('mat-card, .card, .painel, section, [class*="card"]').forEach(el => {
                const txt = (el.innerText || '').trim();
                if (txt.length > 5 && txt.length < 1500 && !vistos.has(txt)) {
                    vistos.add(txt);
                    out.push(txt.split('\n').map(l => l.trim()).filter(Boolean));
                }
            });
            return out;
        }""")
    except Exception as e:
        print(f"      [ERRO] {url}: {e}")
    finally:
        await page.close()

    return {
        "url_fonte": url,
        "series_api": api_capturada,
        "quadros_tela": quadros_tela
    }


def montar_url_prev(tipo_ente, slug_ente, ano, rota_tpl, ug):
    rota = rota_tpl.format(ug=ug)
    if tipo_ente == "Estado":
        return f"https://paineldecontrole.tcees.tc.br/estado/{ano}/{rota}"
    return f"https://paineldecontrole.tcees.tc.br/municipio/{ano}/{slug_ente}/{rota}"


def exportar_previdencia_ug(base_prev):
    linhas = []

    for slug, ent in sorted(base_prev.get("entes", {}).items()):
        nome = ent.get("nome", slug)
        tipo = ent.get("tipo", "Estado" if slug == "estado-es" else "Município")
        ibge = MAPA_SLUG_IBGE.get(slug, "")

        for ano_str, dados_ano in sorted(ent.get("anos", {}).items()):
            ano_int = int(ano_str)
            ugs_dict = dados_ano.get("unidades_gestoras", {})

            for ug_cod, ug_info in sorted(ugs_dict.items()):
                ug_nome = ug_info.get("nome", ug_cod)
                rotas_dict = ug_info.get("rotas", {})

                for chave_rota, r_data in sorted(rotas_dict.items()):
                    url_fonte = r_data.get("url_fonte", "")
                    series_api = r_data.get("series_api", {})
                    quadros = r_data.get("quadros_tela", [])

                    # 1. Séries mensais quando existirem
                    meses_row = {m: {
                        "codigo_ibge": ibge,
                        "ente": nome,
                        "tipo": tipo,
                        "ano": ano_int,
                        "ug": ug_cod,
                        "ug_nome": ug_nome,
                        "secao": chave_rota,
                        "mes_num": m,
                        "mes": MESES_NOME[m],
                        "competencia": f"{MESES_NOME[m]}/{ano_int}",
                        "valor_1_mi": None,
                        "valor_2_mi": None,
                        "url_fonte": url_fonte,
                    } for m in range(1, 13)}

                    teve_mensal = False
                    for ep, payload in series_api.items():
                        if "EvolucaoMensal" in ep:
                            if isinstance(payload, list):
                                for item in payload:
                                    if isinstance(item, dict):
                                        m_num = normalizar_mes(item.get("nome") or item.get("mes"))
                                        if m_num and item.get("valor") is not None:
                                            meses_row[m_num]["valor_1_mi"] = to_mi(item.get("valor"))
                                            teve_mensal = True
                            elif isinstance(payload, dict):
                                for s in payload.get("series", []):
                                    m_num = normalizar_mes(s.get("name"))
                                    vals = s.get("values", [])
                                    if m_num and vals:
                                        meses_row[m_num]["valor_1_mi"] = to_mi(vals[0]) if len(vals) > 0 else None
                                        meses_row[m_num]["valor_2_mi"] = to_mi(vals[1]) if len(vals) > 1 else None
                                        teve_mensal = True

                    if teve_mensal:
                        for m in range(1, 13):
                            r = meses_row[m]
                            if r["valor_1_mi"] is not None or r["valor_2_mi"] is not None:
                                linhas.append(r)

                    # 2. Resumo / indicadores / quadros da rota (inclui resultado atuarial e totais)
                    resumo_texto = " | ".join(" : ".join(q) for q in quadros if q)
                    linhas.append({
                        "codigo_ibge": ibge,
                        "ente": nome,
                        "tipo": tipo,
                        "ano": ano_int,
                        "ug": ug_cod,
                        "ug_nome": ug_nome,
                        "secao": f"{chave_rota}_resumo",
                        "mes_num": None,
                        "mes": "",
                        "competencia": str(ano_int),
                        "valor_1_mi": None,
                        "valor_2_mi": None,
                        "url_fonte": url_fonte,
                        "endpoints_capturados": len(series_api),
                        "resumo_quadros": resumo_texto[:1000],
                    })

    with open(ARQUIVO_TABULAR_PREV_JSON, "w", encoding="utf-8") as f:
        json.dump(linhas, f, ensure_ascii=False, indent=2)

    if linhas:
        fieldnames = [
            "codigo_ibge", "ente", "tipo", "ano", "ug", "ug_nome", "secao",
            "mes_num", "mes", "competencia", "valor_1_mi", "valor_2_mi",
            "url_fonte", "endpoints_capturados", "resumo_quadros"
        ]
        with open(ARQUIVO_TABULAR_PREV_CSV, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=",", extrasaction="ignore")
            writer.writeheader()
            writer.writerows(linhas)

    print(f"[PREVIDÊNCIA UG] {len(linhas)} linhas salvas em {ARQUIVO_TABULAR_PREV_CSV}.")


async def main():
    base_prev = carregar_base()

    if MODO_EXECUCAO == "apenas_tabular":
        print(f"[MODO APENAS_TABULAR] Gerando arquivos tabulares a partir de {ARQUIVO_BRUTO_PREV}...")
        exportar_previdencia_ug(base_prev)
        return

    entes_alvo, anos_alvo = definir_escopo()
    print(f"Iniciando coleta TCE-ES Previdência UG | Modo={MODO_EXECUCAO} | Bloco={BLOCO_ID} | Entes={len(entes_alvo)} | Anos={anos_alvo}")

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
        )
        context = await browser.new_context(
            viewport={"width": 1366, "height": 900},
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        )

        try:
            for tipo_ente, nome_ente, slug_ente in entes_alvo:
                if slug_ente not in base_prev["entes"]:
                    base_prev["entes"][slug_ente] = {"nome": nome_ente, "tipo": tipo_ente, "anos": {}}

                for ano in anos_alvo:
                    ano_str = str(ano)
                    if ano_str not in base_prev["entes"][slug_ente]["anos"]:
                        base_prev["entes"][slug_ente]["anos"][ano_str] = {"unidades_gestoras": {}}

                    if tipo_ente == "Estado":
                        ugs_ente = UGS_ESTADO
                    else:
                        ugs_ente = await descobrir_ugs_municipio(context, slug_ente, ano)

                    if not ugs_ente:
                        continue

                    for ug_cod, ug_nome in ugs_ente:
                        if ug_cod not in base_prev["entes"][slug_ente]["anos"][ano_str]["unidades_gestoras"]:
                            base_prev["entes"][slug_ente]["anos"][ano_str]["unidades_gestoras"][ug_cod] = {
                                "nome": ug_nome,
                                "rotas": {}
                            }

                        for chave_rota, rota_tpl in ROTAS_PREV_UG:
                            # Resultado atuarial no Estado não se aplica à taxa de administração (500E0800001)
                            if tipo_ente == "Estado" and chave_rota == "resultado_atuarial" and ug_cod.endswith("E0800001"):
                                continue

                            url = montar_url_prev(tipo_ente, slug_ente, ano, rota_tpl, ug_cod)
                            dados_rota = await coletar_url_ug(context, url)
                            if dados_rota["series_api"] or dados_rota["quadros_tela"]:
                                base_prev["entes"][slug_ente]["anos"][ano_str]["unidades_gestoras"][ug_cod]["rotas"][chave_rota] = dados_rota
                                print(f"   [OK] [{ano}] {slug_ente} | {ug_cod} | {chave_rota}: {len(dados_rota['series_api'])} endpoints.")

                salvar_json(ARQUIVO_BRUTO_PREV, base_prev)
        finally:
            await browser.close()

    salvar_json(ARQUIVO_BRUTO_PREV, base_prev)
    exportar_previdencia_ug(base_prev)


if __name__ == "__main__":
    asyncio.run(main())
