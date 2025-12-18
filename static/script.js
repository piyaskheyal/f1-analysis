const API_BASE = '/api';

// State
let state = {
    selectedDrivers: new Set()
};

// DOM Elements
const els = {
    yearSelect: document.getElementById('yearSelect'),
    eventSelect: document.getElementById('eventSelect'),
    sessionSelect: document.getElementById('sessionSelect'),
    loadBtn: document.getElementById('loadSessionBtn'),
    driverList: document.getElementById('driverSelection'),
    driverCheckboxes: document.getElementById('driverCheckboxes'),
    updateBtn: document.getElementById('updateAnalysisBtn'),
    chartsGrid: document.getElementById('chartsGrid'),
    title: document.getElementById('sessionTitle'),
    loader: document.getElementById('loadingIndicator'),
    qualifyingCard: document.getElementById('qualifyingResultsCard'),
    qualifyingTable: document.getElementById('qualifyingResultsTable'),
    qualifyingGapChartImage: document.getElementById('qualifyingGapChartImage'),
    lapDistCard: document.getElementById('lapDistributionCard'),
    lapDistImage: document.getElementById('lapTimeDistImage'),
    positionChartCard: document.getElementById('positionChangesCard'),
    trackMapImage: document.getElementById('trackMapImage'),
};

// Initialization
async function init() {
    try {
        const res = await fetch(`${API_BASE}/years`);
        const data = await res.json();
        populateSelect(els.yearSelect, data.years, "Select Year");
    } catch (e) {
        console.error("Failed to init", e);
    }
}

// Event Listeners
els.yearSelect.addEventListener('change', async (e) => {
    els.eventSelect.innerHTML = '';
    els.eventSelect.disabled = true;
    els.sessionSelect.innerHTML = '';
    els.sessionSelect.disabled = true;
    els.loadBtn.disabled = true;

    if (!e.target.value) return;

    const res = await fetch(`${API_BASE}/events/${e.target.value}`);
    const data = await res.json();

    // Sort events by RoundNumber ? They come sorted usually
    const options = data.events.map(ev => ({
        value: ev.RoundNumber, // Use RoundNumber or identifiable string
        text: `${ev.RoundNumber}: ${ev.EventName}`
    }));

    populateSelect(els.eventSelect, options, "Select Event", true);
    els.eventSelect.disabled = false;
});

els.eventSelect.addEventListener('change', async (e) => {
    els.sessionSelect.innerHTML = '';
    els.sessionSelect.disabled = true;
    els.loadBtn.disabled = true;

    if (!e.target.value) return;

    const year = els.yearSelect.value;
    const event = e.target.value;

    const res = await fetch(`${API_BASE}/sessions/${year}/${event}`);
    const data = await res.json();

    populateSelect(els.sessionSelect, data.sessions, "Select Session");
    els.sessionSelect.disabled = false;
});

els.sessionSelect.addEventListener('change', () => {
    els.loadBtn.disabled = !els.sessionSelect.value;
});

els.loadBtn.addEventListener('click', async () => {
    showLoading(true);
    try {
        const year = els.yearSelect.value;
        const event = els.eventSelect.value;
        const session = els.sessionSelect.value;

        // Load Session
        await fetch(`${API_BASE}/session/load?year=${year}&event_id=${event}&session_type=${session}`);

        // Fetch Drivers
        await loadDrivers();

        els.driverList.classList.remove('hidden');
        els.title.innerText = `${year} ${els.eventSelect.options[els.eventSelect.selectedIndex].text} - ${session}`;

        // Auto-show Qualifying Overview
        if (session.includes('Qualifying') && !session.includes('Sprint')) {
            els.chartsGrid.classList.remove('hidden');
            els.qualifyingCard.classList.remove('hidden');

            // Hide others to focus on Quali first (cleaner UX)
            els.positionChartCard.classList.add('hidden');
            els.lapDistCard.classList.add('hidden');

            // Render Quali Stuff
            await Promise.all([
                updateQualifyingResults(),
                updateQualifyingGapChart()
            ]);
            window.dispatchEvent(new Event('resize'));
        } else {
            // Reset grid visibility for non-quali until Update is clicked?
            // Or leave it valid if re-loading?
            // Better to hide charts until Update clicked for clean state
            els.chartsGrid.classList.add('hidden');
        }

    } catch (e) {
        alert("Error loading session: " + e.message);
    } finally {
        showLoading(false);
    }
});

