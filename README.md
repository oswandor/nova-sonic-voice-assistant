# Nova Sonic Voice Assistant (AWS Bedrock)

Aplicaci\u00f3n de chat de voz en tiempo real que conecta un frontend en Next.js con un backend en FastAPI para hablar con el modelo `amazon.nova-2-sonic-v1:0` de AWS Bedrock mediante streaming WebSocket.

## Caracter\u00edsticas
- Captura de audio del navegador con AudioWorklet, lo convierte a Int16/base64 y lo env\u00eda por WebSocket.
- Backend FastAPI que abre un stream bidireccional con Bedrock, env\u00eda configuraciones iniciales y reenv\u00eda eventos (texto y audio) al cliente.
- Reproducci\u00f3n de audio en cola en el frontend con atenuaci\u00f3n suave; UI reactiva con estados (listening/talking/thinking).
- Configuraci\u00f3n lista para desarrollo local (`ws://localhost:8000` para el backend y `http://localhost:3000` para el frontend).

## Requisitos previos
- Python 3.11+ y Node.js 18+.
- Cuenta de AWS con acceso a Bedrock y al modelo `amazon.nova-2-sonic-v1:0`.
- Variables de entorno: `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION` (no las publiques en el repositorio).

## Puesta en marcha r\u00e1pida
1) Backend (FastAPI)
```
python -m venv .venv
.venv\\Scripts\\Activate
pip install -r requirements.txt
# Exporta tus credenciales AWS de forma segura antes de correr el servidor
uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

2) Frontend (Next.js)
```
cd frontend
npm install
npm run dev
```
Abre `http://localhost:3000` y aseg\u00farate de tener el backend en `ws://localhost:8000/ws`.

## Flujo de audio y eventos
1. El navegador captura audio (16 kHz) y lo env\u00eda en base64 por WebSocket al endpoint `/ws`.
2. El backend inicia la sesi\u00f3n con Bedrock, configura texto/audio y retransmite eventos de salida al cliente.
3. El frontend parsea los eventos; encola y reproduce audio de la respuesta y muestra logs de texto en consola.
4. Env\u00eda `END_OF_SPEECH` para indicar fin de habla y permitir que Bedrock procese la petici\u00f3n.

## Notas y buenas pr\u00e1cticas
- Mant\u00e9n tus credenciales fuera del c\u00f3digo fuente; usa variables de entorno o un gestor de secretos.
- Ajusta `allow_origins` en `backend/main.py` para tu dominio cuando despliegues a producci\u00f3n.
- Si cambias el puerto/host del backend, actualiza la URL del WebSocket en `frontend/app/page.tsx`.

