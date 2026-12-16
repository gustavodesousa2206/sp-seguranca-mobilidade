import json
from pathlib import Path

import folium
import numpy as np
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from branca.colormap import LinearColormap

st.set_page_config(page_title="SP Segurança e Mobilidade", layout="wide")

RAIZ = Path(__file__).resolve().parents[1]
AGG = RAIZ / "data" / "aggregated"
PROC = RAIZ / "data" / "processed"

CORES = ["#ffffb2", "#fd8d3c", "#bd0026"]
DIAS_UTEIS_PADRAO = 217   # jan–out/2026; só usado se o arquivo do modelo não trouxer n_dias_uteis

st.title("Ocorrências e Metrô em São Paulo")
st.caption("Dados da SSP-SP de 01/01 a 31/10/2026. Ocorrências são registros policiais "
           "e não medem risco: dizem onde e quando há mais registros, não por quê.")

aba_hora, aba_metro, aba_dist, aba_sobre = st.tabs(
    ["Estação × hora", "Estações do Metrô", "Distritos", "Sobre o modelo e limites"])


# ------------------------------------------------------------ utilidades
def explica(valor, n):
    """Traduz uma média por dia útil em linguagem simples."""
    if valor <= 0:
        return f"0 ocorrência por dia útil: nenhuma registrada nessa hora nos {n} dias úteis."
    v = f"{valor:.2f}".replace(".", ",")
    return (f"{v} ocorrência por dia útil equivale a cerca de {valor * n:.0f} ocorrências "
            f"nos {n} dias úteis do período, ou uma a cada {1 / valor:.0f} dias úteis.")


def ler_csv(caminho):
    return pd.read_csv(caminho) if caminho.exists() else None


@st.cache_data
def carregar_modelo():
    """Lê os resultados do notebook 09. Aceita um arquivo por versão
    (modelo_estacao_hora_todas.csv e modelo_estacao_hora_sem_rep.csv) ou o arquivo único."""
    versoes = {}
    for rotulo, nome in [("Todas as coordenadas", "modelo_estacao_hora_todas.csv"),
                         ("Sem coordenadas repetidas", "modelo_estacao_hora_sem_rep.csv")]:
        d = ler_csv(AGG / nome)
        if d is not None:
            versoes[rotulo] = d
    if not versoes:
        d = ler_csv(AGG / "modelo_estacao_hora.csv")
        if d is not None:
            versoes["Versão do último run do notebook 09"] = d

    # coordenadas das estações
    coord = ler_csv(AGG / "metro_ocorrencias.csv")
    if coord is None:
        coord = ler_csv(PROC / "metro_estacoes_coord.csv")
    coord = coord[["estacao", "lat", "lon"]].drop_duplicates("estacao") if coord is not None else None

    saida = {}
    for rotulo, d in versoes.items():
        d = d.copy()
        if "n_dias_uteis" in d.columns:
            n = d["n_dias_uteis"]
        else:
            n = pd.Series(DIAS_UTEIS_PADRAO, index=d.index)
        if "observado_dia_util" not in d.columns:
            d["observado_dia_util"] = d["y"] / n
        if "esperado_dia_util" not in d.columns:
            d["esperado_dia_util"] = d["esperado"] / n
        if coord is not None and "lat" not in d.columns:
            d = d.merge(coord, on="estacao", how="left")
        saida[rotulo] = d
    return saida


@st.cache_data
def carregar_teste():
    partes = []
    for nome in ["teste_temporal_todas.csv", "teste_temporal_sem_rep.csv"]:
        d = ler_csv(AGG / nome)
        if d is not None:
            partes.append(d)
    if not partes:
        d = ler_csv(AGG / "teste_temporal.csv")
        if d is not None:
            partes.append(d)
    if not partes:
        return None
    t = pd.concat(partes, ignore_index=True)
    t = t.rename(columns={t.columns[0]: "Modelo"})
    return t


