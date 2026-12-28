<?php
/**
 * Markentrix · Formular-Endpunkt für Kontaktformular und Potenzial-Check.
 * Läuft auf dem eigenen Server (Hetzner, Caddy oder nginx + PHP-FPM ≥ 7.4). Gleiche Domain, kein CORS.
 *
 * Versand: Sind die Umgebungsvariablen MX_SMTP_HOST, MX_SMTP_USER und MX_SMTP_PASS gesetzt
 * (z. B. in docker-compose.yml), geht die Mail direkt per SMTP raus (Port 465 SSL oder 587 STARTTLS).
 * Sonst wird mail() benutzt, was einen lokalen Mailserver voraussetzt. Optional: MX_SMTP_PORT,
 * MX_MAIL_TO, MX_MAIL_FROM, MX_LOG_FILE, MX_WEBHOOK, MX_SMTP_SECURITY (ssl, tls, none).
 * Portal-CRM (nur Website-Check-Berichtsanfragen, siehe mx-portal.php): MX_PORTAL_URL (Standard https://portal.markentrix.de, leer = aus),
 * MX_PORTAL_FUNNEL_CHECK (Standard website-check), MX_PORTAL_FUNNEL_ADS (Standard google-ads).
 *
 * Eingang:  POST /api/anfrage.php  mit JSON (Content-Type: application/json) oder Formulardaten
 * Ausgang:  JSON {"ok":true} bzw. {"ok":false,"error":"…"} mit passendem HTTP-Status
 *
 * Ablauf: Honeypot prüfen → Pflichtfelder prüfen → Ratenbegrenzung je IP → E-Mail an Postfach
 *         → Website-Check-Bericht: Lead im Portal-CRM anlegen → optional Weiterleitung an einen Webhook (n8n o. ä.) → optional Protokollzeile.
 * Konfiguration nur in $CONFIG. Keine Ausgabe von Serverpfaden oder Stacktraces an den Browser.
 */
declare(strict_types=1);

$CONFIG = [
  'to'             => getenv('MX_MAIL_TO')   ?: 'info@markentrix.de',    // Empfänger der Anfragen
  'from'           => getenv('MX_MAIL_FROM') ?: 'website@markentrix.de', // Absender, muss zur Domain passen (SPF/DKIM beim Hoster)
  'subject_prefix' => '[markentrix.de] ',
  'portal_url'     => getenv('MX_PORTAL_URL') !== false ? (string) getenv('MX_PORTAL_URL') : 'https://portal.markentrix.de', // Portal-CRM; '' = keine Übergabe
  'portal_funnel_check' => getenv('MX_PORTAL_FUNNEL_CHECK') ?: 'website-check', // Kampagne im Portal (Quelle website_check)
  'portal_funnel_ads'   => getenv('MX_PORTAL_FUNNEL_ADS') !== false ? (string) getenv('MX_PORTAL_FUNNEL_ADS') : 'google-ads', // Kampagne für Google-Ads-Besucher (Quelle google_ads)
  'webhook'        => getenv('MX_WEBHOOK') ?: '',      // optional, z. B. https://n8n.example.de/webhook/markentrix-anfrage
  'log_file'       => getenv('MX_LOG_FILE') !== false ? (string) getenv('MX_LOG_FILE') : dirname(__DIR__, 2) . '/anfragen.log', // außerhalb des Webroots; '' = kein Protokoll
  'smtp_host'      => getenv('MX_SMTP_HOST') ?: '',    // leer = mail() verwenden
  'smtp_port'      => (int) (getenv('MX_SMTP_PORT') ?: 465),
  'smtp_user'      => getenv('MX_SMTP_USER') ?: '',
  'smtp_pass'      => getenv('MX_SMTP_PASS') ?: '',
  'smtp_security'  => getenv('MX_SMTP_SECURITY') ?: '', // ssl (Standard bei 465), tls = STARTTLS (Standard sonst), none = nur für lokale Relays
  'confirm'        => getenv('MX_CONFIRM') !== '0',     // Bestätigungsmail an Absender; MX_CONFIRM=0 schaltet sie ab
  'confirm_max'    => 2,                                // höchstens so viele Bestätigungen je Adresse in 24 Stunden
  'rate_limit'     => 6,                               // Anfragen je IP …
  'rate_window'    => 600,                             // … innerhalb von Sekunden
  'max_len'        => 4000,
];

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

function respond(int $status, array $body): void {
  http_response_code($status);
  echo json_encode($body, JSON_UNESCAPED_UNICODE);
  exit;
}

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
  respond(405, ['ok' => false, 'error' => 'method']);
}

// Eingabe lesen (JSON bevorzugt, sonst klassische Formulardaten)
$raw  = (string) file_get_contents('php://input');
$data = json_decode($raw, true);
if (!is_array($data)) {
  $data = $_POST;
}
if (!is_array($data) || !$data) {
  respond(400, ['ok' => false, 'error' => 'empty']);
}

// Honeypot: Bots füllen das versteckte Feld aus → still "ok" zurückgeben
if (!empty($data['website'])) {
  respond(200, ['ok' => true]);
}

// Felder bereinigen
$clean = [];
foreach ($data as $key => $value) {
  if (!is_string($key) || !preg_match('/^[a-z_\-]{1,40}$/i', $key)) continue;
  if (is_array($value)) $value = implode(', ', array_map('strval', $value));
  $value = trim(strip_tags((string) $value));
  $value = preg_replace('/[\r\n]+/', "\n", $value);
  $clean[$key] = mb_substr($value, 0, $CONFIG['max_len']);
}

// Gewählte Stufe (1 bis 3) und Zahl der verpassten Anrufe nur in dieser Form übernehmen
if (isset($clean['stufe']) && !preg_match('/^[123]$/', $clean['stufe'])) { $clean['stufe'] = ''; }
if (isset($clean['verpasste_anrufe'])) { $clean['verpasste_anrufe'] = mb_substr(preg_replace('/[^0-9a-zA-Z ,.\-]/', '', $clean['verpasste_anrufe']), 0, 12); }

