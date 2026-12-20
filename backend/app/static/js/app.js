/**
 * KumbhFlow AI v2.0 - Real-Time Command Center Application
 * Prayagraj Sangam Confluence (EPSG:4326)
 */

(function () {
  'use strict';

  // --- Constants & Config ---
  const SANGAM_COORDS = [25.4280, 81.8850];
  const DEFAULT_ZOOM = 14;

  const COLOR_GREEN = '#10b981';
  const COLOR_YELLOW = '#f59e0b';
  const COLOR_ORANGE = '#f97316';
  const COLOR_RED = '#ef4444';
  const COLOR_CYAN = '#06b6d4';
  const COLOR_PURPLE = '#a855f7';

  // --- Application State ---
  const state = {
    map: null,
    zonesLayer: null,
    corridorsLayer: null,
    evacuationLayer: null,
    pontoonsLayer: null,
    zonesData: {},       // key: zone_id -> { feature, layer, live }
    corridorsData: {},   // key: corridor_id -> { feature, layer }
    eventSource: null,
    activeScenario: 'NORMAL_FLOW',
    activeTab: 'tab-predictions',
    selectedZoneId: null,
    layerVisibility: {
      zones: true,
      corridors: true,
      pontoons: true
    }
  };

  // --- Helper: Density to Color ---
  function getDensityColor(density) {
    if (density < 2.0) return COLOR_GREEN;
    if (density < 3.0) return COLOR_YELLOW;
    if (density < 4.0) return COLOR_ORANGE;
    return COLOR_RED;
  }

  // Ensure Leaflet global works whether exported as window.L or window.leaflet
  const L = window.L || window.leaflet;
  if (L && !window.L) window.L = L;

  // --- Initialize Leaflet Tactical Map ---
  function initMap() {
    if (typeof L === 'undefined') {
      console.error('Leaflet library not loaded.');
      return;
    }

    state.map = L.map('leaflet-map', {
      center: SANGAM_COORDS,
      zoom: DEFAULT_ZOOM,
      zoomControl: true,
      attributionControl: false
    });

    // High-Contrast Dark Operations Basemap (Esri World Dark Gray Canvas - No API Key Required)
    const darkTileLayer = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}', {
      maxZoom: 16,
      attribution: 'Esri, HERE, Garmin, OpenStreetMap'
    });


    darkTileLayer.on('tileerror', function () {
      if (!state._osmFallbackAdded && state.map) {
        state._osmFallbackAdded = true;
        L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
          maxZoom: 19
        }).addTo(state.map);
      }
    });

    darkTileLayer.addTo(state.map);

    // Layer Groups
    state.zonesLayer = L.layerGroup().addTo(state.map);
    state.corridorsLayer = L.layerGroup().addTo(state.map);
    state.pontoonsLayer = L.layerGroup().addTo(state.map);
    state.evacuationLayer = L.layerGroup().addTo(state.map);

    // Ensure map tiles render within flexbox container
    setTimeout(() => {
      if (state.map) state.map.invalidateSize();
    }, 150);
    setTimeout(() => {
      if (state.map) state.map.invalidateSize();
    }, 500);

    window.addEventListener('resize', () => {
      if (state.map) state.map.invalidateSize();
    });
  }

  // --- Load Spatial Graph (Zones & Corridors) ---
  async function loadSpatialGraph() {
    try {
      // 1. Fetch Zones GeoJSON
      const zRes = await fetch('/api/v1/spatial/zones');
      if (zRes.ok) {
        const zGeoJson = await zRes.json();
        renderZones(zGeoJson);
      }

      // 2. Fetch Corridors GeoJSON
      const cRes = await fetch('/api/v1/spatial/corridors');
      if (cRes.ok) {
        const cGeoJson = await cRes.json();
        renderCorridors(cGeoJson);
      }

      // 3. Re-invalidate size and center on Sangam Confluence
      if (state.map) {
        state.map.invalidateSize();
        state.map.setView(SANGAM_COORDS, DEFAULT_ZOOM);
      }
    } catch (err) {
      console.warn('Error loading spatial GeoJSON graph:', err);
    }
  }

  // --- Render Zones Polygons ---
  function renderZones(geoJson) {
    state.zonesLayer.clearLayers();

    geoJson.features.forEach(feature => {
      const p = feature.properties;
      const density = p.current_density_psm || 0.85;
      const color = getDensityColor(density);

      const poly = L.geoJSON(feature, {
        style: {
          color: color,
          weight: density >= 4.0 ? 3 : 1.5,
          opacity: 0.9,
          fillColor: color,
          fillOpacity: density >= 4.0 ? 0.55 : 0.28
        }
      });

      // Bind Hover and Click Tooltips
      poly.bindTooltip(`
        <div style="font-size:0.75rem; font-weight:700;">${p.name}</div>
        <div style="font-size:0.7rem; color:#94a3b8;">Headcount: ${p.current_headcount?.toLocaleString() || 0}</div>
        <div style="font-size:0.7rem; color:${color}; font-weight:600;">Density: ${density} p/m²</div>
      `, { sticky: true, className: 'leaflet-tooltip-dark' });

      poly.on('click', () => {
        selectZone(p.id, p.name);
      });

      poly.addTo(state.zonesLayer);
      state.zonesData[p.id] = { feature, layer: poly, live: p };
    });
  }

  // --- Render Corridors Lines ---
  function renderCorridors(geoJson) {
    state.corridorsLayer.clearLayers();
    state.pontoonsLayer.clearLayers();

    geoJson.features.forEach(feature => {
      const p = feature.properties;
      const isPontoon = p.id.includes('PONTOON') || (p.name && p.name.includes('Pontoon'));
      const isEmergency = p.is_emergency_corridor;

      let color = '#38bdf8';
      let weight = Math.max(2, Math.min(8, p.width_meters / 3.0));
      let dashArray = null;

      if (isPontoon) {
        color = COLOR_PURPLE;
        weight = 4;
      } else if (isEmergency) {
        color = COLOR_YELLOW;
        dashArray = '5, 5';
      }

      const line = L.geoJSON(feature, {
        style: {
          color: color,
          weight: weight,
          opacity: 0.85,
          dashArray: dashArray
        }
      });

      line.bindTooltip(`
        <div style="font-size:0.75rem; font-weight:700;">${p.name}</div>
        <div style="font-size:0.7rem; color:#94a3b8;">Length: ${p.length_meters}m | Width: ${p.width_meters}m</div>
        <div style="font-size:0.7rem; color:#38bdf8;">Max Flow: ${p.max_flow_per_min} p/min</div>
      `, { sticky: true });

      if (isPontoon) {
        line.addTo(state.pontoonsLayer);
      } else {
        line.addTo(state.corridorsLayer);
      }

      state.corridorsData[p.id] = { feature, layer: line };
    });
  }

  // --- Select Zone for Evacuation or Surge ---
  function selectZone(zoneId, zoneName) {
    state.selectedZoneId = zoneId;
    const evacSelect = document.getElementById('evac-source');
    if (evacSelect) {
      for (let i = 0; i < evacSelect.options.length; i++) {
        if (evacSelect.options[i].value === zoneId) {
          evacSelect.selectedIndex = i;
          break;
        }
      }
    }

    const surgeSelect = document.getElementById('surge-target-zone');
    if (surgeSelect) {
      for (let i = 0; i < surgeSelect.options.length; i++) {
        if (surgeSelect.options[i].value === zoneId) {
          surgeSelect.selectedIndex = i;
          break;
        }
      }
    }
  }

  // --- Connect Server-Sent Events (SSE) ---
  function connectSSE() {
    const pill = document.getElementById('connection-pill');
    const statusText = document.getElementById('connection-status-text');

    if (state.eventSource) {
      state.eventSource.close();
    }

    state.eventSource = new EventSource('/api/v1/telemetry/stream');

    state.eventSource.onopen = () => {
      pill.className = 'status-pill';
      statusText.textContent = 'LIVE SSE CONNECTED';
    };

    state.eventSource.onerror = (err) => {
      pill.className = 'status-pill connecting';
      statusText.textContent = 'RECONNECTING SSE...';
    };

    state.eventSource.addEventListener('initial_state', (e) => {
      try {
        const snapshot = JSON.parse(e.data);
        handleTelemetryTick(snapshot);
      } catch (err) {
        console.warn('Failed parsing initial_state:', err);
      }
    });

    state.eventSource.addEventListener('tick', (e) => {
      try {
        const tickData = JSON.parse(e.data);
        handleTelemetryTick(tickData);
      } catch (err) {
        console.warn('Failed parsing telemetry tick:', err);
      }
    });
  }

  // --- Handle Telemetry Tick Updates ---
  function handleTelemetryTick(data) {
    const rawZones = data.zones || [];
    const zones = Array.isArray(rawZones) ? rawZones : Object.values(rawZones);
    const corridors = Array.isArray(data.corridors) ? data.corridors : [];
    const activeScenario = data.active_scenario || state.activeScenario;

    // 1. Update Scenario Badge
    state.activeScenario = activeScenario;
    const scenBadge = document.getElementById('active-scenario-name');
    if (scenBadge) scenBadge.textContent = activeScenario;

    // Highlight scenario button
    document.querySelectorAll('.scenario-btn').forEach(btn => {
      if (btn.getAttribute('data-scenario') === activeScenario) {
        btn.classList.add('active');
      } else {
        btn.classList.remove('active');
      }
    });

    // 2. Process Zone Updates
    let totalHeadcount = 0;
    let peakDensity = 0;
    let peakZoneName = '--';
    let worstRisk = 'GREEN';

    zones.forEach(z => {
      const zid = z.zone_id || z.id;
      const headcount = z.headcount || 0;
      const density = z.density_psm || 0.0;
      const risk = z.risk_status || 'GREEN';

      totalHeadcount += headcount;
      if (density > peakDensity) {
        peakDensity = density;
        peakZoneName = z.name || zid;
      }

      if (risk === 'RED') worstRisk = 'RED';
      else if (risk === 'AMBER' && worstRisk !== 'RED') worstRisk = 'AMBER';

      // Update Polygon Layer Styling
      const zObj = state.zonesData[zid];
      if (zObj && zObj.layer) {
        zObj.live = z;
        const color = getDensityColor(density);
        zObj.layer.setStyle({
          color: color,
          fillColor: color,
          weight: density >= 4.0 ? 3.5 : 1.5,
          fillOpacity: density >= 4.0 ? 0.55 : 0.3
        });
      }
    });

    // 3. Update Top KPIs
    const elHeadcount = document.getElementById('kpi-total-headcount');
    if (elHeadcount) elHeadcount.textContent = totalHeadcount.toLocaleString();

    const elPeak = document.getElementById('kpi-peak-density');
    const elPeakSub = document.getElementById('kpi-peak-sub');
    if (elPeak) elPeak.textContent = peakZoneName.replace('Ghat', '').trim();
    if (elPeakSub) elPeakSub.textContent = `${peakDensity.toFixed(2)} persons / m²`;

    // 4. Update Corridor Bottlenecks
    let bottleneckCount = 0;
    corridors.forEach(c => {
      const mult = c.congestion_multiplier || c.bottleneck_multiplier || 1.0;
      if (mult >= 1.5) bottleneckCount++;

      const cObj = state.corridorsData[c.corridor_id];
      if (cObj && cObj.layer) {
        const props = cObj.feature && cObj.feature.properties ? cObj.feature.properties : {};
        const isPontoon = (props.id || '').includes('PONTOON') || (props.name || '').includes('Pontoon');
        const isEmergency = Boolean(props.is_emergency_corridor);
        const baseWeight = isPontoon ? 4 : Math.max(2, Math.min(8, (props.width_meters || 12) / 3.0));
        const baseColor = isPontoon ? COLOR_PURPLE : (isEmergency ? COLOR_YELLOW : '#38bdf8');

        if (c.is_blocked || mult >= 5.0) {
          cObj.layer.setStyle({ color: COLOR_RED, weight: 5, dashArray: '5, 6' });
        } else if (mult >= 2.0) {
          cObj.layer.setStyle({ color: COLOR_RED, weight: 4.5, dashArray: null });
        } else if (mult >= 1.5) {
          cObj.layer.setStyle({ color: COLOR_ORANGE, weight: 4, dashArray: null });
        } else {
          cObj.layer.setStyle({ color: baseColor, weight: baseWeight, dashArray: isEmergency ? '5, 5' : null });
        }
      }
    });

    const elBottlenecks = document.getElementById('kpi-bottlenecks');
    if (elBottlenecks) {
      elBottlenecks.textContent = bottleneckCount;
      elBottlenecks.style.color = bottleneckCount > 0 ? COLOR_RED : COLOR_GREEN;
    }

    const elRisk = document.getElementById('kpi-system-risk');
    if (elRisk) {
      if (worstRisk === 'RED') {
        elRisk.textContent = 'CRITICAL SURGE';
        elRisk.style.color = COLOR_RED;
      } else if (worstRisk === 'AMBER') {
        elRisk.textContent = 'ELEVATED FLOW';
        elRisk.style.color = COLOR_YELLOW;
      } else {
        elRisk.textContent = 'NORMAL FLOW';
        elRisk.style.color = COLOR_GREEN;
      }
    }

    // 5. Update Tab 5 (Sector Analytics) if visible
    if (state.activeTab === 'tab-analytics') {
      renderZoneAnalytics(zones);
    }
  }

  // --- Render Zone Analytics List ---
  function renderZoneAnalytics(zones) {
    const container = document.getElementById('zone-analytics-container');
    if (!container) return;

    if (!zones || zones.length === 0) {
      container.innerHTML = '<div style="font-size:0.8rem; color:#94a3b8; text-align:center;">Waiting for telemetry...</div>';
      return;
    }

    // Sort by density descending
    const sorted = [...zones].sort((a, b) => (b.density_psm || 0) - (a.density_psm || 0));

    let html = '';
    sorted.forEach(z => {
      const name = z.name || z.zone_id;
      const density = z.density_psm ? z.density_psm.toFixed(2) : '0.00';
      const headcount = (z.headcount || 0).toLocaleString();
      const safeCap = z.safe_capacity || 20000;
      const pct = Math.min(100, Math.round(((z.headcount || 0) / safeCap) * 100));
      const color = getDensityColor(z.density_psm || 0);

      html += `
        <div class="zone-list-item" onclick="window.kumbhApp.selectZone('${z.zone_id}', '${name}')" style="cursor:pointer;">
          <div class="zone-header-row">
            <span class="zone-name">${name}</span>
            <span class="zone-density-val" style="color:${color};">${density} p/m²</span>
          </div>
          <div style="font-size:0.7rem; color:#94a3b8; display:flex; justify-content:space-between;">
            <span>Headcount: ${headcount}</span>
            <span>${pct}% safe cap</span>
          </div>
          <div class="capacity-progress-bar">
            <div class="capacity-progress-fill" style="width:${pct}%; background-color:${color};"></div>
          </div>
        </div>
      `;
    });

    container.innerHTML = html;
  }

  // --- Tab 1: Fetch Predictions & Early Warnings ---
  async function fetchPredictions() {
    try {
      // 1. Fetch Alerts
      const aRes = await fetch('/api/v1/prediction/alerts');
      if (aRes.ok) {
        const aData = await aRes.json();
        const alertList = Array.isArray(aData) ? aData : (aData.alerts || []);
        renderAlerts(alertList);
      }

      // 2. Fetch Multi-Horizon Forecast
      const fRes = await fetch('/api/v1/prediction/forecast');
      if (fRes.ok) {
        const fData = await fRes.json();
        const forecastList = fData.forecasts ? Object.values(fData.forecasts) : (fData.zone_forecasts || []);
        renderForecastTable(forecastList);
      }
    } catch (err) {
      console.warn('Error fetching predictions:', err);
    }
  }

  function renderAlerts(alerts) {
    const container = document.getElementById('alerts-feed-container');
    if (!container) return;

    if (!alerts || alerts.length === 0) {
      container.innerHTML = `
        <div style="background:#0f172a; border:1px solid #1e293b; border-radius:6px; padding:0.85rem; text-align:center;">
          <i class="fa-solid fa-circle-check" style="color:#10b981; font-size:1.25rem; margin-bottom:4px;"></i>
          <div style="font-size:0.8rem; font-weight:600; color:#f8fafc;">All Sectors Within Safety Thresholds</div>
          <div style="font-size:0.7rem; color:#94a3b8;">Crowd momentum is stable. No stampede surge predicted.</div>
        </div>
      `;
      return;
    }

    let html = '';
    alerts.forEach(a => {
      const sev = a.severity || 'MODERATE';
      html += `
        <div class="alert-card ${sev}">
          <div class="alert-header">
            <span class="alert-badge ${sev}">${sev}</span>
            <span style="font-size:0.7rem; color:#94a3b8; font-family:var(--font-mono);">${a.zone_id}</span>
          </div>
          <div class="alert-title">${a.title || a.zone_name || 'Stampede Alert'}</div>
          <div class="alert-body">${a.description || a.trigger_metric || 'Elevated crowd density detected'}</div>
          <div class="alert-rec"><i class="fa-solid fa-bullhorn"></i> Action: ${a.recommended_action || a.recommended_action_summary || 'Monitor sector'}</div>
        </div>
      `;
    });

    container.innerHTML = html;
  }

  function renderForecastTable(forecasts) {
    const container = document.getElementById('forecast-table-container');
    if (!container) return;

    if (!forecasts || forecasts.length === 0) {
      container.innerHTML = '<div style="font-size:0.75rem; color:#94a3b8;">No forecast data available.</div>';
      return;
    }

    let html = `
      <table style="width:100%; border-collapse:collapse; font-size:0.72rem; table-layout:fixed;">
        <thead>
          <tr style="border-bottom:1px solid #334155; color:#94a3b8;">
            <th style="padding:5px 6px 5px 0; text-align:left; width:46%;">Sector</th>
            <th style="padding:5px 4px; text-align:right; width:13%;">Now</th>
            <th style="padding:5px 4px; text-align:right; width:13%;">T+5</th>
            <th style="padding:5px 4px; text-align:right; width:14%;">T+15</th>
            <th style="padding:5px 0 5px 4px; text-align:right; width:14%;">Risk</th>
          </tr>
        </thead>
        <tbody>
    `;

    forecasts.slice(0, 8).forEach(f => {
      const nowD = f.current_density_psm ? f.current_density_psm.toFixed(2) : (f.current_density ? f.current_density.toFixed(2) : '--');
      const t5Obj = f.horizons ? f.horizons['T+5'] : f.forecast_t_plus_5_min;
      const t15Obj = f.horizons ? f.horizons['T+15'] : f.forecast_t_plus_15_min;
      const t5 = t5Obj ? t5Obj.predicted_density_psm.toFixed(2) : '--';
      const t15 = t15Obj ? t15Obj.predicted_density_psm.toFixed(2) : '--';
      const prob = t15Obj ? Math.round(t15Obj.stampede_probability * 100) : (f.stampede_probability ? Math.round(f.stampede_probability * 100) : 0);
      const probColor = prob > 50 ? COLOR_RED : (prob > 25 ? COLOR_YELLOW : COLOR_GREEN);
      const shortName = (f.name || f.zone_id).replace('GHAT_', '').replace('HOLDING_', '');

      html += `
        <tr style="border-bottom:1px dashed #1e293b;">
          <td style="padding:6px 6px 6px 0; font-weight:600; color:#f8fafc; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;" title="${shortName}">${shortName}</td>
          <td style="padding:6px 4px; text-align:right; font-family:var(--font-mono); color:#cbd5e1;">${nowD}</td>
          <td style="padding:6px 4px; text-align:right; font-family:var(--font-mono); color:#38bdf8;">${t5}</td>
          <td style="padding:6px 4px; text-align:right; font-family:var(--font-mono); color:${probColor};">${t15}</td>
          <td style="padding:6px 0 6px 4px; text-align:right; font-weight:700; font-family:var(--font-mono); color:${probColor};">${prob}%</td>
        </tr>
      `;
    });

    html += '</tbody></table>';
    container.innerHTML = html;
  }

  // --- Tab 2: Calculate Evacuation Route ---
  async function solveEvacuationRoute(e) {
    if (e) e.preventDefault();

    const source = document.getElementById('evac-source').value;
    const target = document.getElementById('evac-target').value;
    const count = parseInt(document.getElementById('evac-count').value, 10) || 5000;
    const allowEmergency = document.getElementById('evac-emergency-corridors').checked;

    const btn = document.getElementById('btn-calc-evac');
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Calculating Egress Path...';
    btn.disabled = true;

    try {
      const res = await fetch('/api/v1/routing/evacuate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          source_zone_id: source,
          target_zone_id: target,
          evacuee_count: count,
          allow_emergency_corridors: allowEmergency
        })
      });

      if (res.ok) {
        const data = await res.json();
        renderEvacuationSolution(data);
      } else {
        alert('Could not find viable evacuation path between selected sectors.');
      }
    } catch (err) {
      console.error('Evacuation request error:', err);
    } finally {
      btn.innerHTML = '<i class="fa-solid fa-calculator"></i> Compute Safest Evacuation Path';
      btn.disabled = false;
    }
  }

  function renderEvacuationSolution(sol) {
    const box = document.getElementById('route-result-box');
    box.style.display = 'block';

    const primary = sol.primary_evacuation_path || sol.primary_path;
    const estTime = primary ? primary.estimated_egress_time_mins : (sol.estimated_evacuation_time_minutes || '--');
    const safetyScore = primary && primary.safety_score ? `${Math.round(primary.safety_score)}/100` : (sol.bottleneck_factor ? `${sol.bottleneck_factor.toFixed(1)}x` : 'Optimal');

    document.getElementById('res-evac-time').textContent = `${estTime} min`;
    document.getElementById('res-bottleneck').textContent = safetyScore;

    // Render Steps
    const stepsList = document.getElementById('res-primary-steps');
    stepsList.innerHTML = '';

    if (primary && primary.path_nodes) {
      primary.path_nodes.forEach((node, idx) => {
        const isStart = idx === 0;
        const isEnd = idx === primary.path_nodes.length - 1;
        const icon = isStart ? 'fa-flag-checkered' : (isEnd ? 'fa-shield-halved' : 'fa-arrow-down');
        const color = isStart ? '#38bdf8' : (isEnd ? '#10b981' : '#94a3b8');

        const li = document.createElement('li');
        li.className = 'path-step-item';
        li.innerHTML = `
          <i class="fa-solid ${icon}" style="color:${color}; width:16px;"></i>
          <span style="color:${color}; font-weight:600;">${node}</span>
        `;
        stepsList.appendChild(li);
      });
    }

    // Render Detours if any
    const detourBox = document.getElementById('res-detour-container');
    const detourSteps = document.getElementById('res-detour-steps');
    const detours = sol.alternative_detour_paths || sol.detour_paths || [];
    if (detours.length > 0) {
      detourBox.style.display = 'block';
      const detour = detours[0];
      const splitPct = sol.flow_split_recommendation ? (sol.flow_split_recommendation[detour.path_id] || 0.35) * 100 : (detour.flow_split_percentage || 35);
      document.getElementById('res-split-pct').textContent = `${Math.round(splitPct)}%`;

      detourSteps.innerHTML = '';
      detour.path_nodes.forEach(node => {
        const li = document.createElement('li');
        li.className = 'path-step-item';
        li.innerHTML = `<i class="fa-solid fa-code-fork" style="color:#f59e0b; width:16px;"></i> <span>${node}</span>`;
        detourSteps.appendChild(li);
      });
    } else {
      detourBox.style.display = 'none';
    }

    // Draw route path on Leaflet Map
    drawEvacuationPathOnMap(primary, detours);
  }

  function drawEvacuationPathOnMap(primary, detours) {
    state.evacuationLayer.clearLayers();

    if (!primary || !primary.path_nodes) return;

    // Collect coordinates of nodes
    const primaryPoints = [];
    primary.path_nodes.forEach(nodeId => {
      const zObj = state.zonesData[nodeId];
      if (zObj && zObj.feature && zObj.feature.properties && zObj.feature.properties.centroid) {
        const c = zObj.feature.properties.centroid;
        primaryPoints.push([c[1], c[0]]); // Leaflet lat, lon
      }
    });

    if (primaryPoints.length >= 2) {
      // Glow background line
      L.polyline(primaryPoints, {
        color: COLOR_CYAN,
        weight: 8,
        opacity: 0.4
      }).addTo(state.evacuationLayer);

      // Main animated cyan dashed line
      L.polyline(primaryPoints, {
        color: '#ffffff',
        weight: 3,
        dashArray: '8, 8',
        opacity: 0.95
      }).addTo(state.evacuationLayer);

      // Fit map bounds to show full route
      state.map.fitBounds(L.latLngBounds(primaryPoints).pad(0.2));
    }
  }

  // --- Tab 3: Tactical Prescriptions ---
  async function fetchPrescriptions() {
    const container = document.getElementById('prescriptions-feed-container');
    try {
      const res = await fetch('/api/v1/routing/prescriptions');
      if (res.ok) {
        const data = await res.json();
        renderPrescriptions(data.prescriptions || []);
      }
    } catch (err) {
      console.warn('Error fetching prescriptions:', err);
    }
  }

  function renderPrescriptions(prescriptions) {
    const container = document.getElementById('prescriptions-feed-container');
    if (!container) return;

    if (!prescriptions || prescriptions.length === 0) {
      container.innerHTML = `
        <div style="background:#0f172a; border:1px solid #1e293b; border-radius:6px; padding:0.85rem; text-align:center;">
          <i class="fa-solid fa-circle-check" style="color:#10b981; font-size:1.25rem; margin-bottom:4px;"></i>
          <div style="font-size:0.8rem; font-weight:600; color:#f8fafc;">Standard Movement Protocol</div>
          <div style="font-size:0.7rem; color:#94a3b8;">Normal pedestrian circulation. No emergency gating required.</div>
        </div>
      `;
      return;
    }

    let html = '';
    prescriptions.forEach(p => {
      const target = p.target_zone_id || p.target_zone_or_corridor_id || (p.corridor_id || 'SECTOR');
      const title = p.title || p.action_title || 'Crowd Intervention';
      const detail = p.instruction || p.operational_details || '';
      const paScript = p.pa_announcement_script || (p.category === 'PA_ANNOUNCEMENT' ? detail : null);

      html += `
        <div class="prescription-card">
          <div class="prescription-target"><i class="fa-solid fa-shield-halved"></i> ${target} [${p.priority || 'HIGH'}]</div>
          <div class="prescription-action">${title}</div>
          <div class="prescription-detail">${detail}</div>
          ${p.rationale ? `<div style="font-size:0.7rem; color:#94a3b8; margin-top:4px;">Rationale: ${p.rationale}</div>` : ''}
          ${paScript ? `
            <div class="prescription-pa">
              <i class="fa-solid fa-bullhorn"></i> PA Announcement:<br/>"${paScript}"
            </div>
          ` : ''}
        </div>
      `;
    });

    container.innerHTML = html;
  }

  // --- Tab 4: Simulator Controls ---
  async function setSimulatorScenario(scenarioName) {
    try {
      const res = await fetch('/api/v1/telemetry/simulator/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action: 'set_scenario', scenario: scenarioName })
      });
      if (res.ok) {
        console.log(`Scenario set to: ${scenarioName}`);
      }
    } catch (err) {
      console.warn('Error setting simulator scenario:', err);
    }
  }

  async function injectCrowdSurge() {
    const zoneId = document.getElementById('surge-target-zone').value;
    const count = parseInt(document.getElementById('surge-pilgrim-count').value, 10) || 5000;

    const btn = document.getElementById('btn-inject-surge');
    btn.disabled = true;

    try {
      const res = await fetch('/api/v1/telemetry/simulator/control', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          action: 'inject_surge',
          surge_zone_id: zoneId,
          surge_count: count
        })
      });

      if (res.ok) {
        btn.innerHTML = `<i class="fa-solid fa-check"></i> Injected +${count.toLocaleString()}!`;
        setTimeout(() => {
          btn.innerHTML = '<i class="fa-solid fa-burst"></i> Inject Instant Crowd Surge';
          btn.disabled = false;
        }, 1500);
      }
    } catch (err) {
      console.warn('Error injecting surge:', err);
      btn.disabled = false;
    }
  }

  async function pauseSimulator() {
    await fetch('/api/v1/telemetry/simulator/control', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'pause' })
    });
  }

  async function resumeSimulator() {
    await fetch('/api/v1/telemetry/simulator/control', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action: 'resume' })
    });
  }

  // --- Live Clock ---
  function updateLiveClock() {
    const clock = document.getElementById('live-clock');
    if (!clock) return;
    const now = new Date();
    clock.textContent = now.toUTCString().slice(17, 25) + ' UTC | ' + now.toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata' }) + ' IST';
  }

  // --- Setup UI Event Listeners ---
  function setupEvents() {
    // Tabs Navigation
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        document.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
        document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

        btn.classList.add('active');
        const tabId = btn.getAttribute('data-tab');
        state.activeTab = tabId;
        const targetTab = document.getElementById(tabId);
        if (targetTab) targetTab.classList.add('active');

        if (tabId === 'tab-predictions') fetchPredictions();
        if (tabId === 'tab-prescriptions') fetchPrescriptions();
      });
    });

    // Map Tool Buttons
    document.getElementById('btn-toggle-zones').addEventListener('click', function () {
      state.layerVisibility.zones = !state.layerVisibility.zones;
      this.classList.toggle('active', state.layerVisibility.zones);
      if (state.layerVisibility.zones) state.zonesLayer.addTo(state.map);
      else state.map.removeLayer(state.zonesLayer);
    });

    document.getElementById('btn-toggle-corridors').addEventListener('click', function () {
      state.layerVisibility.corridors = !state.layerVisibility.corridors;
      this.classList.toggle('active', state.layerVisibility.corridors);
      if (state.layerVisibility.corridors) state.corridorsLayer.addTo(state.map);
      else state.map.removeLayer(state.corridorsLayer);
    });

    document.getElementById('btn-toggle-pontoons').addEventListener('click', function () {
      state.layerVisibility.pontoons = !state.layerVisibility.pontoons;
      this.classList.toggle('active', state.layerVisibility.pontoons);
      if (state.layerVisibility.pontoons) state.pontoonsLayer.addTo(state.map);
      else state.map.removeLayer(state.pontoonsLayer);
    });

    document.getElementById('btn-center-sangam').addEventListener('click', () => {
      state.map.setView(SANGAM_COORDS, DEFAULT_ZOOM);
    });

    // Form Submissions & Buttons
    document.getElementById('evacuation-form').addEventListener('submit', solveEvacuationRoute);
    document.getElementById('btn-refresh-alerts').addEventListener('click', fetchPredictions);
    document.getElementById('btn-refresh-prescriptions').addEventListener('click', fetchPrescriptions);

    // Scenario Switcher Buttons
    document.querySelectorAll('.scenario-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const scen = btn.getAttribute('data-scenario');
        setSimulatorScenario(scen);
      });
    });

    // Surge Injector & Sim Controls
    document.getElementById('btn-inject-surge').addEventListener('click', injectCrowdSurge);
    document.getElementById('btn-sim-pause').addEventListener('click', pauseSimulator);
    document.getElementById('btn-sim-resume').addEventListener('click', resumeSimulator);

    // Live clock timer
    setInterval(updateLiveClock, 1000);
    updateLiveClock();

    // Auto-refresh predictions every 10 seconds
    setInterval(() => {
      if (state.activeTab === 'tab-predictions') fetchPredictions();
      if (state.activeTab === 'tab-prescriptions') fetchPrescriptions();
    }, 10000);
  }

  // --- Bootstrap Application ---
  window.addEventListener('DOMContentLoaded', () => {
    initMap();
    loadSpatialGraph();
    connectSSE();
    setupEvents();
    fetchPredictions();
  });

  // Export to window for inline onclick handlers
  window.kumbhApp = {
    selectZone
  };

})();
