    hora_ve = datetime.now(ZoneInfo("America/Caracas")).strftime("%d/%m/%Y %I:%M %p")
    hora_es = datetime.now(ZoneInfo("Europe/Madrid")).strftime("%d/%m/%Y %I:%M %p")
```[cite: 9]

En Render (que corre sobre un contenedor Linux ligero), **`ZoneInfo` no encuentra las zonas horarias** si no está instalado el paquete `tzdata`, o si faltó indentación/importación. Además, la **línea 101** del final muestra que también quedó un espacio o un `return` huérfano fuera de lugar (`return construir_respuesta("Hasta luego.", terminar_sesion=True)`).

Para que no dependas de `tzdata` ni de `ZoneInfo` en Render, lo más limpio y seguro es usar **`timezone(timedelta(...))`** (que viene 100% nativo en Python y nunca falla en Render):
* Venezuela (Caracas): `UTC-4` todo el año.
* España (Madrid): `UTC+1` en invierno (y `UTC+2` en verano).

### Cómo arreglarlo en 1 minuto

En GitHub, abre `main.py`, pulsa el lápiz (**Edit this file**) y reemplaza todo por este código:

```python
import os
from datetime import datetime, timedelta, timezone
import requests
from fastapi import FastAPI, Request

app = FastAPI()

# Render nos dará esta variable de forma segura
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"

def consultar_gemini(pregunta: str) -> str:
    if not GEMINI_API_KEY:
        print("ERROR GEMINI: GEMINI_API_KEY está vacía en Render", flush=True)
        return "Falta configurar la clave de API de Gemini en el servidor."
    
    ahora_utc = datetime.now(timezone.utc)
    hora_ve = (ahora_utc - timedelta(hours=4)).strftime("%d/%m/%Y %I:%M %p")
    hora_es = (ahora_utc + timedelta(hours=1)).strftime("%d/%m/%Y %I:%M %p")

    headers = {"Content-Type": "application/json"}
    prompt = (
        f"Información actual en tiempo real: en Venezuela (Caracas) son las {hora_ve} "
        f"y en Madrid (España) son las {hora_es}. "
        "Usa estos datos si te preguntan la hora o la fecha. "
        "Responde de forma breve, clara y directa en español (máximo 3 o 4 oraciones), "
        "sin usar asteriscos, viñetas ni emojis, ya que tu respuesta será leída en voz alta "
        f"por un altavoz inteligente. Pregunta: {pregunta}"
    )
    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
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
            "Hola, estás conectado con Gemini. ¿Qué me quieres preguntar?",
            "¿Sigues ahí? Dime tu pregunta."
        )

    elif req_type == "IntentRequest":
        intent = req.get("intent", {})
        intent_name = intent.get("name")

        if intent_name == "ChatIntent":
            slots = intent.get("slots", {})
            query = slots.get("query", {}).get("value")
            if not query:
                return construir_respuesta(
                    "No entendí bien tu pregunta, ¿puedes repetirla?",
                    "Dime qué deseas consultar."
                )
            respuesta = consultar_gemini(query)
            return construir_respuesta(respuesta, "¿Quieres preguntar algo más?")

        elif intent_name == "AMAZON.HelpIntent":
            return construir_respuesta(
                "Puedes hacerme cualquier pregunta y la responderé usando Gemini. ¿Qué deseas saber?",
                "¿Qué deseas saber?"
            )

        elif intent_name in ("AMAZON.CancelIntent", "AMAZON.StopIntent"):
            return construir_respuesta("¡Hasta luego!", terminar_sesion=True)

    elif req_type == "SessionEndedRequest":
        return construir_respuesta("Hasta luego.", terminar_sesion=True)

    return construir_respuesta("No supe cómo procesar eso. Intenta de nuevo.", "¿Qué me quieres preguntar?")

