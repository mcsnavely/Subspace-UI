# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

from view.mapper.generic_mapper import GenericFieldToFieldMapper


class Person:
    def __init__(self):
        self.name = "joe schmoe"
        self.address = "123 main st"

class Citizen:
    def __init__(self):
        self.full_name = None
        self.home_address = None


class TestGenericMapper:

    def test_field_to_field(self):
        mapper = GenericFieldToFieldMapper()
        assert mapper is not None

        person = Person()
        citizen = Citizen()

        mapper.add_mapping("name", "full_name")
        mapper.add_mapping("address", "home_address")
        mapper.add_mapping("ignores", "bad_mappings")

        mapper.map(person, citizen)
        assert citizen.full_name == person.name
        assert citizen.home_address == person.address

