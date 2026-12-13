"""Test isolated UI functions without starting CAN workers."""
import ast
import unittest
from pathlib import Path

def ui(data, km):
    tree = ast.parse((Path(__file__).resolve().parents[1] / "wps_can_bridge.py").read_text())
    names = {"_as_int", "_slot_decimal", "_ui_fresh_age", "_ui_select", "loxone_ui_snapshot"}
    nodes = [n for n in tree.body if (isinstance(n, ast.FunctionDef) and n.name in names) or (isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "UI_MAX_AGE_S" for t in n.targets))]
    env = {"fetch_km200_loxone": lambda: km, "circulation_cache_snapshot": lambda: {}}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "<isolated UI>", "exec"), env)
    return env["loxone_ui_snapshot"](data)

class UiSourceTests(unittest.TestCase):
    def setUp(self):
        vals = dict(dhw_temp_c=49.1, dhw_setpoint_c=55, extra_dhw_request=0, xdhw_weekprogram_failed=0, xdhw_weekprogram_request=0, compressor_on=0, additional_heater_on=0)
        self.data = {"bridge_ok": True, "values": vals, "value_meta": {k: {"age_s": 10} for k in vals}}
        self.km = dict(bridge_ok=1, gateway_online=1, age_s=30, dhw_actual_temp_c=54.2, dhw_extra_active=1)

    def test_can_first_zero_valid(self):
        r = ui(self.data, self.km)
        self.assertEqual((r["dhw_temp_c"], r["dhw_temp_c_source_code"], r["dhw_code"]), (49.1, 1, 0))

    def test_km_outage_no_false_wps_fault(self):
        r = ui(self.data, None)
        self.assertEqual((r["overall_code"], r["dhw_code"], r["interface_code"]), (0, 0, 1))

    def test_stale_field_fallback(self):
        self.data["value_meta"]["dhw_temp_c"]["age_s"] = 181
        r = ui(self.data, self.km)
        self.assertEqual((r["dhw_temp_c"], r["dhw_temp_c_source_code"]), (54.2, 2))

    def test_stale_fallback_rejected(self):
        self.data["value_meta"]["dhw_temp_c"]["age_s"] = 181
        self.km["age_s"] = 181
        r = ui(self.data, self.km)
        self.assertEqual((r["dhw_temp_c"], r["dhw_temp_c_source_code"]), (None, 0))

    def test_missing_can_state_not_false_idle(self):
        del self.data["values"]["compressor_on"]
        r = ui(self.data, self.km)
        self.assertEqual((r["operation_code"], r["overall_code"]), (8, 8))
