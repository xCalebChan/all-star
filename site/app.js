const list = document.querySelector('#player-list');
const search = document.querySelector('#search');
const draftPanel = document.querySelector('#draft-panel');
const historyBoard = document.querySelector('#history-board');
const historyMovers = document.querySelector('#history-movers');
const historySelect = document.querySelector('#history-week');
let players = [];
let conference = 'All';
let mode = 'ladder';
let season = 'NBA';
let draftPicks = [];
let historySnapshots = [];
const WEST = new Set(['DEN','MIN','OKC','LAC','DAL','PHX','NOP','NO','LAL','SAC','GSW','GS','HOU','UTA','MEM','POR','SAS','SA']);
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const initials = name => name.split(/\s+/).slice(0,2).map(x=>x[0]||'').join('').toUpperCase();
const conferenceOf = player => ['East','West'].includes(player.conference) ? player.conference : (WEST.has(player.team) ? 'West' : 'East');
const cookieName = () => `allstar-draft-${season}`;

function readDraftCookie() {
  const entry = document.cookie.split('; ').find(item => item.startsWith(`${cookieName()}=`));
  if (!entry) return [];
  try {
    const parsed = JSON.parse(decodeURIComponent(entry.slice(entry.indexOf('=') + 1)));
    return Array.isArray(parsed) ? parsed.map(String) : [];
  } catch { return []; }
}

function saveDraftCookie() {
  const secure = location.protocol === 'https:' ? '; Secure' : '';
  const age = draftPicks.length ? 31536000 : 0;
  document.cookie = `${cookieName()}=${encodeURIComponent(JSON.stringify(draftPicks))}; Max-Age=${age}; Path=/; SameSite=Lax${secure}`;
}

function getConferenceRanks(side) {
  return players.filter(player => conferenceOf(player) === side)
    .slice().sort((a,b) => Number(a.rank) - Number(b.rank));
}

function tierFor(rank) {
  if (rank <= 5) return {label:'Starter watch', className:'starter'};
  if (rank <= 12) return {label:'All-Star reserve watch', className:'reserve'};
  if (rank <= 15) return {label:'Injury replacement watch', className:'replacement'};
  return null;
}

function rankMovement(player, displayRank, snapshotIndex=0) {
  const currentIndex = historySnapshots.findIndex(snapshot => snapshot.week === historySnapshots[snapshotIndex]?.week);
  const previous = historySnapshots[currentIndex + 1];
  if (!previous) return null;
  const priorPlayer = previous.players.find(item => String(item.id) === String(player.id));
  if (!priorPlayer) return null;
  const oldRank = conference === 'All' ? Number(priorPlayer.rank) : Number(priorPlayer.conferenceRank);
  const delta = oldRank - displayRank;
  if (!delta) return '<span class="movement steady" title="No change from last week">—</span>';
  return delta > 0
    ? `<span class="movement up" title="Up ${delta} place${delta===1?'':'s'} from last week">↑ ${delta}</span>`
    : `<span class="movement down" title="Down ${Math.abs(delta)} place${delta===-1?'':'s'} from last week">↓ ${Math.abs(delta)}</span>`;
}

function renderDraftPanel() {
  draftPanel.hidden = mode !== 'draft';
  if (mode !== 'draft') return;
  const sidePanel = side => {
    const picks = draftPicks.map(id => players.find(player => String(player.id) === id))
      .filter(player => player && conferenceOf(player) === side);
    const tierBlock = (label, picksForTier, offset) => `<section class="draft-tier"><h4>${label}<span>${picksForTier.length}</span></h4>${picksForTier.length ? picksForTier.map((player,index) => `<div class="draft-player"><span class="draft-order">${offset+index+1}</span><img src="${escapeHTML(player.image)}" alt="" onerror="this.style.visibility='hidden'"><span><b>${escapeHTML(player.name)}</b><small>${escapeHTML(player.team)}</small></span><button type="button" class="draft-remove" data-remove-id="${escapeHTML(player.id)}" aria-label="Remove ${escapeHTML(player.name)} from draft">×</button></div>`).join('') : '<p class="draft-empty">No picks yet</p>'}</section>`;
    return `<article class="draft-conference"><header><div><span class="eyebrow dark-eyebrow">${side.toUpperCase()} CONFERENCE</span><h3>My ${side} picks</h3></div><span class="draft-count">${picks.length}/15</span></header>${tierBlock('Starter choices',picks.slice(0,5),0)}${tierBlock('Reserve choices',picks.slice(5,12),5)}${tierBlock('Injury replacements',picks.slice(12,15),12)}</article>`;
  };
  draftPanel.innerHTML = `<div class="draft-intro"><div><h3>Your All-Star ballot</h3><p>Your first 5 picks per conference display as starter choices, the next 7 as reserves, and the next 3 as injury replacements. Pick order is saved in a cookie on this device.</p></div><button type="button" id="clear-draft" class="clear-draft" ${draftPicks.length?'':'disabled'}>Clear draft</button></div><div class="draft-columns">${sidePanel('East')}${sidePanel('West')}</div>`;
}

