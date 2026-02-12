// --- STATE MANAGEMENT ---
let currentUser = null;

// --- DOM ELEMENTS ---
const authSection = document.getElementById('auth-section');
const dashboardSection = document.getElementById('dashboard-section');
const navUser = document.getElementById('nav-user');
const navAuth = document.getElementById('nav-auth');
const loginForm = document.getElementById('login-form');
const signupForm = document.getElementById('signup-form');

// --- INITIALIZATION ---
window.onload = checkSession;

async function checkSession() {
    try {
        const res = await fetch('/api/me');
        if (res.ok) {
            const data = await res.json();
            loginUser(data);
        } else {
            showAuthSection();
        }
    } catch (e) {
        showAuthSection();
    }
}

// --- AUTHENTICATION ---
function showAuthSection() {
    authSection.classList.remove('hidden');
    dashboardSection.classList.add('hidden');
    navUser.classList.add('hidden');
    navAuth.classList.remove('hidden');
}

function loginUser(userData) {
    currentUser = userData;
    document.getElementById('display-username').innerText = userData.username;
    document.getElementById('stat-finds').innerText = userData.lifetime_finds;
    document.getElementById('stat-score').innerText = userData.total_score;

    authSection.classList.add('hidden');
    dashboardSection.classList.remove('hidden');
    navUser.classList.remove('hidden');
    navAuth.classList.add('hidden');

    fetchLeaderboard();
    loadSocials();
    
    setTimeout(() => {
        if(!map) initMap();
        else {
            map.invalidateSize();
            loadMapPins();
        }
    }, 500);
}

async function handleAuth(e, type) {
    e.preventDefault();
    const formData = new FormData(e.target);
    const errorBox = document.getElementById(`${type}-error`);
    
    if (type === 'signup' && formData.get('password') !== formData.get('confirm_password')) {
        errorBox.innerText = "PASSWORDS_DO_NOT_MATCH";
        return;
    }

    try {
        const res = await fetch(`/api/${type}`, { method: 'POST', body: formData });
        const data = await res.json();
        if (res.ok) checkSession();
        else errorBox.innerText = data.detail || "ACCESS_DENIED";
    } catch (err) {
        errorBox.innerText = "CONNECTION_ERROR";
    }
}

async function logout() {
    await fetch('/api/logout', { method: 'POST' });
    location.reload();
}

function toggleAuthMode() {
    loginForm.classList.toggle('hidden');
    signupForm.classList.toggle('hidden');
    const txt = document.getElementById('toggle-text');
    txt.innerText = txt.innerText === "CREATE_NEW_ACCOUNT" ? "BACK_TO_LOGIN" : "CREATE_NEW_ACCOUNT";
}

// --- SUBMISSION LOGIC ---
const cameraInput = document.getElementById('camera-input');
const videoInput = document.getElementById('video-input');
const scannerLine = document.querySelector('.scanner-line');
const instructionText = document.getElementById('instruction-text');
const resultImg = document.getElementById('result-image');
const resultVideo = document.getElementById('result-video');
const scanResults = document.getElementById('scan-results');

if(cameraInput) cameraInput.addEventListener('change', (e) => handleMediaSelect(e, 'image'));
if(videoInput) videoInput.addEventListener('change', (e) => handleMediaSelect(e, 'video'));

async function handleMediaSelect(event, type) {
    const file = event.target.files[0];
    if (!file) return;

    instructionText.innerText = type === 'video' ? "UPLOADING_FEED... (MAY TAKE TIME)" : "ANALYZING_VISUALS...";
    if(scannerLine) scannerLine.classList.add('active');
    resultImg.classList.add('hidden');
    resultVideo.classList.add('hidden');
    scanResults.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/api/submit', { method: 'POST', body: formData });
        
        if (response.status === 401) {
            alert("SESSION_EXPIRED");
            location.reload();
            return;
        }

        const data = await response.json();
        
        // Stop Animation
        if(scannerLine) scannerLine.classList.remove('active');
        instructionText.innerText = ""; // Clear "UPLOADING..." text

        // Show Media
        if (data.is_video) {
            resultImg.classList.add('hidden'); // Ensure img is hidden
            resultVideo.src = data.media_url;
            resultVideo.classList.remove('hidden');
            resultVideo.play().catch(e => console.log("Auto-play blocked:", e));
        } else {
            resultVideo.classList.add('hidden'); // Ensure video is hidden
            resultVideo.pause();
            // Add timestamp to prevent caching
            resultImg.src = `${data.media_url}?t=${new Date().getTime()}`;
            resultImg.classList.remove('hidden');
        }

        scanResults.classList.remove('hidden');
        
        if (data.valid) {
            document.getElementById('res-points').innerText = "+" + data.score;
            document.getElementById('res-ai-log').innerText = data.ai_log;
            
            const rarityBadge = document.getElementById('res-rarity');
            rarityBadge.innerText = data.rarity;
            rarityBadge.className = `rarity-badge ${data.rarity.toLowerCase()}`;
            
            if(data.total_score) document.getElementById('stat-score').innerText = data.total_score;
        } else {
            document.getElementById('res-points').innerText = "0";
            document.getElementById('res-ai-log').innerText = "REJECTED: " + data.ai_log;
            const rarityBadge = document.getElementById('res-rarity');
            rarityBadge.innerText = "INVALID";
            rarityBadge.className = "rarity-badge invalid";
        }
        
        fetchLeaderboard();
        if(map) loadMapPins();

    } catch (error) {
        console.error(error);
        instructionText.innerText = "UPLINK_ERROR";
        if(scannerLine) scannerLine.classList.remove('active');
    }
    event.target.value = '';
}

// --- MAP LOGIC ---
let map;
let markers; 

