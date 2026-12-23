/* ═══════════════════════════════════════════════════
   CourseIQ — App JavaScript
   Handles: search, API calls, filters, chart init
═══════════════════════════════════════════════════ */

// ── Helpers ──────────────────────────────────────────────────────────────────

const $ = (sel, ctx = document) => ctx.querySelector(sel);
const $$ = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];

function stars(rating) {
  const full  = Math.floor(rating);
  const half  = rating % 1 >= 0.5 ? 1 : 0;
  const empty = 5 - full - half;
  return '★'.repeat(full) + (half ? '½' : '') + '☆'.repeat(empty);
}

function scoreColor(score) {
  if (score >= 0.85) return '#10b981';
  if (score >= 0.65) return '#f59e0b';
  return '#8b9ab0';
}

// ── Build a course card HTML ──────────────────────────────────────────────────

function buildCard(course) {
  const score     = course.hybrid_score != null
    ? `<span class="badge badge-score">⚡ ${(course.hybrid_score * 100).toFixed(1)}%</span>` : '';
  const subdomain = course.sub_domain
    ? `<span class="badge badge-domain">${course.sub_domain}</span>` : '';
  const link      = course.course_link || '#';

  return `
    <div class="course-card fade-up" data-reveal="up">
      <div class="card-platform">${course.platform || 'Coursera'}</div>
      <div class="card-title">${course.title}</div>
      <div class="card-meta">
        <span class="card-rating">
          <span class="stars">${stars(course.rating || 4.5)}</span>
          ${(course.rating || 0).toFixed(1)}
        </span>
        <span class="card-duration">⏱ ${course.duration || 'Self-paced'}</span>
      </div>
      <div class="card-badges">
        <span class="badge badge-level">${course.level || 'All levels'}</span>
        ${subdomain}
        ${score}
      </div>
      <div class="card-footer">
        <a href="${link}" target="_blank" rel="noopener" class="btn-view">
          View Course
          <svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="2">
            <path d="M3 8h10M9 4l4 4-4 4"/>
          </svg>
        </a>
      </div>
    </div>`;
}

// ── Search redirect (landing page) ───────────────────────────────────────────

function initLandingSearch() {
  const form = $('#landing-search-form');
  if (!form) return;

  form.addEventListener('submit', e => {
    e.preventDefault();
    const query = $('#landing-query').value.trim();
    if (!query) return;
    const level = $('#landing-level')?.value || '';
    const params = new URLSearchParams({ query });
    if (level && level !== 'All') params.set('level', level);
    window.location.href = `/search?${params}`;
  });

  // Category pills
  $$('.category-pill').forEach(pill => {
    pill.addEventListener('click', () => {
      const q = pill.dataset.query;
      const cat = pill.dataset.category || '';
      const params = new URLSearchParams({ query: q });
      if (cat) params.set('sub_domain', cat);
      window.location.href = `/search?${params}`;
    });
  });
}

// ── Search results page ───────────────────────────────────────────────────────

async function fetchResults(params) {
  const body = {
    query:      params.query,
    top_n:      params.top_n || 10,
  };
  if (params.level && params.level !== 'All')           body.level      = params.level;
  if (params.sub_domain && params.sub_domain !== 'All') body.sub_domain = params.sub_domain;

  const resp = await fetch('/recommend', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!resp.ok) throw new Error(`API error ${resp.status}`);
  return resp.json();
}

function showSkeleton(container, n = 6) {
  container.innerHTML = Array.from({ length: n }, () => `
    <div class="course-card">
      <div class="skeleton" style="height:12px;width:60%;margin-bottom:8px"></div>
      <div class="skeleton" style="height:20px;width:90%;margin-bottom:12px"></div>
      <div class="skeleton" style="height:12px;width:50%;margin-bottom:8px"></div>
      <div class="skeleton" style="height:28px;width:40%"></div>
    </div>`).join('');
}

