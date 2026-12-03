# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

DOCUMENTATION = r'''
name: teds
short_description: Inventory of BetterEdge TEDs
description:
  - Adds each TED as a host named after its UUID.
  - With I(clusters), each WireGuard cluster becomes the group C(wg_<name>).
  - The file name must end in C(betteredge.yml), C(betteredge.yaml), C(teds.yml) or C(teds.yaml).
extends_documentation_fragment:
  - constructed
options:
  plugin:
    description: Marks this file as a source for this plugin.
    required: true
    choices: [realcis.betteredge.teds]
  platform_url:
    description: Base URL of the BetterEdge platform API.
    type: str
    required: true
    env:
      - name: BETTEREDGE_PLATFORM_URL
  api_token:
    description: BetterEdge API token.
    type: str
    required: true
    env:
      - name: BETTEREDGE_API_TOKEN
  ted_ids:
    description: TED UUIDs. Mutually exclusive with I(clusters).
    type: list
    elements: str
  clusters:
    description: WireGuard clusters by name, each with C(ted_ids), C(interface), C(listen_port) and C(subnet).
    type: dict
  group:
    description: Group of all TEDs.
    type: str
    default: betteredge_teds
  connect_via:
    description: How Ansible reaches the TEDs.
    type: str
    choices: [ipv6, ssh_proxy, none]
    default: ipv6
  ipv6_field:
    description: Field of the VM lookup with the TED's IPv6.
    type: str
    default: ipv6Address
  ansible_user:
    description: SSH user.
    type: str
    default: linux
  timeout:
    description: HTTP timeout in seconds.
    type: int
    default: 30
'''

EXAMPLES = r'''
# wireguard.betteredge.yml
plugin: realcis.betteredge.teds
ted_ids:
  - 9bf980e3-f691-4edf-b43a-eefc25f8c9f5
  - 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
keyed_groups:
  - key: betteredge_project_id
    prefix: project
compose:
  wg_interface: "'wg0'"
  wg_listen_port: 51820
  wg_subnet: "'10.200.0.0/24'"

---
# clusters.betteredge.yml
plugin: realcis.betteredge.teds
clusters:
  a:
    interface: wg0
    listen_port: 51820
    subnet: 10.200.0.0/24
    ted_ids:
      - 9bf980e3-f691-4edf-b43a-eefc25f8c9f5
      - 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
  b:
    interface: wg1
    listen_port: 51821
    subnet: 10.201.0.0/24
    ted_ids:
      - 1c7a3f0e-2b4d-4e8a-9f61-0d3c5b7e2a14
      - 4e2b8d1a-7c3f-4a5e-b9d0-6f1e2a3c4b5d
'''

import ipaddress
import json
import re

from ansible.errors import AnsibleError
from ansible.module_utils.common.text.converters import to_native
from urllib.error import HTTPError
from ansible.module_utils.urls import open_url
from ansible.plugins.inventory import BaseInventoryPlugin, Constructable


CLUSTER_KEYS = ('ted_ids', 'interface', 'listen_port', 'subnet')
CLUSTER_NAME_RE = re.compile(r'^[A-Za-z0-9_]+$')
INTERFACE_RE = re.compile(r'^[A-Za-z0-9_=+.-]{1,15}$')


def _ted_list(value, where):
    if not isinstance(value, list) or not value:
        raise AnsibleError("%s must list at least one TED UUID." % where)
    return list(dict.fromkeys(str(t).strip().lower() for t in value))


def parse_clusters(raw):
    if not isinstance(raw, dict) or not raw:
        raise AnsibleError("clusters must map at least one cluster name to its settings.")
    clusters = {}
    for name, conf in raw.items():
        name = str(name)
        if not CLUSTER_NAME_RE.match(name):
            raise AnsibleError("Cluster name '%s' may only contain letters, digits and _." % name)
        if not isinstance(conf, dict):
            raise AnsibleError("Cluster '%s' must be a mapping." % name)
        unknown = sorted(set(conf) - set(CLUSTER_KEYS))
        if unknown:
            raise AnsibleError("Cluster '%s' has unknown keys: %s." % (name, ', '.join(unknown)))
        missing = [k for k in CLUSTER_KEYS if conf.get(k) in (None, '')]
        if missing:
            raise AnsibleError("Cluster '%s' is missing: %s." % (name, ', '.join(missing)))
        cluster = dict(conf)
        cluster['ted_ids'] = _ted_list(conf.get('ted_ids'), "ted_ids of cluster '%s'" % name)
        cluster['interface'] = str(cluster['interface'])
        if not INTERFACE_RE.match(cluster['interface']):
            raise AnsibleError("Cluster '%s' has an invalid interface name '%s'." % (name, cluster['interface']))
        try:
            cluster['listen_port'] = int(cluster['listen_port'])
        except (TypeError, ValueError):
            raise AnsibleError("Cluster '%s' has an invalid listen_port '%s'." % (name, cluster['listen_port']))
        if not 1 <= cluster['listen_port'] <= 65535:
            raise AnsibleError("Cluster '%s' has an invalid listen_port '%s'." % (name, cluster['listen_port']))
        cluster['subnet'] = str(cluster['subnet'])
        try:
            ipaddress.ip_network(cluster['subnet'], strict=False)
        except ValueError:
            raise AnsibleError("Cluster '%s' has an invalid subnet '%s'." % (name, cluster['subnet']))
        clusters[name] = cluster
    check_cluster_conflicts(clusters)
    return clusters