$name  = $clean['name']  ?? '';
$email = $clean['email'] ?? '';
$isCallback = (($clean['quelle'] ?? '') === 'Rückruf');
$isCheck = (($clean['quelle'] ?? '') === 'Website-Check');
if ($isCheck) {
  // Website-Check: E-Mail-Adresse oder Telefonnummer genügt, der Name ist freiwillig
  $digits = preg_replace('/\D/', '', (string) ($clean['tel'] ?? ''));
  $telOk  = strlen($digits) >= 6 && strlen($digits) <= 16;
  $mailOk = $email !== '' && filter_var($email, FILTER_VALIDATE_EMAIL);
  if (!$mailOk && !$telOk) {
    respond(422, ['ok' => false, 'error' => 'fields']);
  }
  if (!$mailOk) { $email = ''; $clean['email'] = ''; }
  if (!$telOk) { $clean['tel'] = ''; }
} elseif ($isCallback) {
  // Rückrufwunsch: Name und Telefonnummer genügen, eine E-Mail-Adresse ist optional
  $digits = preg_replace('/\D/', '', (string) ($clean['tel'] ?? ''));
  if ($name === '' || strlen($digits) < 6 || strlen($digits) > 16) {
    respond(422, ['ok' => false, 'error' => 'fields']);
  }
  if ($email !== '' && !filter_var($email, FILTER_VALIDATE_EMAIL)) $email = '';
  $clean['email'] = $email;
} elseif ($name === '' || !filter_var($email, FILTER_VALIDATE_EMAIL)) {
  respond(422, ['ok' => false, 'error' => 'fields']);
}
if (($clean['einwilligung'] ?? '') !== 'ja') {
  respond(422, ['ok' => false, 'error' => 'consent']);
}
// Befristete Aktionen: Anfragen mit einem Aktionscode nach Fristende werden nicht als Aktionsanfrage geführt
$ACTION_UNTIL = ['nikolaus-auftritt' => '2026-12-06']; // bis einschließlich dieses Tages (Europe/Berlin)
if (!empty($clean['aktion']) && isset($ACTION_UNTIL[$clean['aktion']])) {
  $todayBerlin = (new DateTime('now', new DateTimeZone('Europe/Berlin')))->format('Y-m-d');
  if ($todayBerlin > $ACTION_UNTIL[$clean['aktion']]) $clean['aktion'] = $clean['aktion'] . ' (abgelaufen, Anfrage nach Fristende, kein Aktionspreis)';
}
// Unternehmer-Bestätigung (§ 14 BGB): Pflicht bei allen Anfrageformularen außer der Checkliste
$needsBusiness = in_array(($clean['quelle'] ?? ''), ['Kontaktformular', 'Rückruf', 'Website-Check', 'Bewerbung'], true);
if ($needsBusiness && ($clean['unternehmer'] ?? '') !== 'ja') {
  respond(422, ['ok' => false, 'error' => 'business']);
}

// Ratenbegrenzung je IP (einfach, dateibasiert)
$ip   = $_SERVER['HTTP_X_FORWARDED_FOR'] ?? $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0';
$ip   = trim(explode(',', $ip)[0]);
$rate = sys_get_temp_dir() . '/mx-rate-' . hash('sha256', $ip) . '.json';
$hits = [];
if (is_file($rate)) {
  $hits = json_decode((string) file_get_contents($rate), true) ?: [];
}
$now  = time();
$hits = array_values(array_filter($hits, fn($t) => $now - (int) $t < $CONFIG['rate_window']));
if (count($hits) >= $CONFIG['rate_limit']) {
  respond(429, ['ok' => false, 'error' => 'rate']);
}
$hits[] = $now;
@file_put_contents($rate, json_encode($hits));

// E-Mail zusammensetzen
$quelle  = $clean['quelle'] ?? 'Website';
$order   = ['quelle', 'name', 'firma', 'email', 'tel', 'thema', 'budget', 'aktion', 'stufe', 'verpasste_anrufe', 'bedarf', 'status', 'zeitplan', 'branche', 'mitarbeiter', 'kanal', 'anfragen', 'empfehlung', 'wunschtermin', 'wunschzeit', 'checkliste', 'termin_iso', 'nachricht_text', 'utm_source', 'utm_medium', 'utm_campaign', 'utm_referrer', 'website_check', 'kontakt_gewuenscht', 'rolle', 'region', 'link', 'seite', 'zeit'];
$lines   = [];
foreach ($order as $k) {
  if (isset($clean[$k]) && $clean[$k] !== '') $lines[] = str_pad($k, 14) . ': ' . $clean[$k];
}
foreach ($clean as $k => $v) {
  if (!in_array($k, $order, true) && !in_array($k, ['nachricht', 'form-name', 'einwilligung', 'unternehmer', 'bericht_token'], true) && $v !== '') $lines[] = str_pad($k, 14) . ': ' . $v;
}
// Website-Check: Bericht aus dem temporären Speicher laden (Token wurde vom Check erzeugt, nicht frei wählbar)
$report = null; $reportFile = '';
if ($quelle === 'Website-Check' && preg_match('/^[a-f0-9]{32}$/', (string) ($clean['bericht_token'] ?? ''))) {
  $reportFile = sys_get_temp_dir() . '/mx-report-' . $clean['bericht_token'] . '.json';
  foreach ((array) glob(sys_get_temp_dir() . '/mx-report-*.json') as $old) { if (@filemtime($old) < time() - 7200) @unlink($old); } // abgelaufene Ergebnisse löschen
  if (is_file($reportFile)) $report = json_decode((string) file_get_contents($reportFile), true);
  if (!is_array($report) || empty($report['categories']) || (int) ($report['created'] ?? 0) < time() - 7200) $report = null; // absolute Ablaufzeit seit dem Check
}
if ($report) {
  $lines[] = '';
  $lines[] = 'Website-Check ' . $report['host'] . ': ' . $report['score'] . ' von 100 (' . $report['grade'] . ')' . ($report['cap'] ? ', gedeckelt: ' . $report['cap'] : '');
  foreach ($report['categories'] as $cat) $lines[] = '  ' . str_pad((string) $cat['score'], 3, ' ', STR_PAD_LEFT) . '  ' . $cat['title'];
  $worst = [];
  foreach ($report['categories'] as $cat) foreach ($cat['items'] as $it) if ($it['status'] === 'bad') $worst[] = '  - ' . $it['title'];
  if ($worst) { $lines[] = 'Mangelhaft:'; foreach (array_slice($worst, 0, 12) as $w) $lines[] = $w; }
  if (!empty($report['ki']['chancen'])) { $lines[] = 'KI-Potenzial' . (!empty($report['ki']['branche']) ? ' (' . $report['ki']['branche'] . ')' : '') . ', Reife ' . (int) $report['ki']['reife'] . '/100:'; foreach ($report['ki']['chancen'] as $ch) $lines[] = '  - ' . $ch['titel']; }
  $lines[] = '';
}
$lines[] = str_pad('einwilligung', 14) . ': ja (' . gmdate('c') . ' UTC, IP-Hash ' . substr(hash('sha256', $ip), 0, 12) . ')';
if ($needsBusiness) $lines[] = str_pad('unternehmer', 14) . ': ja, Bestätigung nach § 14 BGB (' . gmdate('c') . ' UTC)';
$body    = ($quelle === 'Bewerbung' ? "Neue Bewerbung über markentrix.de" : "Neue Anfrage über markentrix.de") . "\n\n" . implode("\n", $lines) . "\n";
$subject = $CONFIG['subject_prefix'] . $quelle . ': ' . ($name !== '' ? $name : ($email !== '' ? $email : (string) ($clean['tel'] ?? '')));

$fromName = '=?UTF-8?B?' . base64_encode('Markentrix Website') . '?=';
// SMTP-Versand und deliver() liegen in mx-mail.php (wird auch vom Wochenbericht genutzt), die HTML-Vorlage in mx-template.php
require_once __DIR__ . '/mx-mail.php';
require_once __DIR__ . '/mx-template.php';

