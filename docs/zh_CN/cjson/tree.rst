.. _sec-tree:

树编辑：创建、增删改与遍历
==========================

本章按「创建、挂接、摘除与替换、复制与比较」的顺序组织，这也是构造一棵 JSON 树的正常顺序。所有编辑操作都只改指针，不搬动数据，因此单次操作的开销与树的规模无关。

创建节点
--------

.. index::
   single: 创建; 节点
   single: cJSON_CreateObject

.. list-table:: 基础创建函数
   :header-rows: 1
   :widths: 39 28 33

   * - 函数
     - 类型
     - 初始值
   * - ``cJSON_CreateNull()``
     - ``cJSON_NULL``
     - 无
   * - ``cJSON_CreateTrue()``
     - ``cJSON_True``
     - 只置类型，``valueint`` 仍为 0
   * - ``cJSON_CreateFalse()``
     - ``cJSON_False``
     - 无
   * - ``cJSON_CreateBool(b)``
     - ``cJSON_True`` 或 ``cJSON_False``
     - 由 ``b`` 决定
   * - ``cJSON_CreateNumber(num)``
     - ``cJSON_Number``
     - ``valuedouble`` 为 ``num``，``valueint`` 已饱和
   * - ``cJSON_CreateString(s)``
     - ``cJSON_String``
     - 复制一份 ``s``
   * - ``cJSON_CreateRaw(raw)``
     - ``cJSON_Raw``
     - 复制一份已经是 JSON 的原文
   * - ``cJSON_CreateArray()``
     - ``cJSON_Array``
     - 空数组
   * - ``cJSON_CreateObject()``
     - ``cJSON_Object``
     - 空对象

全部返回新节点，内存不足返回 ``NULL``。新节点尚未挂到任何父节点上，此时由调用者负责释放；一旦成功挂接，所有权就转移给父节点。

.. c:function:: cJSON *cJSON_CreateString(const char *string)

   创建字符串节点，内部会复制 ``string``，因此调用者传入的缓冲区随后可以自由释放。

   :param string: 以 ``'\0'`` 结尾的字符串；传 ``NULL`` 时复制失败，返回 ``NULL``。
   :return: 新节点；失败返回 ``NULL``。

.. c:function:: cJSON *cJSON_CreateRaw(const char *raw)

   创建「原始 JSON」节点。内容会被原样写入输出，不再解析也不再转义，相当于一个可以塞入任意 JSON 片段的后门。

   :param raw: 必须是合法 JSON 文本；非法内容会直接产生非法输出。
   :return: 新节点；失败返回 ``NULL``。

.. c:function:: cJSON *cJSON_CreateStringReference(const char *string)

   创建字符串的引用节点，只保存指针，不复制，:c:func:`cJSON_Delete` 时也不会释放它。

   :param string: 生命周期必须长于这棵树，例如字面量或静态表。
   :return: 新节点；失败返回 ``NULL``。

   同族还有 :c:func:`cJSON_CreateObjectReference` 与 :c:func:`cJSON_CreateArrayReference`，分别对已有对象的成员链表、已有数组的元素链表建立只读引用。

.. c:function:: cJSON *cJSON_CreateIntArray(const int *numbers, int count)

   由 C 的 ``int`` 数组批量创建 JSON 数组，每个元素都会被复制成独立节点。

   :param numbers: 源数组。
   :param count: 元素个数，不能超过 ``numbers`` 的实际长度。
   :return: 新数组节点；失败返回 ``NULL``。

   同族函数有 ``cJSON_CreateFloatArray``、``cJSON_CreateDoubleArray`` 与 ``cJSON_CreateStringArray``，参数形式相同。

挂接节点
--------

.. c:function:: cJSON_bool cJSON_AddItemToArray(cJSON *array, cJSON *item)

   把 ``item`` 追加到 ``array`` 成员链表的末尾。

   :param array: 目标数组或对象。
   :param item: 待挂接的节点；不能为 ``NULL``，也不能与 ``array`` 相同。
   :return: 成功返回 1，失败返回 0。

   内部利用 ``child->prev`` 这个尾指针直接定位末尾元素，因此追加是 O(1) 的。

.. c:function:: cJSON_bool cJSON_AddItemToObject(cJSON *object, const char *string, cJSON *item)

   把 ``item`` 挂到对象上并设置键名，键名会被复制一份，对象独立拥有它。

   :param object: 目标对象。
   :param string: 键名。
   :param item: 待挂接的节点。
   :return: 成功返回 1，失败返回 0。