function render() {
  const query = search.value.trim().toLowerCase();
  const filtered = players.filter(player => {
    const side = conferenceOf(player);
    return (conference === 'All' || side === conference) && (!query || `${player.name} ${player.team}`.toLowerCase().includes(query));
  });
  renderDraftPanel();
  document.querySelector('#draft-count').textContent = draftPicks.length;
  document.querySelector('#roster-note').textContent = conference === 'All'
    ? 'Top 5 in each conference are starter watch; ranks 6–12 are reserve watch; ranks 13–15 are injury replacement watch. Filter East or West to see the cut lines.'
    : 'Starter watch: 1–5 · All-Star reserve line: 1–12 · Injury replacement watch: 13–15';
  if (!filtered.length) {
    list.innerHTML = `<div class="empty-state"><p>${players.length ? 'No players match that search.' : 'No ladder snapshot is available yet. Run the first data refresh to populate the board.'}</p></div>`;
    return;
  }
  const showCutLines = conference !== 'All' && !query;
  const cards = [];
  filtered.forEach(player => {
    const side = conferenceOf(player);
    const conferenceRank = Number(player.conferenceRank || getConferenceRanks(side).findIndex(item=>item.id===player.id)+1);
    if (showCutLines && conferenceRank === 13) cards.push('<div class="cutoff-divider"><span>12 All-Star selections</span><b>Selection line</b></div>');
    if (showCutLines && conferenceRank === 16) cards.push('<div class="cutoff-divider replacement-line"><span>Next 3 players</span><b>Injury replacement watch</b></div>');
    const displayRank = conference === 'All' ? Number(player.rank) : conferenceRank;
    const tier = tierFor(conferenceRank);
    const rankTone = displayRank <= 3 ? 'top-three' : '';
    const tags = (player.case || []).slice(0,3).map(value=>`<span class="tag">${escapeHTML(value)}</span>`).join('') || '<span class="tag neutral">balanced case</span>';
    const watch = (player.watch || []).slice(0,1).map(value=>`<span class="tag neutral">room to grow: ${escapeHTML(value)}</span>`).join('');
    const projection = tier ? `<span class="projection ${tier.className}">${tier.label}</span>` : '';
    const id = String(player.id), picked = draftPicks.includes(id);
    const picksOnSide = draftPicks.map(key=>players.find(item=>String(item.id)===key)).filter(item=>item&&conferenceOf(item)===side).length;
    const draftAction = mode === 'draft' ? `<button class="draft-toggle ${picked?'picked':''}" type="button" data-pick-id="${escapeHTML(id)}" aria-pressed="${picked}" ${!picked&&picksOnSide>=15?'disabled':''}>${picked?'Picked · Remove':'＋ Add to draft'}</button>` : '';
    const trend = rankMovement(player, displayRank);
    const name = escapeHTML(player.name), team = escapeHTML(player.team), img = escapeHTML(player.image);
    cards.push(`<article class="player-card ${picked&&mode==='draft'?'draft-selected':''}">
      <div class="identity"><span class="rank ${rankTone}">${String(displayRank).padStart(2,'0')}</span><div class="portrait"><img src="${img}" alt="${name}" loading="lazy" onerror="this.remove();this.parentElement.textContent='${initials(player.name)}'"></div><div><div class="player-name">${name}</div><div class="player-sub">${team} · ${side}${player.position ? ` · ${escapeHTML(player.position)}` : ''}</div>${trend||''}</div></div>
      <div class="case-tags">${projection}${tags}${watch}</div>
      <div class="stats"><div class="box-line"><span><b>${player.pts}</b> PTS</span><span><b>${player.reb}</b> REB</span><span><b>${player.ast}</b> AST</span><span><b>${player.stl}</b> STL</span><span><b>${player.blk}</b> BLK</span></div><span class="stats-label">${player.gp} GP · ${player.wins}–${player.losses} W-L · ${player.fgPct}% FG · ${player.threePct}% 3P · ${player.ftPct}% FT</span></div>
      <div class="score"><strong>${Number(player.score).toFixed(1)}</strong><span>INDEX · #${player.rank}</span>${draftAction}</div>
    </article>`);
  });
  list.innerHTML = cards.join('');
}

