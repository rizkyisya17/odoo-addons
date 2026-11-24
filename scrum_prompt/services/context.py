"""Bounded local source retrieval. No database records or secrets are indexed."""
import ast
import re
from pathlib import Path


def has_command(prompt):
    return command_name(prompt) is not None


def command_name(prompt):
    match = re.match(r'^/(scrumpt|scrum|analyst)(?:\s|$)', prompt) if isinstance(prompt, str) else None
    return ('scrum' if match.group(1) == 'scrumpt' else match.group(1)) if match else None


def conversation_language(history):
    """Detect en/id for server notices; short named follow-ups inherit context."""
    english = set('please explain where how does should with create add show the is from to this for and who why when make require assign yes no'.split())
    indonesian = set('tolong jelaskan dimana bagaimana apakah ingin buatkan buat tambahkan saya dari mana apa siapa kapan yang dan untuk pada ke dengan ini tidak agar harus jika berapa ya'.split())
    for message in reversed(history):
        if message.get('role') != 'user':
            continue
        content = re.sub(r'^/(scrumpt|scrum|analyst)(?:\s|$)', '', message.get('content', ''))
        words = set(re.findall(r'[a-z]+', content.lower()))
        en, ind = len(words & english), len(words & indonesian)
        if en != ind:
            return 'en' if en > ind else 'id'
    return 'en'


def literal_pattern(value):
    """Escape SQL LIKE wildcards for exact, case-insensitive Odoo matching."""
    return value.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def source_context(paths, prompt, limit=32_000, installed=None, module_paths=None):
    """Discover every addon; send the most relevant manifests and source excerpts.

    Configured paths are controlled by administrators. Do not traverse symlinks,
    arbitrary documents, config files, data directories, or files outside addons.
    """
    words = set(re.findall(r'[a-z][a-z0-9_]{2,}', prompt.lower()))
    candidates = []
    seen = set()
    for value in re.split(r'[\n;]+', paths or ''):
        root = Path(value.strip())
        if not value.strip() or not root.is_dir():
            continue
        for addon in sorted(root.iterdir()):
            if installed is not None and addon.name not in installed:
                continue
            manifest = addon / '__manifest__.py'
            if addon.is_symlink() or not addon.is_dir() or not manifest.is_file() or manifest.is_symlink():
                continue
            resolved = addon.resolve()
            if module_paths is not None and str(resolved) != module_paths.get(addon.name):
                continue
            if resolved in seen:
                continue
            seen.add(resolved)
            try:
                if manifest.stat().st_size > 100_000:
                    continue
                data = ast.literal_eval(manifest.read_text(encoding='utf-8-sig'))
                if not isinstance(data, dict):
                    continue
            except (ValueError, SyntaxError, OSError):
                continue
            brief = '%s: %s; depends=%s' % (addon.name, data.get('summary') or data.get('name'), data.get('depends', []))
            score = len(words & set(re.findall(r'[a-z][a-z0-9_]{2,}', brief.lower())))
            candidates.append((score, addon, brief))
    candidates.sort(key=lambda item: (-item[0], item[1].name))
    output = ['Available addon inventory (bounded):']
    inventory = '\n'.join(item[2] for item in candidates)[:8000]
    output.append(inventory)
    used = len(inventory)
    for score, addon, brief in candidates[:6]:
        if score == 0:
            continue
        output.append('\nRelevant addon: ' + brief)
        files = []
        for folder, pattern in (('models', '*.py'), ('views', '*.xml'), ('controllers', '*.py')):
            base = addon / folder
            if base.is_symlink() or not base.is_dir():
                continue
            files.extend(base.glob(pattern))
        ranked = sorted(files, key=lambda f: (-sum(word in f.stem.lower() for word in words), f.name))
        for source in ranked[:4]:
            if source.is_symlink() or not source.resolve().is_relative_to(addon.resolve()):
                continue
            try:
                with source.open(encoding='utf-8-sig', errors='replace') as handle:
                    snippet = handle.read(min(3000, max(0, limit - used)))
            except OSError:
                continue
            if not snippet:
                return '\n'.join(output)
            label = str(source.relative_to(addon.parent))
            output.append('\nFILE %s\n%s' % (label, snippet))
            used += len(snippet) + len(label) + 20
    return '\n'.join(output)
