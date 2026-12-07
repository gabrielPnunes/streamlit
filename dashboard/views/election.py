"""Narrativa nacional e indicadores de participação."""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.metrics import (
    CANDIDATES,
    GRAY,
    LIGHT,
    SLATE,
    TEAL,
    cards,
    chart,
    number,
)
from dashboard.components.territory import state_name
from src.analytics.dashboard_fields import TARGET


def waterfall(n):
    initial = n.Lula_1T + n.Flavio_1T
    final = n.Lula_2T + n.Flavio_2T
    relative = [n.Pool_3Via_1T - n.Pool_Outros_2T, n.Delta_BN, n.Delta_Comparecimento]
    if any(pd.isna(relative)) or initial + sum(relative) != final:
        return None
    return go.Figure(
        go.Waterfall(
            x=[
                "Votos dos demais candidatos",
                "Redução de brancos e nulos",
                "Aumento do comparecimento",
                "Total de votos adicionais dos finalistas",
            ],
            y=[*relative, 0],
            measure=["relative", "relative", "relative", "total"],
            text=[*(number(v, signed=True) for v in relative), number(final - initial)],
            textposition="outside",
            connector={"line": {"color": GRAY}},
            increasing={"marker": {"color": TEAL}},
            decreasing={"marker": {"color": SLATE}},
            totals={"marker": {"color": "#14243B"}},
        )
    ).update_layout(height=390, yaxis_title="Votos", title="Como os votos adicionais se somam")


def story(n, states):
    first = n.Margem_1T
    second = n.Margem_2T
    lead = "Lula" if second > 0 else "Flávio" if second < 0 else "Nenhum finalista"
    flipped = first * second < 0
    st.header(
        f"{lead} termina o segundo turno com {number(abs(second))} votos de vantagem"
        if second
        else "Os finalistas encerraram o segundo turno empatados"
    )
    for column, (name, full_name, ballot, field) in zip(
        st.columns(2),
        [
            ("Lula", "Luiz Inácio Lula da Silva", 13, "Lula"),
            ("Flávio", "Flávio Bolsonaro", 22, "Flavio"),
        ],
        strict=True,
    ):
        with column.container(border=True, key=f"candidate_{field.lower()}"):
            st.html(f'<strong style="color:{CANDIDATES[name]}">{full_name} · {ballot}</strong>')
            st.metric(
                "Dos votos válidos no 2º turno",
                number(n[f"Share_{field}_2T_%"], 2) + "%",
                help="Percentual sobre todos os votos válidos do segundo turno.",
            )
            st.write(
                f"**{number(n[f'{field}_2T'])} votos** · "
                f"{number(n[f'Saldo_{field}'], signed=True)} desde o primeiro turno"
            )
    cards(
        [
            ("Votos válidos", number(n.Validos_2T), "Segundo turno"),
            ("Diferença entre os candidatos", number(abs(second)), "Votos no segundo turno"),
            ("Comparecimento", number(n.Comparecimento_2T), "Pessoas no segundo turno"),
            (
                "Zonas que mudaram de liderança",
                number(n.Zonas_Viradas_Lula + n.Zonas_Viradas_Flavio),
                f"{number(n.Zonas_Viradas_Lula)} para Lula · {number(n.Zonas_Viradas_Flavio)} para Flávio",
            ),
        ]
    )
    a, b = st.columns(2)
    turns = ["1º turno", "2º turno"]
    with a:
        fig = go.Figure()
        for label, field in [("Lula", "Lula"), ("Flávio", "Flavio"), ("Demais candidatos", None)]:
            votes = [
                n[f"{field}_{t}T"]
                if field
                else n[f"Validos_{t}T"] - n[f"Lula_{t}T"] - n[f"Flavio_{t}T"]
                for t in (1, 2)
            ]
            percentages = [
                100 * value / n[f"Validos_{t}T"] if n[f"Validos_{t}T"] else 0
                for t, value in enumerate(votes, 1)
            ]
            fig.add_bar(
                name=label,
                x=percentages,
                y=turns,
                orientation="h",
                marker_color=CANDIDATES.get(label, GRAY),
                text=[f"{number(v, 2)}%" if v else "" for v in percentages],
                customdata=[number(v) for v in votes],
                hovertemplate="%{text} · %{customdata} votos",
            )
        chart(
            fig.update_layout(
                title="Como se dividiram os votos válidos?",
                barmode="stack",
                xaxis={"range": [0, 100], "ticksuffix": "%"},
                yaxis_autorange="reversed",
                legend={"orientation": "h"},
            ),
            "placar",
        )
        st.caption("Cada barra corresponde a todos os votos válidos de um turno.")
    with b:
        margin = pd.DataFrame({"Turno": turns, "Margem": [first, second]})
        margin["Liderança"] = [
            "Lula" if v > 0 else "Flávio" if v < 0 else "Empate" for v in margin.Margem
        ]
        margin["Rótulo"] = margin.Margem.map(lambda v: number(v, signed=True))
        chart(
            px.bar(
                margin,
                x="Turno",
                y="Margem",
                color="Liderança",
                text="Rótulo",
                color_discrete_map=CANDIDATES | {"Empate": GRAY},
                labels={"Margem": "Lula − Flávio (votos)"},
                title=f"Margem mudou {number(n.Delta_Margem, signed=True)} votos",
            ),
            "margem",
        )
    st.caption(
        f"{'A liderança nacional se inverteu. ' if flipped else ''}"
        f"Sobre todos os válidos, Lula ganhou {number(n.Delta_Share_Lula_pp, 2, True)} p.p. e "
        f"Flávio {number(n.Delta_Share_Flavio_pp, 2, True)} p.p. "
        f"No recorte bilateral, Lula variou {number(n.Delta_Share_Bilateral_Lula_pp, 2, True)} p.p."
    )
    fig = waterfall(n)
    if fig is not None:
        chart(fig, "waterfall")
        st.caption(
            "A soma é uma identidade contábil. A primeira barra desconta votos de outros candidatos no segundo turno. "
            "Os totais agregados não identificam o trajeto de votos individuais."
        )
    else:
        st.info("Decomposição indisponível para os dados selecionados.")

    labels = {
        "Ganho líquido de votos de Lula": "Saldo_Lula",
        "Ganho líquido de votos de Flávio": "Saldo_Flavio",
        "Ganho de participação de Lula": "Delta_Share_Lula_pp",
        "Zonas que mudaram para Lula": "Zonas_Viradas_Lula",
    }
    what = st.selectbox("Ordenar ranking estadual por", list(labels), key="story_ranking")
    ranked = states.loc[states.uf_arquivo.ne("ZZ")].sort_values(labels[what]).tail(12)
    col = labels[what]
    if ranked.empty:
        st.info("Ranking estadual indisponível.")
        return
    ranked = ranked.assign(Estado=ranked.uf_arquivo.map(state_name))
    top = ranked.iloc[-1]
    digits = 2 if col.endswith("_pp") else 0
    fig = px.bar(
        ranked,
        x=col,
        y="Estado",
        orientation="h",
        labels={col: what},
        title=f"{top.Estado} tem o maior valor neste ranking",
    )
    fig.update_traces(
        marker_color=[GRAY] * (len(ranked) - 1)
        + [CANDIDATES["Lula" if "Lula" in what else "Flávio"]],
        text=[""] * (len(ranked) - 1) + [number(top[col], digits)],
        textposition="outside",
        cliponaxis=False,
    )
    chart(fig.update_layout(height=385), "ranking_historia")
    with st.expander("Inversões por UF e no Exterior"):
        s = states[
            [
                "uf_arquivo",
                "Zonas_Viradas_Lula",
                "Zonas_Viradas_Flavio",
                "Municipios_Virados_Lula",
                "Municipios_Virados_Flavio",
            ]
        ]
        st.dataframe(s.sort_values("Zonas_Viradas_Lula", ascending=False), hide_index=True)


