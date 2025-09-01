let currentProjectId = null;

async function fetchProjects() {
  const res = await fetch('/projects');
  const data = await res.json();
  renderProjectRows(data);
  if (!currentProjectId && data.length) {
    currentProjectId = data[0].id;
    await refreshResearchPanel(currentProjectId);
  }
}

function renderProjectRows(items) {
  const tbody = document.querySelector('#projectsTable tbody');
  tbody.innerHTML = '';
  for (const p of items) {
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td class="muted">${new Date(p.created_at).toLocaleString()}</td>
      <td>${escapeHtml(p.topic)}</td>
      <td>${p.target_duration_s ?? ''}</td>
      <td class="status">${p.status}</td>
      <td class="muted">${p.id}</td>
      <td><button class="danger" data-del="${p.id}">Delete</button></td>
    `;
    tr.addEventListener('click', async (e) => {
      // don’t treat Delete click as row select
      if (e.target && e.target.dataset && e.target.dataset.del) return;
      currentProjectId = p.id;
      await refreshResearchPanel(p.id);
    });
    tbody.appendChild(tr);
  }

  // bind delete buttons
  tbody.querySelectorAll('button[data-del]').forEach(btn => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      const id = btn.dataset.del;
      if (!confirm('Delete this project and all its tasks/artifacts?')) return;
      const res = await fetch(`/projects/${id}`, { method: 'DELETE' });
      if (res.ok) {
        if (currentProjectId === id) currentProjectId = null;
        await fetchProjects();
        await fetchTasks();
        document.getElementById('researchPanel').innerHTML =
          '<div class="muted">Select a project to load research.</div>';
      } else {
        alert('Delete failed');
      }
    };
  });
}

async function fetchTasks() {
  const res = await fetch('/tasks');
  const data = await res.json();
  renderTaskRows(data);
}

function renderTaskRows(items) {
  const tbody = document.querySelector('#tasksTable tbody');
  tbody.innerHTML = '';
  for (const t of items) {
    const tr = document.createElement('tr');
    const deps = safeJsonParse(t.depends_on) || [];
    tr.innerHTML = `
      <td class="muted">${new Date(t.created_at).toLocaleString()}</td>
      <td class="muted">${t.project_id}</td>
      <td><code>${t.kind}</code></td>
      <td class="status">${t.status}</td>
      <td>${t.tries}</td>
      <td>${t.max_retries}</td>
      <td class="muted">${Array.isArray(deps) ? deps.join(', ') : ''}</td>
    `;
    tbody.appendChild(tr);
  }
}

function safeJsonParse(s) { try { return JSON.parse(s); } catch { return null; } }
function escapeHtml(str) { return (str || '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#039;'}[m])); }

document.getElementById('createForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const topic = document.getElementById('topic').value.trim();
  const duration = document.getElementById('duration').value;
  const payload = { topic };
  if (duration) payload.target_duration_s = Number(duration);

  const res = await fetch('/projects', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(payload)
  });
  if (res.ok) {
    await fetchProjects();
    await fetchTasks();
    document.getElementById('topic').value = '';
    document.getElementById('duration').value = '';
  } else {
    const err = await res.json().catch(()=>({error:'Unknown error'}));
    alert('Error: ' + (err.error || res.statusText));
  }
});

async function refreshResearchPanel(projectId) {
  const panel = document.getElementById('researchPanel');
  panel.innerHTML = '<div class="muted">Loading research…</div>';

  // Check the RESEARCH task status & possible error
  const tRes = await fetch(`/projects/${projectId}/tasks`);
  const tasks = tRes.ok ? await tRes.json() : [];
  const researchTask = tasks.find(t => t.kind === "RESEARCH");

  // Try to load the latest research artifact
  const rRes = await fetch(`/projects/${projectId}/research`);
  if (!rRes.ok) {
    const errHtml = researchTask && researchTask.status === 'FAILED'
      ? `<div style="margin:.5rem 0; padding:.5rem .75rem; border:1px solid #f5c2c7; background:#fff5f5; border-radius:8px;">
           <strong>Research failed:</strong> ${escapeHtml(researchTask.error || 'unknown')}
         </div>
         <button id="retryBtn">Retry research</button>`
      : '<div class="muted">No research yet. Start the worker or wait for it to pick up the task.</div>';
    panel.innerHTML = errHtml;
    const btn = document.getElementById('retryBtn');
    if (btn && researchTask) {
      btn.onclick = async () => {
        await fetch(`/tasks/${researchTask.id}/status`, {
          method: 'POST',
          headers: {'Content-Type':'application/json'},
          body: JSON.stringify({status:'QUEUED'})
        });
        panel.innerHTML = '<div class="muted">Re-queued. Waiting for worker…</div>';
      };
    }
    return;
  }

  const data = await rRes.json();
  const srcLis = data.sources.map((s, i) => `
    <li><strong>${escapeHtml(s.title)}</strong> — <a href="${s.url}" target="_blank">link</a><br/>
    <span class="muted">${escapeHtml(s.summary || '')}</span>
    <div class="pill" style="display:inline-block;margin-top:4px;">reliability: ${s.reliability}</div>
    </li>
  `).join('');
  const factsLis = data.facts.map(f => `
    <li>${escapeHtml(f.text)} <span class="muted">[src ${f.source_index+1}]</span></li>
  `).join('');
  panel.innerHTML = `
    <div style="display:flex; gap:2rem; flex-wrap:wrap;">
      <div style="flex:1 1 380px;">
        <h4>Sources (${data.sources.length})</h4>
        <ol>${srcLis}</ol>
      </div>
      <div style="flex:1 1 380px;">
        <h4>Facts (${data.facts.length})</h4>
        <ul>${factsLis}</ul>
      </div>
    </div>
  `;
}

function subscribe() {
  const es = new EventSource('/events');
  es.addEventListener('open', () => console.log('SSE connected'));
  es.addEventListener('project_created', () => { fetchProjects(); fetchTasks(); });
  es.addEventListener('project_deleted', () => { fetchProjects(); fetchTasks(); });
  es.addEventListener('tasks_planned', () => { fetchTasks(); });
  es.addEventListener('tasks_queued', () => { fetchTasks(); });
  es.addEventListener('task_status_changed', () => { fetchTasks(); if (currentProjectId) refreshResearchPanel(currentProjectId); });
  es.addEventListener('artifact_research_ready', () => { if (currentProjectId) refreshResearchPanel(currentProjectId); });
  es.onerror = (e) => console.warn('SSE error', e);
}

fetchProjects();
fetchTasks();
subscribe();
