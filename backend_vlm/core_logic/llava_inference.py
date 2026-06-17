
import torch
import torch.nn as nn
from transformers import AutoTokenizer, BitsAndBytesConfig, TextIteratorStreamer
from threading import Thread
import sys
import os

# facellava 모듈 참조를 위해 프로젝트 루트 추가 (필요 시 수정)
sys.path.append(r"D:\Project_COMPAS-main\Project_COMPAS-main")

from facellava.model.builder import load_pretrained_model
from facellava.mm_utils import tokenizer_image_token, get_model_name_from_path
from facellava.constants import IMAGE_TOKEN_INDEX, DEFAULT_IMAGE_TOKEN, DEFAULT_IM_START_TOKEN, DEFAULT_IM_END_TOKEN
from PIL import Image
import re
import json

class LlavaBackend:
    def __init__(self, model_path):
        self.model_path = model_path
        self.model_name = get_model_name_from_path(model_path)
        
        # 4-bit 로드 시 .to() 에러 방지 패치
        self.original_to = nn.Module.to
        def patched_to(mod, *args, **kwargs):
            if hasattr(mod, "quantization_method") or (hasattr(mod, "config") and getattr(mod.config, "quantization_config", None)):
                return mod
            return self.original_to(mod, *args, **kwargs)
        nn.Module.to = patched_to

        try:
            self.tokenizer, self.model, self.processor, _ = load_pretrained_model(
                model_path, None, self.model_name, load_4bit=True, local_files_only=True
            )
            if isinstance(self.processor, dict):
                self.image_processor = self.processor.get('image', list(self.processor.values())[0])
            else:
                self.image_processor = self.processor
        finally:
            nn.Module.to = self.original_to

    def generate_stream(self, image_pil, prompt, lstm_hint=None):
        # 전처리
        image_tensor = self.image_processor.preprocess(image_pil, return_tensors='pt')['pixel_values']
        if isinstance(image_tensor, list):
            image_tensor = [img.to(device='cuda', dtype=torch.float16) for img in image_tensor]
        else:
            image_tensor = image_tensor.to(device='cuda', dtype=torch.float16)

        if lstm_hint:
            # 문자열 중간에 줄바꿈(엔터)이 들어가지 않도록 한 줄로 작성해야 합니다.
            hint_prefix = f"[참고: 보조 지표가 '{lstm_hint}' 감정을 감지했습니다. 이에 동의하거나 반박하는 객관적 단서를 짧게 제시하세요.]\n"
            full_prompt = f"USER: {hint_prefix}{DEFAULT_IM_START_TOKEN}{DEFAULT_IMAGE_TOKEN}{DEFAULT_IM_END_TOKEN}\n{prompt} ASSISTANT:"
        else:
            full_prompt = f"USER: {DEFAULT_IM_START_TOKEN}{DEFAULT_IMAGE_TOKEN}{DEFAULT_IM_END_TOKEN}\n{prompt} ASSISTANT:"

        print(f"\n[DEBUG PROMPT]\n{full_prompt}\n[/DEBUG PROMPT]\n")
        input_ids = tokenizer_image_token(full_prompt, self.tokenizer, IMAGE_TOKEN_INDEX, return_tensors='pt').unsqueeze(0).cuda()

        # 스트리머 설정
        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        
        generate_kwargs = dict(
            input_ids=input_ids,
            images=image_tensor,
            streamer=streamer,
            do_sample=True,
            temperature=0.2,
            max_new_tokens=100,
            use_cache=True
        )

        # 백그라운드 스레드에서 생성 시작
        thread = Thread(target=self.model.generate, kwargs=generate_kwargs)
        thread.start()

        # 토큰 단위로 Yield
        for new_text in streamer:
            print(new_text, end='', flush=True)
            yield new_text

# [SYSTEM DIRECTIVE] 후처리 로직 (스트리밍 완료 후 전체 텍스트 정제 시 활용 가능)
def sanitize_json(text):
    match = re.search(r'\{[\s\S]*\}', text)
    return match.group() if match else text
