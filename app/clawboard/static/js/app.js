function getStoredTheme() {
  try { return localStorage.getItem('clawboard.theme'); } catch (_) { return null; }
}

function getPreferredTheme() {
  return window.matchMedia?.('(prefers-color-scheme: light)').matches ? 'light' : 'dark';
}

const themeIcons = {
  light: '<svg viewBox="0 0 24 24" role="img" focusable="false"><path d="M21 12.8A8.5 8.5 0 1 1 11.2 3a6.5 6.5 0 0 0 9.8 9.8Z"></path></svg>',
  dark: '<svg viewBox="0 0 24 24" role="img" focusable="false"><circle cx="12" cy="12" r="4"></circle><path d="M12 2.5v3M12 18.5v3M4.58 4.58l2.12 2.12M17.3 17.3l2.12 2.12M2.5 12h3M18.5 12h3M4.58 19.42l2.12-2.12M17.3 6.7l2.12-2.12"></path></svg>'
};

function setTheme(theme) {
  const normalizedTheme = theme === 'light' ? 'light' : 'dark';
  document.documentElement.dataset.theme = normalizedTheme;
  const toggle = document.querySelector('[data-theme-toggle]');
  const label = document.querySelector('[data-theme-label]');
  const icon = document.querySelector('[data-theme-icon]');
  const state = document.querySelector('[data-theme-state]');
  const nextTheme = normalizedTheme === 'light' ? 'dark' : 'light';
  if (toggle) {
    toggle.setAttribute('aria-label', `Switch to ${nextTheme} mode`);
    toggle.setAttribute('title', `Switch to ${nextTheme} mode`);
  }
  if (label) label.textContent = normalizedTheme === 'light' ? 'Dark mode' : 'Light mode';
  if (state) state.textContent = normalizedTheme === 'light' ? 'Light' : 'Dark';
  if (icon) icon.innerHTML = themeIcons[normalizedTheme];
  try { localStorage.setItem('clawboard.theme', normalizedTheme); } catch (_) {}
}

(function initThemeState() {
  setTheme(getStoredTheme() || document.documentElement.dataset.theme || getPreferredTheme());
})();

function setSidebarCollapsed(collapsed) {
  const shell = document.querySelector('[data-app-shell]');
  const sidebar = document.querySelector('[data-sidebar]');
  const toggle = document.querySelector('[data-sidebar-toggle]');
  if (!shell || !sidebar || !toggle) return;
  shell.classList.toggle('sidebar-collapsed', collapsed);
  sidebar.classList.toggle('is-collapsed', collapsed);
  toggle.setAttribute('aria-expanded', String(!collapsed));
  toggle.setAttribute('aria-label', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
  toggle.setAttribute('title', collapsed ? 'Expand sidebar' : 'Collapse sidebar');
  try { localStorage.setItem('clawboard.sidebarCollapsed', collapsed ? '1' : '0'); } catch (_) {}
}

(function initSidebarState() {
  try {
    setSidebarCollapsed(localStorage.getItem('clawboard.sidebarCollapsed') === '1');
  } catch (_) {
    setSidebarCollapsed(false);
  }
})();

document.addEventListener('click', (event) => {
  const sidebarToggle = event.target.closest('[data-sidebar-toggle]');
  if (sidebarToggle) {
    const sidebar = document.querySelector('[data-sidebar]');
    setSidebarCollapsed(!sidebar?.classList.contains('is-collapsed'));
    return;
  }

  const accountToggle = event.target.closest('[data-account-toggle]');
  if (accountToggle) {
    const menu = document.querySelector('[data-account-menu]');
    const expanded = accountToggle.getAttribute('aria-expanded') === 'true';
    accountToggle.setAttribute('aria-expanded', String(!expanded));
    if (menu) menu.hidden = expanded;
    return;
  }

  const accountWrap = event.target.closest('[data-account-menu-wrap]');
  if (!accountWrap) {
    const accountButton = document.querySelector('[data-account-toggle]');
    const accountMenu = document.querySelector('[data-account-menu]');
    if (accountButton && accountMenu && !accountMenu.hidden) {
      accountButton.setAttribute('aria-expanded', 'false');
      accountMenu.hidden = true;
    }
  }

  const themeToggle = event.target.closest('[data-theme-toggle]');
  if (themeToggle) {
    const currentTheme = document.documentElement.dataset.theme === 'light' ? 'light' : 'dark';
    setTheme(currentTheme === 'light' ? 'dark' : 'light');
    return;
  }

  const trigger = event.target.closest('[data-open]');
  if (trigger) {
    const target = document.getElementById(trigger.dataset.open);
    if (target) {
      target.classList.toggle('hidden');
      if (!target.classList.contains('hidden')) target.querySelector('input, textarea, select, button')?.focus();
    }
    return;
  }

  const close = event.target.closest('[data-close]');
  if (!close) return;
  const target = document.getElementById(close.dataset.close);
  if (target) target.classList.add('hidden');
});

document.addEventListener('keydown', (event) => {
  if (event.key !== 'Escape') return;
  document.querySelectorAll('.drawer:not(.hidden)').forEach((drawer) => drawer.classList.add('hidden'));
  const accountButton = document.querySelector('[data-account-toggle]');
  const accountMenu = document.querySelector('[data-account-menu]');
  if (accountButton && accountMenu && !accountMenu.hidden) {
    accountButton.setAttribute('aria-expanded', 'false');
    accountMenu.hidden = true;
    accountButton.focus();
  }
});

function showToast(message, kind = 'ok') {
  const toast = document.querySelector('[data-toast]');
  if (!toast) return;
  toast.textContent = message;
  toast.dataset.kind = kind;
  toast.hidden = false;
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => { toast.hidden = true; }, 2600);
}

