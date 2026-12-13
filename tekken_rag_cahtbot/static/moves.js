let movesByCharacter = {};
let characters = [];
let selectedCharacter = '';

function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function renderCharacterTabs() {
  const tabsEl = document.getElementById('characterTabs');
  tabsEl.innerHTML = characters
    .map((char) => {
      const count = (movesByCharacter[char] || []).length;
      const activeClass = char === selectedCharacter ? 'active' : '';
      return `
        <button type="button" class="char-tab ${activeClass}" data-char="${escapeHtml(char)}">
          ${escapeHtml(char)} (${count})
        </button>
      `;
    })
    .join('');

  tabsEl.querySelectorAll('.char-tab').forEach((btn) => {
    btn.addEventListener('click', () => {
      selectedCharacter = btn.dataset.char;
      document.getElementById('moveSearchInput').value = '';
      renderCharacterTabs();
      renderMovesTable();
    });
  });
}

function renderMovesTable() {
  const tbody = document.getElementById('movesTableBody');
  const titleEl = document.getElementById('selectedCharTitle');
  const keyword = document.getElementById('moveSearchInput').value.trim().toLowerCase();

  const allMoves = movesByCharacter[selectedCharacter] || [];
  const filtered = keyword
    ? allMoves.filter((m) => {
        const name = String(m.move_name || '').toLowerCase();
        const cmd = String(m.command || '').toLowerCase();
        return name.includes(keyword) || cmd.includes(keyword);
      })
    : allMoves;

  titleEl.textContent = `${selectedCharacter} 기술 목록 (${filtered.length}개)`;

  if (filtered.length === 0) {
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="placeholder-text">일치하는 기술이 없습니다.</td>
      </tr>
    `;
    return;
  }

  tbody.innerHTML = filtered
    .map((m) => {
      const props = Array.isArray(m.properties) && m.properties.length > 0
        ? m.properties.join(', ')
        : '-';
      const copyText = `${selectedCharacter} ${m.move_name}`;

      return `
        <tr class="move-row" data-copy="${escapeHtml(copyText)}" title="클릭하면 '${escapeHtml(copyText)}' 복사">
          <td class="move-name-cell">${escapeHtml(m.move_name)}</td>
          <td class="cmd-cell">${escapeHtml(m.command)}</td>
          <td>${escapeHtml(m.hit_level)}</td>
          <td>${escapeHtml(m.startup)}</td>
          <td>${escapeHtml(m.on_block)}</td>
          <td>${escapeHtml(m.on_hit)}</td>
          <td class="props-cell">${escapeHtml(props)}</td>
        </tr>
      `;
    })
    .join('');

  tbody.querySelectorAll('.move-row').forEach((row) => {
    row.addEventListener('click', async () => {
      const text = row.dataset.copy;
      try {
        await navigator.clipboard.writeText(text);
        const noticeEl = document.getElementById('copyNotice');
        noticeEl.textContent = `'${text}' 복사됨 (1페이지 질문창에 붙여넣기 가능)`;
        setTimeout(() => {
          noticeEl.textContent = '';
        }, 2500);
      } catch (_) {
        // 클립보드 권한 제한 환경 무시
      }
    });
  });
}

async function loadMoves() {
  const tbody = document.getElementById('movesTableBody');
  const badgeEl = document.getElementById('moveCountBadge');

  try {
    const res = await fetch('/api/moves');
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || '기술 데이터를 불러오지 못했습니다.');
    }

    characters = data.characters || [];
    movesByCharacter = data.moves_by_character || {};
    badgeEl.textContent = `총 ${characters.length}명 · ${data.total_count}개 기술`;

    if (characters.length === 0) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="placeholder-text">등록된 캐릭터 기술 데이터가 없습니다.</td>
        </tr>
      `;
      return;
    }

    selectedCharacter = characters[0];
    renderCharacterTabs();
    renderMovesTable();
  } catch (err) {
    badgeEl.textContent = '로드 실패';
    tbody.innerHTML = `
      <tr>
        <td colspan="7" class="error-text">오류: ${escapeHtml(err.message)}</td>
      </tr>
    `;
  }
}

document.getElementById('moveSearchInput').addEventListener('input', renderMovesTable);
loadMoves();