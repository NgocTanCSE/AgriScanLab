<?php
/**
 * AgriScan Lab — model service client.
 *
 * The lab model is a separate Python service (model_service/).  This file keeps
 * the PHP side tiny: one POST /predict, one GET /health, one GET /models.
 * It intentionally returns the same prediction shape as ai.php so the app can
 * use either the Cloudflare LLM or the local trained model.
 */

require_once __DIR__ . '/../config.php';
require_once __DIR__ . '/ai.php';

function labModelBase(): string {
    $base = getenv('LAB_MODEL_URL') ?: '';
    if ($base === '') {
        // Legacy fallback: if AI_ENDPOINT points at a self-hosted worker with
        // /predict, use its origin.  For the lab compose file LAB_MODEL_URL is
        // set explicitly to http://lab-model:8000.
        $legacy = getenv('AI_ENDPOINT') ?: '';
        if ($legacy !== '') {
            $base = preg_replace('#/predict/?$#', '', $legacy);
        }
    }
    return rtrim($base, '/');
}

function labModelName(): string {
    return getenv('LAB_MODEL_NAME') ?: 'hsv_svm_rice';
}

/**
 * Minimal JSON HTTP client. Returns [ok, data, error].
 */
function labHttpJson(string $method, string $url, ?array $payload = null, int $timeout = 30): array {
    $headers = ['Content-Type: application/json', 'Accept: application/json'];
    $opts = [
        'http' => [
            'method'        => $method,
            'header'        => implode("\r\n", $headers) . "\r\n",
            'timeout'       => $timeout,
            'ignore_errors' => true,
        ],
    ];
    if ($payload !== null) {
        $opts['http']['content'] = json_encode($payload, JSON_UNESCAPED_UNICODE);
    }
    $ctx = stream_context_create($opts);
    $resp = @file_get_contents($url, false, $ctx);
    if ($resp === false) {
        return [false, null, 'Không kết nối được model service.'];
    }
    $data = json_decode($resp, true);
    if (!is_array($data)) {
        return [false, null, 'Model service trả về không phải JSON.'];
    }
    if (isset($data['detail'])) {
        return [false, $data, is_string($data['detail']) ? $data['detail'] : 'Model service báo lỗi.'];
    }
    return [true, $data, null];
}

function labServiceHealth(): array {
    $base = labModelBase();
    if ($base === '') {
        return ['ok' => false, 'error' => 'Chưa cấu hình LAB_MODEL_URL.'];
    }
    [$ok, $data, $err] = labHttpJson('GET', $base . '/health', null, 5);
    return $ok
        ? ['ok' => true, 'health' => $data, 'error' => null]
        : ['ok' => false, 'health' => null, 'error' => $err];
}

function labServiceModels(): array {
    $base = labModelBase();
    if ($base === '') {
        return ['ok' => false, 'models' => [], 'error' => 'Chưa cấu hình LAB_MODEL_URL.'];
    }
    [$ok, $data, $err] = labHttpJson('GET', $base . '/models', null, 10);
    if (!$ok) return ['ok' => false, 'models' => [], 'error' => $err];
    return ['ok' => true, 'models' => $data['models'] ?? [], 'error' => null];
}

/**
 * Diagnose one image with the local trained model.
 * Returns the same shape as aiDiagnose(): ['ok','prediction','error'].
 */
function labPredict(string $imageDataUrl, ?array $cropHint = null, ?string $modelName = null): array {
    $base = labModelBase();
    if ($base === '') {
        return ['ok' => false, 'prediction' => null, 'error' => 'Chưa cấu hình LAB_MODEL_URL.'];
    }
    $payload = [
        'image' => $imageDataUrl,
        'crop'  => $cropHint['slug'] ?? '',
        'model' => $modelName ?: labModelName(),
    ];
    [$ok, $data, $err] = labHttpJson('POST', $base . '/predict', $payload, 30);
    if (!$ok || !is_array($data) || empty($data['disease'])) {
        return ['ok' => false, 'prediction' => null, 'error' => $err ?: 'Model service không trả về chẩn đoán.'];
    }

    $pred = normalizePrediction($data);
    // The lab service already returns 0-100 scores.  normalizePrediction() is
    // written for LLM replies that may use 0-1 fractions, so it would multiply
    // a 0.1% score by 100.  Restore the raw 0-100 values here.
    $pred['confidence'] = round(min(100.0, max(0.0, (float) ($data['confidence'] ?? 0))), 1);
    $topk = [];
    foreach (array_slice(is_array($data['topk'] ?? null) ? $data['topk'] : [], 0, 5) as $t) {
        if (!is_array($t)) continue;
        $topk[] = [
            'label'         => (string) ($t['label'] ?? ''),
            'display_label' => (string) ($t['display_label'] ?? $t['label'] ?? ''),
            'score'         => round(min(100.0, max(0.0, (float) ($t['score'] ?? 0))), 1),
        ];
    }
    $pred['topk'] = $topk;
    // Keep provenance fields that normalizePrediction does not know about.
    $pred['model_name']    = (string) ($data['model_name'] ?? labModelName());
    $pred['model_version'] = (string) ($data['model_version'] ?? (getenv('LAB_MODEL_VERSION') ?: '0.1.0'));
    $pred['latency_ms']    = (int) ($data['latency_ms'] ?? 0);
    return ['ok' => true, 'prediction' => $pred, 'error' => null];
}
