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

# Arquivos separados por tema: Execução Mensal, Despesas por Função e Previdência
ARQUIVO_BRUTO_ANTIGO = os.path.join(PASTA_DADOS, "es_mensal_previdencia_bruto.json")

ARQUIVO_BRUTO_MENSAL = os.path.join(PASTA_DADOS, "execucao_mensal_bruto.json")
ARQUIVO_TABULAR_MENSAL_JSON = os.path.join(PASTA_DADOS, "execucao_mensal_tabular.json")
ARQUIVO_TABULAR_MENSAL_CSV = os.path.join(PASTA_DADOS, "execucao_mensal_tabular.csv")

ARQUIVO_TABULAR_FUNCOES_JSON = os.path.join(PASTA_DADOS, "despesas_funcoes_tabular.json")
ARQUIVO_TABULAR_FUNCOES_CSV = os.path.join(PASTA_DADOS, "despesas_funcoes_tabular.csv")

ARQUIVO_BRUTO_PREV = os.path.join(PASTA_DADOS, "previdencia_bruto.json")
ARQUIVO_TABULAR_PREV_JSON = os.path.join(PASTA_DADOS, "previdencia_tabular.json")
ARQUIVO_TABULAR_PREV_CSV = os.path.join(PASTA_DADOS, "previdencia_tabular.csv")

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

MUNICIPIOS_ES = [nome for _, nome in MUNICIPIOS_ES_IBGE]

ROTAS_MENSAL = {
    "receitas": "gestaoOrcamentaria/receitas",
    "despesas": "gestaoOrcamentaria/despesas",
}

ROTAS_PREVIDENCIA = {
    "previdencia": "gestaoFiscal/previdencia",
}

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


def carregar_base_tema(caminho_novo, caminho_antigo=None, chaves_filtro=None):
    if os.path.exists(caminho_novo):
        with open(caminho_novo, "r", encoding="utf-8") as f:
            return json.load(f)

    base = {"ultima_atualizacao": "", "entes": {}}
    if caminho_antigo and os.path.exists(caminho_antigo):
        with open(caminho_antigo, "r", encoding="utf-8") as f:
            antigo = json.load(f)

        if "entes" in antigo:
            for slug, ent in antigo.get("entes", {}).items():
                anos_filtrados = {}
                for ano_str, secoes in ent.get("anos", {}).items():
                    if chaves_filtro:
                        sub = {k: v for k, v in secoes.items() if k in chaves_filtro}
                        if sub:
                            anos_filtrados[ano_str] = sub
                    else:
                        anos_filtrados[ano_str] = secoes
                if anos_filtrados:
                    base["entes"][slug] = {
                        "nome": ent.get("nome", slug),
                        "tipo": ent.get("tipo", "Estado" if slug == "estado-es" else "Município"),
                        "anos": anos_filtrados
                    }
        elif "anos" in antigo:
            anos_filtrados = {}
            for ano_str, secoes in antigo.get("anos", {}).items():
                if chaves_filtro:
                    sub = {k: v for k, v in secoes.items() if k in chaves_filtro}
                    if sub:
                        anos_filtrados[ano_str] = sub
                else:
                    anos_filtrados[ano_str] = secoes
            if anos_filtrados:
                base["entes"]["estado-es"] = {
                    "nome": "Espírito Santo",
                    "tipo": "Estado",
                    "anos": anos_filtrados
                }
    return base


def salvar_json(caminho, dados):
    dados["ultima_atualizacao"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False)


def definir_escopo():
    if MODO_EXECUCAO == "teste_rapido":
        return [("Estado", "Espírito Santo", "estado-es")], [2024, 2025]
    if MODO_EXECUCAO == "mensal":
        return [("Estado", "Espírito Santo", "estado-es")], [ANO_ATUAL]

    anos = list(range(2019, ANO_ATUAL + 1))
    entes = [("Estado", "Espírito Santo", "estado-es")]
    todos_mun = [("Município", nome, gerar_slug(nome)) for nome in MUNICIPIOS_ES]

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
    return entes + todos_mun, anos


