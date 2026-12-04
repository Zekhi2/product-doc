# 多语言技术手册模板

基于 Sphinx + XeLaTeX 的手册工程：一份 rst 源码同时产出**网页**与**工业级排版 PDF**，支持中文（zh_CN）和英文（en）。PDF 采用双侧色条封面、Sonny 章标题、砖红节标题与三段式页脚。

---

## 一、环境配置（按机器）

### 1.1 通用前提：Python 与依赖

需要 Python 3.10+（本机验证 3.14）。安装 Python 依赖：

```bash
pip install -r requirements.txt
```

> Windows 上若机器装有多个 Python，`py -3 -m pip install -r requirements.txt` 可明确指定版本。
> 注意：本机的 `python` 可能指向不带 Sphinx 的解释器，用 `py -3` 更稳妥。

### 1.2 LaTeX 工具链（三平台都要装）

PDF 由 XeLaTeX 编译，必须安装以下组件：

| 组件 | 用途 |
|---|---|
| `xelatex` | 排版引擎，`preamble.tex` 用了 `xeCJK` 与 Fandol 字体 |
| `latexmk` | 自动多轮编译（交叉引用、目录需跑 2–3 遍） |
| `fncychap`、`titlesec`、`enumitem`、`tocbibind` 等宏包 | `preamble.tex` 直接引用 |
| Fandol 中文字体 | `setCJKmainfont{FandolSong-Regular.otf}` |

**Ubuntu / Debian：**

```bash
sudo apt-get update
sudo apt-get install -y \
  texlive-xetex texlive-latex-base texlive-latex-recommended \
  texlive-latex-extra texlive-lang-chinese \
  texlive-fonts-recommended texlive-fonts-extra latexmk \
  fonts-freefont-otf
# FreeSerif：Sphinx 生成的 .tex 里 \setromanfont{FreeSerif} 需要它
# Fandol：preamble.tex 的 \setCJKmainfont 需要它（随 texlive-lang-chinese）
fc-list | grep -iE 'fandol|freeserif' | head -5
```

**macOS：**

```bash
brew install --cask mactex          # 完整 TeX Live，约 4 GB
# 或精简版：brew install --cask basictex 后 sudo tlmgr install <缺失宏包>
```

**Windows：**