function renderHistory() {
  if (!historySnapshots.length) {
    historySelect.innerHTML = '<option value="">No weekly snapshots yet</option>';
    historyBoard.innerHTML = '<div class="empty-state">A weekly snapshot will appear after the first successful stats refresh.</div>';
    historyMovers.innerHTML = '';
    return;
  }
  const selectedKey = historySelect.value || historySnapshots[0].week;
  const selectedIndex = Math.max(0, historySnapshots.findIndex(snapshot=>snapshot.week===selectedKey));
  const snapshot = historySnapshots[selectedIndex];
  const previous = historySnapshots[selectedIndex+1];
  if (historySelect.value !== snapshot.week) historySelect.value = snapshot.week;
  const movement = (player, side) => {
    if (!previous) return null;
    const old = previous.players.find(item=>String(item.id)===String(player.id));
    if (!old) return null;
    const delta = Number(old.conferenceRank)-Number(player.conferenceRank);
    return delta;
  };
  if (!previous) {
    historyMovers.innerHTML = '<div class="history-first">This is the first saved week. Week-over-week movement will show after the next weekly snapshot.</div>';
  } else {
    const changes = snapshot.players.map(player=>({player,delta:movement(player,conferenceOf(player))})).filter(item=>item.delta!==null);
    const risers = changes.filter(item=>item.delta>0).sort((a,b)=>b.delta-a.delta).slice(0,3);
    const fallers = changes.filter(item=>item.delta<0).sort((a,b)=>a.delta-b.delta).slice(0,3);
    const moverList = (label,items,direction) => `<article class="mover-group ${direction}"><h3>${label}</h3>${items.length?items.map(({player,delta})=>`<div><span>${direction==='up'?'↑':'↓'} ${Math.abs(delta)}</span><b>${escapeHTML(player.name)}</b><small>${escapeHTML(player.team)} · ${conferenceOf(player)}</small></div>`).join(''):'<p>No movement this week.</p>'}</article>`;
    historyMovers.innerHTML = `${moverList('Biggest risers',risers,'up')}${moverList('Biggest drops',fallers,'down')}`;
  }
  const confList = side => {
    const group = snapshot.players.filter(player=>conferenceOf(player)===side).sort((a,b)=>Number(a.conferenceRank)-Number(b.conferenceRank)).slice(0,12);
    const previousRanks = previous ? new Map(previous.players.filter(player=>conferenceOf(player)===side).map(player=>[String(player.id),Number(player.conferenceRank)])) : new Map();
    return `<article class="history-conference"><header><span class="eyebrow dark-eyebrow">${side.toUpperCase()} · ${snapshot.label}</span><h3>${side} power rankings</h3></header>${group.map(player=>{const old=previousRanks.get(String(player.id));const delta=old===undefined?null:old-Number(player.conferenceRank);const trend=delta===null?'':delta>0?`<span class="movement up">↑ ${delta}</span>`:delta<0?`<span class="movement down">↓ ${Math.abs(delta)}</span>`:'<span class="movement steady">—</span>';return `<div class="history-row"><b class="history-rank">${player.conferenceRank}</b><img src="${escapeHTML(player.image)}" alt="" loading="lazy" onerror="this.style.visibility='hidden'"><span class="history-name"><b>${escapeHTML(player.name)}</b><small>${escapeHTML(player.team)}</small></span>${trend}<strong>${Number(player.score).toFixed(1)}</strong></div>`}).join('')||'<p class="draft-empty">No players in this snapshot.</p>'}</article>`;
  };
  historyBoard.innerHTML = `${confList('East')}${confList('West')}`;
}

