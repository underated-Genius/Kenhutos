/* ================================================================
   KenHut OS — Main JavaScript
   ================================================================ */

// ── Mobile sidebar toggle ────────────────────────────────────────
function toggleSidebar() {
  const sidebar = document.querySelector('.sidebar');
  if (sidebar) sidebar.classList.toggle('open');
}

// ── Auto-dismiss alerts ──────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {
  // Flash messages
  document.querySelectorAll('.alert-auto-dismiss').forEach(function (el) {
    setTimeout(function () {
      el.style.transition = 'opacity 0.5s';
      el.style.opacity = '0';
      setTimeout(function () { el.remove(); }, 500);
    }, 4000);
  });

  // Confirmation dialogs for delete actions
  document.querySelectorAll('[data-confirm]').forEach(function (el) {
    el.addEventListener('click', function (e) {
      if (!confirm(el.dataset.confirm)) {
        e.preventDefault();
        e.stopPropagation();
      }
    });
  });

  // Phone number auto-format (Kenyan)
  document.querySelectorAll('input[type="tel"]').forEach(function (input) {
    input.addEventListener('input', function () {
      let v = this.value.replace(/\D/g, '');
      if (v.startsWith('254')) v = '0' + v.slice(3);
      this.value = v;
    });
  });

  // Auto-calculate fee balance
  const amountDue = document.getElementById('amount_due');
  const amountPaid = document.getElementById('amount_paid');
  const balanceDisplay = document.getElementById('balance_display');

  if (amountDue && amountPaid && balanceDisplay) {
    function updateBalance() {
      const due = parseFloat(amountDue.value) || 0;
      const paid = parseFloat(amountPaid.value) || 0;
      const balance = Math.max(0, due - paid);
      balanceDisplay.textContent = 'Balance: KES ' + balance.toLocaleString('en-KE', {
        minimumFractionDigits: 2
      });
      balanceDisplay.style.color = balance > 0 ? 'var(--danger)' : 'var(--success)';
    }
    amountDue.addEventListener('input', updateBalance);
    amountPaid.addEventListener('input', updateBalance);
    updateBalance();
  }

  // Receipt number auto-generate display
  initCharts();
});

