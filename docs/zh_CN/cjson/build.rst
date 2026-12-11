.. _sec-build:

集成与构建
==========

本章说明把 cJSON 接入工程的方式、编译期宏的含义，以及源码中的中文注释对编译器编码的要求。

集成方式
--------

.. index::
   single: 集成; 静态库
   single: 集成; 动态库

**方式一：直接把源码加进工程**　这是最省事的做法。把 ``cJSON.h`` 与 ``cJSON.c`` 拷贝到工程里，再把 ``cJSON.c`` 加入编译列表即可。默认情况下 ``CJSON_PUBLIC`` 在 Windows 上展开成 ``__declspec(dllexport)``，在其它平台展开成普通声明，都不影响静态编译。

**方式二：编译成静态库或动态库**　适合多个工程共用同一份实现。

.. code-block:: bash
   :caption: 编译为静态库与动态库

   # 静态库
   gcc -c -O2 -std=c89 -pedantic cJSON.c -o cJSON.o
   ar rcs libcjson.a cJSON.o

   # 动态库：导出符号（Windows 上的默认策略）
   gcc -shared -fPIC -O2 cJSON.c -o libcjson.so

   # 动态库：隐藏符号，只导出 CJSON_API_VISIBILITY 标记的接口
   gcc -shared -fPIC -O2 -fvisibility=hidden -DCJSON_API_VISIBILITY cJSON.c -o libcjson.so

Windows 下用 MSVC 时，编译 DLL 与使用 DLL 需要分别定义导出与导入宏：

.. code-block:: bat
   :caption: MSVC 下生成并使用 DLL

   cl /LD /O2 /utf-8 cJSON.c /Fe:cjson.dll
   :: 调用方需要定义导入宏
   cl /O2 /utf-8 /DCJSON_IMPORT_SYMBOLS app.c cjson.lib

版本与内存接口
--------------

.. c:function:: const char *cJSON_Version(void)

   返回 ``1.7.19`` 形式的版本字符串。

   :return: 指向内部静态缓冲区的字符串，无需释放，但不要在多线程下同时调用。

.. c:function:: void cJSON_InitHooks(cJSON_Hooks *hooks)

   设置内存钩子，替换库内部的 malloc 与 free。

   :param hooks: 提供 ``malloc_fn`` 与 ``free_fn`` 的结构体；传 ``NULL`` 表示恢复默认的 ``malloc`` / ``free`` / ``realloc``。

   只有两个函数指针恰好是标准 ``malloc`` 与 ``free`` 时，库才启用 ``realloc``；否则第三方分配器分配的内存不能交给 ``realloc``，扩容会退化走「新分配、拷贝、释放旧块」的手动路径。

.. c:function:: void *cJSON_malloc(size_t size)

   用当前钩子申请内存，库内部与调用者应使用同一套分配器。

.. c:function:: void cJSON_free(void *object)

   用当前钩子释放内存。由 :c:func:`cJSON_Print` 系列返回的字符串必须用它释放。

编译期宏
--------

.. list-table:: 可用的编译期开关
   :header-rows: 1
   :widths: 35 65

   * - 宏
     - 作用
   * - ``CJSON_HIDE_SYMBOLS``
     - 符号不加任何导出修饰，只在当前模块可见，直接包含源码时使用
   * - ``CJSON_EXPORT_SYMBOLS``
     - 编译 DLL 时导出符号，在 Windows 上是默认值
   * - ``CJSON_IMPORT_SYMBOLS``
     - 使用 DLL 时导入符号，需在调用方定义
   * - ``CJSON_API_VISIBILITY``
     - 非 Windows 平台配合 ``-fvisibility=hidden``，把接口标记为默认可见
   * - ``CJSON_NESTING_LIMIT``
     - 数组与对象的最大嵌套层数，默认 1000
   * - ``CJSON_CIRCULAR_LIMIT``
     - 递归复制的最大深度，默认 10000
   * - ``ENABLE_LOCALES``
     - 启用对 locale 小数点的处理，默认关闭，小数点固定按句点处理

.. note::

   ``cJSON.c`` 会自己定义 ``_CRT_SECURE_NO_DEPRECATE`` 来关闭 MSVC 的 CRT 安全警告，一般无需在工程里重复定义。

编码注意事项
------------

源码中的注释为中文，文件本身是 UTF-8 无 BOM、LF 行尾。

- **GCC 与 Clang**：默认按 UTF-8 处理源文件，无需额外参数。
- **MSVC**：在简体中文 Windows 上控制台代码页通常是 GBK，编译器会把 UTF-8 字节误判为本地编码，对中文注释报 ``C4819`` 之类的警告，只影响注释、不影响语义。加上 ``/utf-8`` 即可彻底消除：

.. code-block:: bat
   :caption: 让 MSVC 按 UTF-8 读取源码

   cl /utf-8 /O2 /c cJSON.c

也可以改用 ``/source-charset:utf-8``。使用 CMake 时把这个选项加给 MSVC 的编译命令即可：

.. code-block:: cmake
   :caption: CMake 中为 MSVC 打开 UTF-8 源码解析

   if(MSVC)
       add_compile_options(/utf-8)
   endif()

常见集成坑
----------

**跨堆释放**　动态库与主程序可能各自链接不同的 CRT。凡是由 cJSON 分配、由你释放的内存一律用 :c:func:`cJSON_free`；凡是由你提供、由 cJSON 释放的，确保是同一套分配器，必要时用 :c:func:`cJSON_InitHooks` 显式统一。

**locale 影响**　默认情况下 cJSON 始终按句点解析与输出小数点，不受 locale 影响。若定义了 ``ENABLE_LOCALES``，解析与输出会各做一次小数点替换，行为随 ``setlocale`` 变化；跨平台交换数据时建议保持默认。

**C89 兼容**　代码遵循 C89，只依赖 ``stddef.h``、``string.h``、``stdio.h``、``math.h``、``stdlib.h``、``limits.h``、``ctype.h`` 与 ``float.h``。若编译器极老，注意其对 ``long long`` 与 ``stdint`` 类特性的支持情况。

**版本不匹配**　``cJSON.c`` 中有编译期检查，头文件与源文件的版本号不一致会直接触发 ``#error``：

.. code-block:: c
   :caption: 源码中的版本一致性检查

   #if (CJSON_VERSION_MAJOR != 1) || (CJSON_VERSION_MINOR != 7) || (CJSON_VERSION_PATCH != 19)
       #error cJSON.h and cJSON.c have different versions. Make sure that both have the same.
   #endif

升级时务必同时替换头文件与源文件，否则会直接编译报错。

构建本书
--------

本书遵循本仓库的多书多语言约定，源码位于 ``docs/zh_CN/cjson/``，用仓库根目录的 ``build.py`` 构建。

.. code-block:: bash
   :caption: 构建本书的 PDF 与网页

   # 只编中文的 cjson 书（PDF 走 XeLaTeX）
   python build.py pdf -l zh_CN -b cjson

   # 发布前用严格模式：任何 Sphinx 警告视为错误
   python build.py pdf -l zh_CN -b cjson --strict

   # 网页版（Furo 主题），便于快速预览
   python build.py html -l zh_CN -b cjson

产物位置为 ``docs/_build/zh_CN/cjson/pdf/cjson_zh.pdf``，LaTeX 中间文件集中在同目录的 ``_aux/`` 下。PDF 需要 XeLaTeX 与 ``latexmk``，以及 ``preamble.tex`` 引用的 ``fncychap``、``titlesec``、Fandol 中文字体等宏包，安装方式见仓库 README。
