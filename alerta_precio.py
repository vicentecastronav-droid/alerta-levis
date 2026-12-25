"""Avisa por correo cuando un producto baja de precio.
Instalar:  pip install requests beautifulsoup4
"""
import json, os, re, smtplib, time
from email.message import EmailMessage

import requests
from bs4 import BeautifulSoup

# ---- CONFIGURA AQUÍ ----
# Un enlace de producto de levis.cl por línea, entre comillas y con coma
PRODUCTOS = [
    "https://www.levi.cl/sale-hombre",
]
SELECTOR_CSS = ""             # solo si no detecta el precio solo
CORREO = os.environ.get("CORREO", "")
# CORREO y CLAVE_CORREO se guardan como secretos en GitHub
# ------------------------


def a_numero(valor):
    """Convierte '$19.990' o '19990.00' en 19990."""
    texto = re.sub(r"[^\d.,]", "", str(valor))
    texto = re.sub(r"[.,]\d{1,2}$", "", texto)   # quita decimales
    texto = re.sub(r"[.,]", "", texto)           # quita miles
    return int(texto) if texto else None


def buscar_en_json(dato):
    if isinstance(dato, dict):
        for clave in ("price", "lowPrice"):
            if clave in dato:
                return a_numero(dato[clave])
        dato = list(dato.values())
    if isinstance(dato, list):
        for x in dato:
            precio = buscar_en_json(x)
            if precio:
                return precio
    return None


def extraer_precio(html):
    sopa = BeautifulSoup(html, "html.parser")
    if SELECTOR_CSS:
        e = sopa.select_one(SELECTOR_CSS)
        return a_numero(e.get_text()) if e else None
    for bloque in sopa.find_all("script", type="application/ld+json"):
        try:
            precio = buscar_en_json(json.loads(bloque.string or ""))
        except json.JSONDecodeError:
            continue
        if precio:
            return precio
    meta = sopa.find("meta", property="product:price:amount")
    return a_numero(meta.get("content", "")) if meta else None


def enviar_correo(url, antes, precio):
    msg = EmailMessage()
    msg["Subject"] = f"¡Oferta en Levi's! Ahora ${precio}"
    msg["From"] = msg["To"] = CORREO
    msg.set_content(f"Bajó de ${antes} a ${precio}.\n{url}")
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as s:
        s.login(CORREO, os.environ["CLAVE_CORREO"])
        s.send_message(msg)


def pesos(n):
    return "$" + f"{n:,}".replace(",", ".")


def main():
    try:
        with open("historial.json") as f:
            datos = json.load(f)
    except FileNotFoundError:
        datos = {}

    filas, fallos = "", 0
    for url in PRODUCTOS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            r.raise_for_status()
            precio = extraer_precio(r.text)
            if not precio:
                raise ValueError("no encontré el precio")
            p = datos.get(url, {"normal": precio, "ultimo": precio})
            if precio < p["ultimo"]:
                enviar_correo(url, p["ultimo"], precio)
            datos[url] = {"normal": max(p["normal"], precio), "ultimo": precio}
        except Exception as error:
            fallos += 1
            print(url, "Error:", error)
        if url in datos:
            d = datos[url]
            estado = "EN OFERTA" if d["ultimo"] < d["normal"] else "Sin oferta"
            nombre = url.rstrip("/").split("/")[-1]
            filas += f'<li><a href="{url}">{nombre}</a>: {pesos(d["ultimo"])} ({estado})</li>'

    with open("historial.json", "w") as f:
        json.dump(datos, f)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write('<!doctype html><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width">'
                f"<title>Ofertas Levi's</title><h1>Ofertas Levi's</h1><ul>{filas}</ul>")
    if fallos:
        print(fallos, "producto(s) fallaron")
    if fallos == len(PRODUCTOS):
        raise SystemExit("No se pudo revisar ningún producto.")


if __name__ == "__main__":
    main()
