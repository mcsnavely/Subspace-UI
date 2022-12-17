import unittest

from controller.data_transfer_objects.plugin_model import PluginBuilder


class TestPluginModel(unittest.TestCase):

    def test_instantiate_builder(self):
        builder = PluginBuilder()
        self.assertIsNotNone(builder)

    def test_instantiate_build_with_defaults(self):
        plugin = PluginBuilder()\
            .with_id("")\
            .with_name("")\
            .with_key("")\
            .with_version("")\
            .with_description("")\
            .build()

        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.Id, "")
        self.assertEqual(plugin.Name, "")
        self.assertEqual(plugin.Key, "")
        self.assertEqual(plugin.Version, "")
        self.assertEqual(plugin.Description, "")

    def test_instantiate_build_with_data(self):
        plugin = PluginBuilder()\
            .with_id("1")\
            .with_name("super-chat")\
            .with_key("123abc")\
            .with_version("1.0.0")\
            .with_description("a chat plug-in")\
            .build()

        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.Id, "1")
        self.assertEqual(plugin.Name, "super-chat")
        self.assertEqual(plugin.Key, "123abc")
        self.assertEqual(plugin.Version, "1.0.0")
        self.assertEqual(plugin.Description, "a chat plug-in")

    def test_instantiate_build_with_none(self):
        plugin = PluginBuilder()\
            .with_id(None)\
            .with_name(None)\
            .with_key(None)\
            .with_version(None)\
            .with_description(None)\
            .build()

        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.Id, "")
        self.assertEqual(plugin.Name, "")
        self.assertEqual(plugin.Key, "")
        self.assertEqual(plugin.Version, "")
        self.assertEqual(plugin.Description, "")

    if __name__ == "__main__":
        unittest.main()
