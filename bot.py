import os
import time
from datetime import datetime
import pandas as pd
import requests
from threading import Thread
from flask import Flask
app = Flask(__name__)
@app.route('/')
def home():
    return "Bot en marcha"
def run_web():
    app.run(host="0.0.0.0", port=10000)
Thread(target=run_web, daemon=True).start()
TOKEN = os.getenv("TELEGRAM_TOKEN", "PEGA_AQUI_TU_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "PEGA_AQUI_TU_CHAT_ID")

SYMBOLS = [SYMBOLS = {
    # MAYORES - las principales
    "EUR/USD": "EURUSD=X",
    "GBP/USD": "GBPUSD=X",
    "USD/JPY": "USDJPY=X",
    "USD/CHF": "USDCHF=X",
    "USD/CAD": "USDCAD=X",
    "AUD/USD": "AUDUSD=X",
    "NZD/USD": "NZDUSD=X",
    # MENORES - cruces de Euro y Libra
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
    # CRUCES AUD / NZD / CAD / CHF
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
    # EXOTICOS - los que salen mucho en OTC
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
CHECK_EVERY = 20

last_alert = {}

def get_candles(symbol):
    r = requests.get(
        "https://api.binance.com/api/v3/klines",
        params={"symbol": symbol, "interval": INTERVAL, "limit": 400},
        timeout=10,
    )
    r.raise_for_status()
    df = pd.DataFrame(r.json()).iloc[:, :6]
    df.columns = ["time", "open", "high", "low", "close", "volume"]
    for col in ["open", "high", "low", "close"]:
        df[col] = df[col].astype(float)
    return df

def adx(df, n):
    high, low, close = df["high"], df["low"], df["close"]
    up = high.diff()
    down = -low.diff()
    plus_dm = up.where((up > down) & (up > 0), 0.0)
    minus_dm = down.where((down > up) & (down > 0), 0.0)
    tr = pd.concat(
        [high - low, (high - close.shift()).abs(), (low - close.shift()).abs()],
        axis=1,
    ).max(axis=1)
    atr = tr.ewm(alpha=1 / n, adjust=False).mean()
    plus_di = 100 * plus_dm.ewm(alpha=1 / n, adjust=False).mean() / atr
    minus_di = 100 * minus_dm.ewm(alpha=1 / n, adjust=False).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di)
    return dx.ewm(alpha=1 / n, adjust=False).mean()

def indicators(df):
    close = df["close"]
    mid = close.rolling(BB_PERIOD).mean()
    std = close.rolling(BB_PERIOD).std(ddof=0)
    upper = mid + BB_STD * std
    lower = mid - BB_STD * std
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / RSI_PERIOD, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / RSI_PERIOD, adjust=False).mean()
    rsi = 100 - 100 / (1 + avg_gain / avg_loss)
    ema_fast = close.ewm(span=EMA_FAST, adjust=False).mean()
    ema_slow = close.ewm(span=EMA_SLOW, adjust=False).mean()
    adx_val = adx(df, ADX_PERIOD)
    return {
        "price": close.iloc[-1],
        "upper": upper.iloc[-1],
        "lower": lower.iloc[-1],
        "rsi": rsi.iloc[-1],
        "ema_fast": ema_fast.iloc[-1],
        "ema_slow": ema_slow.iloc[-1],
        "adx": adx_val.iloc[-1],
    }

def get_trend(ind):
    if ind["adx"] < ADX_MIN:
        return "LATERAL"
    return "ALCISTA" if ind["ema_fast"] > ind["ema_slow"] else "BAJISTA"

def send_telegram(text):
    requests.post(
        f"https://api.telegram.org/bot{TOKEN}/sendMessage",
        data={"chat_id": CHAT_ID, "text": text},
        timeout=10,
    )

def check(symbol):
    df = get_candles(symbol)
    ind = indicators(df)
    candle = df["time"].iloc[-1]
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
        quality = "FUERTE (a favor de la tendencia)"
        strong = True
    elif "LATERAL" in trend:
        quality = "MEDIA (mercado lateral)"
        strong = False
    else:
        quality = "DEBIL (contra la tendencia, riesgo alto)"
        strong = False
    if ONLY_STRONG and not strong:
        return
    if last_alert.get(symbol) == (side, candle):
        return
    last_alert[symbol] = (side, candle)
    arrow = "CALL (posible subida)" if side == "CALL" else "PUT (posible bajada)"
    hora = datetime.now().strftime("%H:%M:%S")
    send_telegram(
        f"ALERTA {symbol} ({INTERVAL})\n"
        f"Senal: {arrow}\n"
        f"Calidad: {quality}\n"
        f"Tendencia: {trend} (ADX {ind['adx']:.0f})\n"
        f"Precio: {price:.4f}\n"
        f"Banda sup: {upper:.4f} | Banda inf: {lower:.4f}\n"
        f"RSI: {rsi:.1f}\n"
        f"Hora: {hora}"
    )
    print(f"[{hora}] Alerta: {symbol} {side} - {quality}")

def main():
    send_telegram("Bot de alertas iniciado (con filtro de tendencia)")
    print("Bot en marcha...")
    while True:
        for symbol in SYMBOLS:
            try:
                check(symbol)
            except Exception as e:
                print(f"Error con {symbol}: {e}")
        time.sleep(CHECK_EVERY)

if __name__ == "__main__":
    main()
