import os
import json
import random
from PIL import Image
from core_logic.llava_inference import LlavaBackend
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.metrics import confusion_matrix
import pandas as pd

import matplotlib.pyplot as plt
import seaborn as sns

# --- 한글 폰트 깨짐 방지 설정 (Windows 기준) ---
plt.rcParams['font.family'] = 'Malgun Gothic'
plt.rcParams['axes.unicode_minus'] = False
# ---------------------------------------------

# 1. 설정
BASE_DIR = r"D:\COMPAS_Core_Logic\backend_vlm"
# 이미지가 실제로 있는 경로 추가
IMAGE_DIR = r"D:\Project_COMPAS-main\Project_COMPAS-main\final_dataset" 
MODEL_PATH = r"D:\Project_COMPAS-main\Project_COMPAS-main\local_weights\checkpoints\FaceLLaVA-merged-epoch2"
TARGET_CLASSES = ["행복", "중립", "비애"]

# 2. 모델 로드 (당신이 쓰던 그 모델입니다)
print("🚀 모델 로딩 중...")
llava = LlavaBackend(MODEL_PATH)
print("✅ 로딩 완료.")

def get_emotion_from_text(text):
    """모델의 응답 텍스트에서 감정을 키워드로 찾아내는 함수"""
    text = text.replace(" ", "")
    if "행복" in text: return "행복"
    if "중립" in text: return "중립"
    if "비애" in text or "슬픔" in text or "우울" in text: return "비애"
    return "분석실패"

def run_evaluation():
    # 300장 샘플링 (JSON 정답지 로드)
    with open(os.path.join(BASE_DIR, "llava_instruction_dataset.json"), 'r', encoding='utf-8') as f:
        full_data = json.load(f)
    
    # 클래스별 100장씩 샘플링
    samples = []
    emotion_map = {cls: [] for cls in TARGET_CLASSES}
    for item in full_data:
        # 정답지에서 감정 추출
        gt = json.loads(item["conversations"][1]["value"]).get("primary_emotion", "").replace("중립적", "중립")
        if gt in emotion_map: emotion_map[gt].append(item)
    
    for cls in TARGET_CLASSES:
        samples.extend(random.sample(emotion_map[cls], min(100, len(emotion_map[cls]))))

# 추론 수행
    results = {}
    print(f"\n--- 총 {len(samples)}장 추론 시작 ---")
    for i, item in enumerate(samples):
        # BASE_DIR 대신 IMAGE_DIR을 사용하여 경로를 합칩니다.
        img_path = os.path.join(IMAGE_DIR, item["image"]) 
        
        # 경로가 없을 때 조용히 넘어가지 않고 에러를 출력합니다!
        if not os.path.exists(img_path): 
            print(f"❌ [경로 오류] 이미지를 찾을 수 없습니다: {img_path}")
            continue
        
        pil_image = Image.open(img_path).convert('RGB')
        
        # 🔥 [필수 수정] 매 이미지마다 응답을 저장할 변수를 반드시 초기화해야 합니다!
        full_response = "" 
        
        # 프롬프트를 매우 강력하고 명확하게 수정
        eval_prompt = "당신은 감정 분류기입니다. 주어진 사진의 감정을 오직 '행복', '중립', '비애' 3가지 중 하나로만 대답하세요. 부연 설명이나 다른 단어는 절대 출력하지 마세요."
        for token in llava.generate_stream(pil_image, eval_prompt):
            full_response += token
        
        pred = get_emotion_from_text(full_response)
        results[item["image"]] = pred
        print(f"[{i+1}/{len(samples)}] {item['image']} -> {pred}")
        
    # 결과 평가
    y_true, y_pred = [], []
    for item in samples:
        gt = json.loads(item["conversations"][1]["value"]).get("primary_emotion", "").replace("중립적", "중립")
        pred = results.get(item["image"], "분석실패")
        if gt in TARGET_CLASSES and pred in TARGET_CLASSES:
            y_true.append(gt); y_pred.append(pred)

    # 시각화
    cm = confusion_matrix(y_true, y_pred, labels=TARGET_CLASSES)
    plt.figure(figsize=(8,6))
    sns.heatmap(pd.DataFrame(cm, index=TARGET_CLASSES, columns=TARGET_CLASSES), annot=True, fmt='d', cmap='Blues')
    plt.title('Face-LLaVA Quantized 4-bit Confusion Matrix')
    plt.savefig("final_matrix.png")
    print("\n🎉 완료! final_matrix.png가 저장되었습니다.")

if __name__ == "__main__":
    run_evaluation()