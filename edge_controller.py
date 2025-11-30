import requests
from flask import Flask, jsonify
from threading import Thread
import time
import json

import utils.transport
import utils.session
app = Flask(__name__)

# --- CONFIGURACIÓN ---
PARKING_SPACE_CODE = ""
# URL del backend central
BACKEND_URL = f""

# !!! TOKEN DE AUTORIZACIÓN (¡Actualizado para incluir el token!) !!!
BEARER_TOKEN = ""

# Encabezados HTTP requeridos
HEADERS = {
    "Authorization": f"Bearer {BEARER_TOKEN}",
    "Accept": "application/json"
}

# Estado global que la API local (Edge) servirá al ESP32
global_db_status = "available" # Estado inicial

# --- LÓGICA DE POLLING (SE EJECUTA EN UN HILO SEPARADO) ---
def poll_backend_status():
    """Consulta periódicamente el estado del Backend central, incluyendo el token."""
    global global_db_status
    print("Iniciando polling del Backend...")
    while True:
        try:
            # 1. Realizar GET al backend central, ahora con los HEADERS
            response = requests.get(BACKEND_URL, headers=HEADERS, timeout=3)
            
            # Verificar si la respuesta es exitosa (código 200) o no autorizada (401)
            response.raise_for_status() 
            
            data = response.json()
            new_status = data.get("status", "error")

            if new_status in ["available", "reserved"]:
                global_db_status = new_status
                print(f"[{time.strftime('%H:%M:%S')}] Backend actualizado. Estado: {global_db_status}")
            else:
                print(f"[{time.strftime('%H:%M:%S')}] Estado desconocido del Backend: {new_status}")

        except requests.exceptions.HTTPError as e:
            # Manejo específico si el token es inválido (Error 401)
            if response.status_code == 401:
                print(f"[{time.strftime('%H:%M:%S')}] ERROR 401: Token Bearer no válido o expirado. ¡Actualiza el token!")
                global_db_status = "error_auth" # Estado de fallo de autenticación
            else:
                print(f"[{time.strftime('%H:%M:%S')}] ERROR HTTP: {e}")
                
        except requests.exceptions.RequestException as e:
            # Deja el estado anterior si hay un error de conexión (timeout, DNS, etc.)
            print(f"[{time.strftime('%H:%M:%S')}] ERROR de conexión con el Backend: {e}")
            
        time.sleep(5) # Consulta cada 5 segundos

# --- ENDPOINT DE LA API LOCAL (Para que el ESP32 consulte) ---
@app.route('/color', methods=['GET'])
def get_color_command():
    """Endpoint llamado por el ESP32 para obtener el comando de color."""
    
    # 2. Devolver el estado más reciente del Backend
    if global_db_status == "available":
        color_code = "GREEN"
    elif global_db_status == "reserved":
        color_code = "BLUE"
    else:
        # Fallback de seguridad/error (ej: 'error_auth' o 'error_conn')
        color_code = "RED" 
        
    return jsonify({'status': global_db_status, 'color': color_code})

if __name__ == '__main__':
    # Inicia el polling del backend en un hilo separado
    polling_thread = Thread(target=poll_backend_status)
    polling_thread.daemon = True
    polling_thread.start()
    
    # Inicia el servidor Flask, accesible por el ESP32 en el puerto 5000
    print(f"Edge API lista en el puerto 5000.")
    app.run(host='0.0.0.0', port=5000)