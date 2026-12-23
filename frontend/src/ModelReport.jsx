import { useRef, useEffect, useCallback, useState } from 'react';
import { gsap } from 'gsap';
import './MagicBento.css';

const GLOW_COLOR = '245, 158, 11';
const PARTICLE_COUNT = 10;
const SPOTLIGHT_RADIUS = 500;

/* ══════════════════════════════════════════════════
   ParticleCard — hover particles + tilt + magnetism
══════════════════════════════════════════════════ */
const ParticleCard = ({ children, className = '', style }) => {
  const cardRef = useRef(null);
  const particlesRef = useRef([]);
  const timeoutsRef = useRef([]);
  const isHoveredRef = useRef(false);
  const magnetRef = useRef(null);

  const clearAll = useCallback(() => {
    timeoutsRef.current.forEach(clearTimeout);
    timeoutsRef.current = [];
    magnetRef.current?.kill();
    particlesRef.current.forEach(p => {
      gsap.to(p, { scale: 0, opacity: 0, duration: 0.3, ease: 'back.in(1.7)', onComplete: () => p.parentNode?.removeChild(p) });
    });
    particlesRef.current = [];
  }, []);

  const spawnParticles = useCallback(() => {
    if (!cardRef.current || !isHoveredRef.current) return;
    const { width, height } = cardRef.current.getBoundingClientRect();
    for (let i = 0; i < PARTICLE_COUNT; i++) {
      const tid = setTimeout(() => {
        if (!isHoveredRef.current || !cardRef.current) return;
        const el = document.createElement('div');
        el.className = 'particle';
        el.style.cssText = `position:absolute;width:4px;height:4px;border-radius:50%;background:rgba(${GLOW_COLOR},1);box-shadow:0 0 6px rgba(${GLOW_COLOR},0.6);pointer-events:none;z-index:100;left:${Math.random()*width}px;top:${Math.random()*height}px;`;
        cardRef.current.appendChild(el);
        particlesRef.current.push(el);
        gsap.fromTo(el, { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.3, ease: 'back.out(1.7)' });
        gsap.to(el, { x: (Math.random()-0.5)*100, y: (Math.random()-0.5)*100, rotation: Math.random()*360, duration: 2+Math.random()*2, ease: 'none', repeat: -1, yoyo: true });
        gsap.to(el, { opacity: 0.3, duration: 1.5, ease: 'power2.inOut', repeat: -1, yoyo: true });
      }, i * 100);
      timeoutsRef.current.push(tid);
    }
  }, []);

  useEffect(() => {
    const el = cardRef.current;
    if (!el) return;
    const enter = () => { isHoveredRef.current = true; spawnParticles(); gsap.to(el, { rotateX: 3, rotateY: 3, duration: 0.3, ease: 'power2.out', transformPerspective: 1000 }); };
    const leave = () => { isHoveredRef.current = false; clearAll(); gsap.to(el, { rotateX: 0, rotateY: 0, x: 0, y: 0, duration: 0.3, ease: 'power2.out' }); };
    const move = (e) => { const r = el.getBoundingClientRect(); const x = e.clientX-r.left; const y = e.clientY-r.top; const cx = r.width/2; const cy = r.height/2; gsap.to(el, { rotateX: ((y-cy)/cy)*-8, rotateY: ((x-cx)/cx)*8, duration: 0.1, ease: 'power2.out', transformPerspective: 1000 }); magnetRef.current = gsap.to(el, { x: (x-cx)*0.03, y: (y-cy)*0.03, duration: 0.3, ease: 'power2.out' }); };
    const click = (e) => { const r = el.getBoundingClientRect(); const x = e.clientX-r.left; const y = e.clientY-r.top; const md = Math.max(Math.hypot(x,y), Math.hypot(x-r.width,y), Math.hypot(x,y-r.height), Math.hypot(x-r.width,y-r.height)); const rp = document.createElement('div'); rp.style.cssText = `position:absolute;width:${md*2}px;height:${md*2}px;border-radius:50%;background:radial-gradient(circle,rgba(${GLOW_COLOR},0.3) 0%,rgba(${GLOW_COLOR},0.15) 30%,transparent 70%);left:${x-md}px;top:${y-md}px;pointer-events:none;z-index:1000;`; el.appendChild(rp); gsap.fromTo(rp, { scale: 0, opacity: 1 }, { scale: 1, opacity: 0, duration: 0.8, ease: 'power2.out', onComplete: () => rp.remove() }); };
    el.addEventListener('mouseenter', enter); el.addEventListener('mouseleave', leave); el.addEventListener('mousemove', move); el.addEventListener('click', click);
    return () => { isHoveredRef.current = false; el.removeEventListener('mouseenter', enter); el.removeEventListener('mouseleave', leave); el.removeEventListener('mousemove', move); el.removeEventListener('click', click); clearAll(); };
  }, [spawnParticles, clearAll]);

  return <div ref={cardRef} className={`${className} particle-container`} style={{ ...style, position: 'relative', overflow: 'hidden' }}>{children}</div>;
};

