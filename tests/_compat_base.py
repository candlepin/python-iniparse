"""Shared base classes for tests/test_compat.py.

SortedDict and the abstract TestCaseBase live in this module, which is
deliberately NOT named test_*, so that neither pytest nor unittest
discovery collects it.  Collected directly, the abstract base class
skips its 10 shared test methods with "config_class not set" -- phantom
skips with zero coverage impact, since the methods do run under the
concrete subclasses.

test_compat.py must import this module through its namespace
(import tests._compat_base as _base) and refer to _base.TestCaseBase and
_base.SortedDict.  A plain "from" import would re-expose the names in the
test module namespace and both runners would collect the abstract base
again.
"""

import os
import shutil
import tempfile
from collections import UserDict
from iniparse import compat as ConfigParser
from io import StringIO
import unittest


class SortedDict(UserDict):
    def items(self):
        result = self.data.items()
        result.sort()
        return result

    def keys(self):
        result = self.data.keys()
        result.sort()
        return result

    def values(self):
        result = self.items()
        return [i[1] for i in result]

    def iteritems(self):
        return iter(self.items())

    def iterkeys(self):
        return iter(self.keys())

    __iter__ = iterkeys

    def itervalues(self):
        return iter(self.values())


class TestCaseBase(unittest.TestCase):
    def setUp(self):
        if not hasattr(self, "config_class"):
            raise unittest.SkipTest("config_class not set")

    def newconfig(self, defaults=None):
        if defaults is None:
            self.cf = self.config_class()
        else:
            self.cf = self.config_class(defaults)
        return self.cf

    def fromstring(self, string, defaults=None):
        cf = self.newconfig(defaults)
        sio = StringIO(string)
        cf.readfp(sio)
        return cf

    def test_basic(self):
        """
        :id: 3c6e489a-8b8b-4f68-a799-fb4b4fe5a0a1
        :title: Basic INI parsing and retrieval
        :description:
            Tests parsing of multiple INI sections with various formatting styles,
            comments, spacing, and internationalized keys. Also tests option removal
            and error handling.
        :tags: Tier 1
        :steps:
            1. Load a configuration string containing multiple sections and options.
            2. Retrieve and sort the list of sections.
            3. Retrieve option values from multiple sections with various formatting.
            4. Remove an existing option and check that it no longer exists.
            5. Attempt to remove a non-existent option and expect a False return.
            6. Attempt to remove an option from a non-existent section and expect an exception.
        :expectedresults:
            1. Configuration is successfully loaded into a parser object.
            2. Section names match the expected list after sorting.
            3. All option values are correctly retrieved and match expected results.
            4. Existing option is successfully removed.
            5. Second removal attempt returns False, indicating option doesn't exist.
            6. Removing from a non-existent section raises NoSectionError.
        """
        cf = self.fromstring(
            "[Foo Bar]\n"
            "foo=bar\n"
            "[Spacey Bar]\n"
            "foo = bar\n"
            "[Commented Bar]\n"
            "foo: bar ; comment\n"
            "[Long Line]\n"
            "foo: this line is much, much longer than my editor\n"
            "   likes it.\n"
            "[Section\\with$weird%characters[\t]\n"
            "[Internationalized Stuff]\n"
            "foo[bg]: Bulgarian\n"
            "foo=Default\n"
            "foo[en]=English\n"
            "foo[de]=Deutsch\n"
            "[Spaces]\n"
            "key with spaces : value\n"
            "another with spaces = splat!\n"
            )
        L = cf.sections()
        L.sort()
        eq = self.assertEqual
        eq(L, [r'Commented Bar',
               r'Foo Bar',
               r'Internationalized Stuff',
               r'Long Line',
               r'Section\with$weird%characters[' '\t',
               r'Spaces',
               r'Spacey Bar',
               ])

        # The use of spaces in the section names serves as a
        # regression test for SourceForge bug #583248:
        # http://www.python.org/sf/583248
        eq(cf.get('Foo Bar', 'foo'), 'bar')
        eq(cf.get('Spacey Bar', 'foo'), 'bar')
        eq(cf.get('Commented Bar', 'foo'), 'bar')
        eq(cf.get('Spaces', 'key with spaces'), 'value')
        eq(cf.get('Spaces', 'another with spaces'), 'splat!')

        self.assertFalse('__name__' in cf.options("Foo Bar"),
                    '__name__ "option" should not be exposed by the API!')

        # Make sure the right things happen for remove_option();
        # added to include check for SourceForge bug #123324:
        self.assertTrue(cf.remove_option('Foo Bar', 'foo'),
                        "remove_option() failed to report existence of option")
        self.assertFalse(cf.has_option('Foo Bar', 'foo'),
                    "remove_option() failed to remove option")
        self.assertFalse(cf.remove_option('Foo Bar', 'foo'),
                    "remove_option() failed to report non-existence of option"
                    " that was removed")

        self.assertRaises(ConfigParser.NoSectionError,
                          cf.remove_option, 'No Such Section', 'foo')

        eq(cf.get('Long Line', 'foo'),
           'this line is much, much longer than my editor\nlikes it.')

    def test_case_sensitivity(self):
        """
        :id: e8ddc4a3-2c42-42fd-9436-27a64b1f7f5a
        :title: Test case sensitivity of section and option names
        :description:
            Verifies that section names are case-sensitive, while option names are
            case-insensitive.
        :tags: Tier 1
        :steps:
            1. Add two sections that differ only in case ("A" and "a").
            2. Set options using mixed-case keys.
            3. Retrieve the option using a different case than used during setting.
            4. Remove an option using a case-variant key.
            5. Parse a multiline option value and retrieve it.
            6. Load config with a default and verify it appears as a fallback.
        :expectedresults:
            1. Both sections are added and retained as separate entities.
            2. All mixed-case options are accepted without error.
            3. Options are retrieved correctly regardless of case.
            4. Option is removed successfully using case-insensitive key.
            5. The multiline value is parsed and retrieved correctly.
            6. Option fallback from DEFAULT section works as expected.
        """
        cf = self.newconfig()
        cf.add_section("A")
        cf.add_section("a")
        L = cf.sections()
        L.sort()
        eq = self.assertEqual
        eq(L, ["A", "a"])
        cf.set("a", "B", "value")
        eq(cf.options("a"), ["b"])
        eq(cf.get("a", "b"), "value",
           "could not locate option, expecting case-insensitive option names")
        self.assertTrue(cf.has_option("a", "b"))
        cf.set("A", "A-B", "A-B value")
        for opt in ("a-b", "A-b", "a-B", "A-B"):
            self.assertTrue(
                cf.has_option("A", opt),
                "has_option() returned false for option which should exist")
        eq(cf.options("A"), ["a-b"])
        eq(cf.options("a"), ["b"])
        cf.remove_option("a", "B")
        eq(cf.options("a"), [])

        # SF bug #432369:
        cf = self.fromstring(
            "[MySection]\nOption: first line\n\tsecond line\n")
        eq(cf.options("MySection"), ["option"])
        eq(cf.get("MySection", "Option"), "first line\nsecond line")

        # SF bug #561822:
        cf = self.fromstring("[section]\nnekey=nevalue\n",
                             defaults={"key":"value"})
        self.assertTrue(cf.has_option("section", "Key"))

    def test_default_case_sensitivity(self):
        """
        :id: 5f15e8f5-2ac3-4b1f-956c-d441d295e854
        :title: Test case-insensitivity in DEFAULT section
        :description:
            Ensures DEFAULT section option names are accessible in a case-insensitive
            manner.
        :tags: Tier 2
        :steps:
            1. Initialize config with default options using lowercase keys.
            2. Retrieve values using uppercase key.
            3. Initialize config with capitalized keys.
            4. Retrieve values using exact key.
        :expectedresults:
            1. DEFAULT section is created with lowercase options.
            2. Retrieval using uppercase key returns expected value.
            3. DEFAULT section is created with capitalized options.
            4. Retrieval using same case returns expected value.
        """
        cf = self.newconfig({"foo": "Bar"})
        self.assertEqual(
            cf.get("DEFAULT", "Foo"), "Bar",
            "could not locate option, expecting case-insensitive option names")
        cf = self.newconfig({"Foo": "Bar"})
        self.assertEqual(
            cf.get("DEFAULT", "Foo"), "Bar",
            "could not locate option, expecting case-insensitive defaults")

    def test_parse_errors(self):
        """
        :id: 9518b6cf-16b2-48f0-b95a-7c6ccf235981
        :title: Invalid INI parsing raises correct exceptions
        :description:
            Verifies that malformed INI input raises appropriate exceptions during parsing.
        :tags: Tier 2
        :steps:
            1. Attempt to parse a line with extra whitespace before the option.
            2. Attempt to parse a line with missing key but present value.
            3. Attempt to parse a line with missing section header.
        :expectedresults:
            1. ParsingError is raised due to bad spacing.
            2. ParsingError is raised due to malformed key-value syntax.
            3. MissingSectionHeaderError is raised due to absent section header.
        """
        self.newconfig()
        self.parse_error(ConfigParser.ParsingError,
                         "[Foo]\n  extra-spaces: splat\n")
        self.parse_error(ConfigParser.ParsingError,
                         "[Foo]\n  extra-spaces= splat\n")
        self.parse_error(ConfigParser.ParsingError,
                         "[Foo]\noption-without-value\n")
        self.parse_error(ConfigParser.ParsingError,
                         "[Foo]\n:value-without-option-name\n")
        self.parse_error(ConfigParser.ParsingError,
                         "[Foo]\n=value-without-option-name\n")
        self.parse_error(ConfigParser.MissingSectionHeaderError,
                         "No Section!\n")

    def parse_error(self, exc, src):
        sio = StringIO(src)
        self.assertRaises(exc, self.cf.readfp, sio)

    def test_query_errors(self):
        """
        :id: d10dbb38-9e33-420f-8d3f-6bcf07e0e6db
        :title: Exception handling for missing sections and options
        :description:
            Verifies correct exception types are raised when accessing or
            modifying missing sections/options.
        :tags: Tier 2
        :steps:
            1. Call `.sections()` and `.has_section()` on a new config object.
            2. Call `.options()` on a non-existent section.
            3. Attempt to `.set()` an option on a non-existent section.
            4. Attempt to `.get()` an option from a non-existent section.
            5. Add a section and attempt to `.get()` a non-existent option.
        :expectedresults:
            1. Empty list is returned; `has_section()` returns False.
            2. NoSectionError is raised.
            3. NoSectionError is raised.
            4. NoSectionError is raised.
            5. NoOptionError is raised.
        """
        cf = self.newconfig()
        self.assertEqual(cf.sections(), [],
                         "new ConfigParser should have no defined sections")
        self.assertFalse(cf.has_section("Foo"),
                    "new ConfigParser should have no acknowledged sections")
        self.assertRaises(ConfigParser.NoSectionError,
                          cf.options, "Foo")
        self.assertRaises(ConfigParser.NoSectionError,
                          cf.set, "foo", "bar", "value")
        self.get_error(ConfigParser.NoSectionError, "foo", "bar")
        cf.add_section("foo")
        self.get_error(ConfigParser.NoOptionError, "foo", "bar")

    def get_error(self, exc, section, option):
        try:
            self.cf.get(section, option)
        except exc as e:
            return e
        else:
            self.fail("expected exception type %s.%s"
                      % (exc.__module__, exc.__name__))

    def test_boolean(self):
        """
        :id: 46cf56c2-8ae9-4dc7-b760-401cd5f31633
        :title: Boolean value parsing
        :description:
            Verifies that common truthy and falsy values are parsed correctly
            by `getboolean` and invalid ones raise a ValueError.
        :tags: Tier 1
        :steps:
            1. Create a config section with values like '1', 'TRUE', 'yes', etc.
            2. Create another section with values like '0', 'False', 'nO', etc.
            3. Add invalid boolean values (e.g., "foo", "2").
            4. Use `getboolean()` to retrieve and assert truthy/falsy values.
            5. Use `getboolean()` on invalid values and expect exceptions.
        :expectedresults:
            1. All truthy values are parsed as True.
            2. All falsy values are parsed as False.
            3. Invalid values are present in the config.
            4. Calls to `getboolean()` return correct boolean results.
            5. Calls to `getboolean()` on invalid values raise ValueError.
        """
        cf = self.fromstring(
            "[BOOLTEST]\n"
            "T1=1\n"
            "T2=TRUE\n"
            "T3=True\n"
            "T4=oN\n"
            "T5=yes\n"
            "F1=0\n"
            "F2=FALSE\n"
            "F3=False\n"
            "F4=oFF\n"
            "F5=nO\n"
            "E1=2\n"
            "E2=foo\n"
            "E3=-1\n"
            "E4=0.1\n"
            "E5=FALSE AND MORE"
            )
        for x in range(1, 5):
            self.assertTrue(cf.getboolean('BOOLTEST', 't%d' % x))
            self.assertFalse(cf.getboolean('BOOLTEST', 'f%d' % x))
            self.assertRaises(ValueError,
                              cf.getboolean, 'BOOLTEST', 'e%d' % x)

    def test_weird_errors(self):
        """
        :id: 7240b6f5-63a0-4eaf-a4c5-ef488e59e118
        :title: Duplicate section creation raises exception
        :description:
            Ensures that adding a section that already exists raises
            DuplicateSectionError.
        :tags: Tier 2
        :steps:
            1. Create a new configuration object.
            2. Add a section named "Foo".
            3. Attempt to add the same section "Foo" again.
        :expectedresults:
            1. Configuration is initialized successfully.
            2. Section "Foo" is added without error.
            3. DuplicateSectionError is raised when trying to re-add
                the section.
        """
        cf = self.newconfig()
        cf.add_section("Foo")
        self.assertRaises(ConfigParser.DuplicateSectionError,
                          cf.add_section, "Foo")

    def test_write(self):
        """
        :id: 5796aef7-06ea-4fd6-b983-55902aa8d7d2
        :title: Config write operation preserves formatting
        :description:
            Verifies that configuration written to a buffer matches
            the input formatting exactly.
        :tags: Tier 1
        :steps:
            1. Load a multiline configuration string.
            2. Use the `.write()` method to write to a StringIO buffer.
            3. Compare the output string with the expected formatted result.
        :expectedresults:
            1. Configuration is parsed without error.
            2. Data is written to the buffer correctly.
            3. Output matches the expected string exactly, preserving line
                breaks and spacing.
        """
        cf = self.fromstring(
            "[Long Line]\n"
            "foo: this line is much, much longer than my editor\n"
            "   likes it.\n"
            "[DEFAULT]\n"
            "foo: another very\n"
            " long line"
            )
        output = StringIO()
        cf.write(output)
        self.assertEqual(
            output.getvalue(),
            "[Long Line]\n"
            "foo: this line is much, much longer than my editor\n"
            "   likes it.\n"
            "[DEFAULT]\n"
            "foo: another very\n"
            " long line"
            )

    def test_set_string_types(self):
        """
        :id: 5dc6ea85-6cb7-40db-bdb8-c0c82ea8f933
        :title: Setting options using string subclasses
        :description:
            Ensures that setting option values using subclasses of `str`
            works without error.
        :tags: Tier 2
        :steps:
            1. Create a configuration with an existing section.
            2. Set an option using a plain string.
            3. Set the same option using a custom string subclass.
            4. Add a new option using both plain string and subclass.
        :expectedresults:
            1. Section is created successfully.
            2. Plain string is accepted and set correctly.
            3. Subclass of string is accepted without error.
            4. New option is added successfully with both value types.
        """
        cf = self.fromstring("[sect]\n"
                             "option1=foo\n")
        # Check that we don't get an exception when setting values in
        # an existing section using strings:
        class mystr(str):
            pass
        cf.set("sect", "option1", "splat")
        cf.set("sect", "option1", mystr("splat"))
        cf.set("sect", "option2", "splat")
        cf.set("sect", "option2", mystr("splat"))

    def test_read_returns_file_list(self):
        """
        :id: a9b5a53c-bb35-4656-9673-df5e258b099a
        :title: Read method returns list of successfully read files
        :description:
            Verifies that the `.read()` method returns a list of files that were
            successfully parsed.
        :tags: Tier 1
        :steps:
            1. Attempt to read from a valid file and a non-existent file.
            2. Read from a valid file only.
            3. Read from a non-existent file only.
            4. Read from an empty list of files.
        :expectedresults:
            1. Only the valid file is returned in the list; the other is skipped.
            2. Valid file is returned and parsed correctly.
            3. Empty list is returned due to file not existing.
            4. Empty list is returned since no files were passed.
        """
        # Do not depend on the data files of CPython's 'test' package,
        # which is not installed on many systems.
        tmpdir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmpdir)
        file1 = os.path.join(tmpdir, "cfgparser.1")
        with open(file1, "w") as f:
            f.write("[Foo Bar]\nfoo=newbar\n")
        # check when we pass a mix of readable and non-readable files:
        cf = self.newconfig()
        parsed_files = cf.read([file1, "nonexistent-file"])
        self.assertEqual(parsed_files, [file1])
        self.assertEqual(cf.get("Foo Bar", "foo"), "newbar")
        # check when we pass only a filename:
        cf = self.newconfig()
        parsed_files = cf.read(file1)
        self.assertEqual(parsed_files, [file1])
        self.assertEqual(cf.get("Foo Bar", "foo"), "newbar")
        # check when we pass only missing files:
        cf = self.newconfig()
        parsed_files = cf.read(["nonexistent-file"])
        self.assertEqual(parsed_files, [])
        # check when we pass no files:
        cf = self.newconfig()
        parsed_files = cf.read([])
        self.assertEqual(parsed_files, [])

    # shared by subclasses
    def get_interpolation_config(self):
        return self.fromstring(
            "[Foo]\n"
            "bar=something %(with1)s interpolation (1 step)\n"
            "bar9=something %(with9)s lots of interpolation (9 steps)\n"
            "bar10=something %(with10)s lots of interpolation (10 steps)\n"
            "bar11=something %(with11)s lots of interpolation (11 steps)\n"
            "with11=%(with10)s\n"
            "with10=%(with9)s\n"
            "with9=%(with8)s\n"
            "with8=%(With7)s\n"
            "with7=%(WITH6)s\n"
            "with6=%(with5)s\n"
            "With5=%(with4)s\n"
            "WITH4=%(with3)s\n"
            "with3=%(with2)s\n"
            "with2=%(with1)s\n"
            "with1=with\n"
            "\n"
            "[Mutual Recursion]\n"
            "foo=%(bar)s\n"
            "bar=%(foo)s\n"
            "\n"
            "[Interpolation Error]\n"
            "name=%(reference)s\n",
            # no definition for 'reference'
            defaults={"getname": "%(__name__)s"})

    def check_items_config(self, expected):
        cf = self.fromstring(
            "[section]\n"
            "name = value\n"
            "key: |%(name)s| \n"
            "getdefault: |%(default)s|\n"
            "getname: |%(__name__)s|",
            defaults={"default": "<default>"})
        L = list(cf.items("section"))
        L.sort()
        self.assertEqual(L, expected)

