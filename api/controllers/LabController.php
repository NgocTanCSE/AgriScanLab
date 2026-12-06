<?php
/**
 * AgriScan Lab — controller for the topic-15 workflow.
 *
 * Endpoints (all under /lab):
 *   GET  /lab/health
 *   GET  /lab/models
 *   GET  /lab/stats
 *   GET  /lab/captures?orchard_id=&label=&limit=&offset=
 *   POST /lab/captures          { image, crop, orchard_id, plant_id, leaf_id,
 *                                 label, severity, notes, gps_lat, gps_lon,
 *                                 captured_at, device, annotator, label_source }
 *   POST /lab/predict           { image, crop, model, capture_id? }
 *   GET  /lab/export.csv
 *   DELETE /lab/captures/{id}
 */

require_once __DIR__ . '/../services/database.php';
require_once __DIR__ . '/../services/schema.php';
require_once __DIR__ . '/../services/lab_ai.php';

class LabController {
    private const LABELS = [
        'bacterial_blight', 'blast', 'brown_spot', 'tungro',
        'healthy', 'uncertain',
    ];

    public function handle($method, $target) {
        global $pdo;
        $pdo = requireDb();
        ensureLabSchema($pdo);

        if ($method === 'GET') {
            if ($target === 'lab/health') { $this->health(); return; }
            if ($target === 'lab/models') { $this->models(); return; }
            if ($target === 'lab/stats') { $this->stats(); return; }
            if ($target === 'lab/captures') { $this->listCaptures(); return; }
            if ($target === 'lab/export.csv') { $this->exportCsv(); return; }
        }

        if ($method === 'POST') {
            if ($target === 'lab/captures') { $this->createCapture(); return; }
            if ($target === 'lab/predict') { $this->predict(); return; }
        }

        if ($method === 'DELETE' && preg_match('#^lab/captures/([A-Za-z0-9_\-]+)$#', $target, $m)) {
            $this->deleteCapture($m[1]);
            return;
        }

        sendJson(['error' => 'not found'], 404);
    }

    private function health() {
        global $pdo;
        $captures = 0;
        $orchards = 0;
        try {
            $captures = (int) $pdo->query("SELECT count(*) FROM lab_captures")->fetchColumn();
            $orchards = (int) $pdo->query("SELECT count(DISTINCT orchard_id) FROM lab_captures")->fetchColumn();
        } catch (Throwable $e) {
            // bảng vừa tạo, bỏ qua
        }
        $svc = labServiceHealth();
        $models = labServiceModels();
        sendJson([
            'status'        => $svc['ok'] ? 'ok' : 'degraded',
            'db'            => true,
            'captures'      => $captures,
            'orchards'      => $orchards,
            'model_service' => $svc,
            'models'        => $models['models'] ?? [],
            'time'          => date('c'),
        ]);
    }

    private function models() {
        $svc = labServiceModels();
        sendJson([
            'models' => $svc['models'] ?? [],
            'error'  => $svc['error'] ?? null,
        ], $svc['ok'] ? 200 : 503);
    }

    private function stats() {
        global $pdo;
        $byOrchard = $pdo->query(
            "SELECT orchard_id, count(*) AS n FROM lab_captures
             GROUP BY orchard_id ORDER BY n DESC"
        )->fetchAll();
        $byLabel = $pdo->query(
            "SELECT label, count(*) AS n FROM lab_captures
             GROUP BY label ORDER BY n DESC"
        )->fetchAll();
        $byPrediction = $pdo->query(
            "SELECT model_name, label, count(*) AS n FROM lab_predictions
             GROUP BY model_name, label ORDER BY n DESC"
        )->fetchAll();
        // Agreement between the latest prediction and the expert label.
        $agreement = ['n' => 0, 'correct' => 0, 'accuracy' => null];
        try {
            $row = $pdo->query(
                "SELECT count(*) AS n,
                        sum(CASE WHEN p.label = c.label THEN 1 ELSE 0 END) AS correct
                 FROM lab_captures c
                 JOIN LATERAL (
                     SELECT label FROM lab_predictions
                     WHERE capture_id = c.id
                     ORDER BY created_at DESC LIMIT 1
                 ) p ON TRUE
                 WHERE c.label <> 'uncertain'"
            )->fetch();
            if ($row && (int) $row['n'] > 0) {
                $agreement = [
                    'n'        => (int) $row['n'],
                    'correct'  => (int) $row['correct'],
                    'accuracy' => round((int) $row['correct'] / (int) $row['n'], 4),
                ];
            }
        } catch (Throwable $e) {
            // bảng chưa có dữ liệu
        }
        sendJson([
            'by_orchard'    => $byOrchard,
            'by_label'      => $byLabel,
            'by_prediction' => $byPrediction,
            'agreement'     => $agreement,
        ]);
    }

