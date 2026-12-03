# -*- coding: utf-8 -*-

# Copyright: real-cis <info@real-cis.com>
# GNU General Public License v2.0+ (see https://www.gnu.org/licenses/gpl-2.0.txt)
# SPDX-License-Identifier: GPL-2.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type


from ipaddress import ip_interface, ip_network

from ansible.errors import AnsibleFilterError


def wg_allocate_addresses(nodes, subnet):
    net = ip_network(subnet, strict=False)
    reserved = set([net.network_address, net.broadcast_address]) if net.version == 4 else set([net.network_address])
    by_id = dict((n['vm_id'], n) for n in nodes)
    ids = sorted(by_id)
    result = {}
    taken = set()

    def claim(vm_id, addr):
        ip = ip_interface(addr).ip
        if ip not in net or ip in reserved or ip in taken:
            return False
        result[vm_id] = ip
        taken.add(ip)
        return True

    for vm_id in ids:
        explicit = by_id[vm_id].get('wg_address')
        if explicit and not claim(vm_id, explicit):
            raise AnsibleFilterError("wg_address %s of %s is outside %s or already used." % (explicit, vm_id, subnet))

    for vm_id in ids:
        if vm_id not in result and by_id[vm_id].get('address'):
            claim(vm_id, by_id[vm_id]['address'])

    observed = {}
    for n in nodes:
        for peer_id, addr in (n.get('peer_addresses') or {}).items():
            observed.setdefault(peer_id, set()).add(addr)
    for vm_id in ids:
        if vm_id not in result:
            for addr in sorted(observed.get(vm_id, ())):
                if claim(vm_id, addr):
                    break
    for peer_id, addrs in observed.items():
        if peer_id not in by_id:
            taken.update(ip_interface(a).ip for a in addrs)

    free = (ip for ip in net.hosts() if ip not in taken and ip not in reserved)
    for vm_id in ids:
        if vm_id not in result:
            ip = next(free, None)
            if ip is None:
                raise AnsibleFilterError("No free address left in %s." % subnet)
            result[vm_id] = ip
            taken.add(ip)

    return dict((vm_id, "%s/%d" % (ip, net.prefixlen)) for vm_id, ip in result.items())


def wg_format_endpoint(address, port):
    return "[%s]:%s" % (address, port) if ':' in address else "%s:%s" % (address, port)


def wg_peers(nodes, vm_id, peer_table, addresses, persistent_keepalive=0):
    by_id = dict((n['vm_id'], n) for n in nodes)
    if vm_id not in peer_table:
        raise AnsibleFilterError("No peer table entry for %s." % vm_id)
    peers = []
    for entry in peer_table[vm_id]['peers']:
        node = by_id.get(entry['vm_id'])
        if not node or not node.get('public_key'):
            continue
        ip = ip_interface(addresses[entry['vm_id']]).ip
        peers.append({
            'vm_id': entry['vm_id'],
            'public_key': node['public_key'],
            'allowed_ips': ["%s/%d" % (ip, ip.max_prefixlen)],
            'endpoint': wg_format_endpoint(entry['address'], node.get('listen_port') or 51820) if entry.get('address') else None,
            'persistent_keepalive': persistent_keepalive or None,
        })
    return sorted(peers, key=lambda p: p['vm_id'])


ROUTE_TYPES = ('unicast', 'local', 'broadcast', 'multicast', 'throw', 'unreachable', 'prohibit', 'blackhole', 'nat')


def wg_route_conflicts(routes, subnet, interface):
    net = ip_network(subnet, strict=False)
    conflicts = []
    for line in routes or []:
        tokens = line.split()
        if tokens and tokens[0] in ROUTE_TYPES:
            tokens = tokens[1:]
        if not tokens or tokens[0] == 'default':
            continue
        dev = tokens[tokens.index('dev') + 1] if 'dev' in tokens[:-1] else None
        if dev == interface:
            continue
        try:
            route = ip_network(tokens[0], strict=False)
        except ValueError:
            continue
        if route.version == net.version and route.prefixlen > 0 and route.overlaps(net):
            conflicts.append("%s dev %s" % (route, dev) if dev else str(route))
    return sorted(set(conflicts))


def wg_links(peers, vm_id):
    return [' <-> '.join(sorted([vm_id, peer])) for peer in peers or []]


class FilterModule(object):
    def filters(self):
        return {
            'wg_allocate_addresses': wg_allocate_addresses,
            'wg_peers': wg_peers,
            'wg_route_conflicts': wg_route_conflicts,
            'wg_links': wg_links,
        }
