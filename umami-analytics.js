(function () {
  var ALLOWED_QUERY_KEYS = new Set([
    'utm_source',
    'utm_medium',
    'utm_campaign',
    'utm_content',
    'utm_term',
    'ref',
    'aff',
  ]);

  var SAFE_HASH = /^#[A-Za-z0-9_-]{1,64}$/;

  function normalizePath(pathname) {
    var normalized = String(pathname || '/')
      .toLowerCase()
      .replace(/\/+/g, '/')
      .replace(/\/+$/, '');
    return normalized || '/';
  }

  function isAuthOrPaymentReferrer(refUrl) {
    var host = String(refUrl.hostname || '').toLowerCase();
    if (/^accounts\.google\.[a-z.]+$/.test(host)) {
      return true;
    }
    if (
      host === 'checkout.stripe.com' ||
      host === 'billing.stripe.com' ||
      host === 'appleid.apple.com' ||
      host === 'login.microsoftonline.com'
    ) {
      return true;
    }
    if (host === 'github.com') {
      var refPath = normalizePath(refUrl.pathname);
      if (
        refPath === '/login' ||
        refPath.indexOf('/login/') === 0 ||
        refPath === '/sessions' ||
        refPath.indexOf('/sessions/') === 0
      ) {
        return true;
      }
    }
    return false;
  }

  function sanitizeQuery(searchParams) {
    var kept = new URLSearchParams();
    searchParams.forEach(function (value, key) {
      if (ALLOWED_QUERY_KEYS.has(key) && value && value.length <= 128) {
        kept.append(key, value);
      }
    });
    return kept.toString();
  }

  function sanitizeReferrer(raw, origin) {
    var trimmed = raw.trim();
    if (!trimmed) {
      return '';
    }
    try {
      var refUrl = new URL(trimmed, origin);
      if (refUrl.protocol !== 'http:' && refUrl.protocol !== 'https:') {
        return '';
      }
      if (isAuthOrPaymentReferrer(refUrl)) {
        return '';
      }
      return refUrl.origin + refUrl.pathname;
    } catch (_) {
      return '';
    }
  }

  window.__omnimuxDocsUmamiBeforeSend = function (_type, payload) {
    try {
      if (!payload || typeof payload !== 'object') {
        return false;
      }
      var origin = window.location.origin;
      var sanitized = Object.assign({}, payload);

      if (typeof payload.url === 'string' && payload.url) {
        var isAbsolute = /^https?:\/\//i.test(payload.url);
        var targetUrl = isAbsolute ? payload.url : payload.url.replace(/^\/+/, '/');
        var parsed = new URL(targetUrl, origin);
        if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
          return false;
        }
        var qs = sanitizeQuery(parsed.searchParams);
        var cleanHash = SAFE_HASH.test(parsed.hash) ? parsed.hash : '';
        sanitized.url =
          (isAbsolute ? parsed.origin : '') +
          parsed.pathname +
          (qs ? '?' + qs : '') +
          cleanHash;
      }

      if (typeof payload.referrer === 'string') {
        sanitized.referrer = sanitizeReferrer(payload.referrer, origin);
      }

      return sanitized;
    } catch (_) {
      return false;
    }
  };

  if (document.querySelector('script[data-omnimux-umami="docs"]')) {
    return;
  }

  var script = document.createElement('script');
  script.defer = true;
  script.src = 'https://analytics.omnimux.ai/script.js';
  script.setAttribute('data-website-id', 'd22f4f98-3aa2-4dda-b656-653f3ad00085');
  script.setAttribute('data-domains', 'docs.omnimux.ai');
  script.setAttribute('data-before-send', '__omnimuxDocsUmamiBeforeSend');
  script.setAttribute('data-omnimux-umami', 'docs');
  document.head.appendChild(script);
})();
