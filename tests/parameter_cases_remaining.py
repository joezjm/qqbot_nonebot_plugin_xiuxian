"""Focused semantic coverage for ordinary parameterized commands not in core groups."""

import json

from tests.parameter_cases_assets import balances, backpack


def assert_dungeon_purchase_integrity(database):
    from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork

    with DatabaseUnitOfWork(database, read_only=True) as uow:
        assert uow.query_one("PRAGMA integrity_check") == {"integrity_check": "ok"}


def seed_accessory_document(probe, item_ids, *, equipped_slots=()):
    from nonebot_plugin_xiuxian_2.infrastructure.config.item_catalog import Items

    catalog = Items()
    instances = []
    for index, item_id in enumerate(item_ids, start=1):
        item = catalog.get_data_by_item_id(item_id)
        assert item and item.get("type") == "饰品", (item_id, item)
        instances.append(
            {
                "uid": f"fixture-accessory-{index:02d}",
                "item_id": item_id,
                "name": item["name"],
                "part": item["part"],
                "set_type": item["set_type"],
                "quality": 1,
                "affixes": [],
                "locked_affixes": [],
                "wash_count": 0,
            }
        )
    equipped = {slot: None for slot in ("手镯", "戒指", "手环", "项链")}
    bag = instances[:]
    for slot, instance in zip(equipped_slots, instances):
        equipped[slot] = instance
        bag.remove(instance)
    probe.managers[1].save_doc(
        "900001",
        "player_accessory",
        {"equipped": equipped, "bag": bag},
        fields=["equipped", "bag"],
        dirty_check=False,
    )
    return instances


def accessory_projection(probe):
    return probe.rows(
        probe.context.paths.player_db,
        "SELECT equipped,bag FROM player_accessory WHERE user_id='900001'",
    )


async def check_accessory_equipment_writes(probe, *, equip):
    player = probe.context.paths.player_db
    command = "装备饰品" if equip else "卸下饰品"
    subject = "fixture-accessory-02" if equip else "手镯"
    request = f"{command} {subject}"
    success = "已装备：" if equip else "已卸下："
    unchanged_assets = balances(probe), backpack(probe)
    probe.seed(player, "CREATE TABLE isolated_accessory_effect (effect TEXT)")
    faults = (
        ("BEFORE", "SELECT RAISE(IGNORE)", "player_document_write_rejected"),
        ("AFTER", "UPDATE player_accessory SET bag='[]' WHERE user_id=NEW.user_id",
         "player_document_projection_mismatch"),
        ("BEFORE", "SELECT RAISE(ABORT,'isolated accessory write abort')", None),
    )
    for index, (timing, fault, reason) in enumerate(faults, start=970300):
        instances = seed_accessory_document(
            probe, [19101, 19001, 19002], equipped_slots=("手镯",),
        )
        before = accessory_projection(probe)
        probe.seed(
            player,
            f"CREATE TRIGGER reject_accessory_write {timing} UPDATE OF equipped ON player_accessory "
            f"BEGIN INSERT INTO isolated_accessory_effect VALUES('trigger'); {fault}; END",
        )
        text = await probe.command(command, request, number=index, allow_exception=reason is None)
        assert accessory_projection(probe) == before, text
        assert not probe.rows(player, "SELECT effect FROM isolated_accessory_effect"), text
        assert success not in text, text
        if reason is None:
            errors = "\n".join(probe.calls[-1]["errors"])
            assert "IntegrityError: isolated accessory write abort" in errors, errors
        else:
            assert reason in text and subject in text, text

        probe.seed(player, "DROP TRIGGER reject_accessory_write")
        recovered = await probe.command(command, request, number=index)
        assert success in recovered, recovered
        equipped_value, bag_value = accessory_projection(probe)[0]
        expected_equipped = {"手镯": instances[1] if equip else None, "戒指": None, "手环": None, "项链": None}
        expected_bag = [instances[2], instances[0]] if equip else [instances[1], instances[2], instances[0]]
        assert json.loads(equipped_value) == expected_equipped
        assert json.loads(bag_value) == expected_bag
        after = accessory_projection(probe)
        replay = await probe.command(command, request, number=index)
        assert ("未找到该饰品UID" if equip else "手镯未装备饰品") in replay, replay
        assert accessory_projection(probe) == after

    assert (balances(probe), backpack(probe)) == unchanged_assets
    assert_dungeon_purchase_integrity(player)
    probe.evidence.update(ignore=True, rewrite=True, abort=True, recovered=True, replay_unchanged=True)


