# -*- coding: utf-8 -*-
import cv2
import numpy as np
import mediapipe as mp
from mediapipe.tasks import python as mp_python
from mediapipe.tasks.python import vision as mp_vision

class VideoProcessor:
    def __init__(self, model_path):
        with open(model_path, 'rb') as f:
            model_buffer = f.read()
        
        options = mp_vision.FaceLandmarkerOptions(
            base_options=mp_python.BaseOptions(model_asset_buffer=model_buffer),
            running_mode=mp_vision.RunningMode.IMAGE,
            num_faces=1,
            min_face_detection_confidence=0.5,
            min_face_presence_confidence=0.5
        )
        self.landmarker = mp_vision.FaceLandmarker.create_from_options(options)

    def extract_landmarks(self, frame):
        """
        이미지 프레임에서 478개 랜드마크 (x, y, z) 추출
        반환: (1434,) numpy array or None
        """
        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_frame)
        
        result = self.landmarker.detect(mp_image)
        
        if not result.face_landmarks:
            return None
            
        landmarks = result.face_landmarks[0]
        # (478, 3) 형태로 변환 후 평탄화 (1434,)
        arr = np.array([[lm.x, lm.y, lm.z] for lm in landmarks], dtype=np.float32)
        return arr.flatten()

    def __del__(self):
        if hasattr(self, 'landmarker'):
            self.landmarker.close()
