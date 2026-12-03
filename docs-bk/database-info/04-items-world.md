# 04 物品与世界系统数据库文档（back / pet / map / fusion / mixelixir / void_realm / illusion / interactive / daily_fortune / simulator / dongfu / impart）

本文覆盖分片 `04-items-world.json` 中的全部表。分片数组共 148 条 DDL 记录，去重后为 110 张真实表；另有 2 条为解析伪影（`IF` 来自 `features/pet/schema.py` 模块注释中的 SQL 片段，`player_data` 来自 `CREATE TABLE IF NOT EXISTS player_data.statistics` 的 ATTACH 别名写法，实际即 `statistics` 表），不计入表数。

## 0. 公共约定

- 运行时库文件由 `nonebot_plugin_xiuxian_2/paths.py` 定义、`infrastructure/database/catalog.py` 统一声明：`xiuxian.db`（`game_db`）、`player.db`（`player_db`）、`trade.db`、`xiuxian_impart.db`（`impart_db`）、`message.db`。本文各表只落在 `game_db`、`player_db`、`impart_db` 三个库中。
- `features/*/migrations.py` 只导出 `apply_*` 函数；真正的迁移清单与分库白名单在 `plugin.py::build_migrations()` 与 `plugin.py::migrations_for_database()`。本文「定义位置」中的迁移版本号即 `Migration("<版本>", ...)` 的 version；某个版本若出现在 `_PLAYER_DATABASE_MIGRATION_VERSIONS` / `_IMPART_DATABASE_MIGRATION_VERSIONS` 中，则该迁移在对应库执行并写入该库的 `schema_migrations`。
- 跨库访问使用 `ATTACH DATABASE`（`uow.attach_database(path, "player_data")` 等），别名 `player_data` 指向 `player.db`，`impart_data` 指向 `xiuxian_impart.db`。只有 ATTACH 内的操作是同一 SQLite 事务；未 ATTACH 的多步写入由对账机制处理，不回滚已提交步骤。
- 所有 `*_operations` 表都是领域侧幂等回执表，以 `operation_id` 为主键，重放时先 `SELECT ... WHERE operation_id=?` 命中即返回 `duplicate`，`payload` 不一致返回 `operation_conflict`。全局幂等状态与审计另在 `xiuxian.db` 的 `operation_ledger` / `operation_audit`（联合主键 `operation_id+action`，status 取值 `started/applied/rejected/failed/needs_reconcile`）；本文各回执表在依赖关系中统一标注该上游。
- 超过 int64 的整数由 `number_binding.bind_sqlite_param` 绑定为 TEXT/BLOB，不截断；因此 `stone` 等列虽声明为 INTEGER，实际可能存 TEXT。写入时使用 `xiuxian_int_store(?, 'stone', 'actor')`、比较时使用 `xiuxian_int_cmp(...)`。
- `payload` 列一般为 `json.dumps([...], ensure_ascii=True, sort_keys=True, separators=(",", ":"))` 生成的紧凑 JSON 数组，用于重放时比对请求一致性。
- 标注「（推断）」的字段含义来自列名、DDL 默认值或读写方式的推断；标注「待确认」的字段未在代码中找到足够依据。

## 1. 概览

| 表名 | 所在库 | 权威定义位置 | 用途一句话 |
|---|---|---|---|
| back_feature_migrations | xiuxian.db | features/back/migrations.py:5（back.001） | 背包功能旧版迁移版本标记表 |
| backpack_repair_tasks | xiuxian.db | features/back/migrations.py:11（back.014） | 背包批量修复任务进度与结果 |
| batch_pet_egg_use_operations | xiuxian.db | features/back/migrations.py:30（back.015） | 批量使用宠物蛋的幂等回执 |
| back_item_use_operations | xiuxian.db | features/back/migrations.py:39（back.016） | 通用物品使用的幂等回执 |
| accessory_transaction_operations | xiuxian.db | features/back/migrations.py:48（back.017） | 饰品升级/分解/词缀锁/快捷佩戴的幂等回执 |
| alchemy_operations | xiuxian.db | features/back/migrations.py:56（back.002） | 炼丹物品使用的幂等回执 |
| unbind_item_operations | xiuxian.db | features/back/migrations.py:65（back.003） | 解绑物品使用的幂等回执 |
| cultivation_item_operations | xiuxian.db | features/back/migrations.py:74（back.004） | 修为物品使用的幂等回执 |
| skill_learning_operations | xiuxian.db | features/back/migrations.py:84（back.005） | 技能书学习的幂等回执 |
| lottery_talisman_operations | xiuxian.db | features/back/migrations.py:93（back.006） | 抽奖符使用的幂等回执 |
| stone_item_reward_operations | xiuxian.db | features/back/migrations.py:102（back.007） | 灵石奖励类物品使用的幂等回执 |
| three_cultivation_pill_operations | xiuxian.db | features/back/migrations.py:111（back.008） | 三修丹使用的幂等回执 |
| breakthrough_rate_item_operations | xiuxian.db | features/back/migrations.py:122（back.009） | 突破率物品使用的幂等回执 |
| recovery_item_operations | xiuxian.db | features/back/migrations.py:131（back.010） | 恢复类物品使用的幂等回执 |
| permanent_atk_item_operations | xiuxian.db | features/back/migrations.py:142（back.011） | 永久攻击物品使用的幂等回执 |
| blessed_flag_replace_operations | xiuxian.db | features/back/migrations.py:151（back.012） | 福地标记替换的幂等回执 |
| equipment_operations | xiuxian.db | features/back/migrations.py:159（back.013） | 装备穿/脱的幂等回执 |
| daily_fortune_claims | xiuxian.db | features/daily_fortune/repository.py:12（daily_fortune.001） | 每日运势领取记录 |
| dongfu_feature_migrations | xiuxian.db | features/dongfu/migrations.py:6（dongfu.001） | 洞府功能旧版迁移版本标记表 |
| dongfu_infiltrate_success_operations | xiuxian.db | features/dongfu/migrations.py:12（dongfu.002） | 洞府潜入成功回执 |
| dongfu_infiltrate_failure_operations | xiuxian.db | features/dongfu/migrations.py:20（dongfu.003） | 洞府潜入失败回执 |
| dongfu_infiltration_operations | xiuxian.db | features/dongfu/migrations.py:50（dongfu.005） | 洞府潜入事件重放计划回执 |
| dongfu_accelerate_operations | xiuxian.db | features/dongfu/operation_schema.py:9（dongfu.004） | 洞府加速回执 |
| dongfu_array_upgrade_operations | xiuxian.db | features/dongfu/operation_schema.py:12（dongfu.004） | 洞府阵法升级回执 |
| dongfu_expansion_operations | xiuxian.db | features/dongfu/operation_schema.py:15（dongfu.004） | 洞府扩建回执 |
| dongfu_fertilize_operations | xiuxian.db | features/dongfu/operation_schema.py:19（dongfu.004） | 洞府施肥回执 |
| dongfu_harvest_operations | xiuxian.db | features/dongfu/operation_schema.py:22（dongfu.004） | 洞府收获回执 |
| dongfu_patrol_operations | xiuxian.db | features/dongfu/operation_schema.py:25（dongfu.004） | 洞府巡逻回执 |
| dongfu_plant_operations | xiuxian.db | features/dongfu/operation_schema.py:28（dongfu.004） | 洞府种植回执 |
| dongfu_visit_reward_operations | xiuxian.db | features/dongfu/operation_schema.py:31（dongfu.004；gain 列由 dongfu.005 补齐） | 洞府拜访奖励回执 |
| fusion_feature_migrations | xiuxian.db | features/fusion/migrations.py:5（fusion.001） | 饰品融合旧版迁移版本标记表 |
| fusion_operations | xiuxian.db | features/fusion/migrations.py:11（fusion.002） | 单次饰品融合回执 |
| fusion_batch_operations | xiuxian.db | features/fusion/migrations.py:16（fusion.002） | 批量饰品融合回执 |
| illusion_feature_migrations | xiuxian.db | features/illusion/migrations.py:7（illusion.001/002） | 幻境旧版迁移版本标记表 |
| illusion_user_state | xiuxian.db | features/illusion/repository.py:20（illusion.001/002） | 幻境每日题目与当日选择的用户投影 |
| illusion_legacy_imports | xiuxian.db | features/illusion/repository.py:25（illusion.001/002） | 幻境旧 JSON 数据一次性导入标记 |
| illusion_choices | xiuxian.db | features/illusion/repository.py:28（illusion.001/002） | 幻境用户当期选择记录 |
| illusion_choice_stats | xiuxian.db | features/illusion/repository.py:34（illusion.001/002） | 幻境当期各选项选择计数 |
| illusion_choice_operations | xiuxian.db | features/illusion/repository.py:39（illusion.001/002） | 幻境选择的幂等回执 |
| impart_feature_migrations | xiuxian_impart.db（推断） | features/impart/migrations.py:53（apply_impart，未列入 build_migrations） | 传承功能旧版迁移版本标记表 |
| xiuxian_impart | xiuxian_impart.db | features/impart/migrations.py:37（impart.009；列补齐 impart.011/012/013） | 传承主状态表（祈愿次数、结晶余额、卡牌加成） |
| impart_cards | xiuxian_impart.db | features/impart/migrations.py:47（impart.009）；features/impart/impart_data.py:42 重复定义 | 用户持有传承卡及数量 |
| impart_prayer_operations | xiuxian.db | features/impart/migrations.py:59（impart.002） | 祈愿石使用的幂等回执 |
| impart_draw_operations | xiuxian.db | features/impart/migrations.py:94（impart.006） | 灵石传承抽卡的幂等回执 |
| love_sand_operations | xiuxian.db | features/impart/migrations.py:76（impart.004；精确列由 impart.010 补齐） | 思恋流沙使用的幂等回执 |
| statistics | player.db | features/impart/migrations.py:67/83/454、features/mixelixir/migrations.py:94（impart.003/005/008、mixelixir.003 等多功能共写） | 跨功能玩家统计宽表（中文列名） |
| impart_crystal_draw_operations | xiuxian_impart.db | features/impart/migrations.py:110（impart.007；精确列由 impart.011 补齐） | 结晶传承抽卡的幂等回执 |
| impart_card_compose_operations | xiuxian_impart.db | features/impart/migrations.py:118（impart.007）；transaction_service.py:198/241 重复定义 | 传承卡合成回执 |
| impart_card_disassemble_operations | xiuxian_impart.db | features/impart/migrations.py:123（impart.007；精确列由 impart.011 补齐） | 传承卡分解回执 |
| impart_legacy_crystal_operations | xiuxian_impart.db | features/impart/migrations.py:173（impart.011） | 旧版结晶余额迁移回执 |
| interactive_feature_migrations | xiuxian.db | features/interactive/migrations.py:9（interactive.001） | 互动奖励功能迁移版本标记表 |
| interactive_exp_daily_claims | xiuxian.db | features/interactive/repository.py:27（interactive.001） | 每日修为奖励领取记录 |
| interactive_exp_daily_reward_operations | xiuxian.db | features/interactive/repository.py:28（interactive.001） | 每日修为奖励回执 |
| interactive_stone_daily_claims | xiuxian.db | features/interactive/repository.py:29（interactive.001） | 每日灵石奖励领取记录 |
| interactive_stone_daily_reward_operations | xiuxian.db | features/interactive/repository.py:30（interactive.001） | 每日灵石奖励回执 |
| interactive_greeting_claims | xiuxian.db | features/interactive/repository.py:31（interactive.001） | 早安/晚安问候占位领取记录 |
| interactive_greeting_operations | xiuxian.db | features/interactive/repository.py:32（interactive.001） | 早安/晚安问候回执 |
| interactive_daily_fortunes | xiuxian.db | features/interactive/repository.py:33（interactive.001） | 互动版每日运势记录 |
| interactive_daily_fortune_operations | xiuxian.db | features/interactive/repository.py:34（interactive.001） | 互动版每日运势回执 |
| map_feature_migrations | xiuxian.db | features/map/migrations.py:5（map.001） | 地图功能迁移版本标记表 |
| map_movement_operations | xiuxian.db | features/map/migrations.py:11（map.002） | 地图移动回执 |
| map_home_return_operations | player.db | features/map/migrations.py:19（map.003） | 回城回执 |
| map_interactive_start_operations | xiuxian.db | features/map/migrations.py:29（map.004） | 地图互动动作开始回执 |
| map_interactive_actions | player.db | features/map/migrations.py:37（map.005） | 用户当前进行中的地图互动动作 |
| map_interactive_terminal_operations | player.db | features/map/migrations.py:38（map.005） | 地图互动动作结算回执 |
| map_cooldown | player.db | features/map/migrations.py:39/145（map.005/008/015/018） | 地图采集/探索/战斗冷却截止时间 |
| map_resource_reward_operations | xiuxian.db | features/map/migrations.py:44（map.006） | 地图采集奖励回执 |
| map_explore_start_operations | xiuxian.db | features/map/migrations.py:51（map.007） | 地图探索开始回执 |
| map_explore_status | player.db | features/map/migrations.py:55/155（map.008/018） | 用户探索进行状态 |
| map_explore_settlement_operations | xiuxian.db | features/map/migrations.py:65（map.009） | 地图探索结算回执 |
| map_mission_claim_operations | xiuxian.db | features/map/migrations.py:69（map.010） | 地图任务奖励领取回执 |
| map_seed_purchase_operations | xiuxian.db | features/map/migrations.py:73（map.011） | 地图种子购买回执 |
| map_dongfu_build_operations | xiuxian.db | features/map/migrations.py:77（map.012） | 地图洞府建造回执 |
| dongfu_status | player.db | features/map/migrations.py:81/90（map.013/017） | 用户洞府状态投影（位置、阵法、种植、巡逻、潜入计数） |
| map_combat_start_operations | xiuxian.db | features/map/migrations.py:119（map.014） | 地图战斗开始回执 |
| map_combat_settlement | player.db | features/map/migrations.py:123（map.015） | 用户地图战斗结算快照 |
| map_combat_plan_operations | player.db | features/map/migrations.py:129（map.016） | 地图战斗计划回执 |
| map_daily_limit | player.db | features/map/migrations.py:139（map.018） | 用户每日采集/战斗/探索次数限制 |
| map_status | player.db | features/map/migrations.py:150（map.018） | 用户当前地图位置与已访问节点 |
| map_mission | player.db | features/map/migrations.py:163（map.018） | 用户当日地图任务进度 |
| mixelixir_feature_migrations | xiuxian.db | features/mixelixir/migrations.py:5/87（mixelixir.001/004） | 炼丹功能迁移版本标记表 |
| mixelixir_refine_tasks | xiuxian.db | features/mixelixir/migrations.py:11（mixelixir.002）；transaction_service.py:784 重复定义 | 炼丹精炼任务（材料与奖励快照） |
| mixelixir_refine_cost_operations | xiuxian.db | features/mixelixir/migrations.py:33（mixelixir.002） | 精炼材料扣除回执 |
| mixelixir_refine_reward_operations | xiuxian.db | features/mixelixir/migrations.py:38（mixelixir.002） | 精炼奖励领取回执 |
| mixelixir_harvest_operations | xiuxian.db | features/mixelixir/migrations.py:46（mixelixir.004） | 炼丹采集收获回执 |
| mixelixir_settlement_operations | xiuxian.db | features/mixelixir/migrations.py:49（mixelixir.004） | 炼丹结算回执 |
| mixelixir_harvest_level_upgrade_operations | xiuxian.db | features/mixelixir/migrations.py:52（mixelixir.004） | 采集等级升级回执 |
| mixelixir_fire_control_upgrade_operations | xiuxian.db | features/mixelixir/migrations.py:56（mixelixir.004） | 控火等级升级回执 |
| mixelixir_recipe_save_operations | xiuxian.db | features/mixelixir/transaction_service.py:47（启动迁移未收录，见详解） | 配方保存回执 |
| mixelixir_recipe_sets | xiuxian.db | features/mixelixir/transaction_service.py:84（启动迁移未收录，见详解） | 用户丹方配置集 |
| pet_feature_migrations | xiuxian.db | features/pet/migrations.py:6（pet.001） | 宠物功能迁移版本标记表 |
| pet_hatch_operations | xiuxian.db | features/pet/migrations.py:12（pet.002） | 宠物蛋孵化回执 |
| pet_skill_replace_operations | player.db | features/pet/migrations.py:23（pet.003） | 宠物技能替换回执 |
| pet_travel_claim_operations | xiuxian.db | features/pet/migrations.py:31（pet.004） | 宠物游历领取回执 |
| pet_active_switch_operations | player.db | features/pet/migrations.py:41（pet.005） | 出战宠物切换回执 |
| pet_travel_start_operations | player.db | features/pet/migrations.py:44（pet.005） | 宠物游历开始回执 |
| pet_fusion_breakthrough_operations | player.db | features/pet/migrations.py:47（pet.005） | 宠物融合/突破回执 |
| pet_feed_operations | xiuxian.db | features/pet/migrations.py:53（pet.006） | 宠物喂养回执 |
| pet_release_operations | xiuxian.db | features/pet/migrations.py:55（pet.006） | 宠物放生回执 |
| pet_skill_reroll_operations | xiuxian.db | features/pet/migrations.py:58（pet.006） | 宠物技能重抽回执 |
| simulator_feature_migrations | xiuxian.db | features/simulator/migrations.py:5（simulator.001） | 模拟器功能旧版迁移版本标记表 |
| void_realm_runs | xiuxian.db | features/void_realm/migrations.py:8（feature.void_realm.001） | 虚神界单局运行状态 |
| void_realm_catalog | xiuxian.db | features/void_realm/migrations.py:11（feature.void_realm.001） | 虚神界玩家已遇词条图鉴 |
| void_realm_operations | xiuxian.db | features/void_realm/migrations.py:12（feature.void_realm.001） | 虚神界按 owner+operation 的幂等回执 |
| void_realm_profiles | xiuxian.db | features/void_realm/migrations.py:13（feature.void_realm.001） | 虚神界玩家展示称号 |
| void_realm_builds | xiuxian.db | features/void_realm/migrations.py:14（feature.void_realm.001） | 虚神界玩家预设构筑 |
| void_realm_invites | xiuxian.db | features/void_realm/migrations.py:15（feature.void_realm.001） | 虚神界 PVP 邀请 |
| void_realm_matches | xiuxian.db | features/void_realm/migrations.py:17（feature.void_realm.001） | 虚神界 PVP 对局状态 |
| void_realm_pvp_active | xiuxian.db | features/void_realm/migrations.py:18（feature.void_realm.001） | 玩家当前进行中的 PVP 对局指针 |
| void_realm_previews | xiuxian.db | features/void_realm/interaction_migration.py:7（feature.void_realm.002） | 虚神界待确认操作的临时预览上下文 |