document.querySelectorAll('[data-conference]').forEach(button => button.addEventListener('click', () => {
  document.querySelector('.tabs:not(.view-tabs) .tab.active')?.classList.remove('active');
  button.classList.add('active');
  conference = button.dataset.conference;
  render();
}));
document.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => {
  document.querySelector('.view-tabs .tab.active')?.classList.remove('active');
  button.classList.add('active');
  mode = button.dataset.mode;
  render();
}));
search.addEventListener('input', render);
list.addEventListener('click', event => {
  const button = event.target.closest('[data-pick-id]');
  if (!button) return;
  const id = String(button.dataset.pickId);
  if (draftPicks.includes(id)) draftPicks = draftPicks.filter(value=>value!==id);
  else {
    const player = players.find(item=>String(item.id)===id);
    const count = draftPicks.map(key=>players.find(item=>String(item.id)===key)).filter(item=>item&&conferenceOf(item)===conferenceOf(player)).length;
    if (count>=15) return;
    draftPicks.push(id);
  }
  saveDraftCookie();
  render();
});
draftPanel.addEventListener('click', event => {
  if (event.target.closest('#clear-draft')) draftPicks=[];
  else {
    const button=event.target.closest('[data-remove-id]');
    if (!button) return;
    draftPicks=draftPicks.filter(id=>id!==String(button.dataset.removeId));
  }
  saveDraftCookie();
  render();
});
historySelect.addEventListener('change', renderHistory);

async function loadHistory() {
  try {
    const response=await fetch('./data/history/index.json',{cache:'no-store'});
    if (!response.ok) throw new Error('No history index');
    const index=await response.json();
    const seasonWeeks=(index.weeks||[]).filter(item=>!item.season||item.season===season);
    historySnapshots=(await Promise.all(seasonWeeks.map(async item=>{
      const file=await fetch(`./data/history/${encodeURIComponent(item.key)}.json`,{cache:'no-store'});
      if (!file.ok) return null;
      return file.json();
    }))).filter(Boolean).sort((a,b)=>b.week.localeCompare(a.week));
    historySelect.innerHTML=historySnapshots.map(item=>`<option value="${escapeHTML(item.week)}">${escapeHTML(item.label)}</option>`).join('');
  } catch { historySnapshots=[]; }
  renderHistory();
  render();
}

fetch('./data/ladder.json',{cache:'no-store'}).then(response=>{if(!response.ok)throw new Error('Ladder data not published yet');return response.json()}).then(data=>{
  season=data.season||'NBA';
  document.querySelector('#season-label').textContent=`${season} SEASON`;
  document.title=`All-Star Ladder · ${season}`;
  players=data.players||[];
  draftPicks=readDraftCookie().filter(id=>players.some(player=>String(player.id)===id));
  document.querySelector('#player-count').textContent=players.length||'—';
  if(players.length){document.querySelector('#leader-name').textContent=players[0].name;document.querySelector('#leader-note').textContent=`${players[0].team} · index ${Number(players[0].score).toFixed(1)}`}
  else document.querySelector('#leader-name').textContent='—';
  document.querySelector('#updated').textContent=data.updatedLabel||'Waiting for the first stats refresh';
  document.querySelector('#game-note').textContent=`${data.gamesOnRefreshDay||0} games in latest refresh`;
  document.querySelector('#model-note').textContent=data.modelNote||document.querySelector('#model-note').textContent;
  document.querySelector('#vote-note').textContent=data.voteData||'Starter watch is stat-led; official vote totals are not in this stats feed.';
  render();
  loadHistory();
}).catch(()=>{document.querySelector('#leader-name').textContent='—';render();loadHistory()});
