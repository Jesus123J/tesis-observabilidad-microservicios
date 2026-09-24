# -*- coding: utf-8 -*-
"""
Notificador de diagnóstico: recibe las alertas de Alertmanager (webhook), ejecuta el procedimiento correlacionado
de localización (condición B) y envía un mensaje con el servicio responsable, el tipo de falla, el trace_id y los
enlaces para revisarlo. Canales: correo (SMTP), Telegram y siempre el archivo /notificaciones/notificaciones.log.
Variables de entorno: SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASS, CORREO_DESTINO, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID,
GRAFANA_URL (por defecto http://localhost:3000).
"""
import json
import logging
import os
import smtplib
import sys
import threading
import time
from datetime import datetime
from email.mime.text import MIMEText

import requests
from fastapi import FastAPI, Request

sys.path.insert(0, "/app")
import localizador   # copia de experimento/localizador.py (mismas reglas que el experimento)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("notificador")
app = FastAPI(title="notificador")
GRAFANA = os.getenv("GRAFANA_URL", "http://localhost:3000")
ARCHIVO = "/notificaciones/notificaciones.log"
_ultimo = {}           # evita repetir el mismo diagnóstico en menos de 2 minutos


def enviar_correo(asunto, cuerpo):
    host, user, pw, dest = os.getenv("SMTP_HOST"), os.getenv("SMTP_USER"), os.getenv("SMTP_PASS"), os.getenv("CORREO_DESTINO")
    if not (host and user and pw and dest):
        return False
    msg = MIMEText(cuerpo, "plain", "utf-8"); msg["Subject"] = asunto; msg["From"] = user; msg["To"] = dest
    with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=20) as s:
        s.starttls(); s.login(user, pw); s.sendmail(user, [dest], msg.as_string())
    return True


def enviar_telegram(cuerpo):
    tok, chat = os.getenv("TELEGRAM_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
    if not (tok and chat):
        return False
    requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", json={"chat_id": chat, "text": cuerpo}, timeout=15)
    return True


def diagnosticar(alerta):
    lab = alerta.get("labels", {})
    t0 = time.time() - 120           # ventana de evidencia: últimos 2 minutos
    loc = localizador.procedimiento_B(t0, time.time())
    resp = loc["ranking"][0] if loc["ranking"] else "no determinado"
    clave = (resp, loc["tipo"])
    if time.time() - _ultimo.get(clave, 0) < 120:
        return
    _ultimo[clave] = time.time()
    tid = loc.get("trace_id") or ""
    cuerpo = "\n".join([
        f"DIAGNÓSTICO AUTOMÁTICO  {datetime.now():%Y-%m-%d %H:%M:%S}",
        f"Alerta que lo disparó: {lab.get('alertname')} (señal: {lab.get('senal')})",
        f"Servicio responsable: {resp}   (ranking: {' > '.join(loc['ranking']) or '-'})",
        f"Tipo de falla: {loc['tipo']}",
        f"trace_id: {tid or '-'}",
        f"Evidencia: {json.dumps(loc.get('evidencia', {}), ensure_ascii=False)}",
        f"Ver tablero: {GRAFANA}/d/prototipo-observabilidad",
        f"Ver traza: {GRAFANA}/explore?schemaVersion=1&panes=%7B%22t%22:%7B%22datasource%22:%22tempo%22,%22queries%22:%5B%7B%22refId%22:%22A%22,%22queryType%22:%22traceql%22,%22query%22:%22{tid}%22%7D%5D%7D%7D" if tid else "",
    ])
    os.makedirs(os.path.dirname(ARCHIVO), exist_ok=True)
    with open(ARCHIVO, "a", encoding="utf-8") as f:
        f.write(cuerpo + "\n" + "-" * 70 + "\n")
    canales = []
    try:
        if enviar_correo(f"[Prototipo] Falla en {resp}: {loc['tipo']}", cuerpo): canales.append("correo")
    except Exception as e:
        log.error("correo falló: %s", e)
    try:
        if enviar_telegram(cuerpo): canales.append("telegram")
    except Exception as e:
        log.error("telegram falló: %s", e)
    log.info("diagnóstico enviado por %s: %s / %s", canales or ["archivo"], resp, loc["tipo"])


@app.post("/alerta")
async def alerta(req: Request):
    datos = await req.json()
    activas = [a for a in datos.get("alerts", []) if a.get("status") == "firing"]
    for a in activas[:1]:            # una alerta basta para lanzar el diagnóstico del grupo
        threading.Thread(target=diagnosticar, args=(a,), daemon=True).start()
    return {"recibidas": len(activas)}


@app.get("/salud")
def salud():
    return {"estado": "ok", "correo": bool(os.getenv("SMTP_HOST")), "telegram": bool(os.getenv("TELEGRAM_TOKEN"))}
