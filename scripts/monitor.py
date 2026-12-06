import json
import os
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin
import requests
from bs4 import BeautifulSoup

HOSPITAIS = [
    {"id": "psu-mg", "nome": "PSU-MG (AREMG)", "url": "https://www.aremg.org.br"},
    {"id": "fhemig", "nome": "FHEMIG", "url": "https://www.fhemig.mg.gov.br"},
    {"id": "santa-casa-bh", "nome": "Santa Casa BH", "url": "https://santacasabh.org.br"},
    {"id": "felicio-rocho", "nome": "Hospital Felício Rocho", "url": "https://www.feliciorocho.org.br"},
]

ARQUIVO_JSON = "data/monitor.json"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; RadarResidenciaBH/1.0)"}

def carregar_anterior():
    if os.path.exists(ARQUIVO_JSON):
        with open(ARQUIVO_JSON, "r", encoding="utf-8") as f:
            dados = json.load(f)
            return {h["id"]: h for h in dados.get("hospitais", [])}
    return {}

def enviar_telegram(mensagem):
    token = os.environ.get("TELEGRAM_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if token and chat_id:
        requests.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": mensagem},
            timeout=15,
        )

def main():
    anteriores = carregar_anterior()
    resultados = []
    alertas = []

    for h in HOSPITAIS:
        item = {
            "id": h["id"],
            "nome": h["nome"],
            "url": h["url"],
            "mencao_2028": False,
            "links_encontrados": [],
            "mudou": False,
            "erro": None,
        }
        try:
            resp = requests.get(h["url"], headers=HEADERS, timeout=20)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.text, "html.parser")
            texto_pagina = soup.get_text(" ", strip=True).lower()

            if "2028" in texto_pagina:
                item["mencao_2028"] = True

            links = []
            for a in soup.find_all("a", href=True):
                texto_link = a.get_text(" ", strip=True)
                href = urljoin(h["url"], a["href"])
                t_lower = texto_link.lower()
                if "2028" in t_lower or ("resid" in t_lower and "edital" in t_lower):
                    links.append({"texto": texto_link[:100], "url": href})

            vistos = set()
            unicos = []
            for l in links:
                if l["url"] not in vistos:
                    vistos.add(l["url"])
                    unicos.append(l)
            item["links_encontrados"] = unicos[:5]

            ant = anteriores.get(h["id"])
            if ant and (
                ant.get("mencao_2028") != item["mencao_2028"]
                or ant.get("links_encontrados") != item["links_encontrados"]
            ):
                item["mudou"] = True
                alertas.append(f"🔔 Novidade em {h['nome']}: {h['url']}")

        except Exception as e:
            item["erro"] = f"Não foi possível acessar o site ({type(e).__name__})"

        resultados.append(item)

    br_tz = timezone(timedelta(hours=-3))
    agora = datetime.now(br_tz).strftime("%d/%m/%Y às %H:%M")

    os.makedirs("data", exist_ok=True)
    with open(ARQUIVO_JSON, "w", encoding="utf-8") as f:
        json.dump(
            {"ultima_atualizacao": agora, "hospitais": resultados},
            f,
            ensure_ascii=False,
            indent=2,
        )

    if alertas:
        enviar_telegram("Radar Residência BH:\n" + "\n".join(alertas))

if __name__ == "__main__":
    main()