els.updateBtn.addEventListener('click', async () => {
    showLoading(true);
    try {
        els.chartsGrid.classList.remove('hidden');
        const sessionType = els.sessionSelect.value;
        // More robust check: Position changes relevant for Race and Sprint
        const isRace = sessionType.includes('Race') || sessionType.includes('Sprint');
        const isQuali = sessionType.includes('Qualifying') && !sessionType.includes('Sprint'); // Sprint Qualifying?

        // Force hide first to be sure
        els.positionChartCard.classList.add('hidden');
        els.lapDistCard.classList.add('hidden');
        els.qualifyingCard.classList.add('hidden');

        // Visibility Logic
        if (isRace) {
            els.positionChartCard.classList.remove('hidden');
            els.lapDistCard.classList.remove('hidden');
        } else if (isQuali) {
            els.qualifyingCard.classList.remove('hidden');
        }

        // Else: Practice, remains hidden

        const promises = [
            updateLapTimeScatter(),
            updateLapTimeDist(),
            updateTelemetry(),
            updateStrategy(),
            updateTrackMap(), // Always try to update track map if possible
        ];

        if (isRace) {
            promises.push(updatePositionChart());
            promises.push(updateLapTimeDistributionImage());
        }

        if (isQuali) {
            promises.push(updateQualifyingResults());
            promises.push(updateQualifyingGapChart());
        }

        await Promise.all(promises);
        // Trigger resize
        window.dispatchEvent(new Event('resize'));
    } catch (e) {
        console.error(e);
    } finally {
        showLoading(false);
    }
});

// Helpers
function populateSelect(select, items, defaultText, isObject = false) {
    select.innerHTML = `<option value="">${defaultText}</option>`;
    items.forEach(item => {
        const option = document.createElement('option');
        if (isObject) {
            option.value = item.value;
            option.text = item.text;
        } else {
            option.value = item;
            option.text = item;
        }
        select.appendChild(option);
    });
}

function showLoading(show) {
    els.loader.style.opacity = show ? 1 : 0;
}

async function loadDrivers() {
    const res = await fetch(`${API_BASE}/drivers`);
    const data = await res.json();

    els.driverCheckboxes.innerHTML = '';
    state.selectedDrivers.clear();

    // Sort by something? Team?
    data.drivers.forEach(drv => {
        const div = document.createElement('div');
        div.className = 'driver-checkbox';
        div.innerText = `${drv.Abbreviation} (${drv.TeamName})`; // Just Abbrev for space
        div.dataset.id = drv.Abbreviation;
        div.style.borderLeft = `4px solid ${drv.TeamColor}`;

        div.addEventListener('click', () => {
            if (state.selectedDrivers.has(drv.Abbreviation)) {
                state.selectedDrivers.delete(drv.Abbreviation);
                div.classList.remove('selected');
            } else {
                state.selectedDrivers.add(drv.Abbreviation);
                div.classList.add('selected');
            }
        });

        els.driverCheckboxes.appendChild(div);
    });
}

function getDriverQuery() {
    if (state.selectedDrivers.size === 0) return '';
    const drivers = Array.from(state.selectedDrivers).join('&driver_ids=');
    return `?driver_ids=${drivers}`;
}

// Charting Functions
const LAYOUT_BASE = {
    paper_bgcolor: 'rgba(0,0,0,0)',
    plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: '#c5c6c7' },
    xaxis: { gridcolor: '#2d3844' },
    yaxis: { gridcolor: '#2d3844' },
    margin: { t: 30, r: 20, l: 50, b: 50 }
};

async function updateLapTimeScatter() {
    const res = await fetch(`${API_BASE}/analysis/lap_times${getDriverQuery()}`);
    const data = await res.json();

    const traces = [];
    const drivers = [...new Set(data.laps.map(d => d.Driver))];

    drivers.forEach(drv => {
        const drvData = data.laps.filter(d => d.Driver === drv);
        traces.push({
            x: drvData.map(d => d.LapNumber),
            y: drvData.map(d => d.LapTime),
            mode: 'markers',
            name: drv,
            text: drvData.map(d => `Compound: ${d.Compound}<br>Age: ${d.TyreLife}`)
        });
    });

    Plotly.newPlot('lapTimeScatter', traces, {
        ...LAYOUT_BASE,
        title: 'Lap Times',
        xaxis: { title: 'Lap Number', ...LAYOUT_BASE.xaxis },
        yaxis: { title: 'Time (s)', ...LAYOUT_BASE.yaxis }
    });
}

