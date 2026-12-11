.. _sec-build:

集成与构建
==========

本章说明把 MultiButton 接入工程的方式、编译期配置的修改方法，以及源码中文注释对编译器编码的要求。

集成方式
--------

**方式一：直接把源码加进工程**　最省事的做法。把 ``multi_button.h`` 与 ``multi_button.c`` 拷到工程里， ``multi_button.c`` 加入编译列表，并在包含路径中包含头文件所在目录即可。库只依赖 ``stdint.h`` 与 ``string.h``，不需要链接其它库。

.. code-block:: c
   :caption: 最小集成骨架

   #include "multi_button.h"

   uint8_t read_button_gpio(uint8_t button_id)
   {
       /* 按 button_id 读取实际 GPIO，返回 0 或 1 */
       return 0;
   }

   static Button btn;

   void app_init(void)
   {
       button_init(&btn, read_button_gpio, 0, 1);
       button_attach(&btn, BTN_SINGLE_CLICK, on_click, NULL);
       button_start(&btn);
   }

**方式二：编译成静态库**　仓库自带的 Makefile 默认产出静态库 ``build/lib/libmultibutton.a``。

.. code-block:: bash
   :caption: 用 Makefile 构建库与示例

   make                 # 库 + 全部示例
   make library         # 仅静态库
   make shared          # 共享库 libmultibutton.so
   make examples        # 全部示例
   make test            # 构建并运行单元测试
   make clean           # 清理构建产物

**方式三：CMake**　工程提供 ``CMakeLists.txt``，默认只构建库，示例与测试分别由开关控制。

.. code-block:: cmake
   :caption: 用 CMake 引入 MultiButton

   add_subdirectory(MultiButton-master)
   target_link_libraries(your_app PRIVATE multibutton)
   target_compile_features(your_app PRIVATE c_std_99)

.. code-block:: bash
   :caption: 打开示例与测试开关

   cmake -B build -DMULTIBUTTON_BUILD_EXAMPLES=ON -DMULTIBUTTON_BUILD_TESTS=ON
   cmake --build build

配置时间参数
------------

所有时间阈值都在 ``multi_button.h`` 顶部以宏定义。修改时有一条必须遵守的规则：``TICKS_INTERVAL`` 要与 :c:func:`button_ticks` 的实际调用周期一致，否则所有以 tick 计的阈值都会失准。

.. code-block:: c
   :caption: 把 tick 周期改为 10 毫秒并相应延长长按阈值

   #define TICKS_INTERVAL          10
   #define DEBOUNCE_TICKS          3
   #define SHORT_TICKS             (300 / TICKS_INTERVAL)   /* 30 tick */
   #define LONG_TICKS              (1500 / TICKS_INTERVAL)  /* 150 tick */

.. warning::

   ``DEBOUNCE_TICKS`` 写入 3 位位域，最大 7。头文件已加入编译期检查，超过 7 会触发 ``#error``；``PRESS_REPEAT_MAX_NUM`` 受 4 位位域限制，最大 15。

线程安全配置
------------

裸机环境无需任何设置，锁宏默认为空。在 RTOS 中，必须在包含头文件**之前**定义开关和一对锁宏。

.. code-block:: c
   :caption: 在 RTOS 中启用链表锁

   #define MULTIBUTTON_THREAD_SAFE
   #define MULTIBUTTON_LOCK()   osMutexAcquire(btn_mutex, osWaitForever)
   #define MULTIBUTTON_UNLOCK() osMutexRelease(btn_mutex)
   #include "multi_button.h"

开关打开而锁宏缺失时，头文件会直接报 ``#error``。回调在锁外执行，所以普通互斥量就够了，不需要递归锁；回调里调用 :c:func:`button_start` 或 :c:func:`button_stop` 是安全的。

编码注意事项
------------

本仓库的 ``multi_button.h`` 与 ``multi_button.c`` 已加入中文注释，文件本身是 UTF-8 无 BOM、LF 行尾。原有代码与英文注释逐行保留，新增内容全部是注释。

- **GCC 与 Clang**：默认按 UTF-8 读取源文件，无需额外参数。
- **MSVC**：简体中文 Windows 控制台代码页通常是 GBK，编译器可能把 UTF-8 字节误判为本地编码，对中文注释报 ``C4819`` 警告，不影响代码语义。加 ``/utf-8`` 即可消除：

.. code-block:: bat
   :caption: 让 MSVC 按 UTF-8 解析源码

   cl /utf-8 /O2 /c multi_button.c

使用 CMake 时可统一给 MSVC 加编译选项：

.. code-block:: cmake
   :caption: CMake 中为 MSVC 打开 UTF-8 源码解析

   if(MSVC)
       add_compile_options(/utf-8)
   endif()

常见集成坑
----------

**初始化顺序**　:c:func:`button_init` 会清零整个结构，必须先 init 再 attach；顺序颠倒会让刚注册的回调被清掉。

**事件重复读取**　:c:func:`button_get_event` 不清除事件字段。轮询方式下要自己与上次的值比较，长按保持事件尤其容易重复处理。

**回调在中断上下文**　若 :c:func:`button_ticks` 放在定时器中断中，回调就运行在中断上下文，必须短小、不阻塞。建议在回调里只置标志位，把实际工作放到主循环。

**单击事件延迟**　单击与双击是在短按窗口超时后才结算的，默认从松手到事件产生有 ``SHORT_TICKS`` 的延迟。若业务对实时性敏感，可直接消费 ``BTN_PRESS_UP``。

版本一致性
----------

头文件中的版本宏为 ``MULTIBUTTON_VERSION_MAJOR``、``MULTIBUTTON_VERSION_MINOR`` 与 ``MULTIBUTTON_VERSION_PATCH``，当前对应 1.1.1。升级时请同时替换头文件与源文件，避免 API 声明与实现不一致；CMakeLists.txt 中的 ``project(... VERSION 1.1.1)`` 也需同步。

构建本书
--------

本书遵循本仓库的多书多语言约定，源码位于 ``docs/zh_CN/multibutton/``，用仓库根目录的 ``build.py`` 构建。

.. code-block:: bash
   :caption: 构建本书的 PDF 与网页

   # 只编中文的 multibutton 书（PDF 走 XeLaTeX）
   python build.py pdf -l zh_CN -b multibutton

   # 发布前用严格模式：任何 Sphinx 警告视为错误
   python build.py pdf -l zh_CN -b multibutton --strict

   # 网页版（Furo 主题），便于快速预览
   python build.py html -l zh_CN -b multibutton

产物位置为 ``docs/_build/zh_CN/multibutton/pdf/multibutton_zh.pdf``，LaTeX 中间文件集中在同目录的 ``_aux/`` 下。PDF 需要 XeLaTeX 与 ``latexmk``，以及 ``preamble.tex`` 引用的 ``fncychap``、``titlesec``、Fandol 中文字体等宏包，安装方式见仓库 README。
