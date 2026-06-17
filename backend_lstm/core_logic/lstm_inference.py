# -*- coding: utf-8 -*-
import numpy as np
import tensorflow as tf
from collections import deque

class LSTMInference:
    def __init__(self, model_path, sequence_length=90):
        self.model = tf.keras.models.load_model(model_path)
        self.sequence_length = sequence_length
        # 큐를 이용한 시퀀스 버퍼링
        self.buffer = deque()
        self.num_landmarks = 478
        self.classes = ['angry', 'calm', 'disgust', 'fearful', 'happy', 'neutral', 'sad', 'surprised']

    def normalize(self, sequence_arr):
        """
        학습 시 사용한 3D 정규화 로직 적용 (Nose-tip centering + Eye-dist scaling)
        sequence_arr: (T, 1434)
        """
        T = sequence_arr.shape[0]
        X = sequence_arr.reshape(T, self.num_landmarks, 3)

        # 1. 코끝(Index 1) 기준 평행이동
        nose = X[:, 1:2, :]
        X = X - nose

        # 2. 양쪽 눈(33, 263) 거리 기준 스케일링
        eye_r = X[:, 33, :3]
        eye_l = X[:, 263, :3]
        eye_dist = np.linalg.norm(eye_r - eye_l, axis=-1)
        eye_dist = np.maximum(eye_dist, 1e-6)[:, None, None]
        X = X / eye_dist

        return X.reshape(1, T, self.num_landmarks * 3).astype(np.float32)

    def predict(self, landmarks):
        """
        새로운 랜드마크를 버퍼에 넣고, 버퍼가 찼을 때 추론 수행
        """
        if landmarks is not None:
            if len(self.buffer) >= self.sequence_length:
                self.buffer.popleft()
            self.buffer.append(landmarks)
        else:
            # 랜드마크 검출 실패 시 보간 (마지막 데이터 복제)
            if len(self.buffer) > 0:
                self.buffer.append(self.buffer[-1])
        
        if len(self.buffer) < self.sequence_length:
            return None, None # 버퍼가 아직 차지 않음

        # 추론용 데이터 준비
        input_seq = np.array(list(self.buffer))
        norm_seq = self.normalize(input_seq)
        
        preds = self.model.predict(norm_seq, verbose=0)[0]
        idx = np.argmax(preds)
        
        return self.classes[idx], preds[idx]