// ── Chart Initialization ─────────────────────────────────────────
function initCharts() {
  // Donation bar chart
  const donationChartEl = document.getElementById('donationBarChart');
  if (donationChartEl && window.Chart && window.MONTHLY_DONATIONS) {
    new Chart(donationChartEl, {
      type: 'bar',
      data: {
        labels: window.MONTHLY_DONATIONS.map(d => d.month),
        datasets: [{
          label: 'KES',
          data: window.MONTHLY_DONATIONS.map(d => d.total),
          backgroundColor: 'rgba(27,79,114,0.8)',
          borderRadius: 4,
          borderSkipped: false,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: { display: false },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return ' KES ' + ctx.raw.toLocaleString('en-KE');
              }
            }
          }
        },
        scales: {
          x: {
            grid: { display: false },
            ticks: { font: { size: 10 }, color: '#8D9BB5' }
          },
          y: {
            grid: { color: '#EEF0F6' },
            ticks: {
              font: { size: 10 },
              color: '#8D9BB5',
              callback: function (v) {
                if (v >= 1000) return 'K ' + (v / 1000).toFixed(0);
                return v;
              }
            }
          }
        }
      }
    });
  }

  // Donation type doughnut
  const donationPieEl = document.getElementById('donationPieChart');
  if (donationPieEl && window.Chart && window.DONATION_BY_TYPE) {
    const COLORS = [
      '#1B4F72', '#2E86AB', '#6C2E0A', '#1A5C38', '#B7860B',
      '#A04020', '#2E8B57', '#154360', '#9C7009', '#0E2D42'
    ];
    new Chart(donationPieEl, {
      type: 'doughnut',
      data: {
        labels: window.DONATION_BY_TYPE.map(d => d.type),
        datasets: [{
          data: window.DONATION_BY_TYPE.map(d => d.total),
          backgroundColor: COLORS.slice(0, window.DONATION_BY_TYPE.length),
          borderWidth: 2,
          borderColor: '#FFFFFF',
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: {
          legend: {
            position: 'right',
            labels: { font: { size: 10 }, padding: 10, boxWidth: 12 }
          },
          tooltip: {
            callbacks: {
              label: function (ctx) {
                return ' KES ' + ctx.raw.toLocaleString('en-KE');
              }
            }
          }
        },
        cutout: '65%'
      }
    });
  }

  // CBC Performance distribution chart
  const perfChartEl = document.getElementById('performanceChart');
  if (perfChartEl && window.Chart && window.PERF_LEVELS) {
    new Chart(perfChartEl, {
      type: 'bar',
      data: {
        labels: ['EE', 'ME', 'AE', 'BE'],
        datasets: [{
          data: [
            window.PERF_LEVELS.EE || 0,
            window.PERF_LEVELS.ME || 0,
            window.PERF_LEVELS.AE || 0,
            window.PERF_LEVELS.BE || 0
          ],
          backgroundColor: ['#1A7A4A', '#1A6CAE', '#B56B0A', '#C0392B'],
          borderRadius: 5,
          borderSkipped: false,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 11 }, color: '#5A6B8A' } },
          y: { grid: { color: '#EEF0F6' }, ticks: { stepSize: 1, color: '#8D9BB5' } }
        }
      }
    });
  }

  // Grade enrollment bar chart
  const gradeChartEl = document.getElementById('gradeChart');
  if (gradeChartEl && window.Chart && window.GRADE_DATA) {
    new Chart(gradeChartEl, {
      type: 'bar',
      data: {
        labels: window.GRADE_DATA.map(g => g.grade),
        datasets: [{
          label: 'Students',
          data: window.GRADE_DATA.map(g => g.count),
          backgroundColor: 'rgba(26,92,56,0.8)',
          borderRadius: 4,
          borderSkipped: false,
        }]
      },
      options: {
        responsive: true,
        maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { display: false }, ticks: { font: { size: 10 }, color: '#8D9BB5' } },
          y: { grid: { color: '#EEF0F6' }, ticks: { stepSize: 1, color: '#8D9BB5' } }
        }
      }
    });
  }
}

// ── Attendance bulk mark helper ──────────────────────────────────
function markAll(status) {
  document.querySelectorAll('select[name^="status_"]').forEach(function (sel) {
    sel.value = status;
  });
}

// ── Print helpers ─────────────────────────────────────────────────
function printSection(id) {
  const el = document.getElementById(id);
  if (!el) return;
  const win = window.open('', '_blank');
  win.document.write(`
    <html>
    <head>
      <title>KenHut OS — Print</title>
      <style>
        body { font-family: 'Segoe UI', sans-serif; font-size: 12px; color: #000; }
        table { width: 100%; border-collapse: collapse; }
        th, td { border: 1px solid #ccc; padding: 6px 10px; text-align: left; }
        th { background: #f0f0f0; font-weight: bold; }
        h2 { font-size: 16px; margin-bottom: 4px; }
        .no-print { display: none !important; }
      </style>
    </head>
    <body>${el.innerHTML}</body>
    </html>
  `);
  win.document.close();
  win.focus();
  win.print();
}

// ── Toast notification (lightweight) ────────────────────────────
function showToast(message, type) {
  type = type || 'info';
  const toast = document.createElement('div');
  toast.style.cssText = `
    position: fixed; bottom: 24px; right: 24px; z-index: 9999;
    background: ${type === 'success' ? '#1A7A4A' : type === 'danger' ? '#C0392B' : '#1B4F72'};
    color: #fff; padding: 12px 20px; border-radius: 8px;
    font-size: 0.84rem; font-family: 'Inter', sans-serif;
    box-shadow: 0 4px 20px rgba(0,0,0,0.2);
    animation: slideIn 0.3s ease;
  `;
  toast.textContent = message;
  document.body.appendChild(toast);
  setTimeout(function () {
    toast.style.opacity = '0';
    toast.style.transition = 'opacity 0.4s';
    setTimeout(function () { toast.remove(); }, 400);
  }, 3500);
}