# ----------------------------------------------------------- Estação × hora
with aba_hora:
    modelos = carregar_modelo()
    if not modelos:
        st.warning("Arquivo data/aggregated/modelo_estacao_hora.csv não encontrado. "
                   "Gere-o no notebook 09_modelo_estacao_hora.")
    else:
        st.markdown(
            "Para cada estação e hora, o **esperado** é o que o modelo (M2) calcula a partir da "
            "hora do dia, do fluxo da estação e da população do distrito. O **observado** é o "
            "que consta nos boletins, em ocorrências por dia útil, até 300 m da estação.")

        if len(modelos) > 1:
            versao = st.radio("Contagem usada", list(modelos), horizontal=True)
        else:
            versao = next(iter(modelos))
            st.caption(f"Versão disponível: {versao}.")
        df = modelos[versao]
        estacoes = sorted(df["estacao"].unique())
        n_dias = int(df["n_dias_uteis"].iloc[0]) if "n_dias_uteis" in df.columns else DIAS_UTEIS_PADRAO

        unidade = st.radio("Unidade dos valores",
                           ["Média por dia útil", f"Total no período ({n_dias} dias úteis)"],
                           horizontal=True)
        por_dia = unidade.startswith("Média")
        col_obs = "observado_dia_util" if por_dia else "y"
        col_esp = "esperado_dia_util" if por_dia else "esperado"
        txt_unid = "ocorrências por dia útil" if por_dia else f"ocorrências no período ({n_dias} dias úteis)"

        with st.expander("Como ler estes valores"):
            st.markdown(
                f"- **Período:** {n_dias} dias úteis (segunda a sexta) de 01/01 a 31/10/2026.\n"
                "- **Por dia útil:** é o total do período dividido pelos dias úteis. Por exemplo, "
                f"**0,08** significa 8 ocorrências a cada 100 dias úteis, cerca de {0.08 * n_dias:.0f} "
                f"no período todo, ou uma a cada {1 / 0.08:.0f} dias úteis naquela hora e naquela estação.\n"
                "- **Total no período:** o mesmo dado sem dividir; use a opção acima para alternar.\n"
                "- **Esperado:** o que o modelo calcula; **observado:** o que consta nos boletins "
                "(com hora e coordenada válidas, até 300 m da estação).")

        sub_est, sub_mapa, sub_rank = st.tabs(["Uma estação", "Mapa por hora", "Ranking"])

        # --- uma estação
        with sub_est:
            est = st.selectbox("Estação", estacoes,
                               index=estacoes.index("República") if "República" in estacoes else 0)
            d = df[df["estacao"] == est].sort_values("hora")
            obs_tot, esp_tot = d["y"].sum(), d["esperado"].sum()
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Ocorrências observadas", f"{obs_tot:,.0f}".replace(",", "."))
            c2.metric("Esperado pelo modelo", f"{esp_tot:,.0f}".replace(",", "."))
            c3.metric("Observado ÷ esperado", f"{obs_tot / esp_tot:.2f}" if esp_tot > 0 else "–")
            fluxo = d["fluxo_mil"].iloc[0]
            c4.metric("Fluxo (mil/dia útil)", f"{fluxo:,.0f}".replace(",", "."))
            linhas = d["linhas"].iloc[0] if "linhas" in d.columns else ""
            distrito = d["distrito"].iloc[0] if "distrito" in d.columns else ""
            st.caption(f"{linhas} · distrito: {distrito}")

            graf = d.set_index("hora")[[col_obs, col_esp]].rename(
                columns={col_obs: "Observado", col_esp: "Esperado (M2)"})
            st.subheader("Ocorrências por hora" + (", média por dia útil" if por_dia else f", total em {n_dias} dias úteis"))
            st.line_chart(graf, x_label="Hora do dia (8 = das 8h00 às 8h59)", y_label=txt_unid)
            h_max = int(d.loc[d["observado_dia_util"].idxmax(), "hora"])
            v_max = float(d.loc[d["hora"] == h_max, "observado_dia_util"].iloc[0])
            st.caption(f"Exemplo de leitura: na hora {h_max} (das {h_max}h00 às {h_max}h59) o "
                       f"observado é o maior da estação. {explica(v_max, n_dias)}")
            st.caption("O esperado segue o perfil horário médio de todas as estações, ajustado ao "
                       "tamanho desta. Diferenças mostram onde a estação foge desse padrão; em horas "
                       "com poucos registros, as oscilações podem ser só acaso.")

            if "p_alto" in d.columns:
                alto = d[d["p_alto"] < 0.01].sort_values("p_alto")
                if len(alto):
                    st.markdown("**Horas muito acima do esperado** (probabilidade < 1% sob o modelo):")
                    st.dataframe(
                        alto[["hora", "y", "esperado"]].rename(
                            columns={"hora": "Hora", "y": "Observado (período)",
                                     "esperado": "Esperado (período)"}).round(1),
                        hide_index=True)
                else:
                    st.caption("Nenhuma hora desta estação está muito acima do esperado.")

        # --- mapa por hora
        with sub_mapa:
            if "lat" not in df.columns or df["lat"].isna().all():
                st.warning("Coordenadas das estações não encontradas (metro_ocorrencias.csv).")
            else:
                col1, col2 = st.columns([1, 2])
                medida_h = col1.radio("Medida", ["Observado", "Esperado (M2)"], horizontal=False)
                hora = col2.slider("Hora do dia", 0, 23, 18)
                col = col_obs if medida_h == "Observado" else col_esp
                vmax_global = float(df[col].max())
                cmap = LinearColormap(CORES, vmin=0, vmax=max(vmax_global, 1e-9),
                                      caption=f"{medida_h}: {txt_unid}")
                d = df[(df["hora"] == hora)].dropna(subset=["lat", "lon"])
                mapa = folium.Map(location=[-23.55, -46.63], zoom_start=11, tiles="OpenStreetMap")
                for _, r in d.iterrows():
                    peso = r[col] / vmax_global if vmax_global > 0 else 0
                    folium.CircleMarker(
                        location=[r["lat"], r["lon"]], radius=4 + 18 * peso,
                        color="#444444", weight=1, fill=True,
                        fill_color=cmap(r[col]), fill_opacity=0.8,
                        tooltip=(f"<b>{r['estacao']}</b><br>Hora {hora}h<br>"
                                 f"Observado: {r[col_obs]:.2f}<br>"
                                 f"Esperado: {r[col_esp]:.2f} ({txt_unid})"),
                    ).add_to(mapa)
                cmap.add_to(mapa)
                components.html(mapa._repr_html_(), height=620)
                if len(d):
                    top = d.loc[d[col].idxmax()]
                    base = "observado_dia_util" if medida_h == "Observado" else "esperado_dia_util"
                    st.caption(f"Hora {hora} (das {hora}h00 às {hora}h59). Maior círculo: "
                               f"**{top['estacao']}**. {explica(float(top[base]), n_dias)}")
                st.caption("Tamanho e cor do círculo crescem com o valor. A escala de cores é a mesma "
                           "para todas as horas, para que o mapa possa ser comparado ao mover o "
                           "controle; ela é diferente entre “Observado” e “Esperado”.")

        # --- ranking
        with sub_rank:
            r = (df.groupby("estacao")
                   .agg(observado=("y", "sum"), esperado=("esperado", "sum"),
                        fluxo_mil=("fluxo_mil", "first"))
                   .reset_index())
            r["razao"] = r["observado"] / r["esperado"]
            ordem = st.radio("Ordenar por", ["Observado ÷ esperado", "Observado", "Fluxo"],
                             horizontal=True)
            chave = {"Observado ÷ esperado": "razao", "Observado": "observado", "Fluxo": "fluxo_mil"}[ordem]
            r = r.sort_values(chave, ascending=False)
            st.dataframe(
                r.rename(columns={"estacao": "Estação", "observado": "Observado (período)",
                                  "esperado": "Esperado (período)", "fluxo_mil": "Fluxo (mil/dia útil)",
                                  "razao": "Observado ÷ esperado"}).round(2),
                hide_index=True, use_container_width=True)
            st.info("Razão acima de 1 significa mais ocorrências registradas do que o modelo "
                    "esperava; não indica, por si só, mais risco. Estações que aparecem acima ou "
                    "abaixo apenas em uma das versões da contagem dependem do tratamento das "
                    "coordenadas repetidas (Luz e Sé, por exemplo).")


