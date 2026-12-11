.. _sec-access:

查询、类型判断与赋值
====================

遍历节点树只需两类动作：按键或下标取到子节点，判断类型并取出值。本页把这两类接口与修改标量值的宏放在一起，因为它们在实际代码里总是连着出现。

按键与按下标取值
----------------

.. index::
   single: 查询; 数组元素
   single: 查询; 对象成员

.. c:function:: int cJSON_GetArraySize(const cJSON *array)

   返回数组或对象的直接子元素个数。

   :param array: 数组或对象节点；传 ``NULL`` 返回 0。
   :return: 元素个数。

   实现上是沿 ``child`` 的 ``next`` 链表计数，复杂度 O(n)。返回值类型是 ``int``，元素个数超过 ``INT_MAX`` 会溢出。

.. c:function:: cJSON *cJSON_GetArrayItem(const cJSON *array, int index)

   按下标取数组元素。

   :param array: 数组节点。
   :param index: 从 0 开始的下标；负数直接返回 ``NULL``。
   :return: 找到的节点；越界返回 ``NULL``。

   每次调用都要从头走链表，复杂度为 O(index)。需要遍历全部元素时请使用 :c:macro:`cJSON_ArrayForEach`，不要写成「先取长度再逐个取下标」的循环，那样会退化成 O(n²)。

.. c:function:: cJSON *cJSON_GetObjectItem(const cJSON * const object, const char * const string)

   按键名取对象成员，大小写不敏感。

   :param object: 对象节点。
   :param string: 以 ``'\0'`` 结尾的键名。
   :return: 找到的成员节点；不存在返回 ``NULL``。

   不区分大小写在某些场景是便利，在另一些场景会造成歧义，例如同时存在 ``"id"`` 与 ``"ID"`` 时。生产代码请优先使用下面的大小写敏感版本。

.. c:function:: cJSON *cJSON_GetObjectItemCaseSensitive(const cJSON * const object, const char * const string)

   按键名取对象成员，大小写敏感，内部使用 ``strcmp``。

   :param object: 对象节点。
   :param string: 键名。
   :return: 找到的成员节点；不存在返回 ``NULL``。

.. c:function:: cJSON_bool cJSON_HasObjectItem(const cJSON *object, const char *string)

   判断对象中是否存在某个键，等价于「:c:func:`cJSON_GetObjectItem` 结果非空」。

   :return: 存在返回 1，否则返回 0。

   这三个查找函数都是线性扫描，复杂度 O(n)。若需要在一个大对象上反复取字段，请先把取到的节点指针存进局部变量，或自行建立索引。

取值与类型判断
--------------

.. c:function:: char *cJSON_GetStringValue(const cJSON * const item)

   节点是字符串时返回其 ``valuestring``，否则返回 ``NULL``，把「判空加判类型」合并成一步。

   :param item: 任意节点。
   :return: 字符串值，或 ``NULL``。

.. c:function:: double cJSON_GetNumberValue(const cJSON * const item)

   节点是数字时返回其值，否则返回 ``NaN``。

   :param item: 任意节点。
   :return: 数字值，或 ``NaN``。

   返回 ``NaN`` 而不是 0 是刻意设计：这样调用者能用 ``isnan()`` 区分「值就是 0」与「它根本不是数字」。

类型判断函数族统一用 ``(type & 0xFF)`` 比较，因此不受引用标志与常量键标志干扰；传入 ``NULL`` 一律返回 0。

.. list-table:: 类型判断函数
   :header-rows: 1
   :widths: 36 64

   * - 函数
     - 成立条件
   * - ``cJSON_IsInvalid(item)``
     - 类型为 ``cJSON_Invalid``
   * - ``cJSON_IsFalse(item)``
     - 类型为 ``cJSON_False``
   * - ``cJSON_IsTrue(item)``
     - 类型为 ``cJSON_True``
   * - ``cJSON_IsBool(item)``
     - 类型为 ``cJSON_True`` 或 ``cJSON_False``，任一成立即为真
   * - ``cJSON_IsNull(item)``
     - 类型为 ``cJSON_NULL``
   * - ``cJSON_IsNumber(item)``
     - 类型为 ``cJSON_Number``
   * - ``cJSON_IsString(item)``
     - 类型为 ``cJSON_String``
   * - ``cJSON_IsArray(item)``
     - 类型为 ``cJSON_Array``
   * - ``cJSON_IsObject(item)``
     - 类型为 ``cJSON_Object``
   * - ``cJSON_IsRaw(item)``
     - 类型为 ``cJSON_Raw``

典型的安全取值写法：

.. code-block:: c
   :caption: 先判类型再取值

   cJSON *item = cJSON_GetObjectItemCaseSensitive(root, "port");
   if (!cJSON_IsNumber(item))
   {
       /* 缺失或类型不符，按默认值处理 */
       port = 8080;
   }
   else
   {
       port = item->valueint;
   }

修改标量值
----------

.. c:macro:: cJSON_SetIntValue(object, number)

   同时把 ``valueint`` 与 ``valuedouble`` 设为同一个整数，保证两个字段一致。对空指针是安全的，会直接返回 ``number`` 而不解引用。

.. c:macro:: cJSON_SetNumberValue(object, number)

   设置数字值的推荐方式，内部转调 :c:func:`cJSON_SetNumberHelper`，并做了空指针保护。

.. c:function:: double cJSON_SetNumberHelper(cJSON *object, double number)

   :c:macro:`cJSON_SetNumberValue` 的实现体：写入 ``valuedouble``，并把饱和后的值写入 ``valueint``。

   :param object: 数字节点；为 ``NULL`` 时返回 ``NaN``。
   :param number: 新值。
   :return: 写入后的 ``valuedouble``。

.. c:function:: char *cJSON_SetValuestring(cJSON *object, const char *valuestring)

   修改字符串节点的值。

   :param object: 必须是 ``cJSON_String`` 且不是引用节点，否则返回 ``NULL``。
   :param valuestring: 新字符串，不能是 ``NULL``。
   :return: 新的 ``valuestring``；失败返回 ``NULL``。

   内部策略是这样的：新值不比旧值长时直接在原缓冲区 ``strcpy``，但要求两块内存不重叠，否则返回 ``NULL``；新值更长时复制一份新内存，释放旧字符串后再接管。因此返回的指针可能与传入的指针无关，之后请以返回值为准。

.. c:macro:: cJSON_SetBoolValue(object, boolValue)

   修改布尔节点的值。若对象不是布尔类型则什么都不做并返回 ``cJSON_Invalid``，否则返回新的类型值。

.. warning::

   不要直接写 ``item->valueint = n``，头文件中已把该字段标注为废弃。这样写会让 ``valueint`` 与 ``valuedouble`` 不一致，而 :c:func:`cJSON_Print` 输出的是 ``valuedouble``，于是出现「改了却没生效」的现象。请使用 :c:macro:`cJSON_SetNumberValue`。
