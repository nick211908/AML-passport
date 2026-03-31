"""
Unit tests for RuleEngine and AML rules.
"""
import pytest
import yaml
from pathlib import Path
from schemas.flag_schemas import RuleFlag
from schemas.score_schemas import ScoreRequest
from models.rule_engine import RuleEngine
from models.velocity_counter import VelocityCounter
from models.feature_extractor import FeatureExtractor


@pytest.fixture
def sample_rules_file(tmp_path):
    """Create a temporary rules file for testing."""
    rules_content = """
rules:
  - rule_id: test_critical
    description: "Critical test rule"
    severity: CRITICAL
    condition: "features['critical_flag'] == True"

  - rule_id: test_warn
    description: "Warning test rule"
    severity: WARN
    condition: "features['warn_flag'] == True"

  - rule_id: test_info
    description: "Info test rule"
    severity: INFO
    condition: "features['info_flag'] == True"

  - rule_id: test_amount
    description: "Amount test rule"
    severity: WARN
    condition: "features['amount'] > 100"
"""
    rules_file = tmp_path / "test_rules.yaml"
    rules_file.write_text(rules_content)
    return str(rules_file)


@pytest.fixture
def rule_engine(sample_rules_file):
    """Create a RuleEngine instance for testing."""
    return RuleEngine(sample_rules_file)


@pytest.fixture
def velocity_counter():
    """Create a VelocityCounter instance."""
    return VelocityCounter()


@pytest.fixture
def feature_extractor(velocity_counter):
    """Create a FeatureExtractor instance."""
    return FeatureExtractor(velocity_counter)


def test_round_amount_rule(velocity_counter, feature_extractor):
    """Test round_amount rule: WARN if amount mod 1000 == 0 and amount >= 1000"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Test with round amount >= 1000
    request = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=5000.0,
        currency="USD",
        destination="US"
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    round_amount_flags = [f for f in flags if f.rule_id == "round_amount"]
    assert len(round_amount_flags) == 1
    assert round_amount_flags[0].severity == "WARN"
    assert "round" in round_amount_flags[0].description.lower()

    # Test with non-round amount
    request2 = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=5500.0,
        currency="USD",
        destination="US"
    )
    features2 = feature_extractor.extract(request2)
    flags2 = engine.evaluate(features2)

    round_amount_flags2 = [f for f in flags2 if f.rule_id == "round_amount"]
    assert len(round_amount_flags2) == 0


def test_geo_risk_rule(velocity_counter, feature_extractor):
    """Test geo_risk rule: CRITICAL if destination in [IR, KP, SY, MM, BY]"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Test with high-risk country (Iran)
    request = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=1000.0,
        currency="USD",
        destination="IR"
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    geo_risk_flags = [f for f in flags if f.rule_id == "geo_risk"]
    assert len(geo_risk_flags) == 1
    assert geo_risk_flags[0].severity == "CRITICAL"
    assert "high-risk" in geo_risk_flags[0].description.lower()

    # Test with safe country
    request2 = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=1000.0,
        currency="USD",
        destination="US"
    )
    features2 = feature_extractor.extract(request2)
    flags2 = engine.evaluate(features2)

    geo_risk_flags2 = [f for f in flags2 if f.rule_id == "geo_risk"]
    assert len(geo_risk_flags2) == 0


