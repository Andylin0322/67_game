document.addEventListener("DOMContentLoaded", () => {
    console.log("Terminal Initialized...");

    // 1. Build Habit Tracker (Safe Check)
    const grid = document.getElementById('habitGrid');
    if (grid) {
        grid.innerHTML = ''; // Clear placeholder
        for (let i = 0; i < 30; i++) {
            const day = document.createElement('div');
            day.style.width = '12px';
            day.style.height = '12px';
            day.style.background = Math.random() > 0.7 ? '#f3f315' : '#222';
            day.style.boxShadow = day.style.background === '#f3f315' ? '0 0 5px #f3f315' : 'none';
            grid.appendChild(day);
        }
    }

    // 2. Map Initialization (Safe Check)
    const mapElement = document.getElementById('map');
    if (mapElement) {
        // We initialize map and use a 'Dark Mode' filter via Leaflet
        const map = L.map('map').setView([1.3521, 103.8198], 12);
        
        L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
            attribution: '&copy; OpenStreetMap'
        }).addTo(map);

        // Fix for maps sometimes appearing grey/blank on load
        setTimeout(() => {
            map.invalidateSize();
        }, 500);
    }
});

// 3. Fix for ngrok 'Invalid Authorization' browser noise
// This helps if you use fetch() calls later
const headers = new Headers({
    "ngrok-skip-browser-warning": "69420"
});

document.addEventListener("DOMContentLoaded", () => {
    const scanBtn = document.querySelector('.cyber-btn');
    
    // Create a hidden file input to trigger the camera/gallery
    const fileInput = document.createElement('input');
    fileInput.type = 'file';
    fileInput.accept = 'image/*';
    fileInput.capture = 'environment'; // Triggers back camera on mobile
    fileInput.style.display = 'none';
    document.body.appendChild(fileInput);

    scanBtn.addEventListener('click', () => {
        fileInput.click(); // Open camera/album
    });

    fileInput.addEventListener('change', async (e) => {
        const file = e.target.files[0];
        if (!file) return;

        // Visual feedback: Change button text to "SCANNING..."
        scanBtn.innerText = "UPLOADING_TO_TERMINAL...";
        
        const formData = new FormData();
        formData.append("file", file);

        try {
            const response = await fetch("/api/submit", {
                method: "POST",
                body: formData,
                headers: { "ngrok-skip-browser-warning": "true" }
            });
            const result = await response.json();

            // Update the UI with results
            document.getElementById('lifetime-count').innerText = result.found;
            alert(`SUCCESS: Found ${result.found} | Points: ${result.points_earned}`);
            
        } catch (err) {
            console.error("SCAN_ERROR:", err);
            alert("SYSTEM_FAILURE: Could not reach backend.");
        } finally {
            scanBtn.innerText = "INITIALIZE SCAN";
        }
    });
});