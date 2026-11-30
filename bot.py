import os
import time
from datetime import datetime
from threading import Thread
from flask import Flask
import pandas as pd
import yfinance as yf
import requests

# --- PARTE 1: DIAPOSITIVA BONITA CUANDO ENTRAS EN LA WEB ---
# Esto es lo que ves cuando entras en tu link de Render
# No toca las señales, solo es la página bonita
app = Flask(__name__)
@app.route('/')
def home():
    return """
    <html>
    <head><meta name='viewport' content='width=device-width, initial-scale=1'>
    <style>
    body { margin:0; font-family: Arial; background: linear-gradient(135deg, #0f2027, #203a43, #2c5364); color:white; text-align:center; padding:30px 15px; }
    .card { background: rgba(255,255,255,0.12); border-radius:20px; padding:25px; max-width:420px; margin:0 auto; box-shadow: 0 10px 30px rgba(0,0,0,0.3); }
    .live { background:#22c55e; padding:6px 14px; border-radius:20px; font-weight:bold; font-size:13px; }
    h1 { font-size:28px; margin:15px 0 5px; }
    p { opacity:0.9; line-height:1.6; }
    .badge { display:inline-block; background:white; color:#111; padding:6px 12px; border-radius:20px; margin:4px; font-size:13px; font-weight:bold; }
    .pairs { margin-top:15px; font-size:13px; opacity:0.85; line-height:1.8; }
    </style></head>
    <body>
      <div class='card'>
        <span class='live'>● EN VIVO</span>
        <h1>🤖 Bot Forex OTC</h1>
        <p>Senales de Trading<br><b>Bollinger + RSI + Tendencia</b></p>
        <div><span class='badge'>📊 40 Pares</span> <span class='badge'>⏱ 60s</span> <span class='badge'>📈 Forex OTC</span></div>
        <p class='pairs'>EUR/USD • GBP/USD • USD/JPY • USD/CHF<br>USD/CAD • AUD/USD • NZD/USD • EUR/GBP<br>Y 32 pares mas...</p>
        <p style='font-size:12px; opacity:0.7;'>Bot conectado a Telegram ✅<br>Esperando senales...</p>
      </div>
    </body>
    </html>
    """
def run_web():
    app.run(host="0.0.0.0", port=10000)
Thread(target=run_web, daemon=True).start()

# --- PARTE 2: TU TOKEN Y TU ID ---
# Estos NO se ponen aqui, se ponen en Render en Environment Variables
# Aqui solo los lee de Render
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# --- PARTE 3: TODOS LOS PARES DE DIVISAS ---
# A la izquierda el nombre que ves en Pocket Option
# A la derecha el nombre que usa Yahoo Finance para buscar el precio
SYMBOLS = {
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "USD/CHF": "USDCHF=X",
    "USD/CAD": "USDCAD=X",
    "AUD/USD": "AUDUSD=X",
    "NZD/USD": "NZDUSD=X",
    "EUR/GBP": "EURGBP=X",
    "EUR/JPY": "EURJPY=X",
    "EUR/CHF": "EURCHF=X",
    "EUR/CAD": "EURCAD=X",
    "EUR/AUD": "EURAUD=X",
    "EUR/NZD": "EURNZD=X",
    "GBP/JPY": "GBPJPY=X",
    "GBP/CHF": "GBPCHF=X",
    "GBP/CAD": "GBPCAD=X",
    "GBP/AUD": "GBPAUD=X",
    "GBP/NZD": "GBPNZD=X",
    "AUD/JPY": "AUDJPY=X",
    "AUD/CHF": "AUDCHF=X",
    "AUD/CAD": "AUDCAD=X",
    "AUD/NZD": "AUDNZD=X",
    "NZD/JPY": "NZDJPY=X",
    "NZD/CHF": "NZDCHF=X",
    "NZD/CAD": "NZDCAD=X",
    "CAD/JPY": "CADJPY=X",
    "CAD/CHF": "CADCHF=X",
    "CHF/JPY": "CHFJPY=X",
    "USD/MXN": "USDMXN=X",
    "USD/BRL": "USDBRL=X",
    "USD/ZAR": "USDZAR=X",
    "USD/TRY": "USDTRY=X",
    "USD/INR": "USDINR=X",
    "USD/PLN": "USDPLN=X",
    "USD/SEK": "USDSEK=X",
    "USD/NOK": "USDNOK=X",
    "USD/DKK": "USDDKK=X",
    "USD/SGD": "USDSGD=X",
    "USD/HKD": "USDHKD=X",
}

# --- PARTE 4: LO QUE PAGA CADA MONEDA EN POCKET OPTION (PAYOUT) ---
# Esto es lo que te paga Pocket Option si aciertas
# Por ejemplo EUR/USD 92% significa: pones 10$, si aciertas te dan 19,20$
# OJO: Este payout cambia cada minuto en Pocket Option
# Aqui ponemos el tipico, el real de ese minuto lo miras tu en la app de Pocket Option
PAYOUTS = {
    "EUR/USD": 92, "GBP/USD": 91, "USD/JPY": 90, "USD/CHF": 88,
    "USD/CAD": 88, "AUD/USD": 87, "NZD/USD": 86, "EUR/GBP": 85,
    "EUR/JPY": 90, "GBP/JPY": 91, "AUD/JPY": 88, "EUR/AUD": 84,
    "GBP/AUD": 84, "EUR/CAD": 84, "GBP/CAD": 84, "AUD/CAD": 82,
    "AUD/NZD": 80, "NZD/JPY": 86, "NZD/CHF": 80, "NZD/CAD": 80,
    "CAD/JPY": 86, "CAD/CHF": 80, "CHF/JPY": 86, "USD/MXN": 85,
    "USD/BRL": 88, "USD/ZAR": 82, "USD/TRY": 82, "USD/INR": 80,
    "USD/PLN": 80, "USD/SEK": 80, "USD/NOK": 80, "USD/DKK": 80,
    "USD/SGD": 82, "USD/HKD": 80,
}

