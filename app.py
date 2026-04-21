import streamlit as st
import yfinance as yf
import pandas as pd
import pandas_ta as ta
import plotly.graph_objects as go
from plotly.subplots import make_subplots

# --- CONFIGURACIÓN DE PÁGINA ---
st.set_page_config(page_title="Terminal Pro + Favoritos", layout="wide", initial_sidebar_state="collapsed")

# Inicializar lista de favoritos en la sesión si no existe
if 'favoritos' not in st.session_state:
    st.session_state.favoritos = ["GGAL.BA", "YPFD.BA", "AAPL", "MSFT", "MELI"]

# Estilo CSS
st.markdown("""
    <style>
    .stApp { background-color: #0e1117; }
    .price-text { font-size: 40px; font-weight: bold; color: #ffffff; margin-bottom: -10px; }
    .delta-text { font-size: 20px; margin-bottom: 20px; }
    .company-name { font-size: 18px; color: #808495; }
    .section-header { font-size: 22px; font-weight: bold; color: #ffffff; margin-top: 30px; border-bottom: 1px solid #333; padding-bottom: 10px; }
    </style>
    """, unsafe_allow_html=True)

class StockData:
    @st.cache_data(ttl=45) 
    def get_data(ticker):
        try:
            stock = yf.Ticker(ticker)
            df = stock.history(period="2y")
            if df.empty: return None, None
            
            df['RSI'] = ta.rsi(df['Close'], length=14)
            macd = ta.macd(df['Close'])
            st_df = ta.supertrend(df['High'], df['Low'], df['Close'], length=7, multiplier=3)
            df['EMA_50'] = ta.ema(df['Close'], length=50)
            df['EMA_100'] = ta.ema(df['Close'], length=100)
            df['EMA_200'] = ta.ema(df['Close'], length=200)
            
            df = pd.concat([df, macd, st_df], axis=1)
            return df, stock.info
        except:
            return None, None

# --- BARRA SUPERIOR: BUSCADOR Y FAVORITOS ---
col_busq, col_fav, col_add, col_upd = st.columns([3, 3, 1, 1])

with col_busq:
    ticker_manual = st.text_input("Buscar Ticker", placeholder="Ej: PAMP.BA", label_visibility="collapsed").upper()

with col_fav:
    ticker_fav = st.selectbox("Mis Favoritos", options=["-- Seleccionar --"] + sorted(st.session_state.favoritos), label_visibility="collapsed")

# Lógica para decidir qué ticker analizar
ticker_final = ""
if ticker_manual:
    ticker_final = ticker_manual
elif ticker_fav != "-- Seleccionar --":
    ticker_final = ticker_fav
else:
    ticker_final = "GGAL.BA" # Ticker por defecto al abrir

with col_add:
    if st.button("⭐", help="Añadir a favoritos"):
        if ticker_final and ticker_final not in st.session_state.favoritos:
            st.session_state.favoritos.append(ticker_final)
            st.rerun()

with col_upd:
    st.button("🔄", use_container_width=True)

# --- CONTROLES DE INDICADORES ---
st.write("### Filtros de Indicadores")
c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1: show_st = st.toggle("Supertrend", value=True)
with c2: show_ema50 = st.toggle("EMA 50", value=True)
with c3: show_ema100 = st.toggle("EMA 100", value=True)
with c4: show_ema200 = st.toggle("EMA 200", value=True)
with c5: show_rsi = st.toggle("RSI", value=True)
with c6: show_macd = st.toggle("MACD", value=False)

st.divider()

