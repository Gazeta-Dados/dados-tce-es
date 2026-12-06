# dados-tce-es
Dados do painel de controle do TCEES
# Atualização do robô TCE

Copie os cinco arquivos Python desta pasta para a raiz de `Gazeta-Dados/dados-tce-es`:
`coletor_tce.py`, `coletor_es_detalhado.py`, `coletor_tce_previdencia.py`, `consolidar_blocos.py` e `planejar_coleta.py`.
Substitua o workflow em `.github/workflows/atualizar_tce.yml` pelo arquivo homônimo do pacote.
Não substitua a pasta `dados`: o histórico já coletado é preservado.

- Principal: oito blocos (o Estado entra no primeiro).
- Mensal/funções e previdência: Estado separado + oito blocos de 9–10 cidades.
- Cada execução tem até 90 minutos. Isso é uma margem, não garantia de duração.
- Histórico: escolha `historico_completo` e **deixe Ano vazio** para buscar todos os anos de 2019 até o atual em uma única execução. Cada máquina coleta somente um ano e um bloco; os anos são unidos no final, sem substituir os demais.
- Para repetir somente um ano que falhou, informe esse ano no campo opcional **Ano**.
- Em 2026, o histórico completo programa 208 trabalhos (26 blocos × 8 anos); haverá fila e a execução total pode demorar. O limite de cada trabalho continua em 90 minutos, não para todo o histórico junto.
- As ações do GitHub usam Node.js 24; os coletores continuam em Python 3.11.
- Mensal: ano atual; janeiro inclui o anterior para recolher dezembro.
- Máquinas não enviam alterações para o GitHub. Guardam arquivos parciais por 14 dias; a etapa final consolida e envia uma vez.
- Se alguma coleta falhar, os arquivos já salvos são enviados como artifacts. A etapa final publica as modalidades disponíveis, preserva as ausentes e sinaliza execução incompleta, sem anunciar conclusão integral.
- `teste_rapido` executa só um bloco por modalidade e não publica resultados.
- Se outra pessoa alterar o repositório durante a coleta, o envio final pode ser recusado; não há resolução automática que descarte dados.
- Ausência de unidade previdenciária identificada não comprova ausência de RPPS.

Os testes verificam seleção e consolidação sem consultar o TCE. A execução completa deve ser conferida no GitHub após substituir os arquivos.