async function updateLapTimeDist() {
    const res = await fetch(`${API_BASE}/analysis/lap_times${getDriverQuery()}`);
    const data = await res.json();

    const traces = [];
    const drivers = [...new Set(data.laps.map(d => d.Driver))];

    drivers.forEach(drv => {
        const drvData = data.laps.filter(d => d.Driver === drv);
        traces.push({
            x: drvData.map(d => d.LapTime),
            type: 'histogram',
            opacity: 0.6,
            name: drv
        });
    });

    Plotly.newPlot('lapTimeDist', traces, {
        ...LAYOUT_BASE,
        title: 'Lap Time Distribution',
        barmode: 'overlay',
        xaxis: { title: 'Time (s)', ...LAYOUT_BASE.xaxis },
        yaxis: { title: 'Count', ...LAYOUT_BASE.yaxis }
    });
}

async function updatePositionChart() {
    const res = await fetch(`${API_BASE}/analysis/positions`);
    const data = await res.json();

    // Filter locally for simplicity if drivers selected
    let filtered = data.positions;
    if (state.selectedDrivers.size > 0) {
        filtered = filtered.filter(d => state.selectedDrivers.has(d.Driver));
    }

    const traces = [];
    const drivers = [...new Set(filtered.map(d => d.Driver))];

    drivers.forEach(drv => {
        const drvData = filtered.filter(d => d.Driver === drv);
        traces.push({
            x: drvData.map(d => d.LapNumber),
            y: drvData.map(d => d.Position),
            mode: 'lines+markers',
            name: drv
        });
    });

    Plotly.newPlot('positionChart', traces, {
        ...LAYOUT_BASE,
        title: 'Position History',
        yaxis: { autorange: 'reversed', ...LAYOUT_BASE.yaxis }
    });
}


async function updateTelemetry() {
    if (state.selectedDrivers.size === 0) return;

    const traces = [];
    // Only fetch for selected drivers (limit to first 3 to avoid chaos?)
    const drivers = Array.from(state.selectedDrivers);

    for (const drv of drivers) {
        try {
            const res = await fetch(`${API_BASE}/analysis/telemetry?driver_id=${drv}`);
            const data = await res.json();

            traces.push({
                x: data.Distance,
                y: data.Speed,
                mode: 'lines',
                name: `${drv} Speed`,
                line: { width: 2 }
            });
        } catch (e) {
            console.error(e);
        }
    }

    Plotly.newPlot('telemetrySpeed', traces, {
        ...LAYOUT_BASE,
        title: 'Fastest Lap Telemetry',
        xaxis: { title: 'Distance (m)', ...LAYOUT_BASE.xaxis },
        yaxis: { title: 'Speed (km/h)', ...LAYOUT_BASE.yaxis }
    });

    // We could add throttle/brake subplots but start simple
}

async function updateStrategy() {
    const res = await fetch(`${API_BASE}/analysis/strategy`);
    const data = await res.json();

    // Filter locally
    let filtered = data.stints;
    if (state.selectedDrivers.size > 0) {
        filtered = filtered.filter(d => state.selectedDrivers.has(d.Driver));
    }

    const traces = [];
    // Map compounds to colors
    const colors = {
        'SOFT': '#ff3333',
        'MEDIUM': '#ffe633',
        'HARD': '#ffffff',
        'INTERMEDIATE': '#33cc33',
        'WET': '#3366ff'
    };

    filtered.forEach(stint => {
        traces.push({
            x: [stint.EndLap - stint.StartLap],
            y: [stint.Driver],
            base: [stint.StartLap],
            orientation: 'h',
            type: 'bar',
            name: stint.Compound,
            text: stint.Compound,
            marker: {
                color: colors[stint.Compound] || '#888',
                width: 1
            },
            showlegend: false // tricky to dedup legend in plotly bar
        });
    });

    Plotly.newPlot('strategyChart', traces, {
        ...LAYOUT_BASE,
        title: 'Tyre Strategy',
        barmode: 'stack', // Not really stack, but relative layout
        yaxis: { title: 'Driver', ...LAYOUT_BASE.yaxis },
        xaxis: { title: 'Lap', ...LAYOUT_BASE.xaxis }
    });
}

