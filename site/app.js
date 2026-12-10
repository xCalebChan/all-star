const list = document.querySelector('#player-list');
const search = document.querySelector('#search');
let players = [];
let conference = 'All';
const WEST = new Set(['DEN','MIN','OKC','LAC','DAL','PHX','NOP','LAL','SAC','GSW','HOU','UTA','MEM','POR','SAS']);
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const initials = name => name.split(/\s+/).slice(0,2).map(x=>x[0]||'').join('').toUpperCase();
function render() {
  const query = search.value.trim().toLowerCase();
  const filtered = players.filter(p => {
    const side = WEST.has(p.team) ? 'West' : 'East';
    return (conference === 'All' || side === conference) && (!query || `${p.name} ${p.team}`.toLowerCase().includes(query));
  });
  if (!filtered.length) {
    list.innerHTML = `<div class="empty-state"><p>${players.length ? 'No players match that search.' : 'No ladder snapshot is available yet. Run the first data refresh to populate the board.'}</p></div>`;
    return;
  }
  list.innerHTML = filtered.map(p => {
    const side = WEST.has(p.team) ? 'West' : 'East';
    const rankTone = p.rank <= 3 ? 'top-three' : '';
    const tags = (p.case || []).slice(0,4).map(x=>`<span class="tag">${escapeHTML(x)}</span>`).join('') || '<span class="tag neutral">balanced case</span>';
    const watch = (p.watch || []).slice(0,1).map(x=>`<span class="tag neutral">room to grow: ${escapeHTML(x)}</span>`).join('');
    const name = escapeHTML(p.name), team = escapeHTML(p.team), img = escapeHTML(p.image);
    return `<article class="player-card">
      <div class="identity"><span class="rank ${rankTone}">${String(p.rank).padStart(2,'0')}</span><div class="portrait"><img src="${img}" alt="${name}" loading="lazy" onerror="this.remove();this.parentElement.textContent='${initials(p.name)}'"></div><div><div class="player-name">${name}</div><div class="player-sub">${team} · ${side}${p.position ? ` · ${escapeHTML(p.position)}` : ''}</div></div></div>
      <div class="case-tags">${tags}${watch}</div>
      <div class="stats"><div class="box-line"><span><b>${p.pts}</b> PTS</span><span><b>${p.reb}</b> REB</span><span><b>${p.ast}</b> AST</span><span><b>${p.stl}</b> STL</span><span><b>${p.blk}</b> BLK</span></div><span class="stats-label">${p.gp} GP · ${p.wins}–${p.losses} W-L · ${p.fgPct}% FG · ${p.threePct}% 3P · ${p.ftPct}% FT</span></div>
      <div class="score"><strong>${Number(p.score).toFixed(1)}</strong><span>INDEX · #${p.rank}</span></div>
    </article>`;
  }).join('');
}
document.querySelectorAll('.tab').forEach(button => button.addEventListener('click', () => {
  document.querySelector('.tab.active').classList.remove('active');
  button.classList.add('active'); conference = button.dataset.conference; render();
}));
search.addEventListener('input', render);
fetch('./data/ladder.json', {cache:'no-store'}).then(r=>{if(!r.ok) throw new Error('Ladder data not published yet');return r.json()}).then(data=>{
  const seasonText = `${data.season || 'NBA'} SEASON`;
  document.querySelector('#season-label').textContent = seasonText;
  document.title = `All-Star Ladder · ${data.season || 'NBA'}`;
  players = data.players || [];
  document.querySelector('#player-count').textContent = players.length || '—';
  if (players.length) {
    document.querySelector('#leader-name').textContent = players[0].name;
    document.querySelector('#leader-note').textContent = `${players[0].team} · index ${players[0].score.toFixed(1)}`;
  } else document.querySelector('#leader-name').textContent = '—';
  document.querySelector('#updated').textContent = data.updatedLabel || 'Waiting for the first stats refresh';
  document.querySelector('#game-note').textContent = `${data.gamesOnRefreshDay || 0} games in latest refresh`;
  document.querySelector('#model-note').textContent = data.modelNote || document.querySelector('#model-note').textContent;
  document.querySelector('#vote-note').textContent = data.voteData || document.querySelector('#vote-note').textContent;
  render();
}).catch(()=>{ document.querySelector('#leader-name').textContent='—'; render(); });