function showEmpty(container, query) {
  container.innerHTML = `
    <div class="empty-state" style="grid-column:1/-1">
      <div class="empty-state-icon">🔍</div>
      <h3>No results found</h3>
      <p>Try different keywords or adjust your filters for "<strong>${query}</strong>"</p>
    </div>`;
}

function showError(container) {
  container.innerHTML = `
    <div class="empty-state" style="grid-column:1/-1">
      <div class="empty-state-icon">⚠️</div>
      <h3>Something went wrong</h3>
      <p>Could not connect to the recommendation engine. Check that Flask is running.</p>
    </div>`;
}

function getSearchParams() {
  const sp = new URLSearchParams(window.location.search);
  return {
    query:      sp.get('query') || '',
    level:      sp.get('level') || 'All',
    sub_domain: sp.get('sub_domain') || 'All',
    top_n:      parseInt(sp.get('top_n') || '10'),
  };
}

function pushSearchParams(params) {
  const sp = new URLSearchParams();
  if (params.query)                        sp.set('query', params.query);
  if (params.level && params.level !== 'All')      sp.set('level', params.level);
  if (params.sub_domain && params.sub_domain !== 'All') sp.set('sub_domain', params.sub_domain);
  if (params.top_n && params.top_n !== 10) sp.set('top_n', params.top_n);
  const newUrl = `${window.location.pathname}?${sp}`;
  window.history.replaceState({}, '', newUrl);
}

async function loadResults() {
  const params    = getSearchParams();
  const grid      = $('#results-grid');
  const countEl   = $('#results-count');
  const queryEl   = $('#results-query');
  const searchEl  = $('#search-input');

  if (!grid) return;

  if (queryEl) queryEl.textContent = params.query;
  if (searchEl) searchEl.value = params.query;

  // Sync filter controls
  const levelSel = $('#filter-level');
  const domSel   = $('#filter-domain');
  const topSlider= $('#filter-topn');
  const topLabel = $('#filter-topn-label');

  if (levelSel) levelSel.value  = params.level;
  if (domSel)   domSel.value    = params.sub_domain;
  if (topSlider){ topSlider.value = params.top_n; if(topLabel) topLabel.textContent = params.top_n; }

  if (!params.query) {
    showEmpty(grid, '(empty query)');
    return;
  }

  showSkeleton(grid);
  if (countEl) countEl.textContent = '...';

  try {
    const data = await fetchResults(params);
    if (!data.results || data.results.length === 0) {
      showEmpty(grid, params.query);
      if (countEl) countEl.textContent = '0';
    } else {
      grid.innerHTML = data.results.map(buildCard).join('');
      if (countEl) countEl.textContent = data.count;
      // Re-observe new cards for scroll reveal
      initScrollReveal();
    }
  } catch (err) {
    console.error(err);
    showError(grid);
    if (countEl) countEl.textContent = '0';
  }
}

function initSearchPage() {
  if (!$('#results-grid')) return;

  loadResults();

  // Inline search bar re-query
  const form = $('#search-form');
  if (form) {
    form.addEventListener('submit', e => {
      e.preventDefault();
      const q = $('#search-input')?.value.trim();
      if (q) {
        const params = getSearchParams();
        params.query = q;
        pushSearchParams(params);
        loadResults();
      }
    });
  }

  // Filters
  const levelSel  = $('#filter-level');
  const domSel    = $('#filter-domain');
  const topSlider = $('#filter-topn');
  const topLabel  = $('#filter-topn-label');

  function applyFilters() {
    const params = getSearchParams();
    if (levelSel)  params.level      = levelSel.value;
    if (domSel)    params.sub_domain = domSel.value;
    if (topSlider) params.top_n      = parseInt(topSlider.value);
    pushSearchParams(params);
    loadResults();
  }

  levelSel?.addEventListener('change', applyFilters);
  domSel?.addEventListener('change', applyFilters);
  topSlider?.addEventListener('input', () => {
    if (topLabel) topLabel.textContent = topSlider.value;
  });
  topSlider?.addEventListener('change', applyFilters);
}

