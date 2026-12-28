<?php
/**
 * Optionale Ladezeit-Messung zum Website-Check (Lighthouse über Google PageSpeed Insights).
 *
 * Läuft nur, wenn der Besucher nach dem Check die Schaltfläche „Ladezeit messen“ drückt und der Server freigeschaltet ist
 * (Umgebungsvariable MX_PSI_KEY, ein API-Schlüssel für die PageSpeed-Insights-API; ohne Schlüssel antwortet die Datei mit error=off
 * und der Check zeigt die Schaltfläche gar nicht erst an).
 *
 * Datenfluss: Die bereits geprüfte Adresse (aus dem kurzzeitig gespeicherten Ergebnis, nicht aus der Anfrage) wird an die
 * PageSpeed-Insights-API von Google übermittelt. Es werden keine Kontaktdaten, keine IP-Adresse des Besuchers und kein Name gesendet.
 * Zurück kommen Messwerte, die als Zahlen im temporären Ergebnis (höchstens zwei Stunden) gespeichert werden.
 *
 * Nur für Tests: MX_PSI_ENDPOINT ersetzt die Adresse der API (nur zusammen mit MX_CHECK_ALLOW_PRIVATE=1 wirksam).
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

const PSI_RATE_LIMIT = 3;       // je IP und Zeitfenster
const PSI_RATE_WINDOW = 600;
const PSI_GLOBAL_PER_HOUR = 60; // Schutz des Kontingents beim Anbieter
const PSI_TIMEOUT = 58;

$ALLOW_PRIVATE = getenv('MX_CHECK_ALLOW_PRIVATE') === '1';

function out(int $status, array $body): void {
  http_response_code($status);
  echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
  exit;
}
set_exception_handler(function (Throwable $e) { out(500, ['ok' => false, 'error' => 'server']); });
@set_time_limit(PSI_TIMEOUT + 10);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') out(405, ['ok' => false, 'error' => 'method']);
$key = (string) (getenv('MX_PSI_KEY') ?: '');
if ($key === '') out(200, ['ok' => false, 'error' => 'off']);
if (!function_exists('curl_init')) out(500, ['ok' => false, 'error' => 'server']);

$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($origin !== '' && !$ALLOW_PRIVATE) {
  $oh = parse_url($origin, PHP_URL_HOST) ?: '';
  $sh = preg_replace('/:\d+$/', '', (string) ($_SERVER['HTTP_HOST'] ?? ''));
  if (strcasecmp((string) $oh, (string) $sh) !== 0) out(403, ['ok' => false, 'error' => 'origin']);
}

$data = json_decode((string) file_get_contents('php://input'), true);
$token = is_array($data) ? (string) ($data['token'] ?? '') : '';
if (!preg_match('/^[a-f0-9]{32}$/', $token)) out(422, ['ok' => false, 'error' => 'token']);
$file = sys_get_temp_dir() . '/mx-report-' . $token . '.json';
foreach ((array) glob(sys_get_temp_dir() . '/mx-report-*.json') as $old) { if (@filemtime($old) < time() - 7200) @unlink($old); } // abgelaufene Ergebnisse löschen
foreach ((array) glob(sys_get_temp_dir() . '/mx-psi-*.json') as $old) { $keep = basename($old) === 'mx-psi-global.json' ? 3600 + 60 : PSI_RATE_WINDOW + 60; if (@filemtime($old) < time() - $keep) @unlink($old); } // IP-Zähler zehn Minuten, globale Stundendatei eine Stunde
$report = is_file($file) ? json_decode((string) file_get_contents($file), true) : null;
if (!is_array($report) || empty($report['url']) || (int) ($report['created'] ?? 0) < time() - 7200) { if (is_file($file)) @unlink($file); out(410, ['ok' => false, 'error' => 'expired']); }
if (!empty($report['messung'])) out(200, ['ok' => true] + $report['messung']); // schon gemessen: kein zweiter Abruf

// Ratenbegrenzung je IP und insgesamt je Stunde
$ip = trim(explode(',', (string) ($_SERVER['HTTP_X_FORWARDED_FOR'] ?? $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0'))[0]);
$now = time();
$rateFile = sys_get_temp_dir() . '/mx-psi-' . hash('sha256', $ip) . '.json';
$hits = is_file($rateFile) ? (json_decode((string) file_get_contents($rateFile), true) ?: []) : [];
$hits = array_values(array_filter($hits, fn($t) => $now - (int) $t < PSI_RATE_WINDOW));
if (count($hits) >= PSI_RATE_LIMIT) out(429, ['ok' => false, 'error' => 'rate']);
$gFile = sys_get_temp_dir() . '/mx-psi-global.json';
$g = is_file($gFile) ? (json_decode((string) file_get_contents($gFile), true) ?: []) : [];
$g = array_values(array_filter($g, fn($t) => $now - (int) $t < 3600));
if (count($g) >= PSI_GLOBAL_PER_HOUR) out(429, ['ok' => false, 'error' => 'busy']);
$hits[] = $now; $g[] = $now;
@file_put_contents($rateFile, json_encode($hits));
@file_put_contents($gFile, json_encode($g));

$endpoint = ($ALLOW_PRIVATE && getenv('MX_PSI_ENDPOINT')) ? (string) getenv('MX_PSI_ENDPOINT') : 'https://www.googleapis.com/pagespeedonline/v5/runPagespeed';
$qs = http_build_query(['url' => (string) $report['url'], 'strategy' => 'mobile', 'locale' => 'de'])
  . '&category=performance&category=accessibility&category=best-practices&category=seo';
$ch = curl_init($endpoint . '?' . $qs);
curl_setopt_array($ch, [
  CURLOPT_RETURNTRANSFER => true, CURLOPT_FOLLOWLOCATION => false, CURLOPT_PROTOCOLS => CURLPROTO_HTTP | CURLPROTO_HTTPS,
  CURLOPT_CONNECTTIMEOUT => 5, CURLOPT_TIMEOUT => PSI_TIMEOUT, CURLOPT_ENCODING => '',
  CURLOPT_HTTPHEADER => ['Accept: application/json', 'X-goog-api-key: ' . $key],
  CURLOPT_MAXFILESIZE => 6000000,
]);
$raw = curl_exec($ch);
$code = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
$errno = curl_errno($ch);
curl_close($ch);
if ($errno === 28) out(200, ['ok' => false, 'error' => 'timeout']);
$j = is_string($raw) ? json_decode($raw, true) : null;
// Ursache nur intern unterscheiden (Protokoll ohne Schlüssel und ohne Adresse); nach außen nur: Seite nicht messbar oder Dienst ohne Ergebnis
$perr = (string) ($j['error']['message'] ?? '');
$prun = (string) ($j['lighthouseResult']['runtimeError']['code'] ?? '');
$isTarget = (bool) preg_match('/FAILED_DOCUMENT_REQUEST|ERRORED_DOCUMENT_REQUEST|DNS_FAILURE|NO_FCP|PAGE_HUNG|NOT_HTML|Lighthouse returned error/i', $perr . ' ' . $prun);
$reason = $isTarget ? 'target' : ($code === 429 ? 'quota' : (in_array($code, [401, 403], true) ? 'config' : ($code >= 500 ? 'provider' : ($errno !== 0 ? 'network' : 'unknown'))));
if ($code !== 200 || !is_array($j) || empty($j['lighthouseResult']) || ($prun !== '' && empty($j['lighthouseResult']['categories']))) {
  error_log('messung.php: Messdienst ohne Ergebnis, Ursache=' . $reason . ', HTTP=' . $code . ($prun !== '' ? ', Lighthouse=' . $prun : ''));
  out(200, ['ok' => false, 'error' => $reason === 'target' ? 'target' : 'provider']);
}

$lh = $j['lighthouseResult'];
$cats = [];
foreach (['performance' => 'Geschwindigkeit', 'accessibility' => 'Zugänglichkeit', 'best-practices' => 'Bewährte Verfahren', 'seo' => 'Suchmaschinen-Grundlagen'] as $k => $label) {
  if (isset($lh['categories'][$k]['score']) && is_numeric($lh['categories'][$k]['score'])) $cats[] = ['key' => $k, 'title' => $label, 'score' => (int) round($lh['categories'][$k]['score'] * 100)];
}
// Messwerte mit unseren Schwellen (Google: gut / verbesserungsbedürftig / schlecht)
$defs = [
  'first-contentful-paint'   => ['Erster sichtbarer Inhalt', 1800, 3000, 'Wann der Besucher erstmals etwas sieht.'],
  'largest-contentful-paint' => ['Größter sichtbarer Inhalt (LCP)', 2500, 4000, 'Wann der Hauptinhalt der Seite steht. Google nutzt diesen Wert als Qualitätssignal.'],
  'total-blocking-time'      => ['Blockierzeit (TBT)', 200, 600, 'Wie lange die Seite beim Laden auf Eingaben nicht reagiert.'],
  'cumulative-layout-shift'  => ['Layout-Verschiebung (CLS)', 0.1, 0.25, 'Wie stark Inhalte beim Laden springen.'],
  'speed-index'              => ['Speed Index', 3400, 5800, 'Wie schnell die Seite sichtbar aufgebaut wird.'],
];
$metrics = [];
foreach ($defs as $id => [$label, $good, $mid, $hint]) {
  $a = $lh['audits'][$id] ?? null; if (!is_array($a) || !isset($a['numericValue']) || !is_numeric($a['numericValue'])) continue;
  $v = (float) $a['numericValue'];
  $metrics[] = ['id' => $id, 'title' => $label, 'value' => mb_substr((string) ($a['displayValue'] ?? ''), 0, 24), 'status' => $v <= $good ? 'ok' : ($v <= $mid ? 'warn' : 'bad'), 'hint' => $hint];
}
// Echte Nutzerdaten (Chrome-Nutzerbericht), nur wenn Google für die Adresse welche hat
$field = null;
$fm = $j['loadingExperience']['metrics'] ?? null;
if (is_array($fm) && $fm) {
  $map = ['LARGEST_CONTENTFUL_PAINT_MS' => 'LCP', 'CUMULATIVE_LAYOUT_SHIFT_SCORE' => 'CLS', 'INTERACTION_TO_NEXT_PAINT' => 'INP'];
  $field = [];
  foreach ($map as $k => $label) if (isset($fm[$k]['category'])) $field[] = ['title' => $label, 'category' => in_array($fm[$k]['category'], ['FAST', 'AVERAGE', 'SLOW'], true) ? $fm[$k]['category'] : 'AVERAGE'];
  if (!$field) $field = null;
}
if (!$cats && !$metrics) out(200, ['ok' => false, 'error' => 'failed']);

$result = ['cats' => $cats, 'metrics' => $metrics, 'field' => $field, 'strategy' => 'mobile', 'at' => date('d.m.Y H:i')];
$report['messung'] = $result;
@file_put_contents($file, json_encode($report, JSON_UNESCAPED_UNICODE));
@touch($file, (int) $report['created']); // Ablaufzeit bleibt die des Checks, die Messung verlängert sie nicht
out(200, ['ok' => true] + $result);