async function updateQualifyingResults() {
    const res = await fetch(`${API_BASE}/analysis/qualifying_results`);
    const data = await res.json();

    // Build Table
    let html = `
    <table class="styled-table">
        <thead>
            <tr>
                <th>Pos</th>
                <th>Driver</th>
                <th>Team</th>
                <th>Q1</th>
                <th>Q2</th>
                <th>Q3</th>
            </tr>
        </thead>
        <tbody>
    `;

    data.results.forEach(row => {
        html += `
            <tr>
                <td>${row.Position}</td>
                <td>${row.Driver}</td>
                <td>${row.Team}</td>
                <td>${row.Q1}</td>
                <td>${row.Q2}</td>
                <td>${row.Q3}</td>
            </tr>
        `;
    });

    html += `</tbody></table>`;
    els.qualifyingTable.innerHTML = html;
}

async function updateQualifyingGapChart() {
    const res = await fetch(`${API_BASE}/analysis/qualifying_gap_chart${getDriverQuery()}`);
    const data = await res.json();

    if (data.image) {
        els.qualifyingGapChartImage.innerHTML = `<img src="data:image/png;base64,${data.image}" style="max-width: 100%; border-radius: 8px;" />`;
    } else {
        els.qualifyingGapChartImage.innerHTML = '';
    }
}

async function updateLapTimeDistributionImage() {
    const res = await fetch(`${API_BASE}/analysis/laptimes_distribution`);
    const data = await res.json();

    if (data.image) {
        els.lapDistImage.innerHTML = `<img src="data:image/png;base64,${data.image}" style="max-width: 100%; border-radius: 8px;" />`;
    }
}

async function updateTrackMap() {
    try {
        const res = await fetch(`${API_BASE}/analysis/track_map`);
        const data = await res.json();

        if (!data.track_data) return;

        const trackData = data.track_data;

        // Trace 1: The Track
        const trackTrace = {
            x: trackData.track_x,
            y: trackData.track_y,
            mode: 'lines',
            name: 'Track',
            line: { color: 'white', width: 4 },
            hoverinfo: 'none'
        };

        // Trace 2: Connectors (Line segments)
        // Plotly optimizations: separate by null or use individual lines (slow).
        // Better: use shapes? Or single trace with nulls.
        const connX = [];
        const connY = [];
        trackData.connectors.forEach(conn => {
            connX.push(conn.x[0], conn.x[1], null);
            connY.push(conn.y[0], conn.y[1], null);
        });

        const connectorTrace = {
            x: connX,
            y: connY,
            mode: 'lines',
            name: 'Connectors',
            line: { color: 'grey', width: 1 },
            hoverinfo: 'none',
            showlegend: false
        };

        // Trace 3: Corners (Bubbles with text)
        const cornerTrace = {
            x: trackData.corners.map(c => c.x),
            y: trackData.corners.map(c => c.y),
            mode: 'markers+text',
            text: trackData.corners.map(c => c.label),
            textfont: { color: 'white', size: 10 },
            marker: {
                color: '#333',
                size: 25,
                line: { color: 'grey', width: 1 }
            },
            name: 'Corners',
            hoverinfo: 'none',
            showlegend: false
        };

        const layout = {
            ...LAYOUT_BASE,
            title: 'Track Map',
            xaxis: {
                showgrid: false,
                zeroline: false,
                visible: false,
                scaleanchor: "y",
                scaleratio: 1
            },
            yaxis: {
                showgrid: false,
                zeroline: false,
                visible: false
            },
            dragmode: 'pan', // Default to pan
            height: 600, // Taller
            margin: { t: 50, b: 0, l: 0, r: 0 }
        };

        Plotly.newPlot('trackMapImage', [trackTrace, connectorTrace, cornerTrace], layout, {
            scrollZoom: true,
            displayModeBar: true,
            modeBarButtonsToRemove: ['lasso2d', 'select2d']
        });

    } catch (e) {
        console.error("Failed to load track map", e);
    }
}

init();