// ── Report page charts (Chart.js) ────────────────────────────────────────────

function initReportCharts() {
  if (typeof Chart === 'undefined') return;

  const chartDefaults = {
    responsive: true,
    plugins: {
      legend: { labels: { color: '#8b9ab0', font: { family: 'DM Sans' } } },
      tooltip: { backgroundColor: '#1e2736', titleColor: '#f0f4f8', bodyColor: '#8b9ab0' },
    },
    scales: {
      x: { ticks: { color: '#8b9ab0' }, grid: { color: '#2a3547' } },
      y: { ticks: { color: '#8b9ab0' }, grid: { color: '#2a3547' } },
    },
  };

  // 1. v1 vs v2 comparison
  const ctx1 = document.getElementById('chart-v1v2');
  if (ctx1) {
    new Chart(ctx1, {
      type: 'bar',
      data: {
        labels: ['SD-P@10', 'Title-sim P@10'],
        datasets: [
          { label: 'v1 (Baseline)', data: [0.5425, 0.10], backgroundColor: '#2a3547' },
          { label: 'v2 (Hybrid)',   data: [0.9625, 0.2225], backgroundColor: '#f59e0b' },
        ],
      },
      options: {
        ...chartDefaults,
        plugins: { ...chartDefaults.plugins, title: { display: false } },
        scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, max: 1.0, ticks: { color: '#8b9ab0', callback: v => (v*100).toFixed(0)+'%' } } },
      },
    });
  }

  // 2. 5-fold CV scores
  const ctx2 = document.getElementById('chart-cv');
  if (ctx2) {
    const cvScores = [0.93, 0.91, 0.96, 0.94, 0.92];
    new Chart(ctx2, {
      type: 'bar',
      data: {
        labels: ['Fold 1', 'Fold 2', 'Fold 3', 'Fold 4', 'Fold 5'],
        datasets: [{
          label: 'P@10 Score',
          data: cvScores,
          backgroundColor: cvScores.map(v => v >= 0.94 ? '#10b981' : '#f59e0b'),
          borderRadius: 4,
        }],
      },
      options: {
        ...chartDefaults,
        scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, min: 0.85, max: 1.0, ticks: { color: '#8b9ab0', callback: v => (v*100).toFixed(0)+'%' } } },
      },
    });
  }

  // 3. Grid search: content_weight vs composite score
  const ctx3 = document.getElementById('chart-grid');
  if (ctx3) {
    const weights = [0.5, 0.55, 0.6, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90];
    const scores  = [0.71, 0.75, 0.79, 0.83, 0.87, 0.90, 0.93, 0.91, 0.88];
    new Chart(ctx3, {
      type: 'line',
      data: {
        labels: weights.map(w => `${(w*100).toFixed(0)}%`),
        datasets: [{
          label: 'Composite Score',
          data: scores,
          borderColor: '#f59e0b',
          backgroundColor: 'rgba(245,158,11,0.08)',
          pointBackgroundColor: scores.map((s, i) => i === 6 ? '#10b981' : '#f59e0b'),
          pointRadius: scores.map((s, i) => i === 6 ? 8 : 4),
          tension: 0.3,
          fill: true,
        }],
      },
      options: {
        ...chartDefaults,
        scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, min: 0.65, max: 1.0, ticks: { color: '#8b9ab0', callback: v => (v*100).toFixed(0)+'%' } } },
        plugins: {
          ...chartDefaults.plugins,
          annotation: {},
        },
      },
    });
  }
}

// ── Scroll reveal observer ───────────────────────────────────────────────────

function initScrollReveal() {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        // Apply delay if specified
        const delay = entry.target.dataset.revealDelay;
        if (delay) {
          entry.target.style.transitionDelay = delay;
        }
        entry.target.classList.add('revealed');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });

  document.querySelectorAll('[data-reveal]').forEach(el => observer.observe(el));
}

// ── Boot ─────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  initLandingSearch();
  initSearchPage();
  initReportCharts();
  initScrollReveal();
});
