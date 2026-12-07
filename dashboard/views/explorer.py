"""Explorador de dados e exportações do recorte exibido."""

from io import BytesIO

import pandas as pd
import streamlit as st
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.styles import Font, PatternFill
from pandas.api.types import is_float_dtype, is_integer_dtype

from dashboard.components.metrics import number
from dashboard.components.territory import state_name
from src.analytics.dashboard_fields import FEATURES, TARGET

LABELS = {
    "Regiao": "Região",
    "uf_arquivo": "Estado",
    "NM_MUNICIPIO": "Município/localidade",
    "CD_MUNICIPIO": "Código TSE",
    "codigo_ibge": "Código IBGE",
    "ID_ZONA": "Zona",
    "NR_ZONA": "Número da zona",
    "Validos_1T": "Votos válidos no 1º turno",
    "Validos_2T": "Votos válidos no 2º turno",
    "Lula_1T": "Votos de Lula no 1º turno",
    "Lula_2T": "Votos de Lula no 2º turno",
    "Flavio_1T": "Votos de Flávio no 1º turno",
    "Flavio_2T": "Votos de Flávio no 2º turno",
    "Saldo_Lula": "Ganho líquido de votos de Lula",
    "Saldo_Flavio": "Ganho líquido de votos de Flávio",
    "Saldo_Finalistas": "Saldo dos finalistas",
    "Reducao_Abstencao_pp": "Redução da taxa de abstenção (p.p.)",
    "BN_1T": "Brancos e nulos no 1º turno",
    "BN_2T": "Brancos e nulos no 2º turno",
    "Comparecimento_1T": "Pessoas que compareceram no 1º turno",
    "Comparecimento_2T": "Pessoas que compareceram no 2º turno",
    "Virada": "Inversão entre finalistas",
    TARGET: "Mudança na participação de Lula entre finalistas (p.p.)",
    "Delta_Share_Lula_pp": "Mudança na participação de Lula (p.p.)",
    "Delta_Share_Flavio_pp": "Mudança na participação de Flávio (p.p.)",
    **FEATURES,
}
for turn in (1, 2):
    for field, label in {
        "Aptos": "Eleitores aptos",
        "Abstencao": "Pessoas que não compareceram",
        "Brancos": "Votos em branco",
        "Nulos": "Votos nulos",
    }.items():
        LABELS[f"{field}_{turn}T"] = f"{label} no {turn}º turno"
    for field, label in {
        "Share_Lula": "Percentual de Lula",
        "Share_Flavio": "Percentual de Flávio",
        "Taxa_Abstencao": "Taxa de abstenção",
        "Taxa_Comparecimento": "Taxa de comparecimento",
    }.items():
        LABELS[f"{field}_{turn}T_%"] = f"{label} no {turn}º turno (%)"

DEFAULT = [
    "Regiao",
    "uf_arquivo",
    "NM_MUNICIPIO",
    "ID_ZONA",
    "Lula_1T",
    "Lula_2T",
    "Flavio_1T",
    "Flavio_2T",
    "Saldo_Lula",
    "Saldo_Flavio",
    TARGET,
    "Reducao_Abstencao_pp",
    "Virada",
]


@st.cache_data(show_spinner=False, max_entries=10)
def xlsx_bytes(frame):
    buffer = BytesIO()
    wb = Workbook(write_only=True)
    tab = wb.create_sheet("Recorte eleitoral")
    tab.freeze_panes = "A2"
    from openpyxl.utils import get_column_letter

    tab.auto_filter.ref = f"A1:{get_column_letter(len(frame.columns))}{len(frame) + 1}"
    headers = []
    for label in frame.columns:
        cell = WriteOnlyCell(tab, value=label)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="1D3A54")
        headers.append(cell)
    tab.append(headers)
    for row in frame.itertuples(index=False, name=None):
        output = []
        for value in row:
            if pd.isna(value):
                output.append(None)
            elif isinstance(value, str) and value.startswith("="):
                cell = WriteOnlyCell(tab, value=value)
                cell.data_type = "s"
                output.append(cell)
            else:
                output.append(value)
        tab.append(output)
    wb.save(buffer)
    return buffer.getvalue()


