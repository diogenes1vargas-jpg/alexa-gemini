import os
from datetime import datetime, timedelta, timezone
import requests
from fastapi import FastAPI, Request

app = FastAPI()

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"


def consultar_gemini(pregunta: str) -> str:
    if not GEMINI_API_KEY:
        print("ERROR GEMINI: GEMINI_API_KEY esta vacia en Render", flush=True)
        return "Falta configurar la clave de API de Gemini en el servidor."

    ahora_utc = datetime.now(timezone.utc)
    hora_ve = (ahora_utc - timedelta(hours=4)).strftime("%d/%m/%Y %I:%M %p")
    hora_es = (ahora_utc + timedelta(hours=1)).strftime("%d/%m/%Y %I:%M %p")

    headers = {"Content-Type": "application/json"}
    prompt = (
        f"Informacion actual en tiempo real: en Venezuela (Caracas) son las {hora_ve} "
        f"y en Madrid (Espana) son las {hora_es}. "
        "Usa estos datos si te preguntan la hora o la fecha, y usa la busqueda de Google "
        "cuando necesites informacion reciente o en vivo de internet. "
        "Responde de forma breve, clara y directa en espanol (maximo 3 o 4 oraciones), "
        "sin usar asteriscos, vinetas ni emojis, ya que tu respuesta sera leida en voz alta "
        f"por un altavoz inteligente. Pregunta: {pregunta}"
    )
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "tools": [{
            "google_search": {}
        }]
    }
    try:
        response = requests.post(GEMINI_URL, headers=headers, json=payload, timeout=7)
        if not response.ok:
            print(f"ERROR GEMINI HTTP {response.status_code}: {response.text}", flush=True)
            return "Lo siento, tuve un problema al conectar con Gemini en este momento."
        data = response.json()
        texto = data["candidates"][0]["content"]["parts"][0]["text"]
        return texto.replace("*", "").replace("#", "").strip()
    except Exception as e:
        print(f"ERROR GEMINI EXCEPCION: {repr(e)}", flush=True)
        return "Lo siento, tuve un problema al conectar con Gemini en este momento."


def construir_respuesta(texto: str, reprompt: str = None, terminar_sesion: bool = False):
    response_body = {
        "outputSpeech": {
            "type": "PlainText",
            "text": texto
        },
        "shouldEndSession": terminar_sesion
    }
    if reprompt and not terminar_sesion:
        response_body["reprompt"] = {
            "outputSpeech": {
                "type": "PlainText",
                "text": reprompt
            }
        }
    return {
        "version": "1.0",
        "response": response_body
    }


@app.get("/")
def health_check():
    return {"status": "ok", "message": "Servidor Alexa-Gemini funcionando"}


@app.post("/alexa")
async def alexa_webhook(request: Request):
    body = await request.json()
    req = body.get("request", {})
    req_type = req.get("type")

    if req_type == "LaunchRequest":
        return construir_respuesta(
            "Hola, estas conectado con Gemini. Que me quieres preguntar?",
            "Sigues ahi? Dime tu pregunta."
        )

    elif req_type == "IntentRequest":
        intent = req.get("intent", {})
        intent_name = intent.get("name")

        if intent_name == "ChatIntent":
            slots = intent.get("slots", {})
            query = slots.get("query", {}).get("value")
            if not query:
                return construir_respuesta(
                    "No entendi bien tu pregunta, puedes repetirla?",
                    "Dime que deseas consultar."
                )
            respuesta = consultar_gemini(query)
            return construir_respuesta(respuesta, "Quieres preguntar algo mas?")

        elif intent_name == "AMAZON.HelpIntent":
            return construir_respuesta(
                "Puedes hacerme cualquier pregunta y la respondere usando Gemini. Que deseas saber?",
                "Que deseas saber?"
            )

        elif intent_name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
            return construir_respuesta("Hasta luego.", terminar_sesion=True)

    elif req_type == "SessionEndedRequest":
        return construir_respuesta("Hasta luego.", terminar_sesion=True)

    return construir_respuesta("No supe como procesar eso. Intenta de nuevo.", "Que me quieres preguntar?")

