<?php
/**
 * Markentrix · Website-Check (Endpunkt für /website-check).
 *
 * Eingang:  POST /api/check.php  mit JSON {"url":"https://beispiel.de"}
 * Ausgang:  JSON mit Gesamtwertung, KI-Potenzial (Branche, Reife, Chancen, siehe ki-potenzial.php), Bereichswerten und Kurzbefund je Bereich (Anzahl offener Punkte, davon mit hohem Gewicht,
 *           sowie die Titel dessen, was bereits in Ordnung ist) und die drei wichtigsten offenen Punkte mit Beschreibung und Empfehlung ('top').
 *           Alle weiteren Befunde zu offenen Punkten verlassen den Server nicht: Sie liegen nur im internen Bericht (temporärer Speicher) und gehen an Markentrix.
 *
 * Was passiert: Die angegebene öffentliche Adresse wird abgerufen (Startseite, robots.txt, Sitemap, llms.txt,
 * eine nicht existierende Adresse zur Prüfung der Fehlerseite, bis zu drei interne Seiten als Stichprobe)
 * und nach überprüfbaren Merkmalen aus den Bereichen SEO, lokale Sichtbarkeit, GEO (Auffindbarkeit in KI-Antworten),
 * Technik und Tempo, Zugänglichkeit sowie Vertrauen und Anfrage ausgewertet. Adresse und Ergebnis werden nicht protokolliert,
 * gehen aber als interne Benachrichtigung per E-Mail an Markentrix (ohne Name, ohne IP-Adresse; abschaltbar mit MX_CHECK_NOTIFY=0,
 * Empfänger MX_MAIL_TO, SMTP wie in anfrage.php). Das Ergebnis liegt höchstens zwei Stunden im temporären Ordner (Zufalls-Token, ohne Personenbezug), damit es auf Wunsch
 * per E-Mail zugesandt werden kann (siehe anfrage.php); außerdem Dateien für die Begrenzung (Hash der IP, Platzhalter).
 *
 * Schutz gegen Missbrauch: nur http/https auf Port 80/443, nur öffentliche IP-Adressen (auch nach Weiterleitungen, die
 * aufgelöste Adresse wird fest verwendet), höchstens 5 Weiterleitungen, je Abruf Zeit- und Größenbegrenzung, insgesamt
 * höchstens 24 Sekunden, 8 Prüfungen je IP in 10 Minuten, höchstens 2 gleichzeitige Prüfungen auf dem Server.
 * Nur für Tests: MX_CHECK_ALLOW_PRIVATE=1 erlaubt lokale Adressen und Ports.
 */
declare(strict_types=1);

header('Content-Type: application/json; charset=utf-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');

const MAX_BYTES = 1500000;
const MAX_HOPS = 5;
const RATE_LIMIT = 8;
const RATE_WINDOW = 600;
const DEADLINE = 24.0;
$ALLOW_PRIVATE = getenv('MX_CHECK_ALLOW_PRIVATE') === '1';
$T0 = microtime(true);

