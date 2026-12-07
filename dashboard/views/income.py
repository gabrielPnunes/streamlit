"""Distribuição censitária e associações agregadas com a mudança eleitoral."""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.metrics import GRAY, TEAL, chart, number
from dashboard.components.territory import state_name
from dashboard.data import load
from dashboard.views.geography import municipal_center
from src.analytics.income_distribution import (
    BANDS,
    ELECTION_INDICATORS,
    INCOME_INDICATORS,
    SALARY,
    SIDRA_TABLE,
)


def distribution_chart(selected):
    fig = go.Figure()
    rows = []
    palette = ["#0F5A54", "#0F766E", TEAL, "#619A95", "#B3CDC9"]
    for (band, (name, bounds, _)), color in zip(BANDS.items(), palette, strict=True):
        pct = [row[f"pct_{band}"] for _, row in selected]
        people = [row[f"pessoas_{band}"] for _, row in selected]
        fig.add_bar(
            name=name,
            y=[territory for territory, _ in selected],
            x=pct,
            orientation="h",
            marker_color=color,
            text=[f"{number(v, 2)}%" if v >= 6 else "" for v in pct],
            customdata=[
                [number(p, 2), number(n), bounds] for p, n in zip(pct, people, strict=True)
            ],
            hovertemplate=f"<b>%{{y}}</b><br>{name}<br>%{{customdata[2]}}"
            "<br>%{customdata[0]}% · %{customdata[1]} pessoas<extra></extra>",
        )
        for i, (territory, _) in enumerate(selected):
            rows.append((territory, name, bounds, number(people[i]), f"{number(pct[i], 2)}%"))
    chart(
        fig.update_layout(
            barmode="stack",
            height=310,
            yaxis_autorange="reversed",
            xaxis={"ticksuffix": "%", "title": "Percentual de moradores no universo da tabela"},
            legend={"orientation": "h", "y": -0.25},
            margin={"t": 12, "b": 115},
        ),
        "income_distribution",
    )
    with st.expander("Ver contagens e percentuais das cinco faixas"):
        st.dataframe(
            pd.DataFrame(
                rows,
                columns=[
                    "Território",
                    "Faixa de renda por pessoa",
                    "Em reais de 2022",
                    "Pessoas",
                    "Percentual",
                ],
            ),
            hide_index=True,
        )


def income_map(data, geo_dir, state):
    st.subheader("Onde mais moradores viviam com até um salário mínimo por pessoa?")
    scope = st.radio(
        "Nível do mapa de renda", ["Estados", "Municípios"], horizontal=True, key="income_map_scope"
    )
    municipal = scope == "Municípios"
    path = geo_dir / ("brasil_municipios.geojson" if municipal else "brasil_uf.geojson")
    geo = load(path)
    if not isinstance(geo, dict) or not geo.get("features"):
        st.info(
            "A malha deste mapa está indisponível. Os gráficos e as contagens seguem disponíveis."
        )
        return
    prop = "CD_MUN" if municipal else "CD_UF"
    name = "NM_MUN" if municipal else "NM_UF"
    features = [
        f
        for f in geo["features"]
        if not (municipal and state) or f["properties"]["SIGLA_UF"] == state
    ]
    lookup = data.loc[data.nivel.eq("6" if municipal else "3")].set_index("codigo").pct_ate_um
    observed, missing, values, info = [], [], [], []
    for feature in features:
        properties = feature["properties"]
        value = lookup.get(str(properties[prop]))
        if pd.isna(value):
            missing.append(feature)
        else:
            observed.append(feature)
            values.append(value)
            info.append(f"{properties[name]} · {number(value, 2)}%")
    if not observed:
        st.info("Não há territórios com renda e geometria para este recorte.")
        return

    fig = go.Figure()
    for polygons, z, text, opts in [
        (
            observed,
            values,
            info,
            {
                "colorscale": [[0, "#edf6f5"], [1, "#0F5A54"]],
                "showscale": True,
                "colorbar": {"ticksuffix": "%"},
            },
        ),
        (
            missing,
            [0] * len(missing),
            [f"{f['properties'][name]} · Sem dado de 2022" for f in missing],
            {"colorscale": [[0, GRAY], [1, GRAY]], "showscale": False},
        ),
    ]:
        if polygons:
            fig.add_trace(
                go.Choroplethmap(
                    geojson={"type": "FeatureCollection", "features": polygons},
                    featureidkey=f"properties.{prop}",
                    locations=[str(f["properties"][prop]) for f in polygons],
                    z=z,
                    zmin=0,
                    zmax=100,
                    text=text,
                    hovertemplate="%{text}<extra></extra>",
                    marker_line_width=0.25 if municipal else 0.8,
                    **opts,
                )
            )
    center, zoom = (
        municipal_center(features) if municipal and state else ({"lat": -14.5, "lon": -53}, 3.1)
    )
    chart(
        fig.update_layout(
            map={"style": "white-bg", "center": center, "zoom": zoom}, height=610, margin={"t": 12}
        ),
        "income_map",
    )
    st.caption(
        "Tons mais escuros indicam um percentual maior de moradores com renda domiciliar de até R$ 1.212 por pessoa. "
        "A malha do IBGE é de 2022. Cinza indica área sem dado na tabela. "
        "Use os filtros acima para consultar também os valores em texto."
    )


