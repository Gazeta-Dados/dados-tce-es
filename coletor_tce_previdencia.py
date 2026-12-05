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
AGORA = datetime.now()
ANO_ATUAL = AGORA.year
MES_ATUAL = AGORA.month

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


def anos_execucao_mensal():
    if MES_ATUAL == 1:
        return [ANO_ATUAL - 1, ANO_ATUAL]
    return [ANO_ATUAL]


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


def parse_valor_com_escala_mi(texto):
    if texto is None:
        return None
    if isinstance(texto, (int, float)):
        return round(float(texto) / 1e6, 4) if abs(float(texto)) > 10000 else round(float(texto), 4)
    m = re.search(r"(-?\d{1,3}(?:\.\d{3})*(?:,\d+)?|-?\d+(?:\.\d+)?)\s*([BMKbmk])?", str(texto))
    if not m:
        return None
    num_str = m.group(1)
    if "," in num_str:
        num_str = num_str.replace(".", "").replace(",", ".")
    try:
        val = float(num_str)
    except ValueError:
        return None
    suf = (m.group(2) or "").upper()
    if suf == "B":
        val *= 1000.0
    elif suf == "M":
        val *= 1.0
    elif suf == "K":
        val /= 1000.0
    elif abs(val) > 10000:
        # Valor sem sufixo vindo em reais inteiros
        val /= 1_000_000.0
    return round(val, 4)


def limpar_nome_indicador(ep_chave):
    # Remove prefixo de controller e query string para gerar nome legível do indicador
    base_ep = ep_chave.split("?")[0]
    sufixo = base_ep.split("_")[-1]
    sufixo = re.sub(r"^Get", "", sufixo)
    # Converte CamelCase para snake_case
    snake = re.sub(r"(?<!^)(?=[A-Z])", "_", sufixo).lower()
    if "?" in ep_chave:
        q = ep_chave.split("?", 1)[1]
        snake = f"{snake}__{q}"
    return snake


