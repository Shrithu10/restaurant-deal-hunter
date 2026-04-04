/* ── App controller ───────────────────────────────────────────────────────
   Wires together the search form, Results module, and Map module.
──────────────────────────────────────────────────────────────────────────── */

MapModule.init();

let lastCity = null;
let lastRestaurant = null;

// ── Toast notification ─────────────────────────────────────────────────────
function showToast(msg, duration = 3500) {
  let toast = document.getElementById('app-toast');
  if (!toast) {
    toast = document.createElement('div');
    toast.id = 'app-toast';
    toast.className = 'toast';
    document.body.appendChild(toast);
  }
  toast.textContent = msg;
  toast.classList.add('show');
  setTimeout(() => toast.classList.remove('show'), duration);
}

// ── Set loading state ──────────────────────────────────────────────────────
function setLoading(on) {
  const btn    = document.getElementById('btn-search');
  const label  = document.getElementById('btn-label');
  const spinner = document.getElementById('btn-spinner');
  btn.disabled = on;
  label.classList.toggle('hidden', on);
  spinner.classList.toggle('hidden', !on);
}

// ── Render nearby list (sidebar) ──────────────────────────────────────────
function renderNearbyList(restaurants) {
  const container = document.getElementById('nearby-list');
  if (!restaurants.length) { container.innerHTML = ''; return; }

  const PLATFORM_COLORS = {
    Swiggy: '#FF5722', Zomato: '#E23744', Dineout: '#1A73E8', MagicPin: '#7C4DFF',
  };

  container.innerHTML = restaurants.map(r => {
    const c = PLATFORM_COLORS[r.best_deal.platform] || '#7c6af7';
    return `
      <div class="nearby-item" onclick="MapModule.panTo(${r.lat}, ${r.lng})">
        <div class="nearby-dot" style="background:${c}"></div>
        <div class="nearby-info">
          <div class="nearby-name">${r.name}</div>
          <div class="nearby-meta">${r.cuisine} · ${r.distance_km} km · ⭐${r.rating}</div>
        </div>
        <div class="nearby-deal">
          <div class="nearby-price">₹${r.best_deal.final_price}</div>
          <div class="nearby-savings">${r.best_deal.savings_pct}% off</div>
        </div>
      </div>`;
  }).join('');
}

// ── Load nearby restaurants ───────────────────────────────────────────────
async function loadNearby(city, restaurantName) {
  try {
    const res = await fetch('/api/nearby', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ city, restaurant_name: restaurantName, count: 12 }),
    });
    const data = await res.json();
    if (data.success && data.restaurants.length) {
      MapModule.setNearby(data.restaurants);
      renderNearbyList(data.restaurants);

      // Build a fake target restaurant for the target marker
      const target = {
        name: restaurantName || 'Your search',
        cuisine: '',
        distance_km: null,
        rating: 0,
        best_deal: {
          platform: 'Swiggy',
          original_price: 0,
          final_price: 0,
          savings_pct: 0,
          top_coupon: null,
          order_type: 'delivery',
          color: '#FF5722',
        },
      };

      // Try to geocode the city to place target marker
      const geo = await MapModule.geocodeCity(city || 'Bangalore');
      if (geo) {
        MapModule.setTarget(geo.lat, geo.lng, target);
      }
      MapModule.fitAll(data.restaurants, geo?.lat, geo?.lng);

      const subtitle = document.getElementById('map-subtitle');
      if (subtitle) subtitle.textContent = `${data.restaurants.length} restaurants nearby`;
    }
  } catch (err) {
    console.warn('Nearby load failed:', err);
  }
}

// ── Main search ───────────────────────────────────────────────────────────
async function runSearch() {
  const restaurantName = document.getElementById('inp-restaurant').value.trim();
  const city           = document.getElementById('inp-city').value.trim();
  const orderType      = document.getElementById('inp-type').value;
  const cardsRaw       = document.getElementById('inp-cards').value.trim();
  const cards          = cardsRaw ? cardsRaw.split(',').map(c => c.trim()).filter(Boolean) : [];

  if (!restaurantName) {
    showToast('Please enter a restaurant name.');
    document.getElementById('inp-restaurant').focus();
    return;
  }

  setLoading(true);
  ResultsModule.showSkeleton();

  // Load map / nearby in parallel (don't block main results)
  if (city !== lastCity || restaurantName !== lastRestaurant) {
    lastCity = city;
    lastRestaurant = restaurantName;
    loadNearby(city, restaurantName); // fire & forget
  }

  try {
    const res = await fetch('/api/search', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        restaurant_name: restaurantName,
        city: city || null,
        order_type: orderType || null,
        cards,
      }),
    });

    const data = await res.json();

    if (!res.ok || data.error) {
      showToast(data.error || 'Something went wrong.');
      ResultsModule.clear();
      return;
    }

    ResultsModule.render(data.recommendation);

  } catch (err) {
    showToast('Network error — is the server running?');
    ResultsModule.clear();
    console.error(err);
  } finally {
    setLoading(false);
  }
}

// ── Keyboard shortcut: Enter to search ───────────────────────────────────
document.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey) {
    const active = document.activeElement;
    const isInput = active && ['INPUT', 'SELECT'].includes(active.tagName);
    if (isInput) runSearch();
  }
});

// ── Auto-update map on city input ─────────────────────────────────────────
document.getElementById('inp-city').addEventListener('change', async () => {
  const city = document.getElementById('inp-city').value.trim();
  if (city) await MapModule.geocodeCity(city);
});
