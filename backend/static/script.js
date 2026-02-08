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
    // Update UI
    document.getElementById('display-username').innerText = userData.username;
    
    // Update Stats
    document.getElementById('stat-finds').innerText = userData.lifetime_finds;
    document.getElementById('stat-score').innerText = userData.total_score;

    // Toggle Sections
    authSection.classList.add('hidden');
    dashboardSection.classList.remove('hidden');
    navUser.classList.remove('hidden');
    navAuth.classList.add('hidden');

    loadSocials();
    fetchLeaderboard();
    
    // Initialize Map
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
    const form = e.target;
    const formData = new FormData(form);
    const errorBox = document.getElementById(`${type}-error`);
    
    // Simple Client-side validation
    if (type === 'signup') {
        if (formData.get('password') !== formData.get('confirm_password')) {
            errorBox.innerText = "PASSWORDS_DO_NOT_MATCH";
            return;
        }
    }

    try {
        const res = await fetch(`/api/${type}`, {
            method: 'POST',
            body: formData
        });
        
        const data = await res.json();

        if (res.ok) {
            // Fetch fresh user data to populate dashboard
            checkSession(); 
        } else {
            errorBox.innerText = data.detail || "ACCESS_DENIED";
        }
    } catch (err) {
        errorBox.innerText = "CONNECTION_ERROR";
    }
}

async function logout() {
    await fetch('/api/logout', { method: 'POST' });
    location.reload();
}

// Toggle between Login and Signup forms
let isLoginMode = true;
function toggleAuthMode() {
    isLoginMode = !isLoginMode;
    if (isLoginMode) {
        loginForm.classList.remove('hidden');
        signupForm.classList.add('hidden');
        document.getElementById('toggle-text').innerText = "CREATE_NEW_ACCOUNT";
    } else {
        loginForm.classList.add('hidden');
        signupForm.classList.remove('hidden');
        document.getElementById('toggle-text').innerText = "BACK_TO_LOGIN";
    }
}

// --- SUBMISSION LOGIC ---
const cameraInput = document.getElementById('camera-input');
const galleryInput = document.getElementById('gallery-input');
const scannerLine = document.querySelector('.scanner-line'); // Ensure this element exists in HTML or remove if unused
const instructionText = document.getElementById('instruction-text');
const resultImg = document.getElementById('result-image');
const scanResults = document.getElementById('scan-results');

if(cameraInput) cameraInput.addEventListener('change', handleFileSelect);
if(galleryInput) galleryInput.addEventListener('change', handleFileSelect);

// Function to Load Leaderboard
async function fetchLeaderboard() {
    const scopeEl = document.getElementById('lb-scope');
    const timeEl = document.getElementById('lb-timeframe');
    
    if(!scopeEl || !timeEl) return;

    const scope = scopeEl.value;
    const timeframe = timeEl.value;
    const tbody = document.getElementById('lb-content');

    // Show loading state
    tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;">SCANNING NETWORK...</td></tr>';

    try {
        const response = await fetch(`/api/leaderboard?scope=${scope}&timeframe=${timeframe}`);
        if (!response.ok) throw new Error("Net Error");
        
        const data = await response.json();
        
        tbody.innerHTML = ''; // Clear loading

        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="4" style="text-align:center;">NO DATA FOUND</td></tr>';
            return;
        }

        data.forEach(player => {
            const row = document.createElement('tr');
            row.innerHTML = `
                <td>${player.rank}</td>
                <td>${player.username}</td>
                <td>${player.region}</td>
                <td>${player.score}</td>
            `;
            tbody.appendChild(row);
        });

    } catch (error) {
        console.error("Leaderboard Error:", error);
        tbody.innerHTML = '<tr><td colspan="4" style="text-align:center; color:red;">CONNECTION LOST</td></tr>';
    }
}

// --- SOCIAL FUNCTIONS ---

