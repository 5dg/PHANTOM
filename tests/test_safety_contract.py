import pytest

from phantom_api.safety import validate_synthetic_catalog


def test_catalog_validation_rejects_non_synthetic_or_live_activity_scenarios():
    unsafe_catalog = [
        {
            "id": "unsafe-fixture",
            "safe": False,
            "execution_mode": "live_execution",
            "description": "This fixture must never be accepted.",
        }
    ]

    with pytest.raises(ValueError, match="synthetic-only"):
        validate_synthetic_catalog(unsafe_catalog)


def test_catalog_validation_accepts_safe_synthetic_scenarios():
    validate_synthetic_catalog(
        [
            {
                "id": "safe-fixture",
                "safe": True,
                "execution_mode": "synthetic_telemetry",
                "description": "Synthetic telemetry only.",
            }
        ]
    )
