<?php
/**
 * Markentrix · Übergabe einer Website-Check-Berichtsanfrage an das Portal-CRM (portal.markentrix.de).
 *
 * Nutzt die öffentliche Lead-Schnittstelle des Portals, dieselbe wie die Seiten unter /f/<Kennung>:
 *   POST {portal_url}/api/public/funnel/<Kennung>   (JSON, kein Schlüssel)
 *   Felder: name, firma, email, telefon, website, einwilligung (true), ref, utm {utm_source, utm_medium, utm_campaign, …}, zweitfeld (Lockfeld, leer)
 * Das Portal verlangt bei jedem POST den Kopf „X-MK: 1“ (Schutz vor fremden Aufrufen), sonst antwortet es mit 403 „Ungültige Anfrage.“.
 * Welche Quelle im Portal erscheint, bestimmt die Kampagne mit dieser Kennung (Einstellung im Portal-Admin).
 *
 * Regeln:
 *   - Aufruf nur nach erfolgreichem Mailversand und nur für die Quelle „Website-Check“ (Berichtsanfrage), nie für andere Formulare.
 *   - utm_* kommen nur dann in $clean, wenn der Besucher der Statistik zugestimmt hat (site.js, campaign()). Hier wird nichts nachgetragen.
 *   - Die Einwilligung wird nur weitergegeben, wenn das Formular sie bestätigt hat (einwilligung = ja).
 *   - Fehler im Portal blockieren den Besucher nie; das Ergebnis steht als Text im Protokoll („portal“) und die Mail an das Postfach ist der Rückfall.
 *
 * Kennungen: Anzeigen (utm_source=google und utm_medium=cpc) → MX_PORTAL_FUNNEL_ADS, sonst MX_PORTAL_FUNNEL_CHECK.
 * Gibt es die Anzeigen-Kampagne im Portal noch nicht (HTTP 404), geht der Lead in die Kampagne MX_PORTAL_FUNNEL_CHECK, die utm-Werte bleiben dabei erhalten.
 * MX_PORTAL_URL leer = Übergabe aus.
 */
declare(strict_types=1);

/** @return array{0:string,1:string} [Kennung der Kampagne, Grund] */
function mx_portal_pick_funnel(array $cfg, array $clean): array {
  $src = strtolower(trim((string) ($clean['utm_source'] ?? '')));
  $med = strtolower(trim((string) ($clean['utm_medium'] ?? '')));
  if ($src === 'google' && $med === 'cpc' && $cfg['portal_funnel_ads'] !== '') return [$cfg['portal_funnel_ads'], 'google_ads'];
  return [$cfg['portal_funnel_check'], 'website_check'];
}

/** Adresse der geprüften Website: aus dem Bericht, sonst aus „host (nn von 100)“ des Formulars. */
function mx_portal_website(?array $report, array $clean): ?string {
  $h = '';
  if ($report && !empty($report['host'])) $h = (string) $report['host'];
  elseif (!empty($clean['website_check'])) $h = trim((string) preg_replace('/\s*\(\d+ von 100\)\s*$/u', '', (string) $clean['website_check']));
  $h = mb_substr($h, 0, 300);
  return $h !== '' ? $h : null;
}

/** Eine Anfrage an die Portal-Kampagne senden. @return array{0:int,1:string} [HTTP-Status oder 0, Kurztext der Antwort] */
function mx_portal_post(string $url, array $body): array {
  $json = json_encode($body, JSON_UNESCAPED_UNICODE);
  $ch = curl_init($url);
  curl_setopt_array($ch, [
    CURLOPT_POST => true,
    CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'Accept: application/json', 'X-MK: 1', 'User-Agent: markentrix-website/1.0'],
    CURLOPT_POSTFIELDS => $json,
    CURLOPT_RETURNTRANSFER => true,
    CURLOPT_CONNECTTIMEOUT => 3,
    CURLOPT_TIMEOUT => 6,
  ]);
  $res = curl_exec($ch);
  $http = (int) curl_getinfo($ch, CURLINFO_RESPONSE_CODE);
  $err = curl_errno($ch) ? curl_error($ch) : '';
  curl_close($ch);
  if ($res === false) return [0, mb_substr($err !== '' ? $err : 'keine Antwort', 0, 120)];
  return [$http, mb_substr(preg_replace('/\s+/', ' ', (string) $res), 0, 160)];
}

/**
 * Legt für eine Berichtsanfrage des Website-Checks einen Lead im Portal an.
 * @return string Protokolltext, z. B. „ok google_ads website-check 200“ oder „fehler website_check 422 …“
 */
function mx_portal_lead(array $cfg, array $clean, ?array $report, string $name, string $email): string {
  if ($cfg['portal_url'] === '') return 'aus';
  if (!function_exists('curl_init')) return 'fehler curl fehlt';
  if (($clean['einwilligung'] ?? '') !== 'ja') return 'nicht gesendet: keine Einwilligung';
  [$slug, $quelle] = mx_portal_pick_funnel($cfg, $clean);

  $utm = [];
  foreach (['utm_source', 'utm_medium', 'utm_campaign', 'utm_referrer'] as $k) {
    if (isset($clean[$k]) && $clean[$k] !== '') $utm[$k] = mb_substr((string) $clean[$k], 0, 100);
  }
  $tel = trim((string) ($clean['tel'] ?? ''));
  $body = [
    // Das Portal verlangt einen Namen; das Formular des Website-Checks macht ihn freiwillig. Ohne Namen steht eine neutrale Bezeichnung statt einer erfundenen Person.
    'name' => $name !== '' ? mb_substr($name, 0, 200) : 'Ohne Namen (Website-Check)',
    'firma' => ($clean['firma'] ?? '') !== '' ? mb_substr((string) $clean['firma'], 0, 200) : null,
    'email' => $email,
    'telefon' => $tel !== '' ? mb_substr($tel, 0, 60) : null,
    'website' => mx_portal_website($report, $clean),
    'einwilligung' => true,
    'ref' => null,
    'utm' => (object) $utm,
    'zweitfeld' => null,
  ];
  $base = rtrim($cfg['portal_url'], '/') . '/api/public/funnel/';
  [$http, $txt] = mx_portal_post($base . rawurlencode($slug), $body);
  if ($http === 404 && $slug !== $cfg['portal_funnel_check']) { // Anzeigen-Kampagne im Portal noch nicht angelegt
    $first = $slug;
    $slug = $cfg['portal_funnel_check'];
    [$http, $txt] = mx_portal_post($base . rawurlencode($slug), $body);
    $quelle .= ' (Ersatz für ' . $first . ')';
  }
  if ($http >= 200 && $http < 300) return 'ok ' . $quelle . ' ' . $slug . ' ' . $http;
  return 'fehler ' . $quelle . ' ' . $slug . ' ' . $http . ' ' . $txt;
}
