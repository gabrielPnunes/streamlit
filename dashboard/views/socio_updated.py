"""Visualizações das bases e dos modelos municipais atualizados."""

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.metrics import GRAY, TEAL, chart, number
from src.analytics.dashboard_fields import FEATURES, TARGET
from src.analytics.income_distribution import INCOME_INDICATORS

RENDA = "renda_domiciliar_per_capita_mensal_2022"
IFDM_LABELS = {
    "ifdm_geral_2023": "IFDM geral (2023)",
    "ifdm_educacao_2023": "IFDM Educação (2023)",
    "ifdm_saude_2023": "IFDM Saúde (2023)",
    "ifdm_emprego_renda_2023": "IFDM Emprego e Renda (2023)",
}
LABELS = FEATURES | {
    "populacao_estimada_2026": "População estimada (2026)",
    "pct_eleitorado_superior_completo_2026": "Eleitorado com ensino superior completo (2026)",
    "pct_cobertura_bolsa_familia_2026_08": "Cobertura do Bolsa Família (ago/2026)",
    "pct_populacao_urbana_2022": "População urbana (2022)",
    **IFDM_LABELS,
    "densidade_hab_km2_2026": "Densidade (população 2026 e área 2025)",
    "pct_eleitorado_faixa_etaria_6064_2026": "Eleitorado de 60 a 64 anos (2026)",
    **{
        f"renda_pct_{key}_2022": f"{label} (Censo 2022)" for key, label in INCOME_INDICATORS.items()
    },
}
SPEC_LABELS = {
    "anterior_idhm": "Anterior · IDHM",
    "atualizado_idhm": "Atualizado · IDHM",
    "atualizado_ifdm": "Atualizado · IFDM",
    "ampliado_idhm": "Ampliado · IDHM",
    "ampliado_ifdm": "Ampliado · IFDM",
}


def development(socio):
    st.subheader("IDHM e IFDM nos municípios")
    if socio is None or not {"idhm_2010", *IFDM_LABELS}.issubset(socio.columns):
        st.info("A comparação entre IDHM e IFDM está indisponível para esta base.")
        return
    st.write(
        "O IDHM de 2010 reúne longevidade, educação e renda. O IFDM de 2023 reúne Educação, "
        "Saúde e Emprego e Renda. Ambos usam escala de 0 a 1, com critérios e anos diferentes. "
        "A distância entre os valores de um município não mede sua evolução ao longo do tempo."
    )
    selected = st.selectbox("Indicador da Firjan", list(IFDM_LABELS), format_func=IFDM_LABELS.get)
    plot = socio[["municipio_ibge", "uf_arquivo", "idhm_2010", selected]].dropna().copy()
    plot.columns = ["Município", "UF", "IDHM (2010)", IFDM_LABELS[selected]]
    st.caption(f"{number(len(plot))} municípios com os dois índices para a comparação.")
    if not plot.empty:
        fig = px.scatter(
            plot,
            x="IDHM (2010)",
            y=IFDM_LABELS[selected],
            hover_name="Município",
            hover_data=["UF"],
            range_x=[0, 1],
            range_y=[0, 1],
            color_discrete_sequence=[TEAL],
            opacity=0.48,
        )
        chart(fig, "development_scatter")
    labels = socio.municipio_ibge.astype("string").str.title() + " · " + socio.uf_arquivo
    choices = dict(zip(socio.codigo_ibge, labels, strict=True))
    code = st.selectbox(
        "Consulte os índices de um município",
        sorted(choices, key=choices.get),
        index=None,
        placeholder="Busque pelo nome",
        format_func=choices.get,
        key="development_city",
    )
    if code is not None:
        row = socio.set_index("codigo_ibge").loc[code]
        items = {"idhm_2010": "IDHM (2010)", **IFDM_LABELS}
        st.dataframe(
            pd.DataFrame(
                {
                    "Indicador": list(items.values()),
                    "Valor": [
                        number(row[key], 4) if pd.notna(row[key]) else "Sem dado" for key in items
                    ],
                }
            ),
            hide_index=True,
        )