async def coletar_rota_api(context, tipo_ente, slug_ente, ano, chave, rota):
    if tipo_ente == "Estado":
        url = f"https://paineldecontrole.tcees.tc.br/estado/{ano}/{rota}"
    else:
        url = f"https://paineldecontrole.tcees.tc.br/municipio/{ano}/{slug_ente}/{rota}"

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
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        try:
            await page.wait_for_function(
                r"""() => {
                    const txt = document.body ? document.body.innerText : '';
                    const carregando = txt.includes('Obtendo os dados') || txt.includes('Carregando');
                    const temNumeros = /(\d+[,.]\d+)|R\$|%/.test(txt);
                    return !carregando && temNumeros && txt.length > 200;
                }""",
                timeout=25000
            )
        except Exception:
            await asyncio.sleep(5.0)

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
        await asyncio.sleep(2.0)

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

        print(f"   [OK] [{ano}] {slug_ente} | {chave}: {len(api_capturada)} endpoints API.")
    except Exception as e:
        print(f"   [ERRO] [{ano}] {slug_ente} | {chave}: {e}")
    finally:
        await page.close()

    return {
        "url_fonte": url,
        "series_api": api_capturada,
        "quadros_tela": quadros_tela
    }


def exportar_mensal(base_mensal):
    linhas_mensais = []
    campos_ignore = ("codigo_ibge", "ente", "tipo", "ano", "mes_num", "mes", "competencia")

    for slug, ent in sorted(base_mensal.get("entes", {}).items()):
        nome = ent.get("nome", slug)
        tipo = ent.get("tipo", "Estado" if slug == "estado-es" else "Município")
        ibge = MAPA_SLUG_IBGE.get(slug, "")

        for ano_str, secoes in sorted(ent.get("anos", {}).items()):
            ano_int = int(ano_str)
            meses_dict = {
                m: {
                    "codigo_ibge": ibge,
                    "ente": nome,
                    "tipo": tipo,
                    "ano": ano_int,
                    "mes_num": m,
                    "mes": MESES_NOME[m],
                    "competencia": f"{MESES_NOME[m]}/{ano_int}",
                    "receita_prevista_mensal_mi": None,
                    "receita_realizada_mensal_mi": None,
                    "receita_prevista_acumulada_mi": None,
                    "receita_realizada_acumulada_mi": None,
                    "despesa_empenhada_mensal_mi": None,
                    "despesa_liquidada_mensal_mi": None,
                    "despesa_paga_mensal_mi": None,
                    "despesa_corrente_mensal_mi": None,
                    "despesa_capital_mensal_mi": None,
                }
                for m in range(1, 13)
            }

            rec_api = secoes.get("receitas", {}).get("series_api", {})
            for ep, payload in rec_api.items():
                if "GetEvolucaoMensalReceitaArrecadadaXPrevisaoAtualizada" in ep and "Acumulada" not in ep:
                    if isinstance(payload, dict):
                        labels = [str(l).lower() for l in payload.get("labels", [])]
                        idx_prev = next((i for i, l in enumerate(labels) if "prev" in l), None)
                        idx_real = next((i for i, l in enumerate(labels) if "real" in l or "arrec" in l), None)
                        for s in payload.get("series", []):
                            m_num = normalizar_mes(s.get("name"))
                            vals = s.get("values", [])
                            if m_num and idx_prev is not None and len(vals) > idx_prev:
                                meses_dict[m_num]["receita_prevista_mensal_mi"] = to_mi(vals[idx_prev])
                            if m_num and idx_real is not None and len(vals) > idx_real:
                                meses_dict[m_num]["receita_realizada_mensal_mi"] = to_mi(vals[idx_real])

                elif "GetEvolucaoMensalReceitaArrecadadaXPrevisaoAtualizadaAcumulada" in ep:
                    if isinstance(payload, dict):
                        labels = [str(l).lower() for l in payload.get("labels", [])]
                        idx_prev = next((i for i, l in enumerate(labels) if "prev" in l), None)
                        idx_real = next((i for i, l in enumerate(labels) if "real" in l or "arrec" in l), None)
                        for s in payload.get("series", []):
                            m_num = normalizar_mes(s.get("name"))
                            vals = s.get("values", [])
                            if m_num and idx_prev is not None and len(vals) > idx_prev:
                                meses_dict[m_num]["receita_prevista_acumulada_mi"] = to_mi(vals[idx_prev])
                            if m_num and idx_real is not None and len(vals) > idx_real:
                                meses_dict[m_num]["receita_realizada_acumulada_mi"] = to_mi(vals[idx_real])

            # Multiseries de receitas/despesas aparece tanto em receitas quanto em despesas
            for origem_secao in ("despesas", "receitas"):
                api_origem = secoes.get(origem_secao, {}).get("series_api", {})
                for ep, payload in api_origem.items():
                    if "GetEvolucaoMensalReceitaDespesaMultiseries" in ep and isinstance(payload, dict):
                        labels = [str(l).lower() for l in payload.get("labels", [])]
                        idx_emp = next((i for i, l in enumerate(labels) if "empenh" in l), None)
                        idx_liq = next((i for i, l in enumerate(labels) if "liquid" in l), None)
                        idx_pag = next((i for i, l in enumerate(labels) if "pag" in l), None)
                        for s in payload.get("series", []):
                            m_num = normalizar_mes(s.get("name"))
                            vals = s.get("values", [])
                            if m_num:
                                if idx_emp is not None and len(vals) > idx_emp and meses_dict[m_num]["despesa_empenhada_mensal_mi"] is None:
                                    meses_dict[m_num]["despesa_empenhada_mensal_mi"] = to_mi(vals[idx_emp])
                                if idx_liq is not None and len(vals) > idx_liq and meses_dict[m_num]["despesa_liquidada_mensal_mi"] is None:
                                    meses_dict[m_num]["despesa_liquidada_mensal_mi"] = to_mi(vals[idx_liq])
                                if idx_pag is not None and len(vals) > idx_pag and meses_dict[m_num]["despesa_paga_mensal_mi"] is None:
                                    meses_dict[m_num]["despesa_paga_mensal_mi"] = to_mi(vals[idx_pag])

            desp_api = secoes.get("despesas", {}).get("series_api", {})
            for ep, payload in desp_api.items():
                if "GetEvolucaoMensalDespesasCorrente" in ep and isinstance(payload, list):
                    for item in payload:
                        m_num = normalizar_mes(item.get("nome"))
                        if m_num and item.get("valor") is not None:
                            meses_dict[m_num]["despesa_corrente_mensal_mi"] = to_mi(item.get("valor"))

                elif "GetEvolucaoMensalDespesasCapital" in ep and "Grupo" not in ep and isinstance(payload, list):
                    for item in payload:
                        m_num = normalizar_mes(item.get("nome"))
                        if m_num and item.get("valor") is not None:
                            meses_dict[m_num]["despesa_capital_mensal_mi"] = to_mi(item.get("valor"))

            for m in range(1, 13):
                row_m = meses_dict[m]
                if any(row_m[k] is not None for k in row_m if k not in campos_ignore):
                    linhas_mensais.append(row_m)

    with open(ARQUIVO_TABULAR_MENSAL_JSON, "w", encoding="utf-8") as f:
        json.dump(linhas_mensais, f, ensure_ascii=False, indent=2)
    if linhas_mensais:
        with open(ARQUIVO_TABULAR_MENSAL_CSV, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(linhas_mensais[0].keys()), delimiter=",")
            writer.writeheader()
            writer.writerows(linhas_mensais)

    print(f"[EXECUÇÃO MENSAL] {len(linhas_mensais)} linhas salvas em {ARQUIVO_TABULAR_MENSAL_CSV}.")