.. c:function:: cJSON_bool cJSON_AddItemToObjectCS(cJSON *object, const char *string, cJSON *item)

   与 :c:func:`cJSON_AddItemToObject` 相同，但键名只保存指针，并置上 ``cJSON_StringIsConst`` 标志。

   仅当键名是字面量或生命周期长于整棵树时才能使用；此后若要改写 ``item->string``，必须先确认 ``(item->type & cJSON_StringIsConst) == 0``。

.. c:function:: cJSON_bool cJSON_AddItemReferenceToArray(cJSON *array, cJSON *item)

   不把 ``item`` 本身挂上去，而是挂一个引用它的外壳节点（带 ``cJSON_IsReference``）。这样原树结构不会被破坏，删除新树时也不会连带释放原节点，适合把已有子树在多处复用。

.. c:function:: cJSON_bool cJSON_AddItemReferenceToObject(cJSON *object, const char *string, cJSON *item)

   同上，挂到对象并指定键名。

.. note::

   **所有权转移**：挂接成功后不要再用原指针释放该节点，也不要把它挂到第二个父节点上，否则会造成双重释放。需要一处数据多处使用时，请用 ``cJSON_AddItemReference*`` 系列。

.. list-table:: 创建与挂接一步到位的便捷函数
   :header-rows: 1
   :widths: 46 54

   * - 函数
     - 说明
   * - ``cJSON_AddNullToObject(obj, name)``
     - 创建 ``null`` 并挂到对象上
   * - ``cJSON_AddTrueToObject(obj, name)``
     - 创建 ``true``
   * - ``cJSON_AddFalseToObject(obj, name)``
     - 创建 ``false``
   * - ``cJSON_AddBoolToObject(obj, name, b)``
     - 创建布尔值
   * - ``cJSON_AddNumberToObject(obj, name, n)``
     - 创建数字
   * - ``cJSON_AddStringToObject(obj, name, s)``
     - 创建字符串并复制内容
   * - ``cJSON_AddRawToObject(obj, name, raw)``
     - 创建原始 JSON 片段
   * - ``cJSON_AddObjectToObject(obj, name)``
     - 创建空子对象并返回它，便于继续填充
   * - ``cJSON_AddArrayToObject(obj, name)``
     - 创建空子数组并返回它，便于继续填充

这一族都成功返回新节点，失败返回 ``NULL``；失败时会自行释放刚创建的节点，不会泄漏。

摘除与删除
----------

二者的区别只有一句话：Detach 把节点从链表上摘下来但不释放，Delete 摘下来并立即释放。

.. c:function:: cJSON *cJSON_DetachItemViaPointer(cJSON *parent, cJSON * const item)

   按指针把 ``item`` 从 ``parent`` 的成员链表中摘除。

   :param parent: 父节点，数组或对象皆可。
   :param item: 要摘除的成员，必须确实属于 ``parent``。
   :return: 被摘下的节点，其 ``next`` 与 ``prev`` 已置空；参数非法返回 ``NULL``。

   摘下来的节点成为独立节点，重新归调用者所有，需要自行释放。

.. c:function:: cJSON *cJSON_DetachItemFromArray(cJSON *array, int which)

   按下标摘除数组元素；``which`` 为负或越界返回 ``NULL``。

.. c:function:: void cJSON_DeleteItemFromArray(cJSON *array, int which)

   按下标删除数组元素，即摘除后立刻释放。

.. c:function:: cJSON *cJSON_DetachItemFromObject(cJSON *object, const char *string)

   按键名摘除对象成员，大小写不敏感。

.. c:function:: cJSON *cJSON_DetachItemFromObjectCaseSensitive(cJSON *object, const char *string)

   按键名摘除对象成员，大小写敏感。

.. c:function:: void cJSON_DeleteItemFromObject(cJSON *object, const char *string)

   按键名删除对象成员，大小写不敏感。

.. c:function:: void cJSON_DeleteItemFromObjectCaseSensitive(cJSON *object, const char *string)

   按键名删除对象成员，大小写敏感。

插入与替换
----------

.. c:function:: cJSON_bool cJSON_InsertItemInArray(cJSON *array, int which, cJSON *newitem)

   在 ``which`` 位置插入 ``newitem``，原位置及其后的元素整体后移。

   :param array: 目标数组。
   :param which: 目标下标；超出范围时退化为追加到末尾。
   :param newitem: 待插入的节点。
   :return: 成功返回 1，失败返回 0。

   所谓后移只是逻辑上的，链表只改指针，不会搬动任何数据。

