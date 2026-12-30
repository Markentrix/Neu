<?php
// Router für `php -S` im Test: liefert dist/ wie der Caddy-Server (Dateien, .html ohne Endung, index.html), PHP nur für die freigegebenen Endpunkte.
$root = getenv('MX_TEST_DIST') ?: __DIR__ . '/../../../dist';
$path = rawurldecode((string) parse_url($_SERVER['REQUEST_URI'] ?? '/', PHP_URL_PATH));
if (strpos($path, '..') !== false) { http_response_code(400); exit; }
$allowed = ['/api/anfrage.php', '/api/check.php', '/api/bewertungen.php', '/api/messung.php'];
if (substr($path, -4) === '.php' && !in_array($path, $allowed, true)) { http_response_code(404); echo 'nicht gefunden'; exit; }
$f = $root . $path;
if (is_file($f)) {
  if (substr($f, -4) === '.php') { chdir(dirname($f)); require $f; return true; }
  return false;
}
foreach ([$path . '.html', rtrim($path, '/') . '/index.html'] as $try) {
  if (is_file($root . $try)) { header('Content-Type: text/html; charset=utf-8'); readfile($root . $try); return true; }
}
http_response_code(404); header('Content-Type: text/html; charset=utf-8');
echo is_file($root . '/404.html') ? file_get_contents($root . '/404.html') : 'nicht gefunden';