async def check_accessory_affix_writes(probe, *, unlock):
    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    command, action = ("饰品解锁", "unlock") if unlock else ("饰品锁定", "lock")
    index_token = "1" if unlock else "2"
    request = f"{command} fixture-accessory-01 {index_token}"
    success = "已解锁：" if unlock else "已锁定："
    phrases = {
        "accessory_affix_state_write_rejected": "饰品词条状态保存失败",
        "accessory_affix_state_projection_mismatch": "饰品词条状态与请求不一致",
        "accessory_affix_receipt_write_rejected": "饰品词条操作回执保存失败",
        "accessory_affix_receipt_projection_mismatch": "饰品词条操作回执不一致",
    }
    faults = (
        (player, "BEFORE UPDATE OF equipped ON player_accessory",
         "SELECT RAISE(IGNORE)", "accessory_affix_state_write_rejected"),
        (player, "AFTER UPDATE OF equipped ON player_accessory",
         "UPDATE player_accessory SET bag='[]' WHERE user_id=NEW.user_id",
         "accessory_affix_state_projection_mismatch"),
        (game, "BEFORE INSERT ON accessory_transaction_operations",
         "SELECT RAISE(IGNORE)", "accessory_affix_receipt_write_rejected"),
        (game, "AFTER INSERT ON accessory_transaction_operations",
         "UPDATE accessory_transaction_operations SET result_json='{}' WHERE operation_id=NEW.operation_id",
         "accessory_affix_receipt_projection_mismatch"),
        (game, "BEFORE INSERT ON accessory_transaction_operations",
         "SELECT RAISE(ABORT,'isolated accessory affix abort')", None),
    )
    unchanged_assets = balances(probe), backpack(probe)
    for database in (game, player):
        probe.seed(database, "CREATE TABLE isolated_affix_effect (effect INTEGER)")
    receipt_sql = (
        "SELECT operation_id,action,payload,result_json "
        "FROM accessory_transaction_operations ORDER BY operation_id"
    )
    for number, (database, event, fault, reason) in enumerate(faults, start=970400):
        instances = seed_accessory_document(probe, [19001])
        accessory = instances[0]
        accessory["affixes"] = [
            {"type": "攻击", "value": 0.1},
            {"type": "速度", "value": 20},
        ]
        if unlock:
            accessory["locked_affixes"] = [0]
        bag = json.loads(accessory_projection(probe)[0][1])
        bag[0] = accessory
        probe.seed(player, "UPDATE player_accessory SET bag=? WHERE user_id='900001'",
                   (json.dumps(bag, ensure_ascii=False),))
        before = accessory_projection(probe)
        prior_receipts = probe.rows(game, receipt_sql)
        probe.seed(
            database,
            f"CREATE TRIGGER reject_affix {event} "
            f"BEGIN INSERT INTO isolated_affix_effect VALUES(1); {fault}; END",
        )
        text = await probe.command(command, request, number=number, allow_exception=reason is None)
        failed_state = accessory_projection(probe)
        failed_receipts = probe.rows(game, receipt_sql)
        probe.evidence["last_failure"] = {
            "fault": fault,
            "state_unchanged": failed_state == before,
            "receipt_delta": len(failed_receipts) - len(prior_receipts),
        }
        if reason is None:
            errors = "\n".join(probe.calls[-1]["errors"])
            assert "IntegrityError: isolated accessory affix abort" in errors, errors
        else:
            assert phrases[reason] in text and "fixture-accessory-01" in text, text
        assert success not in text and failed_state == before, (text, before, failed_state)
        assert failed_receipts == prior_receipts and not probe.rows(database, "SELECT effect FROM isolated_affix_effect")
        probe.seed(database, "DROP TRIGGER reject_affix")
        recovered = await probe.command(command, request, number=number)
        assert success in recovered, recovered
        stored = json.loads(accessory_projection(probe)[0][1])[0]
        assert stored.get("locked_affixes", []) == ([1] if not unlock else []), stored
        receipt = probe.rows(game, receipt_sql)
        [(operation_id, saved_action, payload, result)] = [row for row in receipt if row not in prior_receipts]
        assert operation_id == f"accessory:{number}:{action}:900001:fixture-accessory-01"
        assert saved_action == action and json.loads(payload)["locked_indexes"] == stored.get("locked_affixes", [])
        assert json.loads(result)["accessory"] == stored
        after = accessory_projection(probe)
        replay = await probe.command(command, request, number=number)
        assert success in replay and accessory_projection(probe) == after
        assert probe.rows(game, receipt_sql) == receipt
    assert (balances(probe), backpack(probe)) == unchanged_assets
    assert_dungeon_purchase_integrity(game)
    assert_dungeon_purchase_integrity(player)
    probe.evidence.update(state_ignore=True, state_rewrite=True, receipt_ignore=True, receipt_rewrite=True,
                          abort=True, recovered=True, replay_unchanged=True)


