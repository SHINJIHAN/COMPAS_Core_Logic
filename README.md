# 비대면 심리·감정 분석 시스템 — Production 패키지

실제 파이썬 백엔드와 통신하는 production 패키지입니다. 시연/테스트용 자산은 일절 포함되지 않습니다.
- 사용된 파인튜링 모델: https://huggingface.co/Paradigm0721/Project_COMPAS

> 백엔드 연동 전에 UI 흐름을 검증하시려면 별도의 **`frontend-test.zip`** 패키지를 사용하세요. 더미 데이터로 자동 시연이 동작합니다.

## 실행

백엔드 서버가 켜져있어야 정상 동작합니다.

```bash
python -m http.server 5500
# 브라우저: http://localhost:5500
```

또는 VS Code Live Server → `index.html` 우클릭 → "Open with Live Server"

백엔드가 켜져있지 않으면 콘솔에 WebSocket 연결 실패 로그가 뜨고 차트는 비어있게 표시됩니다.

## 폴더 구성

```
frontend/
├── index.html         진입점
├── style.css          디자인
├── main.js            UI 로직
├── real-backend.js    WebSocket + HTTP 기반 백엔드 통신
├── vendor/
│   └── chart.umd.min.js
└── README.md          이 파일
```

## 백엔드 통신 스펙

`real-backend.js` 상단 `CONFIG`에서 URL을 조정하고, 백엔드 담당자와 다음 인터페이스를 합의하세요.

### ① WebSocket — 실시간 LSTM 결과

- URL: `ws://<host>/realtime`
- **서버 → 클라**: JSON 30FPS 푸시
  ```json
  {
    "landmarks": [[0.51, 0.49], [0.52, 0.48], ...],  // 478점, 0~1 정규화
    "emotions":  { "angry": 12.3, "sad": 5.0, "happy": 8.2, "fearful": 4.1,
                   "disgust": 3.5, "surprised": 2.9, "calm": 64.0 },  // 합 100
    "frame":     12345,
    "timestamp": 1717650000000
  }
  ```
- **클라 → 서버**: 비디오 프레임 .jpg Blob 30FPS 송신 (옵션)
  `Backend.sendFrame(blob)` API가 마련되어 있음

### ② HTTP POST `/api/analyze` — Face-LLaVA 심층 분석

- 요청: `multipart/form-data`
  - `image`: 캡처 .jpg Blob
  - `trigger`: JSON 문자열 `{ "dominant": "angry", "score": 82 }`
- 응답: `{ "report": "...분석 텍스트..." }`

### ③ HTTP POST `/api/chat` — 챗봇 질의

- 요청: `{ "query": "..." }`
- 응답: `{ "answer": "..." }`

세부 필드명/URL은 `real-backend.js` 코드 내부에서 매핑 조정 가능합니다.

## 비디오 프레임 송신 (필요 시 main.js에 추가)

명세서: *"프론트엔드가 비디오 프레임을 파이썬 백엔드로 전송 (30FPS)"*

`real-backend.js`에 `Backend.sendFrame(blob)` API는 이미 만들어져 있습니다. 호출 트리거는 `main.js` `init()` 끝에 다음 한 단락을 추가하면 됩니다:

```js
setInterval(() => {
  const v = els.videoPlayer;
  if (v.paused || (!v.srcObject && !v.src)) return;
  if (!window.Backend.sendFrame) return;
  const c = document.createElement('canvas');
  c.width = 640;  // 명세서 권장: 가로 640px 이하
  c.height = c.width * (v.videoHeight / v.videoWidth || 0.5625);
  c.getContext('2d').drawImage(v, 0, 0, c.width, c.height);
  c.toBlob(b => b && window.Backend.sendFrame(b), 'image/jpeg', 0.7);
}, 33);
```

## main.js 안의 TestRunner 훅

`main.js`에는 init 직후 다음 한 줄이 있습니다:

```js
if (typeof window.TestRunner !== 'undefined' &&
    typeof window.TestRunner.onAppReady === 'function') {
  window.TestRunner.onAppReady(ctx);
}
```

production 모드에서는 `TestRunner`가 정의되지 않으므로 이 블록이 그대로 건너뛰어집니다. 시연 자동화 코드는 시연 전용 패키지(`frontend-test`)에만 존재하므로, 이 패키지의 production 동작에는 어떤 영향도 없습니다.

## 명세서 체크리스트

### Phase 1 — 화면 분할
- [x] 1920×1080 기준 60:40, 좌측 상하 60:40, 헤더 60px, 갭 16~24px

### Phase 2 — 컴포넌트
- [x] 영역 A: 입력 토글, 100MB 제한, 478 랜드마크 오버레이, 캡처+플래시
- [x] 영역 B: Chart.js 동적 꺾은선, 큐 자료구조, 8Hz 스로틀링, 70% 트리거 + 빨간 점선 + 토스트 + 10초 쿨다운
- [x] 영역 C: 썸네일, 트리거 데이터, 다크 콘솔+타자기+자동 스크롤+누적, 챗 입력

### Phase 3 — 모델 연동 대비 모듈 분리
- [x] 시연 자산은 **별도 zip 패키지** (`frontend-test.zip`)로 완전 격리
- [x] 이 production 패키지에는 시연용 코드/영상 일절 없음
- [x] `real-backend.js`만으로 백엔드 연동 가능

### 비동기/성능
- [x] C의 3~5초 분석 중에도 A/B 끊김 없음
- [x] 큐 기반 차트 (`animation: false`, `update('none')`)
- [x] 좌표 0~1 정규화 → 캔버스 픽셀 매핑
