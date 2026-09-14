import io
import contextlib

import pytest

from scenarios.case_w1 import cfg_w1
from scenarios.case_w2 import cfg_w2
from scenarios.case_w3 import cfg_w3
from scenarios.case_w4 import cfg_w4
from scenarios.case_w5 import cfg_w5
from scenarios.case_w6 import cfg_w6
from validator.runtime import run_experiment


def _run(cfg):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = run_experiment(cfg)
    support = res["explanations"][0].event_name if res["explanations"] else None
    return res["status"], support


@pytest.mark.parametrize("cfg,expected,support", [
    (cfg_w1, "explained", "Action_TakeMedicine"),
    (cfg_w2, "explained", "Action_TakeMedicine"),
    (cfg_w3, "unexplained", None),
    (cfg_w4, "unexplained", None),
    (cfg_w5, "unexplained", None),
    (cfg_w6, "unexplained", None),
])
def test_task_failure_cases(cfg, expected, support):
    status, selected = _run(cfg)
    assert status == expected
    assert selected == support


def test_the_distractor_is_rejected_rather_than_outranked():
    status, selected = _run(cfg_w2)
    assert status == "explained"
    assert selected == "Action_TakeMedicine"
    assert selected != "Action_AdjustTray"


def test_the_failed_action_is_not_its_own_cause():
    status, selected = _run(cfg_w3)
    assert status == "unexplained"
    assert selected != "Action_DeliverMedicine"