async def check_accessory_wash_writes(probe):
    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    command = "饰品洗练"
    uid = "fixture-accessory-01"
    request = f"{command} {uid}"
    phrases = {
        "accessory_wash_stone_write_rejected": "洗练石扣除未能保存",
        "accessory_wash_stone_projection_mismatch": "洗练石数量与扣除请求不一致",
        "accessory_wash_state_write_rejected": "饰品洗练状态保存失败",
        "accessory_wash_state_projection_mismatch": "饰品洗练状态与请求不一致",
        "accessory_wash_receipt_write_rejected": "饰品洗练操作回执保存失败",
        "accessory_wash_receipt_projection_mismatch": "饰品洗练操作回执不一致",
    }
    faults = (
        (game, "BEFORE UPDATE OF goods_num ON back", "SELECT RAISE(IGNORE)",
         "accessory_wash_stone_write_rejected"),
        (game, "AFTER UPDATE OF goods_num ON back",
         "UPDATE back SET goods_num=0 WHERE user_id=NEW.user_id AND goods_id=NEW.goods_id",
         "accessory_wash_stone_projection_mismatch"),
        (player, "BEFORE UPDATE OF equipped ON player_accessory", "SELECT RAISE(IGNORE)",
         "accessory_wash_state_write_rejected"),
        (player, "AFTER UPDATE OF equipped ON player_accessory",
         "UPDATE player_accessory SET bag='[]' WHERE user_id=NEW.user_id",
         "accessory_wash_state_projection_mismatch"),
        (game, "BEFORE INSERT ON accessory_transaction_operations", "SELECT RAISE(IGNORE)",
         "accessory_wash_receipt_write_rejected"),
        (game, "AFTER INSERT ON accessory_transaction_operations",
         "UPDATE accessory_transaction_operations SET result_json='{}' WHERE operation_id=NEW.operation_id",
         "accessory_wash_receipt_projection_mismatch"),
        (game, "BEFORE INSERT ON accessory_transaction_operations",
         "SELECT RAISE(ABORT,'isolated accessory wash abort')", None),
    )
    probe.grant_item(20023, 20)
    probe.seed(game, "CREATE TABLE isolated_wash_effect (effect INTEGER)")
    probe.seed(player, "CREATE TABLE isolated_wash_effect (effect INTEGER)")
    before_assets = balances(probe), backpack(probe)
    receipt_sql = "SELECT operation_id,action,payload,result_json FROM accessory_transaction_operations ORDER BY operation_id"
    baseline_stones = probe.rows(
        game,
        "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=20023",
    )[0]

    for number, (database, event, fault, reason) in enumerate(faults, start=970500):
        accessory = seed_accessory_document(probe, [19001])[0]
        accessory["affixes"] = [
            {"type": "攻击", "value": 0.1},
            {"type": "速度", "value": 20},
        ]
        bag = [accessory]
        probe.seed(player, "UPDATE player_accessory SET bag=? WHERE user_id='900001'",
                   (json.dumps(bag, ensure_ascii=False),))
        before_state = accessory_projection(probe)
        stone_sql = "SELECT goods_num,bind_num FROM back WHERE user_id='900001' AND goods_id=20023"
        before_stones = probe.rows(game, stone_sql)
        before_receipts = probe.rows(game, receipt_sql)
        probe.seed(database, f"CREATE TRIGGER reject_wash {event} "
                   f"BEGIN INSERT INTO isolated_wash_effect VALUES(1); {fault}; END")
        text = await probe.command(command, request, number=number, allow_exception=reason is None)
        if reason is None:
            errors = "\n".join(probe.calls[-1]["errors"])
            assert "IntegrityError: isolated accessory wash abort" in errors, errors
        else:
            assert phrases[reason] in text and uid in text, text
        assert "洗练完成：" not in text, text
        assert accessory_projection(probe) == before_state
        assert probe.rows(game, stone_sql) == before_stones
        assert probe.rows(game, receipt_sql) == before_receipts
        assert not probe.rows(database, "SELECT effect FROM isolated_wash_effect")

        probe.seed(database, "DROP TRIGGER reject_affix")
        recovered = await probe.command(command, request, number=number)
        assert "洗练完成：" in recovered, recovered
        after_state = accessory_projection(probe)
        after_stones = probe.rows(game, stone_sql)
        after_receipts = probe.rows(game, receipt_sql)
        assert int(after_stones[0][0]) == int(before_stones[0][0]) - 1
        updated = json.loads(after_state[0][1])[0]
        assert updated["wash_count"] == 1 and len(updated["affixes"]) == 2
        receipt = next(row for row in after_receipts if row not in before_receipts)
        assert receipt[0] == f"accessory:{number}:wash:900001:{uid}"
        assert json.loads(receipt[2])["expected_stones"] == int(before_stones[0][0])
        assert json.loads(receipt[3])["accessory"] == updated
        replay = await probe.command(command, request, number=number)
        assert "洗练完成：" in replay
        assert accessory_projection(probe) == after_state
        assert probe.rows(game, stone_sql) == after_stones
        assert probe.rows(game, receipt_sql) == after_receipts
        probe.seed(
            game,
            "UPDATE back SET goods_num=?,bind_num=? WHERE user_id='900001' AND goods_id=20023",
            baseline_stones,
        )
    assert (balances(probe), backpack(probe)) == before_assets, (
        before_assets,
        (balances(probe), backpack(probe)),
    )
    assert_dungeon_purchase_integrity(game)
    assert_dungeon_purchase_integrity(player)
    probe.evidence.update(stone_write=True, stone_projection=True, state_write=True,
                          state_projection=True, receipt_write=True, receipt_projection=True,
                          abort=True, recovery=True, replay_unchanged=True)


