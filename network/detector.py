import os
import time
import socket
import platform
import subprocess
import psutil
from datetime import datetime
from typing import List
import ipaddress
import re
import logging

from network import targets
from network.ping import ping_reply
from utils import winnet
from utils.i18n import _
from utils.paths import run_command

logger = logging.getLogger(__name__)

# Try to import netifaces, use fallback if not available
try:
    import netifaces
    HAS_NETIFACES = True
except ImportError:
    HAS_NETIFACES = False

class NetworkDetector:
    def __init__(self):
        self.platform = platform.system().lower()
        
    def get_network_info(self):
        """Get comprehensive network information"""
        try:
            info = {
                'hostname': self.get_hostname(),
                'gateway': self.get_default_gateway(),
                'dns': self.get_dns_servers(),
                'connections': self.get_connection_status(),
                'interfaces': self.get_network_interfaces(),
                'timestamp': datetime.now().isoformat()
            }
            logger.debug("get_network_info - collected %d fields, %d interfaces", len(info), len(info["interfaces"]))
            return info
        except Exception as e:
            logger.error(f"NetworkDetector.get_network_info - {e}")
            return {'error': str(e)}
    
    def get_hostname(self):
        """Get computer hostname"""
        try:
            hostname = socket.gethostname()
            logger.debug(f"get_hostname - {hostname}")
            return hostname
        except Exception as e:
            logger.error(f"get_hostname - {e}")
            return "N/A"
    
    def get_local_ip(self) -> list[str]:
        """Get all local IP addresses (IPv4) for active interfaces."""
        ip_addresses = []
        try:
            for interface, addrs in psutil.net_if_addrs().items():
                for addr in addrs:
                    if addr.family == socket.AF_INET and not addr.address.startswith('127.'): # Exclude loopback
                        ip_addresses.append(addr.address)
            logger.debug(f"get_local_ip - {ip_addresses}")
        except Exception as e:
            logger.error(f"get_local_ip - {e}")
        return ip_addresses if ip_addresses else ["N/A"]
    
    def get_default_gateway(self) -> list[str]:
        """Get default gateway IP addresses."""
        gateways = []
        if HAS_NETIFACES:
            try:
                gws = netifaces.gateways()
                for gw_family in [netifaces.AF_INET]:
                    if gw_family in gws and gws[gw_family]:
                        for gw_info in gws[gw_family]:
                            gateways.append(gw_info[0])
                logger.debug(f"get_default_gateway - {gateways}")
            except Exception as e:
                logger.error(f"get_default_gateway - {e}")
        
        if not gateways and self.platform == "windows":
            # IP Helper API instead of ipconfig, whose "Default Gateway" label is translated
            for adapter in self._windows_adapters():
                if adapter['up']:
                    gateways += [g for g in adapter['gateways']
                                 if '.' in g and g != '0.0.0.0' and g not in gateways]
            logger.debug(f"get_default_gateway (GetAdaptersAddresses) - {gateways}")

        if not gateways and self.platform == "linux":
            for _iface, gateway in self._linux_default_routes():
                if gateway not in gateways:
                    gateways.append(gateway)
            logger.debug(f"get_default_gateway (/proc/net/route) - {gateways}")
        return gateways if gateways else ["N/A"]

    def _linux_default_routes(self):
        """Return (interface, gateway) pairs for IPv4 default routes, best metric first."""
        routes = []
        try:
            with open('/proc/net/route') as f:
                next(f)  # header
                for line in f:
                    fields = line.split()
                    if len(fields) < 8:
                        continue
                    iface, destination, gateway_hex, flags, metric = fields[0], fields[1], fields[2], int(fields[3], 16), int(fields[6])
                    # RTF_UP (0x1) and RTF_GATEWAY (0x2) on the 0.0.0.0 destination
                    if destination != '00000000' or not flags & 0x2:
                        continue
                    gateway = socket.inet_ntoa(bytes.fromhex(gateway_hex)[::-1])
                    routes.append((metric, iface, gateway))
        except (OSError, ValueError, StopIteration) as e:
            logger.error(f"_linux_default_routes - {e}")
        return [(iface, gateway) for _metric, iface, gateway in sorted(routes)]

    @staticmethod
    def _windows_adapters():
        """Adapters from the IP Helper API (lowest metric first), [] if it fails."""
        try:
            return winnet.adapter_addresses() or []
        except (OSError, ValueError) as e:
            logger.error(f"GetAdaptersAddresses - {e}")
            return []

    def get_primary_interface(self):
        """Return (interface name, IPv4) of the interface that carries the default route."""
        addrs = psutil.net_if_addrs()

        def ipv4_of(name):
            for addr in addrs.get(name, []):
                if addr.family == socket.AF_INET:
                    return addr.address
            return None

        if self.platform == "linux":
            for iface, _gateway in self._linux_default_routes():
                ip = ipv4_of(iface)
                if ip:
                    return iface, ip

        # Fallback: the address the OS would use to reach the internet
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
                s.connect(targets.get("dns_probe_address"))
                ip = s.getsockname()[0]
            for name in addrs:
                if ipv4_of(name) == ip:
                    return name, ip
            return "", ip
        except OSError:
            return "", None
    
    def get_dns_servers(self) -> list[str]:
        """Get DNS server addresses."""
        dns_servers = []
        try:
            if self.platform == "windows":
                # Connected adapters only: disconnected ones keep stale servers (often from a VPN)
                # that ipconfig /all hides but that would show up as dead DNS servers
                for adapter in self._windows_adapters():
                    if adapter['up'] and adapter['if_type'] != winnet.IF_TYPE_LOOPBACK:
                        for ip in adapter['dns']:
                            if '.' in ip and ip not in dns_servers:
                                dns_servers.append(ip)
            else: # Linux/macOS
                # systemd-resolved: resolv.conf only lists the 127.0.0.53 stub,
                # so ask resolvectl for the real upstream servers first.
                dns_servers.extend(self._resolvectl_dns_servers())
                with open('/etc/resolv.conf', 'r') as f:
                    for line in f:
                        if line.startswith('nameserver'):
                            ip = line.split()[1].strip()
                            if ip not in dns_servers:
                                dns_servers.append(ip)
                # Drop the local stub when real servers are known
                upstream = [ip for ip in dns_servers if not ip.startswith('127.')]
                if upstream:
                    dns_servers = upstream
            logger.debug(f"get_dns_servers - {dns_servers}")
        except Exception as e:
            logger.error(f"get_dns_servers - {e}")
        return dns_servers if dns_servers else ["N/A"]
    
    def _resolvectl_dns_servers(self):
        """IPv4 DNS servers reported by systemd-resolved, or [] when unavailable."""
        try:
            result = run_command(['resolvectl', 'dns'], timeout=3)
        except (OSError, subprocess.SubprocessError):
            return []
        servers = []
        for ip in re.findall(r'\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b', result.stdout):
            if ip not in servers:
                servers.append(ip)
        return servers

    def get_mac_address(self):
        """Get MAC address of primary interface"""
        try:
            interfaces = psutil.net_if_addrs()
            for interface, addrs in interfaces.items():
                for addr in addrs:
                    if addr.family == psutil.AF_LINK and addr.address != '00:00:00:00:00:00':
                        logger.debug("get_mac_address - found")
                        return addr.address
            logger.debug(f"get_mac_address - No MAC found")
            return "N/A"
        except Exception as e:
            logger.error(f"get_mac_address - {e}")
            return "N/A"
    
    def get_connection_status(self):
        """Get network connection status"""
        connections = []
        logger.debug("Getting connection status...")
        
        # Test internet connectivity
        try:
            internet_status = self.check_internet_connection()
            connections.append({
                'status': 'Connected' if internet_status else 'Disconnected',
                'description': 'Internet Connection'
            })
            logger.debug(f"Internet connection status: {'Connected' if internet_status else 'Disconnected'}")
        except Exception as e:
            logger.error(f"Error checking internet connection: {str(e)}")
            connections.append({
                'status': 'Error',
                'description': 'Internet Connection'
            })
        
        # Test local network connectivity
        try:
            local_status = self.test_local_network()
            connections.append({
                'status': 'Connected' if local_status else 'Disconnected',
                'description': 'Local Network'
            })
            logger.debug(f"Local network status: {'Connected' if local_status else 'Disconnected'}")
        except Exception as e:
            logger.error(f"Error checking local network: {str(e)}")
            connections.append({
                'status': 'Error',
                'description': 'Local Network'
            })
        
        # Test DNS resolution
        try:
            dns_status = self.test_dns_resolution()
            connections.append({
                'status': 'Working' if dns_status else 'Failed',
                'description': 'DNS Resolution'
            })
            logger.debug(f"DNS resolution status: {'Working' if dns_status else 'Failed'}")
        except Exception as e:
            logger.error(f"Error checking DNS resolution: {str(e)}")
            connections.append({
                'status': 'Error',
                'description': 'DNS Resolution'
            })
        
        logger.debug(f"Final connection statuses: {connections}")
        return connections
    
    def get_network_interfaces(self):
        """Get all network interfaces with their status."""
        interfaces = []
        try:
            # Get basic interface info with psutil
            net_interfaces = psutil.net_if_addrs()
            for interface_name, addrs in net_interfaces.items():
                interface_info = {'name': interface_name, 'status': 'Unknown', 'ipv4': 'N/A', 'mac': 'N/A'}
                for addr in addrs:
                    if addr.family == socket.AF_INET:
                        interface_info['ipv4'] = addr.address
                    elif addr.family == psutil.AF_LINK:
                        interface_info['mac'] = addr.address.lower()
                interfaces.append(interface_info)

            # Link state from psutil on every OS (netsh's translated multi-word states, e.g. Turkish
            # "Bağlantı kesildi", could not be split into columns reliably)
            stats = psutil.net_if_stats()
            win_types = {a['name']: a['if_type'] for a in self._windows_adapters()} if self.platform == "windows" else {}
            for iface in interfaces:
                st = stats.get(iface['name'])
                if st is not None:
                    iface['status'] = 'Up' if st.isup else 'Down'
                if self.platform == "windows":
                    # Loopback, TAP / OpenVPN DCO style virtual adapters and tunnels
                    iface['virtual'] = win_types.get(iface['name']) in winnet.IF_TYPES_VIRTUAL
                else:
                    iface['virtual'] = self.is_virtual_interface(iface['name'])

            logger.debug("get_network_interfaces - detected %d interfaces", len(interfaces))
            return interfaces
        except Exception as e:
            logger.error(f"get_network_interfaces - Error: {e}")
            return []

    def is_virtual_interface(self, name):
        """True for loopback, bridges, veth, tunnels and other non-hardware links (Linux)."""
        if self.platform != "linux":
            return name.lower().startswith('loopback')
        # Physical NICs (Ethernet, Wi-Fi, USB) expose a 'device' link in sysfs
        return not os.path.exists(f'/sys/class/net/{name}/device')

    def set_adapter_state(self, adapter_name, state):
        """Enable or disable a network adapter on Windows."""
        if self.platform != "windows":
            return False, _("This function is only available on Windows.")
        
        action = "enable" if state else "disable"
        try:
            # Positional name and no shell: subprocess quotes names with spaces itself (the old
            # name="..." argument went through cmd.exe with escaped quotes)
            command = ['netsh', 'interface', 'set', 'interface', adapter_name, f'admin={action}']
            result = run_command(command, timeout=20)
            if result.returncode == 0:
                if state:
                    return True, _("Adapter '{name}' enabled successfully.").format(name=adapter_name)
                return True, _("Adapter '{name}' disabled successfully.").format(name=adapter_name)
            error = (result.stderr or result.stdout).strip()
            if state:
                return False, _("Failed to enable adapter. Make sure to run as administrator. Error: {error}").format(error=error)
            return False, _("Failed to disable adapter. Make sure to run as administrator. Error: {error}").format(error=error)
        except subprocess.TimeoutExpired:
            if state:
                return False, _("Failed to enable adapter: netsh did not finish.")
            return False, _("Failed to disable adapter: netsh did not finish.")
        except FileNotFoundError:
            return False, _("The 'netsh' command was not found. This script requires it to run.")

    def check_internet_connection(self):
        """Test internet connectivity by trying to reach Google's DNS server and a well-known website."""
        try:
            # Try to connect to Google's public DNS server
            with socket.create_connection(targets.get("dns_probe_address"), timeout=2):
                pass
            
            # Try to fetch a small page from a reliable website
            import urllib.request
            with urllib.request.urlopen(targets.get("http_test_url"), timeout=2):
                pass
            logger.debug("Internet connection test: Connected")
            return True
        except Exception as e:
            logger.debug(f"Internet connection test failed: {str(e)}")
            return False
    
    def test_local_network(self):
        """Test local network connectivity by trying to reach the default gateway(s)."""
        gateways = self.get_default_gateway()
        logger.debug(f"Testing local network with gateways: {gateways}")
        for gateway in gateways:
            if gateway != "Unable to determine" and gateway != "N/A":
                if self._ping_host(gateway):
                    logger.debug(f"Local network test to {gateway} successful")
                    return True
                logger.debug(f"Ping to {gateway} got no reply")
        logger.debug("Local network test failed for all gateways")
        return False
    
    def test_dns_resolution(self):
        """Test DNS resolution"""
        try:
            dns_name = targets.get("dns_test_name")
            resolved_ip = socket.gethostbyname(dns_name)
            logger.debug(f"DNS resolution successful: {dns_name} -> {resolved_ip}")
            return True
        except Exception as e:
            logger.debug(f"DNS resolution failed: {str(e)}")
            return False

    def _ping_host(self, host):
        """True when one ping gets an echo reply. An "unreachable" answer does not count
        (Windows ping exits with 0 for it)."""
        return ping_reply(host, timeout=1) is not None

    def detect_network_issues(self, info=None):
        """Diagnose common network issues. Pass `info` to reuse a fresh get_network_info() result."""
        issues = []
        status = "ok"
        
        # Get current network info
        if info is None:
            info = self.get_network_info()
        interfaces = info.get('interfaces', [])
        gateways = info.get('gateway', [])
        
        # 1. Check for APIPA (169.254.x.x)
        for iface in interfaces:
            ipv4 = iface.get('ipv4', '')
            # Disconnected adapters always hold an APIPA address on Windows; only a connected one matters
            if ipv4.startswith('169.254') and iface.get('status') != 'Down':
                issues.append({
                    "type": "apipa_address",
                    "severity": "warning",
                    "message": _("APIPA address detected on {name}").format(name=iface.get('name')),
                    "solution": (_("DHCP server not responding. Try 'ipconfig /renew'") if self.platform == "windows"
                                 else _("DHCP server not responding. Renew the DHCP lease.")),
                    "adapter": iface.get('name'),
                    "address": ipv4
                })
                if status == "ok": status = "warning"

        # 2. Check for No Default Gateway
        # Only if we have an active interface (excluding loopback and APIPA)
        active_ifaces = [i for i in interfaces if i.get('ipv4') != 'N/A' and not i.get('ipv4').startswith('127.')
                         and not i.get('ipv4').startswith('169.') and i.get('status') != 'Down']
        # Bridges, containers and VPN tunnels are not competing adapters
        physical_active = [i for i in active_ifaces if not i.get('virtual')]
        
        if active_ifaces and (not gateways or gateways == ['N/A'] or gateways == ['0.0.0.0']):
            issues.append({
                "type": "no_gateway",
                "severity": "critical",
                "message": _("No default gateway configured"),
                "solution": _("Check DHCP settings or configure static IP")
            })
            status = "critical"

        # 3. Gateway Unreachable
        if gateways and gateways != ['N/A'] and gateways != ['0.0.0.0']:
            gateway_reachable = False
            for gw in gateways:
                if self._ping_host(gw):
                    gateway_reachable = True
                    break
            
            if not gateway_reachable:
                issues.append({
                    "type": "gateway_unreachable",
                    "severity": "critical",
                    "message": _("Cannot reach default gateway"),
                    "solution": _("Check physical connection to router/switch")
                })
                status = "critical"

        # 4. DNS Resolution Failure
        # Check if we can ping 8.8.8.8 but not resolve google.com
        can_ping_google_dns = self._ping_host(targets.get("internet_ping_host"))
        can_resolve = self.test_dns_resolution()
        
        if can_ping_google_dns and not can_resolve:
            issues.append({
                "type": "dns_failure",
                "severity": "critical",
                "message": _("DNS servers not responding"),
                "solution": _("Change DNS to 8.8.8.8 and 8.8.4.4"),
                "dns": info.get('dns', [])
            })
            status = "critical"

        # 5. Multiple Active Adapters
        if len(physical_active) > 1:
            issues.append({
                "type": "multiple_adapters",
                "severity": "warning",
                "message": _("Multiple active network adapters detected"),
                "solution": _("Disable unused adapters to prevent routing issues")
            })
            if status == "ok": status = "warning"

        return {
            "status": status,
            "issues": issues
        }

    def _ping_time(self, host, timeout=1):
        """Round-trip time of one ping in ms, or None when there is no reply."""
        reply = ping_reply(host, timeout)
        return reply[0] if reply else None

    def probe_connection_path(self, info=None):
        """Check each link of This PC -> Gateway -> DNS -> Internet.

        Returns a list of four nodes: {'name', 'status', 'detail', 'ms'} where status is
        'ok', 'fail' or 'unknown' and ms is the latency of the link leading to that node.
        """
        if info is None:
            info = self.get_network_info()
        iface, local_ip = self.get_primary_interface()
        gateways = [g for g in info.get('gateway', []) if g not in ('N/A', '0.0.0.0')]
        dns_servers = [d for d in info.get('dns', []) if d != 'N/A']

        nodes = [{'name': _('This PC'), 'status': 'ok' if local_ip else 'fail',
                  'detail': local_ip or _('no address'), 'ms': None, 'iface': iface,
                  'method': 'local_address'}]

        gateway_ms = self._ping_time(gateways[0]) if gateways else None
        nodes.append({'name': _('Gateway'), 'status': 'ok' if gateway_ms is not None else 'fail',
                      'detail': gateways[0] if gateways else _('none'), 'ms': gateway_ms,
                      'method': 'icmp_ping'})

        start = time.perf_counter()
        try:
            socket.getaddrinfo(targets.get("dns_test_name"), 443, socket.AF_INET)
            dns_ms = (time.perf_counter() - start) * 1000
        except OSError:
            dns_ms = None
        nodes.append({'name': 'DNS', 'status': 'ok' if dns_ms is not None else 'fail',
                      'detail': _('resolving') if dns_ms is not None else _('not resolving'),
                      'ms': dns_ms, 'server': dns_servers[0] if dns_servers else None,
                      'method': 'system_resolver_lookup'})  # the OS cache may answer: not the server's own speed

        internet_host = targets.get("internet_ping_host")
        internet_ms = self._ping_time(internet_host)
        if internet_ms is not None:
            nodes.append({'name': 'Internet', 'status': 'ok', 'detail': internet_host, 'ms': internet_ms,
                          'method': 'icmp_ping'})
        elif nodes[1]['status'] == 'fail':
            nodes.append({'name': 'Internet', 'status': 'unknown', 'detail': _('unknown'), 'ms': None})
        else:
            nodes.append({'name': 'Internet', 'status': 'fail', 'detail': internet_host, 'ms': None})
        return nodes

    def get_network_status(self):
        """Get current network status"""
        return self.get_network_info()

    def diagnose(self):
        """Comprehensive method to diagnose network issues"""
        diagnosis = {
            'network_info': self.get_network_info(),
            'issues': self.detect_network_issues(),
            'timestamp': datetime.now().isoformat()
        }
        return diagnosis