    if MODO_EXECUCAO == "teste_rapido":
        print("MODO TESTE RAPIDO: Coletando Estado do ES e Afonso Claudio (2025 e 2026)...")
        anos_alvo = [2025, ANO_ATUAL]
        entes_alvo = [
            {"tipo": "Estado", "nome": "Espírito Santo", "slug": "estado-es"},
            {"tipo": "Município", "nome": "Afonso Cláudio", "slug": "afonso-claudio"}
        ]
    else:
        anos_alvo = anos_execucao_mensal() if MODO_EXECUCAO == "mensal" else list(range(2019, ANO_ATUAL + 1))
        blocos_equilibrados = dividir_em_blocos_equilibrados(MUNICIPIOS_ES, num_blocos=8)

        mun_selecionados = []
        if BLOCO_ID in {"1", "2", "3", "4", "5", "6", "7", "8"}:
            mun_selecionados = blocos_equilibrados[int(BLOCO_ID) - 1]
        elif BLOCO_ID == "todos":
            mun_selecionados = MUNICIPIOS_ES

        entes_alvo = []
        if BLOCO_ID in ["estado", "todos", "1"]:
            entes_alvo.append({"tipo": "Estado", "nome": "Espírito Santo", "slug": "estado-es"})

        for m in mun_selecionados:
            entes_alvo.append({"tipo": "Município", "nome": m, "slug": gerar_slug(m)})

        print(f"--- EXECUTANDO BLOCO: {BLOCO_ID} ({len(entes_alvo)} entes selecionados) | Anos: {anos_alvo} ---")
