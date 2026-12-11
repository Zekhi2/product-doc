.. _sec-architecture:

存储布局与掉电安全
==================

FlashDB 最有价值的设计都集中在「怎么把数据写进 Flash，以及掉电后怎么恢复」。本章讲清扇区模型、状态表编码、两种节点的落盘格式、垃圾回收与掉电恢复。理解这一章，前面读源码时那些看似琐碎的状态判断就都有了解释。

扇区模型
--------

数据库占用的空间被切成若干个扇区（sector），扇区大小必须是 Flash 块大小的整数倍、2 的幂，且数据库至少包含两个扇区。扇区按地址递增排列，并在末尾回绕到开头，形成一个环。

.. code-block:: none
   :caption: 扇区环与最旧地址

   addr 0                                          max_size
     +----------+----------+----------+----------+
     | sector 0 | sector 1 | sector 2 | sector 3 |
     +----------+----------+----------+----------+
          ^                             ^
          |                             |
      oldest_addr  ——  写入推进方向 ——>  当前扇区
      （最旧，优先被 GC 回收）         （最新）

   :c:member:`fdb_db.oldest_addr <fdb_db>` 指向最旧扇区，遍历与 GC 都从这里出发。
   写到最后一个扇区后回绕到 sector 0，覆盖最旧的数据。

每个扇区头部保存一个「扇区头」，记录该扇区处于 EMPTY / USING / FULL 哪种存储状态，以及是否被标脏（DIRTY）。KVDB 与 TSDB 的扇区头布局不同，但都靠魔数（magic word）识别有效性：KVDB 是 ``FDB1``，TSDB 是 ``TSL0``。

写粒度与对齐
------------

Flash 有个硬性约束：某些芯片的最小编程单元不是一个字节，而是 8、32 甚至 256 bit，且**同一单元在擦除前只能从 1 写成 0，不能反复写**。FlashDB 用 :c:macro:`FDB_WRITE_GRAN` 描述这个粒度（单位 bit，取值 1/8/32/64/128/256），所有落盘长度都经 :c:macro:`FDB_WG_ALIGN` 对齐到该粒度。

这带来两条贯穿全局的编码规则：

1. **长度对齐**：节点头、键名、值、日志长度都向上对齐到写粒度，因此 :c:func:`fdb_kv_get_blob` 返回的 ``saved.len`` 可能与写入长度不同（读取时会自动截到真实长度）。
2. **状态单向推进**：状态不是直接写一个数字，而是用「状态表里 0 的个数」表示，利用 Flash 只能 1→0 的特性。

状态表编码
----------

这是整个库最巧妙的部分。状态表是一小段字节，初始全为 0xFF（擦除态），表示状态 0（UNUSED）。要记录状态 N，就把前 N 个「位/粒度单元」写成 0。这样即使写到一半掉电，读出来的也是一个**合法的历史状态**，绝不会出现随机值。

.. c:function:: size_t _fdb_set_status(uint8_t status_table[], size_t status_num, size_t status_index)

   在内存里把状态表编码成「状态 ``status_index``」对应的字节序列。

   :param status_table: 输出缓冲区。
   :param status_num: 状态总数（如 KVDB 为 6）。
   :param status_index: 要编码的状态序号。

   1bit 粒度下状态按位打包（写第 N 位为 0），8bit 及以上粒度下每个状态占一个粒度单元。函数返回实际被改写的字节下标，全部为 0xFF 时返回 ``SIZE_MAX``，表示无需写 Flash。

以 1bit 粒度、4 个状态为例，状态表随写入推进的变化：

.. code-block:: none
   :caption: 状态表随状态推进（1bit 粒度）

   状态0 UNUSED      FF          11111111
   状态1 PRE_WRITE   7F          01111111
   状态2 WRITE       3F          00111111
   状态3 DELETED     1F          00011111

:c:func:`_fdb_get_status` 是逆过程：从表尾向表头找第一个 0，数出 0 的个数即当前状态。写状态由 :c:func:`_fdb_write_status` 完成，它先调 ``_fdb_set_status`` 生成字节序列，再按写粒度写入 Flash；首个状态无需写（本来就全是 0xFF）。

KVDB 节点格式
-------------

KVDB 的每个键值节点在 Flash 上由「节点头 + 键名 + 值」三段组成，每段都按写粒度对齐。

.. code-block:: none
   :caption: KV 节点的落盘布局

   +-------------------+
   | status_table      |  节点状态（UNUSED/PRE_WRITE/WRITE/PRE_DELETE/DELETED/ERR_HDR）
   | magic = KV00      |  魔数，扫描时用于定位节点
   | len               |  节点总长度（头+键+值），按写粒度对齐
   | crc32             |  name_len + value_len + 键名 + 值 的校验和
   | name_len          |  键名长度
   | value_len         |  值长度
   +-------------------+  <- KV_HDR_DATA_SIZE（对齐后）
   | name (对齐)       |
   +-------------------+
   | value (对齐)      |
   +-------------------+

CRC32 覆盖范围刻意包含 ``name_len`` 与 ``value_len`` 两个 32 位字段，且按 4 字节计算，这是为了兼容 V1.x 版本的数据格式。读节点时（源码里的 ``read_kv``）会重新计算 CRC 比对，不一致就把状态标为 ``FDB_KV_ERR_HDR``，避免把损坏数据当成有效键。

由于 FlashDB 不持久化记录扇区已用长度，查找空节点位置时要扫描扇区。它先用魔数从头扫描定位节点链，再用 :c:func:`_fdb_continue_ff_addr` 找到最后一段连续 0xFF 作为数据末尾——后者读得快，是读缓存主要加速的目标。

KVDB 写入流程与掉电安全
-----------------------

