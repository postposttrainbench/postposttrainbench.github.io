"""Validate contributor files before rendering the site."""
import math
from pathlib import Path
import re

TEMPLATES = Path(__file__).parent / 'templates'
PROMPTS = {prompt for file in TEMPLATES.glob('*') if file.suffix in ('.md', '.json')
           for prompt in re.findall(r'<[^<>\n]+>', file.read_text(encoding='utf-8'))}


def check_files(root):
    for directory in ('assets', 'content', 'templates'):
        base = root / directory
        for path in [base, *base.rglob('*')]:
            if path.is_symlink():
                raise ValueError(f'{path}: use a regular file, not a symbolic link')
            if directory != 'content' or not path.is_file() or path.name == '.DS_Store':
                continue
            name = path.relative_to(base).as_posix()
            if not re.fullmatch(r'tasks/[^/]+/[^/]+/(task\.json|solutions/[^/]+\.md)'
                                r'|research/([^/]+\.md|temperatures\.json|temperature-outcomes\.json)', name):
                raise ValueError(f'{name}: unexpected content path. See CONTRIBUTING.md')
            if name.startswith('tasks/') and len(path.relative_to(base).parts) == 5 and not (path.parent.parent / 'task.json').is_file():
                raise ValueError(f'{name}: no parent task.json')
            if 'my-task' in path.relative_to(base).parts or path.stem in ('my-solution', 'my-article'):
                raise ValueError(f'{name}: rename the placeholder file or folder')
            if name == 'research/index.md':
                raise ValueError(f'{name}: index is reserved for the research listing')
            text = path.read_text(encoding='utf-8')
            for prompt in sorted(PROMPTS):
                if prompt in text:
                    raise ValueError(f'{name}: replace the template prompt {prompt}')


def require_text(data, fields, path):
    if not isinstance(data, dict):
        raise ValueError(f'{path}: expected an object')
    for key in fields.split():
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise ValueError(f'{path}: provide text for {key}')


def check_task(task, path):
    require_text(task, 'name category author version question summary student budget evaluation scoring retention', path)
    for field in ('metrics', 'retention_metrics'):
        names = task.get(field)
        if (not isinstance(names, list) or not names
                or any(not isinstance(n, str) or not n.strip() for n in names)
                or len(set(names)) != len(names)):
            raise ValueError(f'{path}: {field} must list distinct metric names')


def normalize_scores(task, entry, path):
    """Match scores by name, while accepting the pilot's ordered arrays."""
    for column, field in [('metrics', 'result'), ('retention_metrics', 'retained')]:
        names = task[column]
        values = entry.get(field)
        if isinstance(values, dict) and values.keys() == set(names):
            values = [values[name] for name in names]
        if values is None:
            entry.pop(field, None)
            continue
        if not isinstance(values, list) or len(values) != len(names):
            raise ValueError(f'{path}: expected {field} for {", ".join(names)}')
        if all(v is None for v in values):
            entry.pop(field, None)
            continue
        if any(type(v) not in (int, float) or not math.isfinite(v) for v in values):
            raise ValueError(f'{path}: give all {field} values as numbers or leave them all null')
        if field == 'retained' and any(v < 0 for v in values):
            raise ValueError(f'{path}: retention percentages must be nonnegative')
        entry[field] = values
    if task['key'] == 'games/checkers' and 'result' in entry:
        scores = entry['result']
        if any(type(n) is not int or n < 0 for n in scores) or sum(scores) != 50:
            raise ValueError(f'{path}: Checkers requires integer W/D/L counts totaling 50 games')
