import core


def test_version() -> None:
    assert core.__version__ == "0.0.1"
    assert core.MOTOR_VERSION == "0.0.2"  # ADR-0029
