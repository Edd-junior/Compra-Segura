import json, os, re
from datetime import datetime
from pathlib import Path
from threading import Lock
from urllib.parse import urlparse
import requests
from dotenv import load_dotenv
from flask import Flask, jsonify, render_template, request

BASE = Path(__file__).resolve().parent
DB_DIR = BASE / "database"
DB_FILE = DB_DIR / "banco_dados.json"
DB_DIR.mkdir(exist_ok=True)
load_dotenv(BASE / ".env")
API_KEY = os.getenv("SERPAPI_KEY", "").strip()
API_URL = "https://serpapi.com/search.json"
app = Flask(__name__)
db_lock = Lock()

def load_db():
    if not DB_FILE.exists():
        save_db({"produtos_analisados": [], "historico": []})
    with DB_FILE.open(encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("produtos_analisados", [])
    data.setdefault("historico", [])
    return data

def save_db(data):
    tmp = DB_FILE.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)
    tmp.replace(DB_FILE)

def save_product(p):
    with db_lock:
        data = load_db()
        data["produtos_analisados"].append(p)
        data["historico"].insert(0, {k: p.get(k) for k in ("asin", "titulo", "link", "data", "status")})
        save_db(data)

def extract_asin(link):
    link = link.strip()
    if not link:
        raise ValueError("Cole o link de um produto.")
    if not link.startswith(("http://", "https://")):
        link = "https://" + link
    parsed = urlparse(link)
    host = (parsed.hostname or "").lower()
    if not (host == "amazon.com.br" or host.endswith(".amazon.com.br")):
        raise ValueError("Use um link da Amazon Brasil (amazon.com.br).")
    path = parsed.path.upper()
    for pattern in (r"/DP/([A-Z0-9]{10})(?:/|$)", r"/GP/PRODUCT/([A-Z0-9]{10})(?:/|$)", r"/PRODUCT-REVIEWS/([A-Z0-9]{10})(?:/|$)", r"/EXEC/OBIDOS/ASIN/([A-Z0-9]{10})(?:/|$)"):
        m = re.search(pattern, path)
        if m:
            return m.group(1)
    raise ValueError("Não encontrei o ASIN. Use o link de uma página de produto, normalmente com /dp/ seguido de 10 caracteres.")

def query_serpapi(asin):
    if not API_KEY:
        raise RuntimeError("Chave da SerpApi ausente. Configure SERPAPI_KEY no arquivo .env.")
    params = {"engine": "amazon_product", "asin": asin, "amazon_domain": "amazon.com.br", "language": "pt_BR", "api_key": API_KEY}
    try:
        r = requests.get(API_URL, params=params, timeout=45)
    except requests.RequestException as e:
        raise RuntimeError("Não foi possível conectar ao serviço de consulta.") from e
    if r.status_code == 401:
        raise RuntimeError("A chave da API foi recusada. Confira SERPAPI_KEY.")
    if r.status_code == 429:
        raise RuntimeError("Limite de consultas atingido. Tente mais tarde.")
    if not r.ok:
        raise RuntimeError(f"Serviço de consulta retornou HTTP {r.status_code}.")
    data = r.json()
    if data.get("error"):
        raise RuntimeError(data["error"])
    result = data.get("product_results")
    if not result:
        raise RuntimeError("A API não encontrou dados para esse ASIN.")
    return result

def assess(p):
    rating, count = p.get("nota"), p.get("quantidade_avaliacoes")
    signals = []
    if isinstance(rating, (int, float)):
        signals.append({"tipo": "positivo" if rating >= 4.2 else "atencao" if rating < 3.5 else "neutro", "texto": f"Nota média informada: {rating}/5."})
    else:
        signals.append({"tipo": "neutro", "texto": "Nota média não retornada."})
    if isinstance(count, int):
        signals.append({"tipo": "positivo" if count >= 100 else "atencao" if count < 10 else "neutro", "texto": f"{count} avaliações informadas."})
    else:
        signals.append({"tipo": "neutro", "texto": "Quantidade de avaliações não retornada."})
    if p.get("vendedor"):
        signals.append({"tipo": "neutro", "texto": f"Vendedor exibido: {p['vendedor']}."})
    else:
        signals.append({"tipo": "atencao", "texto": "Nome do vendedor não retornado."})
    return {"sinais": signals, "aviso": "Triagem informativa baseada nos dados disponíveis. Não certifica a segurança do produto nem a legitimidade do vendedor. Confira o anúncio original, vendedor, entrega, devolução e avaliações recentes."}

def analyze(link):
    asin = extract_asin(link)
    raw = query_serpapi(asin)
    p = {
        "asin": asin, "titulo": raw.get("title"), "marca": raw.get("brand"),
        "preco": raw.get("price"), "nota": raw.get("rating"),
        "quantidade_avaliacoes": raw.get("reviews"), "vendedor": raw.get("seller"),
        "disponibilidade": raw.get("availability"),
        "imagem": raw.get("thumbnail") or next(iter(raw.get("thumbnails") or []), None),
        "link": raw.get("link") or f"https://www.amazon.com.br/dp/{asin}",
        "status": "consultado", "data": datetime.now().astimezone().isoformat(timespec="seconds")
    }
    p["avaliacao_informativa"] = assess(p)
    save_product(p)
    return p

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/api/status")
def status():
    return jsonify({"servidor": "online", "banco_json": DB_FILE.exists(), "api_configurada": bool(API_KEY), "provedor": "SerpApi"})

@app.route("/api/analisar", methods=["POST"])
def analyze_route():
    payload = request.get_json(silent=True) or {}
    try:
        return jsonify({"sucesso": True, "produto": analyze(str(payload.get("link", "")))})
    except ValueError as e:
        return jsonify({"sucesso": False, "erro": str(e)}), 400
    except RuntimeError as e:
        return jsonify({"sucesso": False, "erro": str(e)}), 502
    except Exception:
        app.logger.exception("Erro inesperado")
        return jsonify({"sucesso": False, "erro": "Erro interno. Confira o terminal do Flask."}), 500

@app.route("/api/historico")
def history():
    try:
        return jsonify({"sucesso": True, "historico": load_db()["historico"]})
    except Exception:
        app.logger.exception("Erro no histórico")
        return jsonify({"sucesso": False, "erro": "Não foi possível ler o histórico."}), 500

if __name__ == "__main__":
    print("Arthur Bot Amazon + SerpApi | http://127.0.0.1:5000")
    print("Chave configurada:", bool(API_KEY))
    app.run(host="127.0.0.1", port=5000, debug=True)