## 2. 各表详解

### 2.1 背包与物品（features/back）

公共模式：除 `back_feature_migrations`、`backpack_repair_tasks`、`accessory_transaction_operations`、`blessed_flag_replace_operations`、`equipment_operations` 外，back 的回执表均为「`operation_id` 主键 + `user_id` + 物品/数量 + 业务结果列 + `created_at`」。所有表都由 `BackApplication(game_db, player_db)` 下的仓储在 `xiuxian.db` 内写入，写入前在同一事务中扣减 `back` 表（`goods_num`/`bind_num`）并更新 `user_xiuxian`（exp/hp/mp/atk/stone 等），玩家侧数据（装备栏、技能、饰品）通过 ATTACH 的 `player_data.*` 读写。

#### back_feature_migrations

- 用途：记录背包功能已应用的旧版迁移版本，当前只含 `back.001`。
- 定义位置：`features/back/migrations.py:5`，`apply_back`，迁移版本 `back.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本标识，如 `back.001` |

- 索引：主键。
- 依赖：上游为启动迁移 `schema_migrations`；下游无。

#### backpack_repair_tasks

- 用途：背包批量修复任务。每次修复请求生成一条任务，记录修复目录、目标列表与分批执行进度（每次处理一批 `next_index`），并累计各类修复计数。
- 定义位置：`features/back/migrations.py:11`，`apply_backpack_repair`，迁移版本 `back.014`；`features/back/repair_repository.py:102` 有相同 DDL（历史惰性创建，权威在 migrations.py）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 修复操作 ID，同时作为任务 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON，用于幂等比对 |
| catalog_json | TEXT | NOT NULL | 修复时使用的物品目录快照（来自 `data/*.json` 物品定义）（推断） |
| max_goods_num | INTEGER | NOT NULL | 修复时背包最大格数上限 |
| targets_json | TEXT | NOT NULL | 待修复目标物品列表 JSON |
| next_index | INTEGER | NOT NULL DEFAULT 0 | 下一次批处理起始下标 |
| total | INTEGER | NOT NULL | 目标总数 |
| quantity_fixed | INTEGER | NOT NULL DEFAULT 0 | 已修正数量的物品数 |
| bind_fixed | INTEGER | NOT NULL DEFAULT 0 | 已修正绑定状态的物品数 |
| name_fixed | INTEGER | NOT NULL DEFAULT 0 | 已修正名称的物品数 |
| equipment_fixed | INTEGER | NOT NULL DEFAULT 0 | 已修正装备信息的物品数 |
| missing_definitions | INTEGER | NOT NULL DEFAULT 0 | 目录中缺失定义的物品数 |
| details_json | TEXT | NOT NULL DEFAULT '[]' | 每条修复明细 JSON 数组 |
| status | TEXT | NOT NULL DEFAULT 'running' | 任务状态，取值 `running` / `completed` |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 最近一次批处理更新时间 |

- 索引：主键。`repair_repository.py:462` 按 `status='running' ORDER BY created_at LIMIT 1` 取任务，无额外索引。
- 依赖：上游 `back` 表（背包数据）、`data/` 物品目录 JSON；全局幂等依赖 `operation_ledger`。

#### batch_pet_egg_use_operations

- 用途：批量使用宠物蛋。扣除蛋物品并把预先生成的宠物一次性写入 `player.db` 的 `player_pet_item`。
- 定义位置：`features/back/migrations.py:30`，`apply_pet_egg_use`，`back.015`；`features/back/pet_egg_repository.py:46` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 宠物蛋物品 ID |
| quantity | INTEGER | NOT NULL | 使用的蛋数量 |
| pets_json | TEXT | NOT NULL | 生成的宠物列表 JSON（已写入 `player_pet_item` 的记录） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`；下游 `player_data.player_pet_item`（player.db）、`player_data.player_pet`（蛋保底计数 `egg_pity_count` 等）；`operation_ledger`。

#### back_item_use_operations

- 用途：通用物品使用回执。
- 定义位置：`features/back/migrations.py:39`，`apply_item_use`，`back.016`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| item_remaining | INTEGER | NOT NULL | 使用后该物品剩余数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`；`operation_ledger`。

#### accessory_transaction_operations

- 用途：饰品系统所有变更类操作的统一回执，`action` 区分操作类型。代码中出现的 action：`upgrade`（`accessory_upgrade_repository.py`）、`decompose` / `batch_decompose`（`accessory_decompose_repository.py`）、`quick_equip_preset`（`accessory_quick_equip_repository.py`）、`lock` / `unlock`（`accessory_affix_repository.py`）。
- 定义位置：`features/back/migrations.py:48`，`apply_accessory_affix_operations`，`back.017`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| action | TEXT | NOT NULL | 操作类型，见上 |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| result_json | TEXT | NOT NULL | 操作结果 JSON（变更后的饰品/预设状态） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`（灵石）；下游 `player.db` 的饰品表与饰品预设表（`accessory_package` 功能，通过 ATTACH）；`operation_ledger`。

#### alchemy_operations

- 用途：炼丹物品使用回执，记录消耗的物品与奖励灵石。
- 定义位置：`features/back/migrations.py:56`，`apply_alchemy`，`back.002`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| reward_stone | INTEGER | NOT NULL | 本次奖励灵石数 |
| consumed | TEXT | NOT NULL | 消耗的物品及数量 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian.stone`；`operation_ledger`。

#### unbind_item_operations

- 用途：使用解绑符对某件物品解绑。
- 定义位置：`features/back/migrations.py:65`，`apply_unbind`，`back.003`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| charm_item_id | INTEGER | NOT NULL | 解绑符物品 ID |
| target_item_id | INTEGER | NOT NULL | 被解绑物品 ID |
| quantity | INTEGER | NOT NULL | 解绑数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`；`operation_ledger`。

#### cultivation_item_operations

- 用途：修为类物品使用回执。
- 定义位置：`features/back/migrations.py:74`，`apply_cultivation_item`，`back.004`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| exp_gain | INTEGER | NOT NULL | 获得修为 |
| hp_gain | INTEGER | NOT NULL | 获得气血 |
| mp_gain | INTEGER | NOT NULL | 获得真元 |
| atk_gain | INTEGER | NOT NULL | 获得攻击 |
| power_multiplier | REAL | NOT NULL | 计算时使用的战力/修为倍率（推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`（exp/hp/mp/atk）；`operation_ledger`。

#### skill_learning_operations

- 用途：使用技能书学习技能，`skill_type` 对应 `SKILL_COLUMNS` 中 `user_xiuxian` 的技能列名；`previous_item_id` 记录被替换的旧技能物品。
- 定义位置：`features/back/migrations.py:84`，`apply_skill_learning`，`back.005`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| skill_item_id | INTEGER | NOT NULL | 技能书物品 ID |
| skill_type | TEXT | NOT NULL | 技能类型（`SKILL_COLUMNS` 的键） |
| previous_item_id | INTEGER | NOT NULL | 被替换的旧技能物品 ID，0 表示原槽位为空 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian` 技能列；`operation_ledger`。

#### lottery_talisman_operations

- 用途：使用抽奖符。
- 定义位置：`features/back/migrations.py:93`，`apply_lottery_talisman`，`back.006`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| talisman_id | INTEGER | NOT NULL | 抽奖符物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| rewards_json | TEXT | NOT NULL | 抽奖结果 JSON（代码中写入的是 `payload` 变量，即预生成的奖励列表） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`；下游 `back`（奖励入包）；`operation_ledger`。

#### stone_item_reward_operations

- 用途：产出灵石的物品使用回执，`rewards_json` 为每件物品的固定灵石数列表。
- 定义位置：`features/back/migrations.py:102`，`apply_stone_reward`，`back.007`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| reward_type | TEXT | NOT NULL | 奖励类型标识（非空字符串，具体取值由调用方决定，待确认） |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量（等于奖励列表长度） |
| rewards_json | TEXT | NOT NULL | 每件物品的灵石奖励 JSON 数组 |
| total_stone | INTEGER | NOT NULL | 奖励灵石总数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian.stone`；`operation_ledger`。

#### three_cultivation_pill_operations

- 用途：三修丹使用回执，记录修为、气血、真元前后值。
- 定义位置：`features/back/migrations.py:111`，`apply_three_cultivation_pill`，`back.008`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| requested_exp | INTEGER | NOT NULL | 请求的修为值（推断：按修为折算效果） |
| exp_gain | INTEGER | NOT NULL | 获得修为 |
| hp_before / hp_after | INTEGER | NOT NULL | 使用前后气血 |
| mp_before / mp_after | INTEGER | NOT NULL | 使用前后真元 |
| power_multiplier | REAL | NOT NULL | 计算倍率（推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`；`operation_ledger`。

#### breakthrough_rate_item_operations

- 用途：突破几率加成物品使用回执。
- 定义位置：`features/back/migrations.py:122`，`apply_breakthrough_rate_item`，`back.009`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| rate_gain | INTEGER | NOT NULL | 突破率增加值 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`；`operation_ledger`。

#### recovery_item_operations

- 用途：恢复类物品使用回执，`mode` 取值 `hp_mp` / `full` / `stamina`。
- 定义位置：`features/back/migrations.py:131`，`apply_recovery_item`，`back.010`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| mode | TEXT | NOT NULL | 恢复模式：`hp_mp` / `full` / `stamina` |
| hp_before / hp_after | INTEGER | NOT NULL | 使用前后气血 |
| mp_before / mp_after | INTEGER | NOT NULL | 使用前后真元 |
| stamina_before / stamina_after | INTEGER | NOT NULL | 使用前后体力 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`（hp/mp/stamina）；`operation_ledger`。

#### permanent_atk_item_operations

- 用途：永久增加攻击的物品使用回执。
- 定义位置：`features/back/migrations.py:142`，`apply_permanent_atk_item`，`back.011`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| item_id | INTEGER | NOT NULL | 物品 ID |
| quantity | INTEGER | NOT NULL | 使用数量 |
| atk_gain | INTEGER | NOT NULL | 增加的攻击 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian.atk`；`operation_ledger`。

#### blessed_flag_replace_operations

- 用途：替换福地标记（`BlessedFlagReplaceSqlRepository`，跨 game 与 player 库原子替换）。
- 定义位置：`features/back/migrations.py:151`，`apply_blessed_flag_replace`，`back.012`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| result_json | TEXT | NOT NULL | 保存结果 JSON（含 user_id、item_id、previous_level、current_level、herb_speed、quantity） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`、`player.db` 福地相关表（推断）；`operation_ledger`。

#### equipment_operations

- 用途：装备穿戴/卸下回执，`action` 取值 `equip` / `unequip`。
- 定义位置：`features/back/migrations.py:159`，`apply_equipment`，`back.013`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| goods_id | INTEGER | NOT NULL | 装备物品 ID |
| action | TEXT | NOT NULL | `equip` / `unequip` |
| previous_id | INTEGER | NOT NULL DEFAULT 0 | 该槽位原来的装备物品 ID，0 表示空 |
| payload | TEXT | NOT NULL DEFAULT '' | 请求摘要 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`、`user_xiuxian`、`player.db` 装备栏表（推断）；`operation_ledger`。

### 2.2 每日运势（features/daily_fortune）

#### daily_fortune_claims

- 用途：记录玩家当日运势（1~100 分及对应标题、文案），主键保证每人每天只能领取一次。
- 定义位置：`features/daily_fortune/repository.py:12`，`DailyFortuneRepository.ensure_schema`，由 `features/daily_fortune/migrations.py:9` 的 `apply_daily_fortune` 调用，迁移版本 `daily_fortune.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| fortune_date | TEXT | NOT NULL, PK | 运势日期（YYYY-MM-DD） |
| score | TEXT 列声明为 INTEGER | NOT NULL | 运势分数 1~100（`random_source.randint(1, 100)`） |
| title | TEXT | NOT NULL | 运势标题 |
| message | TEXT | NOT NULL | 运势文案 |
| operation_id | TEXT | NOT NULL | 产生该记录的操作 ID |
| created_at | TEXT | NOT NULL | 创建时间 |

- 索引：主键 `(user_id, fortune_date)`。
- 依赖：`DailyFortuneApplication(game_db)` 写入，不修改 `user_xiuxian`；`operation_ledger`。

### 2.3 洞府（features/dongfu）

公共模式：洞府回执表全部在 `xiuxian.db`，而洞府状态投影 `dongfu_status` 在 `player.db`（见 2.8）。仓储以 game_db 为主库并 ATTACH `player_data`，先校验 `player_data.dongfu_status` 投影与请求一致，再写回执。

#### dongfu_feature_migrations

- 定义位置：`features/dongfu/migrations.py:6`，`apply_dongfu`，`dongfu.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `legacy.dongfu.001` |

#### dongfu_infiltrate_success_operations / dongfu_infiltrate_failure_operations

- 用途：洞府潜入成功/失败回执，两表结构相同。记录操作后剩余的潜入次数与被入侵次数。
- 定义位置：`features/dongfu/migrations.py:12`（成功，`dongfu.002`）、`:20`（失败，`dongfu.003`），game_db。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| infiltrate_left | INTEGER | NOT NULL | 操作后剩余潜入次数 |
| intrude_left | INTEGER | NOT NULL | 操作后目标剩余被入侵次数（推断） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `player_data.dongfu_status`（`infiltrate_date` / `infiltrate_active_count` / `infiltrate_random_count` / `intrude_date` / `intrude_count`）、`user_xiuxian`；`operation_ledger`。

#### dongfu_infiltration_operations

- 用途：潜入事件重放计划回执，供 `map/repository.py:replay_start` 等事件重放路径按 `(operation_id, user_id)` 幂等。
- 定义位置：`features/dongfu/migrations.py:50`，`apply_dongfu_event_replay`，`dongfu.005`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`user_xiuxian`、`player_data.dongfu_status`；`operation_ledger`。

#### dongfu_accelerate_operations / dongfu_fertilize_operations / dongfu_plant_operations

- 用途：洞府加速、施肥、种植回执，三表结构相同（仅操作 ID 与请求摘要）。
- 定义位置：`features/dongfu/operation_schema.py:9/19/28`，由 `apply_dongfu_operations`（`dongfu.004`）执行，game_db。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status`（`plant_seed_id`、`plant_start`、`plant_finish`、`planting` 等）、`back`（种子/肥料，推断）、`user_xiuxian`；`operation_ledger`。

#### dongfu_array_upgrade_operations

- 用途：洞府阵法升级回执。
- 定义位置：`features/dongfu/operation_schema.py:12`（`dongfu.004`，game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| level | INTEGER | NOT NULL | 升级后的阵法等级 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status.array_level`（条件更新 `WHERE array_level=?`）、`user_xiuxian`；`operation_ledger`。

#### dongfu_expansion_operations

- 用途：洞府扩建（增加地块数）回执。
- 定义位置：`features/dongfu/operation_schema.py:15`（`dongfu.004`，game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| previous_count | INTEGER | NOT NULL | 扩建前地块数 |
| current_count | INTEGER | NOT NULL | 扩建后地块数 |
| deed_cost | INTEGER | NOT NULL | 消耗的地契数量（推断） |
| stone_cost | INTEGER | NOT NULL | 消耗灵石数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status.plot_count`、`back`（地契）、`user_xiuxian.stone`；`operation_ledger`。

#### dongfu_harvest_operations

- 用途：洞府收获回执。
- 定义位置：`features/dongfu/operation_schema.py:22`（`dongfu.004`，game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| rewards | TEXT | NOT NULL | 收获奖励 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status`（`harvest_settlement`、`plant_slots`）、`back`；`operation_ledger`。

#### dongfu_patrol_operations

- 用途：洞府巡逻回执。
- 定义位置：`features/dongfu/operation_schema.py:25`（`dongfu.004`，game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| patrol_count | INTEGER | NOT NULL | 操作后当日巡逻次数 |
| patrol_guard | INTEGER | NOT NULL | 操作后巡逻守卫数（推断：可抵挡入侵次数） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status.patrol_date / patrol_count / patrol_guard`；`operation_ledger`。

#### dongfu_visit_reward_operations

- 用途：拜访他人洞府的奖励回执。
- 定义位置：`features/dongfu/operation_schema.py:31`（`dongfu.004`，game_db）；`gain` 列由 `features/dongfu/migrations.py:31` 的 `apply_dongfu_event_replay`（`dongfu.005`）补齐。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| gain | INTEGER | NOT NULL DEFAULT 0 | 获得奖励数值 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`player_data.dongfu_status.built`（访客与目标均需已建洞府）、`user_xiuxian`；`operation_ledger`。

### 2.4 饰品融合（features/fusion）

#### fusion_feature_migrations

- 定义位置：`features/fusion/migrations.py:5`，`apply_fusion`，`fusion.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `legacy.fusion.001` |

#### fusion_operations

- 用途：单次饰品融合回执。
- 定义位置：`features/fusion/migrations.py:11`，`apply_fusion_operations`，`fusion.002`（game_db）；`features/fusion/fusion_service.py:23` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| successful | INTEGER | NOT NULL | 是否融合成功（0/1） |
| protected | INTEGER | NOT NULL | 是否触发保护（保护符抵消失败，推断；0/1） |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`user_xiuxian`（灵石）、`player.db` 饰品表（推断）；`operation_ledger`。

#### fusion_batch_operations

- 用途：批量饰品融合回执。
- 定义位置：`features/fusion/migrations.py:16`（`fusion.002`，game_db）；`fusion_service.py:28` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| outcomes | TEXT | NOT NULL | 每件饰品的融合结果 JSON 数组 |
| successful_count | INTEGER | NOT NULL | 成功数 |
| failed_count | INTEGER | NOT NULL | 失败数 |
| protected_count | INTEGER | NOT NULL | 触发保护数 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：同 `fusion_operations`。

### 2.5 幻境（features/illusion）

`IllusionRepository().ensure_schema` 由 `illusion.001` 与 `illusion.002` 两次调用（game_db），全部 5 张业务表都在 `xiuxian.db`。

#### illusion_feature_migrations

- 定义位置：`features/illusion/migrations.py:7`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `illusion.001`、`legacy.illusion.001`、`illusion.002` |

#### illusion_user_state

- 用途：每用户一行的当日题目投影：当前周期、分配到的题目下标与当日已选答案。周期变化时重新随机分配题目。
- 定义位置：`features/illusion/repository.py:20`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| period_key | TEXT | NOT NULL | 周期标识（日） |
| question_index | INTEGER | NOT NULL | 本周期分配到的题目下标（0 起） |
| today_choice | TEXT | 可空 | 当日已选择的选项文本，未选择为 NULL |
| updated_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 更新时间 |

- 依赖：上游 `user_xiuxian`（`repository.py:270/322` 校验玩家）；下游 `illusion_choices`、`illusion_choice_stats`。

#### illusion_legacy_imports

- 用途：旧 JSON 数据一次性导入标记。已知键：`stats`（旧统计已导入）、`user-state-cleared`（旧用户状态已清理）。
- 定义位置：`features/illusion/repository.py:25`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| import_key | TEXT | PRIMARY KEY | 导入标记键 |

#### illusion_choices

- 用途：用户在某一周期内的最终选择记录。
- 定义位置：`features/illusion/repository.py:28`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| period_key | TEXT | NOT NULL, PK | 周期标识 |
| question_index | INTEGER | NOT NULL | 题目下标 |
| choice_index | INTEGER | NOT NULL | 所选选项下标 |
| selected_option | TEXT | NOT NULL | 所选选项文本 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键 `(user_id, period_key)`。

#### illusion_choice_stats

- 用途：某周期某题目各选项的全服选择计数，插入时 `+1`。
- 定义位置：`features/illusion/repository.py:34`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| period_key | TEXT | NOT NULL, PK | 周期标识 |
| question_index | INTEGER | NOT NULL, PK | 题目下标 |
| choice_index | INTEGER | NOT NULL, PK | 选项下标 |
| choice_count | INTEGER | NOT NULL | 该选项被选次数 |

- 索引：主键 `(period_key, question_index, choice_index)`。

#### illusion_choice_operations

- 用途：幻境选择回执。
- 定义位置：`features/illusion/repository.py:39`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| choice_count | INTEGER | NOT NULL | 选择后该选项的计数 |
| result_json | TEXT | 可空（旧库由 ALTER 补列） | 结算结果 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`illusion_user_state`、`illusion_choices`、`illusion_choice_stats`、`user_xiuxian`；`operation_ledger`。

### 2.6 传承（features/impart）

传承是唯一跨三个库的功能：`ImpartRepository(game_database, impart_database, player_database)`。祈愿、思恋流沙、灵石抽卡回执在 `xiuxian.db`；结晶抽卡、合成、分解回执与主状态在 `xiuxian_impart.db`；统计列在 `player.db` 的 `statistics`。服务层以某个库为主库，ATTACH 其他库为 `impart_data` / `player_data` 别名。

#### xiuxian_impart

- 用途：传承主状态表，每用户一行：祈愿次数、结晶余额（含精确文本影子列）、抽卡保底计数及各卡牌加成百分比。
- 定义位置：`features/impart/migrations.py:37`，`apply_impart_base_schema`（`impart.009`，impart_db）；`stone_num_exact` / `stone_num_precision_state` 由 `_apply_exact_integer_columns`（`impart.011`）补齐；重复行归档与唯一索引由 `impart.012` 建立；卡牌加成重算由 `impart.013` 执行。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | INTEGER | PRIMARY KEY | 自增行号 |
| user_id | TEXT | DEFAULT 0 | 玩家 QQ 号；唯一索引要求非空且非空白串 |
| impart_hp_per | INTEGER | DEFAULT 0 | 传承卡牌提供的气血加成百分比（推断） |
| impart_atk_per | INTEGER | DEFAULT 0 | 攻击加成百分比（推断） |
| impart_mp_per | INTEGER | DEFAULT 0 | 真元加成百分比（推断） |
| impart_exp_up | INTEGER | DEFAULT 0 | 修为获取加成（推断） |
| boss_atk | INTEGER | DEFAULT 0 | 对 Boss 攻击加成（推断） |
| impart_know_per | INTEGER | DEFAULT 0 | 悟性加成百分比（推断） |
| impart_burst_per | INTEGER | DEFAULT 0 | 爆发/暴击加成百分比（推断） |
| impart_mix_per | INTEGER | DEFAULT 0 | 炼丹成功率加成百分比（推断） |
| impart_reap_per | INTEGER | DEFAULT 0 | 收获加成百分比（推断） |
| impart_two_exp | INTEGER | DEFAULT 0 | 双倍修为概率/标记（待确认） |
| stone_num | INTEGER | DEFAULT 0 | 思恋结晶余额（整数列） |
| stone_num_exact | TEXT | 由 impart.011 补列 | 结晶余额精确十进制文本，超出 int64 时以此为准 |
| stone_num_precision_state | TEXT | NOT NULL DEFAULT 'exact' | 结晶精度状态（`exact` 等，取值由 `xiuxian_crystal_precision_state` 决定） |
| impart_lv | INTEGER | DEFAULT 0 | 传承等级（推断） |
| impart_num | INTEGER | DEFAULT 0 | 累计抽卡次数（保底计数） |
| exp_day | INTEGER | DEFAULT 0 | 结晶抽卡产出的虚神界时间（天）（推断，对应统计列「虚神界时间获取」） |
| wish | INTEGER | DEFAULT 0 | 当前祈愿值（影响抽卡权重，推断） |

- 索引与触发器：
  - `xiuxian_impart_user_id_unique`：`UNIQUE INDEX ON xiuxian_impart(user_id) WHERE user_id IS NOT NULL AND length(trim(CAST(user_id AS TEXT)))>0`（`migrations.py:339`）。
  - 触发器 `impart_crystal_exact_write_guard`（`migrations.py:191`）：`BEFORE UPDATE OF stone_num`，若 `stone_num` 变化但 `stone_num_exact` 未同步变化则 `RAISE(ABORT)`。
- 依赖：上游 `impart_cards`（`refresh_card_bonuses` 根据持卡重算 `impart_*_per` 列）、`love_sand_operations` / `impart_crystal_draw_operations` / `impart_card_disassemble_operations`（余额变更）；下游 `user_xiuxian` 战力计算（通过 ATTACH `impart_data.xiuxian_impart` 读取）。

#### impart_cards

- 用途：用户持有传承卡及数量。
- 定义位置：`features/impart/migrations.py:47`（`impart.009`，impart_db，权威）；`features/impart/impart_data.py:42` 重复定义（`IMPART_DATA` 初始化时惰性创建，并从 `<data>/impart/impart_person.json` 迁移旧数据）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| card_name | TEXT | NOT NULL, PK | 卡牌名称（对应 `impart_all` 卡牌定义） |
| quantity | INTEGER | DEFAULT 1 | 持有数量 |

- 索引：主键 `(user_id, card_name)`；写入使用 `ON CONFLICT(user_id,card_name) DO UPDATE SET quantity=quantity+?`。
- 依赖：上游 `impart_prayer_operations`、`impart_draw_operations`、`impart_card_compose_operations`、`impart_card_disassemble_operations`；下游 `xiuxian_impart` 加成列。

#### impart_feature_migrations

- 定义位置：`features/impart/migrations.py:53`，`apply_impart`，写入 `legacy.impart.001`。注意 `apply_impart` 未出现在 `plugin.py::build_migrations()` 的 `Migration(...)` 清单中（清单从 `impart.002` 开始），该表目前由哪条启动路径创建待确认；按功能归属推断位于 `xiuxian_impart.db`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本 |

#### impart_prayer_operations

- 用途：祈愿石使用回执，记录消耗前后卡牌与计数。
- 定义位置：`features/impart/migrations.py:59`，`apply_impart_prayer_operations`（`impart.002`，game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| identity_json | TEXT | NOT NULL | 操作者身份 JSON |
| cards_json | TEXT | NOT NULL | 使用前持有卡牌 JSON |
| new_cards_json | TEXT | NOT NULL | 使用后卡牌 JSON |
| card_counts_json | TEXT | NOT NULL | 使用后各卡数量 JSON |
| item_remaining | INTEGER | NOT NULL | 使用后祈愿石剩余数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `back`（祈愿石 `goods_num`/`bind_num`）、`impart_data.xiuxian_impart`（存在性校验）；下游 `impart_data.impart_cards`、`player_data.statistics`（「祈愿石使用」「传承新卡」「传承重复卡」）；`operation_ledger`。

#### love_sand_operations

- 用途：思恋流沙使用回执，消耗物品增加结晶余额。
- 定义位置：`features/impart/migrations.py:76`，`apply_impart_love_sand_operations`（`impart.004`，game_db）；`stone_num_exact` / `stone_num_precision_state` 由 `apply_impart_exact_crystal_game_receipts`（`impart.010`）补齐；`transaction_service.py:503/543` 有扩展版 DDL。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| gained | INTEGER | NOT NULL | 获得结晶数 |
| stone_num | INTEGER | NOT NULL | 操作后结晶余额 |
| stone_num_exact | TEXT | 由 impart.010 补列 | 余额精确文本 |
| stone_num_precision_state | TEXT | NOT NULL DEFAULT 'exact' | 余额精度状态 |
| item_remaining | INTEGER | NOT NULL | 使用后流沙剩余数量 |

- 注意：该表没有 `created_at` 列。
- 依赖：上游 `back`、`user_xiuxian`；下游 `impart_data.xiuxian_impart.stone_num`、`player_data.statistics`（「思恋流沙使用」「思恋结晶获取」）；`operation_ledger`。

#### impart_draw_operations

- 用途：灵石付费抽卡回执。
- 定义位置：`features/impart/migrations.py:94`，`apply_impart_draw_operations`（`impart.006`，game_db，权威，列均 NOT NULL）；`transaction_service.py:41/91` 为旧版宽松 DDL（列可空，`cards_json DEFAULT '[]'`），旧库先按此建表再由迁移补列。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| wish | INTEGER | NOT NULL | 抽卡时的祈愿值 |
| draw_count | INTEGER | NOT NULL | 抽卡次数 |
| cards_json | TEXT | NOT NULL（旧库 DEFAULT '[]'） | 抽卡结果 JSON 数组 |

- 注意：该表没有 `created_at` 列。
- 依赖：上游 `user_xiuxian.stone`、`impart_data.xiuxian_impart`（`wish`、`impart_num`）；下游 `impart_data.impart_cards`、`player_data.statistics`（「传承抽卡」等 10 列）；`operation_ledger`。

#### impart_crystal_draw_operations

- 用途：结晶付费抽卡回执（`ImpartCrystalDrawSqlRepository`，以 impart_db 为主库，ATTACH `player_data`）。
- 定义位置：`features/impart/migrations.py:110`，`apply_impart_crystal_draw_operations`（`impart.007`，impart_db）；精确列由 `impart.011` 补齐。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| wish | INTEGER | NOT NULL | 抽卡时祈愿值 |
| stone_num | INTEGER | NOT NULL | 操作后结晶余额 |
| stone_num_exact | TEXT | 由 impart.011 补列 | 余额精确文本 |
| stone_num_precision_state | TEXT | NOT NULL DEFAULT 'exact'（推断，由补列函数统一添加） | 余额精度状态 |
| exp_day | INTEGER | NOT NULL | 本次获得/累计的虚神界天数（推断） |
| cards_json | TEXT | NOT NULL | 抽卡结果 JSON |

- 注意：该表没有 `created_at` 列。
- 依赖：`xiuxian_impart.stone_num`、`impart_cards`、`player_data.statistics`（「思恋结晶消耗」「虚神界时间获取」）；`operation_ledger`。

#### impart_card_compose_operations

- 用途：传承卡合成回执（多张低阶卡合成一张高阶卡）。
- 定义位置：`features/impart/migrations.py:118`（`impart.007`，impart_db，权威）；`transaction_service.py:198/241` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| source_quantity | INTEGER | NOT NULL | 合成后源卡剩余数量 |
| target_quantity | INTEGER | NOT NULL | 合成后目标卡数量 |

- 依赖：`impart_cards`（源卡 `quantity-?`，为 0 时 DELETE；目标卡 `+1`）、`xiuxian_impart`（存在性校验）、`player_data.statistics`（推断）；`operation_ledger`。

#### impart_card_disassemble_operations

- 用途：传承卡分解回执，分解卡牌获得结晶。
- 定义位置：`features/impart/migrations.py:123`（`impart.007`，impart_db）；精确列由 `impart.011` 补齐；`transaction_service.py:330/380` 有含精确列的 DDL。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| card_quantity | INTEGER | NOT NULL | 分解后该卡剩余数量 |
| stone_quantity | INTEGER | NOT NULL | 操作后结晶余额 |
| stone_quantity_exact | TEXT | 由 impart.011 补列 | 余额精确文本 |
| stone_quantity_precision_state | TEXT | NOT NULL DEFAULT 'exact' | 余额精度状态 |

- 注意：该表没有 `created_at` 列。
- 依赖：`impart_cards`、`xiuxian_impart.stone_num`；`operation_ledger`。

#### impart_legacy_crystal_operations

- 用途：旧版结晶余额迁移（`legacy_crystal_repository.py`）的回执。
- 定义位置：`features/impart/migrations.py:173`，`apply_impart_exact_crystal_balances`（`impart.011`，impart_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| result_json | TEXT | NOT NULL | 迁移结果 JSON |

- 依赖：`xiuxian_impart.stone_num`；`operation_ledger`。

#### statistics

- 用途：跨功能共享的玩家统计宽表，每个功能通过 `ALTER TABLE statistics ADD COLUMN "<中文名>"` 追加自己的计数列。本分片涉及的列由传承与炼丹迁移添加；其他列（闭关次数、切磋胜负、抢灵石、前世等）由 buff/base/past_life/rift 等功能添加，不在本文展开。
- 定义位置：`features/impart/migrations.py:67`（`impart.003`）、`:83`（`impart.005`）、`:454`（`impart.008`），`features/mixelixir/migrations.py:94`（`mixelixir.003`），均在 player_db 执行；`transaction_service.py:548` 与 `mixelixir/transaction_service.py:1137` 的 `player_data.statistics` 为 ATTACH 别名写法，不是独立表。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| 祈愿石使用 | INTEGER | DEFAULT 0 | 祈愿石使用次数（impart.003） |
| 传承新卡 | INTEGER | DEFAULT 0 | 获得新卡次数（impart.003） |
| 传承重复卡 | INTEGER | DEFAULT 0 | 获得重复卡次数（impart.003） |
| 思恋流沙使用 | INTEGER | DEFAULT 0 | 思恋流沙使用次数（impart.005） |
| 思恋结晶获取 | INTEGER | DEFAULT 0 | 累计获得结晶（impart.005） |
| 传承抽卡 | INTEGER | DEFAULT 0 | 传承抽卡次数/结果计数（impart.008，推断） |
| 传承抽卡次数 | INTEGER | DEFAULT 0 | 累计抽卡次数（impart.008） |
| 传承抽卡灵石消耗 | INTEGER | DEFAULT 0 | 抽卡累计消耗灵石（impart.008） |
| 传承祈愿 | INTEGER | DEFAULT 0 | 祈愿相关计数（impart.008，待确认） |
| 传承祈愿次数 | INTEGER | DEFAULT 0 | 祈愿次数（impart.008） |
| 思恋结晶消耗 | INTEGER | DEFAULT 0 | 结晶抽卡累计消耗（impart.008） |
| 虚神界时间获取 | INTEGER | DEFAULT 0 | 结晶抽卡累计获得虚神界天数（impart.008） |
| 传承保底次数 | INTEGER | DEFAULT 0 | 保底触发/累计计数（impart.008，推断） |
| 炼丹次数 | INTEGER | DEFAULT NULL | 炼丹精炼次数（mixelixir.003） |

- 索引：主键。
- 依赖：写入方 `impart_prayer_operations`、`love_sand_operations`、`impart_draw_operations`、`impart_crystal_draw_operations`、`mixelixir_refine_reward_operations`；读取方为各功能统计展示。

### 2.7 互动奖励（features/interactive）

全部表在 `xiuxian.db`，由 `InteractiveRepository.ensure_schema`（`interactive.001`）创建，`InteractiveApplication(game_db)` 使用。业务日期由 `domain.business_date()` 计算。

#### interactive_feature_migrations

- 定义位置：`features/interactive/migrations.py:9`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本 |

#### interactive_exp_daily_claims

- 用途：每日修为奖励领取记录，只在 `granted` 为真时写入。
- 定义位置：`features/interactive/repository.py:27`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| business_date | TEXT | NOT NULL, PK | 业务日期 |
| operation_id | TEXT | NOT NULL | 领取操作 ID |
| exp_reward | INTEGER | NOT NULL | 获得修为 |

#### interactive_exp_daily_reward_operations

- 用途：每日修为奖励回执。是否发放及比例由 `sha256("interactive-exp:<operation_id>")` 确定（约 50% 发放，比例 0.1%~0.9%，再乘以 `min(0.1*max(rank//3,1),1)`）。
- 定义位置：`features/interactive/repository.py:28`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | `[user_id, expected_level, rank_value, day]` |
| granted | INTEGER | NOT NULL | 是否发放（0/1） |
| exp_reward | INTEGER | NOT NULL | 发放修为，未发放为 0 |
| exp | INTEGER | NOT NULL | 结算后玩家修为 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：上游 `user_xiuxian.exp / level`（条件更新，不一致返回 `state_changed`）；`operation_ledger`。

#### interactive_stone_daily_claims / interactive_stone_daily_reward_operations

- 用途：每日灵石奖励领取记录与回执，结构与修为版对应；发放时奖励 1,000,000 ~ 5,000,000 灵石（`1_000_000 + hash % 4_000_001`）。
- 定义位置：`features/interactive/repository.py:29`（claims）、`:30`（operations）。

| 表 | 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|---|
| interactive_stone_daily_claims | user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| interactive_stone_daily_claims | business_date | TEXT | NOT NULL, PK | 业务日期 |
| interactive_stone_daily_claims | operation_id | TEXT | NOT NULL | 领取操作 ID |
| interactive_stone_daily_claims | stone_reward | INTEGER | NOT NULL | 获得灵石 |
| interactive_stone_daily_reward_operations | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| interactive_stone_daily_reward_operations | payload | TEXT | NOT NULL | 请求摘要 JSON |
| interactive_stone_daily_reward_operations | granted | INTEGER | NOT NULL | 是否发放（0/1） |
| interactive_stone_daily_reward_operations | stone_reward | INTEGER | NOT NULL | 发放灵石，未发放为 0 |
| interactive_stone_daily_reward_operations | stone | INTEGER（写入用 `xiuxian_int_store`） | NOT NULL | 结算后玩家灵石 |
| interactive_stone_daily_reward_operations | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`user_xiuxian.stone`（`xiuxian_int_cmp` 条件更新）；`operation_ledger`。

#### interactive_greeting_claims

- 用途：早安/晚安问候占位记录，每种问候每天的位置唯一。
- 定义位置：`features/interactive/repository.py:31`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| kind | TEXT | NOT NULL, PK | 问候类型：`morning` / `night` |
| business_date | TEXT | NOT NULL, PK | 业务日期 |
| user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| position | INTEGER | NOT NULL, UNIQUE(kind,business_date,position) | 当日排名位次 |
| operation_id | TEXT | NOT NULL | 领取操作 ID |

- 索引：主键 `(kind, business_date, user_id)`；唯一索引 `(kind, business_date, position)`。

#### interactive_greeting_operations

- 用途：问候回执；未抢到位置时 `claimed=0`，抢到时 `claimed=1`。
- 定义位置：`features/interactive/repository.py:32`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| business_date | TEXT | NOT NULL | 业务日期 |
| claimed | INTEGER | NOT NULL | 是否占位成功（0/1） |
| position | INTEGER | NOT NULL | 位次 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`interactive_greeting_claims`；`operation_ledger`。

#### interactive_daily_fortunes / interactive_daily_fortune_operations

- 用途：互动版每日运势记录与回执（与 `daily_fortune_claims` 为两套独立实现）。
- 定义位置：`features/interactive/repository.py:33`（fortunes）、`:34`（operations）。

| 表 | 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|---|
| interactive_daily_fortunes | user_id | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| interactive_daily_fortunes | business_date | TEXT | NOT NULL, PK | 业务日期 |
| interactive_daily_fortunes | fortune_type | TEXT | NOT NULL | 运势类型 |
| interactive_daily_fortunes | description | TEXT | NOT NULL | 运势描述 |
| interactive_daily_fortunes | stars | TEXT | NOT NULL | 星级（文本） |
| interactive_daily_fortunes | operation_id | TEXT | NOT NULL | 操作 ID |
| interactive_daily_fortune_operations | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| interactive_daily_fortune_operations | payload | TEXT | NOT NULL | 请求摘要 JSON |
| interactive_daily_fortune_operations | business_date | TEXT | NOT NULL | 业务日期 |
| interactive_daily_fortune_operations | fortune_type | TEXT | NOT NULL | 运势类型 |
| interactive_daily_fortune_operations | description | TEXT | NOT NULL | 运势描述 |
| interactive_daily_fortune_operations | stars | TEXT | NOT NULL | 星级 |
| interactive_daily_fortune_operations | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

### 2.8 地图与洞府状态（features/map）

`MapRepository(game_db, player_db)` 以 ATTACH `player_data` 访问玩家侧表。迁移分库：`map.003/005/008/013/015/016/017/018/020` 在 player_db，其余在 game_db。

#### map_feature_migrations

- 定义位置：`features/map/migrations.py:5`，`map.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `map.001` |

#### 地图回执表公共模式

除 `map_interactive_terminal_operations`、`map_combat_plan_operations`（在 player.db）外，地图回执表都在 `xiuxian.db`，列为「`operation_id` + `payload` + 结果列 + `created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`」。`result_status` 为 `applied` 或拒绝原因；重放时 `applied` 返回 `duplicate`。

| 表名 | 定义位置（迁移版本） | 特有字段（类型 / 约束 / 说明） |
|---|---|---|
| map_movement_operations | map/migrations.py:11（map.002，game_db） | stamina INTEGER NOT NULL：移动后剩余体力 |
| map_home_return_operations | map/migrations.py:19（map.003，player_db） | result_status TEXT NOT NULL；realm / heaven / node_name TEXT NOT NULL DEFAULT ''：回城后的境界/天/节点名；node_id TEXT NOT NULL DEFAULT ''：回城后节点 ID |
| map_interactive_start_operations | map/migrations.py:29（map.004，game_db） | result_status TEXT NOT NULL；stamina INTEGER NOT NULL DEFAULT 0：开始后剩余体力；action_json TEXT NOT NULL DEFAULT '{}'：创建的互动动作快照 JSON |
| map_interactive_terminal_operations | map/migrations.py:38（map.005，player_db） | result_status TEXT NOT NULL；action_json TEXT NOT NULL DEFAULT '{}'：结算后的动作快照 JSON |
| map_resource_reward_operations | map/migrations.py:44（map.006，game_db） | stone INTEGER NOT NULL（`xiuxian_int_store` 写入）：结算后灵石；rewards TEXT NOT NULL：采集奖励 JSON |
| map_explore_start_operations | map/migrations.py:51（map.007，game_db） | stamina INTEGER NOT NULL：开始后剩余体力 |
| map_explore_settlement_operations | map/migrations.py:65（map.009，game_db） | stone INTEGER NOT NULL；rewards TEXT NOT NULL：探索奖励 JSON |
| map_mission_claim_operations | map/migrations.py:69（map.010，game_db） | stone INTEGER NOT NULL；rewards TEXT NOT NULL：任务奖励 JSON |
| map_seed_purchase_operations | map/migrations.py:73（map.011，game_db） | quantity INTEGER NOT NULL：购买数量；cost INTEGER NOT NULL：花费；stone INTEGER NOT NULL：购买后灵石；inventory INTEGER NOT NULL：购买后库存 |
| map_dongfu_build_operations | map/migrations.py:77（map.012，game_db） | stone INTEGER NOT NULL：建造后灵石 |
| map_combat_start_operations | map/migrations.py:119（map.014，game_db） | result_status TEXT NOT NULL；stamina INTEGER NOT NULL DEFAULT 0；task_json TEXT NOT NULL DEFAULT '{}'：创建的战斗任务快照 JSON |

以上各表公共字段：`operation_id TEXT PRIMARY KEY`（操作 ID）、`payload TEXT NOT NULL`（请求摘要 JSON）、`created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP`（创建时间）。

- 共同依赖：上游 `user_xiuxian`（`stamina`、`stone`、境界）、`player_data.map_status`、`player_data.map_daily_limit`、`player_data.map_cooldown`、`player_data.map_mission`、`player_data.map_explore_status`、`player_data.dongfu_status`；`back`（种子，推断）；地图节点配置 JSON（`data/` 下地图数据，推断）；`operation_ledger`。

#### map_combat_plan_operations

- 用途：地图战斗计划回执（与 `map_combat_settlement` 同事务写入）。
- 定义位置：`features/map/migrations.py:129`，`map.016`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| task_id | TEXT | NOT NULL | 战斗任务 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON（代码中传入的是 snapshot，推断两者同值） |
| snapshot | TEXT | NOT NULL | 战斗快照 JSON |
| created_at | TEXT | NOT NULL DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### map_interactive_actions

- 用途：每用户最多一行，记录进行中的地图互动动作（采集类）。`status` 为 `active`，过期后改为 `expired`，结算后更新为结果状态。
- 定义位置：`features/map/migrations.py:37`，`map.005`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| action_id | TEXT | NOT NULL UNIQUE | 动作 ID |
| action_type | TEXT | NOT NULL | 动作类型（如采集；推断） |
| status | TEXT | NOT NULL | `active` / `expired` / 结算状态 |
| state_json | TEXT | NOT NULL | 动作状态 JSON |
| settlement_json | TEXT | NOT NULL DEFAULT '' | 结算结果 JSON，未结算为空 |
| ready_at | TEXT | NOT NULL | 可结算时间 |
| expires_at | TEXT | NOT NULL | 过期时间 |
| cooldown_seconds | INTEGER | NOT NULL | 结算后的冷却秒数 |
| updated_at | TEXT | NOT NULL | 更新时间（也用于写入冷却截止，推断） |

- 索引：主键；`action_id` 唯一约束。
- 依赖：`player_data.map_cooldown.gather_cd_until`、`map_interactive_start_operations`、`map_interactive_terminal_operations`；`operation_ledger`。

#### map_cooldown

- 用途：玩家地图各动作的冷却截止时间。
- 定义位置：`features/map/migrations.py:39`（`map.005`，仅 `gather_cd_until`），`:145`（`map.018` 完整定义，player_db）；`explore_start_cd_until` 由 `map.008`、`combat_cd_until` 由 `map.015` 补列。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| gather_cd_until | TEXT | DEFAULT NULL | 采集冷却截止时间 |
| explore_start_cd_until | TEXT | DEFAULT NULL | 探索开始冷却截止时间 |
| combat_cd_until | TEXT | DEFAULT NULL | 战斗冷却截止时间 |

#### map_explore_status

- 用途：玩家探索进行状态。旧库可能存在 `reward_plan` 列，代码在检测到时一并读写。
- 定义位置：`features/map/migrations.py:55`（`map.008`）、`:155`（`map.018` 完整定义），player_db。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| running | INTEGER | NOT NULL DEFAULT 0 | 是否探索中（0/1） |
| node_type | TEXT | NOT NULL DEFAULT '' | 探索节点类型 |
| node_name | TEXT | NOT NULL DEFAULT '' | 探索节点名 |
| start_time | TEXT | NOT NULL DEFAULT '' | 开始时间 |
| duration_min | INTEGER | NOT NULL DEFAULT 0 | 已持续分钟数（推断） |
| settlement | TEXT | NOT NULL DEFAULT '' | 结算快照 JSON |
| max_duration_min | INTEGER | NOT NULL DEFAULT 0 | 最长探索时长（分钟） |
| interval_min | INTEGER | NOT NULL DEFAULT 0 | 结算间隔（分钟） |
| reward_plan | TEXT | 旧库遗留列 | 旧版奖励计划（推断） |

- 依赖：`map_explore_start_operations`、`map_explore_settlement_operations`。

#### dongfu_status

- 用途：玩家洞府状态投影（player.db 侧），地图洞府建造与洞府功能的所有仓储都通过 `player_data.dongfu_status` 读写。
- 定义位置：`features/map/migrations.py:81`（`map.013`）、`:90`（`map.017` 补齐全部列，权威），player_db。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| built | INTEGER | NOT NULL DEFAULT 0 | 是否已建造洞府（0/1） |
| realm / heaven | TEXT | 可空 | 洞府所在境界 / 天 |
| node_id / node_name / node_type | TEXT | 可空 | 洞府所在地图节点 |
| array_level | INTEGER | DEFAULT 0 | 阵法等级 |
| planting | INTEGER | DEFAULT 0 | 是否种植中（0/1，推断） |
| plant_seed_id | INTEGER | DEFAULT 0 | 当前种植的种子 ID |
| plant_start | TEXT | DEFAULT '' | 种植开始时间 |
| harvest_settlement | TEXT | DEFAULT '' | 收获结算 JSON |
| plant_finish | TEXT | DEFAULT '' | 预计成熟时间 |
| plant_slots | TEXT | DEFAULT '' | 多地块种植状态 JSON |
| plot_count | INTEGER | DEFAULT 3 | 地块数 |
| intrude_date | TEXT | DEFAULT '' | 最近被入侵日期 |
| intrude_count | INTEGER | DEFAULT 0 | 当日被入侵次数 |
| infiltrate_date | TEXT | DEFAULT '' | 最近潜入日期 |
| infiltrate_active_count | INTEGER | DEFAULT 0 | 当日主动潜入次数（推断） |
| infiltrate_random_count | INTEGER | DEFAULT 0 | 当日随机潜入次数（推断） |
| patrol_date | TEXT | DEFAULT '' | 最近巡逻日期 |
| patrol_count | INTEGER | DEFAULT 0 | 当日巡逻次数 |
| patrol_guard | INTEGER | DEFAULT 0 | 巡逻守卫数 |

- 依赖：上游 `map_dongfu_build_operations`（建造）与全部 `dongfu_*_operations`；`user_xiuxian`。

#### map_combat_settlement

- 用途：玩家当前地图战斗结算快照，每用户一行。
- 定义位置：`features/map/migrations.py:123`，`map.015`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| snapshot | TEXT | NOT NULL DEFAULT '' | 战斗快照 JSON |

- 依赖：`map_combat_start_operations`（game_db）、`map_combat_plan_operations`。

#### map_daily_limit

- 用途：玩家当日采集/战斗/探索次数与资源累计。
- 定义位置：`features/map/migrations.py:139`，`map.018`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| date | TEXT | NOT NULL DEFAULT '' | 业务日期 |
| gather_count | INTEGER | DEFAULT 0 | 当日采集次数 |
| combat_count | INTEGER | DEFAULT 0 | 当日战斗次数 |
| explore_count | INTEGER | DEFAULT 0 | 当日探索次数 |
| resource_total_count | INTEGER | DEFAULT 0 | 当日资源累计 |

#### map_status

- 用途：玩家当前地图位置与已访问节点。
- 定义位置：`features/map/migrations.py:150`，`map.018`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| realm | TEXT | DEFAULT '' | 当前境界 |
| heaven | TEXT | DEFAULT '' | 当前天 |
| node_id | TEXT | DEFAULT '' | 当前节点 ID |
| visited_nodes | TEXT | DEFAULT '[]' | 已访问节点 JSON 数组 |

- 索引：主键；`map_nearby_position_text_uid ON map_status(realm,heaven,node_id,CAST(user_id AS TEXT))`（`map.020`，player_db）。另有 `map_nearby_profile_text_uid ON user_xiuxian(CAST(user_id AS TEXT))`（`map.019`，game_db）供附近玩家查询。
- 依赖：上游 `map_movement_operations`、`map_home_return_operations`。

#### map_mission

- 用途：玩家当日地图任务进度。
- 定义位置：`features/map/migrations.py:163`，`map.018`（player_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| date | TEXT | NOT NULL DEFAULT '' | 任务日期 |
| mission_type | TEXT | 可空 | 任务类型 |
| target | INTEGER | DEFAULT 0 | 目标数量 |
| claimed | INTEGER | DEFAULT 0 | 是否已领取（0/1） |
| settlement | TEXT | DEFAULT '' | 结算快照 JSON |

- 依赖：`map_mission_claim_operations`。

### 2.9 炼丹（features/mixelixir）

`MixelixirApplication(game_db, player_db)`；炼丹主状态在 `player.db` 的 `mix_elixir_info`（不在本分片），本文各表除 `statistics` 外均在 `xiuxian.db`。

#### mixelixir_feature_migrations

- 定义位置：`features/mixelixir/migrations.py:5`（`mixelixir.001`）、`:87`（`mixelixir.004`），game_db。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `mixelixir.001`、`mixelixir.004` |

#### mixelixir_refine_tasks

- 用途：精炼任务。扣除材料时创建任务（`status='ready'`），领取奖励时改为 `claimed` 并记录 `claimed_at`；`expected_mix_state` / `updated_mix_state` 保存炼丹状态前后快照。
- 定义位置：`features/mixelixir/migrations.py:11`，`apply_mixelixir_refine_claim`（`mixelixir.002`，game_db，权威，含 DEFAULT 列）；`transaction_service.py:784` 为旧版 DDL（无 DEFAULT）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| task_id | TEXT | PRIMARY KEY | 任务 ID |
| user_id | TEXT | NOT NULL | 玩家 QQ 号 |
| recipe_set_id | TEXT | NOT NULL | 所属丹方配置集 ID |
| recipe_key | TEXT | NOT NULL DEFAULT '' | 配方键 |
| status | TEXT | NOT NULL | `ready` / `claimed` |
| materials_json | TEXT | NOT NULL | 消耗的材料快照 JSON |
| reward_id | INTEGER | NOT NULL DEFAULT 0 | 奖励物品 ID |
| reward_name | TEXT | NOT NULL DEFAULT '' | 奖励物品名 |
| reward_quantity | INTEGER | NOT NULL | 奖励数量 |
| expected_mix_state | TEXT | NOT NULL DEFAULT '{}' | 请求时的炼丹状态 JSON |
| updated_mix_state | TEXT | NOT NULL DEFAULT '{}' | 扣除材料后的炼丹状态 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| claimed_at | TIMESTAMP | 可空 | 领取时间 |

- 依赖：上游 `mixelixir_recipe_sets`、`back`（材料）、`player_data.mix_elixir_info`；下游 `mixelixir_refine_cost_operations`、`mixelixir_refine_reward_operations`、`player_data.statistics.炼丹次数`。

#### mixelixir_refine_cost_operations

- 用途：精炼材料扣除回执。
- 定义位置：`features/mixelixir/migrations.py:33`（`mixelixir.002`，game_db）；`transaction_service.py:731/791` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| task_id | TEXT | NOT NULL | 对应精炼任务 ID |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### mixelixir_refine_reward_operations

- 用途：精炼奖励领取回执。
- 定义位置：`features/mixelixir/migrations.py:38`（`mixelixir.002`，game_db）；`transaction_service.py:1024/1052` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| task_id | TEXT | NOT NULL | 对应精炼任务 ID |
| reward_id | INTEGER | NOT NULL | 奖励物品 ID |
| reward_name | TEXT | NOT NULL | 奖励物品名 |
| reward_quantity | INTEGER | NOT NULL | 奖励数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### mixelixir_harvest_operations

- 用途：炼丹采集（灵草收获）回执。
- 定义位置：`features/mixelixir/migrations.py:46`（`mixelixir.004`，game_db）；`transaction_service.py:211/264` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| harvested_at | TEXT | NOT NULL | 本次收获时间点 |
| rewards_json | TEXT | NOT NULL | 收获奖励 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### mixelixir_settlement_operations

- 用途：炼丹结算回执。
- 定义位置：`features/mixelixir/migrations.py:49`（`mixelixir.004`，game_db）；`transaction_service.py:1196/1242` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| reward_quantity | INTEGER | NOT NULL | 结算奖励数量 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### mixelixir_harvest_level_upgrade_operations / mixelixir_fire_control_upgrade_operations

- 用途：采集等级 / 控火等级升级回执，两表结构相同。
- 定义位置：`features/mixelixir/migrations.py:52`（采集，`mixelixir.004`）、`:56`（控火，`mixelixir.004`），game_db；`transaction_service.py:369/425`、`:551/607` 重复定义。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| cost | INTEGER | NOT NULL（`xiuxian_int_store`） | 升级花费灵石 |
| wallet_stone | INTEGER | NOT NULL（`xiuxian_int_store`） | 扣费前钱包灵石（推断，代码传入 `current_stone`） |
| level | INTEGER | NOT NULL | 升级后等级 |
| experience | INTEGER | NOT NULL | 升级后剩余经验 |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 依赖：`user_xiuxian.stone`、`player_data.mix_elixir_info`；`operation_ledger`。

#### mixelixir_recipe_save_operations

- 用途：丹方保存回执。
- 定义位置：`features/mixelixir/transaction_service.py:47`、`:90`（两处相同 DDL）。该 DDL 未出现在 `features/mixelixir/migrations.py` 的任何 `apply_*` 中，启动迁移未收录，当前只在事务服务内创建（推断位于 game_db，与 `MixelixirTransactionService(game_db)` 一致）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| operation_id | TEXT | PRIMARY KEY | 操作 ID |
| payload | TEXT | NOT NULL | 请求摘要 JSON |
| recipe_set_id | TEXT | NOT NULL | 丹方配置集 ID |
| recipes_json | TEXT | NOT NULL | 保存后的配方列表 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

#### mixelixir_recipe_sets

- 用途：每用户一行的丹方配置集（材料、丹炉、配方快照与每日计数）。
- 定义位置：`features/mixelixir/transaction_service.py:84`（启动迁移未收录，见上）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| user_id | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| recipe_set_id | TEXT | UNIQUE NOT NULL | 配置集 ID |
| daily_count | INTEGER | NOT NULL | 当日炼丹次数 |
| materials_json | TEXT | NOT NULL | 材料快照 JSON |
| furnaces_json | TEXT | NOT NULL | 丹炉快照 JSON |
| recipes_json | TEXT | NOT NULL | 配方列表 JSON |
| created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 索引：主键；`recipe_set_id` 唯一。
- 依赖：`mixelixir_recipe_save_operations`、`mixelixir_refine_tasks.recipe_set_id`。

### 2.10 宠物（features/pet）

`features/pet/schema.py` 明确：`pet_active_switch_operations` / `pet_travel_start_operations` / `pet_fusion_breakthrough_operations` 的仓储只接 player 库（`pet.005`，player_db）；`pet_feed_operations` / `pet_release_operations` / `pet_skill_reroll_operations` 以 game 为主库、player 作附库（`pet.006`，game_db）。`PetApplication(game_db, player_db)`。宠物本体表 `player_pet` / `player_pet_item` 在 player.db（不在本分片）。请求路径只校验「表存在 + 列齐全」，缺失返回 `schema_missing`。

#### pet_feature_migrations

- 定义位置：`features/pet/migrations.py:6`，`pet.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本，写入 `pet.001` |

#### 宠物回执表字段一览

| 表名 | 定义位置（迁移版本 / 库） | 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|---|---|
| pet_hatch_operations | pet/migrations.py:12（pet.002 / game_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | result_json | TEXT | 可空（旧库 ALTER 补列） | 孵化结果 JSON（消耗、生成的宠物、保底计数） |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_skill_replace_operations | pet/migrations.py:23（pet.003 / player_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | skill_id | TEXT | NOT NULL | 替换后的技能 ID |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_travel_claim_operations | pet/migrations.py:31（pet.004 / game_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_active_switch_operations | pet/migrations.py:41（pet.005 / player_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | active_uid | TEXT | NOT NULL | 切换后出战宠物 UID |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_travel_start_operations | pet/migrations.py:44（pet.005 / player_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_fusion_breakthrough_operations | pet/migrations.py:47（pet.005 / player_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | 可空 | 请求摘要 JSON |
| | | stars | INTEGER | 可空 | 突破后星级 |
| | | exp | INTEGER | 可空 | 突破后经验 |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_feed_operations | pet/migrations.py:53（pet.006 / game_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | 可空 | 请求摘要 JSON |
| | | stars | INTEGER | 可空 | 喂养后星级 |
| | | exp | INTEGER | 可空 | 喂养后经验 |
| | | total_exp | INTEGER | 可空 | 喂养后累计经验 |
| pet_release_operations | pet/migrations.py:55（pet.006 / game_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | NOT NULL | 请求摘要 JSON |
| | | refund | INTEGER | NOT NULL | 放生返还数量（灵石或物品，推断） |
| | | released_uids | TEXT | NOT NULL | 放生宠物 UID 列表 JSON |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |
| pet_skill_reroll_operations | pet/migrations.py:58（pet.006 / game_db） | operation_id | TEXT | PRIMARY KEY | 操作 ID |
| | | payload | TEXT | 可空 | 请求摘要 JSON |
| | | skill_id | TEXT | 可空 | 重抽后的技能 ID |
| | | created_at | TIMESTAMP | DEFAULT CURRENT_TIMESTAMP | 创建时间 |

- 注意：`pet_feed_operations` 没有 `created_at` 列。
- 依赖：上游 `user_xiuxian`（灵石/道具，推断）、`back`（宠物蛋/宠物道具，推断）；`player_data.player_pet`（`active_uid`、`egg_pity_count`、`travel`）、`player_data.player_pet_item`（`stars`、`exp`、`total_exp`、`skill_id`、`is_active`）；`domain_outbox`（游历领取后追加事件，`pet/repository.py:317`）；`operation_ledger`。

### 2.11 模拟器（features/simulator）

#### simulator_feature_migrations

- 用途：模拟器功能旧版迁移版本标记表，当前只写入 `legacy.simulator.001`，无其他业务表。
- 定义位置：`features/simulator/migrations.py:5`，`simulator.001`（game_db）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| version | TEXT | PRIMARY KEY | 迁移版本 |

### 2.12 虚神界（features/void_realm）

模块 docstring：「Startup migration for isolated gameplay tables in the game database」。全部表在 `xiuxian.db`，由 `Migration("feature.void_realm.001", ...)`（`migrations.py`）与 `Migration("feature.void_realm.002", ...)`（`interaction_migration.py`）创建；`VoidRealmRepository(game_db)` 使用。所有 `*_json` 列带 `CHECK(json_valid(...))`；时间列为 INTEGER（epoch 秒，推断）。

#### void_realm_runs

- 用途：每局虚神界运行的状态（`state_json` 中 `phase` 取值含 `route` / `node` / `battle` / `boss_regroup` / `reward` / `event` / `shop` / `accident` / `end_turn_pending` / `terminal` 等）。
- 定义位置：`features/void_realm/migrations.py:8`（feature.void_realm.001）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| run_id | TEXT | PRIMARY KEY | 运行 ID |
| owner | TEXT | NOT NULL | 玩家 QQ 号 |
| version | INTEGER | NOT NULL, CHECK(version>0) | 状态结构版本号 |
| state_json | TEXT | NOT NULL, CHECK(json_valid) | 整局状态 JSON |
| created_at | INTEGER | NOT NULL | 创建时间 |
| updated_at | INTEGER | NOT NULL | 更新时间 |

- 索引：主键；`void_realm_one_active_run`（UNIQUE，`ON void_realm_runs(owner) WHERE json_extract(state_json,'$.phase')<>'terminal'`，每人最多一局未结束）；`void_realm_owner_records ON void_realm_runs(owner, updated_at DESC)`。

#### void_realm_catalog

- 用途：玩家已遇词条图鉴。`kind` 取值含 `normal` / `elite` / `stage_boss` / `route_boss` / `book` / `reward` / `poison` / `petrify` / `control` / `mirage` 等（来自 `void_realm` 规则代码）。
- 定义位置：`features/void_realm/migrations.py:11`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| kind | TEXT | NOT NULL, PK | 词条类别 |
| definition | TEXT | NOT NULL, PK | 词条定义标识 |
| rank | INTEGER | NOT NULL, CHECK(rank BETWEEN 1 AND 5) 最高记录评级 | 词条评级 1~5 |
| first_run | TEXT | NOT NULL | 首次遇到的运行 ID（推断） |
| first_operation | TEXT | NOT NULL | 首次遇到时的操作 ID（推断） |
| highest_operation | TEXT | NOT NULL | 取得最高评级时的操作 ID（推断） |

- 索引：主键 `(owner, kind, definition)`。

#### void_realm_operations

- 用途：按 `(owner, operation)` 幂等的操作回执，`request_hash` 用于快速比对请求一致性。
- 定义位置：`features/void_realm/migrations.py:12`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | NOT NULL, PK | 玩家 QQ 号 |
| operation | TEXT | NOT NULL, PK | 操作 ID |
| request_hash | TEXT | NOT NULL | 请求 JSON 的哈希 |
| request_json | TEXT | NOT NULL, CHECK(json_valid) | 请求原文 JSON |
| result_json | TEXT | NOT NULL, CHECK(json_valid) | 结果 JSON |
| created_at | INTEGER | NOT NULL | 创建时间 |

- 索引：主键 `(owner, operation)`。
- 依赖：`void_realm_runs`、`void_realm_builds`；全局幂等另见 `operation_ledger`。

#### void_realm_profiles

- 用途：玩家在虚神界的展示称号。
- 定义位置：`features/void_realm/migrations.py:13`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| display_title | TEXT | NOT NULL DEFAULT '' | 展示称号，空串表示未设置 |

#### void_realm_builds

- 用途：玩家预设构筑。
- 定义位置：`features/void_realm/migrations.py:14`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| version | INTEGER | NOT NULL, CHECK(version>0) | 构筑结构版本号 |
| build_json | TEXT | NOT NULL, CHECK(json_valid) | 构筑 JSON |

#### void_realm_invites

- 用途：PVP 邀请。
- 定义位置：`features/void_realm/migrations.py:15`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| invite_id | TEXT | PRIMARY KEY | 邀请 ID |
| inviter | TEXT | NOT NULL | 邀请者 |
| target | TEXT | NOT NULL | 被邀请者 |
| version | INTEGER | NOT NULL, CHECK(version>0) | 状态结构版本号 |
| expires_at | INTEGER | NOT NULL | 过期时间 |
| state_json | TEXT | NOT NULL, CHECK(json_valid) | 邀请状态 JSON |

- 索引：主键；`void_realm_incoming_invites ON void_realm_invites(target, expires_at)`。

#### void_realm_matches

- 用途：PVP 对局状态。
- 定义位置：`features/void_realm/migrations.py:17`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| match_id | TEXT | PRIMARY KEY | 对局 ID |
| version | INTEGER | NOT NULL, CHECK(version>0) | 状态结构版本号 |
| state_json | TEXT | NOT NULL, CHECK(json_valid) | 对局状态 JSON |
| updated_at | INTEGER | NOT NULL | 更新时间 |

#### void_realm_pvp_active

- 用途：玩家当前进行中的 PVP 对局指针，每人最多指向一局。
- 定义位置：`features/void_realm/migrations.py:18`。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| match_id | TEXT | NOT NULL, REFERENCES void_realm_matches(match_id) | 进行中的对局 ID |

- 索引：主键；外键 `match_id -> void_realm_matches(match_id)`（是否启用外键约束取决于连接 PRAGMA，待确认）。

#### void_realm_previews

- 用途：待确认操作的临时预览上下文（module：「Add bounded pending confirmations without changing the original migration」）。
- 定义位置：`features/void_realm/interaction_migration.py:7`（feature.void_realm.002）。

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| owner | TEXT | PRIMARY KEY | 玩家 QQ 号 |
| scene | TEXT | NOT NULL | 预览场景标识 |
| context_json | TEXT | NOT NULL, CHECK(json_valid) | 预览上下文 JSON |
| expires_at | INTEGER | NOT NULL | 过期时间 |

- 索引：主键；`void_realm_preview_expiry ON void_realm_previews(expires_at)`。

## 3. 本领域依赖关系图

```mermaid
flowchart LR
  subgraph common[公共依赖 xiuxian.db]
    UL[user_xiuxian]
    BK[back 背包]
    LED[operation_ledger / operation_audit]
    OBX[domain_outbox]
  end

  subgraph backG[背包 back]
    B_OP[back_*_operations / alchemy / unbind / cultivation / skill_learning / lottery_talisman / stone_item_reward / three_cultivation_pill / breakthrough_rate / recovery / permanent_atk / blessed_flag / equipment / accessory_transaction]
    B_REP[backpack_repair_tasks]
    B_EGG[batch_pet_egg_use_operations]
  end

  subgraph petG[宠物 pet]
    P_G[pet_hatch / travel_claim / feed / release / skill_reroll _operations]
    P_P[pet_active_switch / travel_start / fusion_breakthrough / skill_replace _operations]
    PPET[player.pet: player_pet / player_pet_item]
  end

  subgraph mapG[地图 map]
    M_G[map_*_operations (game_db)]
    M_P[player.db: map_status / map_daily_limit / map_cooldown / map_mission / map_explore_status / map_interactive_actions / map_combat_settlement / map_combat_plan_operations / map_home_return_operations]
    DF_ST[player.db: dongfu_status]
  end

  subgraph dongfuG[洞府 dongfu]
    D_OP[dongfu_*_operations]
  end

  subgraph fusionG[饰品融合 fusion]
    F_OP[fusion_operations / fusion_batch_operations]
  end

  subgraph mixG[炼丹 mixelixir]
    X_OP[mixelixir_*_operations]
    X_RS[mixelixir_recipe_sets / mixelixir_refine_tasks]
    MEI[player.db: mix_elixir_info]
  end

  subgraph impartG[传承 impart]
    I_G[game_db: impart_prayer / impart_draw / love_sand _operations]
    I_I[impart.db: xiuxian_impart / impart_cards / impart_crystal_draw / card_compose / card_disassemble / legacy_crystal _operations]
    ST[player.db: statistics]
  end

  subgraph interG[互动与运势]
    IC[interactive_* (claims / operations / daily_fortunes)]
    DF[daily_fortune_claims]
  end

  subgraph illG[幻境 illusion]
    IL[illusion_user_state / choices / choice_stats / choice_operations / legacy_imports]
  end

  subgraph voidG[虚神界 void_realm]
    VR_R[void_realm_runs]
    VR_C[void_realm_catalog]
    VR_O[void_realm_operations]
    VR_M[void_realm_matches / pvp_active / invites]
    VR_P[void_realm_profiles / builds / previews]
  end

  subgraph mig[迁移标记表 各库 schema_migrations 的功能侧副本]
    FM[back / pet / map / fusion / mixelixir / illusion / interactive / simulator / dongfu / impart _feature_migrations]
  end

  B_OP --> BK
  B_OP --> UL
  B_REP --> BK
  B_EGG --> BK
  B_EGG --> PPET
  P_G --> BK
  P_G --> PPET
  P_P --> PPET
  P_G --> OBX
  M_G --> UL
  M_G --> M_P
  M_P --> UL
  M_G --> DF_ST
  D_OP --> DF_ST
  D_OP --> UL
  F_OP --> UL
  X_OP --> UL
  X_OP --> MEI
  X_RS --> MEI
  X_RS --> BK
  X_OP --> ST
  I_G --> BK
  I_G --> UL
  I_G --> I_I
  I_I --> ST
  I_I -.ATTACH impart_data.-> UL
  IC --> UL
  IL --> UL
  VR_R --> VR_O
  VR_R --> VR_C
  VR_M --> VR_R
  VR_P --> VR_O
  B_OP --> LED
  P_G --> LED
  P_P --> LED
  M_G --> LED
  D_OP --> LED
  F_OP --> LED
  X_OP --> LED
  I_G --> LED
  I_I --> LED
  IC --> LED
  IL --> LED
  VR_O --> LED
```

说明：虚线 `I_I -.ATTACH impart_data.-> UL` 表示战力计算等读取方通过 ATTACH 读取传承加成；各 `*_operations` 到 `operation_ledger` 的边表示领域回执之外的全局幂等/审计依赖。
