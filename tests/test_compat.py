"""
:component: python-iniparse
:requirement: RHSS-291606
:polarion-project-id: RHELSS
:polarion-include-skipped: false
:polarion-lookup-method: id
:poolteam: rhel-sst-csi-client-tools
:caseautomation: Automated
:upstream: No
"""

from iniparse import compat as ConfigParser
from io import StringIO
import unittest

import tests._compat_base as _base  # imported via namespace to avoid collection of the abstract base


class ConfigParserTestCase(_base.TestCaseBase):
    config_class = ConfigParser.ConfigParser

    def test_interpolation(self):
        """
        :id: 9e6235d1-16d1-41b8-bd7d-b8d6c74601c4
        :title: Interpolation resolves nested and recursive values
        :description:
            Verifies that string interpolation works correctly for nested references
            and that exceeding the maximum depth raises the appropriate error.
        :tags: Tier 1
        :steps:
            1. Load a configuration with multiple levels of interpolation (1, 9, 10, 11 steps).
            2. Retrieve an interpolated value with 1 level of depth.
            3. Retrieve values with 9 and 10 levels of depth.
            4. Attempt to retrieve a value with 11 levels to trigger InterpolationDepthError.
        :expectedresults:
            1. Configuration is parsed successfully.
            2. Interpolation is resolved for 1-level reference.
            3. Interpolation works for deeper nesting up to the limit.
            4. InterpolationDepthError is raised when exceeding the limit.
        """
        cf = self.get_interpolation_config()
        eq = self.assertEqual
        eq(cf.get("Foo", "getname"), "Foo")
        eq(cf.get("Foo", "bar"), "something with interpolation (1 step)")
        eq(cf.get("Foo", "bar9"),
           "something with lots of interpolation (9 steps)")
        eq(cf.get("Foo", "bar10"),
           "something with lots of interpolation (10 steps)")
        self.get_error(ConfigParser.InterpolationDepthError, "Foo", "bar11")

    def test_interpolation_missing_value(self):
        """
        :id: b7383b3e-55f4-4e9c-b9c5-ef25f5a3f3f9
        :title: Interpolation fails with undefined reference
        :description:
            Ensures that referencing an undefined variable in interpolation
            raises InterpolationError with the correct metadata.
        :tags: Tier 2
        :steps:
            1. Load configuration with an option that references an undefined key.
            2. Attempt to retrieve the value of the option.
        :expectedresults:
            1. Configuration loads successfully with missing reference.
            2. InterpolationError is raised, containing section, option, and reference name.
        """
        cf = self.get_interpolation_config()
        e = self.get_error(ConfigParser.InterpolationError,
                           "Interpolation Error", "name")
        self.assertEqual(e.reference, "reference")
        self.assertEqual(e.section, "Interpolation Error")
        self.assertEqual(e.option, "name")

    def test_items(self):
        """
        :id: 9cdd38f1-7000-4032-b3e5-0289ac3c8d3e
        :title: Test resolution of interpolated items with defaults
        :description:
            Verifies that calling `.items()` returns the resolved values including
            defaults and interpolated strings.
        :tags: Tier 1
        :steps:
            1. Load configuration with default values and references using %(name)s and %(__name__)s.
            2. Call `.items()` on the target section.
            3. Sort the returned key-value pairs and verify correctness.
        :expectedresults:
            1. Configuration is parsed without error.
            2. Items are retrieved correctly.
            3. Interpolated values are resolved and included in the output.
        """
        self.check_items_config([('default', '<default>'),
                                 ('getdefault', '|<default>|'),
                                 ('getname', '|section|'),
                                 ('key', '|value|'),
                                 ('name', 'value')])

    def test_set_nonstring_types(self):
        """
        :id: 065ec0ab-d6ef-4c7c-8dc3-8e8fba187e6a
        :title: Setting non-string types raises TypeError unless raw is used
        :description:
            Ensures that non-string types (int, list, dict) can be stored in raw mode,
            but raise TypeError when accessed with interpolation.
        :tags: Tier 2
        :steps:
            1. Create a section and set options with int, list, and dict values.
            2. Retrieve each value using raw=True.
            3. Attempt to retrieve each value without raw (interpolation enabled).
        :expectedresults:
            1. Non-string types are accepted and stored.
            2. Raw retrieval returns the original type.
            3. Standard retrieval raises TypeError for incompatible types.
        """
        cf = self.newconfig()
        cf.add_section('non-string')
        cf.set('non-string', 'int', 1)
        cf.set('non-string', 'list', [0, 1, 1, 2, 3, 5, 8, 13, '%('])
        cf.set('non-string', 'dict', {'pi': 3.14159, '%(': 1,
                                      '%(list)': '%(list)'})
        cf.set('non-string', 'string_with_interpolation', '%(list)s')
        self.assertEqual(cf.get('non-string', 'int', raw=True), 1)
        self.assertRaises(TypeError, cf.get, 'non-string', 'int')
        self.assertEqual(cf.get('non-string', 'list', raw=True),
                         [0, 1, 1, 2, 3, 5, 8, 13, '%('])
        self.assertRaises(TypeError, cf.get, 'non-string', 'list')
        self.assertEqual(cf.get('non-string', 'dict', raw=True),
                         {'pi': 3.14159, '%(': 1, '%(list)': '%(list)'})
        self.assertRaises(TypeError, cf.get, 'non-string', 'dict')
        self.assertEqual(cf.get('non-string', 'string_with_interpolation',
                                raw=True), '%(list)s')
        self.assertRaises(ValueError, cf.get, 'non-string',
                          'string_with_interpolation', raw=False)