# --- PROCESAMIENTO Y GRÁFICOS ---
if ticker_final:
    df, info = StockData.get_data(ticker_final)
    stock_obj = yf.Ticker(ticker_final)
    
    if df is not None:
        # PANEL DE PRECIO
        ultimo_cierre = df['Close'].iloc[-1]
        cierre_anterior = df['Close'].iloc[-2]
        variacion = ultimo_cierre - cierre_anterior
        variacion_pct = (variacion / cierre_anterior) * 100
        color_delta = "#00FF00" if variacion >= 0 else "#FF0000"

        col_p1, col_p2 = st.columns([2, 3])
        with col_p1:
            st.markdown(f'<p class="company-name">{info.get("longName", ticker_final)}</p>', unsafe_allow_html=True)
            st.markdown(f'<p class="price-text">{ultimo_cierre:,.2f}</p>', unsafe_allow_html=True)
            st.markdown(f'<p class="delta-text" style="color:{color_delta};">{"▲" if variacion >=0 else "▼"} {abs(variacion):,.2f} ({variacion_pct:.2f}%)</p>', unsafe_allow_html=True)
        
        with col_p2:
            m1, m2, m3 = st.columns(3)
            m1.metric("Máx. Día", f"{df['High'].iloc[-1]:,.2f}")
            m2.metric("Mín. Día", f"{df['Low'].iloc[-1]:,.2f}")
            m3.metric("Volumen", f"{df['Volume'].iloc[-1]:,.0f}")

        # GRÁFICO
        rows = 1
        row_heights = [0.6]
        if show_rsi: rows += 1; row_heights.append(0.2)
        if show_macd: rows += 1; row_heights.append(0.2)

        fig = make_subplots(rows=rows, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=row_heights)
        fig.add_trace(go.Candlestick(x=df.index, open=df['Open'], high=df['High'], low=df['Low'], close=df['Close'], name="Precio"), row=1, col=1)

        if show_st:
            try:
                val_col = [c for c in df.columns if c.startswith('SUPERT_') and 'd' not in c][0]
                dir_col = [c for c in df.columns if c.startswith('SUPERTd_')][0]
                df['st_alcista'] = df[val_col].where(df[dir_col] == 1, None)
                df['st_bajista'] = df[val_col].where(df[dir_col] == -1, None)
                fig.add_trace(go.Scatter(x=df.index, y=df['st_alcista'], name="Trend +", line=dict(color='#00FF00', width=2)), row=1, col=1)
                fig.add_trace(go.Scatter(x=df.index, y=df['st_bajista'], name="Trend -", line=dict(color='#FF0000', width=2)), row=1, col=1)
            except: pass

        if show_ema50: fig.add_trace(go.Scatter(x=df.index, y=df['EMA_50'], name="EMA 50", line=dict(color='#4CAF50')), row=1, col=1)
        if show_ema100: fig.add_trace(go.Scatter(x=df.index, y=df['EMA_100'], name="EMA 100", line=dict(color='#FFEB3B')), row=1, col=1)
        if show_ema200: fig.add_trace(go.Scatter(x=df.index, y=df['EMA_200'], name="EMA 200", line=dict(color='#FF5722')), row=1, col=1)

        curr = 2
        if show_rsi:
            fig.add_trace(go.Scatter(x=df.index, y=df['RSI'], name="RSI", line=dict(color='#81D4FA')), row=curr, col=1)
            curr += 1
        
        if show_macd:
            try:
                m_col = [c for c in df.columns if c.startswith('MACD_')][0]
                h_col = [c for c in df.columns if c.startswith('MACDh_')][0]
                fig.add_trace(go.Bar(x=df.index, y=df[h_col], name="MACD Hist"), row=curr, col=1)
                fig.add_trace(go.Scatter(x=df.index, y=df[m_col], name="MACD"), row=curr, col=1)
            except: pass

        fig.update_layout(height=800, template="plotly_dark", xaxis_rangeslider_visible=False)
        st.plotly_chart(fig, use_container_width=True)

        # SECCIONES INFERIORES
        st.markdown('<p class="section-header">Perspectivas de los Analistas</p>', unsafe_allow_html=True)
        try:
            rec = stock_obj.recommendations_summary
            if rec is not None and not rec.empty:
                last_rec = rec.iloc[0]
                labels = ['Fuerte Compra', 'Compra', 'Mantener', 'Venta', 'Fuerte Venta']
                values = [last_rec.get('strongBuy',0), last_rec.get('buy',0), last_rec.get('hold',0), last_rec.get('sell',0), last_rec.get('strongSell',0)]
                fig_rec = go.Figure(data=[go.Bar(x=labels, y=values, marker_color=['#004d40', '#00c853', '#ffeb3b', '#ff9800', '#d50000'])])
                fig_rec.update_layout(height=300, template="plotly_dark")
                st.plotly_chart(fig_rec, use_container_width=True)
            else: st.info("Datos de analistas no disponibles.")
        except: st.info("Error al cargar perspectivas.")

        st.markdown('<p class="section-header">Tendencia de las Ganancias</p>', unsafe_allow_html=True)
        try:
            earnings = stock_obj.earnings_dates
            if earnings is not None and not earnings.empty:
                earn_plot = earnings.dropna(subset=['Reported EPS']).head(4)
                fig_earn = go.Figure()
                fig_earn.add_trace(go.Bar(x=earn_plot.index.astype(str), y=earn_plot['EPS Estimate'], name='Estimado'))
                fig_earn.add_trace(go.Bar(x=earn_plot.index.astype(str), y=earn_plot['Reported EPS'], name='Reportado'))
                fig_earn.update_layout(barmode='group', height=350, template="plotly_dark")
                st.plotly_chart(fig_earn, use_container_width=True)
            else: st.info("Ganancias no disponibles.")
        except: st.info("Error al cargar ganancias.")

    else:
        st.error("Ticker no válido.")
    