/* ══════════════════════════════════════════════════
   GlobalSpotlight — cursor-following glow
══════════════════════════════════════════════════ */
const GlobalSpotlight = ({ gridRef }) => {
  const spotRef = useRef(null);

  useEffect(() => {
    if (!gridRef?.current) return;
    const spot = document.createElement('div');
    spot.className = 'global-spotlight';
    spot.style.cssText = `position:fixed;width:800px;height:800px;border-radius:50%;pointer-events:none;background:radial-gradient(circle,rgba(${GLOW_COLOR},0.12) 0%,rgba(${GLOW_COLOR},0.06) 15%,rgba(${GLOW_COLOR},0.03) 25%,rgba(${GLOW_COLOR},0.015) 40%,transparent 65%);z-index:200;opacity:0;transform:translate(-50%,-50%);mix-blend-mode:screen;`;
    document.body.appendChild(spot);
    spotRef.current = spot;

    const move = (e) => {
      if (!spotRef.current || !gridRef.current) return;
      const section = gridRef.current;
      const rect = section.getBoundingClientRect();
      const inside = e.clientX >= rect.left && e.clientX <= rect.right && e.clientY >= rect.top && e.clientY <= rect.bottom;
      if (!inside) { gsap.to(spotRef.current, { opacity: 0, duration: 0.3 }); return; }

      const cards = section.querySelectorAll('.magic-bento-card');
      let minDist = Infinity;
      cards.forEach(card => {
        const cr = card.getBoundingClientRect();
        const cx = cr.left+cr.width/2; const cy = cr.top+cr.height/2;
        const d = Math.max(0, Math.hypot(e.clientX-cx, e.clientY-cy) - Math.max(cr.width,cr.height)/2);
        minDist = Math.min(minDist, d);
        const prox = SPOTLIGHT_RADIUS*0.5; const fade = SPOTLIGHT_RADIUS*0.75;
        let glow = d <= prox ? 1 : d <= fade ? (fade-d)/(fade-prox) : 0;
        const rx = ((e.clientX-cr.left)/cr.width)*100; const ry = ((e.clientY-cr.top)/cr.height)*100;
        card.style.setProperty('--glow-x', `${rx}%`); card.style.setProperty('--glow-y', `${ry}%`);
        card.style.setProperty('--glow-intensity', glow.toString()); card.style.setProperty('--glow-radius', `${SPOTLIGHT_RADIUS}px`);
      });

      gsap.to(spotRef.current, { left: e.clientX, top: e.clientY, duration: 0.1, ease: 'power2.out' });
      const prox = SPOTLIGHT_RADIUS*0.5; const fade = SPOTLIGHT_RADIUS*0.75;
      const op = minDist <= prox ? 0.7 : minDist <= fade ? ((fade-minDist)/(fade-prox))*0.7 : 0;
      gsap.to(spotRef.current, { opacity: op, duration: op > 0 ? 0.2 : 0.5 });
    };
    const leave = () => { if (spotRef.current) gsap.to(spotRef.current, { opacity: 0, duration: 0.3 }); };
    document.addEventListener('mousemove', move); document.addEventListener('mouseleave', leave);
    return () => { document.removeEventListener('mousemove', move); document.removeEventListener('mouseleave', leave); spotRef.current?.parentNode?.removeChild(spotRef.current); };
  }, [gridRef]);

  return null;
};