async function loadSocials() {
    try {
        const response = await fetch('/api/friends');
        // Handle 401 if session lost
        if (response.status === 401) return;

        const data = await response.json();
        
        // Render Requests
        const reqList = document.getElementById('pending-list');
        reqList.innerHTML = '';
        if (!data.requests || data.requests.length === 0) {
            reqList.innerHTML = '<li style="color:#555">NO_INBOUND_SIGNALS</li>';
        } else {
            data.requests.forEach(user => {
                const li = document.createElement('li');
                li.innerHTML = `
                    <span>${user}</span>
                    <div class="req-actions">
                        <button class="btn-accept" onclick="respondToRequest('${user}', 'accept')">Y</button>
                        <button class="btn-decline" onclick="respondToRequest('${user}', 'decline')">N</button>
                    </div>
                `;
                reqList.appendChild(li);
            });
        }

        // Render Friends
        const friendList = document.getElementById('friends-list');
        friendList.innerHTML = '';
        if (!data.friends || data.friends.length === 0) {
            friendList.innerHTML = '<li style="color:#555">NO_ALLIES_FOUND</li>';
        } else {
            data.friends.forEach(user => {
                const li = document.createElement('li');
                li.textContent = user;
                friendList.appendChild(li);
            });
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
        const res = await fetch('/api/friends/add', {
            method: 'POST',
            body: formData
        });
        
        // Handle Errors Manually for UI feedback
        if (!res.ok) {
            const err = await res.json();
            msgBox.style.color = 'var(--neon-red)';
            msgBox.innerText = `ERROR: ${err.detail || 'UNKNOWN'}`;
            return;
        }

        const data = await res.json();
        msgBox.style.color = 'var(--neon-green)';
        msgBox.innerText = `> ${data.message}`;
        input.value = ''; // Clear input
    } catch (err) {
        msgBox.innerText = "CRITICAL_NET_FAILURE";
    }
}

async function respondToRequest(requester, action) {
    const formData = new FormData();
    formData.append('requester', requester);
    formData.append('action', action);

    await fetch('/api/friends/respond', {
        method: 'POST',
        body: formData
    });

    loadSocials(); // Refresh list immediately
    fetchLeaderboard(); // Refresh leaderboard in case friends list changed
}

// --- MAP LOGIC ---
let map;
let markers; 

function initMap() {
    // 1. Coordinates for Singapore Center
    const sgCenter = [1.3521, 103.8198];
    
    // 2. Initialize Map
    // We intentionally don't set 'maxBounds' yet to avoid locking issues on init
    map = L.map('map-container', {
        center: sgCenter,
        zoom: 11,
        minZoom: 10
    });

    // 3. Dark Matter Tiles
    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
        attribution: '&copy; OpenStreetMap &copy; CARTO',
        subdomains: 'abcd',
        maxZoom: 19
    }).addTo(map);

    // 4. Initialize Cluster Group
    markers = L.markerClusterGroup({
        showCoverageOnHover: false,
        spiderfyOnMaxZoom: true,
        removeOutsideVisibleBounds: true,
        // Optional: Custom styling for the cluster bubbles themselves
        iconCreateFunction: function(cluster) {
            return L.divIcon({ 
                html: '<div><span>' + cluster.getChildCount() + '</span></div>', 
                className: 'marker-cluster marker-cluster-small', 
                iconSize: new L.Point(40, 40) 
            });
        }
    });
    
    map.addLayer(markers);

    // 5. Load Data immediately
    loadMapPins();
}

async function loadMapPins() { 
    try {
        const res = await fetch('/api/map-data');
        const pins = await res.json();
        
        // CRITICAL FIX: Force map to recognize its container size before plotting
        // This fixes the "Blank Map" issue on login
        if (map) map.invalidateSize();

        // Clear existing markers
        if (markers) markers.clearLayers();

        pins.forEach(pin => {
            // UPDATED: Bigger size [20, 20] and anchor [10, 10] (center)
            const tacticalIcon = L.divIcon({
                className: 'tactical-pin',
                iconSize: [20, 20], 
                iconAnchor: [10, 10] 
            });

            const marker = L.marker([pin.lat, pin.lon], { icon: tacticalIcon });
            
            marker.bindPopup(`
                <div style="text-align:center;">
                    <b style="color:#00ff00; font-size:1.1em;">${pin.user}</b><br>
                    <span style="color:#fff">TARGETS: ${pin.count}</span><br>
                    <span style="font-size:0.8em; color:#888">${pin.time}</span>
                </div>
            `);

            markers.addLayer(marker);
        });

        // Update Status
        const statusText = document.getElementById('map-status-text');
        if(statusText) {
            statusText.innerText = `ACTIVE // ${pins.length} SIG_SOURCES`;
            statusText.style.color = 'var(--neon-green)';
        }
        
        // Auto-zoom to fit pins
        if (pins.length > 0 && map) {
            // Small timeout ensures the "invalidateSize" has finished processing
            setTimeout(() => {
                map.fitBounds(markers.getBounds(), { padding: [50, 50] });
            }, 100);
        }

    } catch (e) {
        console.error("Map Data Error", e);
    }
}

// Updated File Handler (Removed Browser Geolocation)
async function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;

    // Reset UI
    instructionText.innerText = "ANALYZING_METADATA...";
    if(scannerLine) scannerLine.classList.add('active');
    resultImg.classList.add('hidden');
    scanResults.classList.add('hidden');

    const formData = new FormData();
    formData.append('file', file);

    try {
        const response = await fetch('/api/submit', {
            method: 'POST',
            body: formData
        });

        if (response.status === 401) {
            alert("SESSION_EXPIRED");
            location.reload();
            return;
        }

        const data = await response.json();
        
        // Stop Animation
        if(scannerLine) scannerLine.classList.remove('active');
        
        // Show Image
        resultImg.src = `${data.image_url}?t=${new Date().getTime()}`;
        resultImg.classList.remove('hidden');

        // Update Stats
        document.getElementById('stat-finds').innerText = data.total_lifetime;
        document.getElementById('stat-score').innerText = data.total_score;

        // Show Scan Result
        document.getElementById('res-found').innerText = data.found;
        document.getElementById('res-points').innerText = "+" + data.new_points;
        scanResults.classList.remove('hidden');
        
        // Location Feedback
        if(data.location_locked) {
            instructionText.innerText = "GPS_COORDS_LOCKED.";
            loadMapPins(); // Refresh map
        } else {
            instructionText.innerText = "TARGET_FOUND (NO_GPS).";
        }

        fetchLeaderboard();

    } catch (error) {
        console.error(error);
        instructionText.innerText = "TRANSMISSION_ERROR";
        if(scannerLine) scannerLine.classList.remove('active');
    }
    
    event.target.value = '';
}

// Initial Load - keep this for leaderboard default state (e.g. global/all-time)
document.addEventListener('DOMContentLoaded', () => {
    fetchLeaderboard();
});