    private function listCaptures() {
        global $pdo;
        $limit = max(1, min(500, (int) ($_GET['limit'] ?? 100)));
        $offset = max(0, (int) ($_GET['offset'] ?? 0));
        $where = [];
        $args = [];
        if (($orchard = trim((string) ($_GET['orchard_id'] ?? ''))) !== '') {
            $where[] = 'c.orchard_id = ?';
            $args[] = $orchard;
        }
        if (($label = trim((string) ($_GET['label'] ?? ''))) !== '') {
            $where[] = 'c.label = ?';
            $args[] = $label;
        }
        $sqlWhere = $where ? ('WHERE ' . implode(' AND ', $where)) : '';
        $totalStmt = $pdo->prepare("SELECT count(*) FROM lab_captures c $sqlWhere");
        $totalStmt->execute($args);
        $total = (int) $totalStmt->fetchColumn();

        $sql = "SELECT c.*,
                       p.label AS pred_label, p.confidence AS pred_confidence,
                       p.model_name AS pred_model, p.version AS pred_version,
                       p.topk AS pred_topk, p.latency_ms AS pred_latency
                FROM lab_captures c
                LEFT JOIN LATERAL (
                    SELECT label, confidence, model_name, version, topk, latency_ms
                    FROM lab_predictions
                    WHERE capture_id = c.id
                    ORDER BY created_at DESC
                    LIMIT 1
                ) p ON TRUE
                $sqlWhere
                ORDER BY c.created_at DESC
                LIMIT $limit OFFSET $offset";
        $stmt = $pdo->prepare($sql);
        $stmt->execute($args);
        $rows = array_map([$this, 'mapCapture'], $stmt->fetchAll());
        sendJson(['captures' => $rows, 'total' => $total, 'limit' => $limit, 'offset' => $offset]);
    }

    private function createCapture() {
        global $pdo;
        $body = $this->jsonBody();

        $image = trim((string) ($body['image'] ?? ''));
        if ($image === '') {
            sendJson(['error' => 'missing_image', 'message' => 'Thiếu dữ liệu ảnh.'], 400);
        }

        $label = strtolower(trim((string) ($body['label'] ?? 'uncertain')));
        if (!in_array($label, self::LABELS, true)) {
            sendJson(['error' => 'invalid_label', 'message' => 'Nhãn không hợp lệ.'], 400);
        }
        $crop = strtolower(trim((string) ($body['crop'] ?? 'rice'))) ?: 'rice';
        $orchard = trim((string) ($body['orchard_id'] ?? 'unknown')) ?: 'unknown';
        $plant = trim((string) ($body['plant_id'] ?? ''));
        $leaf = trim((string) ($body['leaf_id'] ?? ''));
        $notes = trim((string) ($body['notes'] ?? ''));
        $severity = strtolower(trim((string) ($body['severity'] ?? 'unknown'))) ?: 'unknown';
        $device = trim((string) ($body['device'] ?? ''));
        $annotator = trim((string) ($body['annotator'] ?? ''));
        $labelSource = trim((string) ($body['label_source'] ?? 'expert')) ?: 'expert';

        $gpsLat = isset($body['gps_lat']) && $body['gps_lat'] !== '' ? (float) $body['gps_lat'] : null;
        $gpsLon = isset($body['gps_lon']) && $body['gps_lon'] !== '' ? (float) $body['gps_lon'] : null;
        if ($gpsLat !== null && ($gpsLat < -90 || $gpsLat > 90)) $gpsLat = null;
        if ($gpsLon !== null && ($gpsLon < -180 || $gpsLon > 180)) $gpsLon = null;

        $capturedAt = date('Y-m-d H:i:s');
        if (!empty($body['captured_at'])) {
            $ts = strtotime((string) $body['captured_at']);
            if ($ts !== false) $capturedAt = date('Y-m-d H:i:s', $ts);
        }

        $saved = $this->saveImage($image);
        if (!$saved['ok']) {
            sendJson(['error' => 'upload_failed', 'message' => $saved['error']], 500);
        }

        $id = 'lab_' . bin2hex(random_bytes(6));
        $splitGroup = $orchard !== 'unknown' ? $orchard : 'unknown';
        $stmt = $pdo->prepare(
            "INSERT INTO lab_captures
               (id, image, crop, orchard_id, plant_id, leaf_id, label, severity,
                notes, gps_lat, gps_lon, captured_at, device, annotator,
                label_source, split_group, created_at)
             VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NOW())"
        );
        $stmt->execute([
            $id, $saved['url'], $crop, $orchard, $plant, $leaf, $label, $severity,
            $notes, $gpsLat, $gpsLon, $capturedAt, $device, $annotator,
            $labelSource, $splitGroup,
        ]);

