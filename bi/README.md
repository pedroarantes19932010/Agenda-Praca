# Relatório de participação comunitária — Power BI

1. Entre com uma conta de administrador e clique em **Exportar indicadores CSV**.
2. No Power BI Desktop, selecione Obter dados → Texto/CSV e importe `indicadores.csv` (UTF-8). Nomeie a tabela `Indicadores`. Use número inteiro para as colunas de contagem e capacidade.
3. Crie as medidas de `medidas.dax` individualmente em Modelagem → Nova medida. Capacidade em branco significa que não foi informada.
4. Crie cartões de interesses totais, aprovados e pendentes; gráfico de barras de interesses por categoria; tabela de atividade_id, categoria, capacidade e aprovações. Filtre capacidade conhecida antes de interpretar ocupação. Não use este indicador como presença real: são solicitações aprovadas.
5. Atualize o relatório substituindo o CSV exportado e selecionando Atualizar. Não há dados inventados, nem credenciais ou informações identificadoras no exportador.

## Demonstração (sem alterar o banco real)

No painel administrativo, clique em **Exportar CSV de demonstração** para baixar `indicadores_demonstracao.csv`. São 7 atividades do seed original e 216 solicitações fictícias (144 aprovadas, 53 pendentes, 19 recusadas); capacidades também simuladas. O arquivo inclui a coluna `origem=SIMULADO`. Identifique o dashboard como demonstração. Não use os números como comprovação de participação ou capacidade real. Para migrar para os dados reais, use o exportador real, mantenha os seis campos comuns e substitua a indicação de origem no relatório. Não combine as duas bases.
