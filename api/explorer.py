from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
import json

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from api.analytics import RUNS, ROOT, read_records

router = APIRouter(prefix='/api/explorer', tags=['Explorer'])

@lru_cache(maxsize=2048)
def file_digest(path: str, size: int, mtime: int) -> str:
    return sha256(Path(path).read_bytes()).hexdigest()


def image_index():
    result = {}
    for path in sorted((ROOT / 'testing' / 'dataset').rglob('*')):
        if path.is_file() and path.suffix.lower() in {'.png', '.jpg', '.jpeg', '.webp'}:
            try:
                stat = path.stat()
                result[file_digest(str(path), stat.st_size, stat.st_mtime_ns)] = path
            except OSError:
                continue
    return result


def identity(row):
    fields = ('dataset_fingerprint', 'sample_id', 'image_sha256', 'question', 'answer', 'answer_unit', 'answer_type')
    return json.dumps([row.get(f) for f in fields], sort_keys=True, ensure_ascii=False)


@router.get('/tasks')
def tasks():
    images = image_index()
    grouped = {}
    for run in RUNS:
        records = read_records(ROOT / 'experiments' / run['folder'] / run['file'])
        for row in records:
            if not all(row.get(k) is not None for k in ('dataset_fingerprint', 'sample_id', 'image_sha256', 'question', 'answer')):
                continue
            key = identity(row)
            digest = row['image_sha256']
            task = grouped.setdefault(key, {
                'id': sha256(key.encode()).hexdigest(), 'sample_id': row['sample_id'],
                'question': row['question'], 'answer': row['answer'], 'answer_unit': row.get('answer_unit'),
                'difficulty': row.get('question_difficulty'), 'category': row.get('question_category'),
                'visual_type': row.get('visual_type'), 'domain': row.get('semantic_domain'),
                'image_url': f'/api/explorer/image/{digest}' if digest in images else None,
                'image_sha256': digest, 'dataset_fingerprint': row['dataset_fingerprint'], 'responses': [],
            })
            task['responses'].append({
                'model_id': run['id'], 'name': run['name'], 'color': run['color'],
                **{k: row.get(k) for k in ('correct', 'raw_response', 'parsed_answer', 'reason', 'status', 'error', 'error_type', 'latency_seconds', 'applied_tolerance', 'rounding_precision', 'tolerance_policy', 'model_revision', 'input_tokens', 'output_tokens', 'finish_reason', 'returned_version')}
            })
    return {'models': [{'id': r['id'], 'name': r['name'], 'color': r['color']} for r in RUNS], 'tasks': sorted(grouped.values(), key=lambda t: (str(t['sample_id']), t['id']))}


@router.get('/image/{digest}')
def image(digest: str):
    path = image_index().get(digest)
    if path is None:
        raise HTTPException(404, 'Verified image not found')
    return FileResponse(path)