def exportar_despesas_funcoes(base_mensal):
    linhas_funcoes = []

    for slug, ent in sorted(base_mensal.get("entes", {}).items()):
        nome = ent.get("nome", slug)
        tipo = ent.get("tipo", "Estado" if slug == "estado-es" else "Município")
        ibge = MAPA_SLUG_IBGE.get(slug, "")

        for ano_str, secoes in sorted(ent.get("anos", {}).items()):
            ano_int = int(ano_str)
            desp_api = secoes.get("despesas", {}).get("series_api", {})

            # 1. Maiores despesas liquidadas por função (quadro principal)
            maiores = desp_api.get("EstadoControllers_Despesa_GetMaioresDespesasLiquidadasPorFuncao", [])
            if isinstance(maiores, list):
                for item in maiores:
                    if isinstance(item, dict) and item.get("name"):
                        linhas_funcoes.append({
                            "codigo_ibge": ibge,
                            "ente": nome,
                            "tipo": tipo,
                            "ano": ano_int,
                            "nivel": "funcao_destaque",
                            "codigo_funcao": "",
                            "codigo_subfuncao": "",
                            "funcao": item.get("name"),
                            "subfuncao": "",
                            "valor_liquidado_mi": to_mi(item.get("value")),
                        })

            # 2. Classificação funcional completa (função + subfunções)
            treemap = desp_api.get("EstadoControllers_Despesa_GetTreemapDespesaLiquidadaPorClassificacaoFuncional", [])
            if isinstance(treemap, list):
                for fn in treemap:
                    if not isinstance(fn, dict):
                        continue
                    cod_fn = str(fn.get("codigo") or "")
                    label_fn = str(fn.get("label") or "")
                    linhas_funcoes.append({
                        "codigo_ibge": ibge,
                        "ente": nome,
                        "tipo": tipo,
                        "ano": ano_int,
                        "nivel": "funcao_completa",
                        "codigo_funcao": cod_fn,
                        "codigo_subfuncao": "",
                        "funcao": label_fn,
                        "subfuncao": "",
                        "valor_liquidado_mi": to_mi(fn.get("value")),
                    })
                    for sub in fn.get("data", []) or []:
                        if isinstance(sub, dict):
                            linhas_funcoes.append({
                                "codigo_ibge": ibge,
                                "ente": nome,
                                "tipo": tipo,
                                "ano": ano_int,
                                "nivel": "subfuncao",
                                "codigo_funcao": cod_fn,
                                "codigo_subfuncao": str(sub.get("codigo") or ""),
                                "funcao": label_fn,
                                "subfuncao": str(sub.get("label") or ""),
                                "valor_liquidado_mi": to_mi(sub.get("value")),
                            })

    with open(ARQUIVO_TABULAR_FUNCOES_JSON, "w", encoding="utf-8") as f:
        json.dump(linhas_funcoes, f, ensure_ascii=False, indent=2)
    if linhas_funcoes:
        with open(ARQUIVO_TABULAR_FUNCOES_CSV, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(linhas_funcoes[0].keys()), delimiter=",")
            writer.writeheader()
            writer.writerows(linhas_funcoes)

    print(f"[DESPESAS POR FUNÇÃO] {len(linhas_funcoes)} linhas salvas em {ARQUIVO_TABULAR_FUNCOES_CSV}.")


