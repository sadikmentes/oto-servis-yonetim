/**
 * main.js  —  Global frontend yardımcıları
 */

// ── CSRF token (base.html meta etiketinden) ──────────────────────────────────
const CSRF_TOKEN = document.querySelector('meta[name="csrf-token"]')?.content || '';

/**
 * CSRF başlığını otomatik ekleyen fetch sarmalayıcı.
 * Tüm AJAX POST çağrılarında bunu kullan.
 */
function csrfFetch(url, options = {}) {
  options.headers = options.headers || {};
  if (CSRF_TOKEN) {
    options.headers['X-CSRFToken'] = CSRF_TOKEN;
  }
  return fetch(url, options);
}

// ── Sayfa yüklenince ─────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', function () {

  // Alert'leri 5 saniye sonra kapat
  setTimeout(() => {
    document.querySelectorAll('.alert.alert-dismissible').forEach(el => {
      const bsAlert = bootstrap.Alert.getOrCreateInstance(el);
      if (bsAlert) bsAlert.close();
    });
  }, 5000);

  // Bootstrap tooltip başlat
  document.querySelectorAll('[title]').forEach(el => {
    new bootstrap.Tooltip(el, { trigger: 'hover' });
  });

  // POST formlarına CSRF token ekle (base.html'deki inline script ile birlikte çalışır)
  document.querySelectorAll('form').forEach(function (form) {
    const method = (form.getAttribute('method') || '').toUpperCase();
    if (method === 'POST' && !form.querySelector('input[name="csrf_token"]') && CSRF_TOKEN) {
      const inp = document.createElement('input');
      inp.type  = 'hidden';
      inp.name  = 'csrf_token';
      inp.value = CSRF_TOKEN;
      form.appendChild(inp);
    }
  });

});