def correlations(result):
    st.subheader("Como a composição de renda se relaciona com a variação eleitoral?")
    if result is None:
        st.info("Correlações municipais indisponíveis para esta execução.")
        return
    outcome = st.selectbox(
        "Variação entre o primeiro e o segundo turno",
        list(ELECTION_INDICATORS),
        format_func=ELECTION_INDICATORS.get,
        key="income_outcome",
    )
    rows = result.loc[result.variacao.eq(outcome)].copy()
    rows["Faixa"] = rows.faixa.map(INCOME_INDICATORS)
    view = rows[["Faixa", "municipios", "pearson", "spearman"]].rename(
        columns={
            "municipios": "Municípios analisados",
            "pearson": "Pearson",
            "spearman": "Spearman",
        }
    )
    for column in ("Pearson", "Spearman"):
        view[column] = view[column].map(lambda v: number(v, 3, True))
    view["Municípios analisados"] = view["Municípios analisados"].map(number)
    st.dataframe(view, hide_index=True)
    st.caption(
        "Cada município vale uma observação. Valores positivos indicam que municípios com mais moradores na faixa "
        "tenderam a registrar valores maiores na variação selecionada. Valores negativos indicam a direção oposta. "
        "Pearson mede associação linear; Spearman compara a ordem dos municípios. "
        "Os percentuais das cinco faixas fazem parte do mesmo total e devem ser interpretados em conjunto. "
        "Essas associações não identificam como pessoas de cada faixa votaram nem demonstram causa."
    )


def income_distribution(directory, geo_dir, *, analysis_dir=None):
    st.subheader("Como a renda se distribui entre os moradores?")
    data = load(
        directory / "distribuicao.parquet",
        required_columns=[
            "codigo",
            "nivel",
            "municipio",
            "uf_arquivo",
            "total_sidra",
            *(f"pct_{band}" for band in INCOME_INDICATORS),
            *(f"pessoas_{band}" for band in INCOME_INDICATORS),
        ],
    )
    if data is None:
        st.info(
            "A distribuição do Censo 2022 está indisponível. Os quartis municipais continuam disponíveis."
        )
        return
    st.write(
        "A renda domiciliar por pessoa é a renda do domicílio dividida pelo número de moradores. "
        f"As faixas usam o salário mínimo de 2022, de **R$ {number(SALARY)}**. "
        "As barras mostram a distribuição dos moradores entre as faixas. Os quartis agrupam municípios pela renda média."
    )
    selected = [("Brasil", data.loc[data.nivel.eq("1")].iloc[0])]
    states = data.loc[data.nivel.eq("3")].set_index("uf_arquivo")
    municipalities = data.loc[data.nivel.eq("6")].set_index("codigo")
    a, b = st.columns(2)
    state = a.selectbox(
        "Estado",
        sorted(states.index, key=state_name),
        index=None,
        placeholder="Escolha um estado para comparar",
        format_func=state_name,
        key="income_state",
    )
    if state is not None:
        selected.append((state_name(state), states.loc[state]))
        municipalities = municipalities.loc[municipalities.uf_arquivo.eq(state)]
    labels = {
        code: f"{row.municipio if pd.notna(row.municipio) else code} · {row.uf_arquivo}"
        for code, row in municipalities.iterrows()
    }
    city = b.selectbox(
        "Município",
        sorted(labels, key=labels.get),
        index=None,
        placeholder="Busque um município",
        format_func=labels.get,
        key="income_city",
    )
    if city is not None:
        selected.append((labels[city], municipalities.loc[city]))
    territory, row = selected[-1]
    st.metric(
        f"{territory} · até 1 salário mínimo por pessoa",
        f"{number(row.pct_ate_um, 2)}%",
        help=f"{number(row.pessoas_ate_um)} de {number(row.total_sidra)} moradores da tabela.",
    )
    distribution_chart(selected)
    st.caption(
        "O denominador é o total publicado para moradores de domicílios particulares permanentes ocupados. "
        "A tabela exclui pensionistas, empregados domésticos e parentes desses empregados no próprio domicílio. "
        "Pessoas sem rendimento entram na primeira faixa. O arredondamento pode afetar a soma dos percentuais."
    )
    income_map(data, geo_dir, state)
    correlations(
        load(
            (
                analysis_dir / "correlacoes_faixas_renda.parquet"
                if analysis_dir
                else directory / "correlacoes.parquet"
            ),
            required_columns=[
                "faixa",
                "variacao",
                "municipios",
                "pearson",
                "spearman",
            ],
        )
    )
    st.caption(f"Fonte: [Censo Demográfico 2022 · SIDRA 10296]({SIDRA_TABLE}).")
