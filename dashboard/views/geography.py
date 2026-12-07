"""Mapas eleitorais com malhas administrativas e recorte do exterior."""

from math import log2

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from dashboard.components.metrics import BLUE, GRAY, RED, SLATE, TEAL, cards, chart, number
from dashboard.components.territory import state_name
from dashboard.data import load
from src.analytics.dashboard_fields import FEATURES

LAYERS = {
    "Inversão de liderança": "Onde houve mudança de liderança?",
    "Saldo líquido": "Onde os candidatos mais ganharam votos?",
    "Ganho de participação": "Onde ganharam participação percentual?",
    "Redução da abstenção": "Onde a abstenção diminuiu?",
}
CATEGORIES = {
    "Para Lula": RED,
    "Para Flávio": BLUE,
    "Sem mudança": GRAY,
    "Empate": SLATE,
    "Sem dados": "#d8d0e7",
}


def municipal_center(features):
    points = []

    def visit(node):
        if isinstance(node, list) and len(node) >= 2 and isinstance(node[0], (int, float)):
            points.append(node[:2])
        elif isinstance(node, list):
            for child in node:
                visit(child)

    for feature in features:
        visit(feature["geometry"].get("coordinates", []))
    if not points:
        return {"lat": -14.5, "lon": -53}, 3.0
    lon, lat = zip(*points, strict=True)
    span = max(max(lon) - min(lon), max(lat) - min(lat), 0.1)
    zoom = min(10.5, max(3, 7.7 - log2(span)))
    return {"lat": (min(lat) + max(lat)) / 2, "lon": (min(lon) + max(lon)) / 2}, zoom


def choropleth(data, geo, key, feature_key, layer, finalist, municipal, focus):
    values = {
        "Saldo líquido": (f"Saldo_{finalist}", "votos"),
        "Ganho de participação": (f"Delta_Share_{finalist}_pp", "p.p."),
        "Redução da abstenção": ("Reducao_Abstencao_pp", "p.p."),
    }
    data = data.assign(location=data[key].astype(str)).set_index("location")
    prop = f"properties.{feature_key}"
    by_id = {str(f["properties"][feature_key]): f for f in geo["features"]}
    locations = [code for code in data.index if code in by_id]
    if not locations:
        return None

    center, zoom = {"lat": -14.5, "lon": -53}, 3.1
    if focus in by_id:
        center, zoom = municipal_center([by_id[focus]])
    elif focus:
        center, zoom = municipal_center([by_id[code] for code in locations])
    fig = go.Figure()

    def add_trace(codes, z, info, **opts):
        fig.add_trace(
            go.Choroplethmap(
                geojson={"type": "FeatureCollection", "features": [by_id[code] for code in codes]},
                locations=codes,
                featureidkey=prop,
                z=z,
                text=info,
                hovertemplate="%{text}<extra></extra>",
                marker_line_width=0.25 if municipal else 0.8,
                **opts,
            )
        )

    def territory_name(code):
        if code not in data.index:
            return by_id[code]["properties"].get("NM_MUN", state_name(code))
        row = data.loc[code]
        return row.get("NM_MUNICIPIO", state_name(row.uf_arquivo))

    if layer == "Inversão de liderança":
        covered = list(by_id) if not (municipal and focus) else locations
        rows = data.reindex(covered)
        status = pd.Series("Sem mudança", index=rows.index)
        status.loc[rows.Margem_1T.eq(0) | rows.Margem_2T.eq(0)] = "Empate"
        status.loc[rows.Virou_Flavio_para_Lula.eq(True)] = "Para Lula"
        status.loc[rows.Virou_Lula_para_Flavio.eq(True)] = "Para Flávio"
        status.loc[rows.Margem_1T.isna() | rows.Margem_2T.isna()] = "Sem dados"
        for category, color in CATEGORIES.items():
            codes = status.index[status.eq(category)].tolist()
            if codes:
                add_trace(
                    codes,
                    [0] * len(codes),
                    [f"{territory_name(code)} · {category}" for code in codes],
                    name=category,
                    showlegend=True,
                    showscale=False,
                    colorscale=[[0, color], [1, color]],
                    zmin=0,
                    zmax=1,
                )
    else:
        field, unit = values[layer]
        if field not in data:
            return None
        rows = data.loc[locations].dropna(subset=[field])
        if rows.empty:
            return None
        low, high = (
            {"Lula": ("#fcecec", RED), "Flavio": ("#ebf5fb", BLUE)}[finalist]
            if layer != "Redução da abstenção"
            else ("#dfe4ed", TEAL)
        )
        digits = 0 if unit == "votos" else 2
        low = SLATE if rows[field].min() < 0 else low
        extent = max(abs(rows[field].min()), abs(rows[field].max()))
        scale = (
            {"zmin": -extent, "zmax": extent}
            if rows[field].min() < 0
            else {"zmin": 0, "zmax": extent or 1}
        )
        colors = [[0, low], [1, high]]
        if rows[field].min() < 0:
            colors.insert(1, [0.5, "#f3f5f9"])
        add_trace(
            rows.index.tolist(),
            rows[field],
            [
                f"{territory_name(code)} · {number(value, digits, True)} {unit}"
                for code, value in rows[field].items()
            ],
            colorscale=colors,
            colorbar_title=unit,
            **scale,
        )
    return fig.update_layout(
        map={"style": "white-bg", "center": center, "zoom": zoom},
        height=610,
        legend={"orientation": "h", "y": -0.04, "x": 0},
        margin={"t": 15},
    )