def attendance(n, states, municipalities):
    st.header("Como mudou a participação?")
    cards(
        [
            (
                "Mais pessoas foram votar?",
                number(n.Delta_Comparecimento, signed=True),
                "Diferença no número de pessoas que compareceram",
            ),
            (
                "Menos pessoas deixaram de votar?",
                number(-n.Reducao_Abstencao, signed=True),
                f"Variação da abstenção: {number(-n.Reducao_Abstencao_pp, 2, True)} ponto(s) percentual(is)",
            ),
            (
                "O que aconteceu com brancos e nulos?",
                number(-n.Delta_BN, signed=True),
                f"{number(n.BN_1T)} no primeiro turno e {number(n.BN_2T)} no segundo",
            ),
        ]
    )
    fig = go.Figure()
    for label, field, color in [
        ("Compareceram", "Comparecimento", TEAL),
        ("Não compareceram", "Abstencao", GRAY),
    ]:
        values = [n[f"{field}_{t}T"] for t in (1, 2)]
        percentages = [
            100 * value / n[f"Aptos_{t}T"]
            if pd.notna(n[f"Aptos_{t}T"]) and n[f"Aptos_{t}T"]
            else None
            for t, value in enumerate(values, 1)
        ]
        fig.add_bar(
            name=label,
            x=percentages,
            y=["1º turno", "2º turno"],
            orientation="h",
            marker_color=color,
            text=[
                f"{number(p, 2)}% · {number(v)}" if p is not None else ""
                for p, v in zip(percentages, values, strict=True)
            ],
        )
    chart(
        fig.update_layout(
            barmode="stack",
            xaxis={"range": [0, 100], "ticksuffix": "%"},
            yaxis_autorange="reversed",
            legend={"orientation": "h"},
            title="De cada 100 eleitores aptos, quantos votaram?",
        ),
        "participacao",
    )
    st.caption("O cálculo usa os eleitores aptos em seções instaladas em cada turno.")
    with st.expander("Totais de participação por turno"):
        st.table(
            pd.DataFrame(
                {
                    "Indicador": [
                        "Eleitores aptos",
                        "Compareceram",
                        "Não compareceram",
                        "Brancos e nulos",
                    ],
                    **{
                        f"{t}º turno": [
                            number(n[f"{field}_{t}T"])
                            for field in ("Aptos", "Comparecimento", "Abstencao", "BN")
                        ]
                        for t in (1, 2)
                    },
                }
            ).set_index("Indicador")
        )

    grain = st.radio(
        "Comparar territórios", ["Estados", "Municípios"], horizontal=True, key="attendance_grain"
    )
    red = "Reducao_Abstencao_pp"
    picked = states if grain == "Estados" else municipalities
    if picked is not None:
        fa = picked.loc[picked.uf_arquivo.ne("ZZ")]
        fa = fa.assign(Estado=fa.uf_arquivo.map(state_name))
        name = "Estado" if grain == "Estados" else "NM_MUNICIPIO"
        if grain == "Municípios":
            selected = st.selectbox(
                "Estado no gráfico",
                ["Todas", *sorted(fa.uf_arquivo.unique())],
                key="attendance_uf",
                format_func=state_name,
            )
            if selected != "Todas":
                fa = fa.loc[fa.uf_arquivo.eq(selected)]
        points = fa.dropna(subset=[red, TARGET])
        if not points.empty:
            fig = px.scatter(
                points,
                x=red,
                y=TARGET,
                hover_name=name,
                hover_data=["uf_arquivo"] if grain != "UF" else [],
                labels={
                    red: "Redução da abstenção (p.p.)",
                    TARGET: "Ganho bilateral de Lula (p.p.)",
                },
                title="Redução da abstenção e ganho bilateral por território",
            )
            fig.update_traces(
                marker={"color": TEAL, "opacity": 0.52, "size": 8 if grain == "Estados" else 5}
            )
            fig.add_vline(x=0, line_color=LIGHT)
            fig.add_hline(y=0, line_color=LIGHT)
            extremes = points.loc[~points.index.duplicated()].nlargest(1, red)
            for _, point in extremes.iterrows():
                fig.add_annotation(
                    x=point[red],
                    y=point[TARGET],
                    text=str(point[name]),
                    showarrow=True,
                    ax=-36,
                    ay=-28,
                )
            chart(fig, "scatter_participacao")
            st.caption(
                "Cada ponto representa um território. À direita, a abstenção caiu mais. Acima, Lula ganhou mais participação entre os votos nos dois finalistas. A posição dos pontos descreve uma associação e não demonstra causa."
            )
        else:
            st.info("Não há pares com abstenção e ganho bilateral disponíveis nesse recorte.")
    else:
        st.info("Dados municipais indisponíveis para o gráfico de dispersão.")

    a, b = st.columns(2)
    with a:
        cols = {
            "Redução da taxa de abstenção": "Reducao_Abstencao_pp",
            "Redução de brancos e nulos": "Delta_BN",
            "Aumento de comparecimento": "Delta_Comparecimento",
        }
        label = st.selectbox("Ordenar por", list(cols), key="attendance_ranking")
        c = cols[label]
        ranked = states.loc[states.uf_arquivo.ne("ZZ"), ["uf_arquivo", c]].dropna().nlargest(12, c)
        ranked = ranked.assign(Estado=ranked.uf_arquivo.map(state_name)).sort_values(c)
        if not ranked.empty:
            chart(
                px.bar(
                    ranked,
                    x=c,
                    y="Estado",
                    orientation="h",
                    labels={c: label},
                    color_discrete_sequence=[TEAL],
                    title=f"{ranked.iloc[-1].Estado} lidera o recorte",
                ),
                "ranking_participacao",
            )
        with st.expander("Ver valores estaduais deste ranking"):
            st.dataframe(ranked[["Estado", c]].rename(columns={c: label}), hide_index=True)
    with b, st.expander("Como as variações se decompõem?"):
        identities = {
            "Saldo dos finalistas": (
                "Saldo_Finalistas",
                {
                    "Votos dos demais candidatos no 1º turno": "Pool_3Via_1T",
                    "− Outros do 2º turno": "Pool_Outros_2T",
                    "Redução de brancos e nulos": "BN",
                    "Variação do comparecimento": "Comparecimento",
                },
            ),
            "Variação dos válidos": (
                "Delta_Validos",
                {
                    "Redução de brancos e nulos": "BN",
                    "Variação do comparecimento": "Comparecimento",
                },
            ),
            "Variação do comparecimento": (
                "Delta_Comparecimento",
                {
                    "Variação de aptos": "Aptos",
                    "Redução da abstenção": "Reducao_Abstencao",
                },
            ),
        }
        choice = st.selectbox(
            "Decomposição para os pesos", list(identities), key="attendance_weights"
        )
        denominator, weights = identities[choice]
        frame = pd.DataFrame(
            {
                "Componente": list(weights),
                "Peso (%)": [n[f"Peso_{value}_em_{denominator}_%"] for value in weights.values()],
            }
        )
        st.dataframe(
            frame,
            hide_index=True,
            column_config={"Peso (%)": st.column_config.NumberColumn(format="%.2f")},
        )
        st.caption(
            "Pesos podem ser negativos ou passar de 100%, conforme o sinal e a magnitude do saldo."
        )