function initMap() {
    const sgCenter = [1.3521, 103.8198];
    map = L.map('map-container', { center: sgCenter, zoom: 11, minZoom: 10 });
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; CARTO', subdomains: 'abcd', maxZoom: 19
    }).addTo(map);

    markers = L.markerClusterGroup({
        showCoverageOnHover: false,
        spiderfyOnMaxZoom: true,
        removeOutsideVisibleBounds: true,
        iconCreateFunction: function(cluster) {
            return L.divIcon({ 
                html: '<div><span>' + cluster.getChildCount() + '</span></div>', 
                className: 'marker-cluster marker-cluster-small', 
                iconSize: new L.Point(40, 40) 
            });
        }
    });
    map.addLayer(markers);
    loadMapPins();
}

async function loadMapPins() { 
    try {
        const res = await fetch('/api/map-data');
        const pins = await res.json();
        
        if (map) map.invalidateSize();
        if (markers) markers.clearLayers();

        pins.forEach(pin => {
            const tacticalIcon = L.divIcon({
                className: 'tactical-pin', iconSize: [20, 20], iconAnchor: [10, 10] 
            });
            const marker = L.marker([pin.lat, pin.lon], { icon: tacticalIcon });
            marker.bindPopup(`
                <div style="text-align:center;">
                    <b style="color:#00ff00;">${pin.user}</b><br>
                    <span style="color:#fff">SCORE: ${pin.count}</span><br>
                    <span style="font-size:0.8em; color:#888">${pin.time}</span>
                </div>
            `);
            markers.addLayer(marker);
        });

        const statusText = document.getElementById('map-status-text');
        if(statusText) {
            statusText.innerText = `ACTIVE // ${pins.length} SIG_SOURCES`;
            statusText.style.color = 'var(--neon-green)';
        }
    } catch (e) { console.error("Map Data Error", e); }
}

// --- LEADERBOARD ---
async function fetchLeaderboard() {
    const scope = document.getElementById('lb-scope')?.value || 'global';
    const timeframe = document.getElementById('lb-timeframe')?.value || 'all_time';
    const tbody = document.getElementById('lb-content');
    if(!tbody) return;

    tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;">SCANNING...</td></tr>';

    try {
        const response = await fetch(`/api/leaderboard?scope=${scope}&timeframe=${timeframe}`);
        const data = await response.json();
        tbody.innerHTML = '';

        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;">NO DATA</td></tr>';
            return;
        }

        data.forEach(player => {
            const row = document.createElement('tr');
            row.innerHTML = `<td>${player.rank}</td><td>${player.username}</td><td>${player.region}</td><td>${player.score}</td>`;
            tbody.appendChild(row);
        });
    } catch (error) {
        tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:red;">NET_FAIL</td></tr>';
    }
}

// --- UI HELPERS ---
function toggleIntel() {
    const modal = document.getElementById('intel-modal');
    if (modal) {
        modal.classList.toggle('hidden');
    } else {
        console.error("Intel Modal not found in DOM");
    }
}
// --- SOCIAL / FRIENDS LOGIC ---

async function loadSocials() {
    try {
        const response = await fetch('/api/friends');
        if (response.status === 401) return; // Session expired

        const data = await response.json();
        
        // Render Requests
        const reqList = document.getElementById('pending-list');
        if(reqList) {
            reqList.innerHTML = '';
            if (!data.requests || data.requests.length === 0) {
                reqList.innerHTML = '<li style="color:#555">NO_SIGNAL</li>';
            } else {
                data.requests.forEach(user => {
                    const li = document.createElement('li');
                    li.style.cssText = "display:flex; justify-content:space-between; margin-bottom:5px;";
                    li.innerHTML = `
                        <span>${user}</span>
                        <div>
                            <button onclick="respondToRequest('${user}', 'accept')" style="color:var(--neon-green); background:none; border:1px solid; cursor:pointer;">Y</button>
                            <button onclick="respondToRequest('${user}', 'decline')" style="color:var(--neon-red); background:none; border:1px solid; cursor:pointer;">N</button>
                        </div>
                    `;
                    reqList.appendChild(li);
                });
            }
        }

        // Render Friends
        const friendList = document.getElementById('friends-list');
        if(friendList) {
            friendList.innerHTML = '';
            if (!data.friends || data.friends.length === 0) {
                friendList.innerHTML = '<li style="color:#555">NO_LINKS</li>';
            } else {
                data.friends.forEach(user => {
                    const li = document.createElement('li');
                    li.textContent = user;
                    friendList.appendChild(li);
                });
            }
        }
    } catch (err) {
        console.error("Social Uplink Failed", err);
    }
}

async function sendFriendRequest() {
    const input = document.getElementById('friend-target-input');
    const msgBox = document.getElementById('social-msg');
    const target = input.value.trim();

    if (!target) return;

    const formData = new FormData();
    formData.append('target_username', target);

    try {
        const res = await fetch('/api/friends/add', { method: 'POST', body: formData });
        const data = await res.json();
        
        if (!res.ok) {
            msgBox.style.color = 'var(--neon-red)';
            msgBox.innerText = `ERROR: ${data.detail || data.message || 'UNKNOWN'}`;
        } else {
            msgBox.style.color = 'var(--neon-green)';
            msgBox.innerText = `> ${data.message}`;
            input.value = ''; 
        }
    } catch (err) {
        msgBox.innerText = "CRITICAL_NET_FAILURE";
    }
}

async function respondToRequest(requester, action) {
    const formData = new FormData();
    formData.append('requester', requester);
    formData.append('action', action);

    await fetch('/api/friends/respond', { method: 'POST', body: formData });

    loadSocials(); // Refresh lists
    fetchLeaderboard(); // Refresh leaderboard (in case friends filter is active)
}