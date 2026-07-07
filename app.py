"""
================================================================================
 OPTIONS DASHBOARD AVANÇADO — Venda de Calls (Coberta & Descoberta)
================================================================================
Dashboard interativo para triagem quantitativa de operações de venda de
opções de compra (Calls) sobre ativos da B3, com duas abas:

  1) Screener Dinâmico       -> lista todas as Calls elegíveis e calcula
                                 retorno / margem para a estratégia escolhida.
  2) Engenharia Reversa      -> parte de uma META de retorno em R$ e calcula
     (Meta de Retorno)          quantos contratos seriam necessários, filtrando
                                 por risco de margem.

Como executar:
    pip install -r requirements.txt
    streamlit run app.py

IMPORTANTE — Cobertura de dados (yfinance x B3):
    A Yahoo Finance (fonte usada pelo `yfinance`) tem cobertura muito limitada
    (geralmente inexistente) de options chain para ativos listados na B3.
    O código trata isso de forma defensiva e oferece um modo de DADOS
    SIMULADOS para que a interface continue 100% demonstrável mesmo quando
    não há retorno real da API. Veja o aviso no corpo do app para mais detalhes.
================================================================================
"""

import zlib
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

# ==============================================================================
# CONFIGURAÇÃO DA PÁGINA
# ==============================================================================
st.set_page_config(
    page_title="Options Dashboard Avançado",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==============================================================================
# CSS — TEMA ESCURO CUSTOMIZADO ("Terminal de Prêmio")
# ==============================================================================
# Paleta: fundo quase-preto azulado (não preto puro), dourado como cor de
# assinatura (remete a "prêmio/renda"), verde reservado exclusivamente para
# sinalizar segurança e vermelho reservado exclusivamente para risco — para
# que essas duas cores carreguem significado real na tabela da Aba 2.
st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500;600&display=swap');

    :root {
        --bg-void: #0A0D14;
        --bg-surface: #12161F;
        --bg-elevated: #171C27;
        --border-subtle: #232838;
        --text-primary: #E7E9EE;
        --text-muted: #838DA3;
        --accent-gold: #D4A657;
        --accent-safe: #34D399;
        --accent-risk: #F87171;
        --accent-info: #5B9DF9;
    }

    html, body, .stApp {
        background-color: var(--bg-void) !important;
        color: var(--text-primary);
        font-family: 'Inter', sans-serif;
    }

    /* ---------- Sidebar ("cockpit") ---------- */
    [data-testid="stSidebar"] {
        background-color: var(--bg-surface);
        border-right: 1px solid var(--border-subtle);
    }
    [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        font-family: 'Space Grotesk', sans-serif;
        color: var(--text-primary);
        text-transform: uppercase;
        letter-spacing: 0.06em;
        font-size: 0.85rem;
        color: var(--accent-gold);
        margin-top: 1.2rem;
    }

    /* ---------- Cabeçalho ---------- */
    .titulo-principal {
        font-family: 'Space Grotesk', sans-serif;
        font-size: 2.1rem;
        font-weight: 700;
        background: linear-gradient(90deg, var(--accent-gold), var(--accent-info));
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 0;
        padding-bottom: 0;
    }
    .subtitulo {
        color: var(--text-muted);
        font-size: 0.95rem;
        margin-top: 0.1rem;
        letter-spacing: 0.02em;
    }

    /* ---------- Métricas ---------- */
    [data-testid="stMetric"] {
        background-color: var(--bg-elevated);
        border: 1px solid var(--border-subtle);
        border-radius: 12px;
        padding: 16px 18px;
    }
    [data-testid="stMetricLabel"] {
        color: var(--text-muted);
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }
    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace;
        color: var(--accent-gold);
    }

    /* ---------- Tabs (estilo "terminal", sublinhado, não pill) ---------- */
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        border-bottom: 1px solid var(--border-subtle);
    }
    .stTabs [data-baseweb="tab"] {
        background-color: transparent;
        color: var(--text-muted);
        font-family: 'Space Grotesk', sans-serif;
        font-weight: 600;
        padding: 10px 4px;
        margin-right: 24px;
        border-bottom: 2px solid transparent;
    }
    .stTabs [aria-selected="true"] {
        color: var(--accent-gold) !important;
        border-bottom: 2px solid var(--accent-gold) !important;
        background-color: transparent !important;
    }

    /* ---------- Radio horizontal como toggle segmentado ---------- */
    div[role="radiogroup"] {
        background-color: var(--bg-elevated);
        padding: 6px;
        border-radius: 10px;
        border: 1px solid var(--border-subtle);
        gap: 4px;
    }

    /* ---------- Tabelas ---------- */
    div[data-testid="stDataFrame"] {
        border: 1px solid var(--border-subtle);
        border-radius: 10px;
        overflow: hidden;
    }
    div[data-testid="stDataFrame"] * {
        font-family: 'JetBrains Mono', monospace !important;
        font-variant-numeric: tabular-nums;
    }

    /* ---------- Cartões de alerta (info/warning/error/success) ---------- */
    div[data-testid="stAlert"] {
        border-radius: 10px;
        border: 1px solid var(--border-subtle);
        background-color: var(--bg-elevated);
    }

    /* ---------- Botões ---------- */
    .stButton button, .stDownloadButton button {
        border-radius: 8px;
        border: 1px solid var(--border-subtle);
        font-family: 'Space Grotesk', sans-serif;
        font-weight: 600;
    }

    hr { border-color: var(--border-subtle); }

    ::-webkit-scrollbar { width: 10px; height: 10px; }
    ::-webkit-scrollbar-track { background: var(--bg-void); }
    ::-webkit-scrollbar-thumb { background: var(--border-subtle); border-radius: 6px; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ==============================================================================
# CONSTANTES
# ==============================================================================
TAMANHO_CONTRATO = 100  # 1 contrato de opção = 100 ações (padrão de lote na B3)

TICKERS_DISPONIVEIS = [
    "PETR4.SA", "VALE3.SA", "BBAS3.SA", "BOVA11.SA",
    "ITUB4.SA", "BBDC4.SA", "ABEV3.SA", "WEGE3.SA",
    "B3SA3.SA", "MGLU3.SA", "PRIO3.SA", "RENT3.SA",
]
TICKERS_PADRAO = ["PETR4.SA", "VALE3.SA", "BBAS3.SA", "BOVA11.SA"]

# Preços-base usados apenas para o gerador de dados SIMULADOS (fallback demo)
PRECOS_BASE_SIMULACAO = {
    "PETR4.SA": 38.50, "VALE3.SA": 62.30, "BBAS3.SA": 27.80,
    "BOVA11.SA": 129.40, "ITUB4.SA": 34.20, "BBDC4.SA": 14.10,
    "ABEV3.SA": 12.90, "WEGE3.SA": 44.60, "B3SA3.SA": 11.50,
    "MGLU3.SA": 8.90, "PRIO3.SA": 41.20, "RENT3.SA": 51.30,
}


# ==============================================================================
# FORMATAÇÃO (padrão monetário brasileiro: R$ 1.234,56)
# ==============================================================================
def formatar_moeda_br(valor: float) -> str:
    try:
        s = f"{valor:,.2f}"
        s = s.replace(",", "§").replace(".", ",").replace("§", ".")
        return f"R$ {s}"
    except Exception:
        return "R$ 0,00"


def formatar_numero_br(valor: float, casas: int = 2) -> str:
    try:
        s = f"{valor:,.{casas}f}"
        return s.replace(",", "§").replace(".", ",").replace("§", ".")
    except Exception:
        return "0"


# ==============================================================================
# FUNÇÕES DE CAPTURA DE DADOS — yfinance
# ==============================================================================
@st.cache_data(ttl=300, show_spinner=False)
def obter_preco_spot(ticker_symbol: str):
    """Retorna o último preço negociado (spot) de um ticker, com fallback."""
    try:
        hist = yf.Ticker(ticker_symbol).history(period="5d")
        if not hist.empty:
            return float(hist["Close"].dropna().iloc[-1])
    except Exception:
        pass
    try:
        fast = yf.Ticker(ticker_symbol).fast_info
        preco = fast["lastPrice"]
        if preco:
            return float(preco)
    except Exception:
        pass
    return None


@st.cache_data(ttl=300, show_spinner=False)
def obter_calls(ticker_symbol: str) -> pd.DataFrame:
    """Busca todas as Calls (para todos os vencimentos) de um ticker via
    yfinance. Retorna DataFrame vazio se não houver options chain disponível
    — cenário comum e esperado para ativos listados na B3.
    """
    tk = yf.Ticker(ticker_symbol)
    try:
        vencimentos = tk.options
    except Exception:
        vencimentos = ()

    partes = []
    for venc in vencimentos:
        try:
            chain = tk.option_chain(venc)
            calls = chain.calls.copy()
            if calls.empty:
                continue
            calls["vencimento"] = venc
            calls["ativo_base"] = ticker_symbol
            partes.append(calls)
        except Exception:
            continue

    if not partes:
        return pd.DataFrame()

    base = pd.concat(partes, ignore_index=True)
    base = base.dropna(subset=["strike", "lastPrice"])
    base = base[base["lastPrice"] > 0]
    return base.reset_index(drop=True)


@st.cache_data(ttl=300, show_spinner=False)
def montar_base_dados(tickers: tuple) -> tuple:
    """Monta o DataFrame consolidado (spot + calls) para os tickers
    selecionados. Retorna (DataFrame, lista_de_tickers_sem_dados).
    """
    frames = []
    sem_dados = []

    for ticker_symbol in tickers:
        spot = obter_preco_spot(ticker_symbol)
        calls = obter_calls(ticker_symbol)

        if spot is None or calls.empty:
            sem_dados.append(ticker_symbol)
            continue

        calls = calls.copy()
        calls["spot"] = spot
        frames.append(calls)

    base = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    return base, sem_dados


@st.cache_data(ttl=3600, show_spinner=False)
def gerar_dados_simulados(tickers: tuple) -> pd.DataFrame:
    """Gera uma options chain SIMULADA (fins de demonstração da interface),
    usada quando não há dados reais via yfinance — cenário comum para B3.

    O prêmio é estimado com um modelo heurístico simplificado de valor
    temporal (NÃO é uma precificação Black-Scholes real, apenas uma curva
    plausível para permitir testar a interface).
    """
    linhas = []
    hoje = datetime.now()

    for ticker_symbol in tickers:
        seed = zlib.crc32(ticker_symbol.encode()) % (2**32)
        rng = np.random.default_rng(seed)
        spot = PRECOS_BASE_SIMULACAO.get(ticker_symbol, round(rng.uniform(15, 80), 2))

        for dias in (15, 30, 45, 60):
            venc = (hoje + timedelta(days=dias)).strftime("%Y-%m-%d")
            tempo_anos = dias / 365
            for pct in np.arange(0.90, 1.35, 0.025):
                strike = round(spot * pct, 2)
                moneyness = (strike - spot) / spot
                vol_implicita = 0.32
                valor_extrinseco = (
                    spot * vol_implicita * np.sqrt(tempo_anos)
                    * np.exp(-4 * max(moneyness, 0) ** 1.5)
                )
                valor_intrinseco = max(spot - strike, 0)
                ruido = rng.uniform(0.85, 1.15)
                premio = round(max((valor_intrinseco + valor_extrinseco) * ruido, 0.02), 2)

                sufixo = ticker_symbol.replace(".SA", "")
                linhas.append({
                    "contractSymbol": f"{sufixo}C{strike:.2f}".replace(".", ""),
                    "strike": strike,
                    "lastPrice": premio,
                    "vencimento": venc,
                    "ativo_base": ticker_symbol,
                    "spot": spot,
                })

    return pd.DataFrame(linhas)


# ==============================================================================
# FUNÇÕES DE CÁLCULO FINANCEIRO
# ==============================================================================
def calcular_distancia(df: pd.DataFrame) -> pd.DataFrame:
    """Distância percentual do strike em relação ao preço à vista (spot).
    Positivo = OTM (fora do dinheiro); Negativo = ITM (dentro do dinheiro).
    """
    df = df.copy()
    df["distancia_pct"] = (df["strike"] - df["spot"]) / df["spot"] * 100
    return df


def aplicar_screener(
    df: pd.DataFrame,
    modo: str,
    acoes_custodia: float,
    margem_disponivel: float,
    margem_b3_pct: float,
) -> pd.DataFrame:
    """Calcula Qtd Máxima Permitida, Retorno (%) e Margem Consumida para
    a Aba 1 (Screener Dinâmico), de acordo com a estratégia selecionada.
    """
    df = df.copy()

    if modo == "Venda Coberta":
        # Limite = lotes de 100 ações que o investidor já possui em custódia.
        qtd_maxima = int(acoes_custodia // TAMANHO_CONTRATO)
        df["qtd_maxima"] = qtd_maxima
        df["retorno_pct"] = (df["lastPrice"] / df["spot"]) * 100
        # "Margem Consumida" aqui = valor nocional das ações comprometidas
        # como lastro (não é margem em caixa, é o capital em ações "preso").
        df["margem_consumida"] = qtd_maxima * TAMANHO_CONTRATO * df["spot"]
    else:  # Venda Descoberta
        margem_pct_dec = margem_b3_pct / 100
        df["margem_exigida_contrato"] = df["spot"] * margem_pct_dec * TAMANHO_CONTRATO
        df["qtd_maxima"] = df["margem_exigida_contrato"].apply(
            lambda m: int(margem_disponivel // m) if m > 0 else 0
        )
        df["retorno_pct"] = (df["lastPrice"] / (df["spot"] * margem_pct_dec)) * 100
        df["margem_consumida"] = df["qtd_maxima"] * df["margem_exigida_contrato"]

    return df


def aplicar_engenharia_reversa(
    df: pd.DataFrame,
    modo: str,
    meta_retorno: float,
    acoes_custodia: float,
    margem_disponivel: float,
    margem_b3_pct: float,
) -> pd.DataFrame:
    """Calcula, para cada opção, quantos contratos seriam necessários para
    atingir a meta de retorno em R$, a margem exigida para essa quantidade,
    e se isso está dentro do recurso disponível (ações ou margem, conforme
    o modo). NOTA: "Prêmio" do enunciado é tratado como prêmio TOTAL por
    contrato (Last Price x 100 ações), para que a matemática financeira
    feche corretamente com a meta em R$.
    """
    df = df.copy()
    df["premio_total_contrato"] = df["lastPrice"] * TAMANHO_CONTRATO
    df = df[df["premio_total_contrato"] > 0].copy()
    if df.empty:
        return df

    df["qtd_necessaria"] = np.ceil(meta_retorno / df["premio_total_contrato"]).astype(int)
    df["retorno_estimado"] = df["qtd_necessaria"] * df["premio_total_contrato"]

    if modo == "Venda Coberta":
        # O recurso "gasto" é a própria ação em custódia (lastro), não caixa.
        df["recurso_necessario"] = df["qtd_necessaria"] * TAMANHO_CONTRATO
        recurso_disponivel = acoes_custodia
        df["margem_exigida_rs"] = df["qtd_necessaria"] * TAMANHO_CONTRATO * df["spot"]
        df["dentro_do_limite"] = df["recurso_necessario"] <= recurso_disponivel
        df["pct_utilizacao"] = np.where(
            recurso_disponivel > 0,
            df["recurso_necessario"] / recurso_disponivel * 100,
            np.inf,
        )
        df["risco_margem_label"] = df.apply(
            lambda r: f"{int(r['recurso_necessario'])} / {int(recurso_disponivel)} ações "
                      f"({r['pct_utilizacao']:.0f}%)",
            axis=1,
        )
    else:  # Venda Descoberta
        margem_pct_dec = margem_b3_pct / 100
        df["margem_exigida_rs"] = (
            df["qtd_necessaria"] * df["spot"] * margem_pct_dec * TAMANHO_CONTRATO
        )
        df["dentro_do_limite"] = df["margem_exigida_rs"] <= margem_disponivel
        df["pct_utilizacao"] = np.where(
            margem_disponivel > 0,
            df["margem_exigida_rs"] / margem_disponivel * 100,
            np.inf,
        )
        df["risco_margem_label"] = df.apply(
            lambda r: f"{formatar_moeda_br(r['margem_exigida_rs'])} "
                      f"({r['pct_utilizacao']:.0f}% da margem)",
            axis=1,
        )

    return df


# ==============================================================================
# BARRA LATERAL — CONFIGURAÇÕES GLOBAIS
# ==============================================================================
with st.sidebar:
    st.markdown("## ⚙️ Configurações Globais")
    st.markdown("---")

    tickers_selecionados = st.multiselect(
        "📈 Tickers (Ativos Líquidos)",
        options=TICKERS_DISPONIVEIS,
        default=TICKERS_PADRAO,
        help="Ativos-base para buscar as opções de Compra (Calls) disponíveis.",
    )

    st.markdown("### 💰 Capital e Custódia")
    margem_disponivel = st.number_input(
        "Margem Financeira Disponível (R$)",
        min_value=0.0, value=10000.0, step=500.0, format="%.2f",
        help="Capital disponível na corretora para operações de venda a descoberto.",
    )
    acoes_custodia = st.number_input(
        "Ações em Custódia",
        min_value=0, value=1000, step=100,
        help="Quantidade de ações que você possui em carteira (mesma quantidade "
             "assumida para todos os tickers selecionados), usada na venda coberta.",
    )

    st.markdown("### 🎯 Filtros de Risco")
    distancia_minima = st.slider(
        "Distância Mínima do Strike (%)",
        min_value=0, max_value=30, value=5,
        help="Considera apenas opções cujo strike esteja pelo menos X% acima "
             "do preço à vista (OTM).",
    )
    margem_b3_pct = st.number_input(
        "Estimativa de Margem B3 p/ Descoberto (%)",
        min_value=1.0, max_value=100.0, value=20.0, step=1.0,
        help="% estimado do valor nocional da ação, exigido como margem pela "
             "B3 em vendas a descoberto.",
    )

    st.markdown("---")
    st.caption(
        "⚠️ A margem real da B3 usa a metodologia CORE e considera diversos "
        "fatores (volatilidade, correlação, liquidez, etc.). O valor acima é "
        "uma **estimativa simplificada** — confirme sempre com sua corretora."
    )

# ==============================================================================
# CABEÇALHO PRINCIPAL
# ==============================================================================
st.markdown('<p class="titulo-principal">📊 Options Dashboard Avançado</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="subtitulo">Estratégias de Venda de Calls — Coberta &amp; Descoberta · B3</p>',
    unsafe_allow_html=True,
)

st.info(
    "💡 A venda de opções a descoberto envolve risco teoricamente ilimitado. "
    "Esta ferramenta é um auxílio de triagem quantitativa e **não constitui "
    "recomendação de investimento**. Valide sempre os números e a margem "
    "real diretamente com sua corretora."
)

if not tickers_selecionados:
    st.warning("👈 Selecione ao menos um ticker na barra lateral para começar.")
    st.stop()

# ==============================================================================
# CARREGAMENTO DOS DADOS (yfinance, com fallback simulado)
# ==============================================================================
with st.spinner("Buscando cotações e options chain via yfinance..."):
    base_dados, tickers_sem_dados = montar_base_dados(tuple(sorted(tickers_selecionados)))

if base_dados.empty:
    st.error(
        "❌ Nenhuma opção de Compra foi encontrada via **yfinance** para os "
        f"tickers selecionados ({', '.join(tickers_selecionados)}).\n\n"
        "Isso é **esperado e comum**: a Yahoo Finance tem cobertura muito "
        "limitada (praticamente inexistente) de *options chain* para ativos "
        "listados na B3 — diferente do mercado americano, onde o `yfinance` "
        "funciona bem. Para dados reais de opções B3, considere fontes como "
        "OpLab, o Portal de Dados da B3, ou exportação direta da sua corretora."
    )
    usar_simulado = st.checkbox(
        "🧪 Carregar dados SIMULADOS para explorar a interface do dashboard",
        value=False,
    )
    if usar_simulado:
        base_dados = gerar_dados_simulados(tuple(sorted(tickers_selecionados)))
        st.caption("📎 Exibindo dados **simulados** — não representam cotações reais de mercado.")
    else:
        st.stop()
else:
    if tickers_sem_dados:
        st.warning(
            f"⚠️ Sem *options chain* via yfinance para: **{', '.join(tickers_sem_dados)}** "
            "(comum para ativos B3). Os demais tickers seguem normalmente abaixo."
        )

base_dados = calcular_distancia(base_dados)

# ==============================================================================
# ABAS PRINCIPAIS
# ==============================================================================
tab1, tab2 = st.tabs(["📡  Screener Dinâmico", "🎯  Engenharia Reversa (Meta)"])

# ------------------------------------------------------------------------
# ABA 1 — SCREENER DINÂMICO
# ------------------------------------------------------------------------
with tab1:
    st.markdown("#### Screener Dinâmico de Venda de Calls")

    modo = st.radio(
        "Estratégia:",
        ["Venda Coberta", "Venda Descoberta"],
        horizontal=True,
        key="modo_operacao",
    )

    df_screener = base_dados[base_dados["distancia_pct"] >= distancia_minima].copy()

    if df_screener.empty:
        st.warning(
            f"Nenhuma opção atende ao filtro de Distância Mínima do Strike "
            f"({distancia_minima}%). Tente reduzir o filtro na barra lateral."
        )
    else:
        df_screener = aplicar_screener(
            df_screener, modo, acoes_custodia, margem_disponivel, margem_b3_pct
        )
        df_screener = df_screener.sort_values("retorno_pct", ascending=False).reset_index(drop=True)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Opções Encontradas", len(df_screener))
        c2.metric("Ativos Analisados", int(df_screener["ativo_base"].nunique()))
        c3.metric("Melhor Retorno", f"{df_screener['retorno_pct'].max():.2f}%")
        c4.metric("Prêmio Médio", f"R$ {df_screener['lastPrice'].mean():.2f}")

        st.write("")

        colunas_exibir = [
            "ativo_base", "contractSymbol", "vencimento", "strike",
            "distancia_pct", "lastPrice", "retorno_pct", "qtd_maxima",
            "margem_consumida",
        ]
        df_view = df_screener[colunas_exibir].rename(columns={
            "ativo_base": "Ativo-Base",
            "contractSymbol": "Ticker da Opção",
            "vencimento": "Vencimento",
            "strike": "Strike",
            "distancia_pct": "Distância (%)",
            "lastPrice": "Prêmio (R$)",
            "retorno_pct": "Retorno (%)",
            "qtd_maxima": "Qtd Máx Permitida",
            "margem_consumida": "Margem Consumida",
        })

        st.dataframe(
            df_view,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Strike": st.column_config.NumberColumn(format="R$ %.2f"),
                "Distância (%)": st.column_config.NumberColumn(format="%.2f%%"),
                "Prêmio (R$)": st.column_config.NumberColumn(format="R$ %.2f"),
                "Retorno (%)": st.column_config.NumberColumn(format="%.2f%%"),
                "Qtd Máx Permitida": st.column_config.NumberColumn(format="%d"),
                "Margem Consumida": st.column_config.NumberColumn(format="R$ %.2f"),
            },
        )

        legenda = (
            "**Retorno (%)** = Prêmio / Preço Spot  ·  **Qtd Máx** = Ações em Custódia ÷ 100"
            if modo == "Venda Coberta"
            else "**Retorno (%)** = Prêmio / Margem Exigida  ·  **Qtd Máx** = Margem Disponível ÷ Margem Exigida por Contrato"
        )
        st.caption(legenda)

        csv_screener = df_view.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            "⬇️ Baixar CSV", data=csv_screener,
            file_name="screener_calls.csv", mime="text/csv",
        )

# ------------------------------------------------------------------------
# ABA 2 — ENGENHARIA REVERSA (META DE RETORNO)
# ------------------------------------------------------------------------
with tab2:
    st.markdown("#### Engenharia Reversa — Meta de Retorno Financeiro")

    modo_atual = st.session_state.get("modo_operacao", "Venda Coberta")
    st.caption(f"Estratégia ativa: **{modo_atual}**  (definida na aba *Screener Dinâmico*)")

    meta_retorno = st.number_input(
        "Retorno Financeiro Desejado (R$)",
        min_value=0.0, value=1000.0, step=100.0, format="%.2f",
        key="meta_retorno_input",
    )

    df_meta_base = base_dados[base_dados["distancia_pct"] >= distancia_minima].copy()

    if df_meta_base.empty:
        st.warning(
            f"Nenhuma opção atende ao filtro de Distância Mínima do Strike "
            f"({distancia_minima}%)."
        )
    else:
        df_meta = aplicar_engenharia_reversa(
            df_meta_base, modo_atual, meta_retorno,
            acoes_custodia, margem_disponivel, margem_b3_pct,
        )

        df_seguras = df_meta[df_meta["dentro_do_limite"]].copy() if not df_meta.empty else df_meta

        if df_seguras.empty:
            st.error(
                f"🚨 A meta de **{formatar_moeda_br(meta_retorno)}** NÃO é atingível com os "
                f"recursos disponíveis em nenhuma opção elegível (distância mínima de "
                f"{distancia_minima}%).\n\n"
                "**Sugestões:** aumente a margem/ações em custódia na barra lateral, "
                "reduza a meta de retorno, ou diminua a distância mínima do strike "
                "para considerar mais opções (o que aumenta o risco)."
            )
        else:
            df_seguras = df_seguras.sort_values(
                ["distancia_pct", "premio_total_contrato"], ascending=[False, False]
            ).reset_index(drop=True)

            st.success(
                f"✅ {len(df_seguras)} opção(ões) permitem atingir a meta de "
                f"{formatar_moeda_br(meta_retorno)} dentro dos recursos disponíveis."
            )

            df_seguras["Opção"] = df_seguras.apply(
                lambda r: f"{r['ativo_base']} · Strike {formatar_moeda_br(r['strike'])} · Venc. {r['vencimento']}",
                axis=1,
            )
            df_seguras["Prêmio (R$)"] = df_seguras["lastPrice"].apply(
                lambda v: f"{formatar_moeda_br(v)} /ação"
            )
            df_seguras["Qtd a Vender"] = df_seguras["qtd_necessaria"].astype(int).apply(
                lambda v: f"{v} contrato(s)"
            )
            df_seguras["Risco de Margem"] = df_seguras["risco_margem_label"]
            df_seguras["Distância do Strike"] = df_seguras["distancia_pct"].apply(
                lambda v: f"{v:.2f}%"
            )

            df_final = df_seguras[
                ["Opção", "Prêmio (R$)", "Qtd a Vender", "Risco de Margem", "Distância do Strike"]
            ]

            def destacar_mais_segura(row):
                if row.name == 0:
                    return [
                        "background-color: #14532D; color: #D1FAE5; "
                        "font-weight: 700; border-left: 3px solid #34D399;"
                    ] * len(row)
                return [""] * len(row)

            st.markdown(
                "🥇 **A linha em verde é a opção mais segura** (maior distância do strike "
                "entre as que cabem no seu capital disponível)."
            )

            styled = df_final.style.apply(destacar_mais_segura, axis=1).hide(axis="index")
            st.dataframe(styled, use_container_width=True)

            csv_meta = df_final.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                "⬇️ Baixar CSV", data=csv_meta,
                file_name="engenharia_reversa_calls.csv", mime="text/csv",
            )
