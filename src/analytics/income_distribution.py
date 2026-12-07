"""Contrato dos produtos de renda do Censo Demográfico 2022."""

from src.analytics.dashboard_fields import TARGET

RUN = "renda-censo-2022-20261207"
SIDRA_TABLE = "https://sidra.ibge.gov.br/tabela/10296"
SALARY = 1212
BANDS = {
    "ate_meio": ("Até ½ salário mínimo", "Até R$ 606", ("9692", "9681", "9682")),
    "meio_a_um": ("Mais de ½ até 1 salário mínimo", "Mais de R$ 606 até R$ 1.212", ("9683",)),
    "um_a_dois": ("Mais de 1 até 2 salários mínimos", "Mais de R$ 1.212 até R$ 2.424", ("9684",)),
    "dois_a_cinco": (
        "Mais de 2 até 5 salários mínimos",
        "Mais de R$ 2.424 até R$ 6.060",
        ("9685", "9686"),
    ),
    "mais_de_cinco": (
        "Mais de 5 salários mínimos",
        "Mais de R$ 6.060",
        ("9687", "9688", "9689", "9690"),
    ),
}
INCOME_INDICATORS = {key: label for key, (label, _, _) in BANDS.items()} | {
    "ate_um": "Até 1 salário mínimo",
}
ELECTION_INDICATORS = {
    TARGET: "Mudança na participação de Lula entre os finalistas",
    "Delta_Share_Lula_pp": "Mudança na participação de Lula entre todos os válidos",
    "Delta_Share_Flavio_pp": "Mudança na participação de Flávio entre todos os válidos",
    "Reducao_Abstencao_pp": "Redução da taxa de abstenção",
}
