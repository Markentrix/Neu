<?php
$p = parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH);
if ($p === '/sub/index.html' || $p === '/sub/') {
  header('Content-Type: text/html; charset=utf-8');
  echo '<!doctype html><html lang="de"><head><title>Unterseite Elektro Celle: Leistungen und Notdienst</title><meta name="description" content="Beschreibung."><meta name="viewport" content="width=device-width"><link rel="stylesheet" href="app.css"><script src="small.js" defer></script></head><body><main><h1>Elektro Celle</h1><a href="kontakt.html">Kontakt</a> <a href="../oben.html">Oben</a> <a href="/abs.html">Abs</a> <a href="leistung/strom.html">Strom</a>
  <form><input name=a required><input name=b required><input name=c></form>
  <form><input name=d><input name=e><input name=f></form>
  <dialog><form><input name=1><input name=2><input name=3><input name=4><input name=5><input name=6><input name=7><input name=8><input name=9></form></dialog>
  <p>' . str_repeat('Text zum Auffüllen der Seite. ', 40) . '</p></main></body></html>';
  return true;
}
// Widersprüchliche und eindeutige Cache-Direktiven (V5): Seiten /p3.html und /p5.html nur Widersprüche (je zwei Dateien, so viele wie die Stichprobe prüft), /p4.html nur saubere lange Speicherung
if ($p === '/p3.html') { header('Content-Type: text/html'); echo '<html lang="de"><head><title>Seite</title><link rel="stylesheet" href="/c/nostore.css"><link rel="stylesheet" href="/c/nocache.css"></head><body></body></html>'; return true; }
if ($p === '/p5.html') { header('Content-Type: text/html'); echo '<html lang="de"><head><title>Seite</title><link rel="stylesheet" href="/c/zero.css"><link rel="stylesheet" href="/c/immnc.css"></head><body></body></html>'; return true; }
if ($p === '/p4.html') { header('Content-Type: text/html'); echo '<html lang="de"><head><title>Seite</title><link rel="stylesheet" href="/c/long1.css"><link rel="stylesheet" href="/c/long2.css"></head><body></body></html>'; return true; }
$cm = ['/c/nostore.css' => ['Cache-Control: no-store, max-age=86400'], '/c/nocache.css' => ['Cache-Control: no-cache, max-age=86400', 'ETag: "a"'], '/c/zero.css' => ['Cache-Control: max-age=0', 'ETag: "b"'],
       '/c/immnc.css' => ['Cache-Control: immutable, no-cache, max-age=31536000'], '/c/long1.css' => ['Cache-Control: public, max-age=31536000, immutable'], '/c/long2.css' => ['Cache-Control: public, max-age=2592000']];
if (isset($cm[$p])) { header('Content-Type: text/css'); foreach ($cm[$p] as $x) header($x); ob_start('ob_gzhandler'); echo str_repeat('a{color:red}', 600); return true; }
if ($p === '/p2.html') { header('Content-Type: text/html'); echo '<html lang="de"><head><title>Seite</title><base href="/sub/"><link rel="stylesheet" href="plain.css"></head><body><a href="kontakt.html">K</a><a href="kontakt.html?x=1">K2</a><a href="nix.html">tot</a></body></html>'; return true; }
if ($p === '/sub/plain.css') { header('Content-Type: text/css'); header('Cache-Control: no-cache'); header('ETag: "x"'); echo str_repeat('a{color:red}', 600); return true; }
if ($p === '/sub/app.css') { header('Content-Type: text/css'); header('Cache-Control: public, max-age=3600'); ob_start('ob_gzhandler'); echo str_repeat('a{color:red}', 600); return true; }
if ($p === '/sub/small.js') { header('Content-Type: application/javascript'); echo 'var a=1;'; return true; }
if (in_array($p, ['/sub/kontakt.html','/oben.html','/abs.html','/sub/leistung/strom.html'])) { header('Content-Type: text/html'); echo '<html><title>ok</title></html>'; return true; }
if ($p === '/robots.txt' || $p === '/sitemap.xml') { http_response_code(404); return true; }
http_response_code(404); echo 'nf'; return true;
