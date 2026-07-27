// Catalog page: wishlist + owned toggles

document.querySelectorAll('.wishlist-btn').forEach(btn => {
  btn.addEventListener('click', async (e) => {
    e.preventDefault();
    const gameId = btn.dataset.gameId;
    const res = await fetch(`/catalog/action/wishlist/${gameId}/`, {
      method: 'POST',
      headers: { 'X-CSRFToken': getCsrf() }
    });
    if (!res.ok) return;
    const data = await res.json();
    if (data.action === 'added') {
      btn.textContent = '♥';
      btn.classList.add('active');
      btn.title = 'Убрать из вишлиста';
      showNotification('Добавлено в вишлист');
    } else {
      btn.textContent = '♡';
      btn.classList.remove('active');
      btn.title = 'В вишлист';
    }
  });
});

window.toggleOwnedMenu = function(e, gameId) {
  e.preventDefault();
  e.stopPropagation();
  const menu = document.getElementById('owned-menu-' + gameId);
  if (!menu) return;
  
  // Close all other open menus
  document.querySelectorAll('.owned-menu').forEach(m => {
    if (m.id !== 'owned-menu-' + gameId) m.style.display = 'none';
  });
  
  if (menu.style.display === 'none') {
    menu.style.display = 'block';
  } else {
    menu.style.display = 'none';
  }
};

document.addEventListener('click', function(e) {
  if (!e.target.closest('.owned-dropdown-container') && !e.target.closest('.owned-btn-lg-container')) {
    document.querySelectorAll('.owned-menu').forEach(m => m.style.display = 'none');
  }
});

window.submitOwnedPlatform = async function(e, gameId, platform) {
  e.preventDefault();
  e.stopPropagation();
  
  document.querySelectorAll('.owned-menu').forEach(m => m.style.display = 'none');
  
  const res = await fetch(`/catalog/action/owned/${gameId}/`, {
    method: 'POST',
    headers: { 
      'X-CSRFToken': getCsrf(),
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ platform: platform })
  });
  if (!res.ok) return;
  const data = await res.json();
  
  // Update UI for index/catalog view
  const btn = document.querySelector(`.owned-btn[data-game-id="${gameId}"]`);
  if (btn) {
    const card = btn.closest('.game-card');
    if (data.action === 'added') {
      btn.textContent = '✓';
      btn.classList.add('active');
      card?.classList.add('owned');
      showNotification(`Добавлено в библиотеку (${data.platform})`);
    } else {
      btn.textContent = '+';
      btn.classList.remove('active');
      card?.classList.remove('owned');
      showNotification(`Удалено из библиотеки (${data.platform})`);
    }
  }
  
  // Update UI for product detail view
  const btnLg = document.getElementById('ownedBtn');
  if (btnLg && btnLg.dataset.gameId == gameId) {
    if (data.action === 'added') {
      btnLg.classList.add('active');
      btnLg.innerHTML = `<svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg> В библиотеке (${data.platform})`;
      showNotification(`Добавлено в библиотеку (${data.platform})`);
    } else {
      btnLg.classList.remove('active');
      btnLg.innerHTML = `<svg class="icon-sm" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"></path><polyline points="22 4 12 14.01 9 11.01"></polyline></svg> Уже есть в библиотеке?`;
      showNotification(`Удалено из библиотеки (${data.platform})`);
    }
  }
};

// Auto-submit filter form on select change
document.querySelectorAll('#filterForm select').forEach(sel => {
  sel.addEventListener('change', () => document.getElementById('filterForm').submit());
});

