"""Leitura de correlações e avaliações municipais feitas fora do painel."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.metrics import GRAY, SLATE, TEAL, chart, number
from dashboard.views.socio_updated import LABELS, model_comparison, target_correlations
from src.analytics.dashboard_fields import FEATURES, TARGET, TARGET_LABEL

SHORT = dict(
    zip(
        FEATURES,
        ["População", "Renda", "PIB", "IDHM", "Ensino superior", "Bolsa Família", "Urbanização"],
    )
)
SHORT.update({key: label for key, label in LABELS.items() if key not in SHORT})
SHORT["populacao_estimada_2026"] = "População"
SHORT[TARGET] = "Mudança na participação entre finalistas"


def heatmap(matrix, counts, method):
    items = [
        i
        for i, col in enumerate(matrix["columns"])
        if col
        in [
            "populacao_estimada_2025",
            "populacao_estimada_2026",
            "renda_domiciliar_per_capita_mensal_2022",
            "pib_per_capita_2023",
            "idhm_2010",
            "ifdm_geral_2023",
            "densidade_hab_km2_2026",
            "renda_pct_ate_um_2022",
            TARGET,
        ]
    ]
    columns = [SHORT.get(matrix["columns"][i], matrix["columns"][i]) for i in items]
    fig = go.Figure(
        go.Heatmap(
            z=[[matrix["data"][i][j] for j in items] for i in items],
            x=columns,
            y=columns,
            customdata=[[counts["data"][i][j] for j in items] for i in items],
            zmin=-1,
            zmax=1,
            zmid=0,
            colorscale=[[0, SLATE], [0.5, "#f7f7f7"], [1, TEAL]],
            texttemplate="%{z:.2f}",
            hovertemplate="%{y} × %{x}<br>Correlação %{z:.3f}<br>Municípios %{customdata}<extra></extra>",
        )
    )
    return fig.update_layout(title=method, height=415, yaxis={"autorange": "reversed"})


QUESTIONS = {
    "População": "Municípios maiores apresentaram resultados diferentes?",
    "Renda": "Municípios de maior renda votaram de maneira diferente?",
    "PIB": "O tamanho da economia local está associado à mudança eleitoral?",
    "IDHM": "O desenvolvimento humano apresenta associação?",
    "Ensino superior": "A escolaridade está associada à mudança eleitoral?",
    "Bolsa Família": "Qual associação foi observada com programas sociais?",
    "Urbanização": "Existem diferenças relacionadas à urbanização?",
}


def comparison(socio, feature, detailed, quartiles=None):
    income = SHORT[feature] == "Renda"
    population = SHORT[feature] == "População"
    title = f"Variação eleitoral por grupos de {SHORT[feature].lower()}"
    range_label = (
        "Faixa de renda mensal por pessoa (R$)" if income else f"Faixa de {LABELS[feature]}"
    )
    if income:
        st.write(
            "Os municípios são agrupados pela renda domiciliar mensal por pessoa em 2022. "
            "Cada barra mostra quanto variou, em média, o percentual de votos de Lula entre os dois finalistas."
        )
    sample = socio[[feature, TARGET]].dropna().copy()
    if sample.empty:
        st.info("Nenhum município tem os dois valores necessários para a comparação.")
        return
    bins, limits = pd.qcut(sample[feature], 4, duplicates="drop", retbins=True)
    count = len(bins.cat.categories)
    if count < 2:
        st.info("Variação insuficiente para formar grupos nesse indicador.")
        return
    names = (
        ["Baixo", "Médio-baixo", "Médio-alto", "Alto"]
        if count == 4
        else {2: ["Baixo", "Alto"], 3: ["Baixo", "Médio", "Alto"]}[count]
    )
    if income:
        names = {
            2: ["Menor renda", "Maior renda"],
            3: ["Menor renda", "Renda intermediária", "Maior renda"],
            4: ["Menor renda", "Renda média-baixa", "Renda média-alta", "Maior renda"],
        }[count]
    elif population:
        names = {
            2: ["Menos populosos", "Mais populosos"],
            3: ["Menos populosos", "Porte intermediário", "Mais populosos"],
            4: ["Menos populosos", "Porte médio-baixo", "Porte médio-alto", "Mais populosos"],
        }[count]
    sample["Grupo"] = bins.cat.rename_categories(names)
    grouped = (
        sample.groupby("Grupo", observed=True)[TARGET].agg(Media="mean", N="size").reset_index()
    )
    summary = (
        quartiles.loc[quartiles.indicador.eq(feature)].sort_values("grupo")
        if quartiles is not None
        else None
    )
    if summary is not None and len(summary) == count:
        grouped = pd.DataFrame(
            {
                "Grupo": [names[i - 1] for i in summary.grupo],
                "Media": summary.media_pp.to_numpy(),
                "N": summary.municipios.to_numpy(),
            }
        )
        bounds = zip(summary.limite_inferior, summary.limite_superior, strict=True)
    else:
        bounds = ((limits[i], limits[i + 1]) for i in grouped.Grupo.cat.codes)
    digits = 6 if feature == "idhm_2010" else 2
    grouped[range_label] = [
        f"{'De' if i == 0 else 'Acima de'} {number(low, digits)} até {number(high, digits)}"
        for i, (low, high) in enumerate(bounds)
    ]
    grouped["Municípios"] = grouped.N.map(number)
    grouped["Variação média (p.p.)"] = grouped.Media.map(lambda x: number(x, 2, True))
    top = grouped.loc[grouped.Media.idxmax()]
    st.write(
        f"**{top.Grupo}** registrou a maior variação média para Lula entre os finalistas "
        f"({number(top.Media, 2, True)} p.p.), entre {number(len(sample))} municípios com ambos os dados."
    )
    chart(
        px.bar(
            grouped,
            x="Grupo",
            y="Media",
            text="Variação média (p.p.)",
            custom_data=[range_label, "Municípios"],
            labels={
                "Grupo": "Grupos de renda" if income else f"Grupos por {SHORT[feature].lower()}",
                "Media": "Mudança média no percentual de Lula (p.p.)",
            },
            title=title,
            color_discrete_sequence=[TEAL],
        ).update_traces(
            hovertemplate=f"<b>%{{x}}</b><br>{range_label} %{{customdata[0]}}"
            "<br>Municípios %{customdata[1]}<br>Variação média %{text} p.p.<extra></extra>"
        ),
        "quartile_bar",
    )
    display = grouped[["Grupo", range_label, "Municípios", "Variação média (p.p.)"]]
    st.dataframe(display, hide_index=True)
    st.caption(
        "Os grupos ordenam os municípios do menor ao maior valor do indicador, com "
        "quantidades semelhantes em cada faixa. Empates podem alterar as contagens ou "
        "reduzir o número de faixas. Os limites exibidos são arredondados. "
        "Cada município tem o mesmo peso na média. "
        "A participação aqui considera apenas os votos em Lula e Flávio."
    )
    if detailed:
        chart(
            px.box(
                sample,
                x="Grupo",
                y=TARGET,
                points=False,
                labels={TARGET: TARGET_LABEL},
                title=f"Distribuição dentro dos grupos de {SHORT[feature].lower()}",
                color_discrete_sequence=[TEAL],
            ),
            "quartile_box",
        )


def associations(result, detailed):
    st.subheader("Quais associações se destacam?")
    if not result or not result.get("correlacoes") or not result.get("pares"):
        st.info("Correlações pré-calculadas indisponíveis para esta versão dos dados.")
        return
    if "especificacoes" in result:
        target_correlations(result)
    matrix = result["correlacoes"]["spearman"]
    row = matrix["data"][matrix["index"].index(TARGET)]
    pairs = sorted(
        (
            (col, val)
            for col, val in zip(matrix["columns"], row, strict=True)
            if col != TARGET and col in LABELS and pd.notna(val)
        ),
        key=lambda pair: abs(pair[1]),
        reverse=True,
    )
    for col, val in pairs[:3]:
        direction = "tendeu a ser maior" if val > 0 else "tendeu a ser menor"
        explanation = (
            f"A mudança na participação de Lula {direction} onde o indicador era maior."
            if val
            else "Não houve associação monotônica na amostra."
        )
        st.write(f"**{SHORT.get(col, col)} · {number(val, 3, True)}**. {explanation}")
    st.caption(
        "A correlação por postos compara a ordem dos valores. Perto de zero, a associação "
        "é mais fraca. Perto de −1 ou +1, é mais forte. Os dados não estabelecem causalidade."
    )
    if detailed:
        for method in ("Pearson", "Spearman"):
            chart(
                heatmap(result["correlacoes"][method.lower()], result["pares"], method),
                f"heat_{method}",
            )
        st.caption("Passe sobre as células para consultar a quantidade de observações de cada par.")


def socioeconomic(socio, result, quartiles=None):
    st.header("O perfil dos municípios ajuda a entender as diferenças?")
    if socio is None or TARGET not in socio:
        st.info("Base socioeconômica municipal indisponível.")
        return
    features = [c for c in LABELS if c in socio and socio[c].notna().any()]
    detailed = st.checkbox("Exibir detalhes estatísticos e metodologia", key="socio_details")
    if features:
        income = next((col for col in features if SHORT[col] == "Renda"), features[0])
        feature = st.selectbox(
            "Indicador socioeconômico",
            features,
            index=features.index(income),
            format_func=LABELS.get,
            key="quartile_feature",
        )
        st.subheader(
            QUESTIONS.get(
                SHORT[feature], "Como esse indicador se relaciona com a mudança eleitoral?"
            )
        )
        comparison(socio, feature, detailed, quartiles)
    else:
        st.info("Nenhum indicador socioeconômico disponível para comparar municípios.")

    associations(result, detailed)
    if result and "especificacoes" in result:
        model_comparison(result, detailed)
        return
    st.subheader("Quanto os modelos erraram em estados que ficaram de fora do treinamento?")
    if not result or not result.get("modelos"):
        st.info("Avaliações pré-calculadas de Regressão linear e Random Forest indisponíveis.")
        return
    for model in result["modelos"]:
        st.write(
            f"**{model['modelo']}** teve erro absoluto médio de **{number(model['mae'], 2)} "
            "pontos percentuais**. Ele mede a distância média entre a estimativa e o valor observado."
        )
    st.caption(
        "O R² compara os erros quadráticos com a referência da média observada. Valores negativos "
        "indicam desempenho inferior a essa referência."
    )
    forest = next((m for m in result["modelos"] if m["modelo"] == "Random Forest"), {})
    linear = next((m for m in result["modelos"] if m["modelo"] == "Regressão linear"), {})
    if detailed:
        st.caption(
            f"Cobertura dos modelos: {number(result['n_modelos'])} municípios completos de "
            f"{number(result['n_total'])}, em {result['n_ufs']} estados. A validação separou "
            "os estados de treino e avaliação em cinco partições."
        )
        metrics = pd.DataFrame(result["modelos"]).rename(
            columns={"modelo": "Modelo", "r2": "R²", "mae": "MAE", "rmse": "RMSE"}
        )
        st.dataframe(metrics[["Modelo", "R²", "MAE", "RMSE"]], hide_index=True)
        st.caption(
            "MAE e RMSE são apresentados em pontos percentuais. O RMSE dá mais peso a erros grandes. "
            "Os indicadores municipais têm anos de referência e coberturas distintos. "
            "Os resultados agregados não descrevem escolhas individuais."
        )
        coverage = pd.DataFrame(
            {
                "Indicador": [FEATURES[c] for c in features],
                "Municípios com dados": [number(socio[c].notna().sum()) for c in features],
            }
        )
        st.dataframe(coverage, hide_index=True)
    plots = [
        (
            forest.get("permutacao_mae", {}),
            "Importância dos fatores no modelo",
            "Variação do erro ao embaralhar o indicador (p.p.)",
            "rf_importance",
            TEAL,
        ),
    ]
    if detailed:
        plots.append(
            (
                linear.get("coef_padronizado", {}),
                "Regressão · coeficientes padronizados",
                "p.p. por desvio-padrão",
                "coef_linear",
                GRAY,
            )
        )
    for values, title, unit, key, color in plots:
        if not values:
            st.info(f"Resultados indisponíveis para {title.lower()}.")
            continue
        frame = pd.DataFrame(
            {"Indicador": [SHORT[c] for c in values], unit: list(values.values())}
        ).sort_values(unit)
        chart(
            px.bar(
                frame,
                x=unit,
                y="Indicador",
                orientation="h",
                title=title,
                color_discrete_sequence=[color],
            ),
            key,
        )
        if key == "rf_importance":
            st.caption(
                "A importância por permutação mede quanto o erro muda quando se embaralha "
                "um indicador nos estados de avaliação. Valores negativos indicam queda do erro. "
                "A medida depende do modelo e dos indicadores incluídos."
            )