def test_velocity_rule(velocity_counter, feature_extractor):
    """Test velocity rule: WARN if sender makes > 5 transactions in 1 hour"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    sender_id = "high_volume_sender"

    # First 5 transactions should not trigger
    for i in range(5):
        request = ScoreRequest(
            sender_id=sender_id,
            receiver_id="receiver456",
            amount=100.0,
            currency="USD",
            destination="US"
        )
        features = feature_extractor.extract(request)
        flags = engine.evaluate(features)

        velocity_flags = [f for f in flags if f.rule_id == "velocity"]
        assert len(velocity_flags) == 0, f"Transaction {i+1} should not trigger velocity rule"

    # 6th transaction should trigger
    request = ScoreRequest(
        sender_id=sender_id,
        receiver_id="receiver456",
        amount=100.0,
        currency="USD",
        destination="US"
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    velocity_flags = [f for f in flags if f.rule_id == "velocity"]
    assert len(velocity_flags) == 1
    assert velocity_flags[0].severity == "WARN"
    assert "transaction" in velocity_flags[0].description.lower()


def test_new_account_rule(velocity_counter, feature_extractor):
    """Test new_account rule: WARN if sender_id starts with 'NEW_'"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Test with new account
    request = ScoreRequest(
        sender_id="NEW_user123",
        receiver_id="receiver456",
        amount=1000.0,
        currency="USD",
        destination="US"
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    new_account_flags = [f for f in flags if f.rule_id == "new_account"]
    assert len(new_account_flags) == 1
    assert new_account_flags[0].severity == "WARN"
    assert "new account" in new_account_flags[0].description.lower()

    # Test with regular account
    request2 = ScoreRequest(
        sender_id="regular_user123",
        receiver_id="receiver456",
        amount=1000.0,
        currency="USD",
        destination="US"
    )
    features2 = feature_extractor.extract(request2)
    flags2 = engine.evaluate(features2)

    new_account_flags2 = [f for f in flags2 if f.rule_id == "new_account"]
    assert len(new_account_flags2) == 0


def test_high_amount_rule(velocity_counter, feature_extractor):
    """Test high_amount rule: CRITICAL if amount > 50000"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Test with high amount
    request = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=75000.0,
        currency="USD",
        destination="US"
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    high_amount_flags = [f for f in flags if f.rule_id == "high_amount"]
    assert len(high_amount_flags) == 1
    assert high_amount_flags[0].severity == "CRITICAL"
    assert "amount" in high_amount_flags[0].description.lower()

    # Test with safe amount
    request2 = ScoreRequest(
        sender_id="sender123",
        receiver_id="receiver456",
        amount=10000.0,
        currency="USD",
        destination="US"
    )
    features2 = feature_extractor.extract(request2)
    flags2 = engine.evaluate(features2)

    high_amount_flags2 = [f for f in flags2 if f.rule_id == "high_amount"]
    assert len(high_amount_flags2) == 0


def test_clean_transaction_no_flags(velocity_counter, feature_extractor):
    """Test that a clean transaction generates no flags"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Create a clean transaction that shouldn't trigger any rules
    request = ScoreRequest(
        sender_id="trusted_user",
        receiver_id="receiver456",
        amount=100.0,  # Safe amount
        currency="USD",
        destination="US"  # Safe country
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    assert len(flags) == 0, f"Clean transaction should have no flags, but got: {[f.rule_id for f in flags]}"


def test_multiple_flags_same_transaction(velocity_counter, feature_extractor):
    """Test that a transaction can trigger multiple flags"""
    rules_file = Path(__file__).parent.parent / "config" / "rules.yaml"
    engine = RuleEngine(str(rules_file))

    # Create a transaction that triggers multiple rules:
    # - New account (starts with NEW_)
    # - Round amount (5000 is multiple of 1000)
    # - Amount > 50000 (75000)
    request = ScoreRequest(
        sender_id="NEW_user123",
        receiver_id="receiver456",
        amount=75000.0,  # Triggers high_amount and round_amount
        currency="USD",
        destination="IR"  # Triggers geo_risk
    )
    features = feature_extractor.extract(request)
    flags = engine.evaluate(features)

    # Should have multiple flags
    rule_ids = [f.rule_id for f in flags]
    assert len(flags) >= 3
    assert "high_amount" in rule_ids
    assert "new_account" in rule_ids
    assert "geo_risk" in rule_ids
    assert "round_amount" in rule_ids

    # Should have at least one CRITICAL
    assert any(f.severity == "CRITICAL" for f in flags)


def test_rule_engine_hot_reload(tmp_path):
    """Test that RuleEngine hot-reloads when YAML file changes"""
    # Create initial rules file
    rules_content = """
rules:
  - rule_id: initial_rule
    description: "Initial rule"
    severity: INFO
    condition: "True"
"""
    rules_file = tmp_path / "test_rules.yaml"
    rules_file.write_text(rules_content)
    rules_path = str(rules_file)

    engine = RuleEngine(rules_path)

    # Evaluate to ensure initial rule loads
    flags = engine.evaluate({})
    initial_rule_flags = [f for f in flags if f.rule_id == "initial_rule"]
    assert len(initial_rule_flags) == 1

    # Modify the file
    new_rules_content = """
rules:
  - rule_id: new_rule
    description: "New rule"
    severity: WARN
    condition: "True"
"""
    rules_file.write_text(new_rules_content)

    # Force mtime change
    os.utime(rules_path, (time.time(), time.time() + 1))

    # Evaluate again - should now have new rule
    flags = engine.evaluate({})
    new_rule_flags = [f for f in flags if f.rule_id == "new_rule"]
    assert len(new_rule_flags) == 1
    assert new_rule_flags[0].severity == "WARN"


def test_rule_flag_schema():
    """Test RuleFlag schema validation"""
    flag = RuleFlag(
        rule_id="test_rule",
        severity="WARN",
        description="Test description"
    )

    assert flag.rule_id == "test_rule"
    assert flag.severity == "WARN"
    assert flag.description == "Test description"


def test_velocity_counter_window():
    """Test VelocityCounter sliding window functionality"""
    counter = VelocityCounter()

    sender_id = "test_sender"

    # Record transactions
    for _ in range(5):
        counter.record_transaction(sender_id)

    # Should have 5 transactions in long window
    assert counter.get_count(sender_id, 3600) == 5

    # Should have 0 transactions in very short window
    assert counter.get_count(sender_id, 1) == 0


def test_feature_extractor_all_features(velocity_counter):
    """Test that FeatureExtractor extracts all expected features"""
    extractor = FeatureExtractor(velocity_counter)

    request = ScoreRequest(
        sender_id="NEW_sender123",
        receiver_id="receiver456",
        amount=5000.0,
        currency="USD",
        destination="IR"
    )

    features = extractor.extract(request)

    # Check all expected features are present
    assert "round_amount_flag" in features
    assert "geo_risk_score" in features
    assert "velocity_1h" in features
    assert "new_account_flag" in features
    assert "high_amount_flag" in features

    # Verify values
    assert features["round_amount_flag"] == True  # 5000 is round
    assert features["geo_risk_score"] == True  # IR is high-risk
    assert features["new_account_flag"] == True  # starts with NEW_
    assert features["high_amount_flag"] == False  # 5000 < 50000