def target_correlations(result):
    method = st.radio("Medida de associação", ["Spearman", "Pearson"], horizontal=True)
    matrix = result["correlacoes"][method.lower()]
    index = matrix["index"].index(TARGET)
    rows = pd.DataFrame(
        {
            "Indicador": [LABELS.get(key, key) for key in matrix["columns"]],
            "Coeficiente": matrix["data"][index],
            "Municípios": result["pares"]["data"][index],
            "chave": matrix["columns"],
        }
    )
    # O gráfico principal prioriza indicadores com rótulos e documentação pública.
    rows = rows.loc[rows.chave.isin(LABELS)].dropna(subset=["Coeficiente"])
    rows = rows.loc[rows.Coeficiente.abs().nlargest(12).index].sort_values("Coeficiente")
    if rows.empty:
        return
    fig = px.bar(
        rows,
        x="Coeficiente",
        y="Indicador",
        orientation="h",
        custom_data=["Municípios"],
        color_discrete_sequence=[TEAL],
        range_x=[-1, 1],
    )
    fig.update_traces(
        hovertemplate="%{y}<br>%{x:.3f}<br>%{customdata[0]} municípios<extra></extra>"
    )
    chart(fig.update_layout(height=460, yaxis_title=None), "updated_correlations")
    st.caption(
        "O gráfico mostra as associações com a variação da participação de Lula entre os finalistas. "
        "Pearson mede associação linear. Spearman compara a ordem dos valores."
    )


def model_comparison(result, detailed):
    st.subheader("Como os modelos se saíram em estados fora do treinamento?")
    specs = result["especificacoes"]
    rows = [
        (SPEC_LABELS[key], model["modelo"], model["r2"], model["mae"], model["rmse"])
        for key, spec in specs.items()
        for model in spec["modelos"]
        if model["modelo"] != "Média do treino"
    ]
    metrics = pd.DataFrame(rows, columns=["Versão", "Modelo", "R²", "MAE (p.p.)", "RMSE (p.p.)"])
    best = metrics.loc[metrics["MAE (p.p.)"].idxmin()]
    sample = number(result["n_modelos"])
    st.write(
        f"Na amostra comum de **{sample} municípios**, o menor erro médio foi "
        f"**{number(best['MAE (p.p.)'], 3)} p.p.** ({best['Modelo']}, {best['Versão']})."
    )
    st.dataframe(
        metrics,
        hide_index=True,
        column_config={
            key: st.column_config.NumberColumn(format="%.4f") for key in metrics.columns[2:]
        },
    )
    st.caption(
        "Todos os modelos estimam a mudança da participação de Lula entre os finalistas. "
        "MAE é a distância média entre a estimativa e o valor observado. "
        "RMSE dá mais peso aos erros grandes. R² mede o ajuste em comparação com a média observada."
    )
    if detailed:
        st.caption(
            f"A validação separou {result['n_ufs']} UFs em cinco grupos. Os estados usados "
            "para avaliar cada modelo ficaram inteiramente fora de seu treinamento naquele grupo. "
            "O modelo ampliado usa densidade, uma faixa etária do eleitorado e a proporção de moradores "
            "com renda até um salário mínimo no lugar da renda domiciliar média."
        )
        key = st.selectbox(
            "Versão para ver a importância dos indicadores",
            list(specs),
            index=list(specs).index("ampliado_idhm"),
            format_func=SPEC_LABELS.get,
            key="updated_model_spec",
        )
        model = st.radio(
            "Modelo",
            ["Random Forest", "Regressão linear"],
            horizontal=True,
            key="updated_estimator",
        )
        record = next(row for row in specs[key]["modelos"] if row["modelo"] == model)
        values = record["permutacao_mae"]
        importance = pd.DataFrame(
            {
                "Indicador": [LABELS.get(col, col) for col in values],
                "Mudança no MAE (p.p.)": list(values.values()),
            }
        ).sort_values("Mudança no MAE (p.p.)")
        chart(
            px.bar(
                importance,
                x="Mudança no MAE (p.p.)",
                y="Indicador",
                orientation="h",
                color_discrete_sequence=[GRAY],
            ).update_layout(title="Importância por permutação", yaxis_title=None),
            "updated_importance",
        )
        st.caption(
            "O gráfico mostra quanto o erro mudou ao embaralhar cada indicador nas UFs de avaliação. "
            "O resultado depende dos demais indicadores e não mede efeito causal."
        )