设置键值走的是「先建新、后删旧」的追加式流程（源码 ``set_kv``）：

.. code-block:: none
   :caption: set_kv 的四步提交

   1. 预留空间（不够则触发 GC）
   2. 旧节点状态改为 PRE_DELETE     <- 此时新旧两份都在，标志「准备删旧」
   3. 写入新节点，状态置为 WRITE    <- 新值已完整落盘
   4. 删除旧节点（标 DELETED + 扇区置脏）

这个顺序保证任意时刻掉电都能恢复出一致结果：

- 断电在第 2 步之后、第 3 步之前：新值未完成，旧值还在 PRE_DELETE。重启时 ``check_and_recovery_kv_cb`` 发现 PRE_DELETE 节点，会检查是否已有同名有效节点；没有就把旧节点恢复（重新写一份 WRITE），副作用是这次更新丢失，但键值仍然完整。
- 断电在第 3 步之后、第 4 步之前：新值已 WRITE，旧值 PRE_DELETE。重启时发现已有同名有效节点，就不重复恢复，只把旧节点彻底删除。更新生效。

.. note::

   PRE_WRITE 状态的节点表示「正在写、尚未提交」。重启时它会被直接标为 ``FDB_KV_ERR_HDR``，当作无效数据处理。因此一次写操作只在最后一步把状态置为 WRITE 才算提交成功。

垃圾回收（GC）
--------------

删除键并不会擦除 Flash，只是把节点标为 DELETED、把所在扇区标脏。时间一长，脏扇区里堆满失效节点，就需要 GC 回收空间。

.. c:function:: static void gc_collect(fdb_kvdb_t db)

   KVDB 的垃圾回收入口。触发时机有两处：分配新节点空间不足时，或写入后当前扇区变满时。

   GC 的实现思路是：挑一个脏扇区，把其中仍为 WRITE/PRE_DELETE 的有效节点用 :c:func:`move_kv` 搬到新空间，全部搬完后格式化整扇区（恢复为 EMPTY）。这样腾出的是整块连续空间。

.. warning::

   GC 需要至少一个空扇区作为「搬运目的地」，这也是初始化要求数据库至少两个扇区的原因。若 ``empty_kv`` 长期只有 1 个空扇区，源码会用 ``FDB_GC_EMPTY_SEC_THRESHOLD`` 控制何时提前触发，避免把最后一个空扇区也占掉。

TSDB 节点格式与顺序约束
-----------------------

TSDB 的一条日志（TSL）分两部分存放：索引从扇区顶部向下增长，数据从扇区底部向上增长，两端相向。索引里存时间戳、数据地址与长度，数据区只存原始字节。

.. code-block:: none
   :caption: TSDB 扇区内的相向增长布局

   扇区头
   +-------------------+  <- 顶部
   | index[n] (最新)   |
   | ...               |  索引向下增长
   | index[0]          |
   |                   |
   | 空闲区            |
   |                   |
   | data[0]           |
   | ...               |  数据向上增长（从底部）
   | data[n] (最新)    |
   +-------------------+  <- 底部

这样布局的好处是：顺序追加时索引和数据都连续写，擦除和滚动都按整扇区进行。

TSL 节点状态用 6 态编码，其中 ``FDB_TSL_USER_STATUS1`` 与 ``FDB_TSL_USER_STATUS2`` 留给用户标记（例如「已同步」「已处理」），通过 :c:func:`fdb_tsl_set_status` 修改。

.. warning::

   TSDB 的追加有两条硬性约束：单条数据长度不得超过 ``max_len`` （或 ``FDB_TSDB_FIXED_BLOB_SIZE``），且时间戳必须严格大于上一条（``cur_time > db->last_time``），这是硬性要求。不满足时 :c:func:`fdb_tsl_append` 直接返回 ``FDB_WRITE_ERR`` 并丢弃该条。需要自定义时间时用 :c:func:`fdb_tsl_append_with_ts`。

扇区头保存两组 ``end_info`` （结束时间与索引），两组**交替写入**：写新的一组时先标 PRE_WRITE，成功后再标 WRITE。这样任何时刻至少有一组是完整的，避免「写一半掉电把上一组的有效信息也破坏」。:c:func:`read_sector_info` 会挑状态为 WRITE 的那一组读取。

滚动覆盖（rollover）
--------------------

TSDB 写满时按 ``rollover`` 开关处理：默认开启，用最新数据覆盖最旧扇区（把 ``cur_sec`` 指向的扇区格式化后重用）， oldest_addr 随之前移；关闭后，写满即返回错误，不再写入新数据。运行期可用 ``FDB_TSDB_CTRL_SET_ROLLOVER`` 切换。

读缓存机制
----------

FlashDB 不持久化记录扇区用了多少，查找时要逐块读扇区直到末尾——对一个大部分是 0xFF 的扇区，这可能是上千次读。可选的读缓存（``FDB_USING_READ_CACHE``）把这次扫描变成「一次性把扇区读进内存」。

它的几个关键性质：

- **只在两个阶段启用**：初始化加载（:c:func:`fdb_kvdb_init`）与应用驱动的遍历（:c:func:`fdb_kv_iterate`）。阶段结束即释放，单次键值读写不持有扇区大小的缓冲。
- **位于存储层之上**：缓存挂在 ``_fdb_flash_read`` 里，对 FAL 与文件后端都生效。
- **纯读缓存**：任何对扇区的写/擦都会让缓存失效（``_fdb_read_cache_invalidate``），不会读到过期副本。
- **分配失败可降级**：内存不足时打印警告并退回直读，功能不受影响。

详见「移植与配置」一章的 ``FDB_USING_READ_CACHE`` 与 ``FDB_READ_CACHE_WINDOW`` 配置项。