推荐安装 [MiKTeX](https://miktex.org/) 或 [TeX Live](https://tug.org/texlive/)（勾选 `texlive-langchinese`、`texlive-latexextra`、`collection-fontsrecommended`）。

> ⚠️ MiKTeX 的 `latexmk` 是 Perl 脚本，若报 `Can't locate ...`，需另装 Perl（如 Strawberry Perl / Git for Windows 自带），并确保 `perl.exe` 在 PATH 中。

### 1.3 SVG → PDF 后端（按机器自动选择，无需手改配置）

`docs/conf_common.py` 会在构建时自动探测，**不同机器使用不同工具链**：

| 机器状态 | 自动选择的后端 | 需要额外安装 |
|---|---|---|
| 装了 Inkscape | `inkscapeconverter`（保真度最高） | Inkscape 可执行文件 |
| 没装 Inkscape | `cairosvgconverter`（纯 Python） | 无，`requirements.txt` 已含 CairoSVG |

探测顺序：环境变量 `INKSCAPE_BIN` → PATH 中的 `inkscape` → 各平台默认安装路径（Windows `C:\Program Files\Inkscape\bin\inkscape.exe` 等）→ 回退 CairoSVG。

**手动覆盖（可选）：**

```bash
# 强制指定 Inkscape 路径（自定义安装位置时）
export INKSCAPE_BIN=/path/to/inkscape          # Linux/macOS
set INKSCAPE_BIN=C:\path\to\inkscape.exe       # Windows CMD

# 强制使用某个后端（auto / inkscape / cairosvg）
export PDF_SVG_BACKEND=cairosvg
```

> 两端输出均为矢量 PDF，视觉结果一致；Inkscape 后端对复杂 SVG（滤镜、嵌套变换）支持更好。

---

## 二、开始写自己的文档前：删除模板示例文件

仓库自带一套**验收示例**（排版压测、架构图、词汇表）。写自己的内容前请删除它们，否则会混进最终手册：

```bash
# Linux / macOS
rm -f docs/zh_CN/chapter1_typography.rst \
      docs/zh_CN/chapter2_tables_svg.rst \
      docs/zh_CN/chapter3_code_api.rst \
      docs/zh_CN/glossary.rst \
      docs/en/overview.rst \
      docs/_static/arch_diagram.svg
```

```powershell
# Windows PowerShell
Remove-Item docs/zh_CN/chapter1_typography.rst, `
             docs/zh_CN/chapter2_tables_svg.rst, `
             docs/zh_CN/chapter3_code_api.rst, `
             docs/zh_CN/glossary.rst, `
             docs/en/overview.rst, `
             docs/_static/arch_diagram.svg -ErrorAction SilentlyContinue
```

**删除后必须同步修改** `docs/zh_CN/index.rst` 与 `docs/en/index.rst` 的 `toctree`，把示例章节名换成你自己的 `.rst` 文件名，否则构建会报 `toctree contains reference to nonexisting document`。

然后按需改：

- `docs/conf_common.py` 第 10–19 行：作者、版权、版本、封面型号、组织名、网址（这 5 行控制封面与页脚）；同文件第 3 节控制网页主题与字体栈。
- `docs/latex_templates/preamble.tex`：色板、字体、页眉页脚（一般无需改）。
- `docs/latex_templates/titlepage.tex`：封面版式。
- `docs/html_templates/custom.css`：网页样式与 `@font-face`；字体文件放在同目录的 `fonts/` 下，本地自托管、离线可读。

**网页字体（正文）**：Inter（西文）+ Noto Sans SC（中文，思源黑体），本地自托管、离线可读，共约 2.3 MB。授权均为 SIL OFL 1.1。

**数学公式字体**：PDF 端用 `\usepackage[varg]{newtxmath}` 把公式从 Computer Modern 换成 Times 系；网页端由 `docs/conf_common.py` 里的 `mathjax4_config` 指定 `mathjax-stix2`（STIX 2，同为 Times 系）来对齐，并把 MathJax 加载脚本换成 `tex-chtml-nofont.js` 避免先下载默认字体。两版公式字形基本一致，但并非同一套字体文件——newtxmath 没有网页版，这是最接近的替代。

换正文字体时：把新 woff2 放进 `fonts/`，改 `custom.css` 的 `@font-face`，再改 `conf_common.py` 里的 `_html_font_stack`。Furo 的 CSS 变量注入在 `css_files` 之后，字体栈必须写在主题选项里，写进 CSS 会被覆盖。

想让公式回到 MathJax 默认的 Computer Modern：删掉 `mathjax4_config` 和 `mathjax_path` 这两行配置即可。

---

## 三、构建命令（按机器）

所有命令在**项目根目录**执行。

### Linux / macOS

```bash
# PDF：仅中文（默认）
python3 build.py pdf

# PDF：两种语言一起出
python3 build.py pdf --all

# PDF：严格模式（任何 Sphinx 警告视为错误，推荐发布前使用）
python3 build.py pdf --all --strict

# 网页（Furo 主题）
python3 build.py html --all

# 清空构建产物
python3 build.py clean --all
```

### Windows

```powershell
py -3 build.py pdf
py -3 build.py pdf --all --strict
py -3 build.py html --all
py -3 build.py clean --all
```

### 参数速查

| 参数 | 说明 |
|---|---|
| `pdf` / `html` / `clean` | 构建格式；`clean` 只清理不编译 |
| `-l {zh_CN,en}` | 指定语言，默认 `zh_CN` |
| `--all` | 两种语言都构建 |
| `--strict` | `-W --keep-going`，警告即失败 |
| `--clean` | 构建前先清空该语言产物 |
| `-h` | 查看完整帮助 |

产物位置：`docs/_build/<语言>/pdf/*.pdf` 与 `docs/_build/<语言>/html/index.html`。

PDF 编译的中间产物（`.aux/.log/.toc/.idx/.ind/.out/.xdv/.fls/.fdb_latexmk` 等）统一放在 `docs/_build/<语言>/pdf/_aux/`，`pdf/` 根目录只保留 `.tex`、Sphinx 支撑样式与最终 PDF。

> Windows 特有坑：PDF 被阅读器打开时文件被占用，`clean` 会失败——先关闭 PDF 再重试。

---

## 四、GitHub Actions 自动化

`.github/workflows/build-pdf.yml` 已在每次 push / PR 时自动构建两种语言的 PDF，并上传为 artifact（保留 30 天）。

CI 运行在 Ubuntu 上，无 Inkscape，会自动走 CairoSVG 后端；LaTeX 工具链通过 `apt-get` 安装。无需任何额外配置，把仓库推到 GitHub 即可生效。

---

## 五、目录结构

```
.
├── build.py                       # 构建入口（pdf / html / clean）
├── requirements.txt               # Python 依赖
├── .github/workflows/build-pdf.yml# CI：自动构建 PDF
└── docs/
    ├── conf_common.py             # 公共配置 + SVG 后端探测 + 目录标题按语言切换
    ├── latex_templates/
    │   ├── preamble.tex           # 导言区：字体/颜色/页眉页脚/标题样式
    │   └── titlepage.tex          # 封面版式
    ├── html_templates/
    │   ├── custom.css             # 网页自定义样式 + @font-face
    │   └── fonts/                 # 本地自托管字体（Inter / Noto Sans SC）
    ├── _static/                   # 图片等静态资源
    ├── zh_CN/                     # 中文文档 + conf.py
    └── en/                        # 英文文档 + conf.py
```

---

## 六、参考

- [espressif/esp-docs](https://github.com/espressif/esp-docs)
