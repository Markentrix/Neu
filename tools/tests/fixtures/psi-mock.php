<?php
header('Content-Type: application/json');
if (($_SERVER['HTTP_X_GOOG_API_KEY'] ?? '') !== 'testkey') { http_response_code(403); echo '{"error":{"code":403,"message":"API key not valid"}}'; return; }
$u = $_GET['url'] ?? '';
if (strpos($u, 'quota') !== false) { http_response_code(429); echo '{"error":{"code":429,"message":"Quota exceeded"}}'; return; }
if (strpos($u, 'target') !== false) { http_response_code(500); echo '{"error":{"code":500,"message":"Lighthouse returned error: FAILED_DOCUMENT_REQUEST. Lighthouse was unable to reliably load the page you requested."}}'; return; }
if (strpos($u, 'runtime') !== false) { echo json_encode(['lighthouseResult'=>['runtimeError'=>['code'=>'FAILED_DOCUMENT_REQUEST'],'categories'=>new stdClass,'audits'=>new stdClass]]); return; }
echo json_encode(['lighthouseResult'=>['categories'=>['performance'=>['score'=>0.62]],'audits'=>['largest-contentful-paint'=>['numericValue'=>4600,'displayValue'=>'4,6 s']]]]);
