// game.js - camera capture + upload + ws listening
const urlParams = new URLSearchParams(window.location.search);
const roomId = urlParams.get('room');
const userId = urlParams.get('user');

if (!roomId || !userId) {
  alert('Missing room/user in query. Return to lobby.');
  window.location.href = '/app/';
}

const video = document.getElementById('video');
const captureBtn = document.getElementById('captureBtn');
const flipBtn = document.getElementById('flipBtn');
const zoomIn = document.getElementById('zoomIn');
const zoomOut = document.getElementById('zoomOut');
const exitBtn = document.getElementById('exitBtn');
const timeLeftEl = document.getElementById('timeLeft');
const scoreDisplay = document.getElementById('scoreDisplay');

let stream = null;
let track = null;
let facingMode = 'environment'; // 'user' for selfie
let zoomLevel = 1;
let ws = null;
let myScore = 0;
let gameEndTs = null;

// open websocket to receive live state updates (scores, accepted images, game end)
function wsProto(){ return location.protocol==='https:' ? 'wss' : 'ws'; }
function connectWS() {
  ws = new WebSocket(`${wsProto()}://${location.host}/ws/${roomId}/${userId}`);
  ws.onmessage = ev => {
    const msg = JSON.parse(ev.data);
    if (msg.type === 'state') {
      // update my score & timer
      const me = (msg.players||[]).find(p=>p.id===userId);
      if (me) {
        myScore = me.score || 0;
        scoreDisplay.textContent = `Score: ${myScore}`;
      }
      if (msg.game && msg.game.active) {
        gameEndTs = msg.game.end_ts;
      } else {
        // game ended -> redirect to lobby after short notice
        alert('Game ended. Returning to lobby.');
        window.location.href = `/app/`;
      }
    }
    if (msg.type === 'force_exit') {
      alert('Removed: ' + (msg.reason||'removed'));
      window.location.href = '/app/';
    }
  };
  ws.onclose = ()=> setTimeout(connectWS, 1500);
}
connectWS();

// camera setup
async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: facingMode, width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false
    });
    video.srcObject = stream;
    track = stream.getVideoTracks()[0];

    // apply zoom constraints if supported
    const capabilities = track.getCapabilities ? track.getCapabilities() : {};
    if (capabilities.zoom) {
      zoomLevel = capabilities.zoom.min || 1;
    } else {
      zoomLevel = 1;
    }
  } catch (e) {
    alert('Camera access denied or not available: ' + e);
  }
}
startCamera();

// flip camera
flipBtn.addEventListener('click', async ()=> {
  // stop existing
  if (stream) {
    stream.getTracks().forEach(t => t.stop());
    stream = null; track = null;
  }
  facingMode = (facingMode === 'environment') ? 'user' : 'environment';
  await startCamera();
});

// zoom buttons (if supported)
zoomIn.addEventListener('click', ()=> {
  if (!track) return;
  const cap = track.getCapabilities ? track.getCapabilities() : {};
  if (!cap.zoom) return;
  const settings = track.getSettings();
  const max = cap.zoom.max || 3;
  const step = (cap.zoom.step || 0.1);
  let z = (settings.zoom || 1) + step;
  z = Math.min(z, max);
  track.applyConstraints({ advanced: [{ zoom: z }] }).catch(()=>{});
});
zoomOut.addEventListener('click', ()=> {
  if (!track) return;
  const cap = track.getCapabilities ? track.getCapabilities() : {};
  if (!cap.zoom) return;
  const settings = track.getSettings();
  const min = cap.zoom.min || 1;
  const step = (cap.zoom.step || 0.1);
  let z = (settings.zoom || 1) - step;
  z = Math.max(z, min);
  track.applyConstraints({ advanced: [{ zoom: z }] }).catch(()=>{});
});

// capture: take a frame, convert to blob, POST to server upload endpoint
captureBtn.addEventListener('click', async ()=> {
  if (!video || !track) return;
  captureBtn.disabled = true;
  captureBtn.innerText = 'Sending...';

  const canvas = document.createElement('canvas');
  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  const ctx = canvas.getContext('2d');
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

  canvas.toBlob(async (blob) => {
    if (!blob) {
      alert('Capture failed');
      captureBtn.disabled = false;
      captureBtn.innerText = 'Capture';
      return;
    }
    const fd = new FormData();
    fd.append('file', blob, 'capture.jpg');

    try {
      const res = await fetch(`/upload/${roomId}/${userId}`, { method: 'POST', body: fd });
      const j = await res.json();
      if (j.accepted) {
        // accepted and server broadcast will update score via WS
        captureBtn.innerText = 'Accepted!';
      } else {
        captureBtn.innerText = `Rejected: ${j.reason || ''}`;
      }
    } catch (e) {
      captureBtn.innerText = 'Upload failed';
    }
    setTimeout(()=> { captureBtn.disabled=false; captureBtn.innerText='Capture'; }, 1200);
  }, 'image/jpeg', 0.92);
});

// exit / leave
exitBtn.addEventListener('click', ()=> {
  // simply redirect to lobby (note: server still has player in room until leave endpoint or scheduled removal)
  window.location.href = `/app/`;
});

// timer update
let timerInterval = setInterval(()=> {
  if (!gameEndTs) return;
  const now = Math.floor(Date.now()/1000);
  const rem = Math.max(0, gameEndTs - now);
  const mm = String(Math.floor(rem/60)).padStart(2, '0');
  const ss = String(rem%60).padStart(2,'0');
  timeLeftEl.textContent = `${mm}:${ss}`;
  if (rem <= 0) {
    clearInterval(timerInterval);
  }
}, 500);