[$ownerBody, $ownerType] = mx_multipart($body, owner_mail_html($clean, $report, $quelle, 'ja (' . gmdate('c') . ' UTC, IP-Hash ' . substr(hash('sha256', $ip), 0, 12) . ')' . ($needsBusiness ? ' · Unternehmer nach § 14 BGB bestätigt: ja' : '')));
$headers  = [
  'From: ' . $fromName . ' <' . $CONFIG['from'] . '>',
  ...($email !== '' ? ['Reply-To: ' . $email] : []),
  'MIME-Version: 1.0',
  $ownerType,
  'X-Mailer: markentrix-website',
];
$encodedSubject = '=?UTF-8?B?' . base64_encode($subject) . '?=';

$sent = deliver($CONFIG, $CONFIG['to'], $encodedSubject, $ownerBody, $headers);

/** Bezeichnungen der Formularfelder für die interne Mail. */
function mx_labels(): array {
  return [
  'thema' => 'Gewünschte Leistung', 'budget' => 'Budget', 'bedarf' => 'Bedarf', 'status' => 'Ausgangslage', 'zeitplan' => 'Zeitplan',
  'branche' => 'Branche', 'mitarbeiter' => 'Unternehmensgröße', 'aktion' => 'Aktion', 'stufe' => 'Stufe', 'verpasste_anrufe' => 'Verpasste Anrufe pro Woche', 'anfragen' => 'Anfragen pro Monat', 'empfehlung' => 'Einschätzung', 'rolle' => 'Rolle', 'region' => 'Region',
  'link' => 'Link', 'kontakt_gewuenscht' => 'Kontakt gewünscht', 'wunschzeit' => 'Rückruf gewünscht', 'checkliste' => 'Checkliste',
  ];
}

/** Interne Anfrage-Mail an Markentrix (HTML im Markentrix-Design). Alle Werte werden maskiert. */
function owner_mail_html(array $c, ?array $report, string $quelle, string $consent): string {
  $name = (string) ($c['name'] ?? ''); $email = (string) ($c['email'] ?? ''); $tel = (string) ($c['tel'] ?? '');
  if ($name === '') $name = $email !== '' ? $email : ($tel !== '' ? $tel : 'ohne Namen');
  $when = (new DateTime('now', new DateTimeZone('Europe/Berlin')))->format('d.m.Y, H:i') . ' Uhr';
  $isJob = $quelle === 'Bewerbung';
  $isCb = $quelle === 'Rückruf';
  $tag = $isJob ? 'Neue Bewerbung' : ($isCb ? 'Rückruf' : ($quelle === 'Checkliste-PDF' ? 'Checkliste' : ($report ? 'Website-Check' : 'Neue Anfrage')));
  $link = fn(string $href, string $label): string => '<a href="' . mx_h($href) . '" style="color:#045268;text-decoration:underline">' . mx_h($label) . '</a>';
  $in = mx_title($quelle . ' · ' . $when, $name, mx_chip($quelle) . ($report ? ' ' . mx_chip($report['host'] . ': ' . $report['score'] . ' von 100', '#E0E6E9', '#045268') : ''));
  // Kontakt und Schnellaktionen
  $tel_clean = preg_replace('/[^0-9+]/', '', $tel);
  $in .= mx_section('Kontakt', mx_rows([
    ['E-Mail', $email !== '' ? $link('mailto:' . $email, $email) : ''],
    ['Telefon', $tel !== '' ? $link('tel:' . $tel_clean, $tel) : ''],
    ['Unternehmen', mx_h((string) ($c['firma'] ?? ''))],
  ]) . '<div style="padding-top:12px">'
    . ($isCb && $tel_clean !== '' ? mx_btn('tel:' . $tel_clean, 'Jetzt anrufen: ' . $tel) : '')
    . ($email !== '' ? mx_btn('mailto:' . $email . '?subject=' . rawurlencode('Ihre Anfrage bei Markentrix'), 'Antworten', !$isCb) : '')
    . (!$isCb && $tel_clean !== '' ? mx_btn('tel:' . $tel_clean, 'Anrufen', false) : '') . '</div>');
  // Anliegen
  $rows = [];
  foreach (mx_labels() as $k => $label) {
    if (empty($c[$k])) continue;
    $v = (string) $c[$k];
    $rows[] = [$label, ($k === 'link' && preg_match('#^https?://#i', $v)) ? $link($v, $v) : mx_h($v)];
  }
  if (!empty($c['wunschtermin'])) $rows[] = ['Wunschtermin', '<b>' . mx_h((string) $c['wunschtermin']) . '</b>'];
  $body = mx_rows($rows);
  if (!empty($c['nachricht_text'])) $body .= '<div style="padding-top:12px">' . mx_quote((string) $c['nachricht_text']) . '</div>';
  if ($body !== '') $in .= mx_section($isJob ? 'Bewerbung' : ($isCb ? 'Rückruf' : 'Anliegen'), $body);
  // Website-Check
  if ($report) {
    $col = fn(int $sc): string => $sc >= 80 ? '#045268' : ($sc >= 55 ? '#964F08' : '#B3261E');
    $h = '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:#F4F6F7;border:1px solid #E1F0F6;border-radius:12px;margin-bottom:10px"><tr>'
       . '<td style="padding:14px 18px;width:90px"><div style="font-size:38px;line-height:1;font-weight:bold;color:' . $col((int) $report['score']) . '">' . (int) $report['score'] . '</div><div style="font-size:12px;color:#4E5C5F">von 100</div></td>'
       . '<td style="padding:14px 18px 14px 0;font-size:14px;color:#0C2128"><b>' . mx_h((string) $report['host']) . '</b><br><span style="font-size:13px;color:#4E5C5F">Note ' . mx_h((string) $report['grade']) . ($report['cap'] ? ', gedeckelt: ' . mx_h((string) $report['cap']) : '') . '</span></td></tr></table>';
    foreach ($report['categories'] as $cat) {
      $sc = (int) $cat['score'];
      $h .= '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="margin-bottom:8px"><tr><td style="font-size:13px;padding-bottom:3px">' . mx_h((string) $cat['title']) . '</td><td align="right" style="font-size:13px;font-weight:bold;color:' . $col($sc) . '">' . $sc . '</td></tr>'
          . '<tr><td colspan="2" style="background:#E1F0F6;border-radius:6px;height:8px;line-height:8px;font-size:0"><div style="width:' . max(2, $sc) . '%;background:' . $col($sc) . ';height:8px;border-radius:6px"></div></td></tr></table>';
    }
    $worst = [];
    foreach ($report['categories'] as $cat) foreach ($cat['items'] as $it) if ($it['status'] === 'bad') $worst[] = (string) $it['title'];
    if ($worst) $h .= '<p style="margin:10px 0 4px;font-size:13px;font-weight:bold;color:#B3261E">Mangelhaft</p><ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.6;color:#0C2128">' . implode('', array_map(fn($w) => '<li>' . mx_h($w) . '</li>', array_slice($worst, 0, 12))) . '</ul>';
    if (!empty($report['ki']['chancen'])) $h .= '<p style="margin:10px 0 4px;font-size:13px;font-weight:bold;color:#045268">KI-Potenzial' . (!empty($report['ki']['branche']) ? ' · ' . mx_h((string) $report['ki']['branche']) : '') . ' · Reife ' . (int) $report['ki']['reife'] . ' von 100</p><ul style="margin:0;padding-left:18px;font-size:13px;line-height:1.6;color:#0C2128">' . implode('', array_map(fn($ch) => '<li>' . mx_h((string) $ch['titel']) . '</li>', $report['ki']['chancen'])) . '</ul>';
    $in .= mx_section('Website-Check', $h);
  }
  // Herkunft
  $src = mx_rows([
    ['Aufmerksam geworden', mx_h((string) ($c['kanal'] ?? ''))],
    ['Kampagne', mx_h(implode(' / ', array_filter([(string) ($c['utm_source'] ?? ''), (string) ($c['utm_medium'] ?? ''), (string) ($c['utm_campaign'] ?? ''), (string) ($c['utm_referrer'] ?? '')])))],
    ['Seite', mx_h((string) ($c['seite'] ?? ''))],
  ]);
  if ($src !== '') $in .= mx_section('Herkunft', $src);
  $in .= '<tr><td style="padding:10px 26px 22px"></td></tr>';
  $foot = 'Einwilligung: ' . mx_h($consent) . '<br>Automatisch erzeugt von markentrix.de.' . ($email !== '' ? ' Antworten geht direkt an ' . mx_h($email) . '.' : ' Keine E-Mail-Adresse angegeben, bitte telefonisch zurückrufen.');
  return mx_shell($tag, $in, $foot, $name . ': ' . ($c['thema'] ?? $quelle));
}