function respond(int $status, array $body): void {
  http_response_code($status);
  echo json_encode($body, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
  exit;
}
function time_left(): float { global $T0; return DEADLINE - (microtime(true) - $T0); }

set_exception_handler(function (Throwable $e) { respond(500, ['ok' => false, 'error' => 'server']); });
@set_time_limit(40);

if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') respond(405, ['ok' => false, 'error' => 'method']);
if (!function_exists('curl_init') || !class_exists('DOMDocument')) respond(500, ['ok' => false, 'error' => 'server']);

// Herkunft: nur Aufrufe von der eigenen Seite (soweit der Browser einen Origin-Header sendet)
$origin = $_SERVER['HTTP_ORIGIN'] ?? '';
if ($origin !== '' && !$ALLOW_PRIVATE) {
  $oh = parse_url($origin, PHP_URL_HOST) ?: '';
  $sh = preg_replace('/:\d+$/', '', (string) ($_SERVER['HTTP_HOST'] ?? ''));
  if (strcasecmp((string) $oh, (string) $sh) !== 0) respond(403, ['ok' => false, 'error' => 'origin']);
}

$data = json_decode((string) file_get_contents('php://input'), true);
$input = is_array($data) ? trim((string) ($data['url'] ?? '')) : '';
if ($input === '' || strlen($input) > 300) respond(422, ['ok' => false, 'error' => 'url']);
if (!preg_match('#^https?://#i', $input)) $input = 'https://' . $input;

// Ratenbegrenzung je IP
$ip = $_SERVER['HTTP_X_FORWARDED_FOR'] ?? $_SERVER['REMOTE_ADDR'] ?? '0.0.0.0';
$ip = trim(explode(',', (string) $ip)[0]);
$rateFile = sys_get_temp_dir() . '/mx-check-' . hash('sha256', $ip) . '.json';
$hits = is_file($rateFile) ? (json_decode((string) file_get_contents($rateFile), true) ?: []) : [];
$now = time();
$hits = array_values(array_filter($hits, fn($t) => $now - (int) $t < RATE_WINDOW));
if (count($hits) >= RATE_LIMIT) respond(429, ['ok' => false, 'error' => 'rate']);
$hits[] = $now;
@file_put_contents($rateFile, json_encode($hits));

// Gleichzeitigkeit: höchstens zwei Prüfungen parallel, damit Formular und Website nicht blockiert werden
$slot = null;
foreach ([0, 1] as $n) {
  $fh = @fopen(sys_get_temp_dir() . '/mx-check-slot-' . $n, 'c');
  if ($fh && flock($fh, LOCK_EX | LOCK_NB)) { $slot = $fh; break; }
  if ($fh) fclose($fh);
}
if ($slot === null) respond(503, ['ok' => false, 'error' => 'busy']);

/** Prüft, ob eine IP öffentlich erreichbar ist (keine privaten, reservierten oder lokalen Bereiche). */
function is_public_ip(string $ip): bool {
  return filter_var($ip, FILTER_VALIDATE_IP, FILTER_FLAG_NO_PRIV_RANGE | FILTER_FLAG_NO_RES_RANGE) !== false;
}

/** Löst den Host auf und liefert eine öffentliche IP (IPv4 bevorzugt) oder null. */
function resolve_public(string $host): ?string {
  global $ALLOW_PRIVATE;
  if (filter_var($host, FILTER_VALIDATE_IP)) return ($ALLOW_PRIVATE || is_public_ip($host)) ? $host : null;
  if (!preg_match('/^[a-z0-9]([a-z0-9\-\.]{0,251}[a-z0-9])?$/i', $host) || (strpos($host, '.') === false && !$ALLOW_PRIVATE)) return null;
  $ips = [];
  $v4 = @gethostbynamel($host);
  if (is_array($v4)) foreach ($v4 as $a) if (is_string($a)) $ips[] = $a;
  $v6 = @dns_get_record($host, DNS_AAAA);
  if (is_array($v6)) foreach ($v6 as $r) if (!empty($r['ipv6'])) $ips[] = (string) $r['ipv6'];
  if (!$ips) return null;
  foreach ($ips as $a) if (!$ALLOW_PRIVATE && !is_public_ip($a)) return null; // ein einziger nichtöffentlicher Eintrag führt zum Abbruch
  return $ips[0];
}

/**
 * Ruft eine Adresse ab, folgt Weiterleitungen manuell und prüft jeden Schritt.
 * @return array{ok:bool,status:int,body:string,headers:array,final:string,hops:int,ttfb:float,total:float,truncated:bool,error:string,chain:array,http:int,bytes:int}
 */
function safe_fetch(string $url, int $maxBytes = MAX_BYTES, int $timeout = 8): array {
  global $ALLOW_PRIVATE;
  $res = ['ok' => false, 'status' => 0, 'body' => '', 'headers' => [], 'final' => $url, 'hops' => 0, 'ttfb' => 0.0, 'total' => 0.0, 'truncated' => false, 'error' => '', 'chain' => [], 'http' => 0, 'bytes' => 0];
  $timeout = (int) max(2, min($timeout, floor(time_left())));
  if (time_left() < 2) { $res['error'] = 'timeout'; return $res; }
  for ($hop = 0; $hop <= MAX_HOPS; $hop++) {
    $p = parse_url($url);
    if (!$p || empty($p['host']) || !in_array(strtolower($p['scheme'] ?? ''), ['http', 'https'], true)) { $res['error'] = 'url'; return $res; }
    $scheme = strtolower($p['scheme']);
    $port = (int) ($p['port'] ?? ($scheme === 'https' ? 443 : 80));
    if (!$ALLOW_PRIVATE && !in_array($port, [80, 443], true)) { $res['error'] = 'port'; return $res; }
    if (!empty($p['user']) || !empty($p['pass'])) { $res['error'] = 'url'; return $res; }
    $host = $p['host'];
    $ip = resolve_public($host);
    if ($ip === null) { $res['error'] = 'host'; return $res; }
    $body = ''; $truncated = false; $headers = []; $status = 0;
    $ch = curl_init($url);
    curl_setopt_array($ch, [
      CURLOPT_RETURNTRANSFER => false,
      CURLOPT_FOLLOWLOCATION => false,
      CURLOPT_PROTOCOLS => CURLPROTO_HTTP | CURLPROTO_HTTPS,
      CURLOPT_CONNECTTIMEOUT => 4,
      CURLOPT_TIMEOUT => $timeout,
      CURLOPT_ENCODING => '',
      CURLOPT_USERAGENT => 'MarkentrixWebsiteCheck/2.0 (+https://markentrix.de/website-check)',
      CURLOPT_HTTPHEADER => ['Accept: text/html,application/xhtml+xml,text/plain,application/xml;q=0.9,*/*;q=0.5', 'Accept-Language: de-DE,de;q=0.9'],
      CURLOPT_RESOLVE => [$host . ':' . $port . ':' . (strpos($ip, ':') !== false ? '[' . $ip . ']' : $ip)],
      CURLOPT_SSL_VERIFYPEER => true,
      CURLOPT_SSL_VERIFYHOST => 2,
      CURLOPT_HEADERFUNCTION => function ($c, $line) use (&$headers, &$status) {
        $t = trim($line);
        if (stripos($t, 'HTTP/') === 0) { $status = (int) (explode(' ', $t)[1] ?? 0); $headers = []; }
        elseif (strpos($t, ':') !== false) { [$k, $v] = explode(':', $t, 2); $k = strtolower(trim($k)); $headers[$k] = isset($headers[$k]) ? $headers[$k] . ', ' . trim($v) : trim($v); }
        return strlen($line);
      },
      CURLOPT_WRITEFUNCTION => function ($c, $chunk) use (&$body, &$truncated, $maxBytes) {
        $room = $maxBytes - strlen($body);
        if ($room <= 0) { $truncated = true; return 0; }
        if (strlen($chunk) > $room) { $body .= substr($chunk, 0, $room); $truncated = true; return 0; }
        $body .= $chunk; return strlen($chunk);
      },
    ]);
    curl_exec($ch);
    $errno = curl_errno($ch);
    $info = curl_getinfo($ch);
    curl_close($ch);
    if ($errno !== 0 && !($truncated && $errno === 23)) {
      $res['error'] = in_array($errno, [28], true) ? 'timeout' : (in_array($errno, [35, 51, 58, 60, 77], true) ? 'tls' : 'connect');
      $res['final'] = $url; return $res;
    }
    $res['chain'][] = ['url' => $url, 'status' => $status];
    $res['ttfb'] = (float) ($info['starttransfer_time'] ?? 0);
    $res['total'] = (float) ($info['total_time'] ?? 0);
    $res['http'] = (int) ($info['http_version'] ?? 0);
    if (in_array($status, [301, 302, 303, 307, 308], true) && !empty($headers['location'])) {
      $loc = $headers['location'];
      if (preg_match('#^//#', $loc)) $loc = $scheme . ':' . $loc;
      elseif (!preg_match('#^https?://#i', $loc)) {
        $base = $scheme . '://' . $host . (isset($p['port']) ? ':' . $p['port'] : '');
        $loc = $loc[0] === '/' ? $base . $loc : $base . rtrim(dirname($p['path'] ?? '/'), '/') . '/' . $loc;
      }
      $url = $loc; $res['hops'] = $hop + 1; continue;
    }
    $res['ok'] = true; $res['status'] = $status; $res['body'] = $body; $res['headers'] = $headers; $res['final'] = $url; $res['truncated'] = $truncated; $res['bytes'] = strlen($body);
    return $res;
  }
  $res['error'] = 'redirects';
  return $res;
}

// ── Hilfsfunktionen für die Auswertung ───────────────────────────────────────
function len(string $s): int { return function_exists('mb_strlen') ? mb_strlen($s) : strlen($s); }
function cut(string $s, int $n): string { return function_exists('mb_substr') ? mb_substr($s, 0, $n) : substr($s, 0, $n); }
function norm(string $s): string { return trim((string) preg_replace('/\s+/u', ' ', $s)); }
function lc(string $s): string { return function_exists('mb_strtolower') ? mb_strtolower($s) : strtolower($s); }

/** Löst eine (relative) Adresse gegen die Adresse des Dokuments auf (RFC 3986, ohne Fragment). Leer bei mailto:, tel:, Fragmenten usw. */
function resolve_url(string $href, string $base): string {
  $href = trim($href);
  if ($href === '' || $href[0] === '#' || preg_match('#^(mailto:|tel:|javascript:|data:|whatsapp:|sms:|blob:)#i', $href)) return '';
  $href = (string) preg_replace('/#.*$/', '', $href);
  if ($href === '') return '';
  if (preg_match('#^https?://#i', $href)) return $href;
  $b = parse_url($base);
  if (!$b || empty($b['host']) || empty($b['scheme'])) return '';
  $auth = $b['scheme'] . '://' . $b['host'] . (isset($b['port']) ? ':' . $b['port'] : '');
  if (strncmp($href, '//', 2) === 0) return $b['scheme'] . ':' . $href;
  $bp = ($b['path'] ?? '') === '' ? '/' : $b['path'];
  if ($href[0] === '?') return $auth . $bp . $href;
  $qpos = strpos($href, '?');
  $hp = $qpos === false ? $href : substr($href, 0, $qpos);
  $hq = $qpos === false ? '' : substr($href, $qpos);
  $path = $hp[0] === '/' ? $hp : substr($bp, 0, (int) strrpos($bp, '/') + 1) . $hp;
  $out = [];
  foreach (explode('/', $path) as $i => $seg) {
    if ($seg === '..') { if (count($out) > 1) array_pop($out); continue; }
    if ($seg === '.') continue;
    $out[] = $seg;
  }
  $res = implode('/', $out);
  if (preg_match('#(^|/)\.\.?$#', $path)) $res .= '/';
  return $auth . ($res === '' || $res[0] !== '/' ? '/' . $res : $res) . $hq;
}

/** Liest ein HTML-Dokument in eine auswertbare Struktur. */
function parse_page(string $html): array {
  libxml_use_internal_errors(true);
  $doc = new DOMDocument();
  $doc->loadHTML('<?xml encoding="utf-8" ?>' . $html, LIBXML_NOWARNING | LIBXML_NOERROR | LIBXML_COMPACT);
  libxml_clear_errors();
  $xp = new DOMXPath($doc);
  $q = function (string $e) use ($xp): array { $r = $xp->query($e); return $r ? iterator_to_array($r) : []; };
  $first = function (string $e, string $a) use ($q): string { $n = $q($e); return $n ? trim((string) $n[0]->getAttribute($a)) : ''; };
  $t = $q('//title');
  $p = ['doc' => $doc, 'q' => $q];
  $p['title'] = $t ? norm($t[0]->textContent) : '';
  $p['desc'] = $first('//meta[translate(@name,"DESCRIPTION","description")="description"]', 'content');
  $p['h1'] = array_values(array_filter(array_map(fn($n) => norm($n->textContent), $q('//h1')), fn($x) => $x !== ''));
  $p['h2'] = array_values(array_filter(array_map(fn($n) => norm($n->textContent), $q('//h2')), fn($x) => $x !== ''));
  $p['h3'] = count($q('//h3'));
  $p['lang'] = $first('//html', 'lang');
  $p['canonical'] = $first('//link[@rel="canonical"]', 'href');
  $p['robots'] = lc($first('//meta[translate(@name,"ROBTS","robts")="robots"]', 'content'));
  $p['viewport'] = $first('//meta[@name="viewport"]', 'content');
  $b = $doc->getElementsByTagName('body')->item(0);
  $text = '';
  if ($b) {
    $c = $b->cloneNode(true);
    foreach (['script', 'style', 'noscript', 'template'] as $tag) { while (($n = $c->getElementsByTagName($tag)->item(0)) !== null) $n->parentNode->removeChild($n); }
    foreach (['p', 'div', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'section', 'article', 'td', 'th', 'tr', 'br', 'dt', 'dd', 'a', 'button', 'label', 'figcaption', 'blockquote', 'address', 'nav', 'header', 'footer'] as $tag) {
      foreach (iterator_to_array($c->getElementsByTagName($tag)) as $e) { $e->appendChild($doc->createTextNode(' ')); }
    }
    $text = norm($c->textContent);
  }
  $p['text'] = $text;
  $p['words'] = $text === '' ? 0 : count(preg_split('/\s+/u', $text));
  return $p;
}

/** Alle JSON-LD-Knoten (flach) und ungültige Blöcke. */
function ld_nodes(array $p): array {
  $nodes = []; $invalid = 0;
  $walk = function ($n) use (&$walk, &$nodes) {
    if (!is_array($n)) return;
    if (isset($n['@type'])) $nodes[] = $n;
    foreach ($n as $v) if (is_array($v)) $walk($v);
  };
  foreach (($p['q'])('//script[@type="application/ld+json"]') as $s) {
    $j = json_decode(trim($s->textContent), true);
    if ($j === null) { $invalid++; continue; }
    $walk($j);
  }
  return [$nodes, $invalid];
}
function node_types(array $n): array { return array_map('strval', (array) ($n['@type'] ?? [])); }

/** Prüft, ob robots.txt einem Crawler den Zugriff auf die Startseite verbietet. */
function robots_blocks(string $robots, string $agent): bool {
  $groups = []; $cur = [];
  foreach (preg_split('/\R/', $robots) as $line) {
    $line = trim(preg_replace('/#.*$/', '', $line));
    if ($line === '') continue;
    if (stripos($line, 'user-agent:') === 0) {
      $ua = strtolower(trim(substr($line, 11)));
      if (!empty($cur['rules'])) { $groups[] = $cur; $cur = []; }
      $cur['agents'][] = $ua;
    } elseif (preg_match('/^(allow|disallow):\s*(.*)$/i', $line, $m)) {
      $cur['rules'][] = [strtolower($m[1]), trim($m[2])];
    }
  }
  if (!empty($cur['agents'])) $groups[] = $cur;
  $pick = null; $star = null; $agent = strtolower($agent);
  foreach ($groups as $g) {
    if (in_array($agent, $g['agents'] ?? [], true)) $pick = $g;
    if (in_array('*', $g['agents'] ?? [], true)) $star = $g;
  }
  $g = $pick ?? $star;
  if (!$g) return false;
  $dis = false; $allow = false;
  foreach ($g['rules'] ?? [] as [$k, $v]) {
    if ($k === 'disallow' && $v === '/') $dis = true;
    if ($k === 'allow' && ($v === '/' || $v === '')) $allow = $allow || $v === '/';
  }
  return $dis && !$allow;
}

/** Liest das Zertifikat per TLS-Handshake (nur Ablaufdatum und Aussteller). */
function tls_info(string $host, string $ip, int $port): ?array {
  global $ALLOW_PRIVATE;
  if (!$ALLOW_PRIVATE && !is_public_ip($ip)) return null;
  $ctx = stream_context_create(['ssl' => ['capture_peer_cert' => true, 'verify_peer' => false, 'verify_peer_name' => false, 'SNI_enabled' => true, 'peer_name' => $host]]);
  $errno = 0; $err = '';
  $target = (strpos($ip, ':') !== false ? '[' . $ip . ']' : $ip) . ':' . $port;
  $fh = @stream_socket_client('ssl://' . $target, $errno, $err, 4, STREAM_CLIENT_CONNECT, $ctx);
  if (!$fh) return null;
  $params = stream_context_get_params($fh); fclose($fh);
  if (empty($params['options']['ssl']['peer_certificate'])) return null;
  $c = @openssl_x509_parse($params['options']['ssl']['peer_certificate']);
  if (!$c || empty($c['validTo_time_t'])) return null;
  $iss = (string) ($c['issuer']['O'] ?? $c['issuer']['CN'] ?? '');
  return ['days' => (int) floor(($c['validTo_time_t'] - time()) / 86400), 'issuer' => cut($iss, 40)];
}

// ── Abruf der Startseite ────────────────────────────────────────────────────
$main = safe_fetch($input, MAX_BYTES, 9);
if (!$main['ok']) {
  $msg = ['host' => 'Diese Adresse ist nicht öffentlich erreichbar oder nicht gültig.', 'port' => 'Es sind nur Adressen mit den Standardports möglich.', 'url' => 'Bitte geben Sie eine gültige Adresse an, zum Beispiel https://www.ihre-seite.de.',
          'timeout' => 'Die Seite hat nicht rechtzeitig geantwortet.', 'tls' => 'Die sichere Verbindung (HTTPS) konnte nicht aufgebaut werden. Das Zertifikat ist abgelaufen oder passt nicht zur Adresse.',
          'connect' => 'Die Seite ist nicht erreichbar.', 'redirects' => 'Die Seite leitet zu oft weiter.'][$main['error']] ?? 'Die Seite konnte nicht abgerufen werden.';
  respond(200, ['ok' => false, 'error' => $main['error'], 'message' => $msg]);
}

$finalUrl = $main['final'];
$fp = parse_url($finalUrl);
$host = (string) $fp['host'];
$bareHost = preg_replace('/^www\./i', '', $host);
$scheme = (string) ($fp['scheme'] ?? 'https');
$origin = $scheme . '://' . $host . (isset($fp['port']) ? ':' . $fp['port'] : '');
$status = $main['status'];
$html = $main['body'];
$H = $main['headers'];
$ctype = strtolower($H['content-type'] ?? '');
$isHtml = $html !== '' && (strpos($ctype, 'html') !== false || strpos($ctype, 'xml') !== false || $ctype === '');

// ── Sammlung der Befunde ────────────────────────────────────────────────────
$CATS = [
  'seo'   => ['title' => 'SEO: Auffindbarkeit bei Google', 'weight' => 28],
  'local' => ['title' => 'Lokale Sichtbarkeit', 'weight' => 16],
  'geo'   => ['title' => 'GEO: Auffindbarkeit in KI-Antworten', 'weight' => 18],
  'tech'  => ['title' => 'Technik, Tempo und Sicherheit', 'weight' => 14],
  'ux'    => ['title' => 'Smartphone und Zugänglichkeit', 'weight' => 10],
  'trust' => ['title' => 'Vertrauen und Anfrage', 'weight' => 14],
];
$items = []; // je Bereich
$caps = [];  // harte Obergrenzen für die Gesamtwertung
$W = ['high' => 3.0, 'mid' => 2.0, 'low' => 1.0];
function add(string $cat, string $status, string $impact, string $title, string $detail, string $fix = ''): void {
  global $items;
  $items[$cat][] = ['status' => $status, 'impact' => $impact, 'title' => $title, 'detail' => $detail, 'fix' => $fix];
}

if (!$isHtml) {
  respond(200, ['ok' => false, 'error' => 'html', 'message' => 'Die Adresse liefert keine Webseite im HTML-Format. Bitte geben Sie die Adresse der Startseite an.']);
}
$P = parse_page($html);
$q = $P['q'];
// Grundadresse für relative Links: Adresse des Dokuments, oder ein gültiges <base href>
$docBase = $finalUrl;
$baseEl = $q('//base[@href]');
if ($baseEl) { $bt = resolve_url($baseEl[0]->getAttribute('href'), $finalUrl); if ($bt !== '') $docBase = $bt; }
[$ldNodes, $ldInvalid] = ld_nodes($P);
$ldTypes = [];
foreach ($ldNodes as $n) foreach (node_types($n) as $t) $ldTypes[] = $t;
$ldTypes = array_values(array_unique($ldTypes));
$bizTypes = ['LocalBusiness', 'ProfessionalService', 'Store', 'Restaurant', 'Dentist', 'Physician', 'MedicalBusiness', 'Electrician', 'Plumber', 'HVACBusiness', 'RoofingContractor', 'HomeAndConstructionBusiness', 'GeneralContractor', 'AutoRepair', 'BeautySalon', 'HairSalon', 'LegalService', 'AccountingService', 'FinancialService', 'RealEstateAgent', 'Bakery', 'CafeOrCoffeeShop', 'FoodEstablishment', 'Hotel', 'LodgingBusiness', 'HealthAndBeautyBusiness', 'SportsActivityLocation', 'Florist', 'TravelAgency', 'EmploymentAgency', 'Locksmith', 'MovingCompany'];
$biz = null; $org = null;
foreach ($ldNodes as $n) {
  $ts = node_types($n);
  if (!$biz && array_intersect($ts, $bizTypes)) $biz = $n;
  if (!$org && array_intersect($ts, ['Organization', 'Corporation', 'NGO'])) $org = $n;
}
$entity = $biz ?? $org;
$lower = lc($html);

// ===== TECHNIK =====
$https = $scheme === 'https';
if (!$https) $caps[] = [35, 'Die Seite wird ohne HTTPS ausgeliefert.'];
add('tech', $https ? 'ok' : 'bad', 'high', $https ? 'Sichere Verbindung (HTTPS)' : 'Keine sichere Verbindung (HTTPS)',
  $https ? 'Die Seite wird verschlüsselt ausgeliefert.' : 'Browser markieren die Seite als „nicht sicher“, Formulare werden gewarnt, Google bevorzugt HTTPS.',
  $https ? '' : 'Zertifikat beim Hoster aktivieren und alle Adressen dauerhaft (301) auf https umleiten.');
$okStatus = $status >= 200 && $status < 300;
if (!$okStatus) $caps[] = [30, 'Die Startseite antwortet mit Fehler ' . $status . '.'];
add('tech', $okStatus ? 'ok' : 'bad', 'high', $okStatus ? 'Startseite antwortet normal' : 'Startseite antwortet mit Fehler ' . $status, $okStatus ? 'Kein Fehlercode.' : 'Suchmaschinen und Besucher erhalten keine normale Seite.', $okStatus ? '' : 'Ursache beim Hoster oder in der Serverkonfiguration beheben.');
if ($main['hops'] > 0) {
  add('tech', $main['hops'] <= 1 ? 'ok' : 'warn', 'low', 'Weiterleitungen beim Aufruf: ' . $main['hops'], $main['hops'] <= 1 ? 'Eine Weiterleitung, zum Beispiel auf https oder www, ist normal.' : 'Mehrere Weiterleitungen nacheinander kosten Zeit und Crawl-Budget.', $main['hops'] <= 1 ? '' : 'Alle Varianten direkt auf die endgültige Adresse weiterleiten.');
}
$ttfb = $main['ttfb'];
add('tech', $ttfb <= 0.6 ? 'ok' : ($ttfb <= 1.2 ? 'warn' : 'bad'), 'mid', 'Antwortzeit des Servers: ' . number_format($ttfb, 1, ',', '') . ' s',
  $ttfb <= 0.6 ? 'Der Server antwortet zügig (einzelne Messung aus Deutschland).' : 'Der Server braucht lange bis zur ersten Antwort. Das verlangsamt jede Seite und drückt die Bewertung bei Google (einzelne Messung, kann schwanken).',
  $ttfb <= 0.6 ? '' : 'Hosting prüfen, Zwischenspeicherung (Cache) einschalten, schwere Plug-ins und Datenbankabfragen reduzieren.');
$enc = strtolower($H['content-encoding'] ?? '');
add('tech', $enc !== '' ? 'ok' : 'warn', 'mid', $enc !== '' ? 'Komprimierte Auslieferung (' . $enc . ')' : 'Keine Komprimierung des HTML', $enc !== '' ? 'Texte werden komprimiert übertragen.' : 'Ohne Komprimierung ist das HTML drei- bis fünfmal so groß wie nötig.', $enc !== '' ? '' : 'Gzip oder Brotli im Server aktivieren.');
$hv = $main['http'];
if ($hv > 0) add('tech', $hv >= 3 ? 'ok' : 'info', 'low', $hv >= 3 ? 'Modernes Protokoll (HTTP/2 oder neuer)' : 'Älteres Protokoll (HTTP/1.x)', $hv >= 3 ? 'Mehrere Dateien werden parallel geladen.' : 'HTTP/2 lädt Dateien parallel und ist bei vielen Anbietern ein Schalter.', $hv >= 3 ? '' : 'Beim Hoster HTTP/2 aktivieren lassen.');
$kb = (int) round(strlen($html) / 1024);
add('tech', $kb <= 150 ? 'ok' : ($kb <= 400 ? 'warn' : 'bad'), 'low', 'Größe des HTML-Dokuments: ' . $kb . ' KB' . ($main['truncated'] ? ' oder mehr' : ''),
  $kb <= 150 ? 'Schlank genug für schnelle Darstellung.' : 'Sehr viel Inhalt oder Code im Dokument selbst, oft durch eingebettete Skripte, Stile oder Bilder (Base64).', $kb <= 150 ? '' : 'Eingebettete Skripte und Stile auslagern, unnötige Bausteine entfernen.');
// Skripte, Stile, Fremdanbieter
$scripts = $q('//script[@src]'); $styles = $q('//link[@rel="stylesheet"]');
$blocking = 0;
foreach ($q('//head//script[@src]') as $s) { if (!$s->hasAttribute('async') && !$s->hasAttribute('defer') && strtolower($s->getAttribute('type')) !== 'module') $blocking++; }
$reqCount = count($scripts) + count($styles) + count($q('//img[@src]'));
add('tech', $blocking === 0 ? 'ok' : ($blocking <= 2 ? 'warn' : 'bad'), 'mid', $blocking === 0 ? 'Keine blockierenden Skripte im Kopfbereich' : $blocking . ' Skript(e) blockieren den Seitenaufbau',
  $blocking === 0 ? 'Skripte verzögern die Darstellung nicht.' : 'Skripte im Kopfbereich ohne async oder defer verzögern, bis der Besucher etwas sieht.', $blocking === 0 ? '' : 'Skripte mit defer laden oder ans Seitenende verschieben.');
add('tech', $reqCount <= 40 ? 'ok' : ($reqCount <= 80 ? 'warn' : 'bad'), 'low', 'Eingebundene Dateien auf der Startseite: ca. ' . $reqCount, $reqCount <= 40 ? 'Überschaubar.' : 'Viele Einzeldateien verlängern die Ladezeit, besonders mobil.', $reqCount <= 40 ? '' : 'Dateien bündeln, ungenutzte Plug-ins und Schriften entfernen.');
$ext = [];
foreach (array_merge($q('//script[@src]'), $q('//link[@href]'), $q('//iframe[@src]'), $q('//img[@src]')) as $n) {
  $u = $n->getAttribute($n->hasAttribute('src') ? 'src' : 'href');
  if (preg_match('#^(?:https?:)?//([^/:]+)#i', $u, $m)) { $h = strtolower($m[1]); if (substr($h, -strlen($bareHost)) !== $bareHost) $ext[$h] = true; }
}
$extHosts = array_keys($ext);
$privacy = [];
foreach ($extHosts as $h) {
  if (preg_match('/fonts\.(googleapis|gstatic)\.com/', $h)) $privacy['Google Fonts von Google-Servern'] = true;
  elseif (preg_match('/(^|\.)youtube\.com$/', $h)) $privacy['YouTube-Einbettung'] = true;
  elseif (preg_match('/maps\.(google|gstatic)|google\.[a-z]+$/', $h) && strpos($h, 'fonts') === false && strpos($h, 'tagmanager') === false && strpos($h, 'analytics') === false) $privacy['Google Maps'] = true;
  elseif (preg_match('/googletagmanager|google-analytics|analytics\.google|doubleclick|facebook\.(net|com)|connect\.facebook|hotjar|clarity\.ms|tiktok|linkedin\.com|pinterest|matomo|etracker/', $h)) $privacy['Tracking oder Werbedienste'] = true;
}
$consentTool = (bool) preg_match('/cookiebot|usercentrics|borlabs|complianz|cookieconsent|onetrust|consentmanager|cookie-notice|cookie-banner|cookie_consent|iubenda|klaro/', $lower);
if ($privacy) {
  add('tech', $consentTool ? 'info' : 'warn', 'high', 'Fremdanbieter beim Laden der Seite: ' . implode(', ', array_keys($privacy)),
    $consentTool ? 'Ein Einwilligungsbanner ist erkennbar. Ob die Dienste erst nach Zustimmung laden, prüft dieser Check nicht.' : 'Solche Dienste übertragen Daten an Dritte, sobald die Seite geöffnet wird. Ohne Einwilligung ist das in Deutschland ein typisches Abmahn- und Bußgeldrisiko. Ein Einwilligungsbanner ist nicht erkennbar.',
    $consentTool ? '' : 'Schriften lokal einbinden, Karten und Videos erst nach Klick laden, Tracking nur mit Einwilligung.');
} else {
  add('tech', 'ok', 'mid', 'Keine kritischen Fremdanbieter erkannt', 'Auf der Startseite werden keine bekannten Tracking-, Karten-, Video- oder Schriftdienste von Dritten direkt geladen.');
}
// Sicherheitsköpfe
$sec = []; $secMissing = [];
$hsts = isset($H['strict-transport-security']); $xcto = isset($H['x-content-type-options']); $csp = isset($H['content-security-policy']);
$frame = isset($H['x-frame-options']) || (isset($H['content-security-policy']) && stripos($H['content-security-policy'], 'frame-ancestors') !== false);
$ref = isset($H['referrer-policy']);
foreach (['HSTS' => $hsts, 'X-Content-Type-Options' => $xcto, 'Schutz vor Einbettung (Frame)' => $frame, 'Referrer-Policy' => $ref, 'Content-Security-Policy' => $csp] as $k => $v) { if (!$v) $secMissing[] = $k; }
$secOk = 5 - count($secMissing);
if ($https) add('tech', $secOk >= 4 ? 'ok' : ($secOk >= 2 ? 'warn' : 'bad'), 'low', 'Sicherheits-Kopfzeilen: ' . $secOk . ' von 5', $secOk >= 4 ? 'Wichtige Schutzkopfzeilen sind gesetzt.' : 'Es fehlen: ' . implode(', ', $secMissing) . '. Sie schützen vor Einbettung, Manipulation und Datenabfluss und gelten bei Prüfungen als Mindeststandard.', $secOk >= 4 ? '' : 'Beim Hoster oder in der Serverkonfiguration ergänzen lassen.');
// Fehlerseite
$rand = 'mx-pruefung-' . bin2hex(random_bytes(4));
$nf = time_left() > 6 ? safe_fetch($origin . '/' . $rand, 120000, 5) : ['ok' => false];
if (!empty($nf['ok'])) {
  $nfPath = (string) (parse_url($nf['final'], PHP_URL_PATH) ?: '/');
  $soft = $nf['status'] >= 200 && $nf['status'] < 300;
  $toHome = $nf['hops'] > 0 && ($nfPath === '/' || $nfPath === '');
  add('tech', ($nf['status'] === 404 || $nf['status'] === 410) && !$toHome ? 'ok' : 'warn', 'mid', ($nf['status'] === 404 || $nf['status'] === 410) && !$toHome ? 'Nicht vorhandene Seiten melden korrekt „404“' : 'Nicht vorhandene Seiten melden keinen Fehler (Soft-404)',
    ($nf['status'] === 404 || $nf['status'] === 410) && !$toHome ? 'Suchmaschinen erkennen, welche Adressen es nicht gibt.' : ($toHome ? 'Unbekannte Adressen werden still auf die Startseite geleitet.' : 'Unbekannte Adressen antworten mit Status ' . $nf['status'] . ' statt 404.') . ' Google wertet das als „Soft-404“, es verschwendet Crawl-Budget und kann Seiten in den Index bringen, die dort nichts zu suchen haben.',
    ($nf['status'] === 404 || $nf['status'] === 410) && !$toHome ? '' : 'Eine echte Fehlerseite mit Status 404 einrichten (mit Links zu Startseite und Kontakt).');
}

// ===== SEO =====
$title = $P['title']; $tl = len($title);
$noindex = strpos($P['robots'], 'noindex') !== false || stripos($H['x-robots-tag'] ?? '', 'noindex') !== false;
if ($noindex) $caps[] = [20, 'Die Startseite ist per noindex für Suchmaschinen gesperrt.'];
add('seo', $noindex ? 'bad' : 'ok', 'high', $noindex ? 'Startseite ist für Suchmaschinen gesperrt (noindex)' : 'Startseite darf indexiert werden', $noindex ? 'Solange noindex gesetzt ist, taucht die Seite nicht bei Google auf.' : 'Keine Sperre per noindex.', $noindex ? 'noindex entfernen (Einstellung im Seitensystem oder in den SEO-Optionen).' : '');
$genericTitle = (bool) preg_match('/^(startseite|home|willkommen|herzlich willkommen|index|untitled|neue seite|website|my site|startpage)\b/iu', $title);
if ($tl === 0) { $caps[] = [60, 'Es fehlt ein Seitentitel.']; add('seo', 'bad', 'high', 'Seitentitel fehlt', 'Der Titel ist das, was Google und Kunden in der Trefferliste zuerst lesen.', 'Titel mit Leistung, Ort und Firmenname setzen, 30 bis 60 Zeichen.'); }
elseif ($genericTitle) add('seo', 'bad', 'high', 'Seitentitel ist nichtssagend: „' . cut($title, 70) . '“', 'Titel wie „Startseite“ oder „Willkommen“ verschenken den wichtigsten Platz in der Trefferliste.', 'Leistung und Ort nennen, zum Beispiel „Elektriker in Celle: Installation und Notdienst | Firma“.');
else add('seo', ($tl >= 30 && $tl <= 62) ? 'ok' : 'warn', 'high', 'Seitentitel: ' . $tl . ' Zeichen', '„' . cut($title, 90) . '“' . (($tl >= 30 && $tl <= 62) ? '. Länge passt.' : ($tl > 62 ? '. Der Titel wird in der Trefferliste voraussichtlich abgeschnitten.' : '. Der Titel ist sehr kurz und nennt kaum Leistung und Ort.')), ($tl >= 30 && $tl <= 62) ? '' : 'Auf 30 bis 60 Zeichen bringen, Leistung und Ort nach vorn.');
$dl = len($P['desc']);
$descSame = $dl > 0 && lc($P['desc']) === lc($title);
add('seo', ($dl >= 90 && $dl <= 160 && !$descSame) ? 'ok' : ($dl === 0 ? 'bad' : 'warn'), 'mid', $dl === 0 ? 'Beschreibung für die Trefferliste fehlt' : 'Beschreibung: ' . $dl . ' Zeichen' . ($descSame ? ' (gleich dem Titel)' : ''),
  $dl === 0 ? 'Google wählt dann einen beliebigen Textausschnitt, meist unvorteilhaft.' : (($dl >= 90 && $dl <= 160 && !$descSame) ? 'Länge passt.' : 'Richtwert: 90 bis 160 Zeichen. Eine Beschreibung, die nur den Titel wiederholt, liefert keinen zusätzlichen Nutzen.'),
  ($dl >= 90 && $dl <= 160 && !$descSame) ? '' : 'Eigenen, werbenden Text schreiben: Was bieten Sie, für wen, wo, mit welchem nächsten Schritt?');
$hc = count($P['h1']);
$genericH1 = $hc > 0 && preg_match('/^(willkommen|herzlich willkommen|startseite|home|hallo)\b/iu', $P['h1'][0]);
if ($hc === 0) $caps[] = [65, 'Es fehlt eine Hauptüberschrift (H1).'];
add('seo', ($hc === 1 && !$genericH1) ? 'ok' : ($hc === 0 ? 'bad' : 'warn'), 'high', $hc === 1 ? ($genericH1 ? 'Hauptüberschrift ist nichtssagend: „' . cut($P['h1'][0], 60) . '“' : 'Genau eine Hauptüberschrift (H1)') : ($hc === 0 ? 'Hauptüberschrift (H1) fehlt' : $hc . ' Hauptüberschriften (H1)'),
  $hc === 1 && !$genericH1 ? '„' . cut($P['h1'][0], 100) . '“' : ($hc === 0 ? 'Die H1 sagt Suchmaschinen und Besuchern, worum es geht. Ohne sie fehlt der wichtigste inhaltliche Anker.' : ($genericH1 ? '„Willkommen“ sagt weder Besuchern noch Google, was Sie anbieten.' : 'Mehrere H1 verwässern das Thema der Seite.')),
  ($hc === 1 && !$genericH1) ? '' : 'Eine H1 mit Leistung und Ort, zum Beispiel „Heizungsbau in Celle und Umgebung“.');
$h2c = count($P['h2']);
add('seo', $h2c >= 3 ? 'ok' : ($h2c >= 1 ? 'warn' : 'bad'), 'mid', 'Gliederung mit Zwischenüberschriften (H2): ' . $h2c, $h2c >= 3 ? 'Die Seite ist inhaltlich gegliedert.' : 'Wenige oder keine Zwischenüberschriften: Besucher und Suchmaschinen erkennen kaum, welche Themen die Seite abdeckt.', $h2c >= 3 ? '' : 'Je Leistung oder Frage eine H2 setzen.');
$words = $P['words'];
add('seo', $words >= 400 ? 'ok' : ($words >= 200 ? 'warn' : 'bad'), 'high', 'Textmenge der Startseite: ca. ' . $words . ' Wörter', $words >= 400 ? 'Genug Text, um Leistungen und Ort zu erklären.' : 'Zu wenig Text, um für Suchanfragen relevant zu sein. Seiten mit sehr wenig Text ranken selten, und KI-Antworten finden kaum zitierbare Aussagen.', $words >= 400 ? '' : 'Leistungen, Einsatzgebiet, Ablauf und häufige Fragen in eigenen Abschnitten beschreiben.');
$canon = $P['canonical'];
$canonOk = false; $canonDetail = '';
if ($canon === '') $canonDetail = 'Ohne canonical können Varianten der Seite (mit und ohne www, mit Parametern) als Dubletten gelten.';
else { $ch = strtolower((string) parse_url($canon, PHP_URL_HOST)); $canonOk = $ch === '' || preg_replace('/^www\./', '', $ch) === strtolower($bareHost); $canonDetail = $canonOk ? 'Die Hauptadresse ist gesetzt.' : 'Die kanonische Adresse zeigt auf eine andere Domain (' . $ch . '). Das schickt Google weg von dieser Seite.'; }
add('seo', $canonOk ? 'ok' : ($canon === '' ? 'warn' : 'bad'), 'mid', $canon === '' ? 'Kanonische Adresse fehlt' : ($canonOk ? 'Kanonische Adresse gesetzt' : 'Kanonische Adresse zeigt auf fremde Domain'), $canonDetail, $canonOk ? '' : 'Eine canonical-Angabe auf die eigene Hauptadresse setzen.');
add('seo', $P['lang'] !== '' ? 'ok' : 'warn', 'low', $P['lang'] !== '' ? 'Sprache angegeben (' . $P['lang'] . ')' : 'Sprache der Seite nicht angegeben', $P['lang'] !== '' ? 'Browser, Vorlesehilfen und Suchmaschinen erkennen die Sprache.' : 'Das lang-Attribut fehlt.', $P['lang'] !== '' ? '' : 'Am HTML-Element lang="de" setzen.');
// Robots, Sitemap
$robots = time_left() > 4 ? safe_fetch($origin . '/robots.txt', 200000, 5) : ['ok' => false];
$robotsOk = !empty($robots['ok']) && $robots['status'] === 200 && stripos($robots['headers']['content-type'] ?? 'text/plain', 'html') === false;
$blocksAll = $robotsOk && robots_blocks($robots['body'], 'googlebot');
if ($blocksAll) $caps[] = [20, 'Die robots.txt sperrt die ganze Seite für Suchmaschinen.'];
add('seo', $blocksAll ? 'bad' : ($robotsOk ? 'ok' : 'warn'), $blocksAll ? 'high' : 'low', $blocksAll ? 'robots.txt sperrt die ganze Seite' : ($robotsOk ? 'robots.txt vorhanden' : 'robots.txt nicht gefunden'), $blocksAll ? 'Die Datei verbietet Suchmaschinen den Zugriff auf alles. Bei einer Live-Seite fast immer ein Fehler.' : ($robotsOk ? 'Die Datei steuert, was Suchmaschinen abrufen dürfen.' : 'Kein Pflichtbestandteil, aber der übliche Ort für den Sitemap-Verweis.'), $blocksAll ? 'Die Zeile „Disallow: /“ entfernen.' : ($robotsOk ? '' : 'Eine einfache robots.txt mit Sitemap-Verweis anlegen.'));
$sitemapUrl = '';
if ($robotsOk && preg_match('/^\s*Sitemap:\s*(\S+)/im', $robots['body'], $m) && strcasecmp((string) parse_url($m[1], PHP_URL_HOST), $host) === 0) $sitemapUrl = $m[1];
$sm = time_left() > 4 ? safe_fetch($sitemapUrl !== '' ? $sitemapUrl : $origin . '/sitemap.xml', 400000, 6) : ['ok' => false];
$sitemapOk = !empty($sm['ok']) && $sm['status'] === 200 && (stripos($sm['body'], '<urlset') !== false || stripos($sm['body'], '<sitemapindex') !== false);
$smUrls = $sitemapOk ? preg_match_all('#<loc>\s*([^<]+?)\s*</loc>#i', $sm['body'], $mm) : 0;
add('seo', $sitemapOk ? ($smUrls >= 4 || stripos($sm['body'], '<sitemapindex') !== false ? 'ok' : 'warn') : 'bad', 'mid', $sitemapOk ? 'Sitemap gefunden (' . $smUrls . ' Einträge)' : 'Keine Sitemap gefunden',
  $sitemapOk ? ($smUrls >= 4 || stripos($sm['body'], '<sitemapindex') !== false ? 'Suchmaschinen finden alle Seiten schneller.' : 'Die Sitemap nennt sehr wenige Adressen. Entweder ist die Seite winzig, oder Unterseiten fehlen.') : 'Ohne Sitemap hängt es vom Zufall ab, wie schnell neue Seiten gefunden werden.',
  $sitemapOk ? ($smUrls >= 4 || stripos($sm['body'], '<sitemapindex') !== false ? '' : 'Alle wichtigen Seiten aufnehmen.') : 'Sitemap erzeugen, in der robots.txt nennen und in der Search Console einreichen.');
// Strukturierte Daten
if ($ldInvalid > 0) add('seo', 'bad', 'mid', 'Strukturierte Daten fehlerhaft (' . $ldInvalid . ' Block/Blöcke ungültig)', 'Fehlerhaftes JSON-LD wird von Google ignoriert.', 'Mit dem Test für Rich-Ergebnisse von Google prüfen und korrigieren.');
$ldBreadcrumb = in_array('BreadcrumbList', $ldTypes, true);
$ldWebsite = in_array('WebSite', $ldTypes, true) || in_array('WebPage', $ldTypes, true);
add('seo', $ldTypes ? 'ok' : 'warn', 'mid', $ldTypes ? 'Strukturierte Daten vorhanden (' . implode(', ', array_slice($ldTypes, 0, 4)) . ')' : 'Keine strukturierten Daten', $ldTypes ? 'Die Seite liefert maschinenlesbare Angaben.' : 'Ohne JSON-LD müssen Suchmaschinen alles aus dem Text erraten.', $ldTypes ? '' : 'Organisations- oder LocalBusiness-Daten als JSON-LD ergänzen.');
// Bilder
$imgs = $q('//img'); $imgTotal = count($imgs); $noAlt = 0; $emptyAlt = 0; $noDim = 0; $lazy = 0; $modern = 0;
foreach ($imgs as $i => $im) {
  if (!$im->hasAttribute('alt')) $noAlt++; elseif (trim($im->getAttribute('alt')) === '') $emptyAlt++;
  if (!$im->hasAttribute('width') || !$im->hasAttribute('height')) $noDim++;
  if (strtolower($im->getAttribute('loading')) === 'lazy') $lazy++;
  $src = strtolower($im->getAttribute('src') . ' ' . $im->getAttribute('srcset'));
  if (preg_match('/\.(webp|avif|svg)(\?|\s|$)/', $src)) $modern++;
}
if ($imgTotal > 0) {
  add('seo', $noAlt === 0 ? 'ok' : ($noAlt / $imgTotal > 0.5 ? 'bad' : 'warn'), 'mid', $noAlt === 0 ? 'Alle Bilder haben ein alt-Attribut' : $noAlt . ' von ' . $imgTotal . ' Bildern ohne Textalternative', $noAlt === 0 ? 'Gut für Barrierefreiheit und Bildersuche.' : 'Ohne Alternativtext sind Bilder für Vorlesehilfen und Suchmaschinen unsichtbar.', $noAlt === 0 ? '' : 'Jedem inhaltlichen Bild einen kurzen, beschreibenden Text geben.');
  add('tech', $noDim <= $imgTotal * 0.2 ? 'ok' : 'warn', 'mid', $noDim === 0 ? 'Bilder mit Breite und Höhe angegeben' : $noDim . ' von ' . $imgTotal . ' Bildern ohne Größenangabe', $noDim <= $imgTotal * 0.2 ? 'Die Seite springt beim Laden kaum.' : 'Ohne Größenangaben verschiebt sich der Inhalt beim Laden. Das verschlechtert die „Layoutverschiebung“, einen Core Web Vital.', $noDim <= $imgTotal * 0.2 ? '' : 'width und height an jedes Bild schreiben.');
  if ($imgTotal >= 4) add('tech', ($lazy >= 1 && $modern >= $imgTotal * 0.5) ? 'ok' : 'warn', 'low', 'Bildformate und Nachladen', ($lazy >= 1 && $modern >= $imgTotal * 0.5) ? 'Moderne Formate und verzögertes Laden sind im Einsatz.' : 'Moderne Formate (WebP, AVIF) und verzögertes Laden (loading="lazy") sparen auf dem Smartphone viele Sekunden. ' . $modern . ' von ' . $imgTotal . ' Bildern in modernem Format, ' . $lazy . ' mit verzögertem Laden.', ($lazy >= 1 && $modern >= $imgTotal * 0.5) ? '' : 'Bilder als WebP ausliefern und unterhalb des ersten Bildschirms lazy laden.');
}
// Stichprobe interner Seiten (bevorzugt Seiten, die erklären, was der Betrieb tut: Leistungen, Angebot, Über uns, Maschinen, Produkte)
$sample = [];
$cands = [];
foreach ($q('//a[@href]') as $a) {
  $h = trim($a->getAttribute('href'));
  if ($h === '' || $h[0] === '#' || preg_match('#^(mailto:|tel:|javascript:|whatsapp:|sms:)#i', $h)) continue;
  $abs = resolve_url($h, $docBase); if ($abs === '') continue;
  $pp = parse_url($abs); if (empty($pp['host']) || preg_replace('/^www\./i', '', strtolower($pp['host'])) !== strtolower($bareHost)) continue;
  $path = rtrim((string) ($pp['path'] ?? '/'), '/'); if ($path === '' || preg_match('/(impressum|datenschutz|agb|privacy|cookie|login|wp-admin|kontakt|contact)(\.html?|\.php)?$|\.(pdf|jpg|jpeg|png|webp|zip|docx?)$/i', $path)) continue;
  $lt = lc(norm($a->textContent)) . ' ' . lc(rawurldecode($path));
  $rank = preg_match('/leistung|angebot|service|dienst|produkt|maschin|fuhrpark|über uns|ueber-uns|ueber_uns|unternehmen|firma|team|wir |about|referenz|tätigkeit|arbeitsbereich|sortiment|portfolio|branche|geschäftsfeld/u', $lt) ? 0 : 1;
  if (!isset($cands[$path])) $cands[$path] = [$rank, count($cands), $origin . $path];
}
uasort($cands, fn($x, $y) => [$x[0], $x[1]] <=> [$y[0], $y[1]]);
$seen = []; foreach ($cands as $pth => $cv) { $seen[$pth] = $cv[2]; if (count($seen) >= 3) break; }
if (time_left() > 8) {
  foreach ($seen as $u) {
    if (time_left() < 5) break;
    $r = safe_fetch($u, 600000, 5);
    if (empty($r['ok']) || $r['status'] >= 400 || stripos($r['headers']['content-type'] ?? 'text/html', 'html') === false) { $sample[] = ['url' => $u, 'bad' => true, 'status' => $r['status'] ?? 0]; continue; }
    $pp = parse_page($r['body']);
    $sample[] = ['url' => $u, 'title' => $pp['title'], 'desc' => $pp['desc'], 'h1' => $pp['h1'][0] ?? '', 'h2' => array_slice($pp['h2'], 0, 8), 'text' => cut($pp['text'], 4000), 'noindex' => strpos($pp['robots'], 'noindex') !== false, 'words' => $pp['words'], 'ttfb' => $r['ttfb']];
  }
}
if (count($sample) >= 2) {
  $broken = count(array_filter($sample, fn($s) => !empty($s['bad'])));
  $good = array_values(array_filter($sample, fn($s) => empty($s['bad'])));
  $titles = array_merge([lc($title)], array_map(fn($s) => lc($s['title']), $good));
  $dupT = count($titles) - count(array_unique($titles));
  $noT = count(array_filter($good, fn($s) => $s['title'] === ''));
  $descs = array_filter(array_merge([lc($P['desc'])], array_map(fn($s) => lc($s['desc']), $good)), fn($d) => $d !== '');
  $dupD = count($descs) - count(array_unique($descs));
  $noD = count(array_filter($good, fn($s) => $s['desc'] === ''));
  $thin = count(array_filter($good, fn($s) => $s['words'] < 150));
  $noH1 = count(array_filter($good, fn($s) => $s['h1'] === ''));
  $noi = count(array_filter($good, fn($s) => $s['noindex']));
  $n = count($sample);
  add('seo', ($dupT === 0 && $noT === 0) ? 'ok' : 'bad', 'high', 'Stichprobe (' . $n . ' interne Seiten): ' . (($dupT === 0 && $noT === 0) ? 'Titel sind eindeutig' : ($dupT > 0 ? 'doppelte Seitentitel' : 'Titel fehlen')), ($dupT === 0 && $noT === 0) ? 'Jede geprüfte Seite hat ihren eigenen Titel.' : 'Seiten mit gleichem oder fehlendem Titel konkurrieren miteinander und sind in der Trefferliste nicht unterscheidbar. Das ist einer der häufigsten Fehler bei kleinen Websites.', ($dupT === 0 && $noT === 0) ? '' : 'Jeder Seite einen eigenen Titel mit Leistung und Ort geben.');
  add('seo', ($dupD === 0 && $noD === 0) ? 'ok' : 'warn', 'mid', 'Stichprobe: ' . (($dupD === 0 && $noD === 0) ? 'Beschreibungen vorhanden und eindeutig' : ($noD > 0 ? 'Beschreibungen fehlen auf Unterseiten' : 'doppelte Beschreibungen')), ($dupD === 0 && $noD === 0) ? 'Jede geprüfte Seite hat eine eigene Beschreibung.' : 'Fehlende oder doppelte Beschreibungen kosten Klicks in der Trefferliste.', ($dupD === 0 && $noD === 0) ? '' : 'Je Seite eine eigene Beschreibung schreiben.');
  if ($thin > 0 || $noH1 > 0 || $noi > 0 || $broken > 0) {
    $why = array_filter([$broken ? $broken . ' Seite(n) nicht abrufbar' : '', $noi ? $noi . ' per noindex gesperrt' : '', $noH1 ? $noH1 . ' ohne H1' : '', $thin ? $thin . ' mit sehr wenig Text' : '']);
    add('seo', 'warn', 'mid', 'Stichprobe: Probleme auf Unterseiten', implode(', ', $why) . '.', 'Unterseiten einzeln prüfen: sie sollen erreichbar, indexierbar und mit eigener H1 und ausreichend Text versehen sein.');
  } else add('seo', 'ok', 'low', 'Stichprobe: Unterseiten in Ordnung', 'Alle geprüften Seiten sind erreichbar, indexierbar und haben eine H1 und ausreichend Text.');
} else {
  add('seo', 'warn', 'mid', 'Kaum interne Seiten erkennbar', 'Auf der Startseite wurden weniger als zwei interne Unterseiten verlinkt. Eine Website mit nur einer Seite deckt nur eine Suchanfrage ab.', 'Je Leistung eine eigene Seite anlegen und von der Startseite verlinken.');
}

// ===== LOKALE SICHTBARKEIT =====
$bodyText = $P['text'];
$plz = null; $ort = null;
if (preg_match('/\b(\d{5})\s+([A-ZÄÖÜ][\p{L}\-]+(?:\s+(?:am|an der|im|bei|a\.)\s+[A-ZÄÖÜ][\p{L}\-]+)?)/u', $bodyText, $m)) { $plz = $m[1]; $ort = $m[2]; }
$ldAddr = is_array($entity['address'] ?? null) ? $entity['address'] : null;
if ($ldAddr && !empty($ldAddr['addressLocality'])) { $ort = (string) $ldAddr['addressLocality']; $plz = $plz ?: (string) ($ldAddr['postalCode'] ?? ''); }
$hasAddress = $ort !== null;
add('local', $hasAddress ? 'ok' : 'bad', 'high', $hasAddress ? 'Anschrift auf der Seite erkennbar (' . cut(trim(($plz ? $plz . ' ' : '') . $ort), 40) . ')' : 'Keine Anschrift mit Postleitzahl und Ort erkennbar', $hasAddress ? 'Besucher und Suchmaschinen sehen, wo Sie arbeiten.' : 'Für lokale Suchen ist die Anschrift das stärkste Signal. Ohne sie ist der Ortsbezug nur zu erraten.', $hasAddress ? '' : 'Vollständige Anschrift gut sichtbar im Fußbereich und auf der Kontaktseite angeben, ebenso im Impressum.');
if ($hasAddress) {
  $o = lc($ort);
  $inTitle = strpos(lc($title), $o) !== false; $inH1 = $P['h1'] && strpos(lc($P['h1'][0]), $o) !== false; $inDesc = strpos(lc($P['desc']), $o) !== false;
  $count = (int) $inTitle + (int) $inH1 + (int) $inDesc;
  add('local', $count >= 2 ? 'ok' : ($count === 1 ? 'warn' : 'bad'), 'high', 'Ortsbezug in Titel, Überschrift und Beschreibung: ' . $count . ' von 3', $count >= 2 ? 'Der Ort „' . $ort . '“ steht an den wichtigsten Stellen.' : 'Der Ort „' . $ort . '“ kommt an den wichtigsten Stellen kaum vor. Wer „Leistung + Ort“ sucht, findet Sie dadurch schlechter.', $count >= 2 ? '' : 'Ort in Titel, H1 und Beschreibung nennen, zum Beispiel „… in ' . $ort . ' und Umgebung“.');
  $mentions = substr_count(lc($bodyText), $o);
  add('local', $mentions >= 3 ? 'ok' : 'warn', 'mid', 'Ortsnennung im Text: ' . $mentions . 'x', $mentions >= 3 ? 'Der Ort wird im Text mehrfach natürlich erwähnt.' : 'Der Ortsname taucht im Text kaum auf.', $mentions >= 3 ? '' : 'Einsatzgebiet und Orte im Text nennen, soweit es für Kunden relevant ist.');
}
$areaStr = '';
$hasHours = (bool) preg_match('/Öffnungszeit|geöffnet|Sprechzeit|Mo\.?\s*(–|-|bis)\s*(Fr|Do|Sa|So)/iu', $bodyText);
add('local', $hasHours ? 'ok' : 'warn', 'mid', $hasHours ? 'Öffnungs- oder Erreichbarkeitszeiten genannt' : 'Keine Öffnungs- oder Erreichbarkeitszeiten erkennbar', $hasHours ? 'Kunden wissen, wann sie Sie erreichen.' : 'Kunden entscheiden schnell, ob Sie jetzt erreichbar sind. Fehlende Zeiten kosten Anrufe.', $hasHours ? '' : 'Zeiten sichtbar nennen und im Google-Unternehmensprofil identisch pflegen.');
$phoneText = (bool) preg_match('/(\+49|0)\s?[\d\s\/\-\(\)]{7,}/', $bodyText);
add('local', $phoneText ? 'ok' : 'warn', 'mid', $phoneText ? 'Telefonnummer im Text vorhanden' : 'Keine Telefonnummer im sichtbaren Text', $phoneText ? 'Name, Anschrift und Telefon lassen sich abgleichen.' : 'Telefonnummer fehlt im Text oder ist nur als Bild eingebunden.', $phoneText ? '' : 'Telefonnummer als Text angeben, identisch mit dem Google-Profil.');
if ($entity) {
  $addr = is_array($entity['address'] ?? null) ? $entity['address'] : [];
  $need = ['Anschrift (Straße, PLZ, Ort)' => !empty($addr['streetAddress']) && !empty($addr['postalCode']) && !empty($addr['addressLocality']), 'Telefon' => !empty($entity['telephone']), 'Öffnungszeiten' => !empty($entity['openingHoursSpecification']) || !empty($entity['openingHours']), 'Standort (geo)' => !empty($entity['geo']), 'Logo oder Bild' => !empty($entity['image']) || !empty($entity['logo']), 'Profile (sameAs)' => !empty($entity['sameAs']), 'Einsatzgebiet (areaServed)' => !empty($entity['areaServed'])];
  $miss = array_keys(array_filter($need, fn($v) => !$v));
  $isBiz = (bool) $biz;
  add('local', (!$isBiz) ? 'warn' : (count($miss) <= 2 ? 'ok' : (count($miss) <= 4 ? 'warn' : 'bad')), 'high', $isBiz ? 'Unternehmensdaten (LocalBusiness) vollständig zu ' . (7 - count($miss)) . ' von 7' : 'Nur allgemeine Organisationsdaten, kein LocalBusiness',
    $isBiz ? ($miss ? 'Es fehlen: ' . implode(', ', $miss) . '.' : 'Alle wichtigen Felder sind gepflegt.') : 'Für lokale Betriebe ist der Typ LocalBusiness (oder ein Untertyp) mit Anschrift und Öffnungszeiten der Standard.', $miss || !$isBiz ? 'LocalBusiness-Daten als JSON-LD vervollständigen, mit Angaben identisch zum Google-Profil.' : '');
} else {
  add('local', 'bad', 'high', 'Keine Unternehmensdaten als strukturierte Daten', 'Suchmaschinen und KI-Antworten müssen Name, Anschrift und Leistungen aus dem Fließtext erraten.', 'Organization oder LocalBusiness mit Anschrift, Telefon, Öffnungszeiten und Profilen als JSON-LD hinterlegen.');
}
$mapLink = (bool) preg_match('#google\.[a-z.]+/maps|maps\.app\.goo\.gl|goo\.gl/maps|openstreetmap\.org|maps\.apple\.com#i', $html);
add('local', $mapLink ? 'ok' : 'info', 'low', $mapLink ? 'Karte oder Routenlink vorhanden' : 'Kein Karten- oder Routenlink', $mapLink ? 'Besucher finden den Weg direkt.' : 'Weder Routenlink noch Karte gefunden.', '');
$reviewWords = (bool) preg_match('/Bewertung|Rezension|Kundenstimme|Erfahrungen|Referenz|Testimonial|★|Sterne|Google-Bewertung/iu', $bodyText . ' ' . $html);
add('local', $reviewWords ? 'ok' : 'warn', 'mid', $reviewWords ? 'Bewertungen oder Kundenstimmen erwähnt' : 'Keine Bewertungen oder Kundenstimmen erkennbar', $reviewWords ? 'Bewertungen können bei lokalen Suchen eine Rolle spielen und sind für Kunden ein Vertrauenssignal. Echtheit und Menge prüft dieser Check nicht.' : 'Bewertungen sind für Kunden ein wichtiges Vertrauenssignal und können bei lokalen Suchen eine Rolle spielen.', $reviewWords ? '' : 'Echte Kundenstimmen mit Erlaubnis zeigen und aktiv um Google-Bewertungen bitten.');

// ===== GEO: KI-ANTWORTEN =====
$aiBots = ['GPTBot', 'ChatGPT-User', 'OAI-SearchBot', 'ClaudeBot', 'Claude-User', 'anthropic-ai', 'PerplexityBot', 'Google-Extended', 'Applebot-Extended', 'CCBot', 'Bytespider'];
$blockedBots = [];
if ($robotsOk) foreach ($aiBots as $b) if (robots_blocks($robots['body'], $b)) $blockedBots[] = $b;
if ($robotsOk && !$blocksAll) {
  add('geo', !$blockedBots ? 'ok' : (count($blockedBots) >= 4 ? 'bad' : 'warn'), 'high', !$blockedBots ? 'KI-Crawler sind nicht ausgesperrt' : 'KI-Crawler ausgesperrt: ' . implode(', ', array_slice($blockedBots, 0, 5)),
    !$blockedBots ? 'KI-Dienste dürfen Ihre Seite lesen und in Antworten berücksichtigen.' : 'Gesperrte Dienste können Ihre Inhalte nicht für Antworten nutzen. Das kann gewollt sein, kostet dann aber Sichtbarkeit in diesen Antworten.', !$blockedBots ? '' : 'Bewusst entscheiden: Wenn Sie in KI-Antworten genannt werden wollen, diese Sperren in der robots.txt entfernen.');
} else if (!$robotsOk) {
  add('geo', 'info', 'low', 'KI-Crawler: keine Regeln erkennbar', 'Ohne robots.txt gelten keine Sperren. Es sind keine Crawler-Regeln hinterlegt.', '');
}
$llms = time_left() > 3 ? safe_fetch($origin . '/llms.txt', 100000, 4) : ['ok' => false];
$llmsOk = !empty($llms['ok']) && $llms['status'] === 200 && stripos($llms['headers']['content-type'] ?? 'text/plain', 'html') === false && len($llms['body']) > 80;
add('geo', $llmsOk ? 'ok' : 'info', 'low', $llmsOk ? 'llms.txt vorhanden' : 'Keine llms.txt', $llmsOk ? 'Eine kurze, maschinenlesbare Beschreibung Ihres Angebots für KI-Dienste. Kein offizieller Standard, wird aber von einigen Diensten gelesen.' : 'Eine optionale Textdatei, die Angebot, Orte und wichtige Seiten für KI-Dienste zusammenfasst. Kein offizieller Standard.', $llmsOk ? '' : 'Eine llms.txt mit Beschreibung, Leistungen, Einsatzgebiet und Links anlegen.');
$sameAs = !empty($entity['sameAs']) ? (array) $entity['sameAs'] : [];
add('geo', $entity ? ($sameAs ? 'ok' : 'warn') : 'bad', 'high', $entity ? ($sameAs ? 'Eindeutige Identität: Profile verknüpft (sameAs: ' . count($sameAs) . ')' : 'Unternehmen definiert, aber ohne verknüpfte Profile') : 'Unternehmen ist für Maschinen nicht eindeutig beschrieben',
  $entity ? ($sameAs ? 'KI-Dienste können Ihre Website, Ihr Google-Profil und Ihre Social-Profile derselben Firma zuordnen.' : 'Ohne sameAs-Verknüpfung (Google-Profil, Facebook, LinkedIn, Branchenverzeichnisse) ist die Zuordnung unsicher.') : 'KI-Antworten nennen Anbieter, die sie eindeutig erkennen und zuordnen können.', $entity && $sameAs ? '' : 'In den Unternehmensdaten (JSON-LD) alle Profile unter sameAs verknüpfen.');
$qHeads = 0; foreach (array_merge($P['h2'], array_map(fn($n) => norm($n->textContent), $q('//h3'))) as $h) if (preg_match('/\?\s*$/u', $h)) $qHeads++;
$hasFaqText = (bool) preg_match('/häufige fragen|\bFAQ\b|fragen und antworten/iu', $bodyText);
$hasFaqLd = in_array('FAQPage', $ldTypes, true);
$geoFaq = $qHeads >= 3 || $hasFaqLd || ($hasFaqText && $qHeads >= 2);
add('geo', $geoFaq ? 'ok' : ($qHeads >= 1 || $hasFaqText ? 'warn' : 'bad'), 'high', $geoFaq ? 'Fragen und Antworten vorhanden' . ($hasFaqLd ? ' (auch als strukturierte Daten)' : '') : 'Kaum Fragen und Antworten auf der Seite',
  $geoFaq ? 'KI-Antworten greifen gern auf klar formulierte Fragen mit knappen Antworten zurück.' : 'KI-Dienste zitieren Seiten, die Kundenfragen direkt und knapp beantworten. Ohne solche Abschnitte werden Sie selten genannt.', $geoFaq ? '' : 'Die zehn häufigsten Kundenfragen als Überschriften mit zwei bis vier Sätzen Antwort aufnehmen.');
$lists = count($q('//ul')) + count($q('//ol')) + count($q('//table'));
$hasPrices = (bool) preg_match('/\d[\d\.]*\s?(€|EUR|Euro)\b|ab\s+\d+\s?€/u', $bodyText);
add('geo', ($lists >= 2 && $hasPrices) ? 'ok' : (($lists >= 2 || $hasPrices) ? 'warn' : 'bad'), 'mid', 'Zitierfähige Fakten: ' . ($hasPrices ? 'Preise genannt' : 'keine Preise') . ', ' . $lists . ' Listen oder Tabellen',
  ($lists >= 2 && $hasPrices) ? 'Konkrete Angaben und Aufzählungen lassen sich in Antworten übernehmen.' : 'KI-Antworten übernehmen konkrete Angaben (Preise, Umfang, Ablauf, Zeiten) und gegliederte Listen. Allgemeine Werbesprache wird kaum zitiert.', ($lists >= 2 && $hasPrices) ? '' : 'Leistungen mit Umfang, Dauer und (Ab-)Preis in Listen oder Tabellen darstellen.');
$semantic = (int) (count($q('//main')) > 0) + (int) (count($q('//nav')) > 0) + (int) (count($q('//footer')) > 0) + (int) (count($q('//header')) > 0) + (int) (count($q('//article|//section')) > 0);
add('geo', $semantic >= 4 ? 'ok' : ($semantic >= 2 ? 'warn' : 'bad'), 'low', 'Saubere HTML-Struktur: ' . $semantic . ' von 5 Gliederungselementen', $semantic >= 4 ? 'main, nav, header, footer und Abschnitte helfen Maschinen, Inhalt von Rahmen zu trennen.' : 'Ohne klare Gliederung (main, nav, header, footer, section) ist es für Maschinen schwerer, den eigentlichen Inhalt zu erkennen.', $semantic >= 4 ? '' : 'Seitenvorlage mit semantischen Elementen aufbauen lassen.');
$dateLd = false; foreach ($ldNodes as $n) if (!empty($n['dateModified']) || !empty($n['datePublished'])) $dateLd = true;
$lastMod = isset($H['last-modified']);
$years = []; if (preg_match_all('/(?:©|&copy;|\(c\)|copyright)\s*(?:\d{4}\s*[-–]\s*)?(20\d{2})/iu', $bodyText . ' ' . $html, $ym)) $years = array_map('intval', $ym[1]);
$yNow = (int) date('Y'); $yMax = $years ? max($years) : 0;
if ($yMax > 0) add('geo', $yMax >= $yNow - 0 ? 'ok' : ($yMax === $yNow - 1 ? 'warn' : 'bad'), 'mid', 'Aktualität: Copyright-Jahr ' . $yMax, $yMax >= $yNow ? 'Der Fußbereich ist auf dem aktuellen Stand.' : 'Ein veraltetes Jahr im Fußbereich lässt die Seite vernachlässigt wirken, bei Kunden wie bei Systemen, die Aktualität bewerten.', $yMax >= $yNow ? '' : 'Jahr aktualisieren, am besten automatisch, und Inhalte regelmäßig prüfen.');
else add('geo', ($dateLd || $lastMod) ? 'ok' : 'info', 'low', ($dateLd || $lastMod) ? 'Aktualitätsangabe vorhanden' : 'Keine Aktualitätsangabe erkennbar', 'Angaben zu Datum oder letzter Änderung helfen Suchmaschinen und KI-Diensten, die Aktualität einzuschätzen.', '');
$aboutLink = (bool) preg_match('/über uns|ueber-uns|about|team|wir über uns|unternehmen/iu', implode(' ', array_map(fn($a) => $a->getAttribute('href') . ' ' . $a->textContent, $q('//a[@href]'))));
add('geo', $aboutLink ? 'ok' : 'warn', 'low', $aboutLink ? 'Seite „Über uns“ vorhanden' : 'Keine Seite „Über uns“ erkennbar', $aboutLink ? 'Menschen und Maschinen finden, wer hinter dem Unternehmen steht.' : 'Wer hinter einem Angebot steht, ist ein zentrales Vertrauens- und Qualitätssignal.', $aboutLink ? '' : 'Eine Seite mit Gesicht, Werdegang und Arbeitsweise anlegen.');
$jsOnly = $words < 120 && count($scripts) >= 3;
if ($jsOnly) add('geo', 'bad', 'high', 'Inhalt wird vermutlich erst per Skript geladen', 'Im ausgelieferten HTML steht kaum Text, aber mehrere Skripte. Was nicht im HTML steht, sehen viele Suchmaschinen und fast alle KI-Crawler nicht.', 'Inhalte serverseitig ausliefern (Server-Rendering oder statisches HTML).');
else add('geo', 'ok', 'mid', 'Inhalt steht im ausgelieferten HTML', 'Suchmaschinen und KI-Crawler lesen Ihre Texte, ohne Skripte ausführen zu müssen.');

// ===== SMARTPHONE UND ZUGÄNGLICHKEIT =====
$vp = lc($P['viewport']);
if ($vp === '') $caps[] = [60, 'Die Seite ist nicht für Smartphones eingerichtet.'];
add('ux', $vp !== '' && strpos($vp, 'width=device-width') !== false ? 'ok' : 'bad', 'high', $vp !== '' ? ((strpos($vp, 'width=device-width') !== false) ? 'Für Smartphones eingerichtet' : 'Viewport-Angabe unvollständig') : 'Nicht für Smartphones eingerichtet', $vp !== '' ? 'Die Seite passt sich der Bildschirmbreite an.' : 'Auf dem Smartphone erscheint die Seite winzig. Die Mehrheit der lokalen Suchen kommt vom Handy, und Google bewertet vor allem die mobile Seite.', $vp !== '' && strpos($vp, 'width=device-width') !== false ? '' : 'Das Viewport-Tag mit width=device-width setzen und die Seite mobil gestalten.');
if ($vp !== '' && (strpos($vp, 'user-scalable=no') !== false || preg_match('/maximum-scale=1(\.0)?(?!\d)/', $vp))) add('ux', 'warn', 'mid', 'Vergrößern auf dem Smartphone ist gesperrt', 'Sehbehinderte Besucher können nicht zoomen. Das ist ein Verstoß gegen gängige Zugänglichkeitsregeln.', 'user-scalable=no und maximum-scale=1 aus dem Viewport-Tag entfernen.');
$inputs = array_filter($q('//input[not(@type="hidden") and not(@type="submit") and not(@type="button")]|//textarea|//select'), fn($n) => true);
$unl = 0; foreach ($inputs as $in) { $id = $in->getAttribute('id'); $hasL = $in->hasAttribute('aria-label') || $in->hasAttribute('aria-labelledby') || ($id !== '' && count($q('//label[@for="' . preg_replace('/[^A-Za-z0-9_\-:.]/', '', $id) . '"]')) > 0) || $in->parentNode && $in->parentNode->nodeName === 'label'; if (!$hasL) $unl++; }
if ($inputs) add('ux', $unl === 0 ? 'ok' : 'warn', 'mid', $unl === 0 ? 'Formularfelder sind beschriftet' : $unl . ' von ' . count($inputs) . ' Formularfeldern ohne Beschriftung', $unl === 0 ? 'Vorlesehilfen können Felder benennen.' : 'Felder ohne Beschriftung sind für Screenreader unbenutzbar. Ein Platzhaltertext ersetzt keine Beschriftung.', $unl === 0 ? '' : 'Jedem Feld ein sichtbares Label zuordnen.');
$emptyLinks = 0; foreach ($q('//a[@href]') as $a) { if (norm($a->textContent) === '' && !$a->hasAttribute('aria-label') && !$a->hasAttribute('title') && count($a->getElementsByTagName('img')) === 0 && count($a->getElementsByTagName('svg')) === 0) $emptyLinks++; }
$generic = 0; foreach ($q('//a[@href]') as $a) if (preg_match('/^(hier|mehr|weiter|mehr erfahren|weiterlesen|klicken sie hier|click here|read more|link)\.?$/iu', norm($a->textContent))) $generic++;
add('ux', ($emptyLinks === 0 && $generic <= 2) ? 'ok' : 'warn', 'low', ($emptyLinks === 0 && $generic <= 2) ? 'Linktexte sind aussagekräftig' : ($emptyLinks ? $emptyLinks . ' Links ohne Text' : '') . ($emptyLinks && $generic ? ', ' : '') . ($generic ? $generic . ' Links mit „hier“ oder „mehr“' : ''), ($emptyLinks === 0 && $generic <= 2) ? 'Links erklären, wohin sie führen.' : 'Links wie „hier“ oder „mehr“ und leere Links sagen weder Vorlesehilfen noch Suchmaschinen, wohin sie führen.', ($emptyLinks === 0 && $generic <= 2) ? '' : 'Linktexte beschreibend formulieren („Leistungen ansehen“, „Preise und Pakete“).');
$skip = (bool) $q('//a[contains(translate(@href,"#MAINCONTENT","#maincontent"),"#main") or contains(translate(@href,"INHALT","inhalt"),"inhalt")]') || strpos($lower, 'skip') !== false;
add('ux', count($q('//main')) > 0 ? 'ok' : 'warn', 'low', count($q('//main')) > 0 ? 'Hauptbereich (main) ausgezeichnet' : 'Kein main-Bereich ausgezeichnet', count($q('//main')) > 0 ? 'Vorlesehilfen können direkt zum Inhalt springen.' : 'Ohne main-Bereich fehlt Vorlesehilfen die Sprungmarke zum Inhalt.', count($q('//main')) > 0 ? '' : 'Den Hauptinhalt in ein main-Element setzen.');
$icon = (bool) $q('//link[contains(@rel,"icon")]');
add('ux', $icon ? 'ok' : 'warn', 'low', $icon ? 'Favicon vorhanden' : 'Kein Favicon', $icon ? 'Das Symbol erscheint in Tabs und bei Google.' : 'Das kleine Symbol erscheint in Browser-Tabs und neben dem Treffer bei Google.', $icon ? '' : 'Favicon als SVG oder PNG einbinden.');
$ogT = (bool) $q('//meta[@property="og:title"]'); $ogI = (bool) $q('//meta[@property="og:image"]'); $ogD = (bool) $q('//meta[@property="og:description"]');
add('ux', ($ogT && $ogI && $ogD) ? 'ok' : (($ogT || $ogI) ? 'warn' : 'bad'), 'low', ($ogT && $ogI && $ogD) ? 'Vorschau beim Teilen vollständig' : 'Vorschau beim Teilen unvollständig', ($ogT && $ogI && $ogD) ? 'Geteilte Links erscheinen mit Titel, Text und Bild.' : 'Ohne Open-Graph-Angaben wirken Links in WhatsApp, Facebook und LinkedIn nackt, das kostet Klicks.', ($ogT && $ogI && $ogD) ? '' : 'og:title, og:description und og:image (1200 x 630) setzen.');

// ===== VERTRAUEN UND ANFRAGE =====
$hasImp = false; $hasDS = false; $hasTel = false; $hasMail = false; $hasWa = false; $social = [];
foreach ($q('//a[@href]') as $a) {
  $h = strtolower($a->getAttribute('href')); $tx = lc(norm($a->textContent));
  if (strpos($h, 'impressum') !== false || strpos($tx, 'impressum') !== false) $hasImp = true;
  if (strpos($h, 'datenschutz') !== false || strpos($tx, 'datenschutz') !== false || strpos($h, 'privacy') !== false) $hasDS = true;
  if (strpos($h, 'tel:') === 0) $hasTel = true;
  if (strpos($h, 'mailto:') === 0) $hasMail = true;
  if (preg_match('#wa\.me|api\.whatsapp|whatsapp://#', $h)) $hasWa = true;
  if (preg_match('#(instagram|facebook|linkedin|youtube|tiktok|xing|pinterest)\.com#', $h, $mm2)) $social[$mm2[1]] = true;
}
$hasForm = count($q('//form')) > 0;
add('trust', $hasImp ? 'ok' : 'bad', 'high', $hasImp ? 'Impressum verlinkt' : 'Impressum nicht gefunden', $hasImp ? 'Ein Link ist vorhanden. Ob die Angaben vollständig sind (Name, Anschrift, Kontakt, Register, Umsatzsteuer-ID), prüft dieser Check nicht.' : 'Geschäftsmäßige Websites brauchen ein leicht erreichbares Impressum (§ 5 DDG). Das Fehlen ist abmahnfähig.', $hasImp ? '' : 'Impressum anlegen und im Fußbereich jeder Seite verlinken.');
add('trust', $hasDS ? 'ok' : 'bad', 'high', $hasDS ? 'Datenschutzerklärung verlinkt' : 'Datenschutzerklärung nicht gefunden', $hasDS ? 'Ein Link ist vorhanden. Den Inhalt prüft dieser Check nicht.' : 'Eine Datenschutzerklärung ist Pflicht, sobald Daten verarbeitet werden, schon bei Server-Protokollen oder einem Formular.', $hasDS ? '' : 'Datenschutzerklärung anlegen (am besten rechtlich geprüft) und im Fußbereich verlinken.');
$contact = $hasTel || $hasForm || $hasMail || $hasWa;
if (!$contact) $caps[] = [70, 'Auf der Startseite gibt es keinen Kontaktweg.'];
add('trust', $contact ? 'ok' : 'bad', 'high', $contact ? 'Kontaktweg auf der Startseite' : 'Kein Kontaktweg auf der Startseite', $contact ? implode(', ', array_filter([$hasTel ? 'Telefon zum Antippen' : '', $hasForm ? 'Formular' : '', $hasMail ? 'E-Mail-Link' : '', $hasWa ? 'WhatsApp' : ''])) . ' gefunden.' : 'Weder Telefonlink, Formular, E-Mail noch WhatsApp. Besucher müssen suchen, und viele gehen.', $contact ? '' : 'Telefon, Formular oder E-Mail gut sichtbar ergänzen.');
add('trust', $hasTel ? 'ok' : 'warn', 'mid', $hasTel ? 'Telefonnummer ist antippbar' : 'Telefonnummer nicht als Link', $hasTel ? 'Auf dem Smartphone genügt ein Tippen zum Anruf.' : 'Mit einem tel:-Link wird aus der Nummer ein Anruf per Tippen. Auf dem Smartphone entscheidet das oft über die Anfrage.', $hasTel ? '' : 'Nummer als Link hinterlegen (tel:+49…).');
$ctaRe = '/(anfrag|angebot|termin|kontakt|anruf|jetzt|beratung|buchen|reservier|kostenlos|sprechen|schreiben|unverbindlich|check|starten|vereinbaren|bestellen|bewerben)/iu';
$ctaTop = 0; $k = 0;
foreach ($q('//a[@href]|//button') as $n) { if ($k++ >= 30) break; if (preg_match($ctaRe, norm($n->textContent))) $ctaTop++; }
add('trust', $ctaTop >= 2 ? 'ok' : ($ctaTop === 1 ? 'warn' : 'bad'), 'high', 'Handlungsaufforderung im oberen Bereich: ' . $ctaTop, $ctaTop >= 2 ? 'Besucher werden früh zur Anfrage geführt.' : 'Die Seite sagt nicht deutlich, was der Besucher als Nächstes tun soll.', $ctaTop >= 2 ? '' : 'Im ersten Bildschirm eine klare Schaltfläche („Termin anfragen“, „Jetzt anrufen“) platzieren.');
// Formulare einzeln bewerten (nicht die Summe aller Formulare der Seite). Nicht sichtbare Formulare (Dialog, hidden) und Suchfelder zählen nicht.
$formStats = [];
foreach ($q('//form[not(ancestor-or-self::*[@hidden or @aria-hidden="true" or self::dialog or contains(translate(@style," ",""),"display:none")]) and not(@role="search")]') as $fm) {
  $fields = 0; $req = 0;
  foreach ((new DOMXPath($fm->ownerDocument))->query('.//input[not(@type="hidden" or @type="submit" or @type="button" or @type="checkbox" or @type="radio" or @type="search") and not(@tabindex="-1")]|.//textarea|.//select', $fm) as $fe) {
    if ($fe->parentNode && preg_match('/(^|\s)(hp|honeypot)(\s|$)/', (string) $fe->parentNode->getAttribute('class'))) continue; // Honigtopf-Feld gegen Spam
    $fields++; if ($fe->hasAttribute('required') || strtolower($fe->getAttribute('aria-required')) === 'true') $req++;
  }
  if ($fields > 0) $formStats[] = ['fields' => $fields, 'req' => $req];
}
if ($formStats) {
  usort($formStats, fn($x, $y) => $y['fields'] <=> $x['fields']);
  $big = $formStats[0]; $nForms = count($formStats); $anyReq = $big['req'] > 0;
  $ft = 'Längstes Formular: ' . $big['fields'] . ' Felder' . ($anyReq ? ', davon ' . $big['req'] . ' Pflichtfelder' : '') . ($nForms > 1 ? ' (' . $nForms . ' Formulare auf der Seite)' : '');
  $isOk = $anyReq ? $big['req'] <= 5 : $big['fields'] <= 6;
  $isBad = $anyReq && $big['req'] > 8;
  add('trust', $isOk ? 'ok' : ($isBad ? 'bad' : 'warn'), 'mid', $ft,
    $isOk ? 'Kurze Formulare werden häufiger ausgefüllt.' : ($anyReq ? 'Viele Pflichtfelder senken erfahrungsgemäß die Zahl der abgeschickten Anfragen.' : 'Je mehr Felder, desto eher brechen Besucher ab. Welche Felder Pflicht sind, ist im Quelltext nicht erkennbar.'),
    $isOk ? '' : 'Pflichtfelder auf Name, Kontakt und Anliegen beschränken, alles Weitere freiwillig lassen oder im Gespräch klären.');
}
add('trust', $social ? 'ok' : 'info', 'low', $social ? 'Social-Profile verlinkt (' . implode(', ', array_keys($social)) . ')' : 'Keine Social-Profile verlinkt', $social ? 'Besucher finden weitere Eindrücke, und die Profile lassen sich als sameAs zuordnen.' : 'Verlinkte Profile stärken Vertrauen und die Zuordnung der Marke.', '');
add('trust', $hasWa ? 'ok' : 'info', 'low', $hasWa ? 'WhatsApp als Kontaktweg' : 'Kein WhatsApp-Kontakt', $hasWa ? 'Viele Kunden schreiben lieber, als anzurufen.' : 'Für viele lokale Betriebe ist WhatsApp ein bequemer Einstieg. Optional.', '');

/**
 * Interne Benachrichtigung über einen durchgeführten Check (ohne Name, ohne IP-Adresse): Adresse, Wert, Bereichswerte und
 * die offenen Punkte (Status, Gewicht) als Gesprächsgrundlage, falls sich der Besucher später meldet. Als E-Mail mit
 * HTML-Ansicht im Markentrix-Design und Text-Alternative. Begrenzung: dieselbe Adresse höchstens einmal je 6 Stunden,
 * insgesamt höchstens 40 Mails je Stunde. Abschalten mit MX_CHECK_NOTIFY=0.
 */
function notify_owner(array $r): void {
  if (getenv('MX_CHECK_NOTIFY') === '0') return;
  $dir = sys_get_temp_dir();
  $now = time();
  $dup = $dir . '/mx-notify-' . hash('sha256', strtolower((string) $r['host'])) . '.txt';
  if (is_file($dup) && @filemtime($dup) > $now - 6 * 3600) return;
  $cnt = $dir . '/mx-notify-count.json';
  $hits = is_file($cnt) ? (json_decode((string) @file_get_contents($cnt), true) ?: []) : [];
  $hits = array_values(array_filter($hits, fn($x) => $now - (int) $x < 3600));
  if (count($hits) >= 40) return;
  $hits[] = $now; @file_put_contents($cnt, json_encode($hits)); @touch($dup);
  require_once __DIR__ . '/mx-mail.php';
  $c = [
    'smtp_host' => getenv('MX_SMTP_HOST') ?: '', 'smtp_port' => (int) (getenv('MX_SMTP_PORT') ?: 465), 'smtp_user' => getenv('MX_SMTP_USER') ?: '',
    'smtp_pass' => getenv('MX_SMTP_PASS') ?: '', 'smtp_security' => getenv('MX_SMTP_SECURITY') ?: '', 'from' => getenv('MX_MAIL_FROM') ?: 'website@markentrix.de',
  ];
  $to = getenv('MX_MAIL_TO') ?: 'info@markentrix.de';
  $h = fn(string $x): string => htmlspecialchars($x, ENT_QUOTES, 'UTF-8');
  $gradeTxt = ['stark' => 'Starke Grundlagen', 'gut' => 'Solide, mit Lücken', 'mittel' => 'Mittelmaß', 'schwach' => 'Deutlicher Rückstand'][$r['grade']] ?? (string) $r['grade'];
  $impactRank = ['high' => 0, 'mid' => 1, 'low' => 2]; $impactTxt = ['high' => 'hoch', 'mid' => 'mittel', 'low' => 'gering'];
  $statusRank = ['bad' => 0, 'warn' => 1]; $statusTxt = ['bad' => 'mangelhaft', 'warn' => 'auffällig'];
  // Offene Punkte je Bereich, wichtigste zuerst
  $open = [];
  foreach ($r['categories'] as $cat) {
    $items = array_values(array_filter($cat['items'], fn($i) => isset($statusRank[$i['status']])));
    usort($items, fn($a, $b) => [$statusRank[$a['status']], $impactRank[$a['impact']] ?? 3] <=> [$statusRank[$b['status']], $impactRank[$b['impact']] ?? 3]);
    $open[] = ['title' => (string) $cat['title'], 'score' => (int) $cat['score'], 'items' => $items];
  }
  $nOpen = 0; $nHigh = 0;
  foreach ($open as $o) foreach ($o['items'] as $i) { $nOpen++; if ($i['impact'] === 'high') $nHigh++; }
  $when = date('d.m.Y, H:i') . ' Uhr';
  // Text
  $T = ["Neuer Website-Check: " . $r['host'], str_repeat('=', 48), '',
        'Adresse   ' . $r['url'], 'Zeitpunkt ' . $when,
        'Wert      ' . $r['score'] . ' von 100 (' . $gradeTxt . ')' . ($r['cap'] ? ', gedeckelt: ' . $r['cap'] : ''),
        'Merkmale  ' . $r['checks'] . ' geprüft: ' . $r['counts']['ok'] . ' in Ordnung, ' . $r['counts']['warn'] . ' auffällig, ' . $r['counts']['bad'] . ' mangelhaft', '',
        'BEREICHSWERTE'];
  foreach ($open as $o) $T[] = '  ' . str_pad((string) $o['score'], 3, ' ', STR_PAD_LEFT) . '  ' . $o['title'] . ' (' . count($o['items']) . ' offen)';
  $T[] = ''; $T[] = 'OFFENE PUNKTE: ' . $nOpen . ', davon ' . $nHigh . ' mit hohem Gewicht';
  foreach ($open as $o) {
    if (!$o['items']) continue;
    $T[] = ''; $T[] = $o['title'];
    foreach ($o['items'] as $i) $T[] = '  - [' . $statusTxt[$i['status']] . ', Gewicht ' . ($impactTxt[$i['impact']] ?? '') . '] ' . $i['title'];
  }
  $T[] = ''; $T[] = 'Der Besucher hat weder Namen noch Kontaktdaten angegeben. Fordert er die Kurzfassung per E-Mail an, kommt eine eigene Mail mit seinen Angaben (Quelle: Website-Check).';
  $T[] = 'Diese Mail enthält weder eine IP-Adresse noch einen Namen.';
  if (!empty($r['ki']['chancen'])) { $T[] = ''; $T[] = 'KI-Potenzial' . (!empty($r['ki']['branche']) ? ' (' . $r['ki']['branche'] . ')' : ' (Branche nicht erkannt)') . ', Reife ' . (int) $r['ki']['reife'] . ' von 100:'; foreach ($r['ki']['chancen'] as $ch) $T[] = '  - ' . $ch['titel'] . ' [' . $ch['paket'] . ']'; }
  $text = implode("\n", $T) . "\n";
  // HTML (Tabellenlayout, Stile inline)
  $col = fn(int $sc): string => $sc >= 80 ? '#045268' : ($sc >= 55 ? '#964F08' : '#B3261E');
  $badge = ['bad' => ['#E0E6E9', '#B3261E'], 'warn' => ['#E0E6E9', '#964F08']];
  $imp = ['high' => ['#0C2128', '#FFFFFF'], 'mid' => ['#E1F0F6', '#0C2128'], 'low' => ['#E1F0F6', '#4E5C5F']];
  $chip = fn(string $label, string $bg, string $fg): string => '<span style="display:inline-block;background:' . $bg . ';color:' . $fg . ';font-size:11px;font-weight:bold;letter-spacing:.04em;text-transform:uppercase;padding:3px 9px;border-radius:999px;white-space:nowrap">' . $h($label) . '</span>';
  $m = '<!doctype html><html lang="de"><body style="margin:0;background:#F4F6F7;font-family:Arial,Helvetica,sans-serif;color:#0C2128"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:22px 10px">'
     . '<table role="presentation" width="640" cellpadding="0" cellspacing="0" style="max-width:640px;width:100%;background:#FFFFFF;border-radius:14px;overflow:hidden">'
     . '<tr><td style="background:#0C2128;padding:20px 26px"><table role="presentation" width="100%" cellpadding="0" cellspacing="0"><tr><td style="color:#FFFFFF;font-size:15px;letter-spacing:.3em;font-weight:bold">MARKENTRIX</td><td align="right" style="color:#045268;font-size:12px;letter-spacing:.12em;font-weight:bold;text-transform:uppercase">Neuer Website-Check</td></tr></table></td></tr>'
     . '<tr><td style="height:4px;background:#C67432;font-size:0;line-height:4px">&nbsp;</td></tr>'
     . '<tr><td style="padding:26px 26px 6px"><p style="margin:0 0 4px;font-size:12px;color:#045268;letter-spacing:.08em;text-transform:uppercase;font-weight:bold">Geprüfte Adresse</p>'
     . '<h1 style="margin:0 0 4px;font-size:24px;line-height:1.25;color:#0C2128"><a href="' . $h((string) $r['url']) . '" style="color:#0C2128;text-decoration:none">' . $h((string) $r['host']) . '</a></h1>'
     . '<p style="margin:0 0 16px;font-size:13px;color:#4E5C5F">' . $h($when) . ' · ' . (int) $r['checks'] . ' Merkmale geprüft</p>'
     . '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;background:#F4F6F7;border:1px solid #E1F0F6;border-radius:12px"><tr><td style="padding:18px 20px;width:120px;vertical-align:top"><div style="font-size:46px;line-height:1;font-weight:bold;color:' . $col((int) $r['score']) . '">' . (int) $r['score'] . '</div><div style="font-size:12px;color:#4E5C5F;margin-top:2px">von 100</div></td>'
     . '<td style="padding:18px 20px 18px 0;vertical-align:top"><div style="font-size:17px;font-weight:bold;color:#0C2128;margin-bottom:10px">' . $h($gradeTxt) . '</div>'
     . $chip((int) $r['counts']['ok'] . ' in Ordnung', '#E1F0F6', '#045268') . ' ' . $chip((int) $r['counts']['warn'] . ' auffällig', '#E0E6E9', '#964F08') . ' ' . $chip((int) $r['counts']['bad'] . ' mangelhaft', '#E0E6E9', '#B3261E')
     . ($r['cap'] ? '<div style="font-size:13px;margin-top:10px;color:#B3261E;font-weight:bold">Gedeckelt wegen: ' . $h((string) $r['cap']) . '</div>' : '') . '</td></tr></table></td></tr>'
     . '<tr><td style="padding:18px 26px 4px"><p style="margin:0 0 10px;font-size:14px;font-weight:bold;color:#0C2128">Bereichswerte</p>';
  foreach ($open as $o) {
    $m .= '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;margin-bottom:11px"><tr><td style="font-size:13px;padding-bottom:4px">' . $h($o['title']) . ($o['items'] ? '<span style="color:#4E5C5F"> · ' . count($o['items']) . ' offen</span>' : '<span style="color:#045268"> · alles in Ordnung</span>') . '</td><td align="right" style="font-size:13px;font-weight:bold;color:#0C2128;white-space:nowrap">' . $o['score'] . ' / 100</td></tr>'
        . '<tr><td colspan="2" style="background:#E1F0F6;border-radius:6px;height:8px;line-height:8px;font-size:0"><div style="width:' . max(2, $o['score']) . '%;background:' . $col($o['score']) . ';height:8px;border-radius:6px">&nbsp;</div></td></tr></table>';
  }
  $m .= '</td></tr><tr><td style="padding:14px 26px 4px"><p style="margin:0;font-size:14px;font-weight:bold;color:#0C2128;border-top:1px solid #E1F0F6;padding-top:16px">Offene Punkte <span style="font-weight:normal;color:#4E5C5F">· ' . $nOpen . ' insgesamt, ' . $nHigh . ' mit hohem Gewicht</span></p></td></tr>';
  foreach ($open as $o) {
    if (!$o['items']) continue;
    $m .= '<tr><td style="padding:10px 26px 0"><p style="margin:0 0 8px;font-size:13px;font-weight:bold;color:#045268;letter-spacing:.04em;text-transform:uppercase">' . $h($o['title']) . '</p>';
    foreach ($o['items'] as $i) {
      $b = $badge[$i['status']]; $g = $imp[$i['impact']] ?? $imp['low'];
      $m .= '<table role="presentation" cellpadding="0" cellspacing="0" style="width:100%;margin-bottom:7px;border:1px solid #E1F0F6;border-left:4px solid ' . $b[1] . ';border-radius:8px"><tr><td style="padding:9px 12px;font-size:14px;color:#0C2128;line-height:1.4">' . $h((string) $i['title'])
          . '<div style="margin-top:6px">' . $chip($statusTxt[$i['status']], $b[0], $b[1]) . ' ' . $chip('Gewicht ' . ($impactTxt[$i['impact']] ?? ''), $g[0], $g[1]) . '</div></td></tr></table>';
    }
    $m .= '</td></tr>';
  }
  $m .= '<tr><td style="padding:18px 26px 26px"><div style="background:#E0E6E9;border:1px solid #E0E6E9;border-radius:12px;padding:16px 18px"><p style="margin:0 0 6px;font-size:14px;font-weight:bold;color:#0C2128">Gesprächsgrundlage</p>'
      . '<p style="margin:0;font-size:13px;line-height:1.55">Der Besucher hat weder Namen noch Kontaktdaten angegeben. Fordert er die Kurzfassung per E-Mail an, kommt eine eigene Mail mit seinen Angaben (Quelle: Website-Check).</p></div></td></tr>'
      . '<tr><td style="background:#F4F6F7;padding:14px 26px;font-size:12px;line-height:1.5;color:#4E5C5F">Diese Mail enthält weder eine IP-Adresse noch einen Namen. Interne Benachrichtigung von markentrix.de.</td></tr>'
      . '</table></td></tr></table></body></html>';
  $subject = '[markentrix.de] Website-Check: ' . $r['host'] . ' (' . $r['score'] . ' von 100)';
  $b = 'mx' . bin2hex(random_bytes(8));
  $body = "--$b\nContent-Type: text/plain; charset=UTF-8\nContent-Transfer-Encoding: base64\n\n" . rtrim(chunk_split(base64_encode($text), 76, "\n")) . "\n"
        . "--$b\nContent-Type: text/html; charset=UTF-8\nContent-Transfer-Encoding: base64\n\n" . rtrim(chunk_split(base64_encode($m), 76, "\n")) . "\n--$b--\n";
  $headers = ['From: =?UTF-8?B?' . base64_encode('Markentrix Website') . '?= <' . $c['from'] . '>', 'MIME-Version: 1.0', 'Content-Type: multipart/alternative; boundary="' . $b . '"', 'X-Mailer: markentrix-website'];
  deliver($c, $to, '=?UTF-8?B?' . base64_encode($subject) . '?=', $body, $headers);
}

// ===== ZUSATZPRÜFUNGEN =====
// Weitere Abrufe und Messungen. Jede Prüfung läuft nur, wenn noch Zeit bleibt (time_left); fehlt die Zeit oder die Antwort,
// entsteht kein Befund, es wird nichts geraten. Alle Abrufe laufen über safe_fetch (nur öffentliche Adressen, begrenzte Größe).
$xBase = $scheme . '://' . $host . (isset($fp['port']) ? ':' . $fp['port'] : '');
$xAbs = function (string $h) use ($docBase): string { return resolve_url($h, $docBase); };
$xSame = function (string $u) use ($bareHost): bool {
  $hh = strtolower((string) parse_url($u, PHP_URL_HOST));
  return $hh !== '' && ($hh === strtolower($bareHost) || substr($hh, -strlen($bareHost) - 1) === '.' . strtolower($bareHost));
};
$xFetch = function (string $u, int $max = 2000, int $to = 4): ?array { return time_left() < 4 ? null : safe_fetch($u, $max, $to); };
$isIpHost = (bool) filter_var($host, FILTER_VALIDATE_IP);
$isNamed = !$isIpHost && strpos($host, '.') !== false;

// -- Verbindung: http → https, mit/ohne www, Zertifikat, Mischinhalte --
if ($https && !$isIpHost && (!isset($fp['port']) || (int) $fp['port'] === 443)) {
  $xr = $xFetch('http://' . $host . '/', 3000, 4);
  if ($xr && !empty($xr['ok'])) {
    $first = (int) ($xr['chain'][0]['status'] ?? 0);
    if (strncasecmp($xr['final'], 'https://', 8) === 0 && $first >= 300 && $first < 400) {
      $perm = in_array($first, [301, 308], true);
      add('tech', $perm ? 'ok' : 'warn', 'mid', $perm ? 'Adressen ohne HTTPS werden dauerhaft umgeleitet' : 'Umleitung auf HTTPS ist nur vorläufig (Status ' . $first . ')',
        $perm ? 'Wer „http://“ eintippt oder einen alten Link nutzt, landet automatisch auf der sicheren Seite.' : 'Suchmaschinen übernehmen die sichere Adresse bei einer vorläufigen Umleitung langsamer.',
        $perm ? '' : 'Die Umleitung von http auf https als dauerhaft (301 oder 308) einrichten.');
    } elseif (strncasecmp($xr['final'], 'http://', 7) === 0 && $xr['status'] < 400) {
      add('tech', 'bad', 'high', 'Die Seite ist auch ohne HTTPS erreichbar', 'Unter „http://“ wird die Seite unverschlüsselt ausgeliefert, ohne Weiterleitung auf die sichere Adresse. Besucher und Suchmaschinen sehen zwei Versionen.',
        'Alle Aufrufe über http dauerhaft (301) auf https umleiten.');
    }
  }
}
if ($isNamed && $host !== 'localhost') {
  $xAlt = stripos($host, 'www.') === 0 ? substr($host, 4) : 'www.' . $host;
  $xr = $xFetch($scheme . '://' . $xAlt . (isset($fp['port']) ? ':' . $fp['port'] : '') . '/', 3000, 4);
  if ($xr && !empty($xr['ok'])) {
    $same = strcasecmp((string) parse_url($xr['final'], PHP_URL_HOST), $host) === 0;
    add('seo', $same ? 'ok' : 'warn', 'mid', $same ? 'Mit und ohne „www“ führt zur selben Seite' : 'Mit und ohne „www“ liefern jeweils eine eigene Seite',
      $same ? 'Eine Adressvariante leitet auf die andere um, es gibt keine doppelte Version.' : 'Dieselbe Seite ist unter zwei Adressen erreichbar. Suchmaschinen müssen sich für eine entscheiden, Bewertungen und Links verteilen sich.',
      $same ? '' : 'Eine Variante festlegen und die andere dauerhaft (301) darauf umleiten.');
  } elseif ($xr && ($xr['error'] ?? '') === 'tls') {
    add('tech', 'warn', 'mid', 'Zertifikatsfehler bei der Adressvariante „' . $xAlt . '“', 'Wer die Seite mit oder ohne „www“ aufruft, bekommt von dieser Variante eine Sicherheitswarnung des Browsers.', 'Das Zertifikat auf beide Varianten ausstellen oder die Variante dauerhaft umleiten.');
  }
}
if ($https && time_left() > 4) {
  $xIp = resolve_public($host);
  $xPort = (int) ($fp['port'] ?? 443);
  $cert = $xIp ? tls_info($host, $xIp, $xPort) : null;
  if ($cert !== null) {
    $d = $cert['days'];
    add('tech', $d < 5 ? 'bad' : ($d < 14 ? 'warn' : 'ok'), $d < 14 ? 'high' : 'low', $d < 0 ? 'Zertifikat ist abgelaufen' : 'Zertifikat noch ' . $d . ' Tage gültig',
      $d < 14 ? 'Läuft das Zertifikat ab, zeigen Browser eine Sicherheitswarnung und Besucher springen ab.' : 'Das Zertifikat ist gültig' . ($cert['issuer'] !== '' ? ' (ausgestellt von ' . $cert['issuer'] . ')' : '') . '.',
      $d < 14 ? 'Automatische Verlängerung beim Hoster prüfen oder das Zertifikat jetzt erneuern.' : '');
  }
}
if ($https) {
  $mixed = ['active' => 0, 'passive' => 0];
  foreach ($q('//script[@src]|//link[@rel="stylesheet" and @href]|//iframe[@src]') as $n) { if (preg_match('#^http://#i', $n->getAttribute($n->hasAttribute('src') ? 'src' : 'href'))) $mixed['active']++; }
  foreach ($q('//img[@src]|//source[@src]|//video[@src]|//audio[@src]') as $n) { if (preg_match('#^http://#i', $n->getAttribute('src'))) $mixed['passive']++; }
  $mt = $mixed['active'] + $mixed['passive'];
  add('tech', $mt === 0 ? 'ok' : ($mixed['active'] > 0 ? 'bad' : 'warn'), 'mid', $mt === 0 ? 'Keine unverschlüsselt geladenen Dateien' : $mt . ' Datei(en) werden unverschlüsselt (http) geladen',
    $mt === 0 ? 'Alle eingebundenen Dateien kommen über HTTPS.' : 'Browser blockieren solche Dateien oder zeigen eine Warnung („Mischinhalt“). Bilder oder Skripte fehlen dann oder die Seite gilt als nicht ganz sicher.',
    $mt === 0 ? '' : 'Alle Adressen von Bildern, Skripten und Stilen auf https umstellen.');
}
// Software-Hinweise in den Antwortkopfzeilen und im Quelltext
$xp = $H['x-powered-by'] ?? ''; $xs = $H['server'] ?? '';
if (preg_match('#PHP/(\d+)\.(\d+)#i', $xp, $m)) {
  $pv = (int) $m[1] * 100 + (int) $m[2];
  add('tech', $pv >= 802 ? 'ok' : 'warn', 'mid', $pv >= 802 ? 'PHP-Version aktuell genug (' . $m[1] . '.' . $m[2] . ')' : 'Veraltete PHP-Version (' . $m[1] . '.' . $m[2] . ')',
    $pv >= 802 ? 'Der Server meldet eine Version, die noch Sicherheitsupdates erhält.' : 'PHP 8.1 und älter erhält keine Sicherheitsupdates mehr. Das erhöht das Risiko, dass die Seite gehackt wird, und kann langsamer sein.',
    $pv >= 802 ? '' : 'Beim Hoster auf PHP 8.3 oder neuer umstellen und Plug-ins und Theme darauf prüfen.');
}
$xgen = $P['q']('//meta[translate(@name,"GENRTO","genrto")="generator"]');
$cms = $xgen ? trim((string) $xgen[0]->getAttribute('content')) : '';
if (preg_match('/\d+\.\d+/', $cms) || preg_match('#(Apache|nginx|Microsoft-IIS)/\d#i', $xs) || preg_match('#/\d+\.\d+#', $xp)) {
  add('tech', 'warn', 'low', 'Die Seite verrät Software-Versionen', 'Version und Software stehen in den Antwortkopfzeilen oder im Quelltext' . ($cms !== '' ? ' (' . cut($cms, 40) . ')' : '') . '. Angreifer suchen gezielt nach bekannten Lücken dieser Versionen.',
    'Versionsangaben beim Hoster oder im CMS ausblenden und das CMS aktuell halten.');
}
// Cookies, die der Server schon beim ersten Aufruf setzt (nur Feststellung, keine rechtliche Bewertung)
$xc = $H['set-cookie'] ?? '';
$ck = [];
if ($xc !== '' && preg_match_all('/(?:^|, )([A-Za-z0-9_\-\.]+)=/', $xc, $mm)) $ck = array_values(array_unique($mm[1]));
if ($ck) {
  add('trust', 'info', 'low', 'Der Server setzt beim ersten Aufruf ' . count($ck) . ' Cookie(s): ' . implode(', ', array_slice($ck, 0, 4)), 'Technisch notwendige Cookies sind in der Regel erlaubt, für alle anderen ist eine Einwilligung nötig. Ob die genannten notwendig sind, kann dieser Check nicht beurteilen.');
} else {
  add('trust', 'ok', 'low', 'Beim ersten Aufruf setzt der Server keine Cookies', 'Die Antwort der Startseite enthält keine Set-Cookie-Kopfzeile. Cookies, die erst per Skript entstehen, erfasst dieser Check nicht.');
}

// -- Dateien: Größe, Komprimierung, Zwischenspeicher (Stichprobe) --
$res = ['css' => [], 'js' => [], 'img' => []];
foreach ($q('//link[@rel="stylesheet" and @href]') as $n) { $u = $xAbs($n->getAttribute('href')); if ($u !== '' && $xSame($u) && count($res['css']) < 2) $res['css'][$u] = true; }
foreach ($q('//script[@src]') as $n) { $u = $xAbs($n->getAttribute('src')); if ($u !== '' && $xSame($u) && count($res['js']) < 2) $res['js'][$u] = true; }
foreach ($q('//img[@src]') as $n) { $u = $xAbs($n->getAttribute('src')); if ($u !== '' && $xSame($u) && !preg_match('/\.svg(\?|$)/i', $u) && count($res['img']) < 3) $res['img'][$u] = true; }
$meas = [];
foreach ($res as $kind => $urls) foreach (array_keys($urls) as $u) {
  $xr = $xFetch($u, 4000, 4);
  if (!$xr || empty($xr['ok']) || $xr['status'] >= 400) continue;
  $hh = $xr['headers']; $cc = strtolower($hh['cache-control'] ?? '');
  $age = preg_match('/max-age=(\d+)/', $cc, $am) ? (int) $am[1] : (isset($hh['expires']) && strtotime($hh['expires']) ? max(0, strtotime($hh['expires']) - time()) : -1);
  $encF = strtolower($hh['content-encoding'] ?? '');
  // Übertragungsgröße: bei komprimierter Auslieferung nicht bekannt, sonst Content-Length oder gelesene Bytes (bei Abbruch mindestens so viel)
  $sizeKnown = $encF === '' ? (isset($hh['content-length']) ? (int) $hh['content-length'] : (int) $xr['bytes']) : -1;
  $sizeMin = $encF === '' ? ($xr['truncated'] ? max($sizeKnown, 4000) : $sizeKnown) : -1;
  $meas[] = ['kind' => $kind, 'url' => $u, 'size' => $kind === 'img' ? (isset($hh['content-length']) ? (int) $hh['content-length'] : -1) : $sizeMin, 'enc' => $encF,
             'age' => $age, 'immutable' => strpos($cc, 'immutable') !== false, 'nostore' => strpos($cc, 'no-store') !== false,
             'reval' => strpos($cc, 'no-cache') !== false || $age === 0, 'valid' => isset($hh['etag']) || isset($hh['last-modified'])];
}
// Komprimierung: nur aus tatsächlichen Content-Encoding-Kopfzeilen; kleine Dateien und unbekannte Größen werden nicht gewertet
$mTextAll = array_values(array_filter($meas, fn($x) => $x['kind'] !== 'img'));
$mPlain = array_values(array_filter($mTextAll, fn($x) => $x['enc'] === '' && $x['size'] >= 3000));
$mComp = array_values(array_filter($mTextAll, fn($x) => $x['enc'] !== ''));
if ($mPlain) {
  add('tech', 'warn', 'mid', 'CSS oder JavaScript werden unkomprimiert übertragen', 'Stichprobe: ' . count($mPlain) . ' von ' . count($mTextAll) . ' Dateien kommen ohne Komprimierung an (Content-Encoding fehlt, Größe ab 3 KB). Das verlängert die Ladezeit, vor allem auf dem Smartphone.', 'Gzip oder Brotli am Server für CSS und JavaScript einschalten.');
} elseif ($mComp) {
  add('tech', 'ok', 'mid', 'CSS und JavaScript werden komprimiert übertragen', 'Stichprobe: ' . count($mComp) . ' von ' . count($mTextAll) . ' Dateien mit Content-Encoding (' . $mComp[0]['enc'] . '); sehr kleine Dateien bleiben unbewertet.');
}
// Browser-Zwischenspeicher: gemessene Cache-Regeln unterscheiden (keine Angabe, Prüfung bei jedem Aufruf, kurz, lang)
if ($meas) {
  $nM = count($meas);
  // Vorrang der Direktiven: no-store (nicht wiederverwendbar) vor no-cache/0 Sekunden (Prüfung bei jeder Nutzung) vor der Speicherdauer; immutable zählt nur mit einer Speicherzeit von mindestens einer Stunde
  $cat = function (array $x): string {
    if ($x['nostore']) return 'store';
    if ($x['reval']) return 'reval';
    if ($x['immutable'] && $x['age'] >= 3600) return 'long';
    if ($x['age'] >= 604800) return 'long';
    if ($x['age'] >= 3600) return 'mid';
    if ($x['age'] > 0) return 'short';
    return 'none';
  };
  $cnt = array_count_values(array_map($cat, $meas));
  $nLong = $cnt['long'] ?? 0; $nMid = $cnt['mid'] ?? 0; $nStore = $cnt['store'] ?? 0; $nReval = $cnt['reval'] ?? 0; $nShort = $cnt['short'] ?? 0; $nNone = $cnt['none'] ?? 0;
  if ($nLong + $nMid >= ceil($nM / 2)) {
    add('tech', 'ok', 'mid', $nLong >= ceil($nM / 2) ? 'Dateien werden lange im Browser zwischengespeichert' : 'Dateien werden im Browser zwischengespeichert (mittlere Dauer)',
      'Stichprobe von ' . $nM . ' Dateien: ' . $nLong . ' mit mindestens einer Woche, ' . $nMid . ' mit einer Stunde bis unter einer Woche Speicherzeit. Wiederkehrende Besucher laden weniger.', $nLong >= ceil($nM / 2) ? '' : '');
  } else {
    $parts = array_filter([$nNone ? $nNone . ' ohne Cache-Angabe' : '', $nReval ? $nReval . ' mit Prüfung bei jedem Aufruf („no-cache“ oder 0 Sekunden)' : '', $nShort ? $nShort . ' mit sehr kurzer Speicherzeit (unter einer Stunde)' : '', $nStore ? $nStore . ' mit „no-store“' : '']);
    $anyValid = count(array_filter($meas, fn($x) => $x['valid'])) > 0;
    add('tech', 'warn', 'low', 'Dateien haben keine oder nur eine sehr kurze Browser-Speicherzeit',
      'Stichprobe von ' . $nM . ' Dateien: ' . implode(', ', $parts) . '. ' . ($anyValid ? 'Wo ETag oder Änderungsdatum vorhanden sind, kann der Browser beim Server nachfragen; das spart Datenmenge, aber nicht die Anfrage.' : 'Wiederkehrende Besucher laden diese Dateien wahrscheinlich erneut.'),
      'Für Bilder, Stile und Skripte eine längere Speicherzeit (Cache-Control: max-age, zum Beispiel mehrere Tage) setzen und Dateinamen bei Änderungen versionieren.');
  }
}
$bigImg = array_values(array_filter($meas, fn($x) => $x['kind'] === 'img' && $x['size'] > 300000));
$imgM = array_filter($meas, fn($x) => $x['kind'] === 'img' && $x['size'] >= 0);
if ($imgM) {
  $maxKb = (int) round(max(array_map(fn($x) => $x['size'], $imgM)) / 1024);
  add('tech', $bigImg ? ($maxKb > 1000 ? 'bad' : 'warn') : 'ok', 'mid', $bigImg ? 'Große Bilddateien (bis ' . $maxKb . ' KB)' : 'Bilddateien der Stichprobe sind schlank',
    $bigImg ? 'Stichprobe: ' . count($bigImg) . ' von ' . count($imgM) . ' Bildern über 300 KB. Große Bilder sind die häufigste Ursache langsamer Seiten, besonders mobil.' : 'Stichprobe: ' . count($imgM) . ' Bilder, das größte ca. ' . $maxKb . ' KB.',
    $bigImg ? 'Bilder in passender Größe exportieren und als WebP oder AVIF ausliefern (Zielwert unter 200 KB).' : '');
}

// -- Interne Links auf der Startseite (Stichprobe) --
$xl = [];
foreach ($q('//a[@href]') as $a) {
  $u = $xAbs($a->getAttribute('href')); if ($u === '' || !$xSame($u)) continue;
  $pp = parse_url($u); $path = (string) ($pp['path'] ?? '/');
  if (preg_match('#\.(pdf|jpe?g|png|webp|gif|zip|docx?|xlsx?|mp4|svg)$#i', $path)) continue;
  $key = $path . (isset($pp['query']) ? '?' . $pp['query'] : '');
  if ($path === '/' || $path === '' || isset($xl[$key])) continue;
  $xl[$key] = strtok($u, '#');
  if (count($xl) >= 8) break;
}
if (count($xl) >= 2) {
  $dead = []; $checked = 0; $err5 = 0;
  foreach ($xl as $u) {
    $xr = $xFetch($u, 1500, 4); if (!$xr) break;
    if (empty($xr['ok'])) { if (($xr['error'] ?? '') === 'timeout' || ($xr['error'] ?? '') === 'tls') continue; $checked++; $dead[] = (string) parse_url($u, PHP_URL_PATH); continue; }
    $checked++;
    if (in_array($xr['status'], [404, 410], true)) $dead[] = (string) parse_url($u, PHP_URL_PATH);
    elseif ($xr['status'] >= 500) $err5++;
  }
  if ($checked >= 2) {
    $bad = count($dead);
    add('seo', $bad === 0 ? ($err5 ? 'warn' : 'ok') : 'bad', 'mid', $bad === 0 ? ($err5 ? $err5 . ' interne Link(s) melden einen Serverfehler' : 'Geprüfte interne Links funktionieren (' . $checked . ')') : $bad . ' von ' . $checked . ' geprüften internen Links führen ins Leere',
      $bad === 0 ? ($err5 ? 'Seiten, die auf Anfragen mit einem Serverfehler antworten, verlieren Besucher und Vertrauen.' : 'Stichprobe der Links auf der Startseite: keine Fehlerseiten.') : 'Beispiele: ' . implode(', ', array_slice($dead, 0, 3)) . '. Tote Links frustrieren Besucher und verschwenden die Aufmerksamkeit von Suchmaschinen.',
      $bad === 0 ? '' : 'Links auf diese Adressen korrigieren oder die Seiten per 301 auf passende Ziele umleiten.');
  }
}
$robotsNamesSitemap = $robotsOk && (bool) preg_match('/^\s*Sitemap:\s*\S+/im', $robots['body']);
if ($robotsNamesSitemap) add('seo', 'ok', 'low', 'Sitemap in der robots.txt genannt', 'Suchmaschinen finden die Sitemap ohne Umweg.');
elseif ($robotsOk && $sitemapOk) add('seo', 'warn', 'low', 'Sitemap nicht in der robots.txt genannt', 'Die Sitemap existiert, wird aber in der robots.txt nicht genannt. Suchmaschinen finden sie dadurch nicht automatisch.', 'Zeile „Sitemap: https://…/sitemap.xml“ in die robots.txt aufnehmen.');

// -- Vertrauen: Impressum und Datenschutzerklärung tatsächlich abrufbar (nur Merkmale, keine rechtliche Prüfung) --
$legal = ['imp' => '', 'ds' => ''];
foreach ($q('//a[@href]') as $a) {
  $hr = trim($a->getAttribute('href')); $lt = lc(norm($a->textContent)); $u = $xAbs($hr); if ($u === '' || !$xSame($u)) continue;
  if ($legal['imp'] === '' && (strpos(strtolower($hr), 'impressum') !== false || strpos($lt, 'impressum') !== false)) $legal['imp'] = $u;
  if ($legal['ds'] === '' && (preg_match('/datenschutz|privacy/i', $hr) || strpos($lt, 'datenschutz') !== false)) $legal['ds'] = $u;
}
$dsText = '';
if ($legal['imp'] !== '' && ($xr = $xFetch($legal['imp'], 400000, 5)) !== null) {
  if (empty($xr['ok']) || $xr['status'] >= 400) {
    add('trust', 'bad', 'high', 'Impressum-Link führt ins Leere', 'Der Link zum Impressum lässt sich nicht öffnen (' . ($xr['status'] ?: 'keine Antwort') . '). Ein fehlendes Impressum ist abmahnfähig.', 'Impressum unter der verlinkten Adresse bereitstellen.');
  } else {
    $pg = parse_page($xr['body']); $tx = $pg['text'];
    $has = ['Anschrift' => (bool) preg_match('/\b\d{5}\s+[A-ZÄÖÜ][a-zäöüß]/u', $tx), 'E-Mail-Adresse' => (bool) preg_match('/[A-Z0-9._%+\-]+(@|\s?\[at\]\s?|\s?\(at\)\s?)[A-Z0-9.\-]+\.[A-Z]{2,}/i', $tx) || (bool) $pg['q']('//a[starts-with(@href,"mailto:")]'),
            'Telefonnummer' => (bool) preg_match('/(\+49|0)[\d\s\/\-\(\)]{7,}\d/', $tx) || (bool) $pg['q']('//a[starts-with(@href,"tel:")]')];
    $n3 = count(array_filter($has)); $miss = array_keys(array_filter($has, fn($v) => !$v));
    add('trust', $n3 === 3 ? 'ok' : 'warn', 'mid', $n3 === 3 ? 'Impressum abrufbar mit Anschrift, E-Mail und Telefon' : 'Im Impressum nicht erkennbar: ' . implode(', ', $miss),
      $n3 === 3 ? 'Die drei häufigsten Pflichtangaben sind erkennbar. Ob das Impressum vollständig und rechtlich ausreichend ist, prüft dieser Check nicht.' : 'Das Impressum muss eine ladungsfähige Anschrift sowie E-Mail-Adresse und eine weitere schnelle Kontaktmöglichkeit nennen. Ob weitere Angaben nötig sind (zum Beispiel Register, USt-IdNr., Aufsicht), hängt von der Branche ab.',
      $n3 === 3 ? '' : 'Das Impressum um die fehlenden Angaben ergänzen und im Zweifel rechtlich prüfen lassen.');
  }
}
if ($legal['ds'] !== '' && ($xr = $xFetch($legal['ds'], 600000, 5)) !== null) {
  if (empty($xr['ok']) || $xr['status'] >= 400) {
    add('trust', 'bad', 'high', 'Link zur Datenschutzerklärung führt ins Leere', 'Der Link lässt sich nicht öffnen (' . ($xr['status'] ?: 'keine Antwort') . ').', 'Datenschutzerklärung unter der verlinkten Adresse bereitstellen.');
  } else {
    $pg = parse_page($xr['body']); $dsText = lc($pg['text']); $w = $pg['words'];
    add('trust', $w >= 400 ? 'ok' : 'warn', 'mid', $w >= 400 ? 'Datenschutzerklärung abrufbar (' . $w . ' Wörter)' : 'Datenschutzerklärung sehr kurz (' . $w . ' Wörter)',
      $w >= 400 ? 'Die Seite ist ausführlich genug, um mehr als einen Platzhalter zu enthalten. Ihren Inhalt prüft dieser Check nicht.' : 'Sehr kurze Erklärungen decken eingesetzte Dienste, Rechte der Betroffenen und Speicherdauern oft nicht ab.',
      $w >= 400 ? '' : 'Die Erklärung auf die tatsächlich eingesetzten Dienste abstimmen (Generator mit anschließender Prüfung oder Beratung).');
    $svc = ['Google Fonts von Google-Servern' => '/google fonts|schriftart|web ?fonts/', 'YouTube-Einbettung' => '/youtube/', 'Google Maps' => '/google maps|kartendienst|maps/', 'Tracking oder Werbedienste' => '/analytics|tag manager|matomo|facebook|meta pixel|tiktok|hotjar|clarity|linkedin|pinterest|etracker|doubleclick|werbe|tracking|statistik|reichweitenmessung/'];
    $notNamed = [];
    foreach (array_keys($privacy) as $kname) if (isset($svc[$kname]) && !preg_match($svc[$kname], $dsText)) $notNamed[] = $kname;
    if ($privacy) add('trust', $notNamed ? 'warn' : 'ok', 'high', $notNamed ? 'Datenschutzerklärung nennt eingebundene Dienste nicht: ' . implode(', ', $notNamed) : 'Datenschutzerklärung erwähnt die eingebundenen Dienste',
      $notNamed ? 'Auf der Startseite werden diese Dienste geladen, die Erklärung nennt sie nach Stichwortsuche nicht. Das ist ein häufiger Anlass für Abmahnungen und Beschwerden.' : 'Zu den erkannten Diensten finden sich Stichworte in der Erklärung. Ob die Texte inhaltlich passen, prüft dieser Check nicht.',
      $notNamed ? 'Die Datenschutzerklärung um die genannten Dienste ergänzen oder die Dienste entfernen.' : '');
  }
}
// -- E-Mail-Absender: SPF und DMARC (nur wenn die Domain Mail empfängt) --
if ($isNamed && function_exists('dns_get_record') && time_left() > 3) {
  $mxr = @dns_get_record($bareHost, DNS_MX);
  if (is_array($mxr) && $mxr) {
    $txt = (array) @dns_get_record($bareHost, DNS_TXT); $dm = (array) @dns_get_record('_dmarc.' . $bareHost, DNS_TXT);
    $spf = false; foreach ($txt as $t) if (stripos((string) ($t['txt'] ?? ''), 'v=spf1') === 0) $spf = true;
    $dmarc = false; foreach ($dm as $t) if (stripos((string) ($t['txt'] ?? ''), 'v=DMARC1') === 0) $dmarc = true;
    $okm = $spf && $dmarc;
    add('trust', $okm ? 'ok' : ($spf || $dmarc ? 'warn' : 'bad'), 'mid', $okm ? 'E-Mail-Absender abgesichert (SPF und DMARC)' : 'E-Mail-Absender nicht vollständig abgesichert: ' . implode(' und ', array_filter([$spf ? '' : 'SPF fehlt', $dmarc ? '' : 'DMARC fehlt'])),
      $okm ? 'Für die Domain sind SPF und DMARC hinterlegt. So landen Mails von dieser Adresse seltener im Spam und sind schwerer zu fälschen.' : 'Ohne diese Einträge landen Mails an Kunden eher im Spam, und Dritte können Ihre Absenderadresse leichter fälschen.',
      $okm ? '' : 'Beim Mail- und DNS-Anbieter SPF und DMARC einrichten lassen (DKIM zusätzlich empfohlen).');
  }
}

// -- Zugänglichkeit: weitere Merkmale --
$hs = []; foreach ($q('//h1|//h2|//h3|//h4|//h5|//h6') as $n) $hs[] = (int) substr($n->nodeName, 1);
$jumps = 0; for ($i = 1; $i < count($hs); $i++) if ($hs[$i] - $hs[$i - 1] > 1) $jumps++;
if (count($hs) >= 3) add('ux', $jumps === 0 ? 'ok' : 'warn', 'low', $jumps === 0 ? 'Überschriften folgen einer sauberen Reihenfolge' : 'Überschriftenebenen werden übersprungen (' . $jumps . 'x)',
  $jumps === 0 ? 'Vorlesehilfen und Suchmaschinen können die Gliederung nachvollziehen.' : 'Zum Beispiel springt die Gliederung von H2 auf H4. Vorlesehilfen und Suchmaschinen verlieren die Struktur.', $jumps === 0 ? '' : 'Überschriften nach Bedeutung in lückenloser Reihenfolge verwenden, nicht nach Schriftgröße.');
add('ux', $skip ? 'ok' : 'info', 'low', $skip ? 'Sprunglink zum Inhalt vorhanden' : 'Kein Sprunglink zum Inhalt erkennbar', $skip ? 'Tastaturnutzer kommen am Menü vorbei direkt zum Inhalt.' : 'Wer nur mit der Tastatur arbeitet, muss sonst bei jeder Seite das gesamte Menü durchlaufen.', $skip ? '' : 'Am Seitenanfang einen Link „Zum Inhalt springen“ einbauen.');
$noTitleFrames = 0; foreach ($q('//iframe') as $n) if (trim($n->getAttribute('title')) === '' && !$n->hasAttribute('aria-label')) $noTitleFrames++;
if ($q('//iframe')) add('ux', $noTitleFrames === 0 ? 'ok' : 'warn', 'low', $noTitleFrames === 0 ? 'Eingebettete Inhalte haben einen Titel' : $noTitleFrames . ' eingebettete Inhalte (iframe) ohne Titel', $noTitleFrames === 0 ? 'Vorlesehilfen können die Einbettungen benennen.' : 'Karten und Videos ohne Titel werden von Vorlesehilfen nur als „Frame“ angesagt.', $noTitleFrames === 0 ? '' : 'Jedem iframe ein title-Attribut geben.');
$btnNoName = 0; foreach ($q('//button') as $n) if (norm($n->textContent) === '' && !$n->hasAttribute('aria-label') && !$n->hasAttribute('aria-labelledby') && !$n->hasAttribute('title')) $btnNoName++;
if ($q('//button')) add('ux', $btnNoName === 0 ? 'ok' : 'warn', 'mid', $btnNoName === 0 ? 'Schaltflächen haben einen Namen' : $btnNoName . ' Schaltfläche(n) ohne Namen', $btnNoName === 0 ? 'Vorlesehilfen können jede Schaltfläche benennen.' : 'Schaltflächen nur mit Symbol werden von Vorlesehilfen als „Schaltfläche“ ohne Zweck angesagt.', $btnNoName === 0 ? '' : 'Jeder Schaltfläche einen Text oder ein aria-label geben.');
$posTab = count($q('//*[@tabindex and number(@tabindex)>0]'));
if ($posTab > 0) add('ux', 'warn', 'low', $posTab . ' Element(e) mit positivem tabindex', 'Positive tabindex-Werte ändern die Tab-Reihenfolge und verwirren Tastaturnutzer.', 'tabindex-Werte über 0 entfernen und die Reihenfolge im Quelltext bestimmen.');
$auto = count($q('//video[@autoplay]|//audio[@autoplay]'));
if ($auto > 0) add('ux', 'warn', 'low', 'Automatisch startende Medien (' . $auto . ')', 'Automatisch startende Videos oder Töne stören, verbrauchen mobile Daten und sind für viele Menschen ein Hindernis.', 'Autoplay entfernen oder stumm schalten und eine Pausentaste anbieten.');
$lm = count($q('//header|//*[@role="banner"]')) > 0 && count($q('//nav|//*[@role="navigation"]')) > 0 && count($q('//footer|//*[@role="contentinfo"]')) > 0;
add('ux', $lm ? 'ok' : 'info', 'low', $lm ? 'Seitenbereiche ausgezeichnet (Kopf, Navigation, Fuß)' : 'Kopf-, Navigations- oder Fußbereich nicht ausgezeichnet', $lm ? 'Vorlesehilfen können zwischen den Bereichen springen.' : 'Mit header, nav und footer können Vorlesehilfen direkt zu den Bereichen springen.', $lm ? '' : 'Die semantischen Elemente header, nav und footer verwenden.');

// ── KI-Potenzial (regelbasiert aus den bereits abgerufenen Seiten, kein weiterer Abruf, keine KI-Anfrage) ──
require_once __DIR__ . '/ki-potenzial.php';
try {
  $navT = []; foreach (array_merge($q('//nav//a'), $q('//header//a'), $q('//*[contains(@class,"menu") or contains(@class,"nav")]//a')) as $a) { $x = norm($a->textContent); if ($x !== '' && mb_strlen($x) < 60) $navT[$x] = true; if (count($navT) >= 80) break; }
  $slugs = []; foreach ($q('//a[@href]') as $a) { $h = (string) $a->getAttribute('href'); if ($h === '' || $h[0] === '#' || preg_match('#^(mailto:|tel:|javascript:)#i', $h)) continue; $pp = parse_url($h); $pth = rawurldecode((string) ($pp['path'] ?? '')); if ($pth !== '' && $pth !== '/') $slugs[preg_replace('/[-_\/.]+/', ' ', $pth)] = true; if (count($slugs) >= 120) break; }
  $alts = []; foreach ($q('//img[@alt]') as $im) { $x = norm((string) $im->getAttribute('alt')); if ($x !== '') $alts[$x] = true; if (count($alts) >= 40) break; }
  $og = []; foreach (['og:title', 'og:description', 'og:site_name', 'twitter:title', 'twitter:description'] as $pr) { $x = trim((string) (($q('//meta[@property="' . $pr . '"]|//meta[@name="' . $pr . '"]')[0] ?? null)?->getAttribute('content') ?? '')); if ($x !== '') $og[] = $x; }
  $ldTxt = []; $kiTypes = [];
  $walk = function ($n) use (&$walk, &$ldTxt, &$kiTypes) { if (!is_array($n)) return; foreach ($n as $k => $v) { if ($k === '@type') { foreach ((array) $v as $tt) if (is_string($tt)) $kiTypes[] = $tt; } elseif (in_array($k, ['name', 'description', 'serviceType', 'knowsAbout', 'keywords', 'slogan', 'alternateName', 'makesOffer', 'itemOffered', 'hasOfferCatalog', 'category', 'industry', 'brand'], true)) { if (is_string($v)) $ldTxt[] = $v; elseif (is_array($v)) { array_walk_recursive($v, function ($z) use (&$ldTxt) { if (is_string($z)) $ldTxt[] = $z; }); } } if (is_array($v)) $walk($v); } };
  foreach ($ldNodes as $n) $walk($n);
  $sig = ['host' => preg_replace('/[-_.]+/', ' ', $bareHost), 'nav' => implode(' ', array_keys($navT)), 'slugs' => implode(' ', array_keys($slugs)), 'alts' => implode(' ', array_keys($alts)), 'og' => implode(' ', $og),
          'ld_text' => implode(' ', array_unique($ldTxt)), 'ld_types' => array_values(array_unique($kiTypes)),
          'sample' => array_values(array_filter($sample, fn($s) => empty($s['bad'])))];
  $ki = ki_potenzial(['title' => $P['title'], 'h1' => $P['h1'], 'h2' => $P['h2'], 'desc' => $P['desc'], 'text' => $P['text'], 'lower' => $lower, 'sig' => $sig,
    'hasTel' => $hasTel, 'hasMail' => $hasMail, 'hasWa' => $hasWa, 'hasForm' => $hasForm, 'hasFaq' => ($hasFaqText || $hasFaqLd),
    'socialCount' => count($social), 'hasEntity' => (bool) $entity, 'viewport' => $P['viewport'], 'https' => $https]);
} catch (Throwable $e) { $ki = null; }

// ── Auswertung ───────────────────────────────────────────────────────────────
$cats = []; $totalW = 0.0; $sum = 0.0; $all = [];
foreach ($CATS as $key => $meta) {
  $list = $items[$key] ?? [];
  $earn = 0.0; $poss = 0.0;
  foreach ($list as $it) {
    if ($it['status'] === 'info') continue;
    $w = $W[$it['impact']] ?? 1.0;
    $poss += $w; $earn += ['ok' => 1.0, 'warn' => 0.4, 'bad' => 0.0][$it['status']] * $w;
  }
  $sc = $poss > 0 ? (int) round($earn / $poss * 100) : 0;
  // Empfehlungen (fix) bleiben im Bericht; öffentlich ausgegeben werden nur die drei wichtigsten offenen Punkte ($top, siehe unten).
  $pub = array_map(fn($i) => ['status' => $i['status'], 'impact' => $i['impact'], 'title' => $i['title'], 'detail' => $i['detail'], 'fix' => $i['fix'] ?? ''], $list);
  $cats[] = ['key' => $key, 'title' => $meta['title'], 'score' => $sc, 'counts' => [
    'ok' => count(array_filter($list, fn($i) => $i['status'] === 'ok')), 'warn' => count(array_filter($list, fn($i) => $i['status'] === 'warn')), 'bad' => count(array_filter($list, fn($i) => $i['status'] === 'bad'))], 'items' => $pub];
  if ($poss > 0) { $totalW += $meta['weight']; $sum += $sc * $meta['weight']; }
  foreach ($list as $it) $all[] = $it + ['cat' => $key, 'catTitle' => $meta['title']];
}
$score = $totalW > 0 ? (int) round($sum / $totalW) : 0;
$capReason = '';
foreach ($caps as [$limit, $why]) { if ($score > $limit) { $score = $limit; $capReason = $why; } }
$counts = ['ok' => count(array_filter($all, fn($i) => $i['status'] === 'ok')), 'warn' => count(array_filter($all, fn($i) => $i['status'] === 'warn')), 'bad' => count(array_filter($all, fn($i) => $i['status'] === 'bad')), 'info' => count(array_filter($all, fn($i) => $i['status'] === 'info'))];
$grade = $score >= 85 ? 'stark' : ($score >= 70 ? 'gut' : ($score >= 50 ? 'mittel' : 'schwach'));
$samplePublic = array_map(fn($s) => ['path' => (string) (parse_url($s['url'], PHP_URL_PATH) ?: '/'), 'ok' => empty($s['bad'])], $sample);
// Die drei wichtigsten offenen Punkte: hohes Gewicht zuerst, dann schlechterer Status, höchstens zwei je Bereich.
// Jeweils mit Beschreibung und Empfehlung, damit der Check schon vor dem Gespräch etwas Konkretes zeigt.
$cand = []; $seq = 0;
foreach ($cats as $c) foreach ($c['items'] as $i) {
  if (!in_array($i['status'], ['bad', 'warn'], true)) continue;
  $cand[] = ['rank' => [['high' => 0, 'mid' => 1, 'low' => 2][$i['impact']] ?? 3, $i['status'] === 'bad' ? 0 : 1, $seq++], 'bereich' => (string) $c['title'],
             'status' => $i['status'], 'impact' => $i['impact'], 'title' => mb_substr((string) $i['title'], 0, 160), 'detail' => mb_substr((string) $i['detail'], 0, 400), 'fix' => mb_substr((string) ($i['fix'] ?? ''), 0, 400)];
}
usort($cand, fn($a, $b) => $a['rank'] <=> $b['rank']);
$top = []; $perCat = [];
foreach ($cand as $c) {
  if (count($top) >= 3) break;
  if (($perCat[$c['bereich']] ?? 0) >= 2) continue;
  $perCat[$c['bereich']] = ($perCat[$c['bereich']] ?? 0) + 1; unset($c['rank']); $top[] = $c;
}
// Bericht für die Zusendung per E-Mail: Ergebnis kurzzeitig im temporären Speicher (Zufalls-Token, ohne Personenbezug), höchstens zwei Stunden
$token = bin2hex(random_bytes(16));
$report = ['host' => $host, 'url' => $finalUrl, 'score' => $score, 'grade' => $grade, 'cap' => $capReason, 'counts' => $counts, 'checks' => count($all) - $counts['info'],
           'categories' => $cats, 'top' => $top, 'sample' => $samplePublic, 'ki' => $ki, 'date' => date('d.m.Y'), 'created' => time()];
// Aufräumen: Ergebnisse nach zwei Stunden, Zähldateien der Ratenbegrenzung (gehashte IP) nach Ablauf ihres Zeitfensters löschen
// Das Aufräumen darf den Check nie scheitern lassen (auf manchen Servern, z. B. mit musl-libc, gibt es GLOB_BRACE nicht: deshalb keine Klammer-Muster, je Dateityp ein eigener Aufruf)
try {
  foreach ((array) glob(sys_get_temp_dir() . '/mx-report-*.json') as $old) { if (@filemtime($old) < time() - 7200) @unlink($old); }
  foreach ((array) glob(sys_get_temp_dir() . '/mx-check-*.json') as $old) { if (@filemtime($old) < time() - (RATE_WINDOW + 60)) @unlink($old); } // IP-Zähler: zehn Minuten
  foreach ((array) glob(sys_get_temp_dir() . '/mx-psi-*.json', GLOB_BRACE) as $old) { // Messung: die globale Stundendatei gilt eine Stunde, die IP-Zähler zehn Minuten
    $keep = basename($old) === 'mx-psi-global.json' ? 3600 + 60 : RATE_WINDOW + 60;
    if (@filemtime($old) < time() - $keep) @unlink($old);
  }
} catch (Throwable $e) { /* Aufräumen ist nachrangig */ }
@file_put_contents(sys_get_temp_dir() . '/mx-report-' . $token . '.json', json_encode($report, JSON_UNESCAPED_UNICODE));
// Öffentliche Kurzfassung: Zähler je Bereich, was bereits in Ordnung ist und die drei wichtigsten offenen Punkte ('top'); alle weiteren Befunde bleiben im internen Bericht
$pubCats = array_map(function ($c) {
  $open = array_values(array_filter($c['items'], fn($i) => in_array($i['status'], ['warn', 'bad'], true)));
  $good = array_values(array_filter($c['items'], fn($i) => $i['status'] === 'ok'));
  return [
    'key' => $c['key'], 'title' => $c['title'], 'score' => $c['score'], 'counts' => $c['counts'],
    'open' => count($open), 'open_high' => count(array_filter($open, fn($i) => $i['impact'] === 'high')),
    'good' => array_map(fn($i) => $i['title'], array_slice($good, 0, 4)),
  ];
}, $cats);
$response = [
  'ok' => true, 'token' => $token, 'url' => $finalUrl, 'host' => $host, 'status' => $status, 'score' => $score, 'grade' => $grade, 'cap' => $capReason,
  'counts' => $counts, 'categories' => $pubCats, 'top' => $top, 'sample' => $samplePublic, 'ki' => $ki, 'checks' => count($all) - $counts['info'],
  'seconds' => round(microtime(true) - $T0, 1),
  'messung' => (string) (getenv('MX_PSI_KEY') ?: '') !== '', // Schaltfläche „Ladezeit messen“ nur, wenn der Server dafür freigeschaltet ist (siehe messung.php)
];
http_response_code(200);
echo json_encode($response, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
// Antwort zuerst ausliefern, dann die interne Benachrichtigung senden (der Besucher wartet nicht auf den Mailversand)
if (function_exists('fastcgi_finish_request')) { fastcgi_finish_request(); }
try { notify_owner($report); } catch (Throwable $e) { /* Benachrichtigung darf den Check nie stören */ }
exit;

