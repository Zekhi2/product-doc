# -*- coding: utf-8 -*-
# 中英文共享公共配置文件

import os
import shutil
import sys

docs_root = os.path.abspath(os.path.dirname(__file__))
latex_template_dir = os.path.join(docs_root, 'latex_templates')

# ==========================================================
# 1. 文档品牌与元信息（改这 5 行即可一键换装为你的专属手册）
# ==========================================================
author = '你的名字或团队'
copyright = '2026, 你的名字或团队'
release = 'v1.0.1'
doc_target = 'SERIES-X1'              # 显示在封面左上角 36pt 大字（如产品系列/芯片型号）
doc_org_name = 'My Tech Studio'       # 显示在正文页脚左下角
doc_website = 'www.example.com'       # 显示在封面底部居中（不想显示留空 '' 即可）

# ==========================================================
# 1.5 输出用途：屏幕上翻阅，还是送印刷厂双面装订
# ==========================================================
# False（默认）：屏幕阅读 / 单面打印。章节紧接上一页开始，不插空白页。
# True         ：双面印刷。LaTeX 会按书籍规范强制每个章从奇数页（右手页）开始，
#                必要时自动插入空白页；送印时总页数应为偶数（骑马钉需 4 的倍数）。
# 注意：封面本来就不参与页码（titlepage 环境、无页眉），
#      印刷厂通常要求封面单独出一个文件、内页另出一个，这一点与本开关无关。
DOUBLE_SIDED_PDF = False

# ==========================================================
# 2. 插件扩展与编号
# ==========================================================
extensions = [
    'sphinx_copybutton',                  # 网页代码块一键复制
]


def _detect_svg_backend():
    """按当前机器可用的工具链选择 SVG→PDF 后端，返回 (扩展名, 配置字典)。

    优先级：环境变量 PDF_SVG_BACKEND 显式指定 > Inkscape > CairoSVG。
    两个后端都由同一个 pip 包 sphinxcontrib-svg2pdfconverter 提供，
    因此 requirements.txt 只需装一个依赖，跨平台无需改代码。
    """
    forced = os.environ.get('PDF_SVG_BACKEND', '').strip().lower()
    override = os.environ.get('INKSCAPE_BIN', '').strip()

    # 显式指定的 Inkscape 路径（环境变量优先，便于 CI/自定义安装位置）
    inkscape_bin = override if override and os.path.isfile(override) else None

    # 自动探测：PATH 里的 inkscape
    if not inkscape_bin:
        found = shutil.which('inkscape')
        if found:
            inkscape_bin = found

    # 自动探测：各平台默认安装位置
    if not inkscape_bin:
        candidates = []
        if sys.platform == 'win32':
            candidates = [
                r'C:\Program Files\Inkscape\bin\inkscape.exe',
                r'C:\Program Files (x86)\Inkscape\bin\inkscape.exe',
                r'C:\data\inkscape\bin\inkscape.exe',
            ]
        elif sys.platform == 'darwin':
            candidates = [
                '/Applications/Inkscape.app/Contents/MacOS/inkscape',
                '/opt/homebrew/bin/inkscape',
                '/usr/local/bin/inkscape',
            ]
        else:
            candidates = ['/usr/bin/inkscape', '/usr/local/bin/inkscape']
        inkscape_bin = next((p for p in candidates if os.path.isfile(p)), None)

    if forced == 'cairosvg':
        return 'sphinxcontrib.cairosvgconverter', {}
    if forced == 'inkscape':
        if not inkscape_bin:
            raise RuntimeError(
                'PDF_SVG_BACKEND=inkscape 但未找到 Inkscape，请设置 INKSCAPE_BIN 指向可执行文件'
            )
    elif not inkscape_bin:
        # 没装 Inkscape：CairoSVG 是纯 Python 后端，无需外部二进制
        return 'sphinxcontrib.cairosvgconverter', {}

    return 'sphinxcontrib.inkscapeconverter', {'inkscape_converter_bin': inkscape_bin}


_svg_ext, _svg_conf = _detect_svg_backend()
extensions.append(_svg_ext)
globals().update(_svg_conf)   # Sphinx 从 conf 模块读取 inkscape_converter_bin

numfig = True
numfig_secnum_depth = 1
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

# ==========================================================
# 3. 网页端配置：Furo 现代极简高颜值主题（与 PDF 完全解耦）
# ==========================================================
# HTML 样式独立放在 html_templates/（与 latex_templates/ 对称）：
#   custom.css       —— 自定义样式与 @font-face 声明
#   fonts/           —— 本地自托管字体，离线可读
# 两个静态目录会被 Sphinx 一并复制到 _build/<语言>/html/_static/。
html_theme = 'furo'
html_static_path = ['../_static', '../html_templates']
html_css_files = ['custom.css']

# 准备好自己的 Logo 放进 docs/_static/ 后取消注释
# html_logo = '../_static/logo.svg'

