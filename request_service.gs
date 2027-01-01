/**
 * Ticker request service for the market prices feed (Google Apps Script web app).
 *
 * Deploy > New deployment > Web app (Execute as: Me, Who has access: Anyone).
 *
 *   .../exec?t=ESM7%20Index   -> records the ticker, answers "ok"
 *   .../exec                  -> answers the list of requested tickers as CSV (read by the feed)
 *
 * Tickers are kept in the script's own properties (no spreadsheet or extra permission
 * needed); nothing else is done with them.
 */
var KEY = 'tickers';
var MAX_TICKERS = 300;

function list_() {
  var v = PropertiesService.getScriptProperties().getProperty(KEY);
  return v ? JSON.parse(v) : [];
}

function doGet(e) {
  var t = ((e && e.parameter && e.parameter.t) || '').replace(/\s+/g, ' ').trim();
  if (t) {
    if (t.length > 40 || !/^[A-Za-z0-9 .\/=^&:_-]+$/.test(t)) {
      return ContentService.createTextOutput('invalid');
    }
    var lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      var all = list_();
      var upper = all.map(function (x) { return x.toUpperCase(); });
      if (upper.indexOf(t.toUpperCase()) === -1 && all.length < MAX_TICKERS) {
        all.push(t);
        PropertiesService.getScriptProperties().setProperty(KEY, JSON.stringify(all));
      }
    } finally {
      lock.releaseLock();
    }
    return ContentService.createTextOutput('ok');
  }
  var csv = 'Ticker\n' + list_().map(function (x) {
    return '"' + String(x).replace(/"/g, '') + '"';
  }).join('\n');
  return ContentService.createTextOutput(csv).setMimeType(ContentService.MimeType.CSV);
}