class RawConfigParserTestCase(_base.TestCaseBase):
    config_class = ConfigParser.RawConfigParser

    def test_interpolation(self):
        """
        :id: 8fc89e68-1d4d-49ad-bb1c-3c66ec1a0730
        :title: RawConfigParser preserves interpolation placeholders
        :description:
            Ensures that when using RawConfigParser, interpolation references like
            %(foo)s are not resolved and are returned as-is.
        :tags: Tier 2
        :steps:
            1. Load a configuration with multiple levels of interpolation.
            2. Retrieve the value of each option that contains a placeholder.
        :expectedresults:
            1. Configuration loads successfully.
            2. Values are returned with interpolation placeholders untouched.
        """
        cf = self.get_interpolation_config()
        eq = self.assertEqual
        eq(cf.get("Foo", "getname"), "%(__name__)s")
        eq(cf.get("Foo", "bar"),
           "something %(with1)s interpolation (1 step)")
        eq(cf.get("Foo", "bar9"),
           "something %(with9)s lots of interpolation (9 steps)")
        eq(cf.get("Foo", "bar10"),
           "something %(with10)s lots of interpolation (10 steps)")
        eq(cf.get("Foo", "bar11"),
           "something %(with11)s lots of interpolation (11 steps)")

    def test_items(self):
        """
        :id: 2ed8ea5d-0a1e-47f4-b92f-1822b13a3ec8
        :title: RawConfigParser returns unresolved values in items
        :description:
            Verifies that `.items()` returns literal values including unresolved
            interpolation placeholders in RawConfigParser.
        :tags: Tier 2
        :steps:
            1. Load configuration with default values and interpolation references.
            2. Call `.items()` on the target section.
            3. Sort the result and verify that values include interpolation syntax.
        :expectedresults:
            1. Configuration is parsed successfully.
            2. Items are returned without resolving any interpolation.
            3. Output matches expected literal strings with placeholders.
        """
        self.check_items_config([('default', '<default>'),
                                 ('getdefault', '|%(default)s|'),
                                 ('getname', '|%(__name__)s|'),
                                 ('key', '|%(name)s|'),
                                 ('name', 'value')])

    def test_set_nonstring_types(self):
        """
        :id: 4d6bd9a0-6505-4628-96d3-362a3a055fb6
        :title: RawConfigParser allows non-string types
        :description:
            Ensures that RawConfigParser can accept and return non-string types
            without raising TypeError.
        :tags: Tier 2
        :steps:
            1. Create a new section in the config.
            2. Set options with int, list, and dict values.
            3. Retrieve each value using standard `.get()`.
        :expectedresults:
            1. Section is added without issues.
            2. Non-string values are stored successfully.
            3. Retrieval returns values of original type with no error.
        """
        cf = self.newconfig()
        cf.add_section('non-string')
        cf.set('non-string', 'int', 1)
        cf.set('non-string', 'list', [0, 1, 1, 2, 3, 5, 8, 13])
        cf.set('non-string', 'dict', {'pi': 3.14159})
        self.assertEqual(cf.get('non-string', 'int'), 1)
        self.assertEqual(cf.get('non-string', 'list'),
                         [0, 1, 1, 2, 3, 5, 8, 13])
        self.assertEqual(cf.get('non-string', 'dict'), {'pi': 3.14159})