async def check_accessory_decompose_writes(probe, *, batch=False):
    from nonebot_plugin_xiuxian_2.features.back.presentation.accessory import ACCESSORY_DECOMPOSE_GAIN

    player, game = probe.context.paths.player_db, probe.context.paths.game_db
    stone_sql = (
        "SELECT goods_name,goods_type,goods_num,bind_num FROM back "
        "WHERE user_id='900001' AND goods_id=20023"
    )
    receipt_sql = (
        "SELECT operation_id,action,payload,result_json "
        "FROM accessory_transaction_operations ORDER BY operation_id"
    )
    phrases = {
        "accessory_decompose_stone_write_rejected": "分解所得洗练石未能保存",
        "accessory_decompose_stone_projection_mismatch": "分解所得洗练石与应得数量不一致",
        "accessory_decompose_state_write_rejected": "饰品分解状态保存失败",
        "accessory_decompose_state_projection_mismatch": "饰品分解状态与请求不一致",
        "accessory_decompose_receipt_write_rejected": "饰品分解操作回执保存失败",
        "accessory_decompose_receipt_projection_mismatch": "饰品分解操作回执不一致",
    }
    faults = (
        (game, False, "BEFORE INSERT ON back", "SELECT RAISE(IGNORE)",
         "accessory_decompose_stone_write_rejected"),
        (game, False, "AFTER INSERT ON back",
         "UPDATE back SET bind_num=0 WHERE user_id=NEW.user_id AND goods_id=NEW.goods_id",
         "accessory_decompose_stone_projection_mismatch"),
        (game, True, "BEFORE UPDATE OF goods_num ON back", "SELECT RAISE(IGNORE)",
         "accessory_decompose_stone_write_rejected"),
        (game, True, "AFTER UPDATE OF goods_num ON back",
         "UPDATE back SET goods_num=0 WHERE user_id=NEW.user_id AND goods_id=NEW.goods_id",
         "accessory_decompose_stone_projection_mismatch"),
        (player, True, "BEFORE UPDATE OF equipped ON player_accessory", "SELECT RAISE(IGNORE)",
         "accessory_decompose_state_write_rejected"),
        (player, True, "AFTER UPDATE OF equipped ON player_accessory",
         "UPDATE player_accessory SET bag='[]' WHERE user_id=NEW.user_id",
         "accessory_decompose_state_projection_mismatch"),
        (game, True, "BEFORE INSERT ON accessory_transaction_operations", "SELECT RAISE(IGNORE)",
         "accessory_decompose_receipt_write_rejected"),
        (game, True, "AFTER INSERT ON accessory_transaction_operations",
         "UPDATE accessory_transaction_operations SET result_json='{}' WHERE operation_id=NEW.operation_id",
         "accessory_decompose_receipt_projection_mismatch"),
        (game, True, "AFTER INSERT ON accessory_transaction_operations",
         "UPDATE back SET bind_num=0 WHERE user_id='900001' AND goods_id=20023",
         "accessory_decompose_stone_projection_mismatch"),
        (player, True, "AFTER UPDATE OF equipped ON player_accessory",
         "UPDATE player_accessory SET equipped='{}' WHERE user_id=NEW.user_id",
         "accessory_decompose_state_projection_mismatch"),
        (game, True, "BEFORE INSERT ON accessory_transaction_operations",
         "SELECT RAISE(ABORT,'isolated accessory decompose abort')", None),
    )
    for database in (game, player):
        probe.seed(database, "CREATE TABLE isolated_decompose_effect (effect INTEGER)")
    initial_balances = balances(probe)
    initial_backpack = [row for row in backpack(probe) if int(row[1]) != 20023]
    for number, (database, existing, event, fault, reason) in enumerate(faults, start=970600):
        if batch and reason:
            reason = reason.replace("accessory_decompose", "accessory_batch_decompose")
        instances = seed_accessory_document(
            probe, [19001, 19002, 19003, *([19101] if batch else [])], equipped_slots=("手镯",),
        )
        target = instances[1]
        target_uid = ",".join(item["uid"] for item in instances[1:3]) if batch else target["uid"]
        command = "快速分解饰品" if batch else "饰品分解"
        command_text = "快速分解饰品 烈阳 1" if batch else f"饰品分解 {target_uid}"
        probe.seed(game, "DELETE FROM back WHERE user_id='900001' AND goods_id=20023")
        if existing:
            probe.seed(game, "INSERT INTO back(user_id,goods_id,goods_name,goods_type,goods_num,bind_num) "
                       "VALUES('900001',20023,'洗练石','特殊道具',5,2)")
        before_state = accessory_projection(probe)
        before_stones = probe.rows(game, stone_sql)
        before_receipts = probe.rows(game, receipt_sql)
        probe.seed(database, f"CREATE TRIGGER reject_decompose {event} "
                   f"BEGIN INSERT INTO isolated_decompose_effect VALUES(1); {fault}; END")
        probe.clear_cooldowns()
        text = await probe.command(command, command_text, number=number, allow_exception=reason is None)
        failed_state = accessory_projection(probe)
        failed_stones = probe.rows(game, stone_sql)
        failed_receipts = probe.rows(game, receipt_sql)
        probe.evidence["last_failure"] = {
            "event": event, "reason": reason, "reply": text,
            "state_unchanged": failed_state == before_state,
            "stones_before": before_stones, "stones_after": failed_stones,
            "receipt_delta": len(failed_receipts) - len(before_receipts),
        }
        if reason is None:
            errors = "\n".join(probe.calls[-1]["errors"])
            assert "IntegrityError: isolated accessory decompose abort" in errors, errors
        else:
            phrase = phrases[reason.replace("accessory_batch_decompose", "accessory_decompose")]
            if batch:
                phrase = phrase.replace("饰品分解", "饰品快速分解")
            assert phrase in text and target_uid in text, text
        success_marker = "快速分解完成：" if batch else "已分解："
        assert success_marker not in text, text
        assert failed_state == before_state and failed_stones == before_stones
        assert failed_receipts == before_receipts
        assert not probe.rows(database, "SELECT effect FROM isolated_decompose_effect")

        probe.seed(database, "DROP TRIGGER reject_affix")
        probe.clear_cooldowns()
        recovered = await probe.command(command, command_text, number=number)
        assert success_marker in recovered, recovered
        after_state = accessory_projection(probe)
        after_stones = probe.rows(game, stone_sql)
        after_receipts = probe.rows(game, receipt_sql)
        gain = ACCESSORY_DECOMPOSE_GAIN[target["quality"]] * (2 if batch else 1)
        assert json.loads(after_state[0][0]) == json.loads(before_state[0][0])
        assert json.loads(after_state[0][1]) == [instances[3] if batch else instances[2]]
        assert after_stones == [("洗练石", "特殊道具", (5 if existing else 0) + gain,
                                 (2 if existing else 0) + gain)]
        [receipt] = [row for row in after_receipts if row not in before_receipts]
        if batch:
            assert receipt[0] == f"accessory:{number}:batch-decompose:900001:烈阳:1"
            assert json.loads(receipt[2])["selected_uids"] == target_uid.split(",")
            assert json.loads(receipt[3])["affected"] == 2
        else:
            assert receipt[0] == f"accessory:{number}:decompose:900001:{target_uid}"
            assert json.loads(receipt[2])["expected_accessory"] == target
            assert json.loads(receipt[3])["accessory"] == target
        probe.clear_cooldowns()
        replay = await probe.command(command, command_text, number=number)
        assert success_marker in replay, replay
        assert accessory_projection(probe) == after_state
        assert probe.rows(game, stone_sql) == after_stones
        assert probe.rows(game, receipt_sql) == after_receipts
    assert balances(probe) == initial_balances
    assert [row for row in backpack(probe) if int(row[1]) != 20023] == initial_backpack
    assert_dungeon_purchase_integrity(game)
    assert_dungeon_purchase_integrity(player)
    probe.evidence.update(stone_insert=True, stone_update=True, state_write=True, receipt_write=True,
                          projection_rewrites=True, abort=True, recovered=True, replay_unchanged=True)

