import os
import asyncio
import base64
import json
import uuid
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from aws_sdk_bedrock_runtime.client import BedrockRuntimeClient, InvokeModelWithBidirectionalStreamOperationInput
from aws_sdk_bedrock_runtime.models import InvokeModelWithBidirectionalStreamInputChunk, BidirectionalInputPayloadPart
from aws_sdk_bedrock_runtime.config import Config
from smithy_aws_core.identity.environment import EnvironmentCredentialsResolver

# Debug: Check environment variables
print("🔍 Checking AWS Environment Variables:")
print(f"AWS_ACCESS_KEY_ID: {'Set' if os.environ.get('AWS_ACCESS_KEY_ID') else 'Not Set'}")
print(f"AWS_SECRET_ACCESS_KEY: {'Set' if os.environ.get('AWS_SECRET_ACCESS_KEY') else 'Not Set'}")
print(f"AWS_REGION: {os.environ.get('AWS_REGION', 'Not Set')}")

app = FastAPI()

# Configurar CORS para permitir conexiones desde tu sitio web
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción cambia esto por tu dominio real
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class BedrockBridge:
    def __init__(self, websocket: WebSocket, region='us-east-1'):
        self.websocket = websocket
        self.region = region
        self.client = None
        self.stream = None
        self.prompt_name = str(uuid.uuid4())
        self.content_name = str(uuid.uuid4())
        self.audio_content_name = str(uuid.uuid4())

    async def initialize(self):
        print("🚀 Initializing BedrockBridge...")
        try:
            config = Config(
                endpoint_uri=f"https://bedrock-runtime.{self.region}.amazonaws.com",
                region=self.region,
                aws_credentials_identity_resolver=EnvironmentCredentialsResolver(),
            )
            print("🔑 Config created, creating client...")
            self.client = BedrockRuntimeClient(config=config)
            print("🤖 Client created, invoking model stream...")
            
            # Iniciar el stream con Bedrock
            self.stream = await self.client.invoke_model_with_bidirectional_stream(
                InvokeModelWithBidirectionalStreamOperationInput(model_id='amazon.nova-2-sonic-v1:0')
            )
            print("🌊 Stream established, sending initial config...")
            
            # Enviar configuraciones iniciales (Session, Prompt, System Prompt)
            # NOTA: He resumido el JSON para brevedad, aquí irían tus eventos de sessionStart, promptStart, etc.
            # Es crucial enviar la configuración inicial antes de enviar audio.
            await self._send_initial_config()
            print("✅ Initial config sent")
        except Exception as e:
            print(f"❌ Error in initialize: {e}")
            raise e

    async def _send_bedrock_event(self, event_json):
        # Parse to get event type for logging
        try:
            parsed = json.loads(event_json)
            event_type = list(parsed.get('event', {}).keys())[0] if parsed.get('event') else 'unknown'
            print(f"➡️ Sending {event_type} event to Bedrock")
        except:
            print(f"➡️ Sending event to Bedrock (parse failed)")
        
        event = InvokeModelWithBidirectionalStreamInputChunk(
            value=BidirectionalInputPayloadPart(bytes_=event_json.encode('utf-8'))
        )
        await self.stream.input_stream.send(event)

    async def _send_initial_config(self):
        # Send session start event
        session_start = '''
        {
          "event": {
            "sessionStart": {
              "inferenceConfiguration": {
                "maxTokens": 1024,
                "topP": 0.9,
                "temperature": 0.7
              }
            }
          }
        }
        '''
        await self._send_bedrock_event(session_start)
        
        # Send prompt start event
        prompt_start = f'''
        {{
          "event": {{
            "promptStart": {{
              "promptName": "{self.prompt_name}",
              "textOutputConfiguration": {{
                "mediaType": "text/plain"
              }},
              "audioOutputConfiguration": {{
                "mediaType": "audio/lpcm",
                "sampleRateHertz": 24000,
                "sampleSizeBits": 16,
                "channelCount": 1,
                "voiceId": "matthew",
                "encoding": "base64",
                "audioType": "SPEECH"
              }}
            }}
          }}
        }}
        '''
        await self._send_bedrock_event(prompt_start)
        
        # Send system prompt
        text_content_start = f'''
        {{
            "event": {{
                "contentStart": {{
                    "promptName": "{self.prompt_name}",
                    "contentName": "{self.content_name}",
                    "type": "TEXT",
                    "interactive": false,
                    "role": "SYSTEM",
                    "textInputConfiguration": {{
                        "mediaType": "text/plain"
                    }}
                }}
            }}
        }}
        '''
        await self._send_bedrock_event(text_content_start)
        
        system_prompt = "You are a warm, professional, and helpful male AI assistant. Give accurate answers that sound natural, direct, and human. Start by answering the user's question clearly in 1–2 sentences. Then, expand only enough to make the answer understandable, staying within 3–5 short sentences total. Avoid sounding like a lecture or essay."
        
        text_input = f'''
        {{
            "event": {{
                "textInput": {{
                    "promptName": "{self.prompt_name}",
                    "contentName": "{self.content_name}",
                    "content": "{system_prompt}"
                }}
            }}
        }}
        '''
        await self._send_bedrock_event(text_input)
        
        text_content_end = f'''
        {{
            "event": {{
                "contentEnd": {{
                    "promptName": "{self.prompt_name}",
                    "contentName": "{self.content_name}"
                }}
            }}
        }}
        '''
        await self._send_bedrock_event(text_content_end)
        
        # Content start for audio input
        audio_start = f'''
        {{
            "event": {{
                "contentStart": {{
                    "promptName": "{self.prompt_name}",
                    "contentName": "{self.audio_content_name}",
                    "type": "AUDIO",
                    "interactive": true,
                    "role": "USER",
                    "audioInputConfiguration": {{
                        "mediaType": "audio/lpcm",
                        "sampleRateHertz": 16000,
                        "sampleSizeBits": 16,
                        "channelCount": 1,
                        "audioType": "SPEECH",
                        "encoding": "base64"
                    }}
                }}
            }}
        }}
        '''
        await self._send_bedrock_event(audio_start)

    async def process_incoming_audio(self, audio_b64):
        """Recibe audio del navegador y lo manda a Bedrock"""
        audio_event = f'''
        {{
            "event": {{
                "audioInput": {{
                    "promptName": "{self.prompt_name}",
                    "contentName": "{self.audio_content_name}",
                    "content": "{audio_b64}"
                }}
            }}
        }}
        '''
        await self._send_bedrock_event(audio_event)

    async def process_bedrock_responses(self):
        """Lee de Bedrock y manda al navegador"""
        try:
            print("🔄 Waiting for Bedrock output stream...")
            # Esperar a que el output stream esté disponible
            output = await self.stream.await_output()
            # output es una tupla (metadata, stream)
            _, stream = output
            print("✅ Bedrock output stream ready, listening for events...")
            
            event_count = 0
            # Iterar sobre el stream de eventos asíncronamente
            async for result in stream:
                event_count += 1
                if result.value and result.value.bytes_:
                    response_data = result.value.bytes_.decode("utf-8")
                    print(f"📨 Event #{event_count} from Bedrock: {response_data[:200]}...")
                    # Envías el JSON crudo al frontend
                    await self.websocket.send_text(response_data)
                    print(f"✅ Sent event #{event_count} to frontend")
                elif result.unknown:
                    print(f"❓ Unknown event received: {result}")
            
            print("🏁 Bedrock stream ended")
                    
        except Exception as e:
            print(f"❌ Error in process_bedrock_responses: {e}")
            import traceback
            traceback.print_exc()

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("✅ WebSocket connection accepted")
    bridge = BedrockBridge(websocket)
    
    try:
        await bridge.initialize()
        print("✅ Bedrock bridge initialized")
        
        # Tarea para leer respuestas de Bedrock y enviarlas al WS
        receive_task = asyncio.create_task(bridge.process_bedrock_responses())
        
        # Variables para controlar el flujo de audio
        last_audio_time = asyncio.get_event_loop().time()
        silence_timeout = 2.0  # segundos de silencio antes de cerrar el contenido
        
        # Bucle principal: Leer del WS (navegador) y enviar a Bedrock
        try:
            while True:
                try:
                    # Esperar audio con timeout
                    data = await asyncio.wait_for(
                        websocket.receive_text(), 
                        timeout=silence_timeout
                    )
                    
                    if data == "END_OF_SPEECH":
                        print("🛑 Received manual end of speech signal")
                        # Forzar el cierre del contenido lanzando TimeoutError (o manejándolo directamente)
                        raise asyncio.TimeoutError

                    print(f"📥 Received audio chunk: {len(data)} bytes")
                    await bridge.process_incoming_audio(data)
                    last_audio_time = asyncio.get_event_loop().time()
                    
                except asyncio.TimeoutError:
                    # Si pasa el timeout sin recibir audio, cerrar el contenido
                    print("⏱️ Silence timeout - closing audio content")
                    
                    # Enviar contentEnd para que Bedrock procese
                    content_end = f'''
                    {{
                        "event": {{
                            "contentEnd": {{
                                "promptName": "{bridge.prompt_name}",
                                "contentName": "{bridge.audio_content_name}"
                            }}
                        }}
                    }}
                    '''
                    await bridge._send_bedrock_event(content_end)
                    print("✅ Audio content closed, waiting for Bedrock response...")
                    
                    # Esperar más audio (nueva entrada del usuario)
                    # Reabrir el contenido de audio
                    bridge.audio_content_name = str(uuid.uuid4())
                    audio_start = f'''
                    {{
                        "event": {{
                            "contentStart": {{
                                "promptName": "{bridge.prompt_name}",
                                "contentName": "{bridge.audio_content_name}",
                                "type": "AUDIO",
                                "interactive": true,
                                "role": "USER",
                                "audioInputConfiguration": {{
                                    "mediaType": "audio/lpcm",
                                    "sampleRateHertz": 16000,
                                    "sampleSizeBits": 16,
                                    "channelCount": 1,
                                    "audioType": "SPEECH",
                                    "encoding": "base64"
                                }}
                            }}
                        }}
                    }}
                    '''
                    await bridge._send_bedrock_event(audio_start)
                    print("🔄 New audio content started")
                    
        except WebSocketDisconnect:
            print("❌ Client disconnected while receiving")
        finally:
            # Esperar a que termine de procesar respuestas
            print("⏳ Waiting for receive_task to finish...")
            try:
                await asyncio.wait_for(receive_task, timeout=5.0)
            except asyncio.TimeoutError:
                print("⚠️ Receive task timeout, cancelling...")
                receive_task.cancel()
            
    except WebSocketDisconnect:
        print("❌ WebSocket disconnected")
    except Exception as e:
        print(f"❌ Error in websocket_endpoint: {e}")
        import traceback
        traceback.print_exc()
    finally:
        print("🧹 Cleaning up WebSocket connection")