/** Bestätigung an den Absender (Anfrage oder Bewerbung): Text und HTML. */
function confirm_mail(array $c, string $name, string $quelle, string $text): array {
  $isJob = $quelle === 'Bewerbung';
  $first = preg_replace('/[\x00-\x1F\x7F]/', '', mb_substr($name, 0, 80));
  $labels = ['landingpage' => 'Landingpage', 'website' => 'Unternehmenswebsite', 'relaunch' => 'Relaunch einer bestehenden Website', 'funnel' => 'Website mit Anfragestrecke', 'unklar' => 'Noch offen, Beratung gewünscht'];
  $rows = [];
  if ($isJob) {
    if (!empty($c['rolle'])) $rows[] = ['Rolle', mx_h(mb_substr((string) $c['rolle'], 0, 80))];
  } else {
    if (!empty($c['bedarf']) && isset($labels[$c['bedarf']])) $rows[] = ['Anliegen', mx_h($labels[$c['bedarf']])];
    if (!empty($c['thema'])) $rows[] = ['Thema', mx_h(mb_substr((string) $c['thema'], 0, 120))];
    if (!empty($c['wunschtermin'])) $rows[] = ['Wunschtermin', mx_h(mb_substr((string) $c['wunschtermin'], 0, 120))];
  }
  $steps = $isJob
    ? [['Wir lesen Ihre Angaben', 'und sehen uns Ihr Profil oder Portfolio an.'], ['Kurzes Kennenlernen', 'Wir vereinbaren einen Termin per Telefon oder Video.'], ['Zusammenarbeit', 'Wir besprechen offen Aufgaben und Konditionen, bei Vertriebspartnern auch die Provision.']]
    : [['Rückmeldung', 'Wir lesen Ihre Anfrage und melden uns werktags innerhalb von 24 Stunden.'], ['Erstgespräch', 'Rund 30 Minuten, kostenlos: Ausgangslage und Ziel.'], ['Angebot', 'Festpreis und klarer Umfang. Sie entscheiden in Ruhe.']];
  $in = mx_title($isJob ? 'Bewerbung eingegangen' : 'Anfrage eingegangen', 'Vielen Dank, ' . $first . '.',
    $isJob ? 'Ihre Bewerbung ist bei uns eingegangen. Wir melden uns zeitnah per E-Mail oder Telefon bei Ihnen.'
           : 'Ihre Anfrage ist bei uns eingegangen. Wir melden uns werktags innerhalb von 24 Stunden persönlich bei Ihnen.');
  $sum = mx_rows($rows);
  if (!empty($c['nachricht_text'])) $sum .= '<div style="padding-top:12px"><p style="margin:0 0 6px;font-size:13px;color:#4E5C5F">Ihre Nachricht</p>' . mx_quote(mb_substr((string) $c['nachricht_text'], 0, 400)) . '</div>';
  if ($sum !== '') $in .= mx_section('Ihre Angaben im Überblick', $sum);
  $in .= mx_section('Wie es weitergeht', mx_steps($steps));
  $in .= '<tr><td style="padding:8px 26px 24px"><div style="background:#E0E6E9;border:1px solid #E0E6E9;border-radius:12px;padding:18px 20px"><p style="margin:0 0 6px;font-size:16px;font-weight:bold;color:#0C2128">' . ($isJob ? 'Fragen?' : 'Eilig?') . '</p>'
       . '<p style="margin:0 0 12px;font-size:14px;line-height:1.5">Rufen Sie uns an oder antworten Sie einfach auf diese E-Mail.<br><span style="color:#4E5C5F;font-size:13px">Mo bis Do 09:00 bis 17:00 Uhr, Fr 09:00 bis 15:00 Uhr</span></p>'
       . mx_btn('tel:+4917620370429', 'Anrufen: 0176 20370429') . mx_btn('mailto:info@markentrix.de', 'Antworten', false) . '</div></td></tr>';
  $foot = 'Diese Nachricht wurde automatisch versendet, weil Sie das ' . ($isJob ? 'Bewerbungsformular' : 'Formular') . ' auf markentrix.de ausgefüllt haben. Ihre Angaben verwenden wir ausschließlich '
        . ($isJob ? 'für das Bewerbungsverfahren und löschen sie spätestens sechs Monate nach Abschluss. ' : 'zur Bearbeitung Ihrer Anfrage. ')
        . '<a href="https://markentrix.de/datenschutz" style="color:#045268">Hinweise zum Datenschutz</a><br><br>Markentrix · Christian Wien · Celle<br><a href="https://markentrix.de" style="color:#045268">markentrix.de</a> · <a href="mailto:info@markentrix.de" style="color:#045268">info@markentrix.de</a> · <a href="https://markentrix.de/impressum" style="color:#045268">Impressum</a>';
  return [$text, mx_shell($isJob ? 'Bewerbung' : 'Bestätigung', $in, $foot, $isJob ? 'Ihre Bewerbung bei Markentrix ist eingegangen.' : 'Ihre Anfrage bei Markentrix ist eingegangen.')];
}

