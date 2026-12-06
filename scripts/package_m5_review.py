"""Package verified M5 figures and raw-review evidence without changing inputs."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import shutil
import subprocess
from urllib.parse import quote, unquote
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def check_files(root, files):
    root = Path(root).resolve()
    for name, expected in files.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or relative.as_posix() != name or '..' in relative.parts or PureWindowsPath(name).anchor or '\\' in name:
            raise ValueError('Expected a relative manifest path: ' + name)
        path = (root/name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or sha(path) != expected:
            raise ValueError('Bound file differs: ' + name)


VERIFY_CODE = '''"""Verify this package using only the Python standard library."""
import hashlib
import json
from pathlib import Path
root = Path(__file__).resolve().parent
manifest = json.loads((root/'manifest.json').read_text(encoding='utf-8'))
for name, expected in manifest['files'].items():
    path = (root/name).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Missing or unsafe member: ' + name)
    with path.open('rb') as stream:
        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
    if actual != expected:
        raise ValueError('Hash mismatch: ' + name)
print('PACKAGE PASS:', len(manifest['files']), 'bound files; human acceptance is not implied')
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--figures-dir', required=True)
    parser.add_argument('--archive-review-dir', required=True)
    parser.add_argument('--output-dir', required=True)
    args = parser.parse_args()
    figures, audit, target = (Path(p).resolve() for p in
                              (args.figures_dir, args.archive_review_dir, args.output_dir))
    archive = target.with_name(target.name + '.zip')
    checksum = target.with_name(target.name + '.zip.sha256')
    if target.exists() or archive.exists() or checksum.exists():
        raise FileExistsError('Choose a new package output directory')
    if any(target.is_relative_to(p) or p.is_relative_to(target) for p in (figures, audit)):
        raise ValueError('Package directory overlaps an input')
    # Preserve repository-relative paths so the standard CLI and configs work.
    figure_relative, audit_relative = figures.relative_to(ROOT), audit.relative_to(ROOT)
    figure_manifest = read(figures/'reports/figure_manifest.json')
    raw_record = read(audit/'verification.json')
    check_files(figures, figure_manifest['files'])
    check_files(audit, raw_record['output_sha256'])
    if raw_record['status'] != 'technical_review_passed_human_confirmation_pending' or raw_record['human_acceptance']:
        raise ValueError('Expected unsigned technical review')
    for name, expected in [('scripts/m5_archive_review.py', raw_record['verifier_sha256']),
                           ('configs/m5_archive_review_20261206.json', raw_record['config_sha256'])]:
        if sha(ROOT/name) != expected:
            raise ValueError('Raw review predates current code/config: ' + name)
    code_names = [Path(name).name for name in figure_manifest['files']
                  if Path(name).parent == Path('config/code') and name.endswith('.py')]
    for name in code_names:
        path = figures/'config/code'/name
        if sha(path) != sha(ROOT/'scripts'/path.name):
            raise ValueError('Figures predate current code: ' + path.name)
    git = shutil.which('git')
    commit = subprocess.check_output([git, '-C', str(ROOT), 'rev-parse', 'HEAD'], text=True).strip() if git else None
    target.mkdir(parents=True, exist_ok=False)
    for source, relative, files, receipt in [
        (figures, figure_relative, figure_manifest['files'], 'reports/figure_manifest.json'),
        (audit, audit_relative, raw_record['output_sha256'], 'verification.json'),
    ]:
        for name in [*files, receipt]:
            dest = target/relative/name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source/name, dest)
        check_files(target/relative, files)
    scripts = code_names.copy()
    scripts += ['m5_archive_review.py', 'test_m5_archive_review.py', 'package_m5_review.py']
    for name in scripts:
        dest = target/'scripts'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/'scripts'/name, dest)
    for name in ['m5_results_20261204.json', 'm5_archive_review_20261206.json']:
        dest = target/'configs'/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/'configs'/name, dest)
    spec = read(ROOT/'configs/m5_results_20261204.json')
    for label, key in [('E1', 'e1'), ('Qwen', 'qwen')]:
        relative = (ROOT/'configs'/spec[key]['path']).resolve().relative_to(ROOT)
        shutil.copytree(target/figure_relative/'sources'/label, target/relative)
    evidence = 'deliverables/m5_review_followup_20261206'
    (target/evidence).mkdir(parents=True)
    for name in ('archive_review.json', 'figure_check.json', 'm5_tests.txt', 'notebook_structure.txt'):
        shutil.copyfile(ROOT/evidence/name, target/evidence/name)
    documents = ['deliverables/M5_REVIEW_FOLLOWUP_20261206.md', 'deliverables/M5_notes.md',
                 'deliverables/M5_RESULTS_HANDOFF_20261204.md', 'docs/M5_RESULTS_WORKFLOW.md']
    source_hashes = {}
    for name in documents:
        dest = target/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT/name, dest)
        source_hashes[name] = sha(ROOT/name)
    # Rewrite only handoff documents, never hash-bound experiment or figure data.
    for name in documents:
        path = target/name
        def link(match):
            label, url = match.group(1), match.group(2)
            if url.startswith(('https://', 'http://', '#', 'mailto:')):
                return match.group(0)
            local = (path.parent/unquote(url.split('#', 1)[0])).resolve()
            if local.exists():
                return match.group(0)
            original = (ROOT/Path(name).parent/unquote(url.split('#', 1)[0])).resolve()
            if original.is_relative_to(ROOT):
                relative = original.relative_to(ROOT).as_posix()
                if relative.startswith('outputs/'):
                    return f'{label}（仓库本地路径 `{relative}`，未随本包交付）'
                if original.exists() and commit:
                    return f'[{label}](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/{commit}/{quote(relative)})'
            return match.group(0)
        path.write_text(re.sub(r'\[([^\]]+)\]\(([^)]+)\)', link, path.read_text(encoding='utf-8')),
                        encoding='utf-8', newline='\n')
    (target/'verify_package.py').write_text(VERIFY_CODE, encoding='utf-8', newline='\n')
    (target/'requirements-review.txt').write_text('numpy>=1.24,<3\npandas>=2.0,<3\nmatplotlib>=3.7,<4\n', encoding='utf-8')
    (target/'README_M4.md').write_text(f'''# M5 图表与归档复核交接包

负责人：Fang Ruiyu。技术工作由 Codex 协助完成；成员确认待实际回执。

- [图表与解释总览]({figure_relative.as_posix()}/index.html)
- [本轮收尾回执](deliverables/M5_REVIEW_FOLLOWUP_20261206.md)
- [原始包复核记录]({audit_relative.as_posix()}/verification.json)
- [复现与下载说明](docs/M5_RESULTS_WORKFLOW.md)

本包含 10 张 PNG、10 张 SVG、逐图及支持 CSV、报告、两份精简来源、实际代码快照，以及三个原始包的技术复核证据。三个大 ZIP 不重复打包，其固定下载地址和哈希保存在配置中。

在解压后的本目录执行（Python 3.11/3.12）：

```text
python verify_package.py
python -m pip install -r requirements-review.txt
python -m unittest discover -s scripts -p test_m5_results.py
python -m unittest discover -s scripts -p test_m5_archive_review.py
python scripts/m5_pipeline.py --source-run configs/m5_results_20261204.json --render-id reviewer_rebuild
```

包内可运行 24 项结果检查和 13 项原始包核验器的合成测试。全仓库 112 项测试的日志来自源项目，完整测试需在项目中运行。原始逐题复核另需下载三份 ZIP，再运行 `m5_archive_review.py`；仅通过包哈希或合成测试不代表重做原始数据复核。

M4 已通过的是 12 月 4 日旧包。本包落实其两条文字建议及 M2 的费用标注，新增三包接收证据。原始图表数值保持不变；本包没有代填新版本的人工作业验收。可在成员回执中记录核对范围、所用 ZIP 哈希和实际意见。

源项目基线提交：`{commit or 'unavailable'}`。本轮尚未提交的代码以包内实际文件哈希为准。交接文档的相对链接为便携性作了调整，原文哈希保存在总清单中。
''', encoding='utf-8', newline='\n')
    manifest = dict(schema='m5-review-package-v1', created_utc=datetime.now(timezone.utc).isoformat(),
                    workspace_base_commit=commit, human_acceptance=False,
                    original_handoff_document_sha256=source_hashes,
                    figure_manifest_sha256=sha(figures/'reports/figure_manifest.json'),
                    raw_review_sha256=sha(audit/'verification.json'),
                    files={p.relative_to(target).as_posix(): sha(p) for p in sorted(target.rglob('*')) if p.is_file()})
    (target/'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+'\n', encoding='utf-8', newline='\n')
    check_files(target, manifest['files'])
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(target.rglob('*')):
            if path.is_file():
                bundle.write(path, PurePosixPath(target.name, path.relative_to(target).as_posix()).as_posix())
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError('Created ZIP failed CRC check')
    checksum.write_text(sha(archive)+'  '+archive.name+'\n', encoding='utf-8')
    print(json.dumps(dict(package=str(archive), sha256=sha(archive), files=len(manifest['files'])+1,
                          bytes=archive.stat().st_size), indent=2))


if __name__ == '__main__':
    main()