function updateLaneCounts() {
  document.querySelectorAll('[data-status]').forEach((lane) => {
    const count = lane.querySelectorAll('[data-task-card]').length;
    const badge = lane.querySelector('[data-lane-count]');
    const empty = lane.querySelector('[data-empty-state]');
    if (badge) badge.textContent = String(count);
    if (empty) empty.hidden = count !== 0;
  });
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function displayPerson(value) {
  const normalized = String(value || '').trim().toLowerCase();
  if (normalized === 'el' || normalized === 'elka' || normalized === 'human') return 'Human';
  if (normalized === 'claw') return 'Claw';
  if (normalized === 'shared') return 'Shared';
  return normalized ? normalized.charAt(0).toUpperCase() + normalized.slice(1) : 'Shared';
}

function renderTaskCard(task, status) {
  const taskKey = escapeHtml(task.task_key);
  const encodedTaskKey = encodeURIComponent(task.task_key);
  const priority = escapeHtml(task.priority || 'normal');
  const assignee = escapeHtml(task.assignee || 'shared');
  const assigneeLabel = escapeHtml(displayPerson(task.assignee || 'shared'));
  const artifactCount = Number(task.artifact_count || 0);
  const editable = status === 'inbox' || status === 'ready';
  return `
    <article class="card priority-${priority}" draggable="true" data-task-card data-task-key="${taskKey}" data-current-status="${escapeHtml(status)}" data-title="${escapeHtml(task.title)}" data-description="${escapeHtml(task.description || '')}" data-acceptance-criteria="${escapeHtml(task.acceptance_criteria || '')}" data-priority="${priority}" data-assignee="${assignee}">
      <a class="card-link" href="/tasks/${encodedTaskKey}">
        <span class="task-key">${taskKey}</span>
        <strong>${escapeHtml(task.title)}</strong>
        <small>${assigneeLabel} · ${priority} · ${artifactCount} evidence</small>
      </a>
    </article>
  `;
}

function refreshKanbanBoard(board) {
  if (!board?.dataset.projectSlug) return Promise.resolve(false);
  if (board.dataset.dragging === 'true') return Promise.resolve(false);

  return fetch(`/api/projects/${encodeURIComponent(board.dataset.projectSlug)}/tasks`, {
    headers: { 'Accept': 'application/json' },
    credentials: 'same-origin'
  })
    .then((response) => {
      if (!response.ok) throw new Error(`Refresh failed with ${response.status}`);
      return response.json();
    })
    .then((tasks) => {
      const byStatus = tasks.reduce((groups, task) => {
        const status = task.status || 'inbox';
        if (!groups[status]) groups[status] = [];
        groups[status].push(task);
        return groups;
      }, {});

      board.querySelectorAll('[data-status]').forEach((lane) => {
        const status = lane.dataset.status;
        const dropzone = lane.querySelector('[data-dropzone]');
        const empty = lane.querySelector('[data-empty-state]');
        if (!dropzone || !status) return;
        dropzone.querySelectorAll('[data-task-card]').forEach((card) => card.remove());
        dropzone.insertAdjacentHTML('afterbegin', (byStatus[status] || []).map((task) => renderTaskCard(task, status)).join(''));
        if (empty) dropzone.appendChild(empty);
      });
      updateLaneCounts();
      return true;
    })
    .catch((error) => {
      console.warn('Kanban autorefresh failed:', error);
      return false;
    });
}

function initKanbanAutoRefresh(board) {
  const intervalMs = Number(board.dataset.refreshInterval || 5000);
  if (!intervalMs || intervalMs < 1000) return;
  setInterval(() => refreshKanbanBoard(board), intervalMs);
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) refreshKanbanBoard(board);
  });
}

