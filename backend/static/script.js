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
const scannerLine = document.querySelector('.scanner-line');
const instructionText = document.getElementById('instruction-text');
const resultImg = document.getElementById('result-image');
const scanResults = document.getElementById('scan-results');

cameraInput.addEventListener('change', handleFileSelect);
galleryInput.addEventListener('change', handleFileSelect);

async function handleFileSelect(event) {
    const file = event.target.files[0];
    if (!file) return;

    // Reset UI for new scan
    instructionText.innerText = "PROCESSING_DATA...";
    scannerLine.classList.add('active');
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
        scannerLine.classList.remove('active');
        instructionText.innerText = ""; // Clear text to show image

        // Show Image
        // Append a timestamp to prevent browser caching of the same filename
        resultImg.src = `${data.image_url}?t=${new Date().getTime()}`;
        resultImg.classList.remove('hidden');

        // Update Stats in Bar
        document.getElementById('stat-finds').innerText = data.total_lifetime;
        document.getElementById('stat-score').innerText = data.total_score;

        // Show Scan Result Details
        document.getElementById('res-found').innerText = data.found;
        document.getElementById('res-points').innerText = "+" + data.new_points;
        scanResults.classList.remove('hidden');

    } catch (error) {
        console.error(error);
        instructionText.innerText = "ERROR_IN_TRANSMISSION";
        scannerLine.classList.remove('active');
    }
    
    // Clear input
    event.target.value = '';
}