# ----------------------------------------------------------------- Metrô
with aba_metro:
    metro = ler_csv(AGG / "metro_ocorrencias.csv")
    if metro is None:
        st.warning("Arquivo data/aggregated/metro_ocorrencias.csv não encontrado. "
                   "Gere-o no notebook 05_cruzamento_espacial.")
    else:
        st.markdown("Cada ocorrência com coordenada é atribuída à **estação mais próxima**, "
                    "a até 300 m (todas as horas e dias da semana).")

        MEDIDAS_M = {
            "Total de ocorrências": "total",
            "Total sem coordenadas repetidas": "total_sem_rep",
            "Roubos": "roubo",
            "Furtos": "furto",
            "Madrugada (0h-5h59)": "Madrugada",
            "Manhã (6h-11h59)": "Manhã",
            "Tarde (12h-17h59)": "Tarde",
            "Noite (18h-23h59)": "Noite",
            "Ocorrências por mil embarques": "por_mil_embarques",
        }
        medida = st.selectbox("Medida", list(MEDIDAS_M), key="medida_metro")
        col = MEDIDAS_M[medida]

        df = metro.copy()
        if col == "por_mil_embarques":
            minimo = st.slider("Fluxo mínimo (mil embarques por dia útil)", 0, 100, 20)
            df = df[df["fluxo_mil"] >= minimo]
            st.caption("Estações de fluxo pequeno distorcem a razão, por isso o corte.")
        df = df[df[col] > 0]

        if df.empty:
            st.warning("Nenhuma estação atende a esse filtro.")
        else:
            vmin, vmax = df[col].min(), df[col].max()
            cmap = LinearColormap(CORES, vmin=vmin, vmax=max(vmax, vmin + 1e-9), caption=medida)

            mapa = folium.Map(location=[-23.55, -46.63], zoom_start=11, tiles="OpenStreetMap")
            for _, r in df.iterrows():
                peso = (r[col] - vmin) / (vmax - vmin) if vmax > vmin else 0.5
                valor = f"{r[col]:.2f}" if col == "por_mil_embarques" else f"{r[col]:.0f}"
                folium.CircleMarker(
                    location=[r["lat"], r["lon"]],
                    radius=4 + 18 * peso,
                    color="#444444", weight=1,
                    fill=True, fill_color=cmap(r[col]), fill_opacity=0.8,
                    tooltip=(f"<b>{r['estacao']}</b><br>{r['linhas']}<br>"
                             f"Fluxo: {r['fluxo_mil']:.0f} mil embarques/dia<br>{medida}: {valor}"),
                ).add_to(mapa)
            cmap.add_to(mapa)
            components.html(mapa._repr_html_(), height=620)

            st.subheader(f"Ranking: {medida}")
            tabela = (df.sort_values(col, ascending=False)
                        [["estacao", "linhas", "fluxo_mil", col]]
                        .rename(columns={"estacao": "Estação", "linhas": "Linhas",
                                         "fluxo_mil": "Fluxo (mil embarques/dia)", col: medida}))
            st.dataframe(tabela, hide_index=True, use_container_width=True)

        st.info("O fluxo do Metrô inclui baldeações e cobre só as linhas 1, 2, 3 e 15. "
                "A razão ocorrências/embarque serve só para comparar estações entre si.")


