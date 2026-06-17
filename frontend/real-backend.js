  const CONFIG = {
    HTTP_BASE: 'http://127.0.0.1:8080',
    WS_URL: 'ws://127.0.0.1:8000/ws/emotion',
    ANALYZE_PATH: '/analyze',
    CHAT_PATH: '/chat',
    WS_RECONNECT_DELAY_MS: 2000,
  };

  const EMOTIONS = ['angry', 'sad', 'happy', 'fearful', 'disgust', 'surprised', 'calm'];
  let onDataReceived = null;
  export function setBackendCallback(callback) {
    onDataReceived = callback;
  }


  let ws = null;
  let streamHandlers = null;
  let reconnectTimer = null;
  let shouldStream = false;
  let captureInterval = null;

  const offscreenCanvas = document.createElement('canvas');
  const offscreenCtx = offscreenCanvas.getContext('2d');

  function openWebSocket() {
    if (ws && ws.readyState !== WebSocket.CLOSED) return;
    ws = new WebSocket(CONFIG.WS_URL);
    ws.onopen = () => console.log('[Backend] WebSocket Connected');
    
    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        const frameData = {
          landmarks: data.landmarks || [],
          emotions: data.emotions || {
              angry: data.emotion === 'angry' ? data.confidence * 100 : 0,
              sad: data.emotion === 'sad' ? data.confidence * 100 : 0,
              happy: data.emotion === 'happy' ? data.confidence * 100 : 0,
              fearful: data.emotion === 'fearful' ? data.confidence * 100 : 0,
              disgust: data.emotion === 'disgust' ? data.confidence * 100 : 0,
              surprised: data.emotion === 'surprised' ? data.confidence * 100 : 0,
              calm: data.emotion === 'calm' ? data.confidence * 100 : 0,
          },
          frame: data.frame || 0,
          timestamp: Date.now(),
        };

        // 데이터가 정상적으로 조립되면 main.js로 넘겨줍니다.
        if (onDataReceived) onDataReceived(frameData);
        
      } catch (err) { 
        console.warn('[Backend] Parse error:', err); 
      }
    };

    ws.onclose = () => {
      console.log('[Backend] WebSocket Closed');
      if (shouldStream) reconnectTimer = setTimeout(openWebSocket, CONFIG.WS_RECONNECT_DELAY_MS);
    };
  }

  function sendFrame(source) {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;
    if (!source) return;

    offscreenCanvas.width = 640;
    offscreenCanvas.height = (source.videoHeight / source.videoWidth) * 640 || 480;
    offscreenCtx.drawImage(source, 0, 0, offscreenCanvas.width, offscreenCanvas.height);

    const dataUrl = offscreenCanvas.toDataURL('image/jpeg', 0.7);
    ws.send(dataUrl);
  }

  const Backend = {
    MODE: 'real',
    EMOTIONS,
    startRealtimeStream(handlers, videoEl) {
      streamHandlers = handlers;
      shouldStream = true;
      openWebSocket();
      if (videoEl) {
        captureInterval = setInterval(() => {
          if (videoEl.readyState >= 2) sendFrame(videoEl);
        }, 100); // 10Hz
      }
    },
    stopRealtimeStream() {
      shouldStream = false;
      streamHandlers = null;
      if (reconnectTimer) clearTimeout(reconnectTimer);
      if (captureInterval) clearInterval(captureInterval);
      if (ws) ws.close();
    },
    async requestDeepAnalysis(payload, onChunk) {
      const fd = new FormData();
      let blob = payload.imageBlob;
      if (!blob && payload.video) {
        offscreenCanvas.width = payload.video.videoWidth;
        offscreenCanvas.height = payload.video.videoHeight;
        offscreenCtx.drawImage(payload.video, 0, 0);
        blob = await new Promise(r => offscreenCanvas.toBlob(r, 'image/jpeg', 0.9));
      }
      
      // lstm_hint 추출 로직
      let lstm_hint = "";
      if (payload.triggerData && payload.triggerData.dominant) {
        lstm_hint = payload.triggerData.dominant;
      } else if (payload.emotions) {
        lstm_hint = Object.entries(payload.emotions).reduce((a, b) => (a[1] > b[1] ? a : b))[0];
      }
      if (lstm_hint) fd.append('lstm_hint', lstm_hint);
      fd.append('image', blob, 'capture.jpg');
      
      const response = await fetch(CONFIG.HTTP_BASE + CONFIG.ANALYZE_PATH, { method: 'POST', body: fd });
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let fullText = '';
      
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        const chunk = decoder.decode(value, { stream: true });
        console.log("[Network] 수신된 청크:", chunk);
        fullText += chunk;
        if (typeof onChunk === 'function') onChunk(chunk);
      }
      return { report: fullText };
    },
    async requestChatQuery(query) {
        return { answer: 'VLM Backend does not support chat yet.' };
    }
  };

  
  export function startRealtimeStream(handlers, videoEl) {
    return Backend.startRealtimeStream(handlers, videoEl);
  }

  export { Backend };

  window.Backend = Backend;
  console.log('[Backend] real-backend.js loaded (Real Mode)');
