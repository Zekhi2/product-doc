.. _sec-appendix-api:

附录 A　API 速查表
==================

本附录按功能分组列出全部公共接口，与 ``cJSON.h`` 一一对应。函数签名、参数与行为细节见正文各章，这里只做速查，签名中的省略号表示其余参数见正文。

版本、内存与格式
----------------

.. list-table::
   :header-rows: 1
   :widths: 44 56

   * - 接口
     - 说明
   * - ``const char *cJSON_Version(void)``
     - 返回形如 ``1.7.19`` 的版本字符串
   * - ``void cJSON_InitHooks(cJSON_Hooks *hooks)``
     - 替换 malloc 与 free，传 ``NULL`` 恢复默认
   * - ``void *cJSON_malloc(size_t size)``
     - 用当前钩子申请内存
   * - ``void cJSON_free(void *object)``
     - 用当前钩子释放内存

解析
----

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - 接口
     - 说明
   * - ``cJSON *cJSON_Parse(const char *value)``
     - 解析以 ``'\0'`` 结尾的 JSON 文本
   * - ``cJSON *cJSON_ParseWithLength(...)``
     - 按给定长度解析，输入可不带结尾 ``'\0'``
   * - ``cJSON *cJSON_ParseWithOpts(...)``
     - 可要求后面没有多余内容，并取回结束位置
   * - ``cJSON *cJSON_ParseWithLengthOpts(...)``
     - 带长度与带选项的完整版本
   * - ``const char *cJSON_GetErrorPtr(void)``
     - 最近一次解析失败的位置

输出与释放
----------

.. list-table::
   :header-rows: 1
   :widths: 47 53

   * - 接口
     - 说明
   * - ``char *cJSON_Print(const cJSON *item)``
     - 美化输出，带缩进与换行
   * - ``char *cJSON_PrintUnformatted(const cJSON *item)``
     - 紧凑输出
   * - ``char *cJSON_PrintBuffered(const cJSON *item, int prebuffer, cJSON_bool fmt)``
     - 指定初始缓冲区大小
   * - ``cJSON_bool cJSON_PrintPreallocated(...)``
     - 输出到固定缓冲区，不扩容
   * - ``void cJSON_Delete(cJSON *item)``
     - 递归释放整棵树

查询
----

.. list-table::
   :header-rows: 1
   :widths: 59 41

   * - 接口
     - 说明
   * - ``int cJSON_GetArraySize(const cJSON *array)``
     - 直接子元素个数
   * - ``cJSON *cJSON_GetArrayItem(const cJSON *array, int index)``
     - 按下标取数组元素
   * - ``cJSON *cJSON_GetObjectItem(...)``
     - 按键取成员，大小写不敏感
   * - ``cJSON *cJSON_GetObjectItemCaseSensitive(...)``
     - 按键取成员，大小写敏感
   * - ``cJSON_bool cJSON_HasObjectItem(...)``
     - 键是否存在
   * - ``char *cJSON_GetStringValue(const cJSON *item)``
     - 是字符串则返回其值，否则返回 ``NULL``
   * - ``double cJSON_GetNumberValue(const cJSON *item)``
     - 是数字则返回值，否则返回 ``NaN``

类型判断
--------

.. list-table::
   :header-rows: 1
   :widths: 36 64

   * - 接口
     - 说明
   * - ``cJSON_IsInvalid(item)``
     - 无效类型
   * - ``cJSON_IsFalse(item)`` / ``cJSON_IsTrue(item)``
     - 布尔假 / 布尔真
   * - ``cJSON_IsBool(item)``
     - 布尔值，真或假任一成立即为真
   * - ``cJSON_IsNull(item)``
     - ``null``
   * - ``cJSON_IsNumber(item)``
     - 数字
   * - ``cJSON_IsString(item)``
     - 字符串
   * - ``cJSON_IsArray(item)`` / ``cJSON_IsObject(item)``
     - 数组 / 对象
   * - ``cJSON_IsRaw(item)``
     - 原始 JSON 片段

全部以 ``cJSON_bool`` 返回，``NULL`` 入参一律为 0。

创建
----

