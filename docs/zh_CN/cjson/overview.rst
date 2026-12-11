.. _sec-overview:

设计与数据结构
==============

cJSON 的设计目标只有两条：用最少的代码完成 JSON 的读写，并且不依赖除标准 C 库以外的任何东西。围绕这两条目标，它选择了「链表套链表」的数据模型与「所有分配都经过函数指针」的内存策略。这两件事决定了后面每个接口的行为，因此先在本章立住。

节点结构
--------

一个 ``cJSON`` 节点既是 **一个 JSON 值**，又是 **一条链表上的结点**。数组元素之间、对象的各个键值对之间都通过 ``next`` / ``prev`` 串成双向链表，父节点的 ``child`` 指向这条子链表的首元素。

.. c:struct:: cJSON

   节点结构体。所有 JSON 值（标量、数组、对象）都用同一个结构表示，靠 ``type`` 区分。

   .. c:member:: struct cJSON *next

      同一层级上的后继结点，即数组的下一个元素，或对象的下一个成员。

   .. c:member:: struct cJSON *prev

      同一层级上的前驱结点。注意它有一个特殊语义：数组或对象 **首元素的** ``prev`` 被复用为指向末尾元素的尾指针，用于 O(1) 追加，因此它不是严格意义上的双向链表，遍历时不要依赖 ``prev`` 往回走。

   .. c:member:: struct cJSON *child

      数组或对象的第一个子元素；其它类型该字段为 ``NULL``。

   .. c:member:: int type

      节点类型。低 8 位是真实类型，高位是附加标志位，因此判断类型必须写成 ``(item->type & 0xFF) == cJSON_Number`` 这种形式。

   .. c:member:: char *valuestring

      字符串值（``cJSON_String``）或原始 JSON 文本（``cJSON_Raw``）的堆内存。节点作为对象成员时，键名放在 ``string`` 而不是这里。

   .. c:member:: int valueint

      数字的整数近似值，已饱和到 ``int`` 范围内。写入该字段已废弃，请使用 :c:func:`cJSON_SetNumberValue`，否则 ``valueint`` 与 ``valuedouble`` 会不一致。

   .. c:member:: double valuedouble

      数字的真实值（双精度），是 ``cJSON_Number`` 的主存储。

   .. c:member:: char *string

      节点作为对象成员时的键名；数组元素与根节点该字段为 ``NULL``。

于是整棵 JSON 树是「链表套链表」：``child`` 指向下一层，``next`` 指向同层下一个。以 ``{"a":[1,2],"b":"x"}`` 为例：

.. code-block:: none
   :caption: 节点树的链接关系

   {"a":[1,2],"b":"x"}
     |
     root -- child --> "a" -- next --> "b"
                        |               |
                        child           valuestring = "x"
                        |
                        1 -- next --> 2

类型与标志位
------------

八种类型各占一个二进制位，这样才有位置留给两个附加标志。

.. list-table:: 类型常量
   :header-rows: 1
   :widths: 26 14 60

   * - 常量
     - 值
     - 说明
   * - ``cJSON_Invalid``
     - 0
     - 无效类型，通常表示尚未初始化或类型判断失败
   * - ``cJSON_False``
     - ``1 << 0``
     - 布尔假
   * - ``cJSON_True``
     - ``1 << 1``
     - 布尔真
   * - ``cJSON_NULL``
     - ``1 << 2``
     - JSON 的 ``null``
   * - ``cJSON_Number``
     - ``1 << 3``
     - 数字，值在 ``valuedouble`` 与 ``valueint``
   * - ``cJSON_String``
     - ``1 << 4``
     - 字符串，值在 ``valuestring``
   * - ``cJSON_Array``
     - ``1 << 5``
     - 数组，元素挂在 ``child`` 链表上
   * - ``cJSON_Object``
     - ``1 << 6``
     - 对象，成员挂在 ``child`` 链表上，键名在 ``string``
   * - ``cJSON_Raw``
     - ``1 << 7``
     - 原始 JSON 片段，输出时原样拼入

.. list-table:: 附加标志位（第 9、10 位）
   :header-rows: 1
   :widths: 34 66

   * - 常量
     - 含义
   * - ``cJSON_IsReference`` (256)
     - 该节点只是引用，不拥有子节点和字符串，``cJSON_Delete`` 时不会释放它们
   * - ``cJSON_StringIsConst`` (512)
     - 键名 ``string`` 指向常量字符串（如字面量），释放时不需要、也不能 ``free``

