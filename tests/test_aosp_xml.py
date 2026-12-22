"""Tests for scripts/aosp_xml.py. Run: python3 -I -m unittest discover -s tests -v"""
import importlib.util
import json
import os
import unittest
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("aosp_xml", os.path.join(ROOT, "scripts", "aosp_xml.py"))
aosp_xml = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(aosp_xml)

with open(os.path.join(ROOT, "android", "carrier-bundle.json"), encoding="utf-8") as f:
    LIVE = json.load(f)

# The AOSP submission file as filed for review (public values only).
GOLDEN_FIXTURE = """<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<carrier_config>
    <boolean name="force_home_network_bool" value="true"/>
    <int name="cellular_usage_setting_int" value="2"/>
    <boolean name="carrier_volte_available_bool" value="true"/>
    <boolean name="carrier_volte_provisioning_required_bool" value="false"/>
    <boolean name="carrier_volte_provisioned_bool" value="true"/>
    <boolean name="imsvoice.carrier_volte_roaming_available_bool" value="true"/>
    <boolean name="enhanced_4g_lte_on_by_default_bool" value="true"/>
    <boolean name="hide_enhanced_4g_lte_bool" value="false"/>
    <boolean name="editable_enhanced_4g_lte_bool" value="true"/>
    <boolean name="imsvoice.voice_on_default_bearer_supported_bool" value="true"/>
    <boolean name="imsvoice.voice_qos_precondition_supported_bool" value="false"/>
    <boolean name="carrier_wfc_ims_available_bool" value="true"/>
    <boolean name="carrier_default_wfc_ims_enabled_bool" value="false"/>
    <string name="iwlan.epdg_static_address_string">epdg.ringer.tel</string>
    <int-array name="iwlan.epdg_address_priority_int_array" num="1">
        <item value="0"/>
    </int-array>
    <boolean name="carrier_use_ims_first_for_emergency_bool" value="true"/>
    <boolean name="imsemergency.emergency_qos_precondition_supported_bool" value="false"/>
    <boolean name="carrier_name_override_bool" value="true"/>
    <string name="carrier_name_string">Ringer Mobile</string>
    <boolean name="allow_adding_apns_bool" value="true"/>
    <boolean name="apn_expand_bool" value="true"/>
    <int name="maxMessageSize" value="1048576"/>
</carrier_config>
"""


def bundle_with(*entries):
    return {"schema": 1, "version": 1, "carrierConfig": list(entries), "apns": []}


def entry(key, type_, value, aosp="both", **extra):
    e = {"key": key, "type": type_, "value": value, "why": "test", "aosp": aosp}
    e.update(extra)
    return e


class GenerateTest(unittest.TestCase):

    def test_live_bundle_matches_golden_keys(self):
        self.assertEqual(aosp_xml.compare(aosp_xml.generate(LIVE), GOLDEN_FIXTURE), [])

    def test_app_entries_excluded(self):
        self.assertNotIn("moto_", aosp_xml.generate(LIVE))

    def test_upstream_value_used(self):
        self.assertIn('<boolean name="carrier_wfc_ims_available_bool" value="true"/>', aosp_xml.generate(LIVE))

    def test_upstream_only_included(self):
        out = aosp_xml.generate(LIVE)
        self.assertIn('    <int-array name="iwlan.epdg_address_priority_int_array" num="1">\n'
                      '        <item value="0"/>\n'
                      '    </int-array>\n', out)

    def test_header_and_root(self):
        out = aosp_xml.generate(LIVE)
        self.assertTrue(out.startswith('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n<carrier_config>\n'))
        self.assertTrue(out.endswith("</carrier_config>\n"))

    def test_escapes_string_values(self):
        out = aosp_xml.generate(bundle_with(entry("x_string", "string", 'a&b<c"')))
        self.assertIn('<string name="x_string">a&amp;b&lt;c"</string>', out)
        self.assertEqual(ET.fromstring(out.encode("utf-8")).find("string").text, 'a&b<c"')

    def test_escapes_array_items(self):
        out = aosp_xml.generate(bundle_with(entry("x_strings", "string[]", ['q"&'])))
        self.assertIn('<item value="q&quot;&amp;"/>', out)

    def test_unknown_aosp_value_fails(self):
        with self.assertRaises(ValueError):
            aosp_xml.generate(bundle_with(entry("x_bool", "bool", True, aosp="maybe")))

    def test_unknown_type_fails(self):
        with self.assertRaises(ValueError):
            aosp_xml.generate(bundle_with(entry("x_double", "double", 1.5)))

    def test_all_types(self):
        out = aosp_xml.generate(bundle_with(
            entry("a_long", "long", 5000000000),
            entry("b_strings", "string[]", ["x", "y"]),
            entry("c_longs", "long[]", [1, 2]),
            entry("d_bools", "bool[]", [True, False]),
            entry("e_ints_empty", "int[]", []),
        ))
        self.assertIn('<long name="a_long" value="5000000000"/>', out)
        self.assertIn('<string-array name="b_strings" num="2">\n        <item value="x"/>\n        <item value="y"/>\n'
                      '    </string-array>', out)
        self.assertIn('<long-array name="c_longs" num="2">', out)
        self.assertIn('<boolean-array name="d_bools" num="2">\n        <item value="true"/>\n'
                      '        <item value="false"/>', out)
        self.assertIn('<int-array name="e_ints_empty" num="0">\n    </int-array>', out)


class CompareTest(unittest.TestCase):

    def test_order_is_ignored(self):
        a = aosp_xml.generate(bundle_with(entry("a_bool", "bool", True), entry("b_int", "int", 1)))
        b = aosp_xml.generate(bundle_with(entry("b_int", "int", 1), entry("a_bool", "bool", True)))
        self.assertEqual(aosp_xml.compare(a, b), [])

    def test_compare_reports_value_and_missing(self):
        gen = aosp_xml.generate(bundle_with(entry("a_bool", "bool", True), entry("b_int", "int", 2)))
        gold = aosp_xml.generate(bundle_with(entry("b_int", "int", 3), entry("c_string", "string", "z")))
        problems = aosp_xml.compare(gen, gold)
        self.assertEqual(len(problems), 3, problems)
        self.assertTrue(any("a_bool" in p for p in problems))
        self.assertTrue(any("b_int" in p for p in problems))
        self.assertTrue(any("c_string" in p for p in problems))

    def test_compare_type_difference(self):
        gen = aosp_xml.generate(bundle_with(entry("n", "int", 1)))
        gold = aosp_xml.generate(bundle_with(entry("n", "long", 1)))
        self.assertEqual(len(aosp_xml.compare(gen, gold)), 1)


if __name__ == "__main__":
    unittest.main()
