/* ── Map module ────────────────────────────────────────────────────────────
   Handles Leaflet map initialization, marker placement, and popup rendering.
   Uses OpenStreetMap tiles (no API key required).
──────────────────────────────────────────────────────────────────────────── */

const MapModule = (() => {
  let map = null;
  let markersLayer = null;
  let targetMarker = null;

  const PLATFORM_COLORS = {
    Swiggy:   '#FF5722',
    Zomato:   '#E23744',
    Dineout:  '#1A73E8',
    MagicPin: '#7C4DFF',
  };

  // Default center: Bangalore
  const DEFAULT_CENTER = [12.9716, 77.5946];
  const DEFAULT_ZOOM   = 13;

  // ── Initialise map ────────────────────────────────────────────────────────
  function init() {
    if (map) return;

    map = L.map('map', {
      center: DEFAULT_CENTER,
      zoom: DEFAULT_ZOOM,
      zoomControl: true,
      attributionControl: false,
    });

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      maxZoom: 19,
      subdomains: 'abcd',
    }).addTo(map);

    markersLayer = L.layerGroup().addTo(map);
  }

  // ── Custom SVG marker ─────────────────────────────────────────────────────
  function makeIcon(color, size = 30) {
    const svg = `
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 36" width="${size}" height="${size * 1.3}">
        <path d="M12 0C5.37 0 0 5.37 0 12c0 9 12 24 12 24S24 21 24 12C24 5.37 18.63 0 12 0z"
              fill="${color}" stroke="rgba(0,0,0,0.3)" stroke-width="1"/>
        <circle cx="12" cy="12" r="5" fill="white" opacity="0.9"/>
      </svg>`;
    return L.divIcon({
      html: svg,
      className: '',
      iconSize: [size, size * 1.3],
      iconAnchor: [size / 2, size * 1.3],
      popupAnchor: [0, -(size * 1.3)],
    });
  }

  function makeTargetIcon() {
    const svg = `
      <svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 36" width="38" height="50">
        <path d="M12 0C5.37 0 0 5.37 0 12c0 9 12 24 12 24S24 21 24 12C24 5.37 18.63 0 12 0z"
              fill="#f5c842" stroke="rgba(0,0,0,0.4)" stroke-width="1"/>
        <text x="12" y="16" text-anchor="middle" font-size="11" fill="#000" font-weight="bold">★</text>
      </svg>`;
    return L.divIcon({ html: svg, className: '', iconSize: [38, 50], iconAnchor: [19, 50], popupAnchor: [0, -50] });
  }

  // ── Build popup HTML ──────────────────────────────────────────────────────
  function buildPopup(restaurant, isTarget = false) {
    const d = restaurant.best_deal;
    const color = PLATFORM_COLORS[d.platform] || '#7c6af7';
    const star = '★'.repeat(Math.round(restaurant.rating)) + '☆'.repeat(5 - Math.round(restaurant.rating));
    const distStr = restaurant.distance_km != null ? `📍 ${restaurant.distance_km} km away` : '';
    return `
      <div style="min-width:180px">
        ${isTarget ? '<div style="font-size:10px;color:#f5c842;font-weight:700;margin-bottom:4px">🎯 YOUR SEARCH</div>' : ''}
        <div class="popup-name">${restaurant.name}</div>
        <div class="popup-cuisine">${restaurant.cuisine} · <span style="color:#f5c842">${star}</span></div>
        <span class="popup-platform-badge" style="background:${color}">${d.platform}</span>
        <div class="popup-deal">
          <span class="popup-price-final">₹${d.final_price}</span>
          <span class="popup-price-orig"> ₹${d.original_price}</span>
          <div class="popup-savings">Saves ${d.savings_pct}%</div>
        </div>
        ${d.top_coupon ? `<div class="popup-coupon">🏷 Use: <strong>${d.top_coupon}</strong></div>` : ''}
        ${distStr ? `<div class="popup-dist">${distStr}</div>` : ''}
      </div>`;
  }

  // ── Place target restaurant marker ────────────────────────────────────────
  function setTarget(lat, lng, restaurant) {
    init();
    if (targetMarker) targetMarker.remove();
    targetMarker = L.marker([lat, lng], { icon: makeTargetIcon(), zIndexOffset: 1000 })
      .addTo(map)
      .bindPopup(buildPopup(restaurant, true), { maxWidth: 220 })
      .openPopup();
    map.setView([lat, lng], DEFAULT_ZOOM, { animate: true });
  }

  // ── Place nearby restaurant markers ──────────────────────────────────────
  function setNearby(restaurants) {
    init();
    markersLayer.clearLayers();

    restaurants.forEach(r => {
      const color = PLATFORM_COLORS[r.best_deal.platform] || '#7c6af7';
      const marker = L.marker([r.lat, r.lng], { icon: makeIcon(color) })
        .bindPopup(buildPopup(r), { maxWidth: 220 });
      marker.on('click', () => marker.openPopup());
      markersLayer.addLayer(marker);
    });
  }

  // ── Pan to a restaurant ───────────────────────────────────────────────────
  function panTo(lat, lng) {
    init();
    map.setView([lat, lng], 15, { animate: true });
  }

  // ── Geocode city name and move map ────────────────────────────────────────
  async function geocodeCity(city) {
    try {
      const res = await fetch(`/api/geocode?q=${encodeURIComponent(city + ', India')}`);
      const data = await res.json();
      if (data && data[0]) {
        const lat = parseFloat(data[0].lat);
        const lng = parseFloat(data[0].lon);
        init();
        map.setView([lat, lng], DEFAULT_ZOOM, { animate: true });
        return { lat, lng };
      }
    } catch (_) {}
    return null;
  }

  // ── Fit all markers in view ───────────────────────────────────────────────
  function fitAll(restaurants, targetLat, targetLng) {
    init();
    const latlngs = restaurants.map(r => [r.lat, r.lng]);
    if (targetLat != null) latlngs.push([targetLat, targetLng]);
    if (latlngs.length > 0) {
      map.fitBounds(L.latLngBounds(latlngs).pad(0.15), { animate: true, maxZoom: 15 });
    }
  }

  return { init, setTarget, setNearby, panTo, geocodeCity, fitAll };
})();