class SafeConfigParserTestCase(ConfigParserTestCase):
    config_class = ConfigParser.SafeConfigParser

    def test_safe_interpolation(self):
        """
        :id: c9e5d19e-fb3c-456a-9f6c-97b9e758ec26
        :title: SafeConfigParser resolves safe interpolation syntax
        :description:
            Verifies that SafeConfigParser can correctly handle interpolation
            involving percent signs and preserves literal percent sequences.
        :tags: Tier 1
        :steps:
            1. Load configuration with interpolated values that include
                both placeholders and escaped percent signs.
            2. Retrieve an interpolated value using `%(option1)s`.
            3. Retrieve a value with a literal percent using `%%s`.
        :expectedresults:
            1. Configuration is parsed successfully.
            2. Placeholder interpolation is resolved.
            3. Escaped percent sequence is preserved in the final output.
        """
        # See http://www.python.org/sf/511737
        cf = self.fromstring("[section]\n"
                             "option1=xxx\n"
                             "option2=%(option1)s/xxx\n"
                             "ok=%(option1)s/%%s\n"
                             "not_ok=%(option2)s/%%s")
        self.assertEqual(cf.get("section", "ok"), "xxx/%s")
        self.assertEqual(cf.get("section", "not_ok"), "xxx/xxx/%s")

    def test_set_malformatted_interpolation(self):
        """
        :id: b4a5c7bc-8231-4416-99dc-84d6f42a0fcf
        :title: Malformed interpolation strings raise ValueError
        :description:
            Ensures that setting options with malformed interpolation syntax
            (e.g. single % without a key) raises a ValueError.
        :tags: Tier 2
        :steps:
            1. Create a section and set an initial valid string.
            2. Attempt to set a string with an unmatched % token (e.g. '%foo').
            3. Attempt to set another with trailing % (e.g. 'foo%').
            4. Attempt to set a mid-string malformed token (e.g. 'f%oo').
        :expectedresults:
            1. Initial string is set successfully.
            2. ValueError is raised when using '%foo'.
            3. ValueError is raised when using 'foo%'.
            4. ValueError is raised when using 'f%oo'.
        """
        cf = self.fromstring("[sect]\n"
                             "option1=foo\n")

        self.assertEqual(cf.get('sect', "option1"), "foo")

        self.assertRaises(ValueError, cf.set, "sect", "option1", "%foo")
        self.assertRaises(ValueError, cf.set, "sect", "option1", "foo%")
        self.assertRaises(ValueError, cf.set, "sect", "option1", "f%oo")

        self.assertEqual(cf.get('sect', "option1"), "foo")

    def test_set_nonstring_types(self):
        """
        :id: f2c70993-f539-4cb5-92a2-1ff97d3e4891
        :title: SafeConfigParser disallows non-string values
        :description:
            Ensures that SafeConfigParser enforces string-only values and
            raises TypeError otherwise.
        :tags: Tier 2
        :steps:
            1. Create a config section.
            2. Attempt to set int, float, and object as option values.
            3. Attempt to set a new option with each non-string type.
        :expectedresults:
            1. Section is created successfully.
            2. TypeError is raised for int, float, and object assignments.
            3. New options are not added if value is non-string.
        """
        cf = self.fromstring("[sect]\n"
                             "option1=foo\n")
        # Check that we get a TypeError when setting non-string values
        # in an existing section:
        self.assertRaises(TypeError, cf.set, "sect", "option1", 1)
        self.assertRaises(TypeError, cf.set, "sect", "option1", 1.0)
        self.assertRaises(TypeError, cf.set, "sect", "option1", object())
        self.assertRaises(TypeError, cf.set, "sect", "option2", 1)
        self.assertRaises(TypeError, cf.set, "sect", "option2", 1.0)
        self.assertRaises(TypeError, cf.set, "sect", "option2", object())

    def test_add_section_default_1(self):
        """
        :id: 95174993-fab5-4a3d-8dc2-d9449828b848
        :title: Adding section named 'default' is invalid
        :description:
            Verifies that attempting to add a section named "default"
            (lowercase) raises a ValueError.
        :tags: Tier 3
        :steps:
            1. Create a SafeConfigParser instance.
            2. Attempt to add a section named 'default'.
        :expectedresults:
            1. Parser is created successfully.
            2. ValueError is raised due to reserved section name.
        """
        cf = self.newconfig()
        self.assertRaises(ValueError, cf.add_section, "default")

    def test_add_section_default_2(self):
        """
        :id: 4a9a77a3-003c-4f6f-93cb-d63f45a76e4a
        :title: Adding section named 'DEFAULT' is invalid
        :description:
            Verifies that adding the reserved 'DEFAULT' section explicitly
            raises a ValueError.
        :tags: Tier 3
        :steps:
            1. Create a SafeConfigParser instance.
            2. Attempt to add a section named 'DEFAULT'.
        :expectedresults:
            1. Parser is initialized successfully.
            2. ValueError is raised when using the reserved name.
        """
        cf = self.newconfig()
        self.assertRaises(ValueError, cf.add_section, "DEFAULT")


@unittest.skip("Skipped for now")
class SortedTestCase(RawConfigParserTestCase):
    def newconfig(self, defaults=None):
        self.cf = self.config_class(defaults=defaults, dict_type=_base.SortedDict)
        return self.cf

    def test_sorted(self):
        """
        :id: 64284591-981b-440b-8649-b0d8c8fbc7d6
        :title: Sorted dictionary preserves section and option order
        :description:
            Ensures that using a sorted dictionary for storage preserves
            the ordering of sections and keys when the config is written
            to a string.
        :tags: Tier 3
        :steps:
            1. Create a configuration with multiple sections and unordered keys.
            2. Write the configuration to a string.
            3. Compare the output against expected sorted section and option order.
        :expectedresults:
            1. Configuration is stored with unordered insertion.
            2. Output is written successfully.
            3. Output shows sections and options sorted alphabetically.
        """
        self.fromstring("[b]\n"
                        "o4=1\n"
                        "o3=2\n"
                        "o2=3\n"
                        "o1=4\n"
                        "[a]\n"
                        "k=v\n")
        output = StringIO()
        self.cf.write(output)
        self.assertEquals(output.getvalue(),
                          "[a]\n"
                          "k = v\n\n"
                          "[b]\n"
                          "o1 = 4\n"
                          "o2 = 3\n"
                          "o3 = 2\n"
                          "o4 = 1\n\n")
