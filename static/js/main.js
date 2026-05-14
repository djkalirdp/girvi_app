// ─────────────────────────────────────────────
// GLOBAL SEARCH
// ─────────────────────────────────────────────
const globalSearch = document.getElementById('globalSearch');
const searchResults = document.getElementById('searchResults');

let searchTimer;
if (globalSearch) {
  globalSearch.addEventListener('input', function () {
    clearTimeout(searchTimer);
    const q = this.value.trim();
    if (q.length < 2) { searchResults.innerHTML = ''; return; }
    searchTimer = setTimeout(async () => {
      const r = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
      const data = await r.json();
      if (data.length === 0) {
        searchResults.innerHTML = '<div class="s-item" style="color:#888">No results found</div>';
        return;
      }
      searchResults.innerHTML = data.map(l => `
        <a class="s-item" href="/loans/${l.id}">
          <strong>${l.girvi_number}</strong> — ${l.naam}
          <span class="badge badge-${l.status.toLowerCase()}" style="float:right">${l.status}</span>
          <br><small style="color:#888">${l.loan_date} | ₹${parseFloat(l.loan_amount).toLocaleString('en-IN')}</small>
        </a>
      `).join('');
    }, 300);
  });

  document.addEventListener('click', function (e) {
    if (!globalSearch.contains(e.target) && !searchResults.contains(e.target)) {
      searchResults.innerHTML = '';
      globalSearch.value = '';
    }
  });
}

// ─────────────────────────────────────────────
// PRINT MODAL HELPERS (base modal)
// ─────────────────────────────────────────────
function doPrint() {
  const content = document.getElementById('printContent').innerHTML;
  const w = window.open('', '_blank', 'width=420,height=700');
  w.document.write(`<html><head><title>Print</title>
  <style>
    body{font-family:monospace;font-size:12px;margin:4px;}
    .thermal-slip{width:72mm;border:1px dashed #999;padding:8px;margin:4px auto;page-break-after:always;}
    .slip-shop{font-size:14px;font-weight:bold;text-align:center;}
    .slip-addr{font-size:10px;text-align:center;}
    .slip-row{display:flex;justify-content:space-between;margin:2px 0;}
    .slip-copy{text-align:center;font-weight:bold;margin-top:6px;border:1px solid #333;padding:3px;}
    hr{border:none;border-top:1px dashed #999;margin:4px 0;}
    @media print{.thermal-slip{border:none;margin:0;}}
  </style></head><body>${content}</body></html>`);
  w.document.close(); w.focus();
  setTimeout(() => { w.print(); }, 500);
}

function closeModal() {
  document.getElementById('printModal').classList.add('hidden');
}

// ─────────────────────────────────────────────
// UTILITY
// ─────────────────────────────────────────────
function fmtMoney(n) {
  return '₹' + parseFloat(n).toLocaleString('en-IN', { maximumFractionDigits: 0 });
}
function fmtDate(s) {
  if (!s) return '—';
  const d = new Date(s);
  return d.toLocaleDateString('en-IN');
}