/** Checkliste als PDF per E-Mail (einmalige Zustellung, keine Werbung, keine Liste). */
function checklist_mail(array $c, string $name): array {
  $seo = (($c['checkliste'] ?? '') === 'seo');
  $title = $seo ? 'SEO-Checkliste' : 'Website-Checkliste';
  $points = $seo ? '15 Punkte' : '12 Punkte';
  $url = 'https://markentrix.de/downloads/Markentrix-' . ($seo ? 'SEO' : 'Website') . '-Checkliste.pdf';
  $first = preg_replace('/[\x00-\x1F\x7F]/', '', mb_substr($name, 0, 80));
  $text = 'Guten Tag ' . $first . ",\n\nwie gewünscht: hier ist Ihre " . $title . ' (' . $points . ") als PDF.\n\n" . $url . "\n\n"
    . "Sie können die Liste ausdrucken oder am Bildschirm abhaken. Fragen dazu? Antworten Sie einfach auf diese E-Mail.\n\n"
    . "Diese Nachricht ist einmalig. Wir tragen Ihre Adresse in keine Verteilerliste ein und senden Ihnen keine Werbung. Hinweise zum Datenschutz: https://markentrix.de/datenschutz\n\n"
    . "Markentrix · Christian Wien · Celle\nhttps://markentrix.de · info@markentrix.de\nImpressum: https://markentrix.de/impressum\n";
  $in = mx_title('Ihre Checkliste', 'Hier ist Ihre ' . $title . '.', 'Wie gewünscht: ' . $points . ' zum Abhaken, als PDF zum Ausdrucken oder am Bildschirm.');
  $in .= '<tr><td style="padding:18px 26px 6px">' . mx_btn($url, 'PDF herunterladen') . '</td></tr>';
  $in .= '<tr><td style="padding:6px 26px 24px;font-size:14px;line-height:1.6;color:#4E5C5F">Fragen dazu? Antworten Sie einfach auf diese E-Mail, wir antworten persönlich.</td></tr>';
  $foot = 'Diese Nachricht ist einmalig. Wir tragen Ihre Adresse in keine Verteilerliste ein und senden Ihnen keine Werbung. '
        . '<a href="https://markentrix.de/datenschutz" style="color:#045268">Hinweise zum Datenschutz</a><br><br>Markentrix · Christian Wien · Celle<br>'
        . '<a href="https://markentrix.de" style="color:#045268">markentrix.de</a> · <a href="mailto:info@markentrix.de" style="color:#045268">info@markentrix.de</a> · <a href="https://markentrix.de/impressum" style="color:#045268">Impressum</a>';
  return [$text, mx_shell('Checkliste', $in, $foot, 'Ihre ' . $title . ' als PDF'), 'Ihre ' . $title . ' als PDF'];
}

/**
 * Baut die Kurzbericht-Mail (Text und HTML) aus dem Ergebnis des Website-Checks.
 * Inhalt: Gesamtwert, Bereichswerte, Zahl der offenen Punkte (davon mit hohem Gewicht), was bereits in Ordnung ist
 * und die drei wichtigsten offenen Punkte mit Empfehlung ('top'). Alle weiteren Einzelbefunde besprechen wir im Erstgespräch;
 * sie stehen vollständig nur in der internen Mail an Markentrix.
 */