function initKanbanDragDrop() {
  const board = document.querySelector('[data-kanban-board]');
  if (!board) return;

  let draggedCard = null;
  let originalDropzone = null;
  let originalNextSibling = null;
  let dropInProgress = false;
  let dragGhost = null;
  let dragOffsetX = 0;
  let dragOffsetY = 0;

  function transparentDragImage() {
    const canvas = document.createElement('canvas');
    canvas.width = 1;
    canvas.height = 1;
    return canvas;
  }

  function syncDragGhost(clientX, clientY) {
    if (!dragGhost || !clientX || !clientY) return;
    dragGhost.style.transform = `translate3d(${clientX - dragOffsetX}px, ${clientY - dragOffsetY}px, 0)`;
  }

  function createDragGhost(card, event) {
    const rect = card.getBoundingClientRect();
    dragOffsetX = event.clientX - rect.left;
    dragOffsetY = event.clientY - rect.top;
    dragGhost = card.cloneNode(true);
    dragGhost.removeAttribute('id');
    dragGhost.classList.add('drag-ghost');
    dragGhost.style.width = `${rect.width}px`;
    dragGhost.style.height = `${rect.height}px`;
    document.body.appendChild(dragGhost);
    syncDragGhost(event.clientX, event.clientY);
  }

  function removeDragGhost() {
    if (dragGhost) dragGhost.remove();
    dragGhost = null;
  }

  function getDragInsertBefore(dropzone, pointerY) {
    const cards = Array.from(dropzone.querySelectorAll('[data-task-card]')).filter((card) => card !== draggedCard);
    return cards.find((card) => {
      const rect = card.getBoundingClientRect();
      return pointerY < rect.top + rect.height / 2;
    }) || null;
  }

  function restoreDraggedCard(card) {
    if (!card || !originalDropzone) return;
    originalDropzone.insertBefore(card, originalNextSibling);
    card.dataset.currentStatus = originalDropzone.closest('[data-status]')?.dataset.status || card.dataset.currentStatus;
    updateLaneCounts();
  }

  board.addEventListener('dragstart', (event) => {
    const card = event.target.closest('[data-task-card]');
    if (!card) return;
    board.dataset.dragging = 'true';
    draggedCard = card;
    originalDropzone = card.parentElement;
    originalNextSibling = card.nextElementSibling;
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', card.dataset.taskKey);
    event.dataTransfer.setDragImage(transparentDragImage(), 0, 0);
    dropInProgress = false;
    createDragGhost(card, event);
    card.classList.add('is-dragging');
  });

  board.addEventListener('dragend', () => {
    board.dataset.dragging = 'false';
    removeDragGhost();
    document.querySelectorAll('.lane.is-drop-target').forEach((lane) => lane.classList.remove('is-drop-target'));
    if (draggedCard) {
      draggedCard.classList.remove('is-dragging');
      if (!dropInProgress) restoreDraggedCard(draggedCard);
    }
    if (!dropInProgress) {
      draggedCard = null;
      originalDropzone = null;
      originalNextSibling = null;
    }
    updateLaneCounts();
  });

  board.addEventListener('dragover', (event) => {
    const lane = event.target.closest('[data-status]');
    if (!lane || !draggedCard) return;
    const dropzone = lane.querySelector('[data-dropzone]');
    if (!dropzone) return;

    event.preventDefault();
    syncDragGhost(event.clientX, event.clientY);
    event.dataTransfer.dropEffect = 'move';
    document.querySelectorAll('.lane.is-drop-target').forEach((item) => item.classList.remove('is-drop-target'));
    lane.classList.add('is-drop-target');

    const insertBefore = getDragInsertBefore(dropzone, event.clientY);
    if (draggedCard.parentElement !== dropzone || draggedCard.nextElementSibling !== insertBefore) {
      dropzone.insertBefore(draggedCard, insertBefore);
      updateLaneCounts();
    }
  });

  board.addEventListener('drag', (event) => {
    syncDragGhost(event.clientX, event.clientY);
  });

  board.addEventListener('dragleave', (event) => {
    const lane = event.target.closest('[data-status]');
    if (lane && !lane.contains(event.relatedTarget)) lane.classList.remove('is-drop-target');
  });

  board.addEventListener('drop', async (event) => {
    const lane = event.target.closest('[data-status]');
    board.dataset.dragging = 'false';
    removeDragGhost();
    if (!lane || !draggedCard) return;
    event.preventDefault();
    lane.classList.remove('is-drop-target');

    const dropzone = lane.querySelector('[data-dropzone]');
    const activeCard = draggedCard;
    const taskKey = activeCard.dataset.taskKey || event.dataTransfer.getData('text/plain');
    const newStatus = lane.dataset.status;
    const oldStatus = activeCard.dataset.currentStatus;
    const originalStatus = originalDropzone?.closest('[data-status]')?.dataset.status;
    if (!dropzone || !taskKey || !newStatus) return;

    if (originalStatus === newStatus) {
      restoreDraggedCard(activeCard);
      return;
    }

    activeCard.dataset.currentStatus = newStatus;
    dropInProgress = true;
    updateLaneCounts();
    showToast(`Moving ${taskKey}...`);

    try {
      const response = await fetch(`/api/tasks/${encodeURIComponent(taskKey)}/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        credentials: 'same-origin',
        body: JSON.stringify({ status: newStatus, actor: 'human', note: `Dragged to ${newStatus}` })
      });
      if (!response.ok) throw new Error(await response.text());
      showToast(`${taskKey} moved to ${newStatus.replaceAll('_', ' ')}`);
    } catch (error) {
      activeCard.dataset.currentStatus = oldStatus;
      restoreDraggedCard(activeCard);
      showToast(`Failed to move ${taskKey}`, 'error');
      console.error('Kanban drag/drop status update failed:', error);
    } finally {
      dropInProgress = false;
      draggedCard = null;
      originalDropzone = null;
      originalNextSibling = null;
      refreshKanbanBoard(board);
    }
  });

  initKanbanAutoRefresh(board);
}

document.addEventListener('DOMContentLoaded', initKanbanDragDrop);

function initProjectSidebarSort() {
  const list = document.querySelector('[data-project-sort-list]');
  if (!list) return;

  let dragged = null;
  let originalNextSibling = null;

  function projectItems() {
    return Array.from(list.querySelectorAll('[data-project-sort-item]'));
  }

  function insertBeforePointer(pointerY) {
    const items = projectItems().filter((item) => item !== dragged);
    return items.find((item) => pointerY < item.getBoundingClientRect().top + item.getBoundingClientRect().height / 2) || null;
  }

  async function saveProjectOrder() {
    const slugs = projectItems().map((item) => item.dataset.projectSlug).filter(Boolean);
    const response = await fetch('/api/projects/reorder', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      credentials: 'same-origin',
      body: JSON.stringify({ slugs, actor: 'human' })
    });
    if (!response.ok) throw new Error(await response.text());
    return response.json();
  }

  list.addEventListener('dragstart', (event) => {
    const item = event.target.closest('[data-project-sort-item]');
    if (!item) return;
    dragged = item;
    originalNextSibling = item.nextElementSibling;
    event.dataTransfer.effectAllowed = 'move';
    event.dataTransfer.setData('text/plain', item.dataset.projectSlug || '');
    item.classList.add('is-dragging');
  });

  list.addEventListener('dragover', (event) => {
    if (!dragged) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = 'move';
    const before = insertBeforePointer(event.clientY);
    list.insertBefore(dragged, before);
  });

  list.addEventListener('drop', async (event) => {
    if (!dragged) return;
    event.preventDefault();
    const moved = dragged;
    moved.classList.remove('is-dragging');
    dragged = null;
    try {
      await saveProjectOrder();
      showToast('Project order saved');
    } catch (error) {
      list.insertBefore(moved, originalNextSibling);
      showToast('Failed to save project order', 'error');
      console.error('Project sidebar reorder failed:', error);
    } finally {
      originalNextSibling = null;
    }
  });

  list.addEventListener('dragend', () => {
    if (dragged) dragged.classList.remove('is-dragging');
    dragged = null;
    originalNextSibling = null;
  });
}

document.addEventListener('DOMContentLoaded', initProjectSidebarSort);
