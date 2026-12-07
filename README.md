# TSE Analytics 2026

Painel da eleição presidencial de 2026, com visão nacional, mapas, participação, perfil municipal e exportação de recortes. O pacote inclui as bases agregadas que o painel consulta.

## Hospedar no Streamlit Community Cloud

1. Extraia o ZIP e envie **o conteúdo extraído**, incluindo `.streamlit` e `data`, à raiz de um repositório GitHub dedicado ao painel. Confirme que `app.py` e `requirements.txt` estão na raiz.
2. Entre no [Streamlit Community Cloud](https://share.streamlit.io/) com a conta GitHub. Em **Create app**, escolha o repositório e a branch que recebeu os arquivos. Defina `app.py` como arquivo principal e use Python 3.12, a versão padrão do serviço.
3. Após **Deploy**, confira as cinco abas e a exportação de um recorte no endereço gerado. Para acesso por qualquer pessoa com o link, escolha a configuração pública e teste em janela anônima. Para restringir o acesso, use a configuração privada e autorize os e-mails das pessoas convidadas.

[Implantação no Community Cloud](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy) · [Configurações de compartilhamento](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)

## Executar o pacote extraído localmente

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1
```

## Fontes e escopo

- Apuração, correspondência territorial e perfil do eleitorado. [Dados Abertos do TSE](https://dadosabertos.tse.jus.br/)
- Renda, população, PIB, urbanização e limites administrativos. [SIDRA/IBGE](https://sidra.ibge.gov.br/) · [Malhas territoriais do IBGE](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html)
- Indicadores municipais de desenvolvimento e transferência de renda. [Ipeadata](https://www.ipeadata.gov.br/) · [Firjan](https://www.firjan.com.br/ifdm/) · [Bolsa em Números](https://www.gov.br/mds/pt-br/acoes-e-programas/bolsa-familia/paginas/bolsa-em-numeros)

As contagens eleitorais nacionais incluem o Exterior. As associações socioeconômicas usam unidades municipais brasileiras. Os modelos avaliam a variação entre os turnos da mesma eleição em blocos estaduais. Os resultados agregados não identificam trajetórias individuais de voto.