function report_mail(array $r, string $name): array {
  $h = fn(string $x): string => htmlspecialchars($x, ENT_QUOTES, 'UTF-8');
  $gradeTxt = ['stark' => 'Starke Grundlagen, wenige Lücken.', 'gut' => 'Solide, aber mit spürbaren Lücken.', 'mittel' => 'Mittelmaß: hier bleiben Anfragen liegen.', 'schwach' => 'Erheblicher Rückstand bei Auffindbarkeit und Vertrauen.'][$r['grade']] ?? '';
  $link = 'https://markentrix.de/kontakt?utm_source=website-check&utm_medium=email&utm_campaign=kurzbericht';
  $hello = trim('Guten Tag ' . preg_replace('/[\x00-\x1F\x7F]/', '', mb_substr($name, 0, 80))) . ',';
  // Je Bereich: Zähler und was in Ordnung ist (keine Titel offener Punkte)
  $cats = [];
  foreach ($r['categories'] as $c) {
    $open = array_filter($c['items'], fn($i) => in_array($i['status'], ['warn', 'bad'], true));
    $good = array_values(array_filter($c['items'], fn($i) => $i['status'] === 'ok'));
    $cats[] = ['title' => (string) $c['title'], 'score' => (int) $c['score'], 'open' => count($open),
               'high' => count(array_filter($open, fn($i) => $i['impact'] === 'high')), 'good' => array_map(fn($i) => (string) $i['title'], array_slice($good, 0, 4))];
  }
  $openTxt = fn(array $c): string => $c['open'] === 0 ? 'keine offenen Punkte' : $c['open'] . ($c['open'] === 1 ? ' offener Punkt' : ' offene Punkte') . ($c['high'] > 0 ? ', davon ' . $c['high'] . ' mit hohem Gewicht' : '');
  // KI-Potenzial (nur wenn im Ergebnis vorhanden)
  $kiT = ''; $kiH = '';
  if (!empty($r['ki']['chancen'])) {
    $k = $r['ki'];
    $kiT = "\nKI-Potenzial" . (!empty($k['branche']) ? ' (erkannte Branche: ' . $k['branche'] . ')' : '') . "\n  Automatisierungs-Reife: " . (int) $k['reife'] . " von 100. " . $k['reife_text'] . "\n";
    $kiH = '<tr><td style="padding:14px 28px 0"><p style="margin:0 0 6px;font-size:14px;font-weight:bold;color:#0C2128;border-top:1px solid #E1F0F6;padding-top:14px">KI-Potenzial' . (!empty($k['branche']) ? ' · ' . $h($k['branche']) : '') . '</p>'
         . '<p style="margin:0 0 10px;font-size:13px;line-height:1.5">Automatisierungs-Reife: <b>' . (int) $k['reife'] . ' von 100</b>. ' . $h($k['reife_text']) . '</p>';
    foreach ($k['chancen'] as $ch) {
      $kiT .= "  - " . $ch['titel'] . "\n    " . $ch['text'] . "\n    " . ($ch['gl'] ?? 'Das sehen wir bei Ihnen') . ": " . $ch['grund'] . "\n    Wirkung: " . $ch['wirkung'] . " (" . $ch['paket'] . ")\n";
      $kiH .= '<div style="border:1px solid #E1F0F6;border-radius:10px;padding:12px 14px;margin-bottom:8px"><p style="margin:0 0 4px;font-size:14px;font-weight:bold;color:#0C2128">' . $h($ch['titel']) . '</p>'
           . '<p style="margin:0 0 6px;font-size:13px;line-height:1.5">' . $h($ch['text']) . '</p>'
           . '<p style="margin:0 0 4px;font-size:12px;line-height:1.5;color:#4E5C5F"><b>' . $h($ch['gl'] ?? 'Das sehen wir bei Ihnen') . ':</b> ' . $h($ch['grund']) . '</p>'
           . '<p style="margin:0;font-size:12px;line-height:1.5;color:#4E5C5F"><b>Wirkung:</b> ' . $h($ch['wirkung']) . ' · ' . $h($ch['paket']) . '</p></div>';
    }
    $kiT .= '  ' . $k['hinweis'] . "\n";
    $kiH .= '<p style="margin:0 0 4px;font-size:12px;line-height:1.5;color:#4E5C5F">' . $h($k['hinweis']) . '</p></td></tr>';
  }
  // Text
  $t = $hello . "\n\nhier ist die Kurzfassung Ihres Website-Checks für " . $r['host'] . " vom " . $r['date'] . ".\n\n"
     . 'Gesamtwertung: ' . $r['score'] . " von 100\n" . $gradeTxt . "\n" . ($r['cap'] ? 'Gedeckelt wegen: ' . $r['cap'] . "\n" : '')
     . $r['checks'] . ' Merkmale geprüft: ' . $r['counts']['ok'] . ' in Ordnung, ' . $r['counts']['warn'] . ' auffällig, ' . $r['counts']['bad'] . " mangelhaft.\n\nBereichswerte\n";
  foreach ($cats as $c) $t .= '  ' . str_pad((string) $c['score'], 3, ' ', STR_PAD_LEFT) . ' von 100  ' . $c['title'] . ' (' . $openTxt($c) . ")\n";
  $t .= "\nWas bei Ihnen schon gut läuft\n";
  $anyGood = false;
  foreach ($cats as $c) if ($c['good']) { $anyGood = true; $t .= '  ' . $c['title'] . ': ' . implode('; ', $c['good']) . "\n"; }
  if (!$anyGood) $t .= "  Hier gibt es noch wenig, auf dem sich gut aufbauen lässt. Das ist ein klarer Ansatzpunkt.\n";
  $topT = ''; $topH = '';
  $stTxt = ['bad' => 'mangelhaft', 'warn' => 'auffällig'];
  if (!empty($r['top'])) {
    $topT = "\nDie wichtigsten Punkte zuerst\n"; $topH = '<tr><td style="padding:10px 28px 0"><p style="margin:0 0 8px;font-size:14px;font-weight:bold;color:#0C2128;border-top:1px solid #E1F0F6;padding-top:14px">Die wichtigsten Punkte zuerst</p>';
    foreach ($r['top'] as $n => $tp) {
      $fx = (string) ($tp['fix'] ?? '');
      $topT .= '  ' . ($n + 1) . '. ' . $tp['title'] . ' (' . ($stTxt[$tp['status']] ?? '') . ', ' . $tp['bereich'] . ")\n     " . $tp['detail'] . ($fx !== '' ? "\n     Das hilft: " . $fx : '') . "\n";
      $topH .= '<div style="border:1px solid #E1F0F6;border-radius:10px;padding:12px 14px;margin-bottom:8px"><p style="margin:0 0 4px;font-size:14px;font-weight:bold;color:#0C2128">' . ($n + 1) . '. ' . $h((string) $tp['title']) . '</p>'
            . '<p style="margin:0 0 4px;font-size:12px;color:#4E5C5F">' . $h(($stTxt[$tp['status']] ?? '') . ' · ' . $tp['bereich']) . '</p>'
            . '<p style="margin:0 0 6px;font-size:13px;line-height:1.5">' . $h((string) $tp['detail']) . '</p>'
            . ($fx !== '' ? '<p style="margin:0;font-size:13px;line-height:1.5"><b>Das hilft:</b> ' . $h($fx) . '</p>' : '') . '</div>';
    }
    $topH .= '</td></tr>';
  }
  $t .= $topT . $kiT;
  $t .= "\nWie es weitergeht: Welche Punkte zuerst angegangen werden sollten, was sie für Ihren Betrieb bringen und wie sie umgesetzt werden, besprechen wir im kostenlosen Erstgespräch (rund 30 Minuten, unverbindlich). Die weiteren Befunde gehen wir dort gemeinsam mit Ihnen durch.\n"
      . "Gespräch vereinbaren: " . $link . "\nOder antworten Sie auf diese E-Mail, oder rufen Sie an: 0176 20370429, Mo bis Do 09:00 bis 17:00 Uhr, Fr 09:00 bis 15:00 Uhr.\n\n"
      . "So lesen Sie die Kurzfassung: Die Punktzahl ist ein Orientierungswert, keine Messung von Rankings. Nicht geprüft werden Rankings, die tatsächliche Ladezeit auf dem Smartphone, Texte, Backlinks, Google-Bewertungen und die rechtliche Vollständigkeit von Impressum und Datenschutzerklärung.\n\n"
      . "Sie erhalten diese Nachricht einmalig, weil Sie die Kurzfassung auf markentrix.de angefordert haben. Weitere Werbe-E-Mails senden wir nur mit Ihrer ausdrücklichen Einwilligung. Hinweise zum Datenschutz: https://markentrix.de/datenschutz\n\n"
      . "Markentrix · Christian Wien · Celle\nhttps://markentrix.de · info@markentrix.de\nImpressum: https://markentrix.de/impressum\n";
  // HTML (Tabellenlayout, Stile inline, wie in E-Mails üblich)
  $col = fn(int $sc): string => $sc >= 80 ? '#045268' : ($sc >= 55 ? '#964F08' : '#B3261E');
  $m = '<!doctype html><html lang="de"><body style="margin:0;background:#F4F6F7;font-family:Arial,Helvetica,sans-serif;color:#0C2128"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">'
     . '<table role="presentation" width="640" cellpadding="0" cellspacing="0" style="max-width:640px;width:100%;background:#FFFFFF;border-radius:14px;overflow:hidden">'
     . '<tr><td style="background:#0C2128;padding:22px 28px;color:#FFFFFF;font-size:15px;letter-spacing:.3em;font-weight:bold">MARKENTRIX</td></tr>'
     . '<tr><td style="padding:28px 28px 8px"><p style="margin:0 0 6px;font-size:13px;color:#045268;letter-spacing:.08em;text-transform:uppercase;font-weight:bold">Website-Check · Kurzfassung · ' . $h($r['date']) . '</p>'
     . '<h1 style="margin:0 0 6px;font-size:24px;line-height:1.25;color:#0C2128">' . $h($r['host']) . '</h1><p style="margin:0 0 14px;font-size:15px">' . $h($hello) . ' hier ist die Kurzfassung Ihres Checks.</p>'
     . '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;background:#F4F6F7;border:1px solid #E1F0F6;border-radius:12px"><tr><td style="padding:18px 20px;width:110px"><div style="font-size:44px;line-height:1;font-weight:bold;color:' . $col((int) $r['score']) . '">' . (int) $r['score'] . '</div><div style="font-size:12px;color:#4E5C5F">von 100</div></td>'
     . '<td style="padding:18px 20px 18px 0"><div style="font-size:17px;font-weight:bold;color:#0C2128">' . $h($gradeTxt) . '</div><div style="font-size:13px;margin-top:6px">' . (int) $r['checks'] . ' Merkmale geprüft: ' . (int) $r['counts']['ok'] . ' in Ordnung, ' . (int) $r['counts']['warn'] . ' auffällig, ' . (int) $r['counts']['bad'] . ' mangelhaft.</div>'
     . ($r['cap'] ? '<div style="font-size:13px;margin-top:6px;color:#B3261E;font-weight:bold">Gedeckelt wegen: ' . $h($r['cap']) . '</div>' : '') . '</td></tr></table></td></tr>'
     . '<tr><td style="padding:14px 28px 4px"><p style="margin:0 0 8px;font-size:14px;font-weight:bold;color:#0C2128">Bereichswerte</p>';
  foreach ($cats as $c) {
    $m .= '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;margin-bottom:10px"><tr><td style="font-size:13px;padding-bottom:3px">' . $h($c['title']) . '<span style="color:#4E5C5F"> · ' . $h($openTxt($c)) . '</span></td><td align="right" style="font-size:13px;font-weight:bold;color:#0C2128;white-space:nowrap">' . $c['score'] . ' / 100</td></tr>'
        . '<tr><td colspan="2" style="background:#E1F0F6;border-radius:6px;height:8px;line-height:8px;font-size:0"><div style="width:' . max(2, $c['score']) . '%;background:' . $col($c['score']) . ';height:8px;border-radius:6px"></div></td></tr></table>';
  }
  $m .= '</td></tr><tr><td style="padding:10px 28px 0"><p style="margin:0 0 8px;font-size:14px;font-weight:bold;color:#0C2128;border-top:1px solid #E1F0F6;padding-top:14px">Was bei Ihnen schon gut läuft</p>';
  foreach ($cats as $c) if ($c['good']) $m .= '<p style="margin:0 0 6px;font-size:13px;line-height:1.5"><b>' . $h($c['title']) . ':</b> ' . $h(implode('; ', $c['good'])) . '</p>';
  if (!$anyGood) $m .= '<p style="margin:0;font-size:13px;line-height:1.5">Hier gibt es noch wenig, auf dem sich gut aufbauen lässt. Das ist ein klarer Ansatzpunkt.</p>';
  $m .= '</td></tr>' . $topH . $kiH
      . '<tr><td style="padding:16px 28px 28px"><div style="background:#E0E6E9;border:1px solid #E0E6E9;border-radius:12px;padding:20px"><p style="margin:0 0 8px;font-size:17px;font-weight:bold;color:#0C2128">Welche Punkte zuerst, und was bringen sie?</p>'
      . '<p style="margin:0 0 14px;font-size:14px;line-height:1.5">Die weiteren Befunde, ihre Reihenfolge und die Umsetzung besprechen wir im kostenlosen Erstgespräch, rund 30 Minuten, unverbindlich.</p>'
      . '<a href="' . $h($link) . '" style="display:inline-block;background:#C67432;color:#0C2128;font-weight:bold;font-size:15px;text-decoration:none;padding:12px 22px;border-radius:10px">Gespräch vereinbaren</a>'
      . '<p style="margin:14px 0 0;font-size:13px">Oder rufen Sie an: <b>0176 20370429</b> (Mo bis Do 09:00 bis 17:00 Uhr, Fr 09:00 bis 15:00 Uhr) oder antworten Sie auf diese E-Mail.</p></div></td></tr>'
      . '<tr><td style="padding:0 28px 16px"><p style="margin:0;font-size:12px;line-height:1.5;color:#4E5C5F">So lesen Sie die Kurzfassung: Die Punktzahl ist ein Orientierungswert, keine Messung von Rankings. Nicht geprüft werden Rankings, die tatsächliche Ladezeit auf dem Smartphone, Texte, Backlinks, Google-Bewertungen und die rechtliche Vollständigkeit von Impressum und Datenschutzerklärung.</p></td></tr>'
      . '<tr><td style="background:#F4F6F7;padding:16px 28px;font-size:12px;line-height:1.5;color:#4E5C5F">Sie erhalten diese Nachricht einmalig, weil Sie die Kurzfassung auf markentrix.de angefordert haben. Weitere Werbe-E-Mails senden wir nur mit Ihrer ausdrücklichen Einwilligung. <a href="https://markentrix.de/datenschutz" style="color:#045268">Datenschutz</a> · <a href="https://markentrix.de/impressum" style="color:#045268">Impressum</a><br>Markentrix · Christian Wien · Celle · info@markentrix.de</td></tr>'
      . '</table></td></tr></table></body></html>';
  return [$t, $m];
}

