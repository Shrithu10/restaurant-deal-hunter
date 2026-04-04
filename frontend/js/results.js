/* ── Results renderer ─────────────────────────────────────────────────────
   Renders the recommendation JSON from /api/search into the results panel.
──────────────────────────────────────────────────────────────────────────── */

const ResultsModule = (() => {

  const PLATFORM_COLORS = {
    Swiggy:   '#FF5722',
    Zomato:   '#E23744',
    Dineout:  '#1A73E8',
    MagicPin: '#7C4DFF',
  };

  const PLATFORM_ICONS = {
    Swiggy:   '🛵',
    Zomato:   '🍽️',
    Dineout:  '🏛️',
    MagicPin: '📍',
  };

  function color(platform) { return PLATFORM_COLORS[platform] || '#7c6af7'; }
  function icon(platform)  { return PLATFORM_ICONS[platform] || '⚡'; }

  // ── Render best option card ────────────────────────────────────────────────
  function renderBest(best, restaurantName) {
    const c = color(best.platform);
    const stepsHtml = best.steps.map(s => `
      <div class="step-item">
        <span class="step-dot">›</span>
        <span>${s}</span>
      </div>`).join('');

    const etaChip = best.eta_minutes
      ? `<span class="meta-chip">⏱ ~${best.eta_minutes} min</span>` : '';
    const ratingChip = best.rating
      ? `<span class="meta-chip">⭐ ${best.rating}/5</span>` : '';
    const typeChip = `<span class="meta-chip">${best.listing_type === 'delivery' ? '🛵 Delivery' : '🏛️ Dine-in'}</span>`;

    return `
      <div class="best-card">
        <div class="best-badge">🏆 BEST DEAL</div>
        <div class="best-header">
          <div>
            <div class="best-platform-name">
              ${icon(best.platform)} ${best.platform}
              <span class="platform-badge" style="background:${c}">${best.listing_type}</span>
            </div>
          </div>
          <div class="price-block">
            <div class="final-price">₹${best.final_price}</div>
            <div class="original-price">₹${best.original_price}</div>
            <div class="savings-badge">Save ₹${best.total_discount} · ${best.savings_pct}% off</div>
          </div>
        </div>
        <div class="steps-list">
          <div class="steps-list-title">How to get this deal</div>
          ${stepsHtml}
        </div>
        <div class="meta-row">
          ${typeChip}${etaChip}${ratingChip}
        </div>
      </div>`;
  }

  // ── Render alternatives ────────────────────────────────────────────────────
  function renderAlts(alternatives) {
    if (!alternatives.length) return '';
    const cards = alternatives.map(alt => {
      const c = color(alt.platform);
      const topStep = alt.steps[0] || '';
      const etaStr = alt.eta_minutes ? `· ⏱ ~${alt.eta_minutes} min` : '';
      const ratingStr = alt.rating ? `· ⭐ ${alt.rating}` : '';
      return `
        <div class="alt-card" onclick="MapModule.panTo(0,0)">
          <div class="alt-rank">#${alt.rank}</div>
          <div class="alt-info">
            <div class="alt-platform">
              <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${c};margin-right:6px;vertical-align:middle"></span>
              ${icon(alt.platform)} ${alt.platform}
            </div>
            <div class="alt-type">${alt.listing_type}${etaStr}${ratingStr}</div>
            <div class="alt-steps">${topStep}</div>
          </div>
          <div class="alt-price-block">
            <div class="alt-final">₹${alt.final_price}</div>
            <div class="alt-orig">₹${alt.original_price}</div>
            <div class="alt-pct">-${alt.savings_pct}%</div>
          </div>
        </div>`;
    }).join('');

    return `
      <div class="section-title">⚡ Alternatives</div>
      <div class="alt-cards">${cards}</div>`;
  }

  // ── Render verdict ─────────────────────────────────────────────────────────
  function renderVerdict(verdict, note) {
    const noteHtml = note ? `<div class="verdict-note">${note}</div>` : '';
    return `
      <div class="verdict-card">
        <div class="verdict-icon">💡</div>
        <div>
          <div class="verdict-text">${verdict}</div>
          ${noteHtml}
        </div>
      </div>`;
  }

  // ── Render platform comparison table ──────────────────────────────────────
  function renderComparison(rec) {
    // Collect all platforms from best + alts
    const rows = [rec.best, ...rec.alternatives].map((item, i) => ({
      platform: item.platform,
      type: item.listing_type,
      original: item.original_price,
      final: item.final_price,
      savings: item.total_discount,
      pct: item.savings_pct,
      rating: item.rating,
      isBest: i === 0,
    }));

    const rowsHtml = rows.map(r => {
      const c = color(r.platform);
      return `
        <tr class="${r.isBest ? 'best-row' : ''}">
          <td>
            <span class="platform-color-dot" style="background:${c}"></span>
            ${r.isBest ? '<strong>' : ''}${r.platform}${r.isBest ? '</strong>' : ''}
          </td>
          <td>${r.type}</td>
          <td>₹${r.original}</td>
          <td><strong style="color:#22c55e">₹${r.final}</strong></td>
          <td style="color:#22c55e">₹${r.savings} (${r.pct}%)</td>
          <td>${r.rating ? r.rating + '/5' : '—'}</td>
        </tr>`;
    }).join('');

    return `
      <div class="section-title">📊 Platform Comparison</div>
      <div class="comparison-card">
        <table>
          <thead>
            <tr>
              <th>Platform</th><th>Type</th><th>Original</th>
              <th>Final</th><th>You Save</th><th>Rating</th>
            </tr>
          </thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>`;
  }

  // ── Main render entry ──────────────────────────────────────────────────────
  function render(rec) {
    const html = [
      renderBest(rec.best, rec.restaurant_name),
      renderVerdict(rec.verdict, rec.preference_note),
      renderAlts(rec.alternatives),
      renderComparison(rec),
    ].join('');

    document.getElementById('results-placeholder').classList.add('hidden');
    const content = document.getElementById('results-content');
    content.innerHTML = html;
    content.classList.remove('hidden');
    content.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  // ── Skeleton loader ────────────────────────────────────────────────────────
  function showSkeleton() {
    document.getElementById('results-placeholder').classList.add('hidden');
    const content = document.getElementById('results-content');
    content.innerHTML = `
      <div class="best-card" style="padding:24px">
        <div class="skeleton" style="height:20px;width:100px;margin-bottom:16px"></div>
        <div class="skeleton" style="height:32px;width:60%;margin-bottom:12px"></div>
        <div class="skeleton" style="height:24px;width:40%"></div>
      </div>
      <div class="alt-card"><div class="skeleton" style="height:60px;width:100%"></div></div>
      <div class="alt-card"><div class="skeleton" style="height:60px;width:100%"></div></div>`;
    content.classList.remove('hidden');
  }

  function clear() {
    document.getElementById('results-placeholder').classList.remove('hidden');
    const content = document.getElementById('results-content');
    content.innerHTML = '';
    content.classList.add('hidden');
  }

  return { render, showSkeleton, clear };
})();
