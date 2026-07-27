// Global utilities

function getCsrf() {
  const cookie = document.cookie.split(';').find(c => c.trim().startsWith('csrftoken='));
  return cookie ? cookie.split('=')[1].trim() : '';
}

function showNotification(text, type = 'success') {
  const container = document.querySelector('.messages-container') || (() => {
    const d = document.createElement('div');
    d.className = 'messages-container';
    document.body.appendChild(d);
    return d;
  })();

  const msg = document.createElement('div');
  msg.className = `message message-${type}`;
  msg.innerHTML = `${text}<button onclick="this.parentElement.remove()" class="msg-close">×</button>`;
  container.appendChild(msg);
  setTimeout(() => msg.remove(), 4000);
}

// User menu toggle
function toggleUserMenu() {
  const dd = document.getElementById('userDropdown');
  if (dd) dd.classList.toggle('open');
}

function toggleMobileNav() {
  const nav = document.getElementById('mobileNav');
  if (nav) nav.classList.toggle('mobile-open');
}

document.addEventListener('click', (e) => {
  if (!e.target.closest('.user-menu')) {
    document.getElementById('userDropdown')?.classList.remove('open');
  }
  if (!e.target.closest('.nav-main') && !e.target.closest('.burger-btn')) {
    document.getElementById('mobileNav')?.classList.remove('mobile-open');
  }
});

// Auto-close messages
document.querySelectorAll('.message').forEach(msg => {
  setTimeout(() => msg.remove(), 5000);
});
