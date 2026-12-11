.. _sec-appendix-glossary:

附录 B　术语表
==============

.. 注意：不要在这里另加 ``.. index::`` 手工索引条目。
   glossary 指令会为每个术语自动生成索引项，手工再加一条会让 makeindex
   认为是两条不同记录，索引页出现同页重复页码。

.. glossary::
   :sorted:

   节点树
      解析结果的数据形态。每个 ``cJSON`` 结构体表示一个 JSON 值，数组与对象通过 ``child`` 指向子链表，同层元素用 ``next`` 与 ``prev`` 连接。

   引用节点
      带 ``cJSON_IsReference`` 标志的节点。它只是指向别人的数据，``cJSON_Delete`` 时不会释放被指向的子链表与字符串。由 ``cJSON_CreateStringReference`` 之类的接口与 ``cJSON_AddItemReference*`` 产生。

   常量键
      带 ``cJSON_StringIsConst`` 标志的节点，其 ``string`` 指向常量字符串，析构时不释放。由 ``cJSON_AddItemToObjectCS`` 产生。

   尾指针
      数组或对象首元素的 ``prev`` 字段。它不指向前一个元素，而是指向最后一个元素，用来让追加操作保持 O(1) 复杂度。

   饱和
      数字写入 ``valueint`` 时，若超出 ``int`` 范围就取 ``INT_MAX`` 或 ``INT_MIN``，而不是回绕溢出。``valuedouble`` 始终保存精确值。

   解析游标
      ``parse_buffer`` 中的 ``offset`` 字段。它在解析过程中单调前进，出错时停在出错位置，是 ``cJSON_GetErrorPtr`` 的取值来源。

   输出缓冲区
      ``printbuffer`` 结构。``buffer`` 与 ``length`` 表示已分配容量，``offset`` 表示已写入长度；容量不足时由 ``ensure`` 按两倍扩容，若禁止扩容则直接失败。

   美化输出
      带缩进与换行的 JSON 文本，便于人阅读。对象每个成员前按缩进层级输出制表符，成员之间用逗号加换行分隔。

   紧凑输出
      不含任何多余空白的 JSON 文本，体积最小，适合传输与存储。