def sources(socio):
    st.subheader("Fontes e atualização dos dados")
    st.caption(
        "As referências vão de 2010 a 2026. Compare os indicadores levando em conta o ano, "
        "o público medido e os municípios com informação disponível."
    )
    rows = [
        (
            "População e porte",
            "IBGE · estimativas de 2026",
            "Jul/2026",
            "Estimativa publicada em agosto. Porte agrupa a população estimada.",
            "populacao_estimada_2026",
        ),
        (
            "Densidade",
            "IBGE · estimativas e áreas territoriais",
            "População 2026 · área 2025",
            "Habitantes estimados por km² da área oficial.",
            "densidade_hab_km2_2026",
        ),
        (
            "Escolaridade",
            "TSE · perfil do eleitorado",
            "Jul/2026",
            "Escolaridade declarada no cadastro eleitoral, sujeita a defasagem.",
            "pct_eleitorado_superior_completo_2026",
        ),
        (
            "Faixas etárias",
            "TSE · perfil do eleitorado",
            "Jul/2026",
            "Eleitores cadastrados. A cobertura varia por faixa.",
            "eleitores_perfil_2026",
        ),
        (
            "Bolsa Família",
            "MDS · Bolsa em Números",
            "Ago/2026",
            "Última edição municipal comparável confirmada antes do pleito. A cobertura usa a pobreza estimada de 2024.",
            "pct_cobertura_bolsa_familia_2026_08",
        ),
        (
            "PIB por habitante",
            "IBGE · PIB dos Municípios",
            "2023",
            "Produção econômica anual por habitante em reais correntes.",
            "pib_per_capita_2023",
        ),
        (
            "Renda domiciliar por pessoa",
            "IBGE · Censo, SIDRA 10295",
            "2022",
            "Rendimento mensal por morador em reais de 2022.",
            RENDA,
        ),
        (
            "Faixas em salários mínimos",
            "IBGE · Censo, SIDRA 10296",
            "2022",
            "Moradores no universo da tabela, com salário mínimo nominal de R$ 1.212.",
            "renda_pct_ate_um_2022",
        ),
        (
            "Urbanização",
            "IBGE · Censo, SIDRA 9923",
            "2022",
            "Proporção da população residente em áreas urbanas segundo o Censo.",
            "pct_populacao_urbana_2022",
        ),
        (
            "IDHM",
            "Atlas Brasil · PNUD, Ipea e FJP",
            "2010",
            "Indicador histórico baseado no Censo de 2010.",
            "idhm_2010",
        ),
        (
            "IFDM geral e Educação",
            "Firjan · edição 2025",
            "2023",
            "Componentes com 20 registros marcados como indisponíveis no ranking.",
            "ifdm_geral_2023",
        ),
        (
            "IFDM Saúde e Emprego e Renda",
            "Firjan · edição 2025",
            "2023",
            "Índices municipais de 0 a 1. Boa Esperança do Norte está fora do ranking.",
            "ifdm_saude_2023",
        ),
        (
            "Malhas",
            "IBGE · Malha Municipal Digital",
            "Eleição 2025 · renda 2022",
            "Os mapas usam limites compatíveis com o período de cada base.",
            None,
        ),
    ]
    if (
        socio is not None
        and "populacao_estimada_2025" in socio
        and "populacao_estimada_2026" not in socio
    ):
        rows[0] = (
            "População e porte",
            "IBGE · estimativas de 2025",
            "Jul/2025",
            "Estimativa anterior.",
            "populacao_estimada_2025",
        )
    table = []
    for indicator, source, period, limit, col in rows:
        coverage = (
            f"{number(socio[col].notna().sum())} de {number(len(socio))}"
            if socio is not None and col in socio
            else "—"
        )
        table.append((indicator, source, period, coverage, limit))
    with st.expander("Ver origem, cobertura e limitações por indicador"):
        st.dataframe(
            pd.DataFrame(
                table,
                columns=[
                    "Indicador",
                    "Fonte",
                    "Referência",
                    "Cobertura municipal",
                    "Como interpretar",
                ],
            ),
            hide_index=True,
        )
        st.markdown(
            "[Estimativas do IBGE](https://www.ibge.gov.br/en/statistics/social/population/18448-estimativas-da-populacao.html) · "
            "[SIDRA](https://sidra.ibge.gov.br/) · [Perfil TSE 2026](https://dadosabertos.tse.jus.br/dataset/eleitorado-2026) · "
            "[Bolsa em Números](https://www.gov.br/mds/pt-br/acoes-e-programas/bolsa-familia/paginas/bolsa-em-numeros) · "
            "[Atlas Brasil](https://www.atlasbrasil.org.br/) · [IFDM](https://www.firjan.com.br/ifdm/downloads/)"
        )
