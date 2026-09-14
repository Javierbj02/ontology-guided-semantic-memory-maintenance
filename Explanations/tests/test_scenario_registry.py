import pytest

from benchmark.scenario_registry import get_case_config, list_registered_case_ids


def test_list_registered_case_ids():
    case_ids = list_registered_case_ids()

    assert "CG1_base_loss_clean" in case_ids
    assert "CG2_wrong_location_decoy" in case_ids
    assert "CG3_old_decoy" in case_ids
    assert "CG4_nurse_separated_clean" in case_ids
    assert "CG5_nurse_separated_wrong_location_decoy" in case_ids
    assert "CG6_nurse_separated_old_decoy" in case_ids
    assert len(case_ids) == 12


def test_the_second_family_is_registered_with_the_same_shape():
    case_ids = list_registered_case_ids()
    for case_id in ("WG1_base_failure_clean", "WG2_wrong_resource_decoy",
                    "WG3_old_decoy", "WG4_nurse_separated_clean",
                    "WG5_nurse_separated_wrong_resource_decoy",
                    "WG6_nurse_separated_old_decoy"):
        assert case_id in case_ids


def test_get_case_config():
    cfg = get_case_config("CG1_base_loss_clean")

    assert cfg.scenario_id == "CG1_base_loss_clean"
    assert cfg.enable_reasoner is False
    assert cfg.strict_object_loss_mode is True


def test_each_case_carries_its_own_family_policy():
    assert get_case_config("CG1_base_loss_clean").policy.family_id == "object_loss"
    assert get_case_config("WG1_base_failure_clean").policy.family_id == "task_failure"


def test_unknown_case_raises():
    with pytest.raises(KeyError):
        get_case_config("UNKNOWN_CASE")