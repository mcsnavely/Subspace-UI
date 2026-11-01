import unittest

from controller.data_transfer_objects.system_properties import SystemPropertiesBuilder


class TestSystemProperties(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = SystemPropertiesBuilder()
        self.assertIsNotNone(builder)

    def test_instantiate_build_with_defaults(self):
        sp = SystemPropertiesBuilder()\
            .with_system_name(1, "")\
            .with_description(2, "")\
            .with_system_information(3, "")\
            .with_subspace_version(4, "")\
            .with_system_banner(5, "")\
            .with_owner_name(6, "")\
            .with_owner_avatar(7, "")\
            .build()

        self.assertIsNotNone(sp)
        self.assertEqual(sp.get_system_name(), (1, ""))
        self.assertEqual(sp.get_description(), (2, ""))
        self.assertEqual(sp.get_system_information(), (3, ""))
        self.assertEqual(sp.get_subspace_version(), (4, ""))
        self.assertEqual(sp.get_system_banner(), (5, ""))
        self.assertEqual(sp.get_owner_name(), (6, ""))
        self.assertEqual(sp.get_owner_avatar(), (7, ""))

    def test_instantiate_build_with_data(self):
        sp = SystemPropertiesBuilder()\
            .with_system_name(1, "abc")\
            .with_description(2, "def")\
            .with_system_information(3, "ghi")\
            .with_subspace_version(4, "jkl")\
            .with_system_banner(5, "mno")\
            .with_owner_name(6, "pqr")\
            .with_owner_avatar(7, "stu")\
            .build()

        self.assertIsNotNone(sp)
        self.assertEqual(sp.get_system_name(), (1, "abc"))
        self.assertEqual(sp.get_description(), (2, "def"))
        self.assertEqual(sp.get_system_information(), (3, "ghi"))
        self.assertEqual(sp.get_subspace_version(), (4, "jkl"))
        self.assertEqual(sp.get_system_banner(), (5, "mno"))
        self.assertEqual(sp.get_owner_name(), (6, "pqr"))
        self.assertEqual(sp.get_owner_avatar(), (7, "stu"))

    def test_instantiate_build_with_none(self):
        sp = SystemPropertiesBuilder()\
            .with_system_name(1, None)\
            .with_description(2, None)\
            .with_system_information(3, None)\
            .with_subspace_version(4, None)\
            .with_system_banner(5, None)\
            .with_owner_name(6, None)\
            .with_owner_avatar(7, None)\
            .build()

        self.assertIsNotNone(sp)
        self.assertEqual(sp.get_system_name(), (-1, ""))
        self.assertEqual(sp.get_description(), (-1, ""))
        self.assertEqual(sp.get_system_information(), (-1, ""))
        self.assertEqual(sp.get_subspace_version(), (-1, ""))
        self.assertEqual(sp.get_system_banner(), (5, None))
        self.assertEqual(sp.get_owner_name(), (-1, ""))
        self.assertEqual(sp.get_owner_avatar(), (7, None))

    if __name__ == "__main__":
        unittest.main()
