# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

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
        self.assertEqual(plugin.id, "")
        self.assertEqual(plugin.name, "")
        self.assertEqual(plugin.key, "")
        self.assertEqual(plugin.version, "")
        self.assertEqual(plugin.description, "")

    def test_instantiate_build_with_data(self):
        plugin = PluginBuilder()\
            .with_id("1")\
            .with_name("super-chat")\
            .with_key("123abc")\
            .with_version("1.0.0")\
            .with_description("a chat plug-in")\
            .build()

        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.id, "1")
        self.assertEqual(plugin.name, "super-chat")
        self.assertEqual(plugin.key, "123abc")
        self.assertEqual(plugin.version, "1.0.0")
        self.assertEqual(plugin.description, "a chat plug-in")

    def test_instantiate_build_with_none(self):
        plugin = PluginBuilder()\
            .with_id(None)\
            .with_name(None)\
            .with_key(None)\
            .with_version(None)\
            .with_description(None)\
            .build()

        self.assertIsNotNone(plugin)
        self.assertEqual(plugin.id, "")
        self.assertEqual(plugin.name, "")
        self.assertEqual(plugin.key, "")
        self.assertEqual(plugin.version, "")
        self.assertEqual(plugin.description, "")

    if __name__ == "__main__":
        unittest.main()