def check_cluster_conflicts(clusters):
    names = sorted(clusters)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            shared = set(clusters[a]['ted_ids']) & set(clusters[b]['ted_ids'])
            if not shared:
                continue
            problems = []
            if clusters[a]['interface'] == clusters[b]['interface']:
                problems.append("the same interface %s" % clusters[a]['interface'])
            if clusters[a]['listen_port'] == clusters[b]['listen_port']:
                problems.append("the same listen_port %s" % clusters[a]['listen_port'])
            net_a = ipaddress.ip_network(clusters[a]['subnet'], strict=False)
            net_b = ipaddress.ip_network(clusters[b]['subnet'], strict=False)
            if net_a.version == net_b.version and net_a.overlaps(net_b):
                problems.append("overlapping subnets %s and %s" % (clusters[a]['subnet'], clusters[b]['subnet']))
            if problems:
                raise AnsibleError("Clusters '%s' and '%s' share TED %s but use %s." % (
                    a, b, ', '.join(sorted(shared)), '; '.join(problems)))


class InventoryModule(BaseInventoryPlugin, Constructable):

    NAME = 'realcis.betteredge.teds'

    def verify_file(self, path):
        return super(InventoryModule, self).verify_file(path) and path.endswith(
            ('betteredge.yml', 'betteredge.yaml', 'teds.yml', 'teds.yaml'))

    def _lookup_vm(self, vm_id):
        url = self.get_option('platform_url').rstrip('/') + '/api/lookup/vms/' + vm_id
        try:
            response = open_url(url, headers={'X-Token': self.get_option('api_token')},
                                timeout=self.get_option('timeout'), method='GET')
            return json.loads(response.read() or '{}')
        except HTTPError as e:
            if e.code == 404:
                return None
            raise AnsibleError("BetterEdge lookup of TED %s failed: %s" % (vm_id, to_native(e)))
        except Exception as e:
            raise AnsibleError("BetterEdge lookup of TED %s failed: %s" % (vm_id, to_native(e)))

    def parse(self, inventory, loader, path, cache=True):
        super(InventoryModule, self).parse(inventory, loader, path, cache)
        self._read_config_data(path)

        raw_ids = self.get_option('ted_ids')
        raw_clusters = self.get_option('clusters')
        if raw_ids and raw_clusters:
            raise AnsibleError("Use either ted_ids or clusters, not both.")
        clusters = parse_clusters(raw_clusters) if raw_clusters else None
        if clusters:
            ted_ids = list(dict.fromkeys(t for c in clusters.values() for t in c['ted_ids']))
        else:
            ted_ids = _ted_list(raw_ids, "ted_ids")

        group = self.inventory.add_group(self.get_option('group'))
        strict = self.get_option('strict')
        connect_via = self.get_option('connect_via')
        deleted = []

        for vm_id in ted_ids:
            vm = self._lookup_vm(vm_id)
            if vm is None:
                self.display.warning("TED %s doesn't exist anymore; remove it from the inventory." % vm_id)
                deleted.append(vm_id)
                continue
            data = vm.get('data') or {}
            host = self.inventory.add_host(vm_id, group=group)
            hostvars = {
                'betteredge_vm_id': vm_id,
                'betteredge_project_id': vm.get('projectId'),
                'betteredge_server_id': vm.get('serverId'),
                'betteredge_module_id': vm.get('moduleId'),
                'betteredge_description': vm.get('description'),
                'betteredge_vm': vm,
                'ansible_user': self.get_option('ansible_user'),
            }
            if connect_via == 'ipv6':
                ipv6 = vm.get(self.get_option('ipv6_field')) or data.get(self.get_option('ipv6_field'))
                if ipv6:
                    hostvars['ansible_host'] = ipv6
                else:
                    self.display.warning("TED %s has no '%s' in its lookup response; set ansible_host via compose "
                                         "or use connect_via: ssh_proxy." % (vm_id, self.get_option('ipv6_field')))
            elif connect_via == 'ssh_proxy':
                proxy = vm.get('sshProxy')
                if proxy:
                    hostvars['ansible_host'] = proxy.get('loadBalancerIpv4')
                    hostvars['ansible_port'] = proxy.get('frontendPort')
                else:
                    self.display.warning("TED %s has no SSH proxy access enabled." % vm_id)

            for key, value in hostvars.items():
                self.inventory.set_variable(host, key, value)

            self._set_composite_vars(self.get_option('compose'), hostvars, host, strict=strict)
            self._add_host_to_composed_groups(self.get_option('groups'), hostvars, host, strict=strict)
            self._add_host_to_keyed_groups(self.get_option('keyed_groups'), hostvars, host, strict=strict)

        if clusters:
            wg_clusters = {}
            for name, c in clusters.items():
                cluster_group = self.inventory.add_group('wg_' + name)
                for vm_id in c['ted_ids']:
                    if vm_id not in deleted:
                        self.inventory.add_host(vm_id, group=cluster_group)
                wg_clusters[name] = dict((k, v) for k, v in c.items() if k != 'ted_ids')
                wg_clusters[name]['deleted_ted_ids'] = [t for t in c['ted_ids'] if t in deleted]
            self.inventory.set_variable(group, 'wg_clusters', wg_clusters)
        else:
            self.inventory.set_variable(group, 'wg_deleted_ted_ids', deleted)
