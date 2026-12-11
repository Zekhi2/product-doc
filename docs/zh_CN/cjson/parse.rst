.. _sec-parse:

解析：从文本到节点树
====================

解析是 cJSON 最常被调用的路径。它把一段字节序列读成节点树，并在失败时留下一个可以定位的出错位置。理解它的调用层次与游标推进方式，就能准确判断各类「解析失败」的原因。

调用层次
--------

.. code-block:: none
   :caption: 四个入口函数最终都落到 ParseWithLengthOpts

   cJSON_Parse(value)
     -> cJSON_ParseWithOpts(value, NULL, 0)                 补上缓冲长度
          -> cJSON_ParseWithLengthOpts(value, len, NULL, 0)   真正干活
               -> 初始化 parse_buffer（content / length / offset / depth / hooks）
               -> cJSON_New_Item() 建立根节点
               -> skip_utf8_bom()            跳过 UTF-8 BOM
               -> buffer_skip_whitespace()   跳过前导空白
               -> parse_value()  按首字符分派
                    -> parse_number() / parse_string()
                    -> parse_array() / parse_object()   递归回 parse_value

游标 ``offset`` 在整个解析过程中单调前进；一旦失败，它就停在出错位置，这正是 :c:func:`cJSON_GetErrorPtr` 返回的地址来源。

公共解析函数
------------

.. c:function:: cJSON *cJSON_Parse(const char *value)

   最常用的入口。解析以 ``'\0'`` 结尾的 JSON 文本，成功返回根节点，失败返回 ``NULL``。

   :param value: UTF-8 编码的 JSON 字符串，必须以 ``'\0'`` 结尾。
   :return: 节点树根节点；失败返回 ``NULL``，可用 :c:func:`cJSON_GetErrorPtr` 定位错误。

   返回的树由调用者负责，使用完必须用 :c:func:`cJSON_Delete` 释放。

.. c:function:: cJSON *cJSON_ParseWithLength(const char *value, size_t buffer_length)

   适合输入不是以 ``'\0'`` 结尾的场合，例如从网络缓冲区里截取的一段 JSON。

   :param value: 待解析的字节序列。
   :param buffer_length: 可用字节数，含可选的结尾 ``'\0'``。
   :return: 节点树根节点；失败返回 ``NULL``。

.. c:function:: cJSON *cJSON_ParseWithOpts(const char *value, const char **return_parse_end, cJSON_bool require_null_terminated)

   带选项版本。内部先用 ``strlen`` 求长度并加 1（覆盖结尾 ``'\0'``），再转交 :c:func:`cJSON_ParseWithLengthOpts`。

   :param value: JSON 文本。
   :param return_parse_end: 可为 ``NULL``；非 ``NULL`` 时写回解析结束或出错的位置。
   :param require_null_terminated: 非 0 表示要求「解析完就只剩空白与 ``'\0'``」，即禁止 JSON 后面跟着垃圾数据。做严格校验时打开它。
   :return: 节点树根节点；失败返回 ``NULL``。

.. c:function:: cJSON *cJSON_ParseWithLengthOpts(const char *value, size_t buffer_length, const char **return_parse_end, cJSON_bool require_null_terminated)

   带长度加带选项的完整版本，其余三个函数最终都落到这里。

   :param value: 待解析的字节序列。
   :param buffer_length: 字节数。
   :param return_parse_end: 可为 ``NULL``，用于取回结束或出错位置。
   :param require_null_terminated: 是否要求尾随内容只有空白与 ``'\0'``。
   :return: 节点树根节点；失败返回 ``NULL``。

   失败时的约定：若 ``return_parse_end`` 非空，它会被写成出错位置，且与 :c:func:`cJSON_GetErrorPtr` 的返回值一致；出错位置一定落在 ``[0, buffer_length - 1]`` 内，可以安全地用于比较。

错误定位
--------

.. c:function:: const char *cJSON_GetErrorPtr(void)

   返回最近一次解析失败处的位置指针。

   - 仅在解析返回 ``NULL`` 时有意义，解析成功时返回值不可用于判断；
   - 它指向的通常正是那个意料之外的字符，看不明白时可以往前多看几个字符；
   - 记录在全局变量里，下一次解析会覆盖它，调试时请立刻取值。

.. code-block:: c
   :caption: 解析失败的定位写法

   cJSON *root = cJSON_Parse(text);
   if (root == NULL)
   {
       const char *err = cJSON_GetErrorPtr();
       /* err 指向出错的字符附近，打印前后若干字节辅助定位 */
       printf("failed near: %.20s\n", err ? err : "(null)");
   }

内部实现要点
------------

以下四处不是公共接口，但决定了各类边界行为。

**输入边界**：``parse_buffer`` 同时保存内容指针、总长度与游标，所有读取都先经过三个宏——``can_read(n)`` 判断从游标起是否还剩 n 字节、``can_access_at_index(i)`` 判断游标加 i 处是否可读、``buffer_at_offset()`` 取游标处指针。因此输入不必以 ``'\0'`` 结尾也不会越界读。

**空白跳过**：``buffer_skip_whitespace`` 会跳过所有值不大于 32 的字符，含空格、``\t``、``\r`` 与 ``\n``。它有一个容易忽略的细节：若恰好跳到缓冲区末尾，会把 ``offset`` 回退一格，让后续代码仍能读到最后一个字符，从而给出「意外结束」而不是越界。

**数字**：``parse_number`` 先把属于数字的字符（``0`` 至 ``9``、``+``、``-``、``e``、``E``、``.``）收集到临时缓冲区，再把小数点替换成当前 locale 的小数点字符交给 ``strtod``。之所以需要临时缓冲区，是因为 ``strtod`` 需要一个确定的结束边界。结果写入 ``valuedouble``，同时把饱和后的值写入 ``valueint``。

**字符串**：``parse_string`` 分两遍扫描。第一遍找结束引号并统计转义符个数，据此估算输出缓冲区大小（只会上估），保证第二遍写入不会越界；第二遍真正解码转义，``\uXXXX`` 交给 ``utf16_literal_to_utf8`` 处理，代理对 ``\uD800\uDC00`` 会先合成为一个码点再编码成 UTF-8。

数组与对象由 ``parse_array`` 与 ``parse_object`` 处理：逐个创建节点并串成链表，``depth`` 每进一层加一，超过 ``CJSON_NESTING_LIMIT`` 立即失败；失败时会把已经建立的那半个链表整体释放，不会泄漏。

示例
----

.. code-block:: c
   :caption: 严格解析并取得结束位置

   const char *end = NULL;
   /* 要求输入完整：解析完之后只剩空白，没有多余内容 */
   cJSON *root = cJSON_ParseWithOpts(text, &end, 1);
   if (root == NULL)
   {
       printf("invalid json near: %.20s\n", cJSON_GetErrorPtr());
       return -1;
   }

   /* end 指向 JSON 之后的位置，可用于处理一个缓冲区里有多条 JSON 的场景 */
   cJSON_Delete(root);

.. warning::

   ``cJSON_Parse`` 系列不会校验输入是否为合法 UTF-8，它按字节处理字符串内容。若数据来源不可信，除 JSON 语法之外，还应对字符编码单独做一次校验。
