import os
import time
from datetime import datetime
from threading import Thread
from flask import Flask
import pandas as pd
import 【entity-yfinance¦canonical_name=Binance】 as yf
import requests

app = Flask(__name__)
@app.route('/')
def home():
    return "Bot en marcha"
def run_web():
    app.run(host="0.0.0.0", port=10000)
Thread(target=run_web, daemon=True).start()

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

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
ONLY_STRONG = False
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
    send_telegram(f"{name} OTC\nSenal: {emoji} - 60s\nCalidad: {quality}\nTendencia: {trend} (ADX {ind['adx']:.0f})\nPrecio: {price:.5f}\nBanda sup: {upper:.5f} | Banda inf: {lower:.5f}\nRSI: {rsi:.1f} | Bollinger 20,2 + RSI 14\nHora: {hora}")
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