// Bericht des Website-Checks an den Absender (statt der allgemeinen Bestätigung)
$reported = false;
if ($sent && $report && $email !== '') {
  $rrate = sys_get_temp_dir() . '/mx-rep-' . hash('sha256', strtolower($email)) . '.json';
  $rhits = is_file($rrate) ? (json_decode((string) file_get_contents($rrate), true) ?: []) : [];
  $rhits = array_values(array_filter($rhits, fn($t) => $now - (int) $t < 86400));
  if (count($rhits) < 3) {
    [$rText, $rHtml] = report_mail($report, $name);
    $b = 'mx' . bin2hex(random_bytes(8));
    $rBody = "--$b\nContent-Type: text/plain; charset=UTF-8\nContent-Transfer-Encoding: base64\n\n" . rtrim(chunk_split(base64_encode($rText), 76, "\n")) . "\n"
           . "--$b\nContent-Type: text/html; charset=UTF-8\nContent-Transfer-Encoding: base64\n\n" . rtrim(chunk_split(base64_encode($rHtml), 76, "\n")) . "\n" . "--$b--\n";
    $rHeaders = [
      'From: ' . $fromName . ' <' . $CONFIG['from'] . '>', 'Reply-To: ' . $CONFIG['to'], 'MIME-Version: 1.0',
      'Content-Type: multipart/alternative; boundary="' . $b . '"', 'X-Mailer: markentrix-website',
    ];
    $reported = deliver($CONFIG, $email, '=?UTF-8?B?' . base64_encode('Ihr Website-Check für ' . $report['host'] . ': Kurzfassung') . '?=', $rBody, $rHeaders);
    if ($reported) { $rhits[] = $now; @file_put_contents($rrate, json_encode($rhits)); @unlink($reportFile); }
  }
}

// Checkliste als PDF: einmalige Zustellung an die angegebene Adresse (höchstens drei je Adresse und Tag)
$confirmed = false;
if ($sent && $quelle === 'Checkliste-PDF' && $email !== '') {
  $lrate = sys_get_temp_dir() . '/mx-list-' . hash('sha256', strtolower($email)) . '.json';
  $lhits = is_file($lrate) ? (json_decode((string) file_get_contents($lrate), true) ?: []) : [];
  $lhits = array_values(array_filter($lhits, fn($t) => $now - (int) $t < 86400));
  if (count($lhits) < 3) {
    [$lText, $lHtml, $lSubject] = checklist_mail($clean, $name);
    [$lBody, $lType] = mx_multipart($lText, $lHtml);
    $lHeaders = ['From: ' . $fromName . ' <' . $CONFIG['from'] . '>', 'Reply-To: ' . $CONFIG['to'], 'MIME-Version: 1.0', $lType, 'Auto-Submitted: auto-generated', 'X-Mailer: markentrix-website'];
    $confirmed = deliver($CONFIG, $email, '=?UTF-8?B?' . base64_encode($lSubject) . '?=', $lBody, $lHeaders);
    if ($confirmed) { $lhits[] = $now; @file_put_contents($lrate, json_encode($lhits)); }
  }
}

