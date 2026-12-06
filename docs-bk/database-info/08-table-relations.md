# 08 数据库表关系与数据流转图

> 依据源码与 `README.md`、`00-framework.md` 整理。只画主表和关键流转，省略各功能的 `*_operations` 回执表细节。

## 1. 各库主表关系

```mermaid
erDiagram
    user_xiuxian ||--o{ back : "玩家拥有物品"
    user_xiuxian ||--o| buffinfo : "玩家 Buff"
    user_xiuxian ||--o| user_cd : "玩家冷却"
    sects ||--o{ user_xiuxian : "宗门成员"
    user_xiuxian ||--o| bank_accounts : "钱庄账户"
    user_xiuxian ||--o{ economy_log : "资产流水"
    user_xiuxian ||--o{ statistics : "player_data 统计宽表"
    user_xiuxian ||--o{ training : "修炼进度"
    user_xiuxian ||--o{ arena : "竞技场"
    user_xiuxian ||--o{ tower : "爬塔"
    user_xiuxian ||--o{ teams : "秘境队伍"
    user_xiuxian ||--o{ world_event_state : "世界事件状态"
    user_xiuxian ||--o{ xiuxian_impart : "传承"
    xiuxian_impart ||--o{ impart_cards : "传承卡"
    user_xiuxian ||--o{ guishi_info : "鬼市账户"
    user_xiuxian ||--o{ sign_in_daily : "每日签到"
    sign_in_daily ||--o| sign_in_operations : "回执"

    user_xiuxian {
        bigint id PK
        varchar user_id UK
        bigint stone "灵石"
        bigint exp "修为"
        text level "境界"
        bigint sect_id FK
    }
    back {
        varchar user_id FK
        bigint goods_id
        bigint goods_num
    }
    sects {
        bigint sect_id PK
        text sect_name
        bigint sect_owner
    }
    bank_accounts {
        varchar user_id PK
        bigint saved_stone
    }
    economy_log {
        bigint id PK
        varchar user_id FK
        bigint stone_delta
        varchar action
    }
    statistics {
        varchar user_id PK
    }
    sign_in_daily {
        varchar user_id PK
        varchar business_date PK
        bigint stone
        varchar operation_id
    }
```

说明：

- 所有玩家维度的表都以 `user_xiuxian.user_id` 为事实外键，源码没有声明真正的外键约束。
- `statistics`、`training`、`arena`、`tower`、`teams`、`world_event_state`、`xiuxian_impart`、`impart_cards`、`guishi_info` 实际在 `player_data`、`impart_data`、`trade_data` 库，图中省略库名前缀。

## 2. 一次写操作的流转（以签到为例）

```mermaid
flowchart TD
    A[玩家发送 签到] --> B[入口生成 operation_id<br/>sign:消息ID:玩家ID]
    B --> C{operation_ledger<br/>已有该 operation_id?}
    C -- 有且参数一致 --> D[返回上次结果<br/>不再发奖]
    C -- 有但参数不同 --> E[拒绝：操作冲突]
    C -- 没有 --> F[开启事务<br/>写入 started]

    F --> G[UPDATE user_xiuxian<br/>stone 增加、is_sign 置 1]
    G --> H[INSERT sign_in_daily<br/>玩家+业务日期 唯一]
    H --> I[INSERT sign_in_operations<br/>保存本次结果]
    I --> J[INSERT economy_log<br/>资产流水]
    J --> K[INSERT operation_audit<br/>before/after/consumed/granted]
    K --> L[ledger 更新为 applied]
    L --> M[提交事务]

    M --> N{需要发消息或跨库?}
    N -- 是 --> O[INSERT domain_outbox<br/>事件 ID = operation_id:action]
    N -- 否 --> P[回复玩家]

    O --> Q[后台任务取出 pending 事件]
    Q --> R[发 QQ 消息 / 更新其他库]
    R --> S[outbox 标记 sent]
    R -. 失败 .-> T[attempts+1<br/>下次重试或 dead]
    S --> P

    G -. 任一步失败 .-> U[整个事务回滚<br/>另开事务记录 failed + 审计]
    H -. 同日已有记录 .-> U
```