# ------------------------------------------------------------- Distritos
with aba_dist:
    arq_geo = AGG / "distritos.geojson"
    modelo_d = ler_csv(AGG / "modelo_contagem_residuos.csv")
    dist = ler_csv(AGG / "distritos.csv")
    if not arq_geo.exists() or dist is None:
        st.warning("Arquivos data/aggregated/distritos.geojson e distritos.csv não encontrados. "
                   "Gere-os no notebook 05_cruzamento_espacial.")
    else:
        geo = json.loads(arq_geo.read_text(encoding="utf-8"))
        if modelo_d is not None:
            dist = dist.merge(modelo_d[["distrito", "esperado", "razao", "pearson", "situacao"]],
                              on="distrito", how="left")
            for f in geo["features"]:
                linha = dist[dist["distrito"] == f["properties"].get("distrito")]
                for k in ("razao", "pearson"):
                    f["properties"][k] = (None if linha.empty or pd.isna(linha[k].iloc[0])
                                          else float(linha[k].iloc[0]))
        st.markdown("Ocorrências dentro de cada um dos 96 distritos da cidade.")

        MEDIDAS_D = {
            "Ocorrências por km²": "crimes_por_km2",
            "Total de ocorrências": "total",
            "Total sem coordenadas repetidas": "total_sem_rep",
            "Roubos": "roubo",
            "Furtos": "furto",
        }
        if modelo_d is not None:
            MEDIDAS_D["Observado ÷ esperado (roubo e furto, modelo por distrito)"] = "razao"
        medida_d = st.selectbox("Medida", list(MEDIDAS_D), key="medida_dist")
        col_d = MEDIDAS_D[medida_d]

        valores = dist[col_d].dropna()
        vmin, vmax = valores.min(), valores.max()
        cmap_d = LinearColormap(CORES, vmin=vmin, vmax=max(vmax, vmin + 1e-9), caption=medida_d)

        def estilo(feature):
            v = feature["properties"].get(col_d)
            ok = v is not None and v == v
            return {
                "fillColor": cmap_d(v) if ok else "#cccccc",
                "color": "#555555", "weight": 0.8, "fillOpacity": 0.75,
            }

        campos = ["distrito", "regiao", "area_km2", "total", "total_sem_rep", "crimes_por_km2"]
        rotulos = ["Distrito", "Região", "Área (km²)", "Ocorrências",
                   "Sem coord. repetidas", "Ocorrências/km²"]
        if modelo_d is not None:
            campos.append("razao"); rotulos.append("Observado ÷ esperado")

        mapa_d = folium.Map(location=[-23.65, -46.63], zoom_start=10, tiles="OpenStreetMap")
        folium.GeoJson(
            geo, style_function=estilo,
            tooltip=folium.GeoJsonTooltip(fields=campos, aliases=rotulos),
        ).add_to(mapa_d)
        cmap_d.add_to(mapa_d)
        components.html(mapa_d._repr_html_(), height=620)

        st.subheader(f"Ranking: {medida_d}")
        cols_tab = ["distrito", "regiao", "area_km2", col_d]
        tab_d = (dist.dropna(subset=[col_d]).sort_values(col_d, ascending=False)[cols_tab]
                     .rename(columns={"distrito": "Distrito", "regiao": "Região",
                                      "area_km2": "Área (km²)", col_d: medida_d}))
        st.dataframe(tab_d, hide_index=True, use_container_width=True)

        st.info("Ocorrências por km² favorece distritos pequenos e centrais, onde circula muito "
                "mais gente do que mora (dado que não temos). A razão observado ÷ esperado vem de "
                "um modelo com população, área e fluxo do Metrô (só linhas 1, 2, 3 e 15); distritos "
                "sem fluxo nos dados podem aparecer acima do esperado por essa lacuna.")


