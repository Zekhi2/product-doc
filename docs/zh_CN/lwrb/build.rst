.. _sec-build:

集成与构建
==========

本章说明把 LwRB 接入工程的方式、两个关键编译宏的含义、源码中文注释对编译器编码的要求，以及扩展函数的使用。

集成方式
--------

.. index::
   single: 集成; CMake
   single: 集成; 静态库

**方式一：CMake 子目录**　把 ``lwrb`` 目录加进工程并链接目标即可。

.. code-block:: cmake
   :caption: 作为 CMake 子目录引入

   add_subdirectory(path/to/lwrb/lwrb)
   target_link_libraries(${PROJECT_NAME} PRIVATE lwrb)

若还需要扩展函数，改链接 ``lwrb_ex`` 目标即可获得 :c:func:`lwrb_overwrite` 与 :c:func:`lwrb_move`。编译选项与宏可通过 ``LWRB_COMPILE_OPTIONS`` 和 ``LWRB_COMPILE_DEFINITIONS`` 传入。

**方式二：手工加入源码**　把 ``lwrb/src/include`` 加入头文件搜索路径，再把 ``lwrb/src/lwrb/lwrb.c``（以及需要的 ``lwrb_ex.c``）加入编译列表。库只依赖 C 标准库，不涉及平台相关代码。

**方式三：PlatformIO**　在 ``platformio.ini`` 里加入 ``lib_deps = majerle/LwRB``，直接从 Registry 拉取。

编译期宏
--------

.. list-table:: 两个关键编译宏
   :header-rows: 1
   :widths: 30 70

   * - 宏
     - 作用
   * - ``LWRB_DISABLE_ATOMIC``
     - 关闭 C11 原子操作。读写指针退化为普通变量，库内不再提供任何顺序与可见性保证，并发安全完全由应用负责
   * - ``LWRB_DEV``
     - 启用扩展实现。定义后 ``lwrb_ex.c`` 才会编译出 :c:func:`lwrb_overwrite` 与 :c:func:`lwrb_move`

默认情况下库用 ``stdatomic.h`` 的原子类型承载指针，即使在原生字长小于 ``lwrb_sz_t`` 的架构（例如 8 位 AVR）上也能保证读写无竞争。只有在目标平台或编译器不支持 C11 原子、且应用已自行做好同步时，才考虑定义 ``LWRB_DISABLE_ATOMIC``。

扩展函数
--------

两个扩展函数会同时改动读写指针，因此不属于「单写单读无锁」模型，跨上下文使用需要加锁。它们声明在头文件里，实现在 ``lwrb_ex.c``，仅在定义 ``LWRB_DEV`` 时可用。

.. c:function:: lwrb_sz_t lwrb_overwrite(lwrb_t *buff, const void *data, lwrb_sz_t btw)

   覆盖写：空间不足时丢弃最老的数据，保证整块新数据都写进去，始终返回 ``btw``。

   :param buff: 缓冲区句柄。
   :param data: 待写入数据。
   :param btw: 数据长度。
   :return: 请求写入的字节数 ``btw``。

   若 ``btw`` 超过总容量 ``size - 1``，先复位缓冲区，只保留输入数据的最后 ``max_cap`` 字节；否则当空闲不足时，先用 :c:func:`lwrb_skip` 跳过 ``btw - free`` 字节腾出空间，再按常规写入。因为内部动了读指针，读写两端必须是同一线程 / 中断，或有互斥量保护。

.. c:function:: lwrb_sz_t lwrb_move(lwrb_t *dest, lwrb_t *src)

   把源缓冲区的数据搬到目标缓冲区，返回实际搬移的字节数。

   :param dest: 目标缓冲区，作为写端。
   :param src: 源缓冲区，作为读端，操作成功后其读指针被推进。

   可搬移量取 ``min(src 有效数据, dest 空闲空间)``。循环里每次取两端「连续可读长度」与「连续可写长度」的较小值，逐字节拷贝后用 :c:func:`lwrb_advance` 推进目标写指针、用 :c:func:`lwrb_skip` 推进源读指针，直到搬完。线程安全前提是调用者是 ``src`` 的唯一读者且是 ``dest`` 的唯一写者。

编码注意事项
------------

三个核心源文件已加上中文注释，文件本身是 UTF-8 无 BOM、纯 LF 行尾。

- **GCC 与 Clang**：默认按 UTF-8 处理源文件，无需额外参数。
- **MSVC**：在简体中文 Windows 上控制台代码页通常是 GBK，编译器可能把 UTF-8 字节误判为本地编码，对中文注释报 ``C4819`` 警告——只影响注释、不影响代码语义。加 ``/utf-8`` 即可消除：

.. code-block:: bat
   :caption: 让 MSVC 按 UTF-8 读取源码

   cl /utf-8 /O2 /c lwrb.c

   使用 CMake 时，可针对 MSVC 追加编译选项：

.. code-block:: cmake
   :caption: CMake 中为 MSVC 打开 UTF-8 源码解析

   if(MSVC)
       add_compile_options(/utf-8)
   endif()

构建本书
--------

本书遵循本仓库的多书多语言约定，源码位于 ``docs/zh_CN/lwrb/``，用仓库根目录的 ``build.py`` 构建。

.. code-block:: bash
   :caption: 构建本书的 PDF 与网页

   # 只编中文的 lwrb 书（PDF 走 XeLaTeX）
   python build.py pdf -l zh_CN -b lwrb

   # 发布前用严格模式：任何 Sphinx 警告视为错误
   python build.py pdf -l zh_CN -b lwrb --strict

   # 网页版（Furo 主题），便于快速预览
   python build.py html -l zh_CN -b lwrb

产物位置为 ``docs/_build/zh_CN/lwrb/pdf/lwrb_zh.pdf``，LaTeX 中间文件集中在同目录的 ``_aux/`` 下。PDF 需要 XeLaTeX 与 ``latexmk``，以及 ``preamble.tex`` 引用的 ``fncychap``、``titlesec``、Fandol 中文字体等宏包，安装方式见仓库 README。