def extrair_metricas_numericas_previdencia(chave_rota, series_api, quadros):
    """Converte totais e resultado atuarial da API e dos quadros de tela em colunas numéricas."""
    metricas = {
        "receita_prevista_mi": None,
        "receita_arrecadada_mi": None,
        "despesa_prevista_mi": None,
        "despesa_empenhada_mi": None,
        "despesa_liquidada_mi": None,
        "despesa_paga_mi": None,
        "ativo_total_mi": None,
        "passivo_atuarial_mi": None,
        "provisoes_matematicas_mi": None,
        "resultado_atuarial_mi": None,
        "taxa_juros_atuarial_pct": None,
    }

    # 1. Extração via payloads JSON das APIs capturadas
    for ep, payload in series_api.items():
        ep_low = ep.lower()
        if isinstance(payload, dict):
            for k, v in payload.items():
                if not isinstance(v, (int, float)):
                    continue
                k_low = k.lower()
                if "previsao" in k_low or "prevista" in k_low:
                    if chave_rota == "receitas" and metricas["receita_prevista_mi"] is None:
                        metricas["receita_prevista_mi"] = to_mi(v)
                    elif chave_rota == "despesas" and metricas["despesa_prevista_mi"] is None:
                        metricas["despesa_prevista_mi"] = to_mi(v)
                elif "arrecadada" in k_low or "realizada" in k_low:
                    if metricas["receita_arrecadada_mi"] is None:
                        metricas["receita_arrecadada_mi"] = to_mi(v)
                elif "empenhada" in k_low and metricas["despesa_empenhada_mi"] is None:
                    metricas["despesa_empenhada_mi"] = to_mi(v)
                elif "liquidada" in k_low and metricas["despesa_liquidada_mi"] is None:
                    metricas["despesa_liquidada_mi"] = to_mi(v)
                elif "paga" in k_low and metricas["despesa_paga_mi"] is None:
                    metricas["despesa_paga_mi"] = to_mi(v)
                elif "ativo" in k_low and metricas["ativo_total_mi"] is None:
                    metricas["ativo_total_mi"] = to_mi(v)
                elif "provis" in k_low and metricas["provisoes_matematicas_mi"] is None:
                    metricas["provisoes_matematicas_mi"] = to_mi(v)
                elif "passivo" in k_low and metricas["passivo_atuarial_mi"] is None:
                    metricas["passivo_atuarial_mi"] = to_mi(v)
                elif ("resultado" in k_low or "deficit" in k_low or "superavit" in k_low) and metricas["resultado_atuarial_mi"] is None:
                    metricas["resultado_atuarial_mi"] = to_mi(v)
                elif ("juros" in k_low or "taxa" in k_low) and metricas["taxa_juros_atuarial_pct"] is None:
                    metricas["taxa_juros_atuarial_pct"] = round(float(v), 4)

        elif isinstance(payload, list) and "resultado" in ep_low:
            for item in payload:
                if not isinstance(item, dict):
                    continue
                nm = str(item.get("nome") or item.get("name") or item.get("descricao") or "").lower()
                val = item.get("valor") if item.get("valor") is not None else item.get("value")
                if val is None or not isinstance(val, (int, float)):
                    continue
                if "ativo" in nm and metricas["ativo_total_mi"] is None:
                    metricas["ativo_total_mi"] = to_mi(val)
                elif "provis" in nm and metricas["provisoes_matematicas_mi"] is None:
                    metricas["provisoes_matematicas_mi"] = to_mi(val)
                elif "passivo" in nm and metricas["passivo_atuarial_mi"] is None:
                    metricas["passivo_atuarial_mi"] = to_mi(val)
                elif ("resultado" in nm or "déficit" in nm or "deficit" in nm or "superávit" in nm or "superavit" in nm) and metricas["resultado_atuarial_mi"] is None:
                    metricas["resultado_atuarial_mi"] = to_mi(val)

    # 2. Fallback/complemento via quadros capturados da tela (pares rótulo -> valor)
    for q in quadros:
        if not isinstance(q, list):
            continue
        for i in range(len(q) - 1):
            rotulo = q[i].strip().lower()
            prox = q[i + 1].strip()
            if not re.search(r"\d", prox):
                continue

            if "%" in prox and ("juros" in rotulo or "taxa" in rotulo):
                m_pct = re.search(r"(-?\d+(?:[.,]\d+)?)", prox)
                if m_pct and metricas["taxa_juros_atuarial_pct"] is None:
                    metricas["taxa_juros_atuarial_pct"] = round(float(m_pct.group(1).replace(",", ".")), 4)
                continue

            val_mi = parse_valor_com_escala_mi(prox)
            if val_mi is None:
                continue

            if "receita prevista" in rotulo and metricas["receita_prevista_mi"] is None:
                metricas["receita_prevista_mi"] = val_mi
            elif "receita arrecadada" in rotulo and metricas["receita_arrecadada_mi"] is None:
                metricas["receita_arrecadada_mi"] = val_mi
            elif "despesa prevista" in rotulo and metricas["despesa_prevista_mi"] is None:
                metricas["despesa_prevista_mi"] = val_mi
            elif "despesa empenhada" in rotulo and metricas["despesa_empenhada_mi"] is None:
                metricas["despesa_empenhada_mi"] = val_mi
            elif "despesa liquidada" in rotulo and metricas["despesa_liquidada_mi"] is None:
                metricas["despesa_liquidada_mi"] = val_mi
            elif "despesa paga" in rotulo and metricas["despesa_paga_mi"] is None:
                metricas["despesa_paga_mi"] = val_mi
            elif ("ativo total" in rotulo or "bens e direitos" in rotulo) and metricas["ativo_total_mi"] is None:
                metricas["ativo_total_mi"] = val_mi
            elif ("provisões matemáticas" in rotulo or "provisoes matematicas" in rotulo) and metricas["provisoes_matematicas_mi"] is None:
                metricas["provisoes_matematicas_mi"] = val_mi
            elif "passivo" in rotulo and metricas["passivo_atuarial_mi"] is None:
                metricas["passivo_atuarial_mi"] = val_mi
            elif ("resultado atuarial" in rotulo or "déficit atuarial" in rotulo or "superávit atuarial" in rotulo) and metricas["resultado_atuarial_mi"] is None:
                metricas["resultado_atuarial_mi"] = val_mi

    return metricas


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
        return [("Estado", "Espírito Santo", "estado-es"), ("Município", "Vitória", "vitoria")], [2025, 2026]

    anos = anos_execucao_mensal() if MODO_EXECUCAO == "mensal" else list(range(2019, ANO_ATUAL + 1))
    entes = [("Estado", "Espírito Santo", "estado-es")]
    todos_mun = [("Município", nome, gerar_slug(nome)) for _, nome in MUNICIPIOS_ES_IBGE]

    if BLOCO_ID == "estado":
        return entes, anos
    if BLOCO_ID == "mun_1":
        return todos_mun[:20], anos
    if BLOCO_ID == "mun_2":
        return todos_mun[20:40], anos
    if BLOCO_ID == "mun_3":
        return todos_mun[40:60], anos
    if BLOCO_ID == "mun_4":
        return todos_mun[60:], anos
    # Tanto em 'mensal' quanto em 'historico_completo' com BLOCO='todos', inclui Estado + todos os Municípios
    return entes + todos_mun, anos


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

        for item in encontrados:
            cod = item.get("codigo", "").strip()
            if cod and cod not in ugs_encontradas:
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
    chamadas_multiplas = []
    quadros_tela = []

    async def on_response(response):
        try:
            req_url = response.url
            if "/api/" in req_url and response.status == 200:
                ct = response.headers.get("content-type", "")
                if "application/json" in ct:
                    body = await response.json()
                    partes_url = req_url.split("/api/")[-1].split("?", 1)
                    endpoint = partes_url[0].replace("/", "_")
                    query_str = partes_url[1] if len(partes_url) > 1 else ""
                    if "Settings_GetAll" not in endpoint:
                        # Diferencia chamadas repetidas com query strings diferentes para não sobrescrever séries
                        chave_unica = f"{endpoint}?{query_str}" if (endpoint in api_capturada and query_str) else endpoint
                        api_capturada[chave_unica] = body
                        chamadas_multiplas.append({
                            "endpoint": endpoint,
                            "query": query_str,
                            "dados": body
                        })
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
        "chamadas_api_multiplas": chamadas_multiplas,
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

                    # 1. Séries mensais separadas por indicador (evita sobrescrita entre séries)
                    for ep, payload in sorted(series_api.items()):
                        if "EvolucaoMensal" not in ep:
                            continue

                        indicador_nome = limpar_nome_indicador(ep)
                        meses_serie = {m: {
                            "codigo_ibge": ibge,
                            "ente": nome,
                            "tipo": tipo,
                            "ano": ano_int,
                            "ug": ug_cod,
                            "ug_nome": ug_nome,
                            "secao": chave_rota,
                            "indicador": indicador_nome,
                            "mes_num": m,
                            "mes": MESES_NOME[m],
                            "competencia": f"{MESES_NOME[m]}/{ano_int}",
                            "valor_1_mi": None,
                            "valor_2_mi": None,
                            "serie_1_label": "",
                            "serie_2_label": "",
                            "url_fonte": url_fonte,
                        } for m in range(1, 13)}

                        teve_dado = False
                        if isinstance(payload, list):
                            for item in payload:
                                if isinstance(item, dict):
                                    m_num = normalizar_mes(item.get("nome") or item.get("mes"))
                                    if m_num and item.get("valor") is not None:
                                        meses_serie[m_num]["valor_1_mi"] = to_mi(item.get("valor"))
                                        meses_serie[m_num]["serie_1_label"] = "valor"
                                        teve_dado = True
                        elif isinstance(payload, dict):
                            labels = payload.get("labels", [])
                            lbl1 = str(labels[0]) if len(labels) > 0 else "serie_1"
                            lbl2 = str(labels[1]) if len(labels) > 1 else ""
                            for s in payload.get("series", []):
                                m_num = normalizar_mes(s.get("name"))
                                vals = s.get("values", [])
                                if m_num and vals:
                                    meses_serie[m_num]["valor_1_mi"] = to_mi(vals[0]) if len(vals) > 0 else None
                                    meses_serie[m_num]["valor_2_mi"] = to_mi(vals[1]) if len(vals) > 1 else None
                                    meses_serie[m_num]["serie_1_label"] = lbl1
                                    meses_serie[m_num]["serie_2_label"] = lbl2
                                    teve_dado = True

                        if teve_dado:
                            for m in range(1, 13):
                                r = meses_serie[m]
                                if r["valor_1_mi"] is not None or r["valor_2_mi"] is not None:
                                    linhas.append(r)

                    # 2. Resumo anual com colunas numéricas para totais e resultado atuarial
                    metricas_num = extrair_metricas_numericas_previdencia(chave_rota, series_api, quadros)
                    resumo_texto = " | ".join(" : ".join(q) for q in quadros if q)

                    linha_resumo = {
                        "codigo_ibge": ibge,
                        "ente": nome,
                        "tipo": tipo,
                        "ano": ano_int,
                        "ug": ug_cod,
                        "ug_nome": ug_nome,
                        "secao": f"{chave_rota}_resumo",
                        "indicador": "resumo_anual",
                        "mes_num": None,
                        "mes": "",
                        "competencia": str(ano_int),
                        "valor_1_mi": None,
                        "valor_2_mi": None,
                        "serie_1_label": "",
                        "serie_2_label": "",
                        "url_fonte": url_fonte,
                        "endpoints_capturados": len(series_api),
                        "resumo_quadros": resumo_texto[:1000],
                    }
                    linha_resumo.update(metricas_num)
                    linhas.append(linha_resumo)

    with open(ARQUIVO_TABULAR_PREV_JSON, "w", encoding="utf-8") as f:
        json.dump(linhas, f, ensure_ascii=False, indent=2)

    if linhas:
        fieldnames = [
            "codigo_ibge", "ente", "tipo", "ano", "ug", "ug_nome", "secao", "indicador",
            "mes_num", "mes", "competencia", "valor_1_mi", "valor_2_mi",
            "serie_1_label", "serie_2_label",
            "receita_prevista_mi", "receita_arrecadada_mi",
            "despesa_prevista_mi", "despesa_empenhada_mi", "despesa_liquidada_mi", "despesa_paga_mi",
            "ativo_total_mi", "passivo_atuarial_mi", "provisoes_matematicas_mi",
            "resultado_atuarial_mi", "taxa_juros_atuarial_pct",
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