def exportar_previdencia(base_prev):
    linhas_prev = []

    for slug, ent in sorted(base_prev.get("entes", {}).items()):
        nome = ent.get("nome", slug)
        tipo = ent.get("tipo", "Estado" if slug == "estado-es" else "Município")
        ibge = MAPA_SLUG_IBGE.get(slug, "")

        for ano_str, secoes in sorted(ent.get("anos", {}).items()):
            ano_int = int(ano_str)
            prev_sec = secoes.get("previdencia", {})
            prev_api = prev_sec.get("series_api", {})
            url_fonte = prev_sec.get("url_fonte", "")

            for ep, payload in prev_api.items():
                if "GetEvolucaoMensal" in ep and isinstance(payload, dict):
                    labels = [str(l).lower() for l in payload.get("labels", [])]
                    idx_prev = next((i for i, l in enumerate(labels) if "prev" in l), None)
                    idx_real = next((i for i, l in enumerate(labels) if "real" in l), None)
                    for s in payload.get("series", []):
                        m_num = normalizar_mes(s.get("name"))
                        vals = s.get("values", [])
                        if m_num:
                            linhas_prev.append({
                                "codigo_ibge": ibge,
                                "ente": nome,
                                "tipo": tipo,
                                "ano": ano_int,
                                "mes_num": m_num,
                                "mes": MESES_NOME[m_num],
                                "serie": ep,
                                "previsto_mi": to_mi(vals[idx_prev]) if idx_prev is not None and len(vals) > idx_prev else None,
                                "realizado_mi": to_mi(vals[idx_real]) if idx_real is not None and len(vals) > idx_real else None,
                                "url_fonte": url_fonte,
                            })

    with open(ARQUIVO_TABULAR_PREV_JSON, "w", encoding="utf-8") as f:
        json.dump(linhas_prev, f, ensure_ascii=False, indent=2)
    if linhas_prev:
        with open(ARQUIVO_TABULAR_PREV_CSV, "w", encoding="utf-8-sig", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(linhas_prev[0].keys()), delimiter=",")
            writer.writeheader()
            writer.writerows(linhas_prev)

    print(f"[PREVIDÊNCIA] {len(linhas_prev)} linhas salvas em {ARQUIVO_TABULAR_PREV_CSV}.")


