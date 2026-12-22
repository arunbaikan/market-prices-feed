/**
 * Ticker request service for the market prices feed.
 *
 * Paste this into Extensions > Apps Script of a Google Sheet, then
 * Deploy > New deployment > Web app (Execute as: Me, Who has access: Anyone).
 *
 *   .../exec?t=ESM7%20Index   -> records the ticker, answers "ok"
 *   .../exec                  -> answers the list of requested tickers as CSV (read by the feed)
 *
 * Tickers are only stored in the sheet; nothing else is done with them.
 */
var SHEET = 'Requests';
var MAX_ROWS = 500;

function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet();
  var sh = ss.getSheetByName(SHEET) || ss.insertSheet(SHEET);
  if (sh.getLastRow() === 0) sh.appendRow(['Requested at', 'Ticker']);
  return sh;
}

function doGet(e) {
  var t = ((e && e.parameter && e.parameter.t) || '').replace(/\s+/g, ' ').trim();
  var sh = sheet_();
  if (t) {
    if (t.length > 40 || !/^[A-Za-z0-9 .\/=^&:_-]+$/.test(t)) {
      return ContentService.createTextOutput('invalid');
    }
    var lock = LockService.getScriptLock();
    lock.waitLock(10000);
    try {
      var n = sh.getLastRow();
      var existing = n > 1 ? sh.getRange(2, 2, n - 1, 1).getValues().map(function (r) {
        return String(r[0]).toUpperCase();
      }) : [];
      if (existing.indexOf(t.toUpperCase()) === -1 && n <= MAX_ROWS) {
        sh.appendRow([new Date(), t]);
      }
    } finally {
      lock.releaseLock();
    }
    return ContentService.createTextOutput('ok');
  }
  var n = sh.getLastRow();
  var rows = n > 1 ? sh.getRange(2, 2, n - 1, 1).getValues() : [];
  var csv = 'Ticker\n' + rows.map(function (r) {
    return '"' + String(r[0]).replace(/"/g, '') + '"';
  }).join('\n');
  return ContentService.createTextOutput(csv).setMimeType(ContentService.MimeType.CSV);
}