def territory_panel(row, label):
    st.subheader(label)
    records = []
    for t in (1, 2):
        records.append(
            {
                "Turno": f"{t}º turno",
                "Lula": f"{number(row[f'Lula_{t}T'])} ({number(row[f'Share_Lula_{t}T_%'], 2)}%)",
                "Flávio": f"{number(row[f'Flavio_{t}T'])} ({number(row[f'Share_Flavio_{t}T_%'], 2)}%)",
                "Votos válidos": number(row[f"Validos_{t}T"]),
                "Comparecimento": number(row[f"Comparecimento_{t}T"]),
                "Abstenção": f"{number(row[f'Abstencao_{t}T'])} ({number(row[f'Taxa_Abstencao_{t}T_%'], 2)}%)",
            }
        )
    st.dataframe(pd.DataFrame(records), hide_index=True)
    st.caption(
        f"Ganho líquido de Lula: {number(row.Saldo_Lula, signed=True)} votos. "
        f"Ganho líquido de Flávio: {number(row.Saldo_Flavio, signed=True)} votos. "
        "Os percentuais eleitorais usam todos os votos válidos."
    )
    indicators = FEATURES | {"idhm_mediano": "IDHM mediano dos municípios (2010)"}
    observed = [
        (name, number(row[c], 3 if "idhm" in c else 0 if c.startswith("populacao") else 2))
        for c, name in indicators.items()
        if c in row and pd.notna(row[c])
    ]
    if observed:
        with st.expander("Indicadores socioeconômicos do território"):
            st.table(pd.DataFrame(observed, columns=["Indicador", "Valor"]).set_index("Indicador"))