async def main():
    base_mensal = carregar_base_tema(
        ARQUIVO_BRUTO_MENSAL,
        caminho_antigo=ARQUIVO_BRUTO_ANTIGO,
        chaves_filtro=set(ROTAS_MENSAL.keys())
    )
    base_prev = carregar_base_tema(
        ARQUIVO_BRUTO_PREV,
        caminho_antigo=ARQUIVO_BRUTO_ANTIGO,
        chaves_filtro=set(ROTAS_PREVIDENCIA.keys())
    )

    if MODO_EXECUCAO == "apenas_tabular":
        print(f"[MODO APENAS_TABULAR] Gerando arquivos tabulares a partir de {ARQUIVO_BRUTO_MENSAL} e {ARQUIVO_BRUTO_PREV}...")
        exportar_mensal(base_mensal)
        exportar_despesas_funcoes(base_mensal)
        exportar_previdencia(base_prev)
        return

    entes_alvo, anos_alvo = definir_escopo()
    print(f"Iniciando coleta TCE-ES Detalhado | Modo={MODO_EXECUCAO} | Bloco={BLOCO_ID} | Entes={len(entes_alvo)} | Anos={anos_alvo}")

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
                if slug_ente not in base_mensal["entes"]:
                    base_mensal["entes"][slug_ente] = {"nome": nome_ente, "tipo": tipo_ente, "anos": {}}
                if slug_ente not in base_prev["entes"]:
                    base_prev["entes"][slug_ente] = {"nome": nome_ente, "tipo": tipo_ente, "anos": {}}

                for ano in anos_alvo:
                    ano_str = str(ano)
                    if ano_str not in base_mensal["entes"][slug_ente]["anos"]:
                        base_mensal["entes"][slug_ente]["anos"][ano_str] = {}
                    if ano_str not in base_prev["entes"][slug_ente]["anos"]:
                        base_prev["entes"][slug_ente]["anos"][ano_str] = {}

                    for chave, rota in ROTAS_MENSAL.items():
                        dados_rota = await coletar_rota_api(context, tipo_ente, slug_ente, ano, chave, rota)
                        base_mensal["entes"][slug_ente]["anos"][ano_str][chave] = dados_rota

                    for chave, rota in ROTAS_PREVIDENCIA.items():
                        dados_prev = await coletar_rota_api(context, tipo_ente, slug_ente, ano, chave, rota)
                        base_prev["entes"][slug_ente]["anos"][ano_str][chave] = dados_prev

                salvar_json(ARQUIVO_BRUTO_MENSAL, base_mensal)
                salvar_json(ARQUIVO_BRUTO_PREV, base_prev)
        finally:
            await browser.close()

    salvar_json(ARQUIVO_BRUTO_MENSAL, base_mensal)
    salvar_json(ARQUIVO_BRUTO_PREV, base_prev)

    exportar_mensal(base_mensal)
    exportar_despesas_funcoes(base_mensal)
    exportar_previdencia(base_prev)


if __name__ == "__main__":
    asyncio.run(main())
