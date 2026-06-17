
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from core_logic.llava_inference import LlavaBackend
import uvicorn
from PIL import Image
import io
import json

app = FastAPI(title="Face-LLaVA VLM Backend API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5500", "http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 모델 싱글톤 로드 (초기 구동 시 1회)
MODEL_PATH = r"D:\Project_COMPAS-main\Project_COMPAS-main\local_weights\checkpoints\FaceLLaVA-merged-epoch2"
llava = LlavaBackend(MODEL_PATH)

SYSTEM_PROMPT = (
    "당신은 미세 표정 분석가입니다. '카메라', '사진' 같은 배경 상황이나 행동은 절대 언급하지 마세요. "
    "오직 눈썹, 미간, 입꼬리의 물리적 특징만 관찰하여 감정을 객관적으로 분석하되, "
    "특수기호 없이 평문으로 1~2줄 이내의 완전히 끝맺어진 문장으로만 출력하세요."
)

@app.post("/analyze")
async def analyze_face(image: UploadFile = File(...), lstm_hint: str = Form(None)):
    # 이미지 디코딩
    image_data = await image.read()
    pil_image = Image.open(io.BytesIO(image_data)).convert('RGB')
    
    # 스트리밍 응답 제너레이터
    def response_generator():
        for token in llava.generate_stream(pil_image, SYSTEM_PROMPT, lstm_hint=lstm_hint):
            yield token

    return StreamingResponse(response_generator(), media_type="text/plain")

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)