# ----------------------------------------------------------------- Sobre
with aba_sobre:
    st.subheader("O que o modelo faz")
    st.markdown(
        "- **Pergunta:** quantas ocorrências esperar, por hora, perto de cada estação do Metrô, "
        "em dias úteis?\n"
        "- **Modelo:** regressão binomial negativa com a hora do dia (24 níveis), o fluxo da "
        "estação e a população do distrito.\n"
        "- **Fluxo:** é a média diária de dia útil, um número por estação. A hora entra como "
        "um padrão comum a todas as estações; não existe fluxo por hora nos dados públicos.")

    teste = carregar_teste()
    if teste is not None:
        st.subheader("Teste temporal: treino em jan–ago, previsão de set–out")
        cols = [c for c in ["versão", "Modelo", "MAE", "MAE / média observada",
                            "ρ célula", "ρ estação", "previsto / observado (total)"]
                if c in teste.columns]
        # o símbolo ρ pode ter sido gravado de outro jeito; mostra o que houver
        st.dataframe(teste[cols] if len(cols) > 3 else teste, hide_index=True,
                     use_container_width=True)
        st.caption("As linhas “Repete o treino” usam o histórico de cada estação e funcionam como "
                   "teto: o modelo não conhece esse histórico.")

    st.subheader("Limites")
    st.markdown(
        "- Só as linhas 1, 2, 3 e 15 têm fluxo; linhas privadas e CPTM ficaram de fora.\n"
        "- Só dias úteis e só boletins com hora e coordenada válidas.\n"
        "- Cerca de 36% dos boletins não têm hora e 12% não têm coordenada válida.\n"
        "- Coordenadas repetidas (≥ 50 vezes) alteram o tamanho do efeito do fluxo e a posição de "
        "algumas estações; por isso há duas versões da contagem.\n"
        "- O raio de 300 m inclui o entorno das estações (por exemplo, República de madrugada).\n"
        "- O teste temporal cobre só dois meses.\n"
        "- Tudo são associações entre registros e variáveis, não relações de causa.")
