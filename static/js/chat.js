// WebSocket chat for group detail page
(function() {
  let chatSocket = null;

  if (typeof GROUP_SLUG !== 'undefined' && IS_MEMBER) {
    const protocol = location.protocol === 'https:' ? 'wss' : 'ws';
    chatSocket = new WebSocket(`${protocol}://${location.host}/ws/chat/${GROUP_SLUG}/`);

    chatSocket.onopen = () => console.log('Chat connected');
    chatSocket.onclose = () => console.log('Chat disconnected');
    chatSocket.onerror = (err) => console.error('Chat WebSocket error:', err);

    chatSocket.onmessage = (e) => {
      const data = JSON.parse(e.data);
      appendMessage(data);
      
      const currentUsername = typeof CURRENT_USER_NAME !== 'undefined' ? CURRENT_USER_NAME : '';
      if (data.username !== currentUsername && typeof window.showMessage === 'function') {
        window.showMessage(`Новое сообщение от ${data.username}`, 'success');
      }
    };

    document.getElementById('chatInput')?.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        window.sendMessage();
      }
    });

    // Scroll to bottom on load
    const msgs = document.getElementById('chatMessages');
    if (msgs) msgs.scrollTop = msgs.scrollHeight;
  }

  function appendMessage(data) {
    const container = document.getElementById('chatMessages');
    if (!container) return;

    if (data.date_iso) {
      const separators = container.querySelectorAll('.chat-date-separator');
      const lastSeparator = separators.length > 0 ? separators[separators.length - 1] : null;
      const lastDate = lastSeparator ? lastSeparator.getAttribute('data-date') : null;
      
      if (lastDate !== data.date_iso) {
        const sep = document.createElement('div');
        sep.className = 'chat-date-separator';
        sep.setAttribute('data-date', data.date_iso);
        sep.innerHTML = `<span>${escapeHtml(data.date || data.date_iso)}</span>`;
        container.appendChild(sep);
      }
    }

    const currentUsername = typeof CURRENT_USER_NAME !== 'undefined' ? CURRENT_USER_NAME : '';
    const groupCreatorUsername = typeof GROUP_CREATOR_USERNAME !== 'undefined' ? GROUP_CREATOR_USERNAME : '';
    const isOwn = data.username === currentUsername;
    const isCreator = currentUsername === groupCreatorUsername;
    const canDelete = isOwn || isCreator;
    
    const div = document.createElement('div');
    div.className = `chat-msg${isOwn ? ' own' : ''}`;
    if (data.id) div.id = `msg-${data.id}`;
    
    let deleteBtnHtml = '';
    if (canDelete && data.id) {
      deleteBtnHtml = `<button onclick="deleteMessage(${data.id})" style="background: none; border: none; color: var(--text-muted); cursor: pointer; font-size: .7rem; padding: 0; margin-left: 8px; transition: color 0.2s;" onmouseover="this.style.color='#ff4d4f'" onmouseout="this.style.color='var(--text-muted)'" title="Удалить сообщение">Удалить</button>`;
    }
    
    div.innerHTML = `
      <img src="${data.avatar || '/static/img/default-avatar.png'}" alt="" class="avatar-xs">
      <div class="chat-bubble">
        <span class="chat-author">${escapeHtml(data.username)}</span>
        <p>${escapeHtml(data.message)}</p>
        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 4px;">
          <span class="chat-time">${data.timestamp}</span>
          ${deleteBtnHtml}
        </div>
      </div>
    `;
    container.appendChild(div);
    container.scrollTop = container.scrollHeight;
  }

  window.sendMessage = function() {
    const input = document.getElementById('chatInput');
    const text = input?.value.trim();
    
    if (!text) return;
    
    if (!chatSocket || chatSocket.readyState !== WebSocket.OPEN) {
      console.error('WebSocket is not open. State:', chatSocket ? chatSocket.readyState : 'null');
      alert('Ошибка: Соединение с чатом не установлено. Попробуйте обновить страницу.');
      return;
    }
    
    chatSocket.send(JSON.stringify({ message: text }));
    input.value = '';
  };

  function escapeHtml(str) {
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }
})();