def explorer(zones, municipalities, socio):
    st.header("Encontre e exporte seu recorte")
    grains = []
    if municipalities is not None:
        grains.append("Município/localidade")
    if zones is not None:
        grains.append("Zona")
    if not grains:
        st.info("Resultados municipais e zonais indisponíveis.")
        return
    a, b, c = st.columns(3)
    with a:
        grain = st.selectbox("Nível de detalhe", grains, key="explorer_grain")
    municipal = grain == "Município/localidade"
    data = municipalities if municipal else zones
    if municipal and socio is not None:
        optional = ["codigo_ibge", *FEATURES]
        fields = [name for name in optional if name in socio and name not in data]
        data = data.merge(
            socio[["uf_arquivo", "CD_MUNICIPIO", *fields]],
            on=["uf_arquivo", "CD_MUNICIPIO"],
            how="left",
            validate="one_to_one",
        )

    with b:
        state = st.selectbox(
            "Estado",
            ["Todas", *sorted(data.uf_arquivo.unique(), key=state_name)],
            format_func=state_name,
            key="explorer_uf",
        )
    if state != "Todas":
        data = data.loc[data.uf_arquivo.eq(state)]

    label = "NM_MUNICIPIO" if municipal else "ID_ZONA"
    if municipal:
        options = (
            data.NM_MUNICIPIO + " · " + data.uf_arquivo + " · " + data.CD_MUNICIPIO.astype(str)
        )
    else:
        options = data.ID_ZONA
    with c:
        unit = st.selectbox(
            "Município/localidade" if municipal else "Zona eleitoral",
            ["Todas", *sorted(options.unique())],
            key=f"explorer_unit_{label}",
        )
    if unit != "Todas":
        data = data.loc[options.eq(unit)]

    with st.expander("Filtros avançados e colunas"):
        region = st.selectbox(
            "Região", ["Todas", *sorted(data.Regiao.dropna().unique())], key="explorer_region"
        )
        if region != "Todas":
            data = data.loc[data.Regiao.eq(region)]
        turn = st.selectbox(
            "Inversão de liderança",
            ["Todas", "Flávio → Lula", "Lula → Flávio", "Sem inversão"],
            key="explorer_flip",
        )
        data = data.assign(Virada="Sem inversão")
        data.loc[data.Virou_Flavio_para_Lula, "Virada"] = "Flávio → Lula"
        data.loc[data.Virou_Lula_para_Flavio, "Virada"] = "Lula → Flávio"
        if turn != "Todas":
            data = data.loc[data.Virada.eq(turn)]

        available = [f for f in FEATURES if f in data and data[f].notna().any()]
        if municipal and available:
            indicator = st.selectbox(
                "Indicador para filtrar",
                ["Sem filtro", *available],
                format_func=lambda k: FEATURES.get(k, k),
                key="explorer_indicator",
            )
            if indicator != "Sem filtro":
                values = data[indicator].dropna()
                low, high = float(values.min()), float(values.max())
                if low != high:
                    lower, upper = st.slider(
                        FEATURES[indicator], low, high, (low, high), key=f"range_{indicator}"
                    )
                    data = data.loc[data[indicator].between(lower, upper)]
                else:
                    data = data.loc[data[indicator].notna()]
                st.caption(
                    "O recorte por indicador inclui apenas os municípios com valor observado."
                )
        elif not municipal:
            st.caption("Os indicadores socioeconômicos estão disponíveis no recorte municipal.")
        sort_columns = {k: v for k, v in LABELS.items() if k in data and k not in {"Virada"}}
        a, b = st.columns([3, 1])
        with a:
            order = st.selectbox(
                "Ordenar por",
                list(sort_columns),
                format_func=sort_columns.get,
                index=list(sort_columns).index("Saldo_Lula") if "Saldo_Lula" in sort_columns else 0,
                key="explorer_order",
            )
        with b:
            ascending = st.checkbox("Ordem crescente", key="explorer_ascending")
        default = [c for c in DEFAULT if c in data]
        visible = st.multiselect(
            "Colunas da tabela e das exportações",
            [c for c in LABELS if c in data],
            default=default,
            format_func=LABELS.get,
            key=f"explorer_columns_{label}",
        )
    if data.empty:
        st.info("Nenhum registro atende aos filtros.")
        return
    if not visible:
        st.info("Selecione pelo menos uma coluna para visualizar ou exportar.")
        return
    frame = data.sort_values(order, ascending=ascending, kind="stable")[visible].rename(
        columns=LABELS
    )
    noun = "registro" if len(frame) == 1 else "registros"
    st.caption(f"{number(len(frame))} {noun} no recorte.")
    formats = {
        LABELS[c]: (
            lambda v, digits=0 if is_integer_dtype(data[c]) else 3 if c == "idhm_2010" else 2: (
                number(v, digits)
            )
        )
        for c in visible
        if c not in {"CD_MUNICIPIO", "codigo_ibge", "NR_ZONA"}
        and (is_integer_dtype(data[c]) or is_float_dtype(data[c]))
    }
    st.dataframe(frame.style.format(formats), hide_index=True)
    col1, col2, col3 = st.columns(3)
    col1.download_button(
        "Baixar CSV",
        frame.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig"),
        "recorte_eleitoral.csv",
        "text/csv",
        on_click="ignore",
        key="explorer_csv",
    )
    col2.download_button(
        "Baixar Excel (.xlsx)",
        xlsx_bytes(frame),
        "recorte_eleitoral.xlsx",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        on_click="ignore",
        key="explorer_xlsx",
    )
    col3.download_button(
        "Baixar Parquet",
        frame.to_parquet(index=False, engine="pyarrow"),
        "recorte_eleitoral.parquet",
        "application/vnd.apache.parquet",
        on_click="ignore",
        key="explorer_parquet",
    )