.. list-table::
   :header-rows: 1
   :widths: 52 48

   * - 接口
     - 说明
   * - ``cJSON_CreateNull()`` / ``cJSON_CreateTrue()``
     - 空值与真
   * - ``cJSON_CreateFalse()`` / ``cJSON_CreateBool(b)``
     - 假与布尔值
   * - ``cJSON_CreateNumber(double num)``
     - 数字
   * - ``cJSON_CreateString(const char *s)``
     - 字符串，内容被复制
   * - ``cJSON_CreateRaw(const char *raw)``
     - 原始 JSON 片段
   * - ``cJSON_CreateArray()`` / ``cJSON_CreateObject()``
     - 空数组 / 空对象
   * - ``cJSON_CreateStringReference(const char *s)``
     - 字符串引用，不复制、不释放
   * - ``cJSON_CreateObjectReference(const cJSON *child)``
     - 对象引用，不接管子链表
   * - ``cJSON_CreateArrayReference(const cJSON *child)``
     - 数组引用，不接管子链表
   * - ``cJSON_CreateIntArray(...)`` 等四个
     - 由 C 数组批量生成 JSON 数组，支持 int、float、double 与 string

挂接
----

.. list-table::
   :header-rows: 1
   :widths: 55 45

   * - 接口
     - 说明
   * - ``cJSON_bool cJSON_AddItemToArray(...)``
     - 追加到数组末尾
   * - ``cJSON_bool cJSON_AddItemToObject(...)``
     - 挂到对象，键名被复制
   * - ``cJSON_bool cJSON_AddItemToObjectCS(...)``
     - 挂到对象，键名只存指针
   * - ``cJSON_bool cJSON_AddItemReferenceToArray(...)``
     - 挂引用外壳，不夺取所有权
   * - ``cJSON_bool cJSON_AddItemReferenceToObject(...)``
     - 同上，指定键名
   * - ``cJSON_AddNullToObject`` 至 ``cJSON_AddArrayToObject``
     - 九个「创建加挂接」一步完成的便捷函数，返回新节点或 ``NULL``

摘除与删除
----------

.. list-table::
   :header-rows: 1
   :widths: 68 32

   * - 接口
     - 说明
   * - ``cJSON *cJSON_DetachItemViaPointer(...)``
     - 按指针摘除，不释放
   * - ``cJSON *cJSON_DetachItemFromArray(...)``
     - 按下标摘除，不释放
   * - ``void cJSON_DeleteItemFromArray(...)``
     - 按下标删除
   * - ``cJSON *cJSON_DetachItemFromObject(...)``
     - 按键摘除，大小写不敏感
   * - ``cJSON *cJSON_DetachItemFromObjectCaseSensitive(...)``
     - 按键摘除，大小写敏感
   * - ``void cJSON_DeleteItemFromObject(...)``
     - 按键删除，大小写不敏感
   * - ``void cJSON_DeleteItemFromObjectCaseSensitive(...)``
     - 按键删除，大小写敏感

插入与替换
----------

.. list-table::
   :header-rows: 1
   :widths: 65 35

   * - 接口
     - 说明
   * - ``cJSON_bool cJSON_InsertItemInArray(...)``
     - 在指定位置插入，后者后移
   * - ``cJSON_bool cJSON_ReplaceItemViaPointer(...)``
     - 按指针替换，旧节点被释放
   * - ``cJSON_bool cJSON_ReplaceItemInArray(...)``
     - 按下标替换
   * - ``cJSON_bool cJSON_ReplaceItemInObject(...)``
     - 按键替换，大小写不敏感
   * - ``cJSON_bool cJSON_ReplaceItemInObjectCaseSensitive(...)``
     - 按键替换，大小写敏感

复制、比较与压缩
----------------

.. list-table::
   :header-rows: 1
   :widths: 38 62

   * - 接口
     - 说明
   * - ``cJSON *cJSON_Duplicate(const cJSON *item, cJSON_bool recurse)``
     - 复制节点，``recurse`` 非 0 时深拷贝整棵子树
   * - ``cJSON_bool cJSON_Compare(a, b, case_sensitive)``
     - 递归比较两棵树是否相等
   * - ``void cJSON_Minify(char *json)``
     - 原地去掉空白与注释

赋值与遍历宏
------------

.. list-table::
   :header-rows: 1
   :widths: 46 54

   * - 接口
     - 说明
   * - ``cJSON_SetIntValue(object, n)``
     - 同时写 ``valueint`` 与 ``valuedouble``
   * - ``cJSON_SetNumberValue(object, n)``
     - 推荐写法，内部做饱和与空指针保护
   * - ``cJSON_SetBoolValue(object, b)``
     - 修改布尔值，非布尔类型不做任何事
   * - ``double cJSON_SetNumberHelper(cJSON *object, double n)``
     - 上面宏的实现体
   * - ``char *cJSON_SetValuestring(cJSON *object, const char *s)``
     - 修改字符串节点的值
   * - ``cJSON_ArrayForEach(element, array)``
     - 遍历直接子元素