由此可得三条使用规则：提取类型用 ``item->type & 0xFF``；判断是否引用节点用 ``item->type & cJSON_IsReference``；写 ``item->string`` 之前必须先确认 ``(item->type & cJSON_StringIsConst) == 0``，否则会写进只读的常量区。

内存所有权
----------

这是使用 cJSON 时崩溃与泄漏的头号来源，记住三条即可：谁分配、谁释放。

.. list-table:: 分配与释放的配对关系
   :header-rows: 1
   :widths: 32 42 26

   * - 得到的对象
     - 来源
     - 释放方式
   * - 节点树
     - ``cJSON_Parse`` 系列、``cJSON_Create*`` 系列
     - ``cJSON_Delete``
   * - JSON 文本
     - ``cJSON_Print`` / ``cJSON_PrintUnformatted`` / ``cJSON_PrintBuffered``
     - ``cJSON_free``，或自定义的 ``free_fn``
   * - 调用者提供的缓冲区
     - ``cJSON_PrintPreallocated``
     - 调用者自己管理，cJSON 不参与分配与释放

.. warning::

   ``cJSON_free`` 与 ``free`` 在默认配置下等价，但一旦用 ``cJSON_InitHooks`` 换了分配器，就必须使用 ``cJSON_free``，否则会出现「库内分配、库外释放」的跨堆错误，在 Windows 多 CRT 场景下会直接崩溃。

释放整棵树只有一个入口：

.. c:function:: void cJSON_Delete(cJSON *item)

   递归释放整棵树。

   :param item: 树中任意节点；为 ``NULL`` 时什么都不做。

   它会沿 ``next`` 链表逐个处理节点：非引用节点才递归释放 ``child`` 与 ``valuestring``，非常量键才释放 ``string``，最后释放节点自身。因此对同一棵树重复调用会造成双重释放，调用后请立即把指针置空。

子节点的所有权在挂接时转移：:c:func:`cJSON_AddItemToArray` 或 :c:func:`cJSON_AddItemToObject` 成功后，这个节点就归父节点所有，父节点析构时会一并释放；而 ``cJSON_DetachItem*`` 是把节点摘下来、不释放，摘下来的节点重新归调用者所有。

全局状态与线程安全
------------------

.. index::
   single: 线程安全
   single: cJSON_InitHooks

库内有两处全局变量：分配器 ``global_hooks`` 由 :c:func:`cJSON_InitHooks` 修改，进程内共享；错误位置 ``global_error`` 记录最近一次解析失败的位置，供 :c:func:`cJSON_GetErrorPtr` 读取。两者都是全局变量，因此 **cJSON 不是线程安全的**。多线程环境请让每个线程各自解析各自的输入，不要在别的线程解析期间去读 ``cJSON_GetErrorPtr``，或者用锁把解析阶段串行化。

安全限制
--------

.. list-table:: 内置的边界保护
   :header-rows: 1
   :widths: 25 37 38

   * - 限制
     - 作用
     - 默认值与覆盖方式
   * - 嵌套层数
     - 数组或对象递归解析的最大深度，防止超深嵌套打爆调用栈
     - ``CJSON_NESTING_LIMIT``，默认 1000
   * - 递归复制深度
     - 深拷贝等递归操作的层数上限，防止环形结构导致无限递归
     - ``CJSON_CIRCULAR_LIMIT``，默认 10000
   * - 输入长度
     - 所有读取都经 ``can_read`` 与 ``can_access_at_index`` 做边界检查
     - 无需配置
   * - 数字范围
     - ``valueint`` 超出 ``int`` 范围时饱和到 ``INT_MAX`` 或 ``INT_MIN``
     - 固定行为，``valuedouble`` 不受影响

两个上限都可在编译时用 ``-DCJSON_NESTING_LIMIT=...`` 之类的参数覆盖。另外 :c:func:`cJSON_GetArraySize` 的返回值类型是 ``int``，元素个数超过 ``INT_MAX`` 时会溢出，源码中带有 ``FIXME`` 注释，属于受 API 返回值类型限制而无法修复的已知问题。
