#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""多书多语言构建入口。

目录约定：一本书 = 一个独立的 Sphinx srcdir，各自带 conf.py

    docs/<lang>/<book>/conf.py       例：docs/zh_CN/manual/、docs/zh_CN/pcb/

产物落在

    docs/_build/<lang>/<book>/<format>/

为什么不用「单 srcdir + 多入口文件」：两本书各自要有独立的根 toctree、封面标题
和 PDF 文件名，srcdir 隔离后互不干扰，也不需要靠 exclude_patterns 去压制
"文档没进任何 toctree"的警告。
"""
import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

# Windows 中文控制台默认 GBK，print 里的 ✓ / ✅ / ✗ 会直接抛 UnicodeEncodeError
# 把整个构建打断。这里统一改成 UTF-8，无法编码的字符降级为替代符而不是崩溃。
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding='utf-8', errors='replace')

ROOT = Path(__file__).parent.resolve()
DOCS = ROOT / 'docs'
ALL_LANGS = ['zh_CN', 'en']
DEFAULT_BOOK = 'manual'

# 每本书生成的 tex/pdf 文件名。新增书时在这里登记；漏登记也能编，
# 只是文件名要靠构建目录里的 *.tex 自动探测。
TEX_MAP = {
    # 模板书
    ('zh_CN', 'manual'): 'my_manual_zh.tex',
    ('zh_CN', 'pcb'): 'pcb_zh.tex',
    ('en', 'manual'): 'my_manual_en.tex',
    ('en', 'pcb'): 'pcb_en.tex',
    # 库源码手册（docs/zh_CN/<库名>/ 各一本，按库名排序）
    ('zh_CN', 'cjson'): 'cjson_zh.tex',
    ('zh_CN', 'cmsisdsp'): 'cmsisdsp_zh.tex',
    ('zh_CN', 'fatfs'): 'fatfs_zh.tex',
    ('zh_CN', 'flashdb'): 'flashdb_zh.tex',
    ('zh_CN', 'lwip'): 'lwip_zh.tex',
    ('zh_CN', 'lwrb'): 'lwrb_zh.tex',
    ('zh_CN', 'multibutton'): 'multibutton_zh.tex',
    ('zh_CN', 'nimble'): 'nimble_zh.tex',
    ('zh_CN', 'paho'): 'paho_zh.tex',
    ('zh_CN', 'tinyusb'): 'tinyusb_zh.tex',
}


def books(lang):
    """扫描 docs/<lang>/ 下带 conf.py 的子目录，作为该语言可编译的书名。"""
    base = DOCS / lang
    if not base.is_dir():
        return []
    return sorted(p.name for p in base.iterdir() if (p / 'conf.py').is_file())


def human(n):
    """把字节数格式化成易读大小。"""
    for unit in ('B', 'KB', 'MB', 'GB'):
        if n < 1024 or unit == 'GB':
            return f'{n:.1f} {unit}' if unit != 'B' else f'{int(n)} B'
        n /= 1024


def dir_size(path):
    return sum(f.stat().st_size for f in path.rglob('*') if f.is_file())


def resolve_books(lang, book):
    """把 --book 的取值（具体书名或 all）展开成该语言真实存在的书名列表。"""
    available = books(lang)
    if not available:
        sys.exit(f'✗ docs/{lang}/ 下没有任何带 conf.py 的书目录')
    if book == 'all':
        return available
    if book not in available:
        sys.exit(f'✗ [{lang}] 没有书 "{book}"，可选：{", ".join(available)}')
    return [book]


def clean(langs, book):
    """删除指定语言/书的构建产物（docs/_build/<lang>/<book>），顺带清掉 docs/__pycache__。"""
    targets = []
    for lang in langs:
        for b in resolve_books(lang, book):
            targets.append(DOCS / '_build' / lang / b)
    pycache = DOCS / '__pycache__'
    if pycache.exists():
        targets.append(pycache)

    total = 0
    for target in targets:
        if not target.exists():
            print(f'· 跳过（不存在）: {target}')
            continue
        size = dir_size(target)
        try:
            shutil.rmtree(target)
        except PermissionError as exc:
            sys.exit(f'✗ 删除失败: {target}\n  {exc}\n  提示：若 PDF 正在阅读器中打开，请先关闭再重试。')
        total += size
        print(f'✓ 已删除: {target}  ({human(size)})')

    print(f'\n✅ 清理完成，共释放 {human(total)}')


def run(cmd, cwd=None, env=None):
    print(f'\n>>> 执行命令: {" ".join(str(c) for c in cmd)}')
    res = subprocess.run(cmd, cwd=cwd, env=env)
    if res.returncode != 0:
        sys.exit(res.returncode)


def build_one(fmt, lang, book, strict=False):
    src_dir = DOCS / lang / book
    build_dir = DOCS / '_build' / lang / book / fmt

    sphinx_cmd = [sys.executable, '-m', 'sphinx', '-b', 'html' if fmt == 'html' else 'latex']
    if strict:
        # 工业级质量护栏：任何断链、语法警告直接报错阻断发布
        sphinx_cmd += ['-W', '--keep-going']
    sphinx_cmd += [str(src_dir), str(build_dir)]

    run(sphinx_cmd)

    if fmt == 'html':
        print(f'\n✅ [{lang}/{book}] HTML 构建成功！用浏览器打开:\n   {build_dir / "index.html"}')
        return

    tex_name = TEX_MAP.get((lang, book))
    if tex_name is None:
        # 没在 TEX_MAP 登记：latex_documents 只产出一个 .tex，直接取它
        found = sorted(p.name for p in build_dir.glob('*.tex'))
        if not found:
            sys.exit(f'✗ {build_dir} 下没有生成 .tex')
        tex_name = found[0]
    pdf_name = tex_name.replace('.tex', '.pdf')

    # 编译中间产物（.aux/.log/.toc/.idx/.ind/.out/.xdv/.fls/.fdb_latexmk 等）
    # 统一收进 _aux/，pdf 目录根部只保留 .tex、支撑样式与最终 PDF。
    aux_dir_name = '_aux'
    aux_dir = build_dir / aux_dir_name
    aux_dir.mkdir(parents=True, exist_ok=True)

    # latexmk 在 -outdir 下会先 cd 进该目录再跑 makeindex，而 latexmkrc 里
    # 的 `-s python.ist` 是相对路径，所以必须把 ist 文件也放一份进去。
    for ist in ('python.ist', 'gglo.ist'):
        src = build_dir / ist
        if src.exists():
            shutil.copyfile(src, aux_dir / ist)

    # Sphinx 生成的 latexmkrc 会把 $ENV{'LATEXOPTS'} 直接拼进命令行，
    # 该变量未定义时 latexmk 会刷 4 行 "Use of uninitialized value"。
    # 注意：空值的环境变量在部分 Windows 环境下会被丢弃，故用单个空格兜底。
    env = dict(os.environ)
    env['LATEXOPTS'] = os.environ.get('LATEXOPTS') or ' '
    run([
        'latexmk', '-xelatex', '-interaction=nonstopmode', '-halt-on-error',
        f'-outdir={aux_dir_name}', tex_name,
    ], cwd=build_dir, env=env)

    # latexmk 的 -outdir 会把 PDF 也写进 _aux/，复制回根目录作为交付件。
    pdf_src = aux_dir / pdf_name
    pdf_dst = build_dir / pdf_name
    if not pdf_src.exists():
        sys.exit(f'✗ 未找到编译产物: {pdf_src}')
    shutil.copyfile(pdf_src, pdf_dst)
    print(f'\n✅ [{lang}/{book}] PDF 构建成功！文件位置:\n   {pdf_dst}')
    print(f'   中间产物目录: {aux_dir}')


def main():
    parser = argparse.ArgumentParser(description='一键构建多语言多书目的 HTML 网页或工业级 PDF 手册')
    parser.add_argument('format', choices=['html', 'pdf', 'clean'],
                        help='构建格式: html / pdf；clean 表示清空构建产物（不编译）')
    parser.add_argument('-l', '--lang', default='zh_CN', choices=ALL_LANGS, help='指定语言 (默认 zh_CN)')
    parser.add_argument('-b', '--book', default=DEFAULT_BOOK,
                        help=f'指定书目 docs/<lang>/<book>/，或 all 表示该语言下全部书目 (默认 {DEFAULT_BOOK})')
    parser.add_argument('--all', action='store_true', help='一键连续构建全部语言 (zh_CN + en)；配合 clean 表示全部清空')
    parser.add_argument('--strict', action='store_true', help='严格模式：将所有 Sphinx 警告视为错误')
    parser.add_argument('--clean', action='store_true', help='构建前先清空该语言/书目的构建目录（全量重编）')
    args = parser.parse_args()

    langs = ALL_LANGS if args.all else [args.lang]

    if args.format == 'clean':
        clean(langs, args.book)
        return

    for lang in langs:
        for book in resolve_books(lang, args.book):
            if args.clean:
                clean([lang], book)
            build_one(args.format, lang, book, strict=args.strict)


if __name__ == '__main__':
    main()
