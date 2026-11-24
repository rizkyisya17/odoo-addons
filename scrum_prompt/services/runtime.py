"""Resolve source context from the running Odoo instance, not a fixed checkout."""
from pathlib import Path


def resolve_sources(installed, runtime_roots, resolver):
    roots = []
    values = runtime_roots
    for value in values:
        if not value or not str(value).strip():
            continue
        path = Path(str(value).strip()).resolve()
        if (path / '__manifest__.py').is_file():
            path = path.parent
        if path.is_dir() and str(path) not in roots:
            roots.append(str(path))
    effective = {}
    for name in sorted(set(installed)):
        value = resolver(name)
        if not value:
            continue
        path = Path(value).resolve()
        if not (path / '__manifest__.py').is_file():
            continue
        if str(path.parent) not in roots:
            roots.append(str(path.parent))
        if str(path.parent) in roots:
            effective[name] = str(path)
    grouped = {}
    for name, path in effective.items():
        grouped.setdefault(str(Path(path).parent), []).append(name)
    summary = '\n\n'.join(root + '\n' + ', '.join(names) for root, names in grouped.items())
    return {'paths': '\n'.join(roots), 'installed': sorted(effective),
            'module_paths': effective, 'summary': summary}
