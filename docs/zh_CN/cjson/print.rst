.. _sec-print:

输出：从节点树到文本
====================

输出方向只有一条链路：把节点树递归渲染成字符流。四种公共接口的区别在于「要不要格式化」与「内存由谁负责」，理解这一点就能选对接口。

四种输出方式
------------

.. index::
   single: 输出; cJSON_Print
   single: 输出; 固定缓冲区

.. list-table::
   :header-rows: 1
   :widths: 39 15 46

   * - 函数
     - 格式
     - 适用场景
   * - ``cJSON_Print``
     - 美化
     - 调试打印、日志、给人看的配置文件
   * - ``cJSON_PrintUnformatted``
     - 紧凑
     - 网络传输、写入存储，体积最小
   * - ``cJSON_PrintBuffered``
     - 由参数决定
     - 已知大致输出大小时减少扩容次数
   * - ``cJSON_PrintPreallocated``
     - 由参数决定
     - 嵌入式与实时系统，禁止动态分配

.. c:function:: char *cJSON_Print(const cJSON *item)

   渲染成带缩进与换行的 JSON 文本，便于人阅读。

   :param item: 任意节点，标量、数组、对象都可以。
   :return: 以 ``'\0'`` 结尾的堆字符串；失败返回 ``NULL``。

   返回值必须用 :c:func:`cJSON_free` 释放。

.. c:function:: char *cJSON_PrintUnformatted(const cJSON *item)

   渲染成紧凑 JSON，不含任何多余空白。

   :return: 堆字符串；失败返回 ``NULL``。

.. c:function:: char *cJSON_PrintBuffered(const cJSON *item, int prebuffer, cJSON_bool fmt)

   由调用者给出初始缓冲区大小，减少内部扩容次数。

   :param item: 待输出的节点。
   :param prebuffer: 估计的最终长度；估得准可以少几次扩容，估小了也能自动扩容。
   :param fmt: 非 0 输出美化格式，0 输出紧凑格式。
   :return: 堆字符串；失败返回 ``NULL``。

.. c:function:: cJSON_bool cJSON_PrintPreallocated(cJSON *item, char *buffer, const int length, const cJSON_bool format)

   输出到调用者提供的固定缓冲区，不允许内部扩容。

   :param item: 待输出的节点。
   :param buffer: 调用者提供的可写缓冲区。
   :param length: 缓冲区容量，单位为字节。
   :param format: 非 0 输出美化格式，0 输出紧凑格式。
   :return: 成功返回 1，空间不足或参数非法返回 0。

   由于 cJSON 对所需空间的估算并非百分之百精确，官方建议按「实际需要加 5 字节」来分配。失败时缓冲区内容不可用，调用者也无需释放它。

输出管线
--------

.. code-block:: none
   :caption: 两个常用入口共用的渲染链路

   cJSON_Print(item) / cJSON_PrintUnformatted(item)
     -> print(item, format, &global_hooks)
          -> 分配 256 字节的初始 printbuffer
          -> print_value()  按 type & 0xFF 分派
               -> print_number() / print_string() -> print_string_ptr()
               -> print_array() / print_object()        递归回 print_value
          -> update_offset()  把游标推进到已写入内容的末尾
          -> 收缩缓冲区：有 realloc 就 realloc，否则分配恰好大小后拷贝并释放旧块

其中 ``ensure(buffer, needed)`` 负责保证后面还能写下 ``needed`` 字节，容量不足时按两倍扩容；当 ``noalloc`` 为真（即 :c:func:`cJSON_PrintPreallocated` 路径）时直接返回失败，绝不偷偷申请内存。

格式细节
--------

**数字**　由 ``print_number`` 处理，规则有四条：``NaN`` 与 ``Infinity`` 一律输出 ``null``，因为 JSON 规范没有这两种值；能用整数无损表示时输出整数形式，例如 ``1`` 而不是 ``1.0``；否则先尝试 15 位有效数字，用 ``strtod`` 回读验证，不能还原原值再退到 17 位，即 ``double`` 的完全精度；最后把 locale 小数点统一换回句点，保证输出一定是合法 JSON。

**字符串**　由 ``print_string_ptr`` 处理。它先统计需要转义的字符数，一次申请够空间，然后分两条路径写：无需转义时整块 ``memcpy``，最快；有转义时逐字符复制，引号、反斜杠、``\b``、``\f``、``\n``、``\r``、``\t`` 用短转义，所有小于 32 的控制字符统一转成 ``\u00XX``。非 ASCII 字节（UTF-8 多字节序列）原样输出，不做 ``\u`` 转换。

**对象**　格式化输出时，每个成员前按当前缩进层级输出相应个数的制表符，成员之间用逗号加换行分隔，最后一个成员之后不加逗号。

示例
----

.. code-block:: c
   :caption: 三种输出的用法与配对释放

   cJSON *obj = cJSON_CreateObject();
   cJSON_AddStringToObject(obj, "name", "cJSON");
   cJSON_AddNumberToObject(obj, "ver", 1.7);
   cJSON_AddBoolToObject(obj, "ok", 1);

   char *pretty = cJSON_Print(obj);             /* 美化 */
   char *compact = cJSON_PrintUnformatted(obj); /* 紧凑 */
   printf("%s\n%s\n", pretty, compact);
   cJSON_free(pretty);
   cJSON_free(compact);

   char buf[512];
   if (!cJSON_PrintPreallocated(obj, buf, (int)sizeof(buf) - 5, 1))
   {
       /* 空间不足，换更大的缓冲区 */
   }
   cJSON_Delete(obj);

.. warning::

   分配与释放在哪种方式下发生，就成对使用哪种方式。不要把 :c:func:`cJSON_Print` 的返回值交给 ``free`` 以外的其他分配器，也不要对 :c:func:`cJSON_PrintPreallocated` 的缓冲区调用 :c:func:`cJSON_free`。