.. c:function:: cJSON_bool cJSON_ReplaceItemViaPointer(cJSON * const parent, cJSON * const item, cJSON * replacement)

   用 ``replacement`` 顶替链表中的 ``item``，接好前后指针后立即释放 ``item``。

   :param parent: 父节点，且必须已有子元素。
   :param item: 被替换的成员。
   :param replacement: 新成员；与原成员相同则直接返回成功。
   :return: 成功返回 1，失败返回 0。

   若 ``item`` 是首元素会同步修改 ``parent->child``；若是末元素还会同步尾指针 ``child->prev``。替换完成后 ``item`` 已被释放，不要再使用它。

.. c:function:: cJSON_bool cJSON_ReplaceItemInArray(cJSON *array, int which, cJSON *newitem)

   按下标替换数组元素。

.. c:function:: cJSON_bool cJSON_ReplaceItemInObject(cJSON *object, const char *string, cJSON *newitem)

   按键名替换对象成员，大小写不敏感，会先把 ``newitem`` 的键名改成 ``string``。

.. c:function:: cJSON_bool cJSON_ReplaceItemInObjectCaseSensitive(cJSON *object, const char *string, cJSON *newitem)

   同上，键名比较大小写敏感。

复制与比较
----------

.. c:function:: cJSON *cJSON_Duplicate(const cJSON *item, cJSON_bool recurse)

   复制一个节点。

   :param item: 源节点。
   :param recurse: 非 0 表示连同整棵子树深拷贝；为 0 时只复制当前节点，不复制子元素。
   :return: 全新节点；失败返回 ``NULL``。

   返回节点的 ``next`` 与 ``prev`` 均为 ``NULL``，是一个独立的单节点，内存由调用者负责释放。源节点上的 ``cJSON_IsReference`` 标志会被清除，副本真正拥有自己的数据。递归深度受 ``CJSON_CIRCULAR_LIMIT`` 限制，即使源结构被构造成环形也能安全失败，而不是无限递归。

.. c:function:: cJSON_bool cJSON_Compare(const cJSON * const a, const cJSON * const b, const cJSON_bool case_sensitive)

   递归比较两棵 JSON 树是否相等。

   :param a: 第一棵树。
   :param b: 第二棵树。
   :param case_sensitive: 对象键名是否区分大小写。
   :return: 相等返回 1，否则返回 0。

   比较规则：

   - 类型不同直接判不等，任一为 ``NULL`` 或无效类型也判不等；
   - 布尔与 ``null`` 只要类型相同即相等；
   - 数字用近似相等判定，差值不超过两者最大绝对值的一个机器精度，因此 ``0.1 + 0.2`` 与 ``0.3`` 这类浮点误差不会造成误判；
   - 字符串与原始片段用 ``strcmp``；
   - 数组逐元素比较，且长度必须一致；
   - 对象要求双向包含，即 ``a`` 的每个键在 ``b`` 中都有相等的值、反之亦然，因此不会把 ``b`` 是 ``a`` 的超集误判为相等。代价是 O(n²)。

压缩文本
--------

.. c:function:: void cJSON_Minify(char *json)

   原地压缩一段 JSON 文本：去掉所有空白（空格、``\t``、``\r``、``\n``）与注释（``//`` 与块注释），字符串内部内容原样保留。

   :param json: 必须可读可写的 JSON 文本，不能传入字符串常量。

   它是原地改写：读游标与写游标在同一块内存上，写游标永远不超前于读游标，所以直接覆盖是安全的。转换后的文本仍以 ``'\0'`` 结尾。

.. warning::

   把字符串常量传进来，例如 ``cJSON_Minify("{\"a\": 1}")``，会因写入只读内存而崩溃。

遍历
----

.. c:macro:: cJSON_ArrayForEach(element, array)

   遍历数组或对象的直接子元素，内部沿 ``next`` 链表推进，对空指针安全。

.. code-block:: c
   :caption: 遍历对象的全部成员

   cJSON *element = NULL;
   cJSON_ArrayForEach(element, root)
   {
       /* element 依次是每个成员；这里可以读 element->string 得到键名 */
       if (cJSON_IsNumber(element))
       {
           printf("%s = %d\n", element->string, element->valueint);
       }
   }

展开后等价于 ``for (element = (array != NULL) ? (array)->child : NULL; element != NULL; element = element->next)``。宏里没有下标，需要下标时请自行维护计数器；遍历过程中不要删除或插入兄弟节点，否则 ``element->next`` 可能已被释放。
