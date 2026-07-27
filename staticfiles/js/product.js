// Product page JS

// Wishlist button
const wishlistBtn = document.getElementById('wishlistBtn');
if (wishlistBtn) {
  wishlistBtn.addEventListener('click', async () => {
    const res = await fetch(`/catalog/action/wishlist/${GAME_ID}/`, {
      method: 'POST', headers: { 'X-CSRFToken': getCsrf() }
    });
    if (!res.ok) return;
    const data = await res.json();
    if (data.action === 'added') {
      wishlistBtn.textContent = '♥ В вишлисте';
      wishlistBtn.classList.remove('btn-outline');
      wishlistBtn.classList.add('btn-danger');
      showNotification('Добавлено в вишлист');
    } else {
      wishlistBtn.textContent = '♡ В вишлист';
      wishlistBtn.classList.remove('btn-danger');
      wishlistBtn.classList.add('btn-outline');
    }
  });
}

// SteamDB stats (online, peak, rating, review count) via server-side proxy
if (GAME_ID) {
  fetch(`/catalog/api/steamdb-stats/${GAME_ID}/`, { signal: AbortSignal.timeout(5000) })
    .then(r => r.json())
    .then(data => {
      const fmt = n => n == null ? null : Math.round(n).toLocaleString('ru-RU');

      const onlineBlock = document.getElementById('onlineBlock');
      if (onlineBlock && data.online != null) {
        document.getElementById('onlineCount').textContent = fmt(data.online);
        onlineBlock.style.display = 'flex';
      }

      const peakBlock = document.getElementById('peakTodayBlock');
      if (peakBlock && data.peak_today != null) {
        document.getElementById('peakToday').textContent = fmt(data.peak_today);
        peakBlock.style.display = 'flex';
      }

      // Update review count if server had none initially
      const rcEl = document.getElementById('reviewCountVal');
      if (rcEl && !rcEl.textContent.trim() && data.review_count != null) {
        rcEl.textContent = fmt(data.review_count);
        rcEl.closest('.pstat-block').style.display = 'flex';
      }
    })
    .catch(() => {});
}

// Load cheapest regions for Steam and other marketplaces
if (GAME_ID) {
  // Steam cheapest
  const steamBestContent = document.getElementById('steamBestContent');
  if (steamBestContent) {
    fetch(`/catalog/api/cheapest-regions/${GAME_ID}/?marketplace=steam`, { signal: AbortSignal.timeout(5000) })
      .then(r => r.json())
      .then(data => {
        if (data.results && data.results.length > 0) {
          const cheapest = data.results[0];
          const fmtPrice = Math.round(cheapest.price_rub).toLocaleString('ru-RU');
          steamBestContent.innerHTML = `
            <strong class="price-amount">${fmtPrice} ₽</strong>
            <span class="price-region-badge">${cheapest.region_name}</span>
          `;
        } else {
          steamBestContent.innerHTML = '<span class="price-unavail">Недоступно</span>';
        }
      })
      .catch(() => {
        steamBestContent.innerHTML = '<span class="price-unavail">Ошибка</span>';
      });
  }

  // Epic and GOG cheapest
  document.querySelectorAll('.best-mp-content').forEach(el => {
    const mp = el.dataset.marketplace;
    fetch(`/catalog/api/cheapest-regions/${GAME_ID}/?marketplace=${mp}`, { signal: AbortSignal.timeout(5000) })
      .then(r => r.json())
      .then(data => {
        if (data.results && data.results.length > 0) {
          const cheapest = data.results[0];
          const fmtPrice = Math.round(cheapest.price_rub).toLocaleString('ru-RU');
          el.innerHTML = `
            <strong class="price-amount">${fmtPrice} ₽</strong>
            <span class="price-region-badge">${cheapest.region_name}</span>
          `;
        } else {
          el.innerHTML = '<span class="price-unavail">Недоступно</span>';
        }
      })
      .catch(() => {
        el.innerHTML = '<span class="price-unavail">Ошибка</span>';
      });
  });
}

// Price history tabs
const phTabs = document.getElementById('phTabs');
const phContent = document.getElementById('priceHistoryContent');
if (phTabs && phContent && GAME_ID) {
  const loadHistory = (marketplace) => {
    phContent.innerHTML = '<span class="rp-loading">Загрузка...</span>';
    fetch(`/catalog/api/price-history/${GAME_ID}/?marketplace=${marketplace}`, { signal: AbortSignal.timeout(5000) })
      .then(r => r.json())
      .then(data => {
        if (data.history && data.history.length > 0) {
          const chartData = data.history.map(h => ({
            date: h.recorded_at,
            price: h.price_rub,
            original: h.original_price
          }));
          // Simple text display for now
          phContent.innerHTML = chartData.map(h => `${h.date}: ${h.price} ₽`).join('<br>');
        } else {
          phContent.innerHTML = 'История цен недоступна';
        }
      })
      .catch(() => {
        phContent.innerHTML = 'Ошибка загрузки';
      });
  };

  phTabs.addEventListener('click', (e) => {
    if (e.target.classList.contains('ph-tab')) {
      document.querySelectorAll('.ph-tab').forEach(t => t.classList.remove('active'));
      e.target.classList.add('active');
      loadHistory(e.target.dataset.mp);
    }
  });

  // Load default (Steam)
  loadHistory('steam');
}