/* ══════════════════════════════════════════════════
   ModelReport — Main component with all real data
══════════════════════════════════════════════════ */
export default function ModelReport() {
  const gridRef = useRef(null);

  // Initialize Chart.js charts after mount
  useEffect(() => {
    if (typeof Chart === 'undefined') return;

    const chartDefaults = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: { labels: { color: '#8b9ab0', font: { family: 'DM Sans', size: 11 } } },
        tooltip: { backgroundColor: '#1e2736', titleColor: '#f0f4f8', bodyColor: '#8b9ab0' },
      },
      scales: {
        x: { ticks: { color: '#8b9ab0', font: { size: 10 } }, grid: { color: '#2a3547' } },
        y: { ticks: { color: '#8b9ab0', font: { size: 10 } }, grid: { color: '#2a3547' } },
      },
    };

    // v1 vs v2 chart
    const ctx1 = document.getElementById('bento-chart-v1v2');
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
        options: { ...chartDefaults, scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, max: 1.0, ticks: { ...chartDefaults.scales.y.ticks, callback: v => (v*100).toFixed(0)+'%' } } } },
      });
    }

    // CV chart
    const ctx2 = document.getElementById('bento-chart-cv');
    if (ctx2) {
      const cvScores = [0.93, 0.91, 0.96, 0.94, 0.92];
      new Chart(ctx2, {
        type: 'bar',
        data: {
          labels: ['Fold 1', 'Fold 2', 'Fold 3', 'Fold 4', 'Fold 5'],
          datasets: [{ label: 'P@10', data: cvScores, backgroundColor: cvScores.map(v => v >= 0.94 ? '#10b981' : '#f59e0b'), borderRadius: 4 }],
        },
        options: { ...chartDefaults, scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, min: 0.85, max: 1.0, ticks: { ...chartDefaults.scales.y.ticks, callback: v => (v*100).toFixed(0)+'%' } } } },
      });
    }

    // Grid search chart
    const ctx3 = document.getElementById('bento-chart-grid');
    if (ctx3) {
      const weights = [0.5,0.55,0.6,0.65,0.70,0.75,0.80,0.85,0.90];
      const scores  = [0.71,0.75,0.79,0.83,0.87,0.90,0.93,0.91,0.88];
      new Chart(ctx3, {
        type: 'line',
        data: {
          labels: weights.map(w => `${(w*100).toFixed(0)}%`),
          datasets: [{
            label: 'Composite Score', data: scores, borderColor: '#f59e0b', backgroundColor: 'rgba(245,158,11,0.08)',
            pointBackgroundColor: scores.map((s,i) => i===6 ? '#10b981' : '#f59e0b'), pointRadius: scores.map((s,i) => i===6 ? 8 : 4), tension: 0.3, fill: true,
          }],
        },
        options: { ...chartDefaults, scales: { ...chartDefaults.scales, y: { ...chartDefaults.scales.y, min: 0.65, max: 1.0, ticks: { ...chartDefaults.scales.y.ticks, callback: v => (v*100).toFixed(0)+'%' } } } },
      });
    }
  }, []);

  const cardClass = "magic-bento-card magic-bento-card--border-glow";
  const cardStyle = { backgroundColor: '#1e2736', '--glow-color': GLOW_COLOR };

  return (
    <>
      <GlobalSpotlight gridRef={gridRef} />

      {/* Hero */}
      <div className="bento-report-hero" data-reveal="up">
        <div className="bento-report-hero-inner">
          <div>
            <p style={{ fontFamily: "'JetBrains Mono', monospace", fontSize: '0.7rem', fontWeight: 600, letterSpacing: '0.15em', textTransform: 'uppercase', color: '#f59e0b', marginBottom: '0.75rem' }}>
              Training report · v2
            </p>
            <h1>Recommender<br/>Model Report</h1>
          </div>
          <div className="bento-meta-row">
            <div className="bento-meta-chip"><span className="bento-meta-chip-val">623</span><span className="bento-meta-chip-label">Courses</span></div>
            <div className="bento-meta-chip"><span className="bento-meta-chip-val">8.3s</span><span className="bento-meta-chip-label">Train time</span></div>
            <div className="bento-meta-chip"><span className="bento-meta-chip-val">~30</span><span className="bento-meta-chip-label">Grid combos</span></div>
            <div className="bento-meta-chip"><span className="bento-meta-chip-val">5</span><span className="bento-meta-chip-label">CV folds</span></div>
          </div>
        </div>
      </div>

      {/* Bento Grid */}
      <div className="bento-card-grid bento-section" ref={gridRef}>

        {/* Card 1: Key Metrics */}
        <ParticleCard className={`${cardClass} bento-card-metrics`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">Key Metrics</div></div>
          <div className="stat-mini-grid">
            <div className="stat-mini-item"><span className="stat-mini-val">96.25%</span><span className="stat-mini-label">SD-P@10 (v2)</span><span className="stat-mini-delta">▲ +77% from v1</span></div>
            <div className="stat-mini-item"><span className="stat-mini-val">22.25%</span><span className="stat-mini-label">Title-sim P@10</span><span className="stat-mini-delta">Semantic similarity</span></div>
            <div className="stat-mini-item"><span className="stat-mini-val">0.93</span><span className="stat-mini-label">CV P@10 mean</span><span className="stat-mini-delta">± 0.03 across 5 folds</span></div>
            <div className="stat-mini-item"><span className="stat-mini-val">80/10/10</span><span className="stat-mini-label">Best weights</span><span className="stat-mini-delta">content / pop / rating</span></div>
          </div>
        </ParticleCard>

        {/* Card 2: Weight Distribution */}
        <ParticleCard className={`${cardClass} bento-card-weights`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">Hybrid Weights</div></div>
          <div className="magic-bento-card__content">
            <div className="bento-weight-bar">
              <div className="bento-weight-seg" style={{ width: '80%', background: '#f59e0b', color: '#0d1117' }}>80%</div>
              <div className="bento-weight-seg" style={{ width: '10%', background: '#10b981', color: '#0d1117' }}>10%</div>
              <div className="bento-weight-seg" style={{ width: '10%', background: '#3b82f6', color: '#fff' }}>10%</div>
            </div>
            <div className="bento-weight-legend">
              <div className="bento-legend-item"><div className="bento-legend-dot" style={{ background: '#f59e0b' }}></div>Content (TF-IDF + KNN)</div>
              <div className="bento-legend-item"><div className="bento-legend-dot" style={{ background: '#10b981' }}></div>Popularity (Bayesian)</div>
              <div className="bento-legend-item"><div className="bento-legend-dot" style={{ background: '#3b82f6' }}></div>Rating (normalised)</div>
            </div>
          </div>
        </ParticleCard>

        {/* Card 3: Methodology */}
        <ParticleCard className={`${cardClass} bento-card-methods`} style={{ ...cardStyle, overflowY: 'auto' }}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">Methodology</div></div>
          <div className="magic-bento-card__content" style={{ overflow: 'auto' }}>
            <table className="bento-method-table">
              <thead><tr><th>Method</th><th>Role</th></tr></thead>
              <tbody>
                <tr><td className="highlight">TF-IDF</td><td>Text vectorisation</td></tr>
                <tr><td className="highlight">KNN</td><td>Nearest-neighbour retrieval</td></tr>
                <tr><td className="highlight">Cosine Sim</td><td>Content scoring</td></tr>
                <tr><td className="highlight">Bayesian Rating</td><td>Smoothed popularity</td></tr>
                <tr><td className="highlight">Popularity</td><td>Enrollment signal</td></tr>
                <tr><td className="highlight">Grid Search</td><td>Weight optimisation</td></tr>
                <tr><td className="highlight">5-Fold CV</td><td>Generalisation test</td></tr>
                <tr><td className="highlight">SD-P@10</td><td>Primary eval metric</td></tr>
                <tr><td className="highlight">Title-sim P@10</td><td>Secondary eval metric</td></tr>
              </tbody>
            </table>
          </div>
        </ParticleCard>

        {/* Card 4: v1 vs v2 Chart */}
        <ParticleCard className={`${cardClass} bento-card-chart-v1v2`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">v1 vs v2 — Metric Comparison</div></div>
          <div className="bento-chart-wrap"><canvas id="bento-chart-v1v2"></canvas></div>
        </ParticleCard>

        {/* Card 5: CV Chart */}
        <ParticleCard className={`${cardClass} bento-card-chart-cv`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">5-Fold Cross Validation</div></div>
          <div className="bento-chart-wrap"><canvas id="bento-chart-cv"></canvas></div>
        </ParticleCard>

        {/* Card 6: v1 vs v2 Comparison Table */}
        <ParticleCard className={`${cardClass} bento-card-comparison`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">Version Comparison</div></div>
          <div className="magic-bento-card__content" style={{ overflow: 'auto' }}>
            <table className="bento-comparison-table">
              <thead><tr><th>Dimension</th><th>v1</th><th>v2</th><th>Δ</th></tr></thead>
              <tbody>
                <tr><td>SD-P@10</td><td className="bad">0.5425</td><td className="good">0.9625</td><td className="highlight">▲ +77.3%</td></tr>
                <tr><td>Title-sim P@10</td><td className="bad">~0.10</td><td className="good">0.2225</td><td className="highlight">▲ +122%</td></tr>
                <tr><td>CV mean P@10</td><td className="bad">~0.55</td><td className="good">0.93</td><td className="highlight">▲ +69%</td></tr>
                <tr><td>Scoring</td><td>Content only</td><td>Hybrid</td><td className="highlight">New</td></tr>
                <tr><td>Evaluation</td><td>Single holdout</td><td>5-fold CV</td><td className="highlight">New</td></tr>
                <tr><td>Bayesian</td><td>None</td><td>Applied</td><td className="highlight">New</td></tr>
                <tr><td>Train time</td><td>~2s</td><td>8.3s</td><td style={{ color: '#8b9ab0' }}>+6.3s</td></tr>
              </tbody>
            </table>
          </div>
        </ParticleCard>

        {/* Card 7: Improvements */}
        <ParticleCard className={`${cardClass} bento-card-improvements`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">8 Improvements in v2</div></div>
          <ul className="bento-improvements">
            <li className="bento-improvement-item"><span className="bento-improvement-num">01</span><span><strong>Hybrid scoring</strong> — blends content, popularity, and rating</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">02</span><span><strong>Grid search</strong> — ~30 combos tested, 80/10/10 optimal</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">03</span><span><strong>5-fold CV</strong> — 0.93 ± 0.03 generalisation</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">04</span><span><strong>SD-P@10</strong> — sub-domain relevance metric</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">05</span><span><strong>Title-sim P@10</strong> — semantic title overlap</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">06</span><span><strong>Bayesian smoothing</strong> — Wilson-style confidence</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">07</span><span><strong>Log-scaled popularity</strong> — reduces outlier dominance</span></li>
            <li className="bento-improvement-item"><span className="bento-improvement-num">08</span><span><strong>Filter support</strong> — level and sub-domain post-retrieval</span></li>
          </ul>
        </ParticleCard>

        {/* Card 8: Grid Search Chart (full width) */}
        <ParticleCard className={`${cardClass} bento-card-chart-grid`} style={cardStyle}>
          <div className="magic-bento-card__header"><div className="magic-bento-card__label">Grid Search — Content Weight vs Composite Score</div></div>
          <div className="bento-chart-wrap"><canvas id="bento-chart-grid"></canvas></div>
        </ParticleCard>
      </div>
    </>
  );
}