# --- PARTE 5: TU ESTRATEGIA ---
# Bollinger 20,2 + RSI 14 + Tendencia con EMA 50/200 + ADX
INTERVAL = "1m"
BB_PERIOD = 20
BB_STD = 2
RSI_PERIOD = 14
RSI_LOW = 30
RSI_HIGH = 70
NEAR = 0.10
EMA_FAST = 50
EMA_SLOW = 200
ADX_PERIOD = 14
ADX_MIN = 25
# False = te manda tambien las MEDIAS y DEBILES, no solo las FUERTES
ONLY_STRONG = False
MIN_PAYOUT = 89
# Revisa cada 60 segundos, con 40 pares no puede ser mas rapido
CHECK_EVERY = 60
last_alert = {}

def get_candles(yahoo_symbol):
    df = yf.download(yahoo_symbol, interval="1m", period="1d", progress=False, auto_adjust=False)
    if df is None or df.empty:
        return None
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.rename(columns={"Open":"open","High":"high","Low":"low","Close":"close"})
    df = df.dropna()
    return df

def adx(df, n):
    high, low, close = df["high"], df["low"], df["close"]
    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat([high-low, (high-close.shift()).abs(), (low-close.shift()).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1/n, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1/n, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1/n, adjust=False).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return dx.ewm(alpha=1/n, adjust=False).mean()

def indicators(df):
    close = df["close"]
    mid = close.rolling(BB_PERIOD).mean()
    std = close.rolling(BB_PERIOD).std(ddof=0)
    upper = mid + BB_STD * std
    lower = mid - BB_STD * std
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/RSI_PERIOD, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/RSI_PERIOD, adjust=False).mean()
    rsi = 100 - 100 / (1 + avg_gain / avg_loss)
    ema_fast = close.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = close.ewm(span=EMA_SLOW, adjust=False).mean()
    adx_val = adx(df, ADX_PERIOD)
    return {"price": float(close.iloc[-1]), "upper": float(upper.iloc[-1]), "lower": float(lower.iloc[-1]), "rsi": float(rsi.iloc[-1]), "ema_fast": float(ema_fast.iloc[-1]), "ema_slow": float(ema_slow.iloc[-1]), "adx": float(adx_val.iloc[-1])}

def get_trend(ind):
    if ind["adx"] < ADX_MIN:
        return "LATERAL"
    return "ALCISTA" if ind["ema_fast"] > ind["ema_slow"] else "BAJISTA"

def send_telegram(text):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data={"chat_id": CHAT_ID, "text": text}, timeout=10)

def check(name, yahoo_symbol):
    df = get_candles(yahoo_symbol)
    if df is None or len(df) < 210:
        return
    ind = indicators(df)
    candle = df.index[-1]
    price, upper, lower, rsi = ind["price"], ind["upper"], ind["lower"], ind["rsi"]
    width = upper - lower
    trend = get_trend(ind)
    side = None
    if price <= lower + NEAR * width and rsi <= RSI_LOW:
        side = "CALL"
    elif price >= upper - NEAR * width and rsi >= RSI_HIGH:
        side = "PUT"
    if side is None:
        return
    if (side == "CALL" and "ALCISTA" in trend) or (side == "PUT" and "BAJISTA" in trend):
        quality = "FUERTE (a favor de tendencia)"
        strong = True
    elif "LATERAL" in trend:
        quality = "MEDIA (lateral)"
        strong = False
    else:
        quality = "DEBIL (contra tendencia)"
        strong = False
    if ONLY_STRONG and not strong:
        return
    if last_alert.get(name) == (side, str(candle)):
        return
    last_alert[name] = (side, str(candle))
    hora = datetime.now().strftime("%H:%M:%S")
    emoji = "🟢 CALL" if side == "CALL" else "🔴 PUT"
    payout = PAYOUTS.get(name, 85)
        payout = PAYOUTS.get(name, 85)
    if payout < MIN_PAYOUT:
        return
    # --- MENSAJE BONITO QUE TE LLEGA A TELEGRAM ---
    send_telegram(f"📊 {name} OTC\n{emoji} {side} · 60s\n━━━━━━━━━━━━\n💰 Payout aprox: {payout}% (ver en Pocket Option)\n📈 Tendencia: {trend} (ADX {ind['adx']:.0f})\n📉 RSI: {rsi:.1f} | Bollinger 20,2\n⭐ Calidad: {quality}\n💵 Precio: {price:.5f}\n🕐 Hora: {hora}")
    print(f"[{hora}] {name} {side} {quality}")

def main():
    send_telegram("Bot Forex OTC iniciado - Bollinger + RSI + Tendencia - Todas las divisas")
    print("Bot en marcha...")
    while True:
        for name, sym in SYMBOLS.items():
            try:
                check(name, sym)
            except Exception as e:
                print(f"Error con {name}: {e}")
        time.sleep(CHECK_EVERY)

if __name__ == "__main__":
    main()