# 字体栈：Inter 负责西文/数字，Noto Sans SC 负责中文；
# 后面几项是现代系统字体兜底（含 emoji），缺字时不会退回宋体。
# 写在 Furo 的 css_variables 里而非 custom.css：Furo 把变量注入放在
# css_files 之后，写进 CSS 文件会被主题的 body 级变量覆盖。
_html_font_stack = (
    '"Inter", "Noto Sans SC", -apple-system, BlinkMacSystemFont, "Segoe UI", '
    '"PingFang SC", "Microsoft YaHei", sans-serif, '
    '"Apple Color Emoji", "Segoe UI Emoji"'
)

html_theme_options = {
    'light_css_variables': {
        'color-brand-primary': '#A02010',
        'color-brand-content': '#1020A0',
        'font-stack': _html_font_stack,
        'font-stack--headings': _html_font_stack,
    },
    'dark_css_variables': {
        'color-brand-primary': '#F87171',
        'color-brand-content': '#60A5FA',
        'font-stack': _html_font_stack,
        'font-stack--headings': _html_font_stack,
    },
}

# ----------------------------------------------------------
# 数学公式：让网页端也用 PDF 那套 Times 系字形
# PDF 靠 \usepackage[varg]{newtxmath} 把 Computer Modern 换成 Times 系；
# 网页端 Sphinx 默认用 MathJax 4，默认字体是 mathjax-newcm（New Computer
# Modern），所以需要显式切到 mathjax-stix2（STIX 2，Times 系），
# 这样 \Omega、\int、\text{} 的字形与 PDF 的 newtxmath 基本一致。
# 配套把加载脚本换成 tex-chtml-nofont.js，避免先下载默认字体再换。
# ----------------------------------------------------------
mathjax4_config = {
    'output': {'font': 'mathjax-stix2'},
}
mathjax_path = 'https://cdn.jsdelivr.net/npm/mathjax@4/tex-chtml-nofont.js'

# ==========================================================
# 4. PDF 端配置：加载独立 titlepage.tex 与 preamble.tex
# ==========================================================
with open(os.path.join(latex_template_dir, 'preamble.tex'), encoding='utf-8') as f:
    raw_preamble = f.read()

with open(os.path.join(latex_template_dir, 'titlepage.tex'), encoding='utf-8') as f:
    raw_titlepage = f.read()

# 动态注入可控元信息宏（替代旧版硬编码静态包，未来扩展多目标时可无缝接管）
meta_macros = (
    f'\\newcommand{{\\docTarget}}{{{doc_target}}}\n'
    f'\\newcommand{{\\docRelease}}{{{release}}}\n'
    f'\\newcommand{{\\docOrgName}}{{{doc_org_name}}}\n'
    f'\\newcommand{{\\docWebsite}}{{{doc_website}}}\n'
)

latex_engine = 'xelatex'
latex_use_xindy = False

# 准备好高清 PNG 或 PDF Logo 放进 docs/_static/ 后取消注释，会自动对齐封面右下角 2cm 位
# latex_logo = '../_static/logo.png'

latex_elements = {
    'papersize': 'a4paper',
    'pointsize': '10pt',
    # sphinxmanual.cls 默认给文档类传 openright（章节必须从奇数页开始），
    # 单面阅读时会在目录后、每章前凭空插入空白页。
    # 由上面的 DOUBLE_SIDED_PDF 决定：False → openany 覆盖；True → 保留 openright 补白。
    'classoptions': '' if DOUBLE_SIDED_PDF else ',openany',
    'figure_align': 'htbp',
    'maxlistdepth': '10',
    'fncychap': r'\usepackage[Sonny]{fncychap}',
    'preamble': meta_macros + raw_preamble,
    'maketitle': raw_titlepage,
    'sphinxsetup': r'''
        verbatimwrapslines=true,
        verbatimforcewraps=true,
    ''',
}

# ==========================================================
# 5. 目录类标题：按构建语言自动切换
#    （中英文共用同一份 preamble.tex，写死英文会把中文版的目录也变成英文）
# ==========================================================
LATEX_LABELS = {
    # language: (目录, 插图目录, 表格目录)
    'zh_CN': ('目录', '插图目录', '表格目录'),
    'en': ('Contents', 'List of Figures', 'List of Tables'),
}


def set_latex_labels(lang):
    """把当前语言的目录标题注入导言区。

    必须排在 Sphinx 生成的 `\\addto\\captionsenglish{...}` 之后：
    同一个 babel 钩子后注册的生效，顺序反了会被英文标题覆盖。

    写法采用 `\\renewcommand*` + 前置 `\\hspace{0pt}`。
    那个 0pt 空白不是装饰——它给目录标题补一个首行盒子，
    使 fncychap 的标题间距计算正确对齐。
    """
    contents, figures, tables = LATEX_LABELS.get(lang, LATEX_LABELS['en'])
    latex_elements['preamble'] += (
        r'\addto\captionsenglish{%' + '\n'
        f'  \\renewcommand*{{\\contentsname}}{{\\hspace{{0pt}}{contents}}}%\n'
        f'  \\renewcommand{{\\listfigurename}}{{{figures}}}%\n'
        f'  \\renewcommand{{\\listtablename}}{{{tables}}}%\n'
        '}\n'
    )
