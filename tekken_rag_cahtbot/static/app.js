function escapeHtml(value) {
  if (value === null || value === undefined) return '';
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#039;');
}

function setLoading(isLoading) {
  const submitBtn = document.getElementById('naturalBtn');
  const judgmentEl = document.getElementById('judgmentContent');

  submitBtn.disabled = isLoading;
  if (isLoading) {
    judgmentEl.innerHTML =
      '<p class="placeholder-text">프레임 데이터 검색 및 상성 판정 중...</p>';
  }
}

async function requestJudgment(question) {
  const judgmentEl = document.getElementById('judgmentContent');
  setLoading(true);

  try {
    const res = await fetch('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || '요청 처리 중 오류가 발생했습니다.');
    }

    const answerText = data.answer || '';
    const lines = answerText.split('\n').filter((line) => line.trim() !== '');

    if (lines.length >= 2) {
      const headline = lines[0];
      const detail = lines.slice(1).join('\n');
      judgmentEl.innerHTML = `
        <div class="summary-text">${escapeHtml(headline)}</div>
        <div class="analysis-text">${escapeHtml(detail)}</div>
      `;
    } else {
      judgmentEl.innerHTML = `<div class="summary-text" style="border-bottom:none; margin-bottom:0; padding-bottom:0;">${escapeHtml(answerText)}</div>`;
    }
  } catch (err) {
    judgmentEl.innerHTML = `<p class="error-text">오류: ${escapeHtml(err.message)}</p>`;
  } finally {
    setLoading(false);
  }
}

document.getElementById('naturalForm').addEventListener('submit', (e) => {
  e.preventDefault();
  const question = document.getElementById('naturalInput').value.trim();
  if (!question) return;
  requestJudgment(question);
});