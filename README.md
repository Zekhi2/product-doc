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
rm -f docs/zh_CN/manual/chapter1_typography.rst \
      docs/zh_CN/manual/chapter2_tables_svg.rst \
      docs/zh_CN/manual/chapter3_code_api.rst \
      docs/zh_CN/manual/glossary.rst \
      docs/en/manual/overview.rst \
      docs/_static/arch_diagram.svg
```

```powershell
# Windows PowerShell
Remove-Item docs/zh_CN/manual/chapter1_typography.rst, `
             docs/zh_CN/manual/chapter2_tables_svg.rst, `
             docs/zh_CN/manual/chapter3_code_api.rst, `
             docs/zh_CN/manual/glossary.rst, `
             docs/en/manual/overview.rst, `
             docs/_static/arch_diagram.svg -ErrorAction SilentlyContinue
```

**删除后必须同步修改** `docs/zh_CN/manual/index.rst` 与 `docs/en/manual/index.rst` 的 `toctree`，把示例章节名换成你自己的 `.rst` 文件名，否则构建会报 `toctree contains reference to nonexisting document`。删改文档名后还要 `clean` 一次（见第三节），Sphinx 的 `.doctrees` 缓存不会自动忘掉旧文件名。

然后按需改：

- `docs/conf_common.py` 第 1 节的 `DOC_META`：所有书共用的默认品牌信息（作者、版权、版本、封面系列名、组织名、网址）。**单本书要改，不要动这里**——在 `docs/<语言>/<书>/conf.py` 里调用 `apply_doc_meta(globals(), release=..., doc_target=...)` 覆盖，只写差异项；同文件第 3 节控制网页主题与字体栈。
- `docs/conf_common.py` 第 6 节的 `PARAGRAPH_STYLES`：正文首行缩进。中文 `2em`（10pt 正文下正好两个汉字宽）且标题后的首段也缩进；英文 `1.5em` 且标题后的首段顶格。`set_body_indent()` 同时把 Sphinx 默认的段间距清零，改为靠缩进分段；要恢复“段间距 + 无缩进”的默认观感，把该函数里的 `\parskip` 改回 `0.5\baselineskip`。
- `docs/latex_templates/preamble.tex`：色板、字体、页眉页脚（一般无需改）。
- `docs/latex_templates/titlepage.tex`：封面版式。
- `docs/html_templates/custom.css`：网页样式与 `@font-face`；字体文件放在同目录的 `fonts/` 下，本地自托管、离线可读。

**网页字体（正文）**：Inter（西文）+ Noto Sans SC（中文，思源黑体），本地自托管、离线可读，共约 2.3 MB。授权均为 SIL OFL 1.1。

**数学公式字体**：PDF 端用 `\usepackage[varg]{newtxmath}` 把公式从 Computer Modern 换成 Times 系；网页端由 `docs/conf_common.py` 里的 `mathjax4_config` 指定 `mathjax-stix2`（STIX 2，同为 Times 系）来对齐，并把 MathJax 加载脚本换成 `tex-chtml-nofont.js` 避免先下载默认字体。两版公式字形基本一致，但并非同一套字体文件——newtxmath 没有网页版，这是最接近的替代。

换正文字体时：把新 woff2 放进 `fonts/`，改 `custom.css` 的 `@font-face`，再改 `conf_common.py` 里的 `_html_font_stack`。Furo 的 CSS 变量注入在 `css_files` 之后，字体栈必须写在主题选项里，写进 CSS 会被覆盖。

想让公式回到 MathJax 默认的 Computer Modern：删掉 `mathjax4_config` 和 `mathjax_path` 这两行配置即可。

---

## 三、构建命令（按机器）

所有命令在**项目根目录**执行。一本书 = `docs/<语言>/<书名>/` 一个独立 Sphinx 工程，用 `-b/--book` 选择；不写时默认 `manual`。

### Linux / macOS

```bash
# PDF：仅中文的 manual 书（默认）
python3 build.py pdf

# PDF：两种语言的 manual 书一起出
python3 build.py pdf --all

# PDF：只编中文的 pcb 书
python3 build.py pdf -l zh_CN -b pcb

# PDF：只编某本库源码手册（cjson / cmsisdsp / fatfs / flashdb / lwip /
#      lwrb / multibutton / nimble / paho / tinyusb，取 docs/zh_CN/ 下的目录名）
python3 build.py pdf -l zh_CN -b fatfs

# PDF：某语言下所有书（这里会同时编 manual 与 pcb）
python3 build.py pdf -l zh_CN -b all

# PDF：严格模式（任何 Sphinx 警告视为错误，推荐发布前使用）
python3 build.py pdf --all --strict

# 网页（Furo 主题）
python3 build.py html --all

# 清空构建产物
python3 build.py clean --all -b all
```

### Windows

```powershell
py -3 build.py pdf
py -3 build.py pdf --all --strict
py -3 build.py pdf -l zh_CN -b pcb
py -3 build.py html --all
py -3 build.py clean --all -b all
```

### 参数速查

| 参数 | 说明 |
|---|---|
| `pdf` / `html` / `clean` | 构建格式；`clean` 只清理不编译 |
| `-l {zh_CN,en}` | 指定语言，默认 `zh_CN` |
| `-b, --book <名字>` | 指定书目（`docs/<语言>/<名字>/`），或 `all`；默认 `manual` |
| `--all` | 该书目在两种语言下都构建 |
| `--strict` | `-W --keep-going`，警告即失败 |
| `--clean` | 构建前先清空该语言/书目产物 |
| `-h` | 查看完整帮助 |

产物位置：`docs/_build/<语言>/<书名>/pdf/*.pdf` 与 `docs/_build/<语言>/<书名>/html/index.html`。例如：

- `docs/_build/zh_CN/manual/pdf/my_manual_zh.pdf`
- `docs/_build/zh_CN/pcb/pdf/pcb_zh.pdf`
- `docs/_build/en/manual/pdf/my_manual_en.pdf`

PDF 编译的中间产物（`.aux/.log/.toc/.idx/.ind/.out/.xdv/.fls/.fdb_latexmk` 等）统一放在 `docs/_build/<语言>/<书名>/pdf/_aux/`，`pdf/` 根目录只保留 `.tex`、Sphinx 支撑样式与最终 PDF。

> 新增一本书：建 `docs/<语言>/<新书>/`，放 `conf.py` + 根 `index.rst`，`conf.py` 里把 `sys.path` 指向 `../..`（导入 `docs/conf_common.py`），依次调用 `apply_doc_meta(globals(), ...)`、`set_latex_labels(language)`、`set_body_indent(language)`，并声明 `latex_documents` 的输出文件名。`build.py` 会自动发现带 `conf.py` 的子目录，不需要改脚本。

> **书名（`project`）各语言独立**：书名属于该语言的那本书，中文版用中文、英文版用英文，或者两边都用英文，都行——构建只按目录名配对（`docs/zh_CN/manual/` 与 `docs/en/manual/` 各编各的），不会校验标题是否一致。书名含 `&`、`_`、`%` 这类字符时，`project` 保留原文（HTML 用），传给 `latex_documents` 时套一层 `tex_escape(project)`——Sphinx 会把第三个参数原样写进 `\title{}`，一个裸 `&` 就是 `Misplaced alignment tab character &`。
>
> 封面左上 30pt 的 `doc_target` 默认继承 `DOC_META`；要关闭这一行就显式传空：`apply_doc_meta(globals(), doc_target='')`。注意这是"覆盖成空值"，不是"没写"——不传参数才走默认值，`''` 是刻意表达"这本书没有系列名"。
>
> RST 标题下划线短于标题本身会触发 `Title underline too short`；无 `--strict` 时只是警告，加 `--strict` 就是构建失败。

> Windows 特有坑：PDF 被阅读器打开时文件被占用，`clean` 会失败——先关闭 PDF 再重试。

---

## 四、GitHub Actions 自动化

`.github/workflows/build-pdf.yml` 只在**推送 `v*` tag**（或手动触发并指定 tag）时运行：构建 `manual` 书的中英两版 PDF，创建/更新 GitHub Release 并附上成品。普通 `push` 到分支不会触发任何构建。

CI 只编默认书目 `manual`（`build.py` 的 `--book` 默认值）。仓库里其他书目——例如本地增补的 `docs/zh_CN/pcb/`——**源码随仓库上传，但不参与 Release 构建**；需要发布它们时在 tag 工作流里显式加 `-b pcb` 即可。

CI 运行在 Ubuntu 上，无 Inkscape，会自动走 CairoSVG 后端；LaTeX 工具链通过 `apt-get` 安装。无需任何额外配置，把仓库推到 GitHub 即可生效。

---

## 五、目录结构

```
.
├── build.py                       # 构建入口（pdf / html / clean，--book 选书）
├── requirements.txt               # Python 依赖
├── .github/workflows/build-pdf.yml# CI：打 v* tag 时构建 manual 并发布 Release
└── docs/
    ├── conf_common.py             # 公共配置 + SVG 后端探测 + 目录标题按语言切换
    ├── latex_templates/
    │   ├── preamble.tex           # 导言区：字体/颜色/页眉页脚/标题样式
    │   └── titlepage.tex          # 封面版式
    ├── html_templates/
    │   ├── custom.css             # 网页自定义样式 + @font-face
    │   └── fonts/                 # 本地自托管字体（Inter / Noto Sans SC）
    ├── _static/                   # 图片等静态资源（各书共用）
    ├── zh_CN/                # 每本书 = 一个独立的 Sphinx 工程
    │   ├── manual/           # 模板验收示例（CI/Release 只编它）
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── pcb/              # PCB & 3D 打印手册（含 images/）
    │   │   ├── conf.py
    │   │   ├── index.rst …
    │   │   └── images/            # 书内图片，相对路径引用
    │   ├── cjson/            # cJSON 源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── cmsisdsp/         # CMSIS-DSP 源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── fatfs/            # FatFs 源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── flashdb/          # FlashDB 源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── lwip/             # lwIP 协议栈源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── lwrb/             # LwRB 环形缓冲区源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── multibutton/      # MultiButton 源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── nimble/           # Bespoke Nimble 决策模型源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   ├── paho/             # Paho MQTT 嵌入式 C 客户端源码手册
    │   │   ├── conf.py
    │   │   └── index.rst …
    │   └── tinyusb/          # TinyUSB 协议栈源码手册
    │       ├── conf.py
    │       └── index.rst …
    └── en/
        └── manual/
            ├── conf.py
            └── index.rst …
```

每本书的 `conf.py` 位于自己的目录里，`sys.path` 指向上两级导入 `conf_common.py`，并各自声明 `latex_documents` 的输出文件名，因此各本书产出的 `.tex`/`.pdf` 不会互相覆盖。

---

## 六、参考

- [espressif/esp-docs](https://github.com/espressif/esp-docs)
