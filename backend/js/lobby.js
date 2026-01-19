// lobby.js - minimal readable lobby code
const createBtn = document.getElementById('createBtn');
const joinBtn = document.getElementById('joinBtn');
const joinInput = document.getElementById('joinInput');
const nameInput = document.getElementById('nameInput');

const waitingRoom = document.getElementById('waitingRoom');
const mainMenu = document.getElementById('mainMenu');
const roomCode = document.getElementById('roomCode');
const playerName = document.getElementById('playerName');
const meName = document.getElementById('meName');
const playersList = document.getElementById('playersList');
const readyBtn = document.getElementById('readyBtn');
const startBtn = document.getElementById('startBtn');
const leaveBtn = document.getElementById('leaveBtn');

let roomId = null;
let userId = null;
let ws = null;
let localReady = false;
let isHost = false;
let reconnecting = false;

function showMain(){ mainMenu.classList.remove('hidden'); waitingRoom.classList.add('hidden'); }
function showWaiting(){ mainMenu.classList.add('hidden'); waitingRoom.classList.remove('hidden'); }

function persist() {
  if (roomId && userId) {
    sessionStorage.setItem('rid', roomId);
    sessionStorage.setItem('uid', userId);
  }
}
function clearPersist(){ sessionStorage.removeItem('rid'); sessionStorage.removeItem('uid'); }

function wsProto(){ return location.protocol === 'https:' ? 'wss' : 'ws'; }

function connectWS() {
  if (!roomId || !userId) {
    const sR = sessionStorage.getItem('rid');
    const sU = sessionStorage.getItem('uid');
    if (sR && sU) { roomId = sR; userId = sU; } else { doLocalLeave(); return; }
  }
  if (ws && ws.readyState === WebSocket.OPEN) return;
  ws = new WebSocket(`${wsProto()}://${location.host}/ws/${roomId}/${userId}`);
  ws.onopen = () => {
    reconnecting = false;
    const nm = (playerName.value || '').trim();
    if (nm) ws.send(JSON.stringify({type:'name_update', name: nm}));
    if (localReady) ws.send(JSON.stringify({type:'ready', value:true}));
  };
  ws.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === 'state') {
      roomCode.textContent = msg.room_id || roomId;
      playersList.innerHTML = '';
      (msg.players || []).forEach(p => {
        const el = document.createElement('div');
        el.className = 'flex items-center justify-between p-2 bg-slate-50 rounded';
        el.innerHTML = `<div><div class="font-semibold">${escapeHtml(p.name)}</div><div class="text-xs text-slate-500">${p.ready ? 'Ready' : 'Not ready'}</div></div>`;
        const right = document.createElement('div'); right.className='flex gap-2 items-center';
        if (p.isHost) {
          const tag = document.createElement('div'); tag.className='px-2 py-1 bg-indigo-100 text-indigo-700 rounded text-xs'; tag.innerText='Host'; right.appendChild(tag);
        }
        if (isHost && p.id !== userId) {
          const kick = document.createElement('button'); kick.className='px-2 py-1 bg-rose-500 text-white rounded text-sm'; kick.innerText='Kick';
          kick.onclick = ()=> ws.send(JSON.stringify({type:'kick', target:p.id}));
          right.appendChild(kick);
        }
        if (p.id === userId) {
          const leave = document.createElement('button'); leave.className='px-2 py-1 bg-slate-200 text-slate-800 rounded text-sm'; leave.innerText='Leave';
          leave.onclick = ()=> leaveRoom();
          right.appendChild(leave);
        }
        el.appendChild(right); playersList.appendChild(el);
      });

      const me = (msg.players || []).find(x => x.id === userId);
      if (me) {
        meName.textContent = me.name;
        playerName.value = me.name;
        localReady = me.ready;
        playerName.disabled = me.ready;
        readyBtn.innerText = me.ready ? "I'm not ready" : "Ready";
        isHost = me.isHost;
        startBtn.classList.toggle('hidden', !isHost);
        if (isHost) {
          const allReady = (msg.players || []).length>0 && (msg.players || []).every(p => p.ready);
          startBtn.disabled = !allReady;
          startBtn.classList.toggle('opacity-50', !allReady);
        }
        // if game active, redirect to game.html
        if (msg.game && msg.game.active) {
          // open the game page; send room & user via query string
          window.location.href = `/app/game.html?room=${roomId}&user=${userId}`;
        }
      }
    }
    if (msg.type === 'force_exit') {
      alert('Removed: ' + (msg.reason||'removed'));
      doLocalLeave();
    }
    if (msg.type === 'error') {
      alert(msg.message || 'Error');
    }
  };
  ws.onclose = ()=> { if (!reconnecting) reconnecting = true; setTimeout(()=>connectWS(), 1500); };
}

function escapeHtml(s){ return String(s||'').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])); }

createBtn.addEventListener('click', async ()=> {
  const nm = (nameInput.value||'').trim();
  if (!nm) return alert('Enter display name');
  const res = await fetch('/create_room', {method:'POST'});
  const j = await res.json();
  roomId = j.room_id; userId = j.user_id; persist();
  playerName.value = nm; meName.textContent = nm; roomCode.textContent = roomId;
  showWaiting(); connectWS();
});

joinBtn.addEventListener('click', async ()=> {
  const nm = (nameInput.value||'').trim();
  const rid = (joinInput.value||'').trim().toUpperCase();
  if (!nm||!rid) return alert('Enter name & room id');
  const res = await fetch(`/join_room/${rid}`, {method:'POST'});
  if (!res.ok) return alert('Room not found');
  const j = await res.json();
  roomId = rid; userId = j.user_id; persist();
  playerName.value = nm; meName.textContent = nm; roomCode.textContent = roomId;
  showWaiting(); connectWS();
});

readyBtn.addEventListener('click', ()=> {
  if (!ws||ws.readyState!==WebSocket.OPEN) return alert('Not connected');
  localReady = !localReady;
  playerName.disabled = localReady;
  readyBtn.innerText = localReady ? "I'm not ready" : "Ready";
  ws.send(JSON.stringify({type:'ready', value:localReady}));
});

startBtn.addEventListener('click', ()=> {
  if (!ws||ws.readyState!==WebSocket.OPEN) return alert('Not connected');
  ws.send(JSON.stringify({type:'start'}));
});

leaveBtn.addEventListener('click', leaveRoom);

async function leaveRoom() {
  if (roomId && userId) try { await fetch(`/leave_room/${roomId}/${userId}`, {method:'POST'}); } catch(e){}
  doLocalLeave();
}
function doLocalLeave() {
  clearPersist();
  if (ws && ws.readyState===WebSocket.OPEN) try { ws.close(); } catch(e){}
  roomId=null; userId=null; playerName.value=''; nameInput.value='';
  showMain();
}

function showMain(){ mainMenu.classList.remove('hidden'); waitingRoom.classList.add('hidden'); }
function showWaiting(){ mainMenu.classList.add('hidden'); waitingRoom.classList.remove('hidden'); }

// restore session
window.addEventListener('load', ()=> {
  const r = sessionStorage.getItem('rid');
  const u = sessionStorage.getItem('uid');
  if (r && u) { roomId=r; userId=u; showWaiting(); connectWS(); } else showMain();
});
