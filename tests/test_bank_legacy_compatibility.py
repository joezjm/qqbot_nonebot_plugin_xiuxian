from pathlib import Path
from tests import mysql_client
import tempfile
import nonebot
ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "nonebot_plugin_xiuxian_2"
def test_bank_upgrade_and_interest_implementations_are_compatibility_only() -> None:
    transaction = (
        (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/bank/transaction_service.py'
    ).read_text(encoding="utf-8")
    compatibility = (
        PACKAGE / "compatibility" / "legacy_bank_upgrade_interest.py"
    ).read_text(encoding="utf-8")
    assert "class BankUpgradeService" not in transaction
    assert "class BankInterestService" not in transaction
    assert "class BankUpgradeService" in compatibility
    assert "class BankInterestService" in compatibility
def test_bank_legacy_facades_import_explicit_compatibility_module() -> None:
    for name in ("upgrade_service.py", "interest_service.py"):
        source = (
            (Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/bank' / name
        ).read_text(encoding="utf-8")
        assert "legacy_bank_upgrade_interest" in source
        assert "from .transaction_service" not in source
def test_transaction_import_identity_is_preserved() -> None:
    try:
        nonebot.get_driver()
    except ValueError:
        nonebot.init()
    from nonebot_plugin_xiuxian_2.compatibility.legacy_bank_upgrade_interest import (
        BankInterestService as CompatibilityInterestService,
        BankUpgradeService as CompatibilityUpgradeService,
    )
    from nonebot_plugin_xiuxian_2.features.bank.transaction_service import (
        BankInterestService,
        BankUpgradeService,
    )
    assert BankUpgradeService is CompatibilityUpgradeService
    assert BankInterestService is CompatibilityInterestService
def test_bank_handlers_use_read_only_legacy_receipt_boundary() -> None:
    source = ((Path(__file__).resolve().parents[1]) / 'nonebot_plugin_xiuxian_2/features/bank/presentation/bank_commands.py').read_text(encoding="utf-8")
    owner = (PACKAGE / "features/bank/command_application.py").read_text(encoding="utf-8")
    receipts = (PACKAGE / "features/bank/command_receipt_repository.py").read_text(encoding="utf-8")
    assert "bank_command_application.execute(" in source
    assert "LegacyBankOperationReceiptRepository" not in source
    assert "BankCommandReceiptRepository" in owner
    assert "bank_account_operations" in receipts
    assert "mode=ro" in receipts or "read_only=True" in receipts
    assert "CREATE TABLE" not in receipts
    for action in ("deposit", "withdrawal", "upgrade", "interest"):
        assert f"_bank_{action}_service().get_result" not in source