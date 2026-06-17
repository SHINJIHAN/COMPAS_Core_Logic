# -*- coding: utf-8 -*-
import base64
import cv2
import numpy as np
import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from core_logic.video_processor import VideoProcessor
from core_logic.lstm_inference import LSTMInference

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 전역 위치에서 모델 및 프로세서 로드 (실시간성 확보)
WEIGHTS_PATH = "weights/lstm_emotion_v1.keras"
LANDMARK_TASK = "weights/face_landmarker.task"

processor = VideoProcessor(LANDMARK_TASK)
inference = LSTMInference(WEIGHTS_PATH)

@app.websocket("/ws/emotion")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("Client connected")
    
    try:
        while True:
            # 프론트엔드로부터 base64 이미지 수신
            data = await websocket.receive_text()
            
            # Base64 디코딩
            header, encoded = data.split(",", 1)
            img_bytes = base64.b64decode(encoded)
            nparr = np.frombuffer(img_bytes, np.uint8)
            frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

            if frame is None:
                continue

            # 1. 전처리 (랜드마크 추출)
            landmarks = processor.extract_landmarks(frame)
            
            # 2. 추론 (버퍼링 및 LSTM 예측)
            emotion, confidence = inference.predict(landmarks)
            
            if emotion:
                print(f'Sending emotion probabilities: {confidence}')
                # 결과 전송
                await websocket.send_json({
                    "emotion": emotion,
                    "confidence": float(confidence),
                    "status": "success"
                })
            else:
                await websocket.send_json({
                    "status": "buffering",
                    "progress": len(inference.buffer)
                })

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"Error: {e}")
        try:
            await websocket.close()
        except:
            pass
        print("Connection closed due to error")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