// Bestätigung an den Absender: kurze, sachliche Eingangsbestätigung ohne Werbung.
if ($sent && $CONFIG['confirm'] && !$report && $email !== '' && $quelle !== 'Checkliste-PDF') {
  $crate = sys_get_temp_dir() . '/mx-conf-' . hash('sha256', strtolower($email)) . '.json';
  $chits = is_file($crate) ? (json_decode((string) file_get_contents($crate), true) ?: []) : [];
  $chits = array_values(array_filter($chits, fn($t) => $now - (int) $t < 86400));
  if (count($chits) < $CONFIG['confirm_max']) {
    $labels = ['landingpage' => 'Landingpage', 'website' => 'Unternehmenswebsite', 'relaunch' => 'Relaunch einer bestehenden Website', 'funnel' => 'Website mit Anfragestrecke', 'unklar' => 'Noch offen, Beratung gewünscht'];
    $about = [];
    if (!empty($clean['bedarf']) && isset($labels[$clean['bedarf']])) $about[] = 'Anliegen: ' . $labels[$clean['bedarf']];
    if (!empty($clean['thema'])) $about[] = 'Thema: ' . mb_substr($clean['thema'], 0, 120);
    if (!empty($clean['wunschtermin'])) $about[] = 'Wunschtermin: ' . mb_substr($clean['wunschtermin'], 0, 120);
    if (!empty($clean['nachricht_text'])) $about[] = 'Ihre Nachricht: ' . mb_substr($clean['nachricht_text'], 0, 400);
    $hello = trim('Guten Tag ' . preg_replace('/[\x00-\x1F\x7F]/', '', mb_substr($name, 0, 80))) . ',';
    $cbody = $hello . "\n\n"
      . "vielen Dank für Ihre Anfrage bei Markentrix. Sie ist bei uns eingegangen, wir melden uns werktags innerhalb von 24 Stunden persönlich bei Ihnen.\n\n"
      . ($about ? "Ihre Angaben im Überblick:\n" . implode("\n", $about) . "\n\n" : '')
      . "Wie es weitergeht:\n"
      . "1. Wir lesen Ihre Anfrage und melden uns werktags innerhalb von 24 Stunden.\n"
      . "2. Im Erstgespräch, rund 30 Minuten, klären wir Ausgangslage und Ziel.\n"
      . "3. Sie erhalten ein Angebot mit Festpreis und klarem Umfang und entscheiden in Ruhe.\n\n"
      . "Eilig? Rufen Sie uns an: 0176 20370429, Mo bis Do 09:00 bis 17:00 Uhr, Fr 09:00 bis 15:00 Uhr. Oder antworten Sie einfach auf diese E-Mail.\n\n"
      . "Diese Nachricht wurde automatisch versendet, weil Sie das Formular auf markentrix.de ausgefüllt haben. Ihre Angaben verwenden wir ausschließlich zur Bearbeitung Ihrer Anfrage. Hinweise zum Datenschutz: https://markentrix.de/datenschutz\n\n"
      . "Markentrix · Christian Wien · Celle\nhttps://markentrix.de · info@markentrix.de\nImpressum: https://markentrix.de/impressum\n";
    $csubject = 'Ihre Anfrage bei Markentrix ist eingegangen';
    if ($quelle === 'Bewerbung') {
      $csubject = 'Ihre Bewerbung bei Markentrix ist eingegangen';
      $rolle = !empty($clean['rolle']) ? mb_substr($clean['rolle'], 0, 80) : '';
      $cbody = $hello . "\n\n"
        . "vielen Dank für Ihre Bewerbung bei Markentrix" . ($rolle !== '' ? " (" . $rolle . ")" : '') . ". Sie ist bei uns eingegangen, wir melden uns zeitnah per E-Mail oder Telefon bei Ihnen.\n\n"
        . "Wie es weitergeht:\n"
        . "1. Wir lesen Ihre Angaben und sehen uns Ihr Profil oder Portfolio an.\n"
        . "2. Wir vereinbaren ein kurzes Kennenlernen.\n"
        . "3. Wir besprechen offen die Zusammenarbeit, bei Vertriebspartnern auch die Provision, und entscheiden gemeinsam.\n\n"
        . "Fragen? Antworten Sie einfach auf diese E-Mail oder rufen Sie an: 0176 20370429, Mo bis Do 09:00 bis 17:00 Uhr, Fr 09:00 bis 15:00 Uhr.\n\n"
        . "Diese Nachricht wurde automatisch versendet, weil Sie das Bewerbungsformular auf markentrix.de ausgefüllt haben. Ihre Angaben verwenden wir ausschließlich für das Bewerbungsverfahren und löschen sie spätestens sechs Monate nach dessen Abschluss, sofern Sie nicht in eine längere Speicherung eingewilligt haben. Hinweise zum Datenschutz: https://markentrix.de/datenschutz#bewerbung\n\n"
        . "Markentrix · Christian Wien · Celle\nhttps://markentrix.de · info@markentrix.de\nImpressum: https://markentrix.de/impressum\n";
    }
    [$cText, $cHtml] = confirm_mail($clean, $name, $quelle, $cbody);
    [$cMulti, $cType] = mx_multipart($cText, $cHtml);
    $cheaders = [
      'From: ' . $fromName . ' <' . $CONFIG['from'] . '>',
      'Reply-To: ' . $CONFIG['to'],
      'MIME-Version: 1.0',
      $cType,
      'Auto-Submitted: auto-replied',
      'X-Auto-Response-Suppress: All',
      'X-Mailer: markentrix-website',
    ];
    $confirmed = deliver($CONFIG, $email, '=?UTF-8?B?' . base64_encode($csubject) . '?=', $cMulti, $cheaders);
    if ($confirmed) { $chits[] = $now; @file_put_contents($crate, json_encode($chits)); }
  }
}

// Portal-CRM: Berichtsanfrage des Website-Checks als Lead anlegen (Fehler dort blockieren den Nutzer nicht, das Ergebnis steht im Protokoll)
$portalResult = '';
if ($sent && $isCheck) {
  require_once __DIR__ . '/mx-portal.php';
  try { $portalResult = mx_portal_lead($CONFIG, $clean, $report, $name, $email); }
  catch (Throwable $e) { $portalResult = 'fehler ' . get_class($e); }
}

// Optional: Weiterleitung an Webhook (Fehler dort blockieren den Nutzer nicht)
if ($CONFIG['webhook'] !== '' && function_exists('curl_init')) {
  $ch = curl_init($CONFIG['webhook']);
  curl_setopt_array($ch, [
    CURLOPT_POST => true,
    CURLOPT_HTTPHEADER => ['Content-Type: application/json'],
    CURLOPT_POSTFIELDS => json_encode($clean, JSON_UNESCAPED_UNICODE),
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_TIMEOUT => 5,
  ]);
  @curl_exec($ch);
  curl_close($ch);
}

// Optional: Protokoll (eine JSON-Zeile je Anfrage, außerhalb des Webroots)
if ($CONFIG['log_file'] !== '') {
  @file_put_contents($CONFIG['log_file'], json_encode(['t' => gmdate('c'), 'sent' => $sent, 'bestaetigt' => $confirmed, 'bericht' => $reported] + ($portalResult !== '' ? ['portal' => $portalResult] : []) + array_diff_key($clean, ['bericht_token' => 1]), JSON_UNESCAPED_UNICODE) . "\n", FILE_APPEND | LOCK_EX);
}

if (!$sent) {
  respond(500, ['ok' => false, 'error' => 'mail']);
}
respond(200, ['ok' => true]);
