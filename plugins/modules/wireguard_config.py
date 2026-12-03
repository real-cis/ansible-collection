#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: wireguard_config
short_description: Write the WireGuard config of a TED
description:
  - Writes C(<config_dir>/<interface>.conf). Peers are tracked by TED UUID.
options:
  interface:
    description: WireGuard interface.
    type: str
    required: true
  config_dir:
    description: Directory of the key and config.
    type: path
    default: /etc/wireguard
  address:
    description: Tunnel address in CIDR notation. Required for a new config.
    type: str
  listen_port:
    description: UDP listen port. Required for a new config.
    type: int
  peers:
    description: Desired peers.
    type: list
    elements: dict
    default: []
    suboptions:
      vm_id:
        description: TED UUID.
        type: str
        required: true
      public_key:
        description: Public key.
        type: str
        required: true
      allowed_ips:
        description: Addresses routed to the peer.
        type: list
        elements: str
        required: true
      endpoint:
        description: C(host:port) of the peer.
        type: str
      persistent_keepalive:
        description: Keepalive interval in seconds.
        type: int
  teardown:
    description: Remove managed peers not in I(peers).
    type: bool
    default: false
  remove_peers:
    description: TED UUIDs of the peers to remove.
    type: list
    elements: str
    default: []
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Write config
  realcis.betteredge.wireguard_config:
    interface: wg0
    address: 10.200.0.1/24
    listen_port: 51820
    peers:
      - vm_id: 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
        public_key: "hWm3...="
        allowed_ips: [10.200.0.2/32]
        endpoint: "[2001:db8::12]:51820"
  become: true
'''

RETURN = r'''
interface_changed:
  description: Whether the C([Interface]) section changed.
  returned: success
  type: bool
peers_added:
  description: Added peers.
  returned: success
  type: list
peers_updated:
  description: Updated peers.
  returned: success
  type: list
peers_removed:
  description: Removed peers.
  returned: success
  type: list
peers:
  description: Managed peers.
  returned: success
  type: list
'''

import os
import tempfile

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.realcis.betteredge.plugins.module_utils.wireguard import (
    MANAGED_INTERFACE_KEYS, interface_value, mask_private_key, merge_peers, parse_config, render_config,
)


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            interface=dict(type='str', required=True),
            config_dir=dict(type='path', default='/etc/wireguard'),
            address=dict(type='str'),
            listen_port=dict(type='int'),
            peers=dict(type='list', elements='dict', default=[], options=dict(
                vm_id=dict(type='str', required=True),
                public_key=dict(type='str', required=True),
                allowed_ips=dict(type='list', elements='str', required=True),
                endpoint=dict(type='str'),
                persistent_keepalive=dict(type='int'),
            )),
            teardown=dict(type='bool', default=False),
            remove_peers=dict(type='list', elements='str', default=[]),
        ),
        supports_check_mode=True,
    )
    p = module.params
    key_path = os.path.join(p['config_dir'], p['interface'] + '.key')
    conf_path = os.path.join(p['config_dir'], p['interface'] + '.conf')

    remove_only = not p['peers'] and not p['address'] and p['listen_port'] is None
    if remove_only and not os.path.exists(conf_path):
        module.exit_json(changed=False, interface_changed=False, peers_added=[], peers_updated=[],
                         peers_removed=[], peers=[])

    if not os.path.exists(key_path):
        if module.check_mode:
            module.exit_json(changed=True, interface_changed=True, peers_added=sorted(x['vm_id'] for x in p['peers']),
                             peers_updated=[], peers_removed=[], peers=[], msg="Key not generated yet (check mode).")
        module.fail_json(msg="No private key at %s; run realcis.betteredge.wireguard_keypair first." % key_path)
    with open(key_path) as f:
        private_key = f.read().strip()

    before = ''
    if os.path.exists(conf_path):
        with open(conf_path) as f:
            before = f.read()
    parsed = parse_config(before)

    address = p['address'] or interface_value(parsed, 'Address')
    listen_port = p['listen_port'] if p['listen_port'] is not None else interface_value(parsed, 'ListenPort')
    if not address or listen_port is None:
        module.fail_json(msg="address and listen_port are required for a new config.")

    interface = [("PrivateKey", private_key), ("Address", address), ("ListenPort", str(listen_port))]
    interface += [(k, v) for k, v in parsed['interface'] if k.lower() not in MANAGED_INTERFACE_KEYS]

    drop = set(p['remove_peers'])
    existing = [x for x in parsed['peers'] if x['vm_id'] not in drop]
    dropped = [x['vm_id'] for x in parsed['peers'] if x['vm_id'] and x['vm_id'] in drop]
    peers, added, removed, updated = merge_peers(existing, [x for x in p['peers'] if x['vm_id'] not in drop],
                                                 p['teardown'])
    removed = sorted(set(removed) | set(dropped))
    after = render_config(interface, peers)

    interface_changed = not before or [(k.lower(), v) for k, v in parsed['interface']] != [(k.lower(), v) for k, v in interface]
    changed = before != after
    result = dict(
        changed=changed,
        interface_changed=interface_changed,
        peers_added=added,
        peers_updated=updated,
        peers_removed=removed,
        peers=sorted(x['vm_id'] for x in peers if x.get('vm_id')),
    )
    if module._diff and changed:
        result['diff'] = dict(before_header=conf_path, after_header=conf_path,
                              before=mask_private_key(before), after=mask_private_key(after))

    if changed and not module.check_mode:
        fd, tmp = tempfile.mkstemp(dir=p['config_dir'], prefix='.%s.conf.' % p['interface'])
        with os.fdopen(fd, 'w') as f:
            f.write(after)
        os.chmod(tmp, 0o600)
        module.atomic_move(tmp, conf_path)
    if not module.check_mode and os.path.exists(conf_path):
        result['changed'] = module.set_mode_if_different(conf_path, '0600', result['changed'])

    module.exit_json(**result)


if __name__ == '__main__':
    run_module()
