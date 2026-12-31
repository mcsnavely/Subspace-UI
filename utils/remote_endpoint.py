# Copyright (C) 2022-2026 Michael C Snavely, Sr.
# Original author: Michael C Snavely, Sr.
# SPDX-License-Identifier: GPL-3.0-only
# Part of SubSpace. Licensed under the GNU General Public License version 3 with additional
# terms under section 7. See the LICENSE and NOTICE files in the project root.

import ipaddress
import re


ENDPOINT_ERROR = "Enter a hostname or IP address with a port from 1 to 65535 (e.g. server.example.com:1776)."
_HOST_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")


def parse_remote_endpoint(value: str) -> tuple[str, int]:
    host, _, port_text = value.strip().rpartition(":")
    if not host or not re.fullmatch(r"[0-9]{1,5}", port_text) or not 1 <= int(port_text) <= 65535:
        raise ValueError(ENDPOINT_ERROR)
    if host.startswith("[") and host.endswith("]"):
        literal = host[1:-1]
        if "%" in literal:
            raise ValueError(ENDPOINT_ERROR)
        try:
            host = str(ipaddress.IPv6Address(literal))
        except ValueError as error:
            raise ValueError(ENDPOINT_ERROR) from error
    elif re.fullmatch(r"[0-9.]+", host):
        octets = host.split(".")
        if len(octets) != 4 or any(not 1 <= len(part) <= 3 or int(part) > 255 for part in octets):
            raise ValueError(ENDPOINT_ERROR)
        host = ".".join(str(int(part)) for part in octets)
    else:
        dns_name = host.removesuffix(".")
        if len(dns_name) > 253 or not all(_HOST_LABEL.fullmatch(label) for label in dns_name.split(".")):
            raise ValueError(ENDPOINT_ERROR)
    return host, int(port_text)
