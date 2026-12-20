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