要点：

- 业务变更、回执、流水、审计在**同一个事务**里提交，要么全成功，要么全回滚。
- `sign_in_daily` 的 `(玩家, 业务日期)` 唯一约束防止换一个 `operation_id` 重复领奖。
- 对外发消息不放在事务里，而是写 `domain_outbox`，由后台投递，失败可重试。

## 3. 跨库与异步流转

```mermaid
flowchart LR
    subgraph game[game_data]
        OL[operation_ledger]
        OA[operation_audit]
        OB[domain_outbox]
        EL[economy_log]
        UO[各功能 *_operations]
    end
    subgraph player[player_data]
        ST[statistics]
        DOB[dufang_player_outbox]
        DR[dufang_player_operation_receipts]
        UD[unseal_data]
    end
    subgraph msg[message_data]
        MS[messages]
    end
    subgraph outside[外部]
        QQ[QQ 群消息]

    UO -->|同事务| OL
    OL -->|每次结算追加| OA
    UO -->|资产变化| EL
    OL -->|需对外投递| OB
    OB -->|outbox 投递| MS
    OB -->|outbox 投递| QQ
    EL -. 需要昵称时查询 .-> MS

    OL -->|game 库事务写入| DOB
    DOB -->|读出 pending 事件| DR
    DR -->|同一事务内更新累计| UD
    UD -->|提交后再确认| DOB

    UO -->|ATTACH 同事务读写| ST
```

要点：

- 跨库有两种方式。**同连接挂载**用于必须在同一事务内完成的读写，例如饰品包、宗门等；**outbox 加对账**用于可以异步的场景，失败时记录 `needs_reconcile`，事后处理。
- 赌坊的例子：消费端先在 `player_data` 事务里写回执并更新统计，提交后才回到 `game_data` 把事件标记为已发送。中途崩溃时，重投的事件会被消费回执挡住，不会重复累计。

## 4. 定时批处理的流转

```mermaid
flowchart TD
    A[定时触发] --> B[生成批次 operation_id<br/>任务名:auto-start:周期]
    B --> C[INSERT 批次表<br/>状态 running、冻结目标名单]
    C --> D[INSERT 目标明细表<br/>每个目标一行 pending]
    D --> E{逐个目标处理}
    E --> F[子操作 ID = 批次ID:目标ID<br/>按子操作 ID 各自防重]
    F --> G[UPDATE 目标为 done<br/>记录结果]
    F -. 失败 .-> H[目标记为 failed<br/>记录原因]
    G --> E
    H --> E
    E -->|全部处理完| I[批次标记完成<br/>汇总数量]
    E -. 中途崩溃 .-> J[重启后找到 running 批次<br/>从 pending 目标继续]
```

## 5. 奖励领取的流转（可恢复的多步操作）

```mermaid
flowchart TD
    A[玩家请求领奖] --> B[operation_id]
    B --> C[INSERT 领取操作<br/>状态 started]
    C --> D[INSERT 领取预留<br/>唯一键 = 活动+玩家+范围+奖励<br/>owner = operation_id]
    D --> E{预留已被其他操作占用?}
    E -- 是 --> F[拒绝：领取进行中<br/>只释放自己的预留]
    E -- 否 --> G[game 库事务：发放资产<br/>状态置 granted]
    G --> H[更新活动进度和领取日志]
    H --> I[状态置 applied]
    G -. 发奖后崩溃 .-> J[重试时看到 granted<br/>不再发奖，只补做后续步骤]
    I --> K[删除预留]
```

这类流程不能简化为“一行终态回执”：`granted` 状态是为了保证资产已发但后续步骤没做完时，重试不会再次发奖。
