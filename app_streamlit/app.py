import io
import os

import awswrangler as wr
import pandas as pd
import streamlit as st

DATABASE = "varejinho"
DECISOES_PATH = "decisoes.csv"

st.set_page_config(page_title="Revisão de Cadastro", layout="wide", page_icon="🗂️")


@st.cache_data(ttl=600)
def carregar_sugestoes():
    return wr.athena.read_sql_query("SELECT * FROM mart_sugestoes", database=DATABASE)


@st.cache_data(ttl=600)
def carregar_categorias():
    df = wr.athena.read_sql_query(
        "SELECT DISTINCT descricao FROM mercadologico WHERE nivel = 2 ORDER BY descricao",
        database=DATABASE,
    )
    return sorted(df["descricao"].str.strip().unique())


def carregar_decisoes():
    if os.path.exists(DECISOES_PATH):
        return pd.read_csv(DECISOES_PATH)
    return pd.DataFrame(columns=["id", "decisao", "categoria_manual"])


def salvar_decisoes(df):
    df[["id", "decisao", "categoria_manual"]].to_csv(DECISOES_PATH, index=False)


sugestoes = carregar_sugestoes()
categorias = carregar_categorias()
decisoes = carregar_decisoes()

dados = sugestoes.merge(decisoes, on="id", how="left")
dados["decisao"] = dados["decisao"].fillna("Pendente")
dados["categoria_manual"] = dados["categoria_manual"].fillna("(não alterar)")

st.title("🗂️ Revisão de Recategorização de Produtos")

total = len(dados)
pendentes = (dados["decisao"] == "Pendente").sum()
aprovadas = (dados["decisao"] == "Aprovar sugestão").sum()
corrigidas = (dados["decisao"] == "Corrigir manualmente").sum()
mantidas = (dados["decisao"] == "Manter categoria atual").sum()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Total de sugestões", total)
c2.metric("Pendentes", pendentes)
c3.metric("Aprovadas", aprovadas)
c4.metric("Corrigidas manualmente", corrigidas)
c5.metric("Mantidas (sem mudança)", mantidas)

with st.sidebar:
    st.header("Filtros")
    filtro_departamento = st.multiselect("Departamento atual", sorted(dados["departamento_atual"].dropna().unique()))
    filtro_categoria = st.multiselect("Categoria atual", sorted(dados["categoria_atual"].unique()))
    filtro_alerta = st.multiselect("Alerta", sorted(dados["alerta"].unique()))
    busca = st.text_input("Buscar na descrição")
    so_pendentes = st.checkbox("Mostrar só pendentes", value=True)

filtrado = dados.copy()
if filtro_departamento:
    filtrado = filtrado[filtrado["departamento_atual"].isin(filtro_departamento)]
if filtro_categoria:
    filtrado = filtrado[filtrado["categoria_atual"].isin(filtro_categoria)]
if filtro_alerta:
    filtrado = filtrado[filtrado["alerta"].isin(filtro_alerta)]
if busca:
    filtrado = filtrado[filtrado["descricaocompleta"].str.contains(busca, case=False, na=False)]
if so_pendentes:
    filtrado = filtrado[filtrado["decisao"] == "Pendente"]

st.caption(f"Mostrando {len(filtrado)} de {total} sugestões.")

st.markdown("##### Ação em massa (aplica em todas as linhas do filtro atual, não só as visíveis na página)")
confirmar_lote = st.checkbox("Confirmo a ação em massa abaixo")

col_a, col_b, col_c = st.columns(3)
with col_a:
    aprovar_todos = st.button(f"✅ Aprovar sugestão nos {len(filtrado)} filtrados", disabled=(len(filtrado) == 0))
with col_b:
    manter_todos = st.button(f"🚫 Manter categoria atual nos {len(filtrado)} filtrados", disabled=(len(filtrado) == 0))
with col_c:
    resetar_todos = st.button(f"↩️ Voltar {len(filtrado)} filtrados pra Pendente", disabled=(len(filtrado) == 0))

if (aprovar_todos or manter_todos or resetar_todos) and not confirmar_lote:
    st.warning("Marca a caixa de confirmação antes de aplicar a ação em massa.")
elif aprovar_todos:
    dados.loc[dados["id"].isin(filtrado["id"]), "decisao"] = "Aprovar sugestão"
    salvar_decisoes(dados)
    st.rerun()
elif manter_todos:
    dados.loc[dados["id"].isin(filtrado["id"]), "decisao"] = "Manter categoria atual"
    salvar_decisoes(dados)
    st.rerun()
elif resetar_todos:
    dados.loc[dados["id"].isin(filtrado["id"]), "decisao"] = "Pendente"
    salvar_decisoes(dados)
    st.rerun()

st.divider()

col_p1, col_p2 = st.columns([1, 3])
with col_p1:
    tamanho_pagina = st.selectbox("Linhas por página", [50, 100, 200, 500], index=1)

total_paginas = max(1, -(-len(filtrado) // tamanho_pagina))  # divisão arredondada pra cima
with col_p2:
    pagina = st.number_input("Página", min_value=1, max_value=total_paginas, value=1, step=1)

inicio = (pagina - 1) * tamanho_pagina
fim = inicio + tamanho_pagina
pagina_atual = filtrado.iloc[inicio:fim]

st.caption(f"Página {pagina} de {total_paginas} — mostrando {len(pagina_atual)} linhas.")

editado = st.data_editor(
    pagina_atual[
        ["id", "descricaocompleta",
         "departamento_atual", "categoria_atual",
         "departamento_sugerido", "categoria_sugerida",
         "home_share", "alerta", "decisao", "categoria_manual"]
    ],
    column_config={
        "decisao": st.column_config.SelectboxColumn(
            "Decisão",
            options=["Pendente", "Aprovar sugestão", "Corrigir manualmente", "Manter categoria atual"],
        ),
        "categoria_manual": st.column_config.SelectboxColumn(
            "Categoria manual (se corrigir)", options=["(não alterar)"] + categorias
        ),
    },
    disabled=[
        "id", "descricaocompleta", "departamento_atual", "categoria_atual",
        "departamento_sugerido", "categoria_sugerida", "home_share", "alerta",
    ],
    hide_index=True,
    use_container_width=True,
    key=f"editor_pagina_{pagina}_{tamanho_pagina}",
)

dados = dados.set_index("id")
editado_idx = editado.set_index("id")
dados.loc[editado_idx.index, ["decisao", "categoria_manual"]] = editado_idx[["decisao", "categoria_manual"]]
dados = dados.reset_index()
salvar_decisoes(dados)

st.divider()
st.subheader("Gerar arquivo de correção")

decididos = dados[dados["decisao"].isin(["Aprovar sugestão", "Corrigir manualmente"])].copy()
decididos["categoria_nova"] = decididos.apply(
    lambda r: r["categoria_sugerida"] if r["decisao"] == "Aprovar sugestão" else r["categoria_manual"],
    axis=1,
)
saida = decididos[["id", "descricaocompleta", "categoria_atual", "categoria_nova"]]

st.write(f"{len(saida)} correções prontas pra exportar.")

buffer = io.BytesIO()
saida.to_excel(buffer, index=False, engine="openpyxl")
st.download_button(
    "Baixar Excel de correção",
    data=buffer.getvalue(),
    file_name="correcao_cadastro.xlsx",
    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
)