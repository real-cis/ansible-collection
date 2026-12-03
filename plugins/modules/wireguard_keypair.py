#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: wireguard_keypair
short_description: Ensure a WireGuard key pair on a TED
description:
  - Creates the private key if missing and returns the public key and the tunnel addresses of the current config.
requirements:
  - wireguard-tools (C(wg)) on the TED.
options:
  interface:
    description: WireGuard interface.
    type: str
    required: true
  config_dir:
    description: Directory of the key and config.
    type: path
    default: /etc/wireguard
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Ensure key pair
  realcis.betteredge.wireguard_keypair:
    interface: wg0
  become: true
  register: wg_key
'''

RETURN = r'''
public_key:
  description: Public key.
  returned: success
  type: str
address:
  description: Tunnel address in the current config.
  returned: success
  type: str
peer_addresses:
  description: Tunnel address of each peer, keyed by TED UUID.
  returned: success
  type: dict
'''

import os

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.wireguard import parse_config, interface_value


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            interface=dict(type='str', required=True),
            config_dir=dict(type='path', default='/etc/wireguard'),
        ),
        supports_check_mode=True,
    )
    wg = module.get_bin_path('wg', required=not module.check_mode)
    config_dir = module.params['config_dir']
    key_path = os.path.join(config_dir, module.params['interface'] + '.key')
    conf_path = os.path.join(config_dir, module.params['interface'] + '.conf')

    changed = False
    private_key = None
    if not wg:
        changed = True
    elif os.path.exists(key_path) and os.path.getsize(key_path) > 0:
        with open(key_path) as f:
            private_key = f.read().strip()
    elif not module.check_mode:
        rc, out, err = module.run_command([wg, 'genkey'], check_rc=True)
        private_key = out.strip()
        if not os.path.isdir(config_dir):
            os.makedirs(config_dir, 0o700)
        fd = os.open(key_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, 'w') as f:
            f.write(private_key + '\n')
        changed = True
    else:
        changed = True

    public_key = None
    if private_key:
        rc, out, err = module.run_command([wg, 'pubkey'], data=private_key, check_rc=True)
        public_key = out.strip()

    address = None
    peer_addresses = {}
    if os.path.exists(conf_path):
        with open(conf_path) as f:
            parsed = parse_config(f.read())
        address = interface_value(parsed, 'Address')
        peer_addresses = dict(
            (p['vm_id'], p['allowed_ips'][0]) for p in parsed['peers'] if p['vm_id'] and p['allowed_ips']
        )

    module.exit_json(changed=changed, public_key=public_key, address=address, peer_addresses=peer_addresses)


if __name__ == '__main__':
    run_module()