        $row = $pdo->prepare("SELECT * FROM lab_captures WHERE id = ?");
        $row->execute([$id]);
        sendJson(['ok' => true, 'capture' => $this->mapCapture($row->fetch())], 201);
    }

    private function predict() {
        global $pdo;
        $body = $this->jsonBody();
        $image = trim((string) ($body['image'] ?? ''));
        if ($image === '') {
            sendJson(['error' => 'missing_image', 'message' => 'Thiếu dữ liệu ảnh.'], 400);
        }
        $crop = strtolower(trim((string) ($body['crop'] ?? 'rice'))) ?: 'rice';
        $model = trim((string) ($body['model'] ?? '')) ?: null;
        $captureId = trim((string) ($body['capture_id'] ?? '')) ?: null;

        $cropHint = ['slug' => $crop, 'label' => $crop === 'rice' ? 'Lúa' : $crop];
        $diag = labPredict($image, $cropHint, $model);
        if (!$diag['ok']) {
            sendJson([
                'error'   => 'model_unavailable',
                'message' => $diag['error'] ?? 'Model service không phản hồi.',
            ], 503);
        }
        $pred = $diag['prediction'];

        if ($captureId !== null) {
            $chk = $pdo->prepare("SELECT 1 FROM lab_captures WHERE id = ?");
            $chk->execute([$captureId]);
            if ($chk->fetchColumn()) {
                $ins = $pdo->prepare(
                    "INSERT INTO lab_predictions
                       (id, capture_id, model_name, version, label, confidence, topk, latency_ms, created_at)
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?, NOW())"
                );
                $ins->execute([
                    'pred_' . bin2hex(random_bytes(6)),
                    $captureId,
                    $pred['model_name'] ?? 'unknown',
                    $pred['model_version'] ?? '',
                    $pred['disease'] ?? '',
                    $pred['confidence'] ?? 0,
                    json_encode($pred['topk'] ?? [], JSON_UNESCAPED_UNICODE),
                    (int) ($pred['latency_ms'] ?? 0),
                ]);
            }
        }

        sendJson(['ok' => true, 'prediction' => $pred]);
    }

    private function exportCsv() {
        global $pdo;
        $rows = $pdo->query(
            "SELECT c.id, c.orchard_id, c.plant_id, c.leaf_id, c.label, c.severity,
                    c.crop, c.image, c.captured_at, c.annotator, c.label_source,
                    p.label AS pred_label, p.confidence AS pred_confidence,
                    p.model_name AS pred_model, p.version AS pred_version
             FROM lab_captures c
             LEFT JOIN LATERAL (
                 SELECT label, confidence, model_name, version
                 FROM lab_predictions
                 WHERE capture_id = c.id
                 ORDER BY created_at DESC LIMIT 1
             ) p ON TRUE
             ORDER BY c.created_at DESC"
        )->fetchAll();

        header('Content-Type: text/csv; charset=utf-8');
        header('Content-Disposition: attachment; filename="agriscan_lab_captures.csv"');
        $out = fopen('php://output', 'w');
        fwrite($out, "\xEF\xBB\xBF"); // UTF-8 BOM for Excel
        fputcsv($out, [
            'id', 'orchard_id', 'plant_id', 'leaf_id', 'label', 'severity',
            'crop', 'image', 'captured_at', 'annotator', 'label_source',
            'pred_label', 'pred_confidence', 'pred_model', 'pred_version',
        ]);
        foreach ($rows as $r) {
            fputcsv($out, array_values($r));
        }
        fclose($out);
        exit;
    }

    private function deleteCapture($id) {
        global $pdo;
        $row = $pdo->prepare("SELECT image FROM lab_captures WHERE id = ?");
        $row->execute([$id]);
        $image = (string) ($row->fetchColumn() ?: '');
        $stmt = $pdo->prepare("DELETE FROM lab_captures WHERE id = ?");
        $stmt->execute([$id]);
        // Remove the lab upload too (never touch demo images outside uploads/lab).
        if ($image !== '' && strpos($image, '/uploads/lab/') !== false) {
            $dir = $this->resolveUploadDir();
            $file = $dir ? ($dir . '/' . basename(parse_url($image, PHP_URL_PATH) ?: '')) : null;
            if ($file && is_file($file)) @unlink($file);
        }
        sendJson(['ok' => true, 'deleted' => $stmt->rowCount()]);
    }

    private function jsonBody(): array {
        $raw = file_get_contents('php://input');
        $data = json_decode($raw, true);
        return is_array($data) ? $data : [];
    }

    private function mapCapture($row): array {
        if (!is_array($row)) return [];
        $topk = $row['pred_topk'] ?? null;
        if (is_string($topk)) {
            $decoded = json_decode($topk, true);
            $topk = is_array($decoded) ? $decoded : [];
        }
        return [
            'id'              => $row['id'] ?? '',
            'image'           => $row['image'] ?? '',
            'crop'            => $row['crop'] ?? '',
            'orchard_id'      => $row['orchard_id'] ?? '',
            'plant_id'        => $row['plant_id'] ?? '',
            'leaf_id'         => $row['leaf_id'] ?? '',
            'label'           => $row['label'] ?? '',
            'severity'        => $row['severity'] ?? '',
            'notes'           => $row['notes'] ?? '',
            'gps_lat'         => $row['gps_lat'] ?? null,
            'gps_lon'         => $row['gps_lon'] ?? null,
            'captured_at'     => $row['captured_at'] ?? '',
            'device'          => $row['device'] ?? '',
            'annotator'       => $row['annotator'] ?? '',
            'label_source'    => $row['label_source'] ?? '',
            'split_group'     => $row['split_group'] ?? '',
            'created_at'      => $row['created_at'] ?? '',
            'prediction'      => [
                'label'      => $row['pred_label'] ?? null,
                'confidence' => isset($row['pred_confidence']) ? (float) $row['pred_confidence'] : null,
                'model_name' => $row['pred_model'] ?? null,
                'version'    => $row['pred_version'] ?? null,
                'topk'       => $topk ?? [],
                'latency_ms' => isset($row['pred_latency']) ? (int) $row['pred_latency'] : null,
            ],
        ];
    }

    /**
     * Save a data URL / raw base64 image under uploads/lab and return its URL.
     */
    private function saveImage(string $image): array {
        $payload = $image;
        if (preg_match('#^data:image/(\w+);base64,(.+)$#si', $image, $m)) {
            $ext = strtolower($m[1]);
            $payload = $m[2];
        } else {
            $ext = 'jpg';
        }
        $raw = base64_decode($payload, true);
        if ($raw === false || $raw === '') {
            return ['ok' => false, 'error' => 'Dữ liệu ảnh không hợp lệ.'];
        }
        if (strlen($raw) > 10 * 1024 * 1024) {
            return ['ok' => false, 'error' => 'Ảnh vượt quá 10MB.'];
        }
        if (!in_array($ext, ['jpg', 'jpeg', 'png', 'webp'], true)) $ext = 'jpg';
        $dir = $this->resolveUploadDir();
        if ($dir === null) {
            return ['ok' => false, 'error' => 'Không ghi được thư mục uploads/lab.'];
        }
        $filename = 'lab_' . bin2hex(random_bytes(8)) . '.' . ($ext === 'jpeg' ? 'jpg' : $ext);
        if (@file_put_contents($dir . '/' . $filename, $raw) === false) {
            return ['ok' => false, 'error' => 'Không lưu được ảnh.'];
        }
        $host = $_SERVER['HTTP_HOST'] ?? 'localhost';
        $proto = ((!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off')
                  || ($_SERVER['HTTP_X_FORWARDED_PROTO'] ?? '') === 'https') ? 'https' : 'http';
        return ['ok' => true, 'url' => "$proto://$host/uploads/lab/$filename"];
    }

    private function resolveUploadDir(): ?string {
        $candidates = [
            getenv('UPLOAD_DIR') ?: null,
            dirname(__DIR__) . '/uploads/lab',
            dirname(__DIR__, 2) . '/uploads/lab',
        ];
        foreach ($candidates as $dir) {
            if (!$dir) continue;
            if (!is_dir($dir)) @mkdir($dir, 0775, true);
            if (is_dir($dir) && is_writable($dir)) return rtrim($dir, '/');
        }
        return null;
    }
}
