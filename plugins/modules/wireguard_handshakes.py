#!/usr/bin/python
# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
---
module: wireguard_handshakes
short_description: Check the WireGuard handshakes of a TED
description:
  - Triggers a handshake with each peer without a recent one and waits up to I(timeout) seconds.
requirements:
  - wireguard-tools (C(wg)) on the TED.
options:
  interface:
    description: WireGuard interface.
    type: str
    required: true
  peers:
    description: Peers, as in M(realcis.betteredge.wireguard_config).
    type: list
    elements: dict
    required: true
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
        description: Ignored.
        type: int
  timeout:
    description: Seconds to wait for the handshakes.
    type: int
    default: 15
author:
  - real-cis (@real-cis)
'''

EXAMPLES = r'''
- name: Check handshakes
  realcis.betteredge.wireguard_handshakes:
    interface: wg0
    peers: "{{ wg_desired_peers }}"
  become: true
  register: wg_handshakes
'''

RETURN = r'''
peers:
  description: Handshake and transfer of each peer.
  returned: success
  type: list
  elements: dict
  sample:
    - vm_id: 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
      endpoint: "[2001:db8::7]:51820"
      handshake: false
      latest_handshake: 0
      rx_bytes: 0
      tx_bytes: 1772
failed_peers:
  description: Peers without a handshake.
  returned: success
  type: list
  elements: str
'''

import socket
import time
from ipaddress import ip_interface

from ansible.module_utils.basic import AnsibleModule

RECENT_SECONDS = 180
RETRIGGER_SECONDS = 5


def _wg_table(module, wg, interface, what):
    rc, out, err = module.run_command([wg, 'show', interface, what], check_rc=True)
    return dict((line.split()[0], line.split()[1:]) for line in out.splitlines() if line.strip())


def _recent(handshakes, public_key, now):
    ts = int((handshakes.get(public_key) or ['0'])[0])
    return ts > 0 and now - ts <= RECENT_SECONDS


def _trigger(address):
    ip = ip_interface(address).ip
    family = socket.AF_INET6 if ip.version == 6 else socket.AF_INET
    s = socket.socket(family, socket.SOCK_DGRAM)
    try:
        s.sendto(b'', (str(ip), 9))
    except OSError:
        pass
    finally:
        s.close()


def run_module():
    module = AnsibleModule(
        argument_spec=dict(
            interface=dict(type='str', required=True),
            peers=dict(type='list', elements='dict', required=True, options=dict(
                vm_id=dict(type='str', required=True),
                public_key=dict(type='str', required=True),
                allowed_ips=dict(type='list', elements='str', required=True),
                endpoint=dict(type='str'),
                persistent_keepalive=dict(type='int'),
            )),
            timeout=dict(type='int', default=15),
        ),
        supports_check_mode=True,
    )
    wg = module.get_bin_path('wg', required=True)
    interface = module.params['interface']
    peers = module.params['peers']

    handshakes = _wg_table(module, wg, interface, 'latest-handshakes')
    pending = [p for p in peers if not _recent(handshakes, p['public_key'], time.time())]

    if pending and not module.check_mode:
        deadline = time.time() + module.params['timeout']
        last_trigger = 0
        while pending and time.time() < deadline:
            if time.time() - last_trigger >= RETRIGGER_SECONDS:
                for p in pending:
                    _trigger(p['allowed_ips'][0])
                last_trigger = time.time()
            time.sleep(1)
            handshakes = _wg_table(module, wg, interface, 'latest-handshakes')
            pending = [p for p in pending if not _recent(handshakes, p['public_key'], time.time())]

    transfer = _wg_table(module, wg, interface, 'transfer')
    now = time.time()
    result = []
    for p in peers:
        rx, tx = (transfer.get(p['public_key']) or ['0', '0'])[:2]
        result.append({
            'vm_id': p['vm_id'],
            'endpoint': p.get('endpoint'),
            'handshake': _recent(handshakes, p['public_key'], now),
            'latest_handshake': int((handshakes.get(p['public_key']) or ['0'])[0]),
            'rx_bytes': int(rx),
            'tx_bytes': int(tx),
        })

    failed = [r['vm_id'] for r in result if not r['handshake']]
    for r in result:
        if not r['handshake']:
            hint = "packets sent but nothing received: the endpoint is probably unreachable" if r['tx_bytes'] and not r['rx_bytes'] else "no handshake"
            module.warn("No WireGuard handshake with %s via %s (%s, %d B sent, %d B received)."
                        % (r['vm_id'], r['endpoint'] or 'no endpoint', hint, r['tx_bytes'], r['rx_bytes']))

    module.exit_json(changed=False, peers=result, failed_peers=failed)


if __name__ == '__main__':
    run_module()