def show_maps(states, municipalities, socio, geo_dir):
    st.header("A mudança de votação pelo território")
    muni_path = geo_dir / "brasil_municipios.geojson"
    scopes = ["Estados"]
    if muni_path.is_file() and municipalities is not None:
        scopes.append("Município")
    controls = st.columns(3)
    with controls[0]:
        scope = st.selectbox("Nível de detalhe", scopes, key="map_scope")
    with controls[1]:
        layer = st.selectbox(
            "Pergunta do mapa", list(LAYERS), format_func=LAYERS.get, key="map_layer"
        )
    with controls[2]:
        finalist = st.selectbox(
            "Finalista",
            ["Lula", "Flávio"],
            key="map_candidate",
            disabled=layer in {"Inversão de liderança", "Redução da abstenção"},
        )
    state = st.selectbox(
        "Estado",
        ["Todas", *sorted(states.loc[states.uf_arquivo.ne("ZZ"), "uf_arquivo"].unique())],
        format_func=state_name,
        key="map_uf",
    )
    focus = state if state != "Todas" else None
    selected = None
    municipal = scope == "Município"
    if municipal:
        keys = ["uf_arquivo", "CD_MUNICIPIO", "codigo_ibge"]
        context_columns = list(FEATURES)
        lookup = (
            socio[[*keys, *(c for c in context_columns if c in socio)]]
            if socio is not None
            else None
        )
        if lookup is None:
            st.info(
                "O mapa municipal requer a correspondência IBGE da base integrada. O mapa estadual segue disponível."
            )
            data = None
        else:
            data = municipalities.merge(
                lookup, on=["uf_arquivo", "CD_MUNICIPIO"], how="inner", validate="one_to_one"
            )
            if state != "Todas":
                data = data.loc[data.uf_arquivo.eq(state)]
            labels = {
                str(row.codigo_ibge): f"{row.NM_MUNICIPIO} · {row.uf_arquivo}"
                for row in data.itertuples()
            }
            selected = st.selectbox(
                "Pesquisar município pelo nome",
                [None, *sorted(labels, key=labels.get)],
                format_func=lambda code: labels.get(code, "Todos os municípios"),
                key="map_municipality",
            )
            focus = selected or focus
        geo, key, prop = load(muni_path), "codigo_ibge", "CD_MUN"
    else:
        data = states.loc[states.uf_arquivo.ne("ZZ")].copy()
        if socio is not None and {"populacao_estimada_2025", "idhm_2010"}.issubset(socio):
            context = socio.groupby("uf_arquivo").agg(
                populacao_estimada_2025=(
                    "populacao_estimada_2025",
                    lambda s: s.sum(min_count=len(s)),
                ),
                idhm_mediano=("idhm_2010", "median"),
            )
            data = data.join(context, on="uf_arquivo")
        geo, key, prop = load(geo_dir / "brasil_uf.geojson"), "uf_arquivo", "SIGLA_UF"
        selected = focus
        if len(scopes) == 1:
            st.caption(
                "Malha ou resultados municipais indisponíveis. O mapa estadual funciona de forma independente."
            )
    if not isinstance(geo, dict) or "features" not in geo:
        st.info("Malha selecionada indisponível.")
    elif data is not None:
        fig = choropleth(data, geo, key, prop, layer, finalist.replace("á", "a"), municipal, focus)
        if fig is None:
            st.info("Nenhum território tem dados e geometria para esta camada.")
        else:
            chart(fig, "mapa_eleitoral")
            st.caption(
                "Use o controle de estado ou a pesquisa por município para aproximar e abrir o placar. "
                "Você também pode arrastar o mapa e usar os botões de zoom."
            )
            if layer == "Inversão de liderança":
                st.caption(
                    "Legenda: Para Lula · Para Flávio · Sem mudança · Empate · Sem dados. "
                    "As categorias do mapa aparecem na legenda interativa quando têm territórios no recorte."
                )
        if selected:
            rows = data.loc[data[key].astype(str).eq(selected)]
            if not rows.empty:
                row = rows.iloc[0]
                territory_panel(row, row.NM_MUNICIPIO if municipal else state_name(selected))
    st.caption(
        "Malhas administrativas do IBGE de 2025. As feições municipais representam municípios."
    )
    zz = states.loc[states.uf_arquivo.eq("ZZ")]
    if not zz.empty:
        row = zz.iloc[0]
        st.subheader("Exterior · ZZ")
        cards(
            [
                ("Válidos · 2º turno", number(row.Validos_2T), "Incluídos nos totais nacionais"),
                ("Saldo Lula", number(row.Saldo_Lula, signed=True), ""),
                ("Saldo Flávio", number(row.Saldo_Flavio, signed=True), ""),
            ]
        )
