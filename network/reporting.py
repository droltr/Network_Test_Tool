import os
import json
import csv
from datetime import datetime
import platform
from network.detector import NetworkDetector
from network.advanced import AdvancedDiagnostics
from utils.i18n import _, upper
from utils.paths import state_dir


def _upper(text):
    """Upper case that keeps the Turkish dotted and dotless I right."""
    return upper(text)

class ReportGenerator:
    def __init__(self, report_dir=None):
        self.detector = NetworkDetector()
        self.advanced = AdvancedDiagnostics()
        # Only used for relative/omitted filenames; created on demand. Never the working directory:
        # in an installed build it is read-only (e.g. Program Files).
        self.report_dir = report_dir or os.path.join(state_dir(), "reports")

    def _target_path(self, filename, default_name):
        """Absolute path to write to. Absolute filenames are used as given; relative ones go to report_dir."""
        if not filename:
            filename = default_name
        filename = os.path.expanduser(filename)
        if not os.path.isabs(filename):
            filename = os.path.join(self.report_dir, filename)
        filepath = os.path.abspath(filename)
        parent = os.path.dirname(filepath)
        if parent:
            os.makedirs(parent, exist_ok=True)
        return filepath

    @staticmethod
    def _write(filepath, content, newline=None):
        """Write the whole file in one go, so a failure while collecting data never leaves a partial file."""
        with open(filepath, 'w', encoding='utf-8', newline=newline) as f:
            f.write(content)

    def collect_data(self):
        """Collect all available network data for the report."""
        network_info = self.detector.get_network_info()
        data = {
            "timestamp": datetime.now().isoformat(),
            "system_info": {
                "hostname": platform.node(),
                "os": f"{platform.system()} {platform.release()}",
                "processor": platform.processor()
            },
            "network_info": network_info,
            # Reuse the info collected above instead of probing everything a second time
            "diagnostics": self.detector.detect_network_issues(network_info),
            "arp_table": self.advanced.get_arp_table(),
            # Active connections might be too verbose for a summary report,
            # but we can include a count or top 10
            "connection_count": len(self.advanced.get_active_connections())
        }
        return data

    def generate_text_report(self, filename=None):
        """Generate a human-readable text report."""
        filepath = self._target_path(filename, f"network_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt")
        data = self.collect_data()
        diagnostics = data.get('diagnostics') or {}
        network_info = data.get('network_info') or {}
        lines = []
        w = lines.append

        w("==================================================\n")
        w(_("              NETWORK DIAGNOSTIC REPORT           ") + "\n")
        w("==================================================\n\n")

        w(_("Date/Time: {value}").format(value=data['timestamp']) + "\n")
        w(_("Hostname:  {value}").format(value=data['system_info']['hostname']) + "\n")
        w(_("OS:        {value}").format(value=data['system_info']['os']) + "\n\n")

        w("--------------------------------------------------\n")
        w(_("1. NETWORK STATUS") + "\n")
        w("--------------------------------------------------\n")

        # Diagnostics Summary
        status = _upper(_(str(diagnostics.get('status', 'unknown'))))
        w(_("Overall Status: {status}").format(status=status) + "\n\n")

        if network_info.get('error'):
            w(_("Network information could not be collected: {error}").format(error=network_info['error']) + "\n\n")

        if diagnostics.get('issues'):
            w(_("Detected Issues:") + "\n")
            for issue in diagnostics['issues']:
                severity = _upper(_(str(issue.get('severity', 'info'))))
                w(f"  - [{severity}] {_(issue.get('message', ''))}\n")
                if issue.get('solution'):
                    w(_("    Solution: {solution}").format(solution=_(issue['solution'])) + "\n")
        else:
            w(_("No issues detected.") + "\n")
        w("\n")

        # Interface Details
        w(_("Network Interfaces:") + "\n")
        for iface in network_info.get('interfaces', []):
            ipv4 = iface.get('ipv4') or 'N/A'
            if ipv4 != 'N/A' and not ipv4.startswith('127.'):
                w(_("  Name: {value}").format(value=iface.get('name')) + "\n")
                w(_("  IP:   {value}").format(value=ipv4) + "\n")
                w(_("  MAC:  {value}").format(value=iface.get('mac')) + "\n")
                w(_("  Status: {value}").format(value=_(str(iface.get('status', 'Unknown')))) + "\n")
                w("\n")

        w(_("Gateway: {value}").format(value=', '.join(str(g) for g in network_info.get('gateway') or [])) + "\n")
        w(_("DNS:     {value}").format(value=', '.join(str(d) for d in network_info.get('dns') or [])) + "\n\n")

        w("--------------------------------------------------\n")
        w(_("2. ARP TABLE (First 10 entries)") + "\n")
        w("--------------------------------------------------\n")
        w(f"{_('IP Address'):<16} {_('MAC Address'):<18} {_('Type'):<10}\n")
        w("-" * 44 + "\n")

        arp_table = data.get('arp_table') or []
        for entry in arp_table[:10]:
            w(f"{entry.get('ip', ''):<16} {entry.get('mac', ''):<18} {entry.get('type', ''):<10}\n")

        if len(arp_table) > 10:
            w(_("... and {count} more entries.").format(count=len(arp_table) - 10) + "\n")

        w("\n")
        w(_("Total Active Connections: {count}").format(count=data['connection_count']) + "\n")

        w("\n==================================================\n")
        w(_("End of Report") + "\n")

        self._write(filepath, "".join(lines))
        return filepath

    def generate_json_report(self, filename=None):
        """Generate a JSON report for machine processing."""
        filepath = self._target_path(filename, f"network_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json")
        data = self.collect_data()
        # ensure_ascii=False keeps non-ASCII names readable; default=str covers datetimes and other objects
        self._write(filepath, json.dumps(data, indent=4, ensure_ascii=False, default=str))
        return filepath

    def generate_csv_arp_report(self, filename=None):
        """Export ARP table to CSV."""
        filepath = self._target_path(filename, f"arp_table_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
        data = self.collect_data()

        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(["IP Address", "MAC Address", "Type", "Interface"])
            for entry in data.get('arp_table') or []:
                writer.writerow([entry.get('ip', ''), entry.get('mac', ''), entry.get('type', ''),
                                 entry.get('interface', '')])

        return